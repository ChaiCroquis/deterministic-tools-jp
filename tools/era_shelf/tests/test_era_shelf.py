"""era_shelf のテスト。合成の表(gousei / kowashita)と、数表の出典の欄から写した表(shutten)で通す。

記事に載せた件数は test_measure_* の中で `assert 変数 == 値` として固定してある。値が変われば記事も変える。
"""
from __future__ import annotations

import collections
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FX = ROOT / "fixtures"
sys.path.insert(0, str(ROOT))
import era_shelf as E  # noqa: E402


def load(name: str, rows: str = "rows.csv"):
    d = FX / name
    return (E.read_table(d / rows, E.ROW_COLS), E.read_table(d / "eras.csv", E.ERA_COLS),
            E.read_table(d / "writings.csv", E.WRITING_COLS), E.read_table(d / "compares.csv", E.COMPARE_COLS))


def counts(result, cid, wid):
    k = next(k for k in result["件数"] if k["比べ方"] == cid and k["書き方"] == wid)
    return (k["A"], k["B"], k["C"])


def kubun(result, cid):
    return dict(collections.Counter(j["区分"] for j in result["区分"] if j["比べ方"] == cid))


ERAS = {"令和": 2018, "平成": 1988}
ABBRS = {"R": 2018, "H": 1988}
WMAP = {(E.SHAPE_TSUKIBUN, E.KIND_ZEN): "全角月分", (E.SHAPE_TSUKIBUN, E.KIND_HAN): "半角月分",
        (E.SHAPE_NENDO, E.KIND_HAN): "半角年度", (E.SHAPE_NENDO, E.KIND_GAN): "元年度",
        (E.SHAPE_RYAKKI, E.KIND_HAN): "略記", (E.SHAPE_HOUREI, E.KIND_HAN): "法令",
        (E.SHAPE_NEN, E.KIND_ZEN): "全角年"}


def marks_of(text, wmap=WMAP):
    marks, reasons = E.scan(text, ERAS, ABBRS, wmap)
    return [(m["印"], m["書き方"], m["西暦"], m["位置"]) for m in marks], reasons


# ---------------------------------------------------------------- 読み方

def test_scan_each_shape():
    assert marks_of("架空市 令和６年３月分（４月納付分）からの料金表") == ([("令和６年３月分", "全角月分", 2024, 4)], [])
    assert marks_of("令和7年度の手数料") == ([("令和7年度", "半角年度", 2025, 0)], [])
    assert marks_of("単価表 R7") == ([("R7", "略記", 2025, 4)], [])
    assert marks_of("単価表 H14") == ([("H14", "略記", 2002, 4)], [])
    assert marks_of("令和5年法律第12号") == ([("令和5年法律第", "法令", 2023, 0)], [])
    assert marks_of("令和2年政令第246号") == ([("令和2年政令第", "法令", 2020, 0)], [])
    assert marks_of("令和元年度の案内") == ([("令和元年度", "元年度", 2019, 0)], [])
    assert marks_of("令和３年の通知") == ([("令和３年", "全角年", 2021, 0)], [])


def test_scan_two_marks_in_one_string():
    got, reasons = marks_of("令和６年３月分からの表 注記 (令和2年4月分〜)")
    assert got == [("令和６年３月分", "全角月分", 2024, 0), ("令和2年4月分", "半角月分", 2020, 16)]
    assert reasons == []


def test_scan_abbreviation_inside_words_is_not_read():
    for text in ("hyou_r8ippan3.xlsx", "型番 XR7", "HR2024", "R2D2", "FILE_R6_v2.csv", "R7a", "ＡR7", "p.12", "r8"):
        assert marks_of(text) == ([], []), text
    assert marks_of("(R7)") == ([("R7", "略記", 2025, 1)], [])
    assert marks_of("R7.3月分") == ([("R7", "略記", 2025, 0)], [])


def test_scan_unregistered_pair_is_not_read():
    """登録に無い (形, 数の字) の印は拾わない。件数は書き方の登録で動く。"""
    only_nendo = {(E.SHAPE_NENDO, E.KIND_HAN): "半角年度"}
    assert marks_of("令和６年３月分 と 令和7年度 と R7", only_nendo) == ([("令和7年度", "半角年度", 2025, 10)], [])
    assert marks_of("令和７年度", only_nendo) == ([], [])
    # 「年度」の字は、ほかの形に当たらないときの「年」としては読まない
    assert marks_of("令和7年度", {(E.SHAPE_NEN, E.KIND_HAN): "半角年"}) == ([], [])


def test_scan_reasons():
    assert marks_of("昭和63年度の台帳") == ([], [E.R_ERA])
    assert marks_of("令和0年度") == ([], [E.R_NUM])
    assert marks_of("令和１2年度") == ([], [E.R_NUM])
    assert marks_of("単価表 R0") == ([], [E.R_NUM])
    assert marks_of("令和の時代") == ([], [])


