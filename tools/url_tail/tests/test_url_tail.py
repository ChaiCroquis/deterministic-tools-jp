"""url_tail の試験。記事に載せる数はここで == に固定する(値が変われば記事も変える)。"""
from __future__ import annotations

import csv
import io
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import url_tail as M  # noqa: E402

FX = ROOT / "fixtures"


def rd(p: str) -> str:
    return (FX / p).read_text(encoding="utf-8")


def go(gyou: str, kaku: str) -> dict:
    return M.run(rd(gyou), rd(kaku))


def rows_of(res: dict, k: str) -> int:
    return res["区分"][k]["行の数"]


# ---- 写した表(rules_unified.json generated 2026-09-19 から写した 1,681 行)----

def test_写した表_区分ごとの行の数():
    r = go("shutten/gyou.csv", "shutten/kakuchoushi.csv")
    assert r["行の表の行の数"] == 1681
    assert [rows_of(r, k) for k in M.KEYS] == [88, 20, 1079, 33, 458, 3]
    assert [r["区分"][k]["項目の数"] for k in M.KEYS] == [19, 1, 1, 7, 17, 1]
    assert [r["区分"][k]["かたまり"] for k in M.KEYS] == [61, 2, 24, 9, 33, 1]
    assert len(r["かたまり"]) == 130
    assert r["通り数"] == {"説明の字": 55, "URL の字": 18, "host": 6, "項目": 45}


def test_写した表_例の行():
    r = go("shutten/gyou.csv", "shutten/kakuchoushi.csv")
    b = [x for x in r["かたまり"] if x["区分"] == "B"]
    assert sorted((x["字の中のファイル名"][0], x["末尾の名"], x["行の数"]) for x in b) == [
        ("7_kounen.pdf", "20150401-01.html", 10), ("8_kounen.pdf", "20150401-01.html", 10)]
    a = [x for x in r["かたまり"] if x["区分"] == "A" and x["末尾の名"] == "001728499.pdf"]
    assert sum(x["行の数"] for x in a) == 19
    d = {n for x in r["かたまり"] if x["区分"] == "D" for n in x["字の中のファイル名"]}
    assert d == {"mhlw_nenkin_r8_press.pdf", "teigaku.pdf", "juzengaku.pdf"}
    c = [x for x in r["かたまり"] if x["区分"] == "C"]
    assert {x["host"] for x in c} == {"www.mhlw.go.jp"} and {x["項目"] for x in c} == {"地域別最低賃金"}


def test_写した表_host_と項目():
    r = go("shutten/gyou.csv", "shutten/kakuchoushi.csv")
    h = {x["host"]: [x[k] for k in M.KEYS] + [x["合計"]] for x in r["host × 区分"]}
    assert h["www.mhlw.go.jp"] == [88, 0, 1079, 0, 67, 0, 1234]
    assert h["www.kyoukaikenpo.or.jp"] == [0, 0, 0, 0, 346, 0, 346]
    assert h["www.nenkin.go.jp"] == [0, 20, 0, 0, 0, 0, 20]
    assert h["www.hellowork.mhlw.go.jp"] == [0, 0, 0, 0, 39, 0, 39]
    assert h["www.nta.go.jp"] == [0, 0, 0, 0, 5, 0, 5]
    assert h["laws.e-gov.go.jp"] == [0, 0, 0, 0, 1, 0, 1]
    assert h[M.NO_URL] == [0, 0, 0, 33, 0, 3, 36]
    assert r["host × 区分の合計"]["合計"] == 1681
    assert r["区分にまたがる項目"] == ["標準報酬月額等級表_厚年"]
    it = {x["項目"]: x for x in r["項目ごと"]}["標準報酬月額等級表_厚年"]
    assert (it["行の数"], it["E"], it["F"], it["字に名がある行"], it["URL の末尾に名がある行"]) == (4, 1, 3, 0, 1)


def test_写した表_印と別枠():
    r = go("shutten/gyou.csv", "shutten/kakuchoushi.csv")
    assert list(r["補助の印"].values()) == [2, 1, 8, 0]
    assert list(r["別枠の件数"].values()) == [0, 0, 0, 0, 0, 3]
    assert sorted(b["行"]["拡張子"] for b in r["別枠"]) == [".csv", ".json", ".xls"]
    assert all(r["検算"].values())


def test_写した表_拡張子を外した回():
    h = go("shutten/gyou.csv", "shutten/kakuchoushi_html_nashi.csv")
    assert [rows_of(h, k) for k in M.KEYS] == [88, 20, 1079, 33, 458, 3]
    p = go("shutten/gyou.csv", "shutten/kakuchoushi_pdf_nashi.csv")
    assert [rows_of(p, k) for k in M.KEYS] == [0, 0, 1079, 0, 566, 36]
    assert 458 + 88 + 20 == 566 and 3 + 33 == 36


