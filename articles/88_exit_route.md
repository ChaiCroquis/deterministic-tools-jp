---
title: 終了コードの 3 は表の競合と書いてあっても 3 で返る理由が競合だけとは限らないので、例外の投げ場所を終了コードごとに並べる
labels: L5, 決定論
tool_url: https://github.com/ChaiCroquis/deterministic-tools-jp/tree/main/tools/exit_route
pattern_id: S1
---

数表を引くコマンドの説明に「3 は表の不備 (競合)」と書いてあると、呼ぶ側は 3 を見て「表を直す」と決めたくなる。この記事では、Python のファイルを字として読み、例外を投げる場所 1 つごとに「どの受け止めに落ち、何番で返るか」を並べる部品を作る。並べたところで止まり、どの番号が正しいかは言わない。

**なぜ重要か**: 道具を呼ぶ側は、人の書いたバッチでも AI のエージェントでも、終了コードの番号で次の手を分けやすい。番号の意味は、たいてい説明の文書の 1 行で済まされる。ところが私の記録のコマンドは、番号を**理由**でなく**例外の種類**で分けて返していた。種類で分けると、同じ種類を投げる別の理由も同じ番号に落ちる。**文書の 1 行と出力の `code` の字だけを見ても、3 が競合だけかどうかは分からない。** 分かるのは、投げ場所を全部拾って並べたときだけだ。

**要点**:
- 書かれた `raise` を全部拾い、例外の階層の登録表で親を辿って、最初に受ける受け止めとその番号を当てる
- 番号ごとに、文書の字に文言の語が出るか出ないかで区分を付ける。**字の一致だけで、意味は読まない**
- 対象は import も実行もしない。呼び出しの経路も辿らないので、届くかどうかは言わない
- 例外の親子は、人が Python の文書から写した登録表からしか取らない

**数字で見る**: 私の記録の 4 ファイルには `raise` が 11 か所在り、3 に落ちる 3 か所のうち、文言に「競合」が在るのは 1 か所だった。残る 2 か所は数式の安全評価が「許可されない式」を拒む文で、これも `table_conflict` の字で返る。

---

## 何を解決するのか

### 説明の文書は番号を理由で書いている

材料は私の記録にある。社会保険や雇用保険の料率・等級表を行として持ち、コマンドで引く仕組みだ。説明の文書の 29 行目に、終了コードがこう書かれている。

```
終了コード: 0 成功 / 2 該当なし・入力不足 / 3 表の不備 (競合)。出力に `source` と `depends` (使った行の出典・有効開始日) が必ず付く。
```

コマンドの冒頭の説明(docstring)の 12 行目にも、ほぼ同じ字が在る。

```
  終了コード: 0 成功 / 2 該当なし・入力不足 (LookupError/KeyError) / 3 表の不備 (競合) / 1 その他
```

2 の行にだけ例外の名前が添えてあり、3 の行には無い。1 は docstring には在るが、説明の文書の 29 行目には無い。

### 受け止めは例外の種類で分けている

番号を返しているのは、コマンドの本体の最後の 2 つの受け止めだ。

```
    except (LookupError, KeyError) as e:
        out({"error": str(e), "code": "not_found_or_missing_input"}, pretty); return 2
    except ValueError as e:
        out({"error": str(e), "code": "table_conflict"}, pretty); return 3
```

受け止めが見ているのは例外の種類だけで、文言は見ていない。だから `ValueError` を投げる文は、理由が何であっても 3 と `table_conflict` で返る。`LookupError` の子(`KeyError` や `IndexError`)も 2 に落ちる。ここまではコードを読めば分かる。分からないのは、**どの文が `ValueError` を投げているか**だ。投げ場所は別のファイルに散っている。

### 線はどこに在るのか

ここで言う線は、番号の文書の字と、そこへ落ちる投げ場所の文言のずれだ。「表の不備 (競合)」と書かれていれば、3 は同順位の行が競合したときだと読める。行を引く関数の 124 行目は確かにそうなっている。

```
        raise ValueError(f"rule={rule}: 同順位 {len(best)} 行が競合")
```

ところが数式を評価する側のファイルにも、`ValueError` を投げる文が 2 つ在った。式に許可されない書き方が混ざったときに拒む文だ。こちらは表の不備ではなく、式の側の不備に近い。それでも受け止めは同じなので、呼ぶ側には 3 と `table_conflict` しか届かない。

## 図 1 番号ごとの文書の字と投げ場所

![終了コードの番号ごとに、文書の字と、そこへ落ちる投げ場所を並べた表](figures/exit_route_grid.png)