def test_year_of():
    from datetime import date
    assert E.year_of(date(2024, 3, 1), E.TAKE_KOYOMI, 1) == 2024
    assert E.year_of(date(2024, 3, 1), E.TAKE_NENDO, 4) == 2023
    assert E.year_of(date(2024, 4, 1), E.TAKE_NENDO, 4) == 2024
    assert E.year_of(date(2024, 3, 1), E.TAKE_NENDO, 3) == 2024


# ---------------------------------------------------------------- 合成の表

def test_gousei():
    r = E.run(*load("gousei"))
    assert r["数"] == {"行の表": 15, "使った行": 14, "別枠の行": 1, "文字列の通り数": 13,
                       "元号": 2, "書き方": 7, "比べ方": 3}
    assert kubun(r, "C1-暦の年・先頭") == {"A": 8, "B": 1, "C": 2, "D": 3}
    assert kubun(r, "C2-暦の年・全部") == {"A": 9, "B": 1, "C": 2, "D": 3}
    assert kubun(r, "C3-年度・先頭") == {"A": 7, "B": 3, "C": 1, "D": 3}
    assert [(b["id"], b["理由"]) for b in r["別枠"]] == [("g15", E.R_ERA)]
    nomark = sorted(m["id"] for m in r["印"] if m["行の印の数"] == 0)
    assert nomark == ["g06", "g10", "g13"]
    g08 = [j for j in r["区分"] if j["id"] == "g08" and j["比べ方"] == "C2-暦の年・全部"]
    assert [(j["印"], j["区分"], j["差"], j["書き方が混ざる"], j["差が 2 年以上"]) for j in g08] == [
        ("令和６年３月分", "B", -4, True, True), ("令和2年4月分", "A", 0, True, False)]
    # 同じ行が、比べ方を替えると別の区分になる
    by = {(j["比べ方"], j["id"]): j["区分"] for j in r["区分"]}
    assert (by[("C1-暦の年・先頭", "g04")], by[("C3-年度・先頭", "g04")]) == ("C", "A")
    assert (by[("C1-暦の年・先頭", "g14")], by[("C3-年度・先頭", "g14")]) == ("A", "B")
    assert (by[("C1-暦の年・先頭", "g01")], by[("C3-年度・先頭", "g01")]) == ("A", "B")
    assert all(ok for _, ok in E.verify(*load("gousei")))


def test_gousei_shelf_has_empty_years():
    r = E.run(*load("gousei"))
    shelf = {s["年"]: s for s in r["棚"] if s["比べ方"] == "C1-暦の年・先頭"}
    assert (min(shelf), max(shelf)) == (2018, 2027)
    assert (shelf[2022]["印の行数"], shelf[2022]["日付の行数"]) == (0, 0)
    assert (shelf[2023]["印の行数"], shelf[2023]["日付の行数"], shelf[2023]["重なる行数"]) == (1, 0, 0)
    assert (shelf[2025]["印の文字列の通り数"], shelf[2025]["印の行数"], shelf[2025]["日付の行数"],
            shelf[2025]["重なる行数"]) == (2, 3, 3, 2)
    assert sum(s["日付の行数"] for s in shelf.values()) == 14


def test_kowashita_hits_all_six_reasons():
    r = E.run(*load("kowashita"))
    got = collections.Counter(b["理由"] for b in r["別枠"])
    assert set(got) == set(E.REASONS)
    assert len(r["別枠"]) == 20
    assert dict(got) == {E.R_DATE: 2, E.R_SOURCE: 3, E.R_ERA: 1, E.R_SHAPE: 6, E.R_DUP: 3, E.R_NUM: 5}
    assert r["数"]["使った行"] == 1
    # 正規表現を書いた登録は、式として評価されずに別枠へ行く
    assert any(b["id"] == "K8-式" and b["理由"] == E.R_SHAPE for b in r["別枠"])


def test_row_order_does_not_matter():
    t = load("gousei")
    assert E.digest(E.run(*t)) == E.digest(E.run(list(reversed(t[0])), *t[1:]))


def test_source_has_no_offsets_and_no_banned_calls():
    assert E.source_counts({2018, 1988, 1925, 1911, 1867}) == {"差と同じ整数の定数": 0, "呼び出し": 0}
    src = (ROOT / "era_shelf.py").read_text(encoding="utf-8")
    assert "import re" not in src and "urllib" not in src and "socket" not in src


