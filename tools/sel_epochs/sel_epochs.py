"""sel_epochs — 数表の rule ごとに、切り替わりの日ごとに効いている区分(selector)の集合を取り、前の日との差を並べる。

入力は統一行の JSON(UTF-8): {"rows": [{"rule", "valid_from", "valid_to", "selector", ...}, ...]}
  valid_from / valid_to は `YYYY-MM-DD` の字。valid_to は `INF` も可(開いた端)。行は 始まり <= 日 < 終わり で効く(半開)
  selector は名と値の組(dict)。値は字・数・2 つ組など何でもよく、意味は読まない(JSON の字として比べる)
  ほかのキー(payload・source など)は読まない

やること: rule ごとに valid_from と valid_to(INF を除く)を切り替わりの日として集め、各日にその日に効いている行の
selector の集合と、selector の軸の名の集合を取り、前の切り替わりの日との差を区分 3 値
(現れた / 消えた / 変わらない)で並べる。最初の切り替わりの日の「前の日」は空の集合として比べる。
その日から効いている行が 1 つも無い日には「全部消えた」の印を付ける。
やらないこと: 日付を暦に読み替えない(字のまま比べる。前日・翌日を作らない)。selector の値の範囲の意味を読まない
(`[60, 65]` を帯として扱わない)。区分が現れた・消えた理由を推さない。行を足さない・直さない。今日の日付を読まない。
ファイルを書かない。

終了コード: 0 = どの rule も最初の日より後に区分が現れず・消えず、全部消えた日も別枠も無い / 3 = 人が見るところが在る
(誤りの意味ではない)/ 2 = 入力が読めない / 4 = 検算が合わない
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

INF = "INF"
DATE_RE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
NEED = ("rule", "valid_from", "valid_to", "selector")
KUBUN = ("現れた", "消えた", "変わらない")
SHIRUSHI = ("最初の日より後に区分が現れた", "区分が消えた", "全部消えた日", "軸の名が変わった")
BETSU = ("要るキーが無い", "rule が空か字でない", "日付の字が形に合わない", "始まりが終わりより後か同じ", "selector が名と値の組でない")


class Yomenai(ValueError):
    """入力が読めない(JSON でない・rows が無い・rows が並びでない)。並べずに止まる。"""


def sel_key(sel: dict) -> str:
    """selector を比べるための字。名の順に並べた JSON の字(値の意味は読まない)。"""
    return json.dumps(sel, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def sel_show(key: str) -> str:
    """表示用の字。`名=値|名=値`。名と値の組が空なら `(区分なし)`。"""
    d = json.loads(key)
    if not d:
        return "(区分なし)"
    parts = []
    for k in sorted(d):
        v = d[k]
        if isinstance(v, list):
            v = "[" + ", ".join(str(x) for x in v) + "]"
        parts.append(f"{k}={v}")
    return "|".join(parts)


def betsu_of(r) -> str | None:
    """別枠の理由(無ければ None)。"""
    if not isinstance(r, dict) or any(k not in r for k in NEED):
        return BETSU[0]
    if not isinstance(r["rule"], str) or r["rule"] == "":
        return BETSU[1]
    f, t = r["valid_from"], r["valid_to"]
    if not (isinstance(f, str) and DATE_RE.fullmatch(f)) or not (isinstance(t, str) and (t == INF or DATE_RE.fullmatch(t))):
        return BETSU[2]
    if t != INF and not f < t:
        return BETSU[3]
    if not isinstance(r["selector"], dict):
        return BETSU[4]
    return None


def kiku(f: str, t: str, day: str) -> bool:
    """行がその日に効くか(始まり <= 日 < 終わり。終わりが INF なら上は開いている)。字のまま比べる。"""
    return f <= day and (t == INF or day < t)


def load(text: str) -> list:
    try:
        d = json.loads(text.lstrip("﻿"))
    except json.JSONDecodeError as e:
        raise Yomenai(f"JSON として読めない: {e}") from e
    if not isinstance(d, dict) or "rows" not in d:
        raise Yomenai("いちばん外が {\"rows\": [...]} の形でない")
    if not isinstance(d["rows"], list):
        raise Yomenai("rows が並び(list)でない")
    return d["rows"]


def analyze(rows: list) -> dict:
    ok, betsu = [], []
    for i, r in enumerate(rows):
        why = betsu_of(r)
        if why:
            betsu.append({"行": i, "理由": why})
        else:
            ok.append({"行": i, "rule": r["rule"], "f": r["valid_from"], "t": r["valid_to"],
                       "key": sel_key(r["selector"]), "axes": sorted(r["selector"])})
    by: dict[str, list] = {}
    for r in ok:
        by.setdefault(r["rule"], []).append(r)

    hi, ev, rules = [], [], []
    for rule in sorted(by):
        rs = by[rule]
        days = sorted({r["f"] for r in rs} | {r["t"] for r in rs if r["t"] != INF})
        prev: set[str] = set()
        prev_axes: list[str] | None = None
        prev_day = None
        sm = {"rule": rule, "行": len(rs), "切り替わりの日": len(days), "最初の日": days[0], "最後の日": days[-1],
              "区分の異なり": len({r["key"] for r in rs}), "軸の名": sorted({a for r in rs for a in r["axes"]}),
              "最初の日より後に現れた日": 0, "消えた日": 0, "全部消えた日": 0, "軸の名が変わった日": 0}
        for n, day in enumerate(days):
            live = [r for r in rs if kiku(r["f"], r["t"], day)]
            cur = {r["key"] for r in live}
            axes = sorted({a for r in live for a in r["axes"]})
            app, gone, same = sorted(cur - prev), sorted(prev - cur), sorted(cur & prev)
            marks = []
            if n > 0 and app:
                marks.append(SHIRUSHI[0])
                sm["最初の日より後に現れた日"] += 1
            if gone:
                marks.append(SHIRUSHI[1])
                sm["消えた日"] += 1
            if not cur:
                marks.append(SHIRUSHI[2])
                sm["全部消えた日"] += 1
            if n > 0 and cur and prev and axes != prev_axes:
                marks.append(SHIRUSHI[3])
                sm["軸の名が変わった日"] += 1
            hi.append({"rule": rule, "日": day, "最初の日": n == 0, "効いている行": len(live), "効いている区分": len(cur),
                       "現れた": len(app), "消えた": len(gone), "変わらない": len(same), "軸の名": axes,
                       "区分": sorted(cur), "印": marks})
            for k, keys in (("現れた", app), ("消えた", gone)):
                for key in keys:
                    ev.append({"rule": rule, "日": day, "区分 3 値": k, "区分": key, "表示": sel_show(key),
                               "最初の日": n == 0, "前の切り替わりの日": prev_day})
            prev, prev_axes, prev_day = cur, axes, day
        rules.append(sm)

    tot = {k: sum(h[k] for h in hi) for k in KUBUN}
    tot["現れた(最初の日)"] = sum(h["現れた"] for h in hi if h["最初の日"])
    marks = {m: sum(1 for h in hi if m in h["印"]) for m in SHIRUSHI}
    bc = {b: sum(1 for x in betsu if x["理由"] == b) for b in BETSU}
    return {"行": len(rows), "使った行": len(ok), "rule": len(rules), "切り替わりの日": len(hi),
            "rule ごと": rules, "日ごと": hi, "現れた・消えた": ev, "区分 3 値の合計": tot, "印": marks,
            "別枠": betsu, "別枠の数": bc}


def run(text: str) -> dict:
    return analyze(load(text))


def canon(res: dict) -> str:
    return json.dumps(res, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def sha(res: dict) -> str:
    return hashlib.sha256(canon(res).encode("utf-8")).hexdigest()


def strip_index(res: dict) -> dict:
    """行の添字を落とした結果(行の順を替えて比べるため)。"""
    r = json.loads(canon(res))
    r["別枠"] = sorted((x["理由"] for x in r["別枠"]))
    return r


def verify(rows: list, res: dict) -> list[tuple[str, bool]]:
    out = []
    ok1 = True
    prev_n = {}
    for h in res["日ごと"]:
        p = 0 if h["最初の日"] else prev_n[h["rule"]]
        ok1 &= h["現れた"] + h["変わらない"] == h["効いている区分"] and h["消えた"] + h["変わらない"] == p
        prev_n[h["rule"]] = h["効いている区分"]
    out.append(("日ごとに 現れた + 変わらない = その日の区分の数、消えた + 変わらない = 前の日の区分の数", ok1))
    ok2 = True
    state: dict[str, set] = {}
    evs = {}
    for e in res["現れた・消えた"]:
        evs.setdefault((e["rule"], e["日"]), []).append(e)
    for h in res["日ごと"]:
        s = state.setdefault(h["rule"], set())
        for e in evs.get((h["rule"], h["日"]), []):
            if e["区分 3 値"] == "現れた":
                s.add(e["区分"])
            else:
                s.discard(e["区分"])
        ok2 &= sorted(s) == h["区分"]
    out.append(("空の集合から 現れた・消えた を順に当てると、どの日も並べた区分の集合に戻る", ok2))
    out.append(("入力の行の数 = 使った行 + 別枠に回った行", res["行"] == res["使った行"] + len(res["別枠"])))
    out.append(("同じ入力で 2 回走らせて sha256 が同じ", sha(analyze(rows)) == sha(res)))
    out.append(("入力の行の順を逆にしても、行の添字を除いた結果が同じ",
                canon(strip_index(analyze(list(reversed(rows))))) == canon(strip_index(res))))
    return out


def text_out(res: dict, ryaku: bool) -> str:
    L = []
    L.append(f"■ 行 {res['行']} / 使った行 {res['使った行']} / rule {res['rule']} / 切り替わりの日(rule × 日){res['切り替わりの日']}")
    L.append("■ rule ごと(rule | 行 | 切り替わりの日 | 最初の日 〜 最後の日 | 区分の異なり | 軸の名 | 後で現れた日 | 消えた日 | 全部消えた日 | 軸の名が変わった日)")
    for s in res["rule ごと"]:
        L.append(f"  {s['rule']} | {s['行']} | {s['切り替わりの日']} | {s['最初の日']} 〜 {s['最後の日']} | {s['区分の異なり']} | "
                 f"{' '.join(s['軸の名']) or '-'} | {s['最初の日より後に現れた日']} | {s['消えた日']} | {s['全部消えた日']} | {s['軸の名が変わった日']}")
    L.append("■ 日ごと(rule | 日 | 効いている区分 | 現れた | 消えた | 変わらない | 印)" + ("※ 印の無い日は省いた" if ryaku else ""))
    for h in res["日ごと"]:
        if ryaku and not h["印"]:
            continue
        mk = " / ".join(h["印"]) if h["印"] else ("最初の日" if h["最初の日"] else "-")
        L.append(f"  {h['rule']} | {h['日']} | {h['効いている区分']} | {h['現れた']} | {h['消えた']} | {h['変わらない']} | {mk}")
    L.append("■ 最初の日より後に現れた区分と、消えた区分(rule | 日 | 区分 3 値 | 区分 | 前の切り替わりの日)")
    for e in res["現れた・消えた"]:
        if e["最初の日"]:
            continue
        L.append(f"  {e['rule']} | {e['日']} | {e['区分 3 値']} | {e['表示']} | {e['前の切り替わりの日']}")
    t = res["区分 3 値の合計"]
    L.append(f"■ 区分 3 値の合計(rule × 日 × 区分 の延べ)現れた {t['現れた']}(うち最初の日 {t['現れた(最初の日)']})/ 消えた {t['消えた']} / 変わらない {t['変わらない']}")
    L.append("■ 印(日の数) " + " / ".join(f"{m} {n}" for m, n in res["印"].items()))
    L.append("■ 別枠 " + " / ".join(f"{b} {n}" for b, n in res["別枠の数"].items()))
    L.append(f"sha256 {sha(res)}")
    return "\n".join(L)


def exit_code(res: dict) -> int:
    return 3 if any(res["印"][m] for m in SHIRUSHI) or res["別枠"] else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="切り替わりの日ごとに効いている区分を並べ、現れた / 消えた / 変わらない を出す")
    ap.add_argument("--rows", required=True, help="統一行の JSON({\"rows\": [...]})")
    ap.add_argument("--json", action="store_true", help="結果を JSON で出す")
    ap.add_argument("--verify", action="store_true", help="検算を 5 つ走らせる")
    ap.add_argument("--ryaku", action="store_true", help="文字の出力で、印の無い日を省く")
    a = ap.parse_args(argv)
    try:
        rows = load(Path(a.rows).read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, Yomenai) as e:
        print(f"読めない: {e}", file=sys.stderr)
        return 2
    res = analyze(rows)
    print(canon(res) if a.json else text_out(res, a.ryaku))
    if a.verify:
        checks = verify(rows, res)
        for n, (name, ok) in enumerate(checks, 1):
            print(f"検算 {n} {name}: {'合う' if ok else '合わない'}")
        if not all(ok for _, ok in checks):
            return 4
    return exit_code(res)


if __name__ == "__main__":
    sys.exit(main())
