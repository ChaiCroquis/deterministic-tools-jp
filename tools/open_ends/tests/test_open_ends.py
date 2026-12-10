"""open_ends の試験。合成の表で区分・補助の印・別枠を踏み、私の記録から写した表で記事に載せる数を固定する。"""
from __future__ import annotations

import ast
import csv
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import open_ends as E  # noqa: E402

FX = ROOT / "fixtures"
TSUI_G = [("tekiyou_from", "tekiyou_to"), ("cells.長さ_下", "cells.長さ_上")]
TSUI_S = [("valid_from", "valid_to"), ("known_from", "known_to"), ("cells.下限", "cells.上限"),
          ("cells.w_from", "cells.w_to"), ("cells.期間_from", "cells.期間_to")]


def load(name: str):
    d = FX / name
    return (E.read_csv(str(d / "hashi.csv"), E.H_HASHI), E.read_csv(str(d / "shirushi.csv"), E.H_SHIRUSHI),
            E.read_csv(str(d / "yomikata.csv"), E.H_YOMI))


def yomi(res: dict, yid: str) -> dict:
    return next(y for y in res["読み方"] if y["読み方のid"] == yid)


@pytest.fixture(scope="module")
def gousei():
    return E.narabu(*load("gousei"), TSUI_G)


@pytest.fixture(scope="module")
def shutten():
    return E.narabu(*load("shutten"), TSUI_S)


# ---- 合成の表 ----

def test_gousei_size(gousei) -> None:
    assert gousei["端の表の行数"] == 38
    assert gousei["行のidの数"] == 19
    assert gousei["項目の数"] == 4
    assert gousei["別枠"] == []


def test_gousei_kubun_all_four(gousei) -> None:
    y = yomi(gousei, "暦_0は実際の端")
    assert y["区分の数"] == {E.K_A: 12, E.K_B: 12, E.K_C: 12, E.K_D: 2}
    assert y["印を読まない区分の数"] == {E.K_A: 18, E.K_B: 14, E.K_C: 0, E.K_D: 6}
    assert y["補助の数"] == {"登録が無ければ日付として読めていた": 6, "登録が無ければ数として読めていた": 2, "同じ行の反対の端も印": 2}


def test_gousei_zero_as_mark_moves_only_numbers(gousei) -> None:
    a, b = yomi(gousei, "暦_0は実際の端"), yomi(gousei, "暦_0も印")
    assert b["区分の数"] == {E.K_A: 12, E.K_B: 10, E.K_C: 14, E.K_D: 2}
    assert b["補助の数"]["登録が無ければ数として読めていた"] == 4
    assert b["補助の数"]["同じ行の反対の端も印"] == 4          # t04 の 0 と 999 が両方とも印になる
    assert a["棚"] == b["棚"]                                # 数の印は日付の棚を動かさない


def test_gousei_each_row_kubun(gousei) -> None:
    y = yomi(gousei, "暦_0は実際の端")
    got = {(x["行のid"], x["向き"]): (x["区分"][0], x["当たった印"]) for x in y["出力1"]}
    assert got[("p03", "上")] == ("C", "遠い未来の日付")
    assert got[("p04", "下")] == ("C", "遠い過去の日付")
    assert got[("p06", "上")] == ("C", "文字列のOPEN")
    assert got[("p07", "上")] == ("D", "")
    assert got[("t03", "上")] == ("C", "大きい数の999")
    assert got[("t01", "下")] == ("B", "")
    assert got[("t05", "上")] == ("C", "分のnull")
    assert got[("t06", "上")] == ("D", "")
    assert got[("c01.c0", "下")] == ("C", "長さ_下のnull")
    assert got[("s02", "上")] == ("A", "")


def test_gousei_shelf_with_and_without_marks(gousei) -> None:
    y = yomi(gousei, "暦_0は実際の端")
    t, t0 = y["棚"]["selector.生年月日"], y["印を読まない棚"]["selector.生年月日"]
    assert (t["最初の年"], t["最後の年"], t["段の数"], t["端の数"]) == (1960, 1961, 2, 4)
    assert (t0["最初の年"], t0["最後の年"], t0["段の数"], t0["端の数"]) == (1900, 9999, 8100, 6)
    assert t0["端が0の段の数"] == 8096
    assert y["端なしの段"]["selector.生年月日"] == {"遠い未来の日付": 1, "遠い過去の日付": 1}
    assert y["端なしの段"]["tekiyou_to"] == {"文字列のOPEN": 1, "遠い未来の日付": 2}


