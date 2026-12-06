"""key_axes の例示テスト。記事に載せた件数は、ここで == で固定してある(値が変われば記事も変える)。"""
from __future__ import annotations

import hashlib
import subprocess  # テストの側だけで使う(道具のソースには無い)
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
FX = ROOT / "fixtures"
sys.path.insert(0, str(ROOT))
import key_axes as K  # noqa: E402

NAMES = ("houshin", "wakekata", "gyou", "taiou")


def load(d: str) -> tuple:
    return tuple(K.read_table(FX / d / f"{n}.csv", n) for n in NAMES)


def by_item(res: dict, item: str) -> list[dict]:
    return [x for x in res["出力1"] if x["方針"] and x["方針"]["項目id"] == item]


# ---------------------------------------------------------------- 手で起こした 4 表(棚卸しの表と行の表)
def test_measure_tanaoroshi_sizes() -> None:
    houshin, wakekata, gyou, taiou = load("tanaoroshi")
    res = K.narabu(houshin, wakekata, gyou, taiou)
    assert len(houshin) == 58
    assert sum(1 for h in houshin if h["軸の欄"] == "—") == 24
    assert len(wakekata) == 42
    assert len({w["項目id"] for w in wakekata}) == 34
    assert len(gyou) == 45
    assert res["数"]["行の行数"] == 1681
    assert len(taiou) == 22
    assert sum(1 for t in taiou if "字のまま同じ" in t["出典"]) == 13
    assert len(res["軸なし"]["行のrule"]) == 29
    assert res["軸なし"]["行数"] == 83
    assert sum(1 for g in gyou if len(K.narabi(g["欄の名前"])) == 1) == 15
    assert sum(1 for g in gyou if len(K.narabi(g["欄の名前"])) == 3) == 1


def test_measure_tanaoroshi_categories() -> None:
    res = K.narabu(*load("tanaoroshi"))
    o3 = res["出力3"]
    assert len(res["出力1"]) == 83
    assert o3["区分"] == {"A": 10, "B": 4, "C": 3, "D": 1, "E": 4, "F": 61}
    assert o3["印"] == {"両側とも軸なし": 8, "基準日の種別の字が同じでない": 2,
                        "表の形の字と payload の種別が同じでない": 6,
                        "方針の軸の名前が payload の中の欄に在る": 0, "方針だけ": 38, "行だけ": 23}
    assert o3["基準日の種別"] == {"同じ": 20, "同じでない": 2}
    assert o3["表の形"] == {"同じ": 16, "同じでない": 6}
    assert sum(o3["別枠"].values()) == 0
    assert res["数"]["方針だけ"] == 38 and res["数"]["行だけ"] == 23


def test_measure_tanaoroshi_same_name_13() -> None:
    """名前が字のまま同じ 13 対だけを見ると、軸が同じ 9(うち両側とも軸なし 7)、別 4。基準日の種別は 13 とも同じ。"""
    res = K.narabu(*load("tanaoroshi"))
    same = [x for x in res["出力1"] if x["方針"] and x["行"] and x["方針"]["名前"] == x["行"]["名前"]]
    assert len(same) == 13
    assert sum(1 for x in same if x["区分"] == "A") == 9
    assert sum(1 for x in same if "両側とも軸なし" in x["印"]) == 7
    assert sorted((x["方針"]["項目id"], x["区分"]) for x in same if x["区分"] != "A") == [
        ("L17", "C"), ("L24", "D"), ("L34", "B"), ("L44", "B")]
    assert sum(1 for x in same if "基準日の種別の字が同じでない" in x["印"]) == 0


def test_measure_tanaoroshi_rows_named_in_article() -> None:
    res = K.narabu(*load("tanaoroshi"))
    kaigo = by_item(res, "L17")[0]
    assert kaigo["区分"] == "C" and kaigo["方針"]["軸の名前"] == ["介護該当区分"]
    assert kaigo["行"]["欄の名前"] == ["都道府県"] and kaigo["行"]["行数"] == 141
    rousai = by_item(res, "L34")[0]
    assert rousai["区分"] == "B" and rousai["行"]["欄の名前"] == ["業種番号"] and rousai["行"]["行数"] == 55
    shotei = by_item(res, "L44")[0]
    assert shotei["区分"] == "B" and shotei["行"]["行数"] == 39 and shotei["行"]["payloadの種別"] == "param"
    assert shotei["行"]["欄の名前"] == ["算定基礎期間年", "離職時年齢", "離職理由区分"]
    assert "表の形の字と payload の種別が同じでない" in shotei["印"]
    chin = by_item(res, "L42")
    assert [(x["区分"], x["行"]["名前"], x["行"]["行数"]) for x in chin] == [("E", "賃金日額_上限", 12), ("E", "賃金日額_下限", 3)]
    saihyouka = by_item(res, "L61")[0]
    assert saihyouka["区分"] == "B" and saihyouka["行"]["行数"] == 20
    assert saihyouka["行"]["payloadの中の欄"] == ["被保険者期間月初日"]
    assert "基準日の種別の字が同じでない" in saihyouka["印"]
    assert by_item(res, "L59")[0]["区分"] == "C" and by_item(res, "L60")[0]["区分"] == "C"
    assert by_item(res, "L24")[0]["区分"] == "D"


