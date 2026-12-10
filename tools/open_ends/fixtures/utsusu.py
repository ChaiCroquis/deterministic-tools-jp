"""数表の JSON から、端の表(shutten/hashi.csv)を写す手伝い。道具の本体ではない(本体は JSON を読まない)。

写すのは端の欄だけ: valid_from / valid_to / known_from / known_to、selector のうち 2 要素の並び、
table のセルの端の欄(下限 / 上限 / w_from / w_to / 期間_from / 期間_to)。額や率は写さない。
端の字は JSON の値を字のまま(null は null の字、数は数の字)。値は 1 つも直さない。印かどうかは見ない(見るのは道具の側)。
印の登録表と読み方の登録表は人が書く。この手伝いは作らない。

使い方: python utsusu.py <数表の JSON>
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
KIKAN = (("valid_from", "下"), ("valid_to", "上"), ("known_from", "下"), ("known_to", "上"))
CELL = {"下限": ("下", "数"), "上限": ("上", "数"), "w_from": ("下", "数"), "w_to": ("上", "数"),
        "期間_from": ("下", "日付"), "期間_to": ("上", "日付")}
SELECTOR_JIKU = {"生年月日": "日付", "離職時年齢": "数", "算定基礎期間年": "数"}


def ji(v) -> str:
    return v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)


def main() -> int:
    r_path = Path(sys.argv[1])
    doc = json.loads(r_path.read_text(encoding="utf-8"))
    out = HERE / "shutten"
    out.mkdir(exist_ok=True)
    n = 0
    with (out / "hashi.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["行のid", "項目", "欄の名前", "向き", "端の字", "軸の種類", "出典"])
        for i, r in enumerate(doc["rows"]):
            rid, src = f"r{i:04d}", f"{r_path.name} rows[{i}]"
            for k, muki in KIKAN:
                w.writerow([rid, r["rule"], k, muki, ji(r[k]), "日付", f"{src}.{k}"])
                n += 1
            for k, v in (r.get("selector") or {}).items():
                if isinstance(v, list) and len(v) == 2:
                    for j, muki in enumerate("下上"):
                        w.writerow([rid, r["rule"], f"selector.{k}", muki, ji(v[j]), SELECTOR_JIKU[k], f"{src}.selector.{k}[{j}]"])
                        n += 1
            for c, cell in enumerate(r["payload"].get("cells") or []):
                for k, (muki, jiku) in CELL.items():
                    if k in cell:
                        w.writerow([f"{rid}.c{c:03d}", r["rule"], f"cells.{k}", muki, ji(cell[k]), jiku, f"{src}.payload.cells[{c}].{k}"])
                        n += 1
    print(f"hashi.csv: 端 {n} / 行 {len(doc['rows'])} / rule {len({r['rule'] for r in doc['rows']})} / generated {doc.get('generated')}")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
