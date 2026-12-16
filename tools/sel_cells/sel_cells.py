"""sel_cells — 行の表の範囲の欄を、かたまりごとの切れ目で升目に割り、升目ごとに当たる行の数を数えて並べる。

入力は CSV 2 表(UTF-8。どの行にも出典の欄が要る):
  行の表      行の id, 項目, 有効期間の始まり, 有効期間の終わり, 範囲でない欄, 範囲の欄, 出典
              範囲でない欄 = `名=値|名=値`、範囲の欄 = `軸=下の端..上の端|軸=下の端..上の端`(空でもよい)
  軸の登録表  軸, 値の型, 端の含み方, 理由, 出典
              値の型 = 整数 / 日付。端の含み方 = 下を含み上を含まない(この 1 通りだけ)

やること: 行を 項目 × 有効期間 × 範囲でない欄の値 のかたまりに分け、かたまりの中の範囲の端を集めて軸ごとの切れ目にし、
切れ目で升目に割って、升目ごとに当たる行を数え、区分 (A) 行が 1 つ当たる / (B) 行が当たらない / (C) 行が 2 つ以上当たる を付ける。
やらないこと: 穴を埋めない。行を足さない。端を揃えない。端の外の扱いを推さない。端の字を正規化しない
(`200` や `2200-01-01` を無限に読み替えない)。端の含み方を推さない。今日の日付を読まない。ファイルを書かない。

終了コード: 0 = 全部の升目が (A) で補助の印も別枠も無い / 3 = 人が見るところが在る(誤りの意味ではない)/ 2 = 表が読めない / 4 = 検算が合わない
"""
from __future__ import annotations

import argparse
import csv
import datetime
import hashlib
import io
import itertools
import json
import re
import sys
from pathlib import Path

HEAD_GYOU = ["行の id", "項目", "有効期間の始まり", "有効期間の終わり", "範囲でない欄", "範囲の欄", "出典"]
HEAD_JIKU = ["軸", "値の型", "端の含み方", "理由", "出典"]
KATA = ("整数", "日付")
FUKUMI = "下を含み上を含まない"
KEYS = ("A", "B", "C")
KUBUN = {"A": "行が 1 つ当たる", "B": "行が当たらない", "C": "行が 2 つ以上当たる"}
SHIRUSHI = ("範囲でない欄の値ごとに切れ目が違う", "有効期間ごとに下の端か上の端が違う",
            "同じ軸の上の端が項目どうしで違う", "行の下の端と上の端が同じ")
BETSU = ("出典の欄が空", "行の id が 2 行に在る", "下の端が上の端より大きい", "端の字が登録した型で読めない",
         "軸の登録表に同じ軸が 2 行", "登録した軸が 1 行にも当たらない")
INT_RE = re.compile(r"0|-?[1-9][0-9]*")
DATE_RE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


class Yomenai(ValueError):
    """表が読めない(見出しが違う・欄の書き方が違う・登録の型が違う)。並べずに止まる。"""


def read_table(text: str, head: list[str], name: str) -> list[dict]:
    rd = csv.reader(io.StringIO(text.lstrip("﻿")))
    rows = [r for r in rd if r]
    if not rows or rows[0] != head:
        raise Yomenai(f"{name}の見出しが違う: {rows[0] if rows else '(空)'}(要る見出し: {head})")
    out = []
    for n, r in enumerate(rows[1:], 2):
        if len(r) != len(head):
            raise Yomenai(f"{name}の {n} 行目の欄の数が違う: {len(r)}(要る数: {len(head)})")
        out.append(dict(zip(head, r)))
    return out


def split_kv(cell: str, name: str, rid: str) -> list[tuple[str, str]]:
    """`名=値|名=値` を字のまま分ける(前後の空白も削らない)。"""
    out = []
    if cell == "":
        return out
    for part in cell.split("|"):
        if "=" not in part or part.startswith("="):
            raise Yomenai(f"{name}の書き方が違う(行の id {rid}): {part!r}(`名=値` を `|` で区切る)")
        k, v = part.split("=", 1)
        out.append((k, v))
    if len({k for k, _ in out}) != len(out):
        raise Yomenai(f"{name}に同じ名が 2 つ在る(行の id {rid}): {cell!r}")
    return out


