"""合成の表(gousei)と、崩した表(kowashita)を書く。架空の配送料の表で、実在の料金ではない。

使い方: python make_fixtures.py
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
H_GYOU = ["行のid", "項目", "種別", "中身", "出典"]
H_KAZOEKATA = ["数え方のid", "形", "配列の欄", "理由", "出典"]


def j(v) -> str:
    return json.dumps(v, ensure_ascii=False)


def gousei() -> tuple[list[list[str]], list[list[str]]]:
    g: list[list[str]] = []
    for n, yen in enumerate([800, 950, 1100, 1300], 1):                       # 値 1 つの行
        g.append([f"k{n}", "基本料金", "param", j({"kind": "param", "value": yen, "unit": "円"}), f"架空の料金表 {n} 行目"])
    obi1 = [{"上限kg": 2, "料金": 900}, {"上限kg": 5, "料金": 1200}, {"上限kg": 10, "料金": 1600}]
    obi2 = obi1 + [{"上限kg": None, "料金": 2400}]
    g.append(["o1", "重量帯表", "table", j({"kind": "table", "key": "重さ", "cells": obi1}), "架空の重量帯表 旧版"])  # 配列を持つ行
    g.append(["o2", "重量帯表", "table", j({"kind": "table", "key": "重さ", "cells": obi2}), "架空の重量帯表 新版"])
    for n, (zen, hon, te) in enumerate([("0.1", "0.08", "0.02"), ("0.12", "0.1", "0.02")], 1):   # 内訳を持つ行(小数は字のまま置く)
        nakami = '{"kind": "param", "value": %s, "breakdown": {"本体": %s, "手数料": %s}}' % (zen, hon, te)
        g.append([f"u{n}", "離島加算", "param", nakami, f"架空の加算表 {n} 行目"])
    g.append(["h1", "端数の決まり", "formula", j({"kind": "formula", "id": "kirisute", "text": "10 円未満は切り捨て"}),
              "架空の決まり 注記"])                                              # 数を持たない行(字の中の 10 は数えない)
    g.append(["f1", "冷蔵の扱い", "param", j({"kind": "param", "value": True}), "架空の料金表 注記"])   # 真偽の値だけの行
    for n, yen in enumerate([0, 100, 100, 200, 300, 500], 1):
        g.append([f"c{n}", "地域別料金", "param", j({"kind": "param", "value": yen}), f"架空の地域表 {n} 行目"])
    k = [["行の数", "行を 1 と数える", "", "表の大きさを行の数で言ってきたので、まず同じ数え方を置く", "私が決めた数え方"],
         ["引ける単位の数", "指定した配列の要素を数え、配列が無い行は 1 と数える", "cells", "帯 1 つを引ける単位 1 つと読む", "私が決めた数え方"],
         ["中に書かれた数の個数", "中身の整数と小数を数える(真偽の値・文字列・null は数えない)", "", "字として在る数を数える", "私が決めた数え方"],
         ["葉の数", "中身の葉をすべて数える", "", "種別の字や名前の字も含めて数える", "私が決めた数え方"]]
    return g, k


def kaku(d: Path, g: list[list[str]], k: list[list[str]]) -> None:
    d.mkdir(exist_ok=True)
    for name, head, rows in (("gyou.csv", H_GYOU, g), ("kazoekata.csv", H_KAZOEKATA, k)):
        with (d / name).open("w", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh, lineterminator="\n")
            w.writerow(head)
            w.writerows(rows)


def main() -> None:
    g, k = gousei()
    kaku(HERE / "gousei", g, k)
    g2 = g + [["x1", "基本料金", "param", j({"kind": "param", "value": 700}), ""],                     # 出典が空
              ["x2", "基本料金", "param", '{"kind": "param", "value": 70', "架空の料金表 欠けた行"],     # JSON として読めない
              ["x3", "地域別料金", "param", j({"kind": "param", "value": 1}), "架空の地域表 写し 1"],    # 同じ id が 2 行
              ["x3", "地域別料金", "param", j({"kind": "param", "value": 2}), "架空の地域表 写し 2"],
              ["x4", "重量帯表", "table", j({"kind": "table", "key": "重さ", "cells": "別紙のとおり"}), "架空の重量帯表 予告"]]  # 配列でない
    k2 = k + [["字の中の数", "文字列の中の数を数える", "", "注記の字の中の数も数えたい", "私が決めた数え方"],     # 一覧に無い形
              ["帯の数", "指定した配列の要素を数え、配列が無い行は 1 と数える", "", "欄の名前を書き忘れた", "私が決めた数え方"],  # 欄の名前が空
              ["出典なし", "行を 1 と数える", "", "出典を書き忘れた", ""]]                                # 出典が空
    kaku(HERE / "kowashita", g2, k2)


if __name__ == "__main__":
    main()
