"""row_grain の性質テスト(hypothesis)。README「いつも成り立つこと」の 1 文をそのまま検査にする。

いつも成り立つこと: 行 1 本の数は、その行の中身と数え方の形だけで決まり(ほかの行にも入力の行の順にも依らない)、
どの数え方でも、項目ごとの合計を足すと全体の合計になる。

中身の JSON の字は、テストの中で部品(数・文字列・真偽の値・null・入れ子)をつないで作る。どの部品が数で、葉がいくつで、
配列の要素がいくつかは作るときに分かっているので、期待する数は道具の数える関数も JSON の読み取りも使わずにテストの中で別に持つ。
文字列の部品には数字を含むもの("10 円"、"0.8*w")を混ぜ、数に数えられないことも見る。
derandomize=True で毎回同じ入力列を使い、database=None で見つけた例を保存しない。
"""
from __future__ import annotations

import sys
from pathlib import Path

from hypothesis import event, given, settings
from hypothesis import strategies as st

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import row_grain as G  # noqa: E402

# (JSON の字, 数の個数, 葉の個数)
数の葉 = st.sampled_from(["0", "7", "-3", "0.5", "12.25", "1e3", "5480"]).map(lambda s: (s, 1, 1))
ほかの葉 = st.sampled_from(['"10 円"', '"0.8*w"', '"円"', "true", "false", "null"]).map(lambda s: (s, 0, 1))
葉 = st.one_of(数の葉, ほかの葉)


def 入れ物(children):
    def obj(xs):
        return ("{" + ", ".join(f'"k{n}": {x[0]}' for n, x in enumerate(xs)) + "}", sum(x[1] for x in xs), sum(x[2] for x in xs))

    def arr(xs):
        return ("[" + ", ".join(x[0] for x in xs) + "]", sum(x[1] for x in xs), sum(x[2] for x in xs))

    return st.one_of(st.lists(children, max_size=3).map(obj), st.lists(children, max_size=3).map(arr))


値 = st.recursive(葉, 入れ物, max_leaves=8)


@st.composite
def 行(draw: st.DrawFn, i: int):
    hoka = draw(st.lists(値, max_size=3))
    parts = [f'"h{n}": {x[0]}' for n, x in enumerate(hoka)]
    n_kazu, n_ha, n_tani = sum(x[1] for x in hoka), sum(x[2] for x in hoka), 1
    if draw(st.booleans()):                       # 配列の欄を持つ行
        cells = draw(st.lists(値, max_size=4))
        parts.append('"cells": [' + ", ".join(x[0] for x in cells) + "]")
        n_kazu, n_ha, n_tani = n_kazu + sum(x[1] for x in cells), n_ha + sum(x[2] for x in cells), len(cells)
    row = {"行のid": f"r{i}", "項目": draw(st.sampled_from(["甲", "乙", "丙"])), "種別": draw(st.sampled_from(["param", "table"])),
           "中身": "{" + ", ".join(parts) + "}", "出典": draw(st.sampled_from(["メモ L3", "メモ L7", ""]))}
    return row, {"行": 1, "単位": n_tani, "数": n_kazu, "葉": n_ha}


登録 = [{"数え方のid": "行", "形": G.K_GYOU, "配列の欄": "", "理由": "試験", "出典": "試験"},
      {"数え方のid": "単位", "形": G.K_HAIRETSU, "配列の欄": "cells", "理由": "試験", "出典": "試験"},
      {"数え方のid": "数", "形": G.K_KAZU, "配列の欄": "", "理由": "試験", "出典": "試験"},
      {"数え方のid": "葉", "形": G.K_HA, "配列の欄": "", "理由": "試験", "出典": "試験"}]


@settings(max_examples=300, derandomize=True, database=None, deadline=None)
@given(data=st.data())
def test_いつも成り立つこと_行の数は中身と形だけで決まり_項目の合計を足すと全体になる(data) -> None:
    n = data.draw(st.integers(0, 6))
    made = [data.draw(行(i)) for i in range(n)]
    gyou = list(data.draw(st.permutations([m[0] for m in made])))
    want = {m[0]["行のid"]: m[1] for m in made if m[0]["出典"]}        # 出典が空の行は別枠へ(数えない)
    res = G.narabu(gyou, 登録)
    got = {x["行のid"]: x["数"] for x in res["出力1"]}
    assert got == want                                              # 行 1 本の数は、作るときに数えた数と同じ
    for i in ("行", "単位", "数", "葉"):
        assert res["全体"]["合計"][i] == sum(w[i] for w in want.values())
        assert sum(p["合計"][i] for p in res["項目ごと"]) == res["全体"]["合計"][i]   # 項目ごとの合計を足すと全体
        assert sum(p["合計"][i] for p in res["種別ごと"]) == res["全体"]["合計"][i]
    assert len(res["別枠"]) == n - len(want)
    # ほかの行に依らない: 1 行だけで通しても同じ数になる
    for r in gyou:
        if r["出典"]:
            assert G.narabu([r], 登録)["出力1"][0]["数"] == want[r["行のid"]]
    # 行の順に依らない / 検算も合う
    assert G.render(G.narabu(gyou[::-1], 登録[::-1])) == G.render(res)
    assert all(good for _, good in G.verify((gyou, 登録), res))
    event("配列を持つ行あり" if any(any(x["配列"].values()) for x in res["出力1"]) else "配列を持つ行なし")
    event("数が 0 の行あり" if any(w["数"] == 0 for w in want.values()) else "数が 0 の行なし")
