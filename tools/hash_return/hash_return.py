"""hash_return — 実行の記録の指紋の列を回の順に読み、初出・直前と同じ・戻り・指紋なしに分けて、指紋ごとの年表を並べる。

入力は JSON Lines の実行記録 1 本。1 行 = 1 回で、回の番号はファイルの中の行の順(空行は数えない)。
各行から 時刻の字・状態・指紋 の 3 つの欄を読む(欄の名前は引数で替えられる)。

区分 4 値(回ごとに 1 つだけ):
  指紋なし       指紋の欄が無い・null・空の字
  直前と同じ     直前の「指紋のある回」と同じ字
  戻り           直前の指紋のある回とは違うが、それより前のどこかの回に同じ字が出ている
  初出           それより前のどの回にも出ていない字

指紋なしの回は、直前と同じとも違うとも数えない(次の回の比べる相手にもならない)。
時刻の字は変換しない(+00:00 を現地時刻に直さない)。回の順は時刻で並べ替えない。
指紋の字は大文字・小文字を含めて字のまま比べる。戻りの原因(取り消し・差し戻し・偶然の一致)は推さない。

使い方:
  python hash_return.py FILE.jsonl [--time run_at] [--status status] [--hash sha256] [--out DIR] [--verify]
終了コード: 0 = 戻りも指紋なしも別枠も無い / 3 = 人が見るところが在る / 2 = 読めない / 4 = 検算が合わない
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

CATS = ["初出", "直前と同じ", "戻り", "指紋なし"]
MARKS = ["時刻の字が直前の回と同じ", "直前の回が指紋なし", "指紋の字が 64 桁の小文字 16 進でない", "状態と指紋の有無が食い違う"]
HEX64 = re.compile(r"[0-9a-f]{64}")


def read_lines(text: str) -> tuple[list[dict], list[dict]]:
    """JSON Lines の字を読む。読めない行・オブジェクトでない行は別枠に回す(黙って捨てない)。"""
    rows, other = [], []
    n = 0
    for lineno, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        n += 1
        try:
            obj = json.loads(line)
        except json.JSONDecodeError as e:
            other.append({"回": n, "行": lineno, "理由": f"JSON として読めない({e.msg})"})
            continue
        if not isinstance(obj, dict):
            other.append({"回": n, "行": lineno, "理由": "1 行がオブジェクトでない"})
            continue
        rows.append({"回": n, "行": lineno, "obj": obj})
    return rows, other


def _s(v) -> str:
    return "" if v is None else str(v)


def classify(rows: list[dict], time_key="run_at", status_key="status", hash_key="sha256") -> list[dict]:
    out = []
    seen: dict[str, int] = {}       # 指紋 → 最後に出た回
    prev_hash = None                # 直前の指紋のある回の指紋
    prev_time = None
    prev_nohash = False
    for r in rows:
        o = r["obj"]
        h = o.get(hash_key)
        h = h if isinstance(h, str) and h != "" else None
        t = _s(o.get(time_key))
        st = _s(o.get(status_key))
        marks = []
        if prev_time is not None and t == prev_time and t != "":
            marks.append(MARKS[0])
        if out and prev_nohash and h is not None:
            marks.append(MARKS[1])
        if h is not None and not HEX64.fullmatch(h):
            marks.append(MARKS[2])
        if (st == "ok" and h is None) or (st not in ("ok", "") and h is not None):
            marks.append(MARKS[3])
        back_to = None
        if h is None:
            cat = CATS[3]
        elif prev_hash is not None and h == prev_hash:
            cat = CATS[1]
        elif h in seen:
            cat = CATS[2]
            back_to = seen[h]
        else:
            cat = CATS[0]
        out.append({"回": r["回"], "行": r["行"], "時刻の字": t, "状態": st, "指紋": h or "",
                    "区分": cat, "戻った先の回": back_to, "直前と違う": (h is not None and prev_hash is not None and h != prev_hash),
                    "印": marks})
        if h is not None:
            seen[h] = r["回"]
            prev_hash = h
        prev_nohash = h is None
        prev_time = t
    return out


def timeline(per_run: list[dict]) -> list[dict]:
    """指紋ごとの年表。初出の回の順に並べる。"""
    tl: dict[str, dict] = {}
    for p in per_run:
        h = p["指紋"]
        if not h:
            continue
        e = tl.setdefault(h, {"指紋": h, "初出の回": p["回"], "最後の回": p["回"], "出現回数": 0, "戻りの回数": 0, "出た回": []})
        e["最後の回"] = p["回"]
        e["出現回数"] += 1
        e["出た回"].append(p["回"])
        if p["区分"] == CATS[2]:
            e["戻りの回数"] += 1
    return sorted(tl.values(), key=lambda e: e["初出の回"])


def run(text: str, time_key="run_at", status_key="status", hash_key="sha256") -> dict:
    rows, other = read_lines(text)
    per = classify(rows, time_key, status_key, hash_key)
    tl = timeline(per)
    counts = {c: sum(1 for p in per if p["区分"] == c) for c in CATS}
    changed = sum(1 for p in per if p["直前と違う"])
    mark_counts = {m: sum(1 for p in per if m in p["印"]) for m in MARKS}
    n_runs = len(per) + len(other)
    hashed = len(per) - counts[CATS[3]]
    checks = {
        "検算 1 区分の合計 + 別枠 = 回の数": sum(counts.values()) + len(other) == n_runs,
        "検算 2 初出の数 = 異なる指紋の数、出現回数の合計 = 指紋のある回の数": counts[CATS[0]] == len(tl) and sum(e["出現回数"] for e in tl) == hashed,
        "検算 3 直前比較で変わった回 = (初出 − 1) + 戻り": changed == ((counts[CATS[0]] - 1 if counts[CATS[0]] else 0) + counts[CATS[2]]),
        "検算 4 戻りの回数の合計 = 戻りの回の数": sum(e["戻りの回数"] for e in tl) == counts[CATS[2]],
    }
    return {"回の数": n_runs, "回ごと": per, "年表": tl, "区分の数": counts, "直前比較で変わった回": changed,
            "印の数": mark_counts, "別枠": other, "検算": checks}


def to_csv(res: dict) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["回", "行", "時刻の字", "状態", "指紋", "区分", "戻った先の回", "印"])
    for p in res["回ごと"]:
        w.writerow([p["回"], p["行"], p["時刻の字"], p["状態"], p["指紋"], p["区分"],
                    "" if p["戻った先の回"] is None else p["戻った先の回"], ";".join(p["印"])])
    return buf.getvalue()


def to_json(res: dict) -> str:
    return json.dumps(res, ensure_ascii=False, indent=1, sort_keys=True) + "\n"


def sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def report(res: dict) -> str:
    L = [f"■ 回 {res['回の数']} / 指紋 {len(res['年表'])} 通り / 別枠 {len(res['別枠'])}",
         "■ 回ごと(回 | 時刻の字 | 状態 | 指紋の先頭 8 字 | 区分 | 戻った先 | 印)"]
    for p in res["回ごと"]:
        L.append(f"  {p['回']} | {p['時刻の字']} | {p['状態']} | {p['指紋'][:8] or '-'} | {p['区分']} | "
                 f"{p['戻った先の回'] if p['戻った先の回'] is not None else '-'} | {';'.join(p['印']) or '-'}")
    L.append("■ 年表(指紋の先頭 8 字 | 初出の回 | 最後の回 | 出現回数 | 戻りの回数 | 出た回)")
    for e in res["年表"]:
        L.append(f"  {e['指紋'][:8]} | {e['初出の回']} | {e['最後の回']} | {e['出現回数']} | {e['戻りの回数']} | {','.join(map(str, e['出た回']))}")
    c = res["区分の数"]
    L.append("■ 区分 " + " / ".join(f"{k} {c[k]}" for k in CATS))
    L.append(f"■ 直前比較だけで数えた「変わった回」 {res['直前比較で変わった回']} = 初出(1 回目を除く){max(c[CATS[0]] - 1, 0)} + 戻り {c[CATS[2]]}")
    L.append("■ 補助の印(回の数) " + " / ".join(f"{k} {v}" for k, v in res["印の数"].items()))
    for o in res["別枠"]:
        L.append(f"■ 別枠 回 {o['回']}(行 {o['行']}): {o['理由']}")
    for k, v in res["検算"].items():
        L.append(f"{k}: {'合う' if v else '合わない'}")
    return "\n".join(L)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("file")
    ap.add_argument("--time", default="run_at")
    ap.add_argument("--status", default="status")
    ap.add_argument("--hash", default="sha256")
    ap.add_argument("--out")
    ap.add_argument("--verify", action="store_true")
    a = ap.parse_args(argv)
    try:
        text = Path(a.file).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        print(f"読めない: {e}", file=sys.stderr)
        return 2
    res = run(text, a.time, a.status, a.hash)
    print(report(res))
    c, j = to_csv(res), to_json(res)
    print(f"sha256 csv {sha(c)}")
    print(f"sha256 json {sha(j)}")
    ok = all(res["検算"].values())
    if a.verify:
        again = run(text, a.time, a.status, a.hash)
        same = sha(to_json(again)) == sha(j) and sha(to_csv(again)) == sha(c)
        print(f"検算 5 同じ入力で 2 回走らせて、csv と json の sha256 が同じ: {'合う' if same else '合わない'}")
        ok = ok and same
    if a.out:
        d = Path(a.out)
        d.mkdir(parents=True, exist_ok=True)
        (d / "hash_return.csv").write_text(c, encoding="utf-8")
        (d / "hash_return.json").write_text(j, encoding="utf-8")
    if not ok:
        return 4
    look = res["区分の数"][CATS[2]] or res["区分の数"][CATS[3]] or res["別枠"]
    return 3 if look else 0


if __name__ == "__main__":
    sys.exit(main())