左の列が文書の字、真ん中が「文書の語が文言に出ない投げ場所」、右が「出る投げ場所」だ。アクセントの淡色が「出ない」側になる。誤りの印も、正しい番号の列も置いていない。

## 手順

### 入力は 3 つ

ファイルの一覧と、2 つの小さな表だ。

- 対象のファイル: コマンドの本体、行を引く関数のファイル、数式のファイル、変換のファイルの 4 本
- 例外の階層の登録表: 例外の名前と親の名前。標準ライブラリの階層を、人が Python の文書から写す。道具は builtins を読まない
- 文書の記載の表: 番号、文書の字(verbatim)、出典(ファイル名と行番号)。1 つの番号に複数の行を置ける

登録表の一部はこうだ(`fixtures/hier.csv`)。

```
name,parent
LookupError,Exception
KeyError,LookupError
IndexError,LookupError
ValueError,Exception
UnicodeDecodeError,UnicodeError
JSONDecodeError,ValueError
DecimalException,ArithmeticError
InvalidOperation,DecimalException
```

文書の記載の表には、説明の文書の 29 行目と docstring の 12 行目を写した。

```
number,text,source
0,成功,README.md 29 行目
2,該当なし・入力不足,README.md 29 行目
3,表の不備 (競合),README.md 29 行目
0,成功,rules_cli.py 12 行目(docstring)
2,該当なし・入力不足 (LookupError/KeyError),rules_cli.py 12 行目(docstring)
3,表の不備 (競合),rules_cli.py 12 行目(docstring)
1,その他,rules_cli.py 12 行目(docstring)
```

### 当て方

道具はファイルを `ast.parse` で字として読み、`raise X(...)` の文と、`except (A, B)` の中に `return N` か `sys.exit(N)` を持つ受け止めを拾う。受け止めは try の本体の行範囲も持つ。

投げ場所 1 つごとに、まず同じファイルでその文を囲む try の受け止めを内側から見る。無ければ受け止めの表を上から見る。投げる名前が受ける名前と同じか、登録表で親を辿って当たるものの最初を選ぶ。Python の `except` の順と同じだ。どれにも当たらなければ「受け止めの外」で 1 にする。これは Python が未処理の例外で返す番号で、道具が決めた番号ではないと出力の注にも書く。

区分は 4 つだ。

- (A) 落ちた番号の文書の字を区切りで割った語のどれかが、文言にそのまま在る
- (B) 番号は付いたが、その番号の文書の語が文言に無い
- (C) 受け止めの外で 1
- (D) `SystemExit` を直に投げる(番号を道具が決めない)

補助の印は 4 つで、区分には使わない。自己試験の関数の中、受け止めの try の行範囲の外(別のファイルを含む)、登録表に無い例外の名前、文書にその番号の行が無い、の 4 つだ。

### コマンド

```
python -X utf8 tools/exit_route/exit_route.py route \
  --files rules_cli.py rulematrix_v2.py formulas.py unify.py \
  --hier tools/exit_route/fixtures/hier.csv --docs docs.csv \
  --selftest rulematrix_v2.py::main formulas.py::main --out out
```

`--selftest` は、名前だけでは自己試験と分からない関数を名指しする欄だ。行を引く関数のファイルと数式のファイルの `main` は、中で `assert` を並べて「passed」を出す自己試験になっていた。これは私が目で読んで決めたことで、道具は推していない。

出力 1(`routes.csv`)はこうなった。文言は先頭の 40 字までで、f 文字列の差し込みは `{式}` の字のまま残る。