def test_写した表_道具を通さずに数え直す():
    """道具の関数を使わず、写した表を素の字の操作で数え直す。"""
    rows = list(csv.DictReader(io.StringIO(rd("shutten/gyou.csv"))))
    assert len(rows) == 1681
    no_url = sum(1 for x in rows if x["URL の字"] == "")
    slash = sum(1 for x in rows if x["URL の字"].endswith("/"))
    assert (no_url, slash) == (36, 1079)
    same = 0
    for x in rows:
        u = x["URL の字"]
        if u and not u.endswith("/"):
            tail = u.split("?")[0].split("#")[0].rsplit("/", 1)[1]
            if tail in x["説明の字"].replace("(", " ").replace(")", " ").split():
                same += 1
    assert same == 88
    assert len({x["URL の字"] for x in rows}) == 18 and len({x["説明の字"] for x in rows}) == 55


def test_写した表_2回と逆順で同じ指紋():
    g, k = rd("shutten/gyou.csv"), rd("shutten/kakuchoushi.csv")
    v = M.verify(g, k, M.run(g, k))
    assert v == {"1": True, "2": True, "3": True, "4": True, "5": True}
    assert M.sha(M.to_csv(M.run(g, k))) == "3e4cbdd45ed1ed436e08716ec6006ec6922d71295bcdf76477f80fb7191f7bb7"


# ---- 合成の表 ----

def test_合成_区分6つと印4つが出る():
    r = go("gousei/gyou.csv", "gousei/kakuchoushi.csv")
    assert [rows_of(r, k) for k in M.KEYS] == [3, 1, 1, 1, 3, 1]
    assert all(v >= 1 for v in r["補助の印"].values())
    assert list(r["補助の印"].values()) == [1, 1, 1, 2]
    assert r["区分にまたがる項目"] == ["料金"]


def test_合成_符号を戻さず大文字を寄せない():
    r = go("gousei/gyou.csv", "gousei/kakuchoushi.csv")
    e = {x["末尾の名"] for x in r["かたまり"] if x["区分"] == "E"}
    assert "%E6%A1%88%E5%86%85.pdf" in e      # パーセントの符号はそのまま
    assert "price.PDF" in e                   # .PDF は .pdf の登録に当たらない(字の中の名にならない)
    q = {x["末尾の名"]: x for x in r["かたまり"]}
    assert q["photo1.jpg"]["クエリと断片"] and q["terms.html"]["クエリと断片"]


def test_合成_拡張子を外すと区分が移る():
    a = go("gousei/gyou.csv", "gousei/kakuchoushi.csv")
    b = go("gousei/gyou.csv", "gousei/kakuchoushi_pdf_nashi.csv")
    ka = {(x["項目"], x["説明の字"]): x["区分"] for x in a["かたまり"]}
    kb = {(x["項目"], x["説明の字"]): x["区分"] for x in b["かたまり"]}
    moved = {(ka[k], kb[k]) for k in ka if ka[k] != kb[k]}
    assert moved == {("A", "E"), ("B", "E"), ("D", "F")}
    assert [rows_of(b, k) for k in M.KEYS] == [1, 0, 1, 0, 6, 2]


def test_崩した表_別枠6つ():
    r = go("kowashita/gyou.csv", "kowashita/kakuchoushi.csv")
    assert list(r["別枠の件数"].values()) == [1, 2, 1, 1, 2, 1]
    assert sum(rows_of(r, k) for k in M.KEYS) == 1          # 残るのは k01 だけ
    assert all(r["検算"].values())


def test_見出しが違えば止まる():
    try:
        M.run("id,項目\n", rd("gousei/kakuchoushi.csv"))
    except M.InputError:
        return
    raise AssertionError("見出しの違いで止まらない")


def cli(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "url_tail.py"), *args],
                          capture_output=True, text=True, encoding="utf-8")


def test_CLI_終了コード(tmp_path):
    p = cli("--gyou", str(FX / "gousei/gyou.csv"), "--kakuchoushi", str(FX / "gousei/kakuchoushi.csv"), "--verify")
    assert p.returncode == 3 and "検算 5" in p.stdout
    one = tmp_path / "g.csv"
    one.write_text("行の id,項目,説明の字,URL の字,出典\nx1,a,a.pdf,https://h.example/a.pdf,合成\n", encoding="utf-8")
    k = tmp_path / "k.csv"
    k.write_text("拡張子,理由,出典\n.pdf,PDF,合成\n", encoding="utf-8")
    assert cli("--gyou", str(one), "--kakuchoushi", str(k)).returncode == 0
    bad = tmp_path / "bad.csv"
    bad.write_text("id\n1\n", encoding="utf-8")
    assert cli("--gyou", str(bad), "--kakuchoushi", str(k)).returncode == 2


def test_URL_を開く部品を読み込まない():
    src = (ROOT / "url_tail.py").read_text(encoding="utf-8")
    for w in ["urllib.request", "http.client", "import socket", "unquote", "datetime", ".lower()", ".casefold()"]:
        assert w not in src
