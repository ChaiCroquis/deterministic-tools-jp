"""value_runs の性質テスト(hypothesis)。README「いつも成り立つこと」の 1 文をそのまま検査にする。

いつも成り立つこと: 境目 1 つの区分は、同じ連なりで開始日が 1 つ前の行と、その行の、比べる欄の字が完全に同じかどうかだけで決まり
(入力の行の順にも、ほかの連なりにも依らない)、どの比べ方でも、区分 A + B + C + 行の側の別枠 = 行の表の行数になる。

期待する区分は、道具の関数を使わずに、テストの中で開始日の順に並べ直して字を比べて別に決める。
derandomize=True で毎回同じ入力列を使い、database=None で見つけた例を保存しない。
"""
from __future__ import annotations

import sys
from pathlib import Path

from hypothesis import event, given, settings
from hypothesis import strategies as st

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import value_runs as V  # noqa: E402

KURABE = [{"比べ方のid": "v", "比べる欄": "v", "理由": "試験", "出典": "試験"},
          {"比べ方のid": "vw", "比べる欄": "v;w", "理由": "試験", "出典": "試験"}]
DATES = [f"20{y:02d}-04-01" for y in range(10, 22)]


@st.composite
def 表(draw: st.DrawFn):
    n = draw(st.integers(0, 14))
    rows, used = [], set()
    for i in range(n):
        item = draw(st.sampled_from(["甲", "乙"]))
        key = draw(st.sampled_from(["k1", "k2", "k3"]))
        start = draw(st.sampled_from(DATES))
        if (item, key, start) in used:              # 同じ開始日は別枠の試験で見るので、ここでは作らない
            continue
        used.add((item, key, start))
        rows.append({"行のid": f"r{i:02d}", "項目": item, "連なりの鍵": key, "開始日": start, "終了日": "OPEN", "回のid": "",
                     "出典": draw(st.sampled_from(["メモ 1 行目", "メモ 2 行目", ""])),
                     V.RAN + "v": draw(st.sampled_from(["1", "1.0", "2", "x"])), V.RAN + "w": draw(st.sampled_from(["a", "b"]))})
    return rows


@settings(max_examples=300, derandomize=True, database=None, deadline=None)
@given(rows=表(), data=st.data())
def test_いつも成り立つこと_区分は前の行との字の一致だけで決まり_区分と別枠を足すと行数になる(rows, data) -> None:
    shuffled = list(data.draw(st.permutations(rows)))
    res = V.narabu(shuffled, KURABE, [])
    ok = [r for r in rows if r["出典"]]
    assert res["行の側の別枠の数"] == len(rows) - len(ok)
    if not rows:                                    # 行が無ければ、どの比べ方も 1 行にも当たらず登録の側の別枠になる
        assert res["比べ方"] == [] and len(res["別枠"]) == len(KURABE)
        return
    for mid, cols in (("v", ["v"]), ("vw", ["v", "w"])):
        want = {}
        groups: dict = {}
        for r in ok:
            groups.setdefault((r["項目"], r["連なりの鍵"]), []).append(r)
        for g in groups.values():
            g = sorted(g, key=lambda r: r["開始日"])
            for i, r in enumerate(g):
                if i == 0:
                    want[r["行のid"]] = "A"
                else:
                    same = all(g[i - 1][V.RAN + c] == r[V.RAN + c] for c in cols)
                    want[r["行のid"]] = "C" if same else "B"
        mm = next(x for x in res["比べ方"] if x["比べ方のid"] == mid)
        assert {x["行のid"]: x["区分"][0] for x in mm["出力1"]} == want
        assert sum(mm["区分の数"].values()) + res["行の側の別枠の数"] == len(rows) == res["行の表の行数"]
    assert V.to_json(V.narabu(rows[::-1], KURABE[::-1], [])) == V.to_json(res)
    assert all(good for _, good in V.verify((shuffled, KURABE, []), res))
    event("同じままの境目あり" if next(x for x in res["比べ方"] if x["比べ方のid"] == "v")["区分の数"][V.K_C] else "同じままの境目なし")
