"""合成の表と崩した表を作り直す(架空の店の仕入れ台帳。実データは使わない。URL は example.com などの例示用の名)。

  python make_fixtures.py
"""
from __future__ import annotations

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
A = "https://example.com/price/list.xlsx"
B = "https://example.com/price/"
C = "https://example.org/notice.html"


def row(rule, watch="__none__", src=None):
    meta = {} if watch == "__none__" else {"watch_url": watch}
    return {"rule": rule, "meta": meta, "source_url": src, "出典": "合成(make_fixtures.py)"}


def gousei() -> list:
    R = []
    # 仕入れ値: 価格表の xlsx を見張り、行は年度ごとの写し(去年の版から写した行が 2、今の版と同じ行が 1)
    R += [row("仕入れ値", A, "https://example.com/price/list_2029.xlsx"),
          row("仕入れ値", A, "https://example.com/price/list_2029.xlsx"),
          row("仕入れ値", A, A)]
    # 送料: 同じ価格表の xlsx を見張る(1 つの URL に 2 つの rule が乗る)。原本の URL が空の行が 1
    R += [row("送料", A, A), row("送料", A, None)]
    # 割引率: 見張る先が 2 つ(年度で置き場が替わった)
    R += [row("割引率", A, A), row("割引率", C, C)]
    # 手数料: 末尾の / だけが違う URL(正規化しないので別の見張る先)
    R += [row("手数料", B, B), row("手数料", "https://example.com/price", B)]
    # 梱包料: 見張る先が無い(キーが無い・null・空の字の 3 通り)
    R += [row("梱包料"), row("梱包料", None, C), row("梱包料", "", None)]
    # 税率: 一部の行だけ見張る先が無い
    R += [row("税率", C, C), row("税率", None, C)]
    # 大文字と小文字だけが違う URL(寄せないので原本と違う)
    R += [row("会員価格", "https://EXAMPLE.com/price/list.xlsx", A)]
    return R


def kowashita() -> list:
    R = gousei()[:3]
    R += ["行でない字",                                                                   # 行が組でない
          {"meta": {"watch_url": A}, "source_url": A},                                    # rule が無い
          row("", A, A),                                                                  # rule が空
          {"rule": 7, "meta": {}, "source_url": None},                                    # rule が字でない
          {"rule": "仕入れ値", "meta": ["watch_url", A], "source_url": A},                 # meta が組でない
          {"rule": "仕入れ値", "meta": {"watch_url": 1}, "source_url": A},                 # watch_url が字でない
          {"rule": "仕入れ値", "meta": {"watch_url": A}, "source_url": [A]}]               # source_url が字でない
    return R


def main() -> None:
    for name, rows in (("gousei", gousei()), ("kowashita", kowashita())):
        p = HERE / name / "rows.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({"写した元": "合成(make_fixtures.py)", "rows": rows}, ensure_ascii=False, indent=1) + "\n",
                     encoding="utf-8")


if __name__ == "__main__":
    main()
