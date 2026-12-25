"""Parts as frame members and what joins them (E1 Task 4, spec §2, §3): stations at every step, a portal's two legs
meeting at its plate, a hole's split joined back, the beams' integrated stiffness, screws, contacts, a rod's touch and
a joint() found between children."""
import numpy as np
import pytest

from aicad import M3, M3_HEATSET, Assembly, Box, Cylinder, Datum, Holes, Part, build, hole, joint, mm, xyz
from aicad.kernel.connections import Graph, on_face
from aicad.kernel.members import build_member, member_axis
from aicad.strength.frame import BeamFrame
from aicad.strength.sections import about


class Portal(Part):
    """Two 14 x 50 legs 100 tall under a 72 x 50 x 5 plate: the probe's motor bridge, simplified."""

    process = "fdm"
    material = "petg"

    def build(self):
        self.plate = Box(72 * mm, 50 * mm, 5 * mm).at(0 * mm, 0 * mm, 100 * mm)
        self.legs = Box(14 * mm, 50 * mm, 100 * mm).at_each([(-29 * mm, 0 * mm), (29 * mm, 0 * mm)])


class Drilled(Part):
    """A 20 x 10 x 100 bar with a 4mm hole across it at mid-length."""

    def build(self):
        self.body = Box(20 * mm, 10 * mm, 100 * mm)
        self.hole = Holes(4 * mm, at=[xyz(x=0 * mm, z=50 * mm)]).through(self.body.front)


@pytest.fixture(scope="module")
def portal():
    result = build(Portal())
    assert result.ok
    return result.built


def test_a_portals_legs_are_two_chains_meeting_at_its_plate(portal):
    frame = BeamFrame()
    m = build_member(frame, portal, 1500.0, [(-29, 0, 0), (29, 0, 0), (0, 0, 115)])
    assert np.allclose(m.axis, (0, 0, 1))
    assert len(m.chains) == 3  # two legs and the plate
    legs = [c for c in m.chains if len(c[0]) > 1]
    assert {round(frame.nodes[c[2][0]][0]) for c in legs} == {-29, 29}
    assert all(frame.nodes[c[2][0]][2] == pytest.approx(0) for c in legs)  # each leg starts at the part's face
    meets = [t for t in frame.ties if t.tag and t.tag[0] == "meet"]
    assert len(meets) == 2  # each leg held to the plate across their shared plane
    leg = next(b.beam for b in m.beams if abs(frame.nodes[b.beam.i][0] + 29) < 1e-6)
    assert leg.A == pytest.approx(700) and leg.Iz == pytest.approx(50 * 14 ** 3 / 12)
    assert m.length == pytest.approx(105)


def test_nodes_lie_at_attach_heights(portal):
    frame = BeamFrame()
    m = build_member(frame, portal, 1500.0, [(-29, 0, 0), (29, 0, 0), (-29, 0, 37.5), (0, 0, 115)])
    heights = {round(frame.nodes[k][2], 6) for k in m.nodes.values()}
    assert 37.5 in heights and 0.0 in heights and 105.0 in heights


def test_a_point_is_held_at_its_own_height_along_the_member(portal):
    # a point in the plate above a leg: the plate holds it there, not the leg's top 4mm below (the nearest node);
    # a lap's patch corner held at the ply's own station (E1 Fix B)
    frame = BeamFrame()
    m = build_member(frame, portal, 1500.0, [(-29, 0, 0), (29, 0, 0), (-29, 0, 104)])
    k = m.attach(frame, (-29, 0, 104))
    [arm] = [t for t in frame.ties if t.j == k]
    assert frame.nodes[arm.i][2] == pytest.approx(104) and frame.nodes[arm.i][0] == pytest.approx(0)


def test_a_hole_split_joins_back(portal):
    result = build(Drilled())
    frame = BeamFrame()
    m = build_member(frame, result.built, 1500.0, [(0, 0, 0), (0, 0, 100)])
    assert all(len(station) == 1 for station in m.groups)  # the station through the hole: one composite
    holed = [g[0].section for g in m.groups if g[0].section.area < 199]
    assert holed and holed[0].kind == "composite" and holed[0].holes >= 1
    assert holed[0].area == pytest.approx(200 - 4 * 10)


def test_the_axis_is_the_parts_own_nearest_the_attach_line(portal):
    assert np.allclose(member_axis(portal, [(-29, 0, 0), (0, 10, 115)]), (0, 0, 1))
    assert np.allclose(member_axis(portal, [(0, 0, 50)]), (0, 0, 1))


