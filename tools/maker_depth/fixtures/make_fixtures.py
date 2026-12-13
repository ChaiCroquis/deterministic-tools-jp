"""合成の 4 表を書く手伝い(道具の本体ではない)。架空の店の料金表の作り手を想定した表で、実在のデータは入っていない。

  gousei/    区分 5 つと補助の印 4 つがどれも出る並び
  kowashita/ gousei に別枠 6 つを 1 件以上ずつ足したもの
"""
from __future__ import annotations

import csv
from pathlib import Path

HERE = Path(__file__).resolve().parent
H_GYOU = ["rule", "行の数", "作り手の字", "出典"]
H_DAICHOU = ["記録の名前", "作り手の字", "出典"]
H_ICHIRAN = ["置き場", "パス", "出典"]
H_TOUROKU = ["字", "種類", "置き場", "パス", "理由", "出典"]

S = "合成"
GYOU = [
    ["料金表_a", "10", "make_price.py", S],
    ["料金表_b", "5", "make_price.py", S],
    ["割引表", "6", "make_price.py", S],
    ["割引表", "3", "人の手で写した", S],
    ["単位表", "1", "shared.py", S],
    ["送料表", "7", "tools/fetch-ship.py", S],
    ["税率", "3", "Webページから手入力", S],
    ["祝日表", "4", "", S],
    ["区分表", "2", "tools/fetch-area.py(注記あり)", S],
    ["旧表", "2", "old_maker.py", S],
    ["地域表", "3", "tools/gone.py", S],
]
DAICHOU = [
    ["ship", "tools/fetch-ship.py", S],
    ["tax", "Webページから手入力", S],
    ["holiday_cal", "", S],
    ["area", "tools/fetch-area.py(注記あり)", S],
    ["region", "tools/gone.py", S],
    ["holiday", "tools/fetch-holiday.py", S],
]
ICHIRAN = [
    ["手元", "make_price.py", S],
    ["手元", "shared.py", S],
    ["上流", "shared.py", S],
    ["上流", "tools/fetch-ship.py", S],
    ["上流", "tools/fetch-area.py", S],
    ["上流", "tools/fetch-holiday.py", S],
]
TOUROKU = [
    ["make_price.py", "ファイル", "手元", "make_price.py", "字がそのまま手元のファイル名", S],
    ["shared.py", "ファイル", "手元", "shared.py", "字がそのまま手元のファイル名", S],
    ["tools/fetch-ship.py", "ファイル", "上流", "tools/fetch-ship.py", "字がそのまま上流のパス", S],
    ["Webページから手入力", "手入力", "", "", "字に手入力と書いてある", S],
    ["人の手で写した", "手入力", "", "", "字に手で写したと書いてある", S],
    ["tools/gone.py", "ファイル", "上流", "tools/gone.py", "字がそのまま上流のパス", S],
]

KOWASHI_GYOU = [
    ["余り表", "1", "make_price.py", ""],
    ["料金表_c", "2", "make_price.py", S],
    ["料金表_c", "2", "make_price.py", S],
    ["端数表", "三", "make_price.py", S],
]
KOWASHI_DAICHOU = [["nosrc", "tools/nosrc.py", ""]]
KOWASHI_ICHIRAN = [["手元", "dup_path.py", S], ["手元", "dup_path.py", S], ["手元", "nosrc_file.py", ""]]
KOWASHI_TOUROKU = [
    ["dup.py", "ファイル", "手元", "dup.py", "同じ字を 2 行", S],
    ["dup.py", "手入力", "", "", "同じ字を 2 行", S],
    ["auto.txt", "自動", "", "", "3 値の外", S],
    ["nosrc.txt", "手入力", "", "", "出典が空", ""],
]


def write(path: Path, header: list[str], rows: list[list[str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


def main() -> None:
    for name, extra in (("gousei", False), ("kowashita", True)):
        d = HERE / name
        write(d / "gyou.csv", H_GYOU, GYOU + (KOWASHI_GYOU if extra else []))
        write(d / "daichou.csv", H_DAICHOU, DAICHOU + (KOWASHI_DAICHOU if extra else []))
        write(d / "ichiran.csv", H_ICHIRAN, ICHIRAN + (KOWASHI_ICHIRAN if extra else []))
        write(d / "touroku.csv", H_TOUROKU, TOUROKU + (KOWASHI_TOUROKU if extra else []))


if __name__ == "__main__":
    main()
