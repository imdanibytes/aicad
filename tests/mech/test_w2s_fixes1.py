"""W2 fix batch 1, from the review of T1-T3 (one motion state): each finding's case.

1. A tied family rooted on a slide carries the riders of its tied swing (a linkage grounded on the swung plate).
2. A tied line's `turning` bound reaches a re-solved cable's arcs at a stop its swing moves, as a swing's own does.
3. A swing or slide made with its own range and no `at=` stands at its range's low end: a tie must build it there.
4. A tied slide is never one axis with an untied slide moving its part (the part would move twice): refused.
5. `to()` of a motion tied to a swing of range=None that nothing ties: the swing's own refusal, not a TypeError.
6. A tied linkage must assemble over the whole range its tie gives it, refused at the tie.
7. The followers of a tied swing are swept with its family (`turns_ok(self, [swing, follower])`).
8. Looking for riders reads no unrelated motion: it may still be tied, and a swing of range=None is passed over."""
import math

import pytest

from aicad import Assembly, Box, Length, Part, build, deg, mm
from aicad.core.graph import ModelError
from aicad.kits import mech
from aicad.kits.mech import GearError, TieError
from tests.mech import tied_rig as T
from tests.mech.test_e1_nested import Bar, Carriage
from tests.mech.test_linkage import FourBar, link
from tests.mech.test_slide import Glide
from tests.mech.test_swing import PenLift
from tests.mech.test_w1_sweep_fixes import Arm, Block


def _turns(rig):
    (sweep,) = build(rig, level="heavy", only=["turns"]).checks
    return sweep


def refused(words, fn, error=TieError):
    with pytest.raises(error) as exc:
        fn()
    assert words in exc.value.message, exc.value.message
    return exc.value


def swing(pen, range=None, **kw):
    return mech.Swing(pen.horn, about=pen.servo.shaft, range=range, rides=[pen.servo], **kw)


class Cube(Part):
    size: Length = 10 * mm
    height: Length = 30 * mm

    def build(self):
        self.body = Box(self.size, self.size, self.height)


# --- 1. riders of a tied swing in a slide-rooted family -------------------------------------------------------------


class SlidTilt(Assembly):
    """`test_e1_nested.Tilted`'s plate and four-bar (grounded on the plate), the plate's swing (range=None) tied to a
    slide of a carriage at 3deg per mm: 0 to 30deg. A wall in the links' layer where the swung coupler and rocker pass
    (at 30deg the rocker's middle stands at (141, 145)), clear of every link as built."""

    wall = True

    def build(self):
        self.plate = Bar().at(0 * mm, 0 * mm, -20 * mm)
        self.crank = link((0, 0), (40, 80), 6)
        self.coupler = link((40, 80), (190, 110), 12)
        self.rocker = link((200, 0), (190, 110), 6)
        self.carriage = Carriage().at(-100 * mm, -100 * mm, -40 * mm)
        if self.wall:
            self.block = Cube().at(141.4 * mm, 145.1 * mm, 0 * mm)
        self.swing = mech.Swing(self.plate, about=self.plate.pivot, range=None)
        self.lk = mech.Linkage(self.plate, [
            mech.LinkPin("a", self.plate, (0, 0), self.crank, (0, 0)),
            mech.LinkPin("c", self.crank, (40, 80), self.coupler, (40, 80)),
            mech.LinkPin("d", self.coupler, (190, 110), self.rocker, (190, 110)),
            mech.LinkPin("b", self.rocker, (200, 0), self.plate, (200, 0))],
            drive="a", range=(-20 * deg, 40 * deg), at=0 * deg, name="crank")
        self.slide = mech.Slide(self.carriage, "+y", (0 * mm, 10 * mm))
        mech.tie(self.swing, to=self.slide, ratio=3.0)

    def checks(self):
        yield mech.turns_ok(self, self.slide)


def test_a_slide_rooted_family_carries_its_swings_riders():
    sweep = _turns(SlidTilt())
    assert not sweep.passed and "block" in sweep.message, sweep.message
    assert "coupler" in sweep.message or "rocker" in sweep.message, sweep.message


def test_its_links_move_with_the_plate():
    rig = SlidTilt().record()
    decl = mech.turns_ok(rig, rig.slide)
    last = dict((id(u), m) for u, m in decl.steps[-1][1])
    assert id(rig.coupler) in last and id(rig.rocker) in last  # carried, not left where built
    clear = _turns(type("Clear", (SlidTilt,), {"wall": False})())
    assert clear.passed, clear.message


