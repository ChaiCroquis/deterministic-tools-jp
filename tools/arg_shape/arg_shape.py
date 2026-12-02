"""arg_shape — 値の字を、登録された読み手(試す順)ごとに型へ当て、字の形ごとに落ちた型を並べる。

入力は 3 表(どの行にも出典の欄が要る)。
  字の表     : 字のid, 欄, 字, 理由, 出典            (字は前後の空白も含めてそのまま読む)
  読み手の表 : 読み手, 試す順, 読み方, 根拠, 出典     (試す順 = 真偽>日付>整数>小数>文字列 のように > で並べる)
  形の表     : 形のid, 形の名前, 述語, 引数, 一文の型, 型に見える, 出典

持たない経路: 落ちた値で計算する / 上流の CLI や式を呼ぶ / 字を直す / 正しい型を決める /
利用者の正規表現や式を評価する / ファイルを探しに行く / ネットワーク / 今日の日付。
処理系の読み(int・float・date.fromisoformat)は関数「処理系に任せて読む」の中だけに置く。
標準ライブラリのみ。MIT。
"""
from __future__ import annotations

import argparse
import ast
import csv
import hashlib
import json
import platform
import re
import sys
import unicodedata
from datetime import date
from decimal import Decimal
from pathlib import Path

型の名前 = ("真偽", "日付", "整数", "小数", "文字列")
読み方の名前 = ("書かれた形だけ", "処理系に任せる")
区分の名前 = ("A", "B", "C", "D")
区分の説明 = {
    "A": "一文に書かれた形で、その型に落ちた",
    "B": "一文に書かれた形でないが、型に落ちた",
    "C": "型に見える形の登録に当たるのに、文字列のまま残った",
    "D": "型に見える形のどれにも当たらず、文字列に落ちた",
}
一文の型の名前 = ("", "真偽", "日付", "数値")
別枠の理由 = (
    "出典が空",
    "同じ字の id が 2 行以上",
    "試す順に登録に無い型の名前",
    "試す順が文字列で終わっていない",
    "形の述語が登録に無い名前",
    "読み手が 0",
)
形なし = "(当たる形なし)"
数字 = "0123456789"


class 表が読めない(ValueError):
    """列が足りない・読み方の字が登録に無い、など。並べずに止まる。"""


def 桁を数に(字: str) -> int:
    """半角の数字だけの字を数にする。処理系の読みに任せない(全角や空白を通さない)ために自前で持つ。"""
    n = 0
    for c in 字:
        n = n * 10 + 数字.index(c)
    return n


def 符号位置(字: str) -> str:
    return " ".join(f"U+{ord(c):04X}" for c in 字)


# ---------------------------------------------------------------- 形の述語(決まった名前から選ぶ)

def _半角の数字だけ(s: str, 引数: str) -> bool:
    if not re.fullmatch(r"[0-9]+", s):
        return False
    return 引数 == "" or len(s) == 桁を数に(引数)


def _頭に符号(s: str, 引数: str) -> bool:
    return len(s) > 1 and s[0] in (引数 or "+-")


def _真偽の語(s: str, 引数: str) -> bool:
    語 = ("true", "false")
    if 引数 == "小文字":
        return s in 語
    if 引数 == "小文字でない":
        return s.lower() in 語 and s not in 語
    return s.lower() not in 語 and unicodedata.normalize("NFKC", s).strip().lower() in 語   # 全角や空白つき


def _数字と区切り(s: str, 引数: str) -> bool:
    return re.fullmatch(r"[0-9]+(?:" + re.escape(引数) + r"[0-9]+)+", s) is not None


def _全角の数字を含む(s: str, 引数: str) -> bool:
    return any("０" <= c <= "９" for c in s)


def _ほかの数字を含む(s: str, 引数: str) -> bool:
    return any(unicodedata.category(c) == "Nd" and c not in 数字 and not "０" <= c <= "９" for c in s)


def _数字が在る(s: str) -> bool:
    return any(unicodedata.category(c) == "Nd" for c in s)


