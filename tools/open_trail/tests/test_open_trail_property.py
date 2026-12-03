"""いつも成り立つこと(README の 1 文)を、乱数で作った辺の表で確かめる。

「道つきの行は、入口の起点から、登録された『起動する』『取り込む』の辺だけを同じ節点を 2 度通らずに辿り、
  終わりの辺に着く道とちょうど 1 対 1 で、行に載る節点と条件の字は表の字と 1 字も違わない。」

照合の側は、道具の関数を使わずにここで別に書く(幅優先で、道を辺の id の組として伸ばす)。
"""
from __future__ import annotations

import sys
from pathlib import Path

from hypothesis import given, settings, strategies as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import open_trail as ot  # noqa: E402

NODES = ["a.py", "b.py", "c.py", "d.py", "A.py", "a.py "]            # 大文字と後ろの空白は別の節点
FILES = ["x.json", "y.json", "z.csv", "X.json"]
GO = ["起動する", "取り込む"]
STOP = ["読むために開く", "書くために開く", "移す・写す", "名前だけ"]
CONDS = ["", "", "try の中", "環境変数 Q が在れば", " 前に空白"]

edge_st = st.one_of(
    st.tuples(st.sampled_from(NODES), st.sampled_from(NODES), st.sampled_from(GO), st.sampled_from(CONDS)),
    st.tuples(st.sampled_from(NODES), st.sampled_from(FILES), st.sampled_from(STOP), st.sampled_from(CONDS)),
)
note_st = st.tuples(st.sampled_from(["", "E0", "E1"]), st.sampled_from(FILES), st.sampled_from(list(ot.NOTE_KINDS)))


def expected_trails(edges, start):
    """別に書いた照合: 起点から、節点を 2 度通らない道を全部伸ばし、終わりの辺で終わるものを返す。"""
    by_up = {}
    for e in edges:
        by_up.setdefault(e["上"], []).append(e)
    found = set()
    queue = [((), (start,))]
    while queue:
        nxt = []
        for ids, nodes in queue:
            for e in by_up.get(nodes[-1], []):
                if e["辺の種類"] in STOP:
                    found.add((ids + (e["辺のid"],), nodes + (e["下"],)))
                elif e["下"] not in nodes:
                    nxt.append((ids + (e["辺のid"],), nodes + (e["下"],)))
        queue = nxt
    return found


@settings(max_examples=300, derandomize=True, database=None, deadline=None)
@given(st.lists(edge_st, min_size=1, max_size=12), st.lists(note_st, max_size=5),
       st.lists(st.sampled_from(NODES), min_size=1, max_size=2, unique=True))
def test_rows_match_trails_one_to_one(raw_edges, raw_notes, starts):
    edges = [{"辺のid": f"e{i:02d}", "上": u, "下": d, "辺の種類": k, "条件": c, "出典": f"s.py L{i + 1}"}
             for i, (u, d, k, c) in enumerate(raw_edges)]
    notes = [{"記載のid": f"k{i}", "文書": "t.md", "入口": en, "ファイル": f, "記載の種類": kind, "記載": "字", "出典": f"t.md L{i + 1}"}
             for i, (en, f, kind) in enumerate(raw_notes)]
    entries = [{"入口のid": f"E{i}", "起点": s, "呼び方": "python", "出典": "t.md L9"} for i, s in enumerate(starts)]
    res = ot.judge(notes, edges, entries)
    by_id = {e["辺のid"]: e for e in edges}
    known = {e["上"] for e in edges} | {e["下"] for e in edges}
    for en in entries:
        got = [r for r in res["行"] if r["入口"] == en["入口のid"] and r["辺の列"]]
        want = expected_trails(edges, en["起点"]) if en["起点"] in known else set()
        assert {(tuple(r["辺の列"]), tuple(r["道"])) for r in got} == want          # 1 対 1(過不足なし)
        assert len(got) == len(want)                                                # 同じ道が 2 行にならない
        for r in got:
            last = by_id[r["辺の列"][-1]]
            assert r["ファイル"] == last["下"] and r["辺の種類"] == last["辺の種類"]  # 字は表のまま
            assert r["条件"] == [by_id[i]["条件"] for i in r["辺の列"] if by_id[i]["条件"]]
            assert r["深さ"] == len(r["辺の列"])
            assert (r["区分"] in ("A", "B")) == (last["辺の種類"] == "読むために開く")
        # C の行は、読み先側の記載が在って、読む道が 1 本も無いファイルにだけ出る
        read_files = {r["ファイル"] for r in got if r["辺の種類"] == "読むために開く"}
        doc = {n["ファイル"] for n in notes if n["入口"] in ("", en["入口のid"]) and n["記載の種類"] != "書き先"}
        c_files = [r["ファイル"] for r in res["行"] if r["入口"] == en["入口のid"] and r["区分"] == "C"]
        assert sorted(c_files) == sorted(doc - read_files) if en["起点"] in known else c_files == []
