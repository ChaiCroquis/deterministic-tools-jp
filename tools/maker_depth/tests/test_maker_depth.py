"""maker_depth の試験。合成の表で区分・補助の印・別枠を踏み、手元の数表から写した表で記事に載せる数を固定する。"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import maker_depth as M  # noqa: E402

FX = ROOT / "fixtures"


def load(name: str, touroku: str = "touroku.csv"):
    d = FX / name
    return (M.read_csv(str(d / "gyou.csv"), M.H_GYOU), M.read_csv(str(d / "daichou.csv"), M.H_DAICHOU),
            M.read_csv(str(d / "ichiran.csv"), M.H_ICHIRAN), M.read_csv(str(d / touroku), M.H_TOUROKU))


def args(name: str, touroku: str = "touroku.csv") -> list[str]:
    d = FX / name
    return ["--gyou", str(d / "gyou.csv"), "--daichou", str(d / "daichou.csv"), "--ichiran", str(d / "ichiran.csv"),
            "--touroku", str(d / touroku)]


@pytest.fixture(scope="module")
def gousei():
    return M.kudaru(*load("gousei"))


@pytest.fixture(scope="module")
def kowashita():
    return M.kudaru(*load("kowashita"))


@pytest.fixture(scope="module")
def ji():
    return M.kudaru(*load("shutten", "touroku_ji.csv"))


@pytest.fixture(scope="module")
def kakko():
    return M.kudaru(*load("shutten", "touroku_kakko.csv"))


# ---- 合成 ----

def test_合成_区分5つがどれも出る(gousei):
    assert gousei["区分の行の数"] == {M.K1: 22, M.K2: 7, M.K3: 6, M.K4: 4, M.K5: 7}
    assert gousei["区分の rule の数"] == {M.K1: 4, M.K2: 1, M.K3: 2, M.K4: 1, M.K5: 3}
    assert gousei["行の数の合計"] == 46
    assert gousei["rule の数"] == 10


def test_合成_補助の印4つがどれも出る(gousei):
    assert gousei["補助の印の数"] == {M.F_FUTATSU: 2, M.F_RYOUHOU: 1, M.F_DAICHOU: 1, M.F_DOKONIMO: 2}
    assert gousei["台帳にだけ在る字"] == [{"作り手の字": "tools/fetch-holiday.py", "記録の名前": "holiday"}]


def test_合成_括弧の注記付きの字は字のままでは当たらない(gousei):
    g = [x for x in gousei["行"] if x["rule"] == "区分表"][0]
    assert g["区分"] == M.K5 and g["理由"] == M.R_NOREG
    g = [x for x in gousei["行"] if x["rule"] == "地域表"][0]
    assert g["区分"] == M.K5 and g["理由"] == M.R_NOPATH


def test_合成_登録表に1行足すと区分5の行が移る():
    g, d, i, t = load("gousei")
    t2 = t + [{"字": "tools/fetch-area.py(注記あり)", "種類": "ファイル", "置き場": "上流", "パス": "tools/fetch-area.py",
               "理由": "括弧の前までをパスと読む", "出典": "合成"}]
    res = M.kudaru(g, d, i, t2)
    assert res["区分の行の数"][M.K5] == 5
    assert res["区分の行の数"][M.K2] == 9
    t3 = t + [{"字": "old_maker.py", "種類": "手入力", "置き場": "", "パス": "", "理由": "試験", "出典": "合成"}]
    assert M.kudaru(g, d, i, t3)["区分の行の数"][M.K3] == 8


def test_合成_空の字は登録なしで区分4(gousei):
    g = [x for x in gousei["行"] if x["rule"] == "祝日表"][0]
    assert g["区分"] == M.K4 and g["作り手の字"] == ""


# ---- 壊した表 ----

def test_壊した表_別枠6つが1件以上ずつ(kowashita):
    assert all(v >= 1 for v in kowashita["別枠の数"].values())
    assert kowashita["別枠の数"] == {M.B_SHUTTEN: 4, M.B_NIJUU: 2, M.B_SEISUU: 1, M.B_TOUROKU2: 2,
                                    M.B_SHURUI: 1, M.B_PATH2: 2}
    assert kowashita["別枠に回った行の行の数"] == 5
    assert kowashita["行の数の合計"] == 51
    assert kowashita["区分の行の数"] == {M.K1: 22, M.K2: 7, M.K3: 6, M.K4: 4, M.K5: 7}


def test_壊した表_検算は合う():
    assert all(ok for _, ok in M.kenzan(*load("kowashita")))


def test_置き場が登録外なら止まる(tmp_path):
    p = tmp_path / "ichiran.csv"
    p.write_text("置き場,パス,出典\nどこか,a.py,試験\n", encoding="utf-8")
    d = FX / "gousei"
    rc = M.main(["--gyou", str(d / "gyou.csv"), "--daichou", str(d / "daichou.csv"), "--ichiran", str(p),
                 "--touroku", str(d / "touroku.csv")])
    assert rc == 2


def test_見出しが違えば止まる(tmp_path):
    p = tmp_path / "gyou.csv"
    p.write_text("rule,数,作り手,出典\n", encoding="utf-8")
    d = FX / "gousei"
    assert M.main(["--gyou", str(p), "--daichou", str(d / "daichou.csv"), "--ichiran", str(d / "ichiran.csv"),
                   "--touroku", str(d / "touroku.csv")]) == 2


def test_終了コード(capsys):
    assert M.main(args("gousei") + ["--verify"]) == 3
    out = capsys.readouterr().out
    assert out.count(": 合う") == 5


# ---- 手元の数表から写した表(記事に載せる数) ----

def test_写した表_字のままの登録(ji):
    assert ji["行の数の合計"] == 1681
    assert ji["rule の数"] == 45
    assert ji["区分の行の数"] == {M.K1: 526, M.K2: 1079, M.K3: 17, M.K4: 55, M.K5: 4}
    assert ji["区分の rule の数"] == {M.K1: 38, M.K2: 1, M.K3: 4, M.K4: 1, M.K5: 1}
    assert ji["補助の印の数"] == {M.F_FUTATSU: 0, M.F_RYOUHOU: 0, M.F_DAICHOU: 2, M.F_DOKONIMO: 0}
    assert sum(ji["別枠の数"].values()) == 0


def test_写した表_括弧の前までを登録(kakko):
    assert kakko["区分の行の数"] == {M.K1: 526, M.K2: 1083, M.K3: 17, M.K4: 55, M.K5: 0}
    assert kakko["区分の rule の数"] == {M.K1: 38, M.K2: 2, M.K3: 4, M.K4: 1, M.K5: 0}


def test_写した表_作り手の字ごとの行の数(ji):
    by = {r["作り手の字"]: (r["行の数"], r["rule の数"], r["上流の台帳"]) for r in ji["層の表"]["行"]
          if not r["区分"].startswith("台帳にだけ")}
    assert by == {
        "extract_kyoukaikenpo.py": (346, 10, "無い"),
        "extract_koyou.py": (127, 20, "無い"),
        "extract_nenkin.py": (53, 8, "無い"),
        "scripts/extract-minimum-wage.py": (1079, 1, "在る"),
        "scripts/extract-insurance.py(等級は協会けんぽの保険料額表から)": (4, 1, "在る"),
        "厚生労働省のPDFから手入力": (12, 2, "在る"),
        "国税庁タックスアンサーから手入力": (5, 2, "在る"),
        "": (55, 1, "在る"),
    }
    assert [x["作り手の字"] for x in ji["台帳にだけ在る字"]] == ["scripts/extract-holidays.py",
                                                         "scripts/extract-insurance.py"]
    assert len(load("shutten", "touroku_ji.csv")[1]) == 7
    assert len(load("shutten", "touroku_ji.csv")[2]) == 26
    assert sum(1 for r in load("shutten", "touroku_ji.csv")[2] if r["置き場"] == "上流") == 23


def test_写した表_検算と指紋():
    for t in ("touroku_ji.csv", "touroku_kakko.csv"):
        assert all(ok for _, ok in M.kenzan(*load("shutten", t)))
    a = M.kudaru(*load("shutten", "touroku_ji.csv"))
    b = M.kudaru(*load("shutten", "touroku_ji.csv"))
    assert M.sha(M.to_csv(a)) == M.sha(M.to_csv(b))
    assert M.sha(M.to_json(a)) == M.sha(M.to_json(b))


def test_写した表_道具を通さずに数え直す():
    import csv as _csv
    with open(FX / "shutten" / "gyou.csv", encoding="utf-8", newline="") as fh:
        rows = list(_csv.DictReader(fh))
    by: dict[str, int] = {}
    for r in rows:
        by[r["作り手の字"]] = by.get(r["作り手の字"], 0) + int(r["行の数"])
    assert sum(by.values()) == 1681
    assert len(rows) == 45
    assert len(by) == 8
    temoto = sum(v for k, v in by.items() if k.startswith("extract_"))
    assert temoto == 526
    assert by["scripts/extract-minimum-wage.py"] + by["scripts/extract-insurance.py(等級は協会けんぽの保険料額表から)"] == 1083
    assert sum(v for k, v in by.items() if k.endswith("手入力")) == 17
    assert by[""] == 55
