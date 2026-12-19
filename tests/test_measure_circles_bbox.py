"""`measure` after M2c Task 1: the diameter and radius of a flat face
whose outline is one circle (friction 14), and `bbox()` of a feature, an
instance, a whole feature pattern or a whole part pattern (friction 15, the
M2a carry-over). Expected values are closed forms written here."""
import math
import shutil
from pathlib import Path

import pytest

from aicad import Box, Part, build, build_file, mm
from aicad.kernel.measure_expr import measure

PROJECTS = Path(__file__).parent / "fixtures" / "projects"
EXAMPLES = Path(__file__).parent.parent / "examples"


def _copy(tmp_path_factory, name):
    root = tmp_path_factory.mktemp(name) / name
    shutil.copytree(PROJECTS / name, root)
    return root


def _result(root, target):
    result = build_file(target, root=root)
    assert result.ok, str(result)
    return result


@pytest.fixture(scope="module")
def practice(tmp_path_factory):
    return _copy(tmp_path_factory, "m2b_practice")


@pytest.fixture(scope="module")
def flange(practice):
    return _result(practice, "parts/pipe_flange.py:PipeFlange")


@pytest.fixture(scope="module")
def knob(practice):
    return _result(practice, "parts/control_knob.py:ControlKnob")


@pytest.fixture(scope="module")
def gridfinity(practice):
    return _result(practice, "parts/gridfinity_bin.py:GridfinityBin")


@pytest.fixture(scope="module")
def bookshelf(tmp_path_factory):
    root = tmp_path_factory.mktemp("bookshelf") / "bookshelf"
    shutil.copytree(PROJECTS / "examples_m2c" / "bookshelf", root,  # M2d Task 5: the M2c bookshelf, frozen
                    ignore=shutil.ignore_patterns("out", ".aicad", "__pycache__"))
    return _result(root, "parts/bookshelf.py:Bookshelf")


def value(result, expr):
    out = measure(result, expr)
    assert "error" not in out, out
    return out


def error(result, expr):
    out = measure(result, expr)
    assert "value" not in out, out
    return out["error"]


def box(out):
    v = out["value"]
    return [q["value"] for q in v["min"]], [q["value"] for q in v["max"]]


# --- planar diameter and radius ------------------------------------------------------------------------


def test_the_hub_end_diameter_is_the_tapered_hub_outer_diameter(flange):
    want = 2 * (24 - 20 * math.tan(math.radians(8)))  # 42.37837mm
    out = value(flange, "pipe_flange.hub.end.diameter")
    assert out["value"]["unit"] == "mm"
    assert out["value"]["value"] == pytest.approx(want, abs=1e-5)
    assert out["location"][0] == pytest.approx(0, abs=1e-6) and out["location"][1] == pytest.approx(0, abs=1e-6)
    assert out["location"][2] == pytest.approx(36, abs=1e-6)  # the circle's centre: 16mm plate + 20mm hub
    radius = value(flange, "pipe_flange.hub.end.radius")["value"]["value"]
    assert radius == pytest.approx(want / 2, abs=1e-5)


def test_a_disc_with_holes_measures_its_outline(flange):
    assert value(flange, "pipe_flange.plate.end.diameter")["value"]["value"] == pytest.approx(115, abs=1e-6)
    assert value(flange, "pipe_flange.plate.side.diameter")["value"]["value"] == pytest.approx(115, abs=1e-6)


def test_a_planar_face_whose_outline_is_not_a_circle_has_no_diameter(gridfinity):
    err = error(gridfinity, "gridfinity_bin.body.end.diameter")
    assert err["code"] == "not-measurable"
    assert "gridfinity_bin.body.end is planar and its outline is not a circle, so it has no diameter or radius" in (
        err["message"])