def test_gousei_empty_registration_puts_date_shaped_marks_into_a(gousei) -> None:
    y = yomi(gousei, "印を登録しない")
    assert y["区分の数"] == {E.K_A: 18, E.K_B: 14, E.K_C: 0, E.K_D: 6}
    assert y["棚"] == y["印を読まない棚"]
    z = y["全部の欄の棚"]
    assert (z["最初の年"], z["最後の年"]) == (1900, 9999)        # 棚の両端が、印の年まで延びる
    assert z["最初の年の段の端の数"] == 3 and z["最後の年の段の端の数"] == 3


def test_gousei_nendo(gousei) -> None:
    y = yomi(gousei, "年度_0は実際の端")
    t = y["棚"]["selector.生年月日"]
    assert [(d["年"], d["下"], d["上"]) for d in t["段"]] == [(1960, 1, 2), (1961, 1, 0)]   # 1961-04-01 は 1960 年度
    assert y["印を読まない棚"]["selector.生年月日"]["最初の年"] == 1899                        # 1900-01-01 は 1899 年度


def test_gousei_pairs(gousei) -> None:
    y = yomi(gousei, "暦_0は実際の端")
    t = {p["対"]: p for p in y["対"]}
    assert t["tekiyou_from=tekiyou_to"]["組"] == {"下 A × 上 A": 2, "下 A × 上 C": 2, "下 A × 上 D": 1, "下 C × 上 A": 1, "下 C × 上 C": 1}
    assert [(d["年"], d["下"]) for d in t["tekiyou_from=tekiyou_to"]["上だけ印を下の端の年で"]] == [(2024, 1), (2025, 1)]
    assert t["帯.分"]["組"] == {"下 B × 上 B": 2, "下 B × 上 C": 3, "下 B × 上 D": 1}


def test_gousei_verify_and_order(gousei) -> None:
    inputs = (*load("gousei"), TSUI_G)
    assert all(good for _, good in E.verify(inputs, gousei))
    h, s, y = load("gousei")
    assert E.render(E.narabu(h[::-1], s[::-1], y[::-1], TSUI_G[::-1])) == E.render(gousei)


# ---- 崩した表 ----

def test_kowashita_six_betsuwaku() -> None:
    res = E.narabu(*load("kowashita"), TSUI_G)
    assert res["端の表の行数"] == 44 and res["別枠を除いた端の数"] == 38
    assert res["別枠の数"] == {E.B_SHUTTEN: 1, E.B_MUKI: 1, E.B_JIKU: 1, E.B_FUTATSU: 1, E.B_ATARANAI: 3, E.B_NIKAI: 2}
    assert all(n >= 1 for n in res["別枠の数"].values())
    for y in res["読み方"]:
        assert not any(x["行のid"].startswith("x") for x in y["出力1"])       # 別枠の端はどの区分にも入らない
        assert sum(y["区分の数"].values()) == 38
    assert all(good for _, good in E.verify((*load("kowashita"), TSUI_G), res))


@pytest.mark.parametrize("patch, word", [
    (lambda s, y: s.append(dict(s[0])), "印の id"),
    (lambda s, y: s[0].update({"当てる向き": "右"}), "当てる向き"),
    (lambda s, y: s[0].update({"出典": " "}), "出典"),
    (lambda s, y: y[0].update({"使う印": "無い印"}), "登録に無い印"),
    (lambda s, y: y[0].update({"年の取り方": "会計の年"}), "年の取り方"),
    (lambda s, y: y[2].update({"始まりの月と日": "4/2"}), "始まりの月と日"),
    (lambda s, y: y[2].update({"始まりの月と日": "02-30"}), "始まりの月と日"),
    (lambda s, y: y.clear(), "読み方"),
])
def test_yomenai(patch, word) -> None:
    h, s, y = load("gousei")
    patch(s, y)
    with pytest.raises(E.Yomenai, match=word):
        E.narabu(h, s, y)


