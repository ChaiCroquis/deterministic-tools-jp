"""row_grain — 行 1 本ごとに「その行が中に持つ単位の数」を、登録した数え方ごとに数え、項目ごとの合計と順を左右に並べる。

数え方の形は、道具が持つ閉じた一覧の 4 つから選ぶ:
  行を 1 と数える
  指定した配列の要素を数え、配列が無い行は 1 と数える
  中身の整数と小数を数える(真偽の値・文字列・null は数えない)
  中身の葉をすべて数える

並べたところで止まる。どの数え方が大きさとして正しいかは返さない。行を分けろ / まとめろと言わない。
値を読み替えない。値を計算しない。文字列の中の数は開かない。値の意味や単位を返さない。
ファイルを自分で探しに行かない。通信しない。日付を読まない。
標準ライブラリのみ(csv / json / hashlib / argparse / ast / decimal)。
"""
from __future__ import annotations

import argparse
import ast
import csv
import hashlib
import json
import sys
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

K_GYOU = "行を 1 と数える"
K_HAIRETSU = "指定した配列の要素を数え、配列が無い行は 1 と数える"
K_KAZU = "中身の整数と小数を数える(真偽の値・文字列・null は数えない)"
K_HA = "中身の葉をすべて数える"
KATACHI = (K_GYOU, K_HAIRETSU, K_KAZU, K_HA)   # 閉じた一覧。利用者の式や正規表現は受け取らない
BETSU = ("出典が空", "中身が JSON として読めない", "数え方の形が一覧に無い", "配列の欄の名前が空なのに配列を数える形",
         "同じ行の id が 2 行", "指定した欄が配列でない行")
SHIRUSHI = ("数の個数が 0 の行", "指定した配列を持つ行", "同じ項目の中に数が違う行が在る")
H_GYOU = ["行のid", "項目", "種別", "中身", "出典"]
H_KAZOEKATA = ["数え方のid", "形", "配列の欄", "理由", "出典"]


class YomenaiError(Exception):
    """表が読めない(終了コード 2)。"""


def _dame(s: str):
    raise ValueError(f"数として読めない字: {s}")


def hiraku(nakami: str):
    """中身の字を JSON として読む。小数は Decimal のまま持つ(値は計算しない)。読めなければ ValueError。"""
    return json.loads(nakami, parse_float=Decimal, parse_constant=_dame)


def ha(v) -> list:
    """中身の葉(入れ物でない値)を並べる。文字列は開かない。空の入れ物は葉を持たない。"""
    if isinstance(v, dict):
        return [x for c in v.values() for x in ha(c)]
    if isinstance(v, list):
        return [x for c in v for x in ha(c)]
    return [v]


def kazoeru(v, katachi: str, ran: str) -> int | None:
    """行 1 本の中身を、数え方の形 1 つで数える。指定した欄が配列でないときは None。"""
    if katachi == K_GYOU:
        return 1
    if katachi == K_HAIRETSU:
        if not isinstance(v, dict) or ran not in v:
            return 1
        return len(v[ran]) if isinstance(v[ran], list) else None
    if katachi == K_KAZU:
        return sum(1 for x in ha(v) if isinstance(x, (int, Decimal)) and not isinstance(x, bool))
    return len(ha(v))


def motsu(v, ran: str) -> bool:
    return isinstance(v, dict) and isinstance(v.get(ran), list)


def wariai(bunshi: int, bunbo: int) -> str:
    """百分率を小数 1 桁の字にする(四捨五入)。百分率を作るのはここだけ。"""
    if bunbo == 0:
        return "-"
    return str((Decimal(bunshi) * 100 / Decimal(bunbo)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)) + "%"


