"""unit_marks のテスト。記事に載せる数は、ここで `==` で固定する(値が変われば記事も変える)。"""
from __future__ import annotations

import hashlib
import subprocess
import sys
from decimal import Decimal
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import unit_marks as um  # noqa: E402

FIX = ROOT / "fixtures"
RULES = Path("C:/work/sharoushi-rules/rules_unified.json")


def load(name):
    d = FIX / name
    return (um.read_table(d / "atai.csv", um.VALUE_COLS), um.read_table(d / "arika.csv", um.MARK_COLS),
            um.read_table(d / "obi.csv", um.BAND_COLS))


def run(name):
    return um.judge(*load(name))


def val(i, name, text, unit="", kind="", cell="", src="x"):
    return dict(zip(um.VALUE_COLS, [i, name, text, unit, kind, "行の値", cell, src]))


def mark(i, kind, text, unit, src="x"):
    return dict(zip(um.MARK_COLS, [i, kind, text, unit, src]))


def band(i, lo, hi, edge, src="x"):
    return dict(zip(um.BAND_COLS, [i, lo, hi, edge, src]))


# ---------- 合成の表 ----------
def test_gousei_counts():
    r = run("gousei")
    assert r["値の表の行数"] == 17
    assert r["別枠に落ちた値の行数"] == 4
    assert r["並んだ値の数"] == 13
    assert r["区分"] == {"A": 4, "B": 5, "C": 1, "D": 3}
    assert r["補助の印"] == {um.FLAG_SPLIT: 5, um.FLAG_FIELD: 1}
    assert {k: len(v) for k, v in r["別枠"].items()} == {
        "出典が空": 2, "同じ値の id が 2 行以上": 2, "値の字が数に読めない": 1, "在り所の種類が登録に無い名前": 1,
        "同じ印の字が 2 つの単位に登録されている": 2, "帯の端が逆か重なる": 1}


def test_gousei_rows():
    by = {x["値のid"]: x for x in run("gousei")["行"]}
    assert by["g08"]["区分"] == "C" and [h[2] for h in by["g08"]["当たった在り所"]] == ["%(100 に対する数)", "率(1 に対する数)", "率(1 に対する数)"]
    assert by["g02"]["補助の印"] == [um.FLAG_FIELD] and by["g03"]["補助の印"] == []
    assert by["g09"]["区分"] == "D" and by["g09"]["当たった在り所"] == []
    assert by["g11"]["区分"] == "B" and by["g12"]["区分"] == "D"
    assert by["g06"]["大きさの帯"] == "b3" and by["g07"]["大きさの帯"] == "b2" and by["g04"]["大きさの帯"] == "b1"
    assert "g14" not in by and "g15" not in by and "g16" not in by


def test_values_are_carried_verbatim():
    v, m, b = load("gousei")
    r = um.judge(v, m, b)
    src = {x["値のid"]: x for x in v if x["値のid"] not in ("g14", "g15", "g16")}
    for row in r["行"]:
        assert row["値の字"] == src[row["値のid"]]["値の字"] and row["項目の名前"] == src[row["値のid"]]["項目の名前"]


def test_band_is_not_used_for_class():
    m = [mark("m", "名前の語", "率", "率")]
    small = um.judge([val("a", "x率", "0.05")], m, [band("b", "0", "1", "下")])["行"][0]
    large = um.judge([val("a", "x率", "5")], m, [band("b", "0", "1", "下")])["行"][0]
    assert small["区分"] == large["区分"] == "B" and small["大きさの帯"] == "b" and large["大きさの帯"] == um.OUT_OF_BAND


def test_kowashita_overlap_drops_both_bands():
    r = run("kowashita")
    assert r["別枠"]["帯の端が逆か重なる"] == ["b1(重なる)", "b2(重なる)"]
    assert {x["大きさの帯"] for x in r["行"]} == {"b3", um.OUT_OF_BAND}
    assert r["区分"] == {"A": 4, "B": 5, "C": 1, "D": 3}


def test_read_number():
    assert um.read_number("0.0023") == Decimal("0.0023") and um.read_number("-1.5") == Decimal("-1.5")
    for bad in ["", "1,200", "1e3", "NaN", "Infinity", "1_000", "12", "1.2.3", "３", "円", "."]:
        if bad == "12":
            assert um.read_number(bad) == 12
        else:
            assert um.read_number(bad) is None, bad


def test_table_errors():
    with pytest.raises(um.TableError):
        um.judge([], [mark("m", "名前の語", "", "円")], [])
    with pytest.raises(um.TableError):
        um.judge([], [], [band("b", "0", "1", "下の端")])
    with pytest.raises(um.TableError):
        um.judge([], [], [band("b", "zero", "1", "下")])


