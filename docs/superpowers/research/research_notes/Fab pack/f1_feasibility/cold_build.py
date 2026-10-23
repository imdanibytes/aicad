"""The router's cold build with checks on this machine (no cache), timed with the load, as the base the build-order
cost is scaled against; and the no-checks build in the same process, as the load calibrator.

    uv run python "docs/superpowers/research/research_notes/Fab pack/f1_feasibility/cold_build.py"
"""
import time

import common
from aicad.project import build_file

for checks in (False, True):
    l0 = common.load()
    t = time.perf_counter()
    r = build_file(str(common.ROUTER), checks=checks)
    dt = time.perf_counter() - t
    n = len(r.checks)
    print(f"checks={checks}: {dt:.1f}s, {n} checks, ok={r.ok}; before {l0}, after {common.load()}", flush=True)
    if checks:  # (the first run crashed here sorting CheckResults by a `seconds` some lack: fixed, not re-run)
        print("slowest:", r.slowest)
