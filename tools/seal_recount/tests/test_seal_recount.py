"""seal_recount の試験。記事に載せる件数は、ここで == で固定する(値が変われば記事も変える)。

合成の置き場は、一時のディレクトリに架空の名前のファイルを作って使う。
shutten/ の件数は、取り直した字の控え(torinaoshi.csv)で固定し、手元に置き場が在るときだけ、取り直して控えと同じかを見る。
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "fixtures"))
import make_fixtures as mf  # noqa: E402
import seal_recount as sr  # noqa: E402

FX = ROOT / "fixtures"
LOCAL = Path("C:/work")                      # 手元の置き場(在るときだけ使う。読むだけ)


def tables(folder: str):
    d = FX / folder
    return (sr.read_table(str(d / "kiroku.csv"), sr.RECORD_COLS), sr.read_table(str(d / "okiba.csv"), sr.PLACE_COLS),
            sr.read_table(str(d / "yomikata.csv"), sr.READING_COLS))


def gousei(tmp_path):
    mf.build_okiba(tmp_path)
    rec, places, readings = tables("gousei")
    scanned, side = sr.scan(places, str(tmp_path))
    return rec, places, readings, scanned, side


def block(res, rid):
    return next(b for b in res["読み方ごと"] if b["読み方"] == rid)


def classes(b):
    return sorted((x["記録のid"], x["ファイル"], x["区分"]) for x in b["行"])


def cli(*args: str):
    return subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "seal_recount.py"), *args],
                          capture_output=True, text=True, encoding="utf-8")


def snapshot(root: Path):
    return sorted((p.relative_to(root).as_posix(), p.read_bytes() if p.is_file() else None) for p in root.rglob("*"))


# ---------------------------------------------------------------- 合成の置き場
def test_gousei_scan_counts_only_registered_files(tmp_path):
    _, _, _, scanned, side = gousei(tmp_path)
    assert side == []
    assert [(s["置き場"], s["ファイル"]) for s in scanned] == [
        ("genpon", "hyou_a.xlsx"), ("genpon", "hyou_b.xlsx"), ("genpon", "kae.pdf"), ("genpon", "memo.html"),
        ("genpon", "sub/hyou_c.pdf"), ("genpon", "utsushi_1.bin"), ("genpon", "utsushi_2.bin"),
        ("shutsuryoku", "out.json"), ("shutsuryoku", "out.prev.json")]          # Thumbs.db と old/x.json は数えない
    for s in scanned:
        assert s["取り直した字"] == hashlib.sha256(mf.GOUSEI_FILES[f"{s['置き場']}/{s['ファイル']}"]).hexdigest()


def test_gousei_strict_reading(tmp_path):
    rec, _, readings, scanned, side = gousei(tmp_path)
    b = block(sr.judge(rec, scanned, readings, side), "Y1")
    assert b["記録の側"] == {"記録": 11, "当て先を持つ": 6, "当て先を持たない": 5, "A": 3, "B": 2, "C": 1}
    assert b["置き場の側"] == {"ファイル": 9, "A": 3, "B": 2, "D": 4}
    assert len(b["行"]) == 10
    assert b["当て先を持たない記録"] == ["g07", "g08", "g09", "g10", "g11"]
    assert classes(b) == sorted([
        ("g01", "hyou_a.xlsx", "A"), ("g02", "hyou_b.xlsx", "B"), ("g03", "sub/hyou_c.pdf", "A"), ("g04", "kae.pdf", "B"),
        ("g05", "nai.pdf", "C"), ("g06", "out.json", "A"),
        ("", "memo.html", "D"), ("", "utsushi_1.bin", "D"), ("", "utsushi_2.bin", "D"), ("", "out.prev.json", "D")])


def test_gousei_loose_reading(tmp_path):
    rec, _, readings, scanned, side = gousei(tmp_path)
    b = block(sr.judge(rec, scanned, readings, side), "Y2")
    assert b["記録の側"] == {"記録": 11, "当て先を持つ": 11, "当て先を持たない": 0, "A": 8, "B": 1, "C": 2}
    assert b["置き場の側"] == {"ファイル": 9, "A": 6, "B": 1, "D": 2}
    assert len(b["行"]) == 14
    assert b["印"] == {sr.MARK_HEAD: 1, sr.MARK_MANY: 2}
    marks = {(x["記録のid"], x["ファイル"]): x["印"] for x in b["行"] if x["印"]}
    assert marks == {("g07", "out.json"): [sr.MARK_HEAD], ("g10", "utsushi_1.bin"): [sr.MARK_MANY],
                     ("g10", "utsushi_2.bin"): [sr.MARK_MANY]}
    assert [x["記録のid"] for x in b["行"] if x["区分"] == "C"] == ["g08", "g05"]      # 並びは 置き場 → ファイル → 記録の id
    assert [x["ファイル"] for x in b["行"] if x["区分"] == "D"] == ["memo.html", "out.prev.json"]


def test_two_denominators_are_not_merged(tmp_path):
    rec, _, readings, scanned, side = gousei(tmp_path)
    res = sr.judge(rec, scanned, readings, side)
    text = sr.render(res)
    assert "%" not in text and "率" not in text.replace("まとめた率", "")
    for b in res["読み方ごと"]:
        assert set(b["記録の側"]) == {"記録", "当て先を持つ", "当て先を持たない", "A", "B", "C"}
        assert set(b["置き場の側"]) == {"ファイル", "A", "B", "D"}


def test_one_byte_changes_only_that_file(tmp_path):
    rec, places, readings, scanned, side = gousei(tmp_path)
    before = block(sr.judge(rec, scanned, readings, side), "Y2")
    target = tmp_path / "genpon" / "hyou_a.xlsx"
    target.write_bytes(target.read_bytes()[:-1] + b"2")                           # 1 バイト替える
    scanned2, _ = sr.scan(places, str(tmp_path))
    after = block(sr.judge(rec, scanned2, readings, side), "Y2")
    moved = sorted(set(classes(after)) ^ set(classes(before)))
    assert moved == [("g01", "hyou_a.xlsx", "A"), ("g01", "hyou_a.xlsx", "B"),      # 名前の在る記録は A から B へ
                     ("g11", "", "C"), ("g11", "hyou_a.xlsx", "A")]                  # 名前の無い記録は当てるファイルが無くなる
    assert after["置き場の側"] == {"ファイル": 9, "A": 5, "B": 2, "D": 2}


def test_one_more_file_adds_one_d_row(tmp_path):
    rec, places, readings, scanned, side = gousei(tmp_path)
    before = block(sr.judge(rec, scanned, readings, side), "Y2")
    (tmp_path / "genpon" / "tashita.pdf").write_bytes(b"%PDF tashita")
    scanned2, _ = sr.scan(places, str(tmp_path))
    after = block(sr.judge(rec, scanned2, readings, side), "Y2")
    assert sorted(set(classes(after)) ^ set(classes(before))) == [("", "tashita.pdf", "D")]
    assert after["記録の側"] == before["記録の側"]                                   # 記録の側の分母は動かない
    assert after["置き場の側"] == {"ファイル": 10, "A": 6, "B": 1, "D": 3}


def test_tool_writes_nothing_to_the_place(tmp_path):
    mf.build_okiba(tmp_path)
    before = snapshot(tmp_path)
    d = FX / "gousei"
    r = cli("--records", str(d / "kiroku.csv"), "--places", str(d / "okiba.csv"), "--root", str(tmp_path),
            "--readings", str(d / "yomikata.csv"), "--verify")
    assert r.returncode == 3
    assert snapshot(tmp_path) == before


def test_order_does_not_matter_and_digest_is_stable(tmp_path):
    rec, _, readings, scanned, side = gousei(tmp_path)
    a = sr.judge(rec, scanned, readings, side)
    b = sr.judge(list(reversed(rec)), list(reversed(scanned)), list(reversed(readings)), side)
    assert sr.digest(a) == sr.digest(b) == sr.digest(sr.judge(rec, scanned, readings, side))


def test_verify_all_pass(tmp_path):
    rec, _, readings, scanned, side = gousei(tmp_path)
    checks = sr.verify(rec, scanned, readings, side)
    assert len(checks) == 5 and all(ok for _, ok in checks)


def test_own_source_has_no_forbidden_route():
    assert sr.own_source_calls() == []
    src = (ROOT / "seal_recount.py").read_text(encoding="utf-8")
    assert "import re\n" not in src and "json.load(" not in src


# ---------------------------------------------------------------- 崩した表
def test_kowashita_side_entries(tmp_path):
    mf.build_okiba(tmp_path)
    rec, places, readings = tables("kowashita")
    scanned, side = sr.scan(places, str(tmp_path))
    res = sr.judge(rec, scanned, readings, side)
    reasons = {}
    for s in res["別枠"]:
        reasons[s["理由"]] = reasons.get(s["理由"], 0) + 1
    assert reasons == {"出典が空": 2, "同じ記録の id が 2 行以上": 2, "記録の種類が登録に無い名前": 1,
                       "指紋の字が 16 進の字でない・64 文字を超える": 3, "置き場の道が在らない・読めない": 1,
                       "同じファイルが 2 つの置き場の登録に入る": 1}
    assert res["件数"] == {"記録": 1, "ファイル": 9, "読み方": 2, "別枠": 10}
    assert len(reasons) == 6


def test_unreadable_table_is_exit_2(tmp_path):
    d = FX / "gousei"
    r = cli("--records", str(tmp_path / "nai.csv"), "--places", str(d / "okiba.csv"), "--readings", str(d / "yomikata.csv"))
    assert r.returncode == 2
    bad = tmp_path / "yomikata.csv"
    bad.write_text("読み方のid,頭の一致で当てる,英字の大小を寄せる,名前の無い記録を全ファイルに当てる,出典\nY9,yes,いいえ,いいえ,s\n",
                   encoding="utf-8")
    mf.build_okiba(tmp_path)
    r = cli("--records", str(d / "kiroku.csv"), "--places", str(d / "okiba.csv"), "--root", str(tmp_path), "--readings", str(bad))
    assert r.returncode == 2


def test_clean_case_is_exit_0(tmp_path):
    (tmp_path / "p").mkdir()
    (tmp_path / "p" / "a.bin").write_bytes(b"a")
    word = hashlib.sha256(b"a").hexdigest()
    (tmp_path / "k.csv").write_text(",".join(sr.RECORD_COLS) + f"\nr1,k.json a,p,a.bin,{word},最後の回の入力,k.json L1\n", encoding="utf-8")
    (tmp_path / "o.csv").write_text(",".join(sr.PLACE_COLS) + "\np,p,いいえ,,t.md L1\n", encoding="utf-8")
    (tmp_path / "y.csv").write_text(",".join(sr.READING_COLS) + "\nY1,いいえ,いいえ,いいえ,私の登録\n", encoding="utf-8")
    r = cli("--records", str(tmp_path / "k.csv"), "--places", str(tmp_path / "o.csv"), "--readings", str(tmp_path / "y.csv"), "--verify")
    assert r.returncode == 0, r.stdout + r.stderr
    assert r.stdout.count(": 合う") == 5


def test_list_scan_round_trip(tmp_path):
    mf.build_okiba(tmp_path)
    d = FX / "gousei"
    r = cli("--places", str(d / "okiba.csv"), "--root", str(tmp_path), "--list-scan")
    assert r.returncode == 0
    saved = tmp_path / "hikae.csv"
    saved.write_text(r.stdout, encoding="utf-8")
    live = cli("--records", str(d / "kiroku.csv"), "--places", str(d / "okiba.csv"), "--root", str(tmp_path),
               "--readings", str(d / "yomikata.csv"), "--json")
    kept = cli("--records", str(d / "kiroku.csv"), "--scanned", str(saved), "--readings", str(d / "yomikata.csv"), "--json")
    assert json.loads(live.stdout) == json.loads(kept.stdout)


# ---------------------------------------------------------------- 出典つきの表(取り直した字は 2026-12-04 の控え)
def shutten():
    rec, _, readings = tables("shutten")
    scanned = sr.read_table(str(FX / "shutten" / "torinaoshi.csv"), sr.SCAN_COLS)
    return rec, scanned, readings, sr.judge(rec, scanned, readings)


def kind(b, name):
    return next(k for k in b["種類ごと"] if k["記録の種類"] == name)


def test_measure_table_size():
    rec, scanned, _, res = shutten()
    assert res["件数"] == {"記録": 370, "ファイル": 63, "読み方": 2, "別枠": 0}
    n = {}
    for r in rec:
        n[r["記録の種類"]] = n.get(r["記録の種類"], 0) + 1
    assert n == {"最後の回の入力": 27, "最後の回の出力": 1, "履歴": 9, "行の欄": 329, "抽出の控え": 3, "文書の字": 1}
    manifest = [r for r in rec if r["記録のid"].startswith("m-")]
    assert len(manifest) == 28
    assert sum(1 for r in manifest if r["記録のid"].startswith("m-in-")) == 6
    by_place = {}
    for r in manifest:
        if r["記録のid"].startswith("m-of-"):
            by_place[r["置き場"]] = by_place.get(r["置き場"], 0) + 1
    assert by_place == {"原本_kyoukaikenpo": 3, "原本_mhlw": 11, "原本_nenkin": 7}
    assert sum(by_place.values()) == 21
    assert len([r for r in rec if r["記録のid"] == "s-01"][0]["指紋の字"]) == 12


def test_measure_strict_reading():
    _, _, _, res = shutten()
    b = block(res, "Y1")
    assert b["記録の側"] == {"記録": 370, "当て先を持つ": 31, "当て先を持たない": 339, "A": 31, "B": 0, "C": 0}
    assert b["置き場の側"] == {"ファイル": 63, "A": 28, "B": 0, "D": 35}
    assert len(b["行"]) == 66
    manifest_rows = [x for x in b["行"] if x["記録のid"].startswith("m-")]
    assert len(manifest_rows) == 28 and all(x["区分"] == "A" for x in manifest_rows)   # 記録の側から数えた「全部同じ」
    assert b["置き場ごと"] == {
        "いちばん上": {"本数": 19, "A": 1, "B": 0, "D": 18},
        "上流のJSON": {"本数": 17, "A": 6, "B": 0, "D": 11},
        "原本_kyoukaikenpo": {"本数": 4, "A": 3, "B": 0, "D": 1},
        "原本_mhlw": {"本数": 13, "A": 11, "B": 0, "D": 2},
        "原本_nenkin": {"本数": 10, "A": 7, "B": 0, "D": 3}}
    genpon = [v for k, v in b["置き場ごと"].items() if k.startswith("原本_")]
    assert (sum(v["本数"] for v in genpon), sum(v["A"] for v in genpon), sum(v["D"] for v in genpon)) == (27, 21, 6)
    d3 = sorted(x["ファイル"] for x in b["行"] if x["区分"] == "D" and x["置き場"].startswith("原本_"))
    assert d3 == ["001726934.pdf", "extracted.json", "extracted_koyou.json", "extracted_nenkin.json",
                  "kaitei_r8_tokusetsu.html", "nenkingaku_r8.html"]
    assert [x["ファイル"] for x in b["行"] if x["区分"] == "D" and x["置き場"] == "いちばん上"].count("rules_unified.prev.json") == 1


def test_measure_loose_reading():
    _, _, _, res = shutten()
    b = block(res, "Y2")
    assert b["記録の側"] == {"記録": 370, "当て先を持つ": 370, "当て先を持たない": 0, "A": 363, "B": 0, "C": 7}
    assert b["置き場の側"] == {"ファイル": 63, "A": 29, "B": 0, "D": 34}
    assert len(b["行"]) == 407
    assert b["印"] == {sr.MARK_HEAD: 2, sr.MARK_MANY: 6}
    assert b["置き場ごと"]["いちばん上"] == {"本数": 19, "A": 2, "B": 0, "D": 17}
    h = kind(b, "履歴")
    assert (h["記録"], h["字の通り"], h["A"], h["C"], h["行"], h["当たったファイルの本数"]) == (9, 5, 2, 7, 11, 2)
    assert sorted(x["記録のid"] for x in b["行"] if x["区分"] == "C") == ["h-01", "h-02", "h-05", "h-06", "h-07", "h-08", "h-09"]
    assert len({x["記録の字"] for x in b["行"] if x["区分"] == "C"}) == 4               # 当てるファイルの無い字は 4 通り
    g = kind(b, "行の欄")
    assert (g["記録"], g["字の通り"], g["A"], g["行"], g["当たったファイルの本数"]) == (329, 3, 329, 329, 3)
    per_xlsx = {}
    for x in b["行"]:
        if x["記録の種類"] == "行の欄":
            per_xlsx[x["ファイル"]] = per_xlsx.get(x["ファイル"], 0) + 1
    assert per_xlsx == {"r6ippan3.xlsx": 94, "r7ippan3.xlsx": 94, "r8ippan3.xlsx": 141}
    s = [x for x in b["行"] if x["記録のid"] == "s-01"]
    assert [(x["ファイル"], x["印"]) for x in s] == [("rules_unified.json", [sr.MARK_HEAD, sr.MARK_MANY]),
                                                  ("rules_unified.prev.json", [sr.MARK_HEAD, sr.MARK_MANY])]
    out = {x["ファイル"]: x["取り直した字"] for x in b["行"] if x["ファイル"].startswith("rules_unified")}
    assert out["rules_unified.json"] == out["rules_unified.prev.json"]              # 前回の控えは本番と同じ字


def test_measure_cli_on_saved_scan():
    d = FX / "shutten"
    r = cli("--records", str(d / "kiroku.csv"), "--scanned", str(d / "torinaoshi.csv"), "--readings", str(d / "yomikata.csv"), "--verify")
    assert r.returncode == 3
    assert r.stdout.count(": 合う") == 5
    assert "■ 使った記録 370 / 取り直したファイル 63 / 読み方 2" in r.stdout
    assert "sha256 15fe5e5314a06d4088f38e5ce7a72c64dbd5efdd341dca775ccd25f0be356f06" in r.stdout


@pytest.mark.skipif(not (LOCAL / "sharoushi-rules" / "manifest.json").exists(), reason="手元に置き場が無い(公開の側では控えで通す)")
def test_local_recount_equals_saved_scan():
    """手元の置き場をいま取り直して、控えと 1 字も違わないことを見る(読むだけ)。記録の表も欄から起こし直して比べる。"""
    rec, places, _ = tables("shutten")
    scanned, side = sr.scan(places, str(LOCAL))
    saved = sr.read_table(str(FX / "shutten" / "torinaoshi.csv"), sr.SCAN_COLS)
    assert side == [] and scanned == saved
    again, n_rows, n_lines = mf.shutten_records(LOCAL)
    assert [dict(zip(sr.RECORD_COLS, r)) for r in again] == rec
    assert (n_rows, n_lines) == (1681, 11)
    assert n_rows - sum(1 for r in rec if r["記録の種類"] == "行の欄") == 1352
