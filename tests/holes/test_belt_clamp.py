"""mech.belt_clamp (G2b Task 7, spec §2): a printed tooth clamp for a GT2 belt's end, its ridges left out of the
wall lints; a port on it is a belt's end, the belt leaving the slot's end that faces its next wrap on its pitch line."""
import math
import re

import pytest

from aicad import Assembly, Box, Holes, Part, build, mm, xyz
from aicad.hole import HoleError
from aicad.kits.mech import clamp_pitch_offset
from aicad.kits.mech.kernel.belts import solve_belt
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import volume
from aicad.kits import mech
from aicad.kits.mech import Idler, Pulley
from aicad.profile import Profile

R = 20 * 2 / math.pi / 2
FDM = Profile(process="fdm")


def test_the_spec():
    spec = mech.belt_clamp()
    assert (spec.purpose, spec.teeth, spec.clamp_length, spec.depth) == ("belt_clamp", 8, 16 * mm, 6.5 * mm)
    assert spec.segments[0].d == 1.38 * mm and str(spec) == "mech.belt_clamp()"
    resolved = spec.resolve("fdm", FDM)
    assert resolved.segments[0].d == pytest.approx(1.68)  # + [fits] clearance 0.3
    assert clamp_pitch_offset(spec) == pytest.approx(1.004 - 0.69)
    assert mech.belt_clamp(teeth=False).teeth is None and mech.belt_clamp(teeth=False).clamp_length == 16 * mm


@pytest.mark.parametrize("call, words", [
    (lambda: mech.belt_clamp(teeth=2.5), "a whole number of teeth"),
    (lambda: mech.belt_clamp(teeth=8, length=20 * mm), "length= is a plain slot's"),
    (lambda: mech.belt_clamp(along="x"), "along is 'u' or 'v'"),
    (lambda: mech.belt_clamp(teeth_on="+u"), "teeth_on is '+v' or '-v'"),
])
def test_refusals(call, words):
    with pytest.raises(HoleError, match=re.escape(words)):
        call()


class Block(Part):
    """A 40 x 20 x 12 block, a belt clamp slot dropped into its top along x."""

    process = "fdm"
    teeth = 8

    def build(self):
        self.body = Box(40 * mm, 20 * mm, 12 * mm)
        self.slot = Holes(mech.belt_clamp(teeth=self.teeth), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.body.top)
        self.port("clamp", self.slot)


def test_the_slot_takes_the_belt_and_its_ridges_stay():
    """Removed: 16 x 1.68 x 6.5 less eight ridges 1 x 0.75 x 6.5 (FDM); a plain slot removes all of it."""
    toothed = 40 * 20 * 12 - volume(evaluate(Block()).body.shape)
    assert toothed == pytest.approx(16 * 1.68 * 6.5 - 8 * 1.0 * 0.75 * 6.5, abs=1e-3)
    result = build(Block(), FDM)
    assert result.ok and not [d for d in result.diagnostics if d.code == "thin-wall"], [
        d.message for d in result.diagnostics]


class Carriage(Part):
    """Two clamps on the top run (y = R): each slot's ridges on its -v wall (toward the pulleys' centres, where the
    belt's teeth face), so its pitch line lies `clamp_pitch_offset` toward +v of the slot's centre line: the slots sit
    that much below the run."""

    process = "fdm"

    def build(self):
        off = clamp_pitch_offset(mech.belt_clamp()) * mm
        self.block = Box(80 * mm, 12 * mm, 10 * mm).at(150 * mm, R * mm, 3.5 * mm)
        at = [xyz(x=x, y=R * mm - off) for x in (120 * mm, 180 * mm)]
        self.a_slot = Holes(mech.belt_clamp(), at=[at[0]]).through(self.block.top)
        self.b_slot = Holes(mech.belt_clamp(), at=[at[1]]).through(self.block.top)
        self.port("clamp_a", self.a_slot)
        self.port("clamp_b", self.b_slot)


class Axis(Assembly):
    def build(self):
        self.pulley = Pulley(20)
        self.idler = Idler(20).at(300 * mm, 0 * mm, 5.75 * mm)
        self.carriage = Carriage()
        self.belt = mech.Belt([(self.pulley, "ccw"), (self.idler, "ccw")],
                              ends=(self.carriage.clamp_a, self.carriage.clamp_b))

    def checks(self):
        yield from mech.belt_ok(self.belt)


