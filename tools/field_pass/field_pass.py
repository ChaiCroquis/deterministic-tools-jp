"""field_pass — 表の行が持つ欄と、行を引いた出力に並ぶ欄を 1 欄 1 行で並べ、欄ごとに出力まで通るかを区分する。

入力は 3 表 + 任意の 1 表(CSV、UTF-8)。どの行にも出典の欄が要る。
  1 行の欄の台帳    欄の道筋, 行数, rule数, 値の通り数, 出典       (値の通り数は空でよい)
  2 出力の欄の台帳  呼び出し, 出力の欄, 出る条件, 条件の字, 出典   (出る条件 = 常に / 印つき / 種別つき)
  3 対応表          欄の道筋, 呼び出し, 出力の欄, 写し方, 出典     (写し方 = そのまま / 形を変える)
  4 出力の実例の束  呼び出し, 出力のJSON, 出典                     (任意)

この部品がしないこと: 出すべきかどうかを返す / 欄を足す案・削る案を出す / 字の量を見積もる /
欄の名前を寄せる / 対象のコードを読む / 対象を走らせる / 通信する / 日付を読む / 利用者の書いた式を評価する。
行の欄と出力の欄を結ぶのは、対応表に人が書いた対だけ(名前が字のまま同じでも登録が要る)。
出力は標準出力だけで、ファイルは書かない。
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from pathlib import Path

KUBUN = ("A", "B", "C", "D", "E")
KUBUN_NO_IMI = {
    "A": "そのまま出る",
    "B": "形を変えて出る",
    "C": "条件つきで出る(印つき・種別つき)",
    "D": "行に在るが、その呼び出しの出力に対が無い",
    "E": "出力に在るが、行の欄に対が無い",
}
JOUKEN = ("常に", "印つき", "種別つき")
UTSUSHI = ("そのまま", "形を変える")
SHIRUSHI = (
    "値の通りの数が 1",
    "欄を持つ行が全行でない",
    "行の 2 つ以上の欄が出力の 1 欄に入る",
    "同じ出力の欄に A と B の両方の対が在る",
    "実例の束でその出力の欄の中身が null の件が在る",
)
BETSUWAKU = (
    "出典が空",
    "同じ欄の道筋が 2 行",
    "同じ呼び出しと出力の欄の名前が 2 行",
    "対応表が指す欄が台帳に無い",
    "行数か rule の数が数に読めない",
    "実例の束の字が JSON に読めない",
)
COLS = {
    "gyou": ("欄の道筋", "行数", "rule数", "値の通り数", "出典"),
    "shutsu": ("呼び出し", "出力の欄", "出る条件", "条件の字", "出典"),
    "taiou": ("欄の道筋", "呼び出し", "出力の欄", "写し方", "出典"),
    "jitsurei": ("呼び出し", "出力のJSON", "出典"),
}
HYOU_NO_NAMAE = {"gyou": "行の欄の台帳", "shutsu": "出力の欄の台帳", "taiou": "対応表", "jitsurei": "出力の実例の束"}
ICHIBAN_UE = "(いちばん上)"
# 持たない経路の語。自分のソースを数えるときに自分で当たらないよう、2 つに切って書く。
MOTANAI = tuple(a + b for a, b in (
    ("re.", "compile"), ("sub", "process"), ("url", "lib"), ("to", "day"), ("diff", "lib"),
    ("import", "lib"), ("run", "py"), ("soc", "ket"), ("date", "time"), ("requ", "ests"),
    ("ev", "al("), ("ex", "ec("),
))


class HyouError(ValueError):
    """表が読めない(見出しが足りない、出る条件や写し方が決めた値でない、対応表に同じ対が 2 行在る、など)。"""


def read_table(path: Path, kind: str) -> list[dict[str, str]]:
    with open(path, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        head = reader.fieldnames or []
        missing = [c for c in COLS[kind] if c not in head]
        if missing:
            raise HyouError(f"{HYOU_NO_NAMAE[kind]}に見出しが足りない: {' / '.join(missing)}")
        return [{c: (row.get(c) or "").strip() for c in COLS[kind]} for row in reader]


def kazu(s: str) -> bool:
    return s.isascii() and s.isdigit()


def ue_no_namae(michisuji: str) -> str:
    """欄の道筋のいちばん上の名前(点が無ければ「いちばん上」の組)。"""
    return michisuji.split(".", 1)[0] if "." in michisuji else ICHIBAN_UE


def narabu(gyou, shutsu, taiou, jitsurei=(), zengyou: int | None = None) -> dict:
    """表を読んだ行から、出力 1〜3 と別枠を作る。入力の行の順には依らない。"""
    jitsurei = list(jitsurei)
    betsu: list[dict] = []

    def otosu(kind: str, row: dict, riyuu: str) -> None:
        betsu.append({"表": HYOU_NO_NAMAE[kind], "理由": riyuu, "行": {c: row[c] for c in COLS[kind]}})

    # 決めた値でない字は、道具が近い値へ読み替えることになるので、並べずに止まる
    for s in shutsu:
        if s["出る条件"] not in JOUKEN:
            raise HyouError(f"出る条件は {' / '.join(JOUKEN)} のどれかで書く: {s['呼び出し']} / {s['出力の欄']} / {s['出る条件']}")
    seen = set()
    for t in taiou:
        if t["写し方"] not in UTSUSHI:
            raise HyouError(f"写し方は {' / '.join(UTSUSHI)} のどちらかで書く: {t['欄の道筋']} / {t['写し方']}")
        key = (t["欄の道筋"], t["呼び出し"], t["出力の欄"])
        if key in seen:
            raise HyouError(f"対応表に同じ対が 2 行在る: {' / '.join(key)}")
        seen.add(key)

    # ---- 1 行の欄の台帳
    n_path: dict[str, int] = {}
    for g in gyou:
        n_path[g["欄の道筋"]] = n_path.get(g["欄の道筋"], 0) + 1
    paths: dict[str, dict] = {}
    for g in gyou:
        if not g["出典"]:
            otosu("gyou", g, BETSUWAKU[0])
        elif n_path[g["欄の道筋"]] > 1:
            otosu("gyou", g, BETSUWAKU[1])
        elif not (kazu(g["行数"]) and kazu(g["rule数"]) and (g["値の通り数"] == "" or kazu(g["値の通り数"]))):
            otosu("gyou", g, BETSUWAKU[4])
        else:
            paths[g["欄の道筋"]] = g
    n_gyou_betsu = len(gyou) - len(paths)

    # ---- 2 出力の欄の台帳
    n_out: dict[tuple, int] = {}
    for s in shutsu:
        k = (s["呼び出し"], s["出力の欄"])
        n_out[k] = n_out.get(k, 0) + 1
    outs: dict[tuple, dict] = {}
    for s in shutsu:
        k = (s["呼び出し"], s["出力の欄"])
        if not s["出典"]:
            otosu("shutsu", s, BETSUWAKU[0])
        elif n_out[k] > 1:
            otosu("shutsu", s, BETSUWAKU[2])
        else:
            outs[k] = s
    calls = sorted({k[0] for k in outs})

    # ---- 3 対応表
    links: list[dict] = []
    for t in taiou:
        if not t["出典"]:
            otosu("taiou", t, BETSUWAKU[0])
        elif t["欄の道筋"] not in paths or (t["呼び出し"], t["出力の欄"]) not in outs:
            otosu("taiou", t, BETSUWAKU[3])
        else:
            links.append(t)

    # ---- 4 出力の実例の束
    aru: dict[tuple, int] = {}
    nul: dict[tuple, int] = {}
    n_rei: dict[str, int] = {}
    for j in jitsurei:
        if not j["出典"]:
            otosu("jitsurei", j, BETSUWAKU[0])
            continue
        try:
            obj = json.loads(j["出力のJSON"])
        except ValueError:
            obj = None
        if not isinstance(obj, dict):
            otosu("jitsurei", j, BETSUWAKU[5])
            continue
        n_rei[j["呼び出し"]] = n_rei.get(j["呼び出し"], 0) + 1
        for name, v in obj.items():
            k = (j["呼び出し"], name)
            aru[k] = aru.get(k, 0) + 1
            if v is None:
                nul[k] = nul.get(k, 0) + 1

    def rei(call: str, name: str) -> dict | None:
        if call not in n_rei:
            return None
        return {"件数": n_rei[call], "在る": aru.get((call, name), 0), "null": nul.get((call, name), 0)}

    # ---- 区分
    def kubun_of(t: dict) -> str:
        if outs[(t["呼び出し"], t["出力の欄"])]["出る条件"] != JOUKEN[0]:
            return "C"
        return "A" if t["写し方"] == UTSUSHI[0] else "B"

    into: dict[tuple, list[dict]] = {}
    of: dict[tuple, list[dict]] = {}
    for t in links:
        into.setdefault((t["呼び出し"], t["出力の欄"]), []).append(t)
        of.setdefault((t["呼び出し"], t["欄の道筋"]), []).append(t)

    def gyou_gawa(p: str) -> dict:
        g = paths[p]
        return {"欄の道筋": p, "行数": int(g["行数"]), "rule数": int(g["rule数"]),
                "値の通り数": int(g["値の通り数"]) if g["値の通り数"] else None, "行の出典": g["出典"]}

    def gyou_no_shirushi(p: str) -> list[str]:
        g, out = paths[p], []
        if g["値の通り数"] == "1":
            out.append(SHIRUSHI[0])
        if zengyou is not None and int(g["行数"]) < zengyou:
            out.append(SHIRUSHI[1])
        return out

    out1: list[dict] = []
    amari: dict[str, int] = {c: 0 for c in calls}
    for call in calls:
        for p in sorted(paths):
            ts = sorted(of.get((call, p), []), key=lambda t: t["出力の欄"])
            if not ts:
                out1.append({"呼び出し": call, "区分": "D", **gyou_gawa(p), "出力の欄": "", "写し方": "", "出る条件": "",
                             "条件の字": "", "出力の出典": "", "対応の出典": "", "実例": None, "印": gyou_no_shirushi(p)})
                continue
            amari[call] += len(ts) - 1
            for t in ts:
                k = (call, t["出力の欄"])
                s = outs[k]
                shirushi = gyou_no_shirushi(p)
                if len({u["欄の道筋"] for u in into[k]}) > 1:
                    shirushi.append(SHIRUSHI[2])
                if {"A", "B"} <= {kubun_of(u) for u in into[k]}:
                    shirushi.append(SHIRUSHI[3])
                r = rei(*k)
                if r and r["null"]:
                    shirushi.append(SHIRUSHI[4])
                out1.append({"呼び出し": call, "区分": kubun_of(t), **gyou_gawa(p), "出力の欄": t["出力の欄"],
                             "写し方": t["写し方"], "出る条件": s["出る条件"], "条件の字": s["条件の字"],
                             "出力の出典": s["出典"], "対応の出典": t["出典"], "実例": r, "印": shirushi})
    for k in sorted(outs):
        if k not in into:
            s, r = outs[k], rei(*k)
            out1.append({"呼び出し": k[0], "区分": "E", "欄の道筋": "", "行数": None, "rule数": None, "値の通り数": None,
                         "行の出典": "", "出力の欄": k[1], "写し方": "", "出る条件": s["出る条件"], "条件の字": s["条件の字"],
                         "出力の出典": s["出典"], "対応の出典": "", "実例": r,
                         "印": [SHIRUSHI[4]] if r and r["null"] else []})

    # ---- 出力 2: 呼び出しの種類ごとの区分の件数(1 つの率にまとめない)
    out2 = {c: {k: sum(1 for x in out1 if x["呼び出し"] == c and x["区分"] == k) for k in KUBUN} for c in calls}
    # ---- 出力 3: 欄の道筋のいちばん上の名前ごとの件数
    kumi = sorted({ue_no_namae(p) for p in paths}, key=lambda n: (n != ICHIBAN_UE, n))
    out3 = {c: {n: {k: sum(1 for x in out1 if x["呼び出し"] == c and x["区分"] == k and x["欄の道筋"]
                           and ue_no_namae(x["欄の道筋"]) == n) for k in "ABCD"} for n in kumi} for c in calls}
    # ---- 実例の束: 出力の台帳に無い欄の名前
    daichou_ni_nai = {c: sorted(name for (cc, name) in aru if cc == c and (c, name) not in outs) for c in sorted(n_rei)}

    betsu.sort(key=lambda x: (BETSUWAKU.index(x["理由"]), x["表"], json.dumps(x["行"], ensure_ascii=False, sort_keys=True)))
    return {
        "出力1": out1, "出力2": out2, "出力3": out3,
        "印": {s: sum(1 for x in out1 if s in x["印"]) for s in SHIRUSHI},
        "実例の束": {"件数": dict(sorted(n_rei.items())), "台帳に無い欄": daichou_ni_nai},
        "別枠": betsu, "別枠の件数": {b: sum(1 for x in betsu if x["理由"] == b) for b in BETSUWAKU},
        "数": {"行の欄": len(paths), "行の欄の台帳の行": len(gyou), "行の欄の別枠": n_gyou_betsu, "呼び出し": len(calls),
               "出力の欄": len(outs), "対応表の対": len(links), "足した分": amari, "全行": zengyou},
    }


def render(res: dict) -> str:
    def fmt(n: int) -> str:
        return f"{n:,}"

    lines = []
    num = res["数"]
    lines.append("■ 全行の数 " + (fmt(num["全行"]) if num["全行"] is not None else "渡されていない(印「欄を持つ行が全行でない」は付けない)"))
    for c in res["出力2"]:
        rows = [x for x in res["出力1"] if x["呼び出し"] == c]
        lines.append(f"■ 呼び出し「{c}」 {len(rows)} 行")
        for x in rows:
            if x["区分"] == "E":
                left = "(行の欄に対なし)"
            else:
                tori = f" 値 {fmt(x['値の通り数'])} 通り" if x["値の通り数"] is not None else ""
                left = f"{x['欄の道筋']}〔{fmt(x['行数'])} 行 {x['rule数']} rule{tori}〕"
            if x["区分"] == "D":
                right = "(出力に対なし)"
            else:
                utsushi = f"{x['写し方']} | " if x["写し方"] else ""
                right = f"{x['出力の欄']}〔{utsushi}{x['出る条件']}〕({x['出力の出典']})"
            lines.append(f"  {x['区分']} {left} → {right}")
            if x["条件の字"]:
                lines.append(f"     条件の字 {x['条件の字']}")
            if x["実例"]:
                lines.append(f"     実例 {x['実例']['件数']} 件のうち 欄が在る {x['実例']['在る']} / 中身が null {x['実例']['null']}")
            if x["印"]:
                lines.append(f"     印 {' / '.join(x['印'])}")
    for c, o in res["出力2"].items():
        lines.append(f"■ 件数 区分 呼び出し「{c}」 " + " / ".join(f"{k} {o[k]}" for k in KUBUN))
    for c, o in res["出力3"].items():
        for n, v in o.items():
            lines.append(f"■ 件数 いちばん上の名前ごと 呼び出し「{c}」 {n} " + " / ".join(f"{k} {v[k]}" for k in "ABCD"))
    lines.append("■ 件数 印 " + " / ".join(f"{s} {res['印'][s]}" for s in SHIRUSHI))
    for c, n in res["実例の束"]["件数"].items():
        nai = res["実例の束"]["台帳に無い欄"][c]
        lines.append(f"■ 実例の束 呼び出し「{c}」 {n} 件 / 出力の台帳に無い欄の名前 {' ; '.join(nai) if nai else 'なし'}")
    if not res["実例の束"]["件数"]:
        lines.append("■ 実例の束 渡されていない(欄が在る件数と null の件数は空のまま)")
    lines.append("■ 別枠 " + " / ".join(f"{b} {res['別枠の件数'][b]}" for b in BETSUWAKU))
    for b in res["別枠"]:
        lines.append(f"  {b['理由']}〔{b['表']}〕 " + " | ".join(v for v in b["行"].values()))
    return "\n".join(lines) + "\n"


def verify(tables: tuple, res: dict, zengyou: int | None = None, source_path: Path | None = None) -> list[tuple[str, bool]]:
    gyou, shutsu, taiou, jitsurei = tables
    out1, num, o2 = res["出力1"], res["数"], res["出力2"]
    n_e = sum(o[k] for o in o2.values() for k in "E")
    amari = sum(num["足した分"].values())
    checks = []
    checks.append(("検算 1 並べた表の行数 = (台帳の欄の行 − 別枠に落ちた行) × 呼び出しの種類の数 + E の数 + 1 欄が 2 つ以上の出力の欄に入った分",
                   len(out1) == (num["行の欄の台帳の行"] - num["行の欄の別枠"]) * num["呼び出し"] + n_e + amari))
    checks.append(("検算 2 区分 5 値の件数の和 = 並べた表の行数",
                   sum(o[k] for o in o2.values() for k in KUBUN) == len(out1)))
    checks.append(("検算 3 呼び出しの種類ごとに A+B+C+D から足した分を引くと、台帳の欄の数に戻る",
                   all(sum(o2[c][k] for k in "ABCD") - num["足した分"][c] == num["行の欄"] for c in o2)))
    base = hashlib.sha256(render(res).encode("utf-8")).hexdigest()
    rev = narabu(gyou[::-1], shutsu[::-1], taiou[::-1], jitsurei[::-1], zengyou)
    checks.append(("検算 4 入力の行の順を逆にしても出力の sha256 が同じ",
                   hashlib.sha256(render(rev).encode("utf-8")).hexdigest() == base))
    src = (source_path or Path(__file__)).read_text(encoding="utf-8")
    checks.append(("検算 5 道具のソースに持たない経路の語が出ない", sum(src.count(w) for w in MOTANAI) == 0))
    return checks


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="行が持つ欄と、行を引いた出力に並ぶ欄を 1 欄 1 行で並べる")
    ap.add_argument("--gyou", required=True, help="行の欄の台帳(CSV)")
    ap.add_argument("--shutsu", required=True, help="出力の欄の台帳(CSV)")
    ap.add_argument("--taiou", required=True, help="対応表(CSV)")
    ap.add_argument("--jitsurei", help="出力の実例の束(CSV、任意)")
    ap.add_argument("--zengyou", type=int, help="表の全行の数(渡すと、欄を持つ行が全行でない欄に印を付ける)")
    ap.add_argument("--json", action="store_true", help="JSON で出す")
    ap.add_argument("--verify", action="store_true", help="検算 5 つを付ける")
    a = ap.parse_args(argv)
    try:
        tables = (read_table(Path(a.gyou), "gyou"), read_table(Path(a.shutsu), "shutsu"), read_table(Path(a.taiou), "taiou"),
                  read_table(Path(a.jitsurei), "jitsurei") if a.jitsurei else [])
        res = narabu(*tables, zengyou=a.zengyou)
    except (OSError, UnicodeDecodeError, HyouError, csv.Error) as e:
        print(f"表が読めない: {e}", file=sys.stderr)
        return 2
    out = sys.stdout
    if hasattr(out, "reconfigure"):
        out.reconfigure(encoding="utf-8")
    out.write(json.dumps(res, ensure_ascii=False, indent=1) + "\n" if a.json else render(res))
    ok = True
    if a.verify:
        for label, good in verify(tables, res, a.zengyou):
            out.write(f"{label}: {'合う' if good else '合わない'}\n")
            ok = ok and good
    if not ok:
        return 4
    if res["別枠"] or any(o[k] for o in res["出力2"].values() for k in "BCDE"):
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
