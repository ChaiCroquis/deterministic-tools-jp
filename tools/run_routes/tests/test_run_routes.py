"""run_routes の試験。合成の表で区分・補助の印・別枠を踏み、手元の台帳と数表と文書から写した表で記事に載せる数を固定する。"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import run_routes as M  # noqa: E402

FX = ROOT / "fixtures"
NAMES = [("daichou", M.H_DAICHOU), ("tsukurite", M.H_TSUKURITE), ("bunsho", M.H_BUNSHO), ("tsunagi", M.H_TSUNAGI),
         ("mihon", M.H_MIHON), ("ima", M.H_IMA)]


def load(d: str, tsunagi: str = "tsunagi.csv"):
    out = []
    for name, h in NAMES:
        f = tsunagi if name == "tsunagi" else f"{name}.csv"
        out.append(M.read_csv(str(FX / d / f), h))
    return out


def args(d: str, tsunagi: str = "tsunagi.csv") -> list[str]:
    a = []
    for name, _ in NAMES:
        f = tsunagi if name == "tsunagi" else f"{name}.csv"
        a += [f"--{name}", str(FX / d / f)]
    return a


def row(res, kai, yomi="-"):
    return [r for r in res["行"] if r["回"] == kai and r["読み方"] == yomi][0]


def kai(res, n):
    return [k for k in res["回"] if k["回"] == n][0]


@pytest.fixture(scope="module")
def gousei():
    return M.narabu(*load("gousei"))


@pytest.fixture(scope="module")
def kowashita():
    return M.narabu(*load("kowashita"))


@pytest.fixture(scope="module")
def sh():
    return M.narabu(*load("shutten"))


@pytest.fixture(scope="module")
def sh70():
    return M.narabu(*load("shutten", "tsunagi_70.csv"))


# ---- 合成 ----

def test_合成_区分6つがどれも出る(gousei):
    assert gousei["区分の行の数"] == {M.KA: 1, M.KB: 1, M.KC: 2, M.KD: 1, M.KE: 1, M.KF: 2}
    assert gousei["区分の回"] == {M.KA: [1], M.KB: [2], M.KC: [3, 5], M.KD: [4], M.KE: [5], M.KF: [6, 7]}


def test_合成_補助の印4つがどれも出る(gousei):
    assert gousei["補助の印の数"] == {M.F_KUU: 1, M.F_GENSHOU: 3, M.F_YOMI: 1, M.F_MIHON: 3}


def test_合成_読み方で区分が分かれる回(gousei):
    assert row(gousei, 5, "memo.md:7=注なし")["区分"] == M.KE
    assert row(gousei, 5, "memo.md:7=注あり")["区分"] == M.KC


def test_合成_行の単位はつないだ作り手のキーだけ(gousei):
    assert [(k["回"], k["行の単位で照合できた本数"]) for k in gousei["回"]] == [
        (1, 2), (2, 4), (3, 0), (4, 3), (5, 1), (6, None), (7, None)]


def test_合成_つなぎを1行消すと区分Fへ移る():
    t = load("gousei")
    t[3] = [r for r in t[3] if not (r["回"] == "1" and r["種類"] == "文書")]
    res = M.narabu(*t)
    assert row(res, 1)["区分"] == M.KF
    assert res["区分の行の数"][M.KA] == 0


def test_合成_差の符号(gousei):
    r = row(gousei, 4)
    assert (r["台帳 − 作り手"], r["台帳 − 文書"], r["作り手 − 文書"]) == (1, 0, -1)


# ---- 壊した表 ----

def test_壊した表_別枠6つが1件以上ずつ(kowashita):
    assert kowashita["別枠の数"] == {M.B_ID: 2, M.B_SAKI: 1, M.B_GYOU: 1, M.B_SUU: 2, M.B_NIKAI: 2, M.B_SHUTTEN: 1}
    assert kowashita["回の数"] == 6
    assert kowashita["区分の行の数"] == {M.KA: 1, M.KB: 1, M.KC: 2, M.KD: 1, M.KE: 1, M.KF: 1}


def test_壊した表_検算は合う():
    assert all(ok for _, ok in M.kenzan(*load("kowashita")))


def test_種類が登録外なら止まる(tmp_path):
    p = tmp_path / "tsunagi.csv"
    p.write_text("回,種類,対象,出典\n1,どれか,a,試験\n", encoding="utf-8")
    a = args("gousei")
    a[a.index("--tsunagi") + 1] = str(p)
    assert M.main(a) == 2


def test_見出しが違えば止まる(tmp_path):
    p = tmp_path / "d.csv"
    p.write_text("回,状態,数,出典\n", encoding="utf-8")
    a = args("gousei")
    a[a.index("--daichou") + 1] = str(p)
    assert M.main(a) == 2


def test_見本といまの表は組で渡す():
    a = args("gousei")
    i = a.index("--ima")
    assert M.main(a[:i]) == 2


def test_終了コード(capsys):
    assert M.main(args("gousei") + ["--verify"]) == 3
    assert capsys.readouterr().out.count(": 合う") == 5


def test_全部Aなら0(tmp_path):
    d = tmp_path
    rows = {"daichou": [["1", "ok", "10", "0", "0", "10", "試験"]], "tsukurite": [["r", "10", "a.py", "試験"]],
            "bunsho": [["m.md", "1", "x", "10", "-", "試験"]], "tsunagi": [["1", "作り手", "a.py", "試験"],
                                                                         ["1", "文書", "m.md:1", "試験"]]}
    a = []
    for name, h in NAMES[:4]:
        with open(d / f"{name}.csv", "w", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(h)
            w.writerows(rows[name])
        a += [f"--{name}", str(d / f"{name}.csv")]
    assert M.main(a) == 0


# ---- 手元の台帳・数表・文書から写した表(記事に載せる数) ----

def test_写した表_表の大きさ():
    t = load("shutten")
    assert [len(x) for x in t] == [11, 45, 7, 12, 14, 1681]


def test_写した表_回ごとの3つの数と区分(sh):
    assert sh["回の数"] == 11
    assert len(sh["行"]) == 13
    r1, r8 = row(sh, 1), row(sh, 8)
    assert (r1["台帳"], r1["作り手"], r1["文書"], r1["区分"]) == (1301, 1155, 1301, M.KD)
    assert (r8["台帳"], r8["作り手"], r8["文書"], r8["区分"]) == (341, 346, 346, M.KC)
    assert (r8["台帳 − 作り手"], r8["台帳 − 文書"]) == (-5, -5)
    r9 = {r["読み方"]: (r["台帳"], r["作り手"], r["文書"], r["区分"], r["台帳 − 文書"]) for r in sh["行"] if r["回"] == 9}
    assert r9 == {"STATUS_2026-09-20.md:65=各4を入れない": (180, 180, 131, M.KB, 49),
                  "STATUS_2026-09-20.md:65=各4を4": (180, 180, 135, M.KB, 45),
                  "STATUS_2026-09-20.md:65=各4を16": (180, 180, 147, M.KB, 33)}
    assert sh["区分の行の数"] == {M.KA: 0, M.KB: 3, M.KC: 1, M.KD: 1, M.KE: 0, M.KF: 8}
    assert sh["区分の回"][M.KF] == [2, 3, 4, 5, 6, 7, 10, 11]


def test_写した表_増減と見本と行の単位(sh):
    k8, k9, k1 = kai(sh, 8), kai(sh, 9), kai(sh, 1)
    assert (k8["増えた数"], k8["減った数"], k8["中身が替わった数"], k8["見本の本数"]) == (341, 141, 1, 6)
    assert (k9["増えた数"], k9["減った数"], k9["中身が替わった数"], k9["見本の本数"]) == (180, 0, 0, 5)
    assert k9["作り手の行の数"] == 180 and k9["行の単位で照合できた本数"] == 5
    assert k9["増えた数"] - k9["行の単位で照合できた本数"] == 175  # 見本に無いので読まない本数
    assert k8["行の単位で照合できた本数"] == 5
    assert k1["行の単位で照合できた本数"] == 0 and k1["見本の本数"] == 0
    assert sh["補助の印の数"] == {M.F_KUU: 2, M.F_GENSHOU: 2, M.F_YOMI: 1, M.F_MIHON: 3}
    assert sum(sh["別枠の数"].values()) == 0
    assert sh["作り手の表の行の数の合計"] == 1681 and sh["つないだ作り手の行の数"] == 1681


def test_写した表_つなぎを70行目に替えると回1は区分Cへ(sh70):
    r1 = row(sh70, 1)
    assert (r1["台帳"], r1["作り手"], r1["文書"], r1["区分"]) == (1301, 1155, 1155, M.KC)
    assert sh70["区分の行の数"] == {M.KA: 0, M.KB: 3, M.KC: 2, M.KD: 0, M.KE: 0, M.KF: 8}


def test_写した表_検算と指紋():
    for t in ("tsunagi.csv", "tsunagi_70.csv"):
        assert all(ok for _, ok in M.kenzan(*load("shutten", t)))
    a, b = M.narabu(*load("shutten")), M.narabu(*load("shutten"))
    assert M.sha(M.to_csv(a)) == M.sha(M.to_csv(b)) and M.sha(M.to_json(a)) == M.sha(M.to_json(b))


def test_写した表_道具を通さずに数え直す():
    def rd(name):
        with open(FX / "shutten" / name, encoding="utf-8", newline="") as fh:
            return list(csv.DictReader(fh))
    by: dict[str, int] = {}
    for r in rd("tsukurite.csv"):
        by[r["作り手の字"]] = by.get(r["作り手の字"], 0) + int(r["行の数"])
    assert by["extract_kyoukaikenpo.py"] == 346
    assert by["extract_koyou.py"] + by["extract_nenkin.py"] == 180
    up = ["scripts/extract-minimum-wage.py", "", "厚生労働省のPDFから手入力", "国税庁タックスアンサーから手入力",
          "scripts/extract-insurance.py(等級は協会けんぽの保険料額表から)"]
    assert [by[u] for u in up] == [1079, 55, 12, 5, 4] and sum(by[u] for u in up) == 1155
    d = {r["回"]: r for r in rd("daichou.csv")}
    assert int(d["1"]["増えた数"]) - int(d["8"]["減った数"]) == 1160
    doc = {(r["行番号"], r["読み方"]): int(r["書いた数"]) for r in rd("bunsho.csv")}
    assert doc[("65", "各4を16")] + doc[("66", "-")] == 147
    assert doc[("65", "各4を入れない")] + doc[("66", "-")] == 131
    ima = {r["キー"]: r["作り手の字"] for r in rd("ima.csv")}
    nine = [r["キー"] for r in rd("mihon.csv") if r["回"] == "9"]
    assert len(nine) == 5 and all(ima.get(k) == "extract_koyou.py" for k in nine)


def test_写した表_台帳の写しが元の行と同じ形():
    for r in load("shutten")[0]:
        assert r["出典"].startswith(f"CHANGELOG.jsonl {r['回']} 行目")
