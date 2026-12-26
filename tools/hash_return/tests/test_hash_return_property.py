"""hash_return の性質テスト(hypothesis)。README「いつも成り立つこと」の 1 文をそのまま検査にする。

いつも成り立つこと: 回ごとに区分 4 値のどれか 1 つだけが付き、指紋の無い回は「指紋なし」、指紋の在る回は
直前の指紋の在る回と同じ字なら「直前と同じ」、それより前のどこかに同じ字が在れば「戻り」、どこにも無ければ「初出」になる。
指紋なしの回を抜いても、指紋の在る回の区分は変わらない。

期待する区分は hash_return の関数を呼ばずに、このテストの中で別に書く。
derandomize=True で毎回同じ入力列を使う。database=None で見つけた例を保存しない。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import hash_return as HR  # noqa: E402

指紋 = st.one_of(st.none(), st.just(""), st.sampled_from(["a" * 64, "b" * 64, "c" * 64, "A" * 64, "x"]))


def expected(fps):
    out = []
    hist = []   # 指紋の在る回の指紋を順に
    for f in fps:
        if not f:
            out.append("指紋なし")
            continue
        if hist and hist[-1] == f:
            out.append("直前と同じ")
        elif f in hist:
            out.append("戻り")
        else:
            out.append("初出")
        hist.append(f)
    return out


def text_of(fps):
    return "\n".join(json.dumps({"run_at": f"t{i}", "status": "ok", "sha256": f}) for i, f in enumerate(fps)) + "\n"


@settings(derandomize=True, database=None, max_examples=300, suppress_health_check=list(HealthCheck))
@given(st.lists(指紋, max_size=20))
def test_回ごとに区分が1つだけ付き_指紋なしを抜いても変わらない(fps):
    res = HR.run(text_of(fps))
    got = [p["区分"] for p in res["回ごと"]]
    assert got == expected(fps)
    assert len(got) == len(fps) and all(g in HR.CATS for g in got)
    kept = [f for f in fps if f]
    res2 = HR.run(text_of(kept))
    assert [p["区分"] for p in res2["回ごと"]] == [g for g in got if g != "指紋なし"]
    assert all(res["検算"].values())
