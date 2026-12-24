"""call_day の例のテスト。記事に載せる数は test_measure_* が assert で固定する(値が変われば記事も直す)。

fixture は全て合成。rule の名前・地域・年齢の帯は架空で、実在の数表の行は入っていない。
"""
from __future__ import annotations

import ast
import copy
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FX = ROOT / "fixtures"
sys.path.insert(0, str(ROOT))
import call_day as CD  # noqa: E402

A, B, C, D = CD.CATS
M1, M2, M3 = CD.MARKS


def load():
    return CD.read_rows(FX / "rows.csv"), CD.read_calls(FX / "calls.csv"), CD.read_marks(FX / "marks.csv")


def res():
    return CD.split(*load())


def ivs(r, cid):
    return [(x["start"], x["end"], x["answer"]) for x in r["区間"] if x["call_id"] == cid]


def call(r, cid):
    return next(o for o in r["呼び出し"] if o["call_id"] == cid)


def test_measure_入力と区分():
    r = res()
    assert r["入力"] == {"行の表の行数": 15, "呼び出しの表の行数": 15, "仮置きの印の登録表の行数": 3}
    assert r["区分ごとの本数"] == {A: 5, B: 2, C: 2, D: 1}
    assert r["別枠に回った呼び出し"] == 5
    assert r["線の上に在る呼び出し"] == "5/15"
    assert [v["件数"] for v in r["呼び出しの別枠"].values()] == [1, 2, 1, 1]
    assert [v["件数"] for v in r["行の表の別枠"].values()] == [1, 2, 1, 1]
    assert r["印ごとの本数"] == {M1: 4, M2: 2, M3: 1}
    assert len(r["区間"]) == 21
    print(f"\n[measure] 行の表 15 行 / 呼び出し 15 行 / 仮置きの印 3 行。区分は (A) 5 / (B) 2 / (C) 2 / (D) 1、"
          f"別枠に回った呼び出しは 5 本(出典が空 1 / 同じ id 2 / rule が無い 1 / basis が無い 1)。"
          f"行の表の別枠は [1, 2, 1, 1]。印は 4 / 2 / 1。呼び出し × 区間の表は 21 行")


def test_measure_検算3本():
    r = res()
    assert r["検算"] == {
        "呼び出しの本数 = 区分の合計 + 別枠に回った本数": "15 = 15 ok",
        "呼び出し × 区間の表の行数 = 区間の数の合計": "21 = 21 ok",
        "rule × 区分の表の合計 = 呼び出しごとの行数": "10 = 10 ok",
    }
    assert r["検算が通る"] is True
    tot = r["rule × 区分"][-1]
    assert tot == {"rule": "合計", A: 5, B: 2, C: 2, D: 1, "合計": 10}
    print("[measure] 検算 3 本: 15 = 15 / 21 = 21 / 10 = 10")


def test_measure_区間と答え():
    r = res()
    assert ivs(r, "K01") == [("-INF", "2025-04-01", "該当なし"), ("2025-04-01", "INF", "X02")]
    assert ivs(r, "K05") == [("-INF", "2025-03-15", "該当なし"), ("2025-03-15", "2026-01-20", "X05"),
                             ("2026-01-20", "INF", "X04")]
    assert ivs(r, "K06") == [("-INF", "2025-04-01", "該当なし"), ("2025-04-01", "2025-10-01", "X07"),
                             ("2025-10-01", "INF", "競合:X07|X08")]
    assert ivs(r, "K08") == [("-INF", "2025-04-01", "該当なし"), ("2025-04-01", "2026-04-01", "X09"),
                             ("2026-04-01", "INF", "該当なし")]
    assert ivs(r, "K04") == [("-INF", "INF", "該当なし")]
    assert call(r, "K05")["答えの種類の数"] == 3 and call(r, "K05")["印"] == [M1, M2]
    assert call(r, "K08")["印"] == [M3]
    print("[measure] 省いた K05 は区間 3 つで答え 3 種類(該当なし → X05 → X04)、"
          "K06 は 3 区間目が競合 X07|X08(どれとも決めない)、K08 は最後の区間が該当なし")


def test_measure_渡した日付():
    r = res()
    assert call(r, "K02")["区分"] == C and call(r, "K02")["渡した日付の区間の答え"] == "X02"
    assert call(r, "K03")["区分"] == C and call(r, "K03")["渡した日付の区間の答え"] == "該当なし"
    assert call(r, "K09")["区分"] == D and call(r, "K09")["渡した日付の区間の答え"] == ""
    # 渡した日付の違う 2 本でも、区間の割り方は同じ(日付は区間を 1 つ選ぶだけ)
    assert ivs(r, "K02") == ivs(r, "K03") == ivs(r, "K01")
    print("[measure] 渡した 2025-05-01 は X02、2025-01-01 は該当なし。区間の割り方は省いた K01 と同じ 2 区間")


def test_measure_字を寄せない():
    r = res()
    # 全角の ６２ は整数の形でないので範囲に入らない → 当たる行 0、(B)
    assert call(r, "K15")["区分"] == B and call(r, "K15")["当たる行の数"] == 0
    rows, calls, marks = load()
    extra = [{"call_id": f"Z{i}", "rule": "架空料率_甲", "case": cs, "as_of": "", "source": "合成"}
             for i, cs in enumerate(["基準日=2025-06-01 地域=北 ", "基準日=2025-06-01 地域=ｷﾀ",
                                     "基準日=2025-06-01 地域=北　", "基準日=２０２５-06-01 地域=北"])]
    r2 = CD.split(rows, extra, marks)
    hits = [o["当たる行の数"] for o in r2["呼び出し"]]
    outs = r2["別枠に回った呼び出し"]
    assert hits == [1, 0, 0] and outs == 1
    print("[measure] 地域の字が半角カナ・後ろに全角の空白・基準日が全角数字の 3 通りは当たらない(0 行 / 0 行 / 別枠 1)。"
          "末尾の半角の空白は区切りなので当たる。全角の ６２ も範囲に入らない")


