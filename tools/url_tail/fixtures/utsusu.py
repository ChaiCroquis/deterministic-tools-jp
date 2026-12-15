"""数表の JSON(rows[] に source と source_url が在る形)から、url_tail の行の表を写す手伝い(道具の本体ではない)。
字は JSON の字のまま写す(source_url が null なら空)。行の id は rows の添字。拡張子の登録表は人が書く。

  python utsusu.py --unified rules_unified.json --out shutten/gyou.csv
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--unified", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    d = json.loads(Path(a.unified).read_text(encoding="utf-8"))
    gen = d.get("generated", "")
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["行の id", "項目", "説明の字", "URL の字", "出典"])
        for i, r in enumerate(d["rows"]):
            w.writerow([f"r{i:04d}", r["rule"], r.get("source") or "", r.get("source_url") or "",
                        f"rules_unified.json(generated {gen})rows[{i}]"])


if __name__ == "__main__":
    main()
