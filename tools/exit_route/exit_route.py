# -*- coding: utf-8 -*-
"""exit_route — 例外の投げ場所を、落ちる受け止めと終了コードの番号ごとに並べる。

Python のファイルを ast.parse で字として読むだけ。import しない・実行しない・呼び出しの経路を辿らない。
例外の文言の意味は読まない。どの番号が正しいかは言わない。コードを直す案は出さない。

  python exit_route.py scan   --files a.py b.py --out DIR
  python exit_route.py route  --files a.py b.py --hier hier.csv --docs docs.csv --out DIR [--selftest b.py::main]
  python exit_route.py verify --files a.py b.py --hier hier.csv --docs docs.csv [--selftest b.py::main]

終了コード(この道具自身): 0 = 正常 / 2 = 入力の表が読めない / 3 = verify に落ちた
"""
from __future__ import annotations

import argparse
import ast
import csv
import hashlib
import io
import json
import re
import sys
from pathlib import Path

CATS = ["(A) 文書の字に文言の語が出る", "(B) 文書の字に文言の語が出ない", "(C) 受け止めの外で 1", "(D) SystemExit を直に投げる"]
MARKS = ["自己試験の関数の中", "受け止めの try の行範囲の外(別のファイルを含む)", "登録表に無い例外の名前", "文書にその番号の行が無い"]
BOXES = ["構文として読めないファイル", "raise の後ろが名前でない", "素の except:", "受ける名前が登録表に無い"]
UNCAUGHT = 1          # Python が未処理の例外で返す番号
UNCAUGHT_NOTE = "受け止めの外: Python は未処理の例外で終了コード 1 を返す(道具が決めた番号ではない)"
ROW_UNREG = "未登録"
ROW_NONE = "番号なし"
SPLIT = re.compile(r"[・/、,，()（）\s]+")
TEST_NAME = re.compile(r"^(_self_test|test)")


# ---------- 拾う ----------
def _text(node) -> str:
    """文言を字として組む。f 文字列の差し込みは {式} の字のまま残す。"""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.JoinedStr):
        out = []
        for v in node.values:
            if isinstance(v, ast.Constant):
                out.append(str(v.value))
            elif isinstance(v, ast.FormattedValue):
                out.append("{" + ast.unparse(v.value) + "}")
        return "".join(out)
    return "" if node is None else ast.unparse(node)


def _name_of(node) -> str | None:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    return None


def _int_const(node) -> int | None:
    if isinstance(node, ast.Constant) and type(node.value) is int:
        return node.value
    return None


def _handler_number(h: ast.ExceptHandler):
    """受け止めの本体から最初の return N / sys.exit(N) と、辞書の "code" の字を拾う。"""
    num, code = None, ""
    for n in (x for stmt in h.body for x in ast.walk(stmt)):
        if num is None and isinstance(n, ast.Return):
            num = _int_const(n.value)
        if num is None and isinstance(n, ast.Call) and _name_of(n.func) == "exit" and n.args:
            num = _int_const(n.args[0])
        if not code and isinstance(n, ast.Dict):
            for k, v in zip(n.keys, n.values):
                if isinstance(k, ast.Constant) and k.value == "code" and isinstance(v, ast.Constant):
                    code = str(v.value)
    return num, code


def _is_main_guard(node) -> bool:
    return (isinstance(node, ast.If) and isinstance(node.test, ast.Compare)
            and isinstance(node.test.left, ast.Name) and node.test.left.id == "__name__")


