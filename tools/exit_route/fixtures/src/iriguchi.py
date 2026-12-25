1 / 0  # 字として読むだけ
import sys


def main(argv):
    try:
        if not argv:
            raise KeyError("入力不足: 引数が無い")
        yomu(argv[0])
        return 0
    except (LookupError, KeyError) as e:
        print({"error": str(e), "code": "not_found"}); return 2
    except ValueError as e:
        print({"error": str(e), "code": "conflict"}); return 3


def yomu(s):
    if s == "x":
        raise json.JSONDecodeError("字が読めない", s, 0)
    return s


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
