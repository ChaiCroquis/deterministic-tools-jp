"""dep_tally の試験(合成の fixture だけを使う)。

記事に載せる測定値は、ここで `assert 変数 == 値` として固定している。値が変われば記事も変える。
経路 2 は fixtures/fake_cli.py(合成の CLI)を subprocess で本当に呼ぶ。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FX = ROOT / "fixtures"
sys.path.insert(0, str(ROOT))
import dep_tally as DT  # noqa: E402

FORMULAS = json.loads((FX / "synth_formulas.json").read_text(encoding="utf-8"))
CALLS = json.loads((FX / "synth_calls.json").read_text(encoding="utf-8"))
NAMES = [l for l in (FX / "rule_names.txt").read_text(encoding="utf-8").splitlines() if l]
CLI = str(FX / "fake_cli.py")


def _run(calls=CALLS):
    return DT.run(FORMULAS, calls, lambda c: DT.call_cli(CLI, c), NAMES)


def test_measure_経路1():
    rows = {fid: DT.trace(FORMULAS, fid) for fid in FORMULAS}
    total = sum(len(r[0]) for r in rows.values())
    uniq = sum(len(set(r[0])) for r in rows.values())
    notes = sum(len(r[2]) for r in rows.values())
    print(f"\n[measure] 経路 1: 合成の式 {len(FORMULAS)} 本、辿った rule 延べ {total} / 式ごとに重複を除くと {uniq}、注 {notes}")
    assert (len(FORMULAS), total, uniq, notes) == (7, 11, 9, 3)
    assert rows["合計額"][0] == ["単価表", "単価表", "割増率"]
    assert rows["輪A"][2] == ["式の輪で切った: 輪A > 輪B > 輪A"]
    assert rows["孤立"][2] == ["一覧に無い式: 無い式"]


def test_measure_突合():
    res = _run()
    side = {s: sum(r["counts"][s] for r in res) for s in DT.SIDES}
    traced = sum(r["traced"] for r in res); deps = sum(r["depends"] for r in res)
    dup = sum(1 for r in res if r["dup_rules"]); text = sum(len(r["text_only"]) for r in res)
    nodep = sum(1 for r in res if not r["has_depends"])
    print(f"[measure] 突合: 呼び出し {len(res)}、辿った延べ {traced} / depends 延べ {deps}、"
          f"両方 {side[DT.BOTH]} / 辿った側だけ {side[DT.TRACE_ONLY]} / depends 側だけ {side[DT.DEP_ONLY]}、"
          f"重複の印 {dup} 呼び出し、字にだけ出る {text}、depends の欄なし {nodep}")
    assert (len(res), traced, deps) == (8, 18, 13)
    assert (side[DT.BOTH], side[DT.TRACE_ONLY], side[DT.DEP_ONLY]) == (9, 5, 1)
    assert (dup, text, nodep) == (3, 4, 2)
    by = {r["call"]: r for r in res}
    assert by["c03"]["counts"][DT.TRACE_ONLY] == 1 and by["c03"]["rows"][1]["rule"] == "割増率"
    assert by["c06"]["rows"][-1] == {"rule": "手数料表", "traced_n": 0, "depends_n": 1, "side": DT.DEP_ONLY, "dup": ""}
    assert (by["c07"]["exit"], by["c07"]["error_code"]) == (2, "not_found_or_missing_input")


def test_前に混ざった行を読み飛ばす():
    assert DT.parse_output("loaded 5\n{\"depends\": []}\n") == {"depends": []}
    assert DT.parse_output("{壊れた\n") == {}
    assert DT.parse_output("") == {}


def test_検算と指紋():
    a, b = _run(), _run()
    assert all(ok for _, ok in DT.checks(a))
    s = DT.sha(DT.summary_csv(a))
    assert s == DT.sha(DT.summary_csv(b))
    print(f"[measure] 検算 {len(DT.checks(a))}/{len(DT.checks(a))}、2 回走らせて summary の指紋 {s[:12]} は同じ")
    assert s[:12] == "97bf700561f7"


def test_コマンドの出口(tmp_path):
    args = ["--formulas", str(FX / "synth_formulas.json"), "--calls", str(FX / "synth_calls.json"), "--cli", CLI,
            "--rule-names", str(FX / "rule_names.txt")]
    assert DT.main(["tally", *args, "--out", str(tmp_path)]) == 0
    assert (tmp_path / "summary.csv").exists() and (tmp_path / "rules.csv").exists()
    assert DT.main(["verify", *args]) == 0
    assert DT.main(["trace", "--formulas", str(tmp_path / "無い.json")]) == 2