def scan_file(name: str, src: str, selftest: set[str]):
    """1 ファイルから投げ場所・受け止め・別枠を拾う。"""
    raises, handlers, boxes = [], [], []
    try:
        tree = ast.parse(src)
    except SyntaxError as e:
        boxes.append({"box": BOXES[0], "file": name, "line": str(e.lineno or 0), "text": str(e.msg)})
        return raises, handlers, boxes
    as_names = {h.name for h in ast.walk(tree) if isinstance(h, ast.ExceptHandler) and h.name}

    def walk(node, func, in_test, tries):
        for child in ast.iter_child_nodes(node):
            f, t, tr = func, in_test, tries
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                f = child.name
                t = in_test or bool(TEST_NAME.match(child.name)) or f"{name}::{child.name}" in selftest
            if _is_main_guard(child):
                t = True
            if isinstance(child, ast.Raise):
                exc = child.exc
                nm = None
                if isinstance(exc, ast.Call):
                    nm = _name_of(exc.func)
                    msg = _text(exc.args[0]) if exc.args else ""
                elif isinstance(exc, (ast.Name, ast.Attribute)):
                    nm = _name_of(exc)
                    if isinstance(exc, ast.Name) and (nm in as_names or not nm[:1].isupper()):
                        nm = None
                    msg = ""
                if nm is None:
                    boxes.append({"box": BOXES[1], "file": name, "line": str(child.lineno),
                                  "text": ast.unparse(child)[:60]})
                else:
                    raises.append({"file": name, "line": child.lineno, "exc": nm, "msg": msg[:40],
                                   "func": f, "selftest": t, "tries": list(tr)})
            if isinstance(child, ast.Try):
                body_end = max(s.end_lineno for s in child.body)
                span = (child.lineno, body_end)
                for h in child.handlers:
                    names = []
                    if h.type is None:
                        boxes.append({"box": BOXES[2], "file": name, "line": str(h.lineno), "text": "except:"})
                    elif isinstance(h.type, ast.Tuple):
                        names = [_name_of(e) or ast.unparse(e) for e in h.type.elts]
                    else:
                        names = [_name_of(h.type) or ast.unparse(h.type)]
                    num, code = _handler_number(h)
                    handlers.append({"file": name, "line": h.lineno, "names": names, "number": num, "code": code,
                                     "try_from": span[0], "try_to": span[1]})
                # try の本体だけが、その try の受け止めの内側
                for s in child.body:
                    walk_one(s, f, t, tr + [(span[0], span[1])])
                for s in child.handlers + child.orelse + child.finalbody:
                    walk_one(s, f, t, tr)
                continue
            walk(child, f, t, tr)

    def walk_one(stmt, func, in_test, tries):
        holder = ast.Module(body=[stmt], type_ignores=[])
        walk(holder, func, in_test, tries)

    walk(tree, "<module>", False, [])
    return raises, handlers, boxes


def scan(files: list[tuple[str, str]], selftest: set[str] | None = None):
    selftest = selftest or set()
    R, H, B = [], [], []
    for name, src in files:
        r, h, b = scan_file(name, src, selftest)
        R += r; H += h; B += b
    R.sort(key=lambda x: (x["file"], x["line"]))
    H.sort(key=lambda x: (x["file"], x["line"]))
    B.sort(key=lambda x: (x["file"], int(x["line"]), x["box"]))
    return R, H, B


# ---------- 登録表 ----------
def load_hier(rows: list[dict]) -> dict[str, str]:
    """例外の名前 → 親の名前。親が空なら根。"""
    return {r["name"].strip(): (r.get("parent") or "").strip() for r in rows if (r.get("name") or "").strip()}


def ancestors(name: str, hier: dict[str, str]) -> list[str] | None:
    """自分を含めて親を辿る。登録表に無ければ None。"""
    if name not in hier:
        return None
    out, seen = [], set()
    while name and name not in seen:
        out.append(name); seen.add(name)
        name = hier.get(name, "")
    return out


def doc_terms(text: str) -> list[str]:
    """文書の字を区切りで割った語(2 字以上、数字だけの語は除く)。"""
    return [t for t in SPLIT.split(text) if len(t) >= 2 and not t.isdigit()]


# ---------- 当てる ----------
def count_raise_nodes(files) -> int:
    """検算用: 読めるファイルの Raise の節を ast.walk で数え直す(拾う側の walk とは別の数え方)。"""
    n = 0
    for _, src in files:
        try:
            n += sum(1 for x in ast.walk(ast.parse(src)) if isinstance(x, ast.Raise))
        except SyntaxError:
            pass
    return n


