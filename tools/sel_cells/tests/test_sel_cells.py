"""sel_cells の試験。記事に載せる数はここで == に固定する(値が変われば記事も変える)。"""
from __future__ import annotations

import csv
import io
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import sel_cells as M  # noqa: E402

FX = ROOT / "fixtures"
HG = ",".join(M.HEAD_GYOU) + "\n"
HJ = ",".join(M.HEAD_JIKU) + "\n"
F = M.FUKUMI
TOKUTEI = "離職理由区分=特定受給資格者及び一部の特定理由離職者"


def rd(p: str) -> str:
    return (FX / p).read_text(encoding="utf-8")


def go(d: str, kagi: bool = True) -> dict:
    return M.run(rd(f"{d}/gyou.csv"), rd(f"{d}/jiku.csv"), kagi)


def kubun(r: dict) -> list[int]:
    return [r["区分"][k] for k in M.KEYS]


def kata(r: dict, item: str, nr: str = "", start: str | None = None) -> dict:
    hit = [c for c in r["かたまり"] if c["項目"] == item and c["範囲でない欄"] == nr
           and (start is None or c["有効期間の始まり"] == start)]
    assert len(hit) == 1
    return hit[0]


def jiku(r: dict, name: str) -> dict:
    return next(j for j in r["軸ごとの端"] if j["軸"] == name)


def pairs(xs: list[dict]) -> list[tuple]:
    return [(x["値"], x["かたまり"]) for x in xs]


# ---- 写した表(rules_unified.json generated 2026-09-19 の、selector に範囲を持つ 121 行)----

def test_写した表_升目と区分():
    r = go("shutten")
    assert r["行の表の行の数"] == 121
    assert r["項目の数"] == 8
    assert len(r["かたまり"]) == 18
    assert len(r["升目"]) == 122
    assert kubun(r) == [121, 1, 0]
    assert r["升目に入った行"] == 121 and r["幅 0 の行"] == 0 and r["別枠に回った行"] == 0
    assert r["別枠"] == []


def test_写した表_行の当たらない升目は1つ():
    r = go("shutten")
    ana = [c for c in r["升目"] if c["区分"] == "B"]
    assert len(ana) == 1
    c = ana[0]
    assert (c["項目"], c["有効期間の始まり"], c["有効期間の終わり"], c["範囲でない欄"]) == ("所定給付日数", "2017-04-01", "INF", TOKUTEI)
    assert c["升目"] == [{"軸": "算定基礎期間年", "下の端": "20", "上の端": "200"},
                        {"軸": "離職時年齢", "下の端": "0", "上の端": "30"}]
    k = kata(r, "所定給付日数", TOKUTEI)
    assert (k["行の数"], k["升目の数"], k["A"], k["B"], k["C"]) == (24, 25, 24, 1, 0)


def test_写した表_所定給付日数の3区分の切れ目():
    r = go("shutten")
    want = {TOKUTEI: (["0", "30", "35", "45", "60", "65"], 24, 25),
            "離職理由区分=就職困難者": (["0", "45", "65"], 10, 10),
            "離職理由区分=1及び3以外の離職者": (["0", "200"], 5, 5)}
    for nr, (cuts, rows, masu) in want.items():
        k = kata(r, "所定給付日数", nr)
        ax = {a["軸"]: a for a in k["軸"]}
        assert ax["離職時年齢"]["切れ目"] == cuts
        assert ax["算定基礎期間年"]["切れ目"] == ["0", "1", "5", "10", "20", "200"]
        assert (k["行の数"], k["升目の数"]) == (rows, masu)
        assert k["印"] == [M.SHIRUSHI[0]]


