"""stop_use — 止める文(assert / raise)の表と実行の記録を、文の字とファイル名で結んで並べる。

することは 3 つだけ。
  scan   : .py を字として読み、ast で assert と raise の節を拾って「止める文の表」を作る(import も実行もしない)
  tie    : 止める文の表 / 回の台帳 / 段の登録表 / 伏せる字の登録表 の 4 表から、文 1 本ごとに区分 4 値を付ける
  verify : 検算 3 本 + 2 回実行の指紋一致 + 行順を入れ替えても区分ごとの本数が同じ、の 5 つを見る

持たない経路: 対象のコードを走らせる / 跡の無い文に順位や点数を付ける / 文を足す・消す・書き換える /
raise が受け止められたかを見分ける / 行番号で結ぶ / 行番号のずれから版を当てる / 記録の値を数に直す /
字を寄せる(空白・全角半角・大小文字) / 今日の日付を読む。当て方は literal の部分一致だけ(正規表現なし)。
依存は標準ライブラリだけ。
"""
from __future__ import annotations

import argparse
import ast
import csv
import hashlib
import io
import json
import sys
from pathlib import Path

CATS = ("(A) 字とファイル名の両方で当たる回が在る", "(B) 字だけで当たる回が在る",
        "(C) 文字列定数だけで当たる回が在る", "(D) どの回にも当たらない")
MARKS = ("記録の行番号といまの行番号が別", "同じ回の同じ字が 2 本以上の文に当たる",
         "当たった回の状態の字が失敗でない", "段の登録が無いファイルの文")
BOXES = ("出典の欄が空", "同じ回 id が 2 行", "同じファイル名 + 行番号 + 種類の文が 2 行", "文の字が空",
         "伏せる字と文の字の一方が他方を含む", "エラーの字の長さが登録した切り詰めの長さちょうど")
NOT_HELD = (
    "対象のコードを走らせて止める文を踏ませる経路(わざと壊した入力を作る経路を含む)",
    "跡の無い文に優先順位や点数を付ける経路",
    "止める文を足す・消す・書き換える経路",
    "raise が受け止められて止まらない場合を見分ける経路",
    "行番号で結ぶ経路・行番号のずれから版を当てる経路",
    "記録の値(不一致の件数など)を数に直す経路",
)
STMT_COLS = ("file", "line", "kind", "text", "consts", "func", "source")
RUN_COLS = ("run_id", "status", "error", "source")
STAGE_COLS = ("file", "stage", "source")
HIDE_COLS = ("text", "source")
DIGITS = "0123456789"


# ---------------------------------------------------------------- scan
def scan_source(name: str, src: str) -> list[dict]:
    """ソースの字から assert / raise の節を拾う。src は実行しない(ast.parse だけ)。"""
    tree = ast.parse(src)
    found: list[tuple[int, int, dict]] = []

    def walk(node: ast.AST, func: str) -> None:
        for child in ast.iter_child_nodes(node):
            inner = func
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                inner = child.name
            if isinstance(child, (ast.Assert, ast.Raise)):
                consts = [(c.lineno, c.col_offset, c.value) for c in ast.walk(child)
                          if isinstance(c, ast.Constant) and isinstance(c.value, str)]
                consts.sort()
                found.append((child.lineno, child.col_offset, {
                    "file": name, "line": str(child.lineno),
                    "kind": "assert" if isinstance(child, ast.Assert) else "raise",
                    "text": ast.get_source_segment(src, child) or "",
                    "consts": [c[2] for c in consts], "func": func,
                    "source": f"{name} L{child.lineno}"}))
            walk(child, inner)

    walk(tree, "<module>")
    found.sort(key=lambda t: (t[0], t[1]))
    return [f[2] for f in found]


def scan_files(paths: list[str | Path]) -> list[dict]:
    rows: list[dict] = []
    for p in paths:
        p = Path(p)
        rows += scan_source(p.name, p.read_text(encoding="utf-8"))
    return rows


