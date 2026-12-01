"""band_shift の試験。合成の表(fixtures/gousei)・崩した表(fixtures/kowashita)と、
数表の JSON から写した帯の表(fixtures/shutten)で測った値の固定。記事に載せる件数は全部ここで == で固定する。
"""
from __future__ import annotations

import collections
import random
import subprocess
import sys
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
FX = ROOT / "fixtures"
sys.path.insert(0, str(ROOT))
import band_shift as B  # noqa: E402

Y1, Y2, Y3 = "Y1-開いている・以上と未満", "Y2-書かれていない・以上と未満", "Y3-開いている・決めない"


def load(name: str, pairs: str = "pairs.csv", readings: str = "readings.csv"):
    d = FX / name
    return B.read_csv(d / "bands.csv"), B.read_csv(d / pairs), B.read_csv(d / readings)


def summ(res: dict, pair: str, reading: str) -> dict:
    (s,) = [s for s in res["件数"] if s["対"] == pair and s["読み方"] == reading]
    return s


def classes(res: dict, pair: str, reading: str) -> tuple:
    n = summ(res, pair, reading)["区分"]
    return tuple(n[c] for c in "ABCDE")


def segs(res: dict, pair: str, reading: str) -> list[dict]:
    return [r for r in res["切れ目"] if r["対"] == pair and r["読み方"] == reading]


def band(lo, lo_eq, hi, hi_eq, no="1"):
    d = lambda v: None if v is None else Decimal(str(v))  # noqa: E731
    return {"帯": no, "lo": d(lo), "hi": d(hi), "lo_eq": lo_eq, "hi_eq": hi_eq, "返すもの": "", "出典": "t"}


def point(v):
    return {"kind": "点", "at": Decimal(str(v))}


def span(a, b):
    d = lambda v: None if v is None else Decimal(str(v))  # noqa: E731
    return {"kind": "区間", "lo": d(a), "hi": d(b)}


# ---------- 帯が切れ目に当たるか ----------
def test_hit_point_follows_equal_signs():
    b = band(10, "以上", 20, "未満")
    assert [B._hit(b, point(v), B.OPEN, B.HALF_OPEN) for v in (9, 10, 15, 20, 21)] == ["no", "yes", "yes", "no", "no"]
    b = band(10, "超", 20, "以下")
    assert [B._hit(b, point(v), B.OPEN, B.HALF_OPEN) for v in (10, 20)] == ["no", "yes"]


def test_hit_blank_equal_sign_follows_reading():
    b = band(10, "", 20, "")
    assert [B._hit(b, point(v), B.OPEN, B.HALF_OPEN) for v in (10, 20)] == ["yes", "no"]
    assert [B._hit(b, point(v), B.OPEN, B.UNDECIDED) for v in (10, 15, 20)] == ["maybe", "yes", "maybe"]


def test_hit_blank_end_follows_reading():
    b = band(None, "", 20, "未満")
    assert B._hit(b, span(None, 20), B.OPEN, B.HALF_OPEN) == "yes"
    assert B._hit(b, span(None, 20), B.UNWRITTEN, B.HALF_OPEN) == "maybe"
    assert B._hit(b, span(20, None), B.UNWRITTEN, B.HALF_OPEN) == "no"      # 書かれた端で外れるなら「当たらない」
    both = band(None, "", None, "")
    assert B._hit(both, point(5), B.OPEN, B.HALF_OPEN) == "yes"
    assert B._hit(both, point(5), B.UNWRITTEN, B.HALF_OPEN) == "maybe"


def test_hit_span_between_neighbouring_points():
    b = band(10, "超", 20, "未満")
    assert B._hit(b, span(10, 20), B.OPEN, B.HALF_OPEN) == "yes"     # 区間は端の等号に左右されない
    assert B._hit(b, span(None, 10), B.OPEN, B.HALF_OPEN) == "no"
    assert B._hit(b, span(20, None), B.OPEN, B.HALF_OPEN) == "no"


def test_unreadable_ends():
    for s in ("1,000", "５０", "abc", "1e3", "1_000", "NaN", "Infinity"):
        try:
            B._dec(s)
        except B.InvalidOperation:
            continue
        raise AssertionError(s)
    assert B._dec("") is None and B._dec(" 0.50 ") == Decimal("0.5") and B._dec("-3") == Decimal(-3)


