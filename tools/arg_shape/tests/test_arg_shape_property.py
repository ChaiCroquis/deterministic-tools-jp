"""arg_shape の性質テスト(hypothesis)。README「いつも成り立つこと」の 1 文をそのまま検査にする。

いつも成り立つこと: 字の表のどの字も、読み手ごとにちょうど 1 行になり、その行の落ちた型は、試す順を 1 段目から
当てて最初に通った段の型と同じで、行に載る字は渡した字と 1 字も違わない。

字は乱数で作る(数字・符号・区切り・全角・空白・語のかけらを混ぜた字と、何でもありの字)。読み手も乱数で作る
(試す順は型の並べ替え、読み方は 2 通り)。derandomize=True で毎回同じ 300 通りを通す。

照合は道具の関数を使わず、この試験の中で別に書く。「処理系に任せる」は処理系の読みを直に呼び、
「書かれた形だけ」は正規表現を使わずに 1 字ずつ見る。上流の 8 行(parse_val)を写したものとも比べる。
"""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import arg_shape as A  # noqa: E402

形の表 = A.表を読む(ROOT / "fixtures" / "gousei" / "katachi.csv", A.形の表の列)
半角 = "0123456789"


def 写した八行(s):
    """上流の説明どおりの順を、試験の側で写したもの(道具は使わない)。"""
    if s.lower() in ("true", "false"): return s.lower() == "true"
    try: return date.fromisoformat(s)
    except ValueError: pass
    try: return int(s)
    except ValueError: pass
    try: return float(s)
    except ValueError: return s


def 型の名前(v) -> str:
    if isinstance(v, bool): return "真偽"
    if isinstance(v, date): return "日付"
    if isinstance(v, int): return "整数"
    if isinstance(v, float): return "小数"
    return "文字列"


def 別に読む_処理系(型: str, s: str) -> bool:
    if 型 == "真偽":
        return s.lower() in ("true", "false")
    try:
        {"日付": date.fromisoformat, "整数": int, "小数": float}[型](s)
        return True
    except ValueError:
        return False


def 数字だけ(s: str) -> bool:
    return s != "" and all(c in 半角 for c in s)


def 別に読む_書かれた形(型: str, s: str) -> bool:
    if 型 == "真偽":
        return s == "true" or s == "false"
    if 型 == "日付":
        if len(s) != 10 or s[4] != "-" or s[7] != "-" or not 数字だけ(s[:4] + s[5:7] + s[8:]):
            return False
        y, m, d = (sum(半角.index(c) * 10 ** i for i, c in enumerate(reversed(p))) for p in (s[:4], s[5:7], s[8:]))
        if y < 1 or not 1 <= m <= 12:
            return False
        うるう = y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)
        return 1 <= d <= [31, 29 if うるう else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][m - 1]
    体 = s[1:] if s[:1] == "-" else s
    if 型 == "整数":
        return s == "0" or (数字だけ(体) and 体[0] != "0")
    if 型 == "小数":
        if 体.count(".") != 1:
            return False
        前, 後 = 体.split(".")
        return 数字だけ(前) and 数字だけ(後) and (前 == "0" or 前[0] != "0")
    raise AssertionError(型)


かけら = list("0123456789") * 3 + list("-+., _/:eETWx") + list("０１２６　ｅ") + ["\u0663", "true", "False", "nan", "inf", "Infinity", "2026", "06", "01", "W23"]
字 = st.one_of(
    st.lists(st.sampled_from(かけら), max_size=10).map("".join),
    st.from_regex(r"[0-9]{8}", fullmatch=True),
    st.from_regex(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", fullmatch=True),
    st.from_regex(r"-?[0-9]{1,6}(\.[0-9]{1,3})?", fullmatch=True),
    st.text(max_size=8),
)
試す順 = st.lists(st.sampled_from(A.型の名前[:4]), unique=True, max_size=4).map(lambda xs: xs + ["文字列"])


@st.composite
def 入力(draw: st.DrawFn):
    字の列 = draw(st.lists(字, min_size=1, max_size=8))
    字の表 = [{"字のid": f"j{i:02d}", "欄": "架空の欄", "字": s, "理由": "乱数", "出典": "合成"} for i, s in enumerate(字の列)]
    読み手 = [{"読み手": f"y{i}", "試す順": ">".join(draw(試す順)), "読み方": draw(st.sampled_from(A.読み方の名前)),
            "根拠": "乱数", "出典": "合成"} for i in range(draw(st.integers(1, 3)))]
    return 字の表, 読み手


@settings(max_examples=300, derandomize=True, database=None, deadline=None)
@given(入力())
def test_いつも成り立つこと_どの字も読み手ごとに1行で_最初に通った段の型に落ち_字は変わらない(表) -> None:
    字の表, 読み手 = 表
    r = A.並べる(字の表, 読み手, 形の表)
    assert r["別枠"] == []
    for y in 読み手:
        順 = y["試す順"].split(">")
        別に読む = 別に読む_処理系 if y["読み方"] == "処理系に任せる" else 別に読む_書かれた形
        for j in 字の表:
            行 = [x for x in r["行"] if x["読み手"] == y["読み手"] and x["字のid"] == j["字のid"]]
            assert len(行) == 1                                             # ちょうど 1 行
            x = 行[0]
            assert [ord(c) for c in x["字"]] == [ord(c) for c in j["字"]]   # 字は 1 字も変わらない
            段 = next(i for i, t in enumerate(順, start=1) if t == "文字列" or 別に読む(t, j["字"]))
            assert (x["型"], x["段"]) == (順[段 - 1], 段)                   # 最初に通った段の型
            assert len(x["形"]) >= 1 and x["区分"] in A.区分の名前
            assert (x["型"] == "文字列") == (x["区分"] in ("C", "D"))
            if y["読み方"] == "書かれた形だけ" or x["型"] == "文字列":
                assert x["値の字"] == j["字"]                               # 書かれた形だけなら、字に戻すと同じ
            if y["読み方"] == "処理系に任せる" and 順 == ["真偽", "日付", "整数", "小数", "文字列"]:
                assert x["型"] == 型の名前(写した八行(j["字"]))             # 上流の順を写した 8 行と同じ型
    for y in r["読み手ごと"]:
        assert sum(y["区分"].values()) == sum(y["型"].values()) == len(字の表)
