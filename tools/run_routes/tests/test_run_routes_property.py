"""run_routes の性質テスト(hypothesis)。README「いつも成り立つこと」の 1 文をそのまま検査にする。

いつも成り立つこと: 別枠に回らなかった回の区分は、その回の台帳の増えた数・つないだ作り手の行の数の合計・
つないだ文書の行の書いた数の合計(読み方の組ごと)の 3 つの数を == で比べるだけで決まり、入力の行の順に依らない。
つなぎが作り手と文書の両方そろわない回と、増えた数が空の回は (F) になる。

期待する区分は、道具の関数を使わずに、テストの中で別枠を除き、足し上げ、== で比べて決める。
derandomize=True で毎回同じ入力列を使い、database=None で見つけた例を保存しない。
"""
from __future__ import annotations

import itertools
import sys
from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import run_routes as M  # noqa: E402

KAI = st.sampled_from(["1", "2", "3", "x"])
NUM = st.sampled_from(["0", "1", "2", "3", "", "z"])
MAKER = st.sampled_from(["a", "b", "c", ""])
LINE = st.sampled_from(["m:1", "m:2", "m:3"])
SRC = st.sampled_from(["メモ", "メモ", "メモ", ""])


@st.composite
def 表(draw: st.DrawFn):
    daichou = [{"回": draw(KAI), "状態": draw(st.sampled_from(["ok", "failed"])), "増えた数": draw(NUM),
                "減った数": draw(NUM), "中身が替わった数": "0", "見本の本数": draw(NUM), "出典": draw(SRC)}
               for _ in range(draw(st.integers(0, 4)))]
    tsukurite = [{"rule": draw(st.sampled_from(["r1", "r2", "r3"])), "行の数": draw(NUM), "作り手の字": draw(MAKER),
                  "出典": draw(SRC)} for _ in range(draw(st.integers(0, 5)))]
    bunsho = [{"ファイル": "m", "行番号": draw(st.sampled_from(["1", "2", "3"])), "項目": "x", "書いた数": draw(NUM),
               "読み方": draw(st.sampled_from(["-", "p", "q"])), "出典": draw(SRC)} for _ in range(draw(st.integers(0, 5)))]
    tsunagi = []
    for _ in range(draw(st.integers(0, 6))):
        if draw(st.booleans()):
            tsunagi.append({"回": draw(KAI), "種類": "作り手", "対象": draw(MAKER), "出典": draw(SRC)})
        else:
            tsunagi.append({"回": draw(KAI), "種類": "文書", "対象": draw(LINE), "出典": draw(SRC)})
    return daichou, tsukurite, bunsho, tsunagi


def cnt(rows, f):
    c = {}
    for r in rows:
        c[f(r)] = c.get(f(r), 0) + 1
    return c


def dig(s):
    return s.isdigit()


@settings(max_examples=300, derandomize=True, database=None, deadline=None)
@given(t=表(), data=st.data())
def test_いつも成り立つこと_区分は3つの数の比較だけで決まり_行の順に依らない(t, data) -> None:
    daichou, tsukurite, bunsho, tsunagi = t
    sh = [list(data.draw(st.permutations(x))) for x in t]
    res = M.narabu(*sh)

    # 期待値を道具を使わずに決める
    kc = cnt(daichou, lambda r: r["回"])
    kai = {}
    for r in daichou:
        nums = [r[h] for h in ("増えた数", "減った数", "中身が替わった数", "見本の本数")]
        ok_num = dig(r["回"]) and (all(dig(v) for v in nums) if r["状態"] == "ok" else all(v == "" or dig(v) for v in nums))
        if r["出典"] and kc[r["回"]] == 1 and ok_num:
            kai[int(r["回"])] = int(r["増えた数"]) if dig(r["増えた数"]) else None
    pc = cnt(tsukurite, lambda r: (r["rule"], r["作り手の字"]))
    maker = {}
    for r in tsukurite:
        if r["出典"] and pc[(r["rule"], r["作り手の字"])] == 1 and dig(r["行の数"]):
            maker[r["作り手の字"]] = maker.get(r["作り手の字"], 0) + int(r["行の数"])
    bc = cnt(bunsho, lambda r: (r["行番号"], r["読み方"]))
    doc = {}
    for r in bunsho:
        if r["出典"] and bc[(r["行番号"], r["読み方"])] == 1 and dig(r["書いた数"]):
            doc.setdefault(f"m:{r['行番号']}", {})[r["読み方"]] = int(r["書いた数"])
    nc = cnt(tsunagi, lambda r: (r["回"], r["種類"], r["対象"]))
    mk = {}
    for r in tsunagi:
        if r["種類"] == "作り手":
            mk.setdefault(r["対象"], set()).add(r["回"])
    lm, ld = {}, {}
    for r in tsunagi:
        n = int(r["回"]) if dig(r["回"]) else None
        if not r["出典"] or nc[(r["回"], r["種類"], r["対象"])] > 1 or n not in kai:
            continue
        if r["種類"] == "作り手" and (r["対象"] not in maker or len(mk[r["対象"]]) > 1):
            continue
        if r["種類"] == "文書" and r["対象"] not in doc:
            continue
        (lm if r["種類"] == "作り手" else ld).setdefault(n, set()).add(r["対象"])
    expect = []
    for n, a in kai.items():
        if a is None or n not in lm or n not in ld:
            expect.append((n, M.KF))
            continue
        b = sum(maker[m] for m in lm[n])
        for pick in itertools.product(*[list(doc[ln].values()) for ln in sorted(ld[n])]):
            c = sum(pick)
            k = (M.KA if a == b == c else M.KB if a == b else M.KC if b == c else M.KD if a == c else M.KE)
            expect.append((n, k))

    assert sorted((r["回"], r["区分"]) for r in res["行"]) == sorted(expect)
    # 入力の順に依らない
    assert M.to_json(res) == M.to_json(M.narabu(daichou, tsukurite, bunsho, tsunagi))
