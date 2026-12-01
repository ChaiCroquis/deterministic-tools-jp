"""band_shift — 帯で引く表の 2 つの版の境目を 1 本の軸に重ね、切れ目ごとに前後の帯の番号を並べる。

入力は 3 表(どの行にも出典の欄が要る):
  帯の表       版 / 対象 / 帯 / 下端 / 下端の等号 / 上端 / 上端の等号 / 返すもの / 出典
  対の登録表   対 / 対象 / 前の版 / 後の版 / 出典
  読み方の登録表 読み方 / 空の端 / 等号が空の表 / 根拠 / 出典

出力は、対 × 読み方 × 切れ目(点か区間)ごとの 1 行と、対 × 読み方ごとの件数と、境目の一覧と、別枠。

持たない経路: 値を帯に当てる / 額や率を計算する / 返すものの字を式として読む / 版に日付を結ぶ /
空の端を隣の帯から写す / 替わった切れ目に点数や順位を付ける / ファイルを探しに行く / ネットワーク / 今日の日付。
端は Decimal で比べる(浮動小数点を使わない)。標準ライブラリのみ。
"""
from __future__ import annotations

import argparse
import ast
import csv
import hashlib
import json
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path

BAND_COLS = ["版", "対象", "帯", "下端", "下端の等号", "上端", "上端の等号", "返すもの", "出典"]
PAIR_COLS = ["対", "対象", "前の版", "後の版", "出典"]
READ_COLS = ["読み方", "空の端", "等号が空の表", "根拠", "出典"]

LO_EQ = ("以上", "超")          # 下端の等号の欄に書ける字(空も可)
HI_EQ = ("以下", "未満")        # 上端の等号の欄に書ける字(空も可)
OPEN, UNWRITTEN = "開いている", "書かれていない"
HALF_OPEN, UNDECIDED = "下端は以上・上端は未満", "決めない"

R_NUM = "数として読めない端"
R_SRC = "出典が空"
R_DUP = "同じ(版・対象・番号)が 2 行"
R_ORDER = "下端が上端より大きい"
R_PAIR = "対に登録された版か対象が帯の表に無い"
R_EQ = "等号の欄が登録に無い字"
REASONS = (R_NUM, R_SRC, R_DUP, R_ORDER, R_PAIR, R_EQ)

CLASS_TEXT = {
    "A": "前も後も同じ番号の帯",
    "B": "番号が替わる",
    "C": "片方の版にだけ当たる帯が在る",
    "D": "決められない",
    "E": "どちらの版にも当たる帯が無い",
}
MARK_TEXT = "番号は同じだが返すものの字が替わった"
MARK_MULTI = "同じ版の中で 2 つ以上の帯に当たる"
NOT_HELD = "どちらの版を使うか / 額 / 式の評価 / 当てる値 / 版の日付 / 埋めた端 / 点数や順位"
BANNED_NAMES = ("eval", "exec", "compile", "float")
BANNED_ATTRS = ("now", "today")


class InputError(Exception):
    """表が読めない(列が足りない、読み方の登録が一覧に無い字、など)。"""


# ---------- 読む ----------
def read_csv(path) -> list[dict[str, str]]:
    with Path(path).open(encoding="utf-8-sig", newline="") as fh:
        return [dict(r) for r in csv.DictReader(fh)]


def _need(rows: list[dict], cols: list[str], name: str) -> None:
    for r in rows:
        miss = [c for c in cols if c not in r or r[c] is None]
        if miss:
            raise InputError(f"{name}に列が無い: {' / '.join(miss)}")


def _dec(s: str):
    """端の字を Decimal に。空は None。読めない字は例外。"""
    s = s.strip()
    if s == "":
        return None
    if any(ch not in "0123456789.-" for ch in s):   # 桁区切り・全角の数字・指数の書き方は読まない
        raise InvalidOperation(s)
    return Decimal(s)


def _show(d) -> str:
    if d is None:
        return ""
    s = format(d, "f")
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return s


def _band_key(no: str):
    """帯の番号の並べ方。整数として読める番号を先に、数の順で。"""
    t = no.strip()
    if t.isascii() and t.isdigit():
        return (0, int(t), t)
    return (1, 0, t)


