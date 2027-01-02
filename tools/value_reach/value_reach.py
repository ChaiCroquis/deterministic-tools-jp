"""value_reach — 表の行ごとに、値の軸の端と帯の間の切れ目を並べ、端の外と切れ目の値をどの帯が受けるかを字の読みで並べる。

帯の比べ方(帯の下の値・上の値の欄の名、含むかの印、空の欄の意味、値の種類)は手書きの CSV で受け取る。
式を引く側のコードを import して走らせない。行を書き換えない。resolve / compute を呼ばない。ネットに取りに行かない。
外の値・切れ目を誤りとも収録漏れとも判定しない。標準ライブラリのみ。

終了コード: 0 成功 / 2 入力の不備 / 3 verify の検算に落ちた
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import sys
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path

OPEN = "開き"
NOCMP = "比べられない"
NONE = "どの帯も受けない"

CAT_ALL = "全部受ける"
CAT_EMPTY = "空の帯が受ける"
CAT_OUT = "外が止まる"
CAT_GAP = "切れ目が在る"
CAT_NOSPEC = "比べ方なし"
CATEGORIES = [CAT_ALL, CAT_EMPTY, CAT_OUT, CAT_GAP, CAT_NOSPEC]

COLUMNS = ["rule", "valid_from", "valid_to", "selector", "kind", "bands", "empty_bands", "behind_empty",
           "lower", "upper", "gaps", "overlaps", "probes", "category"]


class InputError(Exception):
    pass


@dataclass(frozen=True)
class Spec:
    kind: str
    lo: str
    hi: str
    lo_incl: str      # 含む / 含まない / 欄:<名>
    hi_incl: str
    type: str         # number / date
    lo_empty: str     # 開き / 比べられない
    hi_empty: str


@dataclass(frozen=True)
class Side:
    v: object | None  # None = 空の欄
    incl: bool


@dataclass(frozen=True)
class Band:
    pos: int          # 上から何番目か(1 始まり)
    lo: Side
    hi: Side

    @property
    def empty(self) -> bool:
        return self.lo.v is None and self.hi.v is None


# ---------- 入力 ----------
def load_spec(path: Path) -> list[Spec]:
    try:
        text = Path(path).read_text(encoding="utf-8-sig")
    except OSError as e:
        raise InputError(f"比べ方の表が読めない: {e}") from e
    out: list[Spec] = []
    need = ["kind", "lo", "hi", "lo_incl", "hi_incl", "type", "lo_empty", "hi_empty"]
    rd = csv.DictReader(io.StringIO(text))
    if rd.fieldnames is None or any(k not in rd.fieldnames for k in need):
        raise InputError(f"比べ方の表の列は {','.join(need)}")
    for r in rd:
        s = Spec(**{k: (r[k] or "").strip() for k in need})
        if s.type not in ("number", "date"):
            raise InputError(f"type は number か date: {s.kind}")
        for x in (s.lo_incl, s.hi_incl):
            if x not in ("含む", "含まない") and not x.startswith("欄:"):
                raise InputError(f"含むかの印は 含む / 含まない / 欄:<名>: {s.kind} {x}")
        for x in (s.lo_empty, s.hi_empty):
            if x not in (OPEN, NOCMP):
                raise InputError(f"空の欄の意味は {OPEN} か {NOCMP}: {s.kind} {x}")
        if any(o.kind == s.kind for o in out):
            raise InputError(f"同じ kind を 2 回書いた: {s.kind}")
        out.append(s)
    return out


def load_rows(path: Path) -> list[dict]:
    try:
        d = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as e:
        raise InputError(f"行が読めない: {e}") from e
    rows = d.get("rows") if isinstance(d, dict) else d
    if not isinstance(rows, list):
        raise InputError("行は list か {\"rows\": [...]} の形")
    return rows


def table_rows(rows: list[dict]) -> list[dict]:
    return [r for r in rows if isinstance(r, dict) and isinstance(r.get("payload"), dict)
            and r["payload"].get("kind") == "table" and isinstance(r["payload"].get("cells"), list)]


# ---------- 値 ----------
def to_value(x: object, typ: str) -> object:
    if typ == "date":
        try:
            return date.fromisoformat(str(x))
        except ValueError as e:
            raise InputError(f"日付の字でない: {x!r}") from e
    if isinstance(x, bool):
        raise InputError(f"数でない: {x!r}")
    try:
        return Decimal(str(x))
    except InvalidOperation as e:
        raise InputError(f"数でない: {x!r}") from e


def step(v: object, typ: str, n: int) -> object:
    return v + timedelta(days=n) if typ == "date" else v + n


def show(v: object) -> str:
    if isinstance(v, date):
        return v.isoformat()
    d = Decimal(v)
    return str(d.quantize(Decimal(1))) if d == d.to_integral_value() else format(d.normalize(), "f")


def _incl(cell: dict, mark: str) -> bool:
    if mark.startswith("欄:"):
        return bool(cell.get(mark[2:]))
    return mark == "含む"


def pick_spec(cells: list[dict], specs: list[Spec]) -> Spec | None:
    for s in specs:
        if cells and all(isinstance(c, dict) and s.lo in c and s.hi in c for c in cells):
            return s
    return None


def bands_of(cells: list[dict], s: Spec) -> list[Band]:
    out = []
    for i, c in enumerate(cells, 1):
        lo = None if c[s.lo] is None else to_value(c[s.lo], s.type)
        hi = None if c[s.hi] is None else to_value(c[s.hi], s.type)
        out.append(Band(i, Side(lo, _incl(c, s.lo_incl)), Side(hi, _incl(c, s.hi_incl))))
    return out


# ---------- 字の読み(上から順に見て最初に当たる帯) ----------
def hit(b: Band, v: object, s: Spec) -> bool | None:
    """帯 b が値 v を受けるか。空の欄が『比べられない』なら None。"""
    if b.lo.v is None:
        if s.lo_empty == NOCMP:
            return None
        lo_ok = True
    else:
        lo_ok = v >= b.lo.v if b.lo.incl else v > b.lo.v
    if b.hi.v is None:
        if s.hi_empty == NOCMP:
            return None
        hi_ok = True
    else:
        hi_ok = v <= b.hi.v if b.hi.incl else v < b.hi.v
    return lo_ok and hi_ok


def first_hit(bands: list[Band], v: object, s: Spec) -> str:
    for b in bands:
        h = hit(b, v, s)
        if h is None:
            return f"{NOCMP}(帯 {b.pos})"
        if h:
            return f"帯 {b.pos}" + ("(空の帯)" if b.empty else "")
    return NONE


# ---------- 端と切れ目 ----------
def _lo_key(b: Band) -> tuple:
    return (b.lo.v is not None, b.lo.v if b.lo.v is not None else 0, not b.lo.incl)


def _hi_max(a: Side, b: Side) -> Side:
    if a.v is None or b.v is None:
        return Side(None, True)
    if a.v != b.v:
        return a if a.v > b.v else b
    return Side(a.v, a.incl or b.incl)


def shape(bands: list[Band], s: Spec) -> dict:
    """字で端が書かれた帯(下限と上限の両方が空の帯を除く)の和の、端・切れ目・重なり・作る値。"""
    written = sorted([b for b in bands if not b.empty], key=_lo_key)
    res = {"lower": None, "upper": None, "gaps": [], "overlaps": 0, "probes": []}
    if not written:
        return res
    lower = written[0].lo
    cur = written[0].hi
    for b in written[1:]:
        if cur.v is None or b.lo.v is None or b.lo.v < cur.v or (b.lo.v == cur.v and b.lo.incl and cur.incl):
            res["overlaps"] += 1
        elif b.lo.v == cur.v:
            if not b.lo.incl and not cur.incl:
                res["gaps"].append((cur, b.lo))
        else:  # b.lo.v > cur.v
            contiguous = (s.type == "date" and cur.incl and b.lo.incl and step(cur.v, "date", 1) == b.lo.v)
            if not contiguous:
                res["gaps"].append((cur, b.lo))
        cur = _hi_max(cur, b.hi)
    res["lower"], res["upper"] = lower, cur
    if lower.v is not None:
        res["probes"].append(("下の外", lower.v if not lower.incl else step(lower.v, s.type, -1)))
    if cur.v is not None:
        res["probes"].append(("上の外", cur.v if not cur.incl else step(cur.v, s.type, 1)))
    for b in written:   # 空の欄を『比べられない』と読む帯: その帯の書かれた側の内側の値を 1 つ作る
        if b.lo.v is None and s.lo_empty == NOCMP and b.hi.v is not None:
            res["probes"].append(("空の欄", step(b.hi.v, s.type, -1)))
        elif b.hi.v is None and s.hi_empty == NOCMP and b.lo.v is not None:
            res["probes"].append(("空の欄", step(b.lo.v, s.type, 1)))
    for a, b in res["gaps"]:
        if not a.incl:
            v = a.v
        elif s.type == "date":
            v = step(a.v, "date", 1)
        else:
            v = (a.v + b.v) / 2
        res["probes"].append(("切れ目", v))
    return res


def _side_text(x: Side | None, empty: str = OPEN) -> str:
    if x is None or x.v is None:
        return empty
    return f"{show(x.v)}(" + ("含む" if x.incl else "含まない") + ")"


def read_row(r: dict, specs: list[Spec]) -> dict:
    cells = r["payload"]["cells"]
    base = {"rule": str(r.get("rule", "")), "valid_from": str(r.get("valid_from", "")),
            "valid_to": str(r.get("valid_to", "")),
            "selector": json.dumps(r.get("selector", {}), ensure_ascii=False, sort_keys=True, separators=(",", ":")),
            "bands": len(cells)}
    s = pick_spec(cells, specs)
    if s is None:
        return {**base, "kind": "", "empty_bands": 0, "behind_empty": 0, "lower": "", "upper": "",
                "gaps": 0, "overlaps": 0, "probes": "", "category": CAT_NOSPEC, "_probes": []}
    bands = bands_of(cells, s)
    sh = shape(bands, s)
    probes = [(what, v, first_hit(bands, v, s)) for what, v in sh["probes"]]
    first_empty = next((b.pos for b in bands if b.empty and s.lo_empty == OPEN and s.hi_empty == OPEN), None)
    behind = 0 if first_empty is None else len(bands) - first_empty
    if any(w == "切れ目" and h == NONE for w, _, h in probes):
        cat = CAT_GAP
    elif any(h == NONE or h.startswith(NOCMP) for _, _, h in probes):
        cat = CAT_OUT
    elif probes:
        cat = CAT_EMPTY
    else:
        cat = CAT_ALL
    return {**base, "kind": s.kind, "empty_bands": sum(1 for b in bands if b.empty), "behind_empty": behind,
            "lower": _side_text(sh["lower"], s.lo_empty), "upper": _side_text(sh["upper"], s.hi_empty),
            "gaps": len(sh["gaps"]), "overlaps": sh["overlaps"],
            "probes": "; ".join(f"{w} {show(v)}→{h}" for w, v, h in probes),
            "category": cat, "_probes": probes, "_bands": bands, "_spec": s}


def table(specs: list[Spec], rows: list[dict]) -> list[dict]:
    return [read_row(r, specs) for r in table_rows(rows)]


def summary(t: list[dict]) -> dict:
    return {c: sum(1 for r in t if r["category"] == c) for c in CATEGORIES}


def to_csv(t: list[dict]) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=COLUMNS, lineterminator="\n", extrasaction="ignore")
    w.writeheader()
    for r in t:
        w.writerow(r)
    return buf.getvalue()


def checks(t: list[dict], n_tables: int) -> list[tuple[bool, str]]:
    def outside_written(r: dict) -> bool:
        if "_bands" not in r:
            return True
        s = r["_spec"]
        return all(not hit(b, v, s) for _, v, _ in r["_probes"] for b in r["_bands"] if not b.empty)

    def receiver_ok(r: dict) -> bool:
        return all(h == NONE or h.startswith(NOCMP) or h.endswith("(空の帯)") for _, _, h in r["_probes"])

    def none_iff(r: dict) -> bool:
        if r["category"] == CAT_NOSPEC:
            return True
        return (r["gaps"] == 0 and r["lower"] == OPEN and r["upper"] == OPEN) == (len(r["_probes"]) == 0)

    return [
        (all(outside_written(r) for r in t), "作った値はどれも字の帯に入らない"),
        (all(receiver_ok(r) for r in t), "作った値を受けるのは空の帯か、どの帯も受けない"),
        (sum(summary(t).values()) == n_tables == len(t), "区分の行の数の和 = 表の行の数"),
        (all(none_iff(r) for r in t), "切れ目 0 で両端が開き ⇔ 作った値 0 個"),
    ]


def _line(t: list[dict], n_rows: int) -> str:
    s = summary(t)
    return f"行 {n_rows}、表の行 {len(t)}、" + "、".join(f"{c} {s[c]}" for c in CATEGORIES)


# ---------- CLI ----------
def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="value_reach")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("table", "verify"):
        p = sub.add_parser(name)
        p.add_argument("--spec", required=True)
        p.add_argument("--rows", required=True)
        if name == "table":
            p.add_argument("--out")
    a = ap.parse_args(argv)
    try:
        specs = load_spec(Path(a.spec))
        rows = load_rows(Path(a.rows))
        t = table(specs, rows)
    except InputError as e:
        print(f"入力の不備: {e}", file=sys.stderr)
        return 2
    if a.cmd == "verify":
        res = checks(t, len(table_rows(rows)))
        for ok, msg in res:
            print(("OK " if ok else "NG ") + msg)
        return 0 if all(ok for ok, _ in res) else 3
    text = to_csv(t)
    for r in t:
        print(f"{r['rule']} {r['valid_from']}: {r['category']}", file=sys.stderr)
    print(_line(t, len(rows)), file=sys.stderr)
    print("sha256 " + hashlib.sha256(text.encode("utf-8")).hexdigest(), file=sys.stderr)
    if a.out:
        out = Path(a.out)
        out.mkdir(parents=True, exist_ok=True)
        (out / "value_reach.csv").write_text(text, encoding="utf-8")
        js = {"summary": summary(t), "rows": [{k: r[k] for k in COLUMNS} for r in t]}
        (out / "value_reach.json").write_text(json.dumps(js, ensure_ascii=False, indent=1), encoding="utf-8")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