def test_flat_discs_of_different_radii_are_ambiguous():
    from aicad import Chamfer, Cylinder

    class Pins(Part):
        def build(self):
            self.base = Box(60 * mm, 30 * mm, 5 * mm)
            self.pins = Cylinder(5 * mm, 10 * mm).on(self.base.top).at_each([(-15 * mm, 0 * mm), (15 * mm, 0 * mm)])
            self.edge = Chamfer(1 * mm, edges_of=self.pins[0].top)  # pin 0's top shrinks to radius 4mm

    result = build(Pins())
    assert result.ok, str(result)
    assert value(result, "pins.pins[0].top.diameter")["value"]["value"] == pytest.approx(8, abs=1e-9)
    assert value(result, "pins.pins[1].top.radius")["value"]["value"] == pytest.approx(5, abs=1e-9)
    err = error(result, "pins.pins.top.diameter")
    assert err["code"] == "ambiguous-measure"
    assert "4mm" in err["message"] and "5mm" in err["message"]


def test_a_set_where_only_some_flat_faces_are_circles_says_which_are_not():
    from aicad import Cylinder

    class Capped(Part):
        def build(self):
            self.base = Box(60 * mm, 30 * mm, 5 * mm)
            self.pins = Cylinder(5 * mm, 10 * mm).on(self.base.top).at_each([(-15 * mm, 0 * mm), (15 * mm, 0 * mm)])
            # covers the +x half of pin 1's top, leaving a half disc (an arc and a line)
            self.cap = Box(10 * mm, 10 * mm, 3 * mm).on(self.pins[1].top, offset=(5 * mm, 0 * mm))

    result = build(Capped())
    assert result.ok, str(result)
    assert value(result, "capped.pins[0].top.diameter")["value"]["value"] == pytest.approx(10, abs=1e-9)
    err = error(result, "capped.pins.top.diameter")
    assert err["code"] == "not-measurable"
    # the half disc's centroid: 4r/(3 pi) from the centre, toward -x
    x = 15 - 4 * 5 / (3 * math.pi)
    assert err["message"].startswith("capped.pins.top: some of its faces are planar and not circles (1 of 2, "
                                     f"centred at ({x:g}, 0, 15)mm)")


# --- bbox of a feature, an instance, a pattern ------------------------------------------------------------


def _rib_corners():
    """(x, y) of each rib's two outer corners: 16mm out, 0.8mm either side, at 20deg steps."""
    corners = []
    for k in range(18):
        t = math.radians(20 * k)
        for dv in (-0.8, 0.8):
            corners.append((16 * math.cos(t) - dv * math.sin(t), 16 * math.sin(t) + dv * math.cos(t)))
    return corners


def _corner_box():
    corners = _rib_corners()
    return ([min(c[0] for c in corners), min(c[1] for c in corners)],
            [max(c[0] for c in corners), max(c[1] for c in corners)])


def test_bbox_of_all_the_ribs(knob):
    (x0, y0), (x1, y1) = _corner_box()
    lo, hi = box(value(knob, "bbox(control_knob.ribs)"))
    assert lo == pytest.approx([x0, y0, 0], abs=1e-6)
    assert hi == pytest.approx([x1, y1, 15], abs=1e-6)


def test_bbox_of_one_rib_is_what_its_tool_added(knob):
    # The ribs' starts are coplanar with the barrel's bottom, so the fuse merges them all into one face that
    # carries every rib's start and the body's side[0]. That shared face counts only inside rib 0's own tool:
    # its rect is 2mm radially centred on the 15mm barrel (x 14 to 16mm, 1mm of it inside the barrel), 1.6mm
    # wide (y within 0.8mm), extruded 15mm (to where the chamfer starts). Its own side faces stand outside the
    # barrel, x from sqrt(15^2 - 0.8^2) to 16mm, so the box is the tool's box.
    ribs = knob.built.part.ribs
    [tool] = knob.built.tools[(ribs, 0)]
    assert tool == pytest.approx((14, -0.8, 0, 16, 0.8, 15), abs=1e-9)  # the actual tool
    lo, hi = box(value(knob, "bbox(control_knob.ribs[0])"))
    assert lo == pytest.approx([14, -0.8, 0], abs=1e-6)
    assert hi == pytest.approx([16, 0.8, 15], abs=1e-6)
    # its own side faces alone
    lo, hi = box(value(knob, "bbox(control_knob.ribs[0].side)"))
    assert lo == pytest.approx([math.sqrt(15 ** 2 - 0.8 ** 2), -0.8, 0], abs=1e-6)
    assert hi == pytest.approx([16, 0.8, 15], abs=1e-6)


