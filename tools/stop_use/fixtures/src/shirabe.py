def kensa(bad, name):
    assert bad == 0, f"不一致が {bad} 件在る"
    if not name:
        raise ValueError("名前が空のまま渡された")
    return True


def kasanari(probs):
    assert not probs, probs[:3]
