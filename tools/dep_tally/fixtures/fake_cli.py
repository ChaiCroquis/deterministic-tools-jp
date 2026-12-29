# -*- coding: utf-8 -*-
"""試験用の合成の CLI(本物の数表は持たない)。compute <式> k=v ... を受け、depends だけを 1 行 JSON で返す。

わざと入れた振る舞い(試験で突合器が拾えるかを見るため):
- 出力の前に別の行を 1 行 print する(本物の CLI でも import の副作用で前に行が出ることがある形)
- 夜間=false のとき、割増率を depends に載せない(入力しだいで載らない rule)
- 手数料込み は、inputs に無い 手数料表 を depends に足す(depends 側だけの rule)
- fail=true なら depends の無い誤りを返して 2 で終わる。式の輪に入ったときも 2 で終わる
"""
import json
import sys
from pathlib import Path

F = json.loads((Path(__file__).parent / "synth_formulas.json").read_text(encoding="utf-8"))


def walk(fid, case, dep, stack):
    if fid in stack:
        raise LookupError(f"輪: {fid}")
    for src in F[fid]["inputs"].values():
        if "rule" in src:
            if src["rule"] == "割増率" and case.get("夜間") == "false":
                continue
            dep.append({"rule": src["rule"], "source": "合成", "valid_from": "2026-01-01"})
        elif "formula" in src:
            walk(src["formula"], case, dep, stack + [fid])
    if fid == "手数料込み":
        dep.append({"rule": "手数料表", "source": "合成", "valid_from": "2026-01-01"})


def main(argv):
    fid = argv[1]
    case = dict(a.split("=", 1) for a in argv[2:] if "=" in a)
    print("loaded synthetic rows: 5")
    try:
        if case.get("fail") == "true":
            raise LookupError("合成の該当なし")
        dep = []
        walk(fid, case, dep, [])
    except LookupError as e:
        print(json.dumps({"error": str(e), "code": "not_found_or_missing_input"}, ensure_ascii=False)); return 2
    print(json.dumps({"formula": fid, "value": "0", "depends": dep}, ensure_ascii=False)); return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
