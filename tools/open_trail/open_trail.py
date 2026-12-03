"""open_trail — 入口から「起動する・取り込む・開く」の辺を下の層へ辿り、入口 × ファイルの道を 1 行 1 件で並べる。

入力は人が起こした 3 表(記載の表 / 辺の表 / 入口の登録表)。どの行にも出典の欄が要る。
この道具は、対象のコードを取り込まない・走らせない・対象の字を自分で解析しない・節点のファイルを開かない・
条件を評価しない・どの読み方が正しいかを返さない・直し方を返さない・今日の日付を読まない。
開くのは引数で渡された 3 表と、検算 5 のための自分自身のソースだけ。

区分:
  A 記載(読み先 / 役の名前 / 守ると書いた)が在り、辿った先でも読むために開く
  B 記載に無いが、辿った先で読むために開く
  C 記載に在るが、その入口から辿った先に読むために開く辺が無い(道の無い行)
  D 読むために開く辺ではない(書く / 移す・写す / 名前だけ)
印:
  途中で書く     読む道の上の節点のどれかが、書くために開く辺を持つ
  名前だけで終わる 道の先が「名前だけ」の辺で終わる

終了コード: 0 = 全部の行が A か D で、印も別枠も無い / 3 = それ以外(並んだものを人が読む)/
            2 = 表が読めない / 4 = 検算が合わない
"""
from __future__ import annotations

import argparse
import ast
import csv
import hashlib
import json
import sys

TRAVERSE = ("起動する", "取り込む")
READ = "読むために開く"
WRITE = "書くために開く"
MOVE = "移す・写す"
NAME_ONLY = "名前だけ"
END = (READ, WRITE, MOVE, NAME_ONLY)
EDGE_KINDS = TRAVERSE + END
NOTE_KINDS = ("読み先", "書き先", "役の名前", "守ると書いた")
NOTE_READ_SIDE = ("読み先", "役の名前", "守ると書いた")
MARK_WRITE = "途中で書く"
MARK_NAME = "名前だけで終わる"

NOTE_COLS = ("記載のid", "文書", "入口", "ファイル", "記載の種類", "記載", "出典")
EDGE_COLS = ("辺のid", "上", "下", "辺の種類", "条件", "出典")
ENTRY_COLS = ("入口のid", "起点", "呼び方", "出典")

FORBIDDEN_NAMES = ("eval", "exec", "compile", "importlib", "subprocess", "runpy", "__import__")
FORBIDDEN_ATTRS = ("environ", "getenv", "now", "today")


class TableError(Exception):
    """表が読めない(列が足りない・ファイルが無い)。"""


