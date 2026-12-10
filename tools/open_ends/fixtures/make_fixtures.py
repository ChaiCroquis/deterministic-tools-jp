"""合成の表(gousei / kowashita)を書く手伝い。架空の駐車場の料金表で、実在の料金・人・会社の情報は入っていない。

gousei: 印 3 種(文字列 OPEN / 日付の形 1900-01-01 と 9999-12-31 / 数 999 と 0)と null を混ぜた端 38 個。
kowashita: gousei に、別枠 6 つを 1 件以上ずつ足したもの。

使い方: python make_fixtures.py
"""
from __future__ import annotations

import csv
from pathlib import Path

HERE = Path(__file__).resolve().parent
H_HASHI = ["行のid", "項目", "欄の名前", "向き", "端の字", "軸の種類", "出典"]
H_SHIRUSHI = ["印のid", "印の字", "当てる欄", "当てる向き", "理由", "出典"]
H_YOMI = ["読み方のid", "使う印", "年の取り方", "始まりの月と日", "出典"]

# (行の id, 項目, 下の欄, 上の欄, 下の字, 上の字, 軸)
OBI = [
    ("p01", "月極料金", "tekiyou_from", "tekiyou_to", "2021-04-01", "2023-04-01", "日付"),
    ("p02", "月極料金", "tekiyou_from", "tekiyou_to", "2023-04-01", "2024-10-01", "日付"),
    ("p03", "月極料金", "tekiyou_from", "tekiyou_to", "2024-10-01", "9999-12-31", "日付"),
    ("p04", "月極料金", "tekiyou_from", "tekiyou_to", "1900-01-01", "2022-01-01", "日付"),
    ("p05", "月極料金", "tekiyou_from", "tekiyou_to", "1900-01-01", "9999-12-31", "日付"),
    ("p06", "月極料金", "tekiyou_from", "tekiyou_to", "2025-02-01", "OPEN", "日付"),
    ("p07", "月極料金", "tekiyou_from", "tekiyou_to", "2025-03-31", "未定", "日付"),
    ("t01", "時間料金", "帯.分", "帯.分", "0", "30", "数"),
    ("t02", "時間料金", "帯.分", "帯.分", "30", "60", "数"),
    ("t03", "時間料金", "帯.分", "帯.分", "60", "999", "数"),
    ("t04", "時間料金", "帯.分", "帯.分", "0", "999", "数"),
    ("t05", "時間料金", "帯.分", "帯.分", "120", "null", "数"),
    ("t06", "時間料金", "帯.分", "帯.分", "10", "上限なし", "数"),
    ("c01.c0", "車両の長さ", "cells.長さ_下", "cells.長さ_上", "null", "480", "数"),
    ("c01.c1", "車両の長さ", "cells.長さ_下", "cells.長さ_上", "480", "530", "数"),
    ("c01.c2", "車両の長さ", "cells.長さ_下", "cells.長さ_上", "530", "null", "数"),
    ("s01", "割引の対象", "selector.生年月日", "selector.生年月日", "1900-01-01", "1960-04-02", "日付"),
    ("s02", "割引の対象", "selector.生年月日", "selector.生年月日", "1960-04-02", "1961-04-01", "日付"),
    ("s03", "割引の対象", "selector.生年月日", "selector.生年月日", "1961-04-02", "9999-12-31", "日付"),
]

