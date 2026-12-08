"""inline_nums — 式の字の中に書かれた数を 1 つ 1 行で並べ、数ごとに在り所の区分を付ける。

区分は 4 値:
  A 行の式の字に在り、同じ持ち主の帯の端の列に同じ数が在る
  B 行の式の字に在り、帯の端の列に無い
  C 式の一覧の式の字に在る(持ち主に開始日の欄が無い)
  D 式が呼ぶ登録済みの関数の中に在る

並べて区分を付けたところで止まる。行に移すべきかは返さない。数を書き換えない。式を走らせない。値を出さない。
数の意味や単位を推さない。関数のソースや元の JSON を自分で探しに行かない。日付を読まない。通信しない。
標準ライブラリのみ(csv / json / re / hashlib / argparse / ast / decimal)。
"""
from __future__ import annotations

import argparse
import ast
import csv
import hashlib
import json
import re
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path

# 数え方の登録。利用者が渡すのは名前だけで、道具は利用者の正規表現を受け取らない。
KAZOEKATA = {
    # 前後が英数字と点でない整数か小数。添字の字 '標準報酬月額' の中の字は数に入らない。Decimal(0) の 0 は入る。
    "seisuu_shousuu": r"(?<![\w.])(\d+\.\d+|\d+)(?![\w.])",
}
OKIBA = ("行の式", "式の一覧")
KUBUN = ("A", "B", "C", "D")
KUBUN_NO_IMI = {
    "A": "行の式の字に在り、帯の端の列に同じ数が在る",
    "B": "行の式の字に在り、帯の端の列に無い",
    "C": "式の一覧の式の字に在る(開始日の欄が無い)",
    "D": "式が呼ぶ登録済みの関数の中に在る",
}
SHIRUSHI = ("持ち主の出典の欄に同じ数が在る", "同じ rule の全部の開始日に出る", "同じ rule の一部の開始日にだけ出る",
            "対の登録が在る", "対の rule が入力の欄に無い")
BETSU = ("出典が空", "置き場の種別が 2 つの値以外", "式の字が空", "帯の端の列が数として読めない",
         "登録した関数が式の字に 1 度も出ない", "対の登録の相手がどこにも無い")
H_SHIKI = ["式のid", "置き場", "持ち主", "開始日", "絞り込み", "式の字", "帯の端", "持ち主の出典", "入力の字", "出典"]
H_KANSUU = ["関数", "数", "場所の字", "出典"]
H_TSUI = ["側", "名前", "数", "対のrule", "理由", "出典"]
GAWA = ("式", "関数")


class YomenaiError(Exception):
    """表が読めない(終了コード 2)。"""


def kagi(s: str) -> str:
    """数の字を、比べるための字にする(0.50 と 0.5、5200 と 5200.0 は同じ数)。読めなければ YomenaiError。"""
    try:
        d = Decimal(s.strip())
    except (InvalidOperation, ValueError) as e:
        raise YomenaiError(f"数として読めない: {s!r}") from e
    if not d.is_finite():
        raise YomenaiError(f"数として読めない: {s!r}")
    return format(d.normalize(), "f")


def kazoeru(expr: str, kazoekata: str = "seisuu_shousuu") -> list[tuple[int, str]]:
    """式の字から (何文字目か(1 始まり), 数の字) を取り出す。式は走らせない。"""
    return [(m.start(1) + 1, m.group(1)) for m in re.finditer(KAZOEKATA[kazoekata], expr)]


def yobu(expr: str, name: str) -> list[int]:
    """式の字に、関数の名前 + 開き括弧が出る位置(1 始まり)。"""
    return [m.start() + 1 for m in re.finditer(r"(?<![\w.])" + re.escape(name) + r"\s*\(", expr)]


def hashi(s: str) -> list[str] | None:
    """帯の端の列(; 区切り)を数の列にする。読めない字が在れば None。空は空の列。"""
    out = []
    for part in s.split(";"):
        part = part.strip()
        if not part:
            continue
        try:
            out.append(kagi(part))
        except YomenaiError:
            return None
    return out