def test_measure_tanaoroshi_axis_names() -> None:
    res = K.narabu(*load("tanaoroshi"))
    o2 = {a["軸の名前"]: a for a in res["出力2"]}
    assert len(o2) == 33
    assert sum(1 for a in o2.values() if a["方針の項目"] and a["行のrule"]) == 3
    assert sum(1 for a in o2.values() if a["方針の項目"] and not a["行のrule"]) == 25
    assert sum(1 for a in o2.values() if not a["方針の項目"] and a["行のrule"]) == 5
    assert (len(o2["都道府県"]["方針の項目"]), len(o2["都道府県"]["行のrule"]), o2["都道府県"]["行数"]) == (3, 4, 1408)
    assert (len(o2["年齢区分"]["方針の項目"]), len(o2["年齢区分"]["行のrule"])) == (5, 0)
    assert (len(o2["生年月日帯"]["方針の項目"]), len(o2["生年月日帯"]["行のrule"])) == (6, 0)
    assert (len(o2["離職時年齢"]["行のrule"]), o2["離職時年齢"]["行数"]) == (4, 75)
    assert (len(o2["生年月日"]["行のrule"]), o2["生年月日"]["行数"]) == (4, 46)


def test_measure_tanaoroshi_without_pairs() -> None:
    """対応表の軸の対を全部空にすると、B の 4 行がそのまま C へ動き、ほかの区分は動かない。"""
    houshin, wakekata, gyou, taiou = load("tanaoroshi")
    res = K.narabu(houshin, wakekata, gyou, [{**t, "軸の対": ""} for t in taiou])
    assert res["出力3"]["区分"] == {"A": 10, "B": 0, "C": 7, "D": 1, "E": 4, "F": 61}


def test_measure_tanaoroshi_one_pair_missing() -> None:
    """3 つの軸のうち 1 つの対だけ外すと、その行だけ B から C へ動く。"""
    houshin, wakekata, gyou, taiou = load("tanaoroshi")
    t2 = [{**t, "軸の対": "年齢区分=離職時年齢"} if t["項目id"] == "L44" else t for t in taiou]
    res = K.narabu(houshin, wakekata, gyou, t2)
    assert res["出力3"]["区分"] == {"A": 10, "B": 3, "C": 4, "D": 1, "E": 4, "F": 61}
    assert by_item(res, "L44")[0]["区分"] == "C"


def test_measure_tanaoroshi_shape_mark_breakdown() -> None:
    """表の形の印 6 行のうち、括弧の説明が付いているだけのものが 4、種別そのものが違うものが 2。"""
    res = K.narabu(*load("tanaoroshi"))
    m = [x for x in res["出力1"] if "表の形の字と payload の種別が同じでない" in x["印"]]
    kakko = [x for x in m if x["方針"]["表の形"].startswith(x["行"]["payloadの種別"] + " (")]
    assert (len(m), len(kakko), len(m) - len(kakko)) == (6, 4, 2)


# ---------------------------------------------------------------- 合成の 4 表
def test_measure_gousei() -> None:
    res = K.narabu(*load("gousei"))
    o3 = res["出力3"]
    assert len(res["出力1"]) == 9
    assert o3["区分"] == {"A": 2, "B": 1, "C": 1, "D": 1, "E": 2, "F": 2}
    assert all(v == 1 for v in o3["印"].values())
    assert sum(o3["別枠"].values()) == 0


def test_measure_kowashita() -> None:
    res = K.narabu(*load("kowashita"))
    o3 = res["出力3"]
    assert o3["別枠"] == {"出典が空": 1, "同じ項目の id が 2 行": 2, "同じ rule の名前が 2 行": 2,
                          "対応表が指す id か名前が無い": 1, "分け方の表の項目の id が方針の表に無い": 1,
                          "行数が数に読めない": 1}
    assert len(res["別枠"]) == 8
    assert o3["区分"] == {"A": 2, "B": 1, "C": 1, "D": 1, "E": 2, "F": 2}


