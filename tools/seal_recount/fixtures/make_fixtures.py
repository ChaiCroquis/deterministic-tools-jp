"""seal_recount の置き場の表を書き出す(道具の外。書くのはこのスクリプトだけで、道具は何も書かない)。

  python make_fixtures.py                      合成の表(gousei/)と崩した表(kowashita/)を書く
  python make_fixtures.py --okiba <dir>        合成の置き場(架空の名前のファイル)を <dir> の下に作る
  python make_fixtures.py --shutten <root>     <root>/sharoushi-rules の記録の欄を開いて shutten/kiroku.csv を起こす

合成の置き場のファイルは、改行の変換で字が替わらないように、置き場には入れずにその場で作る。
shutten/ の記録の表は、下の「欄の道」のとおりに欄を開いて字を写しただけで、JSON の中から指紋を探してはいない。
sharoushi-rules の側には何も書かない・スクリプトを走らせない。
"""
from __future__ import annotations

import csv
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RECORD_COLS = ("記録のid", "記録の在り所", "置き場", "ファイル", "指紋の字", "記録の種類", "出典")
PLACE_COLS = ("置き場", "ディレクトリ", "下の階層を辿る", "数えない名前", "出典")
READING_COLS = ("読み方のid", "頭の一致で当てる", "英字の大小を寄せる", "名前の無い記録を全ファイルに当てる", "出典")

# ---------------------------------------------------------------- 合成の置き場(架空の名前)
GOUSEI_FILES = {
    "genpon/hyou_a.xlsx": b"hyou a \x00\x01 v1",
    "genpon/hyou_b.xlsx": b"hyou b \x00\x02 v1",
    "genpon/sub/hyou_c.pdf": b"%PDF hyou c",
    "genpon/kae.pdf": b"%PDF kae ato",                # 記録は「替える前」の字
    "genpon/memo.html": b"<html>memo</html>",          # 記録に指紋が無い
    "genpon/utsushi_1.bin": b"onaji nakami",           # 中身が同じ 2 本
    "genpon/utsushi_2.bin": b"onaji nakami",
    "genpon/Thumbs.db": b"kazoenai",                   # 数えない名前
    "shutsuryoku/out.json": b'{"rows": 3}',
    "shutsuryoku/out.prev.json": b'{"rows": 2}',
    "shutsuryoku/old/x.json": b'{"rows": 1}',          # 下の階層(辿らない置き場)
}
KAE_MAE = b"%PDF kae mae"
OUT_FURUI = b'{"rows": 0}'


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def build_okiba(root: Path) -> None:
    for rel, data in GOUSEI_FILES.items():
        q = root / rel
        q.parent.mkdir(parents=True, exist_ok=True)
        q.write_bytes(data)


def gousei_tables():
    f = GOUSEI_FILES
    out = sha(f["shutsuryoku/out.json"])
    rec = [
        ("g01", "kiroku.json inputs.hyou_a.xlsx", "genpon", "hyou_a.xlsx", sha(f["genpon/hyou_a.xlsx"]), "最後の回の入力", "kiroku.json L3"),
        ("g02", "kiroku.json inputs.hyou_b.xlsx", "genpon", "hyou_b.xlsx", sha(f["genpon/hyou_b.xlsx"]).upper(), "最後の回の入力", "kiroku.json L4"),
        ("g03", "kiroku.json inputs.sub/hyou_c.pdf", "genpon", "sub/hyou_c.pdf", sha(f["genpon/sub/hyou_c.pdf"]), "最後の回の入力", "kiroku.json L5"),
        ("g04", "kiroku.json inputs.kae.pdf", "genpon", "kae.pdf", sha(KAE_MAE), "最後の回の入力", "kiroku.json L6"),
        ("g05", "kiroku.json inputs.nai.pdf", "genpon", "nai.pdf", sha(b"nai"), "最後の回の入力", "kiroku.json L7"),
        ("g06", "kiroku.json output.sha256", "shutsuryoku", "out.json", out, "最後の回の出力", "kiroku.json L9"),
        ("g07", "joukyou.md の 12 文字", "", "", out[:12], "文書の字", "joukyou.md L20"),
        ("g08", "rireki.jsonl 1 行目 sha256", "", "", sha(OUT_FURUI), "履歴", "rireki.jsonl L1"),
        ("g09", "rireki.jsonl 2 行目 sha256", "", "", out, "履歴", "rireki.jsonl L2"),
        ("g10", "out.json rows[0].meta.moto_sha256", "", "", sha(f["genpon/utsushi_1.bin"]), "行の欄", "out.json rows[0]"),
        ("g11", "out.json rows[1].meta.moto_sha256", "genpon", "", sha(f["genpon/hyou_a.xlsx"]), "行の欄", "out.json rows[1]"),
    ]
    places = [
        ("genpon", "genpon", "はい", "Thumbs.db", "tejun.md L4"),
        ("shutsuryoku", "shutsuryoku", "いいえ", "", "tejun.md L5"),
    ]
    readings = [
        ("Y1", "いいえ", "いいえ", "いいえ", "字のまま当てる読み方(私の登録)"),
        ("Y2", "はい", "はい", "はい", "寄せて当てる読み方(私の登録)"),
    ]
    return rec, places, readings