def narabu(shiki: list[dict], kansuu: list[dict], tsui: list[dict], kazoekata: str = "seisuu_shousuu") -> dict:
    """4 表(式の字の表 / 関数の中の数の登録表 / 数え方の名前 / 対の登録表)から、出力 1・出力 2・別枠を作る。"""
    if kazoekata not in KAZOEKATA:
        raise YomenaiError(f"登録に無い数え方: {kazoekata}")
    betsu: list[dict] = []

    def otosu(hyou: str, row: dict, riyuu: str) -> None:
        betsu.append({"表": hyou, "理由": riyuu, "行": json.dumps(row, ensure_ascii=False, sort_keys=True)})

    # ① 式の字の表
    ok_shiki: list[dict] = []
    seen: set[str] = set()
    for r in shiki:
        if r["式のid"] in seen:
            raise YomenaiError(f"式の id が 2 行在る: {r['式のid']}")
        seen.add(r["式のid"])
        if not r["出典"].strip():
            otosu("式の字の表", r, BETSU[0])
        elif r["置き場"] not in OKIBA:
            otosu("式の字の表", r, BETSU[1])
        elif not r["式の字"].strip():
            otosu("式の字の表", r, BETSU[2])
        elif hashi(r["帯の端"]) is None:
            otosu("式の字の表", r, BETSU[3])
        else:
            ok_shiki.append(r)
    # ② 関数の中の数の登録表
    ok_kansuu: list[dict] = []
    for r in kansuu:
        kagi(r["数"])
        if not r["出典"].strip():
            otosu("関数の中の数の登録表", r, BETSU[0])
        elif not any(yobu(s["式の字"], r["関数"]) for s in ok_shiki):
            otosu("関数の中の数の登録表", r, BETSU[4])
        else:
            ok_kansuu.append(r)
    if len({(r["関数"], kagi(r["数"]), r["場所の字"]) for r in kansuu}) != len(kansuu):
        raise YomenaiError("関数の中の数の登録表に同じ行が 2 行在る")

    # 出力 1 の骨(区分まで)
    rows: list[dict] = []
    for s in ok_shiki:
        ends = set(hashi(s["帯の端"]) or [])
        for pos, ji in kazoeru(s["式の字"], kazoekata):
            if s["置き場"] == "式の一覧":
                k = "C"
            else:
                k = "A" if kagi(ji) in ends else "B"
            rows.append({"式のid": s["式のid"], "置き場": s["置き場"], "持ち主": s["持ち主"], "開始日": s["開始日"],
                         "絞り込み": s["絞り込み"], "数": ji, "位置": pos, "区分": k, "関数": "", "場所の字": "", "印": []})
        for f in ok_kansuu:
            for pos in yobu(s["式の字"], f["関数"]):
                rows.append({"式のid": s["式のid"], "置き場": s["置き場"], "持ち主": s["持ち主"], "開始日": s["開始日"],
                             "絞り込み": s["絞り込み"], "数": f["数"], "位置": pos, "区分": "D", "関数": f["関数"],
                             "場所の字": f["場所の字"], "印": []})

    # ④ 対の登録表(相手が出力 1 のどこにも無ければ別枠)
    ok_tsui: list[dict] = []
    for r in tsui:
        if r["側"] not in GAWA:
            raise YomenaiError(f"対の登録表の側が決めた値でない: {r['側']}")
        kagi(r["数"])
        if not r["出典"].strip():
            otosu("対の登録表", r, BETSU[0])
            continue
        if r["側"] == "式":
            hit = any(x["区分"] != "D" and x["式のid"] == r["名前"] and kagi(x["数"]) == kagi(r["数"]) for x in rows)
        else:
            hit = any(x["区分"] == "D" and x["関数"] == r["名前"] and kagi(x["数"]) == kagi(r["数"]) for x in rows)
        if hit:
            ok_tsui.append(r)
        else:
            otosu("対の登録表", r, BETSU[5])

    # 補助の印(区分を動かさない)
    by_id = {s["式のid"]: s for s in ok_shiki}
    days_all: dict[str, set[str]] = {}
    days_num: dict[tuple[str, str], set[str]] = {}
    for s in ok_shiki:
        if s["置き場"] == "行の式":
            days_all.setdefault(s["持ち主"], set()).add(s["開始日"])
    for x in rows:
        if x["置き場"] == "行の式" and x["区分"] != "D":
            days_num.setdefault((x["持ち主"], kagi(x["数"])), set()).add(x["開始日"])
    for x in rows:
        s = by_id[x["式のid"]]
        if x["区分"] != "D":
            if kagi(x["数"]) in {kagi(j) for _, j in kazoeru(s["持ち主の出典"], kazoekata)}:
                x["印"].append(SHIRUSHI[0])
            if x["置き場"] == "行の式" and len(days_all[x["持ち主"]]) >= 2:
                same = days_num[(x["持ち主"], kagi(x["数"]))] == days_all[x["持ち主"]]
                x["印"].append(SHIRUSHI[1] if same else SHIRUSHI[2])
            mine = [t for t in ok_tsui if t["側"] == "式" and t["名前"] == x["式のid"] and kagi(t["数"]) == kagi(x["数"])]
        else:
            mine = [t for t in ok_tsui if t["側"] == "関数" and t["名前"] == x["関数"] and kagi(t["数"]) == kagi(x["数"])]
        x["対のrule"] = sorted({t["対のrule"] for t in mine})
        if mine:
            x["印"].append(SHIRUSHI[3])
            if any(t["対のrule"] not in s["入力の字"] for t in mine):
                x["印"].append(SHIRUSHI[4])

    rows.sort(key=lambda x: (OKIBA.index(x["置き場"]), x["持ち主"], x["開始日"], x["絞り込み"], x["式のid"], x["位置"],
                             x["関数"], kagi(x["数"]), x["場所の字"]))
    betsu.sort(key=lambda b: (b["表"], BETSU.index(b["理由"]), b["行"]))

    # 出力 2
    per_shiki = []
    for s in sorted(ok_shiki, key=lambda s: (OKIBA.index(s["置き場"]), s["持ち主"], s["開始日"], s["絞り込み"], s["式のid"])):
        c = {k: sum(1 for x in rows if x["式のid"] == s["式のid"] and x["区分"] == k) for k in KUBUN}
        per_shiki.append({"式のid": s["式のid"], "置き場": s["置き場"], "数の個数": sum(c.values()), **c})
    per_kazu = []
    for key in sorted({kagi(x["数"]) for x in rows}, key=Decimal):
        mine = [x for x in rows if kagi(x["数"]) == key]
        per_kazu.append({"数": key, "個数": len(mine), "出る式の数": len({x["式のid"] for x in mine}),
                         "出る開始日の数": len({x["開始日"] for x in mine if x["置き場"] == "行の式" and x["区分"] != "D"}),
                         "区分": sorted({x["区分"] for x in mine})})
    return {"数え方": kazoekata, "出力1": rows, "式ごと": per_shiki, "数ごと": per_kazu,
            "数が無い式": [p["式のid"] for p in per_shiki if p["数の個数"] == 0], "別枠": betsu,
            "件数": {k: sum(1 for x in rows if x["区分"] == k) for k in KUBUN}}