def test_bbox_of_the_body_is_the_barrel(knob):
    # The bottom it shares with the ribs counts only inside the barrel's own tool (the revolved section,
    # 15mm round, 16mm tall), so the ribs' tabs beyond 15mm are theirs, not the body's.
    body = knob.built.part.body
    [tool] = knob.built.tools[(body, None)]
    assert tool == pytest.approx((-15, -15, 0, 15, 15, 16), abs=1e-9)
    lo, hi = box(value(knob, "bbox(control_knob.body)"))
    assert lo == pytest.approx([-15, -15, 0], abs=1e-6)
    assert hi == pytest.approx([15, 15, 16], abs=1e-6)
    # the barrel above the bottom: its chamfer reaches 15mm all round
    lo, hi = box(value(knob, "bbox(control_knob.body.side[2])"))
    assert lo == pytest.approx([-15, -15, 15], abs=1e-6)
    assert hi == pytest.approx([15, 15, 16], abs=1e-6)


def test_bbox_of_a_cut_is_its_pocket(knob):
    # the pointer groove: 7mm by 1.2mm, its centre 8.5mm out on the top, 0.6mm deep
    lo, hi = box(value(knob, "bbox(control_knob.pointer)"))
    assert lo == pytest.approx([5, -0.6, 15.4], abs=1e-6)
    assert hi == pytest.approx([12, 0.6, 16], abs=1e-6)


class Stack(Part):
    def build(self):
        self.a = Box(20 * mm, 20 * mm, 10 * mm)
        self.b = Box(20 * mm, 20 * mm, 10 * mm).on(self.a.top)


def test_bbox_of_stacked_boxes_is_each_box():
    # the fuse merges each pair of sides into one face 20mm tall carrying a's and b's side: each box counts
    # it only inside its own tool, so a is z 0 to 10mm and b z 10 to 20mm, not both 0 to 20mm
    result = build(Stack())
    assert result.ok, str(result)
    lo, hi = box(value(result, "bbox(stack.a)"))
    assert lo == pytest.approx([-10, -10, 0], abs=1e-9) and hi == pytest.approx([10, 10, 10], abs=1e-9)
    lo, hi = box(value(result, "bbox(stack.b)"))
    assert lo == pytest.approx([-10, -10, 10], abs=1e-9) and hi == pytest.approx([10, 10, 20], abs=1e-9)


def test_bbox_of_a_feature_reads_the_same_from_the_cache(tmp_path):
    from aicad.cache import BuildCache

    cache = BuildCache(tmp_path / "cache")
    first, second = build(Stack(), cache=cache), build(Stack(), cache=cache)
    assert second.cache["hits"] == ["stack"], second.cache
    for expr in ("bbox(stack.a)", "bbox(stack.b)"):
        assert value(second, expr) == value(first, expr)


def test_bbox_of_a_placed_part_clips_in_the_world():
    from aicad import Assembly, deg

    class Turned(Assembly):
        def build(self):
            self.stack = Stack().at(100 * mm, 0 * mm, 0 * mm, turn=30 * deg)

    result = build(Turned())
    assert result.ok, str(result)
    c, s = math.cos(math.radians(30)), math.sin(math.radians(30))
    xs = [100 + 10 * (sx * c - sy * s) for sx in (-1, 1) for sy in (-1, 1)]
    ys = [10 * (sx * s + sy * c) for sx in (-1, 1) for sy in (-1, 1)]
    lo, hi = box(value(result, "bbox(turned.stack.b)"))
    assert lo == pytest.approx([min(xs), min(ys), 10], abs=1e-6)
    assert hi == pytest.approx([max(xs), max(ys), 20], abs=1e-6)


def test_bbox_of_a_fillet_is_its_own_faces():
    from aicad import Fillet

    class Rounded(Part):
        def build(self):
            self.base = Box(20 * mm, 20 * mm, 10 * mm)
            self.round = Fillet(2 * mm, edges_of=self.base.top)

    result = build(Rounded())
    assert result.ok, str(result)
    lo, hi = box(value(result, "bbox(rounded.round)"))  # the four rounded edges round the top
    assert lo == pytest.approx([-10, -10, 8], abs=1e-6) and hi == pytest.approx([10, 10, 10], abs=1e-6)


