"""open_ends の性質テスト(hypothesis)。README「いつも成り立つこと」の 1 文をそのまま検査にする。

いつも成り立つこと: 端 1 つの区分は、その端の字・欄の名前・向き・軸の種類と、読み方が使う印の登録だけで決まり
(ほかの端にも入力の行の順にも依らない)、どの読み方でも、区分 A + B + C + D + 別枠 = 端の表の行数になる。

端の字は、テストの中で「どう読めるはずか」が分かっている部品から選ぶ(日付の形 / 整数の字 / どちらでもない字 / 印の字)。
期待する区分は、道具の読み取りの関数も当て方の関数も使わずに、部品の種類からテストの中で別に決める。
derandomize=True で毎回同じ入力列を使い、database=None で見つけた例を保存しない。
"""
from __future__ import annotations

import sys
from pathlib import Path

from hypothesis import event, given, settings
from hypothesis import strategies as st

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import open_ends as E  # noqa: E402

# 印の登録(固定)。(印の id, 印の字, 当てる欄, 当てる向き)。同じ端が 2 つに当たらないように組んである
MARKS = [("M遠い未来", "9999-12-31", "", "上"), ("M遠い過去", "1900-01-01", "期間", "下"), ("M字", "OPEN", "", "どちらも"),
         ("M大きい数", "999", "帯", "上"), ("Mゼロ", "0", "帯", "下"), ("Mnull", "null", "帯", "上")]
SHIRUSHI = [{"印のid": i, "印の字": j, "当てる欄": r, "当てる向き": m, "理由": "試験", "出典": "試験"} for i, j, r, m in MARKS]
YOMI = [{"読み方のid": "全部", "使う印": ";".join(m[0] for m in MARKS), "年の取り方": "暦の年", "始まりの月と日": "", "出典": "試験"},
        {"読み方のid": "ゼロ抜き", "使う印": ";".join(m[0] for m in MARKS if m[0] != "Mゼロ"), "年の取り方": "暦の年", "始まりの月と日": "", "出典": "試験"},
        {"読み方のid": "なし", "使う印": "", "年の取り方": "始まりの月と日を指定した年度", "始まりの月と日": "04-02", "出典": "試験"}]

# (字, 種類)。種類 = その字が、印の登録が無いときに何として読めるはずか
日付の字 = st.sampled_from(["2024-04-01", "1960-04-02", "1900-01-01", "9999-12-31", "2000-02-29"]).map(lambda s: (s, "日付"))
整数の字 = st.sampled_from(["0", "30", "200", "999", "-5"]).map(lambda s: (s, "整数"))
ほかの字 = st.sampled_from(["OPEN", "null", "未定", "", "2024-02-30", "1.5", "2024/04/01"]).map(lambda s: (s, "ほか"))


def 期待(ji: str, shurui: str, ran: str, muki: str, jiku: str, use: set[str]) -> str:
    """部品の種類から区分を決める(道具の関数を使わない)。"""
    hit = [i for i, j, r, m in MARKS if i in use and j == ji and r in ("", ran) and m in ("どちらも", muki)]
    if hit:
        return "C:" + hit[0]
    if jiku == "日付" and shurui == "日付":
        return "A:"
    if jiku == "数" and shurui == "整数":
        return "B:"
    return "D:"


@st.composite
def 端(draw: st.DrawFn, i: int):
    ji, shurui = draw(st.one_of(日付の字, 整数の字, ほかの字))
    e = {"行のid": f"r{i}", "項目": draw(st.sampled_from(["甲", "乙", "丙"])), "欄の名前": draw(st.sampled_from(["期間", "帯", "別の欄"])),
         "向き": draw(st.sampled_from(["下", "上"])), "端の字": ji, "軸の種類": draw(st.sampled_from(["日付", "数"])),
         "出典": draw(st.sampled_from(["メモ L3", "メモ L7", ""]))}
    return e, shurui


@settings(max_examples=300, derandomize=True, database=None, deadline=None)
@given(data=st.data())
def test_いつも成り立つこと_端の区分は端の字と登録だけで決まり_区分と別枠を足すと行数になる(data) -> None:
    n = data.draw(st.integers(0, 8))
    made = [data.draw(端(i)) for i in range(n)]
    hashi = list(data.draw(st.permutations([m[0] for m in made])))
    res = E.narabu(hashi, SHIRUSHI, YOMI)
    ok = [(e, s) for e, s in made if e["出典"]]                         # 出典が空の端は別枠へ(区分に入らない)
    assert res["端の側の別枠の数"] == n - len(ok)
    for y in res["読み方"]:
        use = set(y["使う印"])
        want = {e["行のid"]: 期待(e["端の字"], s, e["欄の名前"], e["向き"], e["軸の種類"], use) for e, s in ok}
        got = {x["行のid"]: f"{x['区分'][0]}:{x['当たった印']}" for x in y["出力1"]}
        assert got == want                                              # 区分は、作るときに決めた種類と同じ
        assert sum(y["区分の数"].values()) + res["端の側の別枠の数"] == n == res["端の表の行数"]
        assert y["全部の欄の棚"]["端の数"] == sum(1 for v in want.values() if v == "A:")
        # ほかの端に依らない: 1 つだけで通しても同じ区分になる
        for e, _ in ok:
            one = next(z for z in E.narabu([e], SHIRUSHI, YOMI)["読み方"] if z["読み方のid"] == y["読み方のid"])
            assert f"{one['出力1'][0]['区分'][0]}:{one['出力1'][0]['当たった印']}" == want[e["行のid"]]
    # 行の順に依らない / 検算も合う
    assert E.to_json(E.narabu(hashi[::-1], SHIRUSHI[::-1], YOMI[::-1])) == E.to_json(res)
    assert all(good for _, good in E.verify((hashi, SHIRUSHI, YOMI, []), res))
    zenbu = next(y for y in res["読み方"] if y["読み方のid"] == "全部")
    event("印に当たった端あり" if zenbu["区分の数"][E.K_C] else "印に当たった端なし")
    event("読めない端あり" if zenbu["区分の数"][E.K_D] else "読めない端なし")