def render(res: dict) -> str:
    """判定部分を字にする(sha256 を取る対象。入力の行の順に依らない)。"""
    out = [f"■ 数え方 {res['数え方']}", f"■ 並べた数 {len(res['出力1'])} 行"]
    for x in res["出力1"]:
        nushi = " / ".join(v for v in (x["持ち主"], x["開始日"], x["絞り込み"]) if v)
        doko = f"関数 {x['関数']} の中〔{x['場所の字']}〕" if x["区分"] == "D" else f"{x['位置']} 文字目"
        out.append(f"  {x['区分']} {x['数']}  {x['式のid']}〔{nushi}〕 {doko}")
        if x["印"]:
            tsui = f"(対の rule: {' / '.join(x['対のrule'])})" if x["対のrule"] else ""
            out.append(f"     印 {' / '.join(x['印'])}{tsui}")
    out.append("■ 件数 区分 " + " / ".join(f"{k} {res['件数'][k]}" for k in KUBUN))
    for p in res["式ごと"]:
        out.append(f"■ 式ごと {p['式のid']} 数 {p['数の個数']}(" + " / ".join(f"{k} {p[k]}" for k in KUBUN) + ")")
    out.append(f"■ 数が無い式 {len(res['数が無い式'])} 本" + ("" if not res["数が無い式"] else ": " + " / ".join(res["数が無い式"])))
    for p in res["数ごと"]:
        out.append(f"■ 数ごと {p['数']} 個数 {p['個数']} / 出る式 {p['出る式の数']} / 出る開始日 {p['出る開始日の数']} / 区分 {' '.join(p['区分'])}")
    out.append("■ 別枠 " + " / ".join(f"{b} {sum(1 for x in res['別枠'] if x['理由'] == b)}" for b in BETSU))
    for b in res["別枠"]:
        out.append(f"  別枠〔{b['表']}〕{b['理由']}: {b['行']}")
    return "\n".join(out) + "\n"


def sha(res: dict) -> str:
    return hashlib.sha256(render(res).encode("utf-8")).hexdigest()