def test_bbox_of_a_feature_with_no_tool_whose_faces_are_shared_is_not_defined():
    from aicad import Datum, Split

    class Halved(Part):
        def build(self):
            self.base = Box(20 * mm, 20 * mm, 10 * mm)
            self.knee = Datum.offset(self.origin, 4 * mm)
            self.split = Split(self.base.side["+u"], at=self.knee)

    result = build(Halved())
    assert result.ok, str(result)
    err = error(result, "bbox(halved.split)")
    assert err["code"] == "not-measurable"
    assert err["message"].startswith("halved.split: the box of a split is not defined")
    assert "measure one of its faces" in err["message"]


# --- fix round 2: a draft's tag does not make a face shared ----------------------------------------------


class Tray(Part):
    def build(self):
        from aicad import Draft, Extrude, Sketch, deg

        self.base = Box(40 * mm, 40 * mm, 20 * mm)
        self.pocket = Extrude(Sketch.rect(20 * mm, 20 * mm).on(self.base.top), 10 * mm, cut=True)
        self.draft = Draft(self.pocket.side, 10 * deg, neutral=self.pocket.end)  # opens 10deg toward the top


def test_bbox_of_a_drafted_pocket_is_its_walls_and_floor():
    # The drafted walls keep pocket.side and add tray.draft.faces; the draft adds or removes no solid, so its
    # tag does not make them shared: they count in full, not clipped to the pocket's tool from before the draft
    # (which collapsed the box to the floor). Each wall leans 10deg out from the floor (z 10mm) to the rim
    # (z 20mm): 10mm + 10mm tan 10deg = 11.763mm.
    result = build(Tray())
    assert result.ok, str(result)
    reach = 10 + 10 * math.tan(math.radians(10))
    lo, hi = box(value(result, "bbox(tray.pocket)"))
    assert lo == pytest.approx([-reach, -reach, 10], abs=1e-6) and hi == pytest.approx([reach, reach, 20], abs=1e-6)
    (slo, shi), (elo, ehi) = box(value(result, "bbox(tray.pocket.side)")), box(value(result, "bbox(tray.pocket.end)"))
    assert lo == pytest.approx([min(a, b) for a, b in zip(slo, elo)], abs=1e-9)
    assert hi == pytest.approx([max(a, b) for a, b in zip(shi, ehi)], abs=1e-9)


def test_bbox_of_a_box_drafted_outward_under_a_wider_one():
    from aicad import Draft, deg

    class Capped(Part):
        def build(self):
            self.a = Box(20 * mm, 20 * mm, 10 * mm)
            self.b = Box(30 * mm, 30 * mm, 10 * mm).on(self.a.top)  # covers a's top
            self.draft = Draft([self.a.front, self.a.back, self.a.left, self.a.right], -10 * deg,
                               neutral=self.a.bottom)

    # a's four sides lean out from its bottom to 10mm + 10mm tan 10deg at its top (z 10mm); they are a's
    # alone (b is wider, so no fuse merged them), whatever the draft's tag
    result = build(Capped())
    assert result.ok, str(result)
    reach = 10 + 10 * math.tan(math.radians(10))
    lo, hi = box(value(result, "bbox(capped.a)"))
    assert lo == pytest.approx([-reach, -reach, 0], abs=1e-6) and hi == pytest.approx([reach, reach, 10], abs=1e-6)
    lo, hi = box(value(result, "bbox(capped.b)"))
    assert lo == pytest.approx([-15, -15, 10], abs=1e-6) and hi == pytest.approx([15, 15, 20], abs=1e-6)


def test_bbox_of_a_feature_a_later_cut_trimmed_shrinks():
    from aicad import Extrude, Sketch

    class Trimmed(Part):
        def build(self):
            self.a = Box(20 * mm, 20 * mm, 10 * mm)
            self.slot = Extrude(Sketch.rect(10 * mm, 40 * mm).on(self.a.top, offset=(5 * mm, 0 * mm)), 10 * mm,
                                cut=True)  # removes x 0 to 10mm, all through

    result = build(Trimmed())
    assert result.ok, str(result)
    lo, hi = box(value(result, "bbox(trimmed.a)"))
    assert lo == pytest.approx([-10, -10, 0], abs=1e-6) and hi == pytest.approx([0, 10, 10], abs=1e-6)


