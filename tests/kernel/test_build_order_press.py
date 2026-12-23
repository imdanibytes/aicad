"""GitHub #73: a part held pressed into the spring it rests on while another goes on past it. A valve's split collets
sit in its stem's groove, wedged by the retainer's cone, the retainer on the spring: no part comes off alone (the
collets locked round in the cone and along in the groove, the retainer on them and on the spring, the stem under
them). A valve spring compressor holds the retainer down its spring, off the collets' cone, and they come out sideways
(`kernel.press`); then the retainer and the spring lift off, and the stem drops out."""
import math

import pytest

from aicad import (
    Assembly,
    Box,
    Datum,
    Holes,
    Length,
    Part,
    Revolve,
    Sketch,
    build,
    build_order,
    deg,
    mm,
    relate,
)
from aicad.kernel.build_order import orders_of
from aicad.kits import mech

SPRING = mech.CompressionSpring(3.4 * mm, 21.5 * mm, 5.5, 44 * mm, material="music_wire")  # shortest 28.49mm
INSTALLED = 36.0  # pressed 7.49mm at most from here
TOP = 10.0 + INSTALLED + 2.5  # the retainer's and the collets' tops
COLLET_L = 7.0


def _revolved(part, points, angle=360):
    path = Sketch.path(start=(points[0][0] * mm, points[0][1] * mm))
    for r, z in points[1:]:
        path = path.line_to((r * mm, z * mm))
    part.xz = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-y")
    part.body = Revolve(path.close().on(part.xz), angle=angle * deg)


class Plate(Part):
    """A 60 x 60 plate (z 0..10), a Ø6.2 hole for the stem through it; `pocket` > 0: a wall round the spring, that
    far out from the stem's axis (a head's spring pocket), up past the collets."""

    pocket: Length = 0 * mm

    def build(self):
        self.body = Box(60 * mm, 60 * mm, 10 * mm)
        self.hole_at = Datum.frame(at=(0 * mm, 0 * mm, 10 * mm), normal="+z")
        self.hole = Holes(6.2 * mm).through(self.hole_at)
        self.port("seat", self.hole_at)
        if self.pocket.value > 0:
            r = self.pocket.value
            wall = Sketch.path(start=(r * mm, 9 * mm))
            for p in ((r + 3, 9), (r + 3, TOP + 4), (r, TOP + 4)):
                wall = wall.line_to((p[0] * mm, p[1] * mm))
            self.xz = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-y")
            self.wall = Revolve(wall.close().on(self.xz), angle=360 * deg)


class Stem(Part):
    """A Ø5.5 stem from a Ø20 head under the plate (z -15..-10) up to z 60, its groove (Ø4.5) under the collets."""

    drop: Length = 0 * mm  # its groove lower by this
    groove: Length = COLLET_L * mm  # the groove's length, the collets'

    def build(self):
        g0, g1 = TOP - self.groove.value - self.drop.value, TOP - self.drop.value
        _revolved(self, [(0, -15), (10, -15), (10, -10), (2.75, -10), (2.75, g0), (2.25, g0), (2.25, g1),
                         (2.75, g1), (2.75, 60), (0, 60)])


class Retainer(Part):
    """Its flange (Ø24, 2.5 thick) on the spring's top, a boss (Ø17) inside the coils, a cone bore (Ø8.6 to Ø7)."""

    def build(self):
        _revolved(self, [(4.3, TOP), (12, TOP), (12, TOP - 2.5), (8.5, TOP - 2.5), (8.5, TOP - 7), (3.5, TOP - 7)])
        self.under = Datum.frame(at=(0 * mm, 0 * mm, (10 + INSTALLED) * mm), normal="-z")
        self.port("seat", self.under)


class Collet(Part):
    """Half a split cone, in the stem's groove (Ø4.5) inside the retainer's cone (Ø8.6 to Ø7 over 7mm)."""

    length: Length = COLLET_L * mm

    def build(self):
        n = self.length.value
        _revolved(self, [(2.25, TOP), (4.3, TOP), (4.3 - 0.8 * n / 7, TOP - n), (2.25, TOP - n)], angle=180)


class Spring(mech.CoilSpring):
    material = "steel"
    spec: mech.CompressionSpring = SPRING


