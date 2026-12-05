"""いつも成り立つこと(README の 1 文)を、乱数で作った 3 表で確かめる。

「別枠に落ちなかった値は 1 つ残らず A・B・C・D のどれか 1 つに入り、行に載る値の字と項目の名前は入力の字と 1 字も違わず、
  区分は単位の欄と登録した印だけで決まって、値の大きさを替えても変わらない。」

照合の側は、道具の関数を使わずにここで別に書く。
"""
from __future__ import annotations

import sys
from pathlib import Path

from hypothesis import given, settings, strategies as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import unit_marks as um  # noqa: E402

NAMES = ["送料", "割引率", "割引率_pct", "会費_月額", "加算率_月額", "重さ"]
UNITS = ["", "", "円", "円/月"]
KINDS = ["", "rate", "amount"]
CELLS = ["", "率", "下限"]
TEXTS = ["0.05", "1.25", "3", "480", "-2", "1,200", "x"]
MARKS = [("名前の語尾", "_pct", "%"), ("名前の語", "率", "率"), ("名前の語", "月額", "円/月"),
         ("定義の種別", "rate", "率"), ("セルの欄の名前", "率", "率"), ("定義の種別", "amount", "円")]

value_st = st.tuples(st.sampled_from(["a", "b", "c", "d", "e", "f"]), st.sampled_from(NAMES), st.sampled_from(TEXTS),
                     st.sampled_from(UNITS), st.sampled_from(KINDS), st.sampled_from(CELLS), st.sampled_from(["出典", "出典", ""]))
marks_st = st.lists(st.sampled_from(MARKS), unique=True, max_size=6)


def is_number(text):
    try:
        int(text.replace(".", "", 1).lstrip("-"))
    except ValueError:
        return False
    return text.replace(".", "", 1).lstrip("-").isdigit()


def expected_class(name, unit, kind, cell, marks):
    """別に書いた照合: 単位の欄と、当たった印が指す単位の種類の数だけで決める。"""
    if unit:
        return "A"
    units = set()
    for k, text, u in marks:
        if k == "名前の語尾" and name[len(name) - len(text):] == text:
            units.add(u)
        if k == "名前の語" and name.find(text) >= 0:
            units.add(u)
        if k == "定義の種別" and kind == text:
            units.add(u)
        if k == "セルの欄の名前" and cell == text:
            units.add(u)
    return "D" if not units else "B" if len(units) == 1 else "C"


def tables(values, marks):
    v = [dict(zip(um.VALUE_COLS, [i, n, t, u, k, "行の値", c, s])) for i, n, t, u, k, c, s in values]
    m = [dict(zip(um.MARK_COLS, [f"m{j}", k, t, u, "出典"])) for j, (k, t, u) in enumerate(marks)]
    b = [dict(zip(um.BAND_COLS, ["小", "0", "1", "下", "出典"])), dict(zip(um.BAND_COLS, ["大", "1", "", "下", "出典"]))]
    return v, m, b


@settings(max_examples=200, derandomize=True, database=None, deadline=None)
@given(st.lists(value_st, min_size=1, max_size=8), marks_st)
def test_every_value_lands_in_one_class_and_size_does_not_move_it(values, marks):
    v, m, b = tables(values, marks)
    r = um.judge(v, m, b)
    sourced = [x for x in values if x[6]]
    ids = [x[0] for x in sourced]
    kept = {x[0]: x for x in sourced if ids.count(x[0]) == 1 and is_number(x[2])}
    # 1 つ残らず、どれか 1 つに入る
    assert sorted(row["値のid"] for row in r["行"]) == sorted(kept)
    assert sum(r["区分"].values()) == len(kept) == len(values) - r["別枠に落ちた値の行数"]
    for row in r["行"]:
        i, name, text, unit, kind, cell, _ = kept[row["値のid"]]
        # 字は 1 字も違わない
        assert row["値の字"] == text and row["項目の名前"] == name
        # 区分は、別に書いた照合と同じ
        assert row["区分"] == expected_class(name, unit, kind, cell, marks)
    # 値の大きさを替えても、区分は変わらない
    swapped = [(i, n, "7" if is_number(t) else t, u, k, c, s) for i, n, t, u, k, c, s in values]
    r2 = um.judge(*tables(swapped, marks))
    assert {row["値のid"]: row["区分"] for row in r2["行"]} == {row["値のid"]: row["区分"] for row in r["行"]}
