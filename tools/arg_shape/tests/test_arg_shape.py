"""arg_shape の試験。記事に載せた件数は test_measure_* が assert で固定している(値が変われば記事も変える)。

test_measure_* の値は、手元の Python 3.13.9 で取った。date.fromisoformat が数字だけの 8 桁や週の書き方を
読むかどうかは処理系の版で替わり得るので、3.11 より前の処理系では走らせない(通らないことを誤りとは扱わない)。
"""
from __future__ import annotations

import json
import subprocess
import sys
from datetime import date
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
FX = ROOT / "fixtures"
sys.path.insert(0, str(ROOT))
import arg_shape as A  # noqa: E402

新しい処理系 = pytest.mark.skipif(sys.version_info < (3, 11), reason="値は Python 3.13.9 で取った。3.11 より前では取り直していない")
年 = ((0, 9999), (1000, 9999), (1900, 2099))


def 表(d: str):
    return (A.表を読む(FX / d / "ji.csv", A.字の表の列), A.表を読む(FX / d / "yomite.csv", A.読み手の表の列),
            A.表を読む(FX / d / "katachi.csv", A.形の表の列))


def 走らせる(d: str) -> dict:
    return A.並べる(*表(d), 年)


def 読み手(r: dict, 頭: str) -> dict:
    return next(y for y in r["読み手ごと"] if y["読み手"].startswith(頭))


def 行(r: dict, 頭: str, 字のid: str) -> dict:
    return next(x for x in r["行"] if x["読み手"].startswith(頭) and x["字のid"] == 字のid)


def ids(r: dict, 頭: str, **条件) -> list[str]:
    return sorted(x["字のid"] for x in r["行"] if x["読み手"].startswith(頭) and all(x[k] == v for k, v in 条件.items()))


# ---------------------------------------------------------------- 手元の字の表(README の例 + 登録者が足した字)

@新しい処理系
def test_measure_table_size():
    r = 走らせる("shutten")
    assert r["数"] == {"字の表": 53, "使った字": 53, "読み手": 3, "形": 25, "行": 159}
    assert r["別枠"] == []
    例の字 = [j for j in 表("shutten")[0] if j["出典"].startswith("sharoushi-rules README.md")]
    assert len(例の字) == 8
    assert len(表("shutten")[0]) - len(例の字) == 45


@新しい処理系
def test_measure_y1_types_and_classes():
    y = 読み手(走らせる("shutten"), "Y1")
    assert y["型"] == {"真偽": 4, "日付": 8, "整数": 15, "小数": 11, "文字列": 15}
    assert y["区分"] == {"A": 15, "B": 23, "C": 10, "D": 5}
    assert y["字に戻すと同じにならない"] == 22
    assert y["読み手のあいだで型が違う"] == 24


@新しい処理系
def test_measure_y1_dates():
    r = 走らせる("shutten")
    assert ids(r, "Y1", 型="日付", 区分="A") == ["r01", "r06"]
    assert ids(r, "Y1", 型="日付", 区分="B") == ["t01", "t05", "t06", "t07", "t08", "t09"]
    assert 行(r, "Y1", "t01")["値の字"] == "2026-06-01"
    assert 行(r, "Y1", "t08")["値の字"] == "2026-06-01" and 行(r, "Y1", "t09")["値の字"] == "2026-06-01"
    assert 行(r, "Y1", "t05")["値の字"] == "0001-01-01"
    # 数字だけの 8 桁の 7 字: 日付 4 / 整数 3
    八 = [x for x in r["行"] if x["読み手"].startswith("Y1") and "k05" in x["形"]]
    assert len(八) == 7
    assert sorted(x["型"] for x in 八) == ["整数"] * 3 + ["日付"] * 4
    assert ids(r, "Y1", 型="整数", 区分="A")[-3:] == ["t02", "t03", "t04"]
    # 全角の数字の日付と、一文の形で暦に無い日は、文字列に残る
    assert 行(r, "Y1", "t15")["型"] == "文字列" and 行(r, "Y1", "t12")["型"] == "文字列"
    assert 行(r, "Y1", "t12")["形"] == ["k01", "k08"]


