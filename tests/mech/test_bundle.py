"""Several cables in one clip, and a chain's slots (W2 spec §5, §6).

- A clip in the via of several cables carries them as a bundle: its D is Glenair's (16.0mm for 9.0 + 7.0mm), each
  cable laid on its axis (H + D/2 on a tie base), the span between two clips they share laid at the bundle's radius
  (the stiffest k·d + D/2: R53) for all of them, swept and cleared as the bundle (D/2 round), and each cable's cut
  carries its lane, (D - d)/2 at each span end at a shared clip.
- A chain's slot (`chain.slot(cable)`) is where that cable leaves a bracket on its slot: the stack line gives each
  one's place, a clip can be placed in line with it, and it is no waypoint.

The rig: a 9mm CF10_4G15C and a 7mm CF10_4X05C from two junctions on an upright down onto a base, through two HT_MB4A
they share, then apart to two terminals."""
import math

import pytest

from aicad import Assembly, Box, Datum, Part, build, mm, xyz
from aicad.kits import mech
from aicad.kits.wiring.kernel.solve import cable_shape, solve_cable
from aicad.kernel.faces import volume
from aicad.kits.wiring import FERRULE_05, FERRULE_15, GX16, JST_VH, Cable, Clip, cables_ok
from aicad.kits.wiring import clip_rules as clr

D = 16.0  # Glenair: 2 x the mean of 9.0 and 7.0
AXIS = 4.7 + D / 2


class Base(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(500 * mm, 300 * mm, 12 * mm).at(0 * mm, 0 * mm, -12 * mm)
        self.t1_frame = Datum.frame(at=(-220 * mm, 30 * mm, 4.5 * mm), normal="+x")
        self.port("t1", self.t1_frame, hardware=FERRULE_15)
        self.t2_frame = Datum.frame(at=(-220 * mm, -30 * mm, 3.5 * mm), normal="+x")
        self.port("t2", self.t2_frame, hardware=FERRULE_05)


class Upright(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(10 * mm, 120 * mm, 200 * mm).at(205 * mm, 0 * mm, 0 * mm)
        # W3 fix batch 7: each end's housing holds its core (cable-fit reads it with no current known): sp's 1.5mm² on a
        # GX16 (its wire range unpublished: not read), z's 0.5mm² on a JST VH (AWG 22 to 16); a JST XH holds neither
        for name, y in (("j1", 15), ("j2", -15)):
            setattr(self, f"{name}_frame", Datum.frame(at=(195 * mm, y * mm, 150 * mm), normal="-x"))
            self.port(name, getattr(self, f"{name}_frame"), hardware=GX16 if name == "j1" else JST_VH)


class Shared(Assembly):
    def build(self):
        self.base = Base()
        self.upright = Upright()
        self.a = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=60 * mm, y=0 * mm), along="x", fix="screw")
        self.b = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=-60 * mm, y=0 * mm), along="x", fix="screw")
        self.sp = Cable("CF10_4G15C", ends=(self.upright.j1, self.base.t1), via=[self.a, self.b])
        self.z = Cable("CF10_4X05C", ends=(self.upright.j2, self.base.t2), via=[self.a, self.b])

    def checks(self):
        yield from cables_ok(self, by=[])


@pytest.fixture(scope="module")
def shared():
    result = build(Shared())
    assert not [d for d in result.diagnostics if d.level == "error"], [d.message for d in result.diagnostics]
    return result


def test_glenairs_bundle():
    """W2 spec §5, §13: 9.0 + 7.0 + 7.0mm make 16.9mm (16.7 by 1.25·√Σd²: the larger taken), 9.0 + 7.0 make 16.0mm."""
    assert clr.bundle_d([9.0, 7.0, 7.0]) == pytest.approx(16.87, abs=0.01)
    assert clr.CLOSED.value * math.sqrt(9 ** 2 + 7 ** 2 + 7 ** 2) == pytest.approx(16.72, abs=0.01)
    assert clr.bundle_d([9.0, 7.0]) == pytest.approx(16.0) and clr.bundle_d([5.5]) == 5.5
    from aicad.kits.wiring import rules as cr

    assert cr.free_radius(5, 9.0, clr.bundle_d([9.0, 7.0, 7.0])) == pytest.approx(53.4, abs=0.05)  # the worked bundle
    assert cr.free_radius(5, 9.0) == pytest.approx(49.5)  # the spindle cable alone


