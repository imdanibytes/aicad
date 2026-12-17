"""Property-based fuzz of the tied sweep (one motion state, W2 spec §2.3 and §4), on recorded rigs (no OCCT build):

- a tied family's sweep steps through the mechanism's own poses: at each of its steps and between them
  (`RigidSweep.between`, the kernel's bisection probes), its moves are `Mech.moves` at the free value, each cam drive's
  shaft turned by its composed tie ratio times the crank's travel and each follower out by its lobe's lift at the
  mapped θ, for random tie ratios and phases (`cam_rig.Pair`, its exhaust cam at any ratio);
- the `turning` bound is never below a point's true speed: a body turned at w about an axis whose point moves at s,
  each point of its box moves no faster than w times the box's farthest corner from the axis plus s
  (`kernel.measure.sweep._turning_stroke`'s rate, by its own helpers), sampled over random boxes, axes and motions.

`ci` runs a few examples; the `fuzz` profile runs `FUZZ_EXAMPLES` (`AICAD_FUZZ_W2S_TIED` overrides it):

    uv run pytest -q -p no:randomly tests/mech/test_fuzz_w2s_tied_sweep.py --hypothesis-profile=fuzz
"""
import math
import os

import numpy as np
from hypothesis import Phase, given, settings
from hypothesis import strategies as st

from aicad.kits import mech
from aicad.mechanism import Mech
from tests.mech import cam_rig as R

FUZZ = settings.default.max_examples >= 1000
FUZZ_EXAMPLES = int(os.environ.get("AICAD_FUZZ_W2S_TIED", "200"))


def examples(ci: int) -> settings:
    return settings(max_examples=FUZZ_EXAMPLES if FUZZ else ci, deadline=None,
                    phases=[p for p in Phase if p is not Phase.explain])


def _reach(drive, theta: float) -> float:
    """Follower 0's own origin from the cam's axis with the shaft at θ (deg)."""
    return R.CURVE.base.value + max(R.CURVE.lift(theta), R.LASH)


@examples(6)
@given(st.floats(-180, 180), st.floats(-180, 180), st.sampled_from([-1.0, -0.5, 0.25, 0.5, 1.0, 2.0]),
       st.sampled_from([0.0, 180.0, 333.0]), st.lists(st.floats(0.0, 1.0), min_size=1, max_size=4))
def test_the_tied_sweep_steps_through_the_mechanisms_poses(intake, exhaust, ratio, angle, ts):
    from aicad import deg

    rig = type("Fuzzed", (R.Pair,), {"intake": intake, "exhaust": exhaust, "exhaust_ratio": ratio})(
        angle=angle * deg).record()
    sweep = mech.turns_ok(rig, rig.exhaust_cams)  # a member alone: its whole family
    family = Mech(rig, [rig.cycle])
    [c] = family.coordinates
    assert sweep.name == "turns(cycle)" and (c.lo, c.hi) == (0.0, 720.0)
    for t in (*sweep.ts, *ts):
        q = c.lo + t * (c.hi - c.lo)
        label, moves = sweep.between(t)
        want = family.moves((q,))
        assert label == want.label
        assert [(id(u), m) for u, m in moves] == [(id(u), m) for u, m in want.moves]
        moved = {id(u): m for u, m in moves}
        for drive, shaft, valve, r, phase in ((rig.intake_cams, rig.intake_cam, rig.intake_valve, 0.5, intake),
                                              (rig.exhaust_cams, rig.exhaust_cam, rig.exhaust_valve, ratio, exhaust)):
            assert math.isclose(drive.tie.value(q), r * q + phase, abs_tol=1e-9)
            assert math.isclose(moved[id(shaft)].turn, r * (q - angle), abs_tol=1e-6)
            lift = _reach(drive, r * q + phase) - _reach(drive, r * angle + phase)
            assert math.isclose(moved[id(valve)].shift[2], -lift, abs_tol=1e-9)
    for k, (label, moves) in enumerate(sweep.steps):  # the steps are `between` at their ts
        again = sweep.between(sweep.ts[k])
        assert label == again[0] and [m for _, m in moves] == [m for _, m in again[1]]


def _rotate(v, n, a):
    """`v` turned by `a` rad about unit `n` (Rodrigues)."""
    v, n = np.asarray(v, float), np.asarray(n, float)
    return v * math.cos(a) + np.cross(n, v) * math.sin(a) + n * (n @ v) * (1 - math.cos(a))


unit = st.tuples(st.floats(-1, 1), st.floats(-1, 1), st.floats(-1, 1)).filter(lambda v: sum(x * x for x in v) > 0.01)
coord = st.floats(-200, 200)


@examples(60)
@given(st.tuples(coord, coord, coord), st.tuples(st.floats(0.1, 80), st.floats(0.1, 80), st.floats(0.1, 80)),
       st.tuples(coord, coord, coord), unit, unit, st.floats(0, 4), st.floats(0, 50),
       st.lists(st.tuples(st.floats(0, 1), st.floats(0, 1), st.floats(0, 1)), min_size=1, max_size=8),
       st.floats(0, 1))
def test_the_turning_bound_is_never_below_a_points_speed(lo, size, o, n, d, w, s, points, t0):
    from OCP.Bnd import Bnd_Box
    from OCP.gp import gp_Pnt

    from aicad.kernel.measure.sweep import _corners, _off_axis

    n = np.asarray(n) / np.linalg.norm(n)
    d = np.asarray(d) / np.linalg.norm(d)
    hi = tuple(a + b for a, b in zip(lo, size))
    box = Bnd_Box()
    box.Add(gp_Pnt(*lo))
    box.Add(gp_Pnt(*hi))
    gap = box.GetGap()  # the box's own tolerance widens it: read as the kernel reads it
    rate = w * max(_off_axis(c, o, tuple(n)) for c in _corners(box)) + s
    dt = 1e-4
    for f in points:
        p = np.array([a + x * (b - a) for a, b, x in zip(lo, hi, f)])

        def at(t):  # turned w*t about the axis, the axis point moved s*t along d
            return np.asarray(o) + s * t * d + _rotate(p - np.asarray(o), n, w * t)

        speed = np.linalg.norm(at(t0 + dt) - at(t0)) / dt
        assert speed <= rate * (1 + 1e-6) + 1e-6 + gap * w, (speed, rate)
