"""value_runs — 有効期間つきの行を連なりごとに開始日の順へ並べ、隣り合う 2 行の値の字を見比べて、
行の境目と値の境目を分けて数える部品。

同じ値の行をまとめた表を返さない。どちらの書き方が正しいかを返さない。行の無い回の値を推さない。
値を数として比べない(字の完全一致だけ)。改定かどうかを返さない。今日の日付を読まない。
stdlib のみ(csv / json / datetime / hashlib / argparse / re / io)。

使い方:
  python value_runs.py --gyou 行の表.csv --kurabe 比べ方.csv [--kai 回の登録.csv] [--ryaku] [--json | --csv] [--verify]
"""
from __future__ import annotations

import argparse
import csv
import datetime
import hashlib
import io
import json
import re
import sys

H_GYOU = ["行のid", "項目", "連なりの鍵", "開始日", "終了日", "回のid", "出典"]
H_KURABE = ["比べ方のid", "比べる欄", "理由", "出典"]
H_KAI = ["項目", "回のidの並び", "出典"]
RAN = "欄:"  # 行の表で、比べる候補の欄の見出しに付ける頭の字

K_A, K_B, K_C = "A 連なりの最初の行", "B 値の字が替わった境目", "C 値の字が同じままの境目"
F_HASHI, F_KAI, F_RENZOKU, F_MODORI = ("前の行の終了日と開始日が合わない", "あいだに行の無い回が在る",
                                       "同じままの境目が 2 つ以上続いている", "値の字が 2 つ前の行の字に戻っている")
FLAGS = [F_HASHI, F_KAI, F_RENZOKU, F_MODORI]
B_SHUTTEN, B_HIZUKE, B_DOUJITSU, B_RAN, B_KURABE, B_KAI = (
    "出典の欄が空", "開始日が YYYY-MM-DD として読めない", "同じ連なりに同じ開始日の行が 2 本在る",
    "比べ方に登録した欄がその行に無い", "登録した比べ方が 1 行にも当たらない", "回の登録に無い回の id を持つ行")
BETSU = [B_SHUTTEN, B_HIZUKE, B_DOUJITSU, B_RAN, B_KURABE, B_KAI]
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class Yomenai(Exception):
    """表が読めない(終了コード 2)。"""


def read_csv(path: str, head: list[str], ran: bool = False) -> list[dict]:
    with open(path, encoding="utf-8", newline="") as fh:
        rd = csv.reader(fh)
        try:
            h = next(rd)
        except StopIteration:
            raise Yomenai(f"{path}: 空のファイル")
        if h[0].startswith("﻿"):
            h[0] = h[0][1:]
        extra = [x for x in h if x not in head]
        if [x for x in h if x in head] != head or (extra and not (ran and all(x.startswith(RAN) for x in extra))):
            raise Yomenai(f"{path}: 見出しが違う(要る見出し: {','.join(head)})")
        out = []
        for n, row in enumerate(rd, start=2):
            if len(row) != len(h):
                raise Yomenai(f"{path}: {n} 行目の欄の数が見出しと違う")
            out.append(dict(zip(h, row)))
    return out


def yomu_hizuke(s: str):
    if not DATE_RE.match(s):
        return None
    try:
        return datetime.date.fromisoformat(s)
    except ValueError:
        return None


def check_registers(kurabe: list[dict], kai: list[dict]) -> None:
    for name, rows, key in (("比べ方の登録", kurabe, "比べ方のid"), ("回の登録", kai, "項目")):
        seen = set()
        for r in rows:
            if not r["出典"]:
                raise Yomenai(f"{name}: {r[key]} の出典が空")
            if r[key] in seen or not r[key]:
                raise Yomenai(f"{name}: {key} が空か 2 行在る: {r[key]}")
            seen.add(r[key])
    for r in kurabe:
        if not [x for x in r["比べる欄"].split(";") if x]:
            raise Yomenai(f"比べ方の登録: {r['比べ方のid']} の比べる欄が空")


def ataiji(row: dict, ran: list[str]):
    """比べる欄の字。1 つなら字そのまま、2 つ以上なら字の並びを JSON にした字。"""
    vs = [row[RAN + x] for x in ran]
    return vs[0] if len(vs) == 1 else json.dumps(vs, ensure_ascii=False)