# ---------------------------------------------------------------- 表の読み書き
def _read_csv(path: str | Path, cols: tuple[str, ...]) -> list[dict]:
    with open(path, encoding="utf-8-sig", newline="") as f:
        r = csv.DictReader(f)
        if r.fieldnames is None or [c for c in cols if c not in r.fieldnames]:
            raise ValueError(f"見出しが違う: {Path(path).name} に要るのは {','.join(cols)}")
        return [{c: (row.get(c) or "") for c in cols} for row in r]


def read_stmts(path: str | Path) -> list[dict]:
    rows = _read_csv(path, STMT_COLS)
    for r in rows:
        r["consts"] = json.loads(r["consts"]) if r["consts"] else []
        if not isinstance(r["consts"], list) or any(not isinstance(c, str) for c in r["consts"]):
            raise ValueError("consts の欄は文字列の JSON 配列で書く")
    return rows


def read_runs(path: str | Path, label: str = "") -> list[dict]:
    """csv(run_id,status,error,source)か、1 行 1 回の JSON(status と error の欄を読む。回 id は L<行番号>)。"""
    p = Path(path)
    if p.suffix.lower() != ".jsonl":
        return _read_csv(p, RUN_COLS)
    rows = []
    for i, line in enumerate(p.read_text(encoding="utf-8").split("\n"), 1):
        if not line.strip():
            continue
        d = json.loads(line)
        err = d.get("error")
        rows.append({"run_id": f"L{i}", "status": str(d.get("status", "")),
                     "error": "" if err is None else str(err), "source": f"{label} L{i}" if label else ""})
    return rows


def read_stages(path: str | Path) -> list[dict]:
    return _read_csv(path, STAGE_COLS)


def read_hides(path: str | Path) -> list[dict]:
    return _read_csv(path, HIDE_COLS)


def write_stmts(rows: list[dict], path: str | Path) -> None:
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(STMT_COLS)
        for r in rows:
            w.writerow([r["file"], r["line"], r["kind"], r["text"],
                        json.dumps(r["consts"], ensure_ascii=False), r["func"], r["source"]])


# ---------------------------------------------------------------- tie
def file_line(line: str) -> tuple[str, str] | None:
    """`File "…<名前>", line N` の形の行から、末尾のファイル名と N の字だけを取り出す。パスは返さない。"""
    s = line.strip()
    if not s.startswith('File "'):
        return None
    rest = s[6:]
    k = rest.find('", line ')
    if k < 0:
        return None
    tail = rest[:k].replace("\\", "/").split("/")[-1]
    num = ""
    for ch in rest[k + 8:]:
        if ch not in DIGITS:
            break
        num += ch
    return (tail, num) if tail and num else None


def _split_run(error: str, hides: list[str]) -> dict:
    lines = error.replace("\r\n", "\n").split("\n") if error else []
    visible, hidden, files = [], 0, []
    for ln in lines:
        fl = file_line(ln)
        if fl:
            files.append(fl)
        if any(h in ln for h in hides):
            hidden += 1
        else:
            visible.append(ln)
    return {"lines": len(lines), "visible": "\n".join(visible), "hidden": hidden, "files": files}