```
file,line,exc,msg,func,handler,number,code,cat,marks
formulas.py,26,LookupError,報酬月額 {value} が等級表のどの帯にも入らない,band,rules_cli.py:96,2,not_found_or_missing_input,(B) 文書の字に文言の語が出ない,受け止めの try の行範囲の外(別のファイルを含む)
formulas.py,49,LookupError,賃金日額 {w} はどの帯にも入らない (下限未満),piecewise,rules_cli.py:96,2,not_found_or_missing_input,(B) 文書の字に文言の語が出ない,受け止めの try の行範囲の外(別のファイルを含む)
formulas.py,57,LookupError,{ds} は期間帯に無い,band_period,rules_cli.py:96,2,not_found_or_missing_input,(B) 文書の字に文言の語が出ない,受け止めの try の行範囲の外(別のファイルを含む)
formulas.py,70,ValueError,式に許可されないノード {type(node).__name__}: {expr,safe_eval,rules_cli.py:98,3,table_conflict,(B) 文書の字に文言の語が出ない,受け止めの try の行範囲の外(別のファイルを含む)
formulas.py,72,ValueError,許可されない関数呼び出し: {expr},safe_eval,rules_cli.py:98,3,table_conflict,(B) 文書の字に文言の語が出ない,受け止めの try の行範囲の外(別のファイルを含む)
formulas.py,177,SystemExit,危険な式を通した,main,,,,(D) SystemExit を直に投げる,自己試験の関数の中
rulematrix_v2.py,113,KeyError,rule={rule}: case に基準日 '{r.basis}' が無い,resolve,rules_cli.py:96,2,not_found_or_missing_input,(B) 文書の字に文言の語が出ない,受け止めの try の行範囲の外(別のファイルを含む)
rulematrix_v2.py,120,LookupError,rule={rule}: as_of={as_of} の知識で該当行なし,resolve,rules_cli.py:96,2,not_found_or_missing_input,(B) 文書の字に文言の語が出ない,受け止めの try の行範囲の外(別のファイルを含む)
rulematrix_v2.py,124,ValueError,rule={rule}: 同順位 {len(best)} 行が競合,resolve,rules_cli.py:98,3,table_conflict,(A) 文書の字に文言の語が出る,受け止めの try の行範囲の外(別のファイルを含む)
rulematrix_v2.py,194,SystemExit,未宣言次元を通してしまった,main,,,,(D) SystemExit を直に投げる,自己試験の関数の中
rules_cli.py,45,TypeError,type(o).__name__,j,受け止めの外,1,,(C) 受け止めの外で 1,
```

出力 2(番号 × 区分)はこうだ。

| 番号 | (A) | (B) | (C) | (D) | 計 |
|---|---|---|---|---|---|
| 0 | 0 | 0 | 0 | 0 | 0 |
| 1 | 0 | 0 | 1 | 0 | 1 |
| 2 | 0 | 5 | 0 | 0 | 5 |
| 3 | 1 | 2 | 0 | 0 | 3 |
| 番号なし | 0 | 0 | 0 | 2 | 2 |
| 計 | 1 | 7 | 1 | 2 | 11 |

3 に落ちる投げ場所は 3 か所で、文言に文書の語が出るのは 3 か所中 1 か所だった。

### 読み方

3 の行は、文書の字とずれていた。「3 なら表の不備」と読んで表を探しに行くと、式の安全評価に拒まれた場合には表の中に原因が無い。

2 の行は 5 か所すべてが (B) になった。ただし、これは字の一致だけで決めた区分だ。等級表の帯に入らない報酬月額(数式のファイルの 26 行目)は「該当なし」に近く、基準日の欄の欠け(行を引く関数のファイルの 113 行目)は「入力不足」に近い、と私は読む。120 行目の「該当行なし」は意味としては「該当なし」だが、字が 1 つ違うので道具は (B) にする。**2 の側は、理由の違う 2 つの種類が同じ番号に並んでいる、というところまでが道具の出力で、そこから先は人が読む。**

1 の行は、受け止めの外の 1 か所(出力の整形の関数の `TypeError`)だけだった。説明の文書の 29 行目には 1 の字が無い。docstring の 12 行目には「1 その他」が在る。

## 検証

テストは合成の fixture だけで走る。合成のソースは 4 本で、親で受ける例外・子で受ける例外・孫で受ける例外・受け止めの外・素の `raise`・変数の再送出・素の `except:`・`SystemExit`・自己試験の関数の中の `raise`・構文の壊れたファイルを入れた。読めるソースはどれも先頭に `1 / 0` を置いて、走らせれば必ず落ちるようにしてある(読むだけであることの確かめ)。構文の壊れたソースだけは、公開の検査を止めないようディスクに置かず、試験がメモリ上で渡す。

```
$ python -m pytest tools/exit_route -q -s
[measure] scan: 合成のソース 4 本から投げ場所 10 / 受け止め 6(番号を返す 4)/ 別枠 4
.[measure] 区分: (A) 2 / (B) 4 / (C) 3 / (D) 1、番号ごと 0:0 1:3 2:3 3:2 未登録:1 番号なし:1、検算 12 = 10 + 2
.[measure] 印: 自己試験 2 / try の外 4 / 登録に無い名前 1 / 文書に無い番号 1、別枠 1 / 2 / 1 / 1
...[measure] verify 5/5、ファイルの順を逆にしても出力 1 の指紋 ce3274bf811c は同じ
8 passed
```

性質テストは README の「いつも成り立つこと」の 1 文をそのまま検査にしている。try と受け止めと投げ場所を乱数で組んだ Python の字を作り、当て方をテストの中で別に書いて、道具の出力と突き合わせる。乱数は固定で、毎回同じ 300 通りだ。

