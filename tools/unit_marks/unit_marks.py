"""unit_marks — 値ごとに、単位の印がどこに書いてあるかを在り所の軸で 1 行 1 件に並べる。

入力は人が出典つきで起こした 3 表(CSV、UTF-8)。
  値の表        : 値のid / 項目の名前 / 値の字 / 単位の欄 / 定義の種別 / 値の在り所 / セルの欄の名前 / 出典
  在り所の登録表: 在り所のid / 在り所の種類 / 当てる字 / 指す単位 / 出典
  大きさの帯の登録表: 帯のid / 下の端 / 上の端 / 端を含む(下・上・両方・無し)/ 出典

出すのは、値ごとの「当たった在り所・大きさの帯・区分(A〜D)・補助の印」と、線の内と外の地図、印ごとの集計、別枠 6 つ。
値を換算しない。単位を足さない。正しい単位を返さない。値の大きさから単位を当てない(帯は並べるだけで、区分には使わない)。
名前を書き直さない。入力の表に書かない。利用者の字を式として評価しない。ネットワークに出ない。今日の日付を読まない。

使い方: python unit_marks.py --values 値の表.csv --marks 在り所.csv --bands 帯.csv [--verify] [--full | --summary] [--json]
終了コード: 0 = 全部の値が区分 A で、補助の印も別枠も無い / 3 = それ以外(並んだものを人が読む、の意味)/ 2 = 表が読めない / 4 = 検算が合わない
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from decimal import Decimal
from pathlib import Path

VALUE_COLS = ["値のid", "項目の名前", "値の字", "単位の欄", "定義の種別", "値の在り所", "セルの欄の名前", "出典"]
MARK_COLS = ["在り所のid", "在り所の種類", "当てる字", "指す単位", "出典"]
BAND_COLS = ["帯のid", "下の端", "上の端", "端を含む", "出典"]
KINDS = ["単位の欄", "名前の語尾", "名前の語", "定義の種別", "セルの欄の名前"]
NAME_KINDS = ("名前の語尾", "名前の語")
EDGES = {"下": (True, False), "上": (False, True), "両方": (True, True), "無し": (False, False)}
SIDES = ["出典が空", "同じ値の id が 2 行以上", "値の字が数に読めない", "在り所の種類が登録に無い名前",
         "同じ印の字が 2 つの単位に登録されている", "帯の端が逆か重なる"]
NOWHERE = "どこにも無い"
OUT_OF_BAND = "帯の外"
FLAG_SPLIT = "同じ印で帯が割れる"
FLAG_FIELD = "欄の字と名前の印が指す単位が同じでない"
CLASS_TEXT = {"A": "単位の欄に字が在る", "B": "欄は空で、当たった印が指す単位が 1 通り",
              "C": "欄は空で、当たった印が指す単位が 2 通り以上", "D": "どの在り所にも登録した印が当たらない"}
# 道具が持たない経路の語。ソースの中にこの語そのものを書かないために、2 つに割って置く
ABSENT = ["flo" + "at(", "re.com" + "pile", "import " + "re\n", "sub" + "process", "url" + "lib", "to" + "day", "import" + "lib",
          "run" + "py", "soc" + "ket", "ev" + "al(", "ex" + "ec(", "date" + "time", "write" + "_text", "write" + "_bytes",
          ".wri" + "te(", "mo" + "de="]


class TableError(ValueError):
    """表が読めない(列が足りない、端の字が数でない、など)。終了コード 2。"""


def read_table(path, cols):
    """CSV を読むだけ(この道具が開くのは読むためだけ)。"""
    with open(path, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        missing = [c for c in cols if c not in (reader.fieldnames or [])]
        if missing:
            raise TableError(f"{path}: 列が無い: {' / '.join(missing)}")
        return [{c: (row.get(c) or "") for c in cols} for row in reader]


def read_number(text):
    """値の字を Decimal で読む。符号・数字・小数点 1 つだけを数として受ける。読めなければ None。"""
    s = text.strip()
    body = s[1:] if s[:1] in "+-" else s
    if not body or body.count(".") > 1 or not body.replace(".", "").isascii() or not body.replace(".", "").isdigit():
        return None
    return Decimal(s)


def _bands(bands, side):
    ok = []
    for b in bands:
        if not b["出典"].strip():
            side["出典が空"].append(f"大きさの帯の登録表 {b['帯のid']}")
            continue
        if b["端を含む"] not in EDGES:
            raise TableError(f"帯 {b['帯のid']}: 端を含む は 下・上・両方・無し のどれか: {b['端を含む']}")
        lo = read_number(b["下の端"]) if b["下の端"].strip() else None
        hi = read_number(b["上の端"]) if b["上の端"].strip() else None
        if (b["下の端"].strip() and lo is None) or (b["上の端"].strip() and hi is None):
            raise TableError(f"帯 {b['帯のid']}: 端の字が数に読めない")
        lo_in, hi_in = EDGES[b["端を含む"]]
        if lo is not None and hi is not None and (lo > hi or (lo == hi and not (lo_in and hi_in))):
            side["帯の端が逆か重なる"].append(f"{b['帯のid']}(逆)")
            continue
        ok.append((b["帯のid"], lo, hi, lo_in, hi_in))

    def below(x, y):
        if x[2] is None or y[1] is None:
            return False
        return x[2] < y[1] or (x[2] == y[1] and not (x[4] and y[3]))

    bad = set()
    for i, a in enumerate(ok):
        for j, b in enumerate(ok):
            if i < j and not (below(a, b) or below(b, a)):
                bad |= {i, j}
    for i in sorted(bad, key=lambda k: ok[k][0]):
        side["帯の端が逆か重なる"].append(f"{ok[i][0]}(重なる)")
    return [b for i, b in enumerate(ok) if i not in bad]


def _band_of(num, bands):
    for bid, lo, hi, lo_in, hi_in in bands:
        if lo is not None and (num < lo or (num == lo and not lo_in)):
            continue
        if hi is not None and (num > hi or (num == hi and not hi_in)):
            continue
        return bid
    return OUT_OF_BAND


def _marks(marks, side):
    ok = []
    for m in marks:
        if not m["出典"].strip():
            side["出典が空"].append(f"在り所の登録表 {m['在り所のid']}")
        elif m["在り所の種類"] not in KINDS:
            side["在り所の種類が登録に無い名前"].append(f"{m['在り所のid']}({m['在り所の種類']})")
        elif not m["当てる字"] or not m["指す単位"]:
            raise TableError(f"在り所 {m['在り所のid']}: 当てる字 と 指す単位 は空にできない")
        else:
            ok.append(m)
    units = {}
    for m in ok:
        units.setdefault((m["在り所の種類"], m["当てる字"]), set()).add(m["指す単位"])
    for m in sorted(ok, key=lambda x: x["在り所のid"]):
        if len(units[(m["在り所の種類"], m["当てる字"])]) > 1:
            side["同じ印の字が 2 つの単位に登録されている"].append(f"{m['在り所のid']}({m['在り所の種類']} {m['当てる字']})")
    return {k: next(iter(v)) for k, v in units.items() if len(v) == 1}


def _hits(v, table):
    """当たった在り所の並び = (種類, 印の字, 指す単位)。字のままの一致だけで当てる。"""
    name, field, kind, cell = v["項目の名前"], v["単位の欄"].strip(), v["定義の種別"], v["セルの欄の名前"]
    out = []
    if field:
        out.append(("単位の欄", field, table.get(("単位の欄", field), field)))
    for (k, text), unit in table.items():
        if ((k == "名前の語尾" and name.endswith(text)) or (k == "名前の語" and text in name)
                or (k == "定義の種別" and kind == text) or (k == "セルの欄の名前" and cell == text)):
            out.append((k, text, unit))
    return sorted(out, key=lambda h: (KINDS.index(h[0]), h[1]))


def judge(values, marks, bands):
    """3 表を当てて、値ごとの行・地図・印ごとの集計・別枠を返す。入力は書き直さない。"""
    side = {k: [] for k in SIDES}
    band_list = _bands(bands, side)
    table = _marks(marks, side)
    sourced = []
    for v in values:
        if v["出典"].strip():
            sourced.append(v)
        else:
            side["出典が空"].append(f"値の表 {v['値のid']}")
    seen = {}
    for v in sourced:
        seen[v["値のid"]] = seen.get(v["値のid"], 0) + 1
    dropped = len(values) - len(sourced)
    rows = []
    for v in sourced:
        if seen[v["値のid"]] > 1:
            side["同じ値の id が 2 行以上"].append(v["値のid"])
            dropped += 1
            continue
        num = read_number(v["値の字"])
        if num is None:
            side["値の字が数に読めない"].append(f"{v['値のid']}({v['値の字']})")
            dropped += 1
            continue
        hits = _hits(v, table)
        field = v["単位の欄"].strip()
        units = sorted({h[2] for h in hits})
        cls = "A" if field else ("D" if not units else "B" if len(units) == 1 else "C")
        flags = []
        if field and any(h[0] in NAME_KINDS and h[2] != hits[0][2] for h in hits):
            flags.append(FLAG_FIELD)
        rows.append({"値のid": v["値のid"], "項目の名前": v["項目の名前"], "値の字": v["値の字"], "値の在り所": v["値の在り所"],
                     "当たった在り所": [list(h) for h in hits], "大きさの帯": _band_of(num, band_list), "区分": cls,
                     "補助の印": flags, "出典": v["出典"]})
    for k in SIDES:
        side[k].sort()
    spread = {}
    for r in rows:
        for h in r["当たった在り所"]:
            spread.setdefault((h[0], h[1]), set()).add(r["大きさの帯"])
    for r in rows:
        if any(len(spread[(h[0], h[1])]) > 1 for h in r["当たった在り所"]):
            r["補助の印"].append(FLAG_SPLIT)
    rows.sort(key=lambda r: (r["項目の名前"], r["値のid"]))

    cmap, per_mark, per_kind = {}, {}, {}
    for r in rows:
        kinds = [k for k in KINDS if any(h[0] == k for h in r["当たった在り所"])]
        key = ("内" if r["区分"] == "A" else "外", r["区分"], "+".join(kinds) or NOWHERE)
        c = cmap.setdefault(key, {"items": set(), "n": 0})
        c["items"].add(r["項目の名前"])
        c["n"] += 1
        for h in r["当たった在り所"]:
            for store, k in ((per_mark, tuple(h)), (per_kind, (h[0],))):
                m = store.setdefault(k, {"items": set(), "n": 0, "bands": {}, "marks": set()})
                m["items"].add(r["項目の名前"])
                m["n"] += 1
                m["bands"][r["大きさの帯"]] = m["bands"].get(r["大きさの帯"], 0) + 1
                m["marks"].add(h[1])
    counts = {c: sum(1 for r in rows if r["区分"] == c) for c in "ABCD"}
    flags = {f: sum(1 for r in rows if f in r["補助の印"]) for f in (FLAG_SPLIT, FLAG_FIELD)}
    return {
        "値の表の行数": len(values), "別枠に落ちた値の行数": dropped, "並んだ値の数": len(rows), "区分": counts, "補助の印": flags,
        "地図": [{"線": k[0], "区分": k[1], "在り所の組": k[2], "項目の数": len(c["items"]), "値の数": c["n"]}
                 for k, c in sorted(cmap.items(), key=lambda kv: (kv[0][1], kv[0][2]))],
        "印ごと": [{"在り所の種類": k[0], "印の字": k[1], "指す単位": k[2], "項目の数": len(m["items"]), "値の数": m["n"],
                    "帯の内訳": dict(sorted(m["bands"].items()))}
                   for k, m in sorted(per_mark.items(), key=lambda kv: (KINDS.index(kv[0][0]), kv[0][1], kv[0][2]))],
        "在り所の種類ごと(重なりあり)": [{"在り所の種類": k[0], "項目の数": len(m["items"]), "値の数": m["n"],
                                          "印の字の種類": len(m["marks"]), "帯の内訳": dict(sorted(m["bands"].items()))}
                                         for k, m in sorted(per_kind.items(), key=lambda kv: KINDS.index(kv[0][0]))],
        "別枠": side, "行": rows,
    }


def to_json(result):
    return json.dumps(result, ensure_ascii=False, indent=1, sort_keys=True)


def count_absent(source_text):
    """持たない経路の語がソースに何回出るかを数える。"""
    return {w.strip(): source_text.count(w) for w in ABSENT}


def verify(values, marks, bands, result):
    """検算 5 つ。合わないものの名前を返す(空なら全部合う)。"""
    bad = []
    if result["並んだ値の数"] != result["値の表の行数"] - result["別枠に落ちた値の行数"] or len(result["行"]) != result["並んだ値の数"]:
        bad.append("1 行数")
    if sum(result["区分"].values()) != len(result["行"]):
        bad.append("2 区分の和")
    if sum(m["値の数"] for m in result["地図"]) != len(result["行"]):
        bad.append("3 地図の和")
    again = judge(values[::-1], marks[::-1], bands[::-1])
    if hashlib.sha256(to_json(again).encode("utf-8")).hexdigest() != hashlib.sha256(to_json(result).encode("utf-8")).hexdigest():
        bad.append("4 行の順")
    if any(count_absent(Path(__file__).read_text(encoding="utf-8")).values()):
        bad.append("5 持たない経路の語")
    return bad


def to_text(result, rows="some"):
    o = [f"値の表 {result['値の表の行数']} 行 / 別枠に落ちた値 {result['別枠に落ちた値の行数']} 行 / 並んだ値 {result['並んだ値の数']}", "", "区分"]
    o += [f"  {c} {CLASS_TEXT[c]}: {n}" for c, n in result["区分"].items()]
    o += ["", "補助の印"] + [f"  {f}: {n}" for f, n in result["補助の印"].items()]
    o += ["", "線の内と外の地図(値は 1 つの行にだけ入る)"]
    o += [f"  線の{m['線']} | {m['区分']} | {m['在り所の組']} | 項目 {m['項目の数']} | 値 {m['値の数']}" for m in result["地図"]]
    o += ["", "印ごとの集計(1 つの値が 2 つ以上の印に当たるので、和は並んだ値の数に戻らない)"]
    o += [f"  {m['在り所の種類']} | {m['印の字']} | 指す単位 {m['指す単位']} | 項目 {m['項目の数']} | 値 {m['値の数']} | 帯 "
          + " / ".join(f"{b} {n}" for b, n in m["帯の内訳"].items()) for m in result["印ごと"]]
    o += ["", "在り所の種類ごと(重なりあり)"]
    o += [f"  {m['在り所の種類']} | 項目 {m['項目の数']} | 値 {m['値の数']} | 印の字 {m['印の字の種類']} 通り | 帯 "
          + " / ".join(f"{b} {n}" for b, n in m["帯の内訳"].items()) for m in result["在り所の種類ごと(重なりあり)"]]
    o += ["", "別枠"] + [f"  {k}: {len(v)}" + (f"  [{' / '.join(v)}]" if v else "") for k, v in result["別枠"].items()]
    if rows != "none":
        shown = [r for r in result["行"] if rows == "all" or r["区分"] != "A" or r["補助の印"]]
        o += ["", f"値ごとの行({len(shown)} 行。項目の名前 → 値の id の順)"]
        o += ["  " + " | ".join([r["項目の名前"], r["値のid"], r["値の字"], r["値の在り所"],
                                 " ; ".join(f"{h[0]}:{h[1]}→{h[2]}" for h in r["当たった在り所"]) or NOWHERE,
                                 r["大きさの帯"], r["区分"], " ; ".join(r["補助の印"]) or "-"]) for r in shown]
    return "\n".join(o)


def main(argv=None):
    ap = argparse.ArgumentParser(description="値ごとに、単位の印の在り所を並べる(換算しない・単位を足さない)")
    ap.add_argument("--values", required=True)
    ap.add_argument("--marks", required=True)
    ap.add_argument("--bands", required=True)
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--full", action="store_true", help="区分 A の行も全部出す")
    ap.add_argument("--summary", action="store_true", help="値ごとの行を出さない")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    try:
        values, marks, bands = read_table(a.values, VALUE_COLS), read_table(a.marks, MARK_COLS), read_table(a.bands, BAND_COLS)
        result = judge(values, marks, bands)
    except (OSError, UnicodeDecodeError, TableError) as e:
        print(f"表が読めない: {e}", file=sys.stderr)
        return 2
    print(to_json(result) if a.json else to_text(result, "all" if a.full else "none" if a.summary else "some"))
    if a.verify:
        bad = verify(values, marks, bands, result)
        print("検算: " + ("5 つとも合う" if not bad else "合わない = " + " / ".join(bad)), file=sys.stderr if a.json else sys.stdout)
        if bad:
            return 4
    clean = result["区分"]["A"] == len(result["行"]) and not any(result["補助の印"].values()) and not any(result["別枠"].values())
    return 0 if clean else 3


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