SHIRUSHI = [
    ("文字列のOPEN", "OPEN", "", "上", "終わりが決まっていない行に書く字だと合成の表で決めた", "合成の表の決まり 1"),
    ("遠い過去の日付", "1900-01-01", "", "下", "始まりが無い帯の下の端に置く字だと合成の表で決めた", "合成の表の決まり 2"),
    ("遠い未来の日付", "9999-12-31", "", "上", "終わりが無い帯の上の端に置く字だと合成の表で決めた", "合成の表の決まり 3"),
    ("大きい数の999", "999", "帯.分", "上", "上限が無い帯の上の端に置く数だと合成の表で決めた", "合成の表の決まり 4"),
    ("数の0", "0", "帯.分", "下", "下限が無い帯の下の端とも、0 分ちょうどとも読める。印として読む場合の登録", "合成の表の決まり 5"),
    ("分のnull", "null", "帯.分", "上", "上限の欄が null の帯", "合成の表の決まり 6"),
    ("長さ_下のnull", "null", "cells.長さ_下", "下", "下限の欄が null のセル", "合成の表の決まり 6"),
    ("長さ_上のnull", "null", "cells.長さ_上", "上", "上限の欄が null のセル", "合成の表の決まり 6"),
]
ZERO_NASHI = "文字列のOPEN;遠い過去の日付;遠い未来の日付;大きい数の999;分のnull;長さ_下のnull;長さ_上のnull"
YOMI = [
    ("暦_0は実際の端", ZERO_NASHI, "暦の年", "", "合成の表の読み 1"),
    ("暦_0も印", ZERO_NASHI + ";数の0", "暦の年", "", "合成の表の読み 2"),
    ("年度_0は実際の端", ZERO_NASHI, "始まりの月と日を指定した年度", "04-02", "合成の表の読み 3"),
    ("印を登録しない", "", "暦の年", "", "合成の表の読み 4(印を 1 つも使わない)"),
]


def hashi_rows() -> list[list[str]]:
    rows = []
    for n, (rid, koumoku, lo_ran, hi_ran, lo, hi, jiku) in enumerate(OBI, 1):
        rows.append([rid, koumoku, lo_ran, "下", lo, jiku, f"合成の料金表 {n} 行目 下の端"])
        rows.append([rid, koumoku, hi_ran, "上", hi, jiku, f"合成の料金表 {n} 行目 上の端"])
    return rows


def write(d: Path, name: str, header: list[str], rows: list) -> None:
    d.mkdir(exist_ok=True)
    with (d / name).open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


def main() -> None:
    g = HERE / "gousei"
    write(g, "hashi.csv", H_HASHI, hashi_rows())
    write(g, "shirushi.csv", H_SHIRUSHI, SHIRUSHI)
    write(g, "yomikata.csv", H_YOMI, YOMI)

    k = HERE / "kowashita"
    bad = [
        ["x01", "月極料金", "tekiyou_from", "下", "2026-01-01", "日付", ""],                       # 出典が空
        ["x02", "月極料金", "tekiyou_from", "左", "2026-01-01", "日付", "崩した行 2"],              # 向き
        ["x03", "月極料金", "tekiyou_from", "下", "09:00", "時刻", "崩した行 3"],                   # 軸
        ["x04", "月極料金", "tekiyou_to", "上", "なし", "日付", "崩した行 4"],                      # 2 つの印に当たる
        ["x05", "月極料金", "tekiyou_from", "下", "2026-02-01", "日付", "崩した行 5"],              # 同じ id・欄・向きが 2 回
        ["x05", "月極料金", "tekiyou_from", "下", "2026-03-01", "日付", "崩した行 6"],
    ]
    marks = SHIRUSHI + [
        ("なしの字_全部の欄", "なし", "", "上", "崩した登録(同じ字を 2 回登録した)", "崩した登録 1"),
        ("なしの字_適用の欄", "なし", "tekiyou_to", "上", "崩した登録(同じ字を 2 回登録した)", "崩した登録 2"),
        ("どこにも無い字", "ZZZ", "", "どちらも", "崩した登録(表に 1 回も出ない字)", "崩した登録 3"),
    ]
    write(k, "hashi.csv", H_HASHI, hashi_rows() + bad)
    write(k, "shirushi.csv", H_SHIRUSHI, marks)
    write(k, "yomikata.csv", H_YOMI, YOMI[:2])
    print("gousei 端", len(hashi_rows()), "/ kowashita 端", len(hashi_rows()) + len(bad))


if __name__ == "__main__":
    main()
