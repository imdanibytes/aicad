"""A part made in several steps (`aicad.steps`): what `machined()` takes and refuses, the steps in order, whose lints
read which face, and the body as it stood after a step (`aicad.kernel.made.Made.body_after`)."""
import pytest
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepClass3d import BRepClass3d_SolidClassifier
from OCP.GeomAbs import GeomAbs_Cylinder
from OCP.gp import gp_Pnt
from OCP.TopAbs import TopAbs_IN

from aicad import Assembly, Box, Cylinder, Extrude, Fillet, Holes, M6, Part, Sketch, build, hole, mm, xyz
from aicad.kernel.faces import bounds, faces_of, is_valid, solids_of, volume
from aicad.hole.kernel.fab_holes import hole_rows
from aicad.kernel.made import Made, said_steps
from aicad.kernel.shop_frame import shop_frame
from aicad.profile import Profile
from aicad.steps import steps_of

CAST = Profile(process="cast", material="grey_iron")


def _errors(part) -> list:
    return [d for d in build(part, CAST, checks=False).diagnostics if d.level == "error"]


def _after(part, k=0):
    node = build(part, CAST, checks=False).built
    shape, _, _, failed = Made(node, CAST).body_after(k)
    assert is_valid(shape) and len(solids_of(shape)) == 1 and not failed
    return node, shape


def _solid_at(shape, *point) -> bool:
    return BRepClass3d_SolidClassifier(shape, gp_Pnt(*point), 1e-6).State() == TopAbs_IN


class Plain(Part):
    def build(self):
        self.body = Box(40 * mm, 40 * mm, 20 * mm)


class Pierced(Plain):
    def build(self):
        super().build()
        self.bore = Holes(10 * mm).through(self.body.top)


class Drilled(Part):
    def build(self):
        self.body = Box(40 * mm, 40 * mm, 20 * mm)
        self.bore = Holes(10 * mm).through(self.body.top)
        self.machined(self.body.top)


class Journal(Part):
    """Turned, then ground."""

    def build(self):
        self.stub = Cylinder(20 * mm, 50 * mm)
        self.journal = Cylinder(15 * mm, 30 * mm).at(0 * mm, 0 * mm, 50 * mm)
        self.machined(self.journal.side, by="turn", allowance=2 * mm)
        self.machined(self.journal.side, by="cnc", step="ground", allowance=0.3 * mm, varies=0.1 * mm)
        self.centre = Holes(hole.tapped(M6), depth=20 * mm).through(self.journal.top)


# --- the steps ------------------------------------------------------------------------------------------------------


def test_a_part_with_nothing_said_has_its_process_alone():
    [only] = steps_of(build(Plain(), CAST, checks=False).built.part, CAST)
    assert (only.name, only.process, only.marks, only.drills) == ("cast", "cast", (), False)


def test_the_steps_are_in_the_order_build_names_them_the_drilling_in_the_shops_first():
    steps = steps_of(build(Journal(), CAST, checks=False).built.part, CAST)
    assert [(s.name, s.process, len(s.marks), s.drills) for s in steps] == [
        ("cast", "cast", 0, False), ("turn", "turn", 1, False), ("ground", "cnc", 1, True)]
    assert [(s.name, s.drills) for s in steps_of(build(Pierced(), CAST, checks=False).built.part, CAST)] == [
        ("cast", False), ("machined", True)], "no step of the shop's is named"


class Joined(Assembly):
    """Two castings bolted together, then faced over one and drilled through the other."""

    def build(self):
        self.one, self.two = Plain(), Plain().at(200 * mm, 0 * mm, 0 * mm)
        self.machined(self.one.body.top, allowance=2 * mm, varies=1 * mm)
        self.machined(self.two.body.top, step="ground", allowance=0.3 * mm)


def test_an_assemblys_steps_come_after_its_parts_are_joined():
    whole = build(Joined(), CAST, checks=False).built
    steps = steps_of(whole.part, CAST)
    assert [(s.name, s.process, len(s.marks)) for s in steps] == [("joined", "none", 0), ("machined", "cnc", 1), ("ground", "cnc", 1)]
    for child, step, stock in (("one", "machined", 2.0), ("two", "ground", 0.3)):
        node = whole.children[child]
        made = Made(node, CAST, whole)
        assert [(s.name, made.stock(f)) for f in faces_of(node.local_body.shape) for s, _ in made.of(f)] == [(step, stock)]
        assert len(steps_of(node.part, CAST)) == 1, "the part alone is finished without them"