def narabu(gyou: list[dict], kurabe: list[dict], kai: list[dict]) -> dict:
    check_registers(kurabe, kai)
    kai_map = {r["項目"]: [x for x in r["回のidの並び"].split(";") if x] for r in kai}
    cols = set()
    for r in gyou:
        cols.update(k[len(RAN):] for k in r if k.startswith(RAN))
    methods, betsu = [], []
    for k in sorted(kurabe, key=lambda r: r["比べ方のid"]):
        ran = [x for x in k["比べる欄"].split(";") if x]
        if any(all(x in cols and r.get(RAN + x, "") != "" for x in ran) for r in gyou):
            methods.append((k["比べ方のid"], ran))
        else:
            betsu.append({"側": "登録", "id": k["比べ方のid"], "理由": B_KURABE, "出典": k["出典"]})
    # 行の側の別枠(1 行に理由が 2 つ以上在れば全部書く。数えるのは行 1 本で 1)
    reasons: dict[str, list[str]] = {}
    for r in gyou:
        rs = []
        if not r["出典"]:
            rs.append(B_SHUTTEN)
        if yomu_hizuke(r["開始日"]) is None:
            rs.append(B_HIZUKE)
        if any(r.get(RAN + x, "") == "" for _, ran in methods for x in ran):
            rs.append(B_RAN)
        if r["項目"] in kai_map and r["回のid"] and r["回のid"] not in kai_map[r["項目"]]:
            rs.append(B_KAI)
        if rs:
            reasons.setdefault(r["行のid"], []).extend(rs)
    rest = [r for r in gyou if r["行のid"] not in reasons]
    seen: dict[tuple, list[dict]] = {}
    for r in rest:
        seen.setdefault((r["項目"], r["連なりの鍵"], r["開始日"]), []).append(r)
    for v in seen.values():
        if len(v) > 1:
            for r in v:
                reasons.setdefault(r["行のid"], []).append(B_DOUJITSU)
    rest = [r for r in rest if r["行のid"] not in reasons]
    byid = {r["行のid"]: r for r in gyou}
    for rid in sorted(reasons):
        betsu.append({"側": "行", "id": rid, "理由": ";".join(reasons[rid]), "出典": byid[rid]["出典"]})
    chains: dict[tuple, list[dict]] = {}
    for r in rest:
        chains.setdefault((r["項目"], r["連なりの鍵"]), []).append(r)
    for v in chains.values():
        v.sort(key=lambda r: r["開始日"])
    keys = sorted(chains)
    # 行の無い回(比べ方に依らない)
    kai_gap: dict[str, int] = {}
    kai_gap_by_kai: dict[str, dict[str, int]] = {}
    for item, key in keys:
        if item not in kai_map:
            continue
        # 連なりの最初の行の回から最後の行の回までのあいだで、行の無い回を数える(連なりの外の回は数えない)
        order = kai_map[item]
        have = {r["回のid"] for r in chains[(item, key)] if r["回のid"] in order}
        if not have:
            continue
        pos = [order.index(x) for x in have]
        miss = [x for x in order[min(pos):max(pos) + 1] if x not in have]
        kai_gap[item] = kai_gap.get(item, 0) + len(miss)
        for x in miss:
            kai_gap_by_kai.setdefault(item, {})
            kai_gap_by_kai[item][x] = kai_gap_by_kai[item].get(x, 0) + 1
    out_methods = []
    for mid, ran in methods:
        rows_out = []
        for item, key in keys:
            ch = chains[(item, key)]
            prev_kind = None
            for i, r in enumerate(ch):
                v = ataiji(r, ran)
                if i == 0:
                    rows_out.append({"項目": item, "連なりの鍵": key, "開始日": r["開始日"], "行のid": r["行のid"],
                                     "前の行のid": "", "前の値の字": "", "後の値の字": v, "区分": K_A, "補助の印": []})
                    prev_kind = K_A
                    continue
                p = ch[i - 1]
                pv = ataiji(p, ran)
                kind = K_C if v == pv else K_B
                fl = []
                if p["終了日"] != r["開始日"]:
                    fl.append(F_HASHI)
                if item in kai_map and p["回のid"] in kai_map[item] and r["回のid"] in kai_map[item]:
                    a, b = kai_map[item].index(p["回のid"]), kai_map[item].index(r["回のid"])
                    if b - a > 1:
                        fl.append(F_KAI)
                if kind == K_C and prev_kind == K_C:
                    fl.append(F_RENZOKU)
                if kind == K_B and i >= 2 and ataiji(ch[i - 2], ran) == v:
                    fl.append(F_MODORI)
                rows_out.append({"項目": item, "連なりの鍵": key, "開始日": r["開始日"], "行のid": r["行のid"],
                                 "前の行のid": p["行のid"], "前の値の字": pv, "後の値の字": v, "区分": kind, "補助の印": fl})
                prev_kind = kind
        counts = {k: sum(1 for x in rows_out if x["区分"] == k) for k in (K_A, K_B, K_C)}
        flags = {f: sum(1 for x in rows_out if f in x["補助の印"]) for f in FLAGS}
        # 年ごとの棚(境目 B + C の開始日の年)
        yr: dict[int, dict] = {}
        for x in rows_out:
            if x["区分"] == K_A:
                continue
            y = int(x["開始日"][:4])
            d = yr.setdefault(y, {"B": 0, "C": 0, "項目": set()})
            d["B" if x["区分"] == K_B else "C"] += 1
            d["項目"].add(x["項目"])
        shelf = []
        if yr:
            for y in range(min(yr), max(yr) + 1):
                d = yr.get(y, {"B": 0, "C": 0, "項目": set()})
                shelf.append({"年": y, "行の境目": d["B"] + d["C"], "値の境目": d["B"], "同じまま": d["C"], "項目の数": len(d["項目"])})
        # 項目ごとの左右の表
        items = []
        for item in sorted({k[0] for k in keys}):
            xs = [x for x in rows_out if x["項目"] == item]
            cks = [k for k in keys if k[0] == item]
            a = sum(1 for x in xs if x["区分"] == K_A)
            b = sum(1 for x in xs if x["区分"] == K_B)
            c = sum(1 for x in xs if x["区分"] == K_C)
            items.append({"項目": item, "行の数": len(xs), "連なりの数": len(cks), "行の境目": b + c, "値の境目": b,
                          "同じまま": c, "値のかたまり": a + b, "行が1本の連なり": sum(1 for k in cks if len(chains[k]) == 1),
                          "行の無い回の組": kai_gap.get(item, 0)})
        out_methods.append({"比べ方のid": mid, "比べる欄": ran, "出力1": rows_out, "区分の数": counts, "補助の印の数": flags,
                            "年ごとの棚": shelf, "項目ごとの表": items})
    return {"行の表の行数": len(gyou), "行の側の別枠の数": len(reasons), "連なりの数": len(keys),
            "項目の数": len({k[0] for k in keys}), "比べ方": out_methods, "行の無い回": kai_gap_by_kai,
            "別枠": sorted(betsu, key=lambda b: (b["側"], b["id"])),
            "別枠の数": {k: sum(1 for b in betsu if k in b["理由"].split(";")) for k in BETSU}}