class Base(Part):
    process = "fdm"
    material = "petg"

    def build(self):
        self.plate = Box(120 * mm, 60 * mm, 10 * mm).at(0 * mm, 0 * mm, -10 * mm)
        self.inserts = Holes(hole.insert(M3_HEATSET), at=[xyz(x=40 * mm, y=-15 * mm), xyz(x=40 * mm, y=15 * mm)]
                             ).through(self.plate.top)


class Post(Part):
    process = "fdm"
    material = "petg"

    def build(self):
        self.foot = Box(20 * mm, 40 * mm, 5 * mm)
        self.post = Box(20 * mm, 10 * mm, 60 * mm)
        self.foot_top = Datum.offset(self.origin, 5 * mm)
        self.mount = Holes(hole.clearance(M3), at=[xyz(x=0 * mm, y=-15 * mm), xyz(x=0 * mm, y=15 * mm)]).through(
            self.foot_top)


class Rodded(Part):
    process = "none"
    material = "steel"

    def build(self):
        self.rod = Cylinder(4 * mm, 30 * mm)


class Frame3(Assembly):
    def build(self):
        self.base = Base()
        self.post = Post().at(40 * mm, 0 * mm, 0 * mm)
        self.rod = Rodded().at(-40 * mm, 0 * mm, 0 * mm)


def test_screws_contacts_and_touches_are_found():
    result = build(Frame3())
    assert result.ok, result
    g = Graph(result.built)
    link = g.link("base", "post")
    assert len(link.screws) == 2 and {s.kind for s in link.screws} == {"insert"}
    assert link.screws[0].screw.name == "M3" and link.screws[0].a == "post" and link.screws[0].b == "base"
    [contact] = link.contacts
    assert contact.area == pytest.approx(20 * 40 - 2 * np.pi * (3.4 / 2) ** 2, rel=0.05)
    assert np.allclose(contact.normal, (0, 0, -1) if contact.a == "post" else (0, 0, 1))
    assert all(on_face(contact, s.point, s.axis) for s in link.screws)
    rod = g.link("base", "rod")
    assert rod.contacts and rod.contacts[0].area == pytest.approx(np.pi * 16, rel=1e-3)
    assert g.neighbours("post") == ["base"]


# --- E1 Fix A (Task 4 review): screws paired by span, press fits beside contacts, hole splits, turned steps, nesting

def _plate(name, z, spec, thick=5.0):
    class P(Part):
        process = "fdm"
        material = "petg"

        def build(self):
            self.p = Box(40 * mm, 40 * mm, thick * mm).at(0 * mm, 0 * mm, z * mm)
            self.h = Holes(spec, at=[xyz(x=0 * mm, y=0 * mm)]).through(self.p.top)

    P.__name__ = name
    return P


TopC = _plate("TopC", 5, hole.clearance(M3))
MidC = _plate("MidC", 0, hole.clearance(M3))
BotI = _plate("BotI", -10, hole.insert(M3_HEATSET), thick=10.0)


class Bolted(Assembly):
    """A bolt through two clearance plates: one screw (a nut beyond), not one each way."""

    def build(self):
        self.top = TopC()
        self.mid = MidC()


class Stack(Assembly):
    """A screw through two clearance plates into an insert in a third."""

    def build(self):
        self.top = TopC()
        self.mid = MidC()
        self.bot = BotI()


def test_a_bolt_through_two_clearance_plates_is_one_screw():
    g = Graph(build(Bolted()).built)
    [s] = g.link("top", "mid").screws
    assert s.kind == "clearance" and {s.a, s.b} == {"top", "mid"}
    assert np.allclose(s.axis, (0, 0, -1) if s.a == "top" else (0, 0, 1))


def test_a_screw_through_a_stack_joins_its_head_to_the_insert():
    """No phantom nut between the clearance plies and no head in the middle one: top's head, bot's insert, mid
    clamped between (the boxes of top and bot do not touch: the screw still links them)."""
    g = Graph(build(Stack()).built)
    assert g.link("top", "mid").screws == [] and g.link("mid", "bot").screws == []
    [s] = g.link("top", "bot").screws
    assert (s.a, s.b, s.kind) == ("top", "bot", "insert") and np.allclose(s.axis, (0, 0, -1))
    assert s.point == pytest.approx((0, 0, 0))  # where it enters the insert's part
    assert "bot" in g.neighbours("top")


class Base2(Part):
    process = "fdm"
    material = "petg"

    def build(self):
        self.plate = Box(120 * mm, 60 * mm, 10 * mm).at(0 * mm, 0 * mm, -10 * mm)
        self.inserts = Holes(hole.insert(M3_HEATSET), at=[xyz(x=40 * mm, y=0 * mm)]).through(self.plate.top)