# ---------- 帯が切れ目に当たるか ----------
def _hit(band: dict, seg: dict, blank_end: str, blank_eq: str) -> str:
    """'yes' / 'no' / 'maybe'。seg は点({"kind":"点","at":d})か区間({"kind":"区間","lo":d|None,"hi":d|None})。"""
    checks = []
    lo, hi = band["lo"], band["hi"]
    if seg["kind"] == "点":
        p = seg["at"]
        if lo is None:
            checks.append("yes" if blank_end == OPEN else "maybe")
        elif p > lo:
            checks.append("yes")
        elif p < lo:
            checks.append("no")
        elif band["lo_eq"] == "以上":
            checks.append("yes")
        elif band["lo_eq"] == "超":
            checks.append("no")
        else:
            checks.append("yes" if blank_eq == HALF_OPEN else "maybe")
        if hi is None:
            checks.append("yes" if blank_end == OPEN else "maybe")
        elif p < hi:
            checks.append("yes")
        elif p > hi:
            checks.append("no")
        elif band["hi_eq"] == "以下":
            checks.append("yes")
        elif band["hi_eq"] == "未満":
            checks.append("no")
        else:
            checks.append("no" if blank_eq == HALF_OPEN else "maybe")
    else:
        a, b = seg["lo"], seg["hi"]          # 区間の中に境目は無い(軸の隣り合う点のあいだ)
        if lo is None:
            checks.append("yes" if blank_end == OPEN else "maybe")
        else:
            checks.append("yes" if (a is not None and a >= lo) else "no")
        if hi is None:
            checks.append("yes" if blank_end == OPEN else "maybe")
        else:
            checks.append("yes" if (b is not None and b <= hi) else "no")
    if "no" in checks:
        return "no"
    return "maybe" if "maybe" in checks else "yes"


def _side(bands: list[dict], seg: dict, blank_end: str, blank_eq: str):
    yes, maybe = [], []
    for b in bands:
        h = _hit(b, seg, blank_end, blank_eq)
        if h == "yes":
            yes.append(b)
        elif h == "maybe":
            maybe.append(b)
    return yes, maybe


def _classify(fy, fm, by, bm):
    if fm or bm:
        return "D"
    f = [b["帯"] for b in fy]
    b = [x["帯"] for x in by]
    if not f and not b:
        return "E"
    if not f or not b:
        return "C"
    return "A" if f == b else "B"


def _direction(fy, by) -> str:
    if len(fy) != 1 or len(by) != 1:
        return ""
    kf, kb = _band_key(fy[0]["帯"]), _band_key(by[0]["帯"])
    if kf[0] != 0 or kb[0] != 0 or kf[1] == kb[1]:
        return ""
    return "番号が小さくなる" if kb[1] < kf[1] else "番号が大きくなる"


