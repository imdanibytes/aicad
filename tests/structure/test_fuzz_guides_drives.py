"""R2 Task 2's properties: every catalogue block's guide band and every drive band is ordered (soft ≤ centre ≤
stiff in every dof); a drive only softens as its nut moves away from its fixed support or a motor's holding joins the
series, and stiffens with the axial force (Hiwin's cube root); springs in series are softer than the softest; `carry`
keeps a load's force and its moment about the origin however many holders share it."""
import math
from types import SimpleNamespace

import numpy as np
from hypothesis import example, given
from hypothesis import strategies as st

from aicad.kits.mech.catalogue.data import CARRIAGES
from aicad.kits.mech.catalogue.screw_data import BK10, SFU1204, SFU1605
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
# R2 fix B: two holders 6e-46mm apart (the fuzz profile's, once split weighed moments at L/10)
@example(point=(0.0, 0.0, 0.0), force=(0.0, 0.0, 1.0), entries=[(0.0, 1.0, 0.0), (0.0, 1.0, 5.925439028409488e-45)])
@example(point=(0.0, 0.0, 0.0), force=(0.0, 0.0, 2.0), entries=[(0.0, 270.5, 0.0), (0.0, 270.5, 5.925439028409488e-45)])
# R2 fix D: a couple across holders 0.0625mm apart, 1128N a share of an 11N force (the fuzz profile's 1.1e-9)
@example(point=(0.0, 7.0, 77.0), force=(0.0, 0.0, 11.0), entries=[(55.0, 0.0, 0.0), (55.0, 0.0625, 0.0)])
def test_carry_keeps_a_loads_force_and_moment(point, force, entries):
    from aicad.kernel.loads import carry
    from aicad.structure.loading import PointLoad

    names = [f"h{i}" for i in range(len(entries))]
    links = {frozenset(("tool", n)): SimpleNamespace(screws=[SimpleNamespace(point=np.array(p, float))],
                                                     contacts=[], touch=None, slides=[], jointed=None)
             for n, p in zip(names, entries)}
    part = SimpleNamespace()
    g = SimpleNamespace(kids={n: SimpleNamespace(part=part) for n in ("tool", *names)},
                        neighbours=lambda n: names if n == "tool" else ["tool"],
                        link=lambda x, y: links[frozenset((x, y))], __dict__={})
    f = PointLoad("tool", np.array(point, float), np.array(force, float), np.zeros(3), "short", "c", "c")
    got = carry(g, f, set(names))
    # the sums cancel shares that may be far larger than the load (a couple across holders 0.0625mm apart carries
    # 1128N each of an 11N force), so their rounding scales with the shares, not the load: 1e-12 of the shares' own
    # sizes (about 4500 x the double's eps) over the old floors (R2 fix D: the fuzz profile's 1.1e-9 on such a couple)
    forces = sum(float(np.linalg.norm(c.force)) for c in got)
    moments = sum(float(np.linalg.norm(c.moment)) + float(np.linalg.norm(np.cross(c.point, c.force))) for c in got)
    assert np.allclose(sum(c.force for c in got), f.force, atol=1e-9 + 1e-12 * forces)
    assert np.allclose(sum(c.moment + np.cross(c.point, c.force) for c in got), np.cross(f.point, f.force),
                       atol=1e-6 + 1e-12 * moments)


# --- R2 fix B -------------------------------------------------------------------------------------------------------


@given(st.sampled_from(sorted(CARRIAGES)), st.data())
def test_a_blocks_push_pull_rows_take_the_mean_of_radial_and_reverse(name, data):
    """T2 I2: the radial row, roll and pitch at ½(1 + 0.5, 0.7, 1.0)·k at the soft end, centre and stiff end; lateral
    and yaw at 0.5, 0.7, 1.0."""
    spec = CARRIAGES[name]
    preload = data.draw(st.sampled_from([c for c, _ in spec.rigidity] + ["unbranded"]))
    band = sp.guide(spec, preload)
    k = spec.stiffness("Z0" if preload == "unbranded" else preload).value
    for end, push_pull, lateral in zip(("soft", "centre", "stiff"), (0.75, 0.85, 1.0), (0.5, 0.7, 1.0)):
        got = band.at(end)
        assert math.isclose(got[1], push_pull * k, rel_tol=1e-12) and math.isclose(got[2], lateral * k, rel_tol=1e-12)
    assert math.isclose(band.soft[3] / band.stiff[3], 0.75, rel_tol=1e-12)


@given(st.sampled_from([SFU1204, SFU1605]), st.floats(1.0, 3000.0))
def test_a_nuts_stiff_end_is_its_catalogue_k_at_its_own_c(screw, fa):
    """T2 I1: the catalogue's K is read only at the rating sharing its source (TBI's), never at another maker's C."""
    stiff, soft, _ = sp.nut(screw, fa)
    own = [q.value for q in (screw.ca, screw.ca_alt) if q.source == screw.nut_k.source]
    tbi = 0.8 * screw.nut_k.value * (fa / (0.28 * own[0])) ** (1 / 3)
    kh, ch = sp.HIWIN_NUTS[screw.name]
    hiwin = 0.8 * kh * (fa / (0.28 * ch)) ** (1 / 3)
    assert math.isclose(stiff, max(tbi, hiwin), rel_tol=1e-12) and math.isclose(soft, min(tbi, hiwin), rel_tol=1e-12)


@given(st.sampled_from(sorted(CARRIAGES)), st.data(), st.floats(0.0, 5e3), st.floats(0.0, 5e3))
def test_preload_exceeded_is_a_threshold_at_2_8_p0_per_class(name, data, a, b):
    """T2 I4: past 2.8·P0 of its class's own P0 and never short of it; never for an MGN's Z0 or an unbranded block."""
    spec = CARRIAGES[name]
    preload = data.draw(st.sampled_from([c for c, _ in spec.rigidity] + ["unbranded"]))
    lo, hi = sorted((a, b))
    if sp.preload_exceeded(spec, preload, lo):
        assert sp.preload_exceeded(spec, preload, hi)
    p0, _ = sp.preload_p0(spec, preload)
    assert sp.preload_exceeded(spec, preload, hi) == (p0 > 0 and hi > 2.8 * p0)
    if preload == "unbranded" or (spec.rail.startswith("MGN") and preload == "Z0"):
        assert p0 == 0.0
    if spec.rail.startswith("HG") and preload != "unbranded":
        assert p0 > 0.0  # every HG class states a preload, Z0's slight one too


@given(st.tuples(coords, coords, coords), st.tuples(st.floats(-50, 50), st.floats(-50, 50), st.floats(-50, 50)),
       st.lists(st.tuples(coords, coords, coords), min_size=2, max_size=4, unique=True), st.floats(0.01, 100.0))
def test_split_is_scale_free(point, force, entries, scale):
    """T2 I5: the moment weighed at L/10: the whole layout scaled by s leaves each share's force and scales its moment
    by s (the old 10/L weight changed character with the scale)."""
    from aicad.kernel.loads import split

    pts = [np.array(p, float) for p in entries]
    spread = max(float(np.linalg.norm(p - q)) for p in pts for q in pts)
    if spread < 1.0:
        return
    f = np.array(force, float)
    one = split(np.array(point, float), f, np.zeros(3), pts)
    big = split(np.array(point, float) * scale, f, np.zeros(3), [p * scale for p in pts])
    size = float(np.linalg.norm(f)) or 1.0
    for (f1, m1), (f2, m2) in zip(one, big):
        assert np.allclose(f1, f2, atol=1e-6 * size)
        assert np.allclose(m1 * scale, m2, atol=1e-6 * size * spread * scale)
