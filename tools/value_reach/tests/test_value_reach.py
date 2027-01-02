"""value_reach の試験(合成の fixture だけを使う)。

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
import value_reach as V  # noqa: E402

SPEC = V.load_spec(FX / "synth_spec.csv")
ROWS = V.load_rows(FX / "synth_rows.json")


def _row(t: list[dict], rule: str) -> dict:
    hit = [r for r in t if r["rule"] == rule]
    assert len(hit) == 1
    return hit[0]


def test_measure_区分ごとの数() -> None:
    t = V.table(SPEC, ROWS)
    print("\n[measure] " + V._line(t, len(ROWS)))
    assert len(ROWS) == 11
    assert len(t) == 10
    assert len(SPEC) == 3
    assert V.summary(t) == {"全部受ける": 1, "空の帯が受ける": 1, "外が止まる": 4, "切れ目が在る": 3, "比べ方なし": 1}


def test_半開の帯_端の外は端の値と1つ下() -> None:
    r = _row(V.table(SPEC, ROWS), "帯_両端有限")
    assert (r["lower"], r["upper"]) == ("50(含む)", "300(含まない)")
    assert r["probes"] == "下の外 49→どの帯も受けない; 上の外 300→どの帯も受けない"


def test_空の帯_外の値を受け_後ろの帯には届かない() -> None:
    r = _row(V.table(SPEC, ROWS), "帯_空の帯あり")
    assert (r["empty_bands"], r["behind_empty"]) == (2, 1)
    assert r["probes"] == "下の外 49→帯 3(空の帯); 上の外 200→帯 3(空の帯)"
    assert r["category"] == V.CAT_EMPTY


def test_切れ目と重なり() -> None:
    t = V.table(SPEC, ROWS)
    r = _row(t, "帯_切れ目と重なり")
    assert (r["gaps"], r["overlaps"], r["probes"]) == (1, 1, "切れ目 100→どの帯も受けない")
    p = _row(t, "区分_1点の切れ目")
    assert p["probes"] == "下の外 9→どの帯も受けない; 切れ目 20→どの帯も受けない"
    d = _row(t, "期間_切れ目")
    assert (d["lower"], d["gaps"]) == ("開き", 1)
    assert d["probes"] == "上の外 2004-04-01→どの帯も受けない; 切れ目 2001-04-01→どの帯も受けない"


def test_含むかの印を欄から読む_区分の表() -> None:
    t = V.table(SPEC, ROWS)
    r = _row(t, "区分_下だけ有限")
    assert (r["kind"], r["lower"], r["upper"], r["gaps"]) == ("piecewise", "10(含む)", "開き", 0)
    e = _row(t, "区分_下が空")
    assert (e["lower"], e["probes"]) == ("比べられない", "空の欄 19→比べられない(帯 1)")
    assert e["category"] == V.CAT_OUT


def test_形が違う表と表でない行() -> None:
    t = V.table(SPEC, ROWS)
    assert _row(t, "形が違う表")["category"] == V.CAT_NOSPEC
    assert all(r["rule"] != "値1つ" for r in t)


def test_検算4つ_行を書き換えない_2回同じ() -> None:
    before = json.dumps(ROWS, ensure_ascii=False, sort_keys=True)
    t = V.table(SPEC, ROWS)
    res = V.checks(t, len(V.table_rows(ROWS)))
    print(f"\n[measure] 検算 {sum(ok for ok, _ in res)}/{len(res)}")
    assert [ok for ok, _ in res] == [True, True, True, True]
    assert json.dumps(ROWS, ensure_ascii=False, sort_keys=True) == before
    a = hashlib.sha256(V.to_csv(t).encode()).hexdigest()
    b = hashlib.sha256(V.to_csv(V.table(SPEC, ROWS)).encode()).hexdigest()
    assert a == b


def test_CLI_終了コード(tmp_path: Path) -> None:
    py = [sys.executable, "-X", "utf8", str(ROOT / "value_reach.py")]
    ok = subprocess.run(py + ["verify", "--spec", str(FX / "synth_spec.csv"), "--rows", str(FX / "synth_rows.json")],
                        capture_output=True, text=True, encoding="utf-8")
    assert ok.returncode == 0
    bad = tmp_path / "bad.csv"
    bad.write_text("kind,lo,hi\nband,下限,上限\n", encoding="utf-8")
    ng = subprocess.run(py + ["table", "--spec", str(bad), "--rows", str(FX / "synth_rows.json")],
                        capture_output=True, text=True, encoding="utf-8")
    assert ng.returncode == 2
    out = tmp_path / "out"
    run = subprocess.run(py + ["table", "--spec", str(FX / "synth_spec.csv"), "--rows", str(FX / "synth_rows.json"),
                               "--out", str(out)], capture_output=True, text=True, encoding="utf-8")
    assert run.returncode == 0
    assert json.loads((out / "value_reach.json").read_text(encoding="utf-8"))["summary"]["切れ目が在る"] == 3
