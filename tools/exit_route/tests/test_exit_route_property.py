"""exit_route の性質テスト(hypothesis)。README「いつも成り立つこと」の 1 文をそのまま検査にする。

いつも成り立つこと: 投げ場所 1 つごとに区分 4 値のどれか 1 つだけが付き、番号は「同じファイルで投げ場所を囲む
try の受け止め → 受け止めの表の上から」の順に、例外の名前か登録表で辿った親を最初に受ける受け止めの番号になり、
どれにも当たらなければ 1、SystemExit なら番号なしになる。ファイルの順を入れ替えても出力 1 は変わらない。

当て方は exit_route.route を呼ばずに、このテストの中で別に書く(道具の当て方が壊れても気づけるように)。
derandomize=True で毎回同じ入力列を使う。database=None で見つけた例を保存しない。
"""
from __future__ import annotations

import sys
from pathlib import Path

from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import exit_route as ER  # noqa: E402

HIER = {"BaseException": "", "Exception": "BaseException", "SystemExit": "BaseException",
        "LookupError": "Exception", "KeyError": "LookupError", "IndexError": "LookupError",
        "ValueError": "Exception", "UnicodeError": "ValueError", "ArithmeticError": "Exception"}
POOL = list(HIER) + ["NazoError"]
HIER_ROWS = [{"name": k, "parent": v} for k, v in HIER.items()]
DOCS = [{"number": "2", "text": "該当なし", "source": "s"}, {"number": "3", "text": "競合", "source": "s"}]
MSGS = ["該当なし", "競合です", "ほか", ""]

受け止め = st.tuples(st.lists(st.sampled_from(POOL), min_size=1, max_size=3, unique=True), st.integers(0, 5))
try_ = st.tuples(st.lists(受け止め, min_size=1, max_size=3),
                 st.lists(st.tuples(st.sampled_from(POOL), st.sampled_from(MSGS)), max_size=3))
外の投げ場所 = st.lists(st.tuples(st.sampled_from(POOL), st.sampled_from(MSGS)), max_size=4)


def build(tries, outer):
    """入口のファイル(try を並べる)と、外のファイル(関数の中で投げるだけ)を字で組む。期待も同時に記録する。"""
    lines, sites, handlers = ["def main():"], [], []
    for ti, (hs, inner) in enumerate(tries):
        lines.append("    try:")
        for exc, msg in inner:
            lines.append(f'        raise {exc}("{msg}")'); sites.append(("a.py", len(lines), exc, msg, ti))
        lines.append("        pass")
        for names, num in hs:
            lines.append(f"    except ({', '.join(names)},):")
            lines.append(f"        return {num}"); handlers.append(("a.py", len(lines) - 1, names, num, ti))
    b = ["def f():"]
    for exc, msg in outer:
        b.append(f'    raise {exc}("{msg}")'); sites.append(("b.py", len(b), exc, msg, None))
    b.append("    pass")
    return [("a.py", "\n".join(lines) + "\n"), ("b.py", "\n".join(b) + "\n")], sites, handlers


def chain(name):
    out = []
    while name:
        out.append(name); name = HIER.get(name, "")
    return out


def expect(site, handlers):
    _, _, exc, msg, ti = site
    if exc == "SystemExit":
        return None, ER.CATS[3]
    ch = chain(exc)
    pools = ([h for h in handlers if h[4] == ti] if ti is not None else []) + handlers
    for h in pools:
        if set(h[2]) & set(ch):
            words = {2: ["該当なし"], 3: ["競合"]}.get(h[3], [])
            return h[3], (ER.CATS[0] if any(w in msg for w in words) else ER.CATS[1])
    return 1, ER.CATS[2]


@settings(derandomize=True, database=None, max_examples=300, suppress_health_check=list(HealthCheck))
@given(st.lists(try_, min_size=1, max_size=3), 外の投げ場所)
def test_投げ場所ごとに最初に受ける番号と区分が1つだけ付く(tries, outer):
    files, sites, handlers = build(tries, outer)
    res = ER.run(files, HIER_ROWS, DOCS)
    out = res["出力 1"]
    assert len(out) == len(sites)
    got = {(o["file"], o["line"]): (o["number"], o["cat"]) for o in out}
    for s in sites:
        assert got[(s[0], s[1])] == expect(s, handlers)
    assert sum(res["出力 2"]["col_total"].values()) == len(sites)
    assert ER.run(list(reversed(files)), HIER_ROWS, DOCS)["出力 1"] == out