def test_each_cable_is_laid_on_the_bundles_axis(shared):
    """On the axis where it runs on with the others (into a and out of b, the span they share); at its lane where it
    breaks out (sheaths spec §1: side by side across the clip, (D - d)/2 off the axis, at the axis' height)."""
    root = shared.built.part
    for cable in (root.sp, root.z):
        solved = solve_cable(shared.built, cable)
        lane = (D - cable.spec.od.value) / 2
        a, b = solved.held
        for way in (a.way_in, a.way_out, b.way_in, b.way_out):
            assert way.point[2] == pytest.approx(AXIS)
        assert a.way_out.point[1] == pytest.approx(0) and b.way_in.point[1] == pytest.approx(0)
        assert abs(a.way_in.point[1]) == pytest.approx(lane) and abs(b.way_out.point[1]) == pytest.approx(lane)


def test_the_span_they_share_is_laid_and_swept_as_their_bundle(shared):
    """The span between the clips at R53 (5·9 + 8) for both, swept 16mm round; their other spans each its own."""
    root = shared.built.part
    sp, z = (solve_cable(shared.built, c) for c in (root.sp, root.z))
    assert [f.radius for f in sp.free] == pytest.approx([49.5, 53.0, 49.5])
    assert [f.radius for f in z.free] == pytest.approx([38.5, 53.0, 38.5])
    assert sp.free[1].pieces == z.free[1].pieces and sp.free[1].rho == z.free[1].rho == D / 2
    _, tags, pipes = cable_shape(z, free_only=True)
    swept = sum(volume(p) for p in pipes)
    want = sum(math.pi * (D / 2 if f.index == 1 else 3.5) ** 2 * f.length for f in z.free)
    assert swept == pytest.approx(want, rel=1e-6)  # drawn 7mm round, swept as the bundle where they share


def test_each_cut_carries_its_lane(shared):
    """Four span ends at a shared clip (one into a, two between, one out of b): (16 - 9)/2 x 4 = 14mm for the
    spindle's, (16 - 7)/2 x 4 = 18mm for Z's."""
    rules = {c.name: c for c in shared.checks}
    assert all(c.passed for c in rules.values()), {k: c.message for k, c in rules.items() if not c.passed}
    for name, lane in (("sp", 14.0), ("z", 18.0)):
        length = rules[f"cables_ok({name}): length"]
        got = {i.name: i.value for i in length.inputs}
        assert got["lanes"].value == pytest.approx(lane), name
        assert f"+ lanes {lane:g}mm (its place in the bundles it shares a clip in" in length.message, length.message


class Block(Part):
    """A 120mm-tall block: junctions on its top, terminals under its bottom, both at x = -100."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(300 * mm, 120 * mm, 120 * mm).at(0 * mm, 0 * mm, 0 * mm)
        for name, y in (("j1", 15), ("j2", -15)):
            setattr(self, f"{name}_frame", Datum.frame(at=(-100 * mm, y * mm, 125 * mm), normal="+x"))
            self.port(name, getattr(self, f"{name}_frame"), hardware=GX16 if name == "j1" else JST_VH)
        self.t1_frame = Datum.frame(at=(-100 * mm, 15 * mm, -5 * mm), normal="+x")
        self.port("t1", self.t1_frame, hardware=FERRULE_15)
        self.t2_frame = Datum.frame(at=(-100 * mm, -15 * mm, -5 * mm), normal="+x")
        self.port("t2", self.t2_frame, hardware=FERRULE_05)


class UTurn(Assembly):
    """The final review's Important 1: the two cables share a on the block's top and b under it, the span between
    them a U-turn round the block's +x end (π rad at R53)."""

    def build(self):
        self.block = Block()
        self.a = Clip("HT_MB4A", on=self.block, face="+z", at=xyz(x=130 * mm, y=0 * mm), along="x", fix="screw")
        self.b = Clip("HT_MB4A", on=self.block, face="-z", at=xyz(x=130 * mm, y=0 * mm), along="x", fix="screw")
        self.sp = Cable("CF10_4G15C", ends=(self.block.j1, self.block.t1), via=[self.a, self.b])
        self.z = Cable("CF10_4X05C", ends=(self.block.j2, self.block.t2), via=[self.a, self.b])

    def checks(self):
        yield from cables_ok(self, by=[])


