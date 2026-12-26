"""合成の実行記録を書く手伝い(道具の本体ではない)。架空のバックアップを 12 回取った記録。

gousei/kiroku.jsonl  区分 4 値・補助の印 4 つ・別枠 2 つがどれも出る並び。指紋は「合成 A」などの字の sha256

  python make_fixtures.py
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def h(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


A, B, C = h("合成 A"), h("合成 B"), h("合成 C")


def rec(t, st, fp):
    return json.dumps({"run_at": t, "status": st, "sha256": fp}, ensure_ascii=False)


LINES = [
    rec("2030-01-01T00:00:00+00:00", "ok", A),        # 1 初出
    rec("2030-01-02T00:00:00+00:00", "ok", A),        # 2 直前と同じ
    rec("2030-01-03T00:00:00+00:00", "ok", B),        # 3 初出
    rec("2030-01-04T00:00:00+00:00", "failed", None),  # 4 指紋なし
    rec("2030-01-05T00:00:00+00:00", "ok", B),        # 5 直前と同じ(直前の回が指紋なし)
    rec("2030-01-06T09:00:00+09:00", "ok", A),        # 6 戻り(回 2 へ)
    rec("2030-01-06T09:00:00+09:00", "ok", C),        # 7 初出(時刻の字が直前と同じ)
    rec("2030-01-08T00:00:00+00:00", "ok", B),        # 8 戻り(回 5 へ)
    rec("2030-01-09T00:00:00+00:00", "ok", C.upper()),  # 9 初出(字のまま比べる。大文字なので C と別)
    '{"run_at": "2030-01-10T00:00:00+00:00", "status": "ok", ',  # 10 別枠(読めない)
    "[1, 2]",                                        # 11 別枠(オブジェクトでない)
    rec("2030-01-12T00:00:00+00:00", "ok", ""),       # 12 指紋なし(状態 ok と食い違う)
]

if __name__ == "__main__":
    d = HERE / "gousei"
    d.mkdir(exist_ok=True)
    (d / "kiroku.jsonl").write_text("\n".join(LINES) + "\n", encoding="utf-8")
    print("gousei/kiroku.jsonl", len(LINES), "行")
