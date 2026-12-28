"""watch_axis の試験。記事に載せる数はここで == に固定する(値が変われば記事も変える)。"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import watch_axis as M  # noqa: E402

FX = ROOT / "fixtures"
KK = "https://www.kyoukaikenpo.or.jp/assets/r8ippan3.xlsx"
KY = "https://www.mhlw.go.jp/stf/seisakunitsuite/bunya/0000108634.html"
MW = "https://www.mhlw.go.jp/stf/seisakunitsuite/bunya/koyou_roudou/roudoukijun/minimumichiran/"
TX = "https://www.nta.go.jp/taxes/shiraberu/taxanswer/shohi/6303.htm"


def rd(d: str) -> str:
    return (FX / d / "rows.json").read_text(encoding="utf-8")


def go(d: str) -> dict:
    return M.run(rd(d))


def url_of(res: dict, w: str) -> dict:
    return next(u for u in res["URL ごと"] if u["見張る先"] == w)


# ---- 写した表(rules_unified.json generated 2026-09-19 の全 1,681 行。rule・meta.watch_url・source_url だけ)----

def test_写した表_全体の数():
    r = go("shutten")
    assert (r["行"], r["使った行"], r["rule"], r["見張る先の URL"]) == (1681, 1681, 45, 4)
    assert r["rule の区分"] == {"1 つ": 35, "複数": 0, "無し": 10}
    assert [r["印"][m] for m in M.SHIRUSHI] == [10, 0, 0, 332, 0]
    assert r["見張る先なしの内訳"] == {"watch_url のキーが無い": 0, "watch_url が null": 112, "watch_url が空の字": 0}
    assert sum(r["別枠の数"].values()) == 0
    assert M.sha(r) == "16d462a9874021287b06ca7589bc542f341a4cc87d62729b79c6568344b01f14"


def test_写した表_URLごとの束():
    r = go("shutten")
    got = [(u["見張る先"], u["rule の数"], u["行"], u["同じ"], u["違う"], u["原本が空"], u["原本の URL の異なり"])
           for u in r["URL ごと"]]
    assert got == [(KK, 10, 346, 147, 199, 0, 3), (KY, 22, 139, 6, 133, 0, 9), (MW, 1, 1079, 1079, 0, 0, 1),
                   (TX, 2, 5, 5, 0, 0, 1), (M.NASHI, 10, 112, 0, 0, 0, 3)]
    # 見張る先の下の行を足すと 1,569 行、原本と同じ行は 1,237 行
    assert sum(u["行"] for u in r["URL ごと"][:4]) == 1569
    assert sum(u["同じ"] for u in r["URL ごと"]) == 1237


def test_写した表_協会けんぽの束():
    r = go("shutten")
    u = url_of(r, KK)
    assert u["原本の URL ごと"] == [["https://www.kyoukaikenpo.or.jp/assets/r6ippan3.xlsx", 100],
                                ["https://www.kyoukaikenpo.or.jp/assets/r7ippan3.xlsx", 99], [KK, 147]]
    p = {x["rule"]: (x["行"], x["同じ"], x["違う"]) for x in u["rule"]}
    assert p["健保料率_協会けんぽ"] == (141, 47, 94)
    assert p["介護保険料率_協会けんぽ"] == (141, 47, 94)
    assert p["子ども子育て支援金率"] == (47, 47, 0)
    assert p["子ども子育て拠出金率"] == (1, 0, 1)


def test_写した表_雇用保険の束():
    r = go("shutten")
    u = url_of(r, KY)
    src = dict((k, n) for k, n in u["原本の URL ごと"])
    assert src[KY] == 6
    assert src["https://www.hellowork.mhlw.go.jp/insurance/insurance_benefitdays.html"] == 39
    assert sum(1 for k in src if k.endswith(".pdf")) == 7
    assert sum(n for k, n in src.items() if k.endswith(".pdf")) == 94
    p = {x["rule"]: (x["行"], x["同じ"], x["違う"]) for x in u["rule"]}
    assert p["雇用保険料率_事業主"] == (6, 3, 3) and p["雇用保険料率_労働者"] == (6, 3, 3)
    assert p["所定給付日数"] == (39, 0, 39)
    assert sum(1 for x in u["rule"] if x["同じ"] == 0) == 20


def test_写した表_見張る先の無いrule():
    r = go("shutten")
    nashi = sorted((x["rule"], x["行"]) for x in r["rule ごと"] if x["区分"] == "無し")
    assert len(nashi) == 10
    assert ("労災保険率", 55) in nashi and ("再評価率", 20) in nashi and ("老齢厚生年金_定額部分_乗率", 21) in nashi
    u = url_of(r, M.NASHI)
    assert dict((k, n) for k, n in u["原本の URL ごと"])["(空)"] == 36


def test_写した表_道具を通さずに数え直す():
    d = json.loads(rd("shutten"))["rows"]
    w = [x["meta"].get("watch_url") for x in d]
    assert sum(1 for x in w if x is None) == 112
    assert len({x for x in w if x}) == 4
    assert sum(1 for x, row in zip(w, d) if x and row["source_url"] == x) == 1237
    assert sum(1 for x, row in zip(w, d) if x and row["source_url"] != x) == 332


# ---- 合成の表(架空の店の仕入れ台帳 15 行)----

def test_合成_束と区分と印():
    r = go("gousei")
    assert (r["行"], r["使った行"], r["rule"], r["見張る先の URL"]) == (15, 15, 7, 5)
    assert r["rule の区分"] == {"1 つ": 4, "複数": 2, "無し": 1}
    assert [r["印"][m] for m in M.SHIRUSHI] == [1, 2, 1, 4, 1]
    assert r["見張る先なしの内訳"] == {"watch_url のキーが無い": 1, "watch_url が null": 2, "watch_url が空の字": 1}
    u = url_of(r, "https://example.com/price/list.xlsx")
    assert (u["rule の数"], u["行"], u["同じ"], u["違う"], u["原本が空"]) == (3, 6, 3, 2, 1)


def test_合成_URLを寄せない():
    r = go("gousei")
    ws = [u["見張る先"] for u in r["URL ごと"]]
    # 末尾の / の有無と、host の大文字・小文字は別の見張る先のまま
    assert "https://example.com/price" in ws and "https://example.com/price/" in ws
    assert "https://EXAMPLE.com/price/list.xlsx" in ws and "https://example.com/price/list.xlsx" in ws
    x = next(x for x in r["rule ごと"] if x["rule"] == "手数料")
    assert x["区分"] == "複数"


def test_崩した表_別枠():
    r = go("kowashita")
    assert (r["行"], r["使った行"]) == (10, 3)
    assert [r["別枠の数"][b] for b in M.BETSU] == [2, 2, 1, 1, 1]


def test_読めない():
    for t in ("{", "[]", '{"rows": 1}'):
        try:
            M.run(t)
        except M.Yomenai:
            continue
        raise AssertionError(t)


def test_検算はどれも合う():
    for d in ("gousei", "kowashita", "shutten"):
        rows = M.load(rd(d))
        assert all(ok for _, ok in M.verify(rows, M.analyze(rows)))


def test_CLIの終了コード(tmp_path):
    def code(p):
        return subprocess.run([sys.executable, str(ROOT / "watch_axis.py"), "--rows", str(p), "--verify"],
                              capture_output=True).returncode
    assert code(FX / "shutten" / "rows.json") == 3
    good = tmp_path / "good.json"
    good.write_text(json.dumps({"rows": [{"rule": "a", "meta": {"watch_url": "https://example.com/a"},
                                          "source_url": "https://example.com/a"}]}), encoding="utf-8")
    assert code(good) == 0
    bad = tmp_path / "bad.json"
    bad.write_text("{", encoding="utf-8")
    assert code(bad) == 2


def test_取りに行かない():
    src = (ROOT / "watch_axis.py").read_text(encoding="utf-8")
    for w in ("urllib", "http.client", "socket", "requests", "open("):
        assert w not in src
