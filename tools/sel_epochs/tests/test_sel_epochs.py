"""sel_epochs の試験。記事に載せる数はここで == に固定する(値が変われば記事も変える)。"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import sel_epochs as M  # noqa: E402

FX = ROOT / "fixtures"


def rd(d: str) -> str:
    return (FX / d / "rows.json").read_text(encoding="utf-8")


def go(d: str) -> dict:
    return M.run(rd(d))


def rule_of(res: dict, rule: str) -> dict:
    return next(s for s in res["rule ごと"] if s["rule"] == rule)


def days_of(res: dict, rule: str) -> list[dict]:
    return [h for h in res["日ごと"] if h["rule"] == rule]


def later(res: dict, rule: str) -> list[tuple]:
    return [(e["日"], e["区分 3 値"], e["表示"], e["前の切り替わりの日"]) for e in res["現れた・消えた"]
            if e["rule"] == rule and not e["最初の日"]]


# ---- 写した表(rules_unified.json generated 2026-09-19 の全 1,681 行。rule・期間・selector だけ)----

def test_写した表_全体の数():
    r = go("shutten")
    assert (r["行"], r["使った行"], r["rule"], r["切り替わりの日"]) == (1681, 1681, 45, 351)
    t = r["区分 3 値の合計"]
    assert (t["現れた"], t["現れた(最初の日)"], t["消えた"], t["変わらない"]) == (366, 319, 35, 10999)
    assert [r["印"][m] for m in M.SHIRUSHI] == [6, 8, 8, 0]
    assert sum(r["別枠の数"].values()) == 0
    assert M.sha(r) == "367e991c6b55dd3726921900ecd1c24fbf1e1e334b2c1782d32cc5fdf88d2803"


def test_写した表_後で区分が現れたのは2つのrule():
    r = go("shutten")
    hit = sorted((s["rule"], s["最初の日より後に現れた日"]) for s in r["rule ごと"] if s["最初の日より後に現れた日"])
    assert hit == [("地域別最低賃金", 5), ("老齢基礎年金_満額_月額", 1)]


def test_写した表_最低賃金の始まりの日():
    r = go("shutten")
    s = rule_of(r, "地域別最低賃金")
    assert (s["行"], s["切り替わりの日"], s["区分の異なり"], s["最初の日"]) == (1079, 231, 47, "2002-09-29")
    head = [(h["日"], h["効いている区分"], h["現れた"]) for h in days_of(r, "地域別最低賃金")[:6]]
    assert head == [("2002-09-29", 1, 1), ("2002-09-30", 5, 4), ("2002-10-01", 44, 39),
                    ("2002-10-02", 45, 1), ("2002-10-04", 46, 1), ("2002-10-06", 47, 1)]
    ev = later(r, "地域別最低賃金")
    assert len(ev) == 46
    assert ev[-1] == ("2002-10-06", "現れた", "都道府県=Nagasaki", "2002-10-04")
    assert ev[-2] == ("2002-10-04", "現れた", "都道府県=Chiba", "2002-10-02")
    first = [e for e in r["現れた・消えた"] if e["rule"] == "地域別最低賃金" and e["最初の日"]]
    assert [e["表示"] for e in first] == ["都道府県=Shiga"]
    # 2002-10-06 より後は、どの日も 47 で、現れた・消えたが無い
    rest = days_of(r, "地域別最低賃金")[6:]
    assert len(rest) == 225 and all((h["効いている区分"], h["現れた"], h["消えた"]) == (47, 0, 0) for h in rest)


def test_写した表_老齢基礎年金の区分が増えた日():
    r = go("shutten")
    hs = [(h["日"], h["効いている区分"], h["現れた"], h["消えた"], h["変わらない"]) for h in days_of(r, "老齢基礎年金_満額_月額")]
    assert hs == [("2025-04-01", 1, 1, 0, 0), ("2026-04-01", 2, 1, 0, 1), ("2027-04-01", 0, 0, 2, 0)]
    assert later(r, "老齢基礎年金_満額_月額")[0] == ("2026-04-01", "現れた", "生年月日=[1800-01-01, 1956-04-02]", "2025-04-01")


def test_写した表_全部消えた日():
    r = go("shutten")
    gone = sorted((h["rule"], h["日"], h["消えた"]) for h in r["日ごと"] if M.SHIRUSHI[2] in h["印"])
    assert gone == [("国民年金保険料_月額", "2028-04-01", 1), ("在職老齢年金_支給停止調整額", "2027-04-01", 1),
                    ("年金額改定率_対前年度_pct", "2027-04-01", 2), ("老齢厚生年金_定額部分_乗率", "2027-04-01", 21),
                    ("老齢厚生年金_定額部分_単価", "2027-04-01", 2), ("老齢基礎年金_満額_月額", "2027-04-01", 2),
                    ("雇用保険料率_事業主", "2027-04-01", 3), ("雇用保険料率_労働者", "2027-04-01", 3)]
    # 全部消えた日のほかに区分が消えた日は無い
    assert r["印"][M.SHIRUSHI[1]] == r["印"][M.SHIRUSHI[2]] == 8


def test_写した表_切り替わりの日が1つだけのrule():
    r = go("shutten")
    one = sorted(s["rule"] for s in r["rule ごと"] if s["切り替わりの日"] == 1)
    assert len(one) == 7
    assert "所定給付日数" in one and "労災保険率" in one


def test_写した表_道具を通さずに引き直す():
    """道具の関数を使わず、JSON の字をそのまま比べて、線が引かれる前の日に引くと行が無いことを見る。"""
    rows = json.loads(rd("shutten"))["rows"]
    assert len(rows) == 1681

    def hits(rule, day, key, val):
        return [x for x in rows if x["rule"] == rule and x["valid_from"] <= day
                and (x["valid_to"] == "INF" or day < x["valid_to"]) and x["selector"].get(key) == val]

    old = ["1800-01-01", "1956-04-02"]
    assert len(hits("老齢基礎年金_満額_月額", "2025-04-01", "生年月日", old)) == 0
    assert len(hits("老齢基礎年金_満額_月額", "2025-10-01", "生年月日", old)) == 0
    assert len(hits("老齢基礎年金_満額_月額", "2026-04-01", "生年月日", old)) == 1
    assert len(hits("老齢基礎年金_満額_月額", "2027-04-01", "生年月日", old)) == 0
    assert len(hits("地域別最低賃金", "2002-10-04", "都道府県", "Nagasaki")) == 0
    assert len(hits("地域別最低賃金", "2002-10-06", "都道府県", "Nagasaki")) == 1
    assert len(hits("地域別最低賃金", "2003-10-01", "都道府県", "Nagasaki")) == 1
    assert len(hits("雇用保険料率_労働者", "2027-04-01", "事業の種類", "general")) == 0
    assert len(hits("雇用保険料率_労働者", "2026-04-01", "事業の種類", "general")) == 1


# ---- 合成の表(架空の店の料金表 19 行)----

def test_合成_区分3値と印が出る():
    r = go("gousei")
    assert (r["行"], r["rule"], r["切り替わりの日"]) == (19, 5, 12)
    t = r["区分 3 値の合計"]
    assert (t["現れた"], t["現れた(最初の日)"], t["消えた"], t["変わらない"]) == (15, 9, 6, 6)
    assert [r["印"][m] for m in M.SHIRUSHI] == [3, 4, 1, 1]
    assert later(r, "配送料") == [("2030-04-01", "現れた", "地域=本州東", "2029-04-01"),
                                  ("2030-04-01", "現れた", "地域=本州西", "2029-04-01"),
                                  ("2030-04-01", "消えた", "地域=本州", "2029-04-01")]
    h = days_of(r, "手当の等級")[1]
    assert h["軸の名"] == ["等級", "職群"] and M.SHIRUSHI[3] in h["印"]
    assert later(r, "梱包料")[2] == ("2030-07-01", "消えた", "重さ=[0, 5]", "2029-07-01")
    assert [h["印"] for h in days_of(r, "送料無料の下限")] == [[], [], []]


def test_崩した表_別枠の5つに1件以上ずつ():
    r = go("kowashita")
    assert r["別枠の数"] == {M.BETSU[0]: 2, M.BETSU[1]: 1, M.BETSU[2]: 2, M.BETSU[3]: 2, M.BETSU[4]: 1}
    assert (r["行"], r["使った行"]) == (12, 4)


def test_検算は全部合う():
    for d in ("shutten", "gousei", "kowashita"):
        rows = M.load(rd(d))
        assert all(ok for _, ok in M.verify(rows, M.analyze(rows))), d


def test_今日の日付を読まない():
    import ast
    tree = ast.parse((ROOT / "sel_epochs.py").read_text(encoding="utf-8"))
    names = {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)} | {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
    assert not names & {"now", "today", "utcnow", "datetime", "date"}


def cli(*args, cwd=ROOT):
    return subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "sel_epochs.py"), *args],
                          capture_output=True, text=True, encoding="utf-8", cwd=cwd)


def test_CLI_終了コード(tmp_path):
    assert cli("--rows", str(FX / "gousei" / "rows.json"), "--verify").returncode == 3
    p = tmp_path / "a.json"
    p.write_text(json.dumps({"rows": [{"rule": "x", "valid_from": "2030-01-01", "valid_to": "INF", "selector": {"k": "a"}}]}),
                 encoding="utf-8")
    assert cli("--rows", str(p), "--verify").returncode == 0
    p.write_text("[1, 2]", encoding="utf-8")
    assert cli("--rows", str(p)).returncode == 2
    p.write_text("{", encoding="utf-8")
    assert cli("--rows", str(p)).returncode == 2


def test_CLI_jsonと文字の出力():
    j = cli("--rows", str(FX / "gousei" / "rows.json"), "--json")
    assert json.loads(j.stdout)["切り替わりの日"] == 12
    t = cli("--rows", str(FX / "shutten" / "rows.json"), "--ryaku", "--verify")
    assert t.returncode == 3
    assert "老齢基礎年金_満額_月額 | 2026-04-01 | 現れた | 生年月日=[1800-01-01, 1956-04-02] | 2025-04-01" in t.stdout
    assert t.stdout.count(": 合う") == 5