def test_exit_codes(tmp_path, capsys) -> None:
    g = FX / "gousei"
    base = ["--hashi", str(g / "hashi.csv"), "--shirushi", str(g / "shirushi.csv"), "--yomikata", str(g / "yomikata.csv")]
    assert E.main([*base, "--ryaku", "--verify"]) == 3
    assert "検算 5" in capsys.readouterr().out
    assert E.main([*base, "--tsui", "a-b"]) == 2
    bad = tmp_path / "h.csv"
    bad.write_text("行のid,項目\n", encoding="utf-8")
    assert E.main(["--hashi", str(bad), *base[2:]]) == 2
    # 印に当たる端も読めない端も無い表は 0
    h, s, y = tmp_path / "hashi.csv", tmp_path / "s.csv", tmp_path / "y.csv"
    h.write_text(",".join(E.H_HASHI) + "\na,甲,k,下,2020-01-01,日付,メモ 1\na,甲,k,上,2021-01-01,日付,メモ 1\n", encoding="utf-8")
    s.write_text(",".join(E.H_SHIRUSHI) + "\n", encoding="utf-8")
    y.write_text(",".join(E.H_YOMI) + "\n読み,,暦の年,,メモ 2\n", encoding="utf-8")
    assert E.main(["--hashi", str(h), "--shirushi", str(s), "--yomikata", str(y), "--verify"]) == 0


def test_yomu() -> None:
    assert E.yomu_hi("2024-02-30") is None and E.yomu_hi("2024-2-3") is None and E.yomu_hi("INF") is None
    assert E.yomu_hi("9999-12-31") is not None            # 日付の形をした印は、日付として読めてしまう
    assert E.yomu_kazu("200") == 200 and E.yomu_kazu("-3") == -3
    assert E.yomu_kazu("1.5") is None and E.yomu_kazu("null") is None and E.yomu_kazu("") is None


def test_source_has_no_today_no_float_no_farthest_date() -> None:
    tree = ast.parse((ROOT / "open_ends.py").read_text(encoding="utf-8"))
    calls = [n.func.id if isinstance(n.func, ast.Name) else n.func.attr for n in ast.walk(tree)
             if isinstance(n, ast.Call) and isinstance(n.func, (ast.Name, ast.Attribute))]
    assert not {"float", "today", "now", "eval", "exec"} & set(calls)
    attrs = [n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)]
    assert "max" not in attrs and "min" not in attrs       # date.max / date.min を自分で持たない


# ---- 私の記録から写した表(記事に載せる数。値が変われば記事も変える) ----

def test_measure_shutten_size(shutten) -> None:
    assert shutten["端の表の行数"] == 10300
    assert shutten["行のidの数"] == 3309
    assert shutten["項目の数"] == 45
    assert shutten["印の登録の数"] == 11
    assert all(n == 0 for n in shutten["別枠の数"].values())


def test_measure_shutten_kubun(shutten) -> None:
    a, b = yomi(shutten, "0は実際の端"), yomi(shutten, "0も印")
    assert a["区分の数"] == {E.K_A: 7384, E.K_B: 850, E.K_C: 2066, E.K_D: 0}
    assert b["区分の数"] == {E.K_A: 7384, E.K_B: 819, E.K_C: 2097, E.K_D: 0}
    assert a["印を読まない区分の数"] == b["印を読まない区分の数"] == {E.K_A: 7395, E.K_B: 862, E.K_C: 0, E.K_D: 2043}
    assert a["補助の数"] == {"登録が無ければ日付として読めていた": 11, "登録が無ければ数として読めていた": 12, "同じ行の反対の端も印": 12}
    assert b["補助の数"] == {"登録が無ければ日付として読めていた": 11, "登録が無ければ数として読めていた": 43, "同じ行の反対の端も印": 22}
    assert len(a["使う印"]) == 9 and len(b["使う印"]) == 11


