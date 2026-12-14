"""実行の台帳(CHANGELOG.jsonl)と数表の JSON から、回の台帳・作り手ごとの行数の表・見本の表・いまの表のキーの 4 表を写す手伝い
(道具の本体ではない)。文書の数の表とつなぎの登録表は人が書く(写さない)。字は JSON の字のまま写す。
キーは「rule|条件の JSON(キーの順で並べ直す)|有効の始まり|優先度」の 1 本の字にする。

  python utsusu.py --changelog CHANGELOG.jsonl --unified rules_unified.json --out shutten
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path


def write(path: Path, header: list[str], rows: list[list[str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


def key(rule: str, sel: dict, valid_from: str, prio) -> str:
    return f"{rule}|{json.dumps(sel, ensure_ascii=False, sort_keys=True)}|{valid_from}|{prio}"


def s(v) -> str:
    return "" if v is None else str(v)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--changelog", required=True)
    ap.add_argument("--unified", required=True)
    ap.add_argument("--out", required=True)
    ns = ap.parse_args()
    daichou, mihon = [], []
    for i, line in enumerate(Path(ns.changelog).read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        d = json.loads(line)
        diff = d.get("diff") or {}
        samples = diff.get("samples") or []
        src = f"CHANGELOG.jsonl {i} 行目(run_at {d['run_at']})"
        daichou.append([str(i), d["status"], s(diff.get("added")), s(diff.get("removed")), s(diff.get("changed")),
                        str(len(samples)) if diff else "", src])
        for j, sm in enumerate(samples):
            k = sm["key"]
            mihon.append([str(i), "増えた" if "added" in sm else "替わった",
                          key(k[0], json.loads(k[1]), k[2], k[3]), f"{src} samples[{j}].key"])
    u = json.loads(Path(ns.unified).read_text(encoding="utf-8"))
    gen = u.get("generated", "")
    first: dict[tuple[str, str], int] = {}
    count: dict[tuple[str, str], int] = {}
    ima = []
    for i, r in enumerate(u["rows"]):
        ji = (r.get("meta") or {}).get("extractor") or ""
        kk = (r["rule"], ji)
        first.setdefault(kk, i)
        count[kk] = count.get(kk, 0) + 1
        ima.append([key(r["rule"], r.get("selector") or {}, r["valid_from"], r.get("priority", 0)), ji,
                    f"rules_unified.json(generated {gen})rows[{i}]"])
    tsukurite = [[rule, str(count[(rule, ji)]), ji,
                  f"rules_unified.json(generated {gen})rows[{first[(rule, ji)]}] から同じ rule と meta.extractor の行を数えた"]
                 for rule, ji in sorted(count)]
    out = Path(ns.out)
    write(out / "daichou.csv", ["回", "状態", "増えた数", "減った数", "中身が替わった数", "見本の本数", "出典"], daichou)
    write(out / "mihon.csv", ["回", "種類", "キー", "出典"], mihon)
    write(out / "ima.csv", ["キー", "作り手の字", "出典"], sorted(ima))
    write(out / "tsukurite.csv", ["rule", "行の数", "作り手の字", "出典"], tsukurite)


if __name__ == "__main__":
    main()
