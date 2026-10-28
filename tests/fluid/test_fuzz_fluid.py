"""Property-based fuzz of the hose valve's pure pieces (`ci` runs a few examples, `--hypothesis-profile=fuzz` many):

- a gland's groove follows its ring and cylinder: its depth is the section less the squeeze, its floor that depth in
  from the sealed cylinder, its fill the fitted section over the groove, the ring's centre line between the floor
  and the cylinder, its cut section as wide as the groove; its friction rises with the pressure;
- a compression spring's force is linear in its length, its stress in its force; its least working length is over
  its solid length; it either never buckles or buckles within its free length;
- every ISO 228-1 size's basic profile is ordered (minor < pitch < major), draws (its foot under its pitch) and is
  symmetric about its pitch line;
- the orifice equation round-trips: the drop of the flow an area passes at a drop is that drop."""
import math

import pytest
from hypothesis import assume, given
from hypothesis import strategies as st

from aicad import mm, thread
from aicad.kits import fluid, mech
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
    points = t.form(external, "turn").points
    assert [round(v, 9) for _, v in points] == [round(-v, 9) for _, v in reversed(points)]
    assert t.tap_drill < t.major_d and t.tap_drill > t.minor_d


@given(st.floats(0.5, 500), st.floats(0.01, 2))
def test_the_orifice_round_trips(area, mpa):
    flow = fluid.orifice_flow(area * mm * mm, mpa * fluid.bar * 10)
    assert fluid.orifice_drop(flow, area * mm * mm).value == pytest.approx(mpa)
