"""slot_use の試験(合成の fixture だけを使う)。

記事に載せる測定値は、ここで `assert 変数 == 値` として固定している。値が変われば記事も変える。
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FX = ROOT / "fixtures"
sys.path.insert(0, str(ROOT))
import slot_use as S  # noqa: E402

SLOTS = S.load_slots(FX / "synth_slots.csv")
ROWS = S.load_rows(FX / "synth_rows.json")


def _cell(t: list[dict], slot: str, value: str) -> dict:
    hit = [r for r in t if r["slot"] == slot and r["value"] == value]
    assert len(hit) == 1
    return hit[0]


def test_measure_欄ごとの数() -> None:
    t = S.tally(SLOTS, ROWS)
    sums = {s["slot"]: s for s in S.summary(t)}
    print("\n[measure] " + S._line(list(sums.values()), len(ROWS)))
    assert len(ROWS) == 12
    assert len(SLOTS) == 15
    got = {k: (v["declared"], v["used"], v["zero"], v["foreign"], v["missing"]) for k, v in sums.items()}
    assert got == {
        "priority": (3, 2, 1, 0, 0),
        "valid_status": (2, 2, 0, 1, 0),
        "known_to": (2, 2, 0, 1, 0),
        "payload.kind": (4, 3, 1, 1, 0),
        "basis": (4, 4, 0, 1, 1),
    }
    assert sum(1 for r in t if r["category"] == S.CAT_ZERO) == 2
    assert sum(1 for r in t if r["category"] == S.CAT_FOREIGN) == 4


def test_字のまま_0と文字の0は同じ字() -> None:
    t = S.tally(SLOTS, ROWS)
    assert (_cell(t, "priority", "0")["rows"], _cell(t, "priority", "0")["rules"]) == (11, 6)
    assert _cell(t, "priority", "20")["category"] == S.CAT_ZERO


def test_日付の印と崩れた日付() -> None:
    t = S.tally(SLOTS, ROWS)
    assert _cell(t, "known_to", "(日付)")["rows"] == 1
    assert _cell(t, "known_to", "2026-3-31")["category"] == S.CAT_FOREIGN


def test_形に無い値と欄が無い行() -> None:
    t = S.tally(SLOTS, ROWS)
    assert _cell(t, "payload.kind", "list")["category"] == S.CAT_FOREIGN
    assert _cell(t, "payload.kind", "rule_ref")["rows"] == 0
    assert _cell(t, "basis", "賃金締切日")["declared"] == "いいえ"
    assert _cell(t, "basis", S.MISSING)["rows"] == 1
    assert _cell(t, "basis", "取引日")["origin"] == "後から足した分"


def test_行を書き換えない() -> None:
    before = json.dumps(ROWS, ensure_ascii=False, sort_keys=True)
    S.tally(SLOTS, ROWS)
    assert json.dumps(ROWS, ensure_ascii=False, sort_keys=True) == before


def test_検算と指紋(tmp_path: Path) -> None:
    assert all(ok for _, ok in S.checks(SLOTS, ROWS))
    cmd = [sys.executable, "-X", "utf8", str(ROOT / "slot_use.py"), "table",
           "--slots", str(FX / "synth_slots.csv"), "--rows", str(FX / "synth_rows.json")]
    a = subprocess.run(cmd + ["--out", str(tmp_path / "a")], capture_output=True)
    b = subprocess.run(cmd + ["--out", str(tmp_path / "b")], capture_output=True)
    assert a.returncode == b.returncode == 0
    ha = hashlib.sha256((tmp_path / "a" / "slot_use.csv").read_bytes()).hexdigest()
    hb = hashlib.sha256((tmp_path / "b" / "slot_use.csv").read_bytes()).hexdigest()
    assert ha == hb
    v = subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "slot_use.py"), "verify",
                        "--slots", str(FX / "synth_slots.csv"), "--rows", str(FX / "synth_rows.json")], capture_output=True)
    assert v.returncode == 0
    print(f"\n[measure] 検算 {len(S.checks(SLOTS, ROWS))}/4、2 回走らせて slot_use.csv の指紋は同じ")


def test_入力の不備は終了コード2(tmp_path: Path) -> None:
    bad = tmp_path / "bad.csv"
    bad.write_text("slot,value,origin\npriority,0,x\npriority,0,y\n", encoding="utf-8")
    r = subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "slot_use.py"), "table",
                        "--slots", str(bad), "--rows", str(FX / "synth_rows.json")], capture_output=True)
    assert r.returncode == 2
