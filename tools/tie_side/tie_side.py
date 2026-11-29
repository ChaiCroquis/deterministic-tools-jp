"""tie_side — 金額 × 率 ÷ 割る数 を丸める表について、正確な値と、登録した計算の順ごとの浮動小数点の値を
1 行 1 件で並べ、ずれの向きと、登録した丸めの規則ごとに結果が替わるかを返す。

返さないもの: どの順が正しいか / 勧める順 / 誤差の原因の説明 / 順の点数や順位。
持たない経路: 差を幅で丸めて同じとみなす経路(許容幅の引数は無い)/ 式の文字列を評価する経路 /
ファイルを自分で探しに行く経路 / ネットワーク / 今日の日付。

入力は 3 表(どの行にも出典の欄が要る):
  行の表      id, 金額, 率, 割る数, 出典 [, 例]     金額と割る数は整数の文字列、率は小数の文字列
  順の登録表  順, 式の形, 理由, 出典                 式の形は FORMS(閉じた一覧)から選ぶ 1 つ
  規則の登録表 規則, 半分の扱い, 原文, 出典           半分の扱いは 切り捨て / 切り上げ のどちらか

浮動小数点の演算は `浮動小数点で計算する` の中だけに置く。正確な値の側と丸めの側は Decimal だけで書く
(検算 5 が自分のソースを ast で読んで確かめる)。

標準ライブラリのみ(csv / json / decimal / math / hashlib / argparse / ast / re / sys / pathlib)。
使い方: python tie_side.py --rows rows.csv --orders orders.csv --rules rules.csv [--verify] [--all] [--json]
"""
from __future__ import annotations

import argparse
import ast
import csv
import hashlib
import json
import math
import re
import sys
from dataclasses import dataclass, field
from decimal import ROUND_FLOOR, ROUND_HALF_DOWN, ROUND_HALF_UP, Context, Decimal, DecimalException, Inexact
from pathlib import Path

# 式の形の閉じた一覧。ここに無い形は別枠へ行く(文字列を式として評価しない)
FORMS = (
    "金額*率/割る数",
    "金額/割る数*率",
    "金額*(率/割る数)",
    "金額*百分率/100/割る数",
    "金額*(百分率/100)/割る数",
    "金額*百分率/(割る数*100)",
    "金額*(百分率/(割る数*100))",
    "金額*(率*100)/(割る数*100)",
)
HALF = {"切り捨て": ROUND_HALF_DOWN, "切り上げ": ROUND_HALF_UP}
KUBUN = ("A", "B", "C", "D")
KUBUN_TEXT = {
    "A": "浮動小数点の値が正確な値と同じ",
    "B": "浮動小数点の値が正確な値より下",
    "C": "浮動小数点の値が正確な値より上",
    "D": "計算できない",
}
REASONS = (
    "数として読めない",
    "出典が空",
    "式の形が一覧に無い",
    "ちょうど半分の扱いが 2 つの値以外",
    "同じ行の id が 2 行",
    "割る数が 0",
)
CHANGE = ("替わらない", "1 多い", "1 少ない", "それ以外")
ROW_COLS = ("id", "金額", "率", "割る数", "出典")
ORDER_COLS = ("順", "式の形", "理由", "出典")
RULE_COLS = ("規則", "半分の扱い", "原文", "出典")

# 正確な値の側の文脈。割り切れない(有限の小数で書けない)ときは Inexact を例外にして区分 D にする
CTX = Context(prec=400, traps=[Inexact])
CTX_R = Context(prec=400)   # 丸めの側(丸めは値を落とすので Inexact を例外にしない)
ONE = Decimal(1)
HUNDRED = Decimal(100)
HALF_FRAC = Decimal("0.5")
FLOAT_FUNC = "浮動小数点で計算する"


class TableError(Exception):
    """表が読めない(列が足りない・ファイルが無い)。終了コード 2。"""


