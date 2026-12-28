"""数表の JSON(rows[] に rule / meta.watch_url / source_url が在る形)から、watch_axis に渡す行だけを写す手伝い
(道具の本体ではない)。額や率(payload)・selector・期間・meta のほかのキーは写さない。行ごとに元の添字を `出典` に残す。
meta に watch_url のキーが無い行は、キーの無いまま写す(null と区別するため)。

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
    rows = []
    for i, r in enumerate(d["rows"]):
        m = r.get("meta") or {}
        meta = {"watch_url": m["watch_url"]} if "watch_url" in m else {}
        rows.append({"rule": r["rule"], "meta": meta, "source_url": r.get("source_url"),
                     "出典": f"rules_unified.json(generated {gen})rows[{i}]"})
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"写した元": f"rules_unified.json(generated {gen})", "rows": rows},
                              ensure_ascii=False, indent=0) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
