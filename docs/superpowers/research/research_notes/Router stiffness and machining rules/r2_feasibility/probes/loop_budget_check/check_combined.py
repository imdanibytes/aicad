"""Scratch (R2 feasibility, loop_budget checker): the verdicts with both corrections at once: the cutter as a stepped
rod (check_cutter_stepped.py) and the joints' zero-preload soft end about the contact's far edge with the half-widths
in the right order (check_budget.py §1). Worst over the 9 poses (Z low), wood and aluminium, X and Y; Z unchanged
here (check_budget.py §2 has the Z base's missing Mx).

    cd /Users/danibytes/workspace/aicad/.claude/worktrees/r2-feas && uv run python "<this file>"
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "loop_budget"))
sys.path.insert(0, HERE)
import budget as B  # noqa: E402
from check_cutter_stepped import stepped  # noqa: E402

_jc = B.joint_c6
FIX = {(70.0, 125.0): (122.5, 70.0), (124.0, 250.0): (250.0, 124.0)}


def joint_c6(normal, pts, ks, contact=None):
    return _jc(normal, pts, ks, FIX.get(contact, contact))


B.joint_c6 = joint_c6
B.cutter = stepped
for case, F, allow in (("wood", 30.0, 100.0), ("aluminium", 15.0, 25.0)):
    for axis in "xy":
        for st in (B.STICK, 30.0):
            rows = []
            for xp, yp, zp in B.POSES:
                T = B.budget(axis, xp, yp, zp, F, stick=st, joints="edge")
                rows.append((*B.totals(T), xp, yp, T))
            lo, hi, xp, yp, T = max(rows, key=lambda r: r[1])
            be = B.break_even(lo, hi, allow, F)[0]
            print(f"{case} {axis}, {st:g}mm out: worst x {xp:+.0f} y {yp:+.0f}: {lo:.1f}–{hi:.1f} µm, "
                  f"{B.verdict(lo, hi, allow)}; nose break-even {be if be is None else round(be, 2)}; deciding: "
                  + (", ".join(n for n, *_ in B.deciding(T, allow)) or "none alone"))
