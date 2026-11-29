"""料額の表の JSON から、行の表 3 本(ryougaku/rows_kenpo.csv / rows_kaigo.csv / rows_kounen.csv)を写す手伝い。
道具の本体ではない(本体は JSON を読まない)。

写すのは 年度 / 支部 / 等級 / 標準報酬月額 / 料率 だけ。料率は JSON に書かれた字のまま写す
(parse_float=str で読むので、浮動小数点を 1 度も通らない)。割る数は折半の 2 を置く(私の決めごと)。
  健保        年度 × 支部 × 等級(健保料率)
  介護を含む  年度 × 支部 × 等級(介護込み料率)
  厚年        年度 × 厚年の等級が在る等級(厚年料率。年度の中で全支部が同じ字であることを確かめてから 1 本にする)
`--example 月額,率` で指した金額と率の行に、文書の例の印を付ける。

使い方: python utsusu.py <extracted.json のパス> --example 58000,0.0985 --example-source "STATUS_2026-09-20.md L43"
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
COLS = ["id", "金額", "率", "割る数", "出典", "例"]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("--example", default="")
    ap.add_argument("--example-source", default="")
    a = ap.parse_args()
    name = Path(a.src).name
    doc = json.loads(Path(a.src).read_text(encoding="utf-8"), parse_float=str)
    ex = tuple(a.example.split(",")) if a.example else None
    out = HERE / "ryougaku"
    out.mkdir(exist_ok=True)
    tables = {"kenpo": [], "kaigo": [], "kounen": []}
    for fi, f in enumerate(doc["files"]):
        y = f"R{f['reiwa']}"
        grades = f["grades"]
        kounen = {p["厚年料率"] for p in f["prefectures"].values()}
        assert len(kounen) == 1, "厚年料率が年度の中で 1 つの字でない"
        for pref, p in f["prefectures"].items():
            for g in grades:
                m = str(g["標準報酬月額"])
                for key, col in (("kenpo", "健保料率"), ("kaigo", "介護込み料率")):
                    mark = a.example_source if ex == (m, p[col]) else ""
                    tables[key].append([f"{y}/{pref}/{g['等級']:02d}", m, p[col], "2",
                                        f"{name} files[{fi}].prefectures.{pref}.{col} × grades[{g['等級'] - 1}].標準報酬月額", mark])
        for g in grades:
            if g["厚年等級"] is None:
                continue
            tables["kounen"].append([f"{y}/厚年/{g['厚年等級']:02d}", str(g["標準報酬月額"]), next(iter(kounen)), "2",
                                     f"{name} files[{fi}] 厚年料率(全支部が同じ字)× grades[{g['等級'] - 1}].標準報酬月額", ""])
    for key, rows in tables.items():
        with (out / f"rows_{key}.csv").open("w", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh, lineterminator="\n")
            w.writerow(COLS)
            w.writerows(sorted(rows))
        print(f"rows_{key}.csv: {len(rows)} 行(例の印 {sum(1 for r in rows if r[5])})")
    print(f"年度 {len(doc['files'])} / 支部 {[len(f['prefectures']) for f in doc['files']]} / 等級 {[len(f['grades']) for f in doc['files']]}")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
