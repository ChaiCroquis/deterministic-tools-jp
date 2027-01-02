"""value_reach の性質テスト(hypothesis)。README「いつも成り立つこと」の 1 文をそのまま検査にする。

いつも成り立つこと: どの帯の並びでも、道具が作る端の外と切れ目の値はどれも字の帯に入らず、その値を受けると
並べた帯は上から順に見て最初にその値を含む帯と同じで、切れ目が 0 と並べた表では字の帯の下の端から上の端までの
どの値もどこかの字の帯に入る。

含むかの判定と上から順の当て方はテストの中で別に書き、value_reach の hit / first_hit を使わない。
derandomize=True で毎回同じ 300 通りを使う。database=None で見つけた例を保存しない。
"""
from __future__ import annotations

import sys
from decimal import Decimal
from pathlib import Path

from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import value_reach as V  # noqa: E402

SPEC = V.Spec("piecewise", "a", "b", "欄:ai", "欄:bi", "number", "開き", "開き")


@st.composite
def 帯(draw: st.DrawFn) -> dict:
    lo = draw(st.one_of(st.none(), st.integers(0, 20)))
    hi = draw(st.one_of(st.none(), st.integers(0, 20)))
    if lo is not None and hi is not None and hi < lo:
        lo, hi = hi, lo
    return {"a": lo, "ai": draw(st.booleans()), "b": hi, "bi": draw(st.booleans())}


def 入る(c: dict, v: Decimal) -> bool:
    if c["a"] is not None and not (v >= c["a"] if c["ai"] else v > c["a"]):
        return False
    if c["b"] is not None and not (v <= c["b"] if c["bi"] else v < c["b"]):
        return False
    return True


@settings(max_examples=300, derandomize=True, database=None, deadline=None,
          suppress_health_check=[HealthCheck.too_slow])
@given(cells=st.lists(帯(), min_size=1, max_size=6))
def test_いつも成り立つこと_作った値は字の帯の外_受ける帯は最初に含む帯(cells: list[dict]) -> None:
    row = {"rule": "r", "payload": {"kind": "table", "cells": cells}}
    r = V.read_row(row, [SPEC])
    written = [c for c in cells if not (c["a"] is None and c["b"] is None)]
    for _, v, got in r["_probes"]:
        assert not any(入る(c, v) for c in written)
        want = next((i for i, c in enumerate(cells, 1) if 入る(c, v)), None)
        if want is None:
            assert got == "どの帯も受けない"
        else:
            assert got.startswith(f"帯 {want}")
    if r["gaps"] == 0 and written:
        los = [c["a"] for c in written]
        his = [c["b"] for c in written]
        lo = -5 if None in los else min(los)
        hi = 25 if None in his else max(his)
        k = Decimal(lo)
        while k <= hi:   # 0.5 刻みで見る(端の値は含まないことがあるので端どうしの間だけ)
            if lo < k < hi:
                assert any(入る(c, k) for c in written)
            k += Decimal("0.5")