def test_the_drawing_says_each_steps_faces_and_what_stands_on_them():
    node = build(Journal(), CAST, checks=False).built
    assert said_steps(node, CAST) == [
        "TURN: journal.side, each cast 2.3mm proud", "GROUND: journal.side, each left 0.3 ±0.1mm proud"]
    assert said_steps(build(Pierced(), CAST, checks=False).built, CAST) == ["MACHINED: holes alone"]


@pytest.mark.parametrize("said, words", [
    (dict(by="cast"), "by= is a process that works on a part already made"),
    (dict(by="lathe"), "by= is a process that works on a part already made"),
    (dict(step=" "), "step= names the step"),
    (dict(varies=1 * mm), "varies= is less than its allowance="),
    (dict(allowance=1 * mm, varies=1 * mm), "varies= is less than its allowance="),
])
def test_a_step_that_says_nothing_sound_is_refused(said, words):
    class Bad(Part):
        def build(self):
            self.body = Box(10 * mm, 10 * mm, 10 * mm)
            self.machined(self.body.top, **said)

    [error] = _errors(Bad())
    assert error.code == "bad-allow" and words in error.message


def test_an_allowance_takes_something_off():
    class Bad(Part):
        def build(self):
            self.body = Box(10 * mm, 10 * mm, 10 * mm)
            self.machined(self.body.top, allowance=0 * mm)

    [error] = _errors(Bad())
    assert error.code == "invalid-size" and "machined() allowance" in error.message


def test_one_step_is_done_by_one_process():
    class Bad(Part):
        def build(self):
            self.body = Box(10 * mm, 10 * mm, 10 * mm)
            self.machined(self.body.top, by="turn", step="finish")
            self.machined(self.body.bottom, by="cnc", step="finish")

    [error] = _errors(Bad())
    assert error.code == "bad-allow" and "already done by another process" in error.message


# --- whose lints read a face ----------------------------------------------------------------------------------------


class Slotted(Part):
    """A deep slot with sharp corners, machined."""

    def build(self):
        self.body = Box(60 * mm, 60 * mm, 40 * mm)
        self.slot = Extrude(Sketch.rect(8 * mm, 20 * mm).on(self.body.top), 38 * mm, cut=True)
        self.machine()

    def machine(self):
        self.machined(self.slot)


def test_a_machined_pocket_of_a_casting_is_held_to_the_cutter():
    """Before, no lint read a casting's machined faces: a slot no cutter can make passed."""
    found = [d for d in build(Slotted(), CAST, checks=False).diagnostics if d.code == "cnc-inside-corner"]
    assert found and all(d.level == "error" and "slot" in d.message for d in found)


def test_a_pocket_left_as_cast_is_not():
    class AsCast(Slotted):
        def machine(self):
            pass

    result = build(AsCast(), CAST, checks=False)
    assert not [d for d in result.diagnostics if d.code.startswith("cnc-")]


# --- the body after a step ------------------------------------------------------------------------------------------


def test_a_drilled_hole_is_cast_solid_under_the_stock_of_its_face():
    _, shape = _after(Drilled())
    assert volume(shape) == pytest.approx(40 * 40 * 23, rel=1e-9)


def test_two_machined_faces_keep_their_corner():
    class Corner(Part):
        def build(self):
            self.body = Box(40 * mm, 40 * mm, 20 * mm)
            self.machined(self.body.top, self.body.right)

    assert volume(_after(Corner())[1]) == pytest.approx(43 * 40 * 23, rel=1e-9)


def test_what_stands_on_a_face_is_the_sum_of_the_steps_still_to_come():
    for k, stands in ((0, 2.3), (1, 0.3), (2, 0.0)):
        _, shape = _after(Journal(), k)
        assert _solid_at(shape, 15 + stands - 0.01, 0, 60) and not _solid_at(shape, 15 + stands + 0.01, 0, 60), k
        assert _solid_at(shape, 0, 0, 75) == (k < 2), "tapped in the last step"


def test_a_cored_hole_is_cast_under_size_where_it_is_bored_and_as_drawn_where_not():
    class Cored(Part):
        def build(self):
            self.body = Box(60 * mm, 60 * mm, 20 * mm)
            self.left = Holes(20 * mm, at=[(-15 * mm, 0 * mm)]).through(self.body.top)
            self.right = Holes(20 * mm, at=[(15 * mm, 0 * mm)]).through(self.body.top)
            self.cored(self.left, self.right, core="bores")
            self.machined(self.right)

    _, shape = _after(Cored())
    assert not _solid_at(shape, -15, 9.9, 10) and not _solid_at(shape, 15, 6.9, 10) and _solid_at(shape, 15, 7.1, 10)


