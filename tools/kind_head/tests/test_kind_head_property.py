"""kind_head の性質テスト(hypothesis)。README「いつも成り立つこと」の 1 文をそのまま検査にする。

いつも成り立つこと: どのファイルでも、印が見つかったなら、先頭からその位置までは登録した前置き
(先頭の BOM・空白・閉じた html の注釈)だけでできていて、その位置からの字は登録した印のどれかと
字のまま同じであり、印が見つからなかったなら、前置きを飛ばした位置からはどの印も始まらず、区分は
ちょうど 1 つ付く。

前置きの読み飛ばしはテストの中で正規表現で別に書き、kind_head の関数を使わない。
derandomize=True で毎回同じ 300 通りを使う。database=None で見つけた例を保存しない。
"""
from __future__ import annotations

import re
import sys
import tempfile
from pathlib import Path

from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import kind_head as K  # noqa: E402

前置きの形 = re.compile(rb"(?:\xef\xbb\xbf)?(?:[ \t\r\n]|<!--.*?-->)*", re.S)
印の字 = [b"%PDF-", b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08", b"<!DOCTYPE", b"<!doctype", b"<html", b"<?xml"]

前置きの片 = st.sampled_from([b" ", b"\r\n", b"\t", b"<!-- x -->", b"<!--\r\n<?xml?>\r\n-->", b"<!-- ", b"\xef\xbb\xbf"])
本体の片 = st.one_of(st.sampled_from(印の字 + [b"<HTML>", b"PK", b"%PD", b"{", b"<!-", b"<"]), st.binary(max_size=6))


@st.composite
def 中身(draw: st.DrawFn) -> bytes:
    pre = b"".join(draw(st.lists(前置きの片, max_size=5)))
    body = b"".join(draw(st.lists(本体の片, max_size=4)))
    return pre + body


@settings(max_examples=300, derandomize=True, database=None, deadline=None,
          suppress_health_check=[HealthCheck.too_slow])
@given(data=中身(), ledger=st.sampled_from(["", "pdf", "html", "xlsx", "csv"]), name=st.sampled_from(["a.pdf", "b.html", "c.xlsx", "d", "e.CSV"]))
def test_いつも成り立つこと_印の前は前置きだけ_区分は1つ(data: bytes, ledger: str, name: str) -> None:
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / name
        p.write_bytes(data)
        r = K.analyse([{"path": name, "kind": ledger, "source": "s"}], Path(d))[0]
    head = data[:1024]
    end = 前置きの形.match(head).end()
    if r["mark_kind"]:
        off = r["offset"]
        assert 前置きの形.fullmatch(head[:off]) is not None
        assert off == end
        assert any(head[off:off + len(m)] == m for m in 印の字)
        assert r["mark"].encode("latin-1") in 印の字
    else:
        assert not any(head[end:end + len(m)] == m for m in 印の字)
    assert sum(1 for c in K.CATS if r["category"] == c) == 1
