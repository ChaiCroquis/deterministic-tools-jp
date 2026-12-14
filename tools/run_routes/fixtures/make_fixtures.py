"""合成の表を書く手伝い(道具の本体ではない)。架空の店の料金表に行を足した 7 回。

gousei/   区分 6 つと補助の印 4 つがどれも出る並び(回 5 は読み方で区分が (E) と (C) に分かれる)
kowashita/ 同じ表に、別枠 6 つを 1 件以上ずつ足したもの

  python make_fixtures.py
"""
from __future__ import annotations

import csv
from pathlib import Path

HERE = Path(__file__).resolve().parent
G = "合成"

DAICHOU = [
    ["1", "ok", "10", "0", "0", "2", G], ["2", "ok", "7", "0", "0", "7", G], ["3", "ok", "6", "0", "0", "1", G],
    ["4", "ok", "4", "1", "0", "4", G], ["5", "ok", "9", "0", "2", "3", G], ["6", "failed", "", "", "", "", G],
    ["7", "ok", "0", "0", "0", "0", G],
]
TSUKURITE = [
    ["料金_基本", "6", "make_a.py", G], ["料金_割増", "4", "make_a.py", G], ["送料", "7", "make_b.py", G],
    ["包装", "8", "手入力", G], ["保証", "3", "make_d.py", G], ["地域", "5", "", G], ["予備", "2", "make_z.py", G],
]
BUNSHO = [
    ["memo.md", "3", "基本と割増", "10", "-", G], ["memo.md", "4", "送料", "5", "-", G],
    ["memo.md", "5", "包装", "8", "-", G], ["memo.md", "6", "保証", "4", "-", G],
    ["memo.md", "7", "地域(注を入れない)", "6", "注なし", G], ["memo.md", "7", "地域(注を入れる)", "5", "注あり", G],
    ["memo.md", "9", "使っていない行", "11", "-", G],
]
TSUNAGI = [
    ["1", "作り手", "make_a.py", G], ["1", "文書", "memo.md:3", G],
    ["2", "作り手", "make_b.py", G], ["2", "文書", "memo.md:4", G],
    ["3", "作り手", "手入力", G], ["3", "文書", "memo.md:5", G],
    ["4", "作り手", "make_d.py", G], ["4", "文書", "memo.md:6", G],
    ["5", "作り手", "", G], ["5", "文書", "memo.md:7", G],
    ["6", "作り手", "make_z.py", G],
]
MIHON = [
    ["1", "増えた", "料金_基本|a", G], ["1", "増えた", "料金_割増|a", G],
    ["2", "増えた", "送料|a", G], ["2", "増えた", "送料|b", G], ["2", "増えた", "送料|消えた", G],
    ["2", "増えた", "包装|a", G], ["2", "増えた", "送料|c", G], ["2", "増えた", "送料|d", G], ["2", "替わった", "送料|e", G],
    ["4", "増えた", "保証|a", G], ["4", "増えた", "保証|b", G], ["4", "替わった", "保証|c", G], ["4", "増えた", "保証|d", G],
    ["5", "増えた", "地域|a", G], ["5", "替わった", "地域|b", G], ["5", "替わった", "地域|c", G],
]
IMA = [
    ["料金_基本|a", "make_a.py", G], ["料金_割増|a", "make_a.py", G], ["送料|a", "make_b.py", G], ["送料|b", "make_b.py", G],
    ["包装|a", "手入力", G], ["送料|c", "make_b.py", G], ["送料|d", "make_b.py", G], ["保証|a", "make_d.py", G],
    ["保証|b", "make_d.py", G], ["保証|d", "make_d.py", G], ["地域|a", "", G],
]
# 壊した表に足す行(別枠 6 つ)
K_DAICHOU = [["7", "ok", "1", "0", "0", "0", G]]                      # id の重複(回 7 が 2 行)
K_TSUKURITE = [["棚", "3", "make_f.py", G], ["棚札", "2.5", "make_g.py", G]]  # 数の欄が整数でない
K_BUNSHO = [["memo.md", "8", "各 4", "各 4", "-", G]]                 # 数の欄が整数でない
K_TSUNAGI = [
    ["2", "作り手", "make_y.py", G],          # 作り手の表に無い字
    ["2", "文書", "memo.md:99", G],           # 文書の数の表に無い行
    ["2", "作り手", "make_f.py", G], ["4", "作り手", "make_f.py", G],  # 同じ作り手を 2 つの回に
    ["3", "文書", "memo.md:9", ""],           # 出典の欄が空
]


def write(path: Path, header: list[str], rows: list[list[str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


def main() -> None:
    H = {"daichou": ["回", "状態", "増えた数", "減った数", "中身が替わった数", "見本の本数", "出典"],
         "tsukurite": ["rule", "行の数", "作り手の字", "出典"],
         "bunsho": ["ファイル", "行番号", "項目", "書いた数", "読み方", "出典"],
         "tsunagi": ["回", "種類", "対象", "出典"], "mihon": ["回", "種類", "キー", "出典"],
         "ima": ["キー", "作り手の字", "出典"]}
    base = {"daichou": DAICHOU, "tsukurite": TSUKURITE, "bunsho": BUNSHO, "tsunagi": TSUNAGI, "mihon": MIHON, "ima": IMA}
    extra = {"daichou": K_DAICHOU, "tsukurite": K_TSUKURITE, "bunsho": K_BUNSHO, "tsunagi": K_TSUNAGI}
    for name, rows in base.items():
        write(HERE / "gousei" / f"{name}.csv", H[name], rows)
        write(HERE / "kowashita" / f"{name}.csv", H[name], rows + extra.get(name, []))


if __name__ == "__main__":
    main()
