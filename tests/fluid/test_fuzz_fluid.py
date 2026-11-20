"""Property-based fuzz of the hose valve's pure pieces (`ci` runs a few examples, `--hypothesis-profile=fuzz` many):

- a gland's groove follows its ring and cylinder: its depth is the section less the squeeze, its floor that depth in
  from the sealed cylinder, its fill the fitted section over the groove, the ring's centre line between the floor
  and the cylinder, its cut section as wide as the groove; its friction rises with the pressure;
- a compression spring's force is linear in its length, its stress in its force; its least working length is over
  its solid length; it either never buckles or buckles within its free length;
- every ISO 228-1 size's basic profile is ordered (minor < pitch < major), draws (its foot under its pitch) and is
  symmetric about its pitch line;
- the orifice equation round-trips: the drop of the flow an area passes at a drop is that drop;
- (round two) a face gland's groove follows its ring: its wall at `d`, its width the section's share plus each
  back-up ring, its depth into the part the gland's depth less the gap; an X-ring's groove is narrower than an
  O-ring's on the same section;
- a diaphragm's loop keeps its length and passes through the rim and the plate's edge at any travel within its
  stroke, its effective radius lies between the plate and the clamp, and its area grows as it travels against its
  bulge;
- a line's drop is its elements' sum, rises with the flow, and `flow_at` inverts it;
- a regulator whose stem seals on the seat line does not drift, and the stems `stems_for` names drift by exactly
  the limit;
- a washer's compression by hand is one less its gap over its thickness."""
import math

import pytest
from hypothesis import assume, given
from hypothesis import strategies as st

from aicad import mm, thread
from aicad.kits import fluid, mech
from aicad.kits.fluid.seals import backup_thickness
from aicad.thread.spec import PIPE


@given(st.sampled_from(fluid.SECTIONS), st.floats(4, 120), st.sampled_from(["piston", "rod"]),
       st.sampled_from(["static", "dynamic"]), st.floats(0.08, 0.32), st.floats(0, 0.2), st.floats(0, 20))
def test_a_gland_follows_its_ring(d2, d, side, service, squeeze, gap_share, bar):
    gap = gap_share * d2 / 2
    assume(d > 3 * d2)
    ring = fluid.oring((d - 2 * d2 if side == "piston" else d) * mm, d2 * mm)
    if gap >= d2 * (1 - squeeze):
        return
    g = fluid.Gland(ring, side, d * mm, gap=gap * mm, service=service, squeeze=squeeze)
    assert g.depth.value == pytest.approx(d2 * (1 - squeeze))
    sign = -1 if side == "piston" else 1
    assert g.groove_d.value == pytest.approx(d + sign * 2 * g.depth.value)
    assert g.fill == pytest.approx(math.pi / 4 * g.section_d ** 2 / (g.width.value * g.depth.value))
    lo, hi = sorted((g.groove_d.value / 2, d / 2))
    assert lo - 1e-9 <= g.ring_r.value <= hi + 1e-9 or g.section_d > g.depth.value
    us = g.section(0 * mm).span("v")  # its u extent: the groove's radial span
    vs = g.section(0 * mm).span("u")  # its v extent: the groove's width
    assert vs[1] - vs[0] == pytest.approx(g.width.value)
    assert us[0] == pytest.approx(min(g.groove_d.value / 2, g.part_d.value / 2 + 0.5 * (1 if side == "piston" else -1)))
    if g.squeeze > 0:
        assert g.friction((bar + 1) * fluid.bar).value > g.friction(bar * fluid.bar).value > 0
    else:  # stretched thinner than its gland is deep: it does not touch
        assert g.friction(bar * fluid.bar).value == 0
    assert len(list(g.checks(bar * fluid.bar + 0.01 * fluid.bar))) == 4


@given(st.floats(0.3, 5), st.floats(4.2, 18), st.floats(2, 20), st.floats(1.2, 4), st.floats(0.05, 0.95),
       st.sampled_from(list(mech.spring.WIRES)), st.booleans())
def test_a_spring_is_linear(d, index, active, slack, at, material, guided):
    D = d * index
    solid = (active + 2) * d
    free = solid * slack
    s = mech.CompressionSpring(d * mm, D * mm, active, free * mm, material=material, guided=guided)
    lengths = [solid + (free - solid) * x for x in (at, at / 2)]
    f = [s.force(L * mm).value for L in lengths]
    assert f[1] - f[0] == pytest.approx(s.rate.value * (lengths[0] - lengths[1]))
    assert s.stress(lengths[1] * mm) / s.stress(lengths[0] * mm) == pytest.approx(f[1] / f[0])
    assert s.shortest.value > s.solid.value
    assert s.buckling_deflection == math.inf or 0 < s.buckling_deflection <= free
    assert s.length_at(s.force(lengths[0] * mm)).value == pytest.approx(lengths[0])


@given(st.sampled_from(sorted(PIPE)), st.sampled_from([True, False]))
def test_every_pipe_size_draws(size, external):
    t = thread.pipe(f"G{size}")
    assert t.minor_d < t.pitch_d < t.major_d
    assert t.foot_width() < t.pitch.value and t.min_pitch() < t.pitch.value
    points = t.form(external, process="turn").points
    assert [round(v, 9) for _, v in points] == [round(-v, 9) for _, v in reversed(points)]
    assert t.tap_drill < t.major_d and t.tap_drill > t.minor_d


@given(st.floats(0.5, 500), st.floats(0.01, 2))
def test_the_orifice_round_trips(area, mpa):
    flow = fluid.orifice_flow(area * mm * mm, mpa * fluid.bar * 10)
    assert fluid.orifice_drop(flow, area * mm * mm).value == pytest.approx(mpa)


