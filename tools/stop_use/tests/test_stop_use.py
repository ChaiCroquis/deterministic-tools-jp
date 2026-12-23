"""stop_use の試験。合成のソース 4 本と合成の 4 表だけを使う(実在の記録は入っていない)。

記事に載せる測定値は、ここで `assert 変数 == 値` として固定している。値が変われば記事も変える。
"""
from __future__ import annotations

import ast
import hashlib
import json
import random
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
FX = ROOT / "fixtures"
sys.path.insert(0, str(ROOT))
import stop_use as SU  # noqa: E402

A, B, C, D = SU.CATS
KW = {"min_const": 6, "failed_status": "failed", "cut": 40}
SRC = ["kumitate.py", "shirabe.py", "nagashi.py", "okiba.py"]


def load():
    return (SU.read_stmts(FX / "stmts.csv"), SU.read_runs(FX / "runs.csv"),
            SU.read_stages(FX / "stages.csv"), SU.read_hides(FX / "hides.csv"))


def run(**over):
    return SU.tie(*load(), **{**KW, **over})


def cats(res):
    return [res["区分ごとの本数"][c] for c in SU.CATS]


def by_key(res):
    return {(o["file"], o["line"]): o for o in res["文"]}


def test_measure_scan_節だけを拾う():
    rows = SU.scan_files([FX / "src" / n for n in SRC])
    n_assert = sum(1 for r in rows if r["kind"] == "assert")
    n_raise = sum(1 for r in rows if r["kind"] == "raise")
    assert (len(rows), n_assert, n_raise) == (14, 9, 5)
    k = {(r["file"], r["line"]): r for r in rows}
    # 1 行に print(...); assert ... と並んでいても assert の節だけ
    assert k[("kumitate.py", "6")]["text"] == "assert len(rows) < 1000"
    # 3 行にまたがる文は改行ごと 1 本
    assert k[("kumitate.py", "17")]["text"].count("\n") == 2
    # f 文字列は定数の部分だけ
    assert k[("shirabe.py", "2")]["consts"] == ["不一致が ", " 件在る"]
    assert k[("nagashi.py", "3")]["consts"] == [" の段で止まった:"]
    # 囲んでいる関数の名前(入れ子はいちばん内側、無ければ <module>)
    assert k[("okiba.py", "7")]["func"] == "naka"
    assert k[("okiba.py", "15")]["func"] == "<module>"
    # import も実行もしていない(ソースの 1 行目は、走らせれば必ず落ちる 1 / 0)
    assert (FX / "src" / "kumitate.py").read_text(encoding="utf-8").startswith("1 / 0")
    assert "kumitate" not in sys.modules
    print(f"\n[measure] scan: 合成のソース 4 本から止める文 {len(rows)} 本(assert {n_assert} / raise {n_raise})。"
          "1 行に 2 つの文が並ぶ行は assert の節だけ、3 行にまたがる文は 1 本、f 文字列は定数の部分だけ")


def test_measure_区分と別枠():
    stmts, runs, stages, hides = load()
    res = run()
    assert (len(stmts), len(runs), len(stages), len(hides)) == (18, 14, 3, 3)
    assert cats(res) == [3, 3, 2, 5]
    assert res["別枠に回った文"] == 5
    assert sum(cats(res)) + res["別枠に回った文"] == len(stmts) == 18
    assert res["記録に跡の在る文"] == "8/13"
    assert [res["種類 × 区分"]["assert"][c] for c in SU.CATS] == [3, 3, 0, 3]
    assert [res["種類 × 区分"]["raise"][c] for c in SU.CATS] == [0, 0, 2, 2]
    box = [res["別枠"][b]["件数"] for b in SU.BOXES]
    assert box == [2, 2, 2, 1, 1, 1]
    assert all(c["ok"] for c in res["検算"].values())
    assert res["検算"]["回ごとの当たった文の延べ本数 = 文ごとの当たった回の延べ数"]["式"] == "11 = 11"
    print(f"\n[measure] stmts / runs / stages / hides: 止める文 18 行 / 回 14 行 / 段の登録 3 行 / 伏せる字の登録 3 行")
    print(f"[measure] 区分は (A) 3 / (B) 3 / (C) 2 / (D) 5(合計 13 本)、別枠に回った文は 5 本。"
          "合計 18 = 止める文の表の行数。記録に跡の在る文は 8/13")
    print(f"[measure] 種類ごと: assert は (A) 3 / (B) 3 / (C) 0 / (D) 3、raise は (A) 0 / (B) 0 / (C) 2 / (D) 2")
    print(f"[measure] 別枠 6 枠の件数は {box}(出典が空 / 同じ回 id / 同じ文 / 文の字が空 / 伏せる字と重なる / 切り詰めの長さちょうど)")


