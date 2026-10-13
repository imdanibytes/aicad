"""Q1 prep: the router's units as holds sees them (the flat view), each one's material and whether aicad has
stiffness data for it, and what the connection graph joins it to.

    cd <worktree> && R2_CACHE=<dir> uv run python <this file>
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402


def main():
    cls = harness.load_router()
    res, secs, profile = harness.build(cls(), checks=False, cache_dir=os.environ.get("R2_CACHE"))
    print(f"build (checks=False): {secs:.1f}s, ok={res.ok}")
    from aicad.kernel.connections import graph
    from aicad.kernel.units import view
    from aicad.process import mechanical_of

    v = view(res.built)
    g = graph(v)
    for name, b in v.children.items():
        mat, data = mechanical_of(b.part, profile)
        kind = type(b.part).__name__
        nbs = sorted(g.neighbours(name))
        print(f"{name:22s} {kind:16s} {str(mat):16s} data={'yes' if data is not None else 'NO ':3s} "
              f"-> {', '.join(nbs)}")


if __name__ == "__main__":
    main()