# ---------- 並べる ----------
def run(bands: list[dict], pairs: list[dict], readings: list[dict]) -> dict:
    _need(bands, BAND_COLS, "帯の表")
    _need(pairs, PAIR_COLS, "対の登録表")
    _need(readings, READ_COLS, "読み方の登録表")
    if not readings:
        raise InputError("読み方の登録表が空")
    seen_r = set()
    for r in readings:
        if r["空の端"] not in (OPEN, UNWRITTEN):
            raise InputError(f"読み方 {r['読み方']}: 空の端 は「{OPEN}」か「{UNWRITTEN}」")
        if r["等号が空の表"] not in (HALF_OPEN, UNDECIDED):
            raise InputError(f"読み方 {r['読み方']}: 等号が空の表 は「{HALF_OPEN}」か「{UNDECIDED}」")
        if not r["出典"].strip() or not r["根拠"].strip():
            raise InputError(f"読み方 {r['読み方']}: 根拠と出典が要る")
        if r["読み方"] in seen_r:
            raise InputError(f"読み方 {r['読み方']} が 2 行")
        seen_r.add(r["読み方"])

    side: list[dict] = []          # 別枠

    def aside(table, key, reason, detail):
        side.append({"表": table, "行": key, "理由": reason, "字": detail})

    # 帯の表
    count: dict[tuple, int] = {}
    for r in bands:
        k = (r["版"], r["対象"], r["帯"].strip())
        count[k] = count.get(k, 0) + 1
    table: dict[tuple, list[dict]] = {}
    for r in bands:
        k = (r["版"], r["対象"], r["帯"].strip())
        label = " / ".join(k)
        if not r["出典"].strip():
            aside("帯の表", label, R_SRC, "")
            continue
        if count[k] > 1:
            aside("帯の表", label, R_DUP, r["出典"])
            continue
        try:
            lo, hi = _dec(r["下端"]), _dec(r["上端"])
        except InvalidOperation:
            aside("帯の表", label, R_NUM, f"下端「{r['下端']}」上端「{r['上端']}」")
            continue
        lo_eq, hi_eq = r["下端の等号"].strip(), r["上端の等号"].strip()
        if (lo_eq and lo_eq not in LO_EQ) or (hi_eq and hi_eq not in HI_EQ):
            aside("帯の表", label, R_EQ, f"下端の等号「{lo_eq}」上端の等号「{hi_eq}」")
            continue
        if lo is not None and hi is not None and lo > hi:
            aside("帯の表", label, R_ORDER, f"{_show(lo)} > {_show(hi)}")
            continue
        table.setdefault((r["版"], r["対象"]), []).append(
            {"帯": k[2], "lo": lo, "hi": hi, "lo_eq": lo_eq, "hi_eq": hi_eq, "返すもの": r["返すもの"], "出典": r["出典"]})
    for v in table.values():
        v.sort(key=lambda b: _band_key(b["帯"]))

    # 対の登録表
    use_pairs = []
    for p in pairs:
        if not p["出典"].strip():
            aside("対の登録表", p["対"], R_SRC, "")
            continue
        lack = [v for v in (p["前の版"], p["後の版"]) if (v, p["対象"]) not in table]
        if lack:
            aside("対の登録表", p["対"], R_PAIR, f"対象「{p['対象']}」版「{'」「'.join(lack)}」")
            continue
        use_pairs.append(p)
    use_pairs.sort(key=lambda p: p["対"])
    use_reads = sorted(readings, key=lambda r: r["読み方"])

    rows, summary, edges = [], [], []
    for p in use_pairs:
        fb, bb = table[(p["前の版"], p["対象"])], table[(p["後の版"], p["対象"])]
        fe = sorted({e for b in fb for e in (b["lo"], b["hi"]) if e is not None})
        be = sorted({e for b in bb for e in (b["lo"], b["hi"]) if e is not None})
        axis = sorted(set(fe) | set(be))
        common = sorted(set(fe) & set(be))
        for e in axis:
            def owners(bs):
                out = []
                for b in bs:
                    if b["lo"] == e:
                        out.append(b["帯"] + "の下端")
                    if b["hi"] == e:
                        out.append(b["帯"] + "の上端")
                return out
            where = "両方" if e in common else ("前の版" if e in fe else "後の版")
            edges.append({"対": p["対"], "境目": _show(e), "在る版": where, "前の版の帯": owners(fb), "後の版の帯": owners(bb)})
        segs = []
        prev = None
        for e in axis:
            segs.append({"kind": "区間", "lo": prev, "hi": e})
            segs.append({"kind": "点", "at": e})
            prev = e
        segs.append({"kind": "区間", "lo": prev, "hi": None})
        for rd in use_reads:
            n = {c: 0 for c in "ABCDE"}
            marks = {MARK_TEXT: 0, MARK_MULTI: 0}
            way = {"番号が小さくなる": 0, "番号が大きくなる": 0, "": 0}
            for s in segs:
                fy, fm = _side(fb, s, rd["空の端"], rd["等号が空の表"])
                by, bm = _side(bb, s, rd["空の端"], rd["等号が空の表"])
                c = _classify(fy, fm, by, bm)
                n[c] += 1
                mk = []
                if c == "A" and [b["返すもの"] for b in fy] != [b["返すもの"] for b in by]:
                    mk.append(MARK_TEXT)
                if len(fy) > 1 or len(by) > 1:
                    mk.append(MARK_MULTI)
                for m in mk:
                    marks[m] += 1
                d = _direction(fy, by) if c == "B" else ""
                if c == "B":
                    way[d] += 1
                if s["kind"] == "点":
                    lo, hi, width = _show(s["at"]), _show(s["at"]), ""
                else:
                    lo, hi = _show(s["lo"]), _show(s["hi"])
                    width = _show(s["hi"] - s["lo"]) if s["lo"] is not None and s["hi"] is not None else ""
                rows.append({
                    "対": p["対"], "読み方": rd["読み方"], "種類": s["kind"], "下の端": lo, "上の端": hi, "幅": width,
                    "前の帯": [b["帯"] for b in fy], "後の帯": [b["帯"] for b in by],
                    "前の決められない帯": [b["帯"] for b in fm], "後の決められない帯": [b["帯"] for b in bm],
                    "前の返すもの": [b["返すもの"] for b in fy], "後の返すもの": [b["返すもの"] for b in by],
                    "区分": c, "向き": d, "印": mk})
            summary.append({
                "対": p["対"], "読み方": rd["読み方"], "対象": p["対象"], "前の版": p["前の版"], "後の版": p["後の版"],
                "帯の数": {"前": len(fb), "後": len(bb)},
                "境目の数": {"前": len(fe), "後": len(be), "共通": len(common), "和集合": len(axis)},
                "切れ目の数": {"点": len(axis), "区間": len(axis) + 1},
                "区分": n, "向き": {"番号が小さくなる": way["番号が小さくなる"], "番号が大きくなる": way["番号が大きくなる"], "出さない": way[""]},
                "印": marks})
    side.sort(key=lambda s: (s["表"], s["行"], s["理由"], s["字"]))
    judged = {"切れ目": rows, "件数": summary, "境目": edges, "別枠": side}
    digest = hashlib.sha256(json.dumps(judged, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()
    return {**judged, "sha256": digest,
            "入力": {"帯の表": len(bands), "使った帯": sum(len(v) for v in table.values()), "対": len(pairs),
                   "使った対": len(use_pairs), "読み方": len(readings)}}


# ---------- 検算 ----------
def banned_calls(source: str) -> int:
    """ソースを木にして、持たないと決めた呼び出しの数を数える。"""
    n = 0
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Call):
            f = node.func
            if isinstance(f, ast.Name) and f.id in BANNED_NAMES:
                n += 1
            if isinstance(f, ast.Attribute) and f.attr in BANNED_ATTRS:
                n += 1
    return n


def verify(bands, pairs, readings) -> list[tuple[str, bool]]:
    a = run(bands, pairs, readings)
    b = run(bands, pairs, readings)
    c = run(list(reversed(bands)), pairs, readings)
    ok3 = True
    for s in a["件数"]:
        mine = [r for r in a["切れ目"] if r["対"] == s["対"] and r["読み方"] == s["読み方"]]
        pts = sum(1 for r in mine if r["種類"] == "点")
        ok3 = ok3 and pts == s["境目の数"]["和集合"] and len(mine) - pts == pts + 1 and sum(s["区分"].values()) == len(mine)
    ok4 = True
    for s in a["件数"]:
        mine = [e for e in a["境目"] if e["対"] == s["対"]]
        f = sum(1 for e in mine if e["在る版"] in ("前の版", "両方"))
        k = sum(1 for e in mine if e["在る版"] in ("後の版", "両方"))
        both = sum(1 for e in mine if e["在る版"] == "両方")
        ok4 = ok4 and f + k - both == len(mine) == s["境目の数"]["和集合"] and (f, k, both) == (
            s["境目の数"]["前"], s["境目の数"]["後"], s["境目の数"]["共通"])
    src = Path(__file__).read_text(encoding="utf-8")
    return [
        ("二度走りの sha256 が同じ", a["sha256"] == b["sha256"]),
        ("帯の表の行順を逆にしても同じ", a["sha256"] == c["sha256"]),
        ("対 × 読み方ごとに、点 = 境目の和集合、区間 = 点 + 1、区分 5 つの合計 = 切れ目の数", ok3),
        ("境目の一覧で、前 + 後 − 共通 = 和集合 = 件数の表の値", ok4),
        ("道具のソースで eval / exec / compile / float / now / today の呼び出しが 0", banned_calls(src) == 0),
    ]


# ---------- 文字の出力 ----------
def _seg_text(r: dict) -> str:
    if r["種類"] == "点":
        return f"点 {r['下の端']}"
    lo = r["下の端"] or "(端なし)"
    hi = r["上の端"] or "(端なし)"
    w = f" 幅 {r['幅']}" if r["幅"] else ""
    return f"区間 {lo}〜{hi}{w}"


def _bands_text(yes: list[str], maybe: list[str]) -> str:
    t = "・".join(yes) if yes else "なし"
    return t + (f"(決められない {'・'.join(maybe)})" if maybe else "")


def render(res: dict, show_all: bool = False, limit: int = 6) -> str:
    out = []
    for s in res["件数"]:
        out.append(f"■ 対 {s['対']} | 読み方 {s['読み方']} | 対象 {s['対象']} | 前 {s['前の版']} → 後 {s['後の版']}")
        b, e, k, n = s["帯の数"], s["境目の数"], s["切れ目の数"], s["区分"]
        out.append(f"  帯 前 {b['前']} / 後 {b['後']} | 境目 前 {e['前']} / 後 {e['後']} / 共通 {e['共通']} | 切れ目 点 {k['点']} + 区間 {k['区間']} = {k['点'] + k['区間']}")
        out.append(f"  区分 A {n['A']} / B {n['B']} / C {n['C']} / D {n['D']} / E {n['E']} | B の向き 小さくなる {s['向き']['番号が小さくなる']} / 大きくなる {s['向き']['番号が大きくなる']} / 出さない {s['向き']['出さない']}"
                   f" | 字が替わった {s['印'][MARK_TEXT]} | 2 つ以上の帯 {s['印'][MARK_MULTI]}")
        shown = {c: 0 for c in "ABCDE"}
        for r in res["切れ目"]:
            if r["対"] != s["対"] or r["読み方"] != s["読み方"]:
                continue
            if not show_all:
                if r["区分"] == "A" and not r["印"]:
                    continue
                shown[r["区分"]] += 1
                if shown[r["区分"]] > limit:
                    continue
            line = f"      {r['区分']} | {_seg_text(r)} | 前 {_bands_text(r['前の帯'], r['前の決められない帯'])} | 後 {_bands_text(r['後の帯'], r['後の決められない帯'])}"
            if r["向き"]:
                line += f" | {r['向き']}"
            for m in r["印"]:
                line += f" | {m}"
            if MARK_TEXT in r["印"]:
                line += f" | 前「{'・'.join(r['前の返すもの'])}」後「{'・'.join(r['後の返すもの'])}」"
            out.append(line)
    out.append(f"■ 別枠 {len(res['別枠'])} 件")
    for x in res["別枠"]:
        out.append(f"  {x['理由']} | {x['表']} | {x['行']} | {x['字']}")
    i = res["入力"]
    out.append(f"■ 帯の表 {i['帯の表']} 行(使った行 {i['使った帯']})/ 対 {i['対']}(使った対 {i['使った対']})/ 読み方 {i['読み方']} / 切れ目 {len(res['切れ目'])} 行 / 境目 {len(res['境目'])} 行")
    out.append(f"■ 持たせていないもの: {NOT_HELD}")
    out.append(f"sha256 {res['sha256']}")
    return "\n".join(out)


def exit_code(res: dict) -> int:
    clean = all(r["区分"] == "A" and not r["印"] for r in res["切れ目"]) and not res["別枠"]
    return 0 if clean else 3


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="帯で引く表の 2 つの版の境目を重ね、切れ目ごとに前後の帯の番号を並べる")
    ap.add_argument("--bands", required=True)
    ap.add_argument("--pairs", required=True)
    ap.add_argument("--readings", required=True)
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--all", action="store_true")
    a = ap.parse_args(argv)
    try:
        bands, pairs, readings = read_csv(a.bands), read_csv(a.pairs), read_csv(a.readings)
        res = run(bands, pairs, readings)
    except (InputError, OSError, UnicodeDecodeError, csv.Error) as e:
        print(f"表が読めない: {e}", file=sys.stderr)
        return 2
    print(json.dumps(res, ensure_ascii=False, indent=1) if a.json else render(res, a.all))
    code = exit_code(res)
    if a.verify:
        for i, (name, ok) in enumerate(verify(bands, pairs, readings), 1):
            print(f"検算 {i} {name}: {'合う' if ok else '合わない'}")
            if not ok:
                code = 4
    return code


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
