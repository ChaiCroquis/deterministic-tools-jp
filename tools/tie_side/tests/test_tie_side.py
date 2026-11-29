"""tie_side のテスト。記事に載せた件数は全て `assert 変数 == 値` で固定する(値が変われば記事も変える)。

ryougaku/ は料額の表(公開されている料率と等級の月額)から utsusu.py で写した 3 表、gousei/ と kowashita/ は架空の表。
件数は Python の倍精度で数えた値で、ほかの言語や表計算の結果ではない。
"""
from __future__ import annotations

import collections
import inspect
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
FX = ROOT / "fixtures"
sys.path.insert(0, str(ROOT))
import tie_side as T  # noqa: E402

K1, K2 = "K1-給与から引く", "K2-現金で支払う"


def load(folder: str, rows: str = "rows.csv", orders: str = "orders.csv", rules: str = "rules.csv"):
    return (T.read_csv(FX / folder / rows), T.read_csv(FX / folder / orders), T.read_csv(FX / folder / rules))


@pytest.fixture(scope="module")
def kenpo():
    return T.run(*load("ryougaku", "rows_kenpo.csv"))


@pytest.fixture(scope="module")
def kaigo():
    return T.run(*load("ryougaku", "rows_kaigo.csv"))


@pytest.fixture(scope="module")
def kounen():
    return T.run(*load("ryougaku", "rows_kounen.csv"))


def table(res) -> dict:
    """順 → half = 半分の行の (A, B, C) / all = 全体の (A, B, C, D) / 規則 = (替わらない, 1 多い, 1 少ない, それ以外, 半分でない行で替わった)。"""
    out = {}
    for k in res.kensuu:
        t = out.setdefault(k["順"], {})
        t["half"] = (k["半分の A"], k["半分の B"], k["半分の C"])
        t["all"] = (k["A"], k["B"], k["C"], k["D"])
        t[k["規則"]] = (k["替わらない"], k["1 多い"], k["1 少ない"], k["それ以外"], k["半分でない行で替わった"])
    return out


def test_measure_ryougaku_table_size(kenpo, kaigo, kounen):
    assert kenpo.rows_total == 7050 and kenpo.rows_used == 7050
    assert kaigo.rows_total == 7050 and kaigo.rows_used == 7050
    assert kounen.rows_total == 96 and kounen.rows_used == 96
    assert 3 * 47 * 50 == 7050 and 3 * 32 == 96
    assert kenpo.orders_used == 8 and kenpo.rules_used == 2
    assert len(kenpo.gyou) == 56400 and len(kenpo.marume) == 112800      # 7050 × 8 と、その 2 倍
    assert not kenpo.betsuwaku and not kaigo.betsuwaku and not kounen.betsuwaku
    years = collections.Counter(g["id"].split("/")[0] for g in kenpo.gyou if g["順"] == "J1")
    assert years == {"R6": 2350, "R7": 2350, "R8": 2350}
    assert len({g["id"].split("/")[1] for g in kenpo.gyou}) == 47
    assert len({g["id"].split("/")[2] for g in kenpo.gyou}) == 50
    assert len({g["id"].split("/")[2] for g in kounen.gyou}) == 32


def test_measure_ryougaku_half_rows(kenpo, kaigo, kounen):
    assert {k["ちょうど半分の行数"] for k in kenpo.kensuu} == {1848}
    assert {k["ちょうど半分の行数"] for k in kaigo.kensuu} == {1540}
    assert {k["ちょうど半分の行数"] for k in kounen.kensuu} == {0}
    assert 7050 - 1848 == 5202