def read_table(path: str, cols: tuple[str, ...]) -> list[dict[str, str]]:
    try:
        with open(path, encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            head = reader.fieldnames or []
            lack = [c for c in cols if c not in head]
            if lack:
                raise TableError(f"{path}: 列が足りない {lack}")
            return [{c: (r.get(c) or "") for c in cols} for r in reader]
    except OSError as e:
        raise TableError(f"{path}: 開けない({e.__class__.__name__})") from e


def _sift(notes, edges, entries):
    """別枠に出す行を抜き、並べるのに使う行だけを返す。"""
    side: list[dict] = []

    def put(reason, table, key, detail=""):
        side.append({"理由": reason, "表": table, "id": key, "補足": detail})

    ok_notes = []
    for n in notes:
        if not n["出典"].strip():
            put("出典が空", "記載", n["記載のid"])
        elif n["記載の種類"] not in NOTE_KINDS:
            put("種類が登録に無い名前", "記載", n["記載のid"], n["記載の種類"])
        else:
            ok_notes.append(n)

    seen: dict[str, int] = {}
    for e in edges:
        seen[e["辺のid"]] = seen.get(e["辺のid"], 0) + 1
    ok_edges = []
    dup_done = set()
    for e in edges:
        if seen[e["辺のid"]] > 1:
            if e["辺のid"] not in dup_done:
                dup_done.add(e["辺のid"])
                put("同じ辺の id が 2 行以上", "辺", e["辺のid"], f"{seen[e['辺のid']]} 行")
        elif not e["出典"].strip():
            put("出典が空", "辺", e["辺のid"])
        elif e["辺の種類"] not in EDGE_KINDS:
            put("種類が登録に無い名前", "辺", e["辺のid"], e["辺の種類"])
        else:
            ok_edges.append(e)

    nodes = {e["上"] for e in ok_edges} | {e["下"] for e in ok_edges}
    ok_entries = []
    for t in entries:
        if not t["出典"].strip():
            put("出典が空", "入口", t["入口のid"])
        elif t["起点"] not in nodes:
            put("入口の起点が辺の表に出ない", "入口", t["入口のid"], t["起点"])
        else:
            ok_entries.append(t)
    if not ok_entries:
        put("入口が 0", "入口", "", "")
    return ok_notes, ok_edges, ok_entries, side


def _walk(start: str, out_edges: dict[str, list[dict]]):
    """起点から辿り、(終わりの辺で終わる道, 輪で止めた道) を返す。道は辺の列。"""
    done, loops = [], []
    stack = [(start, (), (start,))]
    while stack:
        node, trail, on_path = stack.pop()
        for e in out_edges.get(node, ()):
            if e["辺の種類"] in END:
                done.append(trail + (e,))
            elif e["下"] in on_path:
                loops.append(trail + (e,))
            else:
                stack.append((e["下"], trail + (e,), on_path + (e["下"],)))
    return done, loops


def judge(notes: list[dict], edges: list[dict], entries: list[dict]) -> dict:
    """3 表から、出力 1(行)・出力 2(ファイル)・出力 3(層)・別枠を作る。表の字は直さない。"""
    notes, edges, entries, side = _sift(notes, edges, entries)
    out_edges: dict[str, list[dict]] = {}
    for e in sorted(edges, key=lambda x: x["辺のid"]):
        out_edges.setdefault(e["上"], []).append(e)
    writers = {e["上"] for e in edges if e["辺の種類"] == WRITE}

    rows = []
    for t in sorted(entries, key=lambda x: x["入口のid"]):
        eid = t["入口のid"]
        mine = [n for n in notes if n["入口"] in ("", eid)]
        done, loops = _walk(t["起点"], out_edges)
        for lp in loops:
            side.append({"理由": "辺が輪になる", "表": "辺", "id": lp[-1]["辺のid"],
                         "補足": f"入口 {eid}: " + " → ".join([t["起点"]] + [x["下"] for x in lp])})
        read_files = set()
        for trail in done:
            last = trail[-1]
            f = last["下"]
            kind = last["辺の種類"]
            hit_all = sorted(n["記載のid"] for n in mine if n["ファイル"] == f)
            hit_read = sorted(n["記載のid"] for n in mine if n["ファイル"] == f and n["記載の種類"] in NOTE_READ_SIDE)
            marks = []
            if kind == READ:
                read_files.add(f)
                cls = "A" if hit_read else "B"
                hits = hit_read
                if any(x["上"] in writers for x in trail):
                    marks.append(MARK_WRITE)
            else:
                cls, hits = "D", hit_all
                if kind == NAME_ONLY:
                    marks.append(MARK_NAME)
            rows.append({"入口": eid, "ファイル": f, "辺の種類": kind, "最後の辺": last["辺のid"],
                         "道": [t["起点"]] + [x["下"] for x in trail], "辺の列": [x["辺のid"] for x in trail],
                         "深さ": len(trail), "条件": [x["条件"] for x in trail if x["条件"]],
                         "出典": [x["出典"] for x in trail], "記載": hits, "区分": cls, "印": marks})
        doc_files = sorted({n["ファイル"] for n in mine if n["記載の種類"] in NOTE_READ_SIDE})
        for f in doc_files:
            if f not in read_files:
                rows.append({"入口": eid, "ファイル": f, "辺の種類": "", "最後の辺": "", "道": [], "辺の列": [],
                             "深さ": 0, "条件": [], "出典": [],
                             "記載": sorted(n["記載のid"] for n in mine if n["ファイル"] == f and n["記載の種類"] in NOTE_READ_SIDE),
                             "区分": "C", "印": []})
    rows.sort(key=lambda r: (r["入口"], r["ファイル"], r["最後の辺"], r["辺の列"]))
    side.sort(key=lambda s: (s["理由"], s["表"], s["id"], s["補足"]))

    files = []
    for f in sorted({r["ファイル"] for r in rows}):
        fr = [r for r in rows if r["ファイル"] == f]
        files.append({
            "ファイル": f,
            "読む道の数": sum(1 for r in fr if r["辺の種類"] == READ),
            "読む入口": sorted({r["入口"] for r in fr if r["辺の種類"] == READ}),
            "書く入口": sorted({r["入口"] for r in fr if r["辺の種類"] == WRITE}),
            "移す・写す入口": sorted({r["入口"] for r in fr if r["辺の種類"] == MOVE}),
            "名前だけの入口": sorted({r["入口"] for r in fr if r["辺の種類"] == NAME_ONLY}),
            "読む辺が届かない入口": sorted({r["入口"] for r in fr if r["区分"] == "C"}),
            "守ると書いた記載": sorted(n["記載のid"] for n in notes if n["ファイル"] == f and n["記載の種類"] == "守ると書いた"),
        })

    layers = []
    for t in sorted(entries, key=lambda x: x["入口のid"]):
        mine_rows = [r for r in rows if r["入口"] == t["入口のid"]]
        by_depth: dict[str, int] = {}
        for r in mine_rows:
            k = "道なし" if r["区分"] == "C" else str(r["深さ"])
            by_depth[k] = by_depth.get(k, 0) + 1
        classes = {c: sum(1 for r in mine_rows if r["区分"] == c) for c in "ABCD"}
        layers.append({"入口": t["入口のid"], "起点": t["起点"], "呼び方": t["呼び方"], "入口の出典": t["出典"],
                       "行": len(mine_rows), "区分": classes, "深さごとの行": dict(sorted(by_depth.items())),
                       "途中で書く": sum(1 for r in mine_rows if MARK_WRITE in r["印"]),
                       "名前だけで終わる": sum(1 for r in mine_rows if MARK_NAME in r["印"])})

    return {"行": rows, "ファイル": files, "層": layers, "別枠": side,
            "件数": {"記載": len(notes), "辺": len(edges), "入口": len(entries), "行": len(rows), "別枠": len(side)}}


def digest(result: dict) -> str:
    return hashlib.sha256(json.dumps(result, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


def own_source_calls(path: str = __file__) -> list[str]:
    """検算 5: 道具自身のソースに、持たせない経路の呼び出し・参照・取り込みが在れば名前を返す。"""
    with open(path, encoding="utf-8") as f:
        tree = ast.parse(f.read())
    found = []
    for n in ast.walk(tree):
        if isinstance(n, ast.Name) and n.id in FORBIDDEN_NAMES:
            found.append(n.id)
        elif isinstance(n, ast.Attribute) and n.attr in FORBIDDEN_ATTRS:
            found.append(n.attr)
        elif isinstance(n, ast.Import):
            found += [a.name for a in n.names if a.name.split(".")[0] in FORBIDDEN_NAMES + ("os", "datetime", "time", "socket", "urllib")]
        elif isinstance(n, ast.ImportFrom) and (n.module or "").split(".")[0] in FORBIDDEN_NAMES + ("os", "datetime", "time", "socket", "urllib"):
            found.append(n.module or "")
    return sorted(found)


def verify(notes, edges, entries) -> list[tuple[str, bool]]:
    base = judge(notes, edges, entries)
    checks = []
    checks.append(("検算 1 二度走りの sha256 が同じ", digest(base) == digest(judge(notes, edges, entries))))
    checks.append(("検算 2 辺の表の行順を逆にしても同じ", digest(base) == digest(judge(notes, list(reversed(edges)), entries))))
    rows = base["行"]
    c3 = all(sum(l["区分"].values()) == l["行"] == sum(l["深さごとの行"].values()) for l in base["層"])
    c3 = c3 and sum(l["行"] for l in base["層"]) == len(rows)
    c3 = c3 and sum(f["読む道の数"] for f in base["ファイル"]) == sum(1 for r in rows if r["区分"] in "AB")
    checks.append(("検算 3 入口ごとに区分 4 つの合計 = 行数、行と層の総数が同じ、ファイルごとの読む道の合計 = A + B", c3))
    trails = {(r["入口"], tuple(r["辺の列"])) for r in rows if r["辺の列"]}
    used = sorted({e for _, tr in trails for e in tr})
    c4 = True
    for cut in used:
        less = judge(notes, [e for e in edges if e["辺のid"] != cut], entries)
        got = {(r["入口"], tuple(r["辺の列"])) for r in less["行"] if r["辺の列"]}
        if got != {k for k in trails if cut not in k[1]}:
            c4 = False
    checks.append(("検算 4 辺を 1 本抜くと、その辺を通る道だけが消え、ほかの道は変わらない", c4))
    checks.append(("検算 5 道具のソースで eval / exec / compile / importlib / subprocess / runpy / 環境変数 / now / today の呼び出しと参照が 0",
                   own_source_calls() == []))
    return checks


def render(result: dict) -> str:
    L = []
    for lay in result["層"]:
        c = lay["区分"]
        L.append(f"■ 入口 {lay['入口']} | 起点 {lay['起点']} | 呼び方 「{lay['呼び方']}」 | 行 {lay['行']}")
        L.append(f"  区分 A {c['A']} / B {c['B']} / C {c['C']} / D {c['D']} | 途中で書く {lay['途中で書く']} | 名前だけで終わる {lay['名前だけで終わる']}"
                 f" | 深さごとの行 " + " / ".join(f"{k}: {v}" for k, v in lay["深さごとの行"].items()))
        for r in result["行"]:
            if r["入口"] != lay["入口"]:
                continue
            if r["区分"] == "C":
                L.append(f"      C | {r['ファイル']} | 読むために開く辺が届かない | 記載 {'・'.join(r['記載'])}")
                continue
            line = f"      {r['区分']} | {r['ファイル']} | {r['辺の種類']} | 深さ {r['深さ']} | 道 {' → '.join(r['道'])} | 辺 {'>'.join(r['辺の列'])}"
            if r["条件"]:
                line += " | 条件 " + " / ".join(f"「{x}」" for x in r["条件"])
            line += " | 記載 " + ("・".join(r["記載"]) if r["記載"] else "無し")
            for m in r["印"]:
                line += f" | {m}"
            L.append(line)
    L.append("■ ファイルごと")
    for f in result["ファイル"]:
        L.append(f"      {f['ファイル']} | 読む道 {f['読む道の数']}(入口 {'・'.join(f['読む入口']) or '無し'})"
                 f" | 書く入口 {'・'.join(f['書く入口']) or '無し'} | 移す・写す入口 {'・'.join(f['移す・写す入口']) or '無し'}"
                 f" | 名前だけ {'・'.join(f['名前だけの入口']) or '無し'} | 読む辺が届かない入口 {'・'.join(f['読む辺が届かない入口']) or '無し'}"
                 f" | 守ると書いた記載 {'・'.join(f['守ると書いた記載']) or '無し'}")
    L.append(f"■ 別枠 {len(result['別枠'])} 件")
    for s in result["別枠"]:
        L.append(f"      {s['理由']} | {s['表']} {s['id']} | {s['補足']}")
    k = result["件数"]
    L.append(f"■ 使った記載 {k['記載']} / 使った辺 {k['辺']} / 使った入口 {k['入口']} / 並べた行 {k['行']}")
    L.append("■ 持たせていないもの: 正しい読み先 / 直し方 / 条件の評価 / 対象のコードの実行 / 節点のファイルの中身 / 今日の日付 / 点数や順位")
    return "\n".join(L)


def exit_code(result: dict) -> int:
    clean = not result["別枠"] and all(r["区分"] in "AD" and not r["印"] for r in result["行"])
    return 0 if clean else 3


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="入口から開くファイルまでの道を並べる(並べるだけで、評価しない)")
    p.add_argument("--notes", required=True, help="記載の表(CSV)")
    p.add_argument("--edges", required=True, help="辺の表(CSV)")
    p.add_argument("--entries", required=True, help="入口の登録表(CSV)")
    p.add_argument("--json", action="store_true", help="結果を JSON で出す")
    p.add_argument("--verify", action="store_true", help="検算 5 つを走らせる")
    a = p.parse_args(argv)
    try:
        notes = read_table(a.notes, NOTE_COLS)
        edges = read_table(a.edges, EDGE_COLS)
        entries = read_table(a.entries, ENTRY_COLS)
    except TableError as e:
        print(f"表が読めない: {e}", file=sys.stderr)
        return 2
    result = judge(notes, edges, entries)
    if a.json:
        print(json.dumps(result, ensure_ascii=False, indent=1))
    else:
        print(render(result))
        print(f"sha256 {digest(result)}")
    if a.verify:
        bad = False
        for name, ok in verify(notes, edges, entries):
            print(f"{name}: {'合う' if ok else '合わない'}", file=sys.stderr if a.json else sys.stdout)
            bad = bad or not ok
        if bad:
            return 4
    return exit_code(result)


if __name__ == "__main__":
    raise SystemExit(main())
