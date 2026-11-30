"""era_shelf の性質テスト(hypothesis)。README「いつも成り立つこと」の 1 文をそのまま検査にする。

いつも成り立つこと: 使った行は、比べ方ごとに、取った印 1 つにつき区分 A・B・C のどれか 1 つにだけ入り、
印の無い行は D に 1 回だけ入る。区分は、その行の文字列と日付と、登録した元号の差・書き方・比べ方だけで決まり、
ほかの行には左右されない。

行の文字列は、部品(印の字と、印にならない字)を乱数でつないで作る。つなぐときに、どの部品が印で、
何年を指すかをテストの側で控えておく。照合は道具の scan / year_of / run を使わずに、控えた年と日付から
テストの中で別に計算する(道具の読み方が壊れても、このテストで気づけるようにするため)。

derandomize=True で毎回同じ入力列を使い、database=None で見つけた例を保存しない。
"""
from __future__ import annotations

import sys
from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import era_shelf as E  # noqa: E402

ERAS = [{"元号": "令和", "略記": "R", "差": "2018", "出典": "性質テスト"},
        {"元号": "平成", "略記": "H", "差": "1988", "出典": "性質テスト"}]
BASE = {"令和": 2018, "平成": 1988, "R": 2018, "H": 1988}
WRITINGS = [
    {"書き方": "P1", "形": "元号+数+年+月分", "数の字": "全角", "読み": "性質テスト", "出典": "性質テスト"},
    {"書き方": "P2", "形": "元号+数+年+月分", "数の字": "半角", "読み": "性質テスト", "出典": "性質テスト"},
    {"書き方": "P3", "形": "元号+数+年度", "数の字": "半角", "読み": "性質テスト", "出典": "性質テスト"},
    {"書き方": "P4", "形": "略記+数", "数の字": "半角", "読み": "性質テスト", "出典": "性質テスト"},
    {"書き方": "P5", "形": "元号+数+年+法令の種類+第", "数の字": "半角", "読み": "性質テスト", "出典": "性質テスト"},
    {"書き方": "P6", "形": "元号+数+年度", "数の字": "元", "読み": "性質テスト", "出典": "性質テスト"},
]
ZEN = str.maketrans("0123456789", "０１２３４５６７８９")

# 印にならない字(前後に置いても、印の読み方を変えない字だけ。空白と記号で区切る)
つなぎ = st.sampled_from([" 架空市 ", "(注記) ", " の表 ", " hyou_r8ippan3.xlsx ", " XR7 ", " p.12 ", " ／ ", " 〜 "])


@st.composite
def 印の部品(draw):
    """(字, 書き方の id, 西暦) を返す。西暦はテストの側で、元号の始まりの年から数えて出す。"""
    kind = draw(st.sampled_from(["P1", "P2", "P3", "P4", "P5", "P6"]))
    n = draw(st.integers(1, 40))
    month = draw(st.integers(1, 12))
    if kind == "P4":
        ab = draw(st.sampled_from(["R", "H"]))
        return (f"{ab}{n}", kind, BASE[ab] + n)
    era = draw(st.sampled_from(["令和", "平成"]))
    if kind == "P1":
        return (f"{era}{str(n).translate(ZEN)}年{str(month).translate(ZEN)}月分", kind, BASE[era] + n)
    if kind == "P2":
        return (f"{era}{n}年{month}月分", kind, BASE[era] + n)
    if kind == "P3":
        return (f"{era}{n}年度", kind, BASE[era] + n)
    if kind == "P5":
        law = draw(st.sampled_from(["法律", "政令", "省令"]))
        return (f"{era}{n}年{law}第", kind, BASE[era] + n)
    return (f"{era}元年度", kind, BASE[era] + 1)


@st.composite
def 行(draw, i):
    parts = draw(st.lists(印の部品(), max_size=3))
    text = draw(つなぎ)
    for p in parts:
        text += p[0] + draw(つなぎ)
    y = draw(st.integers(1990, 2060))
    m = draw(st.integers(1, 12))
    d = draw(st.integers(1, 28))
    return ({"id": f"r{i:02d}", "文字列": text, "日付": f"{y:04d}-{m:02d}-{d:02d}", "出典": "性質テスト"},
            [(p[1], p[2]) for p in parts], (y, m))


@st.composite
def 表(draw):
    n = draw(st.integers(1, 6))
    return [draw(行(i)) for i in range(n)]


@st.composite
def 比べ方(draw):
    out = []
    for i in range(draw(st.integers(1, 3))):
        fiscal = draw(st.booleans())
        out.append({"比べ方": f"C{i}", "年の取り方": "始まりの月を指定した年度" if fiscal else "暦の年",
                    "始まりの月": str(draw(st.integers(1, 12))) if fiscal else "",
                    "印の取り方": draw(st.sampled_from(["先頭", "全部"])), "出典": "性質テスト"})
    return out


def 期待(parts, ym, c):
    """テストの側の照合。道具の関数は使わない。"""
    y, m = ym
    if c["年の取り方"] == "始まりの月を指定した年度" and m < int(c["始まりの月"]):
        y -= 1
    taken = parts[:1] if c["印の取り方"] == "先頭" else parts
    if not parts:
        return [("印なし", "D")]
    return sorted((wid, "A" if y == my else ("B" if y < my else "C")) for wid, my in taken)


@settings(max_examples=300, derandomize=True, database=None, deadline=None)
@given(表(), 比べ方())
def test_each_taken_mark_gets_exactly_one_class_and_rows_are_independent(table, compares):
    rows = [t[0] for t in table]
    result = E.run(rows, ERAS, WRITINGS, compares)
    assert result["別枠"] == []
    for row, parts, ym in table:
        alone = E.run([row], ERAS, WRITINGS, compares)
        for c in compares:
            got = sorted((j["書き方"], j["区分"]) for j in result["区分"]
                         if j["id"] == row["id"] and j["比べ方"] == c["比べ方"])
            want = 期待(parts, ym, c)
            assert got == want
            assert all(k in ("A", "B", "C", "D") for _, k in got)
            # ほかの行を全部除いて通しても同じ
            got_alone = sorted((j["書き方"], j["区分"]) for j in alone["区分"] if j["比べ方"] == c["比べ方"])
            assert got_alone == got
    # 件数の合計も、テストの側で数えた数と同じ
    for c in compares:
        n_d = sum(1 for _, parts, _ in table if not parts)
        n_marks = sum(len(parts[:1] if c["印の取り方"] == "先頭" else parts) for _, parts, _ in table)
        js = [j for j in result["区分"] if j["比べ方"] == c["比べ方"]]
        assert sum(1 for j in js if j["区分"] == "D") == n_d
        assert sum(1 for j in js if j["区分"] != "D") == n_marks
