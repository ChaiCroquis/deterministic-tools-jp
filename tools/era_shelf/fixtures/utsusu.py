"""数表の JSON から、行の表(shutten/rows.csv)を写す手伝い。道具の本体ではない(本体は JSON を読まない)。

写すのは rows[i] の 3 つだけ: rule の名前(行の id に使う)/ source(出典の欄の字のまま)/ valid_from(開始日)。
額・率・地域・条件は写さない。source の字は 1 字も直さない(全角の数字も、括弧も、そのまま)。

使い方: python utsusu.py <rules_unified.json のパス>
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main() -> int:
    src = Path(sys.argv[1])
    doc = json.loads(src.read_text(encoding="utf-8"))
    out = HERE / "shutten"
    out.mkdir(exist_ok=True)
    rows = [[f"{i:04d}:{r['rule']}", r["source"], r["valid_from"],
             f"{src.name} rows[{i}].source / rows[{i}].valid_from"] for i, r in enumerate(doc["rows"])]
    with (out / "rows.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["id", "文字列", "日付", "出典"])
        w.writerows(rows)
    print(f"rows.csv: {len(rows)} 行 / 文字列 {len({r[1] for r in rows})} 通り / generated {doc.get('generated')}")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
