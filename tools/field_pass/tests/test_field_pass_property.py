"""field_pass の性質テスト(hypothesis)。README「いつも成り立つこと」の 1 文をそのまま検査にする。

いつも成り立つこと: 行の欄と呼び出しの種類の組は、対応表に対が無ければ D の 1 行、対が在れば対の数だけの
行になって必ず並び、区分は、対応表に書かれた対・写し方・出力の欄の台帳に書かれた出る条件だけで決まる
(欄の名前の字が同じでも、対が無ければ結ばない。入力の行の順には依らない)。

3 表を乱数で作る。行の欄と出力の欄の名前は同じ小さい集まりから引くので、字のまま同じ名前で対が無い組、
1 欄が 2 つの出力の欄に入る組、2 欄が 1 つの出力の欄に入る組、片側だけの欄が混ざる。
一部の行は出典を空にして別枠にも通す。derandomize=True で毎回同じ入力列を使い、database=None で見つけた例を保存しない。

仕分けは field_pass の関数を使わず、このテストの中で別に書く。
"""
from __future__ import annotations

import sys
from pathlib import Path

from hypothesis import event, given, settings
from hypothesis import strategies as st

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import field_pass as F  # noqa: E402

名前 = ["item", "amount", "detail.amount", "detail.zones", "period"]
呼び出し = ["引く", "一覧"]
出典 = st.sampled_from(["メモ L3", "メモ L7", "メモ L7", ""])


@st.composite
def 三表(draw: st.DrawFn):
    gyou = [{"欄の道筋": p, "行数": str(draw(st.integers(0, 30))), "rule数": str(draw(st.integers(0, 5))),
             "値の通り数": draw(st.sampled_from(["", "1", "4"])), "出典": draw(出典)}
            for p in draw(st.lists(st.sampled_from(名前), max_size=5, unique=True))]
    keys = draw(st.lists(st.tuples(st.sampled_from(呼び出し), st.sampled_from(名前)), max_size=6, unique=True))
    shutsu = [{"呼び出し": c, "出力の欄": n, "出る条件": draw(st.sampled_from(F.JOUKEN)), "条件の字": "", "出典": draw(出典)}
              for c, n in keys]
    trip = draw(st.lists(st.tuples(st.sampled_from(名前), st.sampled_from(呼び出し), st.sampled_from(名前)), max_size=8, unique=True))
    taiou = [{"欄の道筋": p, "呼び出し": c, "出力の欄": n, "写し方": draw(st.sampled_from(F.UTSUSHI)), "出典": draw(出典)}
             for p, c, n in trip]
    return draw(st.permutations(gyou)), draw(st.permutations(shutsu)), draw(st.permutations(taiou))


def 別に仕分ける(gyou, shutsu, taiou) -> tuple[dict, int]:
    """((呼び出し, 欄の道筋, 出力の欄) → 区分, 別枠の件数) を、道具の関数を使わずに作る。"""
    path_ok = {g["欄の道筋"] for g in gyou if g["出典"]}
    out_ok = {(s["呼び出し"], s["出力の欄"]): s["出る条件"] for s in shutsu if s["出典"]}
    pair_ok = [t for t in taiou if t["出典"] and t["欄の道筋"] in path_ok and (t["呼び出し"], t["出力の欄"]) in out_ok]
    betsu = (len(gyou) - len(path_ok)) + (len(shutsu) - len(out_ok)) + (len(taiou) - len(pair_ok))
    want = {}
    for c in {k[0] for k in out_ok}:
        for p in path_ok:
            mine = [t for t in pair_ok if t["呼び出し"] == c and t["欄の道筋"] == p]
            if not mine:
                want[(c, p, "")] = "D"
            for t in mine:
                if out_ok[(c, t["出力の欄"])] != "常に":
                    want[(c, p, t["出力の欄"])] = "C"
                else:
                    want[(c, p, t["出力の欄"])] = "A" if t["写し方"] == "そのまま" else "B"
    for (c, n) in out_ok:
        if not any(t["呼び出し"] == c and t["出力の欄"] == n for t in pair_ok):
            want[(c, "", n)] = "E"
    return want, betsu


@settings(max_examples=300, derandomize=True, database=None, deadline=None)
@given(tables=三表())
def test_いつも成り立つこと_組は必ず並び_区分は対と写し方と条件だけで決まる(tables) -> None:
    gyou, shutsu, taiou = (list(t) for t in tables)
    res = F.narabu(gyou, shutsu, taiou)
    want, betsu = 別に仕分ける(gyou, shutsu, taiou)
    got = {}
    for x in res["出力1"]:
        key = (x["呼び出し"], x["欄の道筋"], x["出力の欄"])
        assert key not in got          # 同じ行が 2 回出ない
        got[key] = x["区分"]
    assert got == want                 # 区分は対・写し方・出る条件だけで決まる(字が同じでも対が無ければ D と E)
    assert len(res["別枠"]) == betsu   # 残りは別枠に 1 回ずつ
    calls = {k[0] for k in got}
    paths = {g["欄の道筋"] for g in gyou if g["出典"]}
    for c in calls:                    # 行の欄と呼び出しの組は必ず 1 行以上並ぶ
        assert {k[1] for k in got if k[0] == c and k[1]} == paths
    for k in set(got.values()):
        event(f"区分 {k}")
    event("別枠あり" if betsu else "別枠なし")
    if any(p == n and (c, p, "") in got for (c, _, n) in got for p in paths):
        event("字が同じ名前で対が無い組")
    # 行の順を逆にしても同じ / 検算も合う
    rev = F.narabu(gyou[::-1], shutsu[::-1], taiou[::-1])
    assert F.render(rev) == F.render(res)
    assert all(good for _, good in F.verify((gyou, shutsu, taiou, []), res))
