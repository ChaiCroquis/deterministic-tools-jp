"""src_depth の性質テスト(hypothesis)。README「いつも成り立つこと」の 1 文をそのまま検査にする。

いつも成り立つこと: どの式でも、出典の欄の字から拾った印は字の中で重ならず、印の字は元の字のその位置の字と同じで、
枝はどれも止まった理由の 1 つだけで終わり、数表の行の出典の字で止まった枝の行の数と異なる字の数は、
その rule の行を数え直した値と同じになる。

数え直しは src_depth を呼ばずに、このテストの中で別に書く。derandomize=True で毎回同じ入力列を使う。
"""
from __future__ import annotations

import sys
from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import src_depth as D  # noqa: E402

RULE_NAMES = ["表A", "表B", "表C"]


@st.composite
def case(draw):
    n = draw(st.integers(1, 5))
    ids = [f"式{chr(0x30A2 + 2 * i)}" for i in range(n)]  # 式ア 式ウ 式オ …(互いに字が重ならない名)
    tokens = RULE_NAMES + ids + ["同上", "架空法 3条", "架空法 附則", "メモ", "+", "(注)"]
    formulas = {}
    for fid in ids:
        src = " ".join(draw(st.lists(st.sampled_from(tokens), max_size=4)))
        formulas[fid] = {"inputs": {}, "expr": "0", "source": src}
    rows = [{"rule": draw(st.sampled_from(RULE_NAMES)), "valid_from": draw(st.sampled_from(["2025-04-01", "2026-04-01"])),
             "valid_to": "INF", "source": draw(st.sampled_from(["甲", "乙", "丙"]))} for _ in range(draw(st.integers(0, 8)))]
    return formulas, {"rows": rows}


@settings(derandomize=True, database=None, max_examples=300)
@given(case())
def test_いつも成り立つこと(c):
    formulas, rules = c
    names = sorted({r["rule"] for r in rules["rows"]})
    for r in D.analyse(formulas, rules):
        text = formulas[r["formula"]]["source"]
        ms = D.marks(text, names, list(formulas))
        last = 0
        for m in ms:
            assert m["start"] >= last
            assert text[m["start"]:m["end"]] == m["word"]
            last = m["end"]
        for b in r["branches"]:
            assert b["stop"] in D.STOPS
            if b["stop"] == D.STOP_ROWS:
                rule = b["path"][-1].split(":", 1)[1]
                mine = [x for x in rules["rows"] if x["rule"] == rule]
                assert b["rule_rows"]["rows"] == len(mine)
                assert b["rule_rows"]["distinct"] == len({x["source"] for x in mine})
            else:
                assert b["rule_rows"] is None
            assert b["depth"] <= len(formulas) + 1
