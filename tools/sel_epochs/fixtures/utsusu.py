"""数表の JSON(rows[] に rule / valid_from / valid_to / selector が在る形)から、sel_epochs に渡す行だけを写す手伝い
(道具の本体ではない)。額や率(payload)・出典の URL・meta は写さない。行ごとに元の添字を `出典` に残す。

  python utsusu.py --unified rules_unified.json --out shutten/rows.json
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--unified", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    d = json.loads(Path(a.unified).read_text(encoding="utf-8"))
    gen = d.get("generated", "")
    rows = [{"rule": r["rule"], "valid_from": r["valid_from"], "valid_to": r["valid_to"], "selector": r["selector"],
             "出典": f"rules_unified.json(generated {gen})rows[{i}]"} for i, r in enumerate(d["rows"])]
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"写した元": f"rules_unified.json(generated {gen})", "rows": rows},
                              ensure_ascii=False, indent=0) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
