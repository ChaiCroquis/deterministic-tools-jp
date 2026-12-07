"""field_pass の例示テスト。記事に載せた件数は、ここで == で固定してある(値が変われば記事も変える)。"""
from __future__ import annotations

import subprocess  # テストの側だけで使う(道具のソースには無い)
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
FX = ROOT / "fixtures"
sys.path.insert(0, str(ROOT))
import field_pass as F  # noqa: E402

HIKU = "1 本引く"
IZON = "式を評価したときの依存の並び"
ZEN = 1681


def load(d: str) -> tuple:
    j = FX / d / "jitsurei.csv"
    return (F.read_table(FX / d / "gyou.csv", "gyou"), F.read_table(FX / d / "shutsu.csv", "shutsu"),
            F.read_table(FX / d / "taiou.csv", "taiou"), F.read_table(j, "jitsurei") if j.exists() else [])


def rows(res: dict, call: str, kubun: str) -> list[dict]:
    return [x for x in res["出力1"] if x["呼び出し"] == call and x["区分"] == kubun]


def paths(res: dict, call: str, kubun: str) -> list[str]:
    return sorted({x["欄の道筋"] for x in rows(res, call, kubun)})


# ---------------------------------------------------------------- 手で起こした表(行の欄の台帳と出力の欄の台帳)
def test_measure_kazuhyou_sizes() -> None:
    gyou, shutsu, taiou, jitsurei = load("kazuhyou")
    assert len(gyou) == 35
    assert sum(1 for g in gyou if "." not in g["欄の道筋"]) == 12
    assert sum(1 for g in gyou if g["欄の道筋"].startswith("payload.")) == 11
    assert sum(1 for g in gyou if g["欄の道筋"].startswith("meta.")) == 12
    assert sum(1 for g in gyou if g["欄の道筋"].startswith("meta.") and g["行数"] == str(ZEN)) == 4
    assert max(int(g["行数"]) for g in gyou) == ZEN
    assert {g["rule数"] for g in gyou if g["行数"] == str(ZEN)} == {"45"}
    assert len(shutsu) == 16
    assert sum(1 for s in shutsu if s["呼び出し"] == HIKU) == 13
    assert sum(1 for s in shutsu if s["呼び出し"] == IZON) == 3
    assert sum(1 for s in shutsu if s["出る条件"] == "印つき") == 1
    assert len(taiou) == 17
    assert sum(1 for t in taiou if t["呼び出し"] == HIKU) == 14
    assert jitsurei == []


def test_measure_kazuhyou_ledger_rows_named_in_article() -> None:
    g = {x["欄の道筋"]: (int(x["行数"]), int(x["rule数"]), int(x["値の通り数"])) for x in load("kazuhyou")[0]}
    assert g["payload.kind"] == (1681, 45, 3)
    assert g["payload.value"] == (1638, 39, 600)
    assert g["payload.unit"] == (1210, 27, 6)
    assert g["payload.cells"] == (40, 5, 38)
    assert g["payload.key"] == (40, 5, 3)
    assert g["payload.rounding"] == (12, 1, 1)
    assert g["payload.breakdown"] == (5, 2, 5)
    assert g["payload.id"] == (3, 1, 1)
    assert g["payload.text"] == (3, 1, 1)
    assert g["payload.text_cash"] == (3, 1, 1)
    assert g["payload.burden"] == (1, 1, 1)
    assert g["priority"] == (1681, 45, 1)
    assert g["valid_status"] == (1681, 45, 1)
    assert g["known_to"] == (1681, 45, 1)
    assert g["known_from"] == (1681, 45, 248)
    assert g["valid_from"] == (1681, 45, 250)
    assert g["valid_to"] == (1681, 45, 238)
    assert g["license"] == (1681, 45, 2)
    assert g["source_url"] == (1681, 45, 18)
    assert g["meta.fiscal_year"] == (1079, 1, 24)
    assert g["meta.xlsx_sha256"] == (329, 3, 3)
    assert ZEN - g["payload.unit"][0] == 471
    assert 45 - g["payload.unit"][1] == 18
    assert ZEN - g["payload.value"][0] == 43