述語 = {
    # 名前: (関数, 引数に書ける字。None = 半角の数字か空)
    "半角の数字だけ": (_半角の数字だけ, None),
    "半角の数字と頭の負号だけ": (lambda s, a: re.fullmatch(r"-?[0-9]+", s) is not None, ("",)),
    "半角の数字と小数点": (lambda s, a: re.fullmatch(r"-?[0-9]+\.[0-9]+", s) is not None, ("",)),
    "数字4-2-2": (lambda s, a: re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", s) is not None, ("",)),
    "数字と区切り": (_数字と区切り, ("/", "-")),
    "週の書き方": (lambda s, a: re.fullmatch(r"[0-9]{4}-?W[0-9]{2}(?:-?[0-9])?", s) is not None, ("",)),
    "日付と時刻": (lambda s, a: re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}[T ].+", s) is not None, ("",)),
    "年月日の字を含む": (lambda s, a: re.fullmatch(r".*年.*月.*日", s) is not None and _数字が在る(s), ("",)),
    "全角の数字を含む": (_全角の数字を含む, ("",)),
    "ほかの数字を含む": (_ほかの数字を含む, ("",)),
    "桁区切りの字を含む": (lambda s, a: ("," in s or "，" in s) and _数字が在る(s), ("",)),
    "下線を含む": (lambda s, a: "_" in s and _数字が在る(s), ("",)),
    "前後に空白": (lambda s, a: s != s.strip() and s.strip() != "", ("",)),
    "頭に符号": (_頭に符号, ("", "+", "-")),
    "頭に0": (lambda s, a: re.fullmatch(r"-?0[0-9]+", s) is not None, ("",)),
    "小数点を含む": (lambda s, a: "." in s and _数字が在る(s), ("",)),
    "指数の字を含む": (lambda s, a: re.fullmatch(r"[+-]?[\d.]+[eEｅＥ][+-]?\d+", s) is not None, ("",)),
    "nan・infの語": (lambda s, a: s.lstrip("+-").lower() in ("nan", "inf", "infinity"), ("",)),
    "真偽の語": (_真偽の語, ("小文字", "小文字でない", "全角や空白つき")),
    "16進の頭": (lambda s, a: s[:2] in ("0x", "0X") and len(s) > 2, ("",)),
    "空": (lambda s, a: s == "", ("",)),
    "どれでもない": (None, ("",)),   # ほかの登録された形のどれにも当たらないとき
}


def _引数が書ける(名前: str, 引数: str) -> bool:
    許す = 述語[名前][1]
    if 許す is None:
        return 引数 == "" or re.fullmatch(r"[0-9]+", 引数) is not None
    return 引数 in 許す


# ---------------------------------------------------------------- 読み手(段ごとの読み方 2 通り)

def 書かれた形だけで読む(型: str, 字: str) -> tuple[bool, str]:
    """説明の一文に書かれた代表の形だけを通す。処理系の読みを呼ばない。"""
    if 型 == "真偽":
        return 字 in ("true", "false"), 字
    if 型 == "日付":
        m = re.fullmatch(r"([0-9]{4})-([0-9]{2})-([0-9]{2})", 字)
        if not m:
            return False, ""
        try:
            return True, date(桁を数に(m.group(1)), 桁を数に(m.group(2)), 桁を数に(m.group(3))).isoformat()
        except ValueError:            # 暦に無い日
            return False, ""
    if 型 == "整数":
        if re.fullmatch(r"0|-?[1-9][0-9]*", 字):
            return True, ("-" if 字[0] == "-" else "") + str(桁を数に(字.lstrip("-")))
        return False, ""
    if 型 == "小数":
        if re.fullmatch(r"-?(?:0|[1-9][0-9]*)\.[0-9]+", 字):
            return True, format(Decimal(字), "f")
        return False, ""
    return False, ""


def 処理系に任せて読む(型: str, 字: str) -> tuple[bool, str]:
    """走らせた処理系の読みに任せる。int・float・fromisoformat はこの関数の中だけに置く。"""
    try:
        if 型 == "真偽":
            低 = 字.lower()
            return 低 in ("true", "false"), 低
        if 型 == "日付":
            return True, date.fromisoformat(字).isoformat()
        if 型 == "整数":
            return True, str(int(字))
        if 型 == "小数":
            return True, repr(float(字))
    except ValueError:
        return False, ""
    return False, ""


読む関数 = {"書かれた形だけ": 書かれた形だけで読む, "処理系に任せる": 処理系に任せて読む}


def 型に当てる(試す順: list[str], 読み方: str, 字: str) -> tuple[str, str, int]:
    """試す順の 1 段目から当て、最初に通った型で止める。返すのは(型, 値の字, 何段目)。"""
    読む = 読む関数[読み方]
    for 段, 型 in enumerate(試す順, start=1):
        if 型 == "文字列":
            return "文字列", 字, 段
        通った, 値 = 読む(型, 字)
        if 通った:
            return 型, 値, 段
    raise AssertionError("試す順が文字列で終わっていない読み手が通ってきた")


# ---------------------------------------------------------------- 表を読む

def 表を読む(path: str | Path, 列: tuple[str, ...]) -> list[dict[str, str]]:
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    for i, r in enumerate(rows, start=2):
        足りない = [c for c in 列 if r.get(c) is None]
        if 足りない:
            raise 表が読めない(f"{path} {i} 行目: 列が足りない {足りない}")
    return rows


字の表の列 = ("字のid", "欄", "字", "理由", "出典")
読み手の表の列 = ("読み手", "試す順", "読み方", "根拠", "出典")
形の表の列 = ("形のid", "形の名前", "述語", "引数", "一文の型", "型に見える", "出典")


# ---------------------------------------------------------------- 並べる

def 並べる(字の表: list[dict], 読み手の表: list[dict], 形の表: list[dict],
        年の範囲: tuple[tuple[int, int], ...] = ()) -> dict:
    別枠: list[dict] = []

    def 外す(理由: str, 表: str, id_: str, 詳細: str = "") -> None:
        別枠.append({"理由": 理由, "表": 表, "id": id_, "詳細": 詳細})

    # 形の登録
    形: list[dict] = []
    for r in 形の表:
        if r["出典"].strip() == "":
            外す("出典が空", "形の表", r["形のid"])
        elif r["述語"] not in 述語 or not _引数が書ける(r["述語"], r["引数"]):
            外す("形の述語が登録に無い名前", "形の表", r["形のid"], f"{r['述語']} / 引数「{r['引数']}」")
        else:
            if r["一文の型"] not in 一文の型の名前:
                raise 表が読めない(f"形 {r['形のid']}: 一文の型に書けるのは 空 / 真偽 / 日付 / 数値")
            if r["型に見える"] not in ("", "○"):
                raise 表が読めない(f"形 {r['形のid']}: 型に見える に書けるのは 空 / ○")
            形.append(r)
    形.sort(key=lambda r: r["形のid"])

    # 読み手の登録
    読み手: list[dict] = []
    for r in 読み手の表:
        順 = [t.strip() for t in r["試す順"].split(">")]
        if r["出典"].strip() == "":
            外す("出典が空", "読み手の表", r["読み手"])
        elif any(t not in 型の名前 for t in 順):
            外す("試す順に登録に無い型の名前", "読み手の表", r["読み手"], r["試す順"])
        elif 順[-1] != "文字列":
            外す("試す順が文字列で終わっていない", "読み手の表", r["読み手"], r["試す順"])
        else:
            if r["読み方"] not in 読み方の名前:
                raise 表が読めない(f"読み手 {r['読み手']}: 読み方に書けるのは {' / '.join(読み方の名前)}")
            読み手.append({**r, "順": 順})
    読み手.sort(key=lambda r: r["読み手"])
    if not 読み手:
        外す("読み手が 0", "読み手の表", "")

    # 字の登録
    回数: dict[str, int] = {}
    for r in 字の表:
        回数[r["字のid"]] = 回数.get(r["字のid"], 0) + 1
    字: list[dict] = []
    for r in 字の表:
        if 回数[r["字のid"]] > 1:
            外す("同じ字の id が 2 行以上", "字の表", r["字のid"], 符号位置(r["字"]))
        elif r["出典"].strip() == "":
            外す("出典が空", "字の表", r["字のid"])
        else:
            字.append(r)
    字.sort(key=lambda r: r["字のid"])

    # 字ごとに、形の述語を全部当てる(先頭を選ばない)
    当たった形: dict[str, list[dict]] = {}
    for j in 字:
        hit = [k for k in 形 if k["述語"] != "どれでもない" and 述語[k["述語"]][0](j["字"], k["引数"])]
        if not hit:
            hit = [k for k in 形 if k["述語"] == "どれでもない"]
        当たった形[j["字のid"]] = hit

    # 読み手ごとに型へ当てる
    行: list[dict] = []
    for y in 読み手:
        for j in 字:
            型, 値, 段 = 型に当てる(y["順"], y["読み方"], j["字"])
            hit = 当たった形[j["字のid"]]
            if 型 != "文字列":
                書かれた = any(k["一文の型"] == 型 or (k["一文の型"] == "数値" and 型 in ("整数", "小数")) for k in hit)
                区分 = "A" if 書かれた else "B"
            else:
                区分 = "C" if any(k["型に見える"] == "○" for k in hit) else "D"
            行.append({
                "読み手": y["読み手"], "字のid": j["字のid"], "欄": j["欄"], "字": j["字"], "符号位置": 符号位置(j["字"]),
                "形": [k["形のid"] for k in hit] or [形なし], "形の名前": [k["形の名前"] for k in hit] or [形なし],
                "型": 型, "値の字": 値, "段": 段, "区分": 区分,
                "字に戻すと同じにならない": 値 != j["字"], "読み手のあいだで型が違う": False, "出典": j["出典"],
            })
    型の集まり: dict[str, set[str]] = {}
    for r in 行:
        型の集まり.setdefault(r["字のid"], set()).add(r["型"])
    for r in 行:
        r["読み手のあいだで型が違う"] = len(型の集まり[r["字のid"]]) > 1
    行.sort(key=lambda r: (r["読み手"], r["形"][0], r["字のid"]))

    # 出力 2 = 読み手 × 形の集計 / 出力 3 = 型の軸(同じ行を軸だけ替えて並べ直す)
    集計: dict[tuple[str, str], dict] = {}
    型の軸: dict[tuple[str, str, str], int] = {}
    for r in 行:
        for kid, kname in zip(r["形"], r["形の名前"]):
            c = 集計.setdefault((r["読み手"], kid), {
                "読み手": r["読み手"], "形": kid, "形の名前": kname, "字の数": 0,
                "型": {t: 0 for t in 型の名前}, "区分": {k: 0 for k in 区分の名前},
                "字に戻すと同じにならない": 0, "読み手のあいだで型が違う": 0})
            c["字の数"] += 1
            c["型"][r["型"]] += 1
            c["区分"][r["区分"]] += 1
            c["字に戻すと同じにならない"] += r["字に戻すと同じにならない"]
            c["読み手のあいだで型が違う"] += r["読み手のあいだで型が違う"]
            型の軸[(r["読み手"], r["型"], kid)] = 型の軸.get((r["読み手"], r["型"], kid), 0) + 1
    集計の行 = [集計[k] for k in sorted(集計)]
    型の軸の行 = [{"読み手": a, "型": b, "形": c, "字の数": n}
              for (a, b, c), n in sorted(型の軸.items(), key=lambda kv: (kv[0][0], 型の名前.index(kv[0][1]), kv[0][2]))]

    読み手ごと = []
    for y in 読み手:
        rs = [r for r in 行 if r["読み手"] == y["読み手"]]
        読み手ごと.append({
            "読み手": y["読み手"], "試す順": ">".join(y["順"]), "読み方": y["読み方"], "字の数": len(rs),
            "型": {t: sum(r["型"] == t for r in rs) for t in 型の名前},
            "区分": {k: sum(r["区分"] == k for r in rs) for k in 区分の名前},
            "字に戻すと同じにならない": sum(r["字に戻すと同じにならない"] for r in rs),
            "読み手のあいだで型が違う": sum(r["読み手のあいだで型が違う"] for r in rs),
        })

    # 出力 4 = 数字だけの 8 桁の数え上げ(1 つずつ読ませず、日数の差で数える)
    八桁 = []
    for 始, 終 in 年の範囲:
        if not (0 <= 始 <= 終 <= 9999):
            raise 表が読めない(f"年の範囲 {始}-{終}: 0 から 9999 のあいだで、始めが終わりより後にならないように書く")
        暦 = date(終, 12, 31).toordinal() - date(max(始, 1), 1, 1).toordinal() + 1 if 終 >= 1 else 0
        八桁.append({"年の範囲": f"{始:04d}〜{終:04d}", "全体": (終 - 始 + 1) * 10000, "暦に在る日になる字": 暦})

    別枠.sort(key=lambda b: (別枠の理由.index(b["理由"]), b["表"], b["id"], b["詳細"]))
    判定 = {
        "行": 行, "読み手ごと": 読み手ごと, "集計": 集計の行, "型の軸": 型の軸の行, "数字だけの8桁": 八桁, "別枠": 別枠,
        "数": {"字の表": len(字の表), "使った字": len(字), "読み手": len(読み手), "形": len(形), "行": len(行)},
    }
    sha = hashlib.sha256(json.dumps(判定, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()
    # 処理系の版は sha256 の判定部分に入れない(入れない欄)
    return {**判定, "sha256": sha, "処理系の版": platform.python_version()}


# ---------------------------------------------------------------- 検算

def ソースの呼び出しを数える(path: str | Path | None = None) -> dict[str, int]:
    """道具のソースを木にして、禁じた呼び出しと、処理系の読みが関数 1 つの外に在る数を数える。"""
    tree = ast.parse(Path(path or __file__).read_text(encoding="utf-8"))

    def 名前(call: ast.Call) -> str:
        f = call.func
        return f.id if isinstance(f, ast.Name) else f.attr if isinstance(f, ast.Attribute) else ""

    中: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == "処理系に任せて読む":
            中 = {id(n) for n in ast.walk(node) if isinstance(n, ast.Call)}
    禁じた = 外 = 内 = 0
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        n = 名前(node)
        if n in ("eval", "exec", "compile", "now", "today"):
            禁じた += 1
        if n in ("int", "float", "fromisoformat"):
            if id(node) in 中:
                内 += 1
            else:
                外 += 1
    return {"禁じた呼び出し": 禁じた, "関数の外の処理系の読み": 外, "関数の中の処理系の読み": 内}


def 検算(字の表: list[dict], 読み手の表: list[dict], 形の表: list[dict],
       年の範囲: tuple[tuple[int, int], ...] = ()) -> list[tuple[str, bool]]:
    a = 並べる(字の表, 読み手の表, 形の表, 年の範囲)
    b = 並べる(字の表, 読み手の表, 形の表, 年の範囲)
    c = 並べる(list(reversed(字の表)), 読み手の表, 形の表, 年の範囲)
    三 = True
    for y in a["読み手ごと"]:
        三 &= sum(y["区分"].values()) == y["字の数"] == a["数"]["使った字"] and sum(y["型"].values()) == y["字の数"]
    三 &= sum(r["字の数"] for r in a["集計"]) == sum(r["字の数"] for r in a["型の軸"])
    書かれた = {y["読み手"] for y in a["読み手ごと"] if y["読み方"] == "書かれた形だけ"}
    四 = all(not r["字に戻すと同じにならない"] for r in a["行"] if r["読み手"] in 書かれた)
    数 = ソースの呼び出しを数える()
    五 = 数["禁じた呼び出し"] == 0 and 数["関数の外の処理系の読み"] == 0 and 数["関数の中の処理系の読み"] == 3
    return [
        ("検算 1 二度走りの sha256 が同じ", a["sha256"] == b["sha256"]),
        ("検算 2 字の表の行順を逆にしても同じ", a["sha256"] == c["sha256"]),
        ("検算 3 読み手ごとに、区分 4 つの合計 = 落ちた型の合計 = 字の数、形の軸と型の軸の総数が同じ", 三),
        ("検算 4 書かれた形だけの読み手では、字に戻すと同じにならない印が 0", 四),
        ("検算 5 道具のソースで eval / exec / compile / now / today の呼び出しが 0、int / float / fromisoformat は読み手の関数 1 つの中だけ", 五),
    ]


# ---------------------------------------------------------------- 文字の出力

def 見える字(字: str) -> str:
    return "「" + 字 + "」"


def 文字にする(結果: dict, 全部: bool = False) -> str:
    o: list[str] = []
    for y in 結果["読み手ごと"]:
        o.append(f"■ 読み手 {y['読み手']} | 試す順 {y['試す順']} | 読み方 {y['読み方']} | 字 {y['字の数']}")
        o.append("  落ちた型 " + " / ".join(f"{t} {y['型'][t]}" for t in 型の名前)
                 + " | 区分 " + " / ".join(f"{k} {y['区分'][k]}" for k in 区分の名前)
                 + f" | 字に戻すと同じにならない {y['字に戻すと同じにならない']} | 読み手のあいだで型が違う {y['読み手のあいだで型が違う']}")
        for r in 結果["行"]:
            if r["読み手"] != y["読み手"]:
                continue
            印 = r["字に戻すと同じにならない"] or r["読み手のあいだで型が違う"]
            if not 全部 and r["区分"] in ("A", "D") and not 印:
                continue
            s = f"      {r['区分']} | {r['字のid']} {見える字(r['字'])} [{r['符号位置']}] | 形 {'・'.join(r['形の名前'])} | {r['段']} 段目で {r['型']}"
            if r["型"] != "文字列":
                s += f" → {見える字(r['値の字'])}"
            if r["字に戻すと同じにならない"]:
                s += " | 字に戻すと同じにならない"
            if r["読み手のあいだで型が違う"]:
                s += " | 読み手のあいだで型が違う"
            o.append(s)
    for h in 結果["数字だけの8桁"]:
        o.append(f"■ 数字だけの 8 桁 年 {h['年の範囲']} | 全体 {h['全体']} | 暦に在る日になる字 {h['暦に在る日になる字']}")
    o.append(f"■ 別枠 {len(結果['別枠'])} 件")
    for b in 結果["別枠"]:
        o.append(f"      {b['理由']} | {b['表']} {b['id']} {b['詳細']}".rstrip())
    n = 結果["数"]
    o.append(f"■ 字の表 {n['字の表']} 行(使った字 {n['使った字']})/ 読み手 {n['読み手']} / 形 {n['形']} / 並べた行 {n['行']}")
    o.append("■ 持たせていないもの: 正しい型 / 直した字 / 計算の結果 / 上流の呼び出し / 今日の日付 / 点数や順位")
    o.append(f"sha256 {結果['sha256']}")
    o.append(f"処理系の版 {結果['処理系の版']}(sha256 には入れていない欄)")
    return "\n".join(o)


def 年の範囲を読む(字: str) -> tuple[tuple[int, int], ...]:
    out = []
    for part in [p for p in 字.split(",") if p.strip()]:
        m = re.fullmatch(r"\s*([0-9]{1,4})-([0-9]{1,4})\s*", part)
        if not m:
            raise 表が読めない(f"年の範囲「{part}」: 1900-2099 のように書く")
        out.append((桁を数に(m.group(1)), 桁を数に(m.group(2))))
    return tuple(out)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="値の字を読み手ごとに型へ当て、字の形ごとに落ちた型を並べる")
    p.add_argument("--strings", required=True, help="字の表(CSV)")
    p.add_argument("--readers", required=True, help="読み手の表(CSV)")
    p.add_argument("--shapes", required=True, help="形の表(CSV)")
    p.add_argument("--years", default="", help="数字だけの 8 桁を数える年の範囲(例 0-9999,1900-2099)")
    p.add_argument("--all", action="store_true", help="印の無い A・D の行も出す")
    p.add_argument("--json", action="store_true", help="JSON で出す")
    p.add_argument("--verify", action="store_true", help="検算 5 つを走らせる")
    a = p.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        表 = (表を読む(a.strings, 字の表の列), 表を読む(a.readers, 読み手の表の列), 表を読む(a.shapes, 形の表の列))
        年 = 年の範囲を読む(a.years)
        結果 = 並べる(*表, 年)
    except (表が読めない, OSError, UnicodeDecodeError) as e:
        print(f"表が読めない: {e}", file=sys.stderr)
        return 2
    print(json.dumps(結果, ensure_ascii=False, indent=1) if a.json else 文字にする(結果, a.all))
    if a.verify:
        合う = True
        for 名, ok in 検算(*表, 年):
            print(f"{名}: {'合う' if ok else '合わない'}")
            合う &= ok
        if not 合う:
            return 4
    静か = not 結果["別枠"] and all(
        r["区分"] in ("A", "D") and not r["字に戻すと同じにならない"] and not r["読み手のあいだで型が違う"] for r in 結果["行"])
    return 0 if 静か else 3


if __name__ == "__main__":
    sys.exit(main())