# ---------- 合成の表 ----------
def test_gousei_counts():
    res = B.run(*load("gousei"))
    assert res["入力"] == {"帯の表": 30, "使った帯": 30, "対": 6, "使った対": 6, "読み方": 3}
    assert len(res["切れ目"]) == 156 and len(res["境目"]) == 23 and res["別枠"] == []
    want = {  # (A, B, C, D, E)
        ("P1-全部動く", Y1): (6, 4, 2, 0, 1), ("P1-全部動く", Y2): (4, 2, 2, 4, 1), ("P1-全部動く", Y3): (6, 4, 2, 0, 1),
        ("P2-動かない", Y1): (5, 0, 0, 0, 0), ("P2-動かない", Y2): (2, 0, 0, 3, 0), ("P2-動かない", Y3): (3, 0, 0, 2, 0),
        ("P3-帯が増える", Y1): (0, 5, 2, 0, 0), ("P3-帯が増える", Y2): (0, 0, 0, 7, 0), ("P3-帯が増える", Y3): (0, 5, 2, 0, 0),
        ("P4-帯が減る", Y1): (4, 2, 0, 0, 3), ("P4-帯が減る", Y2): (4, 2, 0, 0, 3), ("P4-帯が減る", Y3): (4, 2, 0, 0, 3),
        ("P5-等号だけ違う", Y1): (4, 1, 0, 0, 2), ("P5-等号だけ違う", Y2): (4, 1, 0, 0, 2), ("P5-等号だけ違う", Y3): (4, 1, 0, 0, 2),
        ("P6-隙間と小数", Y1): (4, 0, 4, 0, 3), ("P6-隙間と小数", Y2): (4, 0, 4, 0, 3), ("P6-隙間と小数", Y3): (4, 0, 4, 0, 3),
    }
    assert {(s["対"], s["読み方"]): classes(res, s["対"], s["読み方"]) for s in res["件数"]} == want


def test_gousei_all_edges_move():
    res = B.run(*load("gousei"))
    s = summ(res, "P1-全部動く", Y1)
    assert s["境目の数"] == {"前": 3, "後": 3, "共通": 0, "和集合": 6}
    assert s["切れ目の数"] == {"点": 6, "区間": 7}
    assert s["向き"] == {"番号が小さくなる": 4, "番号が大きくなる": 0, "出さない": 0}
    assert s["印"] == {B.MARK_TEXT: 2, B.MARK_MULTI: 0}
    rows = segs(res, "P1-全部動く", Y1)
    assert [(r["種類"], r["下の端"], r["上の端"], r["幅"], r["前の帯"], r["後の帯"], r["区分"]) for r in rows[:5]] == [
        ("区間", "", "10", "", [], [], "E"),
        ("点", "10", "10", "", ["1"], [], "C"),
        ("区間", "10", "20", "10", ["1"], [], "C"),
        ("点", "20", "20", "", ["1"], ["1"], "A"),
        ("区間", "20", "100", "80", ["1"], ["1"], "A"),
    ]
    marked = [r for r in rows if B.MARK_TEXT in r["印"]]
    assert [(r["種類"], r["下の端"]) for r in marked] == [("点", "110"), ("区間", "110")]
    assert marked[0]["前の返すもの"] == ["中の段(100 から 200 の按分)"] and marked[0]["後の返すもの"] == ["中の段(110 から 220 の按分)"]


def test_gousei_reverse_pair_gives_larger_numbers():
    bands, pairs, readings = load("gousei")
    back = [{**p, "前の版": p["後の版"], "後の版": p["前の版"]} for p in pairs if p["対"] == "P1-全部動く"]
    res = B.run(bands, back, readings)
    assert summ(res, "P1-全部動く", Y1)["向き"] == {"番号が小さくなる": 0, "番号が大きくなる": 4, "出さない": 0}


def test_gousei_added_band_with_two_blank_ends():
    res = B.run(*load("gousei"))
    s = summ(res, "P3-帯が増える", Y1)
    assert s["帯の数"] == {"前": 2, "後": 3} and s["境目の数"] == {"前": 3, "後": 3, "共通": 3, "和集合": 3}
    rows = segs(res, "P3-帯が増える", Y1)
    assert [(r["前の帯"], r["後の帯"], r["区分"], r["向き"]) for r in rows] == [
        ([], ["3"], "C", ""), (["1"], ["1", "3"], "B", ""), (["1"], ["1", "3"], "B", ""), (["2"], ["2", "3"], "B", ""),
        (["2"], ["2", "3"], "B", ""), (["2"], ["2", "3"], "B", ""), ([], ["3"], "C", "")]
    assert s["印"][B.MARK_MULTI] == 5          # 当たった帯は全部並べ、先頭を選ばない
    rows = segs(res, "P3-帯が増える", Y2)
    assert all(r["区分"] == "D" and r["後の決められない帯"] == ["3"] for r in rows)
    assert [r["後の帯"] for r in rows][1] == ["1"]     # 書かれた端で決まる帯は並ぶ。空の端は埋めない


