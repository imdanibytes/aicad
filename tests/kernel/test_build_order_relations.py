"""W1 (relations spec §5.4): the build order reads what parts are to each other.

- Joins: a pair with a joined relation (press, thread, bonded, a kit's joined kind) goes on by its kind's verb
  ("pressed into ring").
- GitHub #75: a pair overlapping as it stands blocks a sweep at once, unless a relation's zone explains the overlap
  (a press fit's band) or an allow accepts it; a spring drawn up through its retainer no longer leaves through it.
- GitHub #76.1: a part related to another by `rests` along a way lifts off against it first: a split collet of any
  length comes off its stem radially (`test_build_order_press.RelatedValve`)."""
import pytest

from aicad import Assembly, Box, Datum, Holes, Length, Part, Revolve, Sketch, build, build_order, deg, mm, relate
from aicad.core.graph import ModelError
from aicad.kernel.build_order import orders_of
from tests.kernel.test_build_order_press import RelatedValve, Valve, _order


def _tube(part, r0: float, r1: float, z0: float, z1: float):
    path = Sketch.path(start=(r0 * mm, z0 * mm))
    for r, z in ((r1, z0), (r1, z1), (r0, z1)):
        path = path.line_to((r * mm, z * mm))
    part.xz = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-y")
    part.body = Revolve(path.close().on(part.xz), angle=360 * deg)


class Ring(Part):
    """A 30 x 30 x 10 block (z 0..10) with a Ø10 bore through it."""

    def build(self):
        self.body = Box(30 * mm, 30 * mm, 10 * mm)
        self.top = Datum.frame(at=(0 * mm, 0 * mm, 10 * mm), normal="+z")
        self.bore = Holes(10 * mm).through(self.top)


class Sleeve(Part):
    """A tube Ø10.1 outside (0.05mm into the ring's bore all round), Ø6 inside, from z -5 to 15."""

    outer: Length = 5.05 * mm

    def build(self):
        _tube(self, 3.0, self.outer.value, -5.0, 15.0)


class Pressed(Assembly):
    related = False

    def build(self):
        self.ring = Ring()
        self.sleeve = Sleeve()
        if self.related:
            relate(self.sleeve, self.ring, "press")

    def checks(self):
        yield build_order(self)


class Spring(Part):
    """A spring drawn as a tube (r 7..10, z 10..50) standing on a plate, its top up through its retainer."""

    def build(self):
        _tube(self, 7.0, 10.0, 10.0, 50.0)


class Plate(Part):
    def build(self):
        self.body = Box(40 * mm, 40 * mm, 10 * mm)


class Retainer(Part):
    """A Ø24 disc 2.5mm thick (z 47..49.5): the spring runs up through it."""

    def build(self):
        _tube(self, 0.0, 12.0, 47.0, 49.5)


class Drawn(Assembly):
    allowed = False

    def build(self):
        self.plate = Plate()
        self.spring = Spring()
        self.retainer = Retainer()
        if self.allowed:
            self.allow("parts-overlap", "the spring is drawn at its free length", on=self.spring)

    def checks(self):
        yield build_order(self)


def _check(cls):
    r = build(cls(), level="heavy")
    [c] = [c for c in r.checks if c.name.startswith("build_order") and c.path == r.built.part.path]
    return r, c


def _plan(r):
    [plan] = [p for p in orders_of(r) if p.node == r.built.part.path]
    return plan


def test_a_sleeve_pressed_into_its_ring_unrelated_overlaps_and_blocks():
    """#75: the sleeve 0.05mm into the ring's bore all round, with nothing saying why: each blocks the other at once
    (it was swept out along its axis as though the overlap were not there)."""
    _, c = _check(Pressed)
    assert not c.passed and c.code == "no-build-order", c.message
    assert "after 0.0mm" in c.message, c.message


