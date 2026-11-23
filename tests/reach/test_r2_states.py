"""R2 spec §7: `reach(..., without=)` is ordered and verified. Each part taken off has its own fastening screws
reached with the earlier ones off, and sweeps straight out (along `out=`, else its screws' axes, its contacts' normals
and the six axes) its own extent plus 5mm clear of what remains; the parts held to it only by joint() come off with it.
No straight way out fails `no-straight-escape`. A failing reach offers the parts in the way taken off first, once that
state passes (depth 3).

The bench: a base plate with two posts, a bracket screwed to the base's middle (the target screw), a lid screwed to the
posts' tops over it (its two M3 into the posts' taps), a knob jointed onto the lid; a shelf over the lid's screws; a
cage round the lid with a bar over it."""
import pytest

from aicad import M3, Assembly, Box, Datum, Holes, Part, Pose, build, hole, joint, mm, reach, xyz
from aicad.core.graph import ModelError
from tests.helpers import swept_in_full

build = swept_in_full(build)  # check levels: these tests mean the whole approach


class Base(Part):
    """A 120 x 60 x 10 plate (its top at z 0) with two 10 x 10 x 20 posts at x ±30, an M3 tap 8mm deep down each
    post's top (z 20), and one at the plate's middle for the bracket."""

    def build(self):
        self.plate = Box(120 * mm, 60 * mm, 10 * mm).at(0 * mm, 0 * mm, -10 * mm)
        self.posts = Box(10 * mm, 10 * mm, 20 * mm).at_each([Pose(-30 * mm, 0 * mm, 0 * mm),
                                                              Pose(30 * mm, 0 * mm, 0 * mm)])
        self.deck = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+z")
        self.post_top = Datum.frame(at=(0 * mm, 0 * mm, 20 * mm), normal="+z")
        self.post_taps = Holes(hole.tapped(M3), 8 * mm, at=[xyz(x=-30 * mm, y=0 * mm), xyz(x=30 * mm, y=0 * mm)]
                               ).through(self.post_top)
        self.tap = Holes(hole.tapped(M3), 8 * mm, at=[xyz(x=0 * mm, y=0 * mm)]).through(self.deck)


class Bracket(Part):
    """20 x 20 x 5 on the base's middle, an M3 through it into the base's tap: the screw every test reaches."""

    def build(self):
        self.body = Box(20 * mm, 20 * mm, 5 * mm)
        self.screw = Holes(hole.clearance(M3), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.body.top)


class Lid(Part):
    """70 x 30 x 3 on the posts' tops (z 20 to 23), two M3 through it into their taps; a seat on its top for a knob."""

    def build(self):
        self.plate = Box(70 * mm, 30 * mm, 3 * mm).at(0 * mm, 0 * mm, 20 * mm)
        self.screws = Holes(hole.clearance(M3), at=[xyz(x=-30 * mm, y=0 * mm), xyz(x=30 * mm, y=0 * mm)]
                            ).through(self.plate.top)
        self.seat_frame = Datum.frame(at=(0 * mm, 0 * mm, 23 * mm), normal="+z")
        self.port("seat", self.seat_frame)


class Knob(Part):
    """10 x 10 x 8, jointed onto the lid by its underside: held by joint() alone."""

    def build(self):
        self.body = Box(10 * mm, 10 * mm, 8 * mm)
        self.foot_frame = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-z")
        self.port("foot", self.foot_frame)


class Shelf(Part):
    """90 x 40 x 3 at z 40, over the lid's screw heads."""

    def build(self):
        self.plate = Box(90 * mm, 40 * mm, 3 * mm).at(0 * mm, 0 * mm, 40 * mm)


class Cage(Part):
    """Walls round the lid at its height (x ±40 to 44; y ±19 to 23, z 18 to 28) and a bar over its middle (z 26 to 28,
    x ±15)."""

    def build(self):
        self.bar = Box(30 * mm, 46 * mm, 2 * mm).at(0 * mm, 0 * mm, 26 * mm)  # first: the sides join the body by it
        self.sides = Box(88 * mm, 4 * mm, 10 * mm).at_each([Pose(0 * mm, y * mm, 18 * mm) for y in (-21, 21)])
        self.ends = Box(4 * mm, 50 * mm, 10 * mm).at_each([Pose(x * mm, 0 * mm, 18 * mm) for x in (-42, 42)])


class Bench(Assembly):
    knob = True
    shelf = False
    cage = False

    def build(self):
        self.base = Base()
        self.bracket = Bracket()
        self.lid = Lid()
        if self.knob:
            self.top = Knob()
            joint(self.lid.seat, self.top.foot)
        if self.shelf:
            self.over = Shelf()
        if self.cage:
            self.walls = Cage()


def _reach(declare, **attrs):
    class A(Bench):
        def checks(self):
            yield declare(self)

    for k, v in attrs.items():
        setattr(A, k, v)
    [c] = [c for c in build(A()).checks if c.name.startswith("reach")]
    return c


def test_the_lid_comes_off_first_its_screws_reached_and_the_knob_with_it():
    c = _reach(lambda a: reach(a.bracket.screw, without=[a.lid]))
    assert c.passed, c.message
    assert "1 screw reachable without lid" in c.message, c.message
    assert "verified: lid off first (its 2 M3 reached; along +z 16mm, clear, top with it (joint() alone))" in \
        c.message, c.message
    assert "straight lines only, rigid parts, no flexing covers" in c.message