class Valve(Assembly):
    drop = 0.0  # mm the spring is drawn shorter than installed, the retainer and the collets lower by as much
    collet = COLLET_L  # mm: the collets' length
    tilt = 0.0  # deg: the whole set turned about x by this, as a head's valves lean
    pocket = 0.0  # mm: a wall round the spring this far out from the stem's axis (`Plate.pocket`), 0 for none

    def _at(self, part, z, turn=0.0):
        """`part` `z` up the set's axis, turned `turn` about it."""
        s, c = math.sin(math.radians(self.tilt)), math.cos(math.radians(self.tilt))
        return part.at(0 * mm, -z * s * mm, z * c * mm, turn=turn * deg, axis=(0.0, -s, c))

    def build(self):
        self.plate = self._at(Plate(pocket=self.pocket * mm), 0.0)
        self.stem = self._at(Stem(drop=self.drop * mm, groove=self.collet * mm), 0.0)
        self.retainer = self._at(Retainer(), -self.drop)
        self.spring = self._spring()
        self.collets = [self._at(Collet(length=self.collet * mm), -self.drop, t) for t in (0, 180)]

    def _spring(self):
        return self._at(Spring(length=(INSTALLED - self.drop) * mm), 10.0)

    def checks(self):
        yield build_order(self)


class RelatedValve(Valve):
    """The set with each collet related to its stem (W1, #76.1): it rests on it, settled in along the radius, so it
    lifts off outwards, whatever its length."""

    def build(self):
        super().build()
        s, c = math.sin(math.radians(self.tilt)), math.cos(math.radians(self.tilt))
        for collet, side in zip(self.collets, (1.0, -1.0)):  # collets[0] on the set's +y side, collets[1] on its -y
            relate(collet, self.stem, "rests", along=(0.0, -side * c, -side * s))


class SprungValve(Valve):
    """The set with its spring a member drawn between the plate and the retainer, as the engine's valves are (#20)."""

    def _spring(self):
        return mech.SpringBetween(SPRING, self.plate.seat, self.retainer.seat)


def _order(cls):
    r = build(cls(), level="heavy")
    [c] = [c for c in r.checks if c.name.startswith("build_order") and c.path == r.built.part.path]
    return r, c


@pytest.mark.parametrize("valve", [Valve, SprungValve])
def test_the_collets_go_in_with_the_retainer_held_down_its_spring(valve):
    r, c = _order(valve)
    assert c.passed, c.message
    [plan] = [p for p in orders_of(r) if p.node == r.built.part.path]
    steps = [s.part for s in plan.steps]
    # the stem up through the plate and the spring over it, the retainer down on the spring, then the collets in
    assert max(steps.index("stem"), steps.index("spring")) < steps.index("retainer") == 3, steps
    assert {steps.index("collets[0]"), steps.index("collets[1]")} == {4, 5}, steps
    press = [s for s in plan.steps if s.part.startswith("collets")]
    for s in press:
        note = next(n for n in s.notes if n.startswith("press retainer"))
        assert "into spring with a spring compressor first" in note, note
        assert f"once {s.part} is in" in note, note
    held = float(press[0].notes[0].split()[2].removesuffix("mm"))
    assert 7.0 < held <= 44.0 - INSTALLED, held  # past the collets' length, to the spring's shortest working length
    assert plan.verified


def test_a_spring_at_its_shortest_presses_no_further_and_frees_nothing():
    """The same set drawn with the spring at its shortest working length, the stem's groove where the collets then
    sit: it squeezes no further (it is at its `shortest`), so the collets stay locked and no order is found."""

    class Tight(Valve):
        drop = INSTALLED - float(SPRING.shortest.value)

    r, c = _order(Tight)
    assert not c.passed and c.code == "no-build-order", c.message
    assert "collets[0]: no straight way out" in c.message, c.message
    assert not [x for x in r.diagnostics if x.code == "parts-overlap"], r.diagnostics


def test_a_leaning_valve_s_collets_come_out_away_from_its_stem():
    """The same set leant 20deg, as a head's valves are: with one collet out, the other is held round the stem's
    groove on one side only, so it comes out straight away from the stem's axis through its own middle, a way no
    face or axis of the set reads."""

    class Leaning(Valve):
        tilt = 20.0

    r, c = _order(Leaning)
    assert c.passed, c.message
    [plan] = [p for p in orders_of(r) if p.node == r.built.part.path]
    steps = [s.part for s in plan.steps]
    assert {steps.index("collets[0]"), steps.index("collets[1]")} == {4, 5}, steps
    assert plan.verified


def test_collets_in_a_spring_pocket_come_out_sideways_then_up():
    """The leaning set in a pocket round its spring (a head's): a collet pressed free goes out from the stem only as
    far as the pocket's wall, then up the pocket (two legs, with the retainer held down)."""

    class Pocketed(Valve):
        tilt = 20.0
        pocket = 13.0  # just round the spring (Ø24.9): a collet's straight way out meets it

    r, c = _order(Pocketed)
    assert c.passed, c.message
    assert not [x for x in r.diagnostics if x.code == "parts-overlap"], r.diagnostics
    [plan] = [p for p in orders_of(r) if p.node == r.built.part.path]
    press = [s for s in plan.steps if s.part.startswith("collets")]
    assert len(press) == 2, [s.part for s in plan.steps]
    for s in press:
        assert any(n.startswith("press retainer") for n in s.notes), s.notes
        assert "in two moves" in s.how, s.how
    assert plan.verified
