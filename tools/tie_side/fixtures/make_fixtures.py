"""合成の表(gousei/)と、わざと崩した表(kowashita/)を作り直す。金額も率も全て架空。

gousei   = 端数がちょうど半分で誤差の出ない行・下へずれる行・上へずれる行・半分でない行・割り切れない行を 1 つずつ以上
kowashita = 別枠の 6 つの理由に 1 件以上ずつ当たる行と登録
使い方: python make_fixtures.py
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

GOUSEI_ROWS = [
    ("G01", "30000", "0.0731", "2", "合成(架空の金額と率)", ""),
    ("G02", "90000", "0.0423", "2", "合成(架空の金額と率)", "合成の文書の例"),
    ("G03", "30000", "0.0333", "2", "合成(架空の金額と率)", ""),
    ("G04", "50000", "0.0333", "2", "合成(架空の金額と率)", ""),
    ("G05", "40000", "0.0731", "2", "合成(架空の金額と率)", ""),
    ("G06", "31000", "0.0731", "2", "合成(架空の金額と率)", ""),
    ("G07", "33000", "0.0333", "2", "合成(架空の金額と率)", ""),
    ("G08", "1000", "0.1", "3", "合成(割り切れない形)", ""),
    ("G09", "70000", "0.0731", "4", "合成(割る数が 2 でない形)", ""),
]
GOUSEI_ORDERS = [
    ("S1", "金額*率/割る数", "掛けてから割る順", "合成(私の決めごと)"),
    ("S2", "金額*(百分率/(割る数*100))", "百分率を先に割る順", "合成(私の決めごと)"),
]
RULES = [
    ("K1", "切り捨て", "ちょうど半分は切り捨てる(架空の規則)", "合成(私の決めごと)"),
    ("K2", "切り上げ", "ちょうど半分は切り上げる(架空の規則)", "合成(私の決めごと)"),
]
KOWASHITA_ROWS = [
    ("X01", "30000", "0.0731", "2", "合成", ""),
    ("X02", "３００００", "0.0731", "2", "合成(全角の数字)", ""),
    ("X03", "30,000", "0.0731", "2", "合成(桁区切り)", ""),
    ("X04", "30000", "7.31%", "2", "合成(記号つきの率)", ""),
    ("X05", "30000", "0.0731", "半分", "合成(割る数が字)", ""),
    ("X06", "30000", "0.0731", "2", "", ""),
    ("X07", "30000", "0.0731", "0", "合成(割る数が 0)", ""),
    ("X08", "50000", "0.0333", "2", "合成(同じ id の 1 行目)", ""),
    ("X08", "50000", "0.0333", "2", "合成(同じ id の 2 行目)", ""),
    ("X09", "-30000", "0.0731", "2", "合成(符号つき)", ""),
]
KOWASHITA_ORDERS = [
    ("S1", "金額*率/割る数", "掛けてから割る順", "合成(私の決めごと)"),
    ("S2", "金額*率/割る数+0.5", "一覧に無い形", "合成(私の決めごと)"),
    ("S3", "__import__('os').getcwd()", "式でない字", "合成(私の決めごと)"),
    ("S4", "金額/割る数*率", "出典を書かなかった順", ""),
    ("S5", "金額*(率/割る数)", "同じ id の 1 行目", "合成(私の決めごと)"),
    ("S5", "金額*(率/割る数)", "同じ id の 2 行目", "合成(私の決めごと)"),
]
KOWASHITA_RULES = [
    ("K1", "切り捨て", "ちょうど半分は切り捨てる(架空の規則)", "合成(私の決めごと)"),
    ("K2", "四捨五入", "2 つの値以外の字", "合成(私の決めごと)"),
    ("K3", "偶数へ", "2 つの値以外の字", "合成(私の決めごと)"),
    ("K4", "切り上げ", "出典を書かなかった規則", ""),
]


def write(path: Path, head: list, rows: list) -> None:
    path.parent.mkdir(exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(head)
        w.writerows(rows)


def main() -> int:
    rh, oh, uh = ["id", "金額", "率", "割る数", "出典", "例"], ["順", "式の形", "理由", "出典"], ["規則", "半分の扱い", "原文", "出典"]
    write(HERE / "gousei" / "rows.csv", rh, GOUSEI_ROWS)
    write(HERE / "gousei" / "orders.csv", oh, GOUSEI_ORDERS)
    write(HERE / "gousei" / "rules.csv", uh, RULES)
    write(HERE / "gousei" / "rows_mubou.csv", rh, [r for r in GOUSEI_ROWS if r[0] in ("G01", "G05")])
    write(HERE / "kowashita" / "rows.csv", rh, KOWASHITA_ROWS)
    write(HERE / "kowashita" / "orders.csv", oh, KOWASHITA_ORDERS)
    write(HERE / "kowashita" / "rules.csv", uh, KOWASHITA_RULES)
    write(HERE / "kowashita" / "rows_no_column.csv", ["id", "金額", "率"], [("X01", "30000", "0.0731")])
    print(f"gousei: 行 {len(GOUSEI_ROWS)} / 順 {len(GOUSEI_ORDERS)} / 規則 {len(RULES)}")
    print(f"kowashita: 行 {len(KOWASHITA_ROWS)} / 順 {len(KOWASHITA_ORDERS)} / 規則 {len(KOWASHITA_RULES)}")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