def test_gousei_only_equal_sign_differs():
    res = B.run(*load("gousei"))
    rows = segs(res, "P5-等号だけ違う", Y1)
    got = [(r["種類"], r["下の端"], r["上の端"], r["前の帯"], r["後の帯"], r["区分"]) for r in rows]
    assert got[2:5] == [
        ("区間", "0", "30", ["1"], ["1"], "A"),
        ("点", "30", "30", ["2"], ["1"], "B"),      # 点の行だけが B
        ("区間", "30", "60", ["2"], ["2"], "A"),    # 両隣の区間は A のまま
    ]
    assert summ(res, "P5-等号だけ違う", Y1)["境目の数"] == {"前": 3, "後": 3, "共通": 3, "和集合": 3}


def test_gousei_gap_and_decimal_ends():
    res = B.run(*load("gousei"))
    rows = segs(res, "P6-隙間と小数", Y1)
    assert [(r["下の端"], r["上の端"], r["幅"], r["前の帯"], r["後の帯"], r["区分"]) for r in rows if r["区分"] == "C"] == [
        ("1.5", "1.5", "", [], ["1"], "C"), ("1.5", "2", "0.5", [], ["1"], "C"),
        ("2", "2", "", [], ["2"], "C"), ("2", "2.5", "0.5", [], ["2"], "C")]
    assert summ(res, "P6-隙間と小数", Y1)["境目の数"] == {"前": 4, "後": 3, "共通": 2, "和集合": 5}   # 0.5 と 0.50 は同じ点


def test_gousei_blank_equal_signs():
    res = B.run(*load("gousei"))
    rows = segs(res, "P2-動かない", Y3)
    assert [(r["種類"], r["区分"]) for r in rows] == [("区間", "A"), ("点", "D"), ("区間", "A"), ("点", "D"), ("区間", "A")]
    rows = segs(res, "P2-動かない", Y2)
    assert [r["区分"] for r in rows] == ["D", "A", "A", "D", "D"]


def test_edge_list():
    res = B.run(*load("gousei"))
    e = [x for x in res["境目"] if x["対"] == "P4-帯が減る"]
    assert [(x["境目"], x["在る版"], x["前の版の帯"], x["後の版の帯"]) for x in e] == [
        ("0", "両方", ["1の下端"], ["1の下端"]),
        ("5", "両方", ["1の上端", "2の下端"], ["1の上端", "2の下端"]),
        ("9", "前の版", ["2の上端", "3の下端"], []),
        ("12", "両方", ["3の上端"], ["2の上端"])]


# ---------- 崩した表 ----------
def test_kowashita_hits_all_six_reasons():
    res = B.run(*load("kowashita"))
    n = collections.Counter(x["理由"] for x in res["別枠"])
    assert set(n) == set(B.REASONS) and len(B.REASONS) == 6
    assert n == {B.R_NUM: 4, B.R_SRC: 2, B.R_DUP: 2, B.R_ORDER: 1, B.R_PAIR: 2, B.R_EQ: 3}
    assert len(res["別枠"]) == 14
    assert res["入力"] == {"帯の表": 15, "使った帯": 4, "対": 4, "使った対": 1, "読み方": 1}
    assert classes(res, "Q1-通る対", Y1) == (4, 2, 0, 0, 3)


def test_bad_reading_is_an_input_error():
    bands, pairs, _ = load("kowashita")
    bad = B.read_csv(FX / "kowashita" / "readings_bad.csv")
    try:
        B.run(bands, pairs, bad)
    except B.InputError:
        return
    raise AssertionError("読み方の登録が一覧に無い字でも通ってしまった")


# ---------- 決定論と検算 ----------
def test_row_order_does_not_matter():
    bands, pairs, readings = load("gousei")
    base = B.run(bands, pairs, readings)["sha256"]
    rnd = random.Random(20261201)
    for _ in range(5):
        b2, p2, r2 = bands[:], pairs[:], readings[:]
        rnd.shuffle(b2); rnd.shuffle(p2); rnd.shuffle(r2)
        assert B.run(b2, p2, r2)["sha256"] == base


