"""inline_nums の性質テスト(hypothesis)。README「いつも成り立つこと」の 1 文をそのまま検査にする。

いつも成り立つこと: 式の字に書かれた数は、1 つも落ちず 1 つも増えずに 1 つ 1 行で並び、区分は、置き場の種別と、
同じ行に書かれた帯の端の列にその数が在るかどうかだけで決まる(入力の行の順には依らない)。

式の字は、数・名前・添字つきの名前・関数の呼び出しの部品を乱数で選んでつないで作る。どの部品が数かは作るときに
分かっているので、数の並びと位置は道具の正規表現を使わずにテストの中で別に持つ。名前の部品には数字を含むもの
(x2、smr['等級3']、a.b)を混ぜ、数に数えられないことも見る。
derandomize=True で毎回同じ入力列を使い、database=None で見つけた例を保存しない。
"""
from __future__ import annotations

import sys
from decimal import Decimal
from pathlib import Path

from hypothesis import event, given, settings
from hypothesis import strategies as st

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import inline_nums as N  # noqa: E402

数の部品 = st.sampled_from(["0", "2", "2.0", "0.5", "0.50", "12", "180", "5200", "12790"])
名前の部品 = st.sampled_from(["w", "率", "x2", "smr['等級3']", "a.b", "表"])
つなぎ = st.sampled_from(["*", " / ", "-", " + ", "*(", ")*"])
端の候補 = ["2", "0.5", "12", "5200", "7"]


@st.composite
def 式の行(draw: st.DrawFn, i: int):
    parts, want, expr = draw(st.lists(st.tuples(st.booleans(), 数の部品, 名前の部品, つなぎ), min_size=1, max_size=6)), [], ""
    if draw(st.booleans()):
        expr = "round9("                       # 登録する関数の呼び出し(中の数は登録表の側)
    for is_num, num, name, sep in parts:
        if is_num:
            want.append((len(expr) + 1, num))  # 何文字目か(1 始まり)と数の字
        expr += (num if is_num else name) + sep
    expr += "w"
    okiba = draw(st.sampled_from(N.OKIBA))
    ends = draw(st.lists(st.sampled_from(端の候補), max_size=3, unique=True)) if okiba == "行の式" else []
    row = {"式のid": f"式{i}", "置き場": okiba, "持ち主": draw(st.sampled_from(["甲", "乙"])),
           "開始日": draw(st.sampled_from(["A期", "B期"])) if okiba == "行の式" else "", "絞り込み": "",
           "式の字": expr, "帯の端": ";".join(ends), "持ち主の出典": draw(st.sampled_from(["メモ", "メモ(÷ 180)"])),
           "入力の字": "", "出典": draw(st.sampled_from(["メモ L3", "メモ L7", ""]))}
    return row, want


@st.composite
def 表(draw: st.DrawFn):
    n = draw(st.integers(0, 5))
    made = [draw(式の行(i)) for i in range(n)]
    kansuu = draw(st.sampled_from([[], [{"関数": "round9", "数": "9", "場所の字": "9 で丸める", "出典": "メモ L1"}]]))
    return [m[0] for m in made], {m[0]["式のid"]: m[1] for m in made}, kansuu


@settings(max_examples=300, derandomize=True, database=None, deadline=None)
@given(t=表(), data=st.data())
def test_いつも成り立つこと_数は落ちず増えず並び_区分は置き場と帯の端だけで決まる(t, data) -> None:
    shiki, want_by_id, kansuu = t
    shiki = list(data.draw(st.permutations(shiki)))
    res = N.narabu(shiki, kansuu, [])
    ikiru = [s for s in shiki if s["出典"]]                      # 出典が空の行は別枠へ(並ばない)
    want = {}
    for s in ikiru:
        ends = {Decimal(e) for e in s["帯の端"].split(";") if e}  # 道具の関数を使わずに帯の端を読む
        for pos, num in want_by_id[s["式のid"]]:
            if s["置き場"] == "式の一覧":
                want[(s["式のid"], pos, num)] = "C"
            else:
                want[(s["式のid"], pos, num)] = "A" if Decimal(num) in ends else "B"
    got = {}
    for x in res["出力1"]:
        if x["区分"] == "D":
            continue
        key = (x["式のid"], x["位置"], x["数"])
        assert key not in got                   # 同じ数が 2 回並ばない
        got[key] = x["区分"]
    assert got == want                          # 1 つも落ちず 1 つも増えず、区分は置き場と帯の端だけで決まる
    yobu_shiki = [s for s in ikiru if s["式の字"].startswith("round9(")]
    want_d = len(yobu_shiki) if kansuu else 0
    assert sum(1 for x in res["出力1"] if x["区分"] == "D") == want_d   # 関数の中の数は登録した分だけ
    assert len(res["別枠"]) == (len(shiki) - len(ikiru)) + (1 if kansuu and not yobu_shiki else 0)
    for k in set(got.values()):
        event(f"区分 {k}")
    event("D あり" if want_d else "D なし")
    # 行の順を逆にしても同じ / 検算も合う
    assert N.render(N.narabu(shiki[::-1], kansuu, [])) == N.render(res)
    assert all(good for _, good in N.verify((shiki, kansuu, []), res))