def test_a_blocked_fastening_screw_fails_naming_what_to_take_off_first():
    c = _reach(lambda a: reach(a.bracket.screw, without=[a.lid]), shelf=True)
    assert not c.passed and c.code == "tool-blocked", c.message
    assert c.message.startswith("lid cannot come off: its own screw ") and "is blocked by over" in c.message, c.message
    assert "fix: take over off before it (without=[..., self.over, self.lid])" in c.message, c.message


def test_in_order_the_shelf_then_the_lid_passes():
    c = _reach(lambda a: reach(a.bracket.screw, without=[a.over, a.lid]), shelf=True)
    assert c.passed, c.message
    assert "verified: over off first (no screw holds it; along +z" in c.message, c.message
    assert "; then lid off (its 2 M3 reached" in c.message, c.message


class Covered(Assembly):
    """The lid and a shelf over its screws, one sub-assembly: taken off whole, its own shelf stands over its screws."""

    def build(self):
        self.lid = Lid()
        self.over = Shelf()


class Sub(Assembly):
    def build(self):
        self.base = Base()
        self.bracket = Bracket()
        self.cover = Covered()

    def checks(self):
        yield reach(self.bracket.screw, without=[self.cover])


def test_a_part_whose_own_unit_covers_its_screws_names_it():
    [c] = [c for c in build(Sub()).checks if c.name.startswith("reach")]
    assert not c.passed and c.code == "tool-blocked", c.message
    assert "is blocked by cover.over (1 more); fix: cover.over comes off with it: check the state where cover.over stands " \
           "clear (at=any_of([...]) of its positions), or drive the screw before cover.over goes on" in c.message, \
        c.message


def test_a_caged_lid_has_no_straight_way_out():
    c = _reach(lambda a: reach(a.bracket.screw, without=[a.lid]), cage=True, knob=False)
    assert not c.passed and c.code == "no-straight-escape", c.message
    assert c.message.startswith("lid has no straight way out: it comes off +z past walls"), c.message
    # Batch E (review T9 I3): the fix is a state that passes (the cage off first), never a declared out= (a straight
    # direction, swept like any other: "+z" was the first tried)
    assert "fix: reach(..., without=[self.walls, self.lid]) clears it, verified: walls (" in c.message, c.message
    assert "bent path" not in c.message and "declare out=" not in c.message, c.message
    for way in ("+z", "-z", "+x", "-x", "+y", "-y"):
        assert f"{way} past " in c.message, (way, c.message)


def test_a_declared_way_out_that_is_blocked_names_its_blocker():
    c = _reach(lambda a: reach(a.bracket.screw, without=[a.lid], out={a.lid: "-x"}), cage=True, knob=False)
    assert not c.passed and c.code == "no-straight-escape", c.message
    assert c.message.startswith("lid has the way declared out: it comes off -x past walls after "), c.message


def test_a_declared_way_out_that_is_clear_is_taken():
    """The lid slides off the posts along +x (its underside along their tops), the knob with it."""
    c = _reach(lambda a: reach(a.bracket.screw, without=[a.lid], out={a.lid: "+x"}))
    assert c.passed and "along +x 75mm, declared, top with it" in c.message, c.message


def test_a_failing_reach_offers_the_state_that_passes():
    c = _reach(lambda a: reach(a.bracket.screw))
    assert not c.passed and c.code == "tool-blocked", c.message
    assert "; or reach(..., without=[self.lid]) clears it, verified: lid (its 2 M3 reached; along +z, top with it " \
           "(joint() alone)) off first; " in c.message, c.message


def test_the_offer_takes_the_shelf_off_before_the_lid():
    c = _reach(lambda a: reach(a.bracket.screw), shelf=True)
    assert not c.passed and "reach(..., without=[self.over, self.lid]) clears it, verified: over (no screw holds it; " \
                            "along +z), then lid (its 2 M3 reached; along +z, top with it" in c.message, c.message


def test_no_offer_when_no_state_passes():
    """Batch E (review T9 I2, I3): the caged lid's state does pass with the cage off first (pasted in
    `test_r2_states_fixes`), so it is offered; with no state that passes (a hood of the base's own round the lid, the
    base holding the target's tap) nothing is: `test_r2_states_fixes`'s
    `test_no_offer_when_the_lid_is_hooded_by_the_base`."""
    c = _reach(lambda a: reach(a.bracket.screw), cage=True, knob=False)
    assert not c.passed and "; or reach(..., without=[self.walls, self.lid]) clears it, verified: walls (" in \
        c.message, c.message


def test_refusals():
    a = Bench()
    a.record()
    with pytest.raises(ModelError, match="which without= does not leave out") as e:
        reach(a.bracket.screw, without=[a.lid], out={a.base: "+z"})
    assert e.value.code == "bad-check-args"
    with pytest.raises(ModelError, match="a direction is") as e:
        reach(a.bracket.screw, without=[a.lid], out={a.lid: "up"})
    assert e.value.code == "bad-check-args"
    with pytest.raises(ModelError, match="takes {part: direction}"):
        reach(a.bracket.screw, without=[a.lid], out=[a.lid])
    with pytest.raises(ModelError, match="whose own screws it reaches"):  # unchanged (E1)
        reach(a.bracket.screw, without=[a.bracket])
    assert reach(a.bracket.screw, without=[a.lid], out={a.lid: (0, 0, 2)}).out == ((a.lid, (0.0, 0.0, 1.0)),)
