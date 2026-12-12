"""class_bridge の性質テスト(hypothesis)。README「いつも成り立つこと」の 1 文をそのまま検査にする。

いつも成り立つこと: 別枠に回らなかった A の行 1 本の区分は、その行の鍵・名前・上の分類の字と当て方の登録だけで決まり
(入力の行の順にも、ほかの A の行にも依らない)、区分 (1)〜(5) と A の側の別枠の行を足すと A の表の行数になる。

期待する区分は、道具の関数を使わずに、テストの中で登録を引き、`in` で字を当てて別に決める。
derandomize=True で毎回同じ入力列を使い、database=None で見つけた例を保存しない。
"""
from __future__ import annotations

import sys
from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import class_bridge as C  # noqa: E402

B = [{"鍵": "p", "名前": "箱p", "出典": "試験"}, {"鍵": "q", "名前": "箱q", "出典": "試験"},
     {"鍵": "r", "名前": "箱r", "出典": "試験"}]
TEXT = st.sampled_from(["山川", "川海", "海", "山", "空", "山海川", ""])


@st.composite
def 表(draw: st.DrawFn):
    n = draw(st.integers(0, 10))
    a = [{"行のid": f"x{i}", "鍵": draw(st.sampled_from(["1", "2", "3", "4", "5", "6", "7", "8"])), "名前": draw(TEXT),
          "上の分類": draw(TEXT), "出典": draw(st.sampled_from(["メモ 1 行目", "メモ 2 行目", ""]))} for i in range(n)]
    ate = []
    for _ in range(draw(st.integers(0, 6))):
        if draw(st.booleans()):
            ate.append({"種類": "対応", "Aの鍵": draw(st.sampled_from(["1", "2", "3", "4"])), "語": "",
                        "Bの鍵": draw(st.sampled_from(["p", "q", "r"])), "当てる欄": "", "理由": "試験", "出典": "試験"})
        else:
            ate.append({"種類": "手がかり", "Aの鍵": "", "語": draw(st.sampled_from(["山", "川", "海"])),
                        "Bの鍵": draw(st.sampled_from(["p", "q", "r"])),
                        "当てる欄": draw(st.sampled_from(["名前", "上の分類"])), "理由": "試験", "出典": "試験"})
    return a, ate


@settings(max_examples=300, derandomize=True, database=None, deadline=None)
@given(t=表(), data=st.data())
def test_いつも成り立つこと_区分は行の字と登録だけで決まり_区分と別枠を足すと行数になる(t, data) -> None:
    a, ate = t
    keys = {r["鍵"] for r in a}
    shuffled_a = list(data.draw(st.permutations(a)))
    shuffled_ate = list(data.draw(st.permutations(ate)))
    res = C.narabu(shuffled_a, B, shuffled_ate)

    # 期待値を道具を使わずに決める
    count = {}
    for r in a:
        count[r["鍵"]] = count.get(r["鍵"], 0) + 1
    ok = [r for r in a if r["出典"] and count[r["鍵"]] == 1]
    taiou = {}
    for x in ate:
        if x["種類"] == "対応" and x["Aの鍵"] in keys:
            taiou.setdefault(x["Aの鍵"], set()).add(x["Bの鍵"])
    expect = {}
    for r in ok:
        t_keys = taiou.get(r["鍵"], set())
        h = {x["Bの鍵"] for x in ate if x["種類"] == "手がかり"
             and x["語"] in (r["名前"] if x["当てる欄"] == "名前" else r["上の分類"])}
        if t_keys:
            expect[r["鍵"]] = C.K1 if len(t_keys) == 1 else C.K2
        elif h:
            expect[r["鍵"]] = C.K3 if len(h) == 1 else C.K4
        else:
            expect[r["鍵"]] = C.K5

    assert {g["Aの鍵"]: g["区分"] for g in res["行"]} == expect
    assert sum(res["区分の数"].values()) + res["Aの側の別枠の行の数"] == len(a)
    # 入力の順に依らない
    assert C.to_json(res) == C.to_json(C.narabu(a, B, ate))
