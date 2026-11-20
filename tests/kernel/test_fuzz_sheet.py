"""Fuzz sheet metal's unfold (the PC case example): a random base with a flange at a random angle, radius and
thickness lays flat to the hand formula (the base, the leg that holds the flange's outside height, and the bend's
developed length by DIN 6935's K), its area the flat's width times its depth; a flange with a lip on it unrolls both
bends in a chain; the K-factor stays between DIN 6935's 0.325 and the middle. `ci` profile in the suite;
`--hypothesis-profile=fuzz` for more."""
import math

from hypothesis import given, settings
from hypothesis import strategies as st

from aicad import Extrude, Part, Sketch, build, deg, mm
from aicad.kits.sheet import Flange
from aicad.kits.sheet.kernel.sheet_lints import flat_of
from aicad.profile import Profile
from aicad.kits.sheet.sheet_rules import developed, din_k_factor

SHEET = Profile(process="sheet", material="steel")


def _sized(flat, *sides):
    """The flat's size is `sides` (in either order: the flat is laid on its largest face, the base's or the
    flange's)."""
    assert all(math.isclose(a, b, abs_tol=2e-3) for a, b in zip(sorted(flat.size), sorted(sides))), (flat.size, sides)


def _leg(height, t, r, angle):
    a = math.radians(angle)
    return (height - t - r * (1 - math.cos(a))) / math.sin(a)


@settings(deadline=None, max_examples=15)
@given(st.floats(20, 200), st.floats(20, 120), st.floats(0.5, 3), st.floats(1, 4), st.floats(30, 90),
       st.floats(10, 60))
def test_one_flange_lays_flat_to_the_formula(w, d, t, ratio, angle, height):
    r = ratio * t
    leg = _leg(height, t, r, angle)
    if leg < 2 * t:  # too short to be a flange
        return

    class One(Part):
        def build(self):
            self.base = Extrude(Sketch.rect(w * mm, d * mm), t * mm)
            self.f = Flange(self.base.side["+u"], height=height * mm, toward=self.base.end, angle=angle * deg,
                            radius=r * mm)

    flat = flat_of(build(One(), SHEET).built, SHEET)
    k = din_k_factor(r, t)
    want = w + leg + developed(angle, r, t, k)
    [bend] = flat.bends
    assert math.isclose(bend.angle, angle, abs_tol=1e-6) and math.isclose(bend.k, k, rel_tol=1e-9)
    _sized(flat, want, d)
    assert math.isclose(flat.area, want * d, rel_tol=1e-4)
    assert flat.overlap == 0  # the faces' float noise is read as none


@settings(deadline=None, max_examples=10)
@given(st.floats(30, 150), st.floats(0.8, 2), st.floats(15, 50), st.floats(5, 20))
def test_a_flange_and_its_lip_unroll_in_a_chain(w, t, height, lip):
    class Two(Part):
        def build(self):
            self.base = Extrude(Sketch.rect(w * mm, 40 * mm), t * mm)
            self.f = Flange(self.base.side["+u"], height=height * mm, toward=self.base.end)
            self.lip = Flange(self.f.end, lip * mm, toward=self.f.inner)

    flat = flat_of(build(Two(), SHEET).built, SHEET)
    bend = developed(90, t, t, din_k_factor(t, t))  # the default radius is the thickness
    want = w + (height - 2 * t) + lip + 2 * bend
    assert len(flat.bends) == 2
    _sized(flat, want, 40)


@given(st.floats(0.01, 100), st.floats(0.1, 10))
def test_the_k_factor_stays_between_its_bounds(r, t):
    k = din_k_factor(r, t)
    assert 0.325 - 1e-12 <= k <= 0.5 + 1e-12 if r >= t else k <= 0.5
