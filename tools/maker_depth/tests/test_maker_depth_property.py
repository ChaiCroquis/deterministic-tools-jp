"""maker_depth の性質テスト(hypothesis)。README「いつも成り立つこと」の 1 文をそのまま検査にする。

いつも成り立つこと: 別枠に回らなかった rule × 作り手の字 1 組の区分は、その組の作り手の字と登録表とファイルの一覧だけで決まり
(入力の行の順にも、ほかの組にも依らない)、区分 (1)〜(5) の行の数と別枠に回った行の行の数を足すと、行の表の行の数の合計になる。

期待する区分は、道具の関数を使わずに、テストの中で登録を引き、`==` で一覧と照らして別に決める。
derandomize=True で毎回同じ入力列を使い、database=None で見つけた例を保存しない。
"""
from __future__ import annotations

import sys
from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import maker_depth as M  # noqa: E402

JI = st.sampled_from(["a.py", "b.py", "s/c.py", "s/c.py(注)", "手で", "", "x"])
PATH = st.sampled_from(["a.py", "b.py", "s/c.py", ""])


@st.composite
def 表(draw: st.DrawFn):
    gyou = [{"rule": draw(st.sampled_from(["r1", "r2", "r3", "r4"])), "行の数": draw(st.sampled_from(["1", "2", "7", "x"])),
             "作り手の字": draw(JI), "出典": draw(st.sampled_from(["メモ", ""]))} for _ in range(draw(st.integers(0, 10)))]
    daichou = [{"記録の名前": f"d{i}", "作り手の字": draw(JI), "出典": "試験"} for i in range(draw(st.integers(0, 4)))]
    ichiran = [{"置き場": draw(st.sampled_from(M.OKIBA)), "パス": draw(PATH), "出典": draw(st.sampled_from(["ls", ""]))}
               for _ in range(draw(st.integers(0, 5)))]
    touroku = [{"字": draw(JI), "種類": draw(st.sampled_from(M.SHURUI + ["他"])), "置き場": draw(st.sampled_from(M.OKIBA + [""])),
                "パス": draw(PATH), "理由": "試験", "出典": draw(st.sampled_from(["試験", ""]))}
               for _ in range(draw(st.integers(0, 5)))]
    return gyou, daichou, ichiran, touroku


@settings(max_examples=300, derandomize=True, database=None, deadline=None)
@given(t=表(), data=st.data())
def test_いつも成り立つこと_区分は字と登録と一覧だけで決まり_区分と別枠を足すと行の数の合計になる(t, data) -> None:
    gyou, daichou, ichiran, touroku = t
    sh = [list(data.draw(st.permutations(x))) for x in t]
    res = M.kudaru(*sh)

    # 期待値を道具を使わずに決める
    def cnt(rows, f):
        c = {}
        for r in rows:
            c[f(r)] = c.get(f(r), 0) + 1
        return c
    pc = cnt(gyou, lambda r: (r["rule"], r["作り手の字"]))
    ok = [r for r in gyou if r["出典"] and pc[(r["rule"], r["作り手の字"])] == 1 and r["行の数"].isdigit()]
    ic = cnt(ichiran, lambda r: (r["置き場"], r["パス"]))
    files = {(r["置き場"], r["パス"]) for r in ichiran if r["出典"] and ic[(r["置き場"], r["パス"])] == 1}
    tc = cnt(touroku, lambda r: r["字"])
    reg = {r["字"]: r for r in touroku if r["出典"] and tc[r["字"]] == 1 and r["種類"] in M.SHURUI}
    expect = {}
    for r in ok:
        j = r["作り手の字"]
        if j == "":
            k = M.K4
        elif j not in reg:
            k = M.K5
        elif reg[j]["種類"] == "手入力":
            k = M.K3
        elif reg[j]["種類"] == "空":
            k = M.K4
        elif reg[j]["パス"] != "" and (reg[j]["置き場"], reg[j]["パス"]) in files:
            k = M.K1 if reg[j]["置き場"] == "手元" else M.K2
        else:
            k = M.K5
        expect[(r["rule"], j)] = k

    assert {(g["rule"], g["作り手の字"]): g["区分"] for g in res["行"]} == expect
    total = sum(int(r["行の数"]) for r in gyou if r["行の数"].isdigit())
    assert sum(res["区分の行の数"].values()) + res["別枠に回った行の行の数"] == total
    # 入力の順に依らない
    assert M.to_json(res) == M.to_json(M.kudaru(gyou, daichou, ichiran, touroku))
