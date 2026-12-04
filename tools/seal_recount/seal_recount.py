"""seal_recount — 記録に書かれた指紋と、置き場のファイルから取り直した指紋を、記録の側と置き場の側の両方から並べる。

入力は人が起こした 3 表(記録の表 / 置き場の登録表 / 読み方の登録表)。どの行にも出典の欄が要る。
この道具は、ファイルをバイト列として読んで sha256 を取るだけで、中身を解釈しない・JSON の中から指紋を自分で探さない・
置き場に何も書かない・どちらが正しいかを返さない・直し方を返さない・ネットワークを使わない・今日の日付を読まない。
開くのは、引数で渡された表、置き場のファイル(バイト列として読むだけ)、検算 5 のための自分自身のソースだけ。

区分:
  A 記録に在り、取り直した字と同じ
  B 記録に在り、取り直した字と違う
  C 記録に在るが、当てるファイルが置き場に無い
  D 置き場に在るが、どの記録にも指紋が無い
印:
  頭だけの一致           記録の字が 64 文字に足りず、取り直した字の頭と同じ
  同じ字が 2 つ以上のファイル  記録の字が当たるファイルが、置き場に 2 本以上在る

終了コード: 0 = どの読み方でも全部の行が A で、印も、当て先を持たない記録も、別枠も無い /
            3 = それ以外(並んだものを人が読む)/ 2 = 表が読めない / 4 = 検算が合わない
"""
from __future__ import annotations

import argparse
import ast
import csv
import hashlib
import json
import sys
from pathlib import Path

KINDS = ("最後の回の入力", "最後の回の出力", "履歴", "行の欄", "文書の字", "抽出の控え")
YES, NO = "はい", "いいえ"
MARK_HEAD = "頭だけの一致"
MARK_MANY = "同じ字が 2 つ以上のファイル"
HEX = set("0123456789abcdefABCDEF")
FULL = 64

RECORD_COLS = ("記録のid", "記録の在り所", "置き場", "ファイル", "指紋の字", "記録の種類", "出典")
PLACE_COLS = ("置き場", "ディレクトリ", "下の階層を辿る", "数えない名前", "出典")
READING_COLS = ("読み方のid", "頭の一致で当てる", "英字の大小を寄せる", "名前の無い記録を全ファイルに当てる", "出典")
SCAN_COLS = ("置き場", "ファイル", "取り直した字", "出典")

FORBIDDEN_NAMES = ("eval", "exec", "compile", "urllib", "socket", "http", "subprocess", "importlib", "runpy",
                   "__import__", "datetime", "time", "re", "os", "shutil")
FORBIDDEN_ATTRS = ("now", "today", "write_text", "write_bytes", "unlink", "mkdir", "rename", "touch",
                   "rmdir", "st_mtime", "st_ctime", "st_atime", "environ", "getenv")
READ_MODES = ("r", "rb")


class TableError(Exception):
    """表が読めない(列が足りない・ファイルが無い・はい / いいえ 以外の字)。"""