def test_verify_and_banned_calls():
    assert [ok for _, ok in B.verify(*load("gousei"))] == [True] * 5
    assert [ok for _, ok in B.verify(*load("kowashita"))] == [True] * 5
    src = (ROOT / "band_shift.py").read_text(encoding="utf-8")
    assert B.banned_calls(src) == 0
    assert B.banned_calls("x = float('1')\ny = eval('1')\nimport datetime\nz = datetime.date.today()\n") == 3


def test_cli_exit_codes(monkeypatch, capsys):
    g, k = FX / "gousei", FX / "kowashita"
    base = ["--bands", str(g / "bands.csv")]
    assert B.main(base + ["--pairs", str(g / "only_same.csv"), "--readings", str(g / "only_y1.csv"), "--verify"]) == 0
    assert B.main(base + ["--pairs", str(g / "pairs.csv"), "--readings", str(g / "readings.csv"), "--verify"]) == 3
    assert B.main(base + ["--pairs", str(g / "pairs.csv"), "--readings", str(k / "readings_bad.csv")]) == 2
    assert B.main(base + ["--pairs", str(g / "nai.csv"), "--readings", str(g / "readings.csv")]) == 2
    monkeypatch.setattr(B, "banned_calls", lambda src: 1)
    assert B.main(base + ["--pairs", str(g / "only_same.csv"), "--readings", str(g / "only_y1.csv"), "--verify"]) == 4
    capsys.readouterr()


def test_cli_runs_as_a_command():
    g = FX / "gousei"
    p = subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "band_shift.py"), "--bands", str(g / "bands.csv"),
                        "--pairs", str(g / "pairs.csv"), "--readings", str(g / "readings.csv"), "--verify"],
                       capture_output=True, text=True, encoding="utf-8")
    assert p.returncode == 3
    assert p.stdout.count(": 合う") == 5 and "合わない" not in p.stdout


# ---------- 数表から写した帯の表で測った値(記事に載せる件数) ----------
KIHON = [f"基本手当 {a} {y}" for a in ("30歳未満", "30〜44歳", "45〜59歳", "60〜64歳") for y in ("2024→2025", "2025→2026")]
KENPO = ["健保 2024→2025", "健保 2025→2026"]
KOUNEN = ["厚年 2020→2027", "厚年 2027→2028", "厚年 2028→2029"]
EX = "基本手当 30〜44歳 2024→2025"


def shutten():
    return B.run(*load("shutten"))


def total(res, pairs, reading):
    t = [0] * 5
    for p in pairs:
        t = [a + b for a, b in zip(t, classes(res, p, reading))]
    return tuple(t)


def test_measure_table_size():
    bands, pairs, readings = load("shutten")
    res = B.run(bands, pairs, readings)
    assert len(bands) == 332 and len({(b["版"], b["対象"]) for b in bands}) == 19
    assert len(pairs) == 13 and (len(KIHON), len(KENPO), len(KOUNEN)) == (8, 2, 3) and len(readings) == 3
    assert res["入力"] == {"帯の表": 332, "使った帯": 332, "対": 13, "使った対": 13, "読み方": 3}
    assert res["別枠"] == []
    assert len(res["切れ目"]) == 1605 and len(res["境目"]) == 261
    n = collections.Counter(b["対象"].split(" ")[0] for b in bands)
    assert n == {"基本手当日額_計算式": 48, "標準報酬月額等級表_健保": 150, "標準報酬月額等級表_厚年": 134}
    blank_eq = [b for b in bands if not b["下端の等号"] and not b["上端の等号"]]
    assert len(blank_eq) == 284          # 等級表の 2 つは等号の欄が無い
    both_blank = [b for b in bands if not b["下端"] and not b["上端"]]
    assert [(b["版"], b["帯"]) for b in both_blank] == [
        ("2027-09-01", "33"), ("2028-09-01", "33"), ("2028-09-01", "34"),
        ("2029-09-01", "33"), ("2029-09-01", "34"), ("2029-09-01", "35")]


