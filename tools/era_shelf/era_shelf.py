"""era_shelf — 文字列の欄に書かれた元号の年の印を、登録した書き方ごとに読んで西暦へ直し、
同じ行の日付の年と並べて、年ごとの棚にする。

入力は 4 表(どの行にも出典の欄が要る)。
  行の表          id / 文字列 / 日付 / 出典
  元号の登録表    元号 / 略記 / 差 / 出典
  書き方の登録表  書き方 / 形 / 数の字 / 読み / 出典
  比べ方の登録表  比べ方 / 年の取り方 / 始まりの月 / 印の取り方 / 出典

返すのは、印の一覧・行 × 印 × 比べ方ごとの区分(A 同じ / B 日付の年の方が前 / C 日付の年の方が後 / D 印なし)・
年ごとの棚・書き方 × 比べ方ごとの件数・別枠。

持たない経路: どちらの年が正しいかを返す経路 / 印から日付を作る経路 / 日付から印を作る経路 /
文字列を書き直す経路 / 書き方に点数や順位を付ける経路 / 元号の差を道具の中に直に書く経路 /
利用者の正規表現を評価する経路(正規表現そのものを使っていない)/ ファイルを自分で探しに行く経路 /
ネットワーク / 今日の日付。

使い方:
  python era_shelf.py --rows rows.csv --eras eras.csv --writings writings.csv --compares compares.csv --verify
"""
from __future__ import annotations

import argparse
import ast
import csv
import hashlib
import json
import sys
import unicodedata
from datetime import date
from pathlib import Path

# 形の閉じた一覧(書き方の登録表の「形」はここから選ぶ 1 つ)
SHAPE_TSUKIBUN = "元号+数+年+月分"
SHAPE_NENDO = "元号+数+年度"
SHAPE_RYAKKI = "略記+数"
SHAPE_HOUREI = "元号+数+年+法令の種類+第"
SHAPE_NEN = "元号+数+年"
SHAPES = (SHAPE_TSUKIBUN, SHAPE_NENDO, SHAPE_RYAKKI, SHAPE_HOUREI, SHAPE_NEN)

KIND_ZEN = "全角"
KIND_HAN = "半角"
KIND_GAN = "元"
DIGIT_KINDS = (KIND_ZEN, KIND_HAN, KIND_GAN)

TAKE_KOYOMI = "暦の年"
TAKE_NENDO = "始まりの月を指定した年度"
YEAR_TAKES = (TAKE_KOYOMI, TAKE_NENDO)

MARK_SENTOU = "先頭"
MARK_ZENBU = "全部"
MARK_TAKES = (MARK_SENTOU, MARK_ZENBU)

# 「元号+数+年+法令の種類+第」の形で読む、法令の種類の字(閉じた一覧)
LAW_KINDS = ("法律", "政令", "省令", "府令", "告示", "規則", "条例", "条約")

R_DATE = "日付として読めない"
R_SOURCE = "出典が空"
R_ERA = "元号が登録に無い"
R_SHAPE = "形が一覧に無い"
R_DUP = "同じ行の id が 2 行"
R_NUM = "数が 0 か読めない字"
REASONS = (R_DATE, R_SOURCE, R_ERA, R_SHAPE, R_DUP, R_NUM)

HAN_DIGITS = "0123456789"
ZEN_DIGITS = "０１２３４５６７８９"

ROW_COLS = ("id", "文字列", "日付", "出典")
ERA_COLS = ("元号", "略記", "差", "出典")
WRITING_COLS = ("書き方", "形", "数の字", "読み", "出典")
COMPARE_COLS = ("比べ方", "年の取り方", "始まりの月", "印の取り方", "出典")

NOT_HELD = "正しい年 / 揃えた文字列 / 書き方の点数 / 印から作った日付 / 日付から作った印"


class TableError(Exception):
    """表が読めない(列が足りない、など)。終了コード 2。"""


