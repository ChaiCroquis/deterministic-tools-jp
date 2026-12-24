# -*- coding: utf-8 -*-
"""call_day — 数表を引く呼び出し 1 本ごとに、知識の日付の軸を行の切れ目で区間に割り、区間ごとの答えを並べる。

  python call_day.py rows rules_unified.json -o rows.csv [--label 名前]
  python call_day.py split rows.csv calls.csv marks.csv [--out DIR] [--text]
  python call_day.py verify rows.csv calls.csv marks.csv

並べたところで止まる。今日の日付を読まない。対象の CLI や数表のコードを import も実行もしない。
日付を省いた呼び出しに日付を補わない。どの区間が正しいかを言わない。省いた理由を推さない。
行の値(payload)を読まない。字を寄せない(空白・全角半角・大小文字)。

終了コード: 0 = 通った / 2 = 表が読めない・見出しが違う / 3 = 検算か verify が通らない。
依存は標準ライブラリだけ。
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import sys
from datetime import date
from pathlib import Path

INF = "INF"
NEG = "-INF"
NONE = "該当なし"
CATS = (
    "(A) 省いた・答えが 2 種類以上",
    "(B) 省いた・答えが 1 種類",
    "(C) 渡した・その日付の区間の答え",
    "(D) 渡した・日付の形でない",
)
MARKS = (
    "切れ目のどれかが仮置きの印の付いた行のもの",
    "有効の始まりより後に知られた行が答えに出る区間が在る",
    "該当なしの区間が最後の切れ目より後に在る",
)
CALL_OUT = (  # 呼び出しの別枠(黙って捨てず、件数と行を出す)
    "出典の欄が空",
    "同じ呼び出し id が 2 行",
    "呼び出しの rule が行の表に無い",
    "case に basis の欄が無いか日付の形でない",
)
ROW_OUT = (  # 行の表の別枠
    "出典の欄が空",
    "同じ行 id が 2 行",
    "selector が JSON の object として読めない",
    "日付か priority の形でない",
)
ROW_COLS = ["row_id", "rule", "basis", "selector", "valid_from", "valid_to",
            "known_from", "known_to", "priority", "source"]
CALL_COLS = ["call_id", "rule", "case", "as_of", "source"]
MARK_COLS = ["target", "mark", "source"]
NOT_HAVE = (  # 持たない経路(テストが引数とコードの字で確かめる)
    "今日の日付で区間を 1 つ選ぶ経路",
    "CLI を走らせて答えを取る経路",
    "値を計算する経路",
    "省いた呼び出しに日付を補う・書き換える経路",
    "行の known_from を実際の公表日に直す経路",
    "将来の行の追加を見込む経路",
)


class TableError(Exception):
    """表が読めない・見出しが違う(終了コード 2)。"""


# ---------- 字の形 ----------

def is_date(s: str) -> bool:
    """YYYY-MM-DD の 10 字で、暦に在る日だけ True。"""
    if len(s) != 10 or s[4] != "-" or s[7] != "-":
        return False
    if not (s[:4] + s[5:7] + s[8:]).isdigit() or not s.isascii():
        return False
    try:
        date.fromisoformat(s)
    except ValueError:
        return False
    return True


def is_int(s: str) -> bool:
    t = s[1:] if s.startswith("-") else s
    return t != "" and t.isascii() and t.isdigit()


def key(s: str):
    """日付の軸の並べ方。-INF < 日付 < INF。"""
    if s == NEG:
        return (0, "")
    if s == INF:
        return (2, "")
    return (1, s)  # YYYY-MM-DD は字の順 = 日付の順


def before(a: str, b: str) -> bool:
    return key(a) < key(b)


def scalar(v) -> str:
    """selector の literal を字にする(JSON の数は字のまま、真偽は true / false)。"""
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, str)):
        return str(v)
    return json.dumps(v, ensure_ascii=False)


# ---------- 読む ----------

def _read_csv(path, cols):
    text = Path(path).read_text(encoding="utf-8-sig")
    rd = csv.DictReader(io.StringIO(text))
    if rd.fieldnames != cols:
        raise TableError(f"{path}: 見出しが {rd.fieldnames}。期待は {cols}")
    return [{c: (r[c] if r[c] is not None else "") for c in cols} for r in rd]


def read_rows(path):
    return _read_csv(path, ROW_COLS)


def read_calls(path):
    return _read_csv(path, CALL_COLS)


def read_marks(path):
    return _read_csv(path, MARK_COLS)


def rows_from_unified(path, label=None):
    """rules_unified.json を字として読み、行の表に写す。payload と meta は写さない。行 id は配列の位置。"""
    label = label or Path(path).name
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    src = d["rows"] if isinstance(d, dict) else d
    out = []
    for i, r in enumerate(src):
        out.append({
            "row_id": f"R{i:04d}", "rule": str(r.get("rule", "")), "basis": str(r.get("basis", "")),
            "selector": json.dumps(r.get("selector", {}), ensure_ascii=False, sort_keys=True),
            "valid_from": str(r.get("valid_from", "")), "valid_to": str(r.get("valid_to", "")),
            "known_from": str(r.get("known_from", "")), "known_to": str(r.get("known_to", "")),
            "priority": str(r.get("priority", "")), "source": f"{label} rows[{i}]",
        })
    return out


def rows_summary(rows):
    """行の表の字だけを数える(値は読まない)。"""
    kt_inf = sum(1 for r in rows if r["known_to"] == INF)
    diff = [r for r in rows if r["known_from"] != r["valid_from"]]
    return {
        "行の数": len(rows),
        "rule の数": len({r["rule"] for r in rows}),
        "known_to が INF の行": kt_inf,
        "known_from が valid_from と別の字の行": len(diff),
        "その行の known_from の字": sorted({r["known_from"] for r in diff}),
        "その行の rule ごとの数": {k: sum(1 for r in diff if r["rule"] == k)
                              for k in sorted({r["rule"] for r in diff})},
    }


def write_csv(path, cols, rows):
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=cols, lineterminator="\n")
    w.writeheader()
    for r in rows:
        w.writerow({c: r[c] for c in cols})
    Path(path).write_bytes(buf.getvalue().encode("utf-8"))
    return buf.getvalue()


# ---------- 当てる ----------

def parse_case(s: str):
    """'k=v k=v' を字のまま dict に。= の無い字は捨てずに返す。"""
    case, bad = {}, []
    for tok in s.split(" "):
        if tok == "":
            continue
        if "=" not in tok:
            bad.append(tok)
            continue
        k, v = tok.split("=", 1)
        case[k] = v
    return case, bad


def _cmp(a: str, b: str):
    """日付の形同士は日付で、整数の形同士は整数で比べる。それ以外は比べない(None)。"""
    if is_date(a) and is_date(b):
        return (a > b) - (a < b)
    if is_int(a) and is_int(b):
        x, y = int(a), int(b)
        return (x > y) - (x < y)
    return None


def sel_match(sel: dict, case: dict) -> bool:
    """selector の次元ごとに: 2 要素の配列 = 範囲 [下限, 上限)、{"集合": [...]} = 集合、ほか = literal の一致。
    case にその次元が無ければ当たらない。selector に無い次元はワイルドカード。"""
    for k, v in sel.items():
        if k not in case:
            return False
        c = case[k]
        if isinstance(v, list) and len(v) == 2:
            lo, hi = scalar(v[0]), scalar(v[1])
            a, b = _cmp(c, lo), _cmp(c, hi)
            if a is None or b is None or a < 0 or b >= 0:
                return False
        elif isinstance(v, dict) and set(v) == {"集合"} and isinstance(v["集合"], list):
            if c not in [scalar(x) for x in v["集合"]]:
                return False
        else:
            if c != scalar(v):
                return False
    return True


def _in_valid(r, d: str) -> bool:
    return not before(d, r["valid_from"]) and before(d, r["valid_to"])


def _known_at(r, d: str) -> bool:
    return not before(d, r["known_from"]) and before(d, r["known_to"])


def _row_bad(r) -> str | None:
    if not r["source"].strip():
        return ROW_OUT[0]
    try:
        sel = json.loads(r["selector"])
    except ValueError:
        return ROW_OUT[2]
    if not isinstance(sel, dict):
        return ROW_OUT[2]
    for c in ("valid_from", "known_from"):
        if not is_date(r[c]):
            return ROW_OUT[3]
    for c in ("valid_to", "known_to"):
        if r[c] != INF and not is_date(r[c]):
            return ROW_OUT[3]
    if not is_int(r["priority"]):
        return ROW_OUT[3]
    return None


def split(rows, calls, marks):
    """呼び出しごとに知識の日付の軸を区間に割る。入力は書き換えない。"""
    # 行の表
    row_out = {k: [] for k in ROW_OUT}
    ids = [r["row_id"] for r in rows]
    good = []
    for r in rows:
        why = _row_bad(r)
        if why is None and ids.count(r["row_id"]) > 1:
            why = ROW_OUT[1]
        if why:
            row_out[why].append(dict(r))
            continue
        good.append({**r, "_sel": json.loads(r["selector"]), "_pri": int(r["priority"])})
    by_rule = {}
    for r in good:
        by_rule.setdefault(r["rule"], []).append(r)
    mark_targets = {m["target"] for m in marks if m["source"].strip() and m["target"] != ""}

    call_out = {k: [] for k in CALL_OUT}
    cids = [c["call_id"] for c in calls]
    per_call, long_rows = [], []
    for c in calls:
        if not c["source"].strip():
            call_out[CALL_OUT[0]].append(dict(c)); continue
        if cids.count(c["call_id"]) > 1:
            call_out[CALL_OUT[1]].append(dict(c)); continue
        cand = by_rule.get(c["rule"])
        if not cand:
            call_out[CALL_OUT[2]].append(dict(c)); continue
        case, _ = parse_case(c["case"])
        bases = sorted({r["basis"] for r in cand})
        if any(b not in case or not is_date(case[b]) for b in bases):
            call_out[CALL_OUT[3]].append(dict(c)); continue
        hit = [r for r in cand if _in_valid(r, case[r["basis"]]) and sel_match(r["_sel"], case)]
        cuts = sorted({r["known_from"] for r in hit} | {r["known_to"] for r in hit if r["known_to"] != INF},
                      key=key)
        starts = [NEG] + cuts
        ends = cuts + [INF]
        ivs = []
        for s, e in zip(starts, ends):
            known = [r for r in hit if _known_at(r, s)] if s != NEG else []
            if not known:
                ans, src, rows_ans = NONE, "", []
            else:
                top = max(r["_pri"] for r in known)
                tops = sorted((r for r in known if r["_pri"] == top), key=lambda r: r["row_id"])
                if len(tops) == 1:
                    ans, src, rows_ans = tops[0]["row_id"], tops[0]["source"], tops
                else:
                    ans = "競合:" + "|".join(r["row_id"] for r in tops)
                    src = " | ".join(r["source"] for r in tops)
                    rows_ans = tops
            ivs.append({"start": s, "end": e, "answer": ans, "answer_source": src, "_rows": rows_ans})
        kinds = sorted({iv["answer"] for iv in ivs})
        given = c["as_of"]
        if given == "":
            cat = CATS[0] if len(kinds) >= 2 else CATS[1]
            pick = ""
        elif not is_date(given):
            cat, pick = CATS[3], ""
        else:
            cat = CATS[2]
            pick = next(iv["answer"] for iv in ivs if not before(given, iv["start"]) and before(given, iv["end"]))
        cut_rows = [r for r in hit]
        m = []
        if any(r["row_id"] in mark_targets or r["rule"] in mark_targets for r in cut_rows):
            m.append(MARKS[0])
        if any(any(before(r["valid_from"], r["known_from"]) for r in iv["_rows"]) for iv in ivs):
            m.append(MARKS[1])
        if cuts and ivs[-1]["answer"] == NONE:
            m.append(MARKS[2])
        per_call.append({
            "call_id": c["call_id"], "rule": c["rule"],
            "as_of": given if given != "" else "省いた",
            "区間の数": len(ivs), "答えの種類の数": len(kinds), "区分": cat,
            "渡した日付の区間の答え": pick, "印": m, "当たる行の数": len(hit),
            "切れ目": cuts, "source": c["source"],
        })
        for iv in ivs:
            long_rows.append({"call_id": c["call_id"], "start": iv["start"], "end": iv["end"],
                              "answer": iv["answer"], "answer_source": iv["answer_source"]})

    # rule × 区分
    rules = []
    for o in per_call:
        if o["rule"] not in rules:
            rules.append(o["rule"])
    table = []
    for ru in rules:
        row = {"rule": ru}
        for k in CATS:
            row[k] = sum(1 for o in per_call if o["rule"] == ru and o["区分"] == k)
        row["合計"] = sum(row[k] for k in CATS)
        table.append(row)
    tot = {"rule": "合計"}
    for k in CATS:
        tot[k] = sum(r[k] for r in table)
    tot["合計"] = sum(tot[k] for k in CATS)
    table.append(tot)

    n_out = sum(len(v) for v in call_out.values())
    n_cat = {k: sum(1 for o in per_call if o["区分"] == k) for k in CATS}
    chk = {
        "呼び出しの本数 = 区分の合計 + 別枠に回った本数":
            (len(calls), sum(n_cat.values()) + n_out),
        "呼び出し × 区間の表の行数 = 区間の数の合計":
            (len(long_rows), sum(o["区間の数"] for o in per_call)),
        "rule × 区分の表の合計 = 呼び出しごとの行数":
            (tot["合計"], len(per_call)),
    }
    return {
        "入力": {"行の表の行数": len(rows), "呼び出しの表の行数": len(calls), "仮置きの印の登録表の行数": len(marks)},
        "区分ごとの本数": n_cat,
        "線の上に在る呼び出し": f"{n_cat[CATS[0]]}/{len(calls)}",
        "印ごとの本数": {k: sum(1 for o in per_call if k in o["印"]) for k in MARKS},
        "別枠に回った呼び出し": n_out,
        "呼び出しの別枠": {k: {"件数": len(v), "行": v} for k, v in call_out.items()},
        "行の表の別枠": {k: {"件数": len(v), "行": v} for k, v in row_out.items()},
        "検算": {k: f"{a} = {b} {'ok' if a == b else 'NG'}" for k, (a, b) in chk.items()},
        "検算が通る": all(a == b for a, b in chk.values()),
        "呼び出し": per_call,
        "区間": long_rows,
        "rule × 区分": table,
        "持たない経路": list(NOT_HAVE),
    }


# ---------- 書く ----------

OUT1 = ["call_id", "rule", "as_of", "区間の数", "答えの種類の数", "区分", "渡した日付の区間の答え", "印", "source"]
OUT2 = ["call_id", "start", "end", "answer", "answer_source"]
OUT3 = ["rule", *CATS, "合計"]


def render(res):
    """出力 3 つの csv と kekka.json の字を返す(並びは固定)。"""
    o1 = [{**o, "印": " / ".join(o["印"])} for o in res["呼び出し"]]
    files = {}
    for name, cols, rows in (("calls_out.csv", OUT1, o1), ("intervals.csv", OUT2, res["区間"]),
                             ("rule_by_cat.csv", OUT3, res["rule × 区分"])):
        buf = io.StringIO()
        w = csv.DictWriter(buf, fieldnames=cols, lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({c: r[c] for c in cols})
        files[name] = buf.getvalue()
    sha = {k: hashlib.sha256(v.encode("utf-8")).hexdigest() for k, v in files.items()}
    body = {k: v for k, v in res.items() if k not in ("区間",)}
    body["sha256"] = sha
    files["kekka.json"] = json.dumps(body, ensure_ascii=False, indent=1, sort_keys=False) + "\n"
    return files


def fingerprints(files):
    return {k: hashlib.sha256(v.encode("utf-8")).hexdigest() for k, v in files.items()}


def verify(rows, calls, marks):
    """verify 5 = 検算 3 本 + 2 回走らせて指紋一致 + 行の表の行順を逆にしても区間と答えが同じ。"""
    r1 = split(rows, calls, marks)
    r2 = split(rows, calls, marks)
    r3 = split(list(reversed(rows)), calls, marks)
    ok = {}
    for k, v in r1["検算"].items():
        ok[k] = v.endswith("ok")
    ok["2 回走らせて出力 4 ファイルの指紋が同じ"] = fingerprints(render(r1)) == fingerprints(render(r2))
    ok["行の表の行順を逆にしても区間と答えが同じ"] = r1["区間"] == r3["区間"] and \
        [o["区分"] for o in r1["呼び出し"]] == [o["区分"] for o in r3["呼び出し"]]
    return ok


def as_text(res):
    lines = []
    for o in res["呼び出し"]:
        lines.append(f'{o["call_id"]} {o["rule"]}  知識の日付 {o["as_of"]}  {o["区分"]}')
        for iv in (x for x in res["区間"] if x["call_id"] == o["call_id"]):
            lines.append(f'    [{iv["start"]}, {iv["end"]})  {iv["answer"]}')
        if o["渡した日付の区間の答え"]:
            lines.append(f'    渡した日付の区間の答え {o["渡した日付の区間の答え"]}')
        if o["印"]:
            lines.append("    印 " + " / ".join(o["印"]))
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="call_day")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("rows"); a.add_argument("json"); a.add_argument("-o", required=True)
    a.add_argument("--label")
    for name in ("split", "verify"):
        p = sub.add_parser(name)
        p.add_argument("rows"); p.add_argument("calls"); p.add_argument("marks")
        if name == "split":
            p.add_argument("--out"); p.add_argument("--text", action="store_true")
    args = ap.parse_args(argv)
    try:
        if args.cmd == "rows":
            rows = rows_from_unified(args.json, args.label)
            write_csv(args.o, ROW_COLS, rows)
            print(json.dumps(rows_summary(rows), ensure_ascii=False))
            return 0
        rows, calls, marks = read_rows(args.rows), read_calls(args.calls), read_marks(args.marks)
    except (TableError, OSError, ValueError, KeyError) as e:
        print(f"読めない: {e}", file=sys.stderr)
        return 2
    if args.cmd == "verify":
        ok = verify(rows, calls, marks)
        print(json.dumps(ok, ensure_ascii=False, indent=1))
        return 0 if all(ok.values()) else 3
    res = split(rows, calls, marks)
    files = render(res)
    if args.out:
        d = Path(args.out); d.mkdir(parents=True, exist_ok=True)
        for k, v in files.items():
            (d / k).write_bytes(v.encode("utf-8"))
    if args.text:
        print(as_text(res))
    else:
        body = json.loads(files["kekka.json"])
        body.pop("呼び出し"); body.pop("rule × 区分")
        body["kekka.json の sha256"] = fingerprints(files)["kekka.json"]
        print(json.dumps(body, ensure_ascii=False))
    return 0 if res["検算が通る"] else 3


if __name__ == "__main__":
    sys.exit(main())