def test_写した表_軸ごとの端():
    r = go("shutten")
    a = jiku(r, "離職時年齢")
    assert a["かたまりの数"] == 12 and a["項目の数"] == 4
    assert pairs(a["下の端"]) == [("0", 12)]
    assert pairs(a["上の端"]) == [("65", 11), ("200", 1)]
    assert a["印"] == [M.SHIRUSHI[2]]
    b = jiku(r, "生年月日")
    assert b["かたまりの数"] == 6
    assert pairs(b["下の端"]) == [("1800-01-01", 5), ("1956-04-02", 1)]
    assert pairs(b["上の端"]) == [("2200-01-01", 6)]
    assert b["印"] == []
    c = jiku(r, "算定基礎期間年")
    assert c["かたまりの数"] == 3
    assert pairs(c["下の端"]) == [("0", 3)] and pairs(c["上の端"]) == [("200", 3)]


def test_写した表_補助の印と期間ごとの端():
    r = go("shutten")
    assert list(r["補助の印"].values()) == [3, 2, 1, 0]
    k1 = kata(r, "老齢基礎年金_満額_月額", "", "2025-04-01")
    k2 = kata(r, "老齢基礎年金_満額_月額", "", "2026-04-01")
    assert (k1["軸"][0]["下の端"], k1["行の数"], k1["升目の数"]) == ("1956-04-02", 1, 1)
    assert (k2["軸"][0]["下の端"], k2["行の数"], k2["升目の数"]) == ("1800-01-01", 2, 2)
    assert k1["印"] == [M.SHIRUSHI[1]] and k2["印"] == [M.SHIRUSHI[1]]
    # 生年月日の切れ目の数(升目の数 = 切れ目 - 1)
    assert [kata(r, "再評価率", "", s)["升目の数"] for s in ("2025-04-01", "2026-04-01")] == [10, 10]
    assert kata(r, "老齢厚生年金_定額部分_乗率")["升目の数"] == 21
    for item in ("基本手当日額_上限", "基本手当日額_計算式", "賃金日額_上限"):
        ks = [c for c in r["かたまり"] if c["項目"] == item]
        assert len(ks) == 3
        assert all(c["軸"][0]["切れ目"] == ["0", "30", "45", "60", "65"] and c["升目の数"] == 4 for c in ks)


def test_写した表_範囲でない欄を鍵から外した回():
    r = go("shutten", kagi=False)
    assert len(r["かたまり"]) == 16
    assert len(r["升目"]) == 112
    assert kubun(r) == [87, 0, 25]
    k = kata(r, "所定給付日数")
    assert (k["行の数"], k["升目の数"], k["A"], k["B"], k["C"]) == (39, 30, 5, 0, 25)
    ax = {a["軸"]: a for a in k["軸"]}
    assert ax["離職時年齢"]["切れ目"] == ["0", "30", "35", "45", "60", "65", "200"]
    assert list(r["補助の印"].values()) == [0, 2, 1, 0]
    a = jiku(r, "離職時年齢")
    assert a["かたまりの数"] == 10 and pairs(a["上の端"]) == [("65", 9), ("200", 1)]
    # 鍵に入れた回で穴だった升目は、鍵から外すと 2 行が当たる
    c = next(c for c in r["升目"] if c["項目"] == "所定給付日数" and c["升目"] ==
             [{"軸": "算定基礎期間年", "下の端": "20", "上の端": "200"}, {"軸": "離職時年齢", "下の端": "0", "上の端": "30"}])
    assert c["行の数"] == 2
    # (A) の 5 升目は、どれも離職時年齢 [65, 200) の升目
    a5 = [c for c in r["升目"] if c["項目"] == "所定給付日数" and c["区分"] == "A"]
    assert len(a5) == 5 and all(c["升目"][1] == {"軸": "離職時年齢", "下の端": "65", "上の端": "200"} for c in a5)