def test_a_press_relation_explains_the_overlap_and_names_the_step():
    """The same pair related as a press fit: its zone (the bore's band) holds the overlap, so the sleeve comes off
    along its axis, and goes on "pressed into ring"."""
    rig = type("Rig", (Pressed,), {"related": True})
    r, c = _check(rig)
    assert c.passed, c.message
    plan = _plan(r)
    assert [s.part for s in plan.steps] == ["ring", "sleeve"], plan.steps
    sleeve = plan.steps[1]
    assert sleeve.how == "pressed into ring", sleeve.how
    assert sleeve.direction is not None and abs(abs(sleeve.direction[2]) - 1.0) < 1e-9, sleeve.direction
    assert plan.verified


def test_a_press_zone_does_not_explain_an_overlap_past_it():
    """A sleeve 1mm into the bore all round is past what a press fit's band (0.1mm) explains: it still blocks."""
    class Rig(Pressed):
        def build(self):
            self.ring = Ring()
            self.sleeve = Sleeve(outer=6.0 * mm)
            relate(self.sleeve, self.ring, "press")

    _, c = _check(Rig)
    assert not c.passed and c.code == "no-build-order", c.message


def test_a_spring_drawn_through_its_retainer_does_not_leave_through_it():
    """#75 as the engine hit it: the spring's top drawn up through its retainer. Nothing explains the overlap, so the
    spring does not come off up through the retainer, nor the retainer off it."""
    _, c = _check(Drawn)
    assert not c.passed and c.code == "no-build-order", c.message
    assert "past retainer after 0.0mm" in c.message, c.message


def test_an_allow_accepts_the_overlap_as_the_lint_does():
    rig = type("Rig", (Drawn,), {"allowed": True})
    r, c = _check(rig)
    assert c.passed, c.message
    assert _plan(r).verified


@pytest.mark.parametrize("length", [2.0, 3.0, 4.0])
def test_a_short_collet_related_to_its_stem_comes_off_radially(length):
    """#76.1: collets of 2-4mm, whose cones the graph reads as a slide in the retainer, related to the stem by
    `rests` along the radius: each comes off outwards (with the retainer held down its spring), never only along the
    stem."""
    rig = type("Rig", (RelatedValve,), {"collet": length})
    r, c = _order(rig)
    assert c.passed, c.message
    plan = _plan(r)
    steps = [s.part for s in plan.steps]
    assert {steps.index("collets[0]"), steps.index("collets[1]")} == {4, 5}, steps
    for s in plan.steps:
        if s.part.startswith("collets"):
            side = 1.0 if s.part == "collets[0]" else -1.0
            assert s.direction is not None and s.direction[1] * side > 0.99, (s.part, s.direction)
            assert any(n.startswith("press retainer") for n in s.notes), s.notes
    assert plan.verified


def test_along_is_a_rests_relation_s_alone():
    class Bad(Assembly):
        def build(self):
            self.ring = Ring()
            self.sleeve = Sleeve()
            relate(self.sleeve, self.ring, "press", along="-z")

    with pytest.raises(ModelError) as err:
        Bad().record()
    assert err.value.code == "bad-relation" and "takes no along=" in str(err.value), err.value

    class Nowhere(Assembly):
        def build(self):
            self.ring = Ring()
            self.sleeve = Sleeve()
            relate(self.sleeve, self.ring, "rests", along=(0, 0, 0))

    with pytest.raises(ModelError) as err:
        Nowhere().record()
    assert err.value.code == "bad-relation", err.value


def test_along_is_kept_on_the_relation_and_turned_into_the_world():
    from aicad.kernel.related import relations

    class Turned(Assembly):
        def build(self):
            self.ring = Ring()
            self.sleeve = Sleeve()
            relate(self.sleeve, self.ring, "rests", along="-z")

    class Outer(Assembly):
        def build(self):
            self.set = Turned().at(0 * mm, 0 * mm, 0 * mm, axis="+x")

    r = build(Outer(), level="fast")
    assert r.built.children["set"].part.relations[0].along == (0.0, 0.0, -1.0)
    [rel] = [x for x in relations(r.built) if x.kind == "rests"]
    assert rel.along is not None and abs(rel.along[0] + 1.0) < 1e-9, rel.along  # its z turned onto +x: -z is -x


