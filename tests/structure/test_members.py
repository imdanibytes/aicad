"""Parts as frame members and what joins them (E1 Task 4, spec §2, §3): stations at every step, a portal's two legs
meeting at its plate, a hole's split joined back, the beams' integrated stiffness, screws, contacts, a rod's touch and
a joint() found between children."""
import numpy as np
import pytest

from aicad import M3, M3_HEATSET, Assembly, Box, Cylinder, Datum, Holes, Part, build, hole, mm, xyz
from aicad.kernel.connections import Graph, on_face
from aicad.kernel.members import build_member, member_axis
from aicad.structure.frame import Frame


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
    frame = Frame()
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
    frame = Frame()
    m = build_member(frame, portal, 1500.0, [(-29, 0, 0), (29, 0, 0), (-29, 0, 37.5), (0, 0, 115)])
    heights = {round(frame.nodes[k][2], 6) for k in m.nodes.values()}
    assert 37.5 in heights and 0.0 in heights and 105.0 in heights


def test_a_hole_split_joins_back(portal):
    result = build(Drilled())
    frame = Frame()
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