def to_csv(res: dict) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["比べ方のid", "項目", "連なりの鍵", "開始日", "行のid", "前の行のid", "前の値の字", "後の値の字", "区分", "補助の印"])
    for m in res["比べ方"]:
        for x in m["出力1"]:
            w.writerow([m["比べ方のid"], x["項目"], x["連なりの鍵"], x["開始日"], x["行のid"], x["前の行のid"],
                        x["前の値の字"], x["後の値の字"], x["区分"], ";".join(x["補助の印"])])
    return buf.getvalue()


def to_json(res: dict) -> str:
    return json.dumps(res, ensure_ascii=False, sort_keys=True, indent=1)


def sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def verify(inputs: tuple, res: dict) -> list[tuple[str, bool]]:
    gyou, kurabe, kai = inputs
    out = []
    ok1 = all(sum(m["区分の数"].values()) + res["行の側の別枠の数"] == res["行の表の行数"] for m in res["比べ方"])
    out.append(("検算 1 行の表の行数 = 区分 A + B + C + 行の側の別枠(比べ方ごと)", ok1))
    ok2 = all(m["区分の数"][K_A] == res["連なりの数"] for m in res["比べ方"])
    out.append(("検算 2 連なりの数 = 区分 A の数(比べ方ごと)", ok2))
    ok3 = all(sum(y["行の境目"] for y in m["年ごとの棚"]) == m["区分の数"][K_B] + m["区分の数"][K_C]
              and sum(y["値の境目"] for y in m["年ごとの棚"]) == m["区分の数"][K_B] for m in res["比べ方"])
    out.append(("検算 3 棚の合計 = 区分 B + C(比べ方ごと)", ok3))
    again = narabu(gyou, kurabe, kai)
    out.append(("検算 4 同じ入力で 2 回走らせて、csv と json の sha256 が同じ",
                sha(to_csv(again)) == sha(to_csv(res)) and sha(to_json(again)) == sha(to_json(res))))
    rev = narabu(gyou[::-1], kurabe[::-1], kai[::-1])
    out.append(("検算 5 3 表の行の順を逆にしても、csv と json の sha256 が同じ",
                sha(to_csv(rev)) == sha(to_csv(res)) and sha(to_json(rev)) == sha(to_json(res))))
    return out


def mijikaku(s: str, n: int = 40) -> str:
    return s if len(s) <= n else s[:n] + f"…({len(s)} 字)"


