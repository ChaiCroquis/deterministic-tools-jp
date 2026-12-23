class Tana:
    def ireru(self, k):
        if k is None:
            raise KeyError("鍵が無いまま棚に入れた")

        def naka():
            assert k
        return naka

    def akeru(self, p):
        if not p:
            raise OSError("himitsu_no_tana が開かない")


assert Tana