def kowashita_tables():
    rec, places, readings = gousei_tables()
    bad = [
        rec[0],                                                                     # 残る 1 行
        ("k02", "出典が空", "genpon", "hyou_b.xlsx", sha(b"x"), "最後の回の入力", ""),
        ("k03", "同じ id", "genpon", "hyou_a.xlsx", sha(b"x"), "履歴", "k.md L3"),
        ("k03", "同じ id", "genpon", "hyou_a.xlsx", sha(b"y"), "履歴", "k.md L4"),
        ("k05", "登録に無い種類", "genpon", "hyou_a.xlsx", sha(b"x"), "きのうの記録", "k.md L5"),
        ("k06", "16 進でない", "genpon", "hyou_a.xlsx", "zz" + sha(b"x")[2:], "履歴", "k.md L6"),
        ("k07", "65 文字", "genpon", "hyou_a.xlsx", sha(b"x") + "0", "履歴", "k.md L7"),
        ("k08", "空の字", "genpon", "hyou_a.xlsx", "", "履歴", "k.md L8"),
    ]
    places = places + [
        ("nai_okiba", "doko_ni_mo_nai", "はい", "", "k.md L10"),                    # 道が在らない
        ("sub_dake", "genpon/sub", "いいえ", "", "k.md L11"),                       # 同じファイルが 2 つの置き場に入る
        ("shutten_nashi", "shutsuryoku/old", "いいえ", "", ""),                     # 出典が空
    ]
    return bad, places, readings


def write(path: Path, cols, rows) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(cols)
        w.writerows(rows)


# ---------------------------------------------------------------- 出典つきの記録の表(欄の道)
SR = "sharoushi-rules"
OKIBA_OF = {"kyoukaikenpo": "原本_kyoukaikenpo", "koyou_kyufu": "原本_mhlw", "nenkin": "原本_nenkin"}   # sources_manifest.json の dir の欄
SHUTTEN_PLACES = [
    ("上流のJSON", f"{SR}/jp-payroll-mcp/src/data", "いいえ", "", f"{SR} README.md L18「`src/data/*.json` を読むだけ」"),
    ("原本_kyoukaikenpo", f"{SR}/sources/kyoukaikenpo", "いいえ", "", f"{SR} sources_manifest.json datasets.kyoukaikenpo.dir"),
    ("原本_mhlw", f"{SR}/sources/mhlw", "いいえ", "", f"{SR} sources_manifest.json datasets.koyou_kyufu.dir"),
    ("原本_nenkin", f"{SR}/sources/nenkin", "いいえ", "", f"{SR} sources_manifest.json datasets.nenkin.dir"),
    ("いちばん上", SR, "いいえ", "", f"{SR} README.md の構成表(L8〜L18)が並べる階層"),
]
SHUTTEN_READINGS = [
    ("Y1", "いいえ", "いいえ", "いいえ", "字のまま当てる読み方(私の登録)。名前の在る記録だけを、その名前のファイルに当てる"),
    ("Y2", "はい", "はい", "はい", "寄せて当てる読み方(私の登録)。名前の無い記録を置き場の全ファイルに当て、短い字は頭で当てる"),
]