@新しい処理系
def test_measure_y1_b_by_type():
    r = 走らせる("shutten")
    assert ids(r, "Y1", 型="真偽", 区分="B") == ["b02", "b03"]
    assert ids(r, "Y1", 型="整数", 区分="B") == ["n01", "n02", "n03", "n04", "n05", "n08"]
    assert ids(r, "Y1", 型="小数", 区分="B") == ["n12", "n13", "n14", "n15", "n16", "n17", "n18", "n19", "n20"]
    assert ids(r, "Y1", 区分="C") == ["b05", "b06", "n07", "n21", "t10", "t11", "t12", "t13", "t14", "t15"]
    assert ids(r, "Y1", 区分="D") == ["b04", "e01", "r02", "r03", "r07"]
    assert 行(r, "Y1", "n01")["値の字"] == "312000" and 行(r, "Y1", "n08")["値の字"] == "3"
    assert 行(r, "Y1", "n14")["値の字"] == "1000.0" and 行(r, "Y1", "n15")["値の字"] == "1000.0"
    assert 行(r, "Y1", "n11")["値の字"] == "312000.5" and 行(r, "Y1", "n11")["区分"] == "A"
    assert 行(r, "Y1", "n09")["値の字"] == "312000" and 行(r, "Y1", "n09")["区分"] == "A"
    # nan は字で比べる(値どうしは等しくならない)
    assert 行(r, "Y1", "n16")["値の字"] == "nan" and not 行(r, "Y1", "n16")["字に戻すと同じにならない"]
    assert 行(r, "Y1", "n17")["値の字"] == "nan" and 行(r, "Y1", "n17")["字に戻すと同じにならない"]
    assert float("nan") != float("nan")


@新しい処理系
def test_measure_y2_and_y3():
    r = 走らせる("shutten")
    y2, y3 = 読み手(r, "Y2"), 読み手(r, "Y3")
    assert y2["型"] == {"真偽": 2, "日付": 2, "整数": 11, "小数": 2, "文字列": 36}
    assert y2["区分"] == {"A": 17, "B": 0, "C": 31, "D": 5}
    assert y2["字に戻すと同じにならない"] == 0
    assert y3["型"] == {"真偽": 4, "日付": 4, "整数": 19, "小数": 11, "文字列": 15}
    assert y3["区分"] == {"A": 19, "B": 19, "C": 10, "D": 5}
    assert y3["字に戻すと同じにならない"] == 19
    # 数字だけの 8 桁の 7 字: Y2 は整数 6・文字列 1、Y3 は 7 字とも整数
    assert sorted(x["型"] for x in r["行"] if x["読み手"].startswith("Y2") and "k05" in x["形"]) == ["整数"] * 6 + ["文字列"]
    assert [x["型"] for x in r["行"] if x["読み手"].startswith("Y3") and "k05" in x["形"]] == ["整数"] * 7
    assert 行(r, "Y3", "t05")["値の字"] == "10101"
    assert ids(r, "Y3", 型="日付") == ["r01", "r06", "t08", "t09"]
    # 符号の + と頭の 0 は、書かれた形だけの読み手では文字列に残る
    assert 行(r, "Y2", "n05")["型"] == "文字列" and 行(r, "Y2", "n09")["型"] == "文字列"
    assert 行(r, "Y2", "n11")["値の字"] == "312000.50"
    # 3 つの読み手で型がそろう字 29、そろわない字 24
    そろう = {x["字のid"] for x in r["行"] if not x["読み手のあいだで型が違う"]}
    assert len(そろう) == 29


@新しい処理系
def test_measure_eight_digits():
    r = 走らせる("shutten")
    assert r["数字だけの8桁"] == [
        {"年の範囲": "0000〜9999", "全体": 100000000, "暦に在る日になる字": 3652059},
        {"年の範囲": "1000〜9999", "全体": 90000000, "暦に在る日になる字": 3287182},
        {"年の範囲": "1900〜2099", "全体": 2000000, "暦に在る日になる字": 73049},
    ]


@新しい処理系
def test_measure_eight_digits_brute_force():
    """1900〜2099 年の 200 万通りを、試験の側で 1 つずつ処理系に読ませて数え、日数の差で数えた値と比べる。"""
    n = 0
    for y in range(1900, 2100):
        for md in range(10000):
            try:
                date.fromisoformat(f"{y:04d}{md:04d}")
                n += 1
            except ValueError:
                pass
    assert n == 73049


@新しい処理系
def test_measure_gousei():
    r = 走らせる("gousei")
    assert r["数"]["字の表"] == 22 and r["数"]["行"] == 66
    y1, y2 = 読み手(r, "Y1"), 読み手(r, "Y2")
    assert y1["型"] == {"真偽": 2, "日付": 3, "整数": 7, "小数": 4, "文字列": 6}
    assert y1["区分"] == {"A": 6, "B": 10, "C": 4, "D": 2}
    assert y2["区分"] == {"A": 6, "B": 0, "C": 14, "D": 2}


def test_measure_kowashita():
    r = 走らせる("kowashita")
    assert len(r["別枠"]) == 9
    理由 = [b["理由"] for b in r["別枠"]]
    assert {t: 理由.count(t) for t in A.別枠の理由} == {
        "出典が空": 3, "同じ字の id が 2 行以上": 2, "試す順に登録に無い型の名前": 1,
        "試す順が文字列で終わっていない": 1, "形の述語が登録に無い名前": 2, "読み手が 0": 0}
    assert r["数"]["字の表"] == 5 and r["数"]["使った字"] == 2 and r["数"]["読み手"] == 1 and r["数"]["形"] == 1
    r0 = 走らせる("kowashita_yomite0")
    assert [b["理由"] for b in r0["別枠"]].count("読み手が 0") == 1 and r0["行"] == []


