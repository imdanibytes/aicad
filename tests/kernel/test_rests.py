"""`rests()` (W1, relations spec §5.6, #81): a part's pose from contact, solved when its assembly is evaluated. A box
dropped onto a plate and onto a sloped face; a rocker on two round posts, its tilt atan(dh/span); followers on lands
and a beam rocking on the followers, solved in dependency order whatever order build() names them; nothing touched
within `travel` is `rests-no-contact`; a support touched only at an edge warns `rests-on-edge`; parts resting on each
other in a ring, and the recording refusals, are `bad-relation`; checks read the contacts (`rest_points`)."""
import math

import pytest
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.GProp import GProp_GProps
from OCP.BRepGProp import BRepGProp

from aicad import (M3, Assembly, Box, Cylinder, Holes, Length, Part, build, check, deg, drill, hole, mm, relate, rest_points,
                   rests, xyz)
from aicad.core.graph import ModelError
from aicad.kernel.common import compound
from aicad.kernel.evaluate import evaluate
from aicad.kernel.related import of_kind
from aicad.kernel.rests import ON_EDGE, TOUCH


class Plate(Part):
    def build(self):
        self.body = Box(100 * mm, 100 * mm, 5 * mm)


class Cube(Part):
    def build(self):
        self.body = Box(10 * mm, 10 * mm, 10 * mm)


class Rod(Part):
    """A round post's top: a Ø4 rod 20mm long, along its own z, centred on its origin (laid along y)."""

    def build(self):
        self.body = Cylinder(2 * mm, 20 * mm).at(0 * mm, 0 * mm, -10 * mm)


class Bar(Part):
    def build(self):
        self.body = Box(80 * mm, 10 * mm, 4 * mm)


class Post(Part):
    height: Length = 10 * mm

    def build(self):
        self.body = Box(6 * mm, 6 * mm, self.height)


class Lands(Part):
    """Two lands, 10mm and 13mm high, at x -20 and +20, on a base."""

    def build(self):
        self.base = Box(60 * mm, 10 * mm, 2 * mm)
        self.low = Box(10 * mm, 10 * mm, 10 * mm).at(-20 * mm, 0 * mm, 0 * mm)
        self.high = Box(10 * mm, 10 * mm, 13 * mm).at(20 * mm, 0 * mm, 0 * mm)


class Follower(Part):
    def build(self):
        self.body = Box(6 * mm, 6 * mm, 8 * mm)


class Beam(Part):
    """A whiffletree beam as the lock's: two Ø2 pins 40mm apart along its own z (laid along +y, so its own y is the
    assembly's -z), a plate over them."""

    def build(self):
        self.plate = Box(44 * mm, 2 * mm, 6 * mm).at(0 * mm, -1.5 * mm, -3 * mm)
        self.pin_a = Cylinder(1 * mm, 6 * mm).at(-20 * mm, 0 * mm, -3 * mm)
        self.pin_b = Cylinder(1 * mm, 6 * mm).at(20 * mm, 0 * mm, -3 * mm)


def _subject(make, checks=None):
    attrs = {"build": make}
    if checks is not None:
        attrs["checks"] = checks
    return type("Subject", (Assembly,), attrs)()


def _distance(a, b) -> float:
    ext = BRepExtrema_DistShapeShape(a, b)
    assert ext.IsDone()
    return ext.Value()


def _common(a, b) -> float:
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(BRepAlgoAPI_Common(a, b).Shape(), props)
    return props.Mass()


def _shape(node):
    return compound([s.shape for s in node.solids()])


def _touching(built, part_name, *support_names):
    """The settled part's exact distance to its supports, and their common volume."""
    part = _shape(built.children[part_name])
    other = compound([s.shape for n in support_names for s in built.children[n].solids()])
    return _distance(part, other), _common(part, other)


# --- dropped ----------------------------------------------------------------------------------------------------------


def test_a_box_dropped_on_a_plate():
    def make(self):
        self.plate = Plate()
        self.cube = Cube().at(3 * mm, 4 * mm, 20 * mm)
        rests(self.cube, on=[self.plate.body.top])

    subject = _subject(make)
    built = evaluate(subject)
    record = built.placed_by["cube"]
    assert record["by"] == "rests" and abs(record["travel"]["value"] - 15.0) < TOUCH
    assert record["start"]["by"] == "at" and record["along"] == [0.0, 0.0, -1.0]
    gap, common = _touching(built, "cube", "plate")
    assert 0 < gap < TOUCH and common < 1e-3
    [r] = of_kind(built, "rests")
    assert r.a is subject.cube and r.b is subject.plate and r.relation.along == (0.0, 0.0, -1.0)
    assert sorted((round(x, 6), round(y, 6), round(z, 6)) for x, y, z in r.contacts) == [
        (-2, -1, 5), (-2, 9, 5), (8, -1, 5), (8, 9, 5)]
    assert subject.relations[0].kind == "rests" and subject.relations[0]._how == "rests()"


