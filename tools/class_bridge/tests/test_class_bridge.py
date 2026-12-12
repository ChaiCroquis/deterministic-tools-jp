"""class_bridge の試験。合成の表で区分・補助の印・別枠を踏み、手元の数表から写した表で記事に載せる数を固定する。"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import class_bridge as C  # noqa: E402

FX = ROOT / "fixtures"


def load(name: str):
    d = FX / name
    return (C.read_csv(str(d / "a.csv"), C.H_A), C.read_csv(str(d / "b.csv"), C.H_B),
            C.read_csv(str(d / "ate.csv"), C.H_ATE))


def args(name: str) -> list[str]:
    d = FX / name
    return ["--a", str(d / "a.csv"), "--b", str(d / "b.csv"), "--ate", str(d / "ate.csv")]


@pytest.fixture(scope="module")
def gousei():
    return C.narabu(*load("gousei"))


@pytest.fixture(scope="module")
def kowashita():
    return C.narabu(*load("kowashita"))


@pytest.fixture(scope="module")
def shutten():
    return C.narabu(*load("shutten"))


def row(res: dict, key: str) -> dict:
    return next(g for g in res["行"] if g["Aの鍵"] == key)


# ---- 合成の表 ----
def test_gousei_kubun_five_values(gousei) -> None:
    c = gousei["区分の数"]
    assert [c[k] for k in C.KUBUN] == [1, 1, 3, 1, 1]


def test_gousei_four_flags(gousei) -> None:
    assert gousei["補助の印の数"] == {C.F_RAN: 6, C.F_TOUROKU: 1, C.F_NAMAE: 2, C.F_BHAKO: 1}
    assert gousei["どのAの行にも当たらないBの箱"] == ["stationery"]


def test_gousei_split_row_and_hint_two_boxes(gousei) -> None:
    assert row(gousei, "C02")["対応で当たったBの鍵"] == ["interior", "outdoor"]
    assert row(gousei, "C03")["名前の欄で当たったBの鍵"] == ["interior", "kitchen"]
    assert row(gousei, "C03")["区分"] == C.K4


def test_gousei_zero_word_kept(gousei) -> None:
    z = [x for x in gousei["手がかりの語ごと"] if x["当たったAの行の数"] == 0]
    assert [(x["語"], x["当てる欄"]) for x in z] == [("文具", "名前")]


def test_adding_taiou_moves_rows_to_1_or_2() -> None:
    a, b, ate = load("gousei")
    before = C.narabu(a, b, ate)
    extra = ate + [{"種類": "対応", "Aの鍵": "C05", "語": "", "Bの鍵": "stationery", "当てる欄": "",
                    "理由": "試験の登録", "出典": "試験"},
                   {"種類": "対応", "Aの鍵": "C03", "語": "", "Bの鍵": "kitchen", "当てる欄": "",
                    "理由": "試験の登録", "出典": "試験"}]
    after = C.narabu(a, b, extra)
    assert row(before, "C05")["区分"] == C.K5 and row(after, "C05")["区分"] == C.K1
    assert row(before, "C03")["区分"] == C.K4 and row(after, "C03")["区分"] == C.K1
    assert after["区分の数"][C.K1] == before["区分の数"][C.K1] + 2
    assert after["どのAの行にも当たらないBの箱"] == []


def test_no_fuzzy_matching() -> None:
    a = [{"行のid": "x", "鍵": "1", "名前": "ｷｯﾁﾝ", "上の分類": "", "出典": "試験"},
         {"行のid": "y", "鍵": "2", "名前": "きっちん", "上の分類": "", "出典": "試験"}]
    b = [{"鍵": "k", "名前": "キッチン", "出典": "試験"}]
    ate = [{"種類": "手がかり", "Aの鍵": "", "語": "キッチン", "Bの鍵": "k", "当てる欄": "名前", "理由": "試験", "出典": "試験"}]
    res = C.narabu(a, b, ate)
    assert res["区分の数"][C.K5] == 2


def test_kowashita_six_betsuwaku(kowashita) -> None:
    assert kowashita["別枠の数"] == {C.B_SHUTTEN: 1, C.B_AKAGI: 2, C.B_BKAGI: 2, C.B_NOB: 1, C.B_NOA: 1, C.B_GO: 1}
    assert kowashita["Aの側の別枠の行の数"] == 3


def test_kowashita_betsuwaku_rows_not_counted(kowashita, gousei) -> None:
    assert kowashita["区分の数"] == gousei["区分の数"]
    assert kowashita["Bの箱"] == gousei["Bの箱"]


@pytest.mark.parametrize("name", ["gousei", "kowashita", "shutten"])
def test_verify_all_good(name) -> None:
    assert all(ok for _, ok in C.kenzan(*load(name)))


def test_exit_codes(tmp_path, capsys) -> None:
    assert C.main(args("gousei") + ["--verify"]) == 3
    one = tmp_path / "one"
    one.mkdir()
    (one / "a.csv").write_text("行のid,鍵,名前,上の分類,出典\nx,1,鍋,台所,試験\n", encoding="utf-8")
    (one / "b.csv").write_text("鍵,名前,出典\nk,台所,試験\n", encoding="utf-8")
    (one / "ate.csv").write_text("種類,Aの鍵,語,Bの鍵,当てる欄,理由,出典\n対応,1,,k,,試験,試験\n", encoding="utf-8")
    ok = ["--a", str(one / "a.csv"), "--b", str(one / "b.csv"), "--ate", str(one / "ate.csv")]
    assert C.main(ok) == 0
    (one / "ate2.csv").write_text("種類,Aの鍵,語,Bの鍵,当てる欄,理由,出典\n推す,1,,k,,試験,試験\n", encoding="utf-8")
    assert C.main(ok[:4] + ["--ate", str(one / "ate2.csv")]) == 2
    (one / "a2.csv").write_text("id,鍵\n", encoding="utf-8")
    assert C.main(["--a", str(one / "a2.csv")] + ok[2:]) == 2
    capsys.readouterr()


def test_source_has_no_today_or_normalize() -> None:
    src = (ROOT / "class_bridge.py").read_text(encoding="utf-8")
    for bad in ("date.today", "datetime.now", "time.time", "unicodedata", "import re", "float(", "Decimal"):
        assert bad not in src


# ---- 手元の数表から写した表(記事に載せる数) ----
def test_measure_shutten_size(shutten) -> None:
    assert shutten["Aの行の数"] == 55
    assert shutten["Bの箱"] == ["agriculture_forestry_fishery_sake", "construction", "general"]
    assert len({g["上の分類"] for g in shutten["行"]}) == 9
    assert len({g["名前"] for g in shutten["行"]}) == 54


def test_measure_shutten_kubun(shutten) -> None:
    c = shutten["区分の数"]
    assert [c[k] for k in C.KUBUN] == [0, 0, 13, 0, 42]


def test_measure_shutten_flags(shutten) -> None:
    assert shutten["補助の印の数"] == {C.F_RAN: 8, C.F_TOUROKU: 0, C.F_NAMAE: 2, C.F_BHAKO: 1}
    assert shutten["どのAの行にも当たらないBの箱"] == ["general"]
    ran = [g["Aの鍵"] for g in shutten["行"] if C.F_RAN in g["補助の印"]]
    assert ran == ["31", "32", "33", "34", "35", "36", "38", "95"]
    assert [g["Aの鍵"] for g in shutten["行"] if C.F_NAMAE in g["補助の印"]] == ["02", "03"]


def test_measure_shutten_two_columns(shutten) -> None:
    name_rows = [g["Aの鍵"] for g in shutten["行"] if g["名前の欄で当たったBの鍵"]]
    cat_rows = [g["Aの鍵"] for g in shutten["行"] if g["上の分類の欄で当たったBの鍵"]]
    assert name_rows == ["02", "03", "11", "12", "37", "95"]
    assert len(cat_rows) == 12
    x = shutten["軸の差し替えの表"]
    assert x["名前の欄の手がかりだけ"]["合計"] == {"行": "合計", "agriculture_forestry_fishery_sake": 5, "construction": 1,
                                             "general": 0, "割れる": 0, "当たらない": 49, "合計": 55}
    assert x["上の分類の欄の手がかりだけ"]["合計"] == {"行": "合計", "agriculture_forestry_fishery_sake": 4, "construction": 8,
                                               "general": 0, "割れる": 0, "当たらない": 43, "合計": 55}
    assert x["区分の通り(対応の登録 → 手がかり)"]["合計"] == {"行": "合計", "agriculture_forestry_fishery_sake": 5,
                                                     "construction": 8, "general": 0, "割れる": 0, "当たらない": 42,
                                                     "合計": 55}


def test_measure_shutten_category_rows(shutten) -> None:
    rows = {r["行"]: r for r in shutten["軸の差し替えの表"]["区分の通り(対応の登録 → 手がかり)"]["行"]}
    assert {k: r["合計"] for k, r in rows.items()} == {
        "その他の事業": 8, "建設事業": 8, "林業": 2, "漁業": 2, "船舶所有者の事業": 1, "製造業": 24, "運輸業": 4, "鉱業": 5,
        "電気、ガス、水道又は熱供給の事業": 1}
    assert rows["その他の事業"]["agriculture_forestry_fishery_sake"] == 1 and rows["その他の事業"]["当たらない"] == 7
    nm = {r["行"]: r for r in shutten["軸の差し替えの表"]["名前の欄の手がかりだけ"]["行"]}
    assert nm["建設事業"]["construction"] == 1 and nm["建設事業"]["当たらない"] == 7


def test_measure_shutten_words(shutten) -> None:
    got = {(x["語"], x["当てる欄"]): x["当たったAの行の数"] for x in shutten["手がかりの語ごと"]}
    assert got == {("建設", "名前"): 1, ("農業", "名前"): 1, ("林業", "名前"): 2, ("漁業", "名前"): 3, ("水産", "名前"): 0,
                   ("清酒", "名前"): 0, ("建設", "上の分類"): 8, ("農業", "上の分類"): 0, ("林業", "上の分類"): 2,
                   ("漁業", "上の分類"): 2, ("水産", "上の分類"): 0, ("清酒", "上の分類"): 0}
    assert len(shutten["手がかりの語ごと"]) == 12
    assert sum(1 for t in load("shutten")[2] if t["種類"] == "対応") == 0


def test_measure_shutten_recount_without_tool() -> None:
    """道具の関数を通さずに、写した表の字を数え直す。"""
    with (FX / "shutten" / "a.csv").open(encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    words = ["建設", "農業", "林業", "漁業", "水産", "清酒"]
    name_hit = [r for r in rows if any(w in r["名前"] for w in words)]
    cat_hit = [r for r in rows if any(w in r["上の分類"] for w in words)]
    both_none = [r for r in rows if not any(w in r["名前"] or w in r["上の分類"] for w in words)]
    assert (len(rows), len(name_hit), len(cat_hit), len(both_none)) == (55, 6, 12, 42)
    assert sum("清酒" in r["名前"] for r in rows) == 0
    assert len({r["鍵"] for r in rows}) == 55 and len({r["名前"] for r in rows}) == 54


def test_measure_shutten_sha_stable(shutten) -> None:
    again = C.narabu(*load("shutten"))
    assert C.sha(C.to_csv(shutten)) == C.sha(C.to_csv(again))
    assert C.sha(C.to_json(shutten)) == C.sha(C.to_json(again))


def test_measure_shutten_adding_word_moves_counts() -> None:
    """語を 1 つ足すと件数が動く(記事の「件数は登録した語で動く」の例)。"""
    a, b, ate = load("shutten")
    extra = ate + [{"種類": "手がかり", "Aの鍵": "", "語": "工事", "Bの鍵": "construction", "当てる欄": "名前",
                    "理由": "試験の登録", "出典": "試験"}]
    res = C.narabu(a, b, extra)
    got = next(x for x in res["手がかりの語ごと"] if x["語"] == "工事")
    assert got["当たった行の鍵"] == ["33", "35", "38"]
    assert res["補助の印の数"][C.F_RAN] == 5
