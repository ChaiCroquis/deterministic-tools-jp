"""sel_cells の性質テスト(hypothesis)。README「いつも成り立つこと」の 1 文をそのまま検査にする。

いつも成り立つこと: 別枠に回らず幅が 0 でもない行だけを見ると、かたまりの下の端から上の端までのどの点も升目のちょうど 1 つに入り、
その升目に書いた行の数は、その点に「下の端 <= 点 < 上の端」で当たる行を 1 行ずつ数えた数と同じになる
(升目は重ならず隙間も無く、入力の行の順にも依らない)。

点に当たる行は、道具の関数を使わずに、テストの中で行の端の字を int にして 1 行ずつ比べて数える。
derandomize=True で毎回同じ入力列を使い、database=None で見つけた例を保存しない。
"""
from __future__ import annotations

import csv
import io
import itertools
import sys
from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import sel_cells as M  # noqa: E402

AXES = ["x", "y"]
END = st.sampled_from(["0", "1", "2", "3", "5", "8", "03", "z"])


@st.composite
def 表(draw):
    rows = []
    for j in range(draw(st.integers(0, 7))):
        hani = {}
        for a in AXES:
            if draw(st.integers(0, 4)) > 0:          # ときどき軸を書かない行(その軸は全部に当たる)
                hani[a] = (draw(END), draw(END))
        rows.append({"行の id": draw(st.sampled_from([f"i{j}", f"i{j}", f"i{j}", "dup"])),
                     "項目": draw(st.sampled_from(["p", "q"])), "有効期間の始まり": "2026-01-01", "有効期間の終わり": "INF",
                     "範囲でない欄": draw(st.sampled_from(["", "k=a", "k=b"])),
                     "範囲の欄": "|".join(f"{a}={lo}..{hi}" for a, (lo, hi) in hani.items()),
                     "出典": draw(st.sampled_from(["メモ", "メモ", "メモ", ""])), "_端": hani})
    return rows, draw(st.booleans()), draw(st.randoms(use_true_random=False))


def to_text(rows):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(M.HEAD_GYOU)
    for r in rows:
        w.writerow([r[h] for h in M.HEAD_GYOU])
    return buf.getvalue()


JIKU = ",".join(M.HEAD_JIKU) + "\n" + "".join(f"{a},整数,{M.FUKUMI},決まり,メモ\n" for a in AXES)


def 読める(s: str) -> bool:
    return s.isdigit() and (s == "0" or not s.startswith("0"))


@settings(max_examples=300, derandomize=True, database=None, deadline=None)
@given(表())
def test_どの点も升目の1つに入り_行の数は点に当たる行の数と同じ(args):
    rows, kagi, rnd = args
    res = M.run(to_text(rows), JIKU, kagi)

    # 期待する側: 道具を使わずに、残る行と幅 0 の行を決める
    idn = {}
    for r in rows:
        idn[r["行の id"]] = idn.get(r["行の id"], 0) + 1
    nokoru, haba0, betsu = [], 0, 0
    for r in rows:
        e = r["_端"]
        dame = r["出典"] == "" or idn[r["行の id"]] > 1 or any(not (読める(lo) and 読める(hi)) or int(lo) > int(hi)
                                                             for lo, hi in e.values())
        if dame:
            betsu += 1
        elif any(int(lo) == int(hi) for lo, hi in e.values()):
            haba0 += 1
        else:
            nokoru.append(r)
    assert res["別枠に回った行"] == betsu
    assert res["幅 0 の行"] == haba0
    assert res["升目に入った行"] == len(nokoru)
    assert len(rows) == res["升目に入った行"] + res["幅 0 の行"] + res["別枠に回った行"]

    for k in res["かたまり"]:
        mine = [r for r in nokoru if r["項目"] == k["項目"] and (not kagi or r["範囲でない欄"] == k["範囲でない欄"])]
        cells = [c for c in res["升目"] if c["項目"] == k["項目"] and c["範囲でない欄"] == k["範囲でない欄"]]
        assert len(cells) == k["升目の数"]
        axes = [a["軸"] for a in k["軸"]]
        hashi = {a["軸"]: (int(a["下の端"]), int(a["上の端"])) for a in k["軸"]}
        for p in itertools.product(range(-1, 10), repeat=len(axes)):
            pt = dict(zip(axes, p))
            # 点に当たる行を 1 行ずつ数える(軸を書かない行はその軸の全部に当たる)
            ataru = sorted(r["行の id"] for r in mine
                           if all(a not in r["_端"] or int(r["_端"][a][0]) <= pt[a] < int(r["_端"][a][1]) for a in axes))
            hairu = [c for c in cells
                     if all(int(m["下の端"]) <= pt[m["軸"]] < int(m["上の端"]) for m in c["升目"])]
            naka = all(hashi[a][0] <= pt[a] < hashi[a][1] for a in axes)
            assert len(hairu) == (1 if naka and mine else 0)
            if hairu:
                assert hairu[0]["行の数"] == len(ataru)
                assert hairu[0]["行の id"] == ataru
                assert hairu[0]["区分"] == ("A" if len(ataru) == 1 else "B" if not ataru else "C")
            else:
                # 端の外の点に当たる行は、外に出た軸に端を書いていない行だけ
                soto = [a for a in axes if not hashi[a][0] <= pt[a] < hashi[a][1]]
                assert all(a not in r["_端"] for r in mine if r["行の id"] in ataru for a in soto)

    # 行の順を入れ替えても同じ指紋
    mazeta = list(rows)
    rnd.shuffle(mazeta)
    res2 = M.run(to_text(mazeta), JIKU, kagi)
    assert M.sha(M.to_json(res2)) == M.sha(M.to_json(res))
