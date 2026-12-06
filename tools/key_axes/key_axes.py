"""key_axes — 方針の文書に書いた「引く軸」と、表の行が持つ絞り込みの欄の名前を、項目ごとに左右に並べる。

入力は 4 表(CSV、UTF-8)。どの行にも出典の欄が要る。
  1 方針の表        項目id, 項目名, 基準日種別, 軸の欄, 表の形, 出典
  2 軸の分け方の表  項目id, 軸の名前, 出典            (人が「軸の欄」の字から切り出した 1 つ 1 行)
  3 行の表          rule名, 基準日種別, 欄の名前, payloadの種別, payloadの中の欄, 行数, 出典
  4 対応表          項目id, rule名, 軸の対, 出典      (軸の対 = 「方針の軸=行の欄」を ; で並べる。空でよい)

「欄の名前」「payloadの中の欄」「軸の対」は、表の書式として ; で並べる(方針の「軸の欄」の字は割らない)。

この部品がしないこと: どちらが正しいかを返す / 軸の名前を寄せる / 項目名を寄せる / 字を割る /
行を書き直す / 値を引く / 通信する / 日付を読む / 利用者の書いた式を評価する。
出力は標準出力だけで、ファイルは書かない。
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from pathlib import Path

KUBUN = ("A", "B", "C", "D", "E", "F")
KUBUN_NO_IMI = {
    "A": "軸の名前の並びが字のまま同じ",
    "B": "軸の数は同じで、字は違うが対応表に対が全部在る",
    "C": "軸の数は同じで、対応表に対が無い軸が在る",
    "D": "軸の数が違う",
    "E": "1 項目に rule が 2 つ以上、または 1 rule に項目が 2 つ以上",
    "F": "片側にしか無い",
}
SHIRUSHI = (
    "両側とも軸なし",
    "基準日の種別の字が同じでない",
    "表の形の字と payload の種別が同じでない",
    "方針の軸の名前が payload の中の欄に在る",
    "方針だけ",
    "行だけ",
)
BETSUWAKU = (
    "出典が空",
    "同じ項目の id が 2 行",
    "同じ rule の名前が 2 行",
    "対応表が指す id か名前が無い",
    "分け方の表の項目の id が方針の表に無い",
    "行数が数に読めない",
)
COLS = {
    "houshin": ("項目id", "項目名", "基準日種別", "軸の欄", "表の形", "出典"),
    "wakekata": ("項目id", "軸の名前", "出典"),
    "gyou": ("rule名", "基準日種別", "欄の名前", "payloadの種別", "payloadの中の欄", "行数", "出典"),
    "taiou": ("項目id", "rule名", "軸の対", "出典"),
}
HYOU_NO_NAMAE = {"houshin": "方針の表", "wakekata": "軸の分け方の表", "gyou": "行の表", "taiou": "対応表"}
# 持たない経路の語。自分のソースを数えるときに自分で当たらないよう、2 つに切って書く。
MOTANAI = tuple(a + b for a, b in (
    ("re.", "compile"), ("sub", "process"), ("url", "lib"), ("to", "day"), ("diff", "lib"),
    ("import", "lib"), ("run", "py"), ("soc", "ket"), ("date", "time"), ("requ", "ests"),
))


class HyouError(ValueError):
    """表が読めない(見出しが足りない、対応表に同じ対が 2 行在る、など)。"""


def read_table(path: Path, kind: str) -> list[dict[str, str]]:
    with open(path, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        head = reader.fieldnames or []
        missing = [c for c in COLS[kind] if c not in head]
        if missing:
            raise HyouError(f"{HYOU_NO_NAMAE[kind]}に見出しが足りない: {' / '.join(missing)}")
        return [{c: (row.get(c) or "").strip() for c in COLS[kind]} for row in reader]


def narabi(cell: str) -> list[str]:
    """; で並べた欄を名前の並びにする(空は除く、重なりは 1 つにして字の順に並べる)。"""
    return sorted({p.strip() for p in cell.split(";") if p.strip()})


def tsui(cell: str) -> list[tuple[str, str]]:
    out = []
    for part in cell.split(";"):
        if not part.strip():
            continue
        if part.count("=") != 1:
            raise HyouError(f"軸の対は「方針の軸=行の欄」で書く: {part.strip()}")
        left, right = part.split("=")
        out.append((left.strip(), right.strip()))
    return sorted(set(out))


def gyou_bangou(shutten: str) -> int:
    """出典の末尾に並ぶ数字を行番号として読む(無ければ大きな数)。並べる順にだけ使う。"""
    digits = ""
    for ch in reversed(shutten):
        if ch in "0123456789":
            digits = ch + digits
        elif digits:
            break
    return int(digits) if digits else 10 ** 9


def zenbu_tsui_ga_aru(p_only: list[str], r_only: list[str], pairs: set[tuple[str, str]]) -> bool:
    """字が違う軸を、対応表の対だけで 1 対 1 に結び切れるか。"""
    if not p_only:
        return not r_only
    head, rest = p_only[0], p_only[1:]
    for r in r_only:
        if (head, r) in pairs and zenbu_tsui_ga_aru(rest, [x for x in r_only if x != r], pairs):
            return True
    return False


def narabu(houshin, wakekata, gyou, taiou) -> dict:
    """4 表を読んだ行から、出力 1〜3 と別枠を作る。入力の行の順には依らない。"""
    betsu: list[dict] = []

    def otosu(kind: str, row: dict, riyuu: str) -> None:
        betsu.append({"表": HYOU_NO_NAMAE[kind], "理由": riyuu, "行": {c: row[c] for c in COLS[kind]}})

    # 対応表に同じ対が 2 行在ると、どちらの軸の対を使うかを道具が選ぶことになるので、読まずに止まる
    seen = set()
    for t in taiou:
        key = (t["項目id"], t["rule名"])
        if key in seen:
            raise HyouError(f"対応表に同じ対が 2 行在る: {key[0]} / {key[1]}")
        seen.add(key)

    # ---- 方針の表
    id_count: dict[str, int] = {}
    for h in houshin:
        id_count[h["項目id"]] = id_count.get(h["項目id"], 0) + 1
    items: dict[str, dict] = {}
    for h in houshin:
        if not h["出典"]:
            otosu("houshin", h, BETSUWAKU[0])
        elif id_count[h["項目id"]] > 1:
            otosu("houshin", h, BETSUWAKU[1])
        else:
            items[h["項目id"]] = h

    # ---- 行の表
    name_count: dict[str, int] = {}
    for g in gyou:
        name_count[g["rule名"]] = name_count.get(g["rule名"], 0) + 1
    rules: dict[str, dict] = {}
    for g in gyou:
        if not g["出典"]:
            otosu("gyou", g, BETSUWAKU[0])
        elif name_count[g["rule名"]] > 1:
            otosu("gyou", g, BETSUWAKU[2])
        elif not (g["行数"].isascii() and g["行数"].isdigit()):
            otosu("gyou", g, BETSUWAKU[5])
        else:
            rules[g["rule名"]] = g

    # ---- 軸の分け方の表
    axes: dict[str, set[str]] = {i: set() for i in items}
    for w in wakekata:
        if not w["出典"]:
            otosu("wakekata", w, BETSUWAKU[0])
        elif w["項目id"] not in items:
            otosu("wakekata", w, BETSUWAKU[4])
        elif w["軸の名前"]:
            axes[w["項目id"]].add(w["軸の名前"])

    # ---- 対応表
    links: list[dict] = []
    for t in taiou:
        if not t["出典"]:
            otosu("taiou", t, BETSUWAKU[0])
        elif t["項目id"] not in items or t["rule名"] not in rules:
            otosu("taiou", t, BETSUWAKU[3])
        else:
            links.append(t)
    n_taiou_betsu = len(taiou) - len(links)

    rules_of: dict[str, set[str]] = {}
    items_of: dict[str, set[str]] = {}
    for t in links:
        rules_of.setdefault(t["項目id"], set()).add(t["rule名"])
        items_of.setdefault(t["rule名"], set()).add(t["項目id"])

    def hidari(h: dict) -> dict:
        return {"項目id": h["項目id"], "名前": h["項目名"], "基準日種別": h["基準日種別"], "軸の欄": h["軸の欄"],
                "軸の名前": sorted(axes[h["項目id"]]), "表の形": h["表の形"], "出典": h["出典"]}

    def migi(g: dict) -> dict:
        return {"名前": g["rule名"], "基準日種別": g["基準日種別"], "欄の名前": narabi(g["欄の名前"]),
                "payloadの種別": g["payloadの種別"], "payloadの中の欄": narabi(g["payloadの中の欄"]),
                "行数": int(g["行数"]), "出典": g["出典"]}

    out1: list[dict] = []
    for t in links:
        h, g = items[t["項目id"]], rules[t["rule名"]]
        left, right = hidari(h), migi(g)
        p, r = set(left["軸の名前"]), set(right["欄の名前"])
        pairs = set(tsui(t["軸の対"]))
        if len(rules_of[t["項目id"]]) > 1 or len(items_of[t["rule名"]]) > 1:
            kubun = "E"
        elif p == r:
            kubun = "A"
        elif len(p) != len(r):
            kubun = "D"
        elif zenbu_tsui_ga_aru(sorted(p - r), sorted(r - p), pairs):
            kubun = "B"
        else:
            kubun = "C"
        shirushi = []
        if not p and not r:
            shirushi.append(SHIRUSHI[0])
        if left["基準日種別"] != right["基準日種別"]:
            shirushi.append(SHIRUSHI[1])
        if left["表の形"] != right["payloadの種別"]:
            shirushi.append(SHIRUSHI[2])
        if p & set(right["payloadの中の欄"]):
            shirushi.append(SHIRUSHI[3])
        out1.append({"区分": kubun, "方針": left, "行": right, "印": shirushi,
                     "軸の対": [f"{a}={b}" for a, b in sorted(pairs)], "対応の出典": t["出典"]})
    out1.sort(key=lambda x: (gyou_bangou(x["方針"]["出典"]), x["方針"]["項目id"], x["行"]["名前"]))

    houshin_dake = sorted((i for i in items if i not in rules_of), key=lambda i: (gyou_bangou(items[i]["出典"]), i))
    gyou_dake = sorted(n for n in rules if n not in items_of)
    for i in houshin_dake:
        out1.append({"区分": "F", "方針": hidari(items[i]), "行": None, "印": [SHIRUSHI[4]], "軸の対": [], "対応の出典": ""})
    for n in gyou_dake:
        out1.append({"区分": "F", "方針": None, "行": migi(rules[n]), "印": [SHIRUSHI[5]], "軸の対": [], "対応の出典": ""})

    # ---- 出力 2: 軸の名前ごと
    tsui_ni_aru = set()
    for t in links:
        for a, b in tsui(t["軸の対"]):
            tsui_ni_aru.update((a, b))
    names = set()
    for i in items:
        names |= axes[i]
    for g in rules.values():
        names |= set(narabi(g["欄の名前"]))
    out2 = []
    for name in sorted(names):
        its = sorted(i for i in items if name in axes[i])
        rs = sorted(n for n, g in rules.items() if name in narabi(g["欄の名前"]))
        out2.append({"軸の名前": name, "方針の項目": its, "行のrule": rs,
                     "行数": sum(int(rules[n]["行数"]) for n in rs), "対応表の対": name in tsui_ni_aru})
    jiku_nashi_item = sorted(i for i in items if not axes[i])
    jiku_nashi_rule = sorted(n for n, g in rules.items() if not narabi(g["欄の名前"]))
    jiku_nashi = {"方針の項目": jiku_nashi_item, "行のrule": jiku_nashi_rule,
                  "行数": sum(int(rules[n]["行数"]) for n in jiku_nashi_rule)}

    # ---- 出力 3: 件数(1 つの率にまとめない)
    paired = [x for x in out1 if x["区分"] != "F"]
    out3 = {
        "区分": {k: sum(1 for x in out1 if x["区分"] == k) for k in KUBUN},
        "印": {s: sum(1 for x in out1 if s in x["印"]) for s in SHIRUSHI},
        "基準日の種別": {"同じ": sum(1 for x in paired if SHIRUSHI[1] not in x["印"]),
                         "同じでない": sum(1 for x in paired if SHIRUSHI[1] in x["印"])},
        "表の形": {"同じ": sum(1 for x in paired if SHIRUSHI[2] not in x["印"]),
                   "同じでない": sum(1 for x in paired if SHIRUSHI[2] in x["印"])},
        "別枠": {b: sum(1 for x in betsu if x["理由"] == b) for b in BETSUWAKU},
    }
    betsu.sort(key=lambda x: (BETSUWAKU.index(x["理由"]), x["表"], json.dumps(x["行"], ensure_ascii=False, sort_keys=True)))
    return {
        "出力1": out1, "出力2": out2, "軸なし": jiku_nashi, "出力3": out3, "別枠": betsu,
        "数": {"方針の項目": len(items), "行のrule": len(rules), "行の行数": sum(int(g["行数"]) for g in rules.values()),
               "対応表の行": len(taiou), "対応表の別枠": n_taiou_betsu,
               "方針だけ": len(houshin_dake), "行だけ": len(gyou_dake)},
    }


def render(res: dict) -> str:
    def jiku(names: list[str]) -> str:
        return " ; ".join(names) if names else "(軸なし)"

    lines = []
    for k in KUBUN:
        rows = [x for x in res["出力1"] if x["区分"] == k]
        lines.append(f"■ {k} {KUBUN_NO_IMI[k]} {len(rows)} 行")
        for x in rows:
            h, g = x["方針"], x["行"]
            left = f"{h['名前']}〔{h['基準日種別']} | {h['軸の欄']} | {h['表の形']}〕({h['出典']})" if h else "(なし)"
            right = f"{g['名前']}〔{g['基準日種別']} | {jiku(g['欄の名前'])} | {g['payloadの種別']} | {g['行数']} 行〕({g['出典']})" if g else "(なし)"
            lines.append(f"  左 {left}")
            lines.append(f"  右 {right}")
            if h and g:
                lines.append(f"     切り出した軸〔{jiku(h['軸の名前'])}〕 登録した対〔{' ; '.join(x['軸の対']) or 'なし'}〕")
            if x["印"]:
                lines.append(f"     印 {' / '.join(x['印'])}")
    lines.append("■ 軸の名前ごと(方針の項目の数 / 行の rule の数と行数 / 対応表に対が在るか)")
    for a in res["出力2"]:
        lines.append(f"  {a['軸の名前']}: 方針 {len(a['方針の項目'])} 項目 / 行 {len(a['行のrule'])} rule {a['行数']} 行 / 対 {'在る' if a['対応表の対'] else '無い'}")
    n = res["軸なし"]
    lines.append(f"  (軸なし): 方針 {len(n['方針の項目'])} 項目 / 行 {len(n['行のrule'])} rule {n['行数']} 行")
    o3 = res["出力3"]
    lines.append("■ 件数 区分 " + " / ".join(f"{k} {o3['区分'][k]}" for k in KUBUN))
    lines.append("■ 件数 印 " + " / ".join(f"{s} {o3['印'][s]}" for s in SHIRUSHI))
    lines.append(f"■ 件数 基準日の種別(対になった行) 同じ {o3['基準日の種別']['同じ']} / 同じでない {o3['基準日の種別']['同じでない']}")
    lines.append(f"■ 件数 表の形と payload の種別(対になった行) 同じ {o3['表の形']['同じ']} / 同じでない {o3['表の形']['同じでない']}")
    lines.append("■ 別枠 " + " / ".join(f"{b} {o3['別枠'][b]}" for b in BETSUWAKU))
    for b in res["別枠"]:
        lines.append(f"  {b['理由']}〔{b['表']}〕 " + " | ".join(v for v in b["行"].values()))
    return "\n".join(lines) + "\n"


def verify(tables: tuple, res: dict, source_path: Path | None = None) -> list[tuple[str, bool]]:
    houshin, wakekata, gyou, taiou = tables
    out1, num, o3 = res["出力1"], res["数"], res["出力3"]
    checks = []
    checks.append(("検算 1 左右の表の行数 = 対応表の行 + 方針だけ + 行だけ − 別枠に落ちた対応表の行",
                   len(out1) == num["対応表の行"] + num["方針だけ"] + num["行だけ"] - num["対応表の別枠"]))
    checks.append(("検算 2 区分 6 値の件数の和 = 左右の表の行数", sum(o3["区分"].values()) == len(out1)))
    with_axis = set()
    for a in res["出力2"]:
        with_axis.update(a["行のrule"])
    checks.append(("検算 3 軸を持つ rule と軸なしの rule を合わせると行の表の rule の数に戻る",
                   len(with_axis) + len(res["軸なし"]["行のrule"]) == num["行のrule"]
                   and not (with_axis & set(res["軸なし"]["行のrule"]))))
    base = hashlib.sha256(render(res).encode("utf-8")).hexdigest()
    rev = narabu(houshin[::-1], wakekata[::-1], gyou[::-1], taiou[::-1])
    checks.append(("検算 4 入力の行の順を逆にしても出力の sha256 が同じ",
                   hashlib.sha256(render(rev).encode("utf-8")).hexdigest() == base))
    src = (source_path or Path(__file__)).read_text(encoding="utf-8")
    checks.append(("検算 5 道具のソースに持たない経路の語が出ない", sum(src.count(w) for w in MOTANAI) == 0))
    return checks


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="方針の文書に書いた軸と、行が持つ絞り込みの欄の名前を左右に並べる")
    ap.add_argument("--houshin", required=True, help="方針の表(CSV)")
    ap.add_argument("--wakekata", required=True, help="軸の分け方の表(CSV)")
    ap.add_argument("--gyou", required=True, help="行の表(CSV)")
    ap.add_argument("--taiou", required=True, help="対応表(CSV)")
    ap.add_argument("--json", action="store_true", help="JSON で出す")
    ap.add_argument("--verify", action="store_true", help="検算 5 つを付ける")
    a = ap.parse_args(argv)
    try:
        tables = (read_table(Path(a.houshin), "houshin"), read_table(Path(a.wakekata), "wakekata"),
                  read_table(Path(a.gyou), "gyou"), read_table(Path(a.taiou), "taiou"))
        res = narabu(*tables)
    except (OSError, UnicodeDecodeError, HyouError, csv.Error) as e:
        print(f"表が読めない: {e}", file=sys.stderr)
        return 2
    out = sys.stdout
    if hasattr(out, "reconfigure"):
        out.reconfigure(encoding="utf-8")
    out.write(json.dumps(res, ensure_ascii=False, indent=1) + "\n" if a.json else render(res))
    ok = True
    if a.verify:
        for label, good in verify(tables, res):
            out.write(f"{label}: {'合う' if good else '合わない'}\n")
            ok = ok and good
    if not ok:
        return 4
    o3 = res["出力3"]
    if res["別枠"] or any(o3["区分"][k] for k in "BCDEF"):
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
