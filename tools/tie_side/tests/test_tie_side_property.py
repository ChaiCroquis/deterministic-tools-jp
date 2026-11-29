"""tie_side の性質テスト(hypothesis)。README「いつも成り立つこと」の 1 文をそのまま検査にする。

いつも成り立つこと: 使った行は、登録した順ごとに区分 A・B・C・D のどれか 1 つにだけ入り、区分 A の行は
どの規則でも丸めた結果が替わらない。区分と替わったかは、その行の金額・率・割る数と、順の式の形と、
規則の半分の扱いだけで決まる(ほかの行にも、行の並びにも依らない)。

3 表を乱数で作る(金額・率・割る数は架空)。derandomize=True で毎回同じ入力列、database=None で例を保存しない。
照合は道具の関数を使わず、このテストの中で別に書く: 正確な値は分数(fractions.Fraction)で持ち、
浮動小数点の値は式の形ごとにここで書き直した式で出し、丸めは分数の床と端数の大小で決める。
道具は Decimal、こちらは分数なので、同じ書き間違いを共有しない。
"""
from __future__ import annotations

import sys
from fractions import Fraction
from math import floor
from pathlib import Path

from hypothesis import HealthCheck, event, given, settings
from hypothesis import strategies as st

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
import tie_side as T  # noqa: E402

# 式の形ごとの浮動小数点の式を、道具とは別に書き直したもの(m 金額 / r 率 / p 百分率 / d 割る数)
別に書いた式 = {
    "金額*率/割る数": lambda m, r, p, d: (m * r) / d,
    "金額/割る数*率": lambda m, r, p, d: (m / d) * r,
    "金額*(率/割る数)": lambda m, r, p, d: m * (r / d),
    "金額*百分率/100/割る数": lambda m, r, p, d: ((m * p) / 100.0) / d,
    "金額*(百分率/100)/割る数": lambda m, r, p, d: (m * (p / 100.0)) / d,
    "金額*百分率/(割る数*100)": lambda m, r, p, d: (m * p) / (d * 100.0),
    "金額*(百分率/(割る数*100))": lambda m, r, p, d: m * (p / (d * 100.0)),
    "金額*(率*100)/(割る数*100)": lambda m, r, p, d: (m * (r * 100.0)) / (d * 100.0),
}
assert set(別に書いた式) == set(T.FORMS)

金額 = st.one_of(st.integers(0, 2_000_000).map(str),
                 st.integers(1, 200).map(lambda n: str(n * 1000)))            # 等級の月額に近い形
率 = st.one_of(st.integers(0, 9999).map(lambda n: f"0.{n:04d}"),              # 小数 4 桁
               st.integers(0, 99999).map(lambda n: f"{n // 1000}.{n % 1000:03d}"),
               st.sampled_from(["0.5", "1", "0.1", "0.25", "0.183", "0.0985"]))
割る数 = st.sampled_from(["1", "2", "2", "2", "3", "4", "5", "7", "8", "10", "200"])
困る行 = st.sampled_from([
    {"金額": "３０００", "率": "0.1", "割る数": "2", "出典": "合成"}, {"金額": "3,000", "率": "0.1", "割る数": "2", "出典": "合成"},
    {"金額": "3000", "率": "10%", "割る数": "2", "出典": "合成"}, {"金額": "3000", "率": "0.1", "割る数": "0", "出典": "合成"},
    {"金額": "3000", "率": "0.1", "割る数": "2", "出典": ""}, {"金額": "-1", "率": "0.1", "割る数": "2", "出典": "合成"},
])


