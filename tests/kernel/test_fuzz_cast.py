"""Fuzz the casting process (the vise example): `cast-draft` on random drafted blocks fires exactly when the taper is
under `[cast] draft`; `cast-thin-wall` on a random drafted rib fires exactly when its thinnest section (its top,
written out: the foot's width less 2·h·tan(taper)) is under `[cast] min_wall`; and the fab pack's as-cast body of a
random box machined on its top is the box's volume plus the allowance times the top's area, and its pattern that
scaled by (1 + shrinkage) cubed. `ci` profile in the
suite; `--hypothesis-profile=fuzz` for more."""
import math

from hypothesis import assume, given, settings
from hypothesis import strategies as st

from aicad import Box, Extrude, Part, Sketch, build, deg, mm
from aicad.kernel.faces import volume_props
from aicad.kits.formed.kernel.fab_blanks import blank_of
from aicad.kits.cast.kernel.fab_cast import pattern_of
from aicad.kernel.made import TINY
from aicad.profile import Profile

BAND = 0.05  # deg or mm: cases this near the line are not judged


def cast(draft=1.0, wall=4.0, allowance=3.0):
    return Profile(process="cast", material="grey_iron",
                   sections={"cast": {"draft": draft * deg, "min_wall": wall * mm, "allowance": allowance * mm}})


class Block(Part):
    w, d, h, taper = 40.0, 30.0, 20.0, 2.0

    def build(self):
        self.block = Extrude(Sketch.rect(self.w * mm, self.d * mm), self.h * mm, taper=self.taper * deg)


class Ribbed(Part):
    t, h, taper = 3.0, 15.0, 1.0

    def build(self):
        self.plate = Extrude(Sketch.rect(60 * mm, 40 * mm), 10 * mm, taper=2 * deg)
        self.rib = Extrude(Sketch.rect(self.t * mm, 30 * mm).at(0 * mm, 0 * mm, 10 * mm), self.h * mm,
                           taper=self.taper * deg)


class Machined(Part):
    w, d, h = 40.0, 30.0, 20.0

    def build(self):
        self.block = Box(self.w * mm, self.d * mm, self.h * mm)
        self.machined(self.block.top)


def _codes(part, profile, code):
    return [d for d in build(part, profile).diagnostics if d.code == code]


@settings(deadline=None)
@given(st.floats(10, 80), st.floats(10, 80), st.floats(5, 30), st.floats(0.1, 6), st.floats(0.5, 3))
def test_draft_fires_exactly_under_the_setting(w, d, h, taper, least):
    assume(abs(taper - least) > BAND)
    assume(2 * h * math.tan(math.radians(taper)) < min(w, d) - 2)  # the top stays a face
    part = type("B", (Block,), {"w": w, "d": d, "h": h, "taper": taper})()
    found = _codes(part, cast(draft=least), "cast-draft")
    assert bool(found) == (taper < least), (taper, least, found)
    if found:
        assert abs(float(found[0].measured.removesuffix("deg")) - taper) < 0.01 * max(1.0, taper)


@settings(deadline=None)
@given(st.floats(2, 10), st.floats(4, 20), st.floats(0.5, 3), st.floats(2, 8))
def test_thin_wall_fires_exactly_under_the_setting(t, h, taper, wall):
    top = t - 2 * h * math.tan(math.radians(taper))
    assume(top > 0.5)
    # the rays sample the rib's sides 3 x 3 from the foot up: the thinnest read is the top row's, at 5/6 of h
    read = t - 2 * (5 * h / 6) * math.tan(math.radians(taper))
    assume(abs(read - wall) > BAND and abs(t - wall) > BAND)
    part = type("R", (Ribbed,), {"t": t, "h": h, "taper": taper})()
    found = _codes(part, cast(wall=wall), "cast-thin-wall")
    assert bool(found) == (read < wall), (t, h, taper, wall, read, found)
    if found:
        assert abs(float(found[0].measured.removesuffix("mm")) - read) < 0.01 * read + 0.01


@settings(deadline=None)
@given(st.floats(5, 80), st.floats(5, 80), st.floats(5, 40), st.floats(0, 6))
def test_as_cast_grows_the_machined_top_by_the_allowance(w, d, h, allowance):
    profile = cast(allowance=allowance)
    part = type("M", (Machined,), {"w": w, "d": d, "h": h})()
    result = build(part, profile)
    shape, grown, filled, skipped = blank_of(result.built, profile)
    assert (grown, filled, skipped) == ((1 if allowance >= TINY else 0), 0, [])
    expected = w * d * (h + (allowance if allowance >= TINY else 0.0))
    assert abs(volume_props(shape).Mass() - expected) < 1e-6 * expected


@settings(deadline=None)
@given(st.floats(5, 80), st.floats(5, 80), st.floats(5, 40), st.floats(0, 0.05))
def test_the_pattern_is_the_casting_scaled_by_the_shrinkage(w, d, h, shrinkage):
    profile = cast()
    part = type("M", (Machined,), {"w": w, "d": d, "h": h})()
    shape = blank_of(build(part, profile).built, profile)[0]
    cast_v = volume_props(shape).Mass()
    assert abs(volume_props(pattern_of(shape, shrinkage)).Mass() - cast_v * (1 + shrinkage) ** 3) < 1e-6 * cast_v