# ---------------------------------------------------------------- 字の読み方

def _to_int(s: str) -> int | None:
    """半角の数字だけの字を整数に読む。符号は先頭の - だけ。読めなければ None。"""
    t = s.strip()
    body = t[1:] if t.startswith("-") else t
    if not body or any(c not in HAN_DIGITS for c in body):
        return None
    return int(t)


def _parse_date(s: str) -> date | None:
    """YYYY-MM-DD の字だけを日付として読む。"""
    if len(s) != len("YYYY-MM-DD") or s[4] != "-" or s[7] != "-":
        return None
    parts = (s[:4], s[5:7], s[8:])
    if any(c not in HAN_DIGITS for p in parts for c in p):
        return None
    try:
        return date(int(parts[0]), int(parts[1]), int(parts[2]))
    except ValueError:
        return None


def _digit_run(text: str, i: int) -> str:
    j = i
    while j < len(text) and (text[j] in HAN_DIGITS or text[j] in ZEN_DIGITS):
        j += 1
    return text[i:j]


def _kind_of(run: str) -> str | None:
    if all(c in HAN_DIGITS for c in run):
        return KIND_HAN
    if all(c in ZEN_DIGITS for c in run):
        return KIND_ZEN
    return None


def _value_of(run: str) -> int:
    return int("".join(HAN_DIGITS[ZEN_DIGITS.index(c)] if c in ZEN_DIGITS else c for c in run))


def _is_word(c: str) -> bool:
    """英数字と下線(全角の英数字も同じ扱い)。略記の前後がこれなら、略記として読まない。"""
    if c == "":
        return False
    n = unicodedata.normalize("NFKC", c)
    return len(n) == 1 and n.isascii() and (n.isalnum() or n == "_")


def _is_kanji(c: str) -> bool:
    return c != "" and unicodedata.name(c, "").startswith("CJK UNIFIED IDEOGRAPH")


def _after_era(text: str, j: int):
    """元号の字の直後 j から、数と「年」を読む。
    戻り値: None(印ではない)/ ("ng",)(数が読めない)/ ("ok", 形, 数の字, 数, 終わりの位置)"""
    if text[j:j + 2] == "元年":
        kind, value, k = KIND_GAN, 1, j + 1
    else:
        run = _digit_run(text, j)
        k = j + len(run)
        if not run or text[k:k + 1] != "年":
            return None
        kind = _kind_of(run)
        if kind is None:
            return ("ng",)
        value = _value_of(run)
        if value == 0:
            return ("ng",)
    if text[k + 1:k + 2] == "度":
        return ("ok", SHAPE_NENDO, kind, value, k + 2)
    run2 = _digit_run(text, k + 1)
    if run2 and text[k + 1 + len(run2):k + 3 + len(run2)] == "月分":
        return ("ok", SHAPE_TSUKIBUN, kind, value, k + 3 + len(run2))
    for law in LAW_KINDS:
        if text[k + 1:k + 2 + len(law)] == law + "第":
            return ("ok", SHAPE_HOUREI, kind, value, k + 2 + len(law))
    return ("ok", SHAPE_NEN, kind, value, k + 1)