def test_a_shared_u_turn_carries_the_outer_lane():
    """The final review's Important 1: on a shared span turning θ, a member on the bundle's outside runs the arcs at
    R + (D - d)/2, (D - d)/2 per radian more than the axis. Z's 7mm cable in the 16mm bundle (δ 4.5mm) on the U-turn
    (π at R53): its outer lane, solved at R57.5 with its ends 4.5mm out, is (π - 2)·4.5 = 5.14mm longer than the axis
    plus the old 2δ, so the cut now carries δ at each of the four shared span ends and δ·π on the U-turn."""
    from aicad.kits.wiring.path import Way, span

    result = build(UTurn())
    assert not [d for d in result.diagnostics if d.level == "error"], [d.message for d in result.diagnostics]
    root = result.built.part
    z = solve_cable(result.built, root.z)
    u = z.free[1]
    assert u.radius == pytest.approx(53.0) and sum(u.span.turns) == pytest.approx(math.pi)
    delta = (D - 7.0) / 2
    out = [tuple(p + delta * (p - c) / math.dist(w.point, arc.centre) for p, c in zip(w.point, arc.centre))
           for w, arc in ((u.way_a, u.pieces[0]), (u.way_b, u.pieces[-1]))]
    outer = span(Way(out[0], u.way_a.direction), Way(out[1], u.way_b.direction), u.radius + delta)
    assert outer.length - (u.length + 2 * delta) == pytest.approx((math.pi - 2) * delta, abs=0.01)  # 5.14mm
    rules = {c.name: c for c in result.checks}
    assert all(c.passed for c in rules.values()), {k: c.message for k, c in rules.items() if not c.passed}
    for name, d in (("sp", 9.0), ("z", 7.0)):
        lanes = {i.name: i.value for i in rules[f"cables_ok({name}): length"].inputs}["lanes"].value
        assert lanes == pytest.approx((D - d) / 2 * (4 + math.pi)), name
    from aicad.kits.wiring.kernel.cable_lengths import span_lanes

    assert span_lanes(root.z, u) == pytest.approx(delta * (2 + math.pi))  # the U-turn's own share
    assert u.length + span_lanes(root.z, u) >= outer.length  # never short: 9.0mm over its outer lane


def test_a_chains_slots_are_read_and_placed_on():
    """W2 spec §6: the stack line gives each cable's slot, offset and where it leaves each bracket; a clip at
    chain.slot("z") lands in line with it on the base's top; a slot in via is refused, naming the fix."""
    from tests.mech.test_cable_rules import Rig

    class Slotted(Rig):
        def build(self):
            super().build()
            self.c = Clip("HT_MB4A", on=self.base, face="+z", at=self.chain.slot("z"), along="x", fix="screw")

    result = build(Slotted())
    assert not [d for d in result.diagnostics if d.level == "error"], [d.message for d in result.diagnostics]
    [stack] = [c for c in result.checks if c.name == "cables_ok(chain): stack"]
    assert "; slots: CF10_4X05C " in stack.message and "leaving chain.fixed at (" in stack.message and \
        'chain.slot("z")' in stack.message, stack.message
    from aicad.kits.wiring.kernel.clip_bodies import slot_way

    root = result.built.part
    way = slot_way(result.built, root.chain.slot("z"))
    clip = result.built.children["c"]
    origin = clip.to_world((0, 0, 0))
    assert origin[0] == pytest.approx(way.point[0]) and origin[1] == pytest.approx(way.point[1])
    assert origin[2] == pytest.approx(0.0)  # projected onto the base's top

    from aicad.kits.wiring import CableError
    from aicad.kits.cnc import DragChain

    chain = DragChain("IGUS_08_30_R48", stroke=300 * mm)
    with pytest.raises(CableError, match=r"a chain's slot: no waypoint \(the chain section already ends there\)"):
        Cable("CF10_4X05C", ends=(chain.slot("z"), chain.slot("z")))
    with pytest.raises(CableError, match=r"a chain's slot: no waypoint \(the chain section already ends there\)"):
        Cable("CF10_4X05C", ends=(root.base.t, root.carriage.j), via=[chain.slot("z")])


