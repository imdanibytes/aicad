"""Q1 prep: which of the router's nested parts a holds() in Router.checks() can name (exports through X into Z)."""
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402


def main():
    from aicad import N, Load, holds
    from aicad.checks import _CHECKING

    cls = harness.load_router()
    part = cls()
    res, secs, profile = harness.build(part, checks=False, cache_dir=os.environ.get("R2_CACHE"))
    r = res.built.part
    token = _CHECKING.set(r)
    try:
        for expr in ["r.x.cutter.tip", "r.x.z", "r.x.z.plate", "r.x.z.carriages", "r.x.z.bed", "r.x.plate",
                     "r.x.carriages", "r.y.plate", "r.y.plate.plane", "r.y.spoil", "r.x.spindle", "r.x.z.cap_a",
                     "r.x.z.nut", "r.x.z.screw", "r.x.z.bk", "r.y.nut", "r.y.bk"]:
            try:
                v = eval(expr)
                print(f"{expr:22s} -> {type(v).__name__} {getattr(v, 'kind', '')} {v}")
            except Exception as err:  # noqa: BLE001
                print(f"{expr:22s} !! {type(err).__name__}: {err}")
        d = holds(r.x.z.plate, r.x.bed, loads=Load(r.x.cutter.tip, (30 * N, 0 * N, 0 * N)))
        print(d)
    finally:
        _CHECKING.reset(token)


if __name__ == "__main__":
    main()
