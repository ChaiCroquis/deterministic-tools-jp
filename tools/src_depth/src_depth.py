"""src_depth — 式の一覧の出典の欄の字を、指す先の種類に分け、手元で辿れる所まで 1 層ずつ降りて並べる。

印(字のまま比べる):
- 法令の名: 「法」(か「法律」)の字のすぐ後に、空白を挟んで「N条」か「附則」が続く字の並び
- rule の名: 数表(rules_unified.json の rows[].rule)の名の集合と字で一致
- 式の名: 式の一覧(formulas.json)の key の集合と字で一致
- 同上: 「同上」の 2 字
- それ以外: 上のどれにも当たらない字

降り方(1 回降りるごとに層を 1 つ数える):
- rule の名 → その rule の行の source の字の集合で止める(数表の行の出典の字)
- 同上 → 一覧の並びで 1 つ前の式の source。その字をまた分けて降りる
- 式の名 → その式の source。その字をまた分けて降りる
- 法令の名 → 手元の外の印で止める(取りに行かない)
- それ以外 → 印に当たらない字の印で止める

出典の正しさ・足りなさは判定しない。法令や資料を取りに行かない。compute は呼ばない。標準ライブラリのみ。
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import re
import sys
from pathlib import Path

LAW, RULE, FORMULA, SAME, OTHER = "法令の名", "rule の名", "式の名", "同上", "それ以外"
KINDS = (LAW, RULE, FORMULA, SAME, OTHER)
STOP_ROWS = "数表の行の出典の字"
STOP_OUTSIDE = "手元の外(法令の名)"
STOP_NOMARK = "印に当たらない字"
STOP_NOPREV = "1 つ前の式が無い"
STOP_LOOP = "輪で切った"
STOPS = (STOP_ROWS, STOP_OUTSIDE, STOP_NOMARK, STOP_NOPREV, STOP_LOOP)
MAX_DEPTH = 20

LAW_RE = re.compile(r"[^\s()（）+＋×、。・:：]*?法(?:律)?\s*(?:\d+条|附則)")


def marks(text: str, rule_names, formula_names) -> list[dict]:
    """字の中の印を、始まりの位置の順に、重ならないように拾う。重なれば長い方を取る。"""
    cands = []
    for m in LAW_RE.finditer(text):
        cands.append((m.start(), m.end(), LAW, m.group(0)))
    for i in range(len(text)):
        if text.startswith("同上", i):
            cands.append((i, i + 2, SAME, "同上"))
    for kind, names in ((RULE, rule_names), (FORMULA, formula_names)):
        for name in names:
            if not name:
                continue
            start = 0
            while True:
                i = text.find(name, start)
                if i < 0:
                    break
                cands.append((i, i + len(name), kind, name))
                start = i + 1
    cands.sort(key=lambda c: (c[0], -(c[1] - c[0]), KINDS.index(c[2])))
    out, end = [], 0
    for s, e, kind, word in cands:
        if s < end:
            continue
        out.append({"kind": kind, "word": word, "start": s, "end": e})
        end = e
    return out


def rest_chars(text: str, ms: list[dict]) -> int:
    """印に当たらずに残った字の数(空白を除く)。"""
    cover = [False] * len(text)
    for m in ms:
        for i in range(m["start"], m["end"]):
            cover[i] = True
    return sum(1 for i, ch in enumerate(text) if not cover[i] and not ch.isspace())


def rule_rows_summary(rows: list[dict], name: str) -> dict:
    mine = [r for r in rows if r.get("rule") == name]
    per = {}
    for r in mine:
        per.setdefault((str(r.get("valid_from", "")), str(r.get("valid_to", ""))), set()).add(str(r.get("source", "")))
    srcs = sorted({str(r.get("source", "")) for r in mine})
    return {"rows": len(mine), "distinct": len(srcs), "periods": len(per),
            "max_per_period": max((len(v) for v in per.values()), default=0), "sources": srcs}


def descend(text: str, fid: str, formulas: dict, order: list[str], rows: list[dict],
            rule_names, path=None, seen=None, depth=0) -> list[dict]:
    """字 text(式 fid の出典の欄、またはそこから降りた先)を分けて、枝ごとに止まるまで降りる。"""
    path = list(path or [])
    seen = set(seen or {fid})
    ms = marks(text, rule_names, list(formulas))
    if not ms:
        return [{"path": path + [OTHER], "depth": depth, "stop": STOP_NOMARK, "rule_rows": None}]
    out = []
    for m in ms:
        step = path + [f"{m['kind']}:{m['word']}"]
        if m["kind"] == LAW:
            out.append({"path": step, "depth": depth, "stop": STOP_OUTSIDE, "rule_rows": None})
        elif m["kind"] == RULE:
            out.append({"path": step, "depth": depth + 1, "stop": STOP_ROWS, "rule_rows": rule_rows_summary(rows, m["word"])})
        else:
            if m["kind"] == SAME:
                i = order.index(fid)
                if i == 0:
                    out.append({"path": step, "depth": depth, "stop": STOP_NOPREV, "rule_rows": None})
                    continue
                nxt = order[i - 1]
            else:
                nxt = m["word"]
            if nxt in seen or depth + 1 > MAX_DEPTH:
                out.append({"path": step + ([nxt] if m["kind"] == SAME else []), "depth": depth, "stop": STOP_LOOP, "rule_rows": None})
                continue
            out += descend(str(formulas[nxt].get("source", "")), nxt, formulas, order, rows, rule_names,
                           step + ([nxt] if m["kind"] == SAME else []), seen | {nxt}, depth + 1)
    return out


def analyse(formulas: dict, rules: dict | list) -> list[dict]:
    """式ごとに、第 0 層の字・印・枝の一覧を返す。"""
    rows = rules["rows"] if isinstance(rules, dict) else rules
    rule_names = sorted({str(r.get("rule", "")) for r in rows})
    order = list(formulas)
    res = []
    for fid in order:
        text = str(formulas[fid].get("source", ""))
        ms = marks(text, rule_names, order)
        kinds = [m["kind"] for m in ms] or [OTHER]
        res.append({"formula": fid, "source": text, "kinds": kinds, "rest_chars": rest_chars(text, ms),
                    "branches": descend(text, fid, formulas, order, rows, rule_names)})
    return res


def to_csv(res: list[dict]) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["formula", "source", "kinds", "rest_chars", "branch", "path", "depth", "stop",
                "rule_rows", "rule_distinct_sources", "rule_periods", "rule_max_per_period"])
    for r in res:
        for j, b in enumerate(r["branches"], 1):
            rr = b["rule_rows"] or {}
            w.writerow([r["formula"], r["source"], "・".join(r["kinds"]), r["rest_chars"], j,
                        " > ".join(b["path"]), b["depth"], b["stop"],
                        rr.get("rows", ""), rr.get("distinct", ""), rr.get("periods", ""), rr.get("max_per_period", "")])
    return buf.getvalue()


def counts(res: list[dict]) -> dict:
    c = {s: 0 for s in STOPS}
    for r in res:
        for b in r["branches"]:
            c[b["stop"]] += 1
    return c


def checks(res: list[dict], formulas: dict) -> list[tuple[bool, str]]:
    br = [b for r in res for b in r["branches"]]
    return [
        (len(res) == len(formulas), "式の数 = 表の式の数"),
        (all(r["branches"] for r in res), "どの式にも枝が 1 つ以上"),
        (sum(counts(res).values()) == len(br), "止まった理由の数の和 = 枝の数"),
        (all((b["rule_rows"] is not None) == (b["stop"] == STOP_ROWS) for b in br),
         "数表の行の要約 ⇔ 数表の行の出典の字で止まった"),
    ]


def _load(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cmd", choices=["table", "verify"])
    ap.add_argument("--formulas", required=True)
    ap.add_argument("--rules", required=True)
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    try:
        formulas, rules = _load(a.formulas), _load(a.rules)
        if not isinstance(formulas, dict):
            raise ValueError("式の一覧は {式の id: {...}} の形で渡す")
    except (OSError, ValueError) as e:
        print(f"入力の不備: {e}", file=sys.stderr)
        return 2
    res = analyse(formulas, rules)
    if a.cmd == "verify":
        ok = True
        for good, label in checks(res, formulas):
            print(("OK " if good else "NG ") + label)
            ok &= good
        return 0 if ok else 3
    text = to_csv(res)
    c = counts(res)
    if a.out:
        out = Path(a.out)
        out.mkdir(parents=True, exist_ok=True)
        (out / "depth.csv").write_text(text, encoding="utf-8")
        (out / "depth.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    else:
        sys.stdout.write(text)
    print(f"式 {len(res)} 本、枝 {sum(c.values())}、" + "、".join(f"{k} {v}" for k, v in c.items())
          + f"、depth.csv sha256 {hashlib.sha256(text.encode('utf-8')).hexdigest()[:12]}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