私の記録の 4 ファイルに当てた結果の検算はこうなった。

```
投げ場所の数 = 区分の合計 + 別枠に回った raise : 11 = 11 + 0
出力 2 の合計 = 出力 1 の行数                   : 11 = 11
番号を返す受け止めの数 = 出力 3 に現れた受け止めの合計 : 2 = 2
2 回走らせて同じ指紋                            : true
ファイルの順を入れ替えても出力 1 が同じ         : true
routes.csv  sha256 6256a05cfedc…
routes.json sha256 bb920d1aba83…
```

1 本目の検算の左辺は、拾う側とは別に `ast.walk` で `Raise` の節を数え直した数だ。別枠は 4 種類とも 0 件で、番号を返さない受け止めが 6 つ在った(値の字を日付・整数・小数の順に試して駄目なら字のまま返す関数の 3 つ、自己試験の 2 つ、変換のファイルの 1 つ)。

## 図 2 流れと関所

![例外の投げ場所が終了コードの番号に落ちるまでを並べる流れ](figures/exit_route_flow.png)

CLI を走らせる箱、届くかを辿る箱、正しい番号に直す箱は描いていない。出口を終了コードに潰さない話は post_031、空でも止まらない欄は post_044、止める文と記録は post_086 で扱った。ここで見るのは投げ場所と番号の結び目だけだ。

## 道具

[exit_route](https://github.com/ChaiCroquis/deterministic-tools-jp/tree/main/tools/exit_route) に置いた。ライセンスは MIT。依存は標準ライブラリだけで、テストには pytest と hypothesis が要る。

```
python exit_route.py scan   --files a.py b.py [--out DIR]
python exit_route.py route  --files a.py b.py --hier hier.csv --docs docs.csv --out DIR [--selftest b.py::main]
python exit_route.py verify --files a.py b.py --hier hier.csv --docs docs.csv [--selftest b.py::main]
```

`route` は `routes.csv` と `routes.json` を書き、両方の sha256 を出す。`routes.json` には出力 3(番号ごとの文書の字と、落ちる例外の名前・投げ場所・受け止めの左右の表)と別枠も入る。`verify` は 5 つを見て、1 つでも落ちたら終了コード 3 を返す。

## 別の業種なら

どの業種でも、道具を呼ぶ側は終了コードの番号で次の手を分けやすく、番号の意味は文書の 1 行で済まされやすい。会計の取込なら「2 = 科目が見つからない」のつもりの番号に日付の字の不備も落ちる、EC の在庫連携なら「3 = 在庫の競合」のつもりの番号に設定ファイルの読めない字も落ちる、医療・介護の請求点検なら「1 = その他」に落ちる理由が文書に無い、といった形で同じ表が作れそうだと考えている(私はこれらを実測していない。同じ詰まり方になりそうな例だ)。道具が持つ欄は例外の名前・親の名前・番号・文書の字・ファイル名と行番号だけで、業種の語彙を持たない。Python で書かれた道具なら、対象のファイルと文書の 1 行を写すだけで、そのまま当てられる。

## できないこと

- 書かれた `raise` だけを拾う。呼んだ関数の中から上がる例外は見えない。たとえば私の記録のコマンドは、`--as-of` の日付の字を try の前(本体の 58 行目で呼ぶ関数の 35 行目)で読むので、日付の字が壊れていれば受け止めの外で 1 になる。数でない字を `Decimal` に渡したときの例外は `InvalidOperation` で、親は `ArithmeticError` の側だから `ValueError` の受け止めには落ちない。どちらも私が目で読んだことで、道具の出力には出ない
- 呼び出しの経路を辿らないので、受け止めの try の外の投げ場所が本当にそこへ届くかは言わない。印が付くだけだ
- 番号を返さない受け止め(握りつぶす `except ValueError: pass` など)は経路として見ない。数だけ出す
- 区分は字の一致だけで、文言の意味は読まない。どの番号が正しいかも、どう直すべきかも言わない
- 例外の親子は登録表に写した分だけだ。写し漏れた名前は「登録表に無い」の印になり、受け止めの外に回る
- 数字は 2026-12-25 時点の私の記録の 4 ファイルを 1 回読んだ値で、私の環境での話だ

自分でやる人へ: 道具と図の生成器は [GitHub](https://github.com/ChaiCroquis/deterministic-tools-jp) にあります(MIT、自由に使えます)。
自分の環境に合わせたい人へ: [GitHub の Issues](https://github.com/ChaiCroquis/deterministic-tools-jp/issues) で相談を受けます(道具の側を直して渡す形。データは預かりません)。