def route(raises, handlers, boxes, hier, docs, n_raise_stmts=None):
    boxes = [dict(b) for b in boxes]
    numbered = [h for h in handlers if h["number"] is not None]
    for h in handlers:
        for n in h["names"]:
            if n not in hier:
                boxes.append({"box": BOXES[3], "file": h["file"], "line": str(h["line"]), "text": n})
    doc_nums = {}
    for d in docs:
        doc_nums.setdefault(int(d["number"]), []).append(d)
    out = []
    for r in raises:
        chain = ancestors(r["exc"], hier)
        marks = []
        if r["selftest"]:
            marks.append(MARKS[0])
        if chain is None:
            marks.append(MARKS[2])
            chain = [r["exc"]]
        hit = None
        if r["exc"] != "SystemExit":
            # 同じファイルで投げ場所を囲む try の受け止めが先(内側から)。無ければ受け止めの表の上から
            inner = [h for h in numbered if h["file"] == r["file"]
                     and any(h["try_from"] == a and h["try_to"] == b for a, b in r["tries"])]
            inner.sort(key=lambda h: (-h["try_from"], h["line"]))
            for pool in (inner, numbered):
                for h in pool:
                    if any(n in chain for n in h["names"]):
                        hit = h; break
                if hit:
                    break
        if r["exc"] == "SystemExit":
            cat, num, code, where = CATS[3], None, "", ""
        elif hit is None:
            cat, num, code, where = CATS[2], UNCAUGHT, "", "受け止めの外"
        else:
            num, code = hit["number"], hit["code"]
            where = f"{hit['file']}:{hit['line']}"
            if not (hit["file"] == r["file"] and r["line"] >= hit["try_from"] and r["line"] <= hit["try_to"]):
                marks.append(MARKS[1])
            terms = [t for d in doc_nums.get(num, []) for t in doc_terms(d["text"])]
            cat = CATS[0] if any(t in r["msg"] for t in terms) else CATS[1]
        if num is not None and num not in doc_nums:
            marks.append(MARKS[3])
        out.append({"file": r["file"], "line": r["line"], "exc": r["exc"], "msg": r["msg"], "func": r["func"],
                    "handler": where, "number": num, "code": code, "cat": cat, "marks": marks})
    out.sort(key=lambda x: (x["file"], x["line"]))
    boxes.sort(key=lambda x: (x["file"], int(x["line"]), x["box"]))

    # 出力 2: 番号 × 区分
    rows = sorted(doc_nums) + [ROW_UNREG, ROW_NONE]
    grid = {str(k): {c: 0 for c in CATS} for k in rows}
    for o in out:
        k = ROW_NONE if o["number"] is None else (str(o["number"]) if o["number"] in doc_nums else ROW_UNREG)
        grid[k][o["cat"]] += 1
    col_tot = {c: sum(grid[k][c] for k in grid) for c in CATS}
    row_tot = {k: sum(grid[k].values()) for k in grid}
    total = sum(row_tot.values())

    # 出力 3: 番号ごとの文書の字と、落ちる例外の名前・受け止め
    nums = sorted(set(doc_nums) | {o["number"] for o in out if o["number"] is not None}
                  | {h["number"] for h in numbered})
    side = []
    for n in nums:
        side.append({"number": n,
                     "doc": [{"text": d["text"], "source": d["source"]} for d in doc_nums.get(n, [])],
                     "excs": sorted({o["exc"] for o in out if o["number"] == n}),
                     "sites": [f"{o['file']}:{o['line']}" for o in out if o["number"] == n],
                     "handlers": [f"{h['file']}:{h['line']}" for h in numbered if h["number"] == n]})

    n_box_raise = sum(1 for b in boxes if b["box"] == BOXES[1])
    n_all = len(raises) + n_box_raise if n_raise_stmts is None else n_raise_stmts
    checks = {
        "投げ場所の数 = 区分の合計 + 別枠に回った raise": {
            "式": f"{n_all} = {sum(col_tot.values())} + {n_box_raise}",
            "ok": n_all == sum(col_tot.values()) + n_box_raise},
        "出力 2 の合計 = 出力 1 の行数": {"式": f"{total} = {len(out)}", "ok": total == len(out)},
        "番号を返す受け止めの数 = 出力 3 に現れた受け止めの合計": {
            "式": f"{len(numbered)} = {sum(len(s['handlers']) for s in side)}",
            "ok": len(numbered) == sum(len(s["handlers"]) for s in side)},
    }
    return {"出力 1": out, "出力 2": {"rows": rows, "grid": grid, "row_total": row_tot, "col_total": col_tot,
                                    "total": total},
            "出力 3": side, "別枠": boxes,
            "別枠の件数": {b: sum(1 for x in boxes if x["box"] == b) for b in BOXES},
            "受け止め": {"番号を返す": len(numbered), "番号を返さない": len(handlers) - len(numbered)},
            "検算": checks, "注": [UNCAUGHT_NOTE]}


