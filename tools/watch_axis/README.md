# watch_axis — 数表の行を、見張る先の URL ごとに並べ直す

<!-- article-links:begin (publish/readme_links.py が台帳から生成。手で直さない) -->
解説記事: [数表の行に見張る先の URL が書いてあっても rule ごとに別の場所を見張っているとは限らないので、行を見張る先の軸で並べ直す](https://chronicles-of-solo-parenting.blogspot.com/2026/12/url-rule.html)(2026-12-28 公開)
<!-- article-links:end -->

数表の行に見張る先の URL(`meta.watch_url`)が書いてあっても、rule ごとに別の場所を見張っているとは限らない。1 つの URL に何本もの rule が乗っていることもあるし、見張る先の無い rule もある。
この部品は、**統一行の JSON を読み、見張る先の URL ごとに乗っている rule の名・rule ごとの行の数・その URL の下で行が写した原本の URL(`source_url`)が見張る先と同じ行 / 違う行 / 空の行の数を並べ、rule ごとに見張る先の数の区分 3 値(1 つ / 複数 / 無し)を付けたところで止まる**。
**URL を取りに行かない。正規化しない(大文字と小文字・末尾の `/`・クエリを寄せない)。URL が在るかを確かめない。見張る先が無い理由や原本と違う理由(年度の違いか・上流の写しか)を推さない。行を足さない・直さない。ファイルを書かない。**
stdlib のみ(`json` `hashlib` `argparse`)、依存なし。

## 入力(JSON、UTF-8)

```
{"rows": [{"rule": "仕入れ値", "meta": {"watch_url": "https://example.com/price/list.xlsx"}, "source_url": "https://example.com/price/list_2029.xlsx"}, ...]}
```

- `meta.watch_url` は字。キーが無い・`null`・空の字なら「見張る先なし」の 1 つの束にまとめ、どれだったかを内訳 3 つで数える
- `source_url` は字か `null`(キーが無いのも `null` と同じ)
- ほかのキー(額・率・selector・期間など)は読まない
- `fixtures/utsusu.py` は、数表の JSON から rule・`meta.watch_url`・`source_url` だけを写す手伝い(道具の本体ではない)

## 出力

**URL ごと**: 見張る先 / rule の数 / 行の数 / 原本と同じ / 原本と違う / 原本が空 / 原本の URL の異なり / 原本の URL ごとの行の数。

**URL に乗っている rule**(見張る先 × rule): 行の数 / 原本と同じ / 違う / 空。

**rule ごと**: 行の数 / 区分 / 見張る先の URL の並び / 見張る先なしの行の数。

| 区分 3 値 | 意味 |
|---|---|
| 1 つ | その rule の行の見張る先の URL(空を除く)が字のまま 1 通り |
| 複数 | 2 通り以上(`https://example.com/price` と `https://example.com/price/` も 2 通りと数える) |
| 無し | どの行にも見張る先が無い |

印は 5 つ: 見張る先が無い rule / 見張る先が 2 つ以上の rule / 一部の行だけ見張る先が無い rule / 原本の URL と見張る先が違う行 / 原本の URL が空の行(見張る先の下)。

別枠は 5 つ(行を使わずに理由を返す): 行が組でないか rule が無い / rule が空か字でない / meta が組でない / watch_url が字でも null でもない / source_url が字でも null でもない。

JSON として読めない、いちばん外が `{"rows": [...]}` でないときは、1 行も並べずに止まる。

## いつも成り立つこと

別枠に回らなかった行だけを見ると、**見張る先の URL ごと・rule ごとの行の数と、そのうち原本の URL が見張る先と同じ行の数は、行を 1 つずつ見て `meta.watch_url` を字のまま比べて(キーが無い・null・空の字は「見張る先なし」)数えた数と同じで、全部の束を足すと別枠に回らなかった行の数に戻る**(入力の行の順にも依らない)。

この 1 文は `tests/test_watch_axis_property.py` が性質テスト(hypothesis)で確かめている(乱数は固定で毎回同じ 300 通り)。数え直しは道具の関数を使わず、テストの中で行を 1 行ずつ見て行う。

## 使い方

```
python watch_axis.py --rows fixtures/gousei/rows.json --verify
python watch_axis.py --rows fixtures/shutten/rows.json --verify --ryaku
```

`--ryaku` は文字の出力で、見張る先が 1 つの束で原本と全部同じ rule を省く。`--json` で JSON。終了コードは 0 = どの rule も見張る先が 1 つで、見張る先なしの行も原本と違う行も別枠も無い / 3 = 人が見るところが在る / 2 = 入力が読めない / 4 = `--verify` が合わない。
3 は「1 つの URL に rule が束で乗っている」「見張る先が無い」「原本と見張る先が違う」という観測で、表が誤っているという意味ではない。

`--verify` は検算を 6 つ走らせる: 入力の行の数 = 使った行 + 別枠 / URL ごとの行の合計 = rule ごとの行の合計 = 使った行 / URL ごとに 同じ + 違う + 空 = その URL の行 / 区分 3 値の数の合計 = rule の数 / 二度走りの sha256 / 行の順を逆にしても同じ。

## テストと fixture

```
python -m pytest tools/watch_axis -q      # 14 passed
python fixtures/make_fixtures.py          # 合成と崩した表を作り直す
```

| 置き場 | 中身 |
|---|---|
| `fixtures/gousei/` | 合成(架空の店の仕入れ台帳 15 行。URL は例示用の `example.com` `example.org`)。1 つの URL に 3 つの rule が乗る束・見張る先が 2 つの rule・末尾の `/` だけ違う URL・大文字だけ違う URL・見張る先なしの 3 通り・一部の行だけ見張る先なし・原本の URL が空の行 |
| `fixtures/kowashita/` | 崩した表。別枠 5 つに 1 件以上ずつ当たる |
| `fixtures/shutten/` | 私の数表 1 本(2026-09-19 生成)の全行から、rule 名・`meta.watch_url`・`source_url` だけを写した表。額や率、人の情報は無い。URL は公開の資料の置き場 |
| `fixtures/utsusu.py` | 数表の JSON から rule・見張る先・原本の URL を写す手伝い |

## できないこと

- URL を開かない。見張る先が今も在るか、中身が替わったかは分からない
- URL を正規化しない。`http` と `https`、大文字と小文字、末尾の `/`、クエリの有無が違えば別の見張る先として数える
- 見張る先が無い理由(見張りを付け忘れたのか、別の仕組みで見ているのか)と、原本と違う理由(去年の版から写した行か、上流の写しか)を言わない
- 見張る先と原本の URL がどう対応すべきかは決めない。違う行を「誤り」とは返さない
- 見張りの仕組みそのもの(どの間隔で、どこを取りに行くか)は読まない。読むのは行に書いてある字だけ

ライセンス: MIT