# --- 2. a cable on a tied swing's arm --------------------------------------------------------------------------------


class Snag(Assembly):
    """`test_w1_sweep_fixes`'s arm swinging -90 to 60deg with a CF130UL cable from its tip to a still block, and a cube
    slid along +x tied to it (0.1mm per deg, built at 9mm): the line's bound is `turning`."""

    pin = None

    def build(self):
        self.base = Block().at(0 * mm, -250 * mm, 0 * mm)
        self.arm = Arm().at(0 * mm, 0 * mm, 20 * mm)
        self.cube = Cube(height=10 * mm).at(300 * mm, 300 * mm, 0 * mm)
        self.swing = mech.Swing(self.arm, about=self.arm.pivot, range=(-90 * deg, 60 * deg), at=0 * deg)
        self.slide = mech.Slide(self.cube, "+x", (0 * mm, 15 * mm), at=9 * mm)
        mech.tie(self.slide, to=self.swing, ratio=0.1, phase=9 * mm)
        from aicad.parts import Cable

        self.cable = Cable("CF130UL_4G05", ends=(self.arm.tip, self.base.lead))
        if self.pin is not None:
            x, y, z = self.pin
            self.stud = Block(l=0.5 * mm, w=0.5 * mm, h=0.5 * mm).at(x * mm, y * mm, (z - 0.25) * mm)

    def checks(self):
        yield mech.turns_ok(self, self.swing)


def test_a_tied_lines_bound_reaches_its_cables_arcs():
    from aicad.cables.kernel.solve import cable_plan
    from aicad.kernel.measure.sweep import _turning_stroke

    node = build(Snag()).built
    rig = node.part
    decl = mech.turns_ok(rig, rig.swing)
    assert decl.turning is not None and rig.cable in decl.belts
    stroke, _ = _turning_stroke(node, decl, {})
    radius = max(r for r, _ in cable_plan(node, rig.cable).radii)
    tip = 5.0  # the tip's port, 5mm out from the pivot's axis
    assert stroke >= math.radians(150) * (tip + 2 * radius) * (1 - 1e-9)


def test_a_part_in_the_tied_cables_way_is_met():
    """`test_w1_sweep_fixes.SNAGS['cf130-default']`'s pin, on the cable's way between two steps (its control there
    passes the pin 40mm higher): the arm's family sweep meets it as the swing's own did."""
    sweep = _turns(type("Pinned", (Snag,), {"pin": (69.9529213179494, 14.052436828138191, 17.946185895902385)})())
    assert not sweep.passed and "touch or overlap" in sweep.message, sweep.message


# --- 3. a tied motion's own built value ------------------------------------------------------------------------------


def test_a_swing_with_its_own_range_and_no_at_stands_at_its_low_end():
    pens = PenLift().record(), PenLift().record()
    lead = swing(pens[0], range=(0 * deg, 30 * deg))
    refused("the low end of its own range", lambda: mech.tie(swing(pens[1], range=(0 * deg, 90 * deg)), to=lead,
                                                               phase=10 * deg))
    err = refused("make it with range=None", lambda: mech.tie(swing(pens[1], range=(0 * deg, 90 * deg)), to=lead,
                                                              phase=10 * deg))
    assert "give it at=10deg" in err.message
    built = swing(pens[1], range=(0 * deg, 90 * deg), at=10 * deg)
    mech.tie(built, to=lead, phase=10 * deg)
    assert (built.lo, built.hi, built.at) == (10.0, 40.0, 10.0)
    free = swing(pens[1])
    mech.tie(free, to=lead, phase=10 * deg)
    assert free.at == 10.0
    low = swing(pens[1], range=(-5 * deg, 90 * deg))
    mech.tie(low, to=lead, phase=-5 * deg)  # its low end, where the tie builds it
    assert low.at == -5.0


def test_a_slide_with_no_at_stands_at_its_low_end():
    pen = PenLift().record()
    lead = swing(pen, range=(0 * deg, 30 * deg))
    g = Glide().record()
    slide = g.slide()
    err = refused("the low end of its own range", lambda: mech.tie(slide, to=lead, ratio=1, phase=5 * mm))
    assert "change the phase" in err.message and slide.tie is None
    at = mech.Slide(g.carriage, along="+z", range=(0 * mm, 60 * mm), at=5 * mm, carried=[g.bearings, g.nut],
                    rides=[g.rods, g.screw])
    mech.tie(at, to=lead, ratio=1, phase=5 * mm)
    assert at.at == 5.0