# ---------- 出力 ----------
COLS = ["file", "line", "exc", "msg", "func", "handler", "number", "code", "cat", "marks"]


def to_csv(res) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(COLS)
    for o in res["出力 1"]:
        w.writerow([o["file"], o["line"], o["exc"], o["msg"], o["func"], o["handler"],
                    "" if o["number"] is None else o["number"], o["code"], o["cat"], " / ".join(o["marks"])])
    return buf.getvalue()


def to_json(res) -> str:
    return json.dumps(res, ensure_ascii=False, indent=1, sort_keys=True)


def sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def read_csv(path: Path) -> list[dict]:
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def read_files(paths: list[str]) -> list[tuple[str, str]]:
    return [(Path(p).name, Path(p).read_text(encoding="utf-8-sig")) for p in paths]


def run(files, hier_rows, doc_rows, selftest=None):
    R, H, B = scan(files, set(selftest or []))
    return route(R, H, B, load_hier(hier_rows), doc_rows, count_raise_nodes(files))


def verify(files, hier_rows, doc_rows, selftest=None):
    a = run(files, hier_rows, doc_rows, selftest)
    b = run(files, hier_rows, doc_rows, selftest)
    c = run(list(reversed(files)), hier_rows, doc_rows, selftest)
    out = {k: v["ok"] for k, v in a["検算"].items()}
    out["2 回走らせて同じ指紋"] = sha(to_csv(a)) == sha(to_csv(b)) and sha(to_json(a)) == sha(to_json(b))
    out["ファイルの順を入れ替えても出力 1 が同じ"] = a["出力 1"] == c["出力 1"]
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cmd", choices=["scan", "route", "verify"])
    ap.add_argument("--files", nargs="+", required=True)
    ap.add_argument("--hier")
    ap.add_argument("--docs")
    ap.add_argument("--selftest", nargs="*", default=[], help="自己試験として扱う関数(ファイル名::関数名)")
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    files = read_files(a.files)
    if a.cmd == "scan":
        R, H, B = scan(files, set(a.selftest))
        print(json.dumps({"投げ場所": len(R), "受け止め": len(H), "別枠": len(B)}, ensure_ascii=False))
        if a.out:
            Path(a.out).mkdir(parents=True, exist_ok=True)
            Path(a.out, "scan.json").write_text(json.dumps({"raises": R, "handlers": H, "boxes": B},
                                                           ensure_ascii=False, indent=1), encoding="utf-8")
        return 0
    if not (a.hier and a.docs):
        print("--hier と --docs が要る", file=sys.stderr)
        return 2
    try:
        hier, docs = read_csv(Path(a.hier)), read_csv(Path(a.docs))
        for d in docs:
            int(d["number"]); d["text"]; d["source"]
    except (OSError, KeyError, ValueError) as e:
        print(f"入力の表が読めない: {e}", file=sys.stderr)
        return 2
    if a.cmd == "verify":
        v = verify(files, hier, docs, a.selftest)
        print(json.dumps(v, ensure_ascii=False, indent=1))
        return 0 if all(v.values()) else 3
    res = run(files, hier, docs, a.selftest)
    c, j = to_csv(res), to_json(res)
    if a.out:
        Path(a.out).mkdir(parents=True, exist_ok=True)
        Path(a.out, "routes.csv").write_text(c, encoding="utf-8")
        Path(a.out, "routes.json").write_text(j, encoding="utf-8")
    print(json.dumps({"出力 2": res["出力 2"], "別枠の件数": res["別枠の件数"], "受け止め": res["受け止め"],
                      "検算": res["検算"], "sha256": {"routes.csv": sha(c), "routes.json": sha(j)}},
                     ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