def test_measure_shutten_marks_by_column(shutten) -> None:
    b = yomi(shutten, "0も印")
    got = {(x["欄の名前"], x["印のid"]): (x["端の数"], x["項目の数"]) for x in b["欄と印"]}
    assert got == {
        ("known_to", "INFの字"): (1681, 45), ("valid_to", "INFの字"): (331, 37),
        ("selector.生年月日", "遠い過去の日付"): (5, 4), ("selector.生年月日", "遠い未来の日付"): (6, 4),
        ("selector.離職時年齢", "年齢の200"): (5, 1), ("selector.算定基礎期間年", "期間の200"): (7, 1),
        ("selector.離職時年齢", "年齢の0"): (23, 4), ("selector.算定基礎期間年", "期間の0"): (8, 1),
        ("cells.下限", "下限のnull"): (9, 2), ("cells.上限", "上限のnull"): (9, 2),
        ("cells.w_to", "w_toのnull"): (12, 1), ("cells.期間_from", "期間_fromのnull"): (1, 1),
    }
    assert b["印を使う項目の数"] == 45
    a = yomi(shutten, "0は実際の端")
    assert len(a["欄と印"]) == 10 and len(b["欄と印"]) == 12


def test_measure_shutten_birth_shelf(shutten) -> None:
    a = yomi(shutten, "0は実際の端")
    t, t0 = a["棚"]["selector.生年月日"], a["印を読まない棚"]["selector.生年月日"]
    assert (t["最初の年"], t["最後の年"], t["段の数"], t["端の数"], t["端が0の段の数"]) == (1927, 1956, 30, 81, 9)
    assert (t["最初の年の段の端の数"], t["最後の年の段の端の数"]) == (2, 9)
    assert (t0["最初の年"], t0["最後の年"], t0["段の数"], t0["端の数"], t0["端が0の段の数"]) == (1800, 2200, 401, 92, 378)
    assert (t0["最初の年の段の端の数"], t0["最後の年の段の端の数"]) == (5, 6)
    assert a["端なしの段"]["selector.生年月日"] == {"遠い未来の日付": 6, "遠い過去の日付": 5}
    assert sum(a["端なしの段"]["selector.生年月日"].values()) == 11
    # 印を読まない棚で、実際の端が在る段の間に立つ、端が 0 の年のかたまり
    zero = [d["年"] for d in t0["段"] if d["下"] + d["上"] == 0]
    assert sum(1 for y in zero if 1801 <= y <= 1926) == 126 and sum(1 for y in zero if 1957 <= y <= 2199) == 243
    assert 126 + 243 + 9 == 378


def test_measure_shutten_all_columns_shelf(shutten) -> None:
    a = yomi(shutten, "0は実際の端")
    z, z0 = a["全部の欄の棚"], a["印を読まない全部の欄の棚"]
    assert (z["最初の年"], z["最後の年"], z["段の数"], z["端の数"]) == (1927, 2029, 103, 7384)
    assert (z0["最初の年"], z0["最後の年"], z0["段の数"], z0["端の数"]) == (1800, 2200, 401, 7395)
    assert a["棚"]["valid_to"]["端の数"] == 1350 and sum(a["端なしの段"]["valid_to"].values()) == 331
    assert a["棚"]["valid_to"]["段の数"] == 33
    assert a["印を読まない区分の数"][E.K_D] - 31 == 2012          # INF の字の端(known_to 1681 + valid_to 331)
    assert "known_to" not in a["棚"] and sum(a["端なしの段"]["known_to"].values()) == 1681
    assert a["印を読まない棚"]["valid_to"] == a["棚"]["valid_to"]      # INF の字は日付として読めないので、棚は動かない
    assert a["印を読まない区分の数"][E.K_D] == 1681 + 331 + 9 + 9 + 12 + 1


