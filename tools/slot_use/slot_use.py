"""slot_use — 行の形が持てる値と、行が実際に持つ値を、欄ごとに左右に並べる。

入力は 2 つ。
- 持てる値の一覧(slots.csv): `slot,value,origin` の 3 列。slot は行の欄の名(入れ子は `payload.kind` のように . でつなぐ)。
  value は持てる値の字。`(日付)` と書いた値は YYYY-MM-DD の字の全部に当たる。origin は登録の出どころ(形の既定 / 後から足した分 など、字のまま)
- 行(rows.json): 行の list か、`{"rows": [...]}` の形の JSON

値は字のまま比べる(数は JSON の字に直して比べる。0 と "0" は同じ字になる)。行を書き換えない。
0 行の値を収録漏れとも不要とも判定しない。並べたところで止まる。標準ライブラリのみ。
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import re
import sys
from collections import Counter
from pathlib import Path

DATE_TOKEN = "(日付)"
MISSING = "(欄なし)"
DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")

CAT_USED = "使われている"
CAT_ZERO = "0 行"
CAT_FOREIGN = "形に無い値"
CAT_MISSING = "欄が無い行"
CATS = [CAT_USED, CAT_ZERO, CAT_FOREIGN, CAT_MISSING]

COLS = ["slot", "value", "origin", "declared", "rows", "rules", "category"]


class InputError(Exception):
    pass


def value_text(v: object) -> str:
    """行の値を比べる字にする。字はそのまま、それ以外は JSON の字。"""
    if isinstance(v, str):
        return v
    return json.dumps(v, ensure_ascii=False, sort_keys=True)


def get_path(row: object, slot: str) -> tuple[bool, object]:
    cur = row
    for part in slot.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return False, None
        cur = cur[part]
    return True, cur


def load_slots(path: Path) -> list[dict]:
    try:
        text = path.read_text(encoding="utf-8-sig")
    except OSError as e:
        raise InputError(f"持てる値の一覧が読めない: {e}") from e
    rd = csv.DictReader(io.StringIO(text))
    if rd.fieldnames is None or [c.strip() for c in rd.fieldnames[:3]] != ["slot", "value", "origin"]:
        raise InputError("持てる値の一覧の見出しは slot,value,origin")
    out, seen = [], set()
    for i, r in enumerate(rd, start=2):
        slot, value, origin = (r.get("slot") or "").strip(), r.get("value") or "", (r.get("origin") or "").strip()
        if not slot or value == "":
            raise InputError(f"{i} 行目: slot か value が空")
        if (slot, value) in seen:
            raise InputError(f"{i} 行目: 同じ欄と値が 2 回ある ({slot}={value})")
        seen.add((slot, value))
        out.append({"slot": slot, "value": value, "origin": origin})
    if not out:
        raise InputError("持てる値の一覧が空")
    return out


def load_rows(path: Path) -> list:
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as e:
        raise InputError(f"行が読めない: {e}") from e
    if isinstance(data, dict) and isinstance(data.get("rows"), list):
        return data["rows"]
    if isinstance(data, list):
        return data
    raise InputError("行は list か {\"rows\": [...]} の形")


def classify(text: str, declared: set[str]) -> str | None:
    if text in declared:
        return text
    if DATE_TOKEN in declared and DATE_RE.fullmatch(text):
        return DATE_TOKEN
    return None


def tally(slots: list[dict], rows: list, rule_key: str = "rule") -> list[dict]:
    """欄 × 値 ごとの表。持てる値は一覧の順、形に無い値は字の順、欄が無い行は最後。"""
    order: list[str] = []
    by_slot: dict[str, list[dict]] = {}
    for s in slots:
        if s["slot"] not in by_slot:
            order.append(s["slot"])
            by_slot[s["slot"]] = []
        by_slot[s["slot"]].append(s)
    out = []
    for slot in order:
        declared = {s["value"] for s in by_slot[slot]}
        n: Counter = Counter()
        rules: dict[str, set] = {}
        for row in rows:
            found, v = get_path(row, slot)
            key = classify(value_text(v), declared) if found else None
            if not found:
                key = ("missing",)
            elif key is None:
                key = ("foreign", value_text(v))
            n[key] += 1
            rules.setdefault(key, set()).add(value_text(row.get(rule_key)) if isinstance(row, dict) else "")
        for s in by_slot[slot]:
            c = n.get(s["value"], 0)
            out.append({"slot": slot, "value": s["value"], "origin": s["origin"], "declared": "はい",
                        "rows": c, "rules": len(rules.get(s["value"], ())),
                        "category": CAT_USED if c else CAT_ZERO})
        for key in sorted(k for k in n if isinstance(k, tuple) and k[0] == "foreign"):
            out.append({"slot": slot, "value": key[1], "origin": "", "declared": "いいえ",
                        "rows": n[key], "rules": len(rules[key]), "category": CAT_FOREIGN})
        if n.get(("missing",)):
            out.append({"slot": slot, "value": MISSING, "origin": "", "declared": "いいえ",
                        "rows": n[("missing",)], "rules": len(rules[("missing",)]), "category": CAT_MISSING})
    return out


def summary(table: list[dict]) -> list[dict]:
    res: dict[str, dict] = {}
    for r in table:
        s = res.setdefault(r["slot"], {"slot": r["slot"], "declared": 0, "used": 0, "zero": 0,
                                        "foreign": 0, "missing": 0, "rows": 0})
        s["declared"] += r["declared"] == "はい"
        s["used"] += r["category"] == CAT_USED
        s["zero"] += r["category"] == CAT_ZERO
        s["foreign"] += r["category"] == CAT_FOREIGN
        s["missing"] += r["rows"] if r["category"] == CAT_MISSING else 0
        s["rows"] += r["rows"]
    return list(res.values())


def to_csv(table: list[dict]) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=COLS, lineterminator="\n")
    w.writeheader()
    for r in table:
        w.writerow(r)
    return buf.getvalue()


def checks(slots: list[dict], rows: list, rule_key: str = "rule") -> list[tuple[str, bool]]:
    t = tally(slots, rows, rule_key)
    sums = summary(t)
    decl = Counter((r["slot"], r["value"]) for r in t if r["declared"] == "はい")
    return [
        ("欄ごとの行の数の和 = 行の数", all(s["rows"] == len(rows) for s in sums)),
        ("持てる値は表にちょうど 1 回", all(decl[(s["slot"], s["value"])] == 1 for s in slots) and len(decl) == len(slots)),
        ("0 行 ⇔ 持てる値で行が 0", all((r["category"] == CAT_ZERO) == (r["declared"] == "はい" and r["rows"] == 0) for r in t)),
        ("rule の数 ≦ 行の数、0 ⇔ 0", all(r["rules"] <= r["rows"] and ((r["rules"] == 0) == (r["rows"] == 0)) for r in t)),
    ]


def _line(sums: list[dict], n_rows: int) -> str:
    tot = {k: sum(s[k] for s in sums) for k in ("declared", "used", "zero", "foreign")}
    return (f"行 {n_rows}、欄 {len(sums)}、持てる値 {tot['declared']}、使われている {tot['used']}、"
            f"0 行 {tot['zero']}、形に無い値 {tot['foreign']}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="slot_use")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("table", "verify"):
        p = sub.add_parser(name)
        p.add_argument("--slots", required=True, type=Path)
        p.add_argument("--rows", required=True, type=Path)
        p.add_argument("--rule-key", default="rule")
        if name == "table":
            p.add_argument("--out", type=Path)
    a = ap.parse_args(argv)
    try:
        slots, rows = load_slots(a.slots), load_rows(a.rows)
    except InputError as e:
        print(f"入力の不備: {e}", file=sys.stderr)
        return 2
    if a.cmd == "verify":
        ok = True
        for label, good in checks(slots, rows, a.rule_key):
            print(("OK " if good else "NG ") + label)
            ok &= good
        return 0 if ok else 3
    t = tally(slots, rows, a.rule_key)
    sums = summary(t)
    text = to_csv(t)
    if a.out:
        a.out.mkdir(parents=True, exist_ok=True)
        (a.out / "slot_use.csv").write_text(text, encoding="utf-8", newline="")
        (a.out / "slot_use.json").write_text(
            json.dumps({"summary": sums, "table": t}, ensure_ascii=False, indent=1), encoding="utf-8")
    else:
        sys.stdout.write(text)
    for s in sums:
        print(f"{s['slot']}: 持てる値 {s['declared']}、使われている {s['used']}、0 行 {s['zero']}、"
              f"形に無い値 {s['foreign']}、欄が無い行 {s['missing']}", file=sys.stderr)
    print(_line(sums, len(rows)), file=sys.stderr)
    print("sha256 " + hashlib.sha256(text.encode("utf-8")).hexdigest(), file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