def tie(stmts: list[dict], runs: list[dict], stages: list[dict], hides: list[dict], *,
        min_const: int, failed_status: str, cut: int | None = None) -> dict:
    """4 表を結ぶ。min_const(文字列定数の下限の字数)と failed_status(失敗を表す状態の字)は呼び出し側が渡す。"""
    if not isinstance(min_const, int) or min_const < 1:
        raise ValueError("min_const は 1 以上の整数で渡す(既定値は持たない)")
    boxes: dict[str, list] = {b: [] for b in BOXES}

    # 登録表 2 つ
    stage_of: dict[str, str] = {}
    for r in stages:
        if not r["source"].strip():
            boxes[BOXES[0]].append({"表": "段の登録", "行": r["file"]})
        elif r["file"] not in stage_of:
            stage_of[r["file"]] = r["stage"]
    hide_texts: list[str] = []
    for r in hides:
        if not r["source"].strip():
            boxes[BOXES[0]].append({"表": "伏せる字の登録", "行": "(字は写さない)"})
        elif r["text"] == "":
            boxes[BOXES[3]].append({"表": "伏せる字の登録", "行": "(空)"})
        elif r["text"] not in hide_texts:
            hide_texts.append(r["text"])

    # 回の台帳
    id_count: dict[str, int] = {}
    for r in runs:
        id_count[r["run_id"]] = id_count.get(r["run_id"], 0) + 1
    used_runs: list[dict] = []
    for r in runs:
        if not r["source"].strip():
            boxes[BOXES[0]].append({"表": "回の台帳", "行": r["run_id"]})
        elif id_count[r["run_id"]] > 1:
            boxes[BOXES[1]].append({"表": "回の台帳", "行": r["run_id"]})
        else:
            used_runs.append({**r, **_split_run(r["error"], hide_texts)})
            if cut is not None and len(r["error"]) == cut:
                boxes[BOXES[5]].append({"表": "回の台帳", "行": r["run_id"]})

    # 止める文の表
    key_count: dict[tuple, int] = {}
    for s in stmts:
        k = (s["file"], s["line"], s["kind"])
        key_count[k] = key_count.get(k, 0) + 1
    used: list[dict] = []
    for s in stmts:
        where = {"表": "止める文", "行": f'{s["file"]} L{s["line"]} {s["kind"]}'}
        if not s["source"].strip():
            boxes[BOXES[0]].append(where)
        elif s["text"] == "":
            boxes[BOXES[3]].append(where)
        elif key_count[(s["file"], s["line"], s["kind"])] > 1:
            boxes[BOXES[2]].append(where)
        elif any(h in s["text"] or s["text"] in h for h in hide_texts):
            boxes[BOXES[4]].append(where)
        else:
            used.append(s)
    boxed_stmts = len(stmts) - len(used)

    # 当てる(literal の部分一致だけ)
    out_stmts: list[dict] = []
    per_run: dict[str, list[tuple[int, str]]] = {r["run_id"]: [] for r in used_runs}
    for i, s in enumerate(used):
        text_runs, file_runs, const_runs, rec_lines, hit_consts = [], [], [], {}, []
        marks: list[str] = []
        for r in used_runs:
            vis = r["visible"]
            if not vis:
                continue
            if s["text"] in vis:
                text_runs.append(r["run_id"])
                per_run[r["run_id"]].append((i, s["text"]))
                nums = [n for (tail, n) in r["files"] if tail == s["file"]]
                if nums:
                    file_runs.append(r["run_id"])
                    rec_lines[r["run_id"]] = nums
                continue
            got = [c for c in s["consts"] if len(c) >= min_const and c in vis]
            if got:
                const_runs.append(r["run_id"])
                for c in got:
                    per_run[r["run_id"]].append((i, c))
                    if c not in hit_consts:
                        hit_consts.append(c)
        if file_runs:
            cat = CATS[0]
        elif text_runs:
            cat = CATS[1]
        elif const_runs:
            cat = CATS[2]
        else:
            cat = CATS[3]
        if any(s["line"] not in nums for nums in rec_lines.values()):
            marks.append(MARKS[0])
        hit_ids = text_runs + const_runs
        status_of = {r["run_id"]: r["status"] for r in used_runs}
        if any(status_of[rid] != failed_status for rid in hit_ids):
            marks.append(MARKS[2])
        if s["file"] not in stage_of:
            marks.append(MARKS[3])
        out_stmts.append({"file": s["file"], "line": s["line"], "kind": s["kind"],
                          "stage": stage_of.get(s["file"], ""), "func": s["func"], "text": s["text"],
                          "字で当たった回": text_runs, "ファイル名でも当たった回": file_runs,
                          "文字列定数で当たった回": const_runs, "当たった文字列定数": hit_consts,
                          "記録の行番号": rec_lines, "区分": cat, "印": marks, "source": s["source"]})
    for rid, hits in per_run.items():
        for (i, x) in hits:
            if any(j != i and (x in y or y in x) for (j, y) in hits):
                if MARKS[1] not in out_stmts[i]["印"]:
                    out_stmts[i]["印"].append(MARKS[1])
    for o in out_stmts:
        o["印"] = [m for m in MARKS if m in o["印"]]

    # 出力 2: ファイル × 種類 × 区分
    kinds = [k for k in ("assert", "raise")] + sorted({o["kind"] for o in out_stmts} - {"assert", "raise"})
    grid: list[dict] = []
    for o in out_stmts:
        row = next((g for g in grid if g["file"] == o["file"]), None)
        if row is None:
            row = {"file": o["file"], "stage": o["stage"],
                   "本数": {k: {c: 0 for c in CATS} for k in kinds}, "計": 0}
            grid.append(row)
        row["本数"][o["kind"]][o["区分"]] += 1
        row["計"] += 1
    total = {k: {c: sum(g["本数"][k][c] for g in grid) for c in CATS} for k in kinds}
    cat_total = {c: sum(total[k][c] for k in kinds) for c in CATS}
    traced = len(out_stmts) - cat_total[CATS[3]]

    # 出力 3: 回 1 本 1 行
    out_runs = []
    for r in used_runs:
        hit = sorted({i for (i, _) in per_run[r["run_id"]]})
        text_files = {out_stmts[i]["file"] for i in hit if r["run_id"] in out_stmts[i]["字で当たった回"]}
        out_runs.append({"run_id": r["run_id"], "status": r["status"], "エラーの字の行数": r["lines"],
                         "当たった文の本数": len(hit),
                         "どの文にも当たらなかった File の行の本数":
                             sum(1 for (tail, _) in r["files"] if tail not in text_files),
                         "伏せた行の本数": r["hidden"], "source": r["source"]})

    # 検算 3 本
    hit_stmt_side = sum(len(o["字で当たった回"]) + len(o["文字列定数で当たった回"]) for o in out_stmts)
    hit_run_side = sum(r["当たった文の本数"] for r in out_runs)
    grid_sum = sum(g["計"] for g in grid)
    checks = {
        "止める文の本数 = 区分の合計 + 別枠に回った文":
            {"式": f"{sum(cat_total.values())} + {boxed_stmts} = {len(stmts)}",
             "ok": sum(cat_total.values()) + boxed_stmts == len(stmts)},
        "ファイル × 種類 × 区分の表の合計 = 文ごとの行数":
            {"式": f"{grid_sum} = {len(out_stmts)}", "ok": grid_sum == len(out_stmts)},
        "回ごとの当たった文の延べ本数 = 文ごとの当たった回の延べ数":
            {"式": f"{hit_run_side} = {hit_stmt_side}", "ok": hit_run_side == hit_stmt_side},
    }
    return {
        "入力": {"止める文の表の行数": len(stmts), "回の台帳の行数": len(runs),
                 "段の登録表の行数": len(stages), "伏せる字の登録表の行数": len(hides),
                 "文字列定数の下限の字数": min_const, "失敗を表す状態の字": failed_status,
                 "切り詰めの長さ": cut},
        "区分ごとの本数": cat_total,
        "記録に跡の在る文": f"{traced}/{len(out_stmts)}",
        "種類 × 区分": total,
        "印ごとの本数": {m: sum(1 for o in out_stmts if m in o["印"]) for m in MARKS},
        "別枠": {b: {"件数": len(v), "行": v} for b, v in boxes.items()},
        "別枠に回った文": boxed_stmts,
        "検算": checks,
        "文": out_stmts, "表": grid, "回": out_runs,
        "持たない経路": list(NOT_HELD),
    }