def test_measure_補助の印():
    res = run()
    k = by_key(res)
    marks = [res["印ごとの本数"][m] for m in SU.MARKS]
    assert marks == [1, 2, 1, 3]
    # 記録の行番号 9、いまの行番号 12。区分は字とファイル名で付いていて、行番号は使っていない
    o = k[("kumitate.py", "12")]
    assert o["区分"] == A and o["記録の行番号"] == {"R02": ["9"]} and SU.MARKS[0] in o["印"]
    # 同じ字の頭を持つ文 2 本: 長い方の文が記録に在る回(R03)では、短い方の字も部分一致で当たる
    assert o["字で当たった回"] == ["R02", "R03"] and o["ファイル名でも当たった回"] == ["R02"]
    p = k[("shirabe.py", "2")]
    assert p["字で当たった回"] == ["R03"] and SU.MARKS[1] in p["印"] and SU.MARKS[1] in o["印"]
    # 通った回の出力に文の字が出ている
    q = k[("nagashi.py", "9")]
    assert q["区分"] == B and q["字で当たった回"] == ["R05"] and q["印"] == [SU.MARKS[2]]
    print(f"\n[measure] 補助の印は 行番号が別 1 / 同じ回の同じ字が 2 本以上に当たる 2 / 状態が失敗でない 1 / "
          "段の登録が無い 3")


def test_measure_行番号では結ばない():
    stmts, runs, stages, hides = load()
    base = SU.tie(stmts, runs, stages, hides, **KW)
    moved = [{**s, "line": str(int(s["line"]) + 100)} for s in stmts]
    res = SU.tie(moved, runs, stages, hides, **KW)
    same = sum(1 for x, y in zip(base["文"], res["文"]) if x["区分"] == y["区分"])
    assert (same, len(base["文"])) == (13, 13)
    assert res["印ごとの本数"][SU.MARKS[0]] == 3
    print(f"\n[measure] 止める文の表の行番号を全部 100 ずらしても、区分が同じだった文は {same}/13。"
          "変わったのは「行番号が別」の印だけ(1 → 3)")


def test_measure_状態の字は区分に使わない():
    stmts, runs, stages, hides = load()
    base = SU.tie(stmts, runs, stages, hides, **KW)
    allfail = [{**r, "status": "failed"} for r in runs]
    res = SU.tie(stmts, allfail, stages, hides, **KW)
    same = sum(1 for x, y in zip(base["文"], res["文"]) if x["区分"] == y["区分"])
    assert same == 13 and res["印ごとの本数"][SU.MARKS[2]] == 0
    print(f"\n[measure] 状態の字を 14 行すべて failed に替えても、区分が同じだった文は {same}/13"
          "(状態の字は印にだけ使う)")


def test_measure_文字列定数の下限():
    got = {n: cats(run(min_const=n)) for n in (4, 6, 10, 13)}
    assert got == {4: [3, 3, 3, 4], 6: [3, 3, 2, 5], 10: [3, 3, 1, 6], 13: [3, 3, 0, 7]}
    print(f"\n[measure] 文字列定数の下限を 4 / 6 / 10 / 13 字にすると、(C) は 3 / 2 / 1 / 0 本、"
          "(D) は 4 / 5 / 6 / 7 本。(A)(B) は 4 通りとも 3 本ずつで変わらない")
    try:
        SU.tie(*load(), min_const=0, failed_status="failed")
        raise AssertionError("下限 0 を受け取った")
    except ValueError:
        pass


def test_measure_字を寄せない():
    stmts, runs, stages, hides = load()
    near = ["assert  bad == 0", "ASSERT bad == 0", "assert bad==0", "assert　bad == 0", "assert bad == ０",
            "assert bad\t== 0", "Assert bad == 0"]
    extra = [{"run_id": f"N{i}", "status": "failed", "error": "    " + t, "source": "合成"} for i, t in enumerate(near)]
    res = SU.tie(stmts, extra, stages, hides, **KW)
    hit = sum(r["当たった文の本数"] for r in res["回"])
    assert (hit, len(near)) == (0, 7)
    print(f"\n[measure] 文の字に似ているが字が違う {len(near)} 通り(空白の数・大文字・全角の空白と数字・タブ)は、"
          f"当たった文が {hit} 本")