def test_measure_kazuhyou_categories() -> None:
    res = F.narabu(*load("kazuhyou"), zengyou=ZEN)
    assert len(res["出力1"]) == 73
    assert len([x for x in res["出力1"] if x["呼び出し"] == HIKU]) == 38
    assert len([x for x in res["出力1"] if x["呼び出し"] == IZON]) == 35
    assert res["出力2"][HIKU] == {"A": 9, "B": 4, "C": 1, "D": 22, "E": 2}
    assert res["出力2"][IZON] == {"A": 3, "B": 0, "C": 0, "D": 32, "E": 0}
    assert res["出力3"][HIKU] == {F.ICHIBAN_UE: {"A": 6, "B": 2, "C": 0, "D": 4},
                                  "meta": {"A": 0, "B": 0, "C": 0, "D": 12},
                                  "payload": {"A": 3, "B": 2, "C": 1, "D": 6}}
    assert res["出力3"][IZON] == {F.ICHIBAN_UE: {"A": 3, "B": 0, "C": 0, "D": 9},
                                  "meta": {"A": 0, "B": 0, "C": 0, "D": 12},
                                  "payload": {"A": 0, "B": 0, "C": 0, "D": 11}}
    assert res["数"]["足した分"] == {HIKU: 1, IZON: 0}
    assert sum(res["別枠の件数"].values()) == 0
    assert res["実例の束"]["件数"] == {}


def test_measure_kazuhyou_which_fields() -> None:
    res = F.narabu(*load("kazuhyou"), zengyou=ZEN)
    assert paths(res, HIKU, "A") == ["basis", "payload.kind", "payload.unit", "payload.value", "priority", "rule",
                                     "selector", "source", "source_url"]
    assert sorted((x["欄の道筋"], x["出力の欄"]) for x in rows(res, HIKU, "B")) == [
        ("payload.cells", "value"), ("payload.id", "value"), ("valid_from", "valid"), ("valid_to", "valid")]
    assert [(x["欄の道筋"], x["出力の欄"], x["出る条件"]) for x in rows(res, HIKU, "C")] == [("payload.cells", "cells", "印つき")]
    d = paths(res, HIKU, "D")
    assert [p for p in d if "." not in p] == ["known_from", "known_to", "license", "valid_status"]
    assert [p for p in d if p.startswith("payload.")] == ["payload.breakdown", "payload.burden", "payload.key",
                                                          "payload.rounding", "payload.text", "payload.text_cash"]
    assert [x["出力の欄"] for x in rows(res, HIKU, "E")] == ["as_of", "case"]
    assert paths(res, IZON, "A") == ["rule", "source", "valid_from"]
    assert {"source_url", "valid_to", "license"} <= set(paths(res, IZON, "D"))


def test_measure_kazuhyou_marks() -> None:
    res = F.narabu(*load("kazuhyou"), zengyou=ZEN)
    hiku = [x for x in res["出力1"] if x["呼び出し"] == HIKU]
    m = {s: sum(1 for x in hiku if s in x["印"]) for s in F.SHIRUSHI}
    assert m == {F.SHIRUSHI[0]: 8, F.SHIRUSHI[1]: 19, F.SHIRUSHI[2]: 5, F.SHIRUSHI[3]: 3, F.SHIRUSHI[4]: 0}
    # 出力に対が無い 22 欄のうち、全行が同じ値の欄 / 全行が持つ欄
    d = rows(res, HIKU, "D")
    assert sorted(x["欄の道筋"] for x in d if F.SHIRUSHI[0] in x["印"]) == [
        "known_to", "payload.burden", "payload.rounding", "payload.text", "payload.text_cash", "valid_status"]
    assert sum(1 for x in d if F.SHIRUSHI[1] not in x["印"]) == 8
    assert sum(1 for x in d if F.SHIRUSHI[1] in x["印"]) == 14
    # そのまま出る 9 欄のうち、全行は持っていない欄
    assert sorted(x["欄の道筋"] for x in rows(res, HIKU, "A") if F.SHIRUSHI[1] in x["印"]) == ["payload.unit", "payload.value"]
    assert sorted(x["欄の道筋"] for x in rows(res, HIKU, "A") if F.SHIRUSHI[0] in x["印"]) == ["priority"]
    # value の欄に入る 3 本
    assert sorted(x["欄の道筋"] for x in hiku if x["出力の欄"] == "value") == ["payload.cells", "payload.id", "payload.value"]
    assert sum(x["行数"] for x in hiku if x["出力の欄"] == "value") == ZEN


def test_measure_kazuhyou_without_cells_to_value_pair() -> None:
    """対応表から「cells → value(形を変える)」の 1 対を外すと、B が 1 減り、行数が 1 減り、ほかは動かない。"""
    gyou, shutsu, taiou, _ = load("kazuhyou")
    taiou = [t for t in taiou if not (t["欄の道筋"] == "payload.cells" and t["出力の欄"] == "value")]
    res = F.narabu(gyou, shutsu, taiou, zengyou=ZEN)
    assert res["出力2"][HIKU] == {"A": 9, "B": 3, "C": 1, "D": 22, "E": 2}
    assert len(res["出力1"]) == 72
    assert len([x for x in res["出力1"] if x["呼び出し"] == HIKU]) == 37
    assert res["数"]["足した分"][HIKU] == 0