def read_table(path: str, cols: tuple[str, ...]) -> list[dict[str, str]]:
    try:
        with open(path, "r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            head = reader.fieldnames or []
            lack = [c for c in cols if c not in head]
            if lack:
                raise TableError(f"{path}: 列が足りない {lack}")
            return [{c: (row.get(c) or "") for c in cols} for row in reader]
    except OSError as e:
        raise TableError(f"{path}: 開けない({e.__class__.__name__})") from e


def yes_no(value: str, where: str) -> bool:
    if value not in (YES, NO):
        raise TableError(f"{where}: 「{YES}」か「{NO}」で書く(いま「{value}」)")
    return value == YES


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            block = f.read(1 << 20)
            if not block:
                break
            h.update(block)
    return h.hexdigest()


# ------------------------------------------------------------------ 置き場を取り直す
def scan(places: list[dict[str, str]], root: str = "") -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    """置き場の登録表のとおりにファイルを数え、バイト列から sha256 を取り直す。返すのは(取り直した行, 別枠)。
    ディレクトリの道が相対なら root の下として読む。"""
    side: list[dict[str, str]] = []
    rows: list[dict[str, str]] = []
    seen: dict[str, str] = {}
    names = [p["置き場"] for p in places]
    for dup in sorted({n for n in names if names.count(n) > 1}):
        raise TableError(f"置き場の登録表: 同じ置き場の名前が 2 行以上「{dup}」")
    for p in sorted(places, key=lambda x: x["置き場"]):
        name = p["置き場"]
        if not p["出典"].strip():
            side.append({"理由": "出典が空", "表": "置き場の登録表", "id": name, "補足": p["ディレクトリ"]})
            continue
        deep = yes_no(p["下の階層を辿る"], f"置き場の登録表 {name} 下の階層を辿る")
        skip = [s for s in p["数えない名前"].split(";") if s]
        base = Path(root) / p["ディレクトリ"] if root else Path(p["ディレクトリ"])
        try:
            if not base.is_dir():
                raise OSError("ディレクトリでない")
            found = base.rglob("*") if deep else base.iterdir()
            files = sorted((q for q in found if q.is_file()), key=lambda q: q.relative_to(base).as_posix())
        except OSError as e:
            side.append({"理由": "置き場の道が在らない・読めない", "表": "置き場の登録表", "id": name,
                         "補足": f"{p['ディレクトリ']}({e.__class__.__name__})"})
            continue
        for q in files:
            rel = q.relative_to(base).as_posix()
            if rel in skip or any(part in skip for part in rel.split("/")):
                continue
            key = str(q.resolve())
            if key in seen:
                side.append({"理由": "同じファイルが 2 つの置き場の登録に入る", "表": "置き場の登録表", "id": name,
                             "補足": f"{rel}(先に数えた置き場 {seen[key]})"})
                continue
            try:
                digest_ = sha256_of(q)
            except OSError as e:
                side.append({"理由": "置き場の道が在らない・読めない", "表": "置き場の登録表", "id": name,
                             "補足": f"{rel}({e.__class__.__name__})"})
                continue
            seen[key] = name
            rows.append({"置き場": name, "ファイル": rel, "取り直した字": digest_, "出典": p["出典"]})
    rows.sort(key=lambda x: (x["置き場"], x["ファイル"]))        # 並びは字の順(OS の名前の並べ方に寄らない)
    return rows, side


def scan_csv(rows: list[dict[str, str]]) -> str:
    out = [",".join(SCAN_COLS)]
    for r in sorted(rows, key=lambda x: (x["置き場"], x["ファイル"])):
        out.append(",".join('"' + r[c].replace('"', '""') + '"' if ("," in r[c] or '"' in r[c]) else r[c] for c in SCAN_COLS))
    return "\n".join(out)


# ------------------------------------------------------------------ 当てる
def _screen(records: list[dict[str, str]], readings: list[dict[str, str]]):
    side: list[dict[str, str]] = []
    ids = [r["記録のid"] for r in records]
    dup = {i for i in ids if ids.count(i) > 1} if len(set(ids)) != len(ids) else set()
    ok: list[dict[str, str]] = []
    for r in records:
        rid, word = r["記録のid"], r["指紋の字"]
        if rid in dup:
            side.append({"理由": "同じ記録の id が 2 行以上", "表": "記録の表", "id": rid, "補足": r["記録の在り所"]})
        elif not r["出典"].strip():
            side.append({"理由": "出典が空", "表": "記録の表", "id": rid, "補足": r["記録の在り所"]})
        elif r["記録の種類"] not in KINDS:
            side.append({"理由": "記録の種類が登録に無い名前", "表": "記録の表", "id": rid, "補足": r["記録の種類"]})
        elif not word or len(word) > FULL or any(ch not in HEX for ch in word):
            side.append({"理由": "指紋の字が 16 進の字でない・64 文字を超える", "表": "記録の表", "id": rid,
                         "補足": f"{len(word)} 文字"})
        else:
            ok.append(r)
    rd: list[dict] = []
    rids = [x["読み方のid"] for x in readings]
    for dupid in sorted({i for i in rids if rids.count(i) > 1}):
        raise TableError(f"読み方の登録表: 同じ読み方の id が 2 行以上「{dupid}」")
    for x in readings:
        if not x["出典"].strip():
            side.append({"理由": "出典が空", "表": "読み方の登録表", "id": x["読み方のid"], "補足": ""})
            continue
        rd.append({"id": x["読み方のid"],
                   "頭": yes_no(x["頭の一致で当てる"], f"読み方の登録表 {x['読み方のid']} 頭の一致で当てる"),
                   "大小": yes_no(x["英字の大小を寄せる"], f"読み方の登録表 {x['読み方のid']} 英字の大小を寄せる"),
                   "全": yes_no(x["名前の無い記録を全ファイルに当てる"], f"読み方の登録表 {x['読み方のid']} 名前の無い記録を全ファイルに当てる")})
    return ok, rd, side


def _same(word: str, taken: str, rd: dict) -> tuple[bool, bool]:
    """(同じか, 頭だけの一致か)。取り直した字は 64 文字の小文字。"""
    w = word.lower() if rd["大小"] else word
    if w == taken:
        return True, False
    if rd["頭"] and len(w) < FULL and taken.startswith(w):
        return True, True
    return False, False


def _one_reading(records, scanned, rd: dict) -> dict:
    by_place: dict[str, list[dict[str, str]]] = {}
    for s in scanned:
        by_place.setdefault(s["置き場"], []).append(s)
    rows: list[dict] = []
    rec_class: dict[str, str] = {}
    untargeted: list[str] = []
    for r in records:
        rid, word = r["記録のid"], r["指紋の字"]
        pool = by_place.get(r["置き場"], []) if r["置き場"] else scanned
        base = {"読み方": rd["id"], "記録のid": rid, "記録の種類": r["記録の種類"], "記録の字": word}
        if r["ファイル"]:
            hits = [s for s in pool if s["ファイル"] == r["ファイル"]]
            if not hits:
                rows.append({**base, "置き場": r["置き場"], "ファイル": r["ファイル"], "取り直した字": "", "区分": "C", "印": []})
                rec_class[rid] = "C"
                continue
            cls = "A"
            for s in hits:
                same, head = _same(word, s["取り直した字"], rd)
                rows.append({**base, "置き場": s["置き場"], "ファイル": s["ファイル"], "取り直した字": s["取り直した字"],
                             "区分": "A" if same else "B", "印": [MARK_HEAD] if head else []})
                if not same:
                    cls = "B"
            rec_class[rid] = cls
            continue
        if not rd["全"]:
            untargeted.append(rid)
            continue
        hits2 = []
        for s in pool:
            same, head = _same(word, s["取り直した字"], rd)
            if same:
                hits2.append((s, head))
        if not hits2:
            rows.append({**base, "置き場": r["置き場"], "ファイル": "", "取り直した字": "", "区分": "C", "印": []})
            rec_class[rid] = "C"
            continue
        for s, head in hits2:
            marks = ([MARK_HEAD] if head else []) + ([MARK_MANY] if len(hits2) > 1 else [])
            rows.append({**base, "置き場": s["置き場"], "ファイル": s["ファイル"], "取り直した字": s["取り直した字"],
                         "区分": "A", "印": marks})
        rec_class[rid] = "A"
    file_class: dict[tuple[str, str], str] = {}
    for s in scanned:
        key = (s["置き場"], s["ファイル"])
        mine = [x["区分"] for x in rows if (x["置き場"], x["ファイル"]) == key and x["取り直した字"]]
        file_class[key] = "B" if "B" in mine else ("A" if mine else "D")
        if not mine:
            rows.append({"読み方": rd["id"], "記録のid": "", "記録の種類": "", "記録の字": "", "置き場": s["置き場"],
                         "ファイル": s["ファイル"], "取り直した字": s["取り直した字"], "区分": "D", "印": []})
    rows.sort(key=lambda x: (x["置き場"], x["ファイル"], x["記録のid"]))

    def tally(values, keys):
        return {k: sum(1 for v in values if v == k) for k in keys}

    rec_side = tally(rec_class.values(), "ABC")
    place_side = tally(file_class.values(), "ABD")
    per_place = {}
    for (pl, _), c in sorted(file_class.items()):
        per_place.setdefault(pl, {"本数": 0, "A": 0, "B": 0, "D": 0})
        per_place[pl]["本数"] += 1
        per_place[pl][c] += 1
    kinds = []
    for k in KINDS:
        ks = [r for r in records if r["記録の種類"] == k]
        if not ks:
            continue
        ids = {r["記録のid"] for r in ks}
        files = {(x["置き場"], x["ファイル"]) for x in rows if x["記録のid"] in ids and x["取り直した字"]}
        kinds.append({"記録の種類": k, "記録": len(ks), **tally([rec_class[i] for i in ids if i in rec_class], "ABC"),
                      "当て先を持たない": sum(1 for i in ids if i in untargeted),
                      "行": sum(1 for x in rows if x["記録のid"] in ids), "当たったファイルの本数": len(files),
                      "字の通り": len({(r["指紋の字"].lower() if rd["大小"] else r["指紋の字"]) for r in ks})})
    return {"読み方": rd["id"], "当て方": {"頭の一致で当てる": rd["頭"], "英字の大小を寄せる": rd["大小"],
                                     "名前の無い記録を全ファイルに当てる": rd["全"]},
            "行": rows,
            "記録の側": {"記録": len(records), "当て先を持つ": len(rec_class), "当て先を持たない": len(untargeted), **rec_side},
            "置き場の側": {"ファイル": len(scanned), **place_side},
            "置き場ごと": per_place, "種類ごと": kinds, "当て先を持たない記録": sorted(untargeted),
            "印": {MARK_HEAD: sum(1 for x in rows if MARK_HEAD in x["印"]), MARK_MANY: sum(1 for x in rows if MARK_MANY in x["印"])}}


def judge(records: list[dict[str, str]], scanned: list[dict[str, str]], readings: list[dict[str, str]],
          side: list[dict[str, str]] | None = None) -> dict:
    """記録の表 × 取り直した行を、読み方ごとに当てて並べる。scanned は scan() か控えの表の行。"""
    ok, rd, side2 = _screen(records, readings)
    ok = sorted(ok, key=lambda r: r["記録のid"])
    scanned = sorted(({c: s[c] for c in SCAN_COLS} for s in scanned), key=lambda s: (s["置き場"], s["ファイル"]))
    all_side = sorted(list(side or []) + side2, key=lambda s: (s["理由"], s["表"], s["id"], s["補足"]))
    return {"読み方ごと": [_one_reading(ok, scanned, r) for r in sorted(rd, key=lambda x: x["id"])],
            "別枠": all_side,
            "件数": {"記録": len(ok), "ファイル": len(scanned), "読み方": len(rd), "別枠": len(all_side)}}


def digest(result: dict) -> str:
    return hashlib.sha256(json.dumps(result, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


# ------------------------------------------------------------------ 検算
def own_source_calls() -> list[str]:
    """道具自身のソースを木にして、持たせない経路の名前・参照と、読む以外の open を拾う。"""
    with open(__file__, "r", encoding="utf-8") as f:
        tree = ast.parse(f.read())
    found = []
    for n in ast.walk(tree):
        if isinstance(n, ast.Name) and n.id in FORBIDDEN_NAMES:
            found.append(n.id)
        elif isinstance(n, ast.Attribute) and n.attr in FORBIDDEN_ATTRS:
            found.append(n.attr)
        elif isinstance(n, ast.Import):
            found += [a.name for a in n.names if a.name.split(".")[0] in FORBIDDEN_NAMES]
        elif isinstance(n, ast.ImportFrom) and (n.module or "").split(".")[0] in FORBIDDEN_NAMES:
            found.append(n.module or "")
        elif isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "open":
            mode = n.args[1] if len(n.args) > 1 else next((k.value for k in n.keywords if k.arg == "mode"), None)
            if not (isinstance(mode, ast.Constant) and mode.value in READ_MODES):
                found.append("open(読む以外)")
        elif isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "open":
            found.append("open(属性)")
    return sorted(found)


def verify(records, scanned, readings, side=None) -> list[tuple[str, bool]]:
    base = judge(records, scanned, readings, side)
    checks = [("検算 1 二度走りの sha256 が同じ", digest(base) == digest(judge(records, scanned, readings, side))),
              ("検算 2 記録の表の行順を逆にしても同じ", digest(base) == digest(judge(list(reversed(records)), scanned, readings, side)))]
    c3 = True
    for b in base["読み方ごと"]:
        rs, ps = b["記録の側"], b["置き場の側"]
        c3 = c3 and rs["A"] + rs["B"] + rs["C"] == rs["当て先を持つ"] and rs["当て先を持つ"] + rs["当て先を持たない"] == rs["記録"]
        c3 = c3 and ps["A"] + ps["B"] + ps["D"] == ps["ファイル"] == sum(v["本数"] for v in b["置き場ごと"].values())
        c3 = c3 and sum(k["行"] for k in b["種類ごと"]) + sum(1 for x in b["行"] if x["区分"] == "D") == len(b["行"])
    checks.append(("検算 3 読み方ごとに、記録の側の A + B + C = 当て先を持つ記録、置き場の側の A + B + D = ファイルの本数、行と種類ごとの総数が同じ", c3))
    c4 = True
    for i, s in enumerate(scanned):
        key = (s["置き場"], s["ファイル"])
        other = hashlib.sha256((s["取り直した字"] + "\n").encode("ascii")).hexdigest()
        swapped = [dict(x, **{"取り直した字": other}) if j == i else x for j, x in enumerate(scanned)]
        got = judge(records, swapped, readings, side)
        for b0, b1 in zip(base["読み方ごと"], got["読み方ごと"]):
            def strip(rows, mine):
                return [(x["記録のid"], x["置き場"], x["ファイル"], x["区分"]) for x in rows
                        if ((x["置き場"], x["ファイル"]) == key) == mine and x["取り直した字"]]
            if strip(b0["行"], False) != strip(b1["行"], False):
                c4 = False          # ほかのファイルの行が動いた
            if any(c == "A" for *_, c in strip(b1["行"], True)):
                c4 = False          # 替えたファイルに A が残った
        if i >= 40:
            break                   # 先頭の 41 本まで(本数の多い置き場で検算が長くならないように)
    extra = scanned + [{"置き場": scanned[0]["置き場"] if scanned else "置き場", "ファイル": "\x00検算で足した 1 本",
                        "取り直した字": hashlib.sha256(b"seal_recount").hexdigest(), "出典": "検算"}]
    got = judge(records, extra, readings, side)
    for b0, b1 in zip(base["読み方ごと"], got["読み方ごと"]):
        d0 = sum(1 for x in b0["行"] if x["区分"] == "D")
        d1 = sum(1 for x in b1["行"] if x["区分"] == "D")
        c4 = c4 and d1 == d0 + 1 and len(b1["行"]) == len(b0["行"]) + 1
    checks.append(("検算 4 取り直した字を 1 本だけ別の字に替えると、そのファイルの行だけが A でなくなり、1 本足すと D が 1 行だけ増える", c4))
    checks.append(("検算 5 道具のソースで ネットワーク / 対象を走らせる / eval・exec / 今日の日付 / 更新日時 の呼び出しと参照、読む以外の open が 0",
                   own_source_calls() == []))
    return checks


# ------------------------------------------------------------------ 出す
def render(result: dict, full: bool = False) -> str:
    L = []
    for b in result["読み方ごと"]:
        how = " / ".join(f"{k} {YES if v else NO}" for k, v in b["当て方"].items())
        rs, ps = b["記録の側"], b["置き場の側"]
        L.append(f"■ 読み方 {b['読み方']} | {how} | 行 {len(b['行'])}")
        L.append(f"  記録の側  記録 {rs['記録']} | A {rs['A']} / B {rs['B']} / C {rs['C']} | 当て先を持たない {rs['当て先を持たない']}")
        L.append(f"  置き場の側 ファイル {ps['ファイル']} | A {ps['A']} / B {ps['B']} / D {ps['D']}")
        for pl, v in b["置き場ごと"].items():
            L.append(f"      置き場 {pl} | ファイル {v['本数']} | A {v['A']} / B {v['B']} / D {v['D']}")
        for k in b["種類ごと"]:
            L.append(f"      種類 {k['記録の種類']} | 記録 {k['記録']}(字 {k['字の通り']} 通り)| A {k['A']} / B {k['B']} / C {k['C']}"
                     f" | 当て先を持たない {k['当て先を持たない']} | 行 {k['行']} | 当たったファイル {k['当たったファイルの本数']}")
        L.append(f"  印 {MARK_HEAD} {b['印'][MARK_HEAD]} 行 / {MARK_MANY} {b['印'][MARK_MANY]} 行")
        shown = b["行"] if full else [x for x in b["行"] if x["区分"] != "A" or x["印"]]
        if not full:
            L.append(f"  行(区分 A で印の無い {len(b['行']) - len(shown)} 行は省いた。--full で全部)")
        for x in shown:
            line = (f"      {x['区分']} | {x['置き場'] or '(置き場の欄は空)'} | {x['ファイル'] or '(名前の無い記録)'}"
                    f" | 記録 {x['記録のid'] or '無し'}")
            if x["記録のid"]:
                line += f" | {x['記録の種類']} | 記録の字 {x['記録の字'][:12]}…" if len(x["記録の字"]) > 12 else f" | {x['記録の種類']} | 記録の字 {x['記録の字']}"
            if x["取り直した字"]:
                line += f" | 取り直した字 {x['取り直した字'][:12]}…"
            for m in x["印"]:
                line += f" | {m}"
            L.append(line)
    L.append(f"■ 別枠 {len(result['別枠'])} 件")
    for s in result["別枠"]:
        L.append(f"      {s['理由']} | {s['表']} {s['id']} | {s['補足']}")
    k = result["件数"]
    L.append(f"■ 使った記録 {k['記録']} / 取り直したファイル {k['ファイル']} / 読み方 {k['読み方']}")
    L.append("■ 持たせていないもの: 正しいファイル / 公表元のいまのファイルとの突き合わせ / 値の正しさ / 直し方 / 2 つの分母をまとめた率 / 今日の日付")
    return "\n".join(L)


def exit_code(result: dict) -> int:
    clean = not result["別枠"] and all(
        not b["当て先を持たない記録"] and all(x["区分"] == "A" and not x["印"] for x in b["行"]) for b in result["読み方ごと"])
    return 0 if clean else 3


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="記録の指紋と取り直した指紋を、2 つの側から並べる(並べるだけで、評価しない)")
    p.add_argument("--records", help="記録の表(CSV)")
    p.add_argument("--places", help="置き場の登録表(CSV)。置き場のファイルをバイト列で読んで sha256 を取り直す")
    p.add_argument("--scanned", help="取り直した字の控え(--list-scan の出力)。渡すと置き場を読まず、この表を使う")
    p.add_argument("--root", default="", help="置き場の登録表のディレクトリが相対の道のとき、その起点(無ければ、登録表の在るディレクトリ)")
    p.add_argument("--readings", help="読み方の登録表(CSV)")
    p.add_argument("--list-scan", action="store_true", help="置き場を取り直した字の一覧(CSV)だけを標準出力に出す")
    p.add_argument("--full", action="store_true", help="区分 A の行も全部出す")
    p.add_argument("--json", action="store_true", help="結果を JSON で出す")
    p.add_argument("--verify", action="store_true", help="検算 5 つを走らせる")
    a = p.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        side: list[dict[str, str]] = []
        if a.scanned:
            scanned = read_table(a.scanned, SCAN_COLS)
        elif a.places:
            scanned, side = scan(read_table(a.places, PLACE_COLS), a.root or str(Path(a.places).parent))
        else:
            raise TableError("--places か --scanned のどちらかが要る")
        if a.list_scan:
            print(scan_csv(scanned))
            for s in side:
                print(f"別枠: {s['理由']} | {s['id']} | {s['補足']}", file=sys.stderr)
            return 3 if side else 0
        if not a.records or not a.readings:
            raise TableError("--records と --readings が要る")
        records = read_table(a.records, RECORD_COLS)
        readings = read_table(a.readings, READING_COLS)
        result = judge(records, scanned, readings, side)
    except TableError as e:
        print(f"表が読めない: {e}", file=sys.stderr)
        return 2
    if a.json:
        print(json.dumps(result, ensure_ascii=False, indent=1))
    else:
        print(render(result, a.full))
        print(f"取り直した字の出どころ: {'控えの表' if a.scanned else '置き場のファイル(いま読んだバイト列)'}")
        print(f"sha256 {digest(result)}")
    if a.verify:
        bad = False
        for name, ok in verify(records, scanned, readings, side):
            print(f"{name}: {'合う' if ok else '合わない'}", file=sys.stderr if a.json else sys.stdout)
            bad = bad or not ok
        if bad:
            return 4
    return exit_code(result)


if __name__ == "__main__":
    raise SystemExit(main())