def 浮動小数点で計算する(form: str, kingaku: str, ritsu: str, hyakubun: str, waru: str):
    """この関数の中だけが浮動小数点。文字列を受け取り、(repr の文字列, その値を正確に写した Decimal) を返す。

    有限の値にならないときは None。浮動小数点の値はこの関数の外へ出さない。
    """
    m, r, p, d = float(kingaku), float(ritsu), float(hyakubun), float(waru)
    if not (math.isfinite(m) and math.isfinite(r) and math.isfinite(p) and math.isfinite(d)):
        return None
    if form == "金額*率/割る数":
        v = m * r / d
    elif form == "金額/割る数*率":
        v = m / d * r
    elif form == "金額*(率/割る数)":
        v = m * (r / d)
    elif form == "金額*百分率/100/割る数":
        v = m * p / 100 / d
    elif form == "金額*(百分率/100)/割る数":
        v = m * (p / 100) / d
    elif form == "金額*百分率/(割る数*100)":
        v = m * p / (d * 100)
    elif form == "金額*(百分率/(割る数*100))":
        v = m * (p / (d * 100))
    elif form == "金額*(率*100)/(割る数*100)":
        v = m * (r * 100) / (d * 100)
    else:
        return None
    if not math.isfinite(v):
        return None
    return repr(v), Decimal(v)


def _plain(x: Decimal) -> str:
    s = format(x, "f")
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return s if s not in ("", "-0") else "0"


def _exact(kingaku: str, ritsu: str, waru: str):
    """正確な値(Decimal)。有限の小数で書けないときは None。"""
    try:
        return CTX.divide(CTX.multiply(Decimal(kingaku), Decimal(ritsu)), Decimal(waru))
    except DecimalException:
        return None


def _percent(ritsu: str):
    try:
        return CTX.multiply(Decimal(ritsu), HUNDRED)
    except DecimalException:
        return None


def _marume(x: Decimal, mode: str) -> int:
    return int(x.quantize(ONE, rounding=mode, context=CTX_R))


def _is_half(x: Decimal) -> bool:
    return CTX.subtract(x, x.to_integral_value(rounding=ROUND_FLOOR, context=CTX_R)) == HALF_FRAC