class Shelf(Part):
    """A leg standing on the base at x=-40 and an arm 80mm up over the base's insert, a clearance hole in it."""

    process = "fdm"
    material = "petg"

    def build(self):
        self.leg = Box(10 * mm, 20 * mm, 85 * mm).at(-40 * mm, 0 * mm, 0 * mm)
        self.arm = Box(100 * mm, 20 * mm, 5 * mm).at(5 * mm, 0 * mm, 80 * mm)
        self.hole = Holes(hole.clearance(M3), at=[xyz(x=40 * mm, y=0 * mm)]).through(self.arm.top)


class Far(Assembly):
    def build(self):
        self.base = Base2()
        self.shelf = Shelf()


def test_a_coaxial_hole_80mm_away_is_not_a_screw():
    g = Graph(build(Far()).built)
    link = g.link("base", "shelf")
    assert link.screws == [] and link.contacts


def _shelf(up):
    class Low(Part):
        """Shelf's leg and arm, the arm `up` above the base."""

        process = "fdm"
        material = "petg"

        def build(self):
            self.leg = Box(10 * mm, 20 * mm, (up + 5) * mm).at(-40 * mm, 0 * mm, 0 * mm)
            self.arm = Box(100 * mm, 20 * mm, 5 * mm).at(5 * mm, 0 * mm, up * mm)
            self.hole = Holes(hole.clearance(M3), at=[xyz(x=40 * mm, y=0 * mm)]).through(self.arm.top)

    class Near(Assembly):
        def build(self):
            self.base = Base2()
            self.shelf = Low()

    return Graph(build(Near()).built).link("base", "shelf")


@pytest.mark.parametrize("up", [20, 40])
def test_a_coaxial_hole_across_more_air_than_a_tensioners_gap_is_not_a_screw(up):
    # E1 Fix C1: a stock screw reached, so a shelf 20 or 40mm over a base's insert was screwed to it across the air
    assert _shelf(up).screws == []


def test_a_screw_across_a_tensioners_gap_is_one():
    [s] = _shelf(7).screws  # the idler mount's pull screw crosses its slider's 7mm gap
    assert (s.a, s.b, s.kind) == ("shelf", "base", "insert")


class Tower(Assembly):
    def build(self):
        self.post = Post()


class Outer(Assembly):
    """Frame3's base and post, the post wrapped in a sub-assembly."""

    def build(self):
        self.base = Base()
        self.tower = Tower().at(40 * mm, 0 * mm, 0 * mm)


def test_a_sub_assemblys_screws_are_found():
    g = Graph(build(Outer()).built)
    link = g.link("base", "tower")
    assert len(link.screws) == 2 and {(s.a, s.b, s.kind) for s in link.screws} == {("tower", "base", "insert")}


class Block(Part):
    """A block with a blind 8.1mm press bore 10 deep (0.05mm a side) and an 8.4mm slide bore beside it."""

    process = "fdm"
    material = "petg"

    def build(self):
        self.body = Box(40 * mm, 20 * mm, 20 * mm)
        self.press = Holes(8.1 * mm, 10 * mm, at=[xyz(x=-10 * mm, y=0 * mm)]).through(self.body.top)
        self.slide = Holes(8.4 * mm, 10 * mm, at=[xyz(x=10 * mm, y=0 * mm)]).through(self.body.top)


class Pressed(Assembly):
    def build(self):
        self.block = Block()
        self.rod = Rodded().at(-10 * mm, 0 * mm, 10 * mm)
        self.loose = Rodded().at(10 * mm, 0 * mm, 10 * mm)


def test_a_press_fit_on_its_bore_floor_keeps_its_touch_and_its_contact():
    """A rod pressed in a blind bore bearing on its floor: the floor's contact and the bore's radial hold both (the
    press fit was dropped whenever a planar contact was found); a rod in a slide bore is held by its floor alone."""
    g = Graph(build(Pressed()).built)
    link = g.link("block", "rod")
    assert link.contacts and link.touch is not None and np.allclose(np.abs(link.touch.axis), (0, 0, 1))
    assert link.touch.point[0] == pytest.approx(-10) and link.touch.point[1] == pytest.approx(0)
    loose = g.link("block", "loose")
    assert loose.contacts and loose.touch is None


class A20(Part):
    def build(self):
        self.p = Box(20 * mm, 20 * mm, 5 * mm)
        self.port("top", self.p.top)


class B20(Part):
    def build(self):
        self.p = Box(20 * mm, 20 * mm, 5 * mm)
        self.port("seat", self.p.bottom)