def test_写した表_道具を通さずに数え直す():
    rows = list(csv.DictReader(io.StringIO(rd("shutten/gyou.csv"))))
    assert len(rows) == 121
    assert len({r["項目"] for r in rows}) == 8
    assert len({(r["項目"], r["有効期間の始まり"], r["有効期間の終わり"], r["範囲でない欄"]) for r in rows}) == 18
    toku = [r for r in rows if r["範囲でない欄"] == TOKUTEI]
    assert len(toku) == 24
    # 素の字の操作で端を取り出し、(年齢 0〜29) × (年数 20〜199) の点に当たる行を数える
    def ends(r):
        return {p.split("=")[0]: tuple(int(x) for x in p.split("=")[1].split("..")) for p in r["範囲の欄"].split("|")}
    hit = [r for r in toku if ends(r)["離職時年齢"][0] <= 29 < ends(r)["離職時年齢"][1]
           and ends(r)["算定基礎期間年"][0] <= 20 < ends(r)["算定基礎期間年"][1]]
    assert hit == []
    hit2 = [r for r in toku if ends(r)["離職時年齢"][0] <= 30 < ends(r)["離職時年齢"][1]
            and ends(r)["算定基礎期間年"][0] <= 20 < ends(r)["算定基礎期間年"][1]]
    assert len(hit2) == 1


def test_写した表_指紋():
    r = go("shutten")
    assert M.sha(M.to_csv(r)) == "1c52c62056062f8a2faf78d59493ba2996eb2dfdc62fd7693d8b7444a275f5ba"
    assert all(ok for _, ok in M.verify(rd("shutten/gyou.csv"), rd("shutten/jiku.csv"), True, r))
    assert len(M.verify(rd("shutten/gyou.csv"), rd("shutten/jiku.csv"), True, r)) == 5


# ---- 合成の表(架空の店の料金表 19 行)----

def test_合成_区分と印が1回ずつ以上出る():
    r = go("gousei")
    assert r["行の表の行の数"] == 19 and len(r["かたまり"]) == 10 and len(r["升目"]) == 21
    assert kubun(r) == [18, 2, 1]
    assert list(r["補助の印"].values()) == [3, 2, 2, 1]
    assert all(v >= 1 for v in r["区分"].values()) and all(v >= 1 for v in r["補助の印"].values())
    assert r["幅 0 の行"] == 1 and r["升目に入った行"] == 18


def test_合成_隙間と重なりと格子の抜け():
    r = go("gousei")
    m = {(c["項目"], M.masu_str(c)): (c["区分"], c["行の id"]) for c in r["升目"]}
    assert m[("送料_基本", "重さkg [10, 20)")] == ("B", [])
    assert m[("手数料", "購入額 [500, 1000)")] == ("C", ["g04", "g05"])
    assert m[("送料_地域", "距離km [100, 500) × 重さkg [10, 30)")] == ("B", [])
    assert m[("特典", "入会日 [2020-01-01, 2023-04-01)")] == ("A", ["g18"])
    # 幅 0 の行は切れ目に入らず、升目にも入らない
    k = kata(r, "補助")
    assert k["軸"][0]["切れ目"] == ["0", "70"] and k["幅 0 の行"] == ["g17"] and k["升目の数"] == 1


def test_合成_鍵から外すとAがCへ移る():
    a, b = go("gousei"), go("gousei", kagi=False)
    assert kubun(a) == [18, 2, 1] and kubun(b) == [13, 2, 4]
    assert [c["区分"] for c in a["升目"] if c["項目"] == "割引"] == ["A"] * 5
    assert [(c["区分"], c["行の数"]) for c in b["升目"] if c["項目"] == "割引"] == [("C", 3)] * 3


def test_合成_軸の無い行は軸の全部の升目に当たる():
    g = HG + "a,送料,2026-01-01,INF,,重さkg=0..5,メモ\nb,送料,2026-01-01,INF,,重さkg=5..9,メモ\nc,送料,2026-01-01,INF,,,メモ\n"
    j = HJ + f"重さkg,整数,{F},決まり,メモ\n"
    r = M.run(g, j)
    assert [(M.masu_str(c), c["行の id"], c["区分"]) for c in r["升目"]] == [
        ("重さkg [0, 5)", ["a", "c"], "C"), ("重さkg [5, 9)", ["b", "c"], "C")]
    # 範囲の欄が 1 つも無いかたまりは、軸の無い升目 1 つ
    r2 = M.run(HG + "c,送料,2026-01-01,INF,,,メモ\n", j)
    assert [(M.masu_str(c), c["区分"]) for c in r2["升目"]] == [("(軸なし)", "A")]


