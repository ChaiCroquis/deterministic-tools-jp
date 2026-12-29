# dep_tally — 式の一覧から辿った rule と、compute の出力の depends を呼び出しごとに横に並べる

<!-- article-links:begin (publish/readme_links.py が台帳から生成。手で直さない) -->
解説記事: [式の計算を呼んだ出力に使った行の一覧が付いていても式の一覧から辿った rule と同じ数とは限らないので、二つを呼び出しごとに横に並べる](https://chronicles-of-solo-parenting.blogspot.com/2026/12/rule.html)(2026-12-29 公開)
<!-- article-links:end -->

数表を引く CLI の compute が出力に付ける「使った行の一覧(depends)」を、式の一覧(formulas.json)を下まで辿って出る rule の集合と、呼び出しごとに件数と rule の名で突き合わせる。

- 経路 1: 式の inputs を書かれた順に辿る。`{"rule": ...}` は rule の名を 1 回数え、`{"formula": ...}` はその式へ降りる。値は計算しない
- 経路 2: 呼び出し引数の一覧で `<cli> compute <式> k=v ... [--as-of D]` を呼び、出力の最後の JSON の行から `depends[].rule` を集める
- 突合: 名ごとに **両方に在る / 辿った側だけ / depends 側だけ** の 3 値。depends に 2 回以上載った名には印を付ける。rule の名の一覧を渡すと、辿った式の expr と source の字にだけ出る rule の名も補助の列に出す

rule の名は字のまま比べる。値の正しさは確かめない。載らない理由は推さない。標準ライブラリのみ。

## 使い方

```
python dep_tally.py trace  --formulas formulas.json [--rule-names names.txt]
python dep_tally.py tally  --formulas formulas.json --calls calls.json --cli rules_cli.py [--rule-names names.txt] --out DIR
python dep_tally.py verify --formulas formulas.json --calls calls.json --cli rules_cli.py [--rule-names names.txt]
```

- `calls.json`: `[{"id": "r01", "formula": "式の id", "args": ["k=v", ...], "as_of": "YYYY-MM-DD"}]`(`id` と `as_of` は省ける)
- `names.txt`: rule の名を 1 行 1 つ(CLI の `list` の出力から作る)
- `tally` は `summary.csv`(呼び出しごと)・`rules.csv`(呼び出し × rule)・`tally.json` を書き、2 つの CSV の sha256 を出す
- `verify` は検算 4 つを見て、1 つでも落ちたら終了コード 3
- 終了コード: 0 成功 / 2 入力の不備 / 3 verify の検算に落ちた

## いつも成り立つこと

呼び出し 1 つごとに、辿った rule と depends の rule の名の和集合の名は 3 値のどれか 1 つだけに入り、名ごとの数を足すと辿った数と depends の数に戻り、重複の印は depends に 2 回以上載った名にだけ付く。

この 1 文は `tests/test_dep_tally_property.py` が性質テスト(hypothesis)で確かめている。輪の無い式の一覧と depends の列を乱数で組み、辿り方と分け方をテストの中で別に書いて(道具の関数を呼ばずに)突き合わせる。乱数は固定で、毎回同じ 300 通り。

## 注(辿り方)

- 同じ式が 2 回参照されれば、その下の rule も 2 回数える
- 式の輪に入ったら降りずに「式の輪で切った」の注を残す。一覧に無い式は「一覧に無い式」の注を残す
- 出力の前に別の行が print されていても、最後の JSON の行だけを読む。JSON の行が無い・`depends` の欄が無い呼び出しは depends 0 として数え、欄の有無を別の列に出す

## できないこと

- 載らない理由(入力で分岐した・誤りで止まった・設計で外した)は言わない。終了コードと誤りの `code` の字を並べるだけ
- 値の正しさ、使った行の出典の字や有効開始日の正しさは見ない
- 式の字の中の関数(端数処理など)が何の rule に当たるかは読まない。rule の名が字としてそのまま出るときだけ補助の列に出る

## 試験

```
python -m pytest tools/dep_tally -q -s
```

合成の式の一覧(`fixtures/synth_formulas.json`)と、合成の CLI(`fixtures/fake_cli.py`。入力しだいで rule を載せない・inputs に無い rule を足す・誤りで depends を返さない・前に別の行を出す、をわざと入れてある)だけで走る。

ライセンス: MIT
