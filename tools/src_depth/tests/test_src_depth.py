"""src_depth の試験(合成の fixture だけを使う)。

記事に載せる測定値は、ここで `assert 変数 == 値` として固定している。値が変われば記事も変える。
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FX = ROOT / "fixtures"
sys.path.insert(0, str(ROOT))
import src_depth as D  # noqa: E402

FORMULAS = json.loads((FX / "synth_formulas.json").read_text(encoding="utf-8"))
RULES = json.loads((FX / "synth_rules.json").read_text(encoding="utf-8"))


def _by(res):
    return {r["formula"]: r for r in res}


def test_measure_止まった所():
    res = D.analyse(FORMULAS, RULES)
    c = D.counts(res)
    br = sum(len(r["branches"]) for r in res)
    print(f"\n[measure] 合成の式 {len(res)} 本、枝 {br}、" + "、".join(f"{k} {v}" for k, v in c.items()))
    assert (len(res), br) == (10, 13)
    assert (c[D.STOP_ROWS], c[D.STOP_OUTSIDE], c[D.STOP_NOMARK], c[D.STOP_NOPREV], c[D.STOP_LOOP]) == (4, 5, 1, 1, 2)


def test_同上は続く限り1つ前へ():
    b = _by(D.analyse(FORMULAS, RULES))
    assert b["前の式なし"]["branches"][0]["stop"] == D.STOP_NOPREV
    zan = b["残業代"]["branches"]
    assert len(zan) == 1 and zan[0]["depth"] == 2 and zan[0]["stop"] == D.STOP_OUTSIDE
    assert zan[0]["path"] == ["同上:同上", "時間単価", "同上:同上", "基本給", "法令の名:賃金規程法 3条"]


def test_式の名と複数の種類():
    b = _by(D.analyse(FORMULAS, RULES))
    assert b["合計"]["kinds"] == [D.FORMULA, D.FORMULA, D.RULE]
    assert [x["depth"] for x in b["合計"]["branches"]] == [3, 2, 1]
    assert b["混在"]["kinds"] == [D.LAW, D.RULE]
    assert b["輪A"]["branches"][0]["stop"] == D.STOP_LOOP
    assert b["メモ"]["kinds"] == [D.OTHER] and b["メモ"]["rest_chars"] == 8


def test_数表の行の要約():
    b = _by(D.analyse(FORMULAS, RULES))
    s = b["通勤手当"]["branches"][0]["rule_rows"]
    assert (s["rows"], s["distinct"], s["periods"], s["max_per_period"]) == (4, 3, 2, 2)
    s = b["混在"]["branches"][1]["rule_rows"]
    assert (s["rows"], s["distinct"], s["periods"], s["max_per_period"]) == (3, 2, 1, 2)


def test_verify_と再現():
    args = [sys.executable, "-X", "utf8", str(ROOT / "src_depth.py")]
    io = ["--formulas", str(FX / "synth_formulas.json"), "--rules", str(FX / "synth_rules.json")]
    v = subprocess.run(args + ["verify"] + io, capture_output=True, text=True, encoding="utf-8")
    assert v.returncode == 0 and v.stdout.count("OK ") == 4
    a = D.to_csv(D.analyse(FORMULAS, RULES)); b2 = D.to_csv(D.analyse(FORMULAS, RULES))
    import hashlib
    h = hashlib.sha256(a.encode("utf-8")).hexdigest()[:12]
    print(f"[measure] 検算 4/4、2 回走らせて depth.csv の指紋 {h} は同じ")
    assert a == b2
    bad = subprocess.run(args + ["table", "--formulas", str(FX / "無い.json"), "--rules", str(FX / "synth_rules.json")],
                         capture_output=True, text=True, encoding="utf-8")
    assert bad.returncode == 2