def test_registered_unit_field_is_used_for_compare():
    m = [mark("m1", "単位の欄", "JPY/M", "円/月"), mark("m2", "名前の語", "月額", "円/月")]
    r = um.judge([val("a", "会費_月額", "980", unit="JPY/M")], m, [])
    assert r["行"][0]["区分"] == "A" and r["行"][0]["補助の印"] == []


# ---------- 出典つきで起こした表 ----------
def test_shutten_counts():
    r = run("shutten")
    assert r["値の表の行数"] == 3852 and r["別枠に落ちた値の行数"] == 0
    assert r["区分"] == {"A": 1210, "B": 2640, "C": 2, "D": 0}
    assert r["補助の印"] == {um.FLAG_SPLIT: 1724, um.FLAG_FIELD: 44}
    assert all(not v for v in r["別枠"].values())
    assert [(m["線"], m["区分"], m["在り所の組"], m["項目の数"], m["値の数"]) for m in r["地図"]] == [
        ("内", "A", "単位の欄", 15, 1161), ("内", "A", "単位の欄+名前の語", 12, 49),
        ("外", "B", "名前の語", 3, 634), ("外", "B", "名前の語+セルの欄の名前", 4, 1580),
        ("外", "B", "名前の語+定義の種別", 11, 426), ("外", "C", "名前の語尾+名前の語+定義の種別", 1, 2)]


def test_shutten_rows_and_cells():
    rows = run("shutten")["行"]
    line = [x for x in rows if x["値の在り所"] == "行の値"]
    cell = [x for x in rows if x["値の在り所"] == "表のセル"]
    assert len(line) == 1638 and len(cell) == 2214
    assert len({x["項目の名前"] for x in line}) == 39 and len({x["項目の名前"] for x in cell}) == 5
    outside = [x for x in line if x["区分"] != "A"]
    assert len(outside) == 428 and len({x["項目の名前"] for x in outside}) == 12
    assert all("率" in x["項目の名前"] for x in outside)
    assert len({x["項目の名前"] for x in line if x["区分"] == "A"}) == 27
    assert sum(1 for x in cell if x["区分"] == "B") == 2214


def test_shutten_marks():
    r = run("shutten")
    mk = {(m["在り所の種類"], m["印の字"]): m for m in r["印ごと"]}
    assert {k[1]: (m["項目の数"], m["値の数"]) for k, m in mk.items() if k[0] == "単位の欄"} == {
        "円": (20, 79), "円/回": (1, 3), "円/年度累計": (1, 3), "円/時": (1, 1079), "円/月": (3, 7), "日": (1, 39)}
    assert mk[("定義の種別", "rate")]["帯の内訳"] == {"1未満": 405, "1以上2未満": 22, "2以上": 1}
    assert mk[("名前の語尾", "_pct")]["帯の内訳"] == {"1以上2未満": 1, "2以上": 1}
    assert mk[("セルの欄の名前", "率")]["値の数"] == 1296
    assert mk[("セルの欄の名前", "率")]["帯の内訳"] == {"1未満": 122, "1以上2未満": 820, "2以上": 354}
    assert (mk[("セルの欄の名前", "標準報酬月額")]["項目の数"], mk[("セルの欄の名前", "標準報酬月額")]["値の数"]) == (2, 284)
    assert (mk[("名前の語", "率")]["項目の数"], mk[("名前の語", "率")]["値の数"]) == (14, 1724)
    kinds = {m["在り所の種類"]: (m["項目の数"], m["値の数"], m["印の字の種類"]) for m in r["在り所の種類ごと(重なりあり)"]}
    assert kinds == {"単位の欄": (27, 1210, 6), "名前の語尾": (1, 2, 1), "名前の語": (29, 2691, 3),
                     "定義の種別": (12, 428, 1), "セルの欄の名前": (4, 1580, 2)}


def test_shutten_rate_items_by_band():
    """線の外の 12 項目を、値の大きさの帯で分ける(帯は並べるだけで、区分には使っていない)。"""
    line = [x for x in run("shutten")["行"] if x["値の在り所"] == "行の値" and x["区分"] != "A"]
    by = {}
    for x in line:
        by.setdefault(x["項目の名前"], set()).add(x["大きさの帯"])
    small = sorted(k for k, v in by.items() if v == {"1未満"})
    assert len(small) == 10 and sum(1 for x in line if x["項目の名前"] in small) == 405
    assert by["老齢厚生年金_定額部分_乗率"] == {"1以上2未満"}
    assert sum(1 for x in line if x["項目の名前"] == "老齢厚生年金_定額部分_乗率") == 21
    assert by["年金額改定率_対前年度_pct"] == {"1以上2未満", "2以上"}
    assert sorted(x["値の字"] for x in line if x["項目の名前"] == "年金額改定率_対前年度_pct") == ["1.9", "2.0"]
    assert [x["区分"] for x in line if x["項目の名前"] == "年金額改定率_対前年度_pct"] == ["C", "C"]
    nums = [Decimal(x["値の字"]) for x in line if x["項目の名前"] in small]
    assert (min(nums), max(nums)) == (Decimal("0.0023"), Decimal("0.183"))
    nums = [Decimal(x["値の字"]) for x in line if x["項目の名前"] == "老齢厚生年金_定額部分_乗率"]
    assert (min(nums), max(nums)) == (Decimal("1.0"), Decimal("1.875"))


