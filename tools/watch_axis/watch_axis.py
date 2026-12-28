"""watch_axis — 数表の行を、rule ごとではなく見張る先の URL(meta.watch_url)ごとに並べ直す。

入力は統一行の JSON(UTF-8): {"rows": [{"rule", "meta": {"watch_url"}, "source_url", ...}, ...]}
  meta.watch_url は字。キーが無い・null・空の字なら「見張る先なし」として 1 つの束にまとめる
  source_url は字か null(キーが無いのも null と同じ)。行が写した原本の URL
  ほかのキー(payload・selector・期間など)は読まない

やること: 見張る先の URL ごとに、乗っている rule の名・rule ごとの行の数・その URL の下で source_url が見張る先と
同じ行 / 違う行 / 空の行の数を並べる。rule ごとに、見張る先の URL の異なり(空を除く)が 1 つか、2 つ以上か、
0 か(区分 3 値: 1 つ / 複数 / 無し)を付ける。
やらないこと: URL を取りに行かない。正規化しない(大文字と小文字・末尾の `/`・クエリを寄せない)。URL が在るかを
確かめない。見張る先が無い理由や原本と違う理由(年度の違いか・上流の写しか)を推さない。行を足さない・直さない。
ファイルを書かない。

終了コード: 0 = どの rule も見張る先が 1 つで、見張る先なしの行も原本と違う行も別枠も無い / 3 = 人が見るところが在る
(誤りの意味ではない)/ 2 = 入力が読めない / 4 = 検算が合わない
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

NASHI = "(見張る先なし)"
KUBUN = ("1 つ", "複数", "無し")
NASHI_UCHIWAKE = ("watch_url のキーが無い", "watch_url が null", "watch_url が空の字")
SHIRUSHI = ("見張る先が無い rule", "見張る先が 2 つ以上の rule", "一部の行だけ見張る先が無い rule",
            "原本の URL と見張る先が違う行", "原本の URL が空の行(見張る先の下)")
BETSU = ("行が組でないか rule が無い", "rule が空か字でない", "meta が組でない",
         "watch_url が字でも null でもない", "source_url が字でも null でもない")


class Yomenai(ValueError):
    """入力が読めない(JSON でない・rows が無い・rows が並びでない)。並べずに止まる。"""


def betsu_of(r) -> str | None:
    """別枠の理由(無ければ None)。"""
    if not isinstance(r, dict) or "rule" not in r:
        return BETSU[0]
    if not isinstance(r["rule"], str) or r["rule"] == "":
        return BETSU[1]
    m = r.get("meta", {})
    if m is None:
        m = {}
    if not isinstance(m, dict):
        return BETSU[2]
    w = m.get("watch_url")
    if w is not None and not isinstance(w, str):
        return BETSU[3]
    s = r.get("source_url")
    if s is not None and not isinstance(s, str):
        return BETSU[4]
    return None


def watch_of(r: dict) -> tuple[str, str | None]:
    """(見張る先の束の名, 見張る先なしの内訳)。URL は字のまま。"""
    m = r.get("meta") or {}
    if "watch_url" not in m:
        return NASHI, NASHI_UCHIWAKE[0]
    w = m["watch_url"]
    if w is None:
        return NASHI, NASHI_UCHIWAKE[1]
    if w == "":
        return NASHI, NASHI_UCHIWAKE[2]
    return w, None


def _count(xs) -> dict:
    c: dict[str, int] = {}
    for x in xs:
        c[x] = c.get(x, 0) + 1
    return c


def load(text: str) -> list:
    try:
        d = json.loads(text.lstrip("\ufeff"))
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
            continue
        w, nai = watch_of(r)
        ok.append({"行": i, "rule": r["rule"], "w": w, "nai": nai, "s": r.get("source_url")})

    by_w: dict[str, list] = {}
    by_r: dict[str, list] = {}
    for r in ok:
        by_w.setdefault(r["w"], []).append(r)
        by_r.setdefault(r["rule"], []).append(r)

    urls = []
    for w in sorted(by_w, key=lambda x: (x == NASHI, x)):
        rs = by_w[w]
        per: dict[str, dict] = {}
        for r in rs:
            p = per.setdefault(r["rule"], {"rule": r["rule"], "行": 0, "同じ": 0, "違う": 0, "原本が空": 0})
            p["行"] += 1
            if w != NASHI:
                if r["s"] is None or r["s"] == "":
                    p["原本が空"] += 1
                elif r["s"] == w:
                    p["同じ"] += 1
                else:
                    p["違う"] += 1
        items = [per[k] for k in sorted(per)]
        urls.append({"見張る先": w, "rule の数": len(items), "行": len(rs),
                     "同じ": sum(p["同じ"] for p in items), "違う": sum(p["違う"] for p in items),
                     "原本が空": sum(p["原本が空"] for p in items),
                     "原本の URL の異なり": len({r["s"] for r in rs if r["s"]}),
                     "原本の URL ごと": [[k, n] for k, n in sorted(_count(r["s"] or "(空)" for r in rs).items())],
                     "rule": items})

    rules = []
    for rule in sorted(by_r):
        rs = by_r[rule]
        ws = sorted({r["w"] for r in rs if r["w"] != NASHI})
        nashi = sum(1 for r in rs if r["w"] == NASHI)
        k = KUBUN[0] if len(ws) == 1 else KUBUN[1] if len(ws) >= 2 else KUBUN[2]
        rules.append({"rule": rule, "行": len(rs), "区分": k, "見張る先": ws, "見張る先なしの行": nashi,
                      "一部の行だけ見張る先なし": bool(ws) and nashi > 0})

    kubun = {k: sum(1 for x in rules if x["区分"] == k) for k in KUBUN}
    marks = {SHIRUSHI[0]: kubun[KUBUN[2]], SHIRUSHI[1]: kubun[KUBUN[1]],
             SHIRUSHI[2]: sum(1 for x in rules if x["一部の行だけ見張る先なし"]),
             SHIRUSHI[3]: sum(u["違う"] for u in urls), SHIRUSHI[4]: sum(u["原本が空"] for u in urls)}
    nai = {n: sum(1 for r in ok if r["nai"] == n) for n in NASHI_UCHIWAKE}
    bc = {b: sum(1 for x in betsu if x["理由"] == b) for b in BETSU}
    return {"行": len(rows), "使った行": len(ok), "rule": len(rules),
            "見張る先の URL": sum(1 for u in urls if u["見張る先"] != NASHI),
            "URL ごと": urls, "rule ごと": rules, "rule の区分": kubun, "見張る先なしの内訳": nai,
            "印": marks, "別枠": betsu, "別枠の数": bc}


def run(text: str) -> dict:
    return analyze(load(text))


def canon(res: dict) -> str:
    return json.dumps(res, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def sha(res: dict) -> str:
    return hashlib.sha256(canon(res).encode("utf-8")).hexdigest()


def strip_index(res: dict) -> dict:
    """行の添字を落とした結果(行の順を替えて比べるため)。"""
    r = json.loads(canon(res))
    r["別枠"] = sorted(x["理由"] for x in r["別枠"])
    return r


def verify(rows: list, res: dict) -> list[tuple[str, bool]]:
    out = []
    out.append(("入力の行の数 = 使った行 + 別枠に回った行", res["行"] == res["使った行"] + len(res["別枠"])))
    out.append(("URL ごとの行の合計 = rule ごとの行の合計 = 使った行",
                sum(u["行"] for u in res["URL ごと"]) == sum(x["行"] for x in res["rule ごと"]) == res["使った行"]))
    ok3 = all(u["同じ"] + u["違う"] + u["原本が空"] == (0 if u["見張る先"] == NASHI else u["行"])
              and u["行"] == sum(p["行"] for p in u["rule"]) for u in res["URL ごと"])
    out.append(("見張る先の URL ごとに 同じ + 違う + 原本が空 = その URL の行", ok3))
    out.append(("rule の区分 3 値の数の合計 = rule の数", sum(res["rule の区分"].values()) == res["rule"]))
    out.append(("同じ入力で 2 回走らせて sha256 が同じ", sha(analyze(rows)) == sha(res)))
    out.append(("入力の行の順を逆にしても、行の添字を除いた結果が同じ",
                canon(strip_index(analyze(list(reversed(rows))))) == canon(strip_index(res))))
    return out


def text_out(res: dict, ryaku: bool) -> str:
    L = []
    L.append(f"■ 行 {res['行']} / 使った行 {res['使った行']} / rule {res['rule']} / 見張る先の URL {res['見張る先の URL']} 通り(見張る先なしを除く)")
    L.append("■ URL ごと(見張る先 | rule の数 | 行 | 原本と同じ | 原本と違う | 原本が空 | 原本の URL の異なり)")
    for u in res["URL ごと"]:
        if u["見張る先"] == NASHI:
            L.append(f"  {u['見張る先']} | {u['rule の数']} | {u['行']} | - | - | - | {u['原本の URL の異なり']}")
        else:
            L.append(f"  {u['見張る先']} | {u['rule の数']} | {u['行']} | {u['同じ']} | {u['違う']} | {u['原本が空']} | {u['原本の URL の異なり']}")
    L.append("■ URL に乗っている rule(見張る先 | rule | 行 | 原本と同じ | 原本と違う | 原本が空)" + ("※ 見張る先が 1 つの束で、原本と全部同じ rule は省いた" if ryaku else ""))
    for u in res["URL ごと"]:
        for p in u["rule"]:
            if ryaku and u["見張る先"] != NASHI and p["違う"] == 0 and p["原本が空"] == 0:
                continue
            if u["見張る先"] == NASHI:
                L.append(f"  {u['見張る先']} | {p['rule']} | {p['行']} | - | - | -")
            else:
                L.append(f"  {u['見張る先']} | {p['rule']} | {p['行']} | {p['同じ']} | {p['違う']} | {p['原本が空']}")
    L.append("■ 見張る先と違う原本の URL(見張る先 | 原本の URL | 行)")
    for u in res["URL ごと"]:
        if u["見張る先"] == NASHI:
            continue
        for src, n in u["原本の URL ごと"]:
            if src != u["見張る先"]:
                L.append(f"  {u['見張る先']} | {src} | {n}")
    k = res["rule の区分"]
    L.append(f"■ rule の区分(見張る先の URL の異なり)1 つ {k['1 つ']} / 複数 {k['複数']} / 無し {k['無し']}")
    for x in res["rule ごと"]:
        if x["区分"] != KUBUN[0] or x["一部の行だけ見張る先なし"]:
            L.append(f"  {x['rule']} | {x['区分']} | 行 {x['行']} | 見張る先なしの行 {x['見張る先なしの行']}")
    L.append("■ 見張る先なしの内訳(行) " + " / ".join(f"{n} {c}" for n, c in res["見張る先なしの内訳"].items()))
    L.append("■ 印 " + " / ".join(f"{m} {n}" for m, n in res["印"].items()))
    L.append("■ 別枠 " + " / ".join(f"{b} {n}" for b, n in res["別枠の数"].items()))
    L.append(f"sha256 {sha(res)}")
    return "\n".join(L)


def exit_code(res: dict) -> int:
    return 3 if any(res["印"].values()) or res["別枠"] else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="数表の行を、見張る先の URL(meta.watch_url)ごとに並べ直す")
    ap.add_argument("--rows", required=True, help="統一行の JSON({\"rows\": [...]})")
    ap.add_argument("--json", action="store_true", help="結果を JSON で出す")
    ap.add_argument("--verify", action="store_true", help="検算を 6 つ走らせる")
    ap.add_argument("--ryaku", action="store_true", help="文字の出力で、見張る先が 1 つの束で原本と全部同じ rule を省く")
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
