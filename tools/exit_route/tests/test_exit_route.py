"""exit_route の試験(合成の fixture だけを使う)。

記事に載せる測定値は、ここで `assert 変数 == 値` として固定している。値が変われば記事も変える。
"""
from __future__ import annotations

import csv
import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FX = ROOT / "fixtures"
sys.path.insert(0, str(ROOT))
import exit_route as ER  # noqa: E402

sys.path.insert(0, str(FX))
from make_fixtures import BROKEN  # noqa: E402

A, B, C, D = ER.CATS
NAMES = ["iriguchi.py", "kazu.py", "kowareta.py", "sonota.py"]


def _files(order=NAMES):
    """kowareta.py だけはディスクに置かず、壊れた字をメモリ上で渡す。"""
    return [(n, BROKEN if n == "kowareta.py" else (FX / "src" / n).read_text(encoding="utf-8")) for n in order]


def _csv(name):
    with open(FX / name, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _run(order=NAMES, selftest=None):
    return ER.run(_files(order), _csv("hier.csv"), _csv("docs.csv"), selftest)


def test_measure_拾う物():
    R, H, Bx = ER.scan(_files())
    assert (len(R), len(H), len(Bx)) == (10, 6, 4)
    numbered = [(h["file"], h["line"], h["number"], h["code"]) for h in H if h["number"] is not None]
    assert numbered == [("iriguchi.py", 11, 2, "not_found"), ("iriguchi.py", 13, 3, "conflict"),
                        ("sonota.py", 9, 4, ""), ("sonota.py", 11, 5, "")]
    k = {(r["file"], r["line"]): r for r in R}
    assert k[("kazu.py", 19)]["msg"] == "同じ行が {len(rows)} 行で競合"     # f 文字列は差し込みを字のまま
    assert k[("iriguchi.py", 19)]["exc"] == "JSONDecodeError"               # json.JSONDecodeError(...) の末尾の名前
    assert k[("iriguchi.py", 8)]["tries"] and not k[("iriguchi.py", 19)]["tries"]
    # 字として読むだけ: 先頭の 1 / 0 は走っていない、対象は import されていない
    assert (FX / "src" / "kazu.py").read_text(encoding="utf-8").startswith("1 / 0")
    assert "kazu" not in sys.modules and "iriguchi" not in sys.modules
    print(f"\n[measure] scan: 合成のソース 4 本から投げ場所 {len(R)} / 受け止め {len(H)}(番号を返す {len(numbered)})/ 別枠 {len(Bx)}")


def test_measure_区分と表():
    res = _run()
    rows = {(o["file"], o["line"]): o for o in res["出力 1"]}
    assert len(rows) == 10
    assert [res["出力 2"]["col_total"][c] for c in ER.CATS] == [2, 4, 3, 1]
    g = res["出力 2"]["grid"]
    assert [sum(g[k].values()) for k in ["0", "1", "2", "3", ER.ROW_UNREG, ER.ROW_NONE]] == [0, 3, 3, 2, 1, 1]
    # 子で受ける(KeyError をそのまま)/ 親で受ける(IndexError を LookupError で)/ 孫で受ける(JSONDecodeError を ValueError で)
    assert (rows[("iriguchi.py", 8)]["number"], rows[("iriguchi.py", 8)]["cat"]) == (2, A)
    assert (rows[("kazu.py", 13)]["number"], rows[("kazu.py", 13)]["cat"]) == (2, B)
    assert (rows[("iriguchi.py", 19)]["number"], rows[("iriguchi.py", 19)]["code"]) == (3, "conflict")
    assert rows[("kazu.py", 19)]["cat"] == A                      # 3 の「競合」と文言の「競合」
    assert (rows[("kazu.py", 24)]["number"], rows[("kazu.py", 24)]["cat"]) == (1, C)   # ArithmeticError の側
    assert rows[("iriguchi.py", 24)]["cat"] == D and rows[("iriguchi.py", 24)]["number"] is None
    assert rows[("sonota.py", 7)]["number"] == 4 and ER.MARKS[3] in rows[("sonota.py", 7)]["marks"]
    assert res["受け止め"] == {"番号を返す": 4, "番号を返さない": 2}
    assert all(c["ok"] for c in res["検算"].values())
    assert res["検算"]["投げ場所の数 = 区分の合計 + 別枠に回った raise"]["式"] == "12 = 10 + 2"
    print("[measure] 区分: (A) 2 / (B) 4 / (C) 3 / (D) 1、番号ごと 0:0 1:3 2:3 3:2 未登録:1 番号なし:1、検算 12 = 10 + 2")


def test_measure_補助の印と別枠():
    res = _run()
    marks = [sum(1 for o in res["出力 1"] if m in o["marks"]) for m in ER.MARKS]
    assert marks == [2, 4, 1, 1]
    assert [res["別枠の件数"][b] for b in ER.BOXES] == [1, 2, 1, 1]
    box = sorted((b["box"], b["file"], b["line"]) for b in res["別枠"])
    assert (ER.BOXES[0], "kowareta.py", "1") in box
    assert (ER.BOXES[1], "kazu.py", "36") in box and (ER.BOXES[1], "kazu.py", "38") in box
    assert (ER.BOXES[3], "sonota.py", "11") in box
    print("[measure] 印: 自己試験 2 / try の外 4 / 登録に無い名前 1 / 文書に無い番号 1、別枠 1 / 2 / 1 / 1")


def test_自己試験の関数を名指しで足せる():
    base = {(o["file"], o["line"]): o for o in _run()["出力 1"]}
    more = {(o["file"], o["line"]): o for o in _run(selftest=["kazu.py::wari"])["出力 1"]}
    assert ER.MARKS[0] not in base[("kazu.py", 24)]["marks"] and ER.MARKS[0] in more[("kazu.py", 24)]["marks"]
    # 印は区分と番号を変えない
    assert all((base[k]["cat"], base[k]["number"]) == (more[k]["cat"], more[k]["number"]) for k in base)


def test_文書の表を外すと印が付き区分は語で決まる():
    docs = [d for d in _csv("docs.csv") if d["number"] != "1"]
    res = ER.run(_files(), _csv("hier.csv"), docs)
    o = {(x["file"], x["line"]): x for x in res["出力 1"]}
    assert ER.MARKS[3] in o[("kazu.py", 24)]["marks"] and o[("kazu.py", 24)]["cat"] == C
    assert res["出力 2"]["rows"] == [0, 2, 3, ER.ROW_UNREG, ER.ROW_NONE]
    assert sum(res["出力 2"]["grid"][ER.ROW_UNREG].values()) == 4


def test_verify_と指紋():
    v = ER.verify(_files(), _csv("hier.csv"), _csv("docs.csv"))
    assert v == {k: True for k in v} and len(v) == 5
    a, b = _run(), _run(list(reversed(NAMES)))
    assert ER.to_csv(a) == ER.to_csv(b)
    h = hashlib.sha256(ER.to_csv(a).encode("utf-8")).hexdigest()
    assert h == ER.sha(ER.to_csv(_run()))
    print(f"[measure] verify 5/5、ファイルの順を逆にしても出力 1 の指紋 {h[:12]} は同じ")


def test_CLI(tmp_path, capsys):
    args = ["--files", *[str(FX / "src" / n) for n in NAMES if n != "kowareta.py"], "--hier", str(FX / "hier.csv"), "--docs", str(FX / "docs.csv")]
    assert ER.main(["route", *args, "--out", str(tmp_path)]) == 0
    assert (tmp_path / "routes.csv").read_text(encoding="utf-8").count("\n") == 11
    assert ER.main(["verify", *args]) == 0
    assert ER.main(["route", "--files", str(FX / "src" / "kazu.py")]) == 2
    bad = tmp_path / "bad.csv"; bad.write_text("number,text\nx,y\n", encoding="utf-8")
    assert ER.main(["route", "--files", str(FX / "src" / "kazu.py"), "--hier", str(FX / "hier.csv"), "--docs", str(bad)]) == 2
    capsys.readouterr()