def test_a_mesh_cast_finding_nothing_falls_to_the_exact_tier(monkeypatch):
    """Where the mesh's cast finds nothing ahead (an edge crossing an edge between its vertices: here every cast
    misses), the exact tier alone finds the contact before rests-no-contact is said."""
    from aicad.kernel import rests as rests_module

    monkeypatch.setattr(rests_module, "_cast", lambda *args: math.inf)

    def make(self):
        self.plate = Plate()
        self.cube = Cube().at(0 * mm, 0 * mm, 20 * mm)
        rests(self.cube, on=[self.plate.body.top])

    built = evaluate(_subject(make))
    gap, common = _touching(built, "cube", "plate")
    assert 0 <= gap < TOUCH and common < 1e-3
    assert abs(built.placed_by["cube"]["travel"]["value"] - 15.0) < 1e-3


def test_contacts_keep_only_the_nearest_solutions():
    """`_contacts` keeps the solutions at the least distance, each point on the support once."""
    from aicad.kernel.faces import faces_of
    from aicad.kernel.rests import _contacts

    def make(self):
        self.plate = Plate()
        self.cube = Cube().at(0 * mm, 0 * mm, 20 * mm)
        rests(self.cube, on=[self.plate.body.top])

    built = evaluate(_subject(make))
    cube, plate = _shape(built.children["cube"]), _shape(built.children["plate"])
    got = _contacts(cube, faces_of(plate))
    assert got.points and all(abs(p[2] - 5.0) < 1e-3 for p in got.points)


def test_a_box_on_a_sloped_face_lands_on_its_lowest_corner():
    a = math.radians(20)

    def make(self):
        self.plate = Plate().at(0 * mm, 0 * mm, 0 * mm, axis=(0.0, -math.sin(a), math.cos(a)))
        self.cube = Cube().at(0 * mm, 0 * mm, 40 * mm)
        rests(self.cube, on=[self.plate])

    built = evaluate(_subject(make))
    gap, common = _touching(built, "cube", "plate")
    assert 0 < gap < TOUCH and common < 1e-3
    # the top's plane n·p = 5, n = (0, -sin a, cos a): the corner at y +5 reaches it first
    expected = 40 - (5 + math.sin(a) * 5) / math.cos(a)
    assert abs(built.placed_by["cube"]["travel"]["value"] - expected) < TOUCH
    [r] = of_kind(built, "rests")
    n = (0.0, -math.sin(a), math.cos(a))
    for p in r.contacts:
        assert abs(sum(c * k for c, k in zip(p, n)) - 5) < 1e-6


# --- rockers ----------------------------------------------------------------------------------------------------------


def test_a_bar_rocks_onto_two_posts_of_different_heights():
    def make(self):
        self.left = Rod().at(-30 * mm, 0 * mm, 0 * mm, axis="+y")
        self.right = Rod().at(30 * mm, 0 * mm, 5 * mm, axis="+y")
        self.bar = Bar().at(0 * mm, 0 * mm, 20 * mm)
        rests(self.bar, on=[[self.left], [self.right]], tilt="+y")

    built = evaluate(_subject(make))
    turn = built.placed_by["bar"]["turn"]["value"]
    assert abs(abs(turn) - math.degrees(math.atan(5 / 60))) < 1e-4
    assert turn < 0  # the right end up: turned from +x toward +z, -y's way
    for post in ("left", "right"):
        gap, common = _touching(built, "bar", post)
        assert 0 < gap < TOUCH and common < 1e-3
    left, right = sorted(of_kind(built, "rests"), key=lambda r: r.b.path)
    assert left.contacts and right.contacts and all(abs(p[0] + 30) < 0.5 for p in left.contacts)


