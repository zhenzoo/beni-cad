import importlib
import sys
from pathlib import Path

from coupon import dump, require


def main():
    name = sys.argv.pop(1)
    if name not in ("head_review", "head_routing", "head_signal", "head_fit"):
        raise ValueError("unexpected replay")
    try:
        importlib.import_module(name).main()
    except ValueError as e:
        trace = e.__traceback__
        while trace.tb_next is not None:
            trace = trace.tb_next
        if trace.tb_frame.f_code is not require.__code__:
            raise
        dump(Path("rejection.json"), {"case":name, "reason":str(e)})
        return 1
    except (FileNotFoundError, ImportError) as e:
        dump(Path("missing.json"), {"case":name, "reason":str(e)})
        return 2
    return 0


if __name__=="__main__":
    raise SystemExit(main())
