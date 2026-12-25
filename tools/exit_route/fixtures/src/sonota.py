1 / 0  # 字として読むだけ


def kaku_file(p):
    try:
        if not p:
            raise FileNotFoundError(p)
        return 0
    except OSError:
        return 4
    except KurouError:
        return 5