def scan(text: str, eras: dict, abbrs: dict, wmap: dict):
    """文字列を左から読み、登録した書き方に当たる印を拾う。
    eras = {元号の字: 差} / abbrs = {略記の 1 字: 差} / wmap = {(形, 数の字): 書き方の id}
    戻り値: (印の一覧, 別枠の理由の一覧)。登録に無い (形, 数の字) の印は読まない(拾わずに先へ進む)。"""
    marks: list[dict] = []
    reasons: list[str] = []
    era_names = sorted(eras, key=lambda e: (-len(e), e))
    i = 0
    n = len(text)
    while i < n:
        era = next((e for e in era_names if text.startswith(e, i)), None)
        if era is not None:
            got = _after_era(text, i + len(era))
            if got is None:
                i += 1
                continue
            if got[0] == "ng":
                reasons.append(R_NUM)
                i += len(era)
                continue
            _, shape, kind, value, end = got
            wid = wmap.get((shape, kind))
            if wid is not None:
                marks.append({"印": text[i:end], "書き方": wid, "数の字": kind,
                              "西暦": value + eras[era], "位置": i})
            i = end
            continue
        if _is_kanji(text[i]) and _is_kanji(text[i + 1:i + 2]):
            got = _after_era(text, i + 2)
            if got is not None:
                reasons.append(R_ERA)
                i += 2
                continue
        c = text[i]
        if c in abbrs and not _is_word(text[i - 1:i] if i else ""):
            run = _digit_run(text, i + 1)
            end = i + 1 + len(run)
            if run and not _is_word(text[end:end + 1]):
                kind = _kind_of(run)
                if kind is None or _value_of(run) == 0:
                    reasons.append(R_NUM)
                else:
                    wid = wmap.get((SHAPE_RYAKKI, kind))
                    if wid is not None:
                        marks.append({"印": text[i:end], "書き方": wid, "数の字": kind,
                                      "西暦": _value_of(run) + abbrs[c], "位置": i})
                i = end
                continue
        i += 1
    return marks, sorted(set(reasons), key=REASONS.index)


def year_of(d: date, take: str, start_month: int) -> int:
    """日付の年を、比べ方の登録どおりに取る。"""
    if take == TAKE_KOYOMI:
        return d.year
    return d.year if d.month >= start_month else d.year - 1


# ---------------------------------------------------------------- 登録を確かめる

def _check_registrations(eras, writings, compares):
    out: list[dict] = []

    def put(table, key, reason, detail):
        out.append({"表": table, "id": key, "理由": reason, "詳細": detail})

    def dups(rows, col):
        seen: dict[str, int] = {}
        for r in rows:
            seen[r[col]] = seen.get(r[col], 0) + 1
        return {k for k, v in seen.items() if v > 1}

    era_map: dict[str, int] = {}
    abbr_map: dict[str, int] = {}
    d = dups(eras, "元号")
    for r in eras:
        key = r["元号"]
        bad = False
        if key in d:
            put("元号の登録表", key, R_DUP, "同じ元号が 2 行"); bad = True
        if not r["出典"].strip():
            put("元号の登録表", key, R_SOURCE, ""); bad = True
        off = _to_int(r["差"])
        if off is None:
            put("元号の登録表", key, R_NUM, f"差 {r['差']!r}"); bad = True
        ab = r["略記"]
        if not key.strip() or len(ab) > 1 or (ab and not (ab.isascii() and ab.isalpha())):
            put("元号の登録表", key, R_SHAPE, f"略記 {ab!r}(半角の英字 1 字か空)"); bad = True
        if bad:
            continue
        era_map[key] = off
        if ab:
            abbr_map[ab] = off

    wmap: dict[tuple, str] = {}
    wlist: list[dict] = []
    d = dups(writings, "書き方")
    seen_pair: dict[tuple, str] = {}
    for r in writings:
        key = r["書き方"]
        bad = False
        if key in d:
            put("書き方の登録表", key, R_DUP, "同じ書き方の id が 2 行"); bad = True
        if not r["出典"].strip():
            put("書き方の登録表", key, R_SOURCE, ""); bad = True
        pair = (r["形"], r["数の字"])
        if r["形"] not in SHAPES:
            put("書き方の登録表", key, R_SHAPE, f"形 {r['形']!r}"); bad = True
        elif r["数の字"] not in DIGIT_KINDS or (r["形"] == SHAPE_RYAKKI and r["数の字"] == KIND_GAN):
            put("書き方の登録表", key, R_SHAPE, f"数の字 {r['数の字']!r}"); bad = True
        elif pair in seen_pair:
            put("書き方の登録表", key, R_DUP, f"形と数の字の組が {seen_pair[pair]} と同じ"); bad = True
        if bad:
            continue
        seen_pair[pair] = key
        wmap[pair] = key
        wlist.append(dict(r))

    clist: list[dict] = []
    d = dups(compares, "比べ方")
    for r in compares:
        key = r["比べ方"]
        bad = False
        if key in d:
            put("比べ方の登録表", key, R_DUP, "同じ比べ方の id が 2 行"); bad = True
        if not r["出典"].strip():
            put("比べ方の登録表", key, R_SOURCE, ""); bad = True
        month = 1
        if r["年の取り方"] not in YEAR_TAKES:
            put("比べ方の登録表", key, R_SHAPE, f"年の取り方 {r['年の取り方']!r}"); bad = True
        elif r["年の取り方"] == TAKE_NENDO:
            m = _to_int(r["始まりの月"])
            if m is None or not 1 <= m <= 12:
                put("比べ方の登録表", key, R_NUM, f"始まりの月 {r['始まりの月']!r}"); bad = True
            else:
                month = m
        if r["印の取り方"] not in MARK_TAKES:
            put("比べ方の登録表", key, R_SHAPE, f"印の取り方 {r['印の取り方']!r}"); bad = True
        if bad:
            continue
        clist.append({**r, "_month": month})
    return era_map, abbr_map, wmap, wlist, clist, out