def test_a_slot_named_by_two_cables_is_refused_naming_both(monkeypatch):
    """Task 5 review m4: two cables of one name riding one chain (each in its own sub-assembly) leave `slot("z")`
    ambiguous: refused, naming both, never the first taken."""
    from types import SimpleNamespace

    from aicad.parts import PartError
    from aicad.kits.cnc import DragChain
    from aicad.kits.wiring import cable_checks as cable_checks

    riding = (SimpleNamespace(name="z", path="m.left.z"), SimpleNamespace(name="z", path="m.right.z"))
    monkeypatch.setattr(cable_checks, "chain_cables", lambda chain: riding)
    slot = DragChain("IGUS_08_30_R48", stroke=300 * mm).slot("z")
    with pytest.raises(PartError, match=r"2 cables named z ride .*\(m\.left\.z, m\.right\.z\): give the one you "
                                        r"mean a name of its own"):
        slot.resolved()


class Upright3(Upright):
    def build(self):
        super().build()
        self.j3_frame = Datum.frame(at=(195 * mm, -45 * mm, 150 * mm), normal="-x")
        self.port("j3", self.j3_frame, hardware=JST_VH)


class Base3(Base):
    def build(self):
        super().build()
        self.t3_frame = Datum.frame(at=(-220 * mm, -90 * mm, 3.5 * mm), normal="+x")
        self.port("t3", self.t3_frame, hardware=FERRULE_05)


class Joining(Assembly):
    """A third cable joins at b only (Task 7's Y pattern): b carries all three, a only the first two."""

    def build(self):
        self.base = Base3()
        self.upright = Upright3()
        self.a = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=60 * mm, y=0 * mm), along="x", fix="screw")
        self.b = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=-60 * mm, y=0 * mm), along="x", fix="screw")
        self.sp = Cable("CF10_4G15C", ends=(self.upright.j1, self.base.t1), via=[self.a, self.b])
        self.z = Cable("CF10_4X05C", ends=(self.upright.j2, self.base.t2), via=[self.a, self.b])
        self.y = Cable("CF10_4X05C", ends=(self.upright.j3, self.base.t3), via=[self.b])


def test_a_span_is_shared_by_the_cables_through_both_its_clips():
    """Decision 18 (Task 5 review I2): the span between a {sp, z} and b {sp, z, y} is shared by the intersection, sp and
    z: laid at R53 (5·9 + 16/2) and swept 8mm round, their bundle's 16mm, not b's three-cable 16.9mm, nor each its own."""
    result = build(Joining())
    assert not [d for d in result.diagnostics if d.level == "error"], [d.message for d in result.diagnostics]
    root = result.built.part
    sp, z = (solve_cable(result.built, c) for c in (root.sp, root.z))
    assert sp.free[1].radius == pytest.approx(53.0) and sp.free[1].rho == pytest.approx(D / 2)
    assert z.free[1].radius == pytest.approx(53.0) and z.free[1].rho == pytest.approx(D / 2)
    assert clr.bundle_d([9.0, 7.0, 7.0]) > D + 0.5  # b's own bundle, which the span is not


