def dan(name, rc, out):
    if rc != 0:
        raise RuntimeError(f"{name} の段で止まった:" + chr(10) + out)


def matome(rc, out):
    if rc != 0:
        raise RuntimeError("まとめの段で止まった:\n" + out)
    assert rc == 0