# ---------------------------------------------------------------- 本体

def run(rows, eras, writings, compares) -> dict:
    """4 表(dict の一覧)を受け取り、並べた結果を dict で返す。"""
    era_map, abbr_map, wmap, wlist, clist, betsu = _check_registrations(eras, writings, compares)

    count: dict[str, int] = {}
    for r in rows:
        count[r["id"]] = count.get(r["id"], 0) + 1

    used: list[dict] = []
    for r in sorted(rows, key=lambda x: (x["id"], x["文字列"], x["日付"], x["出典"])):
        reasons: list[str] = []
        if count[r["id"]] > 1:
            reasons.append(R_DUP)
        if not r["出典"].strip():
            reasons.append(R_SOURCE)
        d = _parse_date(r["日付"])
        if d is None:
            reasons.append(R_DATE)
        marks, scan_reasons = scan(r["文字列"], era_map, abbr_map, wmap)
        reasons.extend(scan_reasons)
        if reasons:
            for reason in sorted(set(reasons), key=REASONS.index):
                betsu.append({"表": "行の表", "id": r["id"], "理由": reason, "詳細": r["文字列"]})
            continue
        used.append({"id": r["id"], "文字列": r["文字列"], "日付": r["日付"], "_date": d,
                     "出典": r["出典"], "marks": marks})

    w_order = [w["書き方"] for w in sorted(wlist, key=lambda w: w["書き方"])]

    # 出力 1: 行 × 印
    mark_rows: list[dict] = []
    for u in used:
        if not u["marks"]:
            mark_rows.append({"id": u["id"], "印": "", "書き方": "印なし", "数の字": "", "西暦": None,
                              "位置": None, "行の印の数": 0, "文字列": u["文字列"]})
        for m in u["marks"]:
            mark_rows.append({"id": u["id"], **m, "行の印の数": len(u["marks"]), "文字列": u["文字列"]})

    # 出力 2: 行 × 印 × 比べ方
    judgments: list[dict] = []
    shelves: list[dict] = []
    counts: list[dict] = []
    for c in sorted(clist, key=lambda c: c["比べ方"]):
        cid = c["比べ方"]
        per_w = {w: {"A": 0, "B": 0, "C": 0, "rows": set(), "strings": set()} for w in w_order}
        nomark_rows = 0
        nomark_strings: set[str] = set()
        mark_year_rows: dict[int, set] = {}
        mark_year_strings: dict[int, set] = {}
        date_year_rows: dict[int, int] = {}
        overlap: dict[int, int] = {}
        j_here: list[dict] = []
        for u in used:
            yd = year_of(u["_date"], c["年の取り方"], c["_month"])
            date_year_rows[yd] = date_year_rows.get(yd, 0) + 1
            taken = u["marks"][:1] if c["印の取り方"] == MARK_SENTOU else u["marks"]
            mixed = len({m["書き方"] for m in u["marks"]}) >= 2
            if not u["marks"]:
                nomark_rows += 1
                nomark_strings.add(u["文字列"])
                j_here.append({"比べ方": cid, "書き方": "印なし", "id": u["id"], "印": "", "印の年": None,
                               "日付": u["日付"], "日付の年": yd, "区分": "D", "差": None,
                               "書き方が混ざる": False, "差が 2 年以上": False, "文字列": u["文字列"]})
            hit_years = set()
            for m in taken:
                diff = yd - m["西暦"]
                kubun = "A" if diff == 0 else ("B" if diff < 0 else "C")
                pw = per_w[m["書き方"]]
                pw[kubun] += 1
                pw["rows"].add(u["id"])
                pw["strings"].add(u["文字列"])
                mark_year_rows.setdefault(m["西暦"], set()).add(u["id"])
                mark_year_strings.setdefault(m["西暦"], set()).add(u["文字列"])
                hit_years.add(m["西暦"])
                j_here.append({"比べ方": cid, "書き方": m["書き方"], "id": u["id"], "印": m["印"],
                               "印の年": m["西暦"], "日付": u["日付"], "日付の年": yd, "区分": kubun,
                               "差": diff, "書き方が混ざる": mixed, "差が 2 年以上": abs(diff) >= 2,
                               "文字列": u["文字列"]})
            if yd in hit_years:
                overlap[yd] = overlap.get(yd, 0) + 1
        j_here.sort(key=lambda j: (j["書き方"] == "印なし", j["書き方"], j["id"], j["印の年"] or 0, j["印"]))
        judgments.extend(j_here)
        for w in w_order:
            pw = per_w[w]
            counts.append({"比べ方": cid, "書き方": w, "A": pw["A"], "B": pw["B"], "C": pw["C"],
                           "印の数": pw["A"] + pw["B"] + pw["C"], "行数": len(pw["rows"]),
                           "文字列の通り数": len(pw["strings"])})
        counts.append({"比べ方": cid, "書き方": "印なし", "D": nomark_rows, "行数": nomark_rows,
                       "文字列の通り数": len(nomark_strings)})
        years = list(mark_year_rows) + list(date_year_rows)
        if years:
            for y in range(min(years), max(years) + 1):
                shelves.append({"比べ方": cid, "年": y,
                                "印の文字列の通り数": len(mark_year_strings.get(y, ())),
                                "印の行数": len(mark_year_rows.get(y, ())),
                                "日付の行数": date_year_rows.get(y, 0),
                                "重なる行数": overlap.get(y, 0)})

    betsu.sort(key=lambda b: (b["表"], b["id"], REASONS.index(b["理由"]), b["詳細"]))
    return {
        "印": mark_rows,
        "区分": judgments,
        "棚": shelves,
        "件数": counts,
        "別枠": betsu,
        "数": {"行の表": len(rows), "使った行": len(used),
               "別枠の行": len({b["id"] for b in betsu if b["表"] == "行の表"}),
               "文字列の通り数": len({u["文字列"] for u in used}),
               "元号": len(era_map), "書き方": len(wlist), "比べ方": len(clist)},
        "登録": {"書き方": [{k: w[k] for k in WRITING_COLS} for w in sorted(wlist, key=lambda w: w["書き方"])],
                 "比べ方": [{k: c[k] for k in COMPARE_COLS} for c in sorted(clist, key=lambda c: c["比べ方"])],
                 "差": sorted(set(era_map.values()))},
    }


