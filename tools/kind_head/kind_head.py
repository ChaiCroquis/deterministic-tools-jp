"""kind_head — ファイルの台帳の種類・拡張子の字・先頭のバイトの印を、行ごとに 3 列で並べる。

各ファイルの先頭の決まったバイト数(HEAD_BYTES)だけを読み、登録した前置き(先頭の BOM・空白・閉じた
html の注釈)を飛ばして、登録した印と字のまま照らす。中身の正しさは判定しない。zip の中も PDF の中も
見ない。文字コードを当てない。台帳の種類を書き直さない。ネットに取りに行かない。標準ライブラリのみ。

    python kind_head.py list   --manifest sources_manifest.json --base DIR [--under sources] [--out list.csv]
    python kind_head.py table  --list list.csv [--base DIR] [--out DIR]
    python kind_head.py verify --list list.csv [--base DIR]

終了コード: 0 成功 / 2 入力の不備 / 3 verify の検算に落ちた
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import sys
from pathlib import Path, PurePosixPath

HEAD_BYTES = 1024

# 登録した印(印のバイト列, 印の種類)。DOCTYPE の大小は 2 つ登録して扱う。寄せる回では bytes.lower() で比べる
MARKS: list[tuple[bytes, str]] = [
    (b"%PDF-", "pdf"),
    (b"PK\x03\x04", "zip"),
    (b"PK\x05\x06", "zip"),
    (b"PK\x07\x08", "zip"),
    (b"<!DOCTYPE", "html"),
    (b"<!doctype", "html"),
    (b"<html", "html"),
    (b"<?xml", "xml"),
]

# 台帳の種類の字・拡張子の字 → 照らす先の印の種類(字のまま引く。大文字と小文字を寄せない)
NAME_TO_MARK = {
    "pdf": "pdf",
    "zip": "zip", "xlsx": "zip", "docx": "zip", "pptx": "zip",
    "html": "html", "htm": "html",
    "xml": "xml",
}

# 飛ばしてよい前置き
BOM = b"\xef\xbb\xbf"
SPACE = b" \t\r\n"
COMMENT_OPEN, COMMENT_CLOSE = b"<!--", b"-->"
SKIP_BOM, SKIP_SPACE, SKIP_COMMENT, SKIP_OPEN = "BOM", "空白", "注釈", "注釈が閉じない"

# 一致の区分
CAT_ALL = "3 つ揃う"
CAT_DEEP = "印が奥にある"
CAT_DIFF = "ずれる"
CAT_NOLEDGER = "台帳に種類なし"
CAT_NOMARK = "印に当たらない"
CAT_UNREAD = "読めない"
CATS = [CAT_ALL, CAT_DEEP, CAT_DIFF, CAT_NOLEDGER, CAT_NOMARK, CAT_UNREAD]

EQ, NE, EMPTY, UNREG = "一致", "違う", "空", "登録に無い字"


class InputError(Exception):
    pass


def skip_prefix(head: bytes) -> tuple[int, list[str]]:
    """登録した前置きを飛ばした位置と、飛ばした区分の並び(続く同じ区分は 1 つにまとめる)を返す。"""
    pos, seen = 0, []

    def add(k: str) -> None:
        if not seen or seen[-1] != k:
            seen.append(k)

    if head.startswith(BOM):
        pos = len(BOM)
        add(SKIP_BOM)
    while pos < len(head):
        if head[pos] in SPACE:
            pos += 1
            add(SKIP_SPACE)
        elif head.startswith(COMMENT_OPEN, pos):
            end = head.find(COMMENT_CLOSE, pos + len(COMMENT_OPEN))
            if end < 0:
                add(SKIP_OPEN)
                break
            pos = end + len(COMMENT_CLOSE)
            add(SKIP_COMMENT)
        else:
            break
    return pos, seen


def find_mark(head: bytes, pos: int, fold: bool) -> tuple[bytes, str] | None:
    best = None
    for mark, kind in MARKS:
        part = head[pos:pos + len(mark)]
        ok = part.lower() == mark.lower() if fold else part == mark
        if ok and (best is None or len(mark) > len(best[0])):
            best = (mark, kind)
    return best


def ext_of(path: str) -> str:
    name = PurePosixPath(path.replace("\\", "/")).name
    return name.rsplit(".", 1)[1] if "." in name.lstrip(".") else ""


def compare(name: str, mark_kind: str | None) -> str:
    if name == "":
        return EMPTY
    if name not in NAME_TO_MARK:
        return UNREG
    return EQ if NAME_TO_MARK[name] == mark_kind else NE


def category(ledger: str, mark_kind: str | None, offset: int, lv: str, ev: str) -> str:
    if mark_kind is None:
        return CAT_NOMARK
    if ledger == "":
        return CAT_NOLEDGER
    if lv != EQ or ev != EQ:
        return CAT_DIFF
    return CAT_DEEP if offset > 0 else CAT_ALL


def judge(head: bytes | None, path: str, ledger: str, fold: bool) -> dict:
    ext = ext_of(path)
    if head is None:
        return {"ext": ext, "mark_kind": "", "mark": "", "offset": "", "skipped": "",
                "ledger_vs_mark": "", "ext_vs_mark": "", "category": CAT_UNREAD}
    pos, seen = skip_prefix(head)
    m = find_mark(head, pos, fold)
    mk = m[1] if m else None
    lv, ev = compare(ledger, mk), compare(ext, mk)
    return {"ext": ext, "mark_kind": mk or "", "mark": head[pos:pos + len(m[0])].decode("latin-1") if m else "",
            "offset": pos if m else "", "skipped": "・".join(seen) or "なし",
            "ledger_vs_mark": lv if m else "", "ext_vs_mark": ev if m else "",
            "category": category(ledger, mk, pos, lv, ev)}


def read_head(p: Path) -> bytes | None:
    try:
        with open(p, "rb") as f:
            return f.read(HEAD_BYTES)
    except OSError:
        return None


def analyse(items: list[dict], base: Path) -> list[dict]:
    out = []
    for it in items:
        head = read_head(base / it["path"])
        row = {"path": it["path"], "ledger_kind": it.get("kind", ""), "source": it.get("source", "")}
        row.update(judge(head, it["path"], row["ledger_kind"], fold=False))
        row["folded_category"] = judge(head, it["path"], row["ledger_kind"], fold=True)["category"]
        out.append(row)
    return out


def counts(rows: list[dict], key: str = "category") -> dict[str, int]:
    c = {k: 0 for k in CATS}
    for r in rows:
        c[r[key]] += 1
    return c


COLS = ["path", "ledger_kind", "ext", "mark_kind", "mark", "offset", "skipped",
        "ledger_vs_mark", "ext_vs_mark", "category", "folded_category", "source"]


def to_csv(rows: list[dict]) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(COLS)
    for r in rows:
        w.writerow([repr(r[c])[1:-1] if c == "mark" else r[c] for c in COLS])
    return buf.getvalue()


def load_list(p: Path) -> list[dict]:
    try:
        text = p.read_text(encoding="utf-8")
    except OSError as e:
        raise InputError(f"一覧が読めない: {p} ({e})")
    rows = list(csv.DictReader(io.StringIO(text)))
    if not rows or "path" not in rows[0]:
        raise InputError("一覧に path の列が無い")
    return [{"path": r["path"], "kind": r.get("kind") or "", "source": r.get("source") or ""} for r in rows]


def from_manifest(manifest: dict, base: Path, under: str) -> list[dict]:
    """manifest の datasets.{key}.dir と entries[name, kind] から一覧を作る。種類は entries の kind の字のまま。"""
    ds = manifest.get("datasets")
    if not isinstance(ds, dict):
        raise InputError("manifest に datasets が無い")
    root = base / under
    if not root.is_dir():
        raise InputError(f"フォルダが無い: {root}")
    items = []
    for f in sorted(p for p in root.rglob("*") if p.is_file()):
        rel = f.relative_to(base).as_posix()
        key, best = "", ""
        for k, d in ds.items():
            dd = str(d.get("dir", "")).rstrip("/")
            if dd and rel.startswith(dd + "/") and len(dd) > len(best):
                key, best = k, dd
        kind = ""
        if key:
            for e in ds[key].get("entries", []) or []:
                if e.get("name") == f.name:
                    kind = str(e.get("kind", ""))
        items.append({"path": rel, "kind": kind, "source": key})
    return items


def verify(rows: list[dict], items: list[dict], base: Path) -> list[tuple[bool, str]]:
    res = [(len(rows) == len(items), "行の数 = 一覧の行の数"),
           (sum(counts(rows).values()) == len(rows), "区分の数の和 = 行の数")]
    ok = True
    for r in rows:
        if r["mark_kind"]:
            head = read_head(base / r["path"]) or b""
            mark = r["mark"].encode("latin-1")
            ok &= (r["offset"] + len(mark) <= HEAD_BYTES and head[r["offset"]:r["offset"] + len(mark)] == mark
                   and (mark, r["mark_kind"]) in MARKS)
    res.append((ok, "印の字 = 読み直した先頭の、その位置の字"))
    ok = all((r["offset"] > 0) == (r["skipped"] != "なし") for r in rows if r["mark_kind"])
    res.append((ok, "印が奥にある ⇔ 前置きを飛ばした"))
    return res


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="kind_head")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("list")
    a.add_argument("--manifest", required=True)
    a.add_argument("--base", required=True)
    a.add_argument("--under", default="sources")
    a.add_argument("--out")
    for name in ("table", "verify"):
        b = sub.add_parser(name)
        b.add_argument("--list", required=True)
        b.add_argument("--base")
        if name == "table":
            b.add_argument("--out")
    ns = ap.parse_args(argv)
    try:
        if ns.cmd == "list":
            try:
                m = json.loads(Path(ns.manifest).read_text(encoding="utf-8"))
            except (OSError, ValueError) as e:
                raise InputError(f"manifest が読めない: {e}")
            items = from_manifest(m, Path(ns.base), ns.under)
            buf = io.StringIO()
            w = csv.DictWriter(buf, fieldnames=["path", "kind", "source"], lineterminator="\n")
            w.writeheader()
            w.writerows(items)
            if ns.out:
                Path(ns.out).write_text(buf.getvalue(), encoding="utf-8")
            else:
                sys.stdout.write(buf.getvalue())
            print(f"ファイル {len(items)}、台帳に種類の字あり {sum(1 for i in items if i['kind'])}", file=sys.stderr)
            return 0
        lp = Path(ns.list)
        items = load_list(lp)
        base = Path(ns.base) if ns.base else lp.parent
        rows = analyse(items, base)
    except InputError as e:
        print(f"入力の不備: {e}", file=sys.stderr)
        return 2
    if ns.cmd == "verify":
        res = verify(rows, items, base)
        for ok, what in res:
            print(("OK " if ok else "NG ") + what)
        return 0 if all(ok for ok, _ in res) else 3
    text = to_csv(rows)
    if ns.out:
        d = Path(ns.out)
        d.mkdir(parents=True, exist_ok=True)
        (d / "kind_head.csv").write_text(text, encoding="utf-8")
        (d / "kind_head.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    else:
        sys.stdout.write(text)
    c, f = counts(rows), counts(rows, "folded_category")
    print(f"ファイル {len(rows)}、" + "、".join(f"{k} {v}" for k, v in c.items()), file=sys.stderr)
    print("大小を寄せた回: " + "、".join(f"{k} {v}" for k, v in f.items()), file=sys.stderr)
    print("sha256 " + hashlib.sha256(text.encode("utf-8")).hexdigest(), file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
