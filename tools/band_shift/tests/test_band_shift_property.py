"""band_shift の性質テスト(hypothesis)。README「いつも成り立つこと」の 1 文をそのまま検査にする。

いつも成り立つこと: 対と読み方を 1 つ決めると、軸の上のどの値も切れ目のちょうど 1 行に入り、その行に並ぶ
前の版の帯と後の版の帯(と区分)は、その値 1 つを前の版と後の版の帯の表に直に当てた結果と同じになる。

帯の表は乱数で作る(端は小さい整数。等号は 以上 / 超 / 空 と 以下 / 未満 / 空。端はときどき空。帯は重なってもよい)。
確かめる値は、すべての端・隣り合う端のまん中・いちばん下の端より下・いちばん上の端より上。
derandomize=True で毎回同じ入力列を使う。database=None で見つけた例を保存しない。

値を帯に当てる照合は band_shift の関数を使わず、このテストの中で Fraction で別に書く(道具には値を当てる経路が無い。
道具の区間の判定が壊れても、ここで気づけるようにするため)。
"""
from __future__ import annotations

import sys
from fractions import Fraction
from pathlib import Path

from hypothesis import HealthCheck, event, given, settings
from hypothesis import strategies as st

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import band_shift as B  # noqa: E402

端 = st.one_of(st.none(), st.integers(0, 12))


@st.composite
def 帯たち(draw: st.DrawFn, 版: str) -> list[dict[str, str]]:
    out = []
    for i in range(draw(st.integers(1, 4))):
        a, b = draw(端), draw(端)
        if a is not None and b is not None and a > b:
            a, b = b, a
        out.append({"版": 版, "対象": "T", "帯": str(i + 1),
                    "下端": "" if a is None else str(a), "下端の等号": draw(st.sampled_from(["以上", "超", ""])),
                    "上端": "" if b is None else str(b), "上端の等号": draw(st.sampled_from(["以下", "未満", ""])),
                    "返すもの": draw(st.sampled_from(["甲", "乙"])), "出典": "乱数"})
    return out


def 直に当てる(band: dict[str, str], v: Fraction, 空の端: str, 等号: str) -> str:
    """値 1 つを帯 1 つに当てる。'yes' / 'no' / 'maybe'。band_shift の関数は使わない。"""
    r = []
    if band["下端"] == "":
        r.append("yes" if 空の端 == "開いている" else "maybe")
    else:
        lo = Fraction(band["下端"])
        if v != lo:
            r.append("yes" if v > lo else "no")
        elif band["下端の等号"]:
            r.append("yes" if band["下端の等号"] == "以上" else "no")
        else:
            r.append("yes" if 等号 == "下端は以上・上端は未満" else "maybe")
    if band["上端"] == "":
        r.append("yes" if 空の端 == "開いている" else "maybe")
    else:
        hi = Fraction(band["上端"])
        if v != hi:
            r.append("yes" if v < hi else "no")
        elif band["上端の等号"]:
            r.append("yes" if band["上端の等号"] == "以下" else "no")
        else:
            r.append("no" if 等号 == "下端は以上・上端は未満" else "maybe")
    return "no" if "no" in r else ("maybe" if "maybe" in r else "yes")


def 入る行(rows: list[dict], v: Fraction) -> list[dict]:
    got = []
    for r in rows:
        if r["種類"] == "点":
            if Fraction(r["下の端"]) == v:
                got.append(r)
        elif (r["下の端"] == "" or Fraction(r["下の端"]) < v) and (r["上の端"] == "" or v < Fraction(r["上の端"])):
            got.append(r)
    return got


@settings(max_examples=300, derandomize=True, database=None, deadline=None,
          suppress_health_check=[HealthCheck.too_slow])
@given(前=帯たち("v1"), 後=帯たち("v2"),
       空の端=st.sampled_from(["開いている", "書かれていない"]),
       等号=st.sampled_from(["下端は以上・上端は未満", "決めない"]))
def test_いつも成り立つこと_どの値も切れ目の1行に入り_直に当てた結果と同じ(前, 後, 空の端, 等号) -> None:
    pairs = [{"対": "P", "対象": "T", "前の版": "v1", "後の版": "v2", "出典": "乱数"}]
    readings = [{"読み方": "Y", "空の端": 空の端, "等号が空の表": 等号, "根拠": "乱数", "出典": "乱数"}]
    res = B.run(前 + 後, pairs, readings)
    rows = res["切れ目"]
    ends = sorted({Fraction(b[k]) for b in 前 + 後 for k in ("下端", "上端") if b[k] != ""})
    values = list(ends) + [(a + b) / 2 for a, b in zip(ends, ends[1:])]
    values += [ends[0] - 1, ends[-1] + 1] if ends else [Fraction(0)]
    assert len(rows) == 2 * len(ends) + 1
    for v in values:
        hit = 入る行(rows, v)
        assert len(hit) == 1
        r = hit[0]
        want = {}
        for name, bands in (("前", 前), ("後", 後)):
            got = [(b["帯"], 直に当てる(b, v, 空の端, 等号)) for b in bands]
            want[name] = ([n for n, h in got if h == "yes"], [n for n, h in got if h == "maybe"])
        assert (r["前の帯"], r["前の決められない帯"]) == want["前"]
        assert (r["後の帯"], r["後の決められない帯"]) == want["後"]
        f, b = want["前"][0], want["後"][0]
        if want["前"][1] or want["後"][1]:
            cls = "D"
        elif not f and not b:
            cls = "E"
        elif not f or not b:
            cls = "C"
        else:
            cls = "A" if f == b else "B"
        assert r["区分"] == cls
        event(f"区分 {cls}")
