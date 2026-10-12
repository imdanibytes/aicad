"""OCCT-040: `GeomAPI_Interpolate::Load(..., Scale=True)` rescales unit end tangents unevenly.

What: interpolating a B-spline through 17 points on a quarter circle (radius 20, from (20, 0) to (0, 20),
default chord-length parameters) with unit end tangents (0, 1) and (-1, 0), `Load(t0, t1, Scale=True)`.
Expected: the input is symmetric under reversal, so the two end derivatives should come out the same
size, and the curve should stay on the circle about as closely as without tangents (~1e-5).
Actual: |C'(first)| = 1.004 and |C'(last)| = 2.41; the long end tangent bulges the curve 0.026 off the
circle. The per-point form `Load(Tangents, Flags, Scale=True)` behaves the same. With `Scale=False`
both ends are 1.0 and the curve is within 1.1e-5 of the circle.

Pure OCP; no aicad imports.
"""
import math

import OCP
from OCP.collections import Array1_gp_Vec, HArray1_bool, HArray1_gp_Pnt
from OCP.GeomAPI import GeomAPI_Interpolate
from OCP.gp import gp_Pnt, gp_Vec

OCCT = getattr(OCP, "__version__", "unknown")
FIXED = (f"OCCT-040 appears fixed in this OCCT version ({OCCT}): re-check the guard at "
         "src/aicad/kernel/sketch.py:_spline_edge (Scale=False) and the catalog entry")

R, N = 20.0, 17


def _interpolate(scale: bool, per_point: bool):
    pts = HArray1_gp_Pnt(1, N)
    for i in range(N):
        a = math.pi / 2 * i / (N - 1)
        pts.SetValue(i + 1, gp_Pnt(R * math.cos(a), R * math.sin(a), 0))
    interp = GeomAPI_Interpolate(pts, False, 1e-7)
    if per_point:
        tangents, given = Array1_gp_Vec(1, N), HArray1_bool(1, N)
        for i in range(1, N + 1):
            tangents.SetValue(i, gp_Vec(0, 0, 0))
            given.SetValue(i, False)
        tangents.SetValue(1, gp_Vec(0, 1, 0))
        given.SetValue(1, True)
        tangents.SetValue(N, gp_Vec(-1, 0, 0))
        given.SetValue(N, True)
        interp.Load(tangents, given, scale)
    else:
        interp.Load(gp_Vec(0, 1, 0), gp_Vec(-1, 0, 0), scale)
    interp.Perform()
    assert interp.IsDone()
    curve = interp.Curve()
    a, b = curve.FirstParameter(), curve.LastParameter()
    worst = 0.0
    for k in range(401):
        q = curve.Value(a + (b - a) * k / 400)
        worst = max(worst, abs(math.hypot(q.X(), q.Y()) - R))
    return curve.DN(a, 1).Magnitude(), curve.DN(b, 1).Magnitude(), worst


def test_scale_true_makes_symmetric_end_tangents_unequal():
    # control: unscaled unit tangents stay unit and the curve stays on its circle
    d0, d1, worst = _interpolate(False, False)
    assert abs(d0 - 1) < 1e-9 and abs(d1 - 1) < 1e-9 and worst < 1e-4

    for per_point in (False, True):
        d0, d1, worst = _interpolate(True, per_point)
        # today: 1.004 at the start, 2.41 at the end, 0.026 off the circle
        assert d1 / d0 > 2.0 and worst > 0.01, FIXED + f" (per_point={per_point}: |C'| {d0:.4f} / {d1:.4f}, " \
                                                       f"off circle {worst:.2e})"
