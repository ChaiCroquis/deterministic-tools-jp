1 / 0  # 字として読むだけ


def hiku(table, k):
    for row in table:
        if row[0] == k:
            return row[1]
    raise LookupError(f"{k} は表に無い")


def retsu(row, i):
    if i >= len(row):
        raise IndexError("列が足りない")
    return row[i]


def kisoku(rows):
    if len(rows) != len(set(rows)):
        raise ValueError(f"同じ行が {len(rows)} 行で競合")


def wari(a, b):
    if b == 0:
        raise ZeroDivisionError("0 で割る")
    return a / b


def nazo():
    raise HenNaError("登録に無い名前")


def saisou():
    try:
        wari(1, 0)
    except ZeroDivisionError as e:
        raise e
    except:
        raise


def test_hiku():
    raise AssertionError("試験の中")
