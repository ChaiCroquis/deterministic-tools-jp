"""kind_head の試験(合成の fixture だけを使う)。

記事に載せる測定値は、ここで `assert 変数 == 値` として固定している。値が変われば記事も変える。
"""
from __future__ import annotations

import csv
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
FX = ROOT / "fixtures"
sys.path.insert(0, str(ROOT))
import kind_head as K  # noqa: E402

SPEC = json.loads((FX / "synth_files.json").read_text(encoding="utf-8"))["files"]


@pytest.fixture()
def synth(tmp_path: Path) -> Path:
    for f in SPEC:
        if f["exists"]:
            (tmp_path / f["path"]).write_bytes(f["bytes"].encode("latin-1"))
    with open(tmp_path / "list.csv", "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["path", "kind", "source"])
        for f in SPEC:
            w.writerow([f["path"], f["kind"], "合成"])
    return tmp_path


def _rows(d: Path) -> dict[str, dict]:
    return {r["path"]: r for r in K.analyse(K.load_list(d / "list.csv"), d)}


def test_measure_区分(synth: Path) -> None:
    rows = list(_rows(synth).values())
    c, f = K.counts(rows), K.counts(rows, "folded_category")
    print(f"\n[measure] 合成のファイル {len(rows)}、" + "、".join(f"{k} {v}" for k, v in c.items()))
    print("[measure] 大小を寄せた回: " + "、".join(f"{k} {v}" for k, v in f.items()))
    assert len(rows) == 13
    assert [c[k] for k in K.CATS] == [3, 2, 3, 1, 3, 1]
    assert [f[k] for k in K.CATS] == [4, 2, 3, 1, 2, 1]


def test_前置きと印の位置(synth: Path) -> None:
    b = _rows(synth)
    assert (b["c.html"]["offset"], b["c.html"]["skipped"]) == (38, "空白・注釈・空白")
    assert b["c.html"]["mark"] == "<!DOCTYPE"
    assert (b["d.html"]["offset"], b["d.html"]["skipped"], b["d.html"]["category"]) == (3, "BOM", K.CAT_DEEP)
    assert (b["k.html"]["skipped"], b["k.html"]["category"]) == (K.SKIP_OPEN, K.CAT_NOMARK)
    assert (b["a.pdf"]["offset"], b["a.pdf"]["skipped"], b["a.pdf"]["category"]) == (0, "なし", K.CAT_ALL)


def test_ずれと寄せ(synth: Path) -> None:
    b = _rows(synth)
    assert (b["e.csv"]["ledger_vs_mark"], b["e.csv"]["ext_vs_mark"], b["e.csv"]["mark_kind"]) == (K.UNREG, K.UNREG, "zip")
    assert (b["f.pdf"]["ledger_vs_mark"], b["f.pdf"]["mark_kind"], b["f.pdf"]["category"]) == (K.NE, "html", K.CAT_DIFF)
    assert (b["n"]["ext"], b["n"]["ext_vs_mark"], b["n"]["category"]) == ("", K.EMPTY, K.CAT_DIFF)
    assert (b["j.htm"]["category"], b["j.htm"]["folded_category"]) == (K.CAT_NOMARK, K.CAT_ALL)
    assert b["i.html"]["category"] == K.CAT_ALL
    assert (b["g.xlsx"]["category"], b["g.xlsx"]["ext_vs_mark"]) == (K.CAT_NOLEDGER, K.EQ)
    assert b["m.pdf"]["category"] == K.CAT_UNREAD


def test_決まったバイト数より奥は見ない(tmp_path: Path) -> None:
    (tmp_path / "x.html").write_bytes(b" " * K.HEAD_BYTES + b"<html>")
    r = K.judge(K.read_head(tmp_path / "x.html"), "x.html", "html", fold=False)
    assert r["category"] == K.CAT_NOMARK and r["skipped"] == K.SKIP_SPACE


def test_manifest_から一覧(tmp_path: Path) -> None:
    (tmp_path / "sources" / "a").mkdir(parents=True)
    (tmp_path / "sources" / "a" / "x.pdf").write_bytes(b"%PDF-1.7")
    (tmp_path / "sources" / "a" / "y.xlsx").write_bytes(b"PK\x03\x04")
    m = {"datasets": {"A": {"dir": "sources/a", "entries": [{"name": "x.pdf", "kind": "pdf"}]}}}
    items = K.from_manifest(m, tmp_path, "sources")
    assert items == [{"path": "sources/a/x.pdf", "kind": "pdf", "source": "A"},
                     {"path": "sources/a/y.xlsx", "kind": "", "source": "A"}]


def test_verify_と再現(synth: Path) -> None:
    args = [sys.executable, "-X", "utf8", str(ROOT / "kind_head.py")]
    v = subprocess.run(args + ["verify", "--list", str(synth / "list.csv")], capture_output=True, text=True, encoding="utf-8")
    assert v.returncode == 0 and v.stdout.count("OK ") == 4
    items = K.load_list(synth / "list.csv")
    a = K.to_csv(K.analyse(items, synth))
    b = K.to_csv(K.analyse(items, synth))
    h = hashlib.sha256(a.encode("utf-8")).hexdigest()[:12]
    print(f"[measure] 検算 4/4、2 回走らせて kind_head.csv の指紋 {h} は同じ")
    assert a == b
    bad = subprocess.run(args + ["table", "--list", str(synth / "無い.csv")], capture_output=True, text=True, encoding="utf-8")
    assert bad.returncode == 2