class NearlyFlush(Assembly):
    """Two plates 0.005mm apart (within FLUSH, 0.01mm), 15mm of them overlapping."""

    def build(self):
        self.a = A20()
        self.b = B20().at(5 * mm, 0 * mm, 5.005 * mm)


class Jointed2(Assembly):
    def build(self):
        self.a = A20()
        self.b = B20()
        joint(self.a.top, self.b.seat, offset=(0 * mm, 0 * mm, 5 * mm))


def test_contacts_within_flush_and_a_bare_joint_are_found():
    g = Graph(build(NearlyFlush()).built)
    [c] = g.link("a", "b").contacts
    assert c.area == pytest.approx(15 * 20, rel=1e-6)
    g = Graph(build(Jointed2()).built)
    link = g.link("a", "b")
    assert not link.contacts and link.jointed is not None
    assert g.link("a", "nothing") is not None and not g.link("a", "nothing")  # not a child: nothing joins it


class Cleared(Part):
    """Drilled's bar with a wide hole across it (three stations through it, the middle one at its widest)."""

    def build(self):
        self.body = Box(20 * mm, 10 * mm, 100 * mm)
        self.hole = Holes(14 * mm, at=[xyz(x=0 * mm, z=50 * mm)]).through(self.body.front)


def test_a_wide_holes_split_joins_back_across_its_stations():
    """The split spans several stations: still one chain, each holed station one composite (it made 4 chains: two
    strips side by side), and the least section is the hole's at its widest."""
    m = build_member(BeamFrame(), build(Cleared()).built, 1500.0, [(0, 0, 0), (0, 0, 100)])
    assert len(m.chains) == 1 and all(len(station) == 1 for station in m.groups)
    holed = [g[0].section for g in m.groups if g[0].section.area < 199]
    assert len(holed) >= 2 and all(h.kind == "composite" for h in holed)
    assert min(h.area for h in holed) == pytest.approx((20 - 14) * 10)


def test_a_beam_across_a_turned_step_bends_about_its_own_axes():
    """A 20 x 40 foot under a 20 x 10 post: the principal axes turn at the step. Each beam's Iy and Iz are its
    stations' second moments about the beam's own y and z, integrated (the foot's I about the post's axes, not its
    own: the first beam was 3.3x too stiff one way, 2.3x too soft the other)."""
    frame = BeamFrame()
    m = build_member(frame, build(Post()).built, 1500.0, [(0, 0, 0), (0, 0, 65)])
    axis = np.asarray(m.axis)
    for mb in m.beams:
        y = np.asarray(mb.beam.y)
        z = np.cross(axis, y)
        parts = [min(mb.h1, g.s + g.w / 2) - max(mb.h0, g.s - g.w / 2) for g in mb.groups]
        iy = (mb.h1 - mb.h0) / sum(w / about(g.section.S_eff, axis, y) for w, g in zip(parts, mb.groups))
        iz = (mb.h1 - mb.h0) / sum(w / about(g.section.S_eff, axis, z) for w, g in zip(parts, mb.groups))
        assert mb.beam.Iy == pytest.approx(iy, rel=1e-9) and mb.beam.Iz == pytest.approx(iz, rel=1e-9)


def test_a_stations_stress_is_read_in_its_own_axes_whatever_the_beams():
    """A beam whose y is not its station's e1 (a step turned the axes): the same moment gives the same stress."""
    from aicad.kits.structure.kernel.structure_readings import _stress
    from aicad.strength.sections import make

    S = np.diag([10 * 20 ** 3 / 12, 20 * 10 ** 3 / 12, 0.0])  # 20 (x) by 10 (y)
    sec = make(200, (0, 0, 0), (0, 0, 1), S, "solid", 4578.0, 200, S,
               [(x, y, 0) for x in (-10, 10) for y in (-5, 5)], 0)
    x = np.array((0.0, 0.0, 1.0))
    e1, e2 = np.asarray(sec.e1), np.asarray(sec.e2)
    own = (x, e1, np.cross(x, e1))
    turned = (x, e2, np.cross(x, e2))
    M = 1000.0 * e1 + 300.0 * e2  # N·mm, in the section's plane
    forces = lambda axes: (0.0, 0.0, 0.0, 0.0, float(M @ axes[1]), float(M @ axes[2]))
    a, b = _stress(sec, own, forces(own)), _stress(sec, turned, forces(turned))
    assert a[0] == pytest.approx(b[0]) and a[1] == pytest.approx(b[1])
    assert a[0] == pytest.approx(1000.0 * 10 / sec.i1 + 300.0 * 5 / sec.i2)  # about e1 strains along e2 (20 wide)