def parse_end(s: str, kata: str):
    """端の字を登録した型で読む。読めなければ None。字と値は 1 対 1(`030` や `+5` は読まない)。"""
    if kata == "整数":
        return int(s) if INT_RE.fullmatch(s) else None
    if DATE_RE.fullmatch(s):
        try:
            return datetime.date.fromisoformat(s).toordinal()
        except ValueError:
            return None
    return None


def run(gyou_text: str, jiku_text: str, kagi: bool = True) -> dict:
    """kagi=False なら範囲でない欄をかたまりの鍵に入れない(項目 × 有効期間だけで分ける)。"""
    gyou = read_table(gyou_text, HEAD_GYOU, "行の表")
    jiku = read_table(jiku_text, HEAD_JIKU, "軸の登録表")
    betsu: list[dict] = []

    # ---- 軸の登録 ----
    kata_of: dict[str, str] = {}
    seen: dict[str, int] = {}
    for j in jiku:
        if j["値の型"] not in KATA:
            raise Yomenai(f"軸の登録表の値の型が違う: {j['軸']} = {j['値の型']!r}(整数 か 日付)")
        if j["端の含み方"] != FUKUMI:
            raise Yomenai(f"軸の登録表の端の含み方が違う: {j['軸']} = {j['端の含み方']!r}(受け取るのは「{FUKUMI}」だけ)")
        if j["出典"] == "":
            betsu.append({"側": "登録", "id": j["軸"], "理由": [BETSU[0]]})
        seen[j["軸"]] = seen.get(j["軸"], 0) + 1
        if j["軸"] in kata_of and kata_of[j["軸"]] != j["値の型"]:
            raise Yomenai(f"軸の登録表に同じ軸が 2 行在り、値の型が違う: {j['軸']}")
        kata_of[j["軸"]] = j["値の型"]
    for a in sorted(seen):
        if seen[a] > 1:
            betsu.append({"側": "登録", "id": a, "理由": [BETSU[4]]})

    # ---- 行を読む(別枠に回す行を先に決める)----
    idn: dict[str, int] = {}
    for g in gyou:
        idn[g["行の id"]] = idn.get(g["行の id"], 0) + 1
    ok: list[dict] = []
    for g in gyou:
        rid = g["行の id"]
        nr = sorted(split_kv(g["範囲でない欄"], "範囲でない欄", rid))
        hani = []
        for k, v in split_kv(g["範囲の欄"], "範囲の欄", rid):
            if ".." not in v:
                raise Yomenai(f"範囲の欄の書き方が違う(行の id {rid}): {k}={v!r}(`軸=下の端..上の端`)")
            lo, hi = v.split("..", 1)
            hani.append((k, lo, hi))
        riyuu = []
        if g["出典"] == "":
            riyuu.append(BETSU[0])
        if idn[rid] > 1:
            riyuu.append(BETSU[1])
        ends = {}
        ookii = yomenai = False
        for k, lo, hi in hani:
            kata = kata_of.get(k)
            a = parse_end(lo, kata) if kata else None
            b = parse_end(hi, kata) if kata else None
            if a is None or b is None:
                yomenai = True
            elif a > b:
                ookii = True
            else:
                ends[k] = (a, b, lo, hi)
        if ookii:
            riyuu.append(BETSU[2])
        if yomenai:
            riyuu.append(BETSU[3])
        if riyuu:
            betsu.append({"側": "行", "id": rid, "理由": riyuu})
            continue
        ok.append({"id": rid, "項目": g["項目"], "始まり": g["有効期間の始まり"], "終わり": g["有効期間の終わり"],
                   "範囲でない欄": "|".join(f"{k}={v}" for k, v in nr), "端": ends,
                   "幅0": any(a == b for a, b, _, _ in ends.values())})
    used_axes = {k for r in ok for k in r["端"]}
    for a in sorted(kata_of):
        if a not in used_axes:
            betsu.append({"側": "登録", "id": a, "理由": [BETSU[5]]})

    # ---- かたまり ----
    groups: dict[tuple, list[dict]] = {}
    for r in ok:
        key = (r["項目"], r["始まり"], r["終わり"], r["範囲でない欄"] if kagi else "")
        groups.setdefault(key, []).append(r)
    cells: list[dict] = []
    katamari: list[dict] = []
    for key in sorted(groups):
        rs = sorted(groups[key], key=lambda r: r["id"])
        yuukou = [r for r in rs if not r["幅0"]]
        cuts: dict[str, dict] = {}                      # 軸 → {値: 字}
        for r in yuukou:
            for k, (a, b, lo, hi) in r["端"].items():
                cuts.setdefault(k, {}).update({a: lo, b: hi})
        axes = sorted(cuts)
        seq = {k: sorted(cuts[k]) for k in axes}
        n = {x: 0 for x in KEYS}
        if yuukou:
            for idx in itertools.product(*[range(len(seq[k]) - 1) for k in axes]):
                box = {k: (seq[k][i], seq[k][i + 1]) for k, i in zip(axes, idx)}
                hit = [r["id"] for r in yuukou
                       if all(k not in r["端"] or (r["端"][k][0] <= box[k][0] and box[k][1] <= r["端"][k][1]) for k in axes)]
                kb = "A" if len(hit) == 1 else ("B" if not hit else "C")
                n[kb] += 1
                cells.append({"項目": key[0], "有効期間の始まり": key[1], "有効期間の終わり": key[2], "範囲でない欄": key[3],
                              "升目": [{"軸": k, "下の端": cuts[k][box[k][0]], "上の端": cuts[k][box[k][1]]} for k in axes],
                              "行の数": len(hit), "行の id": hit, "区分": kb})
        katamari.append({"項目": key[0], "有効期間の始まり": key[1], "有効期間の終わり": key[2], "範囲でない欄": key[3],
                         "行の数": len(rs),
                         "軸": [{"軸": k, "下の端": cuts[k][seq[k][0]], "上の端": cuts[k][seq[k][-1]],
                                "切れ目": [cuts[k][v] for v in seq[k]]} for k in axes],
                         "升目の数": sum(n.values()), "A": n["A"], "B": n["B"], "C": n["C"],
                         "幅 0 の行": [r["id"] for r in rs if r["幅0"]], "印": []})

    # ---- 補助の印 ----
    def sig_cuts(c):
        return tuple((a["軸"], tuple(a["切れ目"])) for a in c["軸"])

    def sig_ends(c):
        return tuple((a["軸"], a["下の端"], a["上の端"]) for a in c["軸"])

    by1: dict[tuple, set] = {}
    by2: dict[tuple, set] = {}
    for c in katamari:
        by1.setdefault((c["項目"], c["有効期間の始まり"], c["有効期間の終わり"]), set()).add(sig_cuts(c))
        by2.setdefault((c["項目"], c["範囲でない欄"]), set()).add(sig_ends(c))
    for c in katamari:
        if len(by1[(c["項目"], c["有効期間の始まり"], c["有効期間の終わり"])]) > 1:
            c["印"].append(SHIRUSHI[0])
        if len(by2[(c["項目"], c["範囲でない欄"])]) > 1:
            c["印"].append(SHIRUSHI[1])
        if c["幅 0 の行"]:
            c["印"].append(SHIRUSHI[3])

    # ---- 軸ごとの端の左右の表 ----
    jiku_hyou: list[dict] = []
    for a in sorted(used_axes):
        lo: dict[str, int] = {}
        hi: dict[str, int] = {}
        per_item: dict[str, set] = {}
        total = 0
        for c in katamari:
            for x in c["軸"]:
                if x["軸"] == a:
                    total += 1
                    lo[x["下の端"]] = lo.get(x["下の端"], 0) + 1
                    hi[x["上の端"]] = hi.get(x["上の端"], 0) + 1
                    per_item.setdefault(c["項目"], set()).add(x["上の端"])
        if not total:
            continue
        k = lambda s: parse_end(s, kata_of[a])  # noqa: E731
        jiku_hyou.append({"軸": a, "値の型": kata_of[a], "かたまりの数": total,
                          "下の端": [{"値": v, "かたまり": lo[v]} for v in sorted(lo, key=k)],
                          "上の端": [{"値": v, "かたまり": hi[v]} for v in sorted(hi, key=k)],
                          "項目の数": len(per_item),
                          "印": [SHIRUSHI[2]] if len({frozenset(s) for s in per_item.values()}) > 1 else []})

    shirushi = {SHIRUSHI[0]: sum(SHIRUSHI[0] in c["印"] for c in katamari),
                SHIRUSHI[1]: sum(SHIRUSHI[1] in c["印"] for c in katamari),
                SHIRUSHI[2]: sum(bool(j["印"]) for j in jiku_hyou),
                SHIRUSHI[3]: sum(len(c["幅 0 の行"]) for c in katamari)}
    betsu.sort(key=lambda b: (b["側"], b["id"], b["理由"]))
    betsu_n = {x: sum(x in b["理由"] for b in betsu) for x in BETSU}
    betsu_gyou = sum(b["側"] == "行" for b in betsu)
    in_cells = {i for c in cells for i in c["行の id"]}
    haba0 = sum(len(c["幅 0 の行"]) for c in katamari)
    kubun = {x: sum(c["区分"] == x for c in cells) for x in KEYS}
    kensan = [
        ("行の表の行数 = 升目に入った行(1 行は 1 回)+ 幅 0 の行 + 別枠に回った行",
         len(gyou) == len(in_cells) + haba0 + betsu_gyou),
        ("かたまりの升目の数の合計 = 升目の表の行数", sum(c["升目の数"] for c in katamari) == len(cells)),
        ("かたまりの (A)(B)(C) の合計 = 升目の表の区分ごとの合計",
         all(sum(c[x] for c in katamari) == kubun[x] for x in KEYS)),
    ]
    return {"行の表の行の数": len(gyou), "かたまりの鍵に範囲でない欄を入れる": kagi,
            "升目に入った行": len(in_cells), "幅 0 の行": haba0, "別枠に回った行": betsu_gyou,
            "項目の数": len({c["項目"] for c in katamari}), "登録した軸": sorted(kata_of),
            "升目": cells, "かたまり": katamari, "区分": kubun, "軸ごとの端": jiku_hyou,
            "補助の印": shirushi, "別枠": betsu, "別枠の件数": betsu_n, "検算": kensan}


