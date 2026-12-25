"""Fuzz the grown bodies after-probe's fixes: a stated hole's ring (`kits.grown.kernel.apply.hole_ring`) holds its wall at the
thinnest, after the taper, from the finished bore whatever its stock; a run of arcs on a circle is read the way round
it goes (`grow.forms_even._sweep`), however far it runs; a keep's corners (`grow.draft_outline._corners`) are its
outline's turns, never a sampled circle's. `ci` profile in the suite; `--hypothesis-profile=fuzz` for the long run."""
import math

import numpy as np
from hypothesis import given
from hypothesis import strategies as st

from aicad.kits.grown.grow import GrowKeep
from aicad.kits.grown.kernel.draft_outline import _corners
from aicad.kits.grown.kernel.forms_even import _sweep
from aicad.kits.grown.kernel.apply import hole_ring


@given(r=st.floats(1.0, 30.0), stock_f=st.floats(0.0, 0.9), wall=st.floats(1.0, 15.0), taper=st.floats(0.0, 1.0),
       square=st.booleans())
def test_a_hole_ring_holds_its_wall_from_the_finished_bore_at_both_faces(r, stock_f, wall, taper, square):
    stock = stock_f * r
    bore, outer = hole_ring(GrowKeep("hole", inner=r, wall=wall, stock=stock), wall, taper, square)
    d = 0.0 if square else taper
    assert math.isclose(bore, r - stock, abs_tol=1e-9)
    near = outer - max(r, bore)            # the plane's face: the bore as cast, the ring at its widest
    far = (outer - taper) - max(r, bore + d)   # the far face: the bore opened (unless square), the ring narrowed
    assert min(near, far) >= wall - 1e-9
    assert math.isclose(far, wall, abs_tol=1e-9)   # and no more: the ring is no heavier than it needs


@given(cx=st.floats(-50, 50), cy=st.floats(-50, 50), r=st.floats(0.5, 40), a0=st.floats(0, 2 * math.pi),
       sweep=st.floats(0.05, 2 * math.pi - 0.05), pieces=st.integers(1, 4), ccw=st.booleans())
def test_a_run_on_a_circle_is_read_the_way_it_goes(cx, cy, r, a0, sweep, pieces, ccw):
    sign = 1.0 if ccw else -1.0
    at = [a0 + sign * sweep * k / pieces for k in range(pieces + 1)]
    pts = [(cx + r * math.cos(a), cy + r * math.sin(a)) for a in at]
    run = [("arc", pts[k], pts[k + 1], (cx, cy), ccw) for k in range(pieces)]
    assert math.isclose(_sweep(run, (cx, cy)), sign * sweep, abs_tol=1e-6)


@given(cx=st.floats(-50, 50), cy=st.floats(-50, 50), r=st.floats(1, 40), wall=st.floats(1, 20),
       n=st.integers(40, 200), a0=st.floats(0, 2 * math.pi), w=st.floats(1, 40), h=st.floats(1, 40))
def test_a_keeps_corners_are_its_turns_not_its_circles_samples(cx, cy, r, wall, n, a0, w, h):
    def circle(radius, k, back):
        at = np.linspace(a0 + 2 * math.pi, a0, k) if back else np.linspace(a0, a0 + 2 * math.pi, k)
        return [(cx + radius * math.cos(a), cy + radius * math.sin(a)) for a in at]

    assert _corners(circle(r + wall, n, False) + circle(r, max(n // 2, 40), True)) == []   # a whole ring, sampled finer than a corner
    rect = [(cx, cy), (cx + w, cy), (cx + w, cy + h), (cx, cy + h)]
    assert sorted(_corners(rect)) == sorted(rect)