def test_measure_kenpo_by_order(kenpo):
    t = table(kenpo)
    for o in ("J1", "J2", "J3"):
        assert t[o]["half"] == (1792, 30, 26)
        assert t[o]["all"] == (5707, 772, 571, 0)
        assert t[o][K1] == (7024, 26, 0, 0, 0)
        assert t[o][K2] == (7020, 0, 30, 0, 0)
    for o in ("J4", "J6"):
        assert t[o]["half"] == (1565, 59, 224)
        assert t[o]["all"] == (5162, 811, 1077, 0)
        assert t[o][K1] == (6826, 224, 0, 0, 0)
        assert t[o][K2] == (6991, 0, 59, 0, 0)
    for o in ("J5", "J7"):
        assert t[o]["half"] == (1317, 261, 270)
        assert t[o]["all"] == (4192, 1605, 1253, 0)
        assert t[o][K1] == (6780, 270, 0, 0, 0)
        assert t[o][K2] == (6789, 0, 261, 0, 0)
    assert t["J8"]["half"] == (1412, 157, 279)
    assert t["J8"]["all"] == (4506, 1178, 1366, 0)
    assert t["J8"][K1] == (6771, 279, 0, 0, 0)
    assert t["J8"][K2] == (6893, 0, 157, 0, 0)
    assert 30 + 26 == 56 and 1792 + 56 == 1848 and 772 + 571 == 1343


def test_measure_kaigo_by_order(kaigo):
    t = table(kaigo)
    for o in ("J1", "J2", "J3"):
        assert t[o]["half"] == (1532, 8, 0)
        assert t[o]["all"] == (5942, 610, 498, 0)
        assert t[o][K1] == (7050, 0, 0, 0, 0)
        assert t[o][K2] == (7042, 0, 8, 0, 0)
    for o in ("J4", "J6"):
        assert t[o]["half"] == (1400, 67, 73)
        assert t[o][K1] == (6977, 73, 0, 0, 0)
        assert t[o][K2] == (6983, 0, 67, 0, 0)
    for o in ("J5", "J7"):
        assert t[o]["half"] == (1241, 145, 154)
        assert t[o][K1] == (6896, 154, 0, 0, 0)
        assert t[o][K2] == (6905, 0, 145, 0, 0)
    assert t["J8"]["half"] == (1274, 122, 144)
    assert t["J8"][K1] == (6906, 144, 0, 0, 0)
    assert t["J8"][K2] == (6928, 0, 122, 0, 0)


def test_measure_kounen_all_same(kounen):
    for k in kounen.kensuu:
        assert (k["A"], k["B"], k["C"], k["D"]) == (96, 0, 0, 0)
        assert k["替わらない"] == 96
    assert len(kounen.kensuu) == 16      # 順 8 × 規則 2


def test_measure_example_row(kenpo):
    """文書の例の数(月額 58000 × 率 0.0985 ÷ 2)と同じ金額と率の行。"""
    marked = sorted({g["id"] for g in kenpo.gyou if g["例"]})
    assert len(marked) == 6
    assert "R6/秋田/01" in marked
    got = {g["順"]: (g["正確な値"], g["浮動小数点の値"], g["区分"]) for g in kenpo.gyou if g["id"] == "R6/秋田/01"}
    for o in ("J1", "J2", "J3", "J4", "J6", "J8"):
        assert got[o] == ("2856.5", "2856.5", "A")
    for o in ("J5", "J7"):
        assert got[o] == ("2856.5", "2856.4999999999995", "B")
    # 例の印の 6 行は金額と率が同じ字なので、順ごとの値も 6 行とも同じ
    assert {(g["順"], g["浮動小数点の値"]) for g in kenpo.gyou if g["例"]} == {(o, v[1]) for o, v in got.items()}
    m = {(x["順"], x["規則"]): (x["正確な値を丸めた結果"], x["浮動小数点の値を丸めた結果"], x["替わったか"])
         for x in kenpo.marume if x["id"] == "R6/秋田/01"}
    assert m[("J1", K1)] == (2856, 2856, "替わらない")
    assert m[("J1", K2)] == (2857, 2857, "替わらない")
    assert m[("J7", K1)] == (2856, 2856, "替わらない")
    assert m[("J7", K2)] == (2857, 2856, "1 少ない")


def breakdown(res, order: str, kubun: str) -> dict:
    c = collections.Counter()
    for g in res.gyou:
        if g["順"] == order and g["ちょうど半分"] and g["区分"] == kubun:
            y, branch, _ = g["id"].split("/")
            c[(y, branch)] += 1
    return dict(c)