def narabu(gyou: list[dict], kazoekata: list[dict]) -> dict:
    """2 表(行の表 / 数え方の登録表)から、出力 1〜3 と別枠を作る。"""
    betsu: list[dict] = []

    def otosu(hyou: str, row: dict, riyuu: str) -> None:
        betsu.append({"表": hyou, "理由": riyuu, "行": json.dumps(row, ensure_ascii=False, sort_keys=True)})

    # ② 数え方の登録表
    ids = [k["数え方のid"] for k in kazoekata]
    if len(set(ids)) != len(ids):
        raise YomenaiError("数え方の id が 2 行在る")
    ks: list[dict] = []
    for k in kazoekata:
        if not k["出典"].strip():
            otosu("数え方の登録表", k, BETSU[0])
        elif k["形"] not in KATACHI:
            otosu("数え方の登録表", k, BETSU[2])
        elif k["形"] == K_HAIRETSU and not k["配列の欄"].strip():
            otosu("数え方の登録表", k, BETSU[3])
        else:
            ks.append(k)
    ks.sort(key=lambda k: (KATACHI.index(k["形"]), k["数え方のid"]))
    kid = [k["数え方のid"] for k in ks]

    # ① 行の表
    n_id: dict[str, int] = {}
    for r in gyou:
        n_id[r["行のid"]] = n_id.get(r["行のid"], 0) + 1
    rows: list[dict] = []
    for r in gyou:
        if not r["出典"].strip():
            otosu("行の表", r, BETSU[0])
            continue
        if n_id[r["行のid"]] > 1:
            otosu("行の表", r, BETSU[4])
            continue
        try:
            v = hiraku(r["中身"])
        except ValueError:
            otosu("行の表", r, BETSU[1])
            continue
        kazu = {k["数え方のid"]: kazoeru(v, k["形"], k["配列の欄"]) for k in ks}
        if any(n is None for n in kazu.values()):
            otosu("行の表", r, BETSU[5])
            continue
        rows.append({"行のid": r["行のid"], "項目": r["項目"], "種別": r["種別"], "数": kazu,
                     "配列": {k["数え方のid"]: motsu(v, k["配列の欄"]) for k in ks if k["形"] == K_HAIRETSU}, "印": []})
    rows.sort(key=lambda x: (x["項目"], x["行のid"]))
    betsu.sort(key=lambda b: (b["表"], BETSU.index(b["理由"]), b["行"]))

    # 項目ごと・種別ごとに足す
    def tasu(kagi: str) -> dict[str, dict]:
        out: dict[str, dict] = {}
        for x in rows:
            g = out.setdefault(x[kagi], {"行": 0, "合計": {i: 0 for i in kid}, "最小": {}, "最大": {}})
            g["行"] += 1
            for i in kid:
                n = x["数"][i]
                g["合計"][i] += n
                g["最小"][i] = n if i not in g["最小"] else min(g["最小"][i], n)
                g["最大"][i] = n if i not in g["最大"] else max(g["最大"][i], n)
        return out

    by_k, by_s = tasu("項目"), tasu("種別")
    zentai = {i: sum(x["数"][i] for x in rows) for i in kid}

    # 補助の印(数を動かさない)
    for x in rows:
        for k in ks:
            i = k["数え方のid"]
            if k["形"] == K_KAZU and x["数"][i] == 0:
                x["印"].append(f"{SHIRUSHI[0]}〔{i}〕")
            if k["形"] == K_HAIRETSU and x["配列"][i]:
                x["印"].append(f"{SHIRUSHI[1]}〔{i}〕")
        for i in kid:
            if by_k[x["項目"]]["最小"][i] != by_k[x["項目"]]["最大"][i]:
                x["印"].append(f"{SHIRUSHI[2]}〔{i}〕")

    # 出力 2: 数え方ごとの順(多い順。同じ数は同じ順で、項目の名前の昇順に並べる)
    jun: dict[str, dict[str, tuple[int, bool]]] = {}
    for i in kid:
        narabi = sorted(by_k, key=lambda name: (-by_k[name]["合計"][i], name))
        jun[i] = {}
        for name in narabi:
            n = by_k[name]["合計"][i]
            ue = sum(1 for m in narabi if by_k[m]["合計"][i] > n)
            onaji = sum(1 for m in narabi if by_k[m]["合計"][i] == n) > 1
            jun[i][name] = (ue + 1, onaji)
    koumoku = [{"項目": name, "行": g["行"], "合計": g["合計"], "最小": g["最小"], "最大": g["最大"],
                "順": {i: jun[i][name][0] for i in kid}, "同じ順": {i: jun[i][name][1] for i in kid}}
               for name, g in sorted(by_k.items())]

    # 出力 3
    ichiban = {i: sorted(name for name in by_k if jun[i][name][0] == 1) for i in kid}
    kumi = [{"数え方": [a, b], "最も多い項目が同じ": ichiban[a] == ichiban[b]}
            for n, a in enumerate(kid) for b in kid[n + 1:]]
    shubetsu = [{"種別": name, "行": g["行"], "合計": g["合計"],
                 "割合": {i: {"分子": g["合計"][i], "分母": zentai[i], "百分率": wariai(g["合計"][i], zentai[i])} for i in kid}}
                for name, g in sorted(by_s.items())]
    bunpu = {}
    for i in kid:
        d: dict[int, int] = {}
        for x in rows:
            d[x["数"][i]] = d.get(x["数"][i], 0) + 1
        bunpu[i] = [{"数": n, "行": d[n]} for n in sorted(d)]
    shirushi = {}
    for x in rows:
        for s in x["印"]:
            shirushi[s] = shirushi.get(s, 0) + 1
    return {"数え方": [{"数え方のid": k["数え方のid"], "形": k["形"], "配列の欄": k["配列の欄"]} for k in ks],
            "出力1": rows, "項目ごと": koumoku, "種別ごと": shubetsu, "全体": {"行": len(rows), "合計": zentai},
            "最も多い項目": ichiban, "組": kumi, "1行の数ごとの行の数": bunpu,
            "印の件数": dict(sorted(shirushi.items())), "別枠": betsu}


