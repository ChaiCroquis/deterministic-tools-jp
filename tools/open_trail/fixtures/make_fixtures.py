"""置き場の 3 表を書き出す生成器(標準ライブラリのみ)。python make_fixtures.py で fixtures/ の下を作り直す。

  gousei/             合成の表(架空のスクリプト名とファイル名)
  kowashita/          崩した表(別枠 6 つのうち 5 つが出る)
  kowashita_iriguchi0/ 入口が 1 つも残らない表
  shutten/            公開されている sharoushi-rules の .py と文書 2 本から、私が行番号つきで起こした表
                      (見た字の日付は 2026-09-20。どのスクリプトも走らせていない)
"""
from __future__ import annotations

import csv
from pathlib import Path

HERE = Path(__file__).resolve().parent
NOTE_COLS = ["記載のid", "文書", "入口", "ファイル", "記載の種類", "記載", "出典"]
EDGE_COLS = ["辺のid", "上", "下", "辺の種類", "条件", "出典"]
ENTRY_COLS = ["入口のid", "起点", "呼び方", "出典"]

RUN, IMP, RD, WR, MV, NM = "起動する", "取り込む", "読むために開く", "書くために開く", "移す・写す", "名前だけ"


def put(folder: str, notes, edges, entries) -> None:
    d = HERE / folder
    d.mkdir(parents=True, exist_ok=True)
    for name, cols, rows in (("kisai.csv", NOTE_COLS, notes), ("hen.csv", EDGE_COLS, edges), ("iriguchi.csv", ENTRY_COLS, entries)):
        with open(d / name, "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(cols)
            w.writerows(rows)


# ---------------------------------------------------------------- 合成
def gousei():
    notes = [
        ["k1", "tebiki.md", "", "daicho.json", "役の名前", "daicho.json | 正本", "tebiki.md L4"],
        ["k2", "tebiki.md", "", "daicho.json", "守ると書いた", "検査に落ちたら正本は前のまま", "tebiki.md L9"],
        ["k3", "tebiki.md", "", "furui.json", "役の名前", "furui.json | 控え", "tebiki.md L5"],
        ["k4", "tebiki.md", "G3", "kiroku.log", "書き先", "kousin.py が記録を書く", "tebiki.md L6"],
        ["k5", "tebiki.md", "G1", "daicho.json", "読み先", "hiku.py は正本を読む", "tebiki.md L7"],
    ]
    edges = [
        ["g01", "hiku.py", "daicho.json", RD, "", "hiku.py L12"],
        ["g02", "shiraberu.py", "kumu.py", IMP, "環境変数 KAKISAKI が無ければ kari.json を入れる", "shiraberu.py L8"],
        ["g03", "kumu.py", "uketori.csv", RD, "", "kumu.py L20"],
        ["g04", "kumu.py", "kari.json", WR, "書き先は KAKISAKI の値", "kumu.py L31"],
        ["g05", "kumu.py", "daicho.json", NM, "", "kumu.py L5"],
        ["g06", "kousin.py", "daicho.json", RD, "在るとき", "kousin.py L40"],
        ["g07", "kousin.py", "furui.json", MV, "正本から写す", "kousin.py L52"],
        ["g08", "kousin.py", "daicho.json", MV, "仮の名前から移す", "kousin.py L53"],
        ["g09", "kousin.py", "kiroku.log", WR, "", "kousin.py L60"],
        ["g10", "kousin.py", "mawaru_a.py", RUN, "", "kousin.py L33"],
        ["g11", "mawaru_a.py", "mawaru_b.py", IMP, "", "mawaru_a.py L2"],
        ["g12", "mawaru_b.py", "mawaru_a.py", IMP, "try の中", "mawaru_b.py L3"],
        ["g13", "mawaru_b.py", "uketori.csv", RD, "", "mawaru_b.py L9"],
        ["g14", "kaku.py", "kiroku.log", WR, "", "kaku.py L7"],
    ]
    entries = [
        ["G1", "hiku.py", "python hiku.py <名前>", "tebiki.md L12"],
        ["G2", "shiraberu.py", "python shiraberu.py", "tebiki.md L13"],
        ["G3", "kousin.py", "python kousin.py(週に 1 回)", "tebiki.md L14"],
        ["G4", "kaku.py", "python kaku.py", "tebiki.md L15"],
    ]
    put("gousei", notes, edges, entries)


# ---------------------------------------------------------------- 崩した表
def kowashita():
    notes = [
        ["k1", "tebiki.md", "", "daicho.json", "役の名前", "daicho.json | 正本", "tebiki.md L4"],
        ["k2", "tebiki.md", "", "daicho.json", "守ると書いた", "正本は前のまま", ""],
        ["k3", "tebiki.md", "", "furui.json", "たぶん読む", "furui.json | 控え", "tebiki.md L5"],
    ]
    edges = [
        ["h1", "hiku.py", "daicho.json", RD, "", "hiku.py L12"],
        ["h2", "hiku.py", "uketori.csv", RD, "", ""],
        ["h3", "hiku.py", "kari.json", WR, "", "hiku.py L20"],
        ["h3", "hiku.py", "kiroku.log", WR, "", "hiku.py L21"],
        ["h4", "hiku.py", "furui.json", "のぞく", "", "hiku.py L22"],
        ["h5", "hiku.py", "wa_a.py", IMP, "", "hiku.py L2"],
        ["h6", "wa_a.py", "hiku.py", IMP, "", "wa_a.py L2"],
    ]
    entries = [
        ["E1", "hiku.py", "python hiku.py", "tebiki.md L12"],
        ["E2", "inai.py", "python inai.py", "tebiki.md L13"],
        ["E3", "hiku.py", "python hiku.py --betsu", ""],
    ]
    put("kowashita", notes, edges, entries)
    put("kowashita_iriguchi0", notes, edges, [["E2", "inai.py", "python inai.py", "tebiki.md L13"]])


# ---------------------------------------------------------------- 出典つきの表(sharoushi-rules)
R = "sharoushi-rules "
CLI, PIPE = "rules_cli.py main", "pipeline.py"
U_CLI, U_ST, U_SOLO = "unify.py(rules_cli.py が取り込む)", "unify.py(pipeline.py の子)", "unify.py(単体)"
F_CLI, F_ST, F_SOLO = "formulas.py(rules_cli.py が取り込む)", "formulas.py(pipeline.py の子)", "formulas.py(単体)"
PROD, PREV, STAGE, TMP = "rules_unified.json", "rules_unified.prev.json", "rules_unified.stage.json", "rules_unified.cli-tmp.json"
UP = "jp-payroll-mcp/src/data/"
UPS = ["insurance-r8.json", "employment-insurance.json", "minimum-wage.json", "workers-comp-r6.json", "consumption-tax.json", "freshness.json"]
EX = [("extract_kyoukaikenpo.py", "sources/kyoukaikenpo/extracted.json", 105, 164),
      ("extract_koyou.py", "sources/mhlw/extracted_koyou.json", 155, 165),
      ("extract_nenkin.py", "sources/nenkin/extracted_nenkin.json", 126, 166)]


def unify_edges(prefix: str, node: str, target: str, cond: str):
    """unify.py の同じ行を、書き先の替わる呼ばれ方ごとに起こす。"""
    e = [
        [f"{prefix}01", node, UP + "freshness.json", RD, "", R + "unify.py L73(load は L20)"],
        [f"{prefix}02", node, "sources/kyoukaikenpo/extracted.json", RD, "", R + "unify.py L88"],
        [f"{prefix}03", node, UP + "employment-insurance.json", RD, "", R + "unify.py L126(load は L20)"],
        [f"{prefix}04", node, UP + "minimum-wage.json", RD, "", R + "unify.py L136(load は L20)"],
        [f"{prefix}05", node, UP + "workers-comp-r6.json", RD, "", R + "unify.py L146(load は L20)"],
        [f"{prefix}06", node, UP + "consumption-tax.json", RD, "", R + "unify.py L152(load は L20)"],
        [f"{prefix}07", node, "sources/mhlw/extracted_koyou.json", RD, "", R + "unify.py L161"],
        [f"{prefix}08", node, "sources/nenkin/extracted_nenkin.json", RD, "", R + "unify.py L203"],
        [f"{prefix}09", node, target, WR, cond, R + "unify.py L254(書き先を決めるのは L17)"],
        [f"{prefix}10", node, UP + "insurance-r8.json", RD, "try の中。FileNotFoundError なら飛ばす(L287)", R + "unify.py L280(load は L20)"],
        [f"{prefix}11", node, "jp-payroll-mcp/test/official-fixture.json", NM, "FIX に名前を置く行だけで、FIX を使う行は無い", R + "unify.py L16"],
    ]
    return e


def formulas_edges(prefix: str, node: str, unify_node: str | None):
    e = [[f"{prefix}01", node, PROD, NM, "load_rows の引数 path の既定値。関数の中で path は使われない", R + "formulas.py L140"]]
    if unify_node:
        e += [
            [f"{prefix}02", node, unify_node, IMP, "main が呼ぶ load_rows(L145)の中の import unify", R + "formulas.py L141"],
            [f"{prefix}03", node, "formulas.json", WR, "", R + "formulas.py L199"],
            [f"{prefix}04", node, "formulas.json", WR, "", R + "formulas.py L201"],
        ]
    return e


def shutten():
    l10 = "`unify.py` | 抽出 JSON (自前 3 本 + 上流) → 統一行 `rules_unified.json`"
    l16 = "`extract_kyoukaikenpo.py` / `extract_koyou.py` / `extract_nenkin.py` | 公式 xlsx / PDF / HTML → `sources/*/extracted*.json`"
    l18 = "`jp-payroll-mcp/` | 上流 clone (MIT)。script は実行しない、`src/data/*.json` を読むだけ (協会けんぽは照合専用)"
    l15 = "`manifest.json` / `CHANGELOG.jsonl` | 最終実行の状態 / 全実行の履歴 (status・差分・sha256・上流 commit) | pipeline が書く"
    l11 = "`formulas.py` / `formulas.json` | 数式 registry (data)。ast 制限付き安全評価、Decimal、端数処理 | pipeline / CLI"
    l163 = "`rules_unified.json` / `rules_unified.prev.json` | 本番 / 前回"
    notes = [
        ["K01", "README.md", "", PROD, "守ると書いた", "検証に落ちれば `manifest.json.status = failed`、本番 `rules_unified.json` は前回のまま", R + "README.md L34"],
        ["K02", "STATUS_2026-09-20.md", "", PROD, "守ると書いた", "失敗したら本番 rules_unified.json は前回のまま", R + "STATUS_2026-09-20.md L51"],
        ["K03", "STATUS_2026-09-20.md", "", PROD, "役の名前", l163, R + "STATUS_2026-09-20.md L163"],
        ["K04", "STATUS_2026-09-20.md", "", PREV, "役の名前", l163, R + "STATUS_2026-09-20.md L163"],
        ["K05", "README.md", "N2", PROD, "書き先", l10, R + "README.md L10(実行者の列は pipeline)"],
    ]
    n = 6
    for _, f, _, st in EX:
        notes.append([f"K{n:02d}", "README.md", "N2", f, "読み先", l10, R + f"README.md L10(「自前 3 本」を名前に開いたのは私。名前は STATUS_2026-09-20.md L{st})"])
        n += 1
    for _, f, _, st in EX:
        notes.append([f"K{n:02d}", "README.md", "N2", f, "書き先", l16, R + f"README.md L16(* を名前に開いたのは私。名前は STATUS_2026-09-20.md L{st})"])
        n += 1
    for u in UPS:
        notes.append([f"K{n:02d}", "README.md", "N2", UP + u, "読み先", l18, R + "README.md L18(* を 6 本の名前に開いたのは私。名前は pipeline.py L22)"])
        n += 1
    notes += [
        [f"K{n:02d}", "README.md", "N2", "manifest.json", "書き先", l15, R + "README.md L15"],
        [f"K{n + 1:02d}", "README.md", "N2", "CHANGELOG.jsonl", "書き先", l15, R + "README.md L15"],
        [f"K{n + 2:02d}", "README.md", "N2", "sources_manifest.json", "読み先", "`sources_manifest.json` | 公式 source の URL 台帳 (fetch はここだけ見る)", R + "README.md L17"],
        [f"K{n + 3:02d}", "README.md", "N1", "formulas.json", "役の名前", l11, R + "README.md L11(実行者の列は pipeline / CLI)"],
        [f"K{n + 4:02d}", "README.md", "N2", "formulas.json", "役の名前", l11, R + "README.md L11(実行者の列は pipeline / CLI)"],
    ]

    env_child = "子の実行すべてに RULES_OUT = rules_unified.stage.json を渡す(L26)"
    edges = [
        ["c01", CLI, U_CLI, IMP, "命令の分岐(L62)より前の行。L20 が RULES_OUT を setdefault で rules_unified.cli-tmp.json にしている", R + "rules_cli.py L59"],
        ["c02", CLI, F_CLI, IMP, "命令の分岐(L62)より前の行", R + "rules_cli.py L59"],
        ["c03", CLI, "manifest.json", RD, "cmd == \"status\" の分岐(L80)の中。ファイルが在るとき", R + "rules_cli.py L81"],
        ["c04", CLI, UP + "freshness.json", RD, "cmd == \"status\" の分岐(L80)の中", R + "rules_cli.py L82"],
        ["c05", CLI, "sources_manifest.json", RD, "cmd == \"status\" の分岐(L80)の中", R + "rules_cli.py L83"],
        ["p01", PIPE, "sources_manifest.json", RD, "", R + "pipeline.py L29"],
    ]
    for i, u in enumerate(UPS, 2):
        edges.append([f"p{i:02d}", PIPE, UP + u, RD, "指紋を取るために開く。名前は DATA_FILES(L22)", R + "pipeline.py L100(sha の read_bytes は L24)"])
    for i, (script, _, _, _) in enumerate(EX, 8):
        edges.append([f"p{i:02d}", PIPE, script, RUN, "sources_manifest.json の extractor の欄に名前が在るとき(L82〜L83)。" + env_child, R + "pipeline.py L84(3 本の名前は README.md L16)"])
    edges += [
        ["p11", PIPE, U_ST, RUN, env_child, R + "pipeline.py L103"],
        ["p12", PIPE, F_ST, RUN, env_child, R + "pipeline.py L110"],
        ["p13", PIPE, STAGE, RD, "", R + "pipeline.py L116"],
        ["p14", PIPE, PROD, RD, "OUT.exists() のとき(L117)", R + "pipeline.py L118"],
        ["p15", PIPE, PROD, RD, "OUT.exists() のとき。shutil.copy の写し元", R + "pipeline.py L135"],
        ["p16", PIPE, PREV, MV, "OUT.exists() のとき。rules_unified.json から写す", R + "pipeline.py L135"],
        ["p17", PIPE, STAGE, MV, "shutil.move の移す元", R + "pipeline.py L136"],
        ["p18", PIPE, PROD, MV, "rules_unified.stage.json から移す", R + "pipeline.py L136"],
        ["p19", PIPE, PROD, RD, "", R + "pipeline.py L137"],
        ["p20", PIPE, PROD, RD, "指紋を取るために開く", R + "pipeline.py L138(sha の read_bytes は L24)"],
        ["p21", PIPE, "manifest.json", WR, "", R + "pipeline.py L143"],
        ["p22", PIPE, "CHANGELOG.jsonl", WR, "追記", R + "pipeline.py L144"],
    ]
    for i, (script, out, line, _) in enumerate(EX, 1):
        edges.append([f"x{i:02d}", script, out, WR, "", R + f"{script} L{line}"])
    edges += unify_edges("uc", U_CLI, TMP, "書き先は RULES_OUT が在ればその値(L17)。rules_cli.py L20 の setdefault が入れる値を書き先として起こした。外から RULES_OUT が渡されていれば別の先になる")
    edges += unify_edges("us", U_ST, STAGE, "書き先は RULES_OUT が在ればその値(L17)。pipeline.py L26 が子に渡す値を書き先として起こした")
    edges += unify_edges("uo", U_SOLO, PROD, "書き先は RULES_OUT が無いか空なら rules_unified.json(L17)。その場合を起こした")
    edges += formulas_edges("fc", F_CLI, None)
    edges += formulas_edges("fs", F_ST, U_ST)
    edges += formulas_edges("fo", F_SOLO, U_SOLO)

    entries = [
        ["N1", CLI, "python rules_cli.py resolve <rule> k=v ... [--as-of D]", R + "rules_cli.py L7(list / compute / status / formulas も同じ main を通る。L6〜L10)"],
        ["N2", PIPE, "スケジューラが `pipeline.py` を週 1 回実行", R + "README.md L33"],
        ["N3", U_SOLO, "python unify.py(環境変数を渡さずに単体で走らせる。私が足した入口)", R + "unify.py L254(関数の外に書く行が在る)"],
        ["N4", F_SOLO, "python formulas.py(環境変数を渡さずに単体で走らせる。私が足した入口)", R + "formulas.py L204"],
    ]
    put("shutten", notes, edges, entries)


if __name__ == "__main__":
    gousei()
    kowashita()
    shutten()
    print("fixtures を書き出した")
