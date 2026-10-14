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
from aicad.kernel.cables import cable_shape, solve_cable
from aicad.kernel.faces import volume
from aicad.parts import FERRULE_05, FERRULE_15, JST_XH, Cable, Clip, cables_ok, clip_rules as clr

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
        for name, y in (("j1", 15), ("j2", -15)):
            setattr(self, f"{name}_frame", Datum.frame(at=(195 * mm, y * mm, 150 * mm), normal="-x"))
            self.port(name, getattr(self, f"{name}_frame"), hardware=JST_XH)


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
    from aicad.parts import cable_rules as cr

    assert cr.free_radius(5, 9.0, clr.bundle_d([9.0, 7.0, 7.0])) == pytest.approx(53.4, abs=0.05)  # the worked bundle
    assert cr.free_radius(5, 9.0) == pytest.approx(49.5)  # the spindle cable alone


def test_each_cable_is_laid_on_the_bundles_axis(shared):
    root = shared.built.part
    for cable in (root.sp, root.z):
        solved = solve_cable(shared.built, cable)
        for held in solved.held:
            assert held.way_in.point[2] == pytest.approx(AXIS) and held.way_in.point[1] == pytest.approx(0)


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


def test_a_chains_slots_are_read_and_placed_on():
    """W2 spec §6: the stack line gives each cable's slot, offset and where it leaves each bracket; a clip at
    chain.slot("z") lands in line with it on the base's top; a slot in via is refused, naming the fix."""
    from tests.mech.test_w1_cable_rules import Rig

    class Slotted(Rig):
        def build(self):
            super().build()
            self.c = Clip("HT_MB4A", on=self.base, face="+z", at=self.chain.slot("z"), along="x", fix="screw")

    result = build(Slotted())
    assert not [d for d in result.diagnostics if d.level == "error"], [d.message for d in result.diagnostics]
    [stack] = [c for c in result.checks if c.name == "cables_ok(chain): stack"]
    assert "; slots: CF10_4X05C " in stack.message and "leaving chain.fixed at (" in stack.message and \
        'chain.slot("z")' in stack.message, stack.message
    from aicad.kernel.clips import slot_way

    root = result.built.part
    way = slot_way(result.built, root.chain.slot("z"))
    clip = result.built.children["c"]
    origin = clip.to_world((0, 0, 0))
    assert origin[0] == pytest.approx(way.point[0]) and origin[1] == pytest.approx(way.point[1])
    assert origin[2] == pytest.approx(0.0)  # projected onto the base's top

    from aicad.parts import CableError, DragChain

    chain = DragChain("IGUS_08_30_R48", stroke=300 * mm)
    with pytest.raises(CableError, match=r"a chain's slot: no waypoint \(the chain section already ends there\)"):
        Cable("CF10_4X05C", ends=(chain.slot("z"), chain.slot("z")))
    with pytest.raises(CableError, match=r"a chain's slot: no waypoint \(the chain section already ends there\)"):
        Cable("CF10_4X05C", ends=(root.base.t, root.carriage.j), via=[chain.slot("z")])


def test_a_slot_named_by_two_cables_is_refused_naming_both(monkeypatch):
    """Task 5 review m4: two cables of one name riding one chain (each in its own sub-assembly) leave `slot("z")`
    ambiguous: refused, naming both, never the first taken."""
    from types import SimpleNamespace

    from aicad.parts import DragChain, PartError
    from aicad.parts import cable_checks

    riding = (SimpleNamespace(name="z", path="m.left.z"), SimpleNamespace(name="z", path="m.right.z"))
    monkeypatch.setattr(cable_checks, "chain_cables", lambda chain: riding)
    slot = DragChain("IGUS_08_30_R48", stroke=300 * mm).slot("z")
    with pytest.raises(PartError, match=r"2 cables named z ride .*\(m\.left\.z, m\.right\.z\): give the one you "
                                        r"mean a name of its own"):
        slot.resolved()