def test_bbox_of_a_feature_whose_shared_face_a_draft_moved_is_refused():
    from aicad import Draft, deg

    class Leaning(Part):
        def build(self):
            self.a = Box(20 * mm, 20 * mm, 10 * mm)
            self.b = Box(20 * mm, 20 * mm, 10 * mm).on(self.a.top)
            self.draft = Draft(self.a.front, -10 * deg, neutral=self.a.bottom)

    # a's and b's fronts are one face 20mm tall; the draft tilts it whole, so a's tool (z 0 to 10mm, as it was
    # before the draft) cannot say which part of the tilted face is a's: refused, not guessed
    result = build(Leaning())
    assert result.ok, str(result)
    for name, other in (("leaning.a", "leaning.b"), ("leaning.b", "leaning.a")):
        err = error(result, f"bbox({name})")
        assert err["code"] == "not-measurable"
        assert err["message"].startswith(f"{name}: a face it shares with {other} was moved by leaning.draft")
        assert "measure one of its faces" in err["message"]
        # the suggested path is a face the feature still has (not leaning.a.top, which b consumed): it measures
        path = err["message"].rsplit(" as in ", 1)[1]
        assert path.startswith(f"{name}.") and path != "leaning.a.top"
        value(result, f"bbox({path})")
    lo, hi = box(value(result, "bbox(leaning.a.front)"))  # the face itself measures
    assert lo == pytest.approx([-10, -10 - 20 * math.tan(math.radians(10)), 0], abs=1e-6)
    assert hi == pytest.approx([10, -10, 20], abs=1e-6)
    err = error(result, "bbox(leaning.draft)")  # the draft itself keeps its message
    assert err["message"].startswith("leaning.draft: the box of a draft is not defined")


def test_a_draft_before_a_feature_does_not_move_its_tool_box():
    from aicad import Datum, Draft, Extrude, Sketch, deg

    t = math.tan(math.radians(10))

    class Ordered(Part):
        def build(self):
            self.p = Box(60 * mm, 60 * mm, 5 * mm)
            self.a = Box(20 * mm, 20 * mm, 10 * mm).on(self.p.top)
            self.floor = Datum.offset(self.origin, 5 * mm)  # the plane a stands on (a.bottom is consumed by p)
            self.draft = Draft(self.a.front, -10 * deg, neutral=self.floor)
            # widens like the drafted front (y = -10 - z tan10 above a.bottom), so its front lands coplanar with it
            self.c = Extrude(Sketch.rect(20 * mm, (20 + 20 * t) * mm).on(self.a.top), 10 * mm, taper=-10 * deg)

    result = build(Ordered())
    assert result.ok, str(result)
    # a and c share the drafted front; the draft came after a, so a's tool box is stale: refused
    err = error(result, "bbox(ordered.a)")
    assert err["code"] == "not-measurable"
    assert "was moved by ordered.draft" in err["message"] and "ordered.c" in err["message"]
    value(result, f"bbox({err['message'].rsplit(' as in ', 1)[1]})")
    # c came after the draft: its tool box is current, so its share of the front is clipped to it (z 15 to 25)
    lo, hi = box(value(result, "bbox(ordered.c)"))
    assert lo[2] == pytest.approx(15, abs=1e-6) and hi[2] == pytest.approx(25, abs=1e-6)
    assert lo[1] == pytest.approx(-10 - 20 * t, abs=1e-6)


def test_a_holes_keeps_one_box_per_hole():
    from aicad import Holes

    class Drilled(Part):
        def build(self):
            self.base = Box(40 * mm, 20 * mm, 10 * mm)
            self.holes = Holes(4 * mm, at=[(-12 * mm, 0 * mm), (12 * mm, 0 * mm)], depth=5 * mm).through(self.base.top)

    result = build(Drilled())
    assert result.ok, str(result)
    boxes = sorted(result.built.tools[(result.built.part.holes, None)])
    assert len(boxes) == 2
    assert boxes[0] == pytest.approx((-14, -2, 5, -10, 2, 10), abs=1e-9)
    assert boxes[1] == pytest.approx((10, -2, 5, 14, 2, 10), abs=1e-9)
    lo, hi = box(value(result, "bbox(drilled.holes)"))
    assert lo == pytest.approx([-14, -2, 5], abs=1e-6) and hi == pytest.approx([14, 2, 10], abs=1e-6)


