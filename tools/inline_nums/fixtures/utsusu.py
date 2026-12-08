"""式の一覧の JSON と数表の JSON から、式の字の表(shutten/shiki.csv)を写す手伝い。道具の本体ではない(本体は JSON を読まない)。

写すのは 2 か所だけ。
  式の一覧の全部の式(置き場 = 式の一覧。式の字・出典の欄の字・入力の欄の字をそのまま写す。開始日と帯の端は空)
  数表の rule 1 つ(引数で渡す名前)の行の、cells の expr_py と expr_alt_min_py(置き場 = 行の式。
  帯の端には同じ行の cells の w_from と w_to を、空(null)を飛ばして ; でつないで写す)
式の字は 1 字も直さない。数は取り出さない(取り出すのは道具の側)。
関数の中の数の登録表(kansuu.csv)と対の登録表(tsui.csv)は人が書く。この手伝いは作らない。

使い方: python utsusu.py <式の一覧の JSON> <数表の JSON> <rule の名前>
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main() -> int:
    f_path, r_path, rule = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
    formulas = json.loads(f_path.read_text(encoding="utf-8"))
    doc = json.loads(r_path.read_text(encoding="utf-8"))
    rows = []
    for name, f in formulas.items():
        rows.append([name, "式の一覧", name, "", "", f["expr"], "", f["source"],
                     json.dumps(f["inputs"], ensure_ascii=False), f"{f_path.name} {name}.expr"])
    n_row = 0
    for i, r in enumerate(doc["rows"]):
        if r["rule"] != rule:
            continue
        n_row += 1
        cells = r["payload"]["cells"]
        ends = ";".join(str(c[k]) for c in cells for k in ("w_from", "w_to") if c[k] is not None)
        age = (r.get("meta") or {}).get("age_label", "")
        for j, c in enumerate(cells):
            for key in ("expr_py", "expr_alt_min_py"):
                if c.get(key):
                    rows.append([f"{rule} {r['valid_from']} {age} cells[{j}].{key}", "行の式", rule, r["valid_from"], age,
                                 c[key], ends, r["source"], "", f"{r_path.name} rows[{i}].payload.cells[{j}].{key}"])
    out = HERE / "shutten"
    out.mkdir(exist_ok=True)
    with (out / "shiki.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["式のid", "置き場", "持ち主", "開始日", "絞り込み", "式の字", "帯の端", "持ち主の出典", "入力の字", "出典"])
        w.writerows(rows)
    print(f"shiki.csv: {len(rows)} 行(式の一覧 {len(formulas)} / 行の式 {len(rows) - len(formulas)}、rule の行 {n_row})"
          f" / 数表 {len(doc['rows'])} 行 {len({r['rule'] for r in doc['rows']})} rule / generated {doc.get('generated')}")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
