"""Scratch (R2 feasibility, loop_budget checker): how far the derived foot fixity moves with the angle's reading.
budget.py takes each leg as EI/L (a cantilever clamped at its screws, the heel free to translate), two legs in
series, two angles a foot, the base's FE tilt in series. Alternatives: each leg propped at the heel (3EI/L), and the
legs' zero-preload screws (k_s 10kN/mm, 2 a leg, levers 24mm up the upright leg and 26mm out along the foot) in series.
Prints the fixity, S·L/EI and X's sway at x 0 (the portal of budget.py).

    cd /Users/danibytes/workspace/aicad/.claude/worktrees/r2-feas && uv run python "<this file>"
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "loop_budget"))
import budget as B  # noqa: E402

EI = B.E_AL * 50 * 8.0**3 / 12
EIc = B.E_AL * B.UP_W * B.UP_T**3 / 12
for end, fb in (("bonded", B.fe("base", "stiff")), ("8 M5", B.fe("base", "soft"))):
    for label, c in (("EI/L legs (budget.py)", 1.0), ("3EI/L legs", 3.0)):
        for screws in (False, True):
            k_leg = 1 / (1 / (c * EI / 22.0) + 1 / (c * EI / 20.0))
            if screws:
                k_leg = 1 / (1 / k_leg + 1 / (2 * B.K_S[0] * 24.0**2) + 1 / (2 * B.K_S[0] * 26.0**2))
            kb = 1 / (1 / (2 * k_leg) + fb[2, 2])
            sw, _ = B.portal(0.0, 89.0, 30.0, B.BEAM_Z, kb, None)
            print(f"base {end:7s} {label:22s} screws {'in' if screws else 'out'}: two angles {2 * k_leg / 1e6:5.1f}, "
                  f"foot {kb / 1e6:5.1f} kN·m/rad, S·L/EI {kb * B.BEAM_Z / EIc:.2f}, sway {sw * 1000:.1f} µm")
print(f"rigid {B.portal(0.0, 89.0, 30.0, B.BEAM_Z, None, None)[0] * 1000:.1f}, pinned "
      f"{B.portal(0.0, 89.0, 30.0, B.BEAM_Z, 0.0, None)[0] * 1000:.1f} µm")