# ---- 出力 ----

def masu_str(c: dict) -> str:
    return " × ".join(f"{m['軸']} [{m['下の端']}, {m['上の端']})" for m in c["升目"]) or "(軸なし)"


def to_csv(res: dict) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["項目", "有効期間の始まり", "有効期間の終わり", "範囲でない欄", "升目", "行の数", "行の id", "区分"])
    for c in res["升目"]:
        w.writerow([c["項目"], c["有効期間の始まり"], c["有効期間の終わり"], c["範囲でない欄"], masu_str(c),
                    c["行の数"], ";".join(c["行の id"]), c["区分"]])
    return buf.getvalue()


def to_json(res: dict) -> str:
    return json.dumps(res, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def reverse_rows(text: str) -> str:
    lines = [x for x in text.lstrip("﻿").splitlines() if x]
    rows = list(csv.reader(io.StringIO("\n".join(lines))))
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(rows[0])
    w.writerows(reversed(rows[1:]))
    return buf.getvalue()


def verify(gyou_text: str, jiku_text: str, kagi: bool, res: dict) -> list[tuple[str, bool]]:
    out = list(res["検算"])
    a = run(gyou_text, jiku_text, kagi)
    out.append(("同じ入力で 2 回走らせて、csv と json の sha256 が同じ",
                sha(to_csv(a)) == sha(to_csv(res)) and sha(to_json(a)) == sha(to_json(res))))
    b = run(reverse_rows(gyou_text), reverse_rows(jiku_text), kagi)
    out.append(("入力の行の順を逆にしても、csv と json の sha256 が同じ",
                sha(to_csv(b)) == sha(to_csv(res)) and sha(to_json(b)) == sha(to_json(res))))
    return out


def to_text(res: dict, ryaku: bool = False) -> str:
    o = []
    o.append(f"■ 行の表 {res['行の表の行の数']} 行 / 項目 {res['項目の数']} / かたまり {len(res['かたまり'])} / 升目 {len(res['升目'])}"
             f" / かたまりの鍵に範囲でない欄を{'入れる' if res['かたまりの鍵に範囲でない欄を入れる'] else '入れない'}")
    o.append(f"■ 登録した軸 {' '.join(res['登録した軸'])}(端の含み方 = {FUKUMI})")
    o.append("■ 升目(区分 | 項目 | 有効期間 | 範囲でない欄 | 升目 | 行の数 | 行の id)" + ("※ (A) は省いた" if ryaku else ""))
    for c in res["升目"]:
        if ryaku and c["区分"] == "A":
            continue
        o.append(f"  {c['区分']} | {c['項目']} | {c['有効期間の始まり']} 〜 {c['有効期間の終わり']} | {c['範囲でない欄'] or '-'} | "
                 f"{masu_str(c)} | {c['行の数']} | {';'.join(c['行の id']) or '-'}")
    o.append("■ かたまりの端(項目 | 有効期間 | 範囲でない欄 | 行の数 | 軸 下の端 〜 上の端 と切れ目 | 升目 | A | B | C | 印)")
    for c in res["かたまり"]:
        ax = " / ".join(f"{a['軸']} {a['下の端']} 〜 {a['上の端']}({' '.join(a['切れ目'])})" for a in c["軸"]) or "(軸なし)"
        o.append(f"  {c['項目']} | {c['有効期間の始まり']} 〜 {c['有効期間の終わり']} | {c['範囲でない欄'] or '-'} | {c['行の数']} | {ax} | "
                 f"{c['升目の数']} | {c['A']} | {c['B']} | {c['C']} | {';'.join(c['印']) or '-'}")
    o.append("■ 区分(升目の数)")
    for x in KEYS:
        o.append(f"  ({x}) {KUBUN[x]}: {res['区分'][x]}")
    o.append("■ 軸ごとの端(軸 | 左 = 下の端の値とかたまり | 右 = 上の端の値とかたまり | 印)")
    for j in res["軸ごとの端"]:
        t = j["かたまりの数"]
        o.append(f"  {j['軸']} | " + " , ".join(f"{v['値']} = {v['かたまり']}/{t}" for v in j["下の端"]) + " | "
                 + " , ".join(f"{v['値']} = {v['かたまり']}/{t}" for v in j["上の端"]) + f" | {';'.join(j['印']) or '-'}")
    o.append("■ 補助の印 " + " / ".join(f"{k} {v}" for k, v in res["補助の印"].items()))
    o.append("■ 別枠 " + " / ".join(f"{k} {v}" for k, v in res["別枠の件数"].items()))
    for b in res["別枠"]:
        o.append(f"  {b['側']} | {b['id']} | {';'.join(b['理由'])}")
    return "\n".join(o)


def exit_code(res: dict, checks: list[tuple[str, bool]]) -> int:
    if not all(ok for _, ok in checks):
        return 4
    if res["区分"]["B"] or res["区分"]["C"] or any(res["補助の印"].values()) or res["別枠"]:
        return 3
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="範囲の欄を升目に割り、升目ごとに当たる行の数を並べる(穴を埋めない)")
    ap.add_argument("--gyou", required=True, help="行の表(CSV)")
    ap.add_argument("--jiku", required=True, help="軸の登録表(CSV)")
    ap.add_argument("--kagi-nashi", action="store_true", help="範囲でない欄をかたまりの鍵に入れない")
    ap.add_argument("--verify", action="store_true", help="検算 5 本を出す")
    ap.add_argument("--ryaku", action="store_true", help="(A) の升目の行を省く(数と sha256 は省かない形から取る)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--csv", action="store_true")
    a = ap.parse_args(argv)
    try:
        gt = Path(a.gyou).read_text(encoding="utf-8-sig")
        jt = Path(a.jiku).read_text(encoding="utf-8-sig")
        res = run(gt, jt, not a.kagi_nashi)
    except (OSError, UnicodeDecodeError, Yomenai) as e:
        print(f"表が読めない: {e}", file=sys.stderr)
        return 2
    checks = verify(gt, jt, not a.kagi_nashi, res) if a.verify else list(res["検算"])
    if a.json:
        print(to_json(res))
    elif a.csv:
        print(to_csv(res), end="")
    else:
        print(to_text(res, a.ryaku))
        print(f"sha256 csv {sha(to_csv(res))}")
        print(f"sha256 json {sha(to_json(res))}")
        for i, (name, ok) in enumerate(checks, 1):
            print(f"検算 {i} {name}: {'合う' if ok else '合わない'}")
    return exit_code(res, checks)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
