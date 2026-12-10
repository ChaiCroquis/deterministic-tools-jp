"""open_ends — 帯や期間の端の字を、登録した印の表に先に当て、印の端と実際の端を分けてから年ごとの棚に並べる。

入力は 3 表(CSV、UTF-8): 端の表 / 印の登録表 / 読み方の登録表。どの行にも出典の欄が要る。
出力は標準出力だけ(ファイルは書かない)。端 1 つ 1 行の区分、年ごとの棚(印を読む棚と読まない棚を左右に)、欄と印の集計、別枠 6 つ。

しないこと: どの書き方が正しいかを返さない。印を別の字に書き直した表を返さない。印の端が本当はいつかを推さない。
帯の長さを計算しない。今日の日付を読まない。「いちばん遠い日付」を自分で持たない。小数に直さない。

終了コード: 0 = 印に当たった端も読めない端も別枠も無い / 3 = 人が見るところが在る / 2 = 表が読めない / 4 = 検算が合わない
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import re
import sys
from datetime import date

H_HASHI = ["行のid", "項目", "欄の名前", "向き", "端の字", "軸の種類", "出典"]
H_SHIRUSHI = ["印のid", "印の字", "当てる欄", "当てる向き", "理由", "出典"]
H_YOMI = ["読み方のid", "使う印", "年の取り方", "始まりの月と日", "出典"]

MUKI = ("下", "上")
ATE_MUKI = ("下", "上", "どちらも")
JIKU = ("日付", "数")
T_KOYOMI = "暦の年"
T_NENDO = "始まりの月と日を指定した年度"

K_A = "A 実際の端(日付として読めた)"
K_B = "B 実際の端(数として読めた)"
K_C = "C 印の登録に当たった端"
K_D = "D 印にも当たらず、日付にも数にも読めなかった端"
KUBUN = (K_A, K_B, K_C, K_D)

B_SHUTTEN = "出典の欄が空"
B_MUKI = "向きが 下 上 以外"
B_JIKU = "軸の種類が一覧に無い"
B_FUTATSU = "同じ端が 2 つの印に当たる"
B_ATARANAI = "登録した印が 1 行にも当たらない"
B_NIKAI = "同じ行の id・欄・向きが 2 回出る"
BETSU = (B_SHUTTEN, B_MUKI, B_JIKU, B_FUTATSU, B_ATARANAI, B_NIKAI)

RE_HI = re.compile(r"\d{4}-\d{2}-\d{2}")
RE_KAZU = re.compile(r"-?\d+")
RE_TSUKIHI = re.compile(r"(\d{2})-(\d{2})")


class Yomenai(Exception):
    """表が読めない(終了コード 2)。"""


def read_csv(path: str, header: list[str]) -> list[dict]:
    with open(path, encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.reader(fh))
    if not rows or rows[0] != header:
        raise Yomenai(f"見出しが違う: {path}(要る見出し = {','.join(header)})")
    out = []
    for n, r in enumerate(rows[1:], 2):
        if len(r) != len(header):
            raise Yomenai(f"欄の数が違う: {path} {n} 行目")
        out.append(dict(zip(header, r)))
    return out


def yomu_hi(s: str) -> date | None:
    """YYYY-MM-DD の形だけを日付として読む。"""
    if not RE_HI.fullmatch(s):
        return None
    try:
        return date.fromisoformat(s)
    except ValueError:
        return None


def yomu_kazu(s: str) -> int | None:
    """整数の字だけを数として読む。"""
    return int(s) if RE_KAZU.fullmatch(s) else None


def ataru(e: dict, m: dict) -> bool:
    """端が印の登録に当たるか。字の完全一致だけ。"""
    return (m["印の字"] == e["端の字"] and (not m["当てる欄"] or m["当てる欄"] == e["欄の名前"])
            and m["当てる向き"] in ("どちらも", e["向き"]))


def kubun(e: dict, marks: list[dict]) -> tuple[str, str, bool, bool]:
    """端 1 つの区分。返すのは (区分, 当たった印の id, 登録が無ければ日付として読めていた, 同じく数として)。"""
    hi = e["軸の種類"] == "日付" and yomu_hi(e["端の字"]) is not None
    kazu = e["軸の種類"] == "数" and yomu_kazu(e["端の字"]) is not None
    for m in marks:
        if ataru(e, m):
            return K_C, m["印のid"], hi, kazu
    if hi:
        return K_A, "", False, False
    if kazu:
        return K_B, "", False, False
    return K_D, "", False, False


def toshi(d: date, yomi: dict) -> int:
    if yomi["年の取り方"] == T_KOYOMI:
        return d.year
    mm = RE_TSUKIHI.fullmatch(yomi["始まりの月と日"])
    return d.year if (d.month, d.day) >= (int(mm.group(1)), int(mm.group(2))) else d.year - 1


def _tana(ends: list[tuple[dict, int]]) -> dict:
    """(端, 年) の並びから棚を作る。最初の年から最後の年まで、端が 0 の年も段として残す。"""
    if not ends:
        return {"段": [], "最初の年": None, "最後の年": None, "段の数": 0, "端の数": 0,
                "最初の年の段の端の数": 0, "最後の年の段の端の数": 0, "端が0の段の数": 0}
    per: dict[int, dict] = {}
    for e, y in ends:
        p = per.setdefault(y, {"下": 0, "上": 0, "項目": set()})
        p[e["向き"]] += 1
        p["項目"].add(e["項目"])
    y0, y1 = min(per), max(per)
    dan = []
    for y in range(y0, y1 + 1):
        p = per.get(y)
        dan.append({"年": y, "下": p["下"] if p else 0, "上": p["上"] if p else 0, "項目の数": len(p["項目"]) if p else 0})
    return {"段": dan, "最初の年": y0, "最後の年": y1, "段の数": len(dan), "端の数": len(ends),
            "最初の年の段の端の数": dan[0]["下"] + dan[0]["上"], "最後の年の段の端の数": dan[-1]["下"] + dan[-1]["上"],
            "端が0の段の数": sum(1 for d in dan if d["下"] + d["上"] == 0)}


def _tana_set(rows: list[dict], yomi: dict) -> tuple[dict, dict]:
    """区分 A の端を、欄ごとの棚と、全部の欄の棚に積む。"""
    per_ran: dict[str, list] = {}
    zenbu = []
    for x in rows:
        if x["区分"] == K_A:
            y = toshi(yomu_hi(x["端の字"]), yomi)
            per_ran.setdefault(x["欄の名前"], []).append((x, y))
            zenbu.append((x, y))
    return {k: _tana(v) for k, v in sorted(per_ran.items())}, _tana(zenbu)


def _check_touroku(shirushi: list[dict], yomi: list[dict], tsui: list[tuple[str, str]]) -> None:
    ids = [m["印のid"] for m in shirushi]
    if len(set(ids)) != len(ids) or "" in ids:
        raise Yomenai("印の id が空、または 2 行在る")
    for m in shirushi:
        if m["当てる向き"] not in ATE_MUKI:
            raise Yomenai(f"当てる向きが 下 上 どちらも 以外: 印 {m['印のid']}")
        if not m["出典"].strip():
            raise Yomenai(f"印の登録の出典が空: 印 {m['印のid']}")
        if ";" in m["印のid"]:
            raise Yomenai(f"印の id に ; は使えない: {m['印のid']}")
    if not yomi:
        raise Yomenai("読み方の登録が 1 行も無い")
    yids = [y["読み方のid"] for y in yomi]
    if len(set(yids)) != len(yids) or "" in yids:
        raise Yomenai("読み方の id が空、または 2 行在る")
    for y in yomi:
        if y["年の取り方"] not in (T_KOYOMI, T_NENDO):
            raise Yomenai(f"年の取り方が一覧に無い: 読み方 {y['読み方のid']}")
        if y["年の取り方"] == T_NENDO:
            mm = RE_TSUKIHI.fullmatch(y["始まりの月と日"])
            if not mm or yomu_hi(f"2000-{y['始まりの月と日']}") is None:
                raise Yomenai(f"始まりの月と日が MM-DD の形でない: 読み方 {y['読み方のid']}")
        if not y["出典"].strip():
            raise Yomenai(f"読み方の登録の出典が空: 読み方 {y['読み方のid']}")
        for i in _tsukau(y):
            if i not in ids:
                raise Yomenai(f"読み方 {y['読み方のid']} が、登録に無い印を使っている: {i}")
    for lo, hi in tsui:
        if not lo or not hi or lo == hi:
            raise Yomenai(f"対の登録は 下の欄=上の欄 の形で書く: {lo}={hi}")


def _tsukau(y: dict) -> list[str]:
    return sorted({s.strip() for s in y["使う印"].split(";") if s.strip()})


def _key(e: dict) -> tuple:
    return (e["項目"], e["行のid"], e["欄の名前"], e["向き"], e["端の字"], e["軸の種類"], e["出典"])


def narabu(hashi: list[dict], shirushi: list[dict], yomi: list[dict], tsui: list[tuple[str, str]] = ()) -> dict:
    tsui = sorted(set(tsui))
    _check_touroku(shirushi, yomi, tsui)
    shirushi = sorted(shirushi, key=lambda m: m["印のid"])
    yomi = sorted(yomi, key=lambda y: y["読み方のid"])
    hashi = sorted(hashi, key=_key)

    # 別枠(端の側 5 つ)。別枠に落ちた端は、どの区分にも棚にも入らない
    betsu: list[dict] = []
    seen: dict[tuple, int] = {}
    for e in hashi:
        k = (e["行のid"], e["欄の名前"], e["向き"])
        seen[k] = seen.get(k, 0) + 1
    ok: list[dict] = []
    for e in hashi:
        if not e["出典"].strip():
            why = B_SHUTTEN
        elif e["向き"] not in MUKI:
            why = B_MUKI
        elif e["軸の種類"] not in JIKU:
            why = B_JIKU
        elif seen[(e["行のid"], e["欄の名前"], e["向き"])] > 1:
            why = B_NIKAI
        elif sum(1 for m in shirushi if ataru(e, m)) > 1:
            why = B_FUTATSU
        else:
            ok.append(e)
            continue
        betsu.append({"理由": why, "側": "端の表", **{h: e[h] for h in H_HASHI}})
    hashi_betsu = len(betsu)
    # 別枠(登録の側 1 つ)
    for m in shirushi:
        if not any(ataru(e, m) for e in ok):
            betsu.append({"理由": B_ATARANAI, "側": "印の登録表", "印のid": m["印のid"], "印の字": m["印の字"],
                          "当てる欄": m["当てる欄"], "当てる向き": m["当てる向き"]})

    # 対: 同じ行の id で、同じ欄の下と上 / 登録した 下の欄=上の欄
    by_row: dict[tuple, int] = {(e["行のid"], e["欄の名前"], e["向き"]): n for n, e in enumerate(ok)}
    pairs: list[tuple[str, int, int]] = []
    for n, e in enumerate(ok):
        if e["向き"] != "下":
            continue
        j = by_row.get((e["行のid"], e["欄の名前"], "上"))
        if j is not None:
            pairs.append((e["欄の名前"], n, j))
        for lo, hi in tsui:
            if e["欄の名前"] == lo:
                j = by_row.get((e["行のid"], hi, "上"))
                if j is not None:
                    pairs.append((f"{lo}={hi}", n, j))

    yomikata = []
    for y in yomi:
        use = set(_tsukau(y))
        marks = [m for m in shirushi if m["印のid"] in use]
        rows, rows0 = [], []
        for e in ok:
            k, mid, h1, h2 = kubun(e, marks)
            rows.append({**{h: e[h] for h in H_HASHI}, "区分": k, "当たった印": mid,
                         "補助": {"登録が無ければ日付として読めていた": h1, "登録が無ければ数として読めていた": h2,
                                "同じ行の反対の端も印": False}})
            rows0.append({**{h: e[h] for h in H_HASHI}, "区分": kubun(e, [])[0]})
        tsui_out: dict[str, dict] = {}
        for name, lo, hi in pairs:
            a, b = rows[lo], rows[hi]
            if a["区分"] == K_C and b["区分"] == K_C:
                a["補助"]["同じ行の反対の端も印"] = b["補助"]["同じ行の反対の端も印"] = True
            t = tsui_out.setdefault(name, {"組": {}, "上だけ印": [], "下だけ印": []})
            kk = f"下 {a['区分'][0]} × 上 {b['区分'][0]}"
            t["組"][kk] = t["組"].get(kk, 0) + 1
            if a["区分"] == K_A and b["区分"] == K_C:
                t["上だけ印"].append((a, toshi(yomu_hi(a["端の字"]), y)))
            if a["区分"] == K_C and b["区分"] == K_A:
                t["下だけ印"].append((b, toshi(yomu_hi(b["端の字"]), y)))
        tsui_list = []
        for name in sorted(tsui_out):
            t = tsui_out[name]
            tsui_list.append({"対": name, "行の数": sum(t["組"].values()), "組": dict(sorted(t["組"].items())),
                              "上だけ印を下の端の年で": [d for d in _tana(t["上だけ印"])["段"] if d["下"] + d["上"]],
                              "下だけ印を上の端の年で": [d for d in _tana(t["下だけ印"])["段"] if d["下"] + d["上"]]})
        tana, tana_zenbu = _tana_set(rows, y)
        tana0, tana0_zenbu = _tana_set(rows0, y)
        hashinashi: dict[str, dict[str, int]] = {}
        ran_shirushi: dict[tuple, dict] = {}
        koumoku_shirushi: dict[str, set] = {}
        for x in rows:
            if x["区分"] != K_C:
                continue
            p = ran_shirushi.setdefault((x["欄の名前"], x["当たった印"]), {"端": 0, "項目": set()})
            p["端"] += 1
            p["項目"].add(x["項目"])
            koumoku_shirushi.setdefault(x["項目"], set()).add(x["当たった印"])
            if x["軸の種類"] == "日付":
                h = hashinashi.setdefault(x["欄の名前"], {})
                h[x["当たった印"]] = h.get(x["当たった印"], 0) + 1
        yomikata.append({
            "読み方のid": y["読み方のid"], "年の取り方": y["年の取り方"], "始まりの月と日": y["始まりの月と日"],
            "使う印": sorted(use), "出力1": rows,
            "区分の数": {k: sum(1 for x in rows if x["区分"] == k) for k in KUBUN},
            "印を読まない区分の数": {k: sum(1 for x in rows0 if x["区分"] == k) for k in KUBUN},
            "補助の数": {k: sum(1 for x in rows if x["補助"][k]) for k in
                      ("登録が無ければ日付として読めていた", "登録が無ければ数として読めていた", "同じ行の反対の端も印")},
            "棚": tana, "全部の欄の棚": tana_zenbu, "印を読まない棚": tana0, "印を読まない全部の欄の棚": tana0_zenbu,
            "端なしの段": {k: dict(sorted(v.items())) for k, v in sorted(hashinashi.items())},
            "欄と印": [{"欄の名前": k[0], "印のid": k[1], "端の数": v["端"], "項目の数": len(v["項目"])}
                     for k, v in sorted(ran_shirushi.items())],
            "項目ごとの印": [{"項目": k, "印": sorted(v)} for k, v in sorted(koumoku_shirushi.items())],
            "印を使う項目の数": len(koumoku_shirushi),
            "対": tsui_list,
        })
    return {"端の表の行数": len(hashi), "別枠を除いた端の数": len(ok), "端の側の別枠の数": hashi_betsu,
            "行のidの数": len({e["行のid"] for e in ok}), "項目の数": len({e["項目"] for e in ok}),
            "印の登録の数": len(shirushi), "対の登録": [f"{a}={b}" for a, b in tsui],
            "読み方": yomikata, "別枠": betsu,
            "別枠の数": {b: sum(1 for x in betsu if x["理由"] == b) for b in BETSU}}


def to_csv(res: dict) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["読み方のid", *H_HASHI, "区分", "当たった印", "登録が無ければ日付として読めていた", "登録が無ければ数として読めていた",
                "同じ行の反対の端も印"])
    for y in res["読み方"]:
        for x in y["出力1"]:
            w.writerow([y["読み方のid"], *[x[h] for h in H_HASHI], x["区分"], x["当たった印"],
                        *["1" if x["補助"][k] else "0" for k in ("登録が無ければ日付として読めていた", "登録が無ければ数として読めていた",
                                                             "同じ行の反対の端も印")]])
    return buf.getvalue()


def to_json(res: dict) -> str:
    return json.dumps(res, ensure_ascii=False, sort_keys=True, indent=1)


def sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def _tana_str(t: dict) -> str:
    if not t["段の数"]:
        return "段 0"
    return (f"{t['最初の年']}〜{t['最後の年']} 段 {t['段の数']} 端 {t['端の数']}"
            f"(最初の年の段 {t['最初の年の段の端の数']} / 最後の年の段 {t['最後の年の段の端の数']} / 端が 0 の段 {t['端が0の段の数']})")


def _dan_lines(t: dict) -> list[str]:
    """段を 1 行ずつ。端が 0 の年が続くところは 1 行にまとめ、まとめた年の数を書く(字の表示だけ。JSON は全部の年を持つ)。"""
    out, zero = [], []

    def flush() -> None:
        if zero:
            out.append(f"      {zero[0]}〜{zero[-1]} 端 0(まとめた年 {len(zero)})" if len(zero) > 1 else f"      {zero[0]} 端 0")
            zero.clear()

    for d in t["段"]:
        if d["下"] + d["上"] == 0:
            zero.append(d["年"])
            continue
        flush()
        out.append(f"      {d['年']} 下 {d['下']} / 上 {d['上']} / 項目 {d['項目の数']}")
    flush()
    return out


def render(res: dict, ryaku: bool = False) -> str:
    o = [f"■ 端の表 {res['端の表の行数']} 行(別枠を除いた端 {res['別枠を除いた端の数']} / 行の id {res['行のidの数']} / 項目 {res['項目の数']})",
         f"■ 印の登録 {res['印の登録の数']} / 読み方 {len(res['読み方'])} / 対の登録 {len(res['対の登録'])}"]
    for y in res["読み方"]:
        nendo = f"(始まり {y['始まりの月と日']})" if y["年の取り方"] == T_NENDO else ""
        o.append(f"■ 読み方 {y['読み方のid']}: 年の取り方 {y['年の取り方']}{nendo} / 使う印 {len(y['使う印'])}")
        k, k0 = y["区分の数"], y["印を読まない区分の数"]
        o.append(f"  区分 印を読む: A {k[K_A]} / B {k[K_B]} / C {k[K_C]} / D {k[K_D]} | 印を読まない: A {k0[K_A]} / B {k0[K_B]} / C {k0[K_C]} / D {k0[K_D]}")
        h = y["補助の数"]
        o.append(f"  補助の印 登録が無ければ日付として読めていた {h['登録が無ければ日付として読めていた']} / 登録が無ければ数として読めていた "
                 f"{h['登録が無ければ数として読めていた']} / 同じ行の反対の端も印 {h['同じ行の反対の端も印']}")
        for x in y["欄と印"]:
            o.append(f"  欄と印 {x['欄の名前']} × {x['印のid']}: 端 {x['端の数']} / 項目 {x['項目の数']}")
        o.append(f"  印を使う項目 {y['印を使う項目の数']} / {res['項目の数']}")
        if not ryaku:
            for x in y["項目ごとの印"]:
                o.append(f"    項目ごとの印 {x['項目']}: {' / '.join(x['印'])}")
        for ran in sorted(set(y["棚"]) | set(y["印を読まない棚"]) | set(y["端なしの段"])):
            t, t0 = y["棚"].get(ran, _tana([])), y["印を読まない棚"].get(ran, _tana([]))
            nashi = y["端なしの段"].get(ran, {})
            o.append(f"  棚 {ran} 印を読む: {_tana_str(t)} 端なしの段 {sum(nashi.values())} | 印を読まない: {_tana_str(t0)}")
            if nashi:
                o.append("    端なしの段の内訳 " + " / ".join(f"{i} {n}" for i, n in nashi.items()))
            if not ryaku:
                o.append("    印を読む棚の段")
                o += _dan_lines(t)
                o.append("    印を読まない棚の段")
                o += _dan_lines(t0)
        o.append(f"  棚 全部の欄 印を読む: {_tana_str(y['全部の欄の棚'])} | 印を読まない: {_tana_str(y['印を読まない全部の欄の棚'])}")
        for t in y["対"]:
            o.append(f"  対 {t['対']} 行 {t['行の数']}: " + " / ".join(f"{a} が {n}" for a, n in t["組"].items()))
            for label in ("上だけ印を下の端の年で", "下だけ印を上の端の年で"):
                if t[label]:
                    o.append(f"    {label}: " + " / ".join(f"{d['年']} 年 行 {d['下'] + d['上']} 項目 {d['項目の数']}" for d in t[label]))
        if not ryaku:
            for x in y["出力1"]:
                ho = [n for n, v in x["補助"].items() if v]
                o.append(f"    端 {x['項目']} {x['行のid']} {x['欄の名前']} {x['向き']} 字 {x['端の字']} → {x['区分'][0]}"
                         + (f"({x['当たった印']})" if x["当たった印"] else "") + (f" 印: {' / '.join(ho)}" if ho else ""))
    o.append("■ 別枠 " + " / ".join(f"{b} {res['別枠の数'][b]}" for b in BETSU))
    if not ryaku:
        for b in res["別枠"]:
            o.append("    別枠 " + " ".join(f"{k}={v}" for k, v in b.items()))
    o.append(f"sha256(端 1 つ 1 行の csv) {sha(to_csv(res))}")
    o.append(f"sha256(json) {sha(to_json(res))}")
    return "\n".join(o)


def verify(inputs: tuple, res: dict) -> list[tuple[str, bool]]:
    hashi, shirushi, yomi, tsui = inputs
    v1 = all(res["端の表の行数"] == sum(y["区分の数"].values()) + res["端の側の別枠の数"] for y in res["読み方"])
    v2 = all(y["全部の欄の棚"]["端の数"] == y["区分の数"][K_A] == sum(t["端の数"] for t in y["棚"].values())
             and sum(d["下"] + d["上"] for d in y["全部の欄の棚"]["段"]) == y["区分の数"][K_A] for y in res["読み方"])
    v3 = all(sum(n for h in y["端なしの段"].values() for n in h.values())
             == sum(1 for x in y["出力1"] if x["区分"] == K_C and x["軸の種類"] == "日付") for y in res["読み方"])
    again = narabu(hashi, shirushi, yomi, tsui)
    v4 = sha(to_json(again)) == sha(to_json(res)) and sha(to_csv(again)) == sha(to_csv(res))
    rev = narabu(hashi[::-1], shirushi[::-1], yomi[::-1], list(tsui)[::-1])
    v5 = sha(to_json(rev)) == sha(to_json(res)) and sha(to_csv(rev)) == sha(to_csv(res))
    return [("検算 1 端の表の行数 = 区分 A + B + C + D + 端の側の別枠(読み方ごと)", v1),
            ("検算 2 棚の合計 = 区分 A の数(読み方ごと。欄ごとの棚の和も同じ)", v2),
            ("検算 3 端なしの段の合計 = 軸が日付の区分 C の数(読み方ごと)", v3),
            ("検算 4 同じ入力で 2 回走らせて、csv と json の sha256 が同じ", v4),
            ("検算 5 3 表の行の順を逆にしても、csv と json の sha256 が同じ", v5)]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="端の字を印の登録に先に当て、印の端と実際の端を分けてから年ごとの棚に並べる")
    ap.add_argument("--hashi", required=True, help="端の表")
    ap.add_argument("--shirushi", required=True, help="印の登録表")
    ap.add_argument("--yomikata", required=True, help="読み方の登録表")
    ap.add_argument("--tsui", action="append", default=[], help="下の欄=上の欄(同じ行の id で対にする欄。何回でも書ける)")
    ap.add_argument("--ryaku", action="store_true", help="端 1 つずつの行と段の行を表示から省く")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--csv", action="store_true")
    ap.add_argument("--verify", action="store_true")
    a = ap.parse_args(argv)
    try:
        tsui = []
        for t in a.tsui:
            if t.count("=") != 1:
                raise Yomenai(f"対の登録は 下の欄=上の欄 の形で書く: {t}")
            tsui.append(tuple(t.split("=")))
        inputs = (read_csv(a.hashi, H_HASHI), read_csv(a.shirushi, H_SHIRUSHI), read_csv(a.yomikata, H_YOMI), tsui)
        res = narabu(*inputs)
    except (Yomenai, OSError, UnicodeDecodeError, csv.Error) as e:
        print(f"読めない: {e}", file=sys.stderr)
        return 2
    print(to_json(res) if a.json else to_csv(res) if a.csv else render(res, a.ryaku))
    code = 3 if (res["別枠"] or any(y["区分の数"][K_C] or y["区分の数"][K_D] for y in res["読み方"])) else 0
    if a.verify:
        for label, good in verify(inputs, res):
            print(f"{label}: {'合う' if good else '合わない'}", file=sys.stderr if (a.json or a.csv) else sys.stdout)
            if not good:
                code = 4
    return code


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
