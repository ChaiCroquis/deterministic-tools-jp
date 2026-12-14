"""run_routes — 数表に行を足した回ごとに、「何行増えたか」の 3 経路の数(① 実行の台帳の増えた数 /
② いまの表を作り手の字で数えた行の数 / ③ 文書に書いた数)を横に並べ、一致の組で区分を付ける部品。

どの数が正しいかを返さない。差の理由を推さない。回と作り手・文書の行のつなぎを作らない(人が登録表に書く)。
見本の外の行を読まない。前の版との行の差分を取らない。文書を開かない(数は人が表に写す)。今日の日付を読まない。
数の比べ方は `==` だけ。stdlib のみ(csv / json / hashlib / argparse / io / itertools / sys)。

使い方:
  python run_routes.py --daichou D.csv --tsukurite T.csv --bunsho B.csv --tsunagi N.csv
                       [--mihon M.csv --ima I.csv] [--verify] [--json] [--csv] [--ryaku]
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import itertools
import json
import sys

H_DAICHOU = ["回", "状態", "増えた数", "減った数", "中身が替わった数", "見本の本数", "出典"]
H_TSUKURITE = ["rule", "行の数", "作り手の字", "出典"]
H_BUNSHO = ["ファイル", "行番号", "項目", "書いた数", "読み方", "出典"]
H_TSUNAGI = ["回", "種類", "対象", "出典"]
H_MIHON = ["回", "種類", "キー", "出典"]
H_IMA = ["キー", "作り手の字", "出典"]

OK = "ok"
T_TSUKURITE = "作り手"
T_BUNSHO = "文書"
TSUNAGI_SHURUI = [T_TSUKURITE, T_BUNSHO]
M_FUETA = "増えた"
M_KAWATTA = "替わった"
MIHON_SHURUI = [M_FUETA, M_KAWATTA]
YOMI_HITOTSU = "-"

KA = "(A) 3 つとも同じ数"
KB = "(B) 台帳 = 作り手で文書が別"
KC = "(C) 作り手 = 文書で台帳が別"
KD = "(D) 台帳 = 文書で作り手が別"
KE = "(E) 3 つとも別"
KF = "(F) つなぎ未登録"
KUBUN = [KA, KB, KC, KD, KE, KF]

F_KUU = "失敗の回で増えた数が空"
F_GENSHOU = "後の回で減った行が在る"
F_YOMI = "文書の読み方が 2 通り以上登録されている"
F_MIHON = "見本の本数が増えた数より少ない"
FLAGS = [F_KUU, F_GENSHOU, F_YOMI, F_MIHON]

B_ID = "id の重複"
B_SAKI = "つないだ回か作り手の字が表に無い"
B_GYOU = "つないだ文書の行が文書の数の表に無い"
B_SUU = "数の欄が整数でない"
B_NIKAI = "同じ作り手を 2 つの回につないだ登録"
B_SHUTTEN = "出典の欄が空"
BETSU = [B_ID, B_SAKI, B_GYOU, B_SUU, B_NIKAI, B_SHUTTEN]


class TableError(Exception):
    """表が読めない(見出しが違う・種類が登録外)。終了コード 2。"""


def read_csv(path: str, header: list[str]) -> list[dict]:
    with open(path, encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.reader(fh))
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


def _int(s: str) -> int | None:
    if s.isascii() and s.isdigit():
        return int(s)
    return None


def _key(r: dict, header: list[str]) -> str:
    return " | ".join(r[h] for h in header)


def _count(rows: list[dict], f) -> dict:
    c: dict = {}
    for r in rows:
        k = f(r)
        c[k] = c.get(k, 0) + 1
    return c


def kubun_of(a: int, b: int, c: int) -> str:
    """台帳 a・作り手 b・文書 c の 3 つの数の == だけで区分を決める。"""
    if a == b == c:
        return KA
    if a == b:
        return KB
    if b == c:
        return KC
    if a == c:
        return KD
    return KE


def narabu(daichou: list[dict], tsukurite: list[dict], bunsho: list[dict], tsunagi: list[dict],
           mihon: list[dict] | None = None, ima: list[dict] | None = None) -> dict:
    """回ごとに 3 経路の数を並べる。入力の行の順に依らない結果を返す。"""
    mihon = mihon or []
    ima = ima or []
    for r in tsunagi:
        if r["種類"] not in TSUNAGI_SHURUI:
            raise TableError(f"つなぎの登録表: 種類 {r['種類']!r} は {TSUNAGI_SHURUI} のどれでもない")
    for r in mihon:
        if r["種類"] not in MIHON_SHURUI:
            raise TableError(f"見本の表: 種類 {r['種類']!r} は {MIHON_SHURUI} のどれでもない")
    betsu: list[tuple[str, str, str]] = []

    def drop(reason: str, table: str, r: dict, header: list[str]) -> None:
        betsu.append((reason, table, _key(r, header)))

    # ---- 回の台帳 ----
    kc = _count(daichou, lambda r: r["回"])
    kai: dict[int, dict] = {}
    for r in daichou:
        bad = False
        if not r["出典"]:
            drop(B_SHUTTEN, "回の台帳", r, H_DAICHOU)
            bad = True
        if kc[r["回"]] > 1:
            drop(B_ID, "回の台帳", r, H_DAICHOU)
            bad = True
        n = _int(r["回"])
        nums = {h: _int(r[h]) for h in ("増えた数", "減った数", "中身が替わった数", "見本の本数")}
        if r["状態"] == OK:
            num_bad = n is None or any(v is None for v in nums.values())
        else:  # 失敗の回は数の欄が空でよい。書いてあるなら整数
            num_bad = n is None or any(r[h] != "" and v is None for h, v in nums.items())
        if num_bad:
            drop(B_SUU, "回の台帳", r, H_DAICHOU)
            bad = True
        if not bad:
            kai[n] = {"状態": r["状態"], **nums}

    # ---- 作り手ごとの行数の表 ----
    pc = _count(tsukurite, lambda r: (r["rule"], r["作り手の字"]))
    maker_n: dict[str, int] = {}
    maker_total = 0
    maker_betsu_n = 0
    for r in tsukurite:
        n = _int(r["行の数"])
        if n is not None:
            maker_total += n
        bad = False
        if not r["出典"]:
            drop(B_SHUTTEN, "作り手の表", r, H_TSUKURITE)
            bad = True
        if pc[(r["rule"], r["作り手の字"])] > 1:
            drop(B_ID, "作り手の表", r, H_TSUKURITE)
            bad = True
        if n is None:
            drop(B_SUU, "作り手の表", r, H_TSUKURITE)
            bad = True
        if bad:
            maker_betsu_n += n or 0
        else:
            maker_n[r["作り手の字"]] = maker_n.get(r["作り手の字"], 0) + n

    # ---- 文書の数の表 ----
    bc = _count(bunsho, lambda r: (r["ファイル"], r["行番号"], r["読み方"]))
    doc: dict[str, dict[str, int]] = {}
    for r in bunsho:
        bad = False
        if not r["出典"]:
            drop(B_SHUTTEN, "文書の数の表", r, H_BUNSHO)
            bad = True
        if bc[(r["ファイル"], r["行番号"], r["読み方"])] > 1:
            drop(B_ID, "文書の数の表", r, H_BUNSHO)
            bad = True
        v = _int(r["書いた数"])
        if v is None or _int(r["行番号"]) is None:
            drop(B_SUU, "文書の数の表", r, H_BUNSHO)
            bad = True
        if not bad:
            doc.setdefault(f"{r['ファイル']}:{r['行番号']}", {})[r["読み方"]] = v

    # ---- つなぎの登録表 ----
    nc = _count(tsunagi, lambda r: (r["回"], r["種類"], r["対象"]))
    maker_kai: dict[str, set[str]] = {}
    for r in tsunagi:
        if r["種類"] == T_TSUKURITE:
            maker_kai.setdefault(r["対象"], set()).add(r["回"])
    link_maker: dict[int, set[str]] = {}
    link_doc: dict[int, set[str]] = {}
    for r in tsunagi:
        bad = False
        if not r["出典"]:
            drop(B_SHUTTEN, "つなぎの登録表", r, H_TSUNAGI)
            bad = True
        if nc[(r["回"], r["種類"], r["対象"])] > 1:
            drop(B_ID, "つなぎの登録表", r, H_TSUNAGI)
            bad = True
        n = _int(r["回"])
        if n not in kai or (r["種類"] == T_TSUKURITE and r["対象"] not in maker_n):
            drop(B_SAKI, "つなぎの登録表", r, H_TSUNAGI)
            bad = True
        if r["種類"] == T_BUNSHO and r["対象"] not in doc:
            drop(B_GYOU, "つなぎの登録表", r, H_TSUNAGI)
            bad = True
        if r["種類"] == T_TSUKURITE and len(maker_kai[r["対象"]]) > 1:
            drop(B_NIKAI, "つなぎの登録表", r, H_TSUNAGI)
            bad = True
        if not bad:
            (link_maker if r["種類"] == T_TSUKURITE else link_doc).setdefault(n, set()).add(r["対象"])

    # ---- 見本といまの表のキー ----
    ic = _count(ima, lambda r: r["キー"])
    ima_maker: dict[str, str] = {}
    for r in ima:
        bad = False
        if not r["出典"]:
            drop(B_SHUTTEN, "いまの表のキー", r, H_IMA)
            bad = True
        if ic[r["キー"]] > 1:
            drop(B_ID, "いまの表のキー", r, H_IMA)
            bad = True
        if not bad:
            ima_maker[r["キー"]] = r["作り手の字"]
    mc = _count(mihon, lambda r: (r["回"], r["種類"], r["キー"]))
    mihon_ok: dict[int, list[str]] = {}
    for r in mihon:
        bad = False
        if not r["出典"]:
            drop(B_SHUTTEN, "見本の表", r, H_MIHON)
            bad = True
        if mc[(r["回"], r["種類"], r["キー"])] > 1:
            drop(B_ID, "見本の表", r, H_MIHON)
            bad = True
        if _int(r["回"]) not in kai:
            drop(B_SAKI, "見本の表", r, H_MIHON)
            bad = True
        if not bad and r["種類"] == M_FUETA:
            mihon_ok.setdefault(_int(r["回"]), []).append(r["キー"])

    # ---- 回ごとに並べる ----
    order = sorted(kai)
    rows_out = []
    kai_out = []
    for n in order:
        k = kai[n]
        a = k["増えた数"]
        flags = []
        if k["状態"] != OK and a is None:
            flags.append(F_KUU)
        if a and any((kai[m]["減った数"] or 0) >= 1 for m in order if m > n):
            flags.append(F_GENSHOU)
        if a is not None and k["見本の本数"] is not None and k["見本の本数"] < a:
            flags.append(F_MIHON)
        makers = sorted(link_maker.get(n, set()))
        lines = sorted(link_doc.get(n, set()))
        linked = a is not None and makers and lines
        b = sum(maker_n[m] for m in makers) if makers else None
        combos: list[tuple[str, int]] = []
        if lines:
            choices = [sorted(doc[ln].items()) for ln in lines]
            for pick in itertools.product(*choices):
                label = " / ".join(f"{ln}={y}" for ln, (y, _) in zip(lines, pick) if len(doc[ln]) > 1) or YOMI_HITOTSU
                combos.append((label, sum(v for _, v in pick)))
        if len(combos) > 1:
            flags.append(F_YOMI)
        shougou = None
        if makers and a is not None and (mihon or ima):
            keys = mihon_ok.get(n, [])
            shougou = sum(1 for key in keys if key in ima_maker and ima_maker[key] in makers)
        kai_out.append({"回": n, "状態": k["状態"], "増えた数": a, "減った数": k["減った数"],
                        "中身が替わった数": k["中身が替わった数"], "見本の本数": k["見本の本数"],
                        "つないだ作り手": makers, "つないだ文書の行": lines, "作り手の行の数": b,
                        "行の単位で照合できた本数": shougou, "補助の印": flags})
        if linked:
            for label, c in combos:
                rows_out.append({"回": n, "読み方": label, "台帳": a, "作り手": b, "文書": c,
                                 "区分": kubun_of(a, b, c), "台帳 − 作り手": a - b, "台帳 − 文書": a - c,
                                 "作り手 − 文書": b - c, "補助の印": flags})
        else:
            rows_out.append({"回": n, "読み方": YOMI_HITOTSU, "台帳": a, "作り手": b,
                             "文書": combos[0][1] if len(combos) == 1 else None,
                             "区分": KF, "台帳 − 作り手": None, "台帳 − 文書": None, "作り手 − 文書": None,
                             "補助の印": flags})
    rows_out.sort(key=lambda r: (r["回"], r["読み方"]))

    kubun_n = {k: 0 for k in KUBUN}
    kubun_kai: dict[str, set[int]] = {k: set() for k in KUBUN}
    for r in rows_out:
        kubun_n[r["区分"]] += 1
        kubun_kai[r["区分"]].add(r["回"])
    flag_n = {f: sum(1 for k in kai_out if f in k["補助の印"]) for f in FLAGS}
    linked_makers = set().union(*link_maker.values()) if link_maker else set()
    betsu_n = {b: 0 for b in BETSU}
    for b, _, _ in betsu:
        betsu_n[b] += 1
    betsu_out = sorted([{"理由": b, "表": t, "行": k} for b, t, k in betsu],
                       key=lambda x: (BETSU.index(x["理由"]), x["表"], x["行"]))
    return {
        "回の数": len(kai),
        "行": rows_out,
        "回": kai_out,
        "区分の行の数": kubun_n,
        "区分の回": {k: sorted(v) for k, v in kubun_kai.items()},
        "補助の印の数": flag_n,
        "作り手の表の行の数の合計": maker_total,
        "つないだ作り手の行の数": sum(maker_n[m] for m in linked_makers),
        "つないでいない作り手の行の数": sum(v for m, v in maker_n.items() if m not in linked_makers),
        "作り手の表で別枠に回った行の数": maker_betsu_n,
        "別枠の数": betsu_n,
        "別枠": betsu_out,
    }


def _s(v) -> str:
    return "" if v is None else str(v)


def to_csv(res: dict) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["回", "読み方", "台帳", "作り手", "文書", "区分", "台帳 − 作り手", "台帳 − 文書", "作り手 − 文書", "補助の印"])
    for r in res["行"]:
        w.writerow([r["回"], r["読み方"], _s(r["台帳"]), _s(r["作り手"]), _s(r["文書"]), r["区分"],
                    _s(r["台帳 − 作り手"]), _s(r["台帳 − 文書"]), _s(r["作り手 − 文書"]), ";".join(r["補助の印"])])
    return buf.getvalue()


def to_json(res: dict) -> str:
    return json.dumps(res, ensure_ascii=False, sort_keys=True, indent=1)


def sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def kenzan(*t: list[dict]) -> list[tuple[str, bool]]:
    res = narabu(*t)
    out = []
    out.append(("区分ごとの行の数の合計 = 回 × 読み方の組の行の数、どの回も 1 行以上",
                sum(res["区分の行の数"].values()) == len(res["行"])
                and {r["回"] for r in res["行"]} == {k["回"] for k in res["回"]}))
    out.append(("作り手の表の行の数の合計 = つないだ作り手 + つないでいない作り手 + 別枠に回った行",
                res["作り手の表の行の数の合計"] == res["つないだ作り手の行の数"] + res["つないでいない作り手の行の数"]
                + res["作り手の表で別枠に回った行の数"]))
    out.append(("区分 (A)〜(E) の行は、3 つの数を == で比べ直すと同じ区分になる",
                all(kubun_of(r["台帳"], r["作り手"], r["文書"]) == r["区分"] for r in res["行"] if r["区分"] != KF)))
    r2 = narabu(*t)
    out.append(("同じ入力で 2 回走らせて、csv と json の sha256 が同じ",
                (sha(to_csv(res)), sha(to_json(res))) == (sha(to_csv(r2)), sha(to_json(r2)))))
    r3 = narabu(*(list(reversed(x)) for x in t))
    out.append(("表の行の順を逆にしても、csv と json の sha256 が同じ",
                (sha(to_csv(res)), sha(to_json(res))) == (sha(to_csv(r3)), sha(to_json(r3)))))
    return out


def to_text(res: dict, ryaku: bool = False) -> str:
    L = []
    L.append(f"■ 回 {res['回の数']} / 回 × 読み方の組 {len(res['行'])} 行")
    L.append("■ 回 × 経路(回 | 読み方 | 台帳 | 作り手 | 文書 | 区分 | 印)")
    for r in res["行"]:
        if ryaku and r["区分"] == KF:
            continue
        L.append("  " + " | ".join([str(r["回"]), r["読み方"], _s(r["台帳"]) or "(空)", _s(r["作り手"]) or "-",
                                     _s(r["文書"]) or "-", r["区分"], ";".join(r["補助の印"]) or "-"]))
    L.append("■ 区分(行の数 / 回)")
    for k in KUBUN:
        L.append(f"  {k}: {res['区分の行の数'][k]} 行 / 回 {','.join(map(str, res['区分の回'][k])) or '-'}")
    L.append("■ 差の一覧(回 | 読み方 | 台帳 − 作り手 | 台帳 − 文書 | 作り手 − 文書)")
    for r in res["行"]:
        if r["区分"] in (KA, KF):
            continue
        L.append(f"  {r['回']} | {r['読み方']} | {r['台帳 − 作り手']} | {r['台帳 − 文書']} | {r['作り手 − 文書']}")
    L.append("■ 行の単位(回 | 増えた数 | 見本の本数 | つないだ作り手の行に見本のキーが在る本数)")
    for k in res["回"]:
        if k["行の単位で照合できた本数"] is None:
            continue
        L.append(f"  {k['回']} | {k['増えた数']} | {k['見本の本数']} | {k['行の単位で照合できた本数']}")
    if not ryaku:
        L.append("■ つなぎ(回 | 作り手 | 文書の行)")
        for k in res["回"]:
            if k["つないだ作り手"] or k["つないだ文書の行"]:
                L.append(f"  {k['回']} | {'; '.join(m or '(空)' for m in k['つないだ作り手']) or '-'} | "
                         f"{'; '.join(k['つないだ文書の行']) or '-'}")
    L.append("■ 補助の印(回の数) " + " / ".join(f"{k} {v}" for k, v in res["補助の印の数"].items()))
    L.append(f"■ 作り手の表 行の数 {res['作り手の表の行の数の合計']} = つないだ {res['つないだ作り手の行の数']}"
             f" + つないでいない {res['つないでいない作り手の行の数']} + 別枠 {res['作り手の表で別枠に回った行の数']}")
    L.append("■ 別枠 " + " / ".join(f"{k} {v}" for k, v in res["別枠の数"].items()))
    for b in res["別枠"]:
        L.append(f"  {b['理由']} [{b['表']}] {b['行']}")
    return "\n".join(L)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--daichou", required=True, help="回の台帳")
    ap.add_argument("--tsukurite", required=True, help="作り手ごとの行数の表(rule × 作り手の字)")
    ap.add_argument("--bunsho", required=True, help="文書の数の表(人が文書から写す)")
    ap.add_argument("--tsunagi", required=True, help="つなぎの登録表(人が出典つきで書く)")
    ap.add_argument("--mihon", help="見本の表(任意。--ima と組で使う)")
    ap.add_argument("--ima", help="いまの表のキー(任意)")
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--csv", action="store_true")
    ap.add_argument("--ryaku", action="store_true", help="区分 (F) の行とつなぎの表示を省く(sha256 は省かない字から取る)")
    ns = ap.parse_args(argv)
    if bool(ns.mihon) != bool(ns.ima):
        print("表が読めない: --mihon と --ima は組で渡す", file=sys.stderr)
        return 2
    try:
        t = [read_csv(ns.daichou, H_DAICHOU), read_csv(ns.tsukurite, H_TSUKURITE),
             read_csv(ns.bunsho, H_BUNSHO), read_csv(ns.tsunagi, H_TSUNAGI)]
        if ns.mihon:
            t += [read_csv(ns.mihon, H_MIHON), read_csv(ns.ima, H_IMA)]
        res = narabu(*t)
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
    look = (sum(v for k, v in res["区分の行の数"].items() if k != KA) + sum(res["補助の印の数"].values())
            + sum(res["別枠の数"].values()))
    return 3 if look else 0


if __name__ == "__main__":
    sys.exit(main())
