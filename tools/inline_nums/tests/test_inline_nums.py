"""inline_nums の試験。合成の表(架空の送料)で区分・印・別枠を踏み、写した表(shutten)で記事に載せる件数を固定する。"""
from __future__ import annotations

import ast
import sys
from collections import Counter
from decimal import Decimal
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import inline_nums as N  # noqa: E402

FX = ROOT / "fixtures"


def load(name: str):
    d = FX / name
    return (N.yomu(str(d / "shiki.csv"), N.H_SHIKI), N.yomu(str(d / "kansuu.csv"), N.H_KANSUU),
            N.yomu(str(d / "tsui.csv"), N.H_TSUI))


def args(name: str) -> list[str]:
    d = FX / name
    return ["--shiki", str(d / "shiki.csv"), "--kansuu", str(d / "kansuu.csv"), "--tsui", str(d / "tsui.csv")]


# ---------- 数え方 ----------
def test_kazoeru_integer_decimal_and_position() -> None:
    assert N.kazoeru("0.8*w-0.3*((w-5200)/(12790-5200))*w") == [(1, "0.8"), (7, "0.3"), (15, "5200"), (22, "12790"), (28, "5200")]


def test_kazoeru_skips_digits_inside_names_and_subscripts() -> None:
    assert N.kazoeru("箱['size3辺'] * 単価 + 30") == [(20, "30")]
    assert N.kazoeru("x2 * a.5 + w1.0") == []
    assert N.kazoeru("smr['標準報酬月額'] * 率 / 2 if 該当 else Decimal(0)") == [(21, "2"), (42, "0")]


def test_kagi_treats_same_value_as_same_number() -> None:
    assert N.kagi("2.0") == N.kagi("2") == "2"
    assert N.kagi("0.50") == N.kagi("0.5")
    with pytest.raises(N.YomenaiError):
        N.kagi("二")


def test_yobu_needs_name_and_open_paren() -> None:
    assert N.yobu("round10(送料 * 率)", "round10") == [1]
    assert N.yobu("myround10(x) + round10", "round10") == []


# ---------- 合成の表 ----------
def test_gousei_categories_and_rows() -> None:
    res = N.narabu(*load("gousei"))
    assert res["件数"] == {"A": 3, "B": 9, "C": 2, "D": 1}
    assert len(res["出力1"]) == 15
    assert res["数が無い式"] == ["送料"]
    assert res["別枠"] == []


def test_gousei_every_mark_appears() -> None:
    res = N.narabu(*load("gousei"))
    c = Counter(m for x in res["出力1"] for m in x["印"])
    assert c == {N.SHIRUSHI[0]: 1, N.SHIRUSHI[1]: 6, N.SHIRUSHI[2]: 6, N.SHIRUSHI[3]: 2, N.SHIRUSHI[4]: 1}


def test_gousei_band_end_matches_by_value_not_by_string() -> None:
    res = N.narabu(*load("gousei"))
    x = [r for r in res["出力1"] if r["数"] == "2.0"]
    assert len(x) == 1 and x[0]["区分"] == "A"


def test_gousei_pair_in_inputs_has_no_missing_mark() -> None:
    res = N.narabu(*load("gousei"))
    x = [r for r in res["出力1"] if r["式のid"] == "梱包料"][0]
    assert x["印"] == [N.SHIRUSHI[3]] and x["対のrule"] == ["梱包の基本料"]
    d = [r for r in res["出力1"] if r["区分"] == "D"][0]
    assert d["印"] == [N.SHIRUSHI[3], N.SHIRUSHI[4]] and d["関数"] == "round10"


def test_gousei_order_is_fixed() -> None:
    res = N.narabu(*load("gousei"))
    assert [x["置き場"] for x in res["出力1"]] == ["行の式"] * 12 + ["式の一覧"] * 3
    assert [x["位置"] for x in res["出力1"][8:12]] == [1, 5, 12, 17]


def test_gousei_verify_all_good_and_sha_stable() -> None:
    t = load("gousei")
    res = N.narabu(*t)
    assert [g for _, g in N.verify(t, res)] == [True] * 5
    assert N.sha(res) == N.sha(N.narabu(t[0][::-1], t[1][::-1], t[2][::-1]))


