"""Calibration against R2's own figure: the router's existing `reach(..., without=...)` checks on each Stage (the
carriage screws with the payload off: R2 plan, Measured 1, "the 12 carriage-screw states about 2.4s" of a 75.6s cold
build), measured here with `kernel.access.measure_reach` on the no-checks tree, twice, with the run's stores set as
`run_checks` sets them. Their ratio to R2's 2.4s scales this machine's sweep work to the machine the 78s was measured
on.

    uv run python "docs/superpowers/research/research_notes/Fab pack/f1_feasibility/reach_calibrate.py"
"""
import time

import common
from aicad.checks import Reach
from aicad.kernel.access import measure_reach
from aicad.kernel.connections import _GRAPHS
from aicad.kernel.measure import _UNITS, _declare
from aicad.kernel.units import _VIEWS

res = common.router()
nodes = {"y": res.built.children["y"], "x": res.built.children["x"], "x.z": res.built.children["x"].children["z"]}
for attempt in (1, 2):
    _GRAPHS.set({})
    _VIEWS.set({})
    _UNITS.set({})
    total, n, all_reach, n_all = 0.0, 0, 0.0, 0
    l0 = common.load()
    for name, node in nodes.items():
        found, _ = _declare(node, lambda e: (str(e), None))
        for d in found:
            if not isinstance(d, Reach):
                continue
            t = time.perf_counter()
            r = measure_reach(node, d, res.profile)
            dt = time.perf_counter() - t
            all_reach += dt
            n_all += 1
            if d.without:
                total += dt
                n += 1
    print(f"pass {attempt}: {n} reach(without=) checks {total:.1f}s; all {n_all} stage reach checks {all_reach:.1f}s; "
          f"{l0} -> {common.load()}", flush=True)
