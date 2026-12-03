"""Fuzz `parts-overlap`'s thread zone (W1, relations spec §5.1, `kernel.overlaps`): a screw found in its tapped hole
with a small nub on its shank, out from its axis to a random radius at a random depth and side: a nub wholly inside
the zone (the major diameter's half plus `BAND`) never warns, one reaching 0.15mm past it always does, naming the
nub. `ci` profile in the suite; `--hypothesis-profile=fuzz` for more."""
from hypothesis import given, settings
from hypothesis import strategies as st

from aicad import Assembly, Box, Holes, Part, build, hole, mm, thread, xyz
from aicad.core.units import Length
from aicad.kernel.overlaps import BAND
from aicad.parts.fastener_parts import Screw
from aicad.profile import Profile

M6 = thread.metric("M6")
ZONE = 3.0 + BAND  # mm: the M6 thread zone's radius
WIDE = 0.4  # mm: the nub's width across its radius


class Block(Part):
    process = "none"
    material = "steel"

    def build(self):
        self.body = Box(40 * mm, 20 * mm, 12 * mm)
        self.taps = Holes(hole.tapped(M6), 10 * mm, at=[xyz(x=0 * mm, y=0 * mm)]).through(self.body.top)


class NubScrew(Screw):
    """An M6 socket screw with a WIDE x 1mm nub from 1mm off its axis out to `reach`, `at_z` under its head, on its
    +x (`side` 1) or -x (`side` -1, `LeftNubScrew`)."""

    reach: Length = 2 * mm
    at_z: Length = 5 * mm
    side = 1.0

    def build(self):
        super().build()
        r = self.reach.value
        self.nub = Box((r - 1) * mm, WIDE * mm, 1 * mm).at(self.side * (r + 1) / 2 * mm, 0 * mm, self.at_z)


class LeftNubScrew(NubScrew):
    side = -1.0


SIDES = {1.0: NubScrew, -1.0: LeftNubScrew}


def _warnings(reach: float, at: float, side: float) -> list:
    class Screwed(Assembly):
        def build(self):
            self.block = Block()
            self.screw = SIDES[side]("ISO 4762 M6", 10 * mm, reach=reach * mm, at_z=at * mm).at(
                0 * mm, 0 * mm, 12 * mm, axis="-z")

    return [d for d in build(Screwed(), profile=Profile(process="none")).diagnostics if d.code == "parts-overlap"]


INSIDE = (ZONE ** 2 - (WIDE / 2) ** 2) ** 0.5 - 0.01  # a nub's corner within the zone, with 0.01mm to spare


@settings(deadline=None)
@given(st.floats(1.5, INSIDE), st.floats(0.5, 8.0), st.sampled_from((1.0, -1.0)))
def test_a_nub_inside_the_zone_never_warns(reach, at, side):
    assert _warnings(reach, at, side) == []


@settings(deadline=None)
@given(st.floats(ZONE + 0.15, 9.0), st.floats(0.5, 8.0), st.sampled_from((1.0, -1.0)))
def test_a_nub_past_the_zone_always_warns(reach, at, side):
    [d] = _warnings(reach, at, side)
    assert "past it: screwed.screw.nub" in d.message, d.message
