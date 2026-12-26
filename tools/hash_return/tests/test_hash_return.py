"""hash_return の例のテスト。記事に載せる数はここで == で固定する(値が変われば記事も変える)。"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import hash_return as HR  # noqa: E402

SHUTTEN = ROOT / "fixtures" / "shutten" / "kiroku.jsonl"
GOUSEI = ROOT / "fixtures" / "gousei" / "kiroku.jsonl"


def cats(res):
    return [(p["回"], p["区分"]) for p in res["回ごと"]]


def test_手元の記録_回ごとの区分():
    res = HR.run(SHUTTEN.read_text(encoding="utf-8"))
    assert res["回の数"] == 11
    assert cats(res) == [(1, "初出"), (2, "直前と同じ"), (3, "指紋なし"), (4, "指紋なし"), (5, "初出"), (6, "戻り"),
                         (7, "直前と同じ"), (8, "初出"), (9, "初出"), (10, "初出"), (11, "直前と同じ")]
    assert res["区分の数"] == {"初出": 5, "直前と同じ": 3, "戻り": 1, "指紋なし": 2}
    assert res["直前比較で変わった回"] == 5
    assert [p["戻った先の回"] for p in res["回ごと"] if p["区分"] == "戻り"] == [2]
    assert res["別枠"] == []
    assert all(res["検算"].values())


def test_手元の記録_年表():
    res = HR.run(SHUTTEN.read_text(encoding="utf-8"))
    tl = [(e["指紋"][:8], e["初出の回"], e["最後の回"], e["出現回数"], e["戻りの回数"], e["出た回"]) for e in res["年表"]]
    assert tl == [("4c9940e7", 1, 7, 4, 1, [1, 2, 6, 7]), ("eeb87884", 5, 5, 1, 0, [5]), ("a5d40eaa", 8, 8, 1, 0, [8]),
                  ("ba9150b8", 9, 9, 1, 0, [9]), ("151d31f0", 10, 11, 2, 0, [10, 11])]
    assert len(tl) == 5


def test_手元の記録_印と時刻の字():
    res = HR.run(SHUTTEN.read_text(encoding="utf-8"))
    assert res["印の数"] == {"時刻の字が直前の回と同じ": 1, "直前の回が指紋なし": 1,
                          "指紋の字が 64 桁の小文字 16 進でない": 0, "状態と指紋の有無が食い違う": 0}
    p = {q["回"]: q for q in res["回ごと"]}
    assert p[3]["印"] == ["時刻の字が直前の回と同じ"] and p[5]["印"] == ["直前の回が指紋なし"]
    assert p[1]["時刻の字"] == "2026-09-19T09:55:21+00:00"   # 変換しない


def test_手元の記録_指紋()-> None:
    out = subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "hash_return.py"), str(SHUTTEN), "--verify"],
                         capture_output=True, text=True, encoding="utf-8")
    assert out.returncode == 3
    assert "sha256 csv 2e806666d35dc2ffb98282c33c66c34c26554a09f76d5b8259240ab78792a9f4" in out.stdout
    assert "sha256 json 56d69add200bcfabf691a8273a3866bdfa2e7050649e2ce1eb55089d491a9890" in out.stdout
    assert out.stdout.count(": 合う") == 5


def test_合成_区分と印と別枠がどれも出る():
    res = HR.run(GOUSEI.read_text(encoding="utf-8"))
    assert res["回の数"] == 12
    assert cats(res) == [(1, "初出"), (2, "直前と同じ"), (3, "初出"), (4, "指紋なし"), (5, "直前と同じ"), (6, "戻り"),
                         (7, "初出"), (8, "戻り"), (9, "初出"), (12, "指紋なし")]
    assert res["区分の数"] == {"初出": 4, "直前と同じ": 2, "戻り": 2, "指紋なし": 2}
    assert [(p["回"], p["戻った先の回"]) for p in res["回ごと"] if p["区分"] == "戻り"] == [(6, 2), (8, 5)]
    assert all(v == 1 for v in res["印の数"].values())
    assert [(o["回"], o["理由"][:6]) for o in res["別枠"]] == [(10, "JSON と"), (11, "1 行がオブ")]
    assert res["直前比較で変わった回"] == 5
    assert all(res["検算"].values())


def test_指紋なしの回は直前の比較から外す():
    a = "a" * 64
    text = "\n".join(json.dumps(o) for o in [{"sha256": a}, {"sha256": None}, {"sha256": a}])
    res = HR.run(text)
    assert cats(res) == [(1, "初出"), (2, "指紋なし"), (3, "直前と同じ")]
    assert res["直前比較で変わった回"] == 0


def test_欄の名前を替える_と_読めないファイル(tmp_path):
    text = '{"t": "x", "s": "ok", "h": "' + "b" * 64 + '"}\n'
    res = HR.run(text, "t", "s", "h")
    assert cats(res) == [(1, "初出")]
    f = tmp_path / "bad.jsonl"
    f.write_bytes(b"\xff\xfe\x00")
    assert HR.main([str(f)]) == 2
    g = tmp_path / "ok.jsonl"
    g.write_text(text, encoding="utf-8")
    assert HR.main([str(g), "--time", "t", "--status", "s", "--hash", "h", "--out", str(tmp_path / "o")]) == 0
    assert (tmp_path / "o" / "hash_return.csv").exists()
