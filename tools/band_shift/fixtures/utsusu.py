"""数表の JSON から、帯の表(shutten/bands.csv)を写す手伝い。道具の本体ではない(本体は JSON を読まない)。

写すのは payload.kind が table の rule のうち、値の軸で引く表(cells に w_from か 等級 の欄が在るもの)の cells だけ。
期間の日付で引く表(cells に 期間_from が在るもの)は写さず、行数だけを数えて出す(道具は日付を読まない)。版の id には行の valid_from の字をそのまま使う
(道具は版の id を日付として読まない)。端の数は 1 つも直さない。空の端(null)は空のまま写し、隣の帯から埋めない。
対の登録表(pairs.csv)と読み方の登録表(readings.csv)は人が書く。この手伝いは作らない。

使い方: python utsusu.py <rules_unified.json のパス>
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def cell(v) -> str:
    return "" if v is None else str(v)


def main() -> int:
    src = Path(sys.argv[1])
    doc = json.loads(src.read_text(encoding="utf-8"))
    out = HERE / "shutten"
    out.mkdir(exist_ok=True)
    rows, skipped = [], {}
    for i, r in enumerate(doc["rows"]):
        p = r.get("payload")
        if not isinstance(p, dict) or p.get("kind") != "table":
            continue
        if not p["cells"] or not ("w_from" in p["cells"][0] or "等級" in p["cells"][0]):
            skipped[r["rule"]] = skipped.get(r["rule"], 0) + 1
            continue
        age = (r.get("meta") or {}).get("age_label")
        target = f"{r['rule']} {age}" if age else r["rule"]
        for j, c in enumerate(p["cells"]):
            where = f"{src.name} rows[{i}].payload.cells[{j}]"
            if "w_from" in c:       # 等号の欄を持つ表
                lo_eq = "以上" if c["w_from_inclusive"] else "超"
                hi_eq = "" if c["w_to"] is None else ("以下" if c["w_to_inclusive"] else "未満")
                ret = c["expr"] + (f" / いずれか低い方 {c['expr_alt_min']}" if c.get("expr_alt_min") else "")
                rows.append([r["valid_from"], target, str(j + 1), cell(c["w_from"]), lo_eq, cell(c["w_to"]), hi_eq, ret, where])
            else:                   # 下限 / 上限 だけの表(等号の欄は無い)
                ret = f"等級 {c['等級']} / 標準報酬月額 {c['標準報酬月額']}"
                rows.append([r["valid_from"], target, str(c["等級"]), cell(c["下限"]), "", cell(c["上限"]), "", ret, where])
    with (out / "bands.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["版", "対象", "帯", "下端", "下端の等号", "上端", "上端の等号", "返すもの", "出典"])
        w.writerows(rows)
    print(f"bands.csv: {len(rows)} 行 / 版と対象の組 {len({(r[0], r[1]) for r in rows})} / generated {doc.get('generated')}")
    print(f"写さなかった表(値の軸で引かない): {skipped}")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