def test_a_drilled_holes_broken_edge_goes_with_it():
    """The chamfer round a drilled hole's mouth is the drill's too: left, it would be a dimple in the casting."""
    from aicad import Chamfer

    class Broken(Part):
        def build(self):
            self.body = Box(40 * mm, 40 * mm, 20 * mm)
            self.bore = Holes(10 * mm).through(self.body.top)
            self.edge = Chamfer(1 * mm, edges_between=(self.bore.wall, self.body.top))

    assert volume(_after(Broken())[1]) == pytest.approx(40 * 40 * 20, rel=1e-9)


@pytest.mark.parametrize("sides, by", [(("left", "front"), ["ground"]), (("left",), []), (("front",), [])])
def test_a_blend_is_made_by_the_step_that_has_both_its_sides(sides, by):
    class Rounded(Part):
        def build(self):
            self.block = Box(60 * mm, 40 * mm, 20 * mm)
            self.corner = Fillet(4 * mm, edges_between=(self.block.left, self.block.front))
            if "left" in sides:
                self.machined(self.block.left, by="cnc", step="milled")
            if "front" in sides:
                self.machined(self.block.front, by="cnc", step="ground", allowance=1 * mm)

    node = build(Rounded(), CAST, checks=False).built
    made = Made(node, CAST)
    [blend] = [f for f in faces_of(node.local_body.shape) if BRepAdaptor_Surface(f).GetType() == GeomAbs_Cylinder]
    assert [s.name for s, _ in made.of(blend)] == by
    assert made.stock(blend) == (1.0 if by else 0)


def test_growing_a_crossed_bore_leaves_the_part_itself_as_it_was():
    """OCCT-1010: thickening a wall other holes cross rewrote the finished body, and the casting came out empty."""
    class Crossed(Part):
        def build(self):
            self.body = Box(120 * mm, 100 * mm, 60 * mm)
            self.bore = Extrude(Sketch.circle(40 * mm).on(self.body.bottom), 12 * mm, cut=True)
            self.cross = Extrude(Sketch.circle(13 * mm).on(self.body.front), 60 * mm, cut=True)
            self.machined(self.bore, self.cross, self.body.top)

    node = build(Crossed(), CAST, checks=False).built
    size, faces = volume(node.local_body.shape), len(faces_of(node.local_body.shape))
    first, *_ = Made(node, CAST).body_after(0)
    again, *_ = Made(node, CAST).body_after(0)
    assert is_valid(first) and volume(first) > size and volume(first) == pytest.approx(volume(again), rel=1e-12)
    assert volume(node.local_body.shape) == size and len(faces_of(node.local_body.shape)) == faces
    assert bounds(first)[5] - bounds(first)[2] == pytest.approx(63, abs=1e-6)


def _hole_rows(part) -> tuple:
    r = build(part, CAST, checks=False)
    assert not [d for d in r.diagnostics if d.level == "error"], r.diagnostics
    return hole_rows(r.built, shop_frame(r.built, r.profile), r.profile, {})


def test_a_cored_hole_is_listed_as_cast_and_a_bored_one_with_its_cast_size():
    class Hub(Part):
        def build(self):
            self.body = Box(60 * mm, 60 * mm, 30 * mm)
            self.way = Holes(12 * mm, at=[xyz(x=-18 * mm, y=0 * mm)]).through(self.body.top)
            self.bore = Holes(20 * mm, at=[xyz(x=12 * mm, y=0 * mm)]).through(self.body.top)
            self.cored(self.way, self.bore)
            self.machined(self.bore, allowance=2 * mm)

    rows, found = _hole_rows(Hub())
    assert not found
    assert {r.feature: (r.kind, r.size, r.depth) for r in rows} == {
        "way[0]": ("cored", "Ø12", "thru"), "bore[0]": ("cored", "Ø20, cast Ø16", "thru")}


def test_a_bore_a_core_forms_is_listed_with_no_holes_feature():
    class Housing(Part):
        said = True

        def build(self):
            self.body = Box(60 * mm, 60 * mm, 30 * mm)
            self.room = Extrude(Sketch.circle(15 * mm).on(self.body.top), 20 * mm, cut=True)
            if self.said:
                self.cored(self.room)

    class Unsaid(Housing):
        said = False

    [row], found = _hole_rows(Housing())
    assert not found and (row.kind, row.size, row.depth, row.face) == ("cored", "Ø30", "20", "+Z")
    rows, [d] = _hole_rows(Unsaid())
    assert not rows and d.code == "unlisted-hole"
