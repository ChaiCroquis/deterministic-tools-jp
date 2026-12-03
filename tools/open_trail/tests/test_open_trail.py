"""open_trail の試験。記事に載せる件数は、ここで == で固定する(値が変われば記事も変える)。"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import open_trail as ot  # noqa: E402

FX = ROOT / "fixtures"
PROD = "rules_unified.json"


def load(folder: str):
    d = FX / folder
    return (ot.read_table(str(d / "kisai.csv"), ot.NOTE_COLS), ot.read_table(str(d / "hen.csv"), ot.EDGE_COLS),
            ot.read_table(str(d / "iriguchi.csv"), ot.ENTRY_COLS))


def layer(res, eid):
    return next(l for l in res["層"] if l["入口"] == eid)


def rows_of(res, eid, **kw):
    return [r for r in res["行"] if r["入口"] == eid and all(r[k] == v for k, v in kw.items())]


def cli(folder: str, *extra: str):
    d = FX / folder
    return subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "open_trail.py"), "--notes", str(d / "kisai.csv"),
                           "--edges", str(d / "hen.csv"), "--entries", str(d / "iriguchi.csv"), *extra],
                          capture_output=True, text=True, encoding="utf-8")


# ---------------------------------------------------------------- 合成の表
def test_gousei_classes():
    res = ot.judge(*load("gousei"))
    assert res["件数"] == {"記載": 5, "辺": 14, "入口": 4, "行": 16, "別枠": 1}
    assert layer(res, "G1")["区分"] == {"A": 1, "B": 0, "C": 1, "D": 0}
    assert layer(res, "G2")["区分"] == {"A": 0, "B": 1, "C": 2, "D": 2}
    assert layer(res, "G3")["区分"] == {"A": 1, "B": 1, "C": 1, "D": 3}
    assert layer(res, "G4")["区分"] == {"A": 0, "B": 0, "C": 2, "D": 1}


def test_gousei_note_scoped_to_entry():
    res = ot.judge(*load("gousei"))
    assert rows_of(res, "G1", ファイル="daicho.json")[0]["記載"] == ["k1", "k2", "k5"]   # k5 は G1 にだけ当たる
    assert rows_of(res, "G3", ファイル="daicho.json", 区分="A")[0]["記載"] == ["k1", "k2"]


def test_gousei_marks_and_conditions():
    res = ot.judge(*load("gousei"))
    r = rows_of(res, "G2", ファイル="uketori.csv")[0]
    assert r["区分"] == "B" and r["印"] == [ot.MARK_WRITE] and r["深さ"] == 2
    assert r["条件"] == ["環境変数 KAKISAKI が無ければ kari.json を入れる"]           # 条件は評価せず、字のまま運ぶ
    r = rows_of(res, "G2", 辺の種類=ot.NAME_ONLY)[0]
    assert r["区分"] == "D" and r["印"] == [ot.MARK_NAME] and r["ファイル"] == "daicho.json"
    assert rows_of(res, "G1", 区分="A")[0]["印"] == []
    assert [r["ファイル"] for r in rows_of(res, "G4", 区分="C")] == ["daicho.json", "furui.json"]


def test_gousei_loop_stops_after_one_turn():
    res = ot.judge(*load("gousei"))
    loops = [s for s in res["別枠"] if s["理由"] == "辺が輪になる"]
    assert len(loops) == 1 and loops[0]["id"] == "g12"
    assert loops[0]["補足"] == "入口 G3: kousin.py → mawaru_a.py → mawaru_b.py → mawaru_a.py"
    r = rows_of(res, "G3", ファイル="uketori.csv")[0]            # 輪の手前の道は出る
    assert r["辺の列"] == ["g10", "g11", "g13"] and r["深さ"] == 3


def test_gousei_file_summary():
    res = ot.judge(*load("gousei"))
    f = {x["ファイル"]: x for x in res["ファイル"]}
    assert f["daicho.json"]["読む入口"] == ["G1", "G3"] and f["daicho.json"]["移す・写す入口"] == ["G3"]
    assert f["daicho.json"]["読む辺が届かない入口"] == ["G2", "G4"] and f["daicho.json"]["守ると書いた記載"] == ["k2"]
    assert f["kiroku.log"]["書く入口"] == ["G3", "G4"] and f["kiroku.log"]["読む道の数"] == 0


# ---------------------------------------------------------------- 崩した表
def test_kowashita_side_table():
    res = ot.judge(*load("kowashita"))
    reasons = sorted(s["理由"] for s in res["別枠"])
    assert reasons == ["入口の起点が辺の表に出ない", "出典が空", "出典が空", "出典が空", "同じ辺の id が 2 行以上",
                       "種類が登録に無い名前", "種類が登録に無い名前", "辺が輪になる"]
    assert res["件数"] == {"記載": 1, "辺": 3, "入口": 1, "行": 1, "別枠": 8}
    assert [(r["区分"], r["ファイル"]) for r in res["行"]] == [("A", "daicho.json")]   # h3 は 2 行とも使わない


def test_entry_zero():
    res = ot.judge(*load("kowashita_iriguchi0"))
    assert res["行"] == [] and res["件数"]["別枠"] == 7
    assert sum(1 for s in res["別枠"] if s["理由"] == "入口が 0") == 1


# ---------------------------------------------------------------- 検算
def test_verify_all_tables():
    for folder in ("gousei", "kowashita", "kowashita_iriguchi0", "shutten"):
        checks = ot.verify(*load(folder))
        assert len(checks) == 5 and all(ok for _, ok in checks), (folder, checks)


def test_cut_one_edge_removes_only_its_trails():
    notes, edges, entries = load("gousei")
    base = ot.judge(notes, edges, entries)
    less = ot.judge(notes, [e for e in edges if e["辺のid"] != "g02"], entries)
    keep = [r for r in base["行"] if r["入口"] != "G2"]
    assert [r for r in less["行"] if r["入口"] != "G2"] == keep
    assert [r for r in less["行"] if r["入口"] == "G2"] == []                    # g02 を通る道は全部消える
    assert [s["id"] for s in less["別枠"] if s["理由"] == "入口の起点が辺の表に出ない"] == ["G2"]   # 起点が表から消えた入口は別枠へ
    less2 = ot.judge(notes, [e for e in edges if e["辺のid"] != "g03"], entries)
    assert [r["辺の列"] for r in less2["行"] if r["入口"] == "G2" and r["辺の列"]] == [["g02", "g05"], ["g02", "g04"]]


def test_no_forbidden_route_in_own_source():
    assert ot.own_source_calls() == []
    src = (ROOT / "open_trail.py").read_text(encoding="utf-8")
    assert "import os" not in src and "import datetime" not in src


def test_own_source_check_detects(tmp_path):
    bad = tmp_path / "bad.py"
    bad.write_text("import os\nimport subprocess\nx = os.environ.get('A')\ny = eval('1')\n", encoding="utf-8")
    assert ot.own_source_calls(str(bad)) == ["environ", "eval", "os", "subprocess"]


def test_cli_exit_codes(tmp_path):
    assert cli("gousei", "--verify").returncode == 3
    assert cli("shutten", "--verify").returncode == 3
    d = tmp_path / "clean"
    d.mkdir()
    (d / "kisai.csv").write_text("記載のid,文書,入口,ファイル,記載の種類,記載,出典\nk1,a.md,,d.json,読み先,d.json を読む,a.md L1\n", encoding="utf-8")
    (d / "hen.csv").write_text("辺のid,上,下,辺の種類,条件,出典\ne1,a.py,d.json,読むために開く,,a.py L3\n", encoding="utf-8")
    (d / "iriguchi.csv").write_text("入口のid,起点,呼び方,出典\nE1,a.py,python a.py,a.md L2\n", encoding="utf-8")
    run = lambda *a: subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "open_trail.py"), *a],  # noqa: E731
                                    capture_output=True, text=True, encoding="utf-8")
    args = ["--notes", str(d / "kisai.csv"), "--edges", str(d / "hen.csv"), "--entries", str(d / "iriguchi.csv")]
    assert run(*args, "--verify").returncode == 0
    (d / "hen.csv").write_text("辺のid,上,下\ne1,a.py,d.json\n", encoding="utf-8")
    assert run(*args).returncode == 2
    assert run("--notes", str(d / "nai.csv"), "--edges", str(d / "hen.csv"), "--entries", str(d / "iriguchi.csv")).returncode == 2


def test_strings_are_carried_verbatim():
    notes, edges, entries = load("gousei")
    edges = [dict(e) for e in edges]
    edges[0]["下"] = "Daicho.JSON "            # 大文字小文字も後ろの空白も寄せない = 別の節点になる
    res = ot.judge(notes, edges, entries)
    r = rows_of(res, "G1", 辺の種類=ot.READ)[0]
    assert r["ファイル"] == "Daicho.JSON " and r["区分"] == "B"
    assert rows_of(res, "G1", 区分="C")[0]["ファイル"] == "daicho.json"


# ---------------------------------------------------------------- 出典つきの表(記事の数字)
def test_measure_table_size():
    res = ot.judge(*load("shutten"))
    assert res["件数"] == {"記載": 22, "辺": 72, "入口": 4, "行": 94, "別枠": 0}
    assert len(res["ファイル"]) == 18


def test_measure_cli_entry():
    res = ot.judge(*load("shutten"))
    n1 = layer(res, "N1")
    assert n1["行"] == 18 and n1["区分"] == {"A": 0, "B": 12, "C": 3, "D": 3}
    assert n1["途中で書く"] == 9 and n1["名前だけで終わる"] == 2
    reads = rows_of(res, "N1", 辺の種類=ot.READ)
    assert len(reads) == 12 and len({r["ファイル"] for r in reads}) == 11
    via_unify = [r for r in reads if r["深さ"] == 2]
    assert len(via_unify) == 9
    assert sum(1 for r in via_unify if r["ファイル"].startswith("jp-payroll-mcp/src/data/")) == 6
    assert sum(1 for r in via_unify if r["ファイル"].startswith("sources/")) == 3
    assert len([r for r in reads if r["深さ"] == 1]) == 3                          # status の分岐の中の 3 行
    assert rows_of(res, "N1", ファイル=PROD, 辺の種類=ot.READ) == []               # 本番を読むために開く辺は 0
    assert [r["ファイル"] for r in rows_of(res, "N1", 辺の種類=ot.WRITE)] == ["rules_unified.cli-tmp.json"]
    assert [r["ファイル"] for r in rows_of(res, "N1", 区分="C")] == ["formulas.json", PROD, "rules_unified.prev.json"]
    assert sorted(r["ファイル"] for r in rows_of(res, "N1", 辺の種類=ot.NAME_ONLY)) == ["jp-payroll-mcp/test/official-fixture.json", PROD]


def test_measure_pipeline_entry():
    res = ot.judge(*load("shutten"))
    n2 = layer(res, "N2")
    assert n2["行"] == 47 and n2["区分"] == {"A": 29, "B": 1, "C": 2, "D": 15}
    assert n2["深さごとの行"] == {"1": 17, "2": 17, "3": 11, "道なし": 2}
    prod_reads = rows_of(res, "N2", ファイル=PROD, 辺の種類=ot.READ)
    assert [r["最後の辺"] for r in prod_reads] == ["p14", "p15", "p19", "p20"]      # pipeline.py L118・L135・L137・L138
    assert [r["ファイル"] for r in rows_of(res, "N2", 区分="B")] == ["rules_unified.stage.json"]
    assert [r["ファイル"] for r in rows_of(res, "N2", 区分="C")] == ["formulas.json", "rules_unified.prev.json"]
    stage_writes = rows_of(res, "N2", ファイル="rules_unified.stage.json", 辺の種類=ot.WRITE)
    assert [r["辺の列"] for r in stage_writes] == [["p11", "us09"], ["p12", "fs02", "us09"]]   # 子の unify と、子の formulas が取り込む unify


def test_measure_solo_entries_and_files():
    res = ot.judge(*load("shutten"))
    assert layer(res, "N3")["行"] == 13 and layer(res, "N3")["区分"] == {"A": 0, "B": 9, "C": 2, "D": 2}
    assert layer(res, "N4")["行"] == 16 and layer(res, "N4")["区分"] == {"A": 0, "B": 9, "C": 2, "D": 5}
    f = {x["ファイル"]: x for x in res["ファイル"]}
    p = f[PROD]
    assert p["読む道の数"] == 4 and p["読む入口"] == ["N2"]
    assert p["書く入口"] == ["N3", "N4"] and p["移す・写す入口"] == ["N2"]
    assert p["読む辺が届かない入口"] == ["N1", "N3", "N4"] and p["守ると書いた記載"] == ["K01", "K02"]
    assert f["rules_unified.prev.json"]["読む道の数"] == 0 and f["rules_unified.prev.json"]["読む辺が届かない入口"] == ["N1", "N2", "N3", "N4"]
    assert f["formulas.json"]["読む道の数"] == 0 and f["formulas.json"]["書く入口"] == ["N2", "N4"]
    assert f["rules_unified.cli-tmp.json"]["書く入口"] == ["N1"] and f["rules_unified.cli-tmp.json"]["読む道の数"] == 0
    all4 = [x["ファイル"] for x in res["ファイル"] if x["読む入口"] == ["N1", "N2", "N3", "N4"]]
    assert len(all4) == 9                                                          # 上流 6 + 抽出済み 3
    assert sum(1 for r in res["行"] if r["区分"] == "A") == 29
    assert sum(1 for r in res["行"] if r["区分"] == "B") == 31
    assert sum(1 for r in res["行"] if r["区分"] == "C") == 9
    assert sum(1 for r in res["行"] if r["区分"] == "D") == 25


def test_measure_digest_is_stable():
    res = ot.judge(*load("shutten"))
    assert ot.digest(res) == "23e73b09b5a6bd244e134ebcda1c93ab2a0d1bb0d05e3cdd6ed17ffd69850c16"
