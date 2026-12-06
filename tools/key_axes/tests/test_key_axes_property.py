"""key_axes の性質テスト(hypothesis)。README「いつも成り立つこと」の 1 文をそのまま検査にする。

いつも成り立つこと: 対応表の 1 行・対応表に出ない項目・対応表に出ない rule は、区分 6 つか別枠の
どれか 1 か所にだけ入り、区分は、切り出した軸の名前の字・行の欄の名前の字・対応表に書かれた対
だけで決まる(入力の行の順には依らない)。

4 表を乱数で作る。名前は小さい集まりから引くので、字が同じ軸・違う軸・対の在る軸・無い軸・
1 項目に 2 rule・片側だけ、が混ざる。一部の行は出典を空にして別枠にも通す。
derandomize=True で毎回同じ入力列を使い、database=None で見つけた例を保存しない。

仕分けは key_axes の関数を使わず、このテストの中で別に書く(結び切れるかは総当たりで見る)。
"""
from __future__ import annotations

import itertools
import sys
from pathlib import Path

from hypothesis import event, given, settings
from hypothesis import strategies as st

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import key_axes as K  # noqa: E402

軸 = ["地域", "倉庫", "倉庫番号", "温度帯", "会員区分"]
出典 = st.sampled_from(["メモ L3", "メモ L7", "メモ L12", ""])
出典_多め = st.one_of(st.just("メモ L5"), 出典)


@st.composite
def 四表(draw: st.DrawFn):
    n_item, n_rule = draw(st.integers(0, 4)), draw(st.integers(0, 4))
    houshin, wakekata, gyou, taiou = [], [], [], []
    for i in range(n_item):
        names = draw(st.lists(st.sampled_from(軸), max_size=3, unique=True))
        houshin.append({"項目id": f"k{i}", "項目名": f"項目{i}", "基準日種別": draw(st.sampled_from(["出荷日", "受注日"])),
                        "軸の欄": " × ".join(names) or "—", "表の形": draw(st.sampled_from(["param", "table (2 次元)"])),
                        "出典": draw(出典_多め)})
        for n in names:
            wakekata.append({"項目id": f"k{i}", "軸の名前": n, "出典": "メモ L1"})
    for j in range(n_rule):
        cols = draw(st.lists(st.sampled_from(軸), max_size=3, unique=True))
        gyou.append({"rule名": f"rule{j}", "基準日種別": draw(st.sampled_from(["出荷日", "受注日"])), "欄の名前": ";".join(cols),
                     "payloadの種別": draw(st.sampled_from(["param", "table"])),
                     "payloadの中の欄": ";".join(draw(st.lists(st.sampled_from(軸), max_size=1))),
                     "行数": str(draw(st.integers(0, 50))), "出典": draw(出典_多め)})
    all_pairs = [(i, j) for i in range(n_item) for j in range(n_rule)]
    for i, j in (draw(st.lists(st.sampled_from(all_pairs), max_size=5, unique=True)) if all_pairs else []):
        tsui = draw(st.lists(st.tuples(st.sampled_from(軸), st.sampled_from(軸)), max_size=3, unique=True))
        taiou.append({"項目id": f"k{i}", "rule名": f"rule{j}", "軸の対": ";".join(f"{a}={b}" for a, b in tsui),
                      "出典": draw(出典_多め)})
    return draw(st.permutations(houshin)), wakekata, draw(st.permutations(gyou)), draw(st.permutations(taiou))


def 別に仕分ける(houshin, wakekata, gyou, taiou) -> tuple[dict, int]:
    """(行の鍵 → 区分, 別枠の件数) を、道具の関数を使わずに作る。鍵は (項目id または '', rule名 または '')。"""
    items = {h["項目id"]: h for h in houshin if h["出典"]}
    rules = {g["rule名"]: g for g in gyou if g["出典"]}
    betsu = (len(houshin) - len(items)) + (len(gyou) - len(rules))
    betsu += sum(1 for w in wakekata if w["項目id"] not in items)
    ok = [t for t in taiou if t["出典"] and t["項目id"] in items and t["rule名"] in rules]
    betsu += len(taiou) - len(ok)
    want = {}
    for t in ok:
        p = {w["軸の名前"] for w in wakekata if w["項目id"] == t["項目id"]}
        r = {c for c in rules[t["rule名"]]["欄の名前"].split(";") if c}
        pairs = {tuple(x.split("=")) for x in t["軸の対"].split(";") if x}
        n_rule = sum(1 for u in ok if u["項目id"] == t["項目id"])
        n_item = sum(1 for u in ok if u["rule名"] == t["rule名"])
        if n_rule > 1 or n_item > 1:
            k = "E"
        elif p == r:
            k = "A"
        elif len(p) != len(r):
            k = "D"
        else:
            po, ro = sorted(p - r), sorted(r - p)
            k = "B" if any(all((a, b) in pairs for a, b in zip(po, perm)) for perm in itertools.permutations(ro)) else "C"
        want[(t["項目id"], t["rule名"])] = k
    for i in items:
        if all(t["項目id"] != i for t in ok):
            want[(i, "")] = "F"
    for n in rules:
        if all(t["rule名"] != n for t in ok):
            want[("", n)] = "F"
    return want, betsu


@settings(max_examples=300, derandomize=True, database=None, deadline=None)
@given(tables=四表())
def test_いつも成り立つこと_1_か所にだけ入り_字と対だけで決まる(tables) -> None:
    houshin, wakekata, gyou, taiou = (list(t) for t in tables)
    res = K.narabu(houshin, wakekata, gyou, taiou)
    want, betsu = 別に仕分ける(houshin, wakekata, gyou, taiou)
    got = {}
    for x in res["出力1"]:
        key = (x["方針"]["項目id"] if x["方針"] else "", x["行"]["名前"] if x["行"] else "")
        assert key not in got          # 同じ行が 2 か所に出ない
        got[key] = x["区分"]
    assert got == want                 # 区分は字と対だけで決まる
    assert len(res["別枠"]) == betsu   # 残りは別枠に 1 回ずつ
    assert len(got) + len(res["別枠"]) == len(want) + betsu
    for k in set(got.values()):
        event(f"区分 {k}")
    event("別枠あり" if betsu else "別枠なし")
    # 行の順を逆にしても同じ
    rev = K.narabu(houshin[::-1], wakekata[::-1], gyou[::-1], taiou[::-1])
    assert K.render(rev) == K.render(res)
