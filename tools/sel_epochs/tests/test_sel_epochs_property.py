"""sel_epochs の性質テスト(hypothesis)。README「いつも成り立つこと」の 1 文をそのまま検査にする。

いつも成り立つこと: 別枠に回らなかった行だけを見ると、どの rule のどの日 x についても、その日に効いている区分の集合
(行を 1 つずつ見て 始まり <= x < 終わり で当たる行の selector の集合)は、x 以前でいちばん遅い切り替わりの日に道具が
並べた集合と同じで、最初の切り替わりの日より前なら空になる(入力の行の順にも依らない)。

効いている区分は、道具の関数を使わずに、テストの中で行の字を 1 行ずつ比べて数える。
derandomize=True で毎回同じ入力列を使い、database=None で見つけた例を保存しない。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import sel_epochs as M  # noqa: E402

DAYS = ["2030-01-01", "2030-04-01", "2030-07-01", "2030-10-01", "2031-01-01"]
PROBE = DAYS + ["2029-12-31", "2030-02-15", "2030-09-30", "2031-06-01", "2099-01-01"]
SEL = st.sampled_from([{}, {"k": "a"}, {"k": "b"}, {"k": "a", "j": "x"}, {"r": [0, 5]}, {"r": [5, 9]}])


@st.composite
def 表(draw):
    rows = []
    for _ in range(draw(st.integers(0, 9))):
        rows.append({"rule": draw(st.sampled_from(["p", "q", ""])),
                     "valid_from": draw(st.sampled_from(DAYS + ["2030/01/01"])),
                     "valid_to": draw(st.sampled_from(DAYS + ["INF", "INF"])),
                     "selector": draw(st.one_of(SEL, st.just(["k", "a"])))})
    return rows, draw(st.randoms(use_true_random=False))


def 使える(r: dict) -> bool:
    f, t = r["valid_from"], r["valid_to"]
    return (r["rule"] != "" and len(f) == 10 and f[4] == "-" and isinstance(r["selector"], dict)
            and (t == "INF" or f < t))


def 効いている(rows: list, rule: str, x: str) -> list[str]:
    s = set()
    for r in rows:
        if r["rule"] == rule and 使える(r) and r["valid_from"] <= x and (r["valid_to"] == "INF" or x < r["valid_to"]):
            s.add(json.dumps(r["selector"], ensure_ascii=False, sort_keys=True, separators=(",", ":")))
    return sorted(s)


@settings(derandomize=True, database=None, max_examples=300, deadline=None)
@given(表())
def test_どの日も直前の切り替わりの日の集合と同じ(data):
    rows, rnd = data
    res = M.analyze(rows)
    for rule in ("p", "q"):
        mine = [h for h in res["日ごと"] if h["rule"] == rule]
        for x in PROBE:
            before = [h for h in mine if h["日"] <= x]
            got = before[-1]["区分"] if before else []
            assert got == 効いている(rows, rule, x)
    sh = rows[:]
    rnd.shuffle(sh)
    assert M.canon(M.strip_index(M.analyze(sh))) == M.canon(M.strip_index(res))
