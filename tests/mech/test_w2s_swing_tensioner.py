"""A pivoting tensioner (#58.2, W2 spec §2.6): `mech.Belt(tensioner=)` takes a `mech.Swing`, an eccentric's wheel
turned about its hub's bolt. A closed loop of two 20T GT2 pulleys, the second on an eccentric `E` off its axis toward
the first: its centre distance C(t) = |(100 - E + E cos t, E sin t)|, the loop 2C + 40mm (a 20T's pitch circle is
40mm round). Over -90 to 90deg the two ends stand alike (C 98.02mm), the loop longest at 0 (C 100mm): the take-up
belt_ok reads is the loop's change over the range, 2 x 1.98mm, found by sampling the swing (its ends alone give
none), and not the chord the wheel moves through (2E = 4mm)."""
import math

import pytest

from aicad import Assembly, Box, Datum, Part, build, deg, mm
from aicad.kits import mech
from aicad.kits.mech import BeltError, Pulley

E = 2.0  # mm: the eccentric
CENTRE = 100.0


def loop(t: float) -> float:
    """The loop's pitch length with the eccentric turned `t` deg."""
    r = math.radians(t)
    return 2 * math.hypot(CENTRE - E + E * math.cos(r), E * math.sin(r)) + 40.0


class Pivot(Part):
    """The eccentric's bolt: a block under the belt's plane, its axis (z) `E` from the pulley's toward the other."""

    def build(self):
        self.block = Box(8 * mm, 8 * mm, 4 * mm).at(0 * mm, 0 * mm, -30 * mm)
        self.axis_frame = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+z")
        self.port("axis", self.axis_frame)


class Eccentric(Assembly):
    turn = (-90 * deg, 90 * deg)
    at = 0 * deg

    def build(self):
        self.a = Pulley(20)
        self.b = Pulley(20).at(CENTRE * mm, 0 * mm, 0 * mm)
        self.pivot = Pivot().at((CENTRE - E) * mm, 0 * mm, 0 * mm)
        self.eccentric = mech.Swing(self.b, about=self.pivot.axis, range=self.turn, at=self.at)
        self.belt = mech.Belt([(self.a, "ccw"), (self.b, "ccw")], closed=True, tensioner=self.eccentric)

    def checks(self):
        yield from mech.belt_ok(self.belt)


def _rules(cls) -> dict:
    result = build(cls())
    return {c.name.split(": ")[-1]: c for c in result.checks if c.name.startswith("belt_ok")}


def test_its_take_up_is_the_loops_change_over_the_swing_not_its_chord():
    rules = _rules(Eccentric)
    tensioner = rules["tensioner"]
    given = loop(0) - loop(90)
    assert given == pytest.approx(3.96, abs=0.01)
    assert f"its range takes up {given:.3g}mm of belt" in tensioner.message, tensioner.message
    record = {i.name: i for i in tensioner.inputs}
    assert record["L"].value.value == 240  # bought at the build pose, 0deg: the longest
    length = rules["length"]
    assert length.status == "pass" and "a 240mm stock loop" in length.message, length.message
    assert f"the path {loop(90):.4g} to {loop(0):.4g}mm over its range" in length.message, length.message


def test_a_quarter_turn_takes_up_what_the_geometry_gives():
    """0 to 90deg, built at 90: the same take-up, the loop at its ends now (monotonic over the quarter)."""
    rules = _rules(type("Quarter", (Eccentric,), {"turn": (0 * deg, 90 * deg), "at": 90 * deg}))
    assert f"its range takes up {loop(0) - loop(90):.3g}mm of belt" in rules["tensioner"].message


def test_a_slide_tensioner_still_works():
    class Slid(Eccentric):
        def build(self):
            self.a = Pulley(20)
            self.b = Pulley(20).at(CENTRE * mm, 0 * mm, 0 * mm)
            self.pivot = Pivot().at((CENTRE - E) * mm, 0 * mm, 0 * mm)
            self.belt = mech.Belt([(self.a, "ccw"), (self.b, "ccw")], closed=True,
                                  tensioner=mech.Slide(self.b, "+x", (-4 * mm, 0 * mm), at=0 * mm))

    assert "its range takes up 8mm of belt" in _rules(Slid)["tensioner"].message


@pytest.mark.parametrize("case, message", [
    ("other", "the mech.Swing that turns one about a pivot off its axis"),
    ("unranged", "has range=None .* a tensioner's swing has its own range"),
])
def test_a_swing_tensioner_turns_one_of_its_wraps_over_its_own_range(case, message):
    class Bad(Eccentric):
        def build(self):
            self.a = Pulley(20)
            self.b = Pulley(20).at(CENTRE * mm, 0 * mm, 0 * mm)
            self.pivot = Pivot().at((CENTRE - E) * mm, 0 * mm, 0 * mm)
            moved = self.pivot if case == "other" else self.b
            swing = mech.Swing(moved, about=self.pivot.axis, range=None if case == "unranged" else self.turn,
                               at=None if case == "unranged" else self.at)
            self.belt = mech.Belt([(self.a, "ccw"), (self.b, "ccw")], closed=True, tensioner=swing)

    (d,) = [d for d in build(Bad()).diagnostics if d.level == "error"]
    assert d.code == BeltError.code
    import re

    assert re.search(message, d.message), d.message