def text(res: dict, ryaku: bool) -> str:
    L = [f"■ 行の表 {res['行の表の行数']} 行(行の側の別枠 {res['行の側の別枠の数']} / 連なり {res['連なりの数']} / 項目 {res['項目の数']})"]
    for m in res["比べ方"]:
        c = m["区分の数"]
        L.append(f"■ 比べ方 {m['比べ方のid']}(比べる欄 {';'.join(m['比べる欄'])})")
        L.append(f"  区分 A {c[K_A]} / B {c[K_B]} / C {c[K_C]} | 値のかたまり(A + B){c[K_A] + c[K_B]}")
        L.append("  補助の印 " + " / ".join(f"{f} {n}" for f, n in m["補助の印の数"].items()))
        L.append("  年ごとの棚(年 行の境目 / 値の境目 / 同じまま / 項目)")
        zero: list[int] = []
        def flush():
            if zero:
                L.append(f"    {zero[0]}〜{zero[-1]} 境目 0(まとめた年 {len(zero)})" if len(zero) > 1 else f"    {zero[0]} 境目 0")
                zero.clear()
        for y in m["年ごとの棚"]:
            if y["行の境目"] == 0:
                zero.append(y["年"])
                continue
            flush()
            L.append(f"    {y['年']} {y['行の境目']} / {y['値の境目']} / {y['同じまま']} / {y['項目の数']}")
        flush()
        L.append("  項目ごと(行 / 連なり / 行の境目 / 値の境目 / 同じまま / 値のかたまり / 行が 1 本の連なり / 行の無い回の組)")
        for it in m["項目ごとの表"]:
            L.append(f"    {it['項目']} {it['行の数']} / {it['連なりの数']} / {it['行の境目']} / {it['値の境目']} / {it['同じまま']} / "
                     f"{it['値のかたまり']} / {it['行が1本の連なり']} / {it['行の無い回の組']}")
        L.append("  同じままの境目")
        for x in m["出力1"]:
            if x["区分"] == K_C:
                L.append(f"    {x['項目']} {x['連なりの鍵']} {x['開始日']} {x['前の行のid']}→{x['行のid']} 値 {mijikaku(x['後の値の字'])}"
                         + (f" [{';'.join(x['補助の印'])}]" if x["補助の印"] else ""))
        if not ryaku:
            L.append("  行 1 本 1 行")
            for x in m["出力1"]:
                L.append(f"    {x['項目']} {x['連なりの鍵']} {x['開始日']} {x['区分'][0]} {mijikaku(x['前の値の字'], 20)} → "
                         f"{mijikaku(x['後の値の字'], 20)}" + (f" [{';'.join(x['補助の印'])}]" if x["補助の印"] else ""))
    for item, d in sorted(res["行の無い回"].items()):
        L.append(f"■ 行の無い回 {item}: " + " / ".join(f"{k} {v}" for k, v in d.items()))
    L.append("■ 別枠 " + " / ".join(f"{k} {n}" for k, n in res["別枠の数"].items()))
    for b in res["別枠"]:
        L.append(f"  {b['側']} {b['id']}: {b['理由']}")
    return "\n".join(L)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--gyou", required=True)
    ap.add_argument("--kurabe", required=True)
    ap.add_argument("--kai")
    ap.add_argument("--ryaku", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--csv", action="store_true")
    ap.add_argument("--verify", action="store_true")
    a = ap.parse_args(argv)
    try:
        gyou = read_csv(a.gyou, H_GYOU, ran=True)
        kurabe = read_csv(a.kurabe, H_KURABE)
        kai = read_csv(a.kai, H_KAI) if a.kai else []
        res = narabu(gyou, kurabe, kai)
    except (Yomenai, OSError) as e:
        print(f"読めない: {e}", file=sys.stderr)
        return 2
    cs, js = to_csv(res), to_json(res)
    if a.json:
        print(js)
    elif a.csv:
        print(cs, end="")
    else:
        print(text(res, a.ryaku))
        print(f"sha256 csv {sha(cs)}")
        print(f"sha256 json {sha(js)}")
    if a.verify:
        vs = verify((gyou, kurabe, kai), res)
        for name, good in vs:
            print(f"{name}: {'合う' if good else '合わない'}", file=sys.stderr if (a.json or a.csv) else sys.stdout)
        if not all(g for _, g in vs):
            return 4
    look = res["別枠"] or any(m["区分の数"][K_C] or any(m["補助の印の数"].values()) for m in res["比べ方"])
    return 3 if look else 0


if __name__ == "__main__":
    sys.exit(main())