def fingerprint(result: dict) -> str:
    return hashlib.sha256(json.dumps(result, ensure_ascii=False, sort_keys=True,
                                     separators=(",", ":")).encode("utf-8")).hexdigest()


# ---------------------------------------------------------------- 出力
def _csv_text(header: list[str], rows: list[list]) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(header)
    w.writerows(rows)
    return buf.getvalue()


def render(result: dict) -> dict[str, str]:
    """出力 1〜3 の csv と、全部を入れた json を文字列で返す(ファイル名 → 中身)。"""
    kinds = list(result["種類 × 区分"].keys())
    short = [c[:3] for c in CATS]
    j = lambda v: json.dumps(v, ensure_ascii=False)  # noqa: E731
    one = _csv_text(
        ["file", "line", "kind", "stage", "func", "text", "字で当たった回", "ファイル名でも当たった回",
         "文字列定数で当たった回", "記録の行番号", "区分", "印", "source"],
        [[o["file"], o["line"], o["kind"], o["stage"], o["func"], o["text"], " ".join(o["字で当たった回"]),
          " ".join(o["ファイル名でも当たった回"]), " ".join(o["文字列定数で当たった回"]),
          j(o["記録の行番号"]) if o["記録の行番号"] else "", o["区分"], " / ".join(o["印"]), o["source"]]
         for o in result["文"]])
    head = ["file", "stage"] + [f"{k} {s}" for k in kinds for s in short] + ["計"]
    body = [[g["file"], g["stage"]] + [g["本数"][k][c] for k in kinds for c in CATS] + [g["計"]]
            for g in result["表"]]
    body.append(["合計", ""] + [result["種類 × 区分"][k][c] for k in kinds for c in CATS]
                + [sum(g["計"] for g in result["表"])])
    two = _csv_text(head, body)
    three = _csv_text(
        ["run_id", "status", "エラーの字の行数", "当たった文の本数",
         "どの文にも当たらなかった File の行の本数", "伏せた行の本数", "source"],
        [[r["run_id"], r["status"], r["エラーの字の行数"], r["当たった文の本数"],
          r["どの文にも当たらなかった File の行の本数"], r["伏せた行の本数"], r["source"]] for r in result["回"]])
    return {"bun.csv": one, "hyou.csv": two, "kai.csv": three,
            "kekka.json": json.dumps(result, ensure_ascii=False, indent=1, sort_keys=True) + "\n"}


