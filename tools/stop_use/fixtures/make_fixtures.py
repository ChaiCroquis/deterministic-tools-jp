"""合成 fixture を作り直す。ソース 4 本(架空の段と文)と、4 表(止める文 / 回の台帳 / 段の登録 / 伏せる字の登録)。

実在の記録は入っていない。パスも合成(gousei_no_okiba)。ソースは字として読むだけなので、
走らせれば必ず落ちる行(1 / 0)をわざと入れてある(読むだけであることの確かめ)。
使い方: python fixtures/make_fixtures.py
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import stop_use as SU  # noqa: E402

SRC = {
    "kumitate.py": '''1 / 0  # 字として読むだけ。走らせれば、ここで必ず落ちる


def yomu(rows):
    assert rows, "行が無い"
    print("読んだ行:", len(rows)); assert len(rows) < 1000
    return rows


def awaseru(a, b):
    bad = sum(1 for x, y in zip(a, b) if x != y)
    assert bad == 0
    return bad


def narabi(keys):
    assert (
        keys == sorted(keys)
    ), "並びが崩れている"
''',
    "shirabe.py": '''def kensa(bad, name):
    assert bad == 0, f"不一致が {bad} 件在る"
    if not name:
        raise ValueError("名前が空のまま渡された")
    return True


def kasanari(probs):
    assert not probs, probs[:3]
''',
    "nagashi.py": '''def dan(name, rc, out):
    if rc != 0:
        raise RuntimeError(f"{name} の段で止まった:" + chr(10) + out)


def matome(rc, out):
    if rc != 0:
        raise RuntimeError("まとめの段で止まった:\\n" + out)
    assert rc == 0
''',
    "okiba.py": '''class Tana:
    def ireru(self, k):
        if k is None:
            raise KeyError("鍵が無いまま棚に入れた")

        def naka():
            assert k
        return naka

    def akeru(self, p):
        if not p:
            raise OSError("himitsu_no_tana が開かない")


assert Tana
''',
}

P = 'C:\\gousei_no_okiba\\sagyou\\'
TB = "Traceback (most recent call last):"


def run_rows() -> list[list[str]]:
    p = P
    return [
        ["R01", "ok", "", "合成の履歴 L1"],
        ["R02", "failed", "\n".join(["まとめの段で止まった:", "読んだ行: 12", TB,
                                     f'  File "{p}kumitate.py", line 9, in awaseru',
                                     "    assert bad == 0", "AssertionError", ""]), "合成の履歴 L2"],
        ["R03", "failed", "\n".join(["まとめの段で止まった:", TB,
                                     f'  File "{p}shirabe.py", line 2, in kensa',
                                     '    assert bad == 0, f"不一致が {bad} 件在る"',
                                     "AssertionError: 不一致が 3 件在る", ""]), "合成の履歴 L3"],
        ["R04", "failed", "\n".join(["    assert not probs, probs[:3]", "AssertionError: ['a', 'b']"]),
         "合成の履歴 L4"],
        ["R05", "ok", "\n".join(["点検の出力: 次の文を通った", "    assert rc == 0"]), "合成の履歴 L5"],
        ["R06", "failed", "\n".join(["仕上げ の段で止まった:", "何かが違う"]), "合成の履歴 L6"],
        ["R07", "failed", "\n".join([TB, f'  File "{p}kumitate.py", line 5, in yomu',
                                     "AssertionError: 行が無い"]), "合成の履歴 L7"],
        ["R08", "failed", "\n".join([TB, f'  File "{p}betsu_no_namae.py", line 30, in <module>',
                                     "    assert Tana", "AssertionError"]), "合成の履歴 L8"],
        ["R09", "failed", "    assert k", "合成の履歴 L9"],
        ["R09", "failed", "    assert bad == 0", "合成の履歴 L10"],
        ["R10", "failed", "    assert rc == 0", ""],
        ["R11", "failed", "まとめの段で止まった:\n" + "x" * 28, "合成の履歴 L12"],
        ["R12", "ok", "", "合成の履歴 L13"],
        ["R13", "failed", "\n".join([TB, f'  File "{p}kumitate.py", line 6, in yomu',
                                     "    print(\"読んだ行:\", len(rows)); assert len(rows) < 1000",
                                     "AssertionError", "gousei_no_okiba の控え: himitsu"]), "合成の履歴 L14"],
    ]


def main() -> None:
    src = HERE / "src"
    src.mkdir(exist_ok=True)
    for name, body in SRC.items():
        (src / name).write_text(body, encoding="utf-8", newline="\n")
    stmts = SU.scan_files([src / n for n in SRC])
    # 別枠に回る行を手で足す(出典が空 / 文の字が空 / 同じ文が 2 行)
    stmts.append({"file": "tegaki.sql", "line": "3", "kind": "assert", "text": "CHECK (kensu >= 0)",
                  "consts": [], "func": "<module>", "source": ""})
    stmts.append({"file": "tegaki.sql", "line": "7", "kind": "raise", "text": "",
                  "consts": [], "func": "<module>", "source": "手書きの表 L2"})
    for _ in range(2):
        stmts.append({"file": "tegaki.sql", "line": "9", "kind": "assert", "text": "CHECK (gaku > 0)",
                      "consts": [], "func": "<module>", "source": "手書きの表 L3"})
    SU.write_stmts(stmts, HERE / "stmts.csv")
    with open(HERE / "runs.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(SU.RUN_COLS)
        w.writerows(run_rows())
    (HERE / "stages.csv").write_text(
        "file,stage,source\nkumitate.py,組立,合成の段の表 L1\nshirabe.py,調べ,合成の段の表 L2\n"
        "nagashi.py,流し,合成の段の表 L3\n", encoding="utf-8", newline="\n")
    (HERE / "hides.csv").write_text(
        'text,source\n"  File """,合成の登録 L1\ngousei_no_okiba,合成の登録 L2\nhimitsu_no_tana,合成の登録 L3\n',
        encoding="utf-8", newline="\n")
    print(f"wrote {len(SRC)} sources, {len(stmts)} statements, {len(run_rows())} runs")


if __name__ == "__main__":
    main()