def test_cli_exit_codes():
    def call(name, rows="rows.csv", extra=()):
        d = FX / name
        return subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "era_shelf.py"), "--rows", str(d / rows),
                               "--eras", str(d / "eras.csv"), "--writings", str(d / "writings.csv"),
                               "--compares", str(d / "compares.csv"), *extra], capture_output=True, text=True,
                              encoding="utf-8")
    p = call("gousei", extra=("--verify",))
    assert p.returncode == 3
    assert p.stdout.count(": 合う") == 5 and "合わない" not in p.stdout
    assert call("kowashita", rows="rows_no_column.csv").returncode == 2
    assert call("shutten", extra=("--verify",)).returncode == 3


# ---------------------------------------------------------------- 数表の出典の欄(記事に載せた件数)

H1, H2, H3, H4, H5 = ("H1-暦の年・先頭", "H2-暦の年・全部", "H3-年度・先頭", "H4-年度・全部", "H5-3 月始まり・先頭")
W1, W2, W3, W4, W5 = ("W1-全角の年月分", "W2-半角の年月分", "W3-半角の年度", "W4-略記", "W5-法令の番号")


def shutten():
    return E.run(*load("shutten"))


def test_measure_table_size():
    r = shutten()
    assert r["数"] == {"行の表": 1681, "使った行": 1681, "別枠の行": 0, "文字列の通り数": 55,
                       "元号": 2, "書き方": 8, "比べ方": 5}
    assert len(r["別枠"]) == 0


def test_measure_marks_per_string():
    r = shutten()
    rows_by_n = collections.Counter()
    strings_by_n = collections.defaultdict(set)
    seen = set()
    for m in r["印"]:
        strings_by_n[m["行の印の数"]].add(m["文字列"])
        if m["id"] not in seen:
            seen.add(m["id"])
            rows_by_n[m["行の印の数"]] += 1
    assert dict(rows_by_n) == {1: 1524, 0: 156, 2: 1}
    assert {k: len(v) for k, v in strings_by_n.items()} == {1: 40, 0: 14, 2: 1}
    kinds = collections.Counter(m["数の字"] for m in r["印"] if m["行の印の数"])
    assert dict(kinds) == {"全角": 346, "半角": 1180}


def test_measure_by_writing_first_mark():
    r = shutten()
    got = {k["書き方"]: (k["文字列の通り数"], k["行数"]) for k in r["件数"] if k["比べ方"] == H1}
    assert got == {W1: (7, 346), W2: (0, 0), W3: (8, 96), W4: (24, 1079), W5: (2, 4),
                   "W6-全角の年度": (0, 0), "W7-半角の年": (0, 0), "W8-全角の年": (0, 0), "印なし": (14, 156)}
    got_all = {k["書き方"]: (k["文字列の通り数"], k["行数"]) for k in r["件数"] if k["比べ方"] == H2}
    assert got_all[W2] == (1, 1)
    assert sum(1 for w, v in got_all.items() if w != "印なし" and v[1] > 0) == 5
    assert sum(1 for w, v in got.items() if w != "印なし" and v[1] > 0) == 4


def test_measure_calendar_year():
    r = shutten()
    assert counts(r, H1, W1) == (345, 1, 0)
    assert counts(r, H1, W3) == (93, 2, 1)
    assert counts(r, H1, W4) == (1073, 0, 6)
    assert counts(r, H1, W5) == (1, 0, 3)
    assert kubun(r, H1) == {"A": 1512, "B": 3, "C": 10, "D": 156}
    assert sum(1 for j in r["区分"] if j["比べ方"] == H1 and j["区分"] in "BC") == 13
    assert counts(r, H2, W2) == (1, 0, 0)
    assert kubun(r, H2) == {"A": 1513, "B": 3, "C": 10, "D": 156}


def test_measure_fiscal_year():
    r = shutten()
    assert counts(r, H3, W1) == (47, 299, 0)
    assert counts(r, H3, W3) == (93, 2, 1)
    assert counts(r, H3, W4) == (1079, 0, 0)
    assert counts(r, H3, W5) == (1, 0, 3)
    assert kubun(r, H3) == {"A": 1220, "B": 301, "C": 4, "D": 156}
    assert sum(1 for j in r["区分"] if j["比べ方"] == H3 and j["区分"] in "BC") == 305
    assert kubun(r, H4) == {"A": 1221, "B": 301, "C": 4, "D": 156}


def test_measure_march_start():
    r = shutten()
    assert counts(r, H5, W1) == (345, 1, 0)
    assert counts(r, H5, W4) == (1077, 0, 2)
    assert sum(1 for j in r["区分"] if j["比べ方"] == H5 and j["区分"] in "BC") == 9


