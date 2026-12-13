"""maker_depth — 行の表・上流の台帳・ファイルの一覧・作り手の読み方の登録表の 4 表から、
作り手の欄の字を 行 → 上流の台帳 → ファイル の層へ降りて、rule × 作り手の字 1 組ごとに区分を付ける部品。

どの作り手が確かかを返さない。作り手を推さない。上流の抽出器を走らせない。ファイルの中身を開かない。
ディレクトリを自分で歩かない(ファイルの一覧は人がコマンドで取って表に写す)。
字を正規化しない(括弧を外さない、unicodedata.normalize を呼ばない)。今日の日付を読まない。
字の比べ方は `==` だけ。stdlib のみ(csv / json / hashlib / argparse / io / sys)。

使い方:
  python maker_depth.py --gyou G.csv --daichou D.csv --ichiran I.csv --touroku T.csv [--verify] [--json] [--csv] [--ryaku]
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import sys

H_GYOU = ["rule", "行の数", "作り手の字", "出典"]
H_DAICHOU = ["記録の名前", "作り手の字", "出典"]
H_ICHIRAN = ["置き場", "パス", "出典"]
H_TOUROKU = ["字", "種類", "置き場", "パス", "理由", "出典"]

OKI_TEMOTO = "手元"
OKI_JOURYUU = "上流"
OKIBA = [OKI_TEMOTO, OKI_JOURYUU]

S_FILE = "ファイル"
S_TENYUURYOKU = "手入力"
S_KARA = "空"
SHURUI = [S_FILE, S_TENYUURYOKU, S_KARA]

K1 = "(1) 手元のファイルに当たる"
K2 = "(2) 上流の clone のファイルに当たる"
K3 = "(3) 手入力と登録した字"
K4 = "(4) 空"
K5 = "(5) 登録の無い字・登録したパスが一覧に無い字"
KUBUN = [K1, K2, K3, K4, K5]

F_FUTATSU = "1 つの rule に作り手の字が 2 通り以上"
F_RYOUHOU = "同じ字が手元と上流の両方のファイルに当たる"
F_DAICHOU = "上流の台帳に在って行の表に出てこない字"
F_DOKONIMO = "行の表に在って上流の台帳にも手元のファイルの一覧にも無い字"
FLAGS = [F_FUTATSU, F_RYOUHOU, F_DAICHOU, F_DOKONIMO]

B_SHUTTEN = "出典の欄が空"
B_NIJUU = "rule が 2 行に在り作り手の字も同じ"
B_SEISUU = "行の数が整数でない"
B_TOUROKU2 = "登録表に同じ字が 2 行"
B_SHURUI = "登録表の種類が 3 値の外"
B_PATH2 = "ファイルの一覧に同じパスが 2 行"
BETSU = [B_SHUTTEN, B_NIJUU, B_SEISUU, B_TOUROKU2, B_SHURUI, B_PATH2]

R_NOREG = "登録の無い字"
R_NOPATH = "登録したパスがファイルの一覧に無い"


class TableError(Exception):
    """表が読めない(見出しが違う・置き場が登録外)。終了コード 2。"""


def read_csv(path: str, header: list[str]) -> list[dict]:
    with open(path, encoding="utf-8-sig", newline="") as fh:
        rd = csv.reader(fh)
        rows = list(rd)
    if not rows or rows[0] != header:
        raise TableError(f"{path}: 見出しが {header} でない")
    out = []
    for i, r in enumerate(rows[1:], start=2):
        if not any(r):
            continue
        if len(r) != len(header):
            raise TableError(f"{path} {i} 行目: 欄の数が {len(header)} でない")
        out.append(dict(zip(header, r)))
    return out


def _check_okiba(rows: list[dict], name: str, allow_empty: bool) -> None:
    for r in rows:
        v = r["置き場"]
        if v in OKIBA or (allow_empty and v == ""):
            continue
        raise TableError(f"{name}: 置き場 {v!r} は {OKIBA} のどれでもない")


def _key(r: dict, header: list[str]) -> str:
    return " | ".join(r[h] for h in header)


def _seisuu(s: str) -> int | None:
    if s.isascii() and s.isdigit():
        return int(s)
    return None


def kudaru(gyou: list[dict], daichou: list[dict], ichiran: list[dict], touroku: list[dict]) -> dict:
    """層を降りて区分を付ける。入力の行の順に依らない結果を返す。"""
    _check_okiba(ichiran, "ファイルの一覧", allow_empty=False)
    _check_okiba(touroku, "登録表", allow_empty=True)
    betsu: list[tuple[str, str, str]] = []

    # ---- 行の表 ----
    pair_count: dict[tuple[str, str], int] = {}
    for r in gyou:
        k = (r["rule"], r["作り手の字"])
        pair_count[k] = pair_count.get(k, 0) + 1
    gyou_ok = []
    gyou_betsu_n = 0
    gyou_total = 0
    for r in gyou:
        n = _seisuu(r["行の数"])
        if n is not None:
            gyou_total += n
        bad = False
        if not r["出典"]:
            betsu.append((B_SHUTTEN, "行の表", _key(r, H_GYOU)))
            bad = True
        if pair_count[(r["rule"], r["作り手の字"])] > 1:
            betsu.append((B_NIJUU, "行の表", _key(r, H_GYOU)))
            bad = True
        if n is None:
            betsu.append((B_SEISUU, "行の表", _key(r, H_GYOU)))
            bad = True
        if bad:
            if n is not None:
                gyou_betsu_n += n
        else:
            gyou_ok.append({**r, "n": n})

    # ---- 上流の台帳 ----
    daichou_ok = []
    for r in daichou:
        if not r["出典"]:
            betsu.append((B_SHUTTEN, "上流の台帳", _key(r, H_DAICHOU)))
        else:
            daichou_ok.append(r)
    daichou_ji = {r["作り手の字"] for r in daichou_ok}

    # ---- ファイルの一覧 ----
    path_count: dict[tuple[str, str], int] = {}
    for r in ichiran:
        k = (r["置き場"], r["パス"])
        path_count[k] = path_count.get(k, 0) + 1
    files: set[tuple[str, str]] = set()
    for r in ichiran:
        bad = False
        if not r["出典"]:
            betsu.append((B_SHUTTEN, "ファイルの一覧", _key(r, H_ICHIRAN)))
            bad = True
        if path_count[(r["置き場"], r["パス"])] > 1:
            betsu.append((B_PATH2, "ファイルの一覧", _key(r, H_ICHIRAN)))
            bad = True
        if not bad:
            files.add((r["置き場"], r["パス"]))
    temoto_paths = {p for (o, p) in files if o == OKI_TEMOTO}

    # ---- 登録表 ----
    ji_count: dict[str, int] = {}
    for r in touroku:
        ji_count[r["字"]] = ji_count.get(r["字"], 0) + 1
    reg: dict[str, dict] = {}
    for r in touroku:
        bad = False
        if not r["出典"]:
            betsu.append((B_SHUTTEN, "登録表", _key(r, H_TOUROKU)))
            bad = True
        if ji_count[r["字"]] > 1:
            betsu.append((B_TOUROKU2, "登録表", _key(r, H_TOUROKU)))
            bad = True
        if r["種類"] not in SHURUI:
            betsu.append((B_SHURUI, "登録表", _key(r, H_TOUROKU)))
            bad = True
        if not bad:
            reg[r["字"]] = r

    # ---- 区分 ----
    def kubun_of(ji: str) -> tuple[str, str, str]:
        """(区分, 理由, ファイルの層) を返す。ファイルの層は 手元 / 上流 / 無い。"""
        if ji == "":
            return K4, "作り手の欄が空", "無い"
        if ji not in reg:
            return K5, R_NOREG, "無い"
        t = reg[ji]
        if t["種類"] == S_TENYUURYOKU:
            return K3, "手入力と登録", "無い"
        if t["種類"] == S_KARA:
            return K4, "空と登録", "無い"
        if t["パス"] and (t["置き場"], t["パス"]) in files:
            return (K1 if t["置き場"] == OKI_TEMOTO else K2), "登録したパスが一覧に在る", t["置き場"]
        return K5, R_NOPATH, "無い"

    rule_ji: dict[str, set[str]] = {}
    for r in gyou_ok:
        rule_ji.setdefault(r["rule"], set()).add(r["作り手の字"])

    rows_out = []
    for r in gyou_ok:
        ji = r["作り手の字"]
        k, why, layer = kubun_of(ji)
        flags = []
        if len(rule_ji[r["rule"]]) >= 2:
            flags.append(F_FUTATSU)
        t = reg.get(ji)
        if t and t["種類"] == S_FILE and t["パス"] and all((o, t["パス"]) in files for o in OKIBA):
            flags.append(F_RYOUHOU)
        if ji != "" and ji not in daichou_ji and ji not in temoto_paths:
            flags.append(F_DOKONIMO)
        rows_out.append({"rule": r["rule"], "行の数": r["n"], "作り手の字": ji,
                         "上流の台帳に同じ字": "在る" if ji in daichou_ji else "無い",
                         "区分": k, "理由": why, "ファイルの層": layer, "補助の印": flags, "出典": r["出典"]})
    rows_out.sort(key=lambda g: (KUBUN.index(g["区分"]), g["rule"], g["作り手の字"]))

    gyou_ji = {r["作り手の字"] for r in gyou_ok}
    daichou_only = sorted({(r["作り手の字"], r["記録の名前"]) for r in daichou_ok if r["作り手の字"] not in gyou_ji})

    # ---- 数 ----
    kubun_n = {k: 0 for k in KUBUN}
    kubun_kumi = {k: 0 for k in KUBUN}
    kubun_rule: dict[str, set[str]] = {k: set() for k in KUBUN}
    for g in rows_out:
        kubun_n[g["区分"]] += g["行の数"]
        kubun_kumi[g["区分"]] += 1
        kubun_rule[g["区分"]].add(g["rule"])
    flag_n = {f: 0 for f in FLAGS}
    for g in rows_out:
        for f in g["補助の印"]:
            flag_n[f] += 1
    flag_n[F_DAICHOU] = len(daichou_only)

    # ---- 層の表(行 = 作り手の字) ----
    layer_rows = []
    by_ji: dict[str, dict] = {}
    for g in rows_out:
        d = by_ji.setdefault(g["作り手の字"], {"作り手の字": g["作り手の字"], "行の数": 0, "rule": set(),
                                             "上流の台帳": g["上流の台帳に同じ字"], "ファイル": g["ファイルの層"],
                                             "区分": g["区分"]})
        d["行の数"] += g["行の数"]
        d["rule"].add(g["rule"])
    for ji in sorted(by_ji, key=lambda j: (KUBUN.index(by_ji[j]["区分"]), j)):
        d = by_ji[ji]
        layer_rows.append({"作り手の字": ji, "行の数": d["行の数"], "rule の数": len(d["rule"]),
                           "上流の台帳": d["上流の台帳"], "ファイル": d["ファイル"], "区分": d["区分"]})
    for ji, name in daichou_only:
        layer_rows.append({"作り手の字": ji, "行の数": 0, "rule の数": 0, "上流の台帳": "在る",
                           "ファイル": "-", "区分": f"台帳にだけ在る({name})"})
    n_ji = len(by_ji)
    layer_total = {
        "作り手の字": f"合計 {n_ji} 通り(+ 台帳にだけ在る {len(daichou_only)})",
        "行の数": sum(d["行の数"] for d in by_ji.values()),
        "rule × 字の組": sum(len(d["rule"]) for d in by_ji.values()),
        "上流の台帳": f"在る {sum(1 for d in by_ji.values() if d['上流の台帳'] == '在る')}/{n_ji} 通り",
        "ファイル": " / ".join(f"{x} {sum(1 for d in by_ji.values() if d['ファイル'] == x)}/{n_ji}"
                              for x in (OKI_TEMOTO, OKI_JOURYUU, "無い")),
    }

    betsu_n = {b: 0 for b in BETSU}
    for b, _, _ in betsu:
        betsu_n[b] += 1
    betsu_out = sorted([{"理由": b, "表": t, "行": k} for b, t, k in betsu],
                       key=lambda x: (BETSU.index(x["理由"]), x["表"], x["行"]))

    return {
        "行の数の合計": gyou_total,
        "別枠に回った行の行の数": gyou_betsu_n,
        "rule の数": len(rule_ji),
        "行": rows_out,
        "区分の行の数": kubun_n,
        "区分の組の数": kubun_kumi,
        "区分の rule の数": {k: len(v) for k, v in kubun_rule.items()},
        "補助の印の数": flag_n,
        "台帳にだけ在る字": [{"作り手の字": j, "記録の名前": n} for j, n in daichou_only],
        "層の表": {"行": layer_rows, "合計": layer_total},
        "別枠の数": betsu_n,
        "別枠": betsu_out,
    }


def to_csv(res: dict) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["rule", "行の数", "作り手の字", "上流の台帳に同じ字", "区分", "理由", "ファイルの層", "補助の印"])
    for g in res["行"]:
        w.writerow([g["rule"], g["行の数"], g["作り手の字"], g["上流の台帳に同じ字"], g["区分"], g["理由"],
                    g["ファイルの層"], ";".join(g["補助の印"])])
    for x in res["台帳にだけ在る字"]:
        w.writerow(["", "", x["作り手の字"], "在る", "", x["記録の名前"], "", F_DAICHOU])
    return buf.getvalue()


def to_json(res: dict) -> str:
    return json.dumps(res, ensure_ascii=False, sort_keys=True, indent=1)


def sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def kenzan(gyou: list[dict], daichou: list[dict], ichiran: list[dict], touroku: list[dict]) -> list[tuple[str, bool]]:
    res = kudaru(gyou, daichou, ichiran, touroku)
    out = []
    out.append(("行の数の合計 = 区分 (1)〜(5) の行の数の合計 + 別枠に回った行の行の数",
                res["行の数の合計"] == sum(res["区分の行の数"].values()) + res["別枠に回った行の行の数"]))
    cats: dict[str, set[str]] = {}
    for g in res["行"]:
        cats.setdefault(g["rule"], set()).add(g["区分"])
    straddle = sum(len(v) - 1 for v in cats.values())
    out.append(("区分ごとの rule の数の合計 = rule の数 + 2 区分以上に跨る rule の跨り分",
                sum(res["区分の rule の数"].values()) == res["rule の数"] + straddle))
    lt = res["層の表"]["合計"]
    out.append(("層の表の合計(行の数・rule × 字の組)= 出力 1 の合計",
                lt["行の数"] == sum(g["行の数"] for g in res["行"]) and lt["rule × 字の組"] == len(res["行"])))
    r2 = kudaru(gyou, daichou, ichiran, touroku)
    out.append(("同じ入力で 2 回走らせて、csv と json の sha256 が同じ",
                (sha(to_csv(res)), sha(to_json(res))) == (sha(to_csv(r2)), sha(to_json(r2)))))
    r3 = kudaru(*(list(reversed(t)) for t in (gyou, daichou, ichiran, touroku)))
    out.append(("4 表の行の順を逆にしても、csv と json の sha256 が同じ",
                (sha(to_csv(res)), sha(to_json(res))) == (sha(to_csv(r3)), sha(to_json(r3)))))
    return out


def to_text(res: dict, ryaku: bool = False) -> str:
    L = []
    L.append(f"■ 行の表 行の数 {res['行の数の合計']}(別枠に回った行 {res['別枠に回った行の行の数']})/ rule {res['rule の数']}")
    if not ryaku:
        L.append("■ rule × 作り手の字(rule | 行の数 | 作り手の字 | 台帳 | 区分 | 理由 | 印)")
        for g in res["行"]:
            L.append("  " + " | ".join([g["rule"], str(g["行の数"]), g["作り手の字"] or "(空)", g["上流の台帳に同じ字"],
                                         g["区分"], g["理由"], ";".join(g["補助の印"]) or "-"]))
    L.append("■ 区分(行の数 / rule の数)")
    for k in KUBUN:
        L.append(f"  {k}: {res['区分の行の数'][k]} 行 / {res['区分の rule の数'][k]} rule")
    L.append("■ 補助の印 " + " / ".join(f"{k} {v}" for k, v in res["補助の印の数"].items()))
    for x in res["台帳にだけ在る字"]:
        L.append(f"  {F_DAICHOU}: {x['作り手の字'] or '(空)'}({x['記録の名前']})")
    L.append("■ 層の表(作り手の字 | 行の数 | rule の数 | 上流の台帳 | ファイル | 区分)")
    for r in res["層の表"]["行"]:
        L.append(f"  {r['作り手の字'] or '(空)'} | {r['行の数']} | {r['rule の数']} | {r['上流の台帳']} | {r['ファイル']} | {r['区分']}")
    t = res["層の表"]["合計"]
    L.append(f"  {t['作り手の字']} | {t['行の数']} | 組 {t['rule × 字の組']} | {t['上流の台帳']} | {t['ファイル']}")
    L.append("■ 別枠 " + " / ".join(f"{k} {v}" for k, v in res["別枠の数"].items()))
    for b in res["別枠"]:
        L.append(f"  {b['理由']} [{b['表']}] {b['行']}")
    return "\n".join(L)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--gyou", required=True, help="行の表(rule × 作り手の字で束ねた行の数)")
    ap.add_argument("--daichou", required=True, help="上流の台帳の表")
    ap.add_argument("--ichiran", required=True, help="ファイルの一覧(人がコマンドで取って写す)")
    ap.add_argument("--touroku", required=True, help="作り手の読み方の登録表")
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--csv", action="store_true")
    ap.add_argument("--ryaku", action="store_true", help="行ごとの表示を省く(sha256 は省かない字から取る)")
    ns = ap.parse_args(argv)
    try:
        t = (read_csv(ns.gyou, H_GYOU), read_csv(ns.daichou, H_DAICHOU),
             read_csv(ns.ichiran, H_ICHIRAN), read_csv(ns.touroku, H_TOUROKU))
        res = kudaru(*t)
    except (TableError, OSError) as e:
        print(f"表が読めない: {e}", file=sys.stderr)
        return 2
    if ns.json:
        print(to_json(res))
    elif ns.csv:
        print(to_csv(res), end="")
    else:
        print(to_text(res, ryaku=ns.ryaku))
        print(f"sha256 csv {sha(to_csv(res))}")
        print(f"sha256 json {sha(to_json(res))}")
    if ns.verify:
        checks = kenzan(*t)
        for i, (what, ok) in enumerate(checks, start=1):
            print(f"検算 {i} {what}: {'合う' if ok else '合わない'}", file=sys.stderr if (ns.json or ns.csv) else sys.stdout)
        if not all(ok for _, ok in checks):
            return 4
    look = (sum(res["区分の組の数"][k] for k in (K3, K4, K5)) + sum(res["補助の印の数"].values())
            + sum(res["別枠の数"].values()))
    return 3 if look else 0


if __name__ == "__main__":
    sys.exit(main())
