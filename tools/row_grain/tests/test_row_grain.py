"""row_grain の試験。合成の表(架空の配送料)で数え方・印・別枠を踏み、写した表で記事に載せる数を固定する。"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import row_grain as G  # noqa: E402

FIX = ROOT / "fixtures"
csv.field_size_limit(1 << 30)
GYOU, TANI, KAZU, HA = "行の数", "引ける単位の数", "中に書かれた数の個数", "葉の数"


def load(name: str):
    return G.yomu(str(FIX / name / "gyou.csv"), G.H_GYOU), G.yomu(str(FIX / name / "kazoekata.csv"), G.H_KAZOEKATA)


@pytest.fixture(scope="module")
def gousei():
    t = load("gousei")
    return t, G.narabu(*t)


@pytest.fixture(scope="module")
def shutten():
    t = load("shutten")
    return t, G.narabu(*t)


def koumoku(res, name):
    return next(p for p in res["項目ごと"] if p["項目"] == name)


def shubetsu(res, name):
    return next(p for p in res["種別ごと"] if p["種別"] == name)


def bunpu(res, i):
    return {d["数"]: d["行"] for d in res["1行の数ごとの行の数"][i]}


# ---- 数え方 1 つずつ ----
def test_gyou_wa_itsumo_1():
    assert G.kazoeru(G.hiraku('{"cells": [1, 2, 3]}'), G.K_GYOU, "") == 1


def test_hairetsu_no_youso_to_nai_gyou():
    assert G.kazoeru(G.hiraku('{"cells": [{"a": 1}, {"a": 2}, {"a": 3}]}'), G.K_HAIRETSU, "cells") == 3
    assert G.kazoeru(G.hiraku('{"value": 5}'), G.K_HAIRETSU, "cells") == 1
    assert G.kazoeru(G.hiraku('{"cells": []}'), G.K_HAIRETSU, "cells") == 0
    assert G.kazoeru(G.hiraku('{"cells": "別紙"}'), G.K_HAIRETSU, "cells") is None
    assert G.kazoeru(G.hiraku("5"), G.K_HAIRETSU, "cells") == 1


def test_kazu_wa_seisuu_to_shousuu_dake():
    v = G.hiraku('{"a": 1, "b": 0.5, "c": true, "d": null, "e": "10 円", "f": [2, "3", false, 1e3], "g": -4}')
    assert G.kazoeru(v, G.K_KAZU, "") == 5          # 1 / 0.5 / 2 / 1e3 / -4。真偽の値・null・文字列は数えない
    assert G.kazoeru(v, G.K_HA, "") == 10


def test_moji_no_naka_no_kazu_wa_hirakanai():
    assert G.kazoeru(G.hiraku('{"expr": "0.8*w-0.35*((w-5480)/(12120-5480))*w"}'), G.K_KAZU, "") == 0


def test_kara_no_iremono_wa_ha_wo_motanai():
    assert G.kazoeru(G.hiraku('{"a": {}, "b": []}'), G.K_HA, "") == 0


def test_nan_wa_yomenai():
    with pytest.raises(ValueError):
        G.hiraku('{"a": NaN}')


def test_wariai_wa_shishagonyuu_de_1_keta():
    assert G.wariai(1, 16) == "6.3%"       # 6.25 → 6.3(四捨五入)
    assert G.wariai(1, 8) == "12.5%"
    assert G.wariai(0, 29) == "0.0%"
    assert G.wariai(1, 0) == "-"


# ---- 合成の表 ----
def test_gousei_zentai(gousei):
    _, res = gousei
    assert res["全体"]["行"] == 16
    assert res["全体"]["合計"] == {GYOU: 16, TANI: 21, KAZU: 29, HA: 55}
    assert res["別枠"] == []


def test_gousei_koumoku_to_jun(gousei):
    _, res = gousei
    obi, chiiki = koumoku(res, "重量帯表"), koumoku(res, "地域別料金")
    assert obi["合計"] == {GYOU: 2, TANI: 7, KAZU: 13, HA: 18}
    assert (obi["最小"][TANI], obi["最大"][TANI]) == (3, 4)
    assert (obi["順"][GYOU], obi["順"][TANI]) == (3, 1)
    assert (chiiki["順"][GYOU], chiiki["順"][TANI]) == (1, 2)
    assert obi["同じ順"][GYOU] is True and koumoku(res, "離島加算")["順"][GYOU] == 3   # 同じ数は同じ順
    assert koumoku(res, "基本料金")["同じ順"][GYOU] is False


def test_gousei_ichiban_to_kumi(gousei):
    _, res = gousei
    assert res["最も多い項目"] == {GYOU: ["地域別料金"], TANI: ["重量帯表"], KAZU: ["重量帯表"], HA: ["重量帯表"]}
    kumi = {tuple(p["数え方"]): p["最も多い項目が同じ"] for p in res["組"]}
    assert kumi[(GYOU, TANI)] is False and kumi[(TANI, KAZU)] is True and len(kumi) == 6


def test_gousei_shirushi(gousei):
    _, res = gousei
    by = {x["行のid"]: x["印"] for x in res["出力1"]}
    assert by["h1"] == [f"数の個数が 0 の行〔{KAZU}〕"] == by["f1"]
    assert f"指定した配列を持つ行〔{TANI}〕" in by["o1"] and f"同じ項目の中に数が違う行が在る〔{TANI}〕" in by["o2"]
    assert by["u1"] == [] and by["c1"] == []
    assert res["印の件数"][f"数の個数が 0 の行〔{KAZU}〕"] == 2


def test_gousei_wariai(gousei):
    _, res = gousei
    w = shubetsu(res, "table")["割合"]
    assert (w[GYOU]["分子"], w[GYOU]["分母"], w[GYOU]["百分率"]) == (2, 16, "12.5%")
    assert (w[TANI]["分子"], w[TANI]["分母"], w[TANI]["百分率"]) == (7, 21, "33.3%")


def test_narabi_wa_koumoku_to_id(gousei):
    _, res = gousei
    keys = [(x["項目"], x["行のid"]) for x in res["出力1"]]
    assert keys == sorted(keys)


def test_verify_gousei(gousei):
    t, res = gousei
    assert all(good for _, good in G.verify(t, res))
    assert len(G.verify(t, res)) == 5


def test_gyou_no_jun_ni_yoranai(gousei):
    t, res = gousei
    assert G.sha(G.narabu(t[0][::-1], t[1][::-1])) == G.sha(res)


def test_hairetsu_wo_motsu_gyou_ga_0_nara_onaji():
    g, k = load("gousei")
    res = G.narabu([r for r in g if r["種別"] != "table"], k)
    assert all(p["合計"][GYOU] == p["合計"][TANI] for p in res["項目ごと"])
    assert res["最も多い項目"][GYOU] == res["最も多い項目"][TANI]


def test_motanai_keiro():
    assert G.motanai_keiro() == []


# ---- 崩した表 ----
def test_kowashita_betsu_6():
    t = load("kowashita")
    res = G.narabu(*t)
    n = {b: sum(1 for x in res["別枠"] if x["理由"] == b) for b in G.BETSU}
    assert n == {"出典が空": 2, "中身が JSON として読めない": 1, "数え方の形が一覧に無い": 1,
                 "配列の欄の名前が空なのに配列を数える形": 1, "同じ行の id が 2 行": 2, "指定した欄が配列でない行": 1}
    assert res["全体"]["合計"] == {GYOU: 16, TANI: 21, KAZU: 29, HA: 55}     # 別枠の行は数に入らない
    assert all(good for _, good in G.verify(t, res))


def test_kazoekata_no_id_ga_2_gyou_nara_tomaru():
    g, k = load("gousei")
    with pytest.raises(G.YomenaiError):
        G.narabu(g, k + [k[0]])


def test_midashi_ga_chigau_to_tomaru(tmp_path):
    p = tmp_path / "x.csv"
    p.write_text("行のid,項目\n", encoding="utf-8")
    with pytest.raises(G.YomenaiError):
        G.yomu(str(p), G.H_GYOU)


def test_main_no_shuuryou_koodo(capsys, tmp_path):
    a = ["--gyou", str(FIX / "gousei" / "gyou.csv"), "--kazoekata", str(FIX / "gousei" / "kazoekata.csv")]
    assert G.main(a + ["--verify"]) == 3                 # 最も多い項目が数え方で違う
    assert "検算 5" in capsys.readouterr().out
    one = tmp_path / "k.csv"
    one.write_text("数え方のid,形,配列の欄,理由,出典\n行の数,行を 1 と数える,,試験,試験\n", encoding="utf-8")
    assert G.main(["--gyou", a[1], "--kazoekata", str(one), "--ryaku"]) == 0
    assert G.main(["--gyou", str(one), "--kazoekata", str(one)]) == 2


# ---- 写した表(記事に載せる数はここで固定する。値が変われば記事も変える) ----
def test_measure_shutten_size(shutten):
    t, res = shutten
    assert len(t[0]) == 1681
    assert len(res["項目ごと"]) == 45
    assert res["全体"]["合計"] == {GYOU: 1681, TANI: 3269, KAZU: 4151, HA: 9930}
    assert res["別枠"] == []


def test_measure_shutten_kinds(shutten):
    _, res = shutten
    p, tb, f = shubetsu(res, "param"), shubetsu(res, "table"), shubetsu(res, "formula")
    assert p["合計"] == {GYOU: 1638, TANI: 1638, KAZU: 1653, HA: 4502}
    assert tb["合計"] == {GYOU: 40, TANI: 1628, KAZU: 2498, HA: 5416}
    assert f["合計"] == {GYOU: 3, TANI: 3, KAZU: 0, HA: 12}
    assert [tb["割合"][i]["百分率"] for i in (GYOU, TANI, KAZU, HA)] == ["2.4%", "49.8%", "60.2%", "54.5%"]
    assert [p["割合"][i]["百分率"] for i in (GYOU, TANI, KAZU)] == ["97.4%", "50.1%", "39.8%"]
    assert p["合計"][KAZU] - p["合計"][GYOU] == 15


def test_measure_shutten_top(shutten):
    _, res = shutten
    assert res["最も多い項目"] == {GYOU: ["地域別最低賃金"], TANI: ["再評価率"], KAZU: ["再評価率"], HA: ["再評価率"]}
    kumi = {tuple(p["数え方"]): p["最も多い項目が同じ"] for p in res["組"]}
    assert [kumi[(GYOU, TANI)], kumi[(GYOU, KAZU)], kumi[(TANI, KAZU)]] == [False, False, True]


def test_measure_shutten_table_items(shutten):
    _, res = shutten
    want = {  # 項目: (行, 行の数の順, 引ける単位の数, その順, 中に書かれた数の個数, その順, 単位の最小, 単位の最大)
        "再評価率": (20, 8, 1250, 1, 1250, 1, 62, 63),
        "標準報酬月額等級表_健保": (3, 24, 150, 3, 594, 3, 50, 50),
        "標準報酬月額等級表_厚年": (4, 14, 134, 6, 524, 4, 32, 35),
        "基本手当日額_計算式": (12, 9, 48, 8, 84, 7, 4, 4),
        "従前額保障_再評価率": (1, 42, 46, 10, 46, 10, 46, 46),
        "地域別最低賃金": (1079, 1, 1079, 2, 1079, 2, 1, 1),
        "健保料率_協会けんぽ": (141, 2, 141, 4, 141, 5, 1, 1),
        "介護保険料率_協会けんぽ": (141, 2, 141, 4, 141, 5, 1, 1),
        "労災保険率": (55, 4, 55, 7, 55, 8, 1, 1),
        "子ども子育て支援金率": (47, 5, 47, 9, 47, 9, 1, 1),
        "保険料_端数処理": (3, 24, 3, 26, 0, 45, 1, 1),
    }
    for name, w in want.items():
        p = koumoku(res, name)
        got = (p["行"], p["順"][GYOU], p["合計"][TANI], p["順"][TANI], p["合計"][KAZU], p["順"][KAZU], p["最小"][TANI], p["最大"][TANI])
        assert got == w, name
    assert sum(koumoku(res, n)["合計"][TANI] for n in list(want)[:5]) == 1628
    assert sum(koumoku(res, n)["行"] for n in list(want)[:5]) == 40
    assert sum(1 for p in res["項目ごと"] if p["順"][GYOU] != p["順"][TANI]) == 45
    assert sum(1 for p in res["項目ごと"] if p["合計"][GYOU] != p["合計"][TANI]) == 5
    assert sum(1 for p in res["項目ごと"] if p["合計"][TANI] != p["合計"][KAZU]) == 6
    saihyouka = koumoku(res, "再評価率")
    assert (saihyouka["最小"][KAZU], saihyouka["最大"][KAZU]) == (62, 63)
    kounen = koumoku(res, "標準報酬月額等級表_厚年")
    assert (kounen["最小"][KAZU], kounen["最大"][KAZU]) == (128, 134)
    assert koumoku(res, "標準報酬月額等級表_健保")["最小"][KAZU] == 198
    assert koumoku(res, "消費税率_標準")["合計"][KAZU] == 16 and koumoku(res, "消費税率_軽減")["合計"][KAZU] == 4


def test_measure_shutten_per_row(shutten):
    _, res = shutten
    assert bunpu(res, KAZU) == {0: 3, 1: 1633, 4: 5, 7: 12, 46: 1, 62: 10, 63: 10, 128: 1, 130: 1, 132: 1, 134: 1, 198: 3}
    assert bunpu(res, TANI) == {1: 1641, 4: 12, 32: 1, 33: 1, 34: 1, 35: 1, 46: 1, 50: 3, 62: 10, 63: 10}
    assert bunpu(res, GYOU) == {1: 1681}


def test_measure_shutten_marks(shutten):
    _, res = shutten
    assert res["印の件数"] == {f"同じ項目の中に数が違う行が在る〔{KAZU}〕": 24, f"同じ項目の中に数が違う行が在る〔{TANI}〕": 24,
                           f"同じ項目の中に数が違う行が在る〔{HA}〕": 36, f"指定した配列を持つ行〔{TANI}〕": 40,
                           f"数の個数が 0 の行〔{KAZU}〕": 3}
    zero = [x for x in res["出力1"] if x["数"][KAZU] == 0]
    assert {x["項目"] for x in zero} == {"保険料_端数処理"} and len(zero) == 3
    assert {x["種別"] for x in res["出力1"] if x["配列"][TANI]} == {"table"}


def test_measure_shutten_verify_and_sha(shutten):
    t, res = shutten
    assert all(good for _, good in G.verify(t, res))
    assert G.sha(res) == "86c1d52cc43c15a173029c001859f9a0b45d550b0e653ceb7524954def376722"


def test_measure_shutten_without_table_rows(shutten):
    t, _ = shutten
    res = G.narabu([r for r in t[0] if r["種別"] != "table"], t[1])
    assert res["全体"]["合計"][GYOU] == res["全体"]["合計"][TANI] == 1641
    assert res["最も多い項目"][GYOU] == res["最も多い項目"][TANI] == ["地域別最低賃金"]
    assert all(p["最も多い項目が同じ"] for p in res["組"])


def test_measure_shutten_rest_items(shutten):
    _, res = shutten
    ue = {"再評価率", "標準報酬月額等級表_健保", "標準報酬月額等級表_厚年", "基本手当日額_計算式", "従前額保障_再評価率",
          "地域別最低賃金", "健保料率_協会けんぽ", "介護保険料率_協会けんぽ"}
    hoka = [p for p in res["項目ごと"] if p["項目"] not in ue]
    assert len(hoka) == 37
    assert [sum(p["合計"][i] for p in hoka) for i in (GYOU, TANI, KAZU)] == [280, 280, 292]
    assert all(p["最大"][TANI] == 1 for p in hoka)