def test_rests_on_rests_solve_in_dependency_order():
    def make(self):
        self.lands = Lands()
        self.f1 = Follower().at(-20 * mm, 0 * mm, 15 * mm)
        self.f2 = Follower().at(20 * mm, 0 * mm, 18 * mm)
        self.beam = Beam().at(0 * mm, 0 * mm, 40 * mm, axis="+y")
        rests(self.beam, on=[[self.f1.body.top], [self.f2.body.top]], tilt="+z")  # recorded before the followers'
        rests(self.f1, on=[self.lands.low.top])
        rests(self.f2, on=[self.lands.high.top])

    built = evaluate(_subject(make))
    assert abs(built.placed_by["f1"]["travel"]["value"] - 5) < TOUCH
    assert abs(built.placed_by["f2"]["travel"]["value"] - 5) < TOUCH
    turn = built.placed_by["beam"]["turn"]["value"]
    assert abs(abs(turn) - math.degrees(math.asin(3 / 40))) < 1e-4
    for f in ("f1", "f2"):
        gap, common = _touching(built, "beam", f)
        assert 0 < gap < TOUCH and common < 1e-3
    # its middle, between the pins' centres (a radius over the pads, 18 and 21 high), at their mean height
    origin = built.children["beam"].to_world((0.0, 0.0, 0.0))
    assert max(abs(c - e) for c, e in zip(origin, (0.0, 0.0, 20.5))) < 1e-3
    assert not [d for d in build(_subject(make)).diagnostics if d.code == ON_EDGE]


# --- what it reports --------------------------------------------------------------------------------------------------


def test_nothing_within_travel_is_rests_no_contact():
    def off(self):
        self.plate = Plate()
        self.cube = Cube().at(200 * mm, 0 * mm, 20 * mm)
        rests(self.cube, on=[self.plate.body.top])

    def far(self):
        self.plate = Plate()
        self.cube = Cube().at(0 * mm, 0 * mm, 80 * mm)
        rests(self.cube, on=[self.plate.body.top], travel=50 * mm)

    for make in (off, far):
        with pytest.raises(ModelError) as info:
            evaluate(_subject(make))
        assert info.value.code == "rests-no-contact", info.value
        assert "touches nothing of subject.plate.body.top within 50mm along (0, 0, -1)" in info.value.message
        assert info.value.source.endswith(str(make.__code__.co_firstlineno + 3))


def test_a_rocker_on_two_post_edges_warns_rests_on_edge():
    def make(self):
        self.left = Post(height=10 * mm).at(-30 * mm, 0 * mm, 0 * mm)
        self.right = Post(height=14 * mm).at(30 * mm, 0 * mm, 0 * mm)
        self.bar = Bar().at(0 * mm, 0 * mm, 30 * mm)
        rests(self.bar, on=[[self.left.body.top], [self.right.body.top]], tilt="+y")

    found = [d for d in build(_subject(make)).diagnostics if d.code == ON_EDGE]
    assert len(found) == 2 and all(d.level == "warning" and d.path == "subject" for d in found)
    assert {f.path for d in found for f in d.flags} == {"subject.bar", "subject.left", "subject.right"}
    assert "subject.bar rests on subject.left only at the edge of its faces, at (" in found[0].message

    def flat(self):
        self.plate = Plate()
        self.cube = Cube().at(0 * mm, 0 * mm, 20 * mm)
        rests(self.cube, on=[self.plate.body.top])

    assert not [d for d in build(_subject(flat)).diagnostics if d.code == ON_EDGE]


def test_a_ring_of_rests_is_bad_relation():
    def make(self):
        self.a = Cube().at(0 * mm, 0 * mm, 20 * mm)
        self.b = Cube().at(0 * mm, 0 * mm, 40 * mm)
        self.c = Cube().at(0 * mm, 0 * mm, 60 * mm)
        rests(self.a, on=[self.b])
        rests(self.b, on=[self.c])
        rests(self.c, on=[self.a])

    with pytest.raises(ModelError) as info:
        evaluate(_subject(make))
    assert info.value.code == "bad-relation" and info.value.message.startswith("rests() cycle: subject.")


def _refused(make) -> str:
    with pytest.raises(ModelError) as info:
        _subject(make).record()
    assert info.value.code == "bad-relation", info.value
    return info.value.message