# ---------------------------------------------------------------- 検算と持たない経路

@pytest.mark.parametrize("d", ["shutten", "gousei", "kowashita", "kowashita_yomite0"])
def test_verify_all(d):
    assert all(ok for _, ok in A.検算(*表(d), 年))


def test_source_calls():
    assert A.ソースの呼び出しを数える() == {"禁じた呼び出し": 0, "関数の外の処理系の読み": 0, "関数の中の処理系の読み": 3}


def test_source_check_catches(tmp_path):
    p = tmp_path / "x.py"
    p.write_text("import datetime\ndef f(s):\n    return float(s), eval(s), datetime.date.today()\n", encoding="utf-8")
    assert A.ソースの呼び出しを数える(p) == {"禁じた呼び出し": 2, "関数の外の処理系の読み": 1, "関数の中の処理系の読み": 0}


def test_version_not_in_sha(monkeypatch):
    a = 走らせる("gousei")
    monkeypatch.setattr(A.platform, "python_version", lambda: "0.0.0")
    b = 走らせる("gousei")
    assert b["処理系の版"] == "0.0.0" and a["sha256"] == b["sha256"]


def test_strings_are_not_fixed():
    """字を直さない: 空白も全角もコンマも、行に載る字は渡した字のまま。"""
    r = 走らせる("gousei")
    渡した = {j["字のid"]: j["字"] for j in 表("gousei")[0]}
    assert 渡した["g14"] == "  4500"
    for x in r["行"]:
        assert x["字"] == 渡した[x["字のid"]]
        assert x["符号位置"] == " ".join(f"U+{ord(c):04X}" for c in 渡した[x["字のid"]])


def test_all_shapes_listed_not_first_only():
    r = 走らせる("gousei")
    assert 行(r, "Y1", "g06")["形"] == ["k02", "k05"]
    assert 行(r, "Y1", "g01")["形"] == ["k01", "k08"]


def test_strict_reader_fixed_cases():
    読む = A.書かれた形だけで読む
    assert 読む("整数", "+4500") == (False, "") and 読む("整数", "007") == (False, "") and 読む("整数", "-0") == (False, "")
    assert 読む("整数", "0") == (True, "0") and 読む("整数", "-4500") == (True, "-4500")
    assert 読む("整数", "４５００") == (False, "") and 読む("整数", " 4500") == (False, "")
    assert 読む("小数", "0.0000001") == (True, "0.0000001") and 読む("小数", ".5") == (False, "")
    assert 読む("日付", "2031-04-31") == (False, "") and 読む("日付", "0000-01-01") == (False, "")
    assert 読む("日付", "2031-04-01") == (True, "2031-04-01") and 読む("日付", "20310401") == (False, "")
    assert 読む("真偽", "TRUE") == (False, "TRUE")




def test_bad_tables_stop():
    j, y, k = 表("gousei")
    with pytest.raises(A.表が読めない):
        A.並べる(j, [{**y[0], "読み方": "ゆるく"}], k)
    with pytest.raises(A.表が読めない):
        A.並べる(j, y, [{**k[0], "一文の型": "金額"}])
    with pytest.raises(A.表が読めない):
        A.年の範囲を読む("1900〜2099")
    assert A.年の範囲を読む("0-9999,1900-2099") == ((0, 9999), (1900, 2099))


def test_cli_exit_codes(tmp_path):
    def run(d, *extra):
        return subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "arg_shape.py"), "--strings", str(FX / d / "ji.csv"),
                               "--readers", str(FX / d / "yomite.csv"), "--shapes", str(FX / d / "katachi.csv"), *extra],
                              capture_output=True, text=True, encoding="utf-8")
    p = run("gousei", "--verify", "--years", "1900-2099")
    assert p.returncode == 3 and "検算 5" in p.stdout and "合わない" not in p.stdout
    assert json.loads(run("gousei", "--json").stdout)["数"]["行"] == 66
    (tmp_path / "ji.csv").write_text("字のid,欄,字\na,,1\n", encoding="utf-8")
    q = subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "arg_shape.py"), "--strings", str(tmp_path / "ji.csv"),
                        "--readers", str(FX / "gousei" / "yomite.csv"), "--shapes", str(FX / "gousei" / "katachi.csv")],
                       capture_output=True, text=True, encoding="utf-8")
    assert q.returncode == 2
    # 一文どおりの字だけなら 0
    (tmp_path / "ok.csv").write_text("字のid,欄,字,理由,出典\na,架空の点数,4500,一文どおり,合成\nb,架空の区画,北棟,ほかの字,合成\n", encoding="utf-8")
    z = subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "arg_shape.py"), "--strings", str(tmp_path / "ok.csv"),
                        "--readers", str(FX / "gousei" / "yomite.csv"), "--shapes", str(FX / "gousei" / "katachi.csv")],
                       capture_output=True, text=True, encoding="utf-8")
    assert z.returncode == 0
