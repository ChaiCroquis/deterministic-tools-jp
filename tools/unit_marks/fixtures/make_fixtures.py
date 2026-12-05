"""unit_marks の置き場の表を書き出す(書くのはこのスクリプトだけで、道具は書かない)。

  python make_fixtures.py                       # gousei/(合成)と kowashita/(崩した表)を書く
  python make_fixtures.py --rules <rules_unified.json>   # 加えて shutten/atai.csv を、数表から欄の道つきで起こす

shutten/ の値の表は、項目の名前・値の字・単位の欄・セルの欄の名前を数表から字のまま写し、
定義の種別は、定義の側(unify.py の RuleDef の 4 つ目の引数)を読んで下の KIND に手で起こした。
数表のうち、文で書かれた行(formula)と、等級の番号・期間の端・式の字は値として起こしていない。
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
V = ["値のid", "項目の名前", "値の字", "単位の欄", "定義の種別", "値の在り所", "セルの欄の名前", "出典"]
M = ["在り所のid", "在り所の種類", "当てる字", "指す単位", "出典"]
B = ["帯のid", "下の端", "上の端", "端を含む", "出典"]

# ---- 合成(架空の項目名。どこの数でもない) ----
G_VALUES = [
    ["g01", "配送料_基本", "480", "円", "amount", "行の値", "", "合成の表 1 行目"],
    ["g02", "配送料_月額上限", "12000", "円", "amount", "行の値", "", "合成の表 2 行目"],
    ["g03", "会費_月額", "980", "円/月", "amount", "行の値", "", "合成の表 3 行目"],
    ["g04", "割引率_会員", "0.05", "", "rate", "行の値", "", "合成の表 4 行目"],
    ["g05", "割引率_会員", "0.08", "", "rate", "行の値", "", "合成の表 5 行目"],
    ["g06", "割引率_季節", "5", "", "rate", "行の値", "", "合成の表 6 行目"],
    ["g07", "加算率", "1.25", "", "rate", "行の値", "", "合成の表 7 行目"],
    ["g08", "値上げ率_pct", "3.5", "", "rate", "行の値", "", "合成の表 8 行目"],
    ["g09", "箱の入数", "24", "", "", "行の値", "", "合成の表 9 行目"],
    ["g10", "重さ", "1.2", "", "", "行の値", "", "合成の表 10 行目"],
    ["g11", "手数料表", "0.03", "", "table", "表のセル", "率", "合成の表 11 行目"],
    ["g12", "手数料表", "1000", "", "table", "表のセル", "下限", "合成の表 12 行目"],
    ["g13", "在庫日数", "14", "日", "amount", "行の値", "", "合成の表 13 行目"],
    ["g14", "送料_離島", "900", "円", "amount", "行の値", "", ""],
    ["g15", "保管料", "300", "円", "amount", "行の値", "", "合成の表 15 行目"],
    ["g15", "保管料", "320", "円", "amount", "行の値", "", "合成の表 16 行目"],
    ["g16", "梱包料", "1,200", "円", "amount", "行の値", "", "合成の表 17 行目"],
]
G_MARKS = [
    ["m1", "名前の語尾", "_pct", "%(100 に対する数)", "私が書いた読み"],
    ["m2", "名前の語", "率", "率(1 に対する数)", "私が書いた読み"],
    ["m3", "名前の語", "月額", "円/月", "私が書いた読み"],
    ["m4", "定義の種別", "rate", "率(1 に対する数)", "私が書いた読み"],
    ["m5", "セルの欄の名前", "率", "率(1 に対する数)", "私が書いた読み"],
    ["m6", "欄の色", "赤", "円", "私が書いた読み"],
    ["m7", "名前の語", "日額", "円/日", "私が書いた読み"],
    ["m8", "名前の語", "日額", "円", "私が書いた読み"],
    ["m9", "名前の語", "入数", "個", ""],
]
G_BANDS = [
    ["b1", "0", "1", "下", "私が決めた帯"],
    ["b2", "1", "2", "下", "私が決めた帯"],
    ["b3", "2", "", "下", "私が決めた帯"],
    ["b4", "5", "3", "下", "私が決めた帯"],
]
# ---- 崩した表(帯が重なる。登録の半分が別枠へ落ちる) ----
K_BANDS = [["b1", "0", "1", "両方", "私が決めた帯"], ["b2", "1", "2", "下", "私が決めた帯"], ["b3", "2", "", "下", "私が決めた帯"]]

# ---- 出典つきで起こした表(sharoushi-rules) ----
S_MARKS = [
    ["s1", "名前の語尾", "_pct", "%(100 に対する数)", "抽出の側が「％」の前の数をそのまま持つ欄の名前の語尾。指す単位は私が書いた読み"],
    ["s2", "名前の語", "率", "率(1 に対する数)", "抽出の側が「％」の前の数を 100 で割って持つ。指す単位は私が書いた読み"],
    ["s3", "名前の語", "月額", "円/月", "項目の名前の語。指す単位は私が書いた読み"],
    ["s4", "名前の語", "日額", "円/日", "項目の名前の語。指す単位は私が書いた読み"],
    ["s5", "定義の種別", "rate", "率(1 に対する数)", "定義の側の種別の字。指す単位は私が書いた読み"],
    ["s6", "セルの欄の名前", "率", "率(1 に対する数)", "表のセルの欄の名前。指す単位は私が書いた読み"],
    ["s7", "セルの欄の名前", "標準報酬月額", "円/月", "表のセルの欄の名前。指す単位は私が書いた読み"],
]
S_BANDS = [
    ["1未満", "0", "1", "下", "私が決めた帯"],
    ["1以上2未満", "1", "2", "下", "私が決めた帯"],
    ["2以上", "2", "", "下", "私が決めた帯"],
]
RATE = {"健保料率_協会けんぽ", "介護保険料率_協会けんぽ", "子ども子育て拠出金率", "子ども子育て支援金率", "厚年保険料率",
        "雇用保険料率_労働者", "雇用保険料率_事業主", "労災保険率", "消費税率_標準", "消費税率_軽減",
        "老齢厚生年金_定額部分_乗率", "年金額改定率_対前年度_pct"}
TABLE = {"標準報酬月額等級表_健保", "標準報酬月額等級表_厚年", "基本手当日額_計算式", "再評価率", "従前額保障_再評価率"}
CELL_COLS = ["率", "標準報酬月額", "下限", "上限", "w_from", "w_to"]


def write(path, cols, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(cols)
        w.writerows(rows)


def transcribe(rules_path):
    data = json.loads(Path(rules_path).read_text(encoding="utf-8"), parse_float=str, parse_int=str)
    out = []
    for i, r in enumerate(data["rows"]):
        p, rule = r["payload"], r["rule"]
        kind = "rate" if rule in RATE else "table" if rule in TABLE else "amount"
        if p["kind"] == "param":
            out.append([f"r{i:04d}", rule, p["value"], p.get("unit", ""), kind, "行の値", "", f"rows[{i}].payload.value"])
        elif p["kind"] == "table":
            for j, c in enumerate(p["cells"]):
                for col in CELL_COLS:
                    if isinstance(c.get(col), str):
                        out.append([f"r{i:04d}c{j:02d}_{col}", rule, c[col], "", kind, "表のセル", col, f"rows[{i}].payload.cells[{j}].{col}"])
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rules", help="rules_unified.json の道(渡したときだけ shutten/atai.csv を起こし直す)")
    a = ap.parse_args()
    write(HERE / "gousei" / "atai.csv", V, G_VALUES)
    write(HERE / "gousei" / "arika.csv", M, G_MARKS)
    write(HERE / "gousei" / "obi.csv", B, G_BANDS)
    write(HERE / "kowashita" / "atai.csv", V, G_VALUES[:13])
    write(HERE / "kowashita" / "arika.csv", M, G_MARKS[:5])
    write(HERE / "kowashita" / "obi.csv", B, K_BANDS)
    write(HERE / "shutten" / "arika.csv", M, S_MARKS)
    write(HERE / "shutten" / "obi.csv", B, S_BANDS)
    if a.rules:
        write(HERE / "shutten" / "atai.csv", V, transcribe(a.rules))


if __name__ == "__main__":
    main()