def test_measure_伏せる行():
    stmts, runs, stages, hides = load()
    res = run()
    files = SU.render(res)
    hidden = sum(r["伏せた行の本数"] for r in res["回"])
    assert hidden == 6
    secrets = ["gousei_no_okiba", "sagyou", "betsu_no_namae", "himitsu", "in awaseru", "in kensa"]
    found = sum(1 for s in secrets for body in files.values() if s in body)
    assert (found, len(secrets)) == (0, 6)
    # 伏せた行の中に文の字が在っても当てない。登録を空にすると当たる
    one = [{"run_id": "H1", "status": "failed", "error": "gousei_no_okiba の控え: assert k", "source": "合成"}]
    with_hide = by_key(SU.tie(stmts, one, stages, hides, **KW))[("okiba.py", "7")]["区分"]
    no_hide = by_key(SU.tie(stmts, one, stages, [], **KW))[("okiba.py", "7")]["区分"]
    assert (with_hide, no_hide) == (D, B)
    # ファイル名の末尾と line の数だけは別に取り出す
    assert SU.file_line('  File "C:\\x\\y\\kumitate.py", line 9, in awaseru') == ("kumitate.py", "9")
    assert SU.file_line('  File "/a/b/c.py", line 12') == ("c.py", "12")
    assert SU.file_line("File names are listed below") is None
    unmatched = sum(r["どの文にも当たらなかった File の行の本数"] for r in res["回"])
    assert unmatched == 2
    print(f"\n[measure] 伏せた行は {hidden} 行。伏せた行に在った字 {len(secrets)} 通りは出力 4 ファイルのどこにも無い"
          f"({found}/{len(secrets)})。伏せた行の中の文の字は当てず、登録を空にすると当たる。"
          f"どの文にも当たらなかった File の行は {unmatched} 行")


def test_measure_回ごとの表と切り詰め():
    res = run()
    rows = {r["run_id"]: r for r in res["回"]}
    assert len(res["回"]) == 11
    empty = sum(1 for r in res["回"] if r["エラーの字の行数"] == 0)
    assert empty == 2 and all(rows[i]["当たった文の本数"] == 0 for i in ("R01", "R12"))
    # 切り詰めの長さちょうどの回は印として出すだけで、当てからは外さない
    assert res["別枠"][SU.BOXES[5]]["行"] == [{"表": "回の台帳", "行": "R11"}]
    assert rows["R11"]["当たった文の本数"] == 1
    assert rows["R03"]["当たった文の本数"] == 3
    print(f"\n[measure] 回ごとの表は {len(res['回'])} 行(別枠の 3 行を除く)。エラーの字が空の回 {empty} 回も行として残る。"
          "切り詰めの長さちょうどの 1 回は印を出すだけで、当てからは外さない")


def test_measure_verify_と指紋():
    stmts, runs, stages, hides = load()
    v = SU.verify(stmts, runs, stages, hides, **KW)
    assert v["ok"] and len(v["確かめたこと"]) == 5 and all(v["確かめたこと"].values())
    base = SU.tie(stmts, runs, stages, hides, **KW)
    sha = SU.sha_of(SU.render(base))
    assert sha == SU.sha_of(SU.render(SU.tie(stmts, runs, stages, hides, **KW)))
    rng = random.Random(20261217)
    same = 0
    for _ in range(5):
        sh = stmts[:]
        rng.shuffle(sh)
        r = SU.tie(sh, runs, stages, hides, **KW)
        same += r["区分ごとの本数"] == base["区分ごとの本数"] and r["種類 × 区分"] == base["種類 × 区分"]
    assert same == 5
    rev = SU.tie(stmts, list(reversed(runs)), stages, hides, **KW)
    assert [o["区分"] for o in rev["文"]] == [o["区分"] for o in base["文"]]
    assert sha["kekka.json"][:12] == SHA12
    print(f"\n[measure] verify: 5 つとも通る。2 回走らせて出力 4 ファイルの sha256 は同じ"
          f"(kekka.json の先頭 12 桁 {sha['kekka.json'][:12]})。止める文の表の行順を 5 通りに並べ替えても"
          f"区分ごとの本数は同じ({same}/5)")


SHA12 = "8b402803803b"