def motanai_keiro() -> list[str]:
    """道具自身のソースを ast で読み、持たない経路の呼び出しを数える(見るのは自分のソースだけ)。"""
    tree = ast.parse(Path(__file__).read_text(encoding="utf-8"))
    kinshi = {"eval", "exec", "compile", "now", "today"}
    found = []
    for n in ast.walk(tree):
        if isinstance(n, ast.Call):
            name = n.func.id if isinstance(n.func, ast.Name) else n.func.attr if isinstance(n.func, ast.Attribute) else ""
            if name in kinshi:
                found.append(f"{name} ({n.lineno} 行目)")
    return found


def verify(tables: tuple[list[dict], list[dict], list[dict]], res: dict) -> list[tuple[str, bool]]:
    shiki, kansuu, tsui = tables
    kz = res["数え方"]
    out = [("検算 1 判定部分の sha256 を二度取って同じ", sha(narabu(shiki, kansuu, tsui, kz)) == sha(res)),
           ("検算 2 入力の行の順を逆にしても出力の sha256 が同じ", sha(narabu(shiki[::-1], kansuu[::-1], tsui[::-1], kz)) == sha(res))]
    by_id = {s["式のid"]: s for s in shiki}
    fn = sorted({(x["関数"], kagi(x["数"]), x["場所の字"]) for x in res["出力1"] if x["区分"] == "D"})
    good = True
    for p in res["式ごと"]:
        expr = by_id[p["式のid"]]["式の字"]
        good &= p["A"] + p["B"] + p["C"] == len(re.findall(KAZOEKATA[kz], expr))
        good &= p["D"] == sum(len(yobu(expr, f)) for f, _, _ in fn)
    out.append(("検算 3 式ごとに A+B+C = 式の字から取れる数の個数、D = 式の字に出る登録済み関数の中の数の個数", good))
    kara = narabu([{**s, "帯の端": ""} for s in shiki], kansuu, tsui, kz)
    ab = res["件数"]["A"] + res["件数"]["B"]
    out.append(("検算 4 帯の端の列を空にすると A が 0 になり、その分が全部 B に移る",
                kara["件数"]["A"] == 0 and kara["件数"]["B"] >= ab and kara["件数"]["C"] == res["件数"]["C"]
                and all(x["区分"] != "A" for x in kara["出力1"])))
    out.append(("検算 5 道具のソースに、式を走らせる呼び出しと日付を読む呼び出しが 0", motanai_keiro() == []))
    return out


def yomu(path: str | None, head: list[str]) -> list[dict]:
    if not path:
        return []
    try:
        with open(path, encoding="utf-8-sig", newline="") as fh:
            rd = csv.DictReader(fh)
            if rd.fieldnames != head:
                raise YomenaiError(f"見出しが違う: {path}(要る見出し = {','.join(head)})")
            return [{k: (v or "") for k, v in r.items()} for r in rd]
    except OSError as e:
        raise YomenaiError(f"開けない: {path}") from e


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="式の字の中に書かれた数を 1 つ 1 行で並べ、在り所の区分を付ける(行に移すべきかは返さない)")
    ap.add_argument("--shiki", required=True, help="式の字の表(CSV)")
    ap.add_argument("--kansuu", help="関数の中の数の登録表(CSV。無くてもよい)")
    ap.add_argument("--tsui", help="対の登録表(CSV。無くてもよい)")
    ap.add_argument("--kazoekata", default="seisuu_shousuu", choices=sorted(KAZOEKATA), help="数え方の登録の名前")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--verify", action="store_true")
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        tables = (yomu(a.shiki, H_SHIKI), yomu(a.kansuu, H_KANSUU), yomu(a.tsui, H_TSUI))
        res = narabu(*tables, a.kazoekata)
    except YomenaiError as e:
        print(f"読めない: {e}")
        return 2
    if a.json:
        print(json.dumps(res, ensure_ascii=False, indent=1))
    else:
        sys.stdout.write(render(res))
    print(f"sha256 {sha(res)}")
    if a.verify:
        checks = verify(tables, res)
        for name, good in checks:
            print(f"{name}: {'合う' if good else '合わない'}")
        if not all(good for _, good in checks):
            return 4
    miru = res["件数"]["B"] + res["件数"]["C"] + res["件数"]["D"] + len(res["別枠"])
    return 3 if miru else 0


if __name__ == "__main__":
    sys.exit(main())