def test_other_measures_of_an_instance_keep_their_message(knob):
    err = error(knob, "control_knob.ribs[0].volume")
    assert err["code"] == "not-measurable"
    assert "volume is a property of parts" in err["message"]  # L1: an instance measures as its faces


def test_bbox_of_a_whole_part_pattern(bookshelf):
    lo, hi = box(value(bookshelf, "bbox(bookshelf.posts)"))
    assert lo == pytest.approx([-400, -150, 0], abs=1e-6)
    assert hi == pytest.approx([400, 150, 1600], abs=1e-6)


def test_bbox_of_a_consumed_feature_says_why():
    class Swallow(Part):
        def build(self):
            self.small = Box(10 * mm, 10 * mm, 10 * mm).at(0 * mm, 0 * mm, 5 * mm)
            self.big = Box(40 * mm, 40 * mm, 40 * mm)

    result = build(Swallow())
    assert result.ok, str(result)
    err = error(result, "bbox(swallow.small)")
    assert err["code"] == "not-measurable"
    assert err["message"].startswith("swallow.small has no faces left: ")
    assert "consumed" in err["message"] and "swallow.big" in err["message"]


def test_bbox_of_a_datum_is_unchanged(knob):
    err = error(knob, "bbox(control_knob.axial)")
    assert err["code"] == "not-measurable"
    assert "bbox() measures parts and faces; control_knob.axial is a datum (a frame)" in err["message"]


# --- harden 3: a tool that is not its own axis-aligned box clips exactly --------------------------------------
#
# A shared face counts only inside the feature's tool. When the tool fills its axis-aligned box (a Box, an
# untapered rect), clipping to the box is exact. When it does not (a turned rect, a circle, a taper, a revolve),
# the tool solid itself is kept (`ToolBox.solid`, cache format 7) and the shared face is clipped to it, never to
# the box. Oracles below are closed forms: diamond and disc areas, the taper's top half-width 10 - 5 tan(10deg).

_DIAMOND = 20 / math.sqrt(2)  # a 45deg-turned square whose corners reach 10mm from its centre


def _contributed_area(result, path):
    """The area of the faces and pieces of faces `bbox(path)` measures."""
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps

    from aicad.kernel.measure_expr import _Evaluator
    from aicad.measure_parse import parse
    from aicad.profile import Profile

    target = _Evaluator(result.built, Profile()).target(parse(f"bbox({path})").args[0], whole=True)
    props = GProp_GProps()
    BRepGProp.SurfaceProperties_s(target.shape, props)
    return props.Mass()


class DiamondPockets(Part):
    # the M2c review's case: a 20mm square pocket at x 0..20, then a 45deg diamond pocket at the origin, 5mm deep
    def build(self):
        from aicad import Extrude, Sketch, deg

        self.base = Box(60 * mm, 60 * mm, 20 * mm)
        self.sq = Extrude(Sketch.rect(20 * mm, 20 * mm).on(self.base.top, offset=(10 * mm, 0 * mm)), 5 * mm, cut=True)
        self.dia = Extrude(Sketch.rect(_DIAMOND * mm, _DIAMOND * mm).on(self.base.top, turn=45 * deg), 5 * mm,
                           cut=True)


def test_a_turned_tool_keeps_its_solid_and_a_box_tool_does_not():
    result = build(DiamondPockets())
    assert result.ok, str(result)
    part = result.built.part
    [dia] = result.built.tools[(part.dia, None)]
    [sq] = result.built.tools[(part.sq, None)]
    assert dia == pytest.approx((-10, -10, 15, 10, 10, 20), abs=1e-9)  # still its box, as a tuple
    assert dia.solid is not None  # a diamond fills half its box
    assert sq.solid is None and result.built.tools[(part.base, None)][0].solid is None


