"""数表の JSON から、A の表と B の表と当て方の登録表(shutten/)を写す手伝い。道具の本体ではない(本体は JSON を読まない)。

写すもの:
  A の表 = rule が「労災保険率」の行。鍵 = selector の 業種番号 / 名前 = meta.label_ja / 上の分類 = meta.category_ja /
           出典 = ファイル名と rows の番号。
  B の表 = rule が「雇用保険料率_労働者」の行のうち、selector の 事業の種類 が初めて出た行だけ(重ねずに 3 行)。
           鍵 = 事業の種類 / 名前 = meta.label_ja。
  当て方の登録表 = 字の手がかり 6 語を、名前の欄と上の分類の欄の両方に登録する(12 行)。対応の行は 0 本。
           語は B の名前の字を私が語に分けて読んだもの。対応の行は、手元の文書に対応の記載が無いので作らない。
値(料率)は 1 つも写さない。

使い方: python utsusu.py <数表の JSON>
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path
import json

HERE = Path(__file__).resolve().parent

GO = [("建設", "construction"), ("農業", "agriculture_forestry_fishery_sake"),
      ("林業", "agriculture_forestry_fishery_sake"), ("漁業", "agriculture_forestry_fishery_sake"),
      ("水産", "agriculture_forestry_fishery_sake"), ("清酒", "agriculture_forestry_fishery_sake")]


def main() -> int:
    src = Path(sys.argv[1])
    doc = json.loads(src.read_text(encoding="utf-8"))
    out = HERE / "shutten"
    out.mkdir(exist_ok=True)
    a, b, seen, b_row = [], [], set(), {}
    for i, r in enumerate(doc["rows"]):
        if r["rule"] == "労災保険率":
            a.append([f"r{i:04d}", r["selector"]["業種番号"], r["meta"]["label_ja"], r["meta"]["category_ja"],
                      f"{src.name} rows[{i}]"])
        if r["rule"] == "雇用保険料率_労働者":
            k = r["selector"]["事業の種類"]
            if k not in seen:
                seen.add(k)
                b.append([k, r["meta"]["label_ja"], f"{src.name} rows[{i}]"])
                b_row[k] = (i, r["meta"]["label_ja"])
    ate = []
    for go, bk in GO:
        i, label = b_row[bk]
        for ran in ("名前", "上の分類"):
            ate.append(["手がかり", "", go, bk, ran,
                        f"雇用の表の名前「{label}」を私が語に分けて読んだ(私の読み 2026-12-12)",
                        f"{src.name} rows[{i}] meta.label_ja"])
    with (out / "a.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["行のid", "鍵", "名前", "上の分類", "出典"])
        w.writerows(a)
    with (out / "b.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["鍵", "名前", "出典"])
        w.writerows(b)
    with (out / "ate.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["種類", "Aの鍵", "語", "Bの鍵", "当てる欄", "理由", "出典"])
        w.writerows(ate)
    print(f"写した行 A {len(a)} / B {len(b)} / 当て方 {len(ate)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