def sha_of(files: dict[str, str]) -> dict[str, str]:
    return {name: hashlib.sha256(body.encode("utf-8")).hexdigest() for name, body in files.items()}


def as_text(result: dict) -> str:
    out = []
    for o in result["文"]:
        if o["区分"] == CATS[3]:
            continue
        out.append(f'{o["file"]} L{o["line"]} {o["kind"]}  段 {o["stage"] or "(登録なし)"}  {o["区分"]}')
        out.append(f'    文の字 {o["text"]!r}')
        out.append(f'    字で当たった回 {o["字で当たった回"]}  ファイル名でも {o["ファイル名でも当たった回"]}'
                   f'  文字列定数で {o["文字列定数で当たった回"]}')
        if o["記録の行番号"]:
            out.append(f'    記録の行番号 {o["記録の行番号"]}  いまの行番号 {o["line"]}')
        if o["印"]:
            out.append(f'    印 {" / ".join(o["印"])}')
    return "\n".join(out)


# ---------------------------------------------------------------- verify
def verify(stmts: list[dict], runs: list[dict], stages: list[dict], hides: list[dict], **kw) -> dict:
    a = tie(stmts, runs, stages, hides, **kw)
    b = tie(stmts, runs, stages, hides, **kw)
    rev = tie(list(reversed(stmts)), runs, stages, hides, **kw)
    names = list(a["検算"].keys())
    checks = {f"検算 {i + 1}: {n}": a["検算"][n]["ok"] for i, n in enumerate(names)}
    checks["2 回走らせて出力の指紋が同じ"] = sha_of(render(a)) == sha_of(render(b))
    checks["止める文の表の行順を逆にしても区分ごとの本数が同じ"] = (
        rev["区分ごとの本数"] == a["区分ごとの本数"] and rev["種類 × 区分"] == a["種類 × 区分"])
    return {"ok": all(checks.values()), "確かめたこと": checks, "指紋": fingerprint(a)}