def test_measure_kenpo_breakdown(kenpo):
    up = breakdown(kenpo, "J1", "C")
    assert up == {("R6", "群馬"): 7, ("R8", "山口"): 10, ("R8", "岡山"): 3, ("R8", "福井"): 3, ("R8", "高知"): 3}
    assert sum(v for (y, _), v in up.items() if y == "R8") == 19 and sum(up.values()) == 26
    down = breakdown(kenpo, "J1", "B")
    assert down == {("R6", "大分"): 4, ("R6", "岐阜"): 6, ("R7", "大分"): 4, ("R7", "東京"): 6, ("R7", "茨城"): 2,
                    ("R8", "埼玉"): 2, ("R8", "奈良"): 6}
    assert sum(down.values()) == 30
    up7 = breakdown(kenpo, "J7", "C")
    assert sum(up7.values()) == 270 and len(up7) == 19
    down7 = breakdown(kenpo, "J7", "B")
    assert sum(down7.values()) == 261 and len(down7) == 16


def test_measure_kaigo_breakdown(kaigo):
    assert breakdown(kaigo, "J1", "B") == {("R6", "群馬"): 2, ("R7", "栃木"): 2, ("R8", "新潟"): 4}
    assert breakdown(kaigo, "J1", "C") == {}


def test_measure_orders_fall_into_groups(kenpo, kaigo):
    """浮動小数点の値の並びが全行で同じになる順どうしをまとめる(登録した 8 つが 4 通り)。"""
    for res in (kenpo, kaigo):
        sig = collections.defaultdict(list)
        for o in sorted({g["順"] for g in res.gyou}):
            sig[tuple(g["浮動小数点の値"] for g in res.gyou if g["順"] == o)].append(o)
        assert sorted(sig.values()) == [["J1", "J2", "J3"], ["J4", "J6"], ["J5", "J7"], ["J8"]]


def test_measure_changed_rows_are_half_rows_only(kenpo, kaigo, kounen):
    for res in (kenpo, kaigo, kounen):
        assert sum(k["半分でない行で替わった"] for k in res.kensuu) == 0
        assert sum(k["それ以外"] for k in res.kensuu) == 0
        half = {(g["順"], g["id"]): (g["ちょうど半分"], g["区分"]) for g in res.gyou}
        for m in res.marume:
            h, kubun = half[(m["順"], m["id"])]
            if m["替わったか"] == "1 多い":       # 上へずれた半分の行が、切り捨ての規則で替わる
                assert h and kubun == "C" and m["規則"] == K1
            if m["替わったか"] == "1 少ない":     # 下へずれた半分の行が、切り上げの規則で替わる
                assert h and kubun == "B" and m["規則"] == K2


def test_measure_render_excerpt(kenpo, kaigo, kounen):
    """記事に抜き出した出力の行が、そのままの字で出ること。"""
    out = T.render(kenpo).splitlines()
    assert len(out) == 2305
    for line in [
        "■ 順 J1(式の形: 金額*率/割る数)",
        "  件数 | 行 7050 | ちょうど半分 1848(A 1792 / B 30 / C 26) | 全体 A 5707 / B 772 / C 571 / D 0",
        "  規則 K1-給与から引く | 替わらない 7024 / 1 多い 26 / 1 少ない 0 / それ以外 0 | 半分でない行で替わった 0",
        "  規則 K2-現金で支払う | 替わらない 7020 / 1 多い 0 / 1 少ない 30 / それ以外 0 | 半分でない行で替わった 0",
        "      A | R6/秋田/01 | 正確な値 2856.5 | 浮動小数点の値 2856.5 | 半分 例 | K1-給与から引く 2856 → 2856 替わらない | K2-現金で支払う 2857 → 2857 替わらない",
        "      B | R6/岐阜/12 | 正確な値 7432.5 | 浮動小数点の値 7432.499999999999 | 半分 | K1-給与から引く 7432 → 7432 替わらない | K2-現金で支払う 7433 → 7432 1 少ない",
        "      C | R8/山口/03 | 正確な値 3958.5 | 浮動小数点の値 3958.5000000000005 | 半分 | K1-給与から引く 3958 → 3959 1 多い | K2-現金で支払う 3959 → 3959 替わらない",
        "■ 順 J7(式の形: 金額*(百分率/(割る数*100)))",
        "  件数 | 行 7050 | ちょうど半分 1848(A 1317 / B 261 / C 270) | 全体 A 4192 / B 1605 / C 1253 / D 0",
        "  規則 K1-給与から引く | 替わらない 6780 / 1 多い 270 / 1 少ない 0 / それ以外 0 | 半分でない行で替わった 0",
        "  規則 K2-現金で支払う | 替わらない 6789 / 1 多い 0 / 1 少ない 261 / それ以外 0 | 半分でない行で替わった 0",
        "      B | R6/秋田/01 | 正確な値 2856.5 | 浮動小数点の値 2856.4999999999995 | 半分 例 | K1-給与から引く 2856 → 2856 替わらない | K2-現金で支払う 2857 → 2856 1 少ない",
        "■ 別枠 0 件",
        "■ 行の表 7050 行(使った行 7050 / 別枠 0)/ 順 8 / 規則 2",
    ]:
        assert line in out
    assert kenpo.sha256 == "baec3641aa9a7d70b0089eb982b89436bbd63a4c949493ee794dd18c00c0c21e"
    assert kaigo.sha256 == "37e0d1b0c858f479130eb2eb27d9182f48e62bf2d90805d6d689e8f8d6a904ff"
    assert kounen.sha256 == "64552bb9889a940e494f78fbaeb6f6d342001c4adcee548989175684c6300fde"
    rows = {r["id"]: (r["金額"], r["率"]) for r in T.read_csv(FX / "ryougaku" / "rows_kenpo.csv")}
    assert rows["R6/秋田/01"] == ("58000", "0.0985")
    assert rows["R6/岐阜/12"] == ("150000", "0.0991")
    assert rows["R8/山口/03"] == ("78000", "0.1015")