def digest(result: dict) -> str:
    body = json.dumps(result, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------- 検算

def source_counts(offsets) -> dict:
    """道具自身のソースを木にして、登録した差と同じ整数の定数の数と、呼んではいけない呼び出しの数を数える。"""
    tree = ast.parse(Path(__file__).read_text(encoding="utf-8"))
    banned = ("eval", "exec", "compile", "now", "today")
    off = set(offsets)
    n_const = 0
    n_call = 0
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and type(node.value) is int and node.value in off:
            n_const += 1
        if isinstance(node, ast.Call):
            f = node.func
            name = f.id if isinstance(f, ast.Name) else (f.attr if isinstance(f, ast.Attribute) else "")
            if name in banned:
                n_call += 1
    return {"差と同じ整数の定数": n_const, "呼び出し": n_call}


def verify(rows, eras, writings, compares) -> list[tuple[str, bool]]:
    r1 = run(rows, eras, writings, compares)
    r2 = run(rows, eras, writings, compares)
    r3 = run(list(reversed(rows)), eras, writings, compares)
    checks = [("検算 1 二度走りの sha256 が同じ", digest(r1) == digest(r2)),
              ("検算 2 行の表の行順を逆にしても同じ", digest(r1) == digest(r3))]

    marks_by_row: dict[str, list] = {}
    for m in r1["印"]:
        marks_by_row.setdefault(m["id"], [])
        if m["行の印の数"]:
            marks_by_row[m["id"]].append(m["書き方"])
    takes = {c["比べ方"]: c["印の取り方"] for c in r1["登録"]["比べ方"]}
    ok3 = True
    for c in r1["件数"]:
        if c["書き方"] == "印なし":
            ok3 = ok3 and c["D"] == sum(1 for v in marks_by_row.values() if not v)
            continue
        expect = sum((v[:1] if takes[c["比べ方"]] == MARK_SENTOU else v).count(c["書き方"])
                     for v in marks_by_row.values())
        ok3 = ok3 and c["A"] + c["B"] + c["C"] == expect == c["印の数"]
    checks.append(("検算 3 書き方 × 比べ方ごとに A+B+C = その書き方の印の数、D = 印なしの行数", ok3))

    ok4 = True
    for cid in takes:
        ok4 = ok4 and sum(s["日付の行数"] for s in r1["棚"] if s["比べ方"] == cid) == r1["数"]["使った行"]
    checks.append(("検算 4 年ごとの棚の「日付が在る行数」の合計 = 使った行数", ok4))

    sc = source_counts(r1["登録"]["差"])
    checks.append(("検算 5 道具のソースで、登録した差と同じ整数の定数が 0、"
                   "eval / exec / compile / now / today の呼び出しが 0", sc["差と同じ整数の定数"] == 0 and sc["呼び出し"] == 0))
    return checks


# ---------------------------------------------------------------- 表を読む・出す

def read_table(path, cols) -> list[dict]:
    try:
        with open(path, encoding="utf-8-sig", newline="") as fh:
            reader = csv.DictReader(fh)
            head = reader.fieldnames or []
            miss = [c for c in cols if c not in head]
            if miss:
                raise TableError(f"{path}: 列が足りない {miss}")
            return [{c: (r.get(c) or "") for c in cols} for r in reader]
    except OSError as e:
        raise TableError(f"{path}: 開けない({e.__class__.__name__})") from e
    except UnicodeDecodeError as e:
        raise TableError(f"{path}: UTF-8 として読めない") from e


def render(result: dict, show_all: bool = False, limit: int = 5) -> str:
    out: list[str] = []
    takes = {c["比べ方"]: c for c in result["登録"]["比べ方"]}
    for cid in sorted(takes):
        c = takes[cid]
        month = f"・{c['始まりの月']} 月始まり" if c["年の取り方"] == TAKE_NENDO else ""
        out.append(f"■ 比べ方 {cid}({c['年の取り方']}{month}・印は{c['印の取り方']})")
        for k in (k for k in result["件数"] if k["比べ方"] == cid):
            if k["書き方"] == "印なし":
                out.append(f"  件数 | 印なし | 文字列 {k['文字列の通り数']} 通り | D {k['D']}")
            else:
                out.append(f"  件数 | {k['書き方']} | 文字列 {k['文字列の通り数']} 通り | 行 {k['行数']} | "
                           f"印 {k['印の数']}(A {k['A']} / B {k['B']} / C {k['C']})")
        js = [j for j in result["区分"] if j["比べ方"] == cid]
        shown: dict[tuple, int] = {}
        for j in js:
            flagged = j["書き方が混ざる"] or j["差が 2 年以上"]
            if not show_all:
                if j["区分"] in ("A", "D") and not flagged:
                    continue
                key = (j["書き方"], j["区分"])
                if not flagged:
                    shown[key] = shown.get(key, 0) + 1
                    if shown[key] > limit:
                        continue
            if j["区分"] == "D":
                out.append(f"      D | {j['id']} | 印なし | 日付 {j['日付']} | {j['文字列']}")
                continue
            flags = "".join(f" | {name}" for name in ("書き方が混ざる", "差が 2 年以上") if j[name])
            out.append(f"      {j['区分']} | {j['id']} | {j['書き方']} | 印 {j['印']} → {j['印の年']} | "
                       f"日付 {j['日付']} → {j['日付の年']} | 差 {j['差']:+d}{flags}".replace("差 +0", "差 0"))
        if not show_all:
            for (w, kubun), n in sorted(shown.items()):
                if n > limit:
                    out.append(f"      {kubun} | {w} | ほか {n - limit} 行(--all で全部)")
        out.append("  棚 | 年 | 印の文字列の通り数 | 印の行数 | 日付の行数 | 重なる行数")
        for s in (s for s in result["棚"] if s["比べ方"] == cid):
            out.append(f"  棚 | {s['年']} | {s['印の文字列の通り数']} | {s['印の行数']} | {s['日付の行数']} | {s['重なる行数']}")
    out.append(f"■ 別枠 {len(result['別枠'])} 件")
    for b in result["別枠"]:
        out.append(f"      {b['表']} | {b['id']} | {b['理由']} | {b['詳細']}")
    n = result["数"]
    out.append(f"■ 行の表 {n['行の表']} 行(使った行 {n['使った行']} / 別枠 {n['別枠の行']})/ 文字列 {n['文字列の通り数']} 通り / "
               f"元号 {n['元号']} / 書き方 {n['書き方']} / 比べ方 {n['比べ方']}")
    out.append(f"■ 持たせていないもの: {NOT_HELD}")
    return "\n".join(out)


def exit_code(result: dict) -> int:
    if result["別枠"]:
        return 3
    return 3 if any(j["区分"] != "A" for j in result["区分"]) else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="文字列の欄の元号の年の印を、書き方ごとに読んで日付の年と並べる")
    ap.add_argument("--rows", required=True)
    ap.add_argument("--eras", required=True)
    ap.add_argument("--writings", required=True)
    ap.add_argument("--compares", required=True)
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--all", action="store_true")
    a = ap.parse_args(argv)
    try:
        tables = (read_table(a.rows, ROW_COLS), read_table(a.eras, ERA_COLS),
                  read_table(a.writings, WRITING_COLS), read_table(a.compares, COMPARE_COLS))
    except TableError as e:
        print(f"表が読めない: {e}", file=sys.stderr)
        return 2
    result = run(*tables)
    if a.json:
        print(json.dumps({**result, "sha256": digest(result)}, ensure_ascii=False, indent=1))
    else:
        print(render(result, show_all=a.all))
        print(f"sha256 {digest(result)}")
    code = exit_code(result)
    if a.verify:
        for name, ok in verify(*tables):
            if not a.json:
                print(f"{name}: {'合う' if ok else '合わない'}")
            if not ok:
                code = 4
    return code


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
