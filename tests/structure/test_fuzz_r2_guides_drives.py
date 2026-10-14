"""R2 Task 2's properties: every catalogue block's guide band and every drive band is ordered (soft ≤ centre ≤
stiff in every dof); a drive only softens as its nut moves away from its fixed support or a motor's holding joins the
series, and stiffens with the axial force (Hiwin's cube root); springs in series are softer than the softest; `carry`
keeps a load's force and its moment about the origin however many holders share it."""
import math
from types import SimpleNamespace

import numpy as np
from hypothesis import given
from hypothesis import strategies as st

from aicad.parts.data import CARRIAGES
from aicad.parts.screw_data import BK10, SFU1204, SFU1605
from aicad.structure import springs as sp

COUPLER = SimpleNamespace(stiffness=SimpleNamespace(value=380.0))


@given(st.sampled_from(sorted(CARRIAGES)), st.data())
def test_every_blocks_guide_band_is_ordered(name, data):
    spec = CARRIAGES[name]
    preload = data.draw(st.sampled_from([c for c, _ in spec.rigidity] + ["unbranded"]))
    band = sp.guide(spec, preload)
    for d in range(6):
        assert band.soft[d] <= band.centre[d] * (1 + 1e-12) <= band.stiff[d] * (1 + 1e-12)
    assert band.stiff[0] == 0.0 and band.stiff[1] > 0


@given(st.sampled_from([SFU1204, SFU1605]), st.floats(20.0, 600.0), st.floats(20.0, 600.0), st.floats(1.0, 2000.0),
       st.floats(1.0, 2000.0))
def test_a_drive_softens_with_distance_and_stiffens_with_force(screw, a1, a2, f1, f2):
    near, far = sorted((a1, a2))
    lo, hi = sorted((f1, f2))
    b = lambda a, f: sp.drive(screw, BK10, COUPLER, a, f)  # noqa: E731
    assert b(far, lo).stiff[0] <= b(near, lo).stiff[0] * (1 + 1e-12)
    assert b(near, lo).stiff[0] <= b(near, hi).stiff[0] * (1 + 1e-12)
    band = b(near, lo)
    assert band.soft[0] <= band.centre[0] <= band.stiff[0]


@given(st.floats(20.0, 600.0), st.floats(1.0, 500.0), st.floats(1e3, 1e6))
def test_a_motors_holding_only_softens_the_drive(a, f, holding):
    assert sp.drive(SFU1204, BK10, COUPLER, a, f, holding=holding).stiff[0] < sp.drive(SFU1204, BK10, COUPLER, a,
                                                                                          f).stiff[0]


@given(st.lists(st.floats(1.0, 1e9), min_size=1, max_size=6))
def test_springs_in_series_are_softer_than_the_softest(ks):
    total = sp.series(*ks)
    assert total <= min(ks) * (1 + 1e-12)
    assert math.isclose(1 / total, sum(1 / k for k in ks), rel_tol=1e-9)


coords = st.floats(-300, 300)


@given(st.tuples(coords, coords, coords), st.tuples(st.floats(-50, 50), st.floats(-50, 50), st.floats(-50, 50)),
       st.lists(st.tuples(coords, coords, coords), min_size=2, max_size=4, unique=True))
def test_carry_keeps_a_loads_force_and_moment(point, force, entries):
    from aicad.kernel.loads import Force, carry

    names = [f"h{i}" for i in range(len(entries))]
    links = {frozenset(("tool", n)): SimpleNamespace(screws=[SimpleNamespace(point=np.array(p, float))],
                                                     contacts=[], touch=None, slides=[], jointed=None)
             for n, p in zip(names, entries)}
    part = SimpleNamespace()
    g = SimpleNamespace(kids={n: SimpleNamespace(part=part) for n in ("tool", *names)},
                        neighbours=lambda n: names if n == "tool" else ["tool"],
                        link=lambda x, y: links[frozenset((x, y))], __dict__={})
    f = Force("tool", np.array(point, float), np.array(force, float), np.zeros(3), "short", "c", "c")
    got = carry(g, f, set(names))
    assert np.allclose(sum(c.force for c in got), f.force, atol=1e-9)
    assert np.allclose(sum(c.moment + np.cross(c.point, c.force) for c in got), np.cross(f.point, f.force),
                       atol=1e-6)