def test_measure_gousei():
    rows, orders, rules = load("gousei")
    res = T.run(rows, orders, rules)
    assert (res.rows_total, res.rows_used, res.orders_used, res.rules_used) == (9, 9, 2, 2)
    t = table(res)
    assert t["S1"]["half"] == (1, 1, 2) and t["S1"]["all"] == (3, 2, 3, 1)
    assert t["S1"]["K1"] == (6, 2, 0, 0, 0) and t["S1"]["K2"] == (7, 0, 1, 0, 0)
    assert t["S2"]["half"] == (1, 0, 3) and t["S2"]["all"] == (3, 1, 4, 1)
    assert t["S2"]["K1"] == (5, 3, 0, 0, 0) and t["S2"]["K2"] == (8, 0, 0, 0, 0)
    got = {(g["順"], g["id"]): (g["正確な値"], g["浮動小数点の値"], g["区分"]) for g in res.gyou}
    assert got[("S1", "G02")] == ("1903.5", "1903.4999999999998", "B")      # 同じ行が、順を替えると逆へずれる
    assert got[("S2", "G02")] == ("1903.5", "1903.5000000000002", "C")
    assert got[("S1", "G03")] == ("499.5", "499.50000000000006", "C")
    assert got[("S1", "G08")] == ("", "", "D")                              # 1000 × 0.1 ÷ 3 は有限の小数で書けない
    assert all(ok for _, ok in T.verify(rows, orders, rules, res))
    assert len(T.verify(rows, orders, rules, res)) == 5


def test_measure_kowashita():
    rows, orders, rules = load("kowashita")
    res = T.run(rows, orders, rules)
    c = collections.Counter(b["理由"] for b in res.betsuwaku)
    assert c == {"数として読めない": 5, "出典が空": 3, "式の形が一覧に無い": 2, "ちょうど半分の扱いが 2 つの値以外": 2,
                 "同じ行の id が 2 行": 4, "割る数が 0": 1}
    assert set(c) == set(T.REASONS) and len(res.betsuwaku) == 17
    assert (res.rows_total, res.rows_used, res.orders_used, res.rules_used) == (10, 1, 1, 1)


def test_row_order_and_digest():
    rows, orders, rules = load("gousei")
    a = T.run(rows, orders, rules)
    assert a.sha256 == T.run(rows[::-1], orders[::-1], rules[::-1]).sha256
    assert a.sha256 == T.run(rows, orders, rules).sha256
    assert len(a.sha256) == 64
    assert [(m["順"], m["規則"], m["id"]) for m in a.marume] == sorted((m["順"], m["規則"], m["id"]) for m in a.marume)