def test_empty_band_ends_move_a_to_b() -> None:
    s, k, t = load("gousei")
    res = N.narabu([{**r, "帯の端": ""} for r in s], k, t)
    assert res["件数"] == {"A": 0, "B": 12, "C": 2, "D": 1}


def test_no_function_table_means_no_d() -> None:
    s, _, _ = load("gousei")
    res = N.narabu(s, [], [])
    assert res["件数"] == {"A": 3, "B": 9, "C": 2, "D": 0}
    assert res["数が無い式"] == ["送料", "送料_税込"]


# ---------- 崩した表 ----------
def test_kowashita_six_reasons_once_each() -> None:
    res = N.narabu(*load("kowashita"))
    assert Counter(b["理由"] for b in res["別枠"]) == {r: 1 for r in N.BETSU}
    assert res["件数"] == {"A": 3, "B": 9, "C": 2, "D": 1}   # 別枠の行は並ばない


def test_duplicate_id_stops() -> None:
    s, k, t = load("gousei")
    with pytest.raises(N.YomenaiError):
        N.narabu(s + [s[0]], k, t)


def test_unknown_kazoekata_stops() -> None:
    with pytest.raises(N.YomenaiError):
        N.narabu(*load("gousei"), kazoekata="r'\\d+'")


# ---------- CLI ----------
def test_cli_exit_codes(capsys, tmp_path) -> None:
    assert N.main(args("gousei") + ["--verify"]) == 3
    out = capsys.readouterr().out
    assert out.count(": 合う") == 5 and "合わない" not in out
    assert N.main(["--shiki", str(tmp_path / "無い.csv")]) == 2
    only_a = tmp_path / "a.csv"
    only_a.write_text(",".join(N.H_SHIKI) + "\nx,行の式,r,A期,,w-2,0;2,メモ,,メモ L1\n", encoding="utf-8")
    assert N.main(["--shiki", str(only_a), "--verify"]) == 0
    bad = tmp_path / "bad.csv"
    bad.write_text("式,字\nx,1\n", encoding="utf-8")
    assert N.main(["--shiki", str(bad)]) == 2


def test_cli_json(capsys) -> None:
    import json
    assert N.main(args("gousei") + ["--json"]) == 3
    out = capsys.readouterr().out
    assert json.loads(out[:out.rindex("sha256")])["件数"]["B"] == 9