@given(st.sampled_from([s for s in fluid.SECTIONS if s >= 1.5]), st.floats(20, 120), st.booleans(),
       st.sampled_from([0, 1, 2]), st.sampled_from(["+z", "-z"]))
def test_a_face_gland_follows_its_ring(d2, d, internal, backups, opens):
    pressure = "internal" if internal else "external"
    ring = fluid.oring((d - 2 * d2 if internal else d) * mm, d2 * mm)
    assume(d > 2 * (1.4 * d2 + backups * backup_thickness(d2)) + 2)  # the groove fits inside its wall
    g = fluid.Gland(ring, "face", d * mm, pressure=pressure, opens=opens, backups=backups)
    wall = g.groove_od if internal else g.groove_id
    assert wall.value == pytest.approx(d)
    assert g.width.value >= 1.4 * d2 + backups * backup_thickness(d2) - 1e-9
    assert g.width.value < 1.4 * d2 + backups * backup_thickness(d2) + 0.05 + 1e-9
    assert g.groove_depth.value == pytest.approx(g.depth.value - g.gap.value)
    vs = g.section(0 * mm).span("u")  # its v extent (as test_a_gland_follows_its_ring reads it)
    assert vs[1] - vs[0] == pytest.approx(g.groove_depth.value + 0.5)
    if d2 in fluid.X_SECTIONS:
        x = fluid.Gland(fluid.xring(ring.d1, d2 * mm), "face", d * mm, pressure=pressure, backups=backups)
        assert x.width < g.width


@given(st.floats(20, 120), st.floats(0.2, 0.8), st.floats(0.1, 0.5), st.floats(-0.95, 0.95),
       st.sampled_from(["-z", "+z"]))
def test_a_diaphragm_keeps_its_length(D, plate_share, depth_share, travel_share, bulge):
    d = D * plate_share
    w = (D - d) / 2
    spec = fluid.diaphragm(D * mm, d * mm, min(0.5, w / 5) * mm, depth=depth_share * w * mm, bulge=bulge)
    x = travel_share * spec.stroke.value
    arc = spec.arc(x)
    assume(not arc.taut)
    pts = arc.points(600)
    assert pts[0] == pytest.approx((D / 2, 0), abs=1e-6) and pts[-1] == pytest.approx((d / 2, x), abs=1e-6)
    assert sum(math.dist(a, b) for a, b in zip(pts, pts[1:])) == pytest.approx(spec.length, rel=1e-3)
    r = spec.effective_radius(x)
    if spec.rolling(x):  # its square point on the arc: the centre lies over the annulus
        assert d / 2 - 1e-9 <= r <= D / 2 + 1e-9
    sign = 1 if bulge == "-z" else -1
    a0, a1 = spec.effective_area(x - 0.01), spec.effective_area(x + 0.01)
    if spec.rolling(x - 0.01) and spec.rolling(x + 0.01):
        assert (a1.value - a0.value) * sign >= -1e-9


@given(st.lists(st.tuples(st.sampled_from(["pipe", "holes", "orifice", "fitting"]), st.floats(2, 30),
                          st.floats(1, 500), st.integers(1, 8), st.floats(0, 3)), min_size=1, max_size=5),
       st.floats(0.5, 60))
def test_a_lines_drop_is_its_elements_sum(parts, lpm):
    elements = []
    for kind, d, length, n, k in parts:
        elements.append({"pipe": lambda: fluid.pipe(d * mm, length * mm),
                         "holes": lambda: fluid.holes(n, d * mm, length * mm),
                         "orifice": lambda: fluid.orifice(d * mm),
                         "fitting": lambda: fluid.fitting(k, d * mm)}[kind]())
    line = fluid.Line(*elements)
    q = lpm * fluid.lpm
    total = line.drop(q).value
    assert total == pytest.approx(sum(e.drop(q.value)[0] for e in elements))
    assert line.drop(q * 1.5).value >= total
    if total > 1e-9:
        assert line.flow_at(total * fluid.bar * 10).value == pytest.approx(q.value, rel=1e-5)


@given(st.floats(6, 20), st.floats(0.005, 0.05), st.floats(0.2, 0.8))
def test_a_regulator_balances_on_its_seat_line(seat, drift, span):
    spring = mech.CompressionSpring(1.9 * mm, 17 * mm, 6, 46 * mm)
    head = fluid.Gland(fluid.oring(25 * mm, 1.5 * mm), "piston", 28 * mm)

    def r(stem):
        return fluid.regulator(head, seat_d=seat * mm, stem_d=stem * mm, spring=spring, shut=24 * mm)

    assert r(seat).drift_rate == 0
    for stem in r(seat).stems_for(drift, span):
        if stem > 0:
            moved = r(stem).set_point((0.3 + span) * 10 * fluid.bar).value - r(stem).set_point(3 * fluid.bar).value
            assert abs(moved) == pytest.approx(drift, rel=1e-6)


@given(st.floats(10, 60), st.floats(0.2, 0.8), st.floats(0.5, 4), st.floats(0, 1.2))
def test_a_washers_compression(od, id_share, t, gap_share):
    w = fluid.washer(od * mm, od * id_share * mm, min(t, od * (1 - id_share) / 2 * 0.9) * mm)
    gap = w.t.value * gap_share
    [c, _] = w.checks(gap * mm, 5 * fluid.bar)
    assert c.measured == f"{1 - gap / w.t.value:.0%}"