def test_every_form_is_computed():
    for form in T.FORMS:
        got = T.浮動小数点で計算する(form, "58000", "0.0985", "9.85", "2")
        assert got is not None and got[0].startswith("2856.")
    assert T.浮動小数点で計算する("金額*率", "58000", "0.0985", "9.85", "2") is None
    assert len(T.FORMS) == len(set(T.FORMS)) == 8


def test_no_tolerance_no_ranking():
    """許容幅の引数も、順に点数を付ける欄も持たない。"""
    assert list(inspect.signature(T.run).parameters) == ["rows", "orders", "rules"]
    res = T.run(*load("gousei"))
    keys = set().union(*(k.keys() for k in res.kensuu), *(g.keys() for g in res.gyou), *(m.keys() for m in res.marume))
    for word in ("正しい", "勧め", "点数", "順位", "許容", "原因"):
        assert not any(word in k for k in keys)
    src = (ROOT / "tie_side.py").read_text(encoding="utf-8")
    for name in ("socket", "urllib", "http", "datetime", "time", "glob", "os"):
        assert f"import {name}" not in src


def test_source_check_counts_and_catches():
    src = (ROOT / "tie_side.py").read_text(encoding="utf-8")
    c = T.count_source(src)
    assert c["順の関数の外の浮動小数点の演算"] == 0
    assert c["eval / exec / compile / round の呼び出し"] == 0
    assert c["順の関数の中の浮動小数点の演算"] > 0
    bad = src + "\n\ndef 抜け道(x):\n    return round(float(x) / 2 + 0.5)\n"
    c2 = T.count_source(bad)
    assert c2["順の関数の外の浮動小数点の演算"] == 3      # float( ) と 割り算 と 小数のリテラル
    assert c2["eval / exec / compile / round の呼び出し"] == 1
    assert T.count_source(src + "\nx = eval('1')\n")["eval / exec / compile / round の呼び出し"] == 1


def test_huge_number_goes_to_d():
    rows = [{"id": "H1", "金額": "9" * 400, "率": "0.5", "割る数": "2", "出典": "合成"},
            {"id": "H2", "金額": "1", "率": "0." + "3" * 500, "割る数": "2", "出典": "合成"}]
    res = T.run(rows, [{"順": "S1", "式の形": "金額*率/割る数", "理由": "", "出典": "合成"}],
                [{"規則": "K1", "半分の扱い": "切り捨て", "原文": "", "出典": "合成"}])
    assert [g["区分"] for g in res.gyou] == ["D", "D"]
    assert res.kensuu[0]["D"] == 2 and res.marume == []


@pytest.mark.parametrize("missing", ["rows", "orders", "rules"])
def test_unreadable_tables_stop(missing):
    rows, orders, rules = load("gousei")
    broken = {"rows": rows, "orders": orders, "rules": rules}
    broken[missing] = [{"id": "x"}]
    with pytest.raises(T.TableError):
        T.run(broken["rows"], broken["orders"], broken["rules"])
    with pytest.raises(T.TableError):
        T.read_csv(FX / "gousei" / "無い.csv")


def cli(*args: str):
    p = subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "tie_side.py"), *args],
                       capture_output=True, text=True, encoding="utf-8")
    return p.returncode, p.stdout


def test_cli_exit_codes():
    g, k = FX / "gousei", FX / "kowashita"
    base = ["--orders", str(g / "orders.csv"), "--rules", str(g / "rules.csv")]
    code, out = cli("--rows", str(g / "rows.csv"), *base, "--verify")
    assert code == 3 and out.count(": 合う") == 5 and "合わない" not in out
    assert "環境 Python" in out and "sha256 " in out
    code, out = cli("--rows", str(g / "rows_mubou.csv"), *base, "--verify")
    assert code == 0
    code, out = cli("--rows", str(k / "rows_no_column.csv"), *base)
    assert code == 2
    code, out = cli("--rows", str(k / "rows.csv"), "--orders", str(k / "orders.csv"), "--rules", str(k / "rules.csv"))
    assert code == 3 and "別枠 17 件" in out
    code, out = cli("--rows", str(g / "rows.csv"), *base, "--json")
    assert code == 3 and '"行ごと"' in out