def shutten_records(root: Path):
    base = root / SR
    man = json.loads((base / "manifest.json").read_text(encoding="utf-8"))
    rec = []
    for i, (name, word) in enumerate(man["steps"]["fetch"]["inputs"].items(), 1):
        where = f"manifest.json steps.fetch.inputs.{name}"
        rec.append((f"m-in-{i:02d}", where, "上流のJSON", name, word, "最後の回の入力", f"{SR} {where}"))
    i = 0
    for ds, files in man["steps"]["fetch"]["official_sources"].items():
        for name, word in files.items():
            i += 1
            where = f"manifest.json steps.fetch.official_sources.{ds}.{name}"
            rec.append((f"m-of-{i:02d}", where, OKIBA_OF[ds], name, word, "最後の回の入力", f"{SR} {where}"))
    out_name = man["output"]["path"].replace("\\", "/").split("/")[-1]          # output.path の最後の名前
    rec.append(("m-out-01", "manifest.json output.sha256", "いちばん上", out_name, man["output"]["sha256"], "最後の回の出力",
                f"{SR} manifest.json output.sha256(名前は output.path の最後の部分)"))
    lines = (base / "CHANGELOG.jsonl").read_text(encoding="utf-8").splitlines()
    for n, line in enumerate(lines, 1):
        word = json.loads(line)["sha256"]
        if word is None:
            continue                                                            # sha256 の欄が null の行は起こさない
        where = f"CHANGELOG.jsonl L{n} sha256"
        rec.append((f"h-{n:02d}", where, "", "", word, "履歴", f"{SR} {where}"))
    rows = json.loads((base / "rules_unified.json").read_text(encoding="utf-8"))["rows"]
    for n, row in enumerate(rows):
        if "xlsx_sha256" not in row["meta"]:
            continue
        where = f"rules_unified.json rows[{n}].meta.xlsx_sha256"
        rec.append((f"r-{n:04d}", where, "", "", row["meta"]["xlsx_sha256"], "行の欄", f"{SR} {where}"))
    ext = json.loads((base / "sources/kyoukaikenpo/extracted.json").read_text(encoding="utf-8"))
    for n, f in enumerate(ext["files"]):
        where = f"sources/kyoukaikenpo/extracted.json files[{n}].sha256"
        rec.append((f"x-{n + 1:02d}", where, "原本_kyoukaikenpo", f["file"], f["sha256"], "抽出の控え",
                    f"{SR} {where}(名前は files[{n}].file)"))
    line99 = (base / "STATUS_2026-09-20.md").read_text(encoding="utf-8").splitlines()[98]
    word = line99.split("最新 sha256 `")[1].split("…")[0]
    rec.append(("s-01", "STATUS_2026-09-20.md L99", "", "", word, "文書の字", f"{SR} STATUS_2026-09-20.md L99「最新 sha256 `{word}…`」"))
    return rec, len(rows), len(lines)


def main(argv: list[str]) -> int:
    if argv[:1] == ["--okiba"]:
        build_okiba(Path(argv[1]))
        print(f"wrote {len(GOUSEI_FILES)} files under {argv[1]}")
        return 0
    if argv[:1] == ["--shutten"]:
        rec, n_rows, n_lines = shutten_records(Path(argv[1]))
        write(HERE / "shutten" / "kiroku.csv", RECORD_COLS, rec)
        write(HERE / "shutten" / "okiba.csv", PLACE_COLS, SHUTTEN_PLACES)
        write(HERE / "shutten" / "yomikata.csv", READING_COLS, SHUTTEN_READINGS)
        print(f"shutten: 記録 {len(rec)} 行(統一行 {n_rows} 行・履歴 {n_lines} 行を開いた)")
        return 0
    rec, places, readings = gousei_tables()
    write(HERE / "gousei" / "kiroku.csv", RECORD_COLS, rec)
    write(HERE / "gousei" / "okiba.csv", PLACE_COLS, places)
    write(HERE / "gousei" / "yomikata.csv", READING_COLS, readings)
    rec, places, readings = kowashita_tables()
    write(HERE / "kowashita" / "kiroku.csv", RECORD_COLS, rec)
    write(HERE / "kowashita" / "okiba.csv", PLACE_COLS, places)
    write(HERE / "kowashita" / "yomikata.csv", READING_COLS, readings)
    print("wrote gousei/ kowashita/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