def test_a_clamp_port_is_a_belt_end():
    built = evaluate(Axis())
    solved = solve_belt(built, built.part.belt)
    a, b = solved.ends
    assert a.point == pytest.approx((112.0, R), abs=1e-6) and b.point == pytest.approx((188.0, R), abs=1e-6)
    assert (a.engagement, b.engagement) == (16.0, 16.0)
    assert solved.length == pytest.approx(112 + 300 + 112 + 40, abs=1e-6) and solved.purchase == 596.0
    result = build(Axis(), FDM)
    clamps = next(c for c in result.checks if c.name.endswith(": clamps"))
    assert clamps.status == "pass" and "8 teeth" in clamps.message, clamps.message


def test_the_wall_lint_and_min_wall_leave_the_ridges_out():
    """A ridge is 1mm wide, under a 1.2mm min_wall: it is sized to the belt's teeth, not a wall."""
    from aicad import min_wall

    class Checked(Block):
        def checks(self):
            yield min_wall()

    result = build(Checked(), Profile(process="fdm", sections={"fdm": {"min_wall": 1.2 * mm}}))
    check = next(c for c in result.checks if c.name == "min_wall")
    assert check.status == "pass", check.message
    assert not [d for d in result.diagnostics if d.code == "thin-wall"], [d.message for d in result.diagnostics]


def test_a_clamps_faces_are_addressed():
    """Round 2: a clamp's faces are roles of its Holes, derived (no nominal frame): `clamp` its walls, `teeth` its
    ridges (eight, three faces each, on the -v wall: 0.75mm into the 1.68mm slot), `bottom` and `start`."""
    from aicad.kernel.faces import bounds
    from aicad.kernel.ops import DERIVED_ROLES

    assert {"clamp", "teeth"} <= DERIVED_ROLES["holes"]
    block = Block()
    built = evaluate(block)
    teeth, walls = built.faces(block.slot.teeth), built.faces(block.slot.clamp)
    assert len(teeth.keys) == 24 and walls.keys and built.faces(block.slot.bottom).keys
    boxes = [bounds(k.face) for k in teeth.keys]
    assert (round(min(b[1] for b in boxes), 3), round(max(b[4] for b in boxes), 3)) == (-0.84, -0.09)
    assert block.slot.role_names() == ["bottom", "start", "clamp", "teeth"]
    plain = type("Plain", (Block,), {"teeth": False})()
    assert "teeth" not in plain.record().slot.role_names()


@pytest.mark.parametrize("along, teeth_on, axis, span", [("u", "+v", 1, (0.09, 0.84)), ("v", "+u", 0, (0.09, 0.84)),
                                                         ("v", "-u", 0, (-0.84, -0.09))])
def test_the_ridges_stand_on_the_named_wall(along, teeth_on, axis, span):
    """Fix round 1 (M8): the mirrored branches, the ridges on the wall `teeth_on` names, along u or v."""
    from aicad.kernel.faces import bounds

    class Turned(Block):
        def build(self):
            self.body = Box(40 * mm, 40 * mm, 12 * mm)
            self.slot = Holes(mech.belt_clamp(along=along, teeth_on=teeth_on), at=[xyz(x=0 * mm, y=0 * mm)]) \
                .through(self.body.top)

    block = Turned()
    boxes = [bounds(k.face) for k in evaluate(block).faces(block.slot.teeth).keys]
    assert (round(min(b[axis] for b in boxes), 3), round(max(b[axis + 3] for b in boxes), 3)) == span
    assert (round(min(b[1 - axis] for b in boxes), 3), round(max(b[4 - axis] for b in boxes), 3)) == (-7.5, 7.5)


def test_a_clamps_exits_lie_away_from_its_ridges():
    """The belt's pitch line `clamp_pitch_offset` from the slot's centre line, away from the ridged wall: toward -v for
    ridges on +v; at the slot's two ends, its mid-plane 3.5mm under the face (M8: the exits read the tool's axes)."""
    from aicad.kits.mech.kernel.belts import end_exits

    class Ridged(Block):
        def build(self):
            self.body = Box(40 * mm, 20 * mm, 12 * mm)
            self.slot = Holes(mech.belt_clamp(teeth_on="+v"), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.body.top)
            self.port("clamp", self.slot)

    class Holder(Assembly):
        def build(self):
            self.block = Ridged()

    holder = Holder()
    built = evaluate(holder)
    off = clamp_pitch_offset(mech.belt_clamp())
    face = built.children["block"].body  # its top face's height: the box's bounds
    from aicad.kernel.faces import bounds

    top = bounds(face.shape)[5]
    exits = sorted(end_exits(built, holder.block.clamp))
    assert [tuple(round(c, 6) for c in p) for p, _, _ in exits] == [(-8.0, round(-off, 6), round(top - 3.5, 6)),
                                                                     (8.0, round(-off, 6), round(top - 3.5, 6))]
    assert [tuple(round(c, 6) for c in d) for _, d, _ in exits] == [(-1.0, 0.0, 0.0), (1.0, 0.0, 0.0)]
