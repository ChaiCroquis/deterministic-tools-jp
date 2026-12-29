"""dep_tally の性質テスト(hypothesis)。README「いつも成り立つこと」の 1 文をそのまま検査にする。

いつも成り立つこと: 呼び出し 1 つごとに、辿った rule と depends の rule の名の和集合の名は 3 値のどれか 1 つだけに入り、
名ごとの数を足すと辿った数と depends の数に戻り、重複の印は depends に 2 回以上載った名にだけ付く。

辿り方と分け方は dep_tally を呼ばずに、このテストの中で別に書く。derandomize=True で毎回同じ入力列を使う。
"""
from __future__ import annotations

import sys
from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import dep_tally as DT  # noqa: E402

RULES = ["r1", "r2", "r3", "r4"]


@st.composite
def registry(draw):
    """式 f0..fn。f_i の inputs は rule か、番号の大きい式だけ(輪を作らない)。"""
    n = draw(st.integers(1, 5))
    reg = {}
    for i in range(n):
        ins = {}
        for k in range(draw(st.integers(0, 3))):
            if i + 1 < n and draw(st.booleans()):
                ins[f"x{k}"] = {"formula": f"f{draw(st.integers(i + 1, n - 1))}"}
            else:
                ins[f"x{k}"] = {"rule": draw(st.sampled_from(RULES))}
        reg[f"f{i}"] = {"inputs": ins, "expr": "0", "source": ""}
    return reg


def walk(reg, fid):
    out = []
    for src in reg[fid]["inputs"].values():
        out += [src["rule"]] if "rule" in src else walk(reg, src["formula"])
    return out


@settings(derandomize=True, database=None, max_examples=300)
@given(registry(), st.lists(st.sampled_from(RULES + ["r9"]), max_size=6))
def test_いつも成り立つこと(reg, depends):
    traced = walk(reg, "f0")
    assert DT.trace(reg, "f0")[0] == traced
    c = DT.compare(traced, depends)
    names = set(traced) | set(depends)
    assert sorted(r["rule"] for r in c["rows"]) == sorted(names)
    for r in c["rows"]:
        want = "両方に在る" if (r["rule"] in traced and r["rule"] in depends) else ("辿った側だけ" if r["rule"] in traced else "depends 側だけ")
        assert r["side"] == want
        assert r["traced_n"] == traced.count(r["rule"]) and r["depends_n"] == depends.count(r["rule"])
        assert (r["dup"] != "") == (depends.count(r["rule"]) >= 2)
    assert sum(c["counts"].values()) == len(names)
    assert sum(r["traced_n"] for r in c["rows"]) == len(traced)
    assert sum(r["depends_n"] for r in c["rows"]) == len(depends)
