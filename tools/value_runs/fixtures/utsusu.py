"""数表の JSON から、行の表(shutten/gyou.csv)を写す手伝い。道具の本体ではない(本体は JSON を読まない)。

写すもの: 行の id(rows の番号)/ 項目 = rule / 連なりの鍵 = selector を鍵の順をそろえた JSON の字 + "|" + priority の字 /
開始日 = valid_from / 終了日 = valid_to(INF も字のまま)/ 回の id = meta.fiscal_year(在る行だけ)/ 出典 = ファイル名と rows の番号。
比べる候補の欄は 2 つ: 欄:payload = payload を鍵の順をそろえた JSON の字 / 欄:source = source の字のまま。
値は 1 つも直さない。数として読まない。比べ方の登録表と回の登録表は人が書く。この手伝いは作らない。

使い方: python utsusu.py <数表の JSON>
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
    with (out / "gyou.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["行のid", "項目", "連なりの鍵", "開始日", "終了日", "回のid", "出典", "欄:payload", "欄:source"])
        for i, r in enumerate(doc["rows"]):
            key = json.dumps(r["selector"], ensure_ascii=False, sort_keys=True) + "|" + str(r["priority"])
            kai = r.get("meta", {}).get("fiscal_year", "")
            w.writerow([f"r{i:04d}", r["rule"], key, r["valid_from"], r["valid_to"], str(kai), f"{src.name} rows[{i}]",
                        json.dumps(r["payload"], ensure_ascii=False, sort_keys=True), r["source"]])
    print(f"写した行 {len(doc['rows'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