def test_measure_kihon_every_pair_has_no_common_edge():
    res = shutten()
    for p in KIHON:
        for y in (Y1, Y2, Y3):
            s = summ(res, p, y)
            assert s["帯の数"] == {"前": 4, "後": 4}
            assert s["境目の数"] == {"前": 4, "後": 4, "共通": 0, "和集合": 8}
            assert s["切れ目の数"] == {"点": 8, "区間": 9}
        assert classes(res, p, Y1) == (8, 6, 2, 0, 1)
        assert classes(res, p, Y3) == (8, 6, 2, 0, 1)      # 等号の欄が埋まっている表は、等号の読み方で動かない
        assert classes(res, p, Y2) == (7, 4, 2, 3, 1)
        assert summ(res, p, Y1)["向き"] == {"番号が小さくなる": 6, "番号が大きくなる": 0, "出さない": 0}
        assert summ(res, p, Y1)["印"] == {B.MARK_TEXT: 4, B.MARK_MULTI: 0}
        assert summ(res, p, Y2)["印"] == {B.MARK_TEXT: 3, B.MARK_MULTI: 0}


def test_measure_kihon_totals():
    res = shutten()
    assert total(res, KIHON, Y1) == (64, 48, 16, 0, 8) and sum(total(res, KIHON, Y1)) == 136
    assert total(res, KIHON, Y2) == (56, 32, 16, 24, 8)
    rows = [r for r in res["切れ目"] if r["対"] in KIHON and r["読み方"] == Y1]
    b = [r for r in rows if r["区分"] == "B"]
    assert len(b) == 48 and all(r["向き"] == "番号が小さくなる" for r in b)
    assert collections.Counter(r["種類"] for r in b) == {"点": 24, "区間": 24}
    a = [r for r in rows if r["区分"] == "A"]
    changed = [r for r in a if B.MARK_TEXT in r["印"]]
    same = [r for r in a if not r["印"]]
    assert (len(a), len(changed), len(same)) == (64, 32, 32)
    assert collections.Counter(r["前の帯"][0] for r in changed) == {"2": 24, "4": 8}
    assert collections.Counter(r["前の帯"][0] for r in same) == {"1": 16, "3": 16}
    assert {r["前の返すもの"][0] for r in same} == {"0.8ｗ", "0.5ｗ", "0.45ｗ"}
    c = [r for r in rows if r["区分"] == "C"]
    assert len(c) == 16 and all(r["前の帯"] == ["1"] and r["後の帯"] == [] for r in c)
    e = [r for r in rows if r["区分"] == "E"]
    assert len(e) == 8 and all(r["種類"] == "区間" and r["下の端"] == "" for r in e)


def test_measure_example_pair():
    res = shutten()
    rows = segs(res, EX, Y1)
    got = [(r["種類"], r["下の端"], r["上の端"], r["幅"], "・".join(r["前の帯"]), "・".join(r["後の帯"]), r["区分"],
            B.MARK_TEXT in r["印"]) for r in rows]
    assert got == [
        ("区間", "", "2869", "", "", "", "E", False),
        ("点", "2869", "2869", "", "1", "", "C", False),
        ("区間", "2869", "3014", "145", "1", "", "C", False),
        ("点", "3014", "3014", "", "1", "1", "A", False),
        ("区間", "3014", "5200", "2186", "1", "1", "A", False),
        ("点", "5200", "5200", "", "2", "1", "B", False),
        ("区間", "5200", "5340", "140", "2", "1", "B", False),
        ("点", "5340", "5340", "", "2", "2", "A", True),
        ("区間", "5340", "12790", "7450", "2", "2", "A", True),
        ("点", "12790", "12790", "", "2", "2", "A", True),
        ("区間", "12790", "13140", "350", "3", "2", "B", False),
        ("点", "13140", "13140", "", "3", "2", "B", False),
        ("区間", "13140", "15690", "2550", "3", "3", "A", False),
        ("点", "15690", "15690", "", "3", "3", "A", False),
        ("区間", "15690", "16110", "420", "4", "3", "B", False),
        ("点", "16110", "16110", "", "4", "3", "B", False),
        ("区間", "16110", "", "", "4", "4", "A", True),
    ]
    assert len(got) == 17
    r = rows[8]
    assert r["前の返すもの"] == ["0.8ｗ－0.3｛（ｗ－5200）/（12790－5200）｝ｗ"]
    assert r["後の返すもの"] == ["0.8ｗ－0.3｛（ｗ－5340）/（13140－5340）｝ｗ"]
    assert (rows[16]["前の返すもの"], rows[16]["後の返すもの"]) == (["7,845"], ["8,055"])
    d = [(x["種類"], x["下の端"], x["上の端"]) for x in segs(res, EX, Y2) if x["区分"] == "D"]
    assert d == [("区間", "15690", "16110"), ("点", "16110", "16110"), ("区間", "16110", "")]


