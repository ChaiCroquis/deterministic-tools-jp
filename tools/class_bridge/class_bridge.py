"""class_bridge — 2 つの分類の表で、A の表の行 1 本ごとに B の表のどの箱へ当たるかを、
登録した対応と字の手がかりの 2 経路で並べて区分を付ける部品。

どの箱が正しいかを返さない。対応を推さない。語を分かち書きしない。似た字(表記ゆれ)を寄せない。
値(料率など)を読まない。今日の日付を読まない。字の比べ方は `in` と `==` だけ。
stdlib のみ(csv / json / hashlib / argparse / io / sys)。

使い方:
  python class_bridge.py --a A.csv --b B.csv --ate ate.csv [--verify] [--json] [--csv] [--ryaku]
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import sys

H_A = ["行のid", "鍵", "名前", "上の分類", "出典"]
H_B = ["鍵", "名前", "出典"]
H_ATE = ["種類", "Aの鍵", "語", "Bの鍵", "当てる欄", "理由", "出典"]

T_TAIOU = "対応"
T_TEGAKARI = "手がかり"
RAN_NAMAE = "名前"
RAN_BUNRUI = "上の分類"

K1 = "(1) 対応の登録で 1 つ"
K2 = "(2) 対応の登録で 2 つ以上"
K3 = "(3) 登録なし・手がかりで 1 つ"
K4 = "(4) 登録なし・手がかりで 2 つ以上"
K5 = "(5) どれにも当たらない"
KUBUN = [K1, K2, K3, K4, K5]

F_RAN = "名前の欄と上の分類の欄で手がかりの当たり方が食い違う"
F_TOUROKU = "対応の登録と手がかりの当たり方が食い違う"
F_NAMAE = "同じ名前の字を持つ A の行が 2 本以上在る"
F_BHAKO = "どの A の行にも当たらない B の箱"
FLAGS = [F_RAN, F_TOUROKU, F_NAMAE, F_BHAKO]

B_SHUTTEN = "出典の欄が空"
B_AKAGI = "A の鍵が 2 行に在る"
B_BKAGI = "B の鍵が 2 行に在る"
B_NOB = "当て方の登録に B の表の箱に無い鍵"
B_NOA = "対応の登録に A の表に無い鍵"
B_GO = "手がかりの語が空の字"
BETSU = [B_SHUTTEN, B_AKAGI, B_BKAGI, B_NOB, B_NOA, B_GO]

COL_WARE = "割れる"
COL_NASHI = "当たらない"


class TableError(Exception):
    """表が読めない(見出しが違う・種類や当てる欄が登録外)。終了コード 2。"""


def read_csv(path: str, header: list[str]) -> list[dict]:
    with open(path, encoding="utf-8-sig", newline="") as fh:
        rd = csv.reader(fh)
        try:
            head = next(rd)
        except StopIteration as e:
            raise TableError(f"{path}: 空のファイル") from e
        if head != header:
            raise TableError(f"{path}: 見出しが違う(期待 {header} / 実際 {head})")
        rows = []
        for n, rec in enumerate(rd, start=2):
            if not any(rec):
                continue
            if len(rec) != len(header):
                raise TableError(f"{path} {n} 行目: 欄の数が違う")
            rows.append(dict(zip(header, rec)))
    return rows


def _check_ate(ate: list[dict]) -> None:
    for r in ate:
        if r["種類"] not in (T_TAIOU, T_TEGAKARI):
            raise TableError(f"当て方の登録: 種類 {r['種類']!r} は 対応 / 手がかり のどちらでもない")
        if r["種類"] == T_TEGAKARI and r["当てる欄"] not in (RAN_NAMAE, RAN_BUNRUI):
            raise TableError(f"当て方の登録: 当てる欄 {r['当てる欄']!r} は 名前 / 上の分類 のどちらでもない")


def _rowkey(r: dict, header: list[str]) -> tuple:
    return tuple(r[h] for h in header)


def narabu(a_rows: list[dict], b_rows: list[dict], ate: list[dict]) -> dict:
    """並べて区分を付ける。入力の行の順に依らない結果を返す。"""
    _check_ate(ate)
    betsu: list[tuple[str, str, tuple]] = []

    # ---- A の表 ----
    a_count: dict[str, int] = {}
    for r in a_rows:
        a_count[r["鍵"]] = a_count.get(r["鍵"], 0) + 1
    a_keys_raw = set(a_count)
    a_ok, a_out = [], set()
    for r in a_rows:
        bad = False
        if not r["出典"]:
            betsu.append((B_SHUTTEN, "A", _rowkey(r, H_A)))
            bad = True
        if a_count[r["鍵"]] > 1:
            betsu.append((B_AKAGI, "A", _rowkey(r, H_A)))
            bad = True
        if bad:
            a_out.add(_rowkey(r, H_A))
        else:
            a_ok.append(r)

    # ---- B の表 ----
    b_count: dict[str, int] = {}
    for r in b_rows:
        b_count[r["鍵"]] = b_count.get(r["鍵"], 0) + 1
    b_ok = []
    for r in b_rows:
        bad = False
        if not r["出典"]:
            betsu.append((B_SHUTTEN, "B", _rowkey(r, H_B)))
            bad = True
        if b_count[r["鍵"]] > 1:
            betsu.append((B_BKAGI, "B", _rowkey(r, H_B)))
            bad = True
        if not bad:
            b_ok.append(r)
    b_hako = sorted(r["鍵"] for r in b_ok)
    b_set = set(b_hako)

    # ---- 当て方の登録 ----
    taiou: dict[str, set[str]] = {}
    tegakari: list[dict] = []
    for r in ate:
        bad = False
        if not r["出典"]:
            betsu.append((B_SHUTTEN, "当て方", _rowkey(r, H_ATE)))
            bad = True
        if r["Bの鍵"] not in b_set:
            betsu.append((B_NOB, "当て方", _rowkey(r, H_ATE)))
            bad = True
        if r["種類"] == T_TAIOU and r["Aの鍵"] not in a_keys_raw:
            betsu.append((B_NOA, "当て方", _rowkey(r, H_ATE)))
            bad = True
        if r["種類"] == T_TEGAKARI and r["語"] == "":
            betsu.append((B_GO, "当て方", _rowkey(r, H_ATE)))
            bad = True
        if bad:
            continue
        if r["種類"] == T_TAIOU:
            taiou.setdefault(r["Aの鍵"], set()).add(r["Bの鍵"])
        else:
            tegakari.append(r)
    tegakari.sort(key=lambda r: (r["当てる欄"], r["語"], r["Bの鍵"]))

    # ---- A の行ごと ----
    name_count: dict[str, int] = {}
    for r in a_ok:
        name_count[r["名前"]] = name_count.get(r["名前"], 0) + 1

    gyou = []
    go_hits: dict[tuple[str, str, str], list[str]] = {(t["語"], t["当てる欄"], t["Bの鍵"]): [] for t in tegakari}
    for r in sorted(a_ok, key=lambda r: r["鍵"]):
        t_keys = sorted(taiou.get(r["鍵"], set()))
        n_hits, c_hits = [], []
        for t in tegakari:
            text = r["名前"] if t["当てる欄"] == RAN_NAMAE else r["上の分類"]
            if t["語"] in text:
                (n_hits if t["当てる欄"] == RAN_NAMAE else c_hits).append((t["Bの鍵"], t["語"]))
                go_hits[(t["語"], t["当てる欄"], t["Bの鍵"])].append(r["鍵"])
        n_keys = sorted({k for k, _ in n_hits})
        c_keys = sorted({k for k, _ in c_hits})
        h_keys = sorted(set(n_keys) | set(c_keys))
        if t_keys:
            kubun = K1 if len(t_keys) == 1 else K2
        elif h_keys:
            kubun = K3 if len(h_keys) == 1 else K4
        else:
            kubun = K5
        flags = []
        if r["上の分類"] and n_keys != c_keys:
            flags.append(F_RAN)
        if t_keys and h_keys and t_keys != h_keys:
            flags.append(F_TOUROKU)
        if name_count[r["名前"]] > 1:
            flags.append(F_NAMAE)
        gyou.append({
            "Aの鍵": r["鍵"], "名前": r["名前"], "上の分類": r["上の分類"],
            "対応で当たったBの鍵": t_keys,
            "名前の欄で当たったBの鍵": n_keys, "名前の欄で当たった語": sorted({f"{k}({g})" for k, g in n_hits}),
            "上の分類の欄で当たったBの鍵": c_keys, "上の分類の欄で当たった語": sorted({f"{k}({g})" for k, g in c_hits}),
            "区分": kubun, "補助の印": flags,
        })

    # どの A の行にも当たらない B の箱
    hit_b = set()
    for g in gyou:
        hit_b |= set(g["対応で当たったBの鍵"]) | set(g["名前の欄で当たったBの鍵"]) | set(g["上の分類の欄で当たったBの鍵"])
    b_nashi = [k for k in b_hako if k not in hit_b]

    # ---- 軸の差し替えの表(3 通りの経路) ----
    def place(keys: list[str]) -> str:
        if not keys:
            return COL_NASHI
        return keys[0] if len(keys) == 1 else COL_WARE

    def cross(pick) -> dict:
        cols = b_hako + [COL_WARE, COL_NASHI]
        table: dict[str, dict[str, int]] = {}
        for g in gyou:
            row = g["上の分類"] or g["名前"]
            table.setdefault(row, {c: 0 for c in cols})[place(pick(g))] += 1
        rows = [{"行": k, **{c: table[k][c] for c in cols}, "合計": sum(table[k].values())} for k in sorted(table)]
        total = {"行": "合計", **{c: sum(r[c] for r in rows) for c in cols}}
        total["合計"] = sum(total[c] for c in cols)
        return {"列": cols, "行": rows, "合計": total}

    def kubun_keys(g: dict) -> list[str]:
        return g["対応で当たったBの鍵"] or sorted(set(g["名前の欄で当たったBの鍵"]) | set(g["上の分類の欄で当たったBの鍵"]))

    crosses = {
        "区分の通り(対応の登録 → 手がかり)": cross(kubun_keys),
        "名前の欄の手がかりだけ": cross(lambda g: g["名前の欄で当たったBの鍵"]),
        "上の分類の欄の手がかりだけ": cross(lambda g: g["上の分類の欄で当たったBの鍵"]),
    }

    go_table = [{"語": go, "当てる欄": ran, "Bの鍵": bk, "当たったAの行の数": len(v), "当たった行の鍵": sorted(v)}
                for (go, ran, bk), v in sorted(go_hits.items(), key=lambda kv: (kv[0][1], kv[0][0], kv[0][2]))]

    betsu_sorted = sorted(set(betsu), key=lambda x: (BETSU.index(x[0]), x[1], x[2]))
    return {
        "Aの行の数": len(a_rows),
        "Aの側の別枠の行の数": len(a_out),
        "Bの箱": b_hako,
        "行": gyou,
        "区分の数": {k: sum(1 for g in gyou if g["区分"] == k) for k in KUBUN},
        "補助の印の数": {F_RAN: sum(F_RAN in g["補助の印"] for g in gyou),
                     F_TOUROKU: sum(F_TOUROKU in g["補助の印"] for g in gyou),
                     F_NAMAE: sum(F_NAMAE in g["補助の印"] for g in gyou),
                     F_BHAKO: len(b_nashi)},
        "どのAの行にも当たらないBの箱": b_nashi,
        "軸の差し替えの表": crosses,
        "手がかりの語ごと": go_table,
        "別枠": [{"理由": r, "表": t, "行": list(row)} for r, t, row in betsu_sorted],
        "別枠の数": {k: sum(1 for x in betsu_sorted if x[0] == k) for k in BETSU},
    }


# ---- 出力 ----
def to_csv(res: dict) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["Aの鍵", "名前", "上の分類", "対応で当たったBの鍵", "名前の欄で当たったBの鍵(語)",
                "上の分類の欄で当たったBの鍵(語)", "区分", "補助の印"])
    for g in res["行"]:
        w.writerow([g["Aの鍵"], g["名前"], g["上の分類"], ";".join(g["対応で当たったBの鍵"]),
                    ";".join(g["名前の欄で当たった語"]), ";".join(g["上の分類の欄で当たった語"]), g["区分"],
                    ";".join(g["補助の印"])])
    for k in res["どのAの行にも当たらないBの箱"]:
        w.writerow(["", "", "", "", "", "", "", f"{F_BHAKO}: {k}"])
    return buf.getvalue()


def to_json(res: dict) -> str:
    return json.dumps(res, ensure_ascii=False, sort_keys=True, indent=1)


def sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def kenzan(a_rows: list[dict], b_rows: list[dict], ate: list[dict]) -> list[tuple[str, bool]]:
    res = narabu(a_rows, b_rows, ate)
    out = []
    out.append(("A の行の数 = 区分 (1)〜(5) の合計 + 別枠に回った A の行",
                res["Aの行の数"] == sum(res["区分の数"].values()) + res["Aの側の別枠の行の数"]))
    n_ok = len(res["行"])
    out.append(("軸の差し替えの表の合計 = 区分に入った A の行の数(3 通りの経路とも)",
                all(c["合計"]["合計"] == n_ok for c in res["軸の差し替えの表"].values())))
    row_hits = sum(len(g["名前の欄で当たった語"]) + len(g["上の分類の欄で当たった語"]) for g in res["行"])
    go_hits = sum(x["当たったAの行の数"] for x in res["手がかりの語ごと"])
    out.append(("手がかりの語ごとの当たりの合計 = 出力 1 の手がかりの当たりの合計", row_hits == go_hits))
    r2 = narabu(a_rows, b_rows, ate)
    out.append(("同じ入力で 2 回走らせて、csv と json の sha256 が同じ",
                (sha(to_csv(res)), sha(to_json(res))) == (sha(to_csv(r2)), sha(to_json(r2)))))
    r3 = narabu(list(reversed(a_rows)), list(reversed(b_rows)), list(reversed(ate)))
    out.append(("3 表の行の順を逆にしても、csv と json の sha256 が同じ",
                (sha(to_csv(res)), sha(to_json(res))) == (sha(to_csv(r3)), sha(to_json(r3)))))
    return out


def to_text(res: dict, ryaku: bool = False) -> str:
    L = []
    L.append(f"■ A の表 {res['Aの行の数']} 行(A の側の別枠 {res['Aの側の別枠の行の数']})/ B の箱 {len(res['Bの箱'])}: "
             + " / ".join(res["Bの箱"]))
    if not ryaku:
        L.append("■ 行ごと(A の鍵 | 名前 | 上の分類 | 対応 | 名前の欄 | 上の分類の欄 | 区分 | 印)")
        for g in res["行"]:
            L.append("  " + " | ".join([g["Aの鍵"], g["名前"], g["上の分類"], ";".join(g["対応で当たったBの鍵"]) or "-",
                                         ";".join(g["名前の欄で当たった語"]) or "-",
                                         ";".join(g["上の分類の欄で当たった語"]) or "-", g["区分"],
                                         ";".join(g["補助の印"]) or "-"]))
    L.append("■ 区分 " + " / ".join(f"{k} {v}" for k, v in res["区分の数"].items()))
    L.append("■ 補助の印 " + " / ".join(f"{k} {v}" for k, v in res["補助の印の数"].items()))
    if res["どのAの行にも当たらないBの箱"]:
        L.append("  どの A の行にも当たらない B の箱: " + " / ".join(res["どのAの行にも当たらないBの箱"]))
    for name, c in res["軸の差し替えの表"].items():
        L.append(f"■ 軸の差し替えの表 {name}(行 | " + " / ".join(c["列"]) + " | 合計)")
        for r in c["行"] + [c["合計"]]:
            L.append(f"  {r['行']} | " + " / ".join(str(r[x]) for x in c["列"]) + f" | {r['合計']}")
    L.append("■ 手がかりの語ごと(語 | 当てる欄 | B の鍵 | 当たった A の行の数 | 鍵)")
    for x in res["手がかりの語ごと"]:
        L.append(f"  {x['語']} | {x['当てる欄']} | {x['Bの鍵']} | {x['当たったAの行の数']} | "
                 + (";".join(x["当たった行の鍵"]) or "-"))
    L.append("■ 別枠 " + " / ".join(f"{k} {v}" for k, v in res["別枠の数"].items()))
    for b in res["別枠"]:
        L.append(f"  {b['理由']} [{b['表']}] " + ",".join(b["行"]))
    return "\n".join(L)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--a", required=True, help="A の表(並べ直す側)")
    ap.add_argument("--b", required=True, help="B の表(箱の側)")
    ap.add_argument("--ate", required=True, help="当て方の登録表")
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--csv", action="store_true")
    ap.add_argument("--ryaku", action="store_true", help="行ごとの表示を省く(sha256 は省かない字から取る)")
    ns = ap.parse_args(argv)
    try:
        a_rows, b_rows, ate = read_csv(ns.a, H_A), read_csv(ns.b, H_B), read_csv(ns.ate, H_ATE)
        res = narabu(a_rows, b_rows, ate)
    except (TableError, OSError) as e:
        print(f"表が読めない: {e}", file=sys.stderr)
        return 2
    if ns.json:
        print(to_json(res))
    elif ns.csv:
        print(to_csv(res), end="")
    else:
        print(to_text(res, ryaku=ns.ryaku))
        print(f"sha256 csv {sha(to_csv(res))}")
        print(f"sha256 json {sha(to_json(res))}")
    if ns.verify:
        checks = kenzan(a_rows, b_rows, ate)
        for i, (what, ok) in enumerate(checks, start=1):
            print(f"検算 {i} {what}: {'合う' if ok else '合わない'}", file=sys.stderr if (ns.json or ns.csv) else sys.stdout)
        if not all(ok for _, ok in checks):
            return 4
    look = (res["区分の数"][K2] + res["区分の数"][K3] + res["区分の数"][K4] + res["区分の数"][K5]
            + sum(res["補助の印の数"].values()) + sum(res["別枠の数"].values()))
    return 3 if look else 0


if __name__ == "__main__":
    sys.exit(main())