def test_measure_CLI():
    py = [sys.executable, "-X", "utf8", str(ROOT / "stop_use.py")]
    ins = [FX / n for n in ("stmts.csv", "runs.csv", "stages.csv", "hides.csv")]
    before = [hashlib.sha256(p.read_bytes()).hexdigest() for p in ins]
    tail = ["--min-const", "6", "--failed-status", "failed", "--cut", "40"]
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        c_scan = subprocess.run(py + ["scan"] + [str(FX / "src" / n) for n in SRC] + ["-o", str(Path(d) / "s.csv")],
                                capture_output=True).returncode
        c_tie = subprocess.run(py + ["tie"] + [str(p) for p in ins] + tail + ["--out", d], capture_output=True).returncode
        c_ver = subprocess.run(py + ["verify"] + [str(p) for p in ins] + tail, capture_output=True).returncode
        bad = Path(d) / "bad.csv"
        bad.write_text("a,b\n1,2\n", encoding="utf-8")
        c_bad = subprocess.run(py + ["tie", str(bad)] + [str(p) for p in ins[1:]] + tail, capture_output=True).returncode
        c_nomin = subprocess.run(py + ["tie"] + [str(p) for p in ins] + ["--failed-status", "failed"],
                                 capture_output=True).returncode
        outs = sorted(p.name for p in Path(d).iterdir() if p.name not in ("s.csv", "bad.csv"))
        scanned = SU.read_stmts(Path(d) / "s.csv")
    assert (c_scan, c_tie, c_ver, c_bad, c_nomin) == (0, 0, 0, 2, 2)
    assert outs == ["bun.csv", "hyou.csv", "kai.csv", "kekka.json"] and len(scanned) == 14
    assert before == [hashlib.sha256(p.read_bytes()).hexdigest() for p in ins]
    print("\n[measure] コマンドの終了コードは scan 0 / tie 0 / verify 0 / 見出しが違う表 2 / 下限を渡さない 2。"
          "走らせる前後で入力 4 ファイルの sha256 は同じ。出力は 4 ファイル")


def test_measure_jsonl_を回の台帳として読む(tmp_path):
    p = tmp_path / "rireki.jsonl"
    p.write_text('{"status": "ok", "error": null}\n{"status": "failed", "error": "    assert k\\nAssertionError"}\n'
                 '{"status": "ok", "error": null}\n', encoding="utf-8")
    runs = SU.read_runs(p, "合成の履歴")
    assert [r["run_id"] for r in runs] == ["L1", "L2", "L3"] and runs[0]["error"] == ""
    assert runs[1]["source"] == "合成の履歴 L2"
    stmts, _, stages, hides = load()
    res = SU.tie(stmts, runs, stages, hides, **KW)
    assert by_key(res)[("okiba.py", "7")]["字で当たった回"] == ["L2"]
    print("\n[measure] 1 行 1 回の JSON 3 行を回の台帳として読むと、回 id は L1〜L3、エラーの欄が null の回は空の字になる")


def test_measure_部品が持っていないもの():
    tree = ast.parse((ROOT / "stop_use.py").read_text(encoding="utf-8"))
    mods = sorted({a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
                  | {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module != "__future__"})
    assert mods == ["argparse", "ast", "csv", "hashlib", "io", "json", "pathlib", "sys"]
    calls = {n.func.id for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
    banned = {"eval", "exec", "compile", "float", "round", "__import__", "open_url"}
    assert calls & banned == set()
    floats = [n for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, float)]
    assert floats == []
    res = run()
    keys = set(res.keys()) | {k for o in res["文"] for k in o}
    assert not any(w in k for k in keys for w in ("不要", "理由", "原因", "優先", "点数", "網羅"))
    assert len(res["持たない経路"]) == 6
    print(f"\n[measure] 部品が import している module は {len(mods)} 個で、eval / exec / compile / float / round / "
          "正規表現 / 現在時刻 / 通信 の呼び出しと小数の定数は 0 件。出力に不要・理由・優先の欄は無く、"
          f"「持たない経路」は {len(res['持たない経路'])} 行")


def test_fixture_は作り直しても同じ():
    names = ["stmts.csv", "runs.csv", "stages.csv", "hides.csv"] + [f"src/{n}" for n in SRC]
    before = [hashlib.sha256((FX / n).read_bytes()).hexdigest() for n in names]
    rc = subprocess.run([sys.executable, "-X", "utf8", str(FX / "make_fixtures.py")], capture_output=True).returncode
    assert rc == 0
    assert before == [hashlib.sha256((FX / n).read_bytes()).hexdigest() for n in names]
    assert json.loads(json.dumps(SU.read_stmts(FX / "stmts.csv")))[0]["consts"] == ["行が無い"]
