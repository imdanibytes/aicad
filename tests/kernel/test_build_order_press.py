"""GitHub #73: a part held pressed into the spring it rests on while another goes on past it. A valve's split collets
sit in its stem's groove, wedged by the retainer's cone, the retainer on the spring: no part comes off alone (the
collets locked round in the cone and along in the groove, the retainer on them and on the spring, the stem under
them). A valve spring compressor holds the retainer down its spring, off the collets' cone, and they come out sideways
(`states._pressed`); then the retainer and the spring lift off, and the stem drops out."""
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
    """A 60 x 60 plate (z 0..10), a Ø6.2 hole for the stem through it."""

    def build(self):
        self.body = Box(60 * mm, 60 * mm, 10 * mm)
        self.hole_at = Datum.frame(at=(0 * mm, 0 * mm, 10 * mm), normal="+z")
        self.hole = Holes(6.2 * mm).through(self.hole_at)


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

    def build(self):
        self.plate = Plate()
        self.stem = Stem(drop=self.drop * mm, groove=self.collet * mm)
        self.spring = Spring(length=(INSTALLED - self.drop) * mm).at(0 * mm, 0 * mm, 10 * mm)
        self.retainer = Retainer().at(0 * mm, 0 * mm, -self.drop * mm)
        self.collets = [Collet(length=self.collet * mm).at(0 * mm, 0 * mm, -self.drop * mm, turn=t * deg)
                        for t in (0, 180)]

    def checks(self):
        yield build_order(self)


def _order(cls):
    r = build(cls(), deferred=True)
    [c] = [c for c in r.checks if c.name.startswith("build_order") and c.path == r.built.part.path]
    return r, c


def test_the_collets_go_in_with_the_retainer_held_down_its_spring():
    r, c = _order(Valve)
    assert c.passed, c.message
    [plan] = [p for p in orders_of(r) if p.node == "valve"]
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
    sit: it squeezes no further (`squeeze()` 0), so the collets stay locked and no order is found."""

    class Tight(Valve):
        drop = INSTALLED - float(SPRING.shortest.value)

    r, c = _order(Tight)
    assert not c.passed and c.code == "no-build-order", c.message
    assert "collets[0]: no straight way out" in c.message, c.message
    assert not [x for x in r.diagnostics if x.code == "parts-overlap"], r.diagnostics