# --- 4. a tied slide and an untied slide of one part -----------------------------------------------------------------


def test_a_tied_slide_is_never_one_axis_with_an_untied_one():
    rig = T.SlideOnSwing().record()
    other = mech.Slide(rig.block, "+x", (0 * mm, 20 * mm))
    with pytest.raises(ModelError) as exc:
        mech.turns_ok(rig, [rig.swing, other])
    assert "not of its family" in exc.value.message and "block" in exc.value.message, exc.value.message


# --- 5. to() under an untied swing of range=None ---------------------------------------------------------------------


def test_to_under_an_untied_swing_of_no_range_is_its_refusal():
    pen, g = PenLift().record(), Glide().record()
    top = swing(pen)
    slide = g.slide()
    mech.tie(slide, to=top, ratio=1)
    refused("has range=None, which is for a swing tied", lambda: slide.to(5 * mm), GearError)


# --- 6. a tied linkage over its whole range --------------------------------------------------------------------------


def test_a_tied_linkage_must_assemble_over_its_range():
    four, pen = FourBar().record(), PenLift().record()  # its loops close from 0 to 63.3deg only
    lead = swing(pen, range=(0 * deg, 30 * deg))
    err = refused("does not assemble at", lambda: mech.tie(four.lk, to=lead, ratio=3))  # 0 to 90deg
    assert "do not close" in err.message and four.lk.tie is None
    mech.tie(four.lk, to=lead, ratio=2)  # 0 to 60deg
    assert (four.lk.lo, four.lk.hi) == (0.0, 60.0)


# --- 7. a tied swing's followers -------------------------------------------------------------------------------------


class TiedPen(PenLift):
    """The pen lift, its swing tied to a slid cube far off (0.5mm per deg): `[swing, pen]` is its family's sweep."""

    def build(self):
        super().build()
        self.cube = Cube().at(200 * mm, 200 * mm, 0 * mm)

    def checks(self):
        lift = self.lift()
        mech.tie(mech.Slide(self.cube, "+x", (0 * mm, 15 * mm)), to=lift, ratio=0.5)
        pen = mech.Follower(self.collar, along="+z", rides_on=lift)
        yield mech.turns_ok(self, [lift, pen])


def test_a_tied_swings_follower_is_swept_with_its_family():
    sweep = _turns(TiedPen())
    assert sweep.passed, sweep.message
    assert "collar travels 4.8" in sweep.message and sweep.message.endswith("; with cube at 0.5x + 0mm"), \
        sweep.message


def test_a_tied_swings_follower_meets_a_lid():
    sweep = _turns(type("Lidded", (TiedPen,), {"lid": True})())
    assert not sweep.passed and "collar" in sweep.message and "cap" in sweep.message, sweep.message


def test_a_follower_of_a_swing_outside_the_family_is_refused():
    rig = TiedPen().record()
    root = mech.Slide(rig.cube, "+x", (0 * mm, 15 * mm))
    other = swing(PenLift().record())
    mech.tie(other, to=root, ratio=1)  # a family: the slide and a swing of another pen lift
    pen = mech.Follower(rig.collar, along="+z", rides_on=rig.lift())  # on this horn's swing, untied
    with pytest.raises(ModelError) as exc:
        mech.turns_ok(rig, [other, pen])
    assert "the follower collar rides on horn, which no swing of this tied family turns" in exc.value.message, \
        exc.value.message


# --- 8. riders read nothing else -------------------------------------------------------------------------------------


class Spare(FourBar):
    """The four-bar and two pen lifts beside it, a swing of each kept on the assembly: one with a range, riding on
    nothing of the linkage, one of range=None tied to nothing."""

    def build(self):
        super().build()
        self.pens = [PenLift().at(0 * mm, -200 * mm, 0 * mm), PenLift().at(0 * mm, -300 * mm, 0 * mm)]
        self.later = swing(self.pens[0], range=(0 * deg, 30 * deg))
        self.unranged = swing(self.pens[1])


def test_looking_for_riders_reads_no_other_motion():
    rig = Spare().record()
    mech.turns_ok(rig, rig.lk)  # an untied linkage's sweep looks over the assembly for riders (`carried`)
    follow = swing(PenLift().record())
    mech.tie(follow, to=rig.later, ratio=0.5)  # the unrelated swing was not read
    assert (follow.lo, follow.hi) == (0.0, 15.0)