def test_order_of_output() -> None:
    res = K.narabu(*load("gousei"))
    keys = [(x["方針"]["項目id"] if x["方針"] else "", x["行"]["名前"] if x["行"] else "") for x in res["出力1"]]
    assert keys == [("k01", "送料_基本"), ("k02", "梱包材_単価"), ("k03", "保管料"), ("k04", "割引率"),
                    ("k05", "配達日数"), ("k06", "手数料_上限"), ("k06", "手数料_下限"), ("k07", ""), ("", "緩衝材_単価")]


# ---------------------------------------------------------------- 検算と持たない経路
@pytest.mark.parametrize("d", ["tanaoroshi", "gousei", "kowashita"])
def test_verify_all_ok(d: str) -> None:
    tables = load(d)
    checks = K.verify(tables, K.narabu(*tables))
    assert len(checks) == 5
    assert [ok for _, ok in checks] == [True] * 5


def test_verify_5_catches_a_forbidden_word(tmp_path: Path) -> None:
    bad = tmp_path / "bad.py"
    bad.write_text("import " + "sub" + "process\n", encoding="utf-8")
    tables = load("gousei")
    assert K.verify(tables, K.narabu(*tables), source_path=bad)[4][1] is False


def test_no_writing_route_in_source() -> None:
    src = (ROOT / "key_axes.py").read_text(encoding="utf-8")
    for word in ('"w"', "'w'", "write_text", "write_bytes", "os.replace", "shutil"):
        assert src.count(word) == 0, word


def test_same_pair_twice_is_refused() -> None:
    houshin, wakekata, gyou, taiou = load("gousei")
    with pytest.raises(K.HyouError):
        K.narabu(houshin, wakekata, gyou, taiou + [dict(taiou[0])])


def test_bad_pair_cell_is_refused() -> None:
    houshin, wakekata, gyou, taiou = load("gousei")
    with pytest.raises(K.HyouError):
        K.narabu(houshin, wakekata, gyou, [{**taiou[0], "軸の対": "地域と地域"}] + taiou[1:])


def test_axis_cell_is_not_split() -> None:
    """方針の「軸の欄」に × や / が在っても、道具は割らない。分け方の表に無ければ軸なしとして扱う。"""
    houshin, wakekata, gyou, taiou = load("gousei")
    res = K.narabu(houshin, [w for w in wakekata if w["項目id"] != "k05"], gyou, taiou)
    row = by_item(res, "k05")[0]
    assert row["方針"]["軸の欄"] == "地域 × 温度帯" and row["方針"]["軸の名前"] == []


def cli(d: str, *extra: str) -> subprocess.CompletedProcess:
    args = [sys.executable, "-X", "utf8", str(ROOT / "key_axes.py")]
    for n in NAMES:
        args += [f"--{n}", str(FX / d / f"{n}.csv")]
    return subprocess.run(args + list(extra), capture_output=True)


def test_cli_exit_codes_and_same_bytes(tmp_path: Path) -> None:
    a, b = cli("tanaoroshi", "--verify"), cli("tanaoroshi", "--verify")
    assert a.returncode == 3
    assert hashlib.sha256(a.stdout).hexdigest() == hashlib.sha256(b.stdout).hexdigest()
    assert a.stdout.decode("utf-8").count(": 合う") == 5
    ok = tmp_path / "ok"
    ok.mkdir()
    (ok / "houshin.csv").write_text("項目id,項目名,基準日種別,軸の欄,表の形,出典\nk01,送料,出荷日,地域,param,メモ L1\n", encoding="utf-8")
    (ok / "wakekata.csv").write_text("項目id,軸の名前,出典\nk01,地域,メモ L1\n", encoding="utf-8")
    (ok / "gyou.csv").write_text("rule名,基準日種別,欄の名前,payloadの種別,payloadの中の欄,行数,出典\n送料,出荷日,地域,param,,8,行の表 1\n", encoding="utf-8")
    (ok / "taiou.csv").write_text("項目id,rule名,軸の対,出典\nk01,送料,,読み 1\n", encoding="utf-8")
    args = [sys.executable, "-X", "utf8", str(ROOT / "key_axes.py")]
    for n in NAMES:
        args += [f"--{n}", str(ok / f"{n}.csv")]
    assert subprocess.run(args, capture_output=True).returncode == 0
    (ok / "taiou.csv").write_text("項目id,rule名,出典\nk01,送料,読み 1\n", encoding="utf-8")
    assert subprocess.run(args, capture_output=True).returncode == 2
