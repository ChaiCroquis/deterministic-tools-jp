"""合成 fixture を作り直す。架空のソース 4 本と、例外の階層の登録表・文書の記載の表。

実在の記録は入っていない。ソースは字として読むだけなので、走らせれば必ず落ちる行(1 / 0)を
わざと先頭に入れてある(読むだけであることの確かめ)。構文の壊れたソースは BROKEN の字で、試験がメモリ上で渡す。
使い方: python fixtures/make_fixtures.py
"""
from __future__ import annotations

import csv
from pathlib import Path

HERE = Path(__file__).resolve().parent

SRC = {
    "iriguchi.py": '''1 / 0  # 字として読むだけ
import sys


def main(argv):
    try:
        if not argv:
            raise KeyError("入力不足: 引数が無い")
        yomu(argv[0])
        return 0
    except (LookupError, KeyError) as e:
        print({"error": str(e), "code": "not_found"}); return 2
    except ValueError as e:
        print({"error": str(e), "code": "conflict"}); return 3


def yomu(s):
    if s == "x":
        raise json.JSONDecodeError("字が読めない", s, 0)
    return s


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
''',
    "kazu.py": '''1 / 0  # 字として読むだけ


def hiku(table, k):
    for row in table:
        if row[0] == k:
            return row[1]
    raise LookupError(f"{k} は表に無い")


def retsu(row, i):
    if i >= len(row):
        raise IndexError("列が足りない")
    return row[i]


def kisoku(rows):
    if len(rows) != len(set(rows)):
        raise ValueError(f"同じ行が {len(rows)} 行で競合")


def wari(a, b):
    if b == 0:
        raise ZeroDivisionError("0 で割る")
    return a / b


def nazo():
    raise HenNaError("登録に無い名前")


def saisou():
    try:
        wari(1, 0)
    except ZeroDivisionError as e:
        raise e
    except:
        raise


def test_hiku():
    raise AssertionError("試験の中")
''',
    "sonota.py": '''1 / 0  # 字として読むだけ


def kaku_file(p):
    try:
        if not p:
            raise FileNotFoundError(p)
        return 0
    except OSError:
        return 4
    except KurouError:
        return 5
''',
}

# 構文の壊れたファイルは、公開の検査(import の読み取り)を止めないよう .py としてディスクに置かない。
# tests/test_exit_route.py が同じ字(BROKEN)をメモリ上の kowareta.py として渡す。
BROKEN = '''def f(:
    raise ValueError("ここまで読めない")
'''

HIER = [
    ("BaseException", ""), ("SystemExit", "BaseException"), ("Exception", "BaseException"),
    ("LookupError", "Exception"), ("KeyError", "LookupError"), ("IndexError", "LookupError"),
    ("ValueError", "Exception"), ("UnicodeError", "ValueError"), ("UnicodeDecodeError", "UnicodeError"),
    ("JSONDecodeError", "ValueError"), ("ArithmeticError", "Exception"), ("ZeroDivisionError", "ArithmeticError"),
    ("DecimalException", "ArithmeticError"), ("InvalidOperation", "DecimalException"),
    ("TypeError", "Exception"), ("AssertionError", "Exception"), ("OSError", "Exception"),
    ("FileNotFoundError", "OSError"),
]

DOCS = [
    ("0", "成功", "合成の説明 3 行目"),
    ("2", "該当なし・入力不足", "合成の説明 3 行目"),
    ("3", "表の不備 (競合)", "合成の説明 3 行目"),
    ("1", "その他", "合成の docstring 2 行目"),
]


def main():
    (HERE / "src").mkdir(exist_ok=True)
    for name, text in SRC.items():
        (HERE / "src" / name).write_text(text, encoding="utf-8", newline="\n")
    with open(HERE / "hier.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n"); w.writerow(["name", "parent"]); w.writerows(HIER)
    with open(HERE / "docs.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n"); w.writerow(["number", "text", "source"]); w.writerows(DOCS)


if __name__ == "__main__":
    main()
