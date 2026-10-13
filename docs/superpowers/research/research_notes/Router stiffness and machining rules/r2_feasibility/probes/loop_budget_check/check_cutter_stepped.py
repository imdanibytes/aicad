"""Scratch (R2 feasibility, loop_budget checker): the cutter as a stepped rod. budget.py (and spec §1, and
tool_data.MMC_ROD's note "taken over the whole stickout") take the #201 as a rod of 0.7–0.8·D over all 45.5mm out of
the nut. The #201's shank is a full Ø6.35 (C3D_201: shank 0.25in = d), and only its 19.05mm of flutes are fluted, so
26.45mm of the 45.5 is solid shank. A stepped cantilever (fixed at the nut's face, the tip load at the free end):

    δ = F/(3E)·[L³/I_s − L_f³/I_s + L_f³/I_f],  I_s = π·D⁴/64, I_f = π·(0.7–0.8·D)⁴/64, L_f = min(flutes, L)

This re-prices budget.py's tables with that cutter (everything else unchanged), at the worst poses, both cases.

    cd /Users/danibytes/workspace/aicad/.claude/worktrees/r2-feas && uv run python "<this file>"
"""
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "loop_budget"))
import budget as B  # noqa: E402

FLUTES = B.C3D_201.flute_l.value     # 19.05
SHANK_D = B.C3D_201.shank.value      # 6.35


def stepped(d, F, stick=B.STICK):
    out = []
    Is = math.pi * SHANK_D**4 / 64
    lf = min(FLUTES, stick)
    for k in (0.8, 0.7):
        de = k * B.CUT_D
        If = math.pi * de**4 / 64
        if abs(d[2]) > 0.5:
            A_s, A_f = math.pi * SHANK_D**2 / 4, math.pi * de**2 / 4
            out.append(F * ((stick - lf) / A_s + lf / A_f) / B.E_CARB * 1000)
        else:
            out.append(F / (3 * B.E_CARB) * (stick**3 / Is - lf**3 / Is + lf**3 / If) * 1000)
    return tuple(out)


def main():
    whole = B.cutter
    print(f"#201: shank Ø{SHANK_D:g}, flutes {FLUTES:g}mm, {B.STICK:g}mm out")
    for st in (B.STICK, 30.0, FLUTES):
        a, b = whole(B.DIRS['x'], 30.0, st)
        c, e = stepped(B.DIRS['x'], 30.0, st)
        print(f"  {st:g}mm out, 30N: whole-length rule {a:.1f}–{b:.1f} µm; stepped {c:.1f}–{e:.1f} µm")
    B.cutter = stepped
    for case, F, allow in (("wood", 30.0, 100.0), ("aluminium", 15.0, 25.0)):
        print(f"\n== {case}: {F:g}N, {allow:g}µm, the cutter stepped ==")
        for axis in "xy":
            g = B.grid(axis, F, allow)
            xp, yp, lo, hi = max(g, key=lambda r: r[3])
            T = B.budget(axis, xp, yp, B.Z_LOW, F)
            Tc = {k: ((0.0, 0.0, *v[2:]) if "joint" in k or "flange" in k else v) for k, v in T.items()}
            lc, hc = B.totals(Tc)
            be = B.break_even(lo, hi, allow, F)[0]
            print(f"  {axis} worst pose x {xp:+.0f} y {yp:+.0f}: {lo:.1f}–{hi:.1f} µm, {B.verdict(lo, hi, allow)} "
                  f"(nose break-even {be if be is None else round(be, 2)}); deciding: "
                  + ", ".join(n for n, *_ in B.deciding(T, allow))
                  + f"; joints closed {lc:.1f}–{hc:.1f}, {B.verdict(lc, hc, allow)}")
            for st in (30.0,):
                Ts = B.budget(axis, xp, yp, B.Z_LOW, F, stick=st)
                Tsc = {k: ((0.0, 0.0, *v[2:]) if "joint" in k or "flange" in k else v) for k, v in Ts.items()}
                a, b = B.totals(Ts)
                ac, bc = B.totals(Tsc)
                print(f"    {st:g}mm out: {a:.1f}–{b:.1f}, {B.verdict(a, b, allow)}; joints closed {ac:.1f}–{bc:.1f}, "
                      f"{B.verdict(ac, bc, allow)}; deciding (closed): " + ", ".join(n for n, *_ in B.deciding(Tsc, allow)))
            rows = sorted(T.items(), key=lambda kv: -(kv[1][0] + kv[1][1]))[:4]
            print("    top terms: " + "; ".join(f"{k} {v[0]:.1f}–{v[1]:.1f}" for k, v in rows))


if __name__ == "__main__":
    main()
