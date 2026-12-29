# -*- coding: utf-8 -*-
"""dep_tally — 式の一覧から辿った rule と、compute を呼んだ出力の depends を、呼び出しごとに横に並べる突合器。

  経路 1: 式の一覧(formulas.json)を読み、式の inputs の formula を下まで辿って rule の名を集める(値は計算しない)
  経路 2: 合成の呼び出し引数で CLI の compute を呼び、出力の depends の rule の名を集める
  突合 : 呼び出しごとに 両方に在る / 辿った側だけ / depends 側だけ の 3 値、depends に 2 回以上載った印、
         式の字と出典の字にだけ出る rule の名(補助。rule の名の一覧を渡したときだけ)

  rule の名は字のまま比べる。値の正しさは確かめない。載らない理由は推さない。標準ライブラリのみ。

  python dep_tally.py trace  --formulas formulas.json [--rule-names names.txt]
  python dep_tally.py tally  --formulas formulas.json --calls calls.json --cli rules_cli.py [--rule-names names.txt] --out DIR
  python dep_tally.py verify --formulas formulas.json --calls calls.json --cli rules_cli.py [--rule-names names.txt]
  終了コード: 0 成功 / 2 入力の不備 / 3 verify の検算に落ちた
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

SIDES = ("両方に在る", "辿った側だけ", "depends 側だけ")
BOTH, TRACE_ONLY, DEP_ONLY = SIDES
DUP = "depends に 2 回以上"
NOTE_CYCLE = "式の輪で切った"
NOTE_UNKNOWN = "一覧に無い式"


# ---------- 経路 1: 式の一覧を下まで辿る ----------
def trace(formulas: dict, fid: str, _stack: tuple = ()) -> tuple[list[str], list[str], list[str]]:
    """式 fid の inputs を書かれた順に辿り、(rule の名の列(出現のたび 1 回), 辿った式の id の列, 注) を返す。

    同じ式が 2 回参照されれば、その下の rule も 2 回数える(compute の辿り方と同じ数え方)。
    輪に入ったら降りずに注を残す。一覧に無い式も注を残す。"""
    if fid in _stack:
        return [], [], [f"{NOTE_CYCLE}: {' > '.join(_stack + (fid,))}"]
    if fid not in formulas:
        return [], [], [f"{NOTE_UNKNOWN}: {fid}"]
    rules, fids, notes = [], [fid], []
    for _name, src in formulas[fid].get("inputs", {}).items():
        if "rule" in src:
            rules.append(src["rule"])
        elif "formula" in src:
            r, f, n = trace(formulas, src["formula"], _stack + (fid,))
            rules += r; fids += f; notes += n
    return rules, fids, notes


def text_names(formulas: dict, fids: list[str], rule_names: list[str]) -> list[str]:
    """辿った式の expr と source の字に、rule の名がそのまま出るものを一覧の順で返す。"""
    texts = "\n".join(str(formulas[f].get("expr", "")) + "\n" + str(formulas[f].get("source", "")) for f in dict.fromkeys(fids) if f in formulas)
    return [n for n in rule_names if n and n in texts]


# ---------- 経路 2: compute の出力を読む ----------
def parse_output(stdout: str) -> dict:
    """出力のうち、最後の JSON として読める行を返す(前に別の print が混ざっても読む)。読めなければ空。"""
    for line in reversed(stdout.splitlines()):
        line = line.strip()
        if line.startswith("{"):
            try:
                return json.loads(line)
            except json.JSONDecodeError:
                continue
    return {}


def call_cli(cli: str, call: dict, timeout: int = 120) -> tuple[int, dict]:
    args = [sys.executable, "-X", "utf8", cli, "compute", call["formula"], *call.get("args", [])]
    if call.get("as_of"):
        args += ["--as-of", call["as_of"]]
    p = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    return p.returncode, parse_output(p.stdout)


# ---------- 突合 ----------
def compare(traced: list[str], depends: list[str], text_only_pool: list[str] = ()) -> dict:
    """辿った rule の列と depends の rule の列を、名ごとに 3 値に分ける。名は字のまま比べる。"""
    ct, cd = Counter(traced), Counter(depends)
    order = list(dict.fromkeys(list(traced) + list(depends)))
    rows = []
    for n in order:
        side = BOTH if (n in ct and n in cd) else (TRACE_ONLY if n in ct else DEP_ONLY)
        rows.append({"rule": n, "traced_n": ct.get(n, 0), "depends_n": cd.get(n, 0), "side": side,
                     "dup": DUP if cd.get(n, 0) >= 2 else ""})
    seen = set(order)
    text_only = [n for n in text_only_pool if n not in seen]
    return {"rows": rows, "text_only": text_only,
            "traced": len(traced), "traced_unique": len(ct), "depends": len(depends), "depends_unique": len(cd),
            "counts": {s: sum(1 for r in rows if r["side"] == s) for s in SIDES},
            "dup_rules": [r["rule"] for r in rows if r["dup"]]}


def run(formulas: dict, calls: list[dict], caller, rule_names: list[str] = ()) -> list[dict]:
    """caller(call) -> (終了コード, 出力の dict)。呼び出しごとの突合の結果を、呼び出しの順で返す。"""
    out = []
    for i, call in enumerate(calls, 1):
        traced, fids, notes = trace(formulas, call["formula"])
        code, obj = caller(call)
        dep_list = obj.get("depends")
        depends = [d.get("rule", "") for d in dep_list] if isinstance(dep_list, list) else []
        c = compare(traced, depends, text_names(formulas, fids, list(rule_names)))
        c.update({"call": call.get("id") or f"c{i:02d}", "formula": call["formula"], "exit": code,
                  "has_depends": isinstance(dep_list, list), "error_code": obj.get("code", ""), "notes": notes})
        out.append(c)
    return out


# ---------- 出力 ----------
def summary_csv(res: list[dict]) -> str:
    buf = io.StringIO(); w = csv.writer(buf, lineterminator="\n")
    w.writerow(["call", "formula", "exit", "depends_field", "traced", "traced_unique", "depends", "depends_unique",
                *SIDES, "dup_rules", "text_only", "notes"])
    for r in res:
        w.writerow([r["call"], r["formula"], r["exit"], "あり" if r["has_depends"] else "なし",
                    r["traced"], r["traced_unique"], r["depends"], r["depends_unique"],
                    *(r["counts"][s] for s in SIDES), " ".join(r["dup_rules"]), " ".join(r["text_only"]), " ".join(r["notes"])])
    return buf.getvalue()


def rules_csv(res: list[dict]) -> str:
    buf = io.StringIO(); w = csv.writer(buf, lineterminator="\n")
    w.writerow(["call", "formula", "rule", "traced_n", "depends_n", "side", "dup"])
    for r in res:
        for x in r["rows"]:
            w.writerow([r["call"], r["formula"], x["rule"], x["traced_n"], x["depends_n"], x["side"], x["dup"]])
        for n in r["text_only"]:
            w.writerow([r["call"], r["formula"], n, 0, 0, "式の字・出典の字にだけ出る", ""])
    return buf.getvalue()


def sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def checks(res: list[dict]) -> list[tuple[str, bool]]:
    """検算。3 値の和 = 和集合の数、名の出現の和 = 列の長さ、重複の印 = depends の数と重複を除いた数の差の有無。"""
    ok3 = all(sum(r["counts"].values()) == len(r["rows"]) for r in res)
    okn = all(sum(x["traced_n"] for x in r["rows"]) == r["traced"] and sum(x["depends_n"] for x in r["rows"]) == r["depends"] for r in res)
    okd = all((len(r["dup_rules"]) > 0) == (r["depends"] > r["depends_unique"]) for r in res)
    okf = all(r["has_depends"] or r["depends"] == 0 for r in res)
    return [("3 値の和 = 名の和集合の数", ok3), ("名ごとの数の和 = 辿った数・depends の数", okn),
            ("重複の印 ⇔ depends の数 > 重複を除いた数", okd), ("depends の欄が無い呼び出しは depends 0", okf)]


# ---------- CLI ----------
def _load(a):
    formulas = json.loads(Path(a.formulas).read_text(encoding="utf-8"))
    names = [l.strip() for l in Path(a.rule_names).read_text(encoding="utf-8").splitlines() if l.strip()] if a.rule_names else []
    return formulas, names


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("trace", "tally", "verify"):
        p = sub.add_parser(name)
        p.add_argument("--formulas", required=True)
        p.add_argument("--rule-names")
        if name != "trace":
            p.add_argument("--calls", required=True)
            p.add_argument("--cli", required=True)
        if name == "tally":
            p.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    try:
        formulas, names = _load(a)
    except (OSError, json.JSONDecodeError) as e:
        print(f"入力の不備: {e}", file=sys.stderr); return 2
    if a.cmd == "trace":
        for fid in formulas:
            r, f, n = trace(formulas, fid)
            print(json.dumps({"formula": fid, "traced": len(r), "traced_unique": len(set(r)), "rules": r,
                              "text_only": [x for x in text_names(formulas, f, names) if x not in r], "notes": n}, ensure_ascii=False))
        return 0
    calls = json.loads(Path(a.calls).read_text(encoding="utf-8"))
    res = run(formulas, calls, lambda c: call_cli(a.cli, c), names)
    s, rr = summary_csv(res), rules_csv(res)
    if a.cmd == "tally":
        out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
        (out / "summary.csv").write_text(s, encoding="utf-8", newline="")
        (out / "rules.csv").write_text(rr, encoding="utf-8", newline="")
        (out / "tally.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
        sys.stdout.write(s)
        print(f"summary.csv sha256 {sha(s)[:12]}  rules.csv sha256 {sha(rr)[:12]}")
        return 0
    bad = 0
    for label, ok in checks(res):
        print(f"{'OK' if ok else 'NG'} {label}"); bad += (not ok)
    return 3 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
