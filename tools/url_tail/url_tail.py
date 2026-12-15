"""url_tail — 行の表の説明の字と URL の字を、URL の末尾の名と字の中のファイル名で左右に並べ、区分を付ける部品。

URL を字のまま部品(scheme / host / path / 末尾の名 / 拡張子 / クエリと断片)に分け、説明の字の中から
登録した拡張子で終わるファイル名を拾い、字の完全一致で比べて 6 つの区分を付けたところで止まる。
どちらの欄が正しいかを返さない。URL を開かない(使うのは urllib.parse.urlsplit と posixpath の字の操作だけ)。
パーセントの符号を戻さない。大文字と小文字を寄せない。URL を補わない。字を書き直さない。今日の日付を読まない。

  python url_tail.py --gyou gyou.csv --kakuchoushi kakuchoushi.csv [--verify] [--ryaku] [--json | --csv]

終了コード: 0 = 全部の行が (A) で補助の印も別枠も無い / 3 = 人が見るところが在る / 2 = 表が読めない / 4 = 検算が合わない
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import posixpath
import re
import sys
from urllib.parse import urlsplit

GYOU_HEAD = ["行の id", "項目", "説明の字", "URL の字", "出典"]
KAKU_HEAD = ["拡張子", "理由", "出典"]

# 説明の字の中のファイル名の拾い方(道具に固定した 1 通り。利用者の正規表現は受け取らない):
# 英数字・_ ・- ・. が続く語のうち、登録した拡張子で終わり、拡張子の前に 1 字以上あるもの。
WORD = re.compile(r"[A-Za-z0-9_.\-]+")

KUBUN = {
    "A": "(A) 字の中の名と URL の末尾の名が同じ",
    "B": "(B) 字の中に名があり URL の末尾の名は別",
    "C": "(C) URL の path が / で終わり末尾の名が無い",
    "D": "(D) 字の中に名があり URL が空",
    "E": "(E) 字の中に名が無く URL の末尾にだけ名がある",
    "F": "(F) 字の中に名が無く URL も空",
}
KEYS = list(KUBUN)

SHIRUSHI = [
    "字の中の名の拡張子と URL の末尾の拡張子が違う",
    "1 つの項目が 2 つ以上の区分にまたがる",
    "1 つの URL に説明の字が 2 通り以上つく",
    "URL にクエリか断片が在る",
]

BETSU = [
    "出典の欄が空",
    "行の id が 2 行に在る",
    "URL の scheme が http https 以外",
    "URL の host が空",
    "拡張子の登録表に同じ拡張子が 2 行",
    "登録した拡張子が 1 行にも当たらない",
]

NO_URL = "URL なし"


class InputError(Exception):
    pass


def read_csv(text: str, head: list[str], name: str) -> list[dict]:
    rd = csv.reader(io.StringIO(text))
    rows = list(rd)
    if not rows or rows[0] != head:
        raise InputError(f"{name} の見出しが違う: 期待 {head}")
    out = []
    for r in rows[1:]:
        if not r:
            continue
        if len(r) != len(head):
            raise InputError(f"{name} の列の数が違う行: {r}")
        out.append(dict(zip(head, r)))
    return out


def names_in(text: str, exts: list[str]) -> list[str]:
    """説明の字の中のファイル名を、現れた順に重ねずに返す。"""
    out: list[str] = []
    for w in WORD.findall(text):
        for e in exts:
            if w.endswith(e) and len(w) > len(e):
                if w not in out:
                    out.append(w)
                break
    return out


def parts(url: str) -> dict:
    """URL を字のまま部品に分ける。開かない。符号を戻さない。"""
    if url == "":
        return {"scheme": "", "host": "", "path": "", "末尾の名": "", "拡張子": "", "クエリと断片": False}
    sp = urlsplit(url)
    path = sp.path
    tail = "" if path.endswith("/") or path == "" else posixpath.basename(path)
    ext = posixpath.splitext(tail)[1] if tail else ""
    return {"scheme": sp.scheme, "host": sp.netloc, "path": path, "末尾の名": tail, "拡張子": ext,
            "クエリと断片": bool(sp.query or sp.fragment or url.endswith("?") or url.endswith("#"))}


def kubun(names: list[str], url: str, p: dict) -> str:
    if url == "":
        return "D" if names else "F"
    if p["末尾の名"] == "":
        return "C"
    if not names:
        return "E"
    return "A" if p["末尾の名"] in names else "B"


def run(gyou_text: str, kaku_text: str) -> dict:
    gyou = read_csv(gyou_text, GYOU_HEAD, "行の表")
    kaku = read_csv(kaku_text, KAKU_HEAD, "拡張子の登録表")
    betsu: list[dict] = []

    # 拡張子の登録表
    kc: dict[str, int] = {}
    for k in kaku:
        kc[k["拡張子"]] = kc.get(k["拡張子"], 0) + 1
    exts: list[str] = []
    for k in sorted(kaku, key=lambda k: (k["拡張子"], k["理由"], k["出典"])):
        if k["出典"] == "":
            betsu.append({"理由": BETSU[0], "表": "拡張子の登録表", "行": k})
            continue
        if kc[k["拡張子"]] > 1:
            betsu.append({"理由": BETSU[4], "表": "拡張子の登録表", "行": k})
        if k["拡張子"] not in exts and k["拡張子"] != "":
            exts.append(k["拡張子"])
    exts.sort(key=lambda e: (-len(e), e))   # 長い拡張子から当てる(.html と .htm)

    # 行の表
    ic: dict[str, int] = {}
    for g in gyou:
        ic[g["行の id"]] = ic.get(g["行の id"], 0) + 1
    ok_rows = []
    for g in sorted(gyou, key=lambda g: (g["行の id"], g["項目"], g["説明の字"], g["URL の字"], g["出典"])):
        if g["出典"] == "":
            betsu.append({"理由": BETSU[0], "表": "行の表", "行": g})
            continue
        if ic[g["行の id"]] > 1:
            betsu.append({"理由": BETSU[1], "表": "行の表", "行": g})
            continue
        p = parts(g["URL の字"])
        if g["URL の字"] != "" and p["scheme"] not in ("http", "https"):
            betsu.append({"理由": BETSU[2], "表": "行の表", "行": g})
            continue
        if g["URL の字"] != "" and p["host"] == "":
            betsu.append({"理由": BETSU[3], "表": "行の表", "行": g})
            continue
        ok_rows.append((g, p))

    used_ext: set[str] = set()
    groups: dict[tuple, dict] = {}
    for g, p in ok_rows:
        nm = names_in(g["説明の字"], exts)
        for n in nm:
            for e in exts:
                if n.endswith(e):
                    used_ext.add(e)
                    break
        if p["拡張子"] in exts:
            used_ext.add(p["拡張子"])
        key = (g["項目"], g["説明の字"], g["URL の字"])
        if key not in groups:
            groups[key] = {"項目": g["項目"], "説明の字": g["説明の字"], "URL の字": g["URL の字"], **p,
                           "字の中のファイル名": nm, "行の数": 0, "区分": kubun(nm, g["URL の字"], p)}
        groups[key]["行の数"] += 1
    for e in exts:
        if e not in used_ext:
            for k in kaku:
                if k["拡張子"] == e and k["出典"] != "":
                    betsu.append({"理由": BETSU[5], "表": "拡張子の登録表", "行": k})

    # 補助の印
    items_k: dict[str, set] = {}
    url_s: dict[str, set] = {}
    for gr in groups.values():
        items_k.setdefault(gr["項目"], set()).add(gr["区分"])
        if gr["URL の字"] != "":
            url_s.setdefault(gr["URL の字"], set()).add(gr["説明の字"])
    lines = []
    for gr in sorted(groups.values(), key=lambda r: (r["区分"], r["項目"], r["説明の字"], r["URL の字"])):
        m = []
        if gr["拡張子"] and gr["字の中のファイル名"]:
            name_exts = {posixpath.splitext(n)[1] for n in gr["字の中のファイル名"]}
            if gr["拡張子"] not in name_exts:
                m.append(SHIRUSHI[0])
        if gr["URL の字"] != "" and len(url_s[gr["URL の字"]]) >= 2:
            m.append(SHIRUSHI[2])
        if gr["クエリと断片"]:
            m.append(SHIRUSHI[3])
        lines.append({**gr, "区分の名": KUBUN[gr["区分"]], "印": m})
    matagu = sorted(k for k, v in items_k.items() if len(v) >= 2)
    url_multi = sorted(u for u, v in url_s.items() if len(v) >= 2)
    shirushi_count = {
        SHIRUSHI[0]: sum(1 for x in lines if SHIRUSHI[0] in x["印"]),
        SHIRUSHI[1]: len(matagu),
        SHIRUSHI[2]: len(url_multi),
        SHIRUSHI[3]: sum(1 for x in lines if SHIRUSHI[3] in x["印"]),
    }

    # 区分ごと
    by_k = {k: {"行の数": 0, "かたまり": 0, "項目": set()} for k in KEYS}
    for x in lines:
        b = by_k[x["区分"]]
        b["行の数"] += x["行の数"]
        b["かたまり"] += 1
        b["項目"].add(x["項目"])
    kubun_tbl = {k: {"行の数": v["行の数"], "かたまり": v["かたまり"], "項目の数": len(v["項目"])} for k, v in by_k.items()}

    # 出力 2: host × 区分
    host_tbl: dict[str, dict[str, int]] = {}
    for x in lines:
        h = x["host"] if x["URL の字"] != "" else NO_URL
        host_tbl.setdefault(h, {k: 0 for k in KEYS})[x["区分"]] += x["行の数"]
    hosts = sorted(h for h in host_tbl if h != NO_URL) + ([NO_URL] if NO_URL in host_tbl else [])
    host_rows = [{"host": h, **host_tbl[h], "合計": sum(host_tbl[h].values())} for h in hosts]
    col_tot = {k: sum(host_tbl[h][k] for h in hosts) for k in KEYS}
    host_total = {"host": "合計", **col_tot, "合計": sum(col_tot.values())}

    # 出力 3: 項目ごとの左右
    it: dict[str, dict] = {}
    for x in lines:
        d = it.setdefault(x["項目"], {"項目": x["項目"], "行の数": 0, "字": set(), "URL": set(),
                                     **{k: 0 for k in KEYS}, "字に名がある行": 0, "URL の末尾に名がある行": 0})
        d["行の数"] += x["行の数"]
        d["字"].add(x["説明の字"])
        d["URL"].add(x["URL の字"])
        d[x["区分"]] += x["行の数"]
        if x["字の中のファイル名"]:
            d["字に名がある行"] += x["行の数"]
        if x["末尾の名"]:
            d["URL の末尾に名がある行"] += x["行の数"]
    item_rows = []
    for k in sorted(it):
        d = it[k]
        item_rows.append({"項目": k, "行の数": d["行の数"], "説明の字の通り数": len(d["字"]), "URL の通り数": len(d["URL"]),
                          **{q: d[q] for q in KEYS}, "字に名がある行": d["字に名がある行"],
                          "URL の末尾に名がある行": d["URL の末尾に名がある行"], "区分にまたがる": k in matagu})

    betsu_rows_gyou = sum(1 for b in betsu if b["表"] == "行の表")
    betsu_count = {r: sum(1 for b in betsu if b["理由"] == r) for r in BETSU}
    kensan = {
        "1": len(gyou) == sum(v["行の数"] for v in kubun_tbl.values()) + betsu_rows_gyou,
        "2": host_total["合計"] == sum(x["行の数"] for x in lines),
        "3": all(col_tot[k] == kubun_tbl[k]["行の数"] == sum(r[k] for r in item_rows) for k in KEYS),
    }
    distinct = {
        "説明の字": len({g["説明の字"] for g, _ in ok_rows}),
        "URL の字": len({g["URL の字"] for g, _ in ok_rows}),
        "host": len({p["host"] for _, p in ok_rows if p["host"]}),
        "項目": len({g["項目"] for g, _ in ok_rows}),
    }
    return {"行の表の行の数": len(gyou), "拡張子": sorted(exts), "かたまり": lines, "区分": kubun_tbl,
            "host × 区分": host_rows, "host × 区分の合計": host_total, "項目ごと": item_rows,
            "区分にまたがる項目": matagu, "説明の字が 2 通り以上の URL": url_multi,
            "補助の印": shirushi_count, "通り数": distinct, "別枠": betsu, "別枠の件数": betsu_count, "検算": kensan}


LINE_HEAD = ["区分", "項目", "説明の字", "URL の字", "scheme", "host", "path", "末尾の名", "拡張子", "クエリと断片",
             "字の中のファイル名", "行の数", "印"]


def to_csv(res: dict) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(LINE_HEAD)
    for x in res["かたまり"]:
        w.writerow([x["区分"], x["項目"], x["説明の字"], x["URL の字"], x["scheme"], x["host"], x["path"], x["末尾の名"],
                    x["拡張子"], "在る" if x["クエリと断片"] else "", " ".join(x["字の中のファイル名"]), x["行の数"],
                    ";".join(x["印"])])
    return buf.getvalue()


def to_json(res: dict) -> str:
    return json.dumps(res, ensure_ascii=False, sort_keys=True, indent=1, default=sorted)


def sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def verify(gyou_text: str, kaku_text: str, res: dict) -> dict:
    a = run(gyou_text, kaku_text)
    r = run(_rev(gyou_text), _rev(kaku_text))
    v = dict(res["検算"])
    v["4"] = sha(to_csv(a)) == sha(to_csv(res)) and sha(to_json(a)) == sha(to_json(res))
    v["5"] = sha(to_csv(r)) == sha(to_csv(res)) and sha(to_json(r)) == sha(to_json(res))
    return v


def _rev(text: str) -> str:
    lines = text.splitlines()
    if len(lines) <= 1:
        return text
    return "\n".join([lines[0]] + list(reversed(lines[1:]))) + "\n"


KENSAN_TXT = {
    "1": "行の表の行数 = 区分 (A)〜(F) の行の数の合計 + 別枠に回った行",
    "2": "host × 区分の表の合計 = かたまりの行の数の合計",
    "3": "区分ごとの合計が、かたまり・host × 区分・項目ごとの 3 か所で同じ",
    "4": "同じ入力で 2 回走らせて、csv と json の sha256 が同じ",
    "5": "入力の行の順を逆にしても、csv と json の sha256 が同じ",
}


def render(res: dict, ryaku: bool, ver: dict | None) -> str:
    o = []
    c = res["通り数"]
    o.append(f"■ 行の表 {res['行の表の行の数']} 行 / かたまり {len(res['かたまり'])} / 項目 {c['項目']} / "
             f"説明の字 {c['説明の字']} 通り / URL の字 {c['URL の字']} 通り(空を含む)/ host {c['host']} 通り")
    o.append(f"■ 登録した拡張子 {' '.join(res['拡張子'])}")
    o.append("■ かたまり(区分 | 項目 | 字の中の名 | URL の末尾の名 | 行の数 | 印)")
    for x in res["かたまり"]:
        if ryaku and x["区分"] in ("A", "C", "E"):
            continue
        tail = x["末尾の名"] if x["URL の字"] != "" else "(URL なし)"
        if x["URL の字"] != "" and x["末尾の名"] == "":
            tail = "(/ で終わる)"
        o.append(f"  {x['区分']} | {x['項目']} | {' '.join(x['字の中のファイル名']) or '-'} | {tail} | {x['行の数']} | "
                 f"{';'.join(x['印']) or '-'}")
    o.append("■ 区分(行の数 / かたまり / 項目の数)")
    for k in KEYS:
        v = res["区分"][k]
        o.append(f"  {KUBUN[k]}: {v['行の数']} 行 / {v['かたまり']} / {v['項目の数']} 項目")
    o.append("■ host × 区分(host | A | B | C | D | E | F | 合計)")
    for h in res["host × 区分"] + [res["host × 区分の合計"]]:
        o.append("  " + " | ".join([h["host"]] + [str(h[k]) for k in KEYS] + [str(h["合計"])]))
    o.append("■ 区分にまたがる項目(項目 | 行の数 | A | B | C | D | E | F | 字に名がある行 | URL の末尾に名がある行)")
    for r in res["項目ごと"]:
        if r["区分にまたがる"]:
            o.append("  " + " | ".join([r["項目"], str(r["行の数"])] + [str(r[k]) for k in KEYS]
                                       + [str(r["字に名がある行"]), str(r["URL の末尾に名がある行"])]))
    o.append("■ 補助の印 " + " / ".join(f"{k} {v}" for k, v in res["補助の印"].items()))
    o.append("■ 別枠 " + " / ".join(f"{k} {v}" for k, v in res["別枠の件数"].items()))
    for b in res["別枠"]:
        o.append(f"  {b['理由']} | {b['表']} | {json.dumps(b['行'], ensure_ascii=False)}")
    o.append(f"sha256 csv {sha(to_csv(res))}")
    o.append(f"sha256 json {sha(to_json(res))}")
    if ver is not None:
        for k in ["1", "2", "3", "4", "5"]:
            o.append(f"検算 {k} {KENSAN_TXT[k]}: {'合う' if ver[k] else '合わない'}")
    return "\n".join(o) + "\n"


def exit_code(res: dict, ver: dict | None) -> int:
    if ver is not None and not all(ver.values()):
        return 4
    clean = (all(x["区分"] == "A" for x in res["かたまり"]) and not any(res["補助の印"].values()) and not res["別枠"])
    return 0 if clean else 3


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="説明の字の中のファイル名と URL の末尾の名を左右に並べる(URL は開かない)")
    ap.add_argument("--gyou", required=True, help="行の表 CSV(行の id, 項目, 説明の字, URL の字, 出典)")
    ap.add_argument("--kakuchoushi", required=True, help="拡張子の登録表 CSV(拡張子, 理由, 出典)")
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--ryaku", action="store_true", help="(A)(C)(E) のかたまりの行を省く(区分ごとの数は省かない)")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--json", action="store_true")
    g.add_argument("--csv", action="store_true")
    a = ap.parse_args(argv)
    try:
        with open(a.gyou, encoding="utf-8", newline="") as fh:
            gt = fh.read()
        with open(a.kakuchoushi, encoding="utf-8", newline="") as fh:
            kt = fh.read()
        res = run(gt, kt)
    except (OSError, InputError, UnicodeDecodeError) as e:
        print(f"読めない: {e}", file=sys.stderr)
        return 2
    ver = verify(gt, kt, res) if a.verify else None
    out = to_json(res) + "\n" if a.json else to_csv(res) if a.csv else render(res, a.ryaku, ver)
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stdout.write(out)
    return exit_code(res, ver)


if __name__ == "__main__":
    sys.exit(main())
