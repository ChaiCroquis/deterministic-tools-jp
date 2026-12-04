"""いつも成り立つこと(README の 1 文)を、乱数で作った置き場と記録の表で確かめる。

「どの読み方でも、置き場のファイルは 1 本残らず A・B・D のどれか 1 つに入り、行に載る取り直した字はそのファイルの
  バイト列の sha256 と 1 字も違わず、D の行は、どの記録の字とも当たらないファイルにだけ出る。」

照合の側は、道具の関数を使わずにここで別に書く(ファイルごとに、当たる記録を集合で数える)。
"""
from __future__ import annotations

import hashlib
import sys
import tempfile
from pathlib import Path

from hypothesis import given, settings, strategies as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import seal_recount as sr  # noqa: E402

NAMES = ["a.bin", "b.bin", "c.bin", "e.dat", "sub/d.bin"]
BODIES = [b"", b"x", b"y", b"x\n", b"\x00\xff"]
PLACES = ["p", "q"]
WORDS = [hashlib.sha256(b).hexdigest() for b in BODIES] + [hashlib.sha256(b"doko ni mo nai").hexdigest()]

file_st = st.dictionaries(st.tuples(st.sampled_from(PLACES), st.sampled_from(NAMES)), st.sampled_from(BODIES), min_size=1, max_size=7)
rec_st = st.tuples(st.sampled_from(["", "p", "q"]), st.sampled_from(["", "a.bin", "b.bin", "sub/d.bin", "nai.bin"]),
                   st.sampled_from(WORDS), st.sampled_from([64, 64, 12, 1]), st.booleans())
reading_st = st.tuples(st.booleans(), st.booleans(), st.booleans())


def expected(files, recs, head, fold, every):
    """別に書いた照合: ファイルごとの区分(A / B / D)と、記録ごとの区分(A / B / C / 当て先なし)。"""
    taken = {k: hashlib.sha256(v).hexdigest() for k, v in files.items()}

    def hit(word, t):
        w = word.lower() if fold else word
        return w == t or (head and len(w) < 64 and t[:len(w)] == w)

    f_same = {k: False for k in files}
    f_diff = {k: False for k in files}
    r_cls = {}
    for rid, place, name, word in recs:
        cand = [k for k in files if (not place or k[0] == place)]
        if name:
            cand = [k for k in cand if k[1] == name]
            if not cand:
                r_cls[rid] = "C"
                continue
            for k in cand:
                if hit(word, taken[k]):
                    f_same[k] = True
                else:
                    f_diff[k] = True
            r_cls[rid] = "A" if all(hit(word, taken[k]) for k in cand) else "B"
        elif not every:
            r_cls[rid] = "-"
        else:
            got = [k for k in cand if hit(word, taken[k])]
            for k in got:
                f_same[k] = True
            r_cls[rid] = "A" if got else "C"
    f_cls = {k: ("B" if f_diff[k] else "A" if f_same[k] else "D") for k in files}
    return taken, f_cls, r_cls


@settings(max_examples=200, derandomize=True, database=None, deadline=None)
@given(file_st, st.lists(rec_st, max_size=8), st.lists(reading_st, min_size=1, max_size=2, unique=True))
def test_every_file_falls_in_exactly_one_class(files, raw_recs, raw_readings):
    recs = []
    for i, (place, name, word, length, upper) in enumerate(raw_recs):
        w = word[:length]
        recs.append((f"r{i:02d}", place, name, w.upper() if upper else w))
    records = [{"記録のid": rid, "記録の在り所": "k.json", "置き場": place, "ファイル": name, "指紋の字": word,
                "記録の種類": "履歴", "出典": f"k.json L{i + 1}"} for i, (rid, place, name, word) in enumerate(recs)]
    readings = [{"読み方のid": f"Y{i}", "頭の一致で当てる": "はい" if h else "いいえ", "英字の大小を寄せる": "はい" if f else "いいえ",
                 "名前の無い記録を全ファイルに当てる": "はい" if e else "いいえ", "出典": "私の登録"} for i, (h, f, e) in enumerate(raw_readings)]
    with tempfile.TemporaryDirectory() as tmp:
        for (place, name), body in files.items():
            q = Path(tmp) / place / name
            q.parent.mkdir(parents=True, exist_ok=True)
            q.write_bytes(body)
        places = [{"置き場": p, "ディレクトリ": p, "下の階層を辿る": "はい", "数えない名前": "", "出典": "t.md L1"}
                  for p in PLACES if (Path(tmp) / p).is_dir()]
        scanned, side = sr.scan(places, tmp)
    assert side == []
    res = sr.judge(records, scanned, readings)
    for (h, f, e), b in zip(raw_readings, res["読み方ごと"]):
        taken, f_cls, r_cls = expected(files, recs, h, f, e)
        got_files = {}
        for x in b["行"]:
            if x["取り直した字"]:
                key = (x["置き場"], x["ファイル"])
                assert x["取り直した字"] == taken[key]                                  # 字はバイト列の sha256 のまま
                got_files.setdefault(key, set()).add(x["区分"])
        assert set(got_files) == set(files)                                           # 1 本残らず行に出る
        for key, seen in got_files.items():
            want = f_cls[key]
            assert ("D" in seen) == (want == "D") and (seen == {"D"} or "D" not in seen)   # D は記録の当たらないファイルだけ
            assert ("B" in seen) == (want == "B")
        ps = b["置き場の側"]
        assert (ps["A"], ps["B"], ps["D"]) == tuple(sum(1 for v in f_cls.values() if v == c) for c in "ABD")
        assert ps["A"] + ps["B"] + ps["D"] == ps["ファイル"] == len(files)
        rs = b["記録の側"]
        assert (rs["A"], rs["B"], rs["C"], rs["当て先を持たない"]) == tuple(sum(1 for v in r_cls.values() if v == c) for c in "ABC-")
