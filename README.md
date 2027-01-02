# deterministic-tools-jp — 決定論の道具で現実の仕事を再現する(記事・図・スクリプトの置き場)

現実の仕事(データ移行、給与・社会保険の計算、帳票の突合)を **AI + 決定論の道具** で再現できるかを実測し、
手順・スクリプト・検証方法を省略せずに公開しています。記事は Blogger、道具と図の生成器はこの repo。

軸は「**SaaS と現場の実データのあいだをどう埋めるか**」。例は給与・社会保険(社労士の仕事)で書きますが、
部品は業種に依りません。記事ごとに「別の業種ならこう応用する」を添えます。

- 記事の一覧(ハブ): [決定論ツール — 記事と道具の一覧](https://chronicles-of-solo-parenting.blogspot.com/p/blog-page.html)(Blogger の固定ページ)
- 記事 #0: [同じ仕事を、AI と決定論の道具で組み直すと何が変わるか](https://chronicles-of-solo-parenting.blogspot.com/2026/09/ai.html)
- 立ち位置: 生成 AI(画像・動画モデル)ではなく、コードが計算で描く・検算する側。正確さ・再現性・量産が要る場所に寄せる

<!-- article-links:begin (publish/readme_links.py が台帳から生成。手で直さない) -->
## 記事の一覧

公開のたびに台帳から自動で更新しています。記事は Blogger、道具はこの repo の `tools/`。

| 公開日 | 記事 | 道具 |
|---|---|---|
| 2026-09-20 | [同じ仕事を、AI と決定論の道具で組み直すと何が変わるか](https://chronicles-of-solo-parenting.blogspot.com/2026/09/ai.html) | — |
| 2026-09-21 | [日本語 CSV の文字コードは、推測せずに順番に試す](https://chronicles-of-solo-parenting.blogspot.com/2026/09/csv.html) | [`tools/jp_charset`](tools/jp_charset) |
| 2026-09-22 | [和暦の日付は、改元の日を境界として西暦に直す](https://chronicles-of-solo-parenting.blogspot.com/2026/09/blog-post.html) | [`tools/wareki`](tools/wareki) |
| 2026-09-23 | [氏名の名寄せは、文字を寄せるところで止めて人に返す](https://chronicles-of-solo-parenting.blogspot.com/2026/09/blog-post_22.html) | [`tools/jp_name`](tools/jp_name) |
| 2026-09-24 | [会社名は寄せずに、公表されている番号で突き合わせる](https://chronicles-of-solo-parenting.blogspot.com/2026/09/blog-post_23.html) | [`tools/jp_corp`](tools/jp_corp) |
| 2026-09-26 | [書き出した取込 CSV は、読み戻して件数と合計を突き合わせる](https://chronicles-of-solo-parenting.blogspot.com/2026/09/csv_01431241508.html) | [`tools/intake_csv`](tools/intake_csv) |
| 2026-09-27 | [色は値ではないので、理由の列を先に置いてから塗る](https://chronicles-of-solo-parenting.blogspot.com/2026/09/blog-post_26.html) | [`tools/excel_report`](tools/excel_report) |
| 2026-09-28 | [同じ日付で引いても答えが変わるので、基準日と公表時点を列にする](https://chronicles-of-solo-parenting.blogspot.com/2026/09/blog-post_28.html) | [`tools/asof_table`](tools/asof_table) |
| 2026-09-29 | [数式は表の行に置き、丸め方は隣の列に書く](https://chronicles-of-solo-parenting.blogspot.com/2026/09/blog-post_137.html) | [`tools/formula_table`](tools/formula_table) |
| 2026-09-30 | [数表の更新は、いつ何が変わったかを台帳に残してから差し替える](https://chronicles-of-solo-parenting.blogspot.com/2026/09/blog-post_29.html) | [`tools/update_ledger`](tools/update_ledger) |
| 2026-10-01 | [公式の数表は、取れない場所を先に地図にしてから取りに行く](https://chronicles-of-solo-parenting.blogspot.com/2026/09/blog-post_30.html) | [`tools/source_pin`](tools/source_pin) |
| 2026-10-02 | [2 つの経路で同じ数字を取ったら、合わない前に「同じものか」を疑う](https://chronicles-of-solo-parenting.blogspot.com/2026/10/2.html) | [`tools/cross_route`](tools/cross_route) |
| 2026-10-03 | [人ごとと項目ごとに足して、両方が合うまで取込には渡さない](https://chronicles-of-solo-parenting.blogspot.com/2026/10/blog-post.html) | [`tools/tally_gate`](tools/tally_gate) |
| 2026-10-04 | [帳票の形が相手先ごとに違っても、核は太らせず読み取り係を足す](https://chronicles-of-solo-parenting.blogspot.com/2026/10/blog-post_03.html) | [`tools/reader_registry`](tools/reader_registry) |
| 2026-10-05 | [取り込めない行は直さずに、機械が決めてよいところまでで仕分ける](https://chronicles-of-solo-parenting.blogspot.com/2026/10/blog-post_04.html) | [`tools/intake_triage`](tools/intake_triage) |
| 2026-10-06 | [数表は AI に思い出させず、引いた行に版を焼いて渡す](https://chronicles-of-solo-parenting.blogspot.com/2026/10/ai.html) | [`tools/context_pack`](tools/context_pack) |
| 2026-10-07 | [AI が返した数値は、渡した行に在るかどうかだけで突き合わせる](https://chronicles-of-solo-parenting.blogspot.com/2026/10/ai_082792725.html) | [`tools/answer_check`](tools/answer_check) |
| 2026-10-08 | [検証は在るかを数えず、走らせた結果だけを台帳に残す](https://chronicles-of-solo-parenting.blogspot.com/2026/10/blog-post_07.html) | [`tools/check_census`](tools/check_census) |
| 2026-10-10 | [できないと書いたことは、道具の中に経路が無いことまで確かめる](https://chronicles-of-solo-parenting.blogspot.com/2026/10/blog-post_09.html) | [`tools/scope_ledger`](tools/scope_ledger) |
| 2026-10-11 | [同じ式でも、選び方を並べて答えが何通り出るかを先に数える](https://chronicles-of-solo-parenting.blogspot.com/2026/10/blog-post_10.html) | [`tools/variant_fan`](tools/variant_fan) |
| 2026-10-12 | [同じ中身でも行の順は変わるので、並べ方を表に書いてから並べる](https://chronicles-of-solo-parenting.blogspot.com/2026/10/blog-post_11.html) | [`tools/order_table`](tools/order_table) |
| 2026-10-13 | [同じ道具でも環境が違えば出力は変わるので、判定に入れない欄を先に表に書く](https://chronicles-of-solo-parenting.blogspot.com/2026/10/blog-post_12.html) | [`tools/env_match`](tools/env_match) |
| 2026-10-14 | [料率が変わる日が期間の途中に来るので、期間を先に境界で切ってから行を当てる](https://chronicles-of-solo-parenting.blogspot.com/2026/10/blog-post_13.html) | [`tools/span_split`](tools/span_split) |
| 2026-10-15 | [帯の境界ちょうどの値はどちらにも入るので、以上と未満を表に書いてから引く](https://chronicles-of-solo-parenting.blogspot.com/2026/10/blog-post_14.html) | [`tools/band_edge`](tools/band_edge) |
| 2026-10-16 | [空欄は 0 とも全部とも読めるので、欠けている意味を列ごとに書いてから引く](https://chronicles-of-solo-parenting.blogspot.com/2026/10/0.html) | [`tools/blank_kind`](tools/blank_kind) |
| 2026-10-17 | [差し替えた後にどれを出し直すかは、引いた版の指紋を結果に残してから決める](https://chronicles-of-solo-parenting.blogspot.com/2026/10/blog-post_16.html) | [`tools/recalc_scope`](tools/recalc_scope) |
| 2026-10-18 | [手元にある日付が引ける日付とは限らないので、日付の種別を先に台帳にする](https://chronicles-of-solo-parenting.blogspot.com/2026/10/blog-post_17.html) | [`tools/basis_map`](tools/basis_map) |
| 2026-10-19 | [本則と経過措置が同時に当たるので、どちらが勝つかを順位の欄に書いてから引く](https://chronicles-of-solo-parenting.blogspot.com/2026/10/blog-post_18.html) | [`tools/rank_clash`](tools/rank_clash) |
| 2026-10-20 | [公布された改正は表に先に入るので、効き始める日が来るまでは予定として別に返す](https://chronicles-of-solo-parenting.blogspot.com/2026/10/blog-post_19.html) | [`tools/future_row`](tools/future_row) |
| 2026-10-21 | [高い方が勝つ裁定は順位では決まらないので、比べる欄と単位と丸めの前後を先に書く](https://chronicles-of-solo-parenting.blogspot.com/2026/10/blog-post_20.html) | [`tools/compare_pick`](tools/compare_pick) |
| 2026-10-22 | [引ける年は数表ごとに違うので、計算に要る行がそろう期間を先に年表にする](https://chronicles-of-solo-parenting.blogspot.com/2026/10/blog-post_21.html) | [`tools/cover_stock`](tools/cover_stock) |
| 2026-10-23 | [返ってきた値で計算が終わるとは限らないので、残る一手を境界の表に書く](https://chronicles-of-solo-parenting.blogspot.com/2026/10/blog-post_22.html) | [`tools/handoff_edge`](tools/handoff_edge) |
| 2026-10-24 | [計算に要るものは引数の欄を見ても分からないので、入力の出どころを下まで辿って一覧にする](https://chronicles-of-solo-parenting.blogspot.com/2026/10/blog-post_23.html) | [`tools/input_chain`](tools/input_chain) |
| 2026-10-25 | [埋まっている欄でも裏付けは同じでないので、行を由来の軸で並べ直す](https://chronicles-of-solo-parenting.blogspot.com/2026/10/blog-post_24.html) | [`tools/backing_axis`](tools/backing_axis) |
| 2026-10-26 | [今年の表の変更前の欄は去年の表と重なるので、検算に使うか収録に使うかを行ごとに書く](https://chronicles-of-solo-parenting.blogspot.com/2026/10/blog-post_25.html) | [`tools/overlap_check`](tools/overlap_check) |
| 2026-10-27 | [自動で更新すると書いた表も最後に動いた日は別なので、宣言した周期と実行の履歴を突き合わせる](https://chronicles-of-solo-parenting.blogspot.com/2026/10/blog-post_26.html) | [`tools/cadence_gap`](tools/cadence_gap) |
| 2026-10-28 | [引ける行をそのまま積んでも答えは変わらないので、どの問いからも参照されない行を先に数える](https://chronicles-of-solo-parenting.blogspot.com/2026/10/blog-post_28.html) | [`tools/idle_rows`](tools/idle_rows) |
| 2026-10-29 | [手元で引ける行がそのまま配れる行とは限らないので、許諾の名前と要る欄を行に書いてから出す](https://chronicles-of-solo-parenting.blogspot.com/2026/10/blog-post_763.html) | [`tools/share_terms`](tools/share_terms) |
| 2026-10-30 | [落ちた回が障害とは限らないので、実行の記録を成功率にせず回ごとに分ける](https://chronicles-of-solo-parenting.blogspot.com/2026/10/blog-post_29.html) | [`tools/run_kinds`](tools/run_kinds) |
| 2026-10-31 | [新しい行を足しても前の行は閉じないので、閉じる端を足す前に一覧にする](https://chronicles-of-solo-parenting.blogspot.com/2026/10/blog-post_30.html) | [`tools/edge_close`](tools/edge_close) |
| 2026-11-01 | [表に入らないと書いた項目も行き先は別なので、誰がどこで埋めるかの軸で並べ直す](https://chronicles-of-solo-parenting.blogspot.com/2026/10/blog-post_31.html) | [`tools/fill_owner`](tools/fill_owner) |
| 2026-11-02 | [数表が動く時期は行ごとに別なので、改定の記載を一覧にしてから確認の枠を決める](https://chronicles-of-solo-parenting.blogspot.com/2026/11/blog-post.html) | [`tools/change_slot`](tools/change_slot) |
| 2026-11-03 | [一致した件数は確かめた行数とは限らないので、件数の単位と掛けた次元を先に分ける](https://chronicles-of-solo-parenting.blogspot.com/2026/11/blog-post_02.html) | [`tools/count_basis`](tools/count_basis) |
| 2026-11-04 | [差分の件数が 0 の回でも出力の指紋は変わるので、2 経路で並べてから書く](https://chronicles-of-solo-parenting.blogspot.com/2026/11/0-2.html) | [`tools/diff_tally`](tools/diff_tally) |
| 2026-11-05 | [数表を貼るのをやめても渡す欄を決める推論は残るので、空でも止まらない欄を先に数える](https://chronicles-of-solo-parenting.blogspot.com/2026/11/blog-post_04.html) | [`tools/quiet_slots`](tools/quiet_slots) |
| 2026-11-06 | [同じ処理が散った箇所も同じ写しとは限らないので、まとめる前に文字の一致で段に分ける](https://chronicles-of-solo-parenting.blogspot.com/2026/11/blog-post_05.html) | [`tools/copy_grade`](tools/copy_grade) |
| 2026-11-07 | [入れ替えてよい経路も入れ替えられるとは限らないので、受け入れ検査の所属を先に分ける](https://chronicles-of-solo-parenting.blogspot.com/2026/11/blog-post_06.html) | [`tools/swap_ready`](tools/swap_ready) |
| 2026-11-08 | [対象外と書いた項目も表に行が無いとは限らないので、触れている線と在り所を 1 行 1 件で分ける](https://chronicles-of-solo-parenting.blogspot.com/2026/11/1-1.html) | [`tools/off_scope`](tools/off_scope) |
| 2026-11-09 | [公表時点の欄が埋まっていても当時の知識とは限らないので、仮置きの種類と再現が届く範囲を行ごとに分ける](https://chronicles-of-solo-parenting.blogspot.com/2026/11/blog-post_08.html) | [`tools/asof_reach`](tools/asof_reach) |
| 2026-11-10 | [いまの総行数が合っていても途中の増減は消えるので、期首と増減を回ごとに歩いて総数に当てる](https://chronicles-of-solo-parenting.blogspot.com/2026/11/blog-post_09.html) | [`tools/roll_forward`](tools/roll_forward) |
| 2026-11-11 | [出どころを入れ替えた回も台帳には件数しか残らないので、主の出どころが替わった日と古い側の役を一覧にする](https://chronicles-of-solo-parenting.blogspot.com/2026/11/blog-post_10.html) | [`tools/source_shift`](tools/source_shift) |
| 2026-11-12 | [役割の一覧に並んだファイルも失って戻せるかは別なので、誰が書くかと作り直す元の軸で並べ直す](https://chronicles-of-solo-parenting.blogspot.com/2026/11/blog-post_11.html) | [`tools/regen_axis`](tools/regen_axis) |
| 2026-11-13 | [自動で差し替えると書いた数表も来年の原本の場所は別の話なので、置き場の決まり方を下の層まで並べる](https://chronicles-of-solo-parenting.blogspot.com/2026/11/blog-post_12.html) | [`tools/locator_kind`](tools/locator_kind) |
| 2026-11-14 | [思い出して書いた数と引いてきた数は同じ項目でも別の経路なので、単位をそろえてから横に並べる](https://chronicles-of-solo-parenting.blogspot.com/2026/11/blog-post_13.html) | [`tools/recall_tally`](tools/recall_tally) |
| 2026-11-15 | [部品と詰まり方が 1 対 1 だと書いた計画も、対応を書いた行は一部にしか無いので、線の内と外と記載なしを 1 枚に並べる](https://chronicles-of-solo-parenting.blogspot.com/2026/11/1-1-1.html) | [`tools/part_map`](tools/part_map) |
| 2026-11-16 | [次の一歩と書いた項目も翌日の作業状況に同じ形で残るとは限らないので、宣言を割ってから後の記載に当てる](https://chronicles-of-solo-parenting.blogspot.com/2026/11/blog-post_15.html) | [`tools/step_carry`](tools/step_carry) |
| 2026-11-17 | [取ってきて置いたファイルも抽出に使われたとは限らないので、置き場の本数と出典の欄の記載を並べる](https://chronicles-of-solo-parenting.blogspot.com/2026/11/blog-post_16.html) | [`tools/stock_use`](tools/stock_use) |
| 2026-11-18 | [終わると書いた行も日付で閉じるとは限らないので、対象の線で閉じる行を 1 行 1 件で並べる](https://chronicles-of-solo-parenting.blogspot.com/2026/11/1-1_02009248762.html) | [`tools/cohort_close`](tools/cohort_close) |
| 2026-11-19 | [差分に替わったと出た行も値が替わったとは限らないので、前と後を欄ごとに見比べる](https://chronicles-of-solo-parenting.blogspot.com/2026/11/blog-post_18.html) | [`tools/change_kind`](tools/change_kind) |
| 2026-11-20 | [時刻の欄の頭の日付を切り出しても現地の日付とは限らないので、時差の印を読んでから日ごとに並べる](https://chronicles-of-solo-parenting.blogspot.com/2026/11/blog-post_19.html) | [`tools/stamp_day`](tools/stamp_day) |
| 2026-11-21 | [改定の欄に前と後が矢印で書いてあっても表に前の行と後の行が在るとは限らないので、矢印の意味を分けてから前と後を行ごとに並べる](https://chronicles-of-solo-parenting.blogspot.com/2026/11/blog-post_20.html) | [`tools/arrow_split`](tools/arrow_split) |
| 2026-11-22 | [式が呼べる関数の一覧が在っても境目を確かめた記載が関数ごとに在るとは限らないので、働きの軸で並べ直して検証の記載を横に置く](https://chronicles-of-solo-parenting.blogspot.com/2026/11/blog-post_21.html) | [`tools/call_axis`](tools/call_axis) |
| 2026-11-23 | [失敗と書かれた回も止まった場所が同じとは限らないので、エラーの欄に残った印を下の層まで並べる](https://chronicles-of-solo-parenting.blogspot.com/2026/11/blog-post_22.html) | [`tools/halt_depth`](tools/halt_depth) |
| 2026-11-24 | [総数の下に内訳が並んでいても足して総数になるとは限らないので、数の付いた項目と付いていない項目を分けてから足す](https://chronicles-of-solo-parenting.blogspot.com/2026/11/blog-post_23.html) | [`tools/part_sum`](tools/part_sum) |
| 2026-11-25 | [項目名の全角と半角を揃えても別の文書の呼び方と同じ字になるとは限らないので、畳んで同じになる対とならない対を分けて並べる](https://chronicles-of-solo-parenting.blogspot.com/2026/11/blog-post_24.html) | [`tools/label_fold`](tools/label_fold) |
| 2026-11-26 | [次回改定の予定が行に付いていても行が動いてきた月日と同じとは限らないので、予定の月日と行の開始の月日を数表ごとに並べる](https://chronicles-of-solo-parenting.blogspot.com/2026/11/blog-post_25.html) | [`tools/due_month`](tools/due_month) |
| 2026-11-27 | [式に書いてよい語の一覧が在っても式がその語を全部使っているとは限らないので、許した語と式に出てくる語を一語一行で並べる](https://chronicles-of-solo-parenting.blogspot.com/2026/11/blog-post_27.html) | [`tools/allow_use`](tools/allow_use) |
| 2026-11-28 | [年度の数表が替わっても全部の地域が同じ日に新しい行へ移るとは限らないので、切り替わりの途中の日ごとに前の行に居る地域を並べる](https://chronicles-of-solo-parenting.blogspot.com/2026/11/blog-post_96.html) | [`tools/switch_lag`](tools/switch_lag) |
| 2026-11-29 | [小数の誤差で端数が狂うと書いてあっても狂う向きが書かれたとおりとは限らないので、ちょうど半分の行を計算の順ごとに並べる](https://chronicles-of-solo-parenting.blogspot.com/2026/11/blog-post_28.html) | [`tools/tie_side`](tools/tie_side) |
| 2026-11-30 | [出典の欄に元号の年が書いてあっても行が始まる年と同じとは限らないので、年の印の書き方ごとに始まる年と並べる](https://chronicles-of-solo-parenting.blogspot.com/2026/11/blog-post_29.html) | [`tools/era_shelf`](tools/era_shelf) |
| 2026-12-01 | [数表の版が替わって帯の数が同じでも同じ値が同じ帯に入るとは限らないので、前の版と後の版の境目を同じ軸に重ねて切れ目ごとに並べる](https://chronicles-of-solo-parenting.blogspot.com/2026/11/blog-post_30.html) | [`tools/band_shift`](tools/band_shift) |
| 2026-12-02 | [呼び出しの値は日付と数値と真偽と文字列に読むと書いてあっても渡した字がそのとおりの型に落ちるとは限らないので、字の形の軸で並べ直して落ちる型を横に置く](https://chronicles-of-solo-parenting.blogspot.com/2026/12/blog-post.html) | [`tools/arg_shape`](tools/arg_shape) |
| 2026-12-03 | [道具は統一行を引くと書いてあっても本番と呼ばれたファイルを開いているとは限らないので、入口から開くファイルまでを下の層へ辿って並べる](https://chronicles-of-solo-parenting.blogspot.com/2026/12/blog-post_02.html) | [`tools/open_trail`](tools/open_trail) |
| 2026-12-04 | [記録の指紋が全部一致したと出ても置き場のファイルが全部確かめられたとは限らないので、記録の側と置き場の側の両方から並べる](https://chronicles-of-solo-parenting.blogspot.com/2026/12/blog-post_03.html) | [`tools/seal_recount`](tools/seal_recount) |
| 2026-12-05 | [値の隣に単位の欄が在る表でも全部の値に単位が書いてあるとは限らないので、単位の印の在り所ごとに線の内と外を並べる](https://chronicles-of-solo-parenting.blogspot.com/2026/12/blog-post_04.html) | [`tools/unit_marks`](tools/unit_marks) |
| 2026-12-06 | [棚卸しの表に引く軸が書いてあっても表の行が同じ軸を持っているとは限らないので、書いた軸と行が持つ軸を項目ごとに左右に並べる](https://chronicles-of-solo-parenting.blogspot.com/2026/12/blog-post_05.html) | [`tools/key_axes`](tools/key_axes) |
| 2026-12-07 | [数表の行に欄が載っていても引いた出力にその欄が出てくるとは限らないので、行が持つ欄と出力に出る欄を 1 欄 1 行で並べる](https://chronicles-of-solo-parenting.blogspot.com/2026/12/1-1.html) | [`tools/field_pass`](tools/field_pass) |
| 2026-12-08 | [計算に使う数が数表の行に在っても式の字の中の数まで行に在るとは限らないので、式に書かれた数を在り所ごとに並べる](https://chronicles-of-solo-parenting.blogspot.com/2026/12/blog-post_07.html) | [`tools/inline_nums`](tools/inline_nums) |
| 2026-12-09 | [数表が何行あると書いてあっても行の数が引ける値の数とは限らないので、行の数と値の数を項目ごとに左右に並べる](https://chronicles-of-solo-parenting.blogspot.com/2026/12/blog-post_08.html) | [`tools/row_grain`](tools/row_grain) |
| 2026-12-10 | [帯の端に日付が書いてあってもその日が実際の端とは限らないので、端の印を読んでから年ごとの棚に並べる](https://chronicles-of-solo-parenting.blogspot.com/2026/12/blog-post_09.html) | [`tools/open_ends`](tools/open_ends) |
| 2026-12-11 | [新しい行が始まっていても値が動いたとは限らないので、行の境目と値の境目を項目ごとに左右に並べる](https://chronicles-of-solo-parenting.blogspot.com/2026/12/blog-post_10.html) | [`tools/value_runs`](tools/value_runs) |
| 2026-12-12 | [同じ事業の種類という言葉でも数表ごとに分け方は別なので、一方の表の行をもう一方の分け方の軸で並べ直す](https://chronicles-of-solo-parenting.blogspot.com/2026/12/blog-post_11.html) | [`tools/class_bridge`](tools/class_bridge) |
| 2026-12-13 | [AI に渡る値に出典が付いていても誰がその値を表に起こしたかは下の層にしか無いので、作り手の欄を層ごとに降りて並べる](https://chronicles-of-solo-parenting.blogspot.com/2026/12/ai.html) | [`tools/maker_depth`](tools/maker_depth) |
| 2026-12-14 | [実行の台帳の増えた行数が表の行数と合っても同じ行を数えたとは限らないので、回ごとに台帳と作り手と文書の数を並べる](https://chronicles-of-solo-parenting.blogspot.com/2026/12/blog-post_13.html) | [`tools/run_routes`](tools/run_routes) |
| 2026-12-15 | [出典の字にファイル名が書いてあっても URL がそのファイルを指すとは限らないので、字の中の名と URL の末尾を行ごとに左右に並べる](https://chronicles-of-solo-parenting.blogspot.com/2026/12/url-url.html) | [`tools/url_tail`](tools/url_tail) |
| 2026-12-16 | [年齢や勤めた年数の帯で行を引く表でも全部の組み合わせに行が在るとは限らないので、帯の切れ目で升目に割って行の無い升目と端の外を並べる](https://chronicles-of-solo-parenting.blogspot.com/2026/12/blog-post_15.html) | [`tools/sel_cells`](tools/sel_cells) |
| 2026-12-23 | [止める文が書いてあっても止めた記録が在るとは限らないので、止める文と実行の記録を文ごとに結んで並べる](https://chronicles-of-solo-parenting.blogspot.com/2026/12/blog-post_22.html) | [`tools/stop_use`](tools/stop_use) |
| 2026-12-24 | [数表を引く呼び出しが同じ字でも呼んだ日によって答えが同じとは限らないので、知識の日付の切れ目を呼び出しごとに並べる](https://chronicles-of-solo-parenting.blogspot.com/2026/12/blog-post_23.html) | [`tools/call_day`](tools/call_day) |
| 2026-12-25 | [終了コードの 3 は表の競合と書いてあっても 3 で返る理由が競合だけとは限らないので、例外の投げ場所を終了コードごとに並べる](https://chronicles-of-solo-parenting.blogspot.com/2026/12/3-3.html) | [`tools/exit_route`](tools/exit_route) |
| 2026-12-26 | [出力の指紋が前の回と違っても新しい中身とは限らないので、指紋ごとに初めて出た回と戻ってきた回を時系列に並べる](https://chronicles-of-solo-parenting.blogspot.com/2026/12/blog-post_26.html) | [`tools/hash_return`](tools/hash_return) |
| 2026-12-27 | [数表の区分の分け方が全部の期間で同じとは限らないので、切り替わりの日ごとにその日に効いている区分を並べて現れた区分と消えた区分を出す](https://chronicles-of-solo-parenting.blogspot.com/2026/12/blog-post_826.html) | [`tools/sel_epochs`](tools/sel_epochs) |
| 2026-12-28 | [数表の行に見張る先の URL が書いてあっても rule ごとに別の場所を見張っているとは限らないので、行を見張る先の軸で並べ直す](https://chronicles-of-solo-parenting.blogspot.com/2026/12/url-rule.html) | [`tools/watch_axis`](tools/watch_axis) |
| 2026-12-29 | [式の計算を呼んだ出力に使った行の一覧が付いていても式の一覧から辿った rule と同じ数とは限らないので、二つを呼び出しごとに横に並べる](https://chronicles-of-solo-parenting.blogspot.com/2026/12/rule.html) | [`tools/dep_tally`](tools/dep_tally) |
| 2026-12-30 | [式の一覧の出典の欄に字が書いてあっても辿れる先が在るとは限らないので、出典の字を指す先の種類ごとに下の層へ降りて並べる](https://chronicles-of-solo-parenting.blogspot.com/2026/12/blog-post_29.html) | [`tools/src_depth`](tools/src_depth) |
| 2026-12-31 | [ファイルの台帳に種類が書いてあっても中身がその種類で始まるとは限らないので、台帳の種類と拡張子と先頭のバイトを行ごとに並べる](https://chronicles-of-solo-parenting.blogspot.com/2026/12/blog-post_30.html) | [`tools/kind_head`](tools/kind_head) |
| 2027-01-01 | [数表の行の形に順位や未確定の欄が用意してあっても行がその値を使っているとは限らないので、欄ごとに持てる値と行が持つ値を並べる](https://chronicles-of-solo-parenting.blogspot.com/2026/12/blog-post_31.html) | [`tools/slot_use`](tools/slot_use) |
| 2027-01-02 | [式に渡す値がどれでも表のどこかの帯に入るとは限らないので、表ごとに値の軸の端と帯の間の切れ目を並べる](https://chronicles-of-solo-parenting.blogspot.com/2027/01/blog-post.html) | [`tools/value_reach`](tools/value_reach) |
<!-- article-links:end -->

## この repo に入っているもの

| ディレクトリ | 中身 |
|---|---|
| `articles/` | 記事の正本(Markdown、frontmatter 付き)。Blogger へはここから投稿する |
| `figures/` | 図の生成器(fig-kit)と、その入力 JSON・生成済み SVG / PNG。記事内の図は全てここから決定論で生成(数値が変われば図も変わる) |
| `publish/` | Blogger 投稿係(公式 API v3)。既定は dry-run。設定ファイルの実体は含めない(`blogger.example.toml` を参照) |
| `tools/` | 記事ごとの小さな道具(1 記事 = 1 道具)。stdlib 中心、`tests/` と合成データの `fixtures/` 付き。外部依存は道具ごとの `requirements.txt`(版を固定)。CI は道具ごとの venv にそれだけを入れてテストを実行 |

## 図の生成(fig-kit)

```bash
cd figures
python -X utf8 f2_matrix_grid.py core_pack_quadrant.json   # JSON → SVG → PNG(Inkscape CLI)
```

前提: Python 3.11+、Inkscape 1.4(`f2_matrix_grid.py` 冒頭の `INKSCAPE` パスを環境に合わせる)。3D の図は Blender 5.x + bpy(生成器は記事と一緒に追加していく)。

## 投稿係(publish/)

```bash
cd publish
python -X utf8 test_blogger_publish.py            # オフライン検証(API 不要)
python -X utf8 blogger_publish.py ../articles/x.md  # dry-run → out/x.html
```

`--publish` を付けた時だけ Blogger API を叩く。認証・投稿の実体は別 repo(Sentinel の blogloop)を `sentinel_root` から import する設計で、資格情報はこの repo に一切置かない。

## 入っていないもの(意図的)

- 顧客データ、取引先や個人を特定できる情報(業種表現のみ)。書き手の所属を示す情報も置かない(この repo は個人の記録として書く)
- 事業計画・棚卸し・台帳・設定の実体(別の非公開 repo)
- 資格情報・トークン(Windows 資格情報マネージャー側)

公開前に `publish/scan_public.py` が秘密・ローカルパス・メールアドレスの混入を検査する(CI でも実行)。

## ライセンス

[MIT License](LICENSE)。コード・図の生成器・生成した図・記事本文を含む repo 全体に適用します(第三者の再利用・改変・再配布を許可、著作権表示の保持のみ条件)。
図や手順を記事や資料に転載する場合は、この repo へのリンクを添えてもらえると助かります(義務ではありません)。

## 状態

2026-09-20 開設。記事が増えるごとに `articles/`、上の「記事の一覧」、Blogger のハブページを更新します(一覧は公開のたびに台帳から自動で更新)。