def test_measure_行順と指紋():
    rows, calls, marks = load()
    base = CD.split(rows, calls, marks)
    perms = [list(reversed(rows)), rows[1:] + rows[:1], rows[5:] + rows[:5],
             sorted(rows, key=lambda r: r["valid_to"]), sorted(rows, key=lambda r: r["source"])]
    same = sum(1 for p in perms if CD.split(p, calls, marks)["区間"] == base["区間"])
    assert same == 5
    f1, f2 = CD.fingerprints(CD.render(base)), CD.fingerprints(CD.render(CD.split(rows, calls, marks)))
    assert f1 == f2 and len(f1) == 4
    assert f1["kekka.json"][:12] == "c7f612d11e8e"
    ok = CD.verify(rows, calls, marks)
    assert len(ok) == 5 and all(ok.values())
    print(f"[measure] 行順を 5 通りに並べ替えても区間と答えが同じ(5/5)。2 回走らせて 4 ファイルの指紋が同じ"
          f"(kekka.json の先頭 12 桁 {f1['kekka.json'][:12]})。verify 5 つとも通る")


def test_入力を書き換えない():
    rows, calls, marks = load()
    before = copy.deepcopy((rows, calls, marks))
    CD.split(rows, calls, marks)
    assert (rows, calls, marks) == before


def test_rows_合成のjson():
    rows = CD.rows_from_unified(FX / "unified.json", "unified.json")
    assert [r["row_id"] for r in rows] == ["R0000", "R0001", "R0002"]
    assert rows[2]["selector"] == '{"年齢": [60, 65]}' and rows[0]["source"] == "unified.json rows[0]"
    assert "payload" not in rows[0] and "meta" not in rows[0]
    s = CD.rows_summary(rows)
    assert s["行の数"] == 3 and s["known_to が INF の行"] == 3
    assert s["known_from が valid_from と別の字の行"] == 1 and s["その行の known_from の字"] == ["2026-01-20"]
    print("[measure] rows: 合成の json 3 行を写すと、known_from が valid_from と別の字の行は 1 行。payload と meta は写さない")


def test_コマンドの終了コード(tmp_path):
    py = [sys.executable, "-X", "utf8", str(ROOT / "call_day.py")]
    fx = [str(FX / "rows.csv"), str(FX / "calls.csv"), str(FX / "marks.csv")]
    shas = {p: hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in fx}
    codes = []
    codes.append(subprocess.run(py + ["split", *fx, "--out", str(tmp_path / "o")], capture_output=True).returncode)
    codes.append(subprocess.run(py + ["verify", *fx], capture_output=True).returncode)
    codes.append(subprocess.run(py + ["rows", str(FX / "unified.json"), "-o", str(tmp_path / "r.csv")],
                                capture_output=True).returncode)
    bad = tmp_path / "bad.csv"
    bad.write_text("id,rule\nK1,x\n", encoding="utf-8")
    codes.append(subprocess.run(py + ["split", str(FX / "rows.csv"), str(bad), str(FX / "marks.csv")],
                                capture_output=True).returncode)
    assert codes == [0, 0, 0, 2]
    assert sorted(p.name for p in (tmp_path / "o").iterdir()) == \
        ["calls_out.csv", "intervals.csv", "kekka.json", "rule_by_cat.csv"]
    k = json.loads((tmp_path / "o" / "kekka.json").read_text(encoding="utf-8"))
    for name, h in k["sha256"].items():
        assert hashlib.sha256((tmp_path / "o" / name).read_bytes()).hexdigest() == h
    assert {p: hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in fx} == shas
    print("[measure] 終了コードは split 0 / verify 0 / rows 0 / 見出しが違う表 2。書き出した 3 つの csv の指紋は "
          "kekka.json の sha256 と一致。走らせる前後で入力 3 ファイルの sha256 は同じ")


def test_持たない経路():
    src = (ROOT / "call_day.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    mods = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            mods |= {a.name.split(".")[0] for a in n.names}
        elif isinstance(n, ast.ImportFrom):
            mods.add((n.module or "").split(".")[0])
    assert mods == {"__future__", "argparse", "csv", "hashlib", "io", "json", "sys", "datetime", "pathlib"}
    attrs = {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)}
    names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
    for bad in ("today", "now", "utcnow", "time", "subprocess", "urlopen", "payload"):
        assert bad not in attrs and bad not in names, bad
    for bad in ("eval", "exec", "float", "round", "compile"):
        assert bad not in names, bad
    floats = [n for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, float)]
    assert floats == []
    ap_args = [n.args[0].value for n in ast.walk(tree) if isinstance(n, ast.Call)
               and getattr(n.func, "attr", "") == "add_argument" and isinstance(n.args[0], ast.Constant)]
    assert not any(a in ap_args for a in ("--as-of", "--today", "--fill", "--recommend"))
    assert len(CD.NOT_HAVE) == 6
    print(f"[measure] 部品が import している module は {len(mods) - 1} 個(__future__ を除く)で、today / now / "
          f"eval / exec / float / round / 通信 / subprocess の呼び出しと小数の定数は 0 件。日付を補う引数は無く、"
          f"「持たない経路」は {len(CD.NOT_HAVE)} 行")