@dataclass
class Result:
    gyou: list = field(default_factory=list)      # 出力 1: 行 × 順
    marume: list = field(default_factory=list)    # 出力 2: 行 × 順 × 規則
    kensuu: list = field(default_factory=list)    # 出力 3: 順 × 規則ごとの件数
    betsuwaku: list = field(default_factory=list)  # 別枠(理由 6 つ)
    rows_total: int = 0
    rows_used: int = 0
    orders_used: int = 0
    rules_used: int = 0

    def judgement(self) -> dict:
        return {"行ごと": self.gyou, "丸め": self.marume, "件数": self.kensuu, "別枠": self.betsuwaku,
                "行の表": self.rows_total, "使った行": self.rows_used}

    @property
    def sha256(self) -> str:
        blob = json.dumps(self.judgement(), ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def _dups(items: list, key: str) -> set:
    seen, dup = set(), set()
    for it in items:
        k = (it.get(key) or "").strip()
        if k in seen:
            dup.add(k)
        seen.add(k)
    return dup


def _need(items: list, cols: tuple, name: str) -> None:
    for it in items:
        miss = [c for c in cols if c not in it]
        if miss:
            raise TableError(f"{name}に列が足りない: {' '.join(miss)}")


def run(rows: list, orders: list, rules: list) -> Result:
    """3 表(dict のリスト。値は全て文字列)を受け取り、並べた結果を返す。"""
    _need(rows, ROW_COLS, "行の表")
    _need(orders, ORDER_COLS, "順の登録表")
    _need(rules, RULE_COLS, "規則の登録表")
    res = Result(rows_total=len(rows))
    bw = res.betsuwaku

    def out(table: str, ident: str, reason: str, value: str) -> None:
        bw.append({"表": table, "id": ident, "理由": reason, "値": value})

    # 順の登録
    ok_orders = []
    dup = _dups(orders, "順")
    for o in orders:
        oid = (o["順"] or "").strip()
        if oid in dup:
            out("順", oid, "同じ行の id が 2 行", o["式の形"])
        elif not (o["出典"] or "").strip():
            out("順", oid, "出典が空", o["式の形"])
        elif o["式の形"] not in FORMS:
            out("順", oid, "式の形が一覧に無い", o["式の形"])
        else:
            ok_orders.append((oid, o["式の形"]))
    ok_orders.sort()

    # 規則の登録
    ok_rules = []
    dup = _dups(rules, "規則")
    for u in rules:
        uid = (u["規則"] or "").strip()
        if uid in dup:
            out("規則", uid, "同じ行の id が 2 行", u["半分の扱い"])
        elif not (u["出典"] or "").strip():
            out("規則", uid, "出典が空", u["半分の扱い"])
        elif u["半分の扱い"] not in HALF:
            out("規則", uid, "ちょうど半分の扱いが 2 つの値以外", u["半分の扱い"])
        else:
            ok_rules.append((uid, u["半分の扱い"]))
    ok_rules.sort()

    # 行の表
    ok_rows = []
    dup = _dups(rows, "id")
    for r in rows:
        rid = (r["id"] or "").strip()
        m, t, d = (r["金額"] or "").strip(), (r["率"] or "").strip(), (r["割る数"] or "").strip()
        if rid in dup:
            out("行", rid, "同じ行の id が 2 行", f"{m} {t} {d}")
        elif not (r["出典"] or "").strip():
            out("行", rid, "出典が空", f"{m} {t} {d}")
        elif not re.fullmatch(r"[0-9]+", m, re.A):
            out("行", rid, "数として読めない", f"金額 {m}")
        elif not re.fullmatch(r"[0-9]+(\.[0-9]+)?", t, re.A):
            out("行", rid, "数として読めない", f"率 {t}")
        elif not re.fullmatch(r"[0-9]+", d, re.A):
            out("行", rid, "数として読めない", f"割る数 {d}")
        elif Decimal(d) == 0:
            out("行", rid, "割る数が 0", d)
        else:
            ok_rows.append((rid, m, t, d, bool((r.get("例") or "").strip())))
    ok_rows.sort()
    bw.sort(key=lambda b: (b["表"], b["id"], b["理由"], b["値"]))
    res.rows_used, res.orders_used, res.rules_used = len(ok_rows), len(ok_orders), len(ok_rules)

    # 行ごとの正確な値(順に依らない)
    exact = {}
    for rid, m, t, d, rei in ok_rows:
        ex = _exact(m, t, d)
        pc = _percent(t)
        exact[rid] = (ex, pc, ex is not None and _is_half(ex))

    for oid, form in ok_orders:
        per_rule = {uid: {"替わらない": 0, "1 多い": 0, "1 少ない": 0, "それ以外": 0, "半分でない行で替わった": 0}
                    for uid, _ in ok_rules}
        cnt = {k: 0 for k in KUBUN}
        half_cnt = {k: 0 for k in KUBUN}
        half_n = 0
        rounded = {uid: [] for uid, _ in ok_rules}
        for rid, m, t, d, rei in ok_rows:
            ex, pc, half = exact[rid]
            got = None if ex is None or pc is None else 浮動小数点で計算する(form, m, t, _plain(pc), d)
            if got is None:
                kubun, fp_repr, fp_dec = "D", "", None
            else:
                fp_repr, fp_dec = got
                kubun = "A" if fp_dec == ex else ("B" if fp_dec < ex else "C")
            cnt[kubun] += 1
            if half:
                half_n += 1
                half_cnt[kubun] += 1
            res.gyou.append({"順": oid, "id": rid, "正確な値": "" if ex is None else _plain(ex),
                             "浮動小数点の値": fp_repr, "区分": kubun, "ちょうど半分": half, "例": rei})
            if kubun == "D":
                continue
            for uid, how in ok_rules:
                a, b = _marume(ex, HALF[how]), _marume(fp_dec, HALF[how])
                diff = b - a
                kawari = "替わらない" if diff == 0 else "1 多い" if diff == 1 else "1 少ない" if diff == -1 else "それ以外"
                per_rule[uid][kawari] += 1
                if kawari != "替わらない" and not half:
                    per_rule[uid]["半分でない行で替わった"] += 1
                rounded[uid].append({"順": oid, "規則": uid, "id": rid, "区分": kubun, "正確な値を丸めた結果": a,
                                     "浮動小数点の値を丸めた結果": b, "替わったか": kawari})
        for uid, _ in ok_rules:
            res.marume.extend(rounded[uid])
            res.kensuu.append({"順": oid, "式の形": form, "規則": uid, "行数": len(ok_rows), "ちょうど半分の行数": half_n,
                               "A": cnt["A"], "B": cnt["B"], "C": cnt["C"], "D": cnt["D"],
                               "半分の A": half_cnt["A"], "半分の B": half_cnt["B"], "半分の C": half_cnt["C"],
                               **per_rule[uid]})
        if not ok_rules:
            res.kensuu.append({"順": oid, "式の形": form, "規則": "", "行数": len(ok_rows), "ちょうど半分の行数": half_n,
                               "A": cnt["A"], "B": cnt["B"], "C": cnt["C"], "D": cnt["D"],
                               "半分の A": half_cnt["A"], "半分の B": half_cnt["B"], "半分の C": half_cnt["C"]})
    return res


def count_source(source: str) -> dict:
    """検算 5 の中身。ソースを ast で読み、順の関数の外の浮動小数点の演算と、禁じた呼び出しを数える。

    浮動小数点の演算として数えるもの = float(...) の呼び出し / 小数のリテラル / `/` の演算 / math.* の参照。
    """
    tree = ast.parse(source)
    inside = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == FLOAT_FUNC:
            inside = {id(n) for n in ast.walk(node)}
    outside_float = banned = inside_ops = 0
    for node in ast.walk(tree):
        is_fp = (
            (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "float")
            or (isinstance(node, ast.Constant) and type(node.value) is float)
            or (isinstance(node, (ast.BinOp, ast.AugAssign)) and isinstance(node.op, (ast.Div, ast.Pow)))
            or (isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == "math")
        )
        if is_fp:
            if id(node) in inside:
                inside_ops += 1
            else:
                outside_float += 1
        if isinstance(node, ast.Call):
            name = node.func.id if isinstance(node.func, ast.Name) else getattr(node.func, "attr", "")
            if name in ("eval", "exec", "compile", "round"):
                banned += 1
    return {"順の関数の外の浮動小数点の演算": outside_float, "順の関数の中の浮動小数点の演算": inside_ops,
            "eval / exec / compile / round の呼び出し": banned}


def verify(rows: list, orders: list, rules: list, res: Result) -> list:
    """検算 5 つ。(名前, 合うか) のリスト。"""
    checks = []
    checks.append(("二度走りの sha256 が同じ", run(rows, orders, rules).sha256 == res.sha256))
    checks.append(("行の表の行順を逆にしても同じ", run(list(reversed(rows)), orders, rules).sha256 == res.sha256))
    checks.append(("順 × 規則ごとに A+B+C = 使った行数 − D", all(
        k["A"] + k["B"] + k["C"] == res.rows_used - k["D"] for k in res.kensuu)))
    checks.append(("区分 A の行は、どの規則でも替わらない", all(
        m["替わったか"] == "替わらない" for m in res.marume if m["区分"] == "A")))
    c = count_source(Path(__file__).read_text(encoding="utf-8"))
    checks.append(("道具のソースで、順の関数の外の浮動小数点の演算が 0、eval / exec / compile / round の呼び出しが 0",
                   c["順の関数の外の浮動小数点の演算"] == 0 and c["eval / exec / compile / round の呼び出し"] == 0
                   and c["順の関数の中の浮動小数点の演算"] > 0))
    return checks


def environment() -> str:
    v, fi = sys.version_info, sys.float_info
    return (f"Python {v.major}.{v.minor}.{v.micro} / 浮動小数点 基数 {fi.radix}・仮数 {fi.mant_dig} 桁・"
            f"十進 {fi.dig} 桁(この環境で 1 回数えた値。ほかの環境の結果ではない)")


def read_csv(path) -> list:
    try:
        with open(path, encoding="utf-8-sig", newline="") as f:
            return [dict(r) for r in csv.DictReader(f)]
    except OSError as e:
        raise TableError(f"読めない: {path}({e.__class__.__name__})") from e


def render(res: Result, show_all: bool = False) -> str:
    L = []
    by = {}
    for g in res.gyou:
        by.setdefault(g["順"], []).append(g)
    mar = {}
    for m in res.marume:
        mar.setdefault((m["順"], m["id"]), []).append(m)
    forms = {k["順"]: k["式の形"] for k in res.kensuu}
    for oid in sorted(by):
        L.append(f"■ 順 {oid}(式の形: {forms[oid]})")
        for n, k in enumerate(k for k in res.kensuu if k["順"] == oid):
            if n == 0:
                L.append(f"  件数 | 行 {k['行数']} | ちょうど半分 {k['ちょうど半分の行数']}"
                         f"(A {k['半分の A']} / B {k['半分の B']} / C {k['半分の C']})"
                         f" | 全体 A {k['A']} / B {k['B']} / C {k['C']} / D {k['D']}")
            if k["規則"]:
                L.append(f"  規則 {k['規則']} | 替わらない {k['替わらない']} / 1 多い {k['1 多い']} / 1 少ない {k['1 少ない']}"
                         f" / それ以外 {k['それ以外']} | 半分でない行で替わった {k['半分でない行で替わった']}")
        for g in by[oid]:
            ms = mar.get((oid, g["id"]), [])
            changed = any(m["替わったか"] != "替わらない" for m in ms)
            if not (show_all or g["例"] or changed or g["区分"] == "D"):
                continue
            marks = ("半分 " if g["ちょうど半分"] else "") + ("例 " if g["例"] else "")
            tail = " | ".join(f"{m['規則']} {m['正確な値を丸めた結果']} → {m['浮動小数点の値を丸めた結果']} {m['替わったか']}" for m in ms)
            L.append(f"      {g['区分']} | {g['id']} | 正確な値 {g['正確な値']} | 浮動小数点の値 {g['浮動小数点の値']}"
                     f" | {marks}| {tail}")
    L.append(f"■ 別枠 {len(res.betsuwaku)} 件")
    for b in res.betsuwaku:
        L.append(f"      {b['表']} | {b['id']} | {b['理由']} | {b['値']}")
    L.append(f"■ 行の表 {res.rows_total} 行(使った行 {res.rows_used} / 別枠 {res.rows_total - res.rows_used})"
             f"/ 順 {res.orders_used} / 規則 {res.rules_used}")
    L.append("■ 持たせていないもの: 正しい順 / 勧める順 / 順の点数 / 差の許容幅 / 誤差の原因の文")
    L.append(f"■ 環境 {environment()}")
    L.append(f"sha256 {res.sha256}")
    return "\n".join(L)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="正確な値と、計算の順ごとの浮動小数点の値を 1 行 1 件で並べる")
    ap.add_argument("--rows", required=True, help="行の表(CSV)")
    ap.add_argument("--orders", required=True, help="計算の順の登録表(CSV)")
    ap.add_argument("--rules", required=True, help="丸めの規則の登録表(CSV)")
    ap.add_argument("--verify", action="store_true", help="検算 5 つを走らせる")
    ap.add_argument("--all", action="store_true", help="替わらなかった行も全部出す")
    ap.add_argument("--json", action="store_true", help="判定部分を JSON で出す")
    a = ap.parse_args(argv)
    try:
        rows, orders, rules = read_csv(a.rows), read_csv(a.orders), read_csv(a.rules)
        res = run(rows, orders, rules)
    except TableError as e:
        print(f"表が読めない: {e}", file=sys.stderr)
        return 2
    if a.json:
        print(json.dumps({**res.judgement(), "sha256": res.sha256, "環境": environment()}, ensure_ascii=False, indent=1))
    else:
        print(render(res, a.all))
    if a.verify:
        bad = False
        for i, (name, ok) in enumerate(verify(rows, orders, rules, res), 1):
            print(f"検算 {i} {name}: {'合う' if ok else '合わない'}")
            bad = bad or not ok
        if bad:
            return 4
    clean = not res.betsuwaku and all(k["B"] == 0 and k["C"] == 0 and k["D"] == 0 for k in res.kensuu)
    return 0 if clean else 3


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