def test_合成_端の字は読み替えない():
    g = HG + "a,送料,2026-01-01,INF,,重さkg=0..200,メモ\nb,特典,2026-01-01,INF,,入会日=1800-01-01..2200-01-01,メモ\n"
    j = HJ + f"重さkg,整数,{F},決まり,メモ\n入会日,日付,{F},決まり,メモ\n"
    r = M.run(g, j)
    assert [M.masu_str(c) for c in r["升目"]] == ["入会日 [1800-01-01, 2200-01-01)", "重さkg [0, 200)"]
    src = (ROOT / "sel_cells.py").read_text(encoding="utf-8")
    for word in ("float(", "inf", "today(", "now(", "open(", "write_text"):
        assert word not in src.replace("INF", "").replace("information", ""), word


# ---- 崩した表(別枠 6 つ)----

def test_崩した表_別枠の6つに1件以上ずつ():
    r = go("kowashita")
    assert list(r["別枠の件数"].values()) == [1, 2, 1, 3, 1, 2]
    assert all(v >= 1 for v in r["別枠の件数"].values())
    assert r["行の表の行の数"] == 8 and r["別枠に回った行"] == 7 and r["升目に入った行"] == 1
    assert [(c["行の id"], c["区分"]) for c in r["升目"]] == [(["k01"], "A")]
    assert all(ok for _, ok in r["検算"])


def test_読めない表は止まる():
    j = HJ + f"重さkg,整数,{F},決まり,メモ\n"
    with pytest.raises(M.Yomenai):
        M.run("id,項目\n", j)
    with pytest.raises(M.Yomenai):
        M.run(HG + "a,送料,2026-01-01,INF,,重さkg=0-5,メモ\n", j)
    with pytest.raises(M.Yomenai):
        M.run(HG, HJ + "重さkg,整数,下も上も含む,決まり,メモ\n")
    with pytest.raises(M.Yomenai):
        M.run(HG, HJ + f"重さkg,小数,{F},決まり,メモ\n")
    with pytest.raises(M.Yomenai):
        M.run(HG, HJ + f"重さkg,整数,{F},決まり,メモ\n重さkg,日付,{F},決まり,メモ\n")


# ---- CLI ----

def cli(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "sel_cells.py"), *args],
                          capture_output=True, text=True, encoding="utf-8")


def test_CLI_終了コードと検算():
    p = cli("--gyou", str(FX / "shutten/gyou.csv"), "--jiku", str(FX / "shutten/jiku.csv"), "--verify", "--ryaku")
    assert p.returncode == 3
    assert p.stdout.count(": 合う") == 5 and "合わない" not in p.stdout
    assert "■ 行の表 121 行 / 項目 8 / かたまり 18 / 升目 122" in p.stdout
    assert "  B | 所定給付日数 | 2017-04-01 〜 INF | " + TOKUTEI + " | 算定基礎期間年 [20, 200) × 離職時年齢 [0, 30) | 0 | -" in p.stdout
    assert "  離職時年齢 | 0 = 12/12 | 65 = 11/12 , 200 = 1/12 | 同じ軸の上の端が項目どうしで違う" in p.stdout
    assert "  生年月日 | 1800-01-01 = 5/6 , 1956-04-02 = 1/6 | 2200-01-01 = 6/6 | -" in p.stdout
    ok = cli("--gyou", str(FX / "zenbu_a/gyou.csv"), "--jiku", str(FX / "zenbu_a/jiku.csv"), "--verify")
    assert ok.returncode == 0
    ng = cli("--gyou", str(FX / "shutten/jiku.csv"), "--jiku", str(FX / "shutten/jiku.csv"))
    assert ng.returncode == 2 and "表が読めない" in ng.stderr
