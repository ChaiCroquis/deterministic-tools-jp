"""手元の実行記録から、道具が読む 3 つの欄(時刻の字・状態・指紋)だけを写す手伝い(道具の本体ではない)。

ほかの欄(差分の見本・エラーの字)は写さない。エラーの字には手元のパスが入ることがあるからだ。

  python utsusu.py <実行記録.jsonl> <写し先.jsonl>
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

KEYS = ("run_at", "status", "sha256")

if __name__ == "__main__":
    src, dst = Path(sys.argv[1]), Path(sys.argv[2])
    out = []
    for line in src.read_text(encoding="utf-8").splitlines():
        if line.strip():
            o = json.loads(line)
            out.append(json.dumps({k: o.get(k) for k in KEYS}, ensure_ascii=False))
    dst.write_text("\n".join(out) + "\n", encoding="utf-8")
    print(dst.name, len(out), "行")