def render(res: dict, ryaku: bool = False) -> str:
    """判定部分を字にする(sha256 を取る対象。入力の行の順に依らない)。ryaku は行 1 本ごとの行を省く(表示だけ)。"""
    kid = [k["数え方のid"] for k in res["数え方"]]
    out = [f"■ 数え方 {len(kid)} つ"]
    for k in res["数え方"]:
        out.append(f"  {k['数え方のid']} = {k['形']}" + (f"〔{k['配列の欄']}〕" if k["配列の欄"] else ""))
    out.append(f"■ 行 {len(res['出力1'])} 本")
    if not ryaku:
        for x in res["出力1"]:
            out.append(f"  {x['行のid']} {x['項目']} {x['種別']}  " + " / ".join(f"{i} {x['数'][i]}" for i in kid))
            if x["印"]:
                out.append(f"     印 {' / '.join(x['印'])}")
    out.append(f"■ 項目ごと {len(res['項目ごと'])} 項目(数え方ごとに 合計(順)1 行あたりの最小〜最大)")
    for p in res["項目ごと"]:
        out.append(f"  {p['項目']} 行 {p['行']}  " + " / ".join(
            f"{i} {p['合計'][i]}({p['順'][i]} 位{'・同じ順' if p['同じ順'][i] else ''}){p['最小'][i]}〜{p['最大'][i]}" for i in kid))
    out.append("■ 種別ごと")
    for p in res["種別ごと"]:
        out.append(f"  {p['種別']} 行 {p['行']}  " + " / ".join(f"{i} {p['合計'][i]}" for i in kid))
    out.append(f"■ 全体 行 {res['全体']['行']}  " + " / ".join(f"{i} {res['全体']['合計'][i]}" for i in kid))
    for p in res["種別ごと"]:
        for i in kid:
            w = p["割合"][i]
            out.append(f"■ 割合 {i} {p['種別']} {w['分子']} / {w['分母']} = {w['百分率']}")
    for i in kid:
        names = res["最も多い項目"][i]
        n = next((p["合計"][i] for p in res["項目ごと"] if p["項目"] in names), 0)
        out.append(f"■ 最も多い項目 {i}: {' / '.join(names)}({n})")
    for p in res["組"]:
        out.append(f"■ 最も多い項目が同じか {p['数え方'][0]} と {p['数え方'][1]}: {'同じ' if p['最も多い項目が同じ'] else '違う'}")
    for i in kid:
        out.append(f"■ 1 行の数ごとの行の数 {i}: " + " / ".join(f"{d['数']} が {d['行']} 行" for d in res["1行の数ごとの行の数"][i]))
    out.append("■ 印 " + (" / ".join(f"{s} {n}" for s, n in res["印の件数"].items()) or "なし"))
    out.append("■ 別枠 " + " / ".join(f"{b} {sum(1 for x in res['別枠'] if x['理由'] == b)}" for b in BETSU))
    for b in res["別枠"]:
        out.append(f"  別枠〔{b['表']}〕{b['理由']}: {b['行']}")
    return "\n".join(out) + "\n"


def sha(res: dict) -> str:
    return hashlib.sha256(render(res).encode("utf-8")).hexdigest()


