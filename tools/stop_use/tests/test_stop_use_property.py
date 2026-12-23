"""stop_use の性質テスト(hypothesis)。README「いつも成り立つこと」の 1 文をそのまま検査にする。

いつも成り立つこと: 止める文 1 本ごとに、区分 4 値か別枠のどれか 1 つだけが付き、その合計は止める文の表の
行数に等しい。(A)(B) が付くのは、伏せていない記録の行の中に文の字がそのまま在る回が在る文だけで、
(A) はその回に同じファイル名の File の行が在るときだけ、(C) は下限の字数以上の文字列定数がそのまま在る回が
在るときだけ付く。止める文の表の行順を入れ替えても文ごとの区分は変わらず、渡した 4 表は書き換わらない。

区分の決め方は stop_use.tie を呼ばずに、このテストの中で別に書く(道具の当て方が壊れても気づけるように)。
derandomize=True で毎回同じ入力列を使う。database=None で見つけた例を保存しない。
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path

from hypothesis import HealthCheck, event, given, settings
from hypothesis import strategies as st

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import stop_use as SU  # noqa: E402

A, B, C, D = SU.CATS
FILES = ["a.py", "b.py", "c.py"]
TEXTS = ["assert x", "assert x == 0", "assert x == 0, m", "raise E('止まった')", "assert  x", "assert y\n    , m", ""]
CONSTS = ["止まった", "止", "x == 0", "段で止まった:", "hi"]
HIDES = ['File "', "hi", "assert x == 0, m", ""]
NOISE = ["Traceback (most recent call last):", "AssertionError", "段で止まった: 3", "止まった", "ASSERT X", ""]

文 = st.fixed_dictionaries({
    "file": st.sampled_from(FILES), "line": st.sampled_from(["1", "2", "3"]),
    "kind": st.sampled_from(["assert", "raise"]), "text": st.sampled_from(TEXTS),
    "consts": st.lists(st.sampled_from(CONSTS), max_size=2), "func": st.just("<module>"),
    "source": st.sampled_from(["出典", "出典", "出典", ""]),
})
記録の行 = st.one_of(
    st.sampled_from(TEXTS).map(lambda t: "    " + t),
    st.tuples(st.sampled_from(FILES + ["z.py"]), st.sampled_from(["1", "2", "9"])).map(
        lambda t: f'  File "C:\\tmp\\{t[0]}", line {t[1]}, in f'),
    st.tuples(st.sampled_from(FILES), st.sampled_from(TEXTS)).map(
        lambda t: f'  File "/tmp/{t[0]}", line 7, in f\n    {t[1]}'),
    st.sampled_from(TEXTS).map(lambda t: "hi " + t),
    st.sampled_from(NOISE),
)
回 = st.fixed_dictionaries({
    "run_id": st.sampled_from(["R1", "R2", "R3", "R4"]), "status": st.sampled_from(["ok", "failed"]),
    "error": st.lists(記録の行, max_size=5).map("\n".join), "source": st.sampled_from(["出典", "出典", ""]),
})
段 = st.fixed_dictionaries({"file": st.sampled_from(FILES), "stage": st.just("段"), "source": st.just("出典")})
伏せる字 = st.fixed_dictionaries({"text": st.sampled_from(HIDES), "source": st.sampled_from(["出典", "出典", ""])})


def 別に書いた決め方(stmts, runs, hides, min_const):
    """文ごとに「区分」か「別枠」を返す。stop_use の関数は使わない。"""
    hide = [h["text"] for h in hides if h["source"].strip() and h["text"] != ""]
    ids = [r["run_id"] for r in runs]
    live = []
    for r in runs:
        if not r["source"].strip() or ids.count(r["run_id"]) > 1:
            continue
        lines = r["error"].split("\n") if r["error"] else []
        shown = "\n".join(ln for ln in lines if not any(h in ln for h in hide))
        names = set()
        for ln in lines:
            s = ln.strip()
            if s.startswith('File "') and '", line ' in s:
                path, rest = s[6:].split('", line ', 1)
                if rest[:1].isascii() and rest[:1].isdigit():
                    names.add(path.replace("\\", "/").rsplit("/", 1)[-1])
        live.append((shown, names))
    keys = [(s["file"], s["line"], s["kind"]) for s in stmts]
    out = []
    for s in stmts:
        if not s["source"].strip() or s["text"] == "" or keys.count((s["file"], s["line"], s["kind"])) > 1 \
                or any(h in s["text"] or s["text"] in h for h in hide):
            out.append("別枠")
            continue
        text_hit = [(shown, names) for shown, names in live if shown and s["text"] in shown]
        const_hit = [1 for shown, _ in live if shown and s["text"] not in shown
                     and any(len(c) >= min_const and c in shown for c in s["consts"])]
        if any(s["file"] in names for _, names in text_hit):
            out.append(A)
        elif text_hit:
            out.append(B)
        elif const_hit:
            out.append(C)
        else:
            out.append(D)
    return out


@settings(max_examples=300, derandomize=True, database=None, deadline=None,
          suppress_health_check=[HealthCheck.too_slow])
@given(stmts=st.lists(文, max_size=6), runs=st.lists(回, max_size=4), stages=st.lists(段, max_size=2),
       hides=st.lists(伏せる字, max_size=2), min_const=st.sampled_from([1, 3, 6]))
def test_いつも成り立つこと_文ごとに区分か別枠が1つだけ付く(stmts, runs, stages, hides, min_const) -> None:
    before = copy.deepcopy((stmts, runs, stages, hides))
    res = SU.tie(stmts, runs, stages, hides, min_const=min_const, failed_status="failed")
    want = 別に書いた決め方(stmts, runs, hides, min_const)

    got = [o["区分"] for o in res["文"]]
    assert got == [w for w in want if w != "別枠"]
    assert res["別枠に回った文"] == want.count("別枠")
    assert len(res["文"]) + res["別枠に回った文"] == len(stmts)
    assert sum(res["区分ごとの本数"].values()) == len(res["文"])
    assert all(c["ok"] for c in res["検算"].values())

    # 行順を入れ替えても、文ごとの区分は変わらない
    rev = SU.tie(list(reversed(stmts)), runs, stages, hides, min_const=min_const, failed_status="failed")
    assert [o["区分"] for o in reversed(rev["文"])] == got
    # 渡した 4 表は書き換わらない
    assert (stmts, runs, stages, hides) == before
    for c in set(got):
        event(c[:3])
    if want.count("別枠"):
        event("別枠が在る")
