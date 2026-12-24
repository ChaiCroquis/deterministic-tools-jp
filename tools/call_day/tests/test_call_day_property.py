"""call_day の性質テスト(hypothesis)。README「いつも成り立つこと」の 1 文をそのまま検査にする。

いつも成り立つこと: 呼び出し 1 本ごとに、区分 4 値か別枠のどれか 1 つだけが付き、その合計は呼び出しの本数に
等しい。区分の付いた呼び出しの区間は、知識の日付の軸を -INF から INF まで隙間なく重ならずに覆い、区間の中の
どの日に引いても、答えは区間ごとに 1 つ(知られていて有効の軸と selector で残る行のうち最高 priority の 1 行・
該当なし・競合のどれか)に決まる。行の表の行順を入れ替えても区間と答えは変わらず、渡した 3 表は書き換わらない。

答えの決め方は call_day.split を呼ばずに、このテストの中で別に書く(道具の割り方が壊れても気づけるように)。
区間の始まりの日と、終わりの前の日の 2 点で引き直して突き合わせる。
derandomize=True で毎回同じ入力列を使う。database=None で見つけた例を保存しない。
"""
from __future__ import annotations

import copy
import json
import sys
from datetime import date, timedelta
from pathlib import Path

from hypothesis import HealthCheck, event, given, settings
from hypothesis import strategies as st

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import call_day as CD  # noqa: E402

DAYS = ["2024-04-01", "2024-10-01", "2025-03-15", "2025-04-01", "2025-10-01", "2026-01-20", "2026-04-01"]
RULES = ["甲", "乙"]
SELS = ['{}', '{"地域": "北"}', '{"地域": "南"}', '{"年齢": [18, 65]}', '{"年齢": [60, 65]}',
        '{"地域": {"集合": ["北", "東"]}}']


@st.composite
def 行(draw):
    vf = draw(st.sampled_from(DAYS))
    vt = draw(st.sampled_from([d for d in DAYS if d > vf] + ["INF"]))
    kf = draw(st.sampled_from(DAYS))
    kt = draw(st.sampled_from([d for d in DAYS if d > kf] + ["INF", "INF"]))
    return {"row_id": draw(st.sampled_from([f"X{i}" for i in range(9)])), "rule": draw(st.sampled_from(RULES)),
            "basis": "基準日", "selector": draw(st.sampled_from(SELS)), "valid_from": vf, "valid_to": vt,
            "known_from": kf, "known_to": kt, "priority": draw(st.sampled_from(["0", "0", "10"])),
            "source": draw(st.sampled_from(["出典", "出典", "出典", ""]))}


呼び出し = st.fixed_dictionaries({
    "call_id": st.sampled_from([f"K{i}" for i in range(6)]),
    "rule": st.sampled_from(RULES + ["丙"]),
    "case": st.tuples(st.sampled_from(["基準日=2025-06-01", "基準日=2026-02-01", "基準日=2024-12-31", ""]),
                      st.sampled_from(["", "地域=北", "地域=南", "地域=東"]),
                      st.sampled_from(["", "年齢=62", "年齢=30", "年齢=６２"])).map(lambda t: " ".join(x for x in t if x)),
    "as_of": st.sampled_from(["", "", "2025-05-01", "2026-03-01", "令和8年"]),
    "source": st.sampled_from(["出典", "出典", "出典", ""]),
})
印 = st.fixed_dictionaries({"target": st.sampled_from(["甲", "X1", "X2", ""]), "mark": st.just("仮置き"),
                           "source": st.sampled_from(["出典", ""])})


def 別に書いた引き方(rows, call, d):
    """日付 d に知られていた行で答えを決める。call_day の関数は使わない。"""
    ids = [r["row_id"] for r in rows]
    case = dict(t.split("=", 1) for t in call["case"].split(" ") if "=" in t)
    alive = []
    for r in rows:
        if not r["source"].strip() or ids.count(r["row_id"]) > 1 or r["rule"] != call["rule"]:
            continue
        b = case.get(r["basis"])
        if not (r["valid_from"] <= b and (r["valid_to"] == "INF" or b < r["valid_to"])):
            continue
        sel = json.loads(r["selector"])
        ok = True
        for k, v in sel.items():
            c = case.get(k)
            if c is None:
                ok = False
            elif isinstance(v, list):
                ok = ok and c.isascii() and c.isdigit() and v[0] <= int(c) < v[1]
            elif isinstance(v, dict):
                ok = ok and c in v["集合"]
            else:
                ok = ok and c == v
        if not ok:
            continue
        if d is not None and r["known_from"] <= d and (r["known_to"] == "INF" or d < r["known_to"]):
            alive.append(r)
    if not alive:
        return "該当なし"
    top = max(int(r["priority"]) for r in alive)
    tops = sorted(r["row_id"] for r in alive if int(r["priority"]) == top)
    return tops[0] if len(tops) == 1 else "競合:" + "|".join(tops)


def 前の日(s):
    return (date.fromisoformat(s) - timedelta(days=1)).isoformat()


@settings(max_examples=300, derandomize=True, database=None, deadline=None,
          suppress_health_check=[HealthCheck.too_slow])
@given(rows=st.lists(行(), max_size=8), calls=st.lists(呼び出し, max_size=6), marks=st.lists(印, max_size=3),
       seed=st.randoms(use_true_random=False))
def test_いつも成り立つこと_区間は軸を覆い答えは区間ごとに1つ(rows, calls, marks, seed):
    before = copy.deepcopy((rows, calls, marks))
    r = CD.split(rows, calls, marks)
    assert (rows, calls, marks) == before

    # 1 本に 1 つだけ。合計は呼び出しの本数
    n_cat = sum(r["区分ごとの本数"].values())
    n_out = sum(v["件数"] for v in r["呼び出しの別枠"].values())
    assert n_cat + n_out == len(calls)
    assert len(r["呼び出し"]) == n_cat
    if n_out:
        event("別枠あり")

    for o in r["呼び出し"]:
        c = next(x for x in calls if x["call_id"] == o["call_id"] and x["source"].strip())
        iv = [x for x in r["区間"] if x["call_id"] == o["call_id"]]
        # 隙間なく重ならずに -INF から INF まで
        assert iv[0]["start"] == "-INF" and iv[-1]["end"] == "INF"
        assert all(a["end"] == b["start"] for a, b in zip(iv, iv[1:]))
        assert all(a["start"] == "-INF" or a["start"] < a["end"] or a["end"] == "INF" for a in iv)
        for x in iv:
            first = None if x["start"] == "-INF" else x["start"]
            assert x["answer"] == 別に書いた引き方(rows, c, first)
            if x["end"] != "INF":
                assert x["answer"] == 別に書いた引き方(rows, c, 前の日(x["end"]))
        kinds = len({x["answer"] for x in iv})
        if c["as_of"] == "":
            assert o["区分"] == (CD.CATS[0] if kinds >= 2 else CD.CATS[1])
            event(o["区分"])
        elif CD.is_date(c["as_of"]):
            assert o["区分"] == CD.CATS[2]
            assert o["渡した日付の区間の答え"] == 別に書いた引き方(rows, c, c["as_of"])
            event("(C)")
        else:
            assert o["区分"] == CD.CATS[3]

    # 行順を入れ替えても同じ
    shuffled = list(rows)
    seed.shuffle(shuffled)
    assert CD.split(shuffled, calls, marks)["区間"] == r["区間"]