def test_source_has_no_eval_route() -> None:
    assert N.motanai_keiro() == []
    tree = ast.parse((ROOT / "inline_nums.py").read_text(encoding="utf-8"))
    mods = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    mods |= {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
    assert mods == {"__future__", "argparse", "ast", "csv", "hashlib", "json", "re", "sys", "decimal", "pathlib"}


# ---------- 写した表(記事に載せる件数を固定する) ----------
def test_measure_shutten_table_sizes() -> None:
    s, k, t = load("shutten")
    assert len(s) == 65
    assert Counter(r["置き場"] for r in s) == {"式の一覧": 14, "行の式": 51}
    gyou = [r for r in s if r["置き場"] == "行の式"]
    assert len({(r["開始日"], r["絞り込み"]) for r in gyou}) == 12
    assert len({r["開始日"] for r in gyou}) == 3 and len({r["絞り込み"] for r in gyou}) == 4
    assert sum(r["式のid"].endswith(".expr_py") for r in gyou) == 48
    assert sum(r["式のid"].endswith(".expr_alt_min_py") for r in gyou) == 3
    assert len(k) == 1 and len(t) == 1


def test_measure_shutten_categories() -> None:
    res = N.narabu(*load("shutten"))
    assert res["件数"] == {"A": 39, "B": 66, "C": 5, "D": 3}
    assert len(res["出力1"]) == 113
    assert res["件数"]["A"] + res["件数"]["B"] == 105
    assert res["別枠"] == []


def test_measure_shutten_formula_list_side() -> None:
    res = N.narabu(*load("shutten"))
    c = [(x["式のid"], x["数"], x["位置"]) for x in res["出力1"] if x["区分"] == "C"]
    assert sorted(c) == sorted([("健保保険料_折半", "2", 6), ("介護保険料_折半", "2", 21), ("介護保険料_折半", "0", 42),
                                ("厚年保険料_折半", "2", 21), ("賃金日額", "180", 6)])
    ichiran = [p for p in res["式ごと"] if p["置き場"] == "式の一覧"]
    assert len(ichiran) == 14
    assert sum(1 for p in ichiran if p["C"] > 0) == 4
    assert sum(1 for p in ichiran if p["C"] == 0) == 10
    assert sorted(p["式のid"] for p in ichiran if p["D"] > 0) == ["被保険者控除額_健保介護", "被保険者控除額_厚年", "雇用保険料_労働者"]
    assert len(res["数が無い式"]) == 7
    shutten_ari = [(x["式のid"], x["数"]) for x in res["出力1"] if N.SHIRUSHI[0] in x["印"]]
    assert shutten_ari == [("賃金日額", "180")]


def test_measure_shutten_row_side_kinds_and_days() -> None:
    res = N.narabu(*load("shutten"))
    b = [x for x in res["出力1"] if x["区分"] == "B"]
    kinds = {N.kagi(x["数"]) for x in b}
    assert len(kinds) == 19
    zenbu = {N.kagi(x["数"]) for x in b if N.SHIRUSHI[1] in x["印"]}
    ichibu = {N.kagi(x["数"]) for x in b if N.SHIRUSHI[2] in x["印"]}
    assert sorted(zenbu, key=Decimal) == ["0.05", "0.3", "0.35", "0.4", "0.45", "0.5", "0.8"]
    assert len(zenbu) == 7 and len(ichibu) == 12 and not (zenbu & ichibu)
    assert sum(1 for x in b if N.SHIRUSHI[1] in x["印"]) == 54
    assert sum(1 for x in b if N.SHIRUSHI[2] in x["印"]) == 12
    a = [x for x in res["出力1"] if x["区分"] == "A"]
    assert all(N.SHIRUSHI[2] in x["印"] for x in a) and len({N.kagi(x["数"]) for x in a}) == 9
    per = {p["数"]: p for p in res["数ごと"]}
    assert (per["0.8"]["個数"], per["0.8"]["出る式の数"], per["0.8"]["出る開始日の数"]) == (24, 24, 3)
    assert per["0.5"]["個数"] == 12 and per["0.5"]["区分"] == ["B", "D"]
    assert sum(1 for x in b if N.kagi(x["数"]) == "0.5") == 9
    assert all(per[N.kagi(x["数"])]["出る開始日の数"] == 1 for x in a)      # 帯の端と同じ数は、どれも 1 つの開始日にだけ出る
    assert all(per[k]["出る開始日の数"] == 1 for k in ichibu) and all(per[k]["出る開始日の数"] == 3 for k in zenbu)


def test_measure_shutten_function_side() -> None:
    res = N.narabu(*load("shutten"))
    d = [x for x in res["出力1"] if x["区分"] == "D"]
    assert len(d) == 3
    assert all(x["関数"] == "round50" and x["数"] == "0.5" and x["対のrule"] == ["保険料_端数処理"] for x in d)
    assert all(x["印"] == [N.SHIRUSHI[3], N.SHIRUSHI[4]] for x in d)


def test_measure_shutten_experiments() -> None:
    s, k, t = load("shutten")
    kara = N.narabu([{**r, "帯の端": ""} for r in s], k, t)
    assert kara["件数"] == {"A": 0, "B": 105, "C": 5, "D": 3}
    nashi = N.narabu(s, [], [])
    assert nashi["件数"] == {"A": 39, "B": 66, "C": 5, "D": 0}
    assert len(nashi["数が無い式"]) == 10
    assert [b["理由"] for b in N.narabu(s, [], t)["別枠"]] == [N.BETSU[5]]


def test_measure_shutten_verify_and_exit(capsys) -> None:
    t = load("shutten")
    assert [g for _, g in N.verify(t, N.narabu(*t))] == [True] * 5
    assert N.main(args("shutten") + ["--verify"]) == 3
    capsys.readouterr()
