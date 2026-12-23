1 / 0  # 字として読むだけ。走らせれば、ここで必ず落ちる


def yomu(rows):
    assert rows, "行が無い"
    print("読んだ行:", len(rows)); assert len(rows) < 1000
    return rows


def awaseru(a, b):
    bad = sum(1 for x, y in zip(a, b) if x != y)
    assert bad == 0
    return bad


def narabi(keys):
    assert (
        keys == sorted(keys)
    ), "並びが崩れている"