def test_bbox_of_the_diamond_pocket_is_the_diamond():
    # The floor splits along the diamond's outline: its right half (x 0..10) is one face both pockets carry, and
    # it lies inside the diamond, so it is the diamond's as much as the square's. The diamond measures its own
    # walls (x -10..0) plus that half of the floor: x -10..10, y -10..10 (its corners), z 15..20. Its area is
    # the diamond floor (side^2 = 200mm2) and its two left walls (2 * side * 5mm).
    result = build(DiamondPockets())
    assert result.ok, str(result)
    lo, hi = box(value(result, "bbox(diamond_pockets.dia)"))
    assert lo == pytest.approx([-10, -10, 15], abs=1e-6) and hi == pytest.approx([10, 10, 20], abs=1e-6)
    assert _contributed_area(result, "diamond_pockets.dia") == pytest.approx(_DIAMOND ** 2 + 2 * _DIAMOND * 5,
                                                                              abs=1e-6)


class DiamondBosses(Part):
    # the fused counterpart: a 20mm square boss at x 0..20 and a 45deg diamond boss at the origin, both 5mm tall,
    # whose tops a fuse merges into one face carrying both
    def build(self):
        from aicad import deg

        self.base = Box(60 * mm, 60 * mm, 10 * mm)
        self.sq = Box(20 * mm, 20 * mm, 5 * mm).on(self.base.top, offset=(10 * mm, 0 * mm))
        self.dia = Box(_DIAMOND * mm, _DIAMOND * mm, 5 * mm).on(self.base.top, turn=45 * deg)


def test_a_merged_face_counts_only_inside_the_diamond_not_its_box():
    # The merged top spans the square and the diamond's left half. Inside the diamond's box it also holds the
    # square's top at x 0..10 outside the diamond (200mm2 - 100mm2 = 100mm2 more); inside the diamond itself it is
    # just the diamond (200mm2). Its own faces are its two left walls (2 * side * 5mm); the right ones fused away.
    result = build(DiamondBosses())
    assert result.ok, str(result)
    lo, hi = box(value(result, "bbox(diamond_bosses.dia)"))
    assert lo == pytest.approx([-10, -10, 10], abs=1e-6) and hi == pytest.approx([10, 10, 15], abs=1e-6)
    assert _contributed_area(result, "diamond_bosses.dia") == pytest.approx(_DIAMOND ** 2 + 2 * _DIAMOND * 5,
                                                                             abs=1e-6)
    # the square is a box tool: its share is unchanged, its own top and walls plus the shared top inside its box
    lo, hi = box(value(result, "bbox(diamond_bosses.sq)"))
    assert lo == pytest.approx([0, -10, 10], abs=1e-6) and hi == pytest.approx([20, 10, 15], abs=1e-6)


class CylinderBoss(Part):
    # a 10mm-radius round boss at the origin and a 20mm square boss at x 0..20, both 5mm tall: the square covers
    # the boss's right half, and the fuse merges their tops
    def build(self):
        from aicad import Extrude, Sketch

        self.base = Box(60 * mm, 60 * mm, 10 * mm)
        self.sq = Box(20 * mm, 20 * mm, 5 * mm).on(self.base.top, offset=(10 * mm, 0 * mm))
        self.round = Extrude(Sketch.circle(10 * mm).on(self.base.top), 5 * mm)


def test_a_cylinder_tool_sharing_a_face_clips_to_the_cylinder():
    # The round boss counts the merged top only inside the cylinder: the disc (pi r^2), not the disc's left half
    # plus the square's top inside its box (50pi + 200mm2). Its own side is the left half of the cylinder wall.
    result = build(CylinderBoss())
    assert result.ok, str(result)
    [tool] = result.built.tools[(result.built.part.round, None)]
    assert tool.solid is not None
    lo, hi = box(value(result, "bbox(cylinder_boss.round)"))
    assert lo == pytest.approx([-10, -10, 10], abs=1e-6) and hi == pytest.approx([10, 10, 15], abs=1e-6)
    assert _contributed_area(result, "cylinder_boss.round") == pytest.approx(math.pi * 100 + math.pi * 10 * 5,
                                                                             abs=1e-6)