# ---------------------------------------------------------------- CLI
def _load(a: argparse.Namespace) -> tuple:
    return (read_stmts(a.stmts), read_runs(a.runs, a.label), read_stages(a.stages), read_hides(a.hides))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="止める文の表と実行の記録を、文の字とファイル名で結んで並べる")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sc = sub.add_parser("scan", help=".py を字として読み、assert と raise の節を表にする")
    sc.add_argument("files", nargs="+")
    sc.add_argument("-o", "--out", required=True)
    for name in ("tie", "verify"):
        p = sub.add_parser(name)
        p.add_argument("stmts")
        p.add_argument("runs")
        p.add_argument("stages")
        p.add_argument("hides")
        p.add_argument("--min-const", type=int, required=True, help="当てに使う文字列定数の下限の字数")
        p.add_argument("--failed-status", required=True, help="失敗を表す状態の字(literal)")
        p.add_argument("--cut", type=int, default=None, help="記録が切り詰められる長さ(在れば)")
        p.add_argument("--label", default="", help="回の台帳が jsonl のときの出典の名前")
        if name == "tie":
            p.add_argument("--out", default=None, help="出力 4 ファイルを書くフォルダ")
            p.add_argument("--text", action="store_true")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "scan":
            rows = scan_files(a.files)
            write_stmts(rows, a.out)
            by = {}
            for r in rows:
                by.setdefault(r["file"], {"assert": 0, "raise": 0})[r["kind"]] += 1
            print(json.dumps({"止める文の本数": len(rows),
                              "assert": sum(v["assert"] for v in by.values()),
                              "raise": sum(v["raise"] for v in by.values()), "ファイルごと": by},
                             ensure_ascii=False, indent=1))
            return 0
        tables = _load(a)
        kw = {"min_const": a.min_const, "failed_status": a.failed_status, "cut": a.cut}
        if a.cmd == "verify":
            v = verify(*tables, **kw)
            print(json.dumps(v, ensure_ascii=False, indent=1))
            return 0 if v["ok"] else 3
        result = tie(*tables, **kw)
        files = render(result)
        if a.out:
            out = Path(a.out)
            out.mkdir(parents=True, exist_ok=True)
            for name, body in files.items():
                (out / name).write_text(body, encoding="utf-8", newline="")
        if a.text:
            print(as_text(result))
        else:
            head = {k: result[k] for k in ("入力", "区分ごとの本数", "記録に跡の在る文", "種類 × 区分",
                                           "印ごとの本数", "別枠に回った文")}
            head["別枠"] = {b: v["件数"] for b, v in result["別枠"].items()}
            head["検算"] = {n: c["式"] + (" ok" if c["ok"] else " NG") for n, c in result["検算"].items()}
            head["表"] = [[g["file"], g["stage"]] + [sum(g["本数"][k].values()) for k in g["本数"]]
                          for g in result["表"]]
            head["回"] = result["回"]
            head["sha256"] = sha_of(files)
            print(json.dumps(head, ensure_ascii=False, indent=1))
        return 0 if all(c["ok"] for c in result["検算"].values()) else 3
    except (ValueError, OSError, SyntaxError, json.JSONDecodeError) as ex:
        print(f"止まった: {ex}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
