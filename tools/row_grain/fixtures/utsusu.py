"""数表の JSON から、行の表(shutten/gyou.csv)を写す手伝い。道具の本体ではない(本体は JSON を読まない)。

行 1 本を 1 行にする。写すのは、行の id(r + 並びの番号)、項目(rule の字)、種別(payload.kind の字)、
中身(payload を JSON の字のまま)、出典(ファイル名 + rows[番号].payload)。値は 1 つも直さない。数えない(数えるのは道具の側)。
数え方の登録表(kazoekata.csv)は人が書く。この手伝いは作らない。

使い方: python utsusu.py <数表の JSON>
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main() -> int:
    r_path = Path(sys.argv[1])
    doc = json.loads(r_path.read_text(encoding="utf-8"))
    out = HERE / "shutten"
    out.mkdir(exist_ok=True)
    with (out / "gyou.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["行のid", "項目", "種別", "中身", "出典"])
        for i, r in enumerate(doc["rows"]):
            w.writerow([f"r{i:04d}", r["rule"], r["payload"]["kind"], json.dumps(r["payload"], ensure_ascii=False),
                        f"{r_path.name} rows[{i}].payload"])
    print(f"gyou.csv: {len(doc['rows'])} 行 / {len({r['rule'] for r in doc['rows']})} rule / generated {doc.get('generated')}")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