class Glued(Assembly):
    def build(self):
        self.base = Plate()
        self.block = Block().at(0 * mm, 0 * mm, 10 * mm)
        relate(self.block, self.base, "bonded")

    def checks(self):
        yield build_order(self)


class Block(Part):
    def build(self):
        self.body = Box(10 * mm, 10 * mm, 5 * mm)


def test_a_bonded_part_goes_on_glued():
    r, c = _check(Glued)
    assert c.passed, c.message
    plan = _plan(r)
    assert [s.part for s in plan.steps] == ["base", "block"], plan.steps
    assert plan.steps[1].how == "glued to base", plan.steps[1]


def test_a_kit_kind_s_verbs_are_checked():
    from aicad.core.relations import RelationKind
    from aicad.kit.relation_section import _problem

    good = RelationKind("snap-fit", "none", False, True, False, "clipped", ("snapped into", "snapped onto"))
    assert _problem(good) is None
    bad = RelationKind("snap-fit", "none", False, True, False, "clipped", ("snapped into",))
    assert "verbs is how a build order's step says it goes on" in _problem(bad)


class _Tilted(RelatedValve):
    """The related set leant 20deg (a head's), each collet related along `ways` (the set's +y half's first)."""

    tilt = 20.0
    ways = None

    def build(self):
        if self.ways is None:
            return super().build()
        Valve.build(self)  # the plain set, its collets related below
        for collet, way in zip(self.collets, self.ways):
            relate(collet, self.stem, "rests", along=way)


def test_a_leaning_collet_related_along_its_radius_comes_off_along_it_first():
    """The relation's free way is tried first: each collet of the leant set comes off along its own radius (the
    lean's +-y turned 20deg about x), not some other way the sweep finds clear."""
    import math

    r, c = _order(_Tilted)
    assert c.passed, c.message
    s20, c20 = math.sin(math.radians(20.0)), math.cos(math.radians(20.0))
    for s in _plan(r).steps:
        if s.part.startswith("collets"):
            side = 1.0 if s.part == "collets[0]" else -1.0
            want = (0.0, side * c20, side * s20)
            assert s.direction is not None and sum(a * b for a, b in zip(s.direction, want)) > 0.999, \
                (s.part, s.direction)


def test_a_leaning_collet_related_along_a_wrong_axis_falls_back_to_its_radius():
    """A wrong `along` (across x, which the stem's groove blocks) gives a free way that fails; the geometric
    candidates still follow it (the #73 radial way out from the stem through the collet's middle), so an order is
    found."""
    rig = type("Rig", (_Tilted,), {"ways": ("-x", "+x")})
    r, c = _order(rig)
    assert c.passed, c.message
    steps = [s.part for s in _plan(r).steps]
    assert {steps.index("collets[0]"), steps.index("collets[1]")} == {4, 5}, steps
    assert _plan(r).verified


class Bit(Part):
    """A Ø6 bit standing 1mm into the plate's top (z 9..30): a cutter at its lowest, into the spoilboard."""

    def build(self):
        _tube(self, 0.0, 3.0, 9.0, 30.0)


class Plunged(Assembly):
    def build(self):
        self.plate = Plate()
        self.bit = Bit()

    def checks(self):
        yield build_order(self)


def test_a_sweep_that_draws_a_part_out_of_its_overlap_is_not_blocked():
    """#75 at the router's moved pose: the cutter 1mm into the spoilboard. Lifted along +z by the overlap's own depth
    it is clear, so it comes off up; along any other way it still overlaps there and blocks."""
    r, c = _check(Plunged)
    assert c.passed, c.message
    bit = next(s for s in _plan(r).steps if s.part == "bit")
    assert bit.direction is not None and bit.direction[2] > 0.99, bit.direction