@st.composite
def 三表(draw: st.DrawFn):
    n = draw(st.integers(1, 8))
    rows = [{"id": f"r{i:02d}", "金額": draw(金額), "率": draw(率), "割る数": draw(割る数), "出典": "合成"} for i in range(n)]
    if draw(st.booleans()):
        rows.append({"id": "bad", **draw(困る行)})
    forms = draw(st.lists(st.sampled_from(T.FORMS), min_size=1, max_size=4, unique=True))
    orders = [{"順": f"o{i}", "式の形": f, "理由": "合成", "出典": "合成"} for i, f in enumerate(forms)]
    rules = [{"規則": "捨", "半分の扱い": "切り捨て", "原文": "合成", "出典": "合成"},
             {"規則": "上", "半分の扱い": "切り上げ", "原文": "合成", "出典": "合成"}]
    return draw(st.permutations(rows)), orders, rules


def 有限の小数で書ける(x: Fraction) -> bool:
    q = x.denominator
    for f in (2, 5):
        while q % f == 0:
            q //= f
    return q == 1


def 百分率の字(ritsu: str) -> str:
    """率の字の小数点を右へ 2 桁ずらした字(分数で 100 倍して、小数の字に書き直す)。"""
    hy = Fraction(ritsu) * 100
    digits = 0
    while (hy * 10 ** digits).denominator != 1:
        digits += 1
    whole = int(hy * 10 ** digits)
    if digits == 0:
        return str(whole)
    return f"{whole // 10 ** digits}.{whole % 10 ** digits:0{digits}d}"


def 別に決める(row: dict, form: str):
    """(区分, 切り捨ての規則で替わったか, 切り上げの規則で替わったか)。道具の関数は使わない。"""
    exact = Fraction(row["金額"]) * Fraction(row["率"]) / Fraction(row["割る数"])
    if not 有限の小数で書ける(exact):
        return "D", None, None
    m, r, d = float(row["金額"]), float(row["率"]), float(row["割る数"])
    p = float(百分率の字(row["率"]))
    fp = Fraction(別に書いた式[form](m, r, p, d))
    kubun = "A" if fp == exact else ("B" if fp < exact else "C")

    def marume(x: Fraction, half_up: bool) -> int:
        base, frac = floor(x), x - floor(x)
        return base + 1 if (frac > Fraction(1, 2) or (half_up and frac == Fraction(1, 2))) else base

    def kawari(half_up: bool) -> str:
        diff = marume(fp, half_up) - marume(exact, half_up)
        return {0: "替わらない", 1: "1 多い", -1: "1 少ない"}.get(diff, "それ以外")

    return kubun, kawari(False), kawari(True)


@settings(max_examples=300, derandomize=True, database=None, deadline=None,
          suppress_health_check=[HealthCheck.too_slow])
@given(tables=三表())
def test_いつも成り立つこと_区分は1つで_Aは替わらず_その行だけで決まる(tables) -> None:
    rows, orders, rules = tables
    res = T.run(rows, orders, rules)
    used = [r for r in rows if r["id"] != "bad"]
    assert res.rows_used == len(used)
    form_of = {o["順"]: o["式の形"] for o in orders}
    got = {(g["順"], g["id"]): g["区分"] for g in res.gyou}
    assert len(got) == len(res.gyou) == len(used) * len(orders)          # 行 × 順に 1 つだけ
    changed = {(m["順"], m["規則"], m["id"]): m["替わったか"] for m in res.marume}
    for r in used:
        alone = T.run([r], orders, rules)                                  # ほかの行を全部除いて通す
        for oid, form in form_of.items():
            kubun, sute, age = 別に決める(r, form)
            event(f"区分 {kubun}")
            assert kubun in T.KUBUN
            assert got[(oid, r["id"])] == kubun
            assert [g["区分"] for g in alone.gyou if g["順"] == oid] == [kubun]
            if kubun == "D":
                assert (oid, "捨", r["id"]) not in changed
                continue
            assert changed[(oid, "捨", r["id"])] == sute
            assert changed[(oid, "上", r["id"])] == age
            if kubun == "A":
                assert sute == "替わらない" and age == "替わらない"
    for k in res.kensuu:
        assert k["A"] + k["B"] + k["C"] + k["D"] == len(used)
