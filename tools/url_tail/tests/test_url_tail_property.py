"""url_tail の性質テスト(hypothesis)。README「いつも成り立つこと」の 1 文をそのまま検査にする。

いつも成り立つこと: 別枠に回らなかった行の区分は、その行の説明の字・URL の字・登録した拡張子の 3 つだけで決まり
(ほかの行にも入力の行の順にも依らない)、区分 (A)〜(F) の行の数の合計と別枠に回った行の数を足すと、行の表の行数に戻る。

期待する区分は、道具の関数を使わずに、テストの中で URL の末尾の名と字の中の名を素の字の操作で取り出して決める。
derandomize=True で毎回同じ入力列を使い、database=None で見つけた例を保存しない。
"""
from __future__ import annotations

import csv
import io
import sys
from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import url_tail as M  # noqa: E402

NAME = st.sampled_from(["a", "b_1", "c-2", "D"])
EXT = st.sampled_from([".pdf", ".PDF", ".html", ".htm", ".xlsx", ""])
SEP = st.sampled_from([" ", "(", ")", "、", " 表 "])


@st.composite
def 説明(draw):
    parts = [draw(st.sampled_from(["資料", "一覧", "x"]))]
    for _ in range(draw(st.integers(0, 2))):
        parts += [draw(SEP), draw(NAME) + draw(EXT)]
    return "".join(parts)


@st.composite
def url(draw):
    k = draw(st.integers(0, 5))
    if k == 0:
        return ""
    scheme = draw(st.sampled_from(["https", "http", "https", "ftp"]))
    host = draw(st.sampled_from(["h.example", "g.example", ""]))
    dirs = "".join("/" + draw(st.sampled_from(["d", "e%20f"])) for _ in range(draw(st.integers(0, 2))))
    last = "/" if k == 1 else "/" + draw(NAME) + draw(EXT)
    q = draw(st.sampled_from(["", "", "?v=1", "#s"]))
    return f"{scheme}://{host}{dirs}{last}{q}"


@st.composite
def 表(draw):
    n = draw(st.integers(0, 8))
    rows = [{"行の id": draw(st.sampled_from([f"i{j}", f"i{j}", "dup"])), "項目": draw(st.sampled_from(["p", "q"])),
             "説明の字": draw(説明()), "URL の字": draw(url()), "出典": draw(st.sampled_from(["メモ", "メモ", ""]))}
            for j in range(n)]
    exts = draw(st.lists(st.sampled_from([".pdf", ".html", ".htm", ".xlsx"]), min_size=0, max_size=4, unique=True))
    return rows, exts


def to_text(head, rows):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(head)
    for r in rows:
        w.writerow([r[h] for h in head])
    return buf.getvalue()


def 期待(rows, exts):
    """道具を使わずに、別枠と区分を決める。"""
    ids = {}
    for r in rows:
        ids[r["行の id"]] = ids.get(r["行の id"], 0) + 1
    out, betsu = {}, 0
    for r in rows:
        u = r["URL の字"]
        if r["出典"] == "" or ids[r["行の id"]] > 1:
            betsu += 1
            continue
        if u:
            scheme, rest = u.split("://", 1)
            host = rest.split("/", 1)[0]
            if scheme not in ("http", "https") or host == "":
                betsu += 1
                continue
            path = "/" + rest.split("/", 1)[1] if "/" in rest else ""
            path = path.split("#")[0].split("?")[0]
            tail = "" if path.endswith("/") or path == "" else path.rsplit("/", 1)[1]
        # 字の中の名: 英数字と _ - . の続きを 1 字ずつ切り出す
        words, cur = [], ""
        for ch in r["説明の字"] + " ":
            if (ch.isascii() and ch.isalnum()) or ch in "_-.":
                cur += ch
            else:
                if cur:
                    words.append(cur)
                cur = ""
        names = [w for w in words if any(w.endswith(e) and len(w) > len(e) for e in exts)]
        if not u:
            k = "D" if names else "F"
        elif tail == "":
            k = "C"
        elif not names:
            k = "E"
        else:
            k = "A" if tail in names else "B"
        out[k] = out.get(k, 0) + 1
    return out, betsu


@settings(max_examples=300, derandomize=True, database=None, deadline=None)
@given(t=表(), data=st.data())
def test_区分は行の字と登録だけで決まり行の順に依らない(t, data):
    rows, exts = t
    kaku = [{"拡張子": e, "理由": "r", "出典": "メモ"} for e in exts]
    gt = to_text(M.GYOU_HEAD, rows)
    kt = to_text(M.KAKU_HEAD, kaku)
    res = M.run(gt, kt)
    want, betsu = 期待(rows, exts)
    got = {k: v["行の数"] for k, v in res["区分"].items() if v["行の数"]}
    assert got == want
    gyou_betsu = sum(1 for b in res["別枠"] if b["表"] == "行の表")
    assert gyou_betsu == betsu
    assert sum(got.values()) + gyou_betsu == len(rows)
    perm = data.draw(st.permutations(rows))
    res2 = M.run(to_text(M.GYOU_HEAD, perm), kt)
    assert M.sha(M.to_csv(res2)) == M.sha(M.to_csv(res)) and M.sha(M.to_json(res2)) == M.sha(M.to_json(res))
