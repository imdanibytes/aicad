"""Q2: where examples/router's cold build goes. One cold build (no cache: geometry, lints, every check) with aicad's
own timing spans on, each declaration timed (its type, its label, its part), and cProfile over the whole.

    cd <worktree> && uv run python <this file> [out.prof]
"""
import cProfile
import os
import pstats
import sys
import time
from collections import defaultdict

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else None
    from aicad import timing

    timing.enable()
    import aicad.kernel.measure as ms

    per = []
    orig = ms._run_declared

    def run_declared(node, decl, *a, **k):
        t0 = time.perf_counter()
        try:
            return orig(node, decl, *a, **k)
        finally:
            per.append((time.perf_counter() - t0, type(decl).__name__, getattr(decl, "label", "?"), node.part.path))

    ms._run_declared = run_declared
    t0 = time.perf_counter()
    cls = harness.load_router()
    t_load = time.perf_counter() - t0
    prof = cProfile.Profile()
    prof.enable()
    res, secs, profile = harness.build(cls(), checks=True, cache_dir=None)
    prof.disable()
    print(f"load {t_load:.1f}s; build (cold, checks) {secs:.1f}s; ok={res.ok}; checks {len(res.checks)}; "
          f"failed {sum(1 for c in res.checks if c.status != 'pass')}")
    print("\n-- aicad spans (self time) --")
    rows = sorted(timing._totals.items(), key=lambda kv: -kv[1][2])
    for name, (calls, total, self_, mx) in rows[:40]:
        print(f"{name:40s} calls {calls:5d} total {total:7.2f} self {self_:7.2f} max {mx:6.2f}")
    print("\n-- per declaration type --")
    by = defaultdict(lambda: [0, 0.0, 0.0])
    for dt, kind, label, path in per:
        row = by[kind]
        row[0] += 1
        row[1] += dt
        row[2] = max(row[2], dt)
    for kind, (n, total, mx) in sorted(by.items(), key=lambda kv: -kv[1][1]):
        print(f"{kind:20s} n {n:4d} total {total:7.2f}s max {mx:6.2f}s")
    print(f"sum over declarations {sum(p[0] for p in per):.1f}s")
    print("\n-- the 30 slowest declarations --")
    for dt, kind, label, path in sorted(per, reverse=True)[:30]:
        print(f"{dt:7.2f}s {kind:14s} {path:24s} {label[:90]}")
    print("\n-- cProfile, cumulative, top 45 --")
    st = pstats.Stats(prof)
    st.sort_stats("cumulative").print_stats(45)
    print("\n-- cProfile, tottime, top 30 --")
    st.sort_stats("tottime").print_stats(30)
    if out:
        prof.dump_stats(out)
    for c in res.checks:
        if c.status != "pass":
            print("NOT PASS:", c.name, c.path, c.message[:200])


if __name__ == "__main__":
    main()