class TaperedBoss(Part):
    # a 20mm square boss tapered 10deg (narrowing toward its top) at x -10..10, and a 20mm square boss at x 0..20,
    # both 5mm tall: the fuse merges their tops
    def build(self):
        from aicad import Extrude, Sketch, deg

        self.base = Box(60 * mm, 60 * mm, 10 * mm)
        self.sq = Box(20 * mm, 20 * mm, 5 * mm).on(self.base.top, offset=(10 * mm, 0 * mm))
        self.tap = Extrude(Sketch.rect(20 * mm, 20 * mm).on(self.base.top), 5 * mm, taper=10 * deg)


def test_a_tapered_tool_clips_to_its_narrowed_top_not_its_box():
    # The tapered boss's top is 10 - 5 tan(10deg) from its centre; its box reaches 10mm. Clipped to the box, the
    # merged top would reach x 10 (the square's top); clipped to the tool, it stops at the taper's top edge.
    result = build(TaperedBoss())
    assert result.ok, str(result)
    top = 10 - 5 * math.tan(math.radians(10))
    lo, hi = box(value(result, "bbox(tapered_boss.tap)"))
    assert lo == pytest.approx([-10, -10, 10], abs=1e-6)
    assert hi == pytest.approx([top, 10, 15], abs=1e-6)


def test_an_exact_clip_reads_the_same_from_the_cache(tmp_path):
    from aicad.cache import BuildCache

    cache = BuildCache(tmp_path / "cache")
    first, second = build(TaperedBoss(), cache=cache), build(TaperedBoss(), cache=cache)
    assert second.cache["hits"] == ["tapered_boss"], second.cache
    [tool] = second.built.tools[(second.built.part.tap, None)]
    assert tool.solid is not None
    assert value(second, "bbox(tapered_boss.tap)") == value(first, "bbox(tapered_boss.tap)")


def test_a_box_tool_is_unchanged():
    # stacked boxes fill their boxes: no solid is kept, and each still measures its own 10mm
    result = build(Stack())
    assert result.ok, str(result)
    for feature in (result.built.part.a, result.built.part.b):
        [tool] = result.built.tools[(feature, None)]
        assert tool.solid is None
    lo, hi = box(value(result, "bbox(stack.b)"))
    assert lo == pytest.approx([-10, -10, 10], abs=1e-9) and hi == pytest.approx([10, 10, 20], abs=1e-9)


def test_a_tapered_boss_in_a_placed_part_clips_in_the_world():
    # TaperedBoss placed at (100, 50, 7) and turned 90deg: local +x runs along world +y, so the taper's top edge
    # reads y = 50 + 10 - 5 tan(10deg), and the box's z is lifted by 7 (10..15 becomes 17..22).
    from aicad import Assembly, deg

    class Placed(Assembly):
        def build(self):
            self.boss = TaperedBoss().at(100 * mm, 50 * mm, 7 * mm, turn=90 * deg)

    result = build(Placed())
    assert result.ok, str(result)
    lo, hi = box(value(result, "bbox(placed.boss.tap)"))
    assert lo == pytest.approx([90, 40, 17], abs=1e-6)
    assert hi == pytest.approx([110, 50 + 10 - 5 * math.tan(math.radians(10)), 22], abs=1e-6)


class PinPattern(Part):
    # a 20mm box 2.5mm tall, and four r=4 pins 5mm tall at radius 6mm: each pin is wholly inside the box's outline
    # and stands 2.5mm clear of it, so the box's top has a hole under each pin
    def build(self):
        from aicad import Cylinder, polar

        self.base = Box(40 * mm, 40 * mm, 5 * mm)
        self.hub = Box(20 * mm, 20 * mm, 2.5 * mm).on(self.base.top)
        self.pins = Cylinder(4 * mm, 5 * mm).on(self.base.top).at_each(polar(4, 6 * mm))


def test_each_pin_of_a_polar_pattern_over_a_box_keeps_its_top_and_exposed_side():
    # pin i: its top disc, 16 pi, and the side above the box, 2 pi 4 (5 - 2.5) = 20 pi: 36 pi each
    result = build(PinPattern())
    assert result.ok, str(result)
    for i in range(4):
        assert _contributed_area(result, f"pin_pattern.pins[{i}]") == pytest.approx(36 * math.pi, abs=1e-6)
