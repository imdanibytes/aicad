"""Fuzz wrench flats (spec 2026-10-28 hardware-fits §4): for a random round, a random standard width across flats under
it, two or six flats, a random turn and a random band along the axis, every flat lies its width across apart from its
opposite (half of it from the axis, square to the radius at its turn), the volume the flats take off is the analytic
one (each flat's circular segment, or the circle less the hexagon), and its shoulders stand at the band's ends; a
width across flats not under the diameter is refused, naming sizes under it. `ci` profile in the suite;
`--hypothesis-profile=fuzz` for more."""
import math

import numpy as np
from hypothesis import assume, given
from hypothesis import strategies as st

from aicad import Cylinder, Part, WrenchFlats, build, deg, mm
from aicad.core.flats import LEAST_FLAT, SIZES, WrenchFlats as Flats
from aicad.kernel.faces import centroid, plane_normal, volume
from aicad.kernel.flats import flat_width

from .test_flats import removed


def _round(d, h, af, length, flats, angle, z0):
    class Round(Part):
        process = "turn"
        material = "brass"

        def build(self):
            self.round = Cylinder(d / 2 * mm, h * mm)
            self.flats = WrenchFlats(af * mm, length * mm, flats=flats, angle=angle * deg).at(0 * mm, 0 * mm,
                                                                                             z0 * mm)

    return Round()


def _faces(r, role):
    table = r.built.local_body.table.faces
    return [k.face for k, tags in table.items() if any(t.role == role and isinstance(t.feature, Flats) for t in tags)]


@given(d=st.floats(8, 90), af_i=st.integers(0, len(SIZES) - 1), flats=st.sampled_from([2, 6]),
       angle=st.floats(-180, 180), length=st.floats(3, 20), z0=st.floats(1, 10))
def test_flats_lie_their_width_across_apart_and_take_their_segments(d, af_i, flats, angle, length, z0):
    af = SIZES[af_i]
    assume(af < d and flat_width(af, flats, d) >= LEAST_FLAT * af + 0.05)
    h = z0 + length + 5  # the band inside the round: a shoulder at each end
    r = build(_round(d, h, af, length, flats, angle, z0), checks=False)
    assert r.ok, [x.message for x in r.diagnostics if x.level == "error"]
    faces = _faces(r, "flat")
    assert len(faces) == flats
    want = sorted((angle + k * 360 / flats) % 360 for k in range(flats))
    got = []
    for f in faces:
        n = np.array(plane_normal(f))
        assert abs(n[2]) < 1e-9
        assert abs(float(np.array(centroid(f)) @ n) - af / 2) < 1e-6
        got.append(math.degrees(math.atan2(n[1], n[0])) % 360)
    for g in got:  # each flat faces one of the turns, within a micro-degree (modulo the wrap at 0/360)
        assert min(abs((g - w + 180) % 360 - 180) for w in want) < 1e-6, (got, want)
    full = math.pi * (d / 2) ** 2 * h
    assert abs(volume(r.built.local_body.shape) - (full - removed(af, flats, d, length))) <= 1e-6 * full
    ends = sorted({round(centroid(f)[2], 6) for f in _faces(r, "shoulder")})
    assert ends == [round(z0, 6), round(z0 + length, 6)]


@given(af_i=st.integers(0, len(SIZES) - 1), flats=st.sampled_from([2, 6]), data=st.data())
def test_flats_not_under_the_diameter_are_refused_with_smaller_sizes(af_i, flats, data):
    af = SIZES[af_i]
    assume(af / 2 < 60 and af >= 8)
    # d drawn in (af / 2, af] within 8..60 (an assume() on a free d threw away most draws: a health-check failure)
    d = data.draw(st.floats(max(8.0, af / 2), min(60.0, af)).filter(lambda v: v <= af < 2 * v))
    r = build(_round(d, 20, af, 10, flats, 0, 0), checks=False)
    (e,) = [x for x in r.diagnostics if x.level == "error"]
    assert e.code == "no-effect" and "is not smaller than the diameter" in e.message
    fix = e.message.split("fix: af=")[1].split("*mm")[0]
    assert all(float(s) < d for s in fix.split(" or ")), e.message
