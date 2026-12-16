"""数表の JSON(rows[] の selector に [下の端, 上の端] の 2 つ組が在る形)から、sel_cells の行の表を写す手伝い(道具の本体ではない)。
selector に 2 つ組を 1 つ以上持つ行だけを写す。端の字は JSON の値を字にしただけ(読み替えない)。行の id は rows の添字。
軸の登録表は人が書く。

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
        w.writerow(["行の id", "項目", "有効期間の始まり", "有効期間の終わり", "範囲でない欄", "範囲の欄", "出典"])
        for i, r in enumerate(d["rows"]):
            sel = r.get("selector") or {}
            hani = {k: v for k, v in sel.items() if isinstance(v, list) and len(v) == 2}
            if not hani:
                continue
            nr = {k: v for k, v in sel.items() if k not in hani}
            w.writerow([f"r{i:04d}", r["rule"], r["valid_from"], r["valid_to"],
                        "|".join(f"{k}={v}" for k, v in sorted(nr.items())),
                        "|".join(f"{k}={v[0]}..{v[1]}" for k, v in sorted(hani.items())),
                        f"rules_unified.json(generated {gen})rows[{i}].selector"])


if __name__ == "__main__":
    main()