def test_measure_kazuhyou_empty_taiou() -> None:
    """対応表を空にすると、行の欄は全部 D、出力の欄は全部 E になる(名前が字のまま同じでも結ばない)。"""
    gyou, shutsu, _, _ = load("kazuhyou")
    res = F.narabu(gyou, shutsu, [], zengyou=ZEN)
    assert res["出力2"][HIKU] == {"A": 0, "B": 0, "C": 0, "D": 35, "E": 13}
    assert res["出力2"][IZON] == {"A": 0, "B": 0, "C": 0, "D": 35, "E": 3}
    assert len([x for x in res["出力1"] if x["呼び出し"] == HIKU]) == 48
    same = {g["欄の道筋"] for g in gyou} & {s["出力の欄"] for s in shutsu if s["呼び出し"] == HIKU}
    assert sorted(same) == ["basis", "priority", "rule", "selector", "source", "source_url"]


def test_kazuhyou_without_zengyou_has_no_mark2() -> None:
    res = F.narabu(*load("kazuhyou"))
    assert res["印"][F.SHIRUSHI[1]] == 0
    assert res["出力2"][HIKU] == {"A": 9, "B": 4, "C": 1, "D": 22, "E": 2}
    assert "渡されていない" in F.render(res).splitlines()[0]


# ---------------------------------------------------------------- 合成の表
def test_gousei_categories_and_marks() -> None:
    res = F.narabu(*load("gousei"), zengyou=20)
    assert len(res["出力1"]) == 23
    assert len(load("gousei")[0]) == 10 and len(load("gousei")[3]) == 4 and res["数"]["呼び出し"] == 2
    assert res["出力2"] == {"1 件引く": {"A": 2, "B": 4, "C": 2, "D": 3, "E": 1},
                            "一覧": {"A": 1, "B": 0, "C": 0, "D": 9, "E": 1}}
    assert res["印"] == {F.SHIRUSHI[0]: 2, F.SHIRUSHI[1]: 11, F.SHIRUSHI[2]: 5, F.SHIRUSHI[3]: 3, F.SHIRUSHI[4]: 4}
    assert all(sum(o[k] for o in res["出力2"].values()) >= 1 for k in F.KUBUN)
    assert all(n >= 1 for n in res["印"].values())
    assert {x["出る条件"] for x in res["出力1"] if x["区分"] == "C"} == {"印つき", "種別つき"}
    assert sum(res["別枠の件数"].values()) == 0


def test_gousei_samples() -> None:
    res = F.narabu(*load("gousei"), zengyou=20)
    assert res["実例の束"] == {"件数": {"1 件引く": 3, "一覧": 1}, "台帳に無い欄": {"1 件引く": ["debug"], "一覧": []}}
    by = {(x["呼び出し"], x["欄の道筋"], x["出力の欄"]): x["実例"] for x in res["出力1"]}
    assert by[("1 件引く", "detail.amount", "amount")] == {"件数": 3, "在る": 3, "null": 1}
    assert by[("1 件引く", "detail.zones", "zones")] == {"件数": 3, "在る": 1, "null": 1}
    assert by[("1 件引く", "detail.tier", "tier")] == {"件数": 3, "在る": 0, "null": 0}
    assert by[("1 件引く", "", "asked_at")] == {"件数": 3, "在る": 3, "null": 0}
    assert by[("1 件引く", "note", "")] is None
    # 実例の束を渡さなければ、その列は空のまま
    g, s, t, _ = load("gousei")
    assert all(x["実例"] is None for x in F.narabu(g, s, t, zengyou=20)["出力1"])


def test_gousei_order_is_fixed() -> None:
    res = F.narabu(*load("gousei"), zengyou=20)
    body = [(x["呼び出し"], x["欄の道筋"], x["出力の欄"]) for x in res["出力1"] if x["区分"] != "E"]
    assert body == sorted(body)
    assert [x["区分"] for x in res["出力1"]][-2:] == ["E", "E"]


def test_kowashita_betsuwaku() -> None:
    res = F.narabu(*load("kowashita"), zengyou=20)
    assert res["別枠の件数"] == {F.BETSUWAKU[0]: 4, F.BETSUWAKU[1]: 2, F.BETSUWAKU[2]: 2, F.BETSUWAKU[3]: 2,
                                 F.BETSUWAKU[4]: 1, F.BETSUWAKU[5]: 2}
    assert len(res["別枠"]) == 13
    # 別枠の行は並べた表に入らず、区分の件数は合成の表と同じ
    assert res["出力2"] == F.narabu(*load("gousei"), zengyou=20)["出力2"]
    assert not any(x["欄の道筋"] in ("detail.dup", "detail.extra", "detail.bad") for x in res["出力1"])
    assert not any(x["出力の欄"] in ("unit", "rows", "nowhere") for x in res["出力1"])