class Carriage(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(120 * mm, 120 * mm, 10 * mm)
        for name, y in (("j1", 15), ("j2", -15)):
            setattr(self, f"{name}_frame", Datum.frame(at=(60 * mm, y * mm, (10 + AXIS) * mm), normal="-x"))
            self.port(name, getattr(self, f"{name}_frame"), hardware=GX16 if name == "j1" else JST_VH)


class MovingShared(Assembly):
    """The two cables from a carriage sliding 40mm either way, 100mm over the base, through a on its top (`clip_x`
    along it) and b on the base: their span between a and b moves (k_moving), shared."""

    clip_x = -50.0

    def build(self):
        self.base = Base()
        self.carriage = Carriage().at(150 * mm, 0 * mm, 100 * mm)
        self.slide = mech.Slide(self.carriage, along="+x", range=(-40 * mm, 40 * mm))
        self.a = Clip("HT_MB4A", on=self.carriage, face="+z", at=xyz(x=self.clip_x * mm, y=0 * mm), along="x",
                      fix="screw")
        self.b = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=-60 * mm, y=0 * mm), along="x", fix="screw")
        self.sp = Cable("CF10_4G15C", ends=(self.carriage.j1, self.base.t1), via=[self.a, self.b])
        self.z = Cable("CF10_4X05C", ends=(self.carriage.j2, self.base.t2), via=[self.a, self.b])

    def checks(self):
        yield from cables_ok(self, by=[self.slide])


def test_a_moving_shared_span_is_cleared_and_lives_as_its_bundle(monkeypatch):
    """Task 5 review I3: a span whose ends move apart is read against its stops' parts at its sampled poses as the
    bundle, D/2 round (less the contact), as it is as built. Task 4 review m6: its life's k is at the bundle's inner
    surface, (R - D/2)/d: 5·d for the spindle's (R53, at its rated k_moving), 6.43·d for Z's, never (R - d/2)/d."""
    from aicad.kits.wiring.kernel import measured as kc
    from aicad.kits.wiring import rules as cr

    read = []
    real = kc._piece_box
    monkeypatch.setattr(kc, "_piece_box", lambda piece, rho: read.append(rho) or real(piece, rho))
    result = build(MovingShared())
    assert not [d for d in result.diagnostics if d.level == "error"], [d.message for d in result.diagnostics]
    rules = {c.name: c for c in result.checks}
    for name in ("sp", "z"):
        clear = rules[f"cables_ok({name}): clear"]
        assert clear.passed and "span 1, whose ends move apart, also against its stops' parts at" in clear.message, \
            clear.message
    assert read and all(rho == pytest.approx(D / 2 - cr.CONTACT.value) for rho in read), sorted(set(read))
    assert "CF10_4G15C bends at 5·d on its span 1 (a.cable to b.cable)" in rules["cables_ok(sp): life"].message
    assert "CF10_4X05C bends at 6.43·d on its span 1 (a.cable to b.cable)" in rules["cables_ok(z): life"].message


def test_a_shared_spans_clear_failure_names_the_bundles_half():
    """Task 5 review m2: a shared span read as its bundle names D/2 as its bundle's, not as d/2: with a 30mm further
    in on the carriage the span's arc leaves its top through its edge."""
    result = build(type("In", (MovingShared,), {"clip_x": -20.0})())
    clear = {c.name: c for c in result.checks}["cables_ok(sp): clear"]
    assert not clear.passed and "put the stop's port its bundle's D/2 (8mm) off it" in clear.message, clear.message


class Post(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(10 * mm, 10 * mm, 140 * mm)


@pytest.mark.parametrize("off, passed", [(6.0, False), (9.0, True)])
def test_a_box_of_slides_clears_a_shared_span_at_the_bundles_radius(off, passed):
    """#175: a post that comes `off` from the shared span's axis, on a slide of its own. The bundle is 8mm round and
    either cable alone 4.5mm at most: the box of both slides bounded the span by the cable's own radius and passed
    a post 6mm off."""

    class Beside(MovingShared):
        def build(self):
            super().build()
            self.post = Post().at(20 * mm, 60 * mm, 2 * mm)
            self.across = mech.Slide(self.post, along="+y", range=((off + 5 - 60) * mm, 0 * mm), at=0 * mm)

        def checks(self):
            yield mech.turns_ok(self, [self.slide, self.across])

    check = next(c for c in build(Beside(), level="heavy").checks if c.name.startswith("turns("))
    assert check.passed is passed, check.message
    assert passed or "post" in check.message, check.message