def test_measure_rows_that_differ():
    r = shutten()
    h1 = [j for j in r["区分"] if j["比べ方"] == H1 and j["区分"] in "BC"]
    got = sorted((j["id"], j["印"], j["日付"], j["差"]) for j in h1)
    assert got == [
        ("0345:子ども子育て拠出金率", "令和６年３月分", "2020-04-01", -4),
        ("0347:標準報酬月額等級表_厚年", "令和7年法律第", "2027-09-01", 2),
        ("0348:標準報酬月額等級表_厚年", "令和7年法律第", "2028-09-01", 3),
        ("0349:標準報酬月額等級表_厚年", "令和7年法律第", "2029-09-01", 4),
        ("0475:地域別最低賃金", "R7", "2026-03-31", 1),
        ("0522:地域別最低賃金", "R7", "2026-01-01", 1),
        ("0591:地域別最低賃金", "R7", "2026-03-01", 1),
        ("1184:地域別最低賃金", "R7", "2026-01-01", 1),
        ("1347:地域別最低賃金", "R7", "2026-01-01", 1),
        ("1370:地域別最低賃金", "R7", "2026-01-01", 1),
        ("1673:老齢基礎年金_満額_月額", "令和8年度", "2025-04-01", -1),
        ("1676:国民年金保険料_月額", "令和8年度", "2027-04-01", 1),
        ("1677:在職老齢年金_支給停止調整額", "令和8年度", "2025-04-01", -1),
    ]
    assert sum(1 for j in h1 if j["差が 2 年以上"]) == 4
    mixed = {j["id"] for j in r["区分"] if j["書き方が混ざる"]}
    assert mixed == {"0345:子ども子育て拠出金率"}
    months = collections.Counter(j["日付"][5:7] for j in r["区分"] if j["比べ方"] == H1 and j["書き方"] == W1)
    assert dict(months) == {"03": 298, "04": 48}


def test_measure_shelf():
    r = shutten()
    h1 = {s["年"]: (s["印の文字列の通り数"], s["印の行数"], s["日付の行数"], s["重なる行数"])
          for s in r["棚"] if s["比べ方"] == H1}
    h3 = {s["年"]: (s["印の文字列の通り数"], s["印の行数"], s["日付の行数"], s["重なる行数"])
          for s in r["棚"] if s["比べ方"] == H3}
    assert (min(h1), max(h1), len(h1)) == (1989, 2029, 41)
    assert sum(1 for v in h1.values() if v[1] == 0 and v[2] == 0) == 11
    assert sum(1 for v in h1.values() if v[1] == 0) == 16
    assert sum(1 for v in h1.values() if v[1] > 0) == 25
    assert sum(1 for v in h1.values() if v[1] > 0 and v[1] == v[2] == v[3]) == 17
    assert h1[2002] == (1, 47, 47, 47) and h1[2003] == (1, 5, 5, 5)
    assert h1[2017] == (1, 47, 86, 47)
    assert h1[2020] == (2, 41, 42, 41)
    assert h1[2023] == (1, 47, 55, 47)
    assert h1[2024] == (5, 202, 225, 201)
    assert h1[2025] == (6, 165, 187, 156)
    assert h1[2026] == (7, 172, 226, 169)
    assert (h1[2027], h1[2028], h1[2029]) == ((0, 0, 2, 0), (0, 0, 1, 0), (0, 0, 1, 0))
    assert h3[2023] == (1, 47, 154, 47)
    assert h3[2024] == (5, 202, 225, 102)
    assert h3[2025] == (6, 165, 194, 63)
    assert h3[2026] == (7, 172, 120, 69)
    assert sum(v[3] for v in h1.values()) == 1512
    assert sum(v[3] for v in h3.values()) == 1220
    assert sum(v[1] for v in h1.values()) == 1525


def test_measure_verify_and_digest():
    t = load("shutten")
    assert [ok for _, ok in E.verify(*t)] == [True] * 5
    assert E.digest(E.run(*t)) == "6c34a014c92c44c7f7e908ec994f164f12a7015cea422e24d34b41998ca53481"
    assert E.exit_code(E.run(*t)) == 3


def test_measure_shelf_bands():
    """図に載せた、年の帯ごとの合計(印の行数 / 日付の行数 / 重なる行数)。"""
    r = shutten()

    def band(cid, a, b):
        sh = [s for s in r["棚"] if s["比べ方"] == cid and a <= s["年"] <= b]
        return (len(sh), sum(s["印の行数"] for s in sh), sum(s["日付の行数"] for s in sh), sum(s["重なる行数"] for s in sh))

    assert band(H1, 1989, 2001) == (13, 0, 2, 0)
    assert band(H1, 2002, 2023) == (22, 986, 1037, 986)
    assert band(H1, 2024, 2026) == (3, 539, 638, 526)
    assert band(H1, 2027, 2029) == (3, 0, 4, 0)
    assert band(H3, 2002, 2023) == (22, 986, 1136, 986)
    assert band(H3, 2024, 2026) == (3, 539, 539, 234)
    assert band(H3, 2027, 2029) == (3, 0, 4, 0)