def test_shutten_name_word_and_field():
    """線の内側で、名前の語(月額・日額)と単位の欄の字が 1 対 1 でないこと。"""
    line = [x for x in run("shutten")["行"] if x["値の在り所"] == "行の値"]
    field = {}
    for x in line:
        if x["区分"] == "A":
            field.setdefault(x["項目の名前"], set()).add(x["当たった在り所"][0][1])
    getsu = {k: v for k, v in field.items() if "月額" in k}
    assert len(getsu) == 9
    assert sum(1 for v in getsu.values() if v == {"円/月"}) == 2 and sum(1 for v in getsu.values() if v == {"円"}) == 7
    assert sorted(k for k, v in field.items() if v == {"円/月"} and "月額" not in k) == ["在職老齢年金_支給停止調整額"]
    nichi = {k: v for k, v in field.items() if "日額" in k}
    assert len(nichi) == 3 and all(v == {"円"} for v in nichi.values())
    flagged = [x for x in line if um.FLAG_FIELD in x["補助の印"]]
    assert len(flagged) == 44 and len({x["項目の名前"] for x in flagged}) == 10
    assert all(len(v) == 1 for v in field.values())   # 同じ項目の中で欄の字が 2 通りに割れるものは無い
    cells = [x for x in run("shutten")["行"] if x["値の在り所"] == "表のセル" and x["当たった在り所"][-1][1] == "率"]
    nums = [Decimal(x["値の字"]) for x in cells]
    assert (min(nums), max(nums)) == (Decimal("0.909"), Decimal("16.068"))


def test_shutten_matches_rules_file_when_present():
    """数表が手元に在る環境では、起こし直した表が置いてある表と 1 字も違わないこと。無い環境では skip。"""
    if not RULES.exists():
        pytest.skip("数表が手元に無い")
    sys.path.insert(0, str(FIX))
    import make_fixtures as mf
    again = [dict(zip(um.VALUE_COLS, row)) for row in mf.transcribe(RULES)]
    import json
    rows = json.loads(RULES.read_text(encoding="utf-8"))["rows"]
    kinds = [x["payload"]["kind"] for x in rows]
    assert (len(rows), len({x["rule"] for x in rows})) == (1681, 45)
    assert (kinds.count("param"), kinds.count("table"), kinds.count("formula")) == (1638, 40, 3)
    assert len({x["rule"] for x in rows if x["payload"]["kind"] == "formula"}) == 1
    assert again == um.read_table(FIX / "shutten" / "atai.csv", um.VALUE_COLS)


# ---------- 検算と経路 ----------
@pytest.mark.parametrize("name", ["gousei", "kowashita", "shutten"])
def test_verify_all_five(name):
    v, m, b = load(name)
    assert um.verify(v, m, b, um.judge(v, m, b)) == []


def test_order_does_not_change_bytes():
    v, m, b = load("gousei")
    a = um.to_json(um.judge(v, m, b)).encode("utf-8")
    c = um.to_json(um.judge(v[5:] + v[:5], m[::-1], b[::-1])).encode("utf-8")
    assert hashlib.sha256(a).hexdigest() == hashlib.sha256(c).hexdigest()


def test_absent_words_and_open():
    src = (ROOT / "unit_marks.py").read_text(encoding="utf-8")
    counts = um.count_absent(src)
    assert len(counts) == 16 and sum(counts.values()) == 0
    assert src.count("open(") == 1


def test_inputs_are_not_rewritten():
    before = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in (FIX / "gousei").glob("*.csv")}
    d = FIX / "gousei"
    r = subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "unit_marks.py"), "--values", str(d / "atai.csv"),
                        "--marks", str(d / "arika.csv"), "--bands", str(d / "obi.csv"), "--verify"],
                       capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 3 and "検算: 5 つとも合う" in r.stdout
    assert before == {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in d.glob("*.csv")}


def test_exit_codes(tmp_path):
    def w(name, cols, rows):
        p = tmp_path / name
        p.write_text("\n".join([",".join(cols)] + [",".join(x) for x in rows]) + "\n", encoding="utf-8")
        return str(p)
    v = w("v.csv", um.VALUE_COLS, [["a", "送料", "480", "円", "amount", "行の値", "", "x"]])
    m = w("m.csv", um.MARK_COLS, [])
    b = w("b.csv", um.BAND_COLS, [])
    assert um.main(["--values", v, "--marks", m, "--bands", b, "--verify", "--summary"]) == 0
    assert um.main(["--values", w("bad.csv", ["値のid"], []), "--marks", m, "--bands", b]) == 2