def test_measure_kenpo():
    res = shutten()
    for p in KENPO:
        for y in (Y1, Y2, Y3):
            s = summ(res, p, y)
            assert s["帯の数"] == {"前": 50, "後": 50}
            assert s["境目の数"] == {"前": 49, "後": 49, "共通": 49, "和集合": 49}
            assert s["切れ目の数"] == {"点": 49, "区間": 50}
            assert s["印"] == {B.MARK_TEXT: 0, B.MARK_MULTI: 0}
        assert classes(res, p, Y1) == (99, 0, 0, 0, 0)
        assert classes(res, p, Y2) == (96, 0, 0, 3, 0)
        assert classes(res, p, Y3) == (50, 0, 0, 49, 0)
        d = [(r["種類"], r["下の端"], r["上の端"]) for r in segs(res, p, Y2) if r["区分"] == "D"]
        assert d == [("区間", "", "63000"), ("点", "1355000", "1355000"), ("区間", "1355000", "")]


def test_measure_kounen():
    res = shutten()
    want_bands = {"厚年 2020→2027": (32, 33), "厚年 2027→2028": (33, 34), "厚年 2028→2029": (34, 35)}
    for p in KOUNEN:
        for y in (Y1, Y2, Y3):
            s = summ(res, p, y)
            assert (s["帯の数"]["前"], s["帯の数"]["後"]) == want_bands[p]
            assert s["境目の数"] == {"前": 33, "後": 33, "共通": 33, "和集合": 33}      # 帯が増えても境目は増えない
            assert s["切れ目の数"] == {"点": 33, "区間": 34}
        assert classes(res, p, Y2) == (0, 0, 0, 67, 0)
    assert classes(res, "厚年 2020→2027", Y1) == (0, 64, 3, 0, 0)
    assert classes(res, "厚年 2027→2028", Y1) == (0, 67, 0, 0, 0)
    assert classes(res, "厚年 2028→2029", Y1) == (0, 67, 0, 0, 0)
    assert classes(res, "厚年 2020→2027", Y3) == (0, 32, 2, 33, 0)
    assert classes(res, "厚年 2027→2028", Y3) == (0, 34, 0, 33, 0)
    s = summ(res, "厚年 2020→2027", Y1)
    assert s["向き"] == {"番号が小さくなる": 0, "番号が大きくなる": 0, "出さない": 64} and s["印"][B.MARK_MULTI] == 64
    assert summ(res, "厚年 2027→2028", Y1)["印"][B.MARK_MULTI] == 67
    rows = segs(res, "厚年 2020→2027", Y1)
    c = [(r["種類"], r["下の端"], r["上の端"], r["前の帯"], r["後の帯"]) for r in rows if r["区分"] == "C"]
    assert c == [("区間", "", "83000", [], ["33"]), ("点", "665000", "665000", [], ["33"]), ("区間", "665000", "", [], ["33"])]
    assert (rows[1]["下の端"], rows[1]["前の帯"], rows[1]["後の帯"]) == ("83000", ["1"], ["1", "33"])
    assert (rows[-3]["下の端"], rows[-3]["上の端"], rows[-3]["前の帯"], rows[-3]["後の帯"]) == ("635000", "665000", ["32"], ["32", "33"])
    rows = segs(res, "厚年 2020→2027", Y2)
    assert (rows[0]["前の帯"], rows[0]["後の帯"], rows[0]["後の決められない帯"]) == ([], [], ["33"])
    assert (rows[1]["前の帯"], rows[1]["後の帯"], rows[1]["後の決められない帯"]) == (["1"], ["1"], ["33"])
    last = segs(res, "厚年 2028→2029", Y1)[-1]
    assert (last["前の帯"], last["後の帯"]) == (["33", "34"], ["33", "34", "35"])


def test_measure_verify_and_digest():
    bands, pairs, readings = load("shutten")
    assert [ok for _, ok in B.verify(bands, pairs, readings)] == [True] * 5
    assert B.run(bands, pairs, readings)["sha256"] == "e7582a7c9d8c19a5ed3b79195b3c8cfc71f5b86b83ce9ee84dde1ba0a0d74164"
    assert B.exit_code(B.run(bands, pairs, readings)) == 3