def test_measure_shutten_pairs(shutten) -> None:
    a, b = yomi(shutten, "0は実際の端"), yomi(shutten, "0も印")
    ta, tb = {p["対"]: p for p in a["対"]}, {p["対"]: p for p in b["対"]}
    assert ta["selector.生年月日"]["行の数"] == 46
    assert ta["selector.生年月日"]["組"] == {"下 A × 上 A": 35, "下 A × 上 C": 6, "下 C × 上 A": 5}
    assert ta["selector.離職時年齢"]["組"] == {"下 B × 上 B": 70, "下 B × 上 C": 5}
    assert tb["selector.離職時年齢"]["組"] == {"下 B × 上 B": 52, "下 C × 上 B": 18, "下 C × 上 C": 5}
    assert tb["selector.離職時年齢"]["行の数"] == 75
    assert ta["selector.算定基礎期間年"]["組"] == {"下 B × 上 B": 32, "下 B × 上 C": 7}
    assert tb["selector.算定基礎期間年"]["組"] == {"下 B × 上 B": 24, "下 B × 上 C": 7, "下 C × 上 B": 8}
    assert tb["selector.算定基礎期間年"]["行の数"] == 39
    assert ta["cells.下限=cells.上限"]["組"] == {"下 B × 上 B": 272, "下 B × 上 C": 3, "下 C × 上 B": 3, "下 C × 上 C": 6}
    assert ta["cells.w_from=cells.w_to"]["組"] == {"下 B × 上 B": 36, "下 B × 上 C": 12}
    assert ta["cells.期間_from=cells.期間_to"]["組"] == {"下 A × 上 A": 1295, "下 C × 上 A": 1}
    assert [(d["年"], d["下"] + d["上"]) for d in ta["cells.期間_from=cells.期間_to"]["下だけ印を上の端の年で"]] == [(1958, 1)]
    assert ta["valid_from=valid_to"]["組"] == {"下 A × 上 A": 1350, "下 A × 上 C": 331}


def test_measure_shutten_open_valid_to_by_start_year(shutten) -> None:
    a = yomi(shutten, "0は実際の端")
    t = {p["対"]: p for p in a["対"]}["valid_from=valid_to"]
    assert [(d["年"], d["下"], d["項目の数"]) for d in t["上だけ印を下の端の年で"]] == [
        (2017, 39, 1), (2019, 2, 2), (2020, 1, 1), (2024, 55, 1), (2025, 42, 2), (2026, 191, 30), (2029, 1, 1)]
    assert sum(d["下"] for d in t["上だけ印を下の端の年で"]) == 331


def test_measure_shutten_recount_without_tool() -> None:
    """道具を通さず、端の表の字を数え直す(道具の数と突き合わせる相手)。"""
    with (FX / "shutten" / "hashi.csv").open(encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) == 10300

    def n(ran: str, ji: str) -> int:
        return sum(1 for r in rows if r["欄の名前"] == ran and r["端の字"] == ji)

    assert (n("known_to", "INF"), n("valid_to", "INF")) == (1681, 331)
    assert (n("selector.生年月日", "1800-01-01"), n("selector.生年月日", "2200-01-01")) == (5, 6)
    assert (n("selector.離職時年齢", "200"), n("selector.算定基礎期間年", "200")) == (5, 7)
    assert (n("selector.離職時年齢", "0"), n("selector.算定基礎期間年", "0")) == (23, 8)
    assert (n("cells.下限", "null"), n("cells.上限", "null"), n("cells.w_to", "null"), n("cells.期間_from", "null")) == (9, 9, 12, 1)
    assert sum(1 for r in rows if r["端の字"] == "null") == 31
    real = [r["端の字"] for r in rows if r["欄の名前"] == "selector.生年月日" and r["端の字"] not in ("1800-01-01", "2200-01-01")]
    assert len(real) == 81 and len(set(real)) == 21
    assert {d[5:] for d in real} == {"04-02"}
    assert (min(real), max(real)) == ("1927-04-02", "1956-04-02")
    # 同じ形の表でも、最初のセルの下の端の書き方が別
    first = {r["項目"]: r["端の字"] for r in rows if r["欄の名前"] == "cells.期間_from" and r["行のid"].endswith(".c000")}
    assert first["従前額保障_再評価率"] == "null" and first["再評価率"] == "1957-10-01"


def test_measure_shutten_verify(shutten) -> None:
    assert all(good for _, good in E.verify((*load("shutten"), TSUI_S), shutten))
