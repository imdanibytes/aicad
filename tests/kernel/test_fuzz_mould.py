"""Fuzz the moulding process and layups (the tire example): `mould-draft` on random drafted blocks fires exactly when
the taper is under `[mould] draft`; a segmented mould draws each point beyond its split along a unit direction within
half a segment of the point's own radial; a `Layup` along a random arc puts each layer's edges on the arc's offset
circles and each band's area at its thickness times its mid-line's length; `pitched` turns fill one turn in
proportion. `ci` profile in the suite; `--hypothesis-profile=fuzz` for more."""
import math

from hypothesis import assume, given, settings
from hypothesis import strategies as st

from aicad import Extrude, Layup, Part, Sketch, build, deg, mm, pitched
from aicad.kits.formed import Mould
from aicad.profile import Profile

BAND = 0.05  # deg: cases this near the line are not judged


class Block(Part):
    w, d, h, taper = 40.0, 30.0, 20.0, 2.0

    def build(self):
        self.block = Extrude(Sketch.rect(self.w * mm, self.d * mm), self.h * mm, taper=self.taper * deg)


@settings(deadline=None)
@given(st.floats(10, 80), st.floats(10, 80), st.floats(5, 30), st.floats(0.05, 4), st.floats(0.2, 3))
def test_draft_fires_exactly_under_the_setting(w, d, h, taper, least):
    assume(abs(taper - least) > BAND)
    assume(2 * h * math.tan(math.radians(taper)) < min(w, d) - 2)  # the top stays a face
    part = type("B", (Block,), {"w": w, "d": d, "h": h, "taper": taper})()
    profile = Profile(process="mould", material="tread_compound", sections={"mould": {"draft": least * deg}})
    found = [x for x in build(part, profile).diagnostics if x.code == "mould-draft"]
    assert bool(found) == (taper < least), (taper, least, found)
    if found:
        assert abs(float(found[0].measured.removesuffix("deg")) - taper) < 0.01 * max(1.0, taper)


@given(st.integers(2, 60), st.floats(-180, 180), st.floats(0, 359.9), st.floats(1, 500), st.floats(-50, 50))
def test_a_segment_s_way_out_is_within_half_a_segment_of_the_radial(segments, start, angle, r, z):
    m = Mould.segmented(axis="+z", split=0.5 * mm, segments=segments, start=start * deg)
    a = math.radians(angle)
    radial = (math.cos(a), math.sin(a), 0.0)
    (way,), name = m.piece((r * radial[0], r * radial[1], z), radial)
    assert name == "a tread segment"
    assert math.isclose(math.hypot(*way), 1.0, abs_tol=1e-12) and abs(way[2]) < 1e-12
    off = math.degrees(math.acos(max(-1.0, min(1.0, sum(p * q for p, q in zip(way, radial))))))
    assert off <= 180 / segments + 1e-9


@given(st.floats(20, 400), st.floats(30, 270), st.floats(2, 8), st.lists(st.floats(0.2, 5), min_size=1, max_size=4),
       st.floats(-3, 3), st.floats(0, 0.5), st.booleans())
def test_a_layup_along_an_arc_lies_on_its_offset_circles(radius, sweep, step, thicknesses, start, gap, ccw):
    n = max(3, int(sweep / step) + 1)
    sign = 1 if ccw else -1
    line = [(radius * math.cos(math.radians(sign * sweep * i / (n - 1))) * mm,
             radius * math.sin(math.radians(sign * sweep * i / (n - 1))) * mm) for i in range(n)]
    total = sum(thicknesses) + gap * (len(thicknesses) - 1)
    # thin layers on a gentle bend: every offset within a fifth of the radius (a tighter bend reads its ends' normals
    # less well: a 20mm arc 8mm off, through points 7.5deg apart, put a band's area 0.6% out)
    assume(abs(start) + total <= 0.2 * radius)
    stack = Layup(line, [(f"l{i}", t * mm) for i, t in enumerate(thicknesses)], start=start * mm, gap=gap * mm)
    for layer in stack.layers:
        for d in (layer.lo, layer.hi):
            want = radius - sign * d
            for u, v in stack.offset(d):
                assert abs(math.hypot(u, v) - want) < 2e-3 * radius * (step / 10) ** 2 + 1e-6
        mid = radius - sign * (layer.lo + layer.hi) / 2
        ring = stack.offset(layer.hi) + list(reversed(stack.offset(layer.lo)))
        area = 0.5 * abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(ring, [*ring[1:], ring[0]])))
        # within 0.5%: the ends' normals are read to second order from the spline's points (a 30deg arc of 20mm read
        # through 5 points tilts its ends 0.05deg at 9mm off)
        assert math.isclose(area, layer.thickness * mid * math.radians(sweep), rel_tol=5e-3)


@given(st.text("SML", min_size=1, max_size=80), st.floats(1, 50), st.floats(1, 50), st.floats(1, 50),
       st.floats(-360, 360))
def test_pitched_fills_one_turn_in_proportion(sequence, s, m, l, start):
    sizes = {"S": s, "M": m, "L": l}
    turns = [p.turn.value for p in pitched(sequence, sizes, start=start * deg)]
    total = sum(sizes[k] for k in sequence)
    assert math.isclose(turns[0], start, abs_tol=1e-9)
    for i, key in enumerate(sequence[:-1]):
        assert math.isclose(turns[i + 1] - turns[i], 360 * sizes[key] / total, rel_tol=1e-9, abs_tol=1e-9)
    assert math.isclose(turns[-1] + 360 * sizes[sequence[-1]] / total - start, 360, abs_tol=1e-6)