@pytest.mark.parametrize("d,zen", [("gousei", 20), ("kowashita", 20), ("kazuhyou", ZEN)])
def test_verify_all(d: str, zen: int) -> None:
    tables = load(d)
    checks = F.verify(tables, F.narabu(*tables, zengyou=zen), zen)
    assert len(checks) == 5
    assert [good for _, good in checks] == [True] * 5


def test_verify_5_catches_a_forbidden_word(tmp_path: Path) -> None:
    src = tmp_path / "x.py"
    src.write_text((ROOT / "field_pass.py").read_text(encoding="utf-8") + "\nimport " + "sub" + "process\n", encoding="utf-8")
    tables = load("gousei")
    checks = F.verify(tables, F.narabu(*tables, zengyou=20), 20, source_path=src)
    assert [good for _, good in checks] == [True, True, True, True, False]


# ---------------------------------------------------------------- 止まる経路
def test_stops_on_unknown_condition_or_copy() -> None:
    g, s, t, _ = load("gousei")
    with pytest.raises(F.HyouError):
        F.narabu(g, [dict(s[0], 出る条件="たまに")] + s[1:], t)
    with pytest.raises(F.HyouError):
        F.narabu(g, s, [dict(t[0], 写し方="だいたい同じ")] + t[1:])
    with pytest.raises(F.HyouError):
        F.narabu(g, s, t + [dict(t[0])])


def test_same_name_is_not_joined_without_a_pair() -> None:
    g = [{"欄の道筋": "item", "行数": "5", "rule数": "1", "値の通り数": "", "出典": "メモ"}]
    s = [{"呼び出し": "引く", "出力の欄": "item", "出る条件": "常に", "条件の字": "", "出典": "x.py 1 行目"}]
    res = F.narabu(g, s, [])
    assert [(x["区分"], x["欄の道筋"], x["出力の欄"]) for x in res["出力1"]] == [("D", "item", ""), ("E", "", "item")]


def run_cli(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "field_pass.py"), *args],
                          capture_output=True, text=True, encoding="utf-8")


def args_of(d: str) -> list[str]:
    a = ["--gyou", str(FX / d / "gyou.csv"), "--shutsu", str(FX / d / "shutsu.csv"), "--taiou", str(FX / d / "taiou.csv")]
    if (FX / d / "jitsurei.csv").exists():
        a += ["--jitsurei", str(FX / d / "jitsurei.csv")]
    return a


def test_cli_exit_codes(tmp_path: Path) -> None:
    r = run_cli(*args_of("kazuhyou"), "--zengyou", "1681", "--verify")
    assert r.returncode == 3
    assert "■ 件数 区分 呼び出し「1 本引く」 A 9 / B 4 / C 1 / D 22 / E 2" in r.stdout
    assert r.stdout.count(": 合う") == 5
    assert run_cli("--gyou", str(tmp_path / "nai.csv"), "--shutsu", "x", "--taiou", "y").returncode == 2
    head = {k: ",".join(v) + "\n" for k, v in F.COLS.items()}
    (tmp_path / "g.csv").write_text(head["gyou"] + "item,5,1,2,メモ\n", encoding="utf-8")
    (tmp_path / "s.csv").write_text(head["shutsu"] + "引く,item,常に,,x.py 1 行目\n", encoding="utf-8")
    (tmp_path / "t.csv").write_text(head["taiou"] + "item,引く,item,そのまま,私の読み\n", encoding="utf-8")
    ok = run_cli("--gyou", str(tmp_path / "g.csv"), "--shutsu", str(tmp_path / "s.csv"), "--taiou", str(tmp_path / "t.csv"), "--verify")
    assert ok.returncode == 0
    (tmp_path / "bad.csv").write_text("欄の道筋,行数\nitem,5\n", encoding="utf-8")
    assert run_cli("--gyou", str(tmp_path / "bad.csv"), "--shutsu", str(tmp_path / "s.csv"), "--taiou", str(tmp_path / "t.csv")).returncode == 2


def test_cli_writes_no_file(tmp_path: Path) -> None:
    before = sorted(p.name for p in FX.rglob("*"))
    run_cli(*args_of("gousei"), "--zengyou", "20", "--json")
    assert sorted(p.name for p in FX.rglob("*")) == before


def test_fixtures_hold_no_values() -> None:
    """手で起こした表に入っているのは、欄の名前と件数と行番号だけ(率・金額・人の情報が無い)。"""
    for g in load("kazuhyou")[0]:
        assert set(g) == set(F.COLS["gyou"])
        assert g["行数"].isdigit() and g["rule数"].isdigit() and g["値の通り数"].isdigit()
        assert all(ch.isascii() for ch in g["欄の道筋"])
