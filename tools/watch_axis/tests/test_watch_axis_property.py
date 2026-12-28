"""watch_axis の性質テスト(hypothesis)。README「いつも成り立つこと」の 1 文をそのまま検査にする。

いつも成り立つこと: 別枠に回らなかった行だけを見ると、見張る先の URL ごと・rule ごとの行の数と、そのうち原本の URL が
見張る先と同じ行の数は、行を 1 つずつ見て meta.watch_url を字のまま比べて(キーが無い・null・空の字は「見張る先なし」)
数えた数と同じで、全部の束を足すと別枠に回らなかった行の数に戻る(入力の行の順にも依らない)。

数え直しは道具の関数を使わずに、テストの中で行を 1 行ずつ見て行う。
derandomize=True で毎回同じ入力列を使い、database=None で見つけた例を保存しない。
"""
from __future__ import annotations

import sys
from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import watch_axis as M  # noqa: E402

URL = st.sampled_from(["https://a.example/x", "https://a.example/x/", "https://A.example/x", "https://b.example/y", ""])
SRC = st.one_of(st.none(), URL, st.just(3))


@st.composite
def 表(draw):
    rows = []
    for _ in range(draw(st.integers(0, 12))):
        kind = draw(st.integers(0, 4))
        if kind == 0:
            meta = {}
        elif kind == 1:
            meta = {"watch_url": None}
        elif kind == 2:
            meta = {"watch_url": draw(st.sampled_from([5, ["x"]]))}
        else:
            meta = {"watch_url": draw(URL)}
        rows.append({"rule": draw(st.sampled_from(["p", "q", "r", ""])), "meta": meta, "source_url": draw(SRC)})
    return rows, draw(st.randoms(use_true_random=False))


def 数え直す(rows: list) -> tuple[dict, int]:
    c: dict = {}
    used = 0
    for r in rows:
        w = r["meta"].get("watch_url")
        s = r["source_url"]
        if r["rule"] == "" or not (w is None or isinstance(w, str)) or not (s is None or isinstance(s, str)):
            continue
        used += 1
        key = "(見張る先なし)" if w is None or w == "" else w
        n = c.setdefault((key, r["rule"]), [0, 0])
        n[0] += 1
        if key != "(見張る先なし)" and s == w:
            n[1] += 1
    return c, used


@settings(derandomize=True, database=None, max_examples=300, deadline=None)
@given(表())
def test_束ごとの行の数は字のまま数えた数と同じ(data):
    rows, rnd = data
    res = M.analyze(rows)
    want, used = 数え直す(rows)
    got = {(u["見張る先"], p["rule"]): [p["行"], p["同じ"]] for u in res["URL ごと"] for p in u["rule"]}
    assert got == want
    assert sum(u["行"] for u in res["URL ごと"]) == used == res["使った行"]
    sh = rows[:]
    rnd.shuffle(sh)
    assert M.canon(M.strip_index(M.analyze(sh))) == M.canon(M.strip_index(res))