def motanai_keiro() -> list[str]:
    """道具自身のソースを ast で読み、持たない経路の呼び出しを数える(見るのは自分のソースだけ)。"""
    tree = ast.parse(Path(__file__).read_text(encoding="utf-8"))
    kinshi = {"eval", "exec", "compile", "float", "now", "today"}
    found = []
    for n in ast.walk(tree):
        if isinstance(n, ast.Call):
            name = n.func.id if isinstance(n.func, ast.Name) else n.func.attr if isinstance(n.func, ast.Attribute) else ""
            if name in kinshi:
                found.append(f"{name} ({n.lineno} 行目)")
    return found


def verify(tables: tuple[list[dict], list[dict]], res: dict) -> list[tuple[str, bool]]:
    gyou, kazoekata = tables
    out = [("検算 1 判定部分の sha256 を二度取って同じ", sha(narabu(gyou, kazoekata)) == sha(res)),
           ("検算 2 行の表の行の順を逆にしても出力の sha256 が同じ", sha(narabu(gyou[::-1], kazoekata[::-1])) == sha(res))]
    nokoru = len(gyou) - sum(1 for b in res["別枠"] if b["表"] == "行の表")
    good = res["全体"]["行"] == nokoru == sum(p["行"] for p in res["項目ごと"]) == sum(p["行"] for p in res["種別ごと"])
    for k in res["数え方"]:
        i = k["数え方のid"]
        if k["形"] == K_GYOU:
            good &= res["全体"]["合計"][i] == nokoru
        good &= sum(p["合計"][i] for p in res["項目ごと"]) == res["全体"]["合計"][i] == sum(p["合計"][i] for p in res["種別ごと"])
    out.append(("検算 3 行を 1 と数える合計 = 別枠を除いた行の数、項目ごとの合計の和 = 全体の合計(数え方ごと)", good))
    good = True
    for k in res["数え方"]:
        if k["形"] != K_HAIRETSU:
            continue
        i = k["数え方のid"]
        motsu_id = {x["行のid"] for x in res["出力1"] if x["配列"][i]}
        nuita = narabu([r for r in gyou if r["行のid"] not in motsu_id], kazoekata)
        good &= all(p["合計"][i] == p["行"] for p in nuita["項目ごと"])
    out.append(("検算 4 配列を持つ行を抜くと、配列の要素を数えた合計が全項目で行の数と同じになる", good))
    out.append(("検算 5 道具のソースに、式を走らせる呼び出し・小数に直す呼び出し・日付を読む呼び出しが 0", motanai_keiro() == []))
    return out


def yomu(path: str, head: list[str]) -> list[dict]:
    try:
        with open(path, encoding="utf-8-sig", newline="") as fh:
            rd = csv.DictReader(fh)
            if rd.fieldnames != head:
                raise YomenaiError(f"見出しが違う: {path}(要る見出し = {','.join(head)})")
            return [{k: (v or "") for k, v in r.items()} for r in rd]
    except OSError as e:
        raise YomenaiError(f"開けない: {path}") from e


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="行 1 本が中に持つ単位の数を、登録した数え方ごとに数えて項目ごとに並べる(どれが正しい大きさかは返さない)")
    ap.add_argument("--gyou", required=True, help="行の表(CSV)")
    ap.add_argument("--kazoekata", required=True, help="数え方の登録表(CSV)")
    ap.add_argument("--ryaku", action="store_true", help="行 1 本ごとの行を表示から省く(sha256 は省かない字から取る)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--verify", action="store_true")
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    csv.field_size_limit(1 << 30)
    try:
        tables = (yomu(a.gyou, H_GYOU), yomu(a.kazoekata, H_KAZOEKATA))
        res = narabu(*tables)
    except YomenaiError as e:
        print(f"読めない: {e}")
        return 2
    if a.json:
        print(json.dumps(res, ensure_ascii=False, indent=1))
    else:
        sys.stdout.write(render(res, a.ryaku))
    print(f"sha256 {sha(res)}")
    if a.verify:
        checks = verify(tables, res)
        for name, good in checks:
            print(f"{name}: {'合う' if good else '合わない'}")
        if not all(good for _, good in checks):
            return 4
    chigau = any(not p["最も多い項目が同じ"] for p in res["組"])
    return 3 if chigau or res["別枠"] else 0


if __name__ == "__main__":
    sys.exit(main())
