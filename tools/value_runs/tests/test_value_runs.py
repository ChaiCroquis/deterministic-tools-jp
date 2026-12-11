"""value_runs の試験。合成の表で区分・補助の印・別枠を踏み、私の記録から写した表で記事に載せる数を固定する。"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import value_runs as V  # noqa: E402

FX = ROOT / "fixtures"


def load(name: str):
    d = FX / name
    return (V.read_csv(str(d / "gyou.csv"), V.H_GYOU, ran=True), V.read_csv(str(d / "kurabe.csv"), V.H_KURABE),
            V.read_csv(str(d / "kai.csv"), V.H_KAI))


def m(res: dict, mid: str) -> dict:
    return next(x for x in res["比べ方"] if x["比べ方のid"] == mid)


def args(name: str) -> list[str]:
    d = FX / name
    return ["--gyou", str(d / "gyou.csv"), "--kurabe", str(d / "kurabe.csv"), "--kai", str(d / "kai.csv")]


@pytest.fixture(scope="module")
def gousei():
    return V.narabu(*load("gousei"))


@pytest.fixture(scope="module")
def kowashita():
    return V.narabu(*load("kowashita"))


@pytest.fixture(scope="module")
def shutten():
    return V.narabu(*load("shutten"))


# ---- 合成の表 ----
def test_gousei_kubun_three_values(gousei) -> None:
    c = m(gousei, "金額だけ")["区分の数"]
    assert (c[V.K_A], c[V.K_B], c[V.K_C]) == (4, 4, 3)


def test_gousei_four_flags_once_each(gousei) -> None:
    assert m(gousei, "金額だけ")["補助の印の数"] == {V.F_HASHI: 1, V.F_KAI: 1, V.F_RENZOKU: 1, V.F_MODORI: 1}


def test_gousei_adding_source_moves_c_to_b(gousei) -> None:
    a, b = m(gousei, "金額だけ")["区分の数"], m(gousei, "金額と出典の字")["区分の数"]
    assert b[V.K_C] == 0 and b[V.K_B] == a[V.K_B] + a[V.K_C] and b[V.K_A] == a[V.K_A]


def test_gousei_compares_text_not_number(gousei) -> None:
    x = next(r for r in m(gousei, "金額だけ")["出力1"] if r["行のid"] == "g11")
    assert (x["前の値の字"], x["後の値の字"], x["区分"]) == ("0.1", "0.10", V.K_B)


def test_gousei_items_and_missing_round(gousei) -> None:
    it = {x["項目"]: x for x in m(gousei, "金額だけ")["項目ごとの表"]}
    assert it["延長料"]["行が1本の連なり"] == 1 and it["延長料"]["行の境目"] == 0
    assert it["室料"]["値のかたまり"] == 7 and it["室料"]["行の数"] == 10 and it["室料"]["行の無い回の組"] == 1
    assert gousei["行の無い回"] == {"室料": {"2021": 1}}


def test_gousei_shelf_keeps_zero_years_and_sums(gousei) -> None:
    sh = m(gousei, "金額だけ")["年ごとの棚"]
    assert [y["年"] for y in sh] == [2021, 2022, 2023, 2024]
    assert sum(y["行の境目"] for y in sh) == 7 and sum(y["同じまま"] for y in sh) == 3


def test_kowashita_six_betsuwaku(kowashita) -> None:
    assert kowashita["別枠の数"] == {V.B_SHUTTEN: 1, V.B_HIZUKE: 1, V.B_DOUJITSU: 2, V.B_RAN: 1, V.B_KURABE: 1, V.B_KAI: 1}
    assert kowashita["行の側の別枠の数"] == 6
    assert [x["比べ方のid"] for x in kowashita["比べ方"]] == ["金額だけ", "金額と出典の字"]   # 当たらない比べ方は使わない


def test_kowashita_betsuwaku_rows_not_counted(kowashita, gousei) -> None:
    assert m(kowashita, "金額だけ")["区分の数"] == m(gousei, "金額だけ")["区分の数"]


def test_verify_all_good(gousei, kowashita) -> None:
    assert all(g for _, g in V.verify(load("gousei"), gousei))
    assert all(g for _, g in V.verify(load("kowashita"), kowashita))


def test_exit_codes(tmp_path, capsys) -> None:
    assert V.main(args("gousei") + ["--ryaku"]) == 3
    d = tmp_path / "x"
    d.mkdir()
    (d / "gyou.csv").write_text("行のid,項目,連なりの鍵,開始日,終了日,回のid,出典,欄:v\na,甲,k,2024-01-01,2025-01-01,,s,1\n"
                                "b,甲,k,2025-01-01,OPEN,,s,2\n", encoding="utf-8")
    (d / "kurabe.csv").write_text("比べ方のid,比べる欄,理由,出典\nv,v,試験,試験\n", encoding="utf-8")
    (d / "kai.csv").write_text("項目,回のidの並び,出典\n", encoding="utf-8")
    assert V.main(["--gyou", str(d / "gyou.csv"), "--kurabe", str(d / "kurabe.csv"), "--kai", str(d / "kai.csv"), "--verify"]) == 0
    (d / "bad.csv").write_text("行のid,項目\n", encoding="utf-8")
    assert V.main(["--gyou", str(d / "bad.csv"), "--kurabe", str(d / "kurabe.csv")]) == 2
    capsys.readouterr()


def test_source_has_no_today_or_number_parse() -> None:
    src = (ROOT / "value_runs.py").read_text(encoding="utf-8")
    for bad in ("date.today", "datetime.now", "float(", "Decimal", "time.time"):
        assert bad not in src


# ---- 私の記録から写した表(記事に載せる数) ----
def test_measure_shutten_size(shutten) -> None:
    assert (shutten["行の表の行数"], shutten["連なりの数"], shutten["項目の数"], shutten["行の側の別枠の数"]) == (1681, 366, 45, 0)


def test_measure_shutten_kubun(shutten) -> None:
    a = m(shutten, "payloadだけ")["区分の数"]
    assert (a[V.K_A], a[V.K_B], a[V.K_C]) == (366, 1292, 23)
    b = m(shutten, "payloadと出典の字")["区分の数"]
    assert (b[V.K_A], b[V.K_B], b[V.K_C]) == (366, 1315, 0)


def test_measure_shutten_flags(shutten) -> None:
    assert m(shutten, "payloadだけ")["補助の印の数"] == {V.F_HASHI: 0, V.F_KAI: 49, V.F_RENZOKU: 5, V.F_MODORI: 1}


def test_measure_shutten_same_by_item(shutten) -> None:
    got = {x["項目"]: x["同じまま"] for x in m(shutten, "payloadだけ")["項目ごとの表"] if x["同じまま"]}
    assert got == {"健保料率_協会けんぽ": 8, "厚年保険料率": 2, "標準報酬月額等級表_健保": 2, "標準賞与額上限_健保": 2,
                   "標準賞与額上限_厚年": 2, "保険料_端数処理": 2, "地域別最低賃金": 5}


def test_measure_shutten_items_left_right(shutten) -> None:
    it = {x["項目"]: x for x in m(shutten, "payloadだけ")["項目ごとの表"]}
    w = it["地域別最低賃金"]
    assert (w["行の数"], w["連なりの数"], w["行の境目"], w["値の境目"], w["同じまま"], w["値のかたまり"], w["行の無い回の組"]) == \
        (1079, 47, 1032, 1027, 5, 1074, 49)
    k = it["健保料率_協会けんぽ"]
    assert (k["行の数"], k["連なりの数"], k["行の境目"], k["値の境目"], k["値のかたまり"]) == (141, 47, 94, 86, 133)
    for name in ("厚年保険料率", "標準報酬月額等級表_健保", "標準賞与額上限_健保", "標準賞与額上限_厚年", "保険料_端数処理"):
        assert (it[name]["行の数"], it[name]["行の境目"], it[name]["値の境目"], it[name]["値のかたまり"]) == (3, 2, 0, 1)
    same_lr = [x for x in it.values() if x["行の境目"] == x["値の境目"]]
    assert len(same_lr) == 38 and sum(x["行の境目"] for x in same_lr) == 179
    assert sum(1 for x in it.values() if x["行の境目"] == 0) == 10
    assert sum(x["行が1本の連なり"] for x in it.values()) == 171
    assert sum(x["値のかたまり"] for x in it.values()) == 1658


def test_measure_shutten_shelf(shutten) -> None:
    sh = {y["年"]: y for y in m(shutten, "payloadだけ")["年ごとの棚"]}
    assert min(sh) == 1997 and max(sh) == 2029 and len(sh) == 33
    assert {y: v["同じまま"] for y, v in sh.items() if v["同じまま"]} == {2004: 3, 2009: 2, 2025: 6, 2026: 12}
    assert (sh[2025]["行の境目"], sh[2025]["値の境目"], sh[2026]["行の境目"], sh[2026]["値の境目"]) == (164, 158, 151, 139)
    assert (sh[2004]["行の境目"], sh[2009]["行の境目"], sh[2003]["行の境目"], sh[2020]["行の境目"]) == (47, 47, 5, 40)
    assert [y for y, v in sh.items() if v["行の境目"] == 0] == [1998, 1999, 2000, 2001, 2002]


def test_measure_shutten_missing_rounds(shutten) -> None:
    assert shutten["行の無い回"] == {"地域別最低賃金": {"2003": 42, "2020": 7}}
    xs = [x for x in m(shutten, "payloadだけ")["出力1"] if V.F_KAI in x["補助の印"]]
    by = {}
    for x in xs:
        by.setdefault((x["開始日"][:4], x["区分"]), 0)
        by[(x["開始日"][:4], x["区分"])] += 1
    assert by == {("2004", V.K_C): 3, ("2004", V.K_B): 39, ("2021", V.K_B): 7}


def test_measure_shutten_two_ways_examples(shutten) -> None:
    rows = {r["行のid"]: r for r in load("shutten")[0]}
    g = [rows[i] for i in ("r0827", "r0828")]
    assert [(r["開始日"], r["終了日"], r["回のid"], json.loads(r["欄:payload"])["value"]) for r in g] == \
        [("2008-10-19", "2009-10-19", "2008", 696), ("2009-10-19", "2010-10-17", "2009", 696)]
    k = [rows[i] for i in ("r1232", "r1233", "r1234")]
    assert [(r["開始日"], r["終了日"], r["回のid"], json.loads(r["欄:payload"])["value"]) for r in k] == \
        [("2002-10-01", "2004-10-01", "2002", 611), ("2004-10-01", "2005-10-01", "2004", 611), ("2005-10-01", "2006-10-01", "2005", 613)]
    out = {x["行のid"]: x for x in m(shutten, "payloadだけ")["出力1"]}
    assert out["r0828"]["区分"] == V.K_C and out["r0828"]["補助の印"] == []
    assert out["r1233"]["区分"] == V.K_C and out["r1233"]["補助の印"] == [V.F_KAI]


def test_measure_shutten_recount_without_tool() -> None:
    """道具を通さずに、行の表の字を数え直す。"""
    with (FX / "shutten" / "gyou.csv").open(encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    ch: dict = {}
    for r in rows:
        ch.setdefault((r["項目"], r["連なりの鍵"]), []).append(r)
    same = diff = 0
    for v in ch.values():
        v = sorted(v, key=lambda r: r["開始日"])
        for p, q in zip(v, v[1:]):
            if p["欄:payload"] == q["欄:payload"]:
                same += 1
            else:
                diff += 1
    assert (len(rows), len(ch), diff, same) == (1681, 366, 1292, 23)
    assert sum(1 for v in ch.values() if len(v) == 1) == 171


def test_measure_shutten_verify(shutten) -> None:
    assert all(g for _, g in V.verify(load("shutten"), shutten))


def test_measure_shutten_renzoku_and_modori(shutten) -> None:
    out = m(shutten, "payloadだけ")["出力1"]
    ren = sorted(x["項目"] for x in out if V.F_RENZOKU in x["補助の印"])
    assert ren == sorted(["厚年保険料率", "標準報酬月額等級表_健保", "標準賞与額上限_健保", "標準賞与額上限_厚年", "保険料_端数処理"])
    mod = [x for x in out if V.F_MODORI in x["補助の印"]]
    assert [(x["項目"], x["開始日"][:4], x["区分"]) for x in mod] == [("健保料率_協会けんぽ", "2026", V.K_B)]


def test_measure_shutten_rows_per_round() -> None:
    rows = load("shutten")[0]
    w = [r for r in rows if r["項目"] == "地域別最低賃金"]
    cnt = {}
    for r in w:
        cnt[r["回のid"]] = cnt.get(r["回のid"], 0) + 1
    assert (len(cnt), cnt["2003"], cnt["2020"], cnt["2002"], cnt["2025"]) == (24, 5, 40, 47, 47)
    k = [r for r in rows if r["項目"] == "厚年保険料率"]
    assert sorted(r["開始日"] for r in k) == ["2024-03-01", "2025-03-01", "2026-03-01"]
    assert len({r["欄:payload"] for r in k}) == 1 and len({r["欄:source"] for r in k}) == 3
