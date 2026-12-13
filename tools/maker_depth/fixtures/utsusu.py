"""数表の JSON と上流の台帳と、人が ls で取った一覧のテキストから、行の表・台帳の表・ファイルの一覧の 3 表を写す手伝い
(道具の本体ではない)。登録表は人が書く(写さない)。字は JSON の字のまま写し、括弧も外さない。
null と空の字は CSV では同じ空の欄になる。

  python utsusu.py --unified rules_unified.json --freshness freshness.json \
      --ls-temoto ls_temoto.txt --ls-temoto-cmd "ls extract_*.py" \
      --ls-jouryuu ls_jouryuu.txt --ls-jouryuu-cmd "ls jp-payroll-mcp/scripts" --prefix scripts/ --hi 2026-12-13 --out shutten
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


def main() -> None:
    ap = argparse.ArgumentParser()
    for a in ("--unified", "--freshness", "--ls-temoto", "--ls-temoto-cmd", "--ls-jouryuu", "--ls-jouryuu-cmd",
              "--hi", "--out"):
        ap.add_argument(a, required=True)
    ap.add_argument("--prefix", default="")
    ns = ap.parse_args()
    u = json.loads(Path(ns.unified).read_text(encoding="utf-8"))
    first: dict[tuple[str, str], int] = {}
    count: dict[tuple[str, str], int] = {}
    for i, r in enumerate(u["rows"]):
        ji = (r.get("meta") or {}).get("extractor") or ""
        k = (r["rule"], ji)
        first.setdefault(k, i)
        count[k] = count.get(k, 0) + 1
    gen = u.get("generated", "")
    gyou = [[rule, str(count[(rule, ji)]), ji,
             f"rules_unified.json(generated {gen})rows[{first[(rule, ji)]}] から同じ rule と meta.extractor の行を数えた"]
            for rule, ji in sorted(count)]
    f = json.loads(Path(ns.freshness).read_text(encoding="utf-8"))
    daichou = [[k, v.get("extractor") or "", f"freshness.json datasets.{k}.extractor"]
               for k, v in sorted(f["datasets"].items())]
    ichiran = []
    for oki, path, cmd, pre in (("手元", ns.ls_temoto, ns.ls_temoto_cmd, ""),
                                ("上流", ns.ls_jouryuu, ns.ls_jouryuu_cmd, ns.prefix)):
        for line in Path(path).read_text(encoding="utf-8").splitlines():
            name = line.strip().rstrip("*")
            if name:
                ichiran.append([oki, pre + name, f"{cmd} の出力({ns.hi})"])
    out = Path(ns.out)
    write(out / "gyou.csv", ["rule", "行の数", "作り手の字", "出典"], gyou)
    write(out / "daichou.csv", ["記録の名前", "作り手の字", "出典"], daichou)
    write(out / "ichiran.csv", ["置き場", "パス", "出典"], sorted(ichiran))


if __name__ == "__main__":
    main()
