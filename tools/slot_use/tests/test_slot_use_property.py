"""slot_use の性質テスト(hypothesis)。README「いつも成り立つこと」の 1 文をそのまま検査にする。

いつも成り立つこと: どの行の集まりでも、欄ごとに、持てる値のそれぞれがちょうど 1 回並び、その行の数は
その値を字のまま持つ行の数と同じで、0 行の区分はその数が 0 のときだけ付き、持てる値・形に無い値・
欄が無い行の行の数を足すと行の総数になる。

数え直しはテストの中で別に書き、slot_use の tally を使わない。
derandomize=True で毎回同じ 300 通りを使う。database=None で見つけた例を保存しない。
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import slot_use as S  # noqa: E402

持てる = [("p", "0"), ("p", "10"), ("k", "a"), ("k", "b"), ("t", "INF"), ("t", "(日付)")]
値の候補 = st.one_of(st.sampled_from([0, 10, 20, "0", "10", "a", "b", "c", "INF", "2026-01-31", "2026-1-3", None, True]),
                  st.text(max_size=3))
欄 = ["p", "k", "t"]


@st.composite
def 行(draw: st.DrawFn) -> dict:
    r = {"rule": draw(st.sampled_from(["x", "y", "z"]))}
    for name in 欄:
        if draw(st.booleans()) or draw(st.booleans()):
            r[name] = draw(値の候補)
    return r


def 字(v: object) -> str:
    return v if isinstance(v, str) else json.dumps(v, ensure_ascii=False, sort_keys=True)


@settings(max_examples=300, derandomize=True, database=None, deadline=None,
          suppress_health_check=[HealthCheck.too_slow])
@given(rows=st.lists(行(), max_size=15))
def test_いつも成り立つこと_持てる値は1回_和は総数(rows: list[dict]) -> None:
    slots = [{"slot": s, "value": v, "origin": "o"} for s, v in 持てる]
    t = S.tally(slots, rows)
    for name in 欄:
        mine = [r for r in t if r["slot"] == name]
        declared = [v for s, v in 持てる if s == name]
        for v in declared:
            hit = [r for r in mine if r["value"] == v and r["declared"] == "はい"]
            assert len(hit) == 1
            if v == "(日付)":
                want = sum(1 for r in rows if name in r and 字(r[name]) not in declared
                           and re.fullmatch(r"\d{4}-\d{2}-\d{2}", 字(r[name])))
            else:
                want = sum(1 for r in rows if name in r and 字(r[name]) == v)
            assert hit[0]["rows"] == want
            assert (hit[0]["category"] == S.CAT_ZERO) == (want == 0)
        assert sum(r["rows"] for r in mine) == len(rows)