def test_the_recording_refusals():
    def on_placed(self):
        self.plate = Plate()
        self.cube = Cube().on(self.origin)
        rests(self.cube, on=[self.plate.body.top])

    def twice(self):
        self.plate = Plate()
        self.cube = Cube().at(0 * mm, 0 * mm, 20 * mm)
        rests(self.cube, on=[self.plate.body.top])
        rests(self.cube, on=[self.plate.body.top])

    def on_itself(self):
        self.cube = Cube().at(0 * mm, 0 * mm, 20 * mm)
        rests(self.cube, on=[self.cube.body.bottom])

    def one_group(self):
        self.plate = Plate()
        self.cube = Cube().at(0 * mm, 0 * mm, 20 * mm)
        rests(self.cube, on=[self.plate.body.top], tilt="+y")

    def groups_untilted(self):
        self.plate = Plate()
        self.cube = Cube().at(0 * mm, 0 * mm, 20 * mm)
        rests(self.cube, on=[[self.plate.body.top], [self.plate.body.top]])

    def instance(self):
        self.plate = Plate()
        self.cubes = Cube().at_each([(0 * mm, 0 * mm, 20 * mm), (20 * mm, 0 * mm, 20 * mm)])
        rests(self.cubes[0], on=[self.plate.body.top])

    def related_too(self):
        self.plate = Plate()
        self.cube = Cube().at(0 * mm, 0 * mm, 20 * mm)
        relate(self.cube, self.plate, "bonded")
        rests(self.cube, on=[self.plate.body.top])

    def bad_axis(self):
        self.plate = Plate()
        self.cube = Cube().at(0 * mm, 0 * mm, 20 * mm)
        rests(self.cube, on=[self.plate.body.top], along="down")

    assert "starts where .at() puts it" in _refused(on_placed)
    assert "a part rests once" in _refused(twice)
    assert "which is on subject.cube itself" in _refused(on_itself)
    assert "two groups of supports" in _refused(one_group)
    assert "give tilt=" in _refused(groups_untilted)
    assert "instance of a part pattern" in _refused(instance)
    assert "already related as bonded" in _refused(related_too)
    assert "along= is an axis" in _refused(bad_axis)


def test_checks_read_the_contact_points():
    def make(self):
        self.plate = Plate()
        self.cube = Cube().at(0 * mm, 0 * mm, 20 * mm, turn=30 * deg)
        rests(self.cube, on=[self.plate.body.top])

    def checks(self):
        points = rest_points(self.cube)
        yield check("on the plate", len(points) == 4 and all(abs(p[2].value - 5) < 1e-6 for p in points),
                    measured=len(points))
        yield check("on= filters", rest_points(self.cube, on=self.plate) == points)
        own = rest_points(self.cube, frame=self.cube)
        yield check("in its own axes", all(abs(abs(p[0].value) - abs(p[1].value)) < 1e-6 for p in own)
                    and [p[0].value for p in own] != [p[0].value for p in points], measured=str(own))

    result = build(_subject(make, checks))
    assert [c.status for c in result.checks] == ["pass"] * 3, result.checks
    with pytest.raises(ModelError) as info:
        rest_points(Cube())
    assert info.value.code == "bad-check-args"


def test_a_start_inside_its_supports_is_bad_relation():
    def make(self):
        self.plate = Plate()
        self.cube = Cube().at(0 * mm, 0 * mm, 2 * mm)
        rests(self.cube, on=[self.plate])

    with pytest.raises(ModelError) as info:
        evaluate(_subject(make))
    assert info.value.code == "bad-relation" and "overlaps its supports at its start" in info.value.message


class Pan(Part):
    """A 40 x 40 x 4 pan, a Ø6 clearance hole through it at its centre."""

    def build(self):
        self.body = Box(40 * mm, 40 * mm, 4 * mm)
        self.hole = Holes(6 * mm, at=[xyz(x=0 * mm, y=0 * mm)]).through(self.body.top)


class Pin(Part):
    def build(self):
        self.body = Cylinder(1 * mm, 6 * mm)


def test_a_rest_waits_for_a_matched_hole_drilled_into_its_support():
    """A pin dropped through a pan's hole onto the plate under it lands in the hole a `drill()` makes in the plate
    under the pan's, however the steps are written: the rest runs after the drill."""
    from aicad.kernel.evaluate import _placement_order

    def make(self):
        self.plate = Plate()
        self.pan = Pan().at(0 * mm, 0 * mm, 5 * mm)
        self.pin = Pin().at(0 * mm, 0 * mm, 12 * mm)
        rests(self.pin, on=[self.plate])  # written before the drill
        drill(self.plate, "pocket", hole.clearance(M3), 3 * mm, under=self.pan.hole)

    subject = _subject(make)
    built = evaluate(subject)
    kinds = [s[0] for s in _placement_order(subject)]
    assert kinds.index("drill") < kinds.index("rest")
    assert abs(built.placed_by["pin"]["travel"]["value"] - 10.0) < 1e-3  # onto the pocket's floor at z 2, not z 5
