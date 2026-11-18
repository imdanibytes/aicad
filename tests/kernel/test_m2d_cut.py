"""M2d Task 1, evaluation: `Cut(target, by=...)` subtracts placed tool
bodies from an assembly's child (spec M2d §1). Closed-form oracles: volumes
from box arithmetic written here, normals from vector arithmetic written
here, never from the code under test.

The corner case: a 100 x 50 x 20mm board (x -50..50, y -25..25, z 0..20)
cut by a 30 x 30 x 30mm block at (55, 30, -5) (x 40..70, y 15..45, z
-5..25), overlapping one corner by 10 x 10 x 20mm. The two new walls are at
x = 40 (outward normal +x, 10 x 20mm) and y = 15 (outward normal +y, 10 x
20mm)."""
import math
import time

import pytest
from OCP.STEPControl import STEPControl_Reader
from OCP.IFSelect import IFSelect_RetDone

from aicad import Assembly, Box, Length, Part, build, deg, fits, mm, no_interference
from aicad.core.boolean import Cut, Tool
from aicad.core.graph import Ref
from aicad.errors import AicadError
from aicad.kernel.evaluate import evaluate
from aicad.kernel.export import export
from aicad.kernel.faces import bounds, centroid, plane_normal, solids_of, surface_props, volume_props
from aicad.kernel.measure_expr import measure
from aicad.kernel import render

REL = 1e-7
BOARD = 100 * 50 * 20


def vol(shape) -> float:
    return volume_props(shape).Mass()


def area(faces) -> float:
    return sum(surface_props(f).Mass() for f in faces)


def rot_z(v, degrees):
    a = math.radians(degrees)
    c, s = math.cos(a), math.sin(a)
    return (c * v[0] - s * v[1], s * v[0] + c * v[1], v[2])


class Board(Part):
    length: Length = 100 * mm

    def build(self):
        self.base = Box(self.length, 50 * mm, 20 * mm)


class Block(Part):
    size: Length = 30 * mm

    def build(self):
        self.base = Box(self.size, self.size, self.size)


class Corner(Assembly):
    """The board cut by the block at its +x +y corner."""

    def build(self):
        self.side = Board()
        self.block = Block().at(55 * mm, 30 * mm, -5 * mm)
        self.c1 = Cut(self.side, by=self.block)


def walls(built, cut, key=None):
    return [k.face for k in built.faces(Ref(cut, "cut_by", key=key))]


def test_a_corner_cut_removes_the_overlap_and_tags_the_new_walls():
    box = Corner()
    built = evaluate(box)
    side, block = built.children["side"], built.children["block"]
    assert vol(side.body.shape) == pytest.approx(BOARD - 10 * 10 * 20, rel=REL)
    assert vol(side.local_body.shape) == pytest.approx(BOARD - 10 * 10 * 20, rel=REL)
    assert vol(block.body.shape) == pytest.approx(30 ** 3, rel=REL)  # the tool is unchanged
    new = walls(built, box.c1, "block")
    assert len(new) == 2
    assert area(new) == pytest.approx(2 * 10 * 20, rel=REL)
    normals = sorted(tuple(round(c, 9) + 0.0 for c in plane_normal(f)) for f in new)
    assert normals == sorted([(1.0, 0.0, 0.0), (0.0, 1.0, 0.0)])
    assert walls(built, box.c1) and len(walls(built, box.c1)) == 2  # c1.faces: every key


def test_the_targets_own_tags_survive_the_cut():
    box = Corner()
    built = evaluate(box)
    top = built.faces(box.side.base.top).one().face  # the top, notched: still one face, still tagged
    assert area([top]) == pytest.approx(100 * 50 - 10 * 10, rel=REL)
    right = [k.face for k in built.faces(box.side.base.right)]
    assert area(right) == pytest.approx(50 * 20 - 10 * 20, rel=REL)


def test_measures_of_the_cut():
    result = build(Corner())
    assert result.ok, str(result)
    removed = measure(result, "corner.c1.removed")
    assert removed["value"] == {"value": pytest.approx(2000.0, rel=REL), "unit": "mm3"}, removed
    walls_area = measure(result, "corner.side.cut_by[block].area")
    assert walls_area["value"]["value"] == pytest.approx(400.0, rel=REL), walls_area
    box = measure(result, "bbox(corner.c1)")["value"]
    assert [c["value"] for c in box["min"]] == pytest.approx([40, 15, 0], abs=1e-6)
    assert [c["value"] for c in box["max"]] == pytest.approx([50, 25, 20], abs=1e-6)


class Turned(Assembly):
    """The corner cut, the board placed at (x, y, z) turned 20deg and the
    block placed relative to it as in `Corner`."""

    def build(self):
        at, turn = (7.0, -3.0, 2.0), 20.0
        offset = rot_z((55.0, 30.0, -5.0), turn)
        self.side = Board().at(at[0] * mm, at[1] * mm, at[2] * mm, turn=turn * deg)
        self.block = Block().at((at[0] + offset[0]) * mm, (at[1] + offset[1]) * mm, (at[2] + offset[2]) * mm,
                                turn=turn * deg)
        self.c1 = Cut(self.side, by=self.block)


class World(Assembly):
    def build(self):
        self.box = Turned().at(12 * mm, 5 * mm, 0 * mm, turn=37 * deg)


def test_frames_under_turns():
    world = World()
    built = evaluate(world)
    side = built.children["box"].children["side"]
    assert vol(side.body.shape) == pytest.approx(BOARD - 2000, rel=REL)
    assert vol(built.children["box"].children["block"].body.shape) == pytest.approx(30 ** 3, rel=REL)
    new = walls(built, world.box.c1, "block")
    assert area(new) == pytest.approx(400, rel=REL)
    got = sorted(plane_normal(f) for f in new)
    want = sorted([rot_z((1.0, 0.0, 0.0), 57.0), rot_z((0.0, 1.0, 0.0), 57.0)])
    for g, w in zip(got, want):
        assert g == pytest.approx(w, abs=1e-9)


class Checked(Assembly):
    cut: bool = True

    def build(self):
        self.side = Board()
        self.block = Block().at(55 * mm, 30 * mm, -5 * mm)
        if self.cut:
            self.c1 = Cut(self.side, by=self.block)

    def checks(self):
        yield no_interference(self.side, self.block)


class Unchecked(Checked):
    cut = False


def test_no_interference_fails_before_the_cut_and_passes_after():
    before, after = build(Unchecked()), build(Checked())
    assert [c.status for c in before.checks] == ["fail"], before.checks
    assert [c.status for c in after.checks] == ["pass"], after.checks


def test_mass_falls_by_the_removed_volume_times_density():
    before = measure(build(Unchecked()), "mass(unchecked)")["value"]["value"]
    after = measure(build(Checked()), "mass(checked)")["value"]["value"]
    assert before - after == pytest.approx(2000 / 1000 * 1.24, rel=1e-6)  # PLA, 1.24g/cm3


class Plug(Tool):
    approach = "+x"

    def build(self):
        self.base = Box(30 * mm, 30 * mm, 30 * mm)


class WithTool(Assembly):
    def build(self):
        self.side = Board()
        self.plug = Plug().at(55 * mm, 30 * mm, -5 * mm)
        self.c1 = Cut(self.side, by=self.plug)

    def checks(self):
        yield fits(self.plug, inside=self.side)


class Interfering(WithTool):
    def checks(self):
        yield no_interference(self.side, self.plug)


class Uncut(Interfering):
    def build(self):
        self.side = Board()
        self.plug = Plug().at(55 * mm, 30 * mm, -5 * mm)


def test_a_tool_has_no_mass_and_fits_refuses_it():
    result = build(WithTool())
    assert measure(result, "mass(with_tool)")["value"]["value"] == pytest.approx((BOARD - 2000) / 1000 * 1.24,
                                                                                 rel=1e-6)
    assert [c.code for c in result.checks] == ["bad-check-args"], result.checks
    assert ("with_tool.plug is a Tool: it carries no material; whether it reaches its seat is the "
            "opening-too-small lint") in result.checks[0].message, result.checks


def test_no_interference_checks_a_tools_envelope():
    # round 2 revisions: a lid clear of a plug's envelope is no_interference(lid, plug). The plug overlaps the
    # board by 2000mm3 (as the cut removes it): before the cut it fails by that much, after it passes.
    [cut] = build(Interfering()).checks
    assert cut.status == "pass", cut
    [uncut] = build(Uncut()).checks
    assert uncut.status == "fail" and uncut.measured.value == pytest.approx(2000, rel=1e-6), uncut


def test_export_holds_the_cut_body_and_no_tool(tmp_path):
    result = build(WithTool())
    out = export(result, "step", out_dir=tmp_path)
    assert "error" not in out, out
    reader = STEPControl_Reader()
    assert reader.ReadFile(out["files"][0]["path"]) == IFSelect_RetDone
    reader.TransferRoots()
    solids = solids_of(reader.OneShape())
    assert len(solids) == 1
    assert vol(solids[0]) == pytest.approx(BOARD - 2000, rel=1e-6)
    alone = export(result, "step", part="with_tool.plug", out_dir=tmp_path)
    assert alone["error"]["code"] == "needs-body" and "Tool" in alone["error"]["message"], alone


def test_render_draws_no_tool():
    built = build(WithTool()).built
    assert [node.part.path for node, _ in render._bodies(built)] == ["with_tool.side"]


class A(Part):
    def build(self):
        self.base = Box(100 * mm, 50 * mm, 20 * mm)


class Ordered(Assembly):
    """A cut by B, declared first; B cut by C. C removes x 40..45 from B,
    so B's cut body overlaps A in x 45..50, y 15..25, z 0..20 only."""

    def build(self):
        self.a = A()
        self.b = Block().at(55 * mm, 30 * mm, -5 * mm)
        self.c = Box5x50()
        self.c1 = Cut(self.a, by=self.b)
        self.c2 = Cut(self.b, by=self.c)


class Box5x50(Part):
    def build(self):
        self.base = Box(5 * mm, 50 * mm, 50 * mm).at(42.5 * mm, 25 * mm, -10 * mm)


def test_cuts_run_in_dependency_order():
    result = build(Ordered())
    assert result.ok, str(result)
    a, b = result.built.children["a"], result.built.children["b"]
    assert vol(b.body.shape) == pytest.approx(30 ** 3 - 5 * 30 * 30, rel=REL)
    assert vol(a.body.shape) == pytest.approx(BOARD - 5 * 10 * 20, rel=REL)
    assert measure(result, "ordered.c1.removed")["value"]["value"] == pytest.approx(1000, rel=REL)


def _cycle(asm) -> AicadError:
    with pytest.raises(AicadError) as info:
        evaluate(asm)
    return info.value


def test_two_cuts_of_each_other_are_a_cut_cycle():
    class Loop(Assembly):
        def build(self):
            self.side = A()
            self.front = Block().at(55 * mm, 30 * mm, -5 * mm)
            self.c1 = Cut(self.side, by=self.front)
            self.c2 = Cut(self.front, by=self.side)

    err = _cycle(Loop())
    assert err.code == "cut-cycle"
    assert err.message == "cut cycle: loop.side cut by loop.front -> loop.front cut by loop.side", err.message


def test_a_three_step_cut_cycle_names_every_step():
    class Ring(Assembly):
        def build(self):
            self.a = A()
            self.b = Block().at(55 * mm, 30 * mm, -5 * mm)
            self.c = Block().at(60 * mm, 40 * mm, -5 * mm)
            self.c1 = Cut(self.a, by=self.b)
            self.c2 = Cut(self.b, by=self.c)
            self.c3 = Cut(self.c, by=self.a)

    err = _cycle(Ring())
    assert err.code == "cut-cycle"
    assert err.message == ("cut cycle: ring.a cut by ring.b -> ring.b cut by ring.c -> ring.c cut by ring.a"), \
        err.message


class Plate(Part):
    def build(self):
        self.base = Box(10 * mm, 10 * mm, 2 * mm)


class Trimmed(Assembly):
    """The board's +x end trimmed at x = 40 (one new face, outward +x), and a
    plate placed on that face: its placement runs after the cut."""

    def build(self):
        self.side = Board()
        self.end = Plug40()
        self.c1 = Cut(self.side, by=self.end)
        self.cap = Plate().on(self.c1.faces)


class Plug40(Tool):
    def build(self):
        self.base = Box(40 * mm, 80 * mm, 40 * mm).at(60 * mm, 0 * mm, -10 * mm)


def test_a_part_placed_on_the_cut_faces_lands_on_the_new_wall():
    result = build(Trimmed())
    assert result.ok, str(result)
    side = result.built.children["side"]
    assert vol(side.body.shape) == pytest.approx(BOARD - 10 * 50 * 20, rel=REL)
    lo_x, lo_y, lo_z, hi_x, hi_y, hi_z = bounds(result.built.children["cap"].body.shape)
    assert lo_x == pytest.approx(40, abs=1e-6) and hi_x == pytest.approx(42, abs=1e-6)
    assert (lo_y + hi_y) / 2 == pytest.approx(0, abs=1e-6) and (lo_z + hi_z) / 2 == pytest.approx(10, abs=1e-6)


def test_a_tool_that_only_touches_is_no_effect():
    class Touch(Assembly):
        def build(self):
            self.side = A()
            self.front = Block().at(65 * mm, 0 * mm, 0 * mm)  # x 50..80: touches the board's +x face
            self.c1 = Cut(self.side, by=self.front)

    err = _cycle(Touch())
    assert err.code == "no-effect"
    assert err.path == "touch.c1"
    assert err.message == "touch.c1 removes nothing from touch.side: touch.front does not overlap it", err.message


def test_a_tool_that_slices_the_target_in_two_is_invalid_solid_naming_both_volumes():
    class Slicer(Part):
        def build(self):
            self.base = Box(10 * mm, 80 * mm, 40 * mm).at(10 * mm, 0 * mm, -10 * mm)  # x 5..15

    class Sliced(Assembly):
        def build(self):
            self.side = A()
            self.knife = Slicer()
            self.c1 = Cut(self.side, by=self.knife)

    err = _cycle(Sliced())
    assert err.code == "invalid-solid"
    assert err.path == "sliced.c1"
    assert "55000mm³" in err.message and "35000mm³" in err.message, err.message  # x -50..5 and x 15..50


class Post(Part):
    def build(self):
        self.base = Box(10 * mm, 10 * mm, 40 * mm)


POSTS = (-30.0, -10.0, 10.0, 30.0)


class Rack(Assembly):
    """Four posts straddling the board's +y edge (y 20..30, z -10..30): each
    cuts a 10 x 5 x 20mm notch."""

    def build(self):
        self.side = A()
        self.posts = Post().at_each([(x * mm, 25 * mm, -10 * mm) for x in POSTS])
        self.c1 = Cut(self.side, by=self.posts)


def test_a_part_pattern_tool_cuts_a_notch_per_instance():
    rack = Rack()
    built = evaluate(rack)
    assert vol(built.children["side"].body.shape) == pytest.approx(BOARD - 4 * 10 * 5 * 20, rel=REL)
    for i, x in enumerate(POSTS):
        notch = walls(built, rack.c1, f"posts[{i}]")
        assert len(notch) == 3
        assert area(notch) == pytest.approx(2 * 5 * 20 + 10 * 20, rel=REL)  # two cheeks and the back wall
        cx = sum(centroid(f)[0] for f in notch) / 3
        assert cx == pytest.approx(x, abs=1e-6)


class Flush(Assembly):
    """A notch whose tool is flush with the board's bottom (z 0..30): a
    coplanar face, the case to watch for loose faces (OCCT-031)."""

    def build(self):
        self.side = A()
        self.front = Block().at(55 * mm, 30 * mm, 0 * mm)
        self.c1 = Cut(self.side, by=self.front)


def test_a_flush_tool_leaves_one_valid_solid():
    flush = Flush()
    built = evaluate(flush)
    side = built.children["side"].body.shape
    assert len(solids_of(side)) == 1
    assert vol(side) == pytest.approx(BOARD - 2000, rel=REL)
    assert area(walls(built, flush.c1, "front")) == pytest.approx(400, rel=REL)
    bottom = [k.face for k in built.faces(flush.side.base.bottom)]
    assert area(bottom) == pytest.approx(100 * 50 - 100, rel=REL)


class Long(Part):
    def build(self):
        self.base = Box(400 * mm, 50 * mm, 20 * mm)


class Thin(Part):
    def build(self):
        self.base = Box(4 * mm, 10 * mm, 40 * mm)


class Comb(Assembly):
    def build(self):
        self.side = Long()
        self.teeth = Thin().at_each([((-195 + 10 * i) * mm, 25 * mm, -10 * mm) for i in range(40)])
        self.c1 = Cut(self.side, by=self.teeth)


def test_a_forty_instance_pattern_tool_holds_under_a_time_bound():
    start = time.process_time()
    built = evaluate(Comb())
    elapsed = time.process_time() - start
    assert vol(built.children["side"].body.shape) == pytest.approx(400 * 50 * 20 - 40 * 4 * 5 * 20, rel=REL)
    assert elapsed < 20, elapsed


def test_a_cycle_through_a_placement_keeps_the_placement_cycle_wording():
    class Tangle(Assembly):
        def build(self):
            self.side = A()
            self.front = Block()
            self.c1 = Cut(self.side, by=self.front)
            self.front.on(self.c1.faces)  # placed on the faces its own cut makes

    err = _cycle(Tangle())
    assert err.code == "joint-cycle"
    assert err.message == "placement cycle: tangle.front -> tangle.side cut by tangle.front -> tangle.front", \
        err.message


def test_on_feature_reports_the_cut_before_it_runs():
    from aicad.kernel.evaluate import on_feature

    seen = []
    token = on_feature.set(seen.append)
    try:
        box = Corner()
        evaluate(box)
    finally:
        on_feature.reset(token)
    assert box.c1 in seen


# --- fix round 1: paths probed by hand ------------------------------------------------------------------


class Column(Part):
    def build(self):
        self.base = Box(10 * mm, 10 * mm, 40 * mm)


class Row(Assembly):
    """Three columns (x -5..5, 15..25, 35..45; y -5..5; z 0..40) and a
    block at x 5..35, y 0..30, z 0..30 that only touches the outer two:
    `posts[1]` loses x 15..25, y 0..5, z 0..30."""

    def build(self):
        self.posts = Column().at_each([(x * mm, 0 * mm, 0 * mm) for x in (0, 20, 40)])
        self.block = Block().at(20 * mm, 15 * mm, 0 * mm)
        self.c1 = Cut(self.posts[1], by=self.block)


def test_a_pattern_instance_as_target_leaves_its_siblings_unchanged():
    result = build(Row())
    assert result.ok, str(result)
    children = result.built.children
    assert vol(children["posts[1]"].body.shape) == pytest.approx(10 * 10 * 40 - 10 * 5 * 30, rel=REL)
    for sibling in ("posts[0]", "posts[2]"):
        assert vol(children[sibling].body.shape) == pytest.approx(10 * 10 * 40, rel=REL), sibling
    nodes = {c["path"]: c for c in result.tree["children"]}
    assert nodes["row.posts[1]"]["cut_by"] == ["row.c1"]
    assert nodes["row.posts[0]"]["cut_by"] == [] and nodes["row.posts[2]"]["cut_by"] == []
    assert measure(result, "row.c1.removed")["value"]["value"] == pytest.approx(1500, rel=REL)


AT, TURN = (7.0, -3.0, 2.0), 20.0


def _placed(offset):
    """`.at()` arguments putting a child at `offset` in the turned board's frame."""
    o = rot_z(offset, TURN)
    return (AT[0] + o[0]) * mm, (AT[1] + o[1]) * mm, (AT[2] + o[2]) * mm


class TurnedOrdered(Assembly):
    """`Ordered` with every child turned 20deg about the board's origin, so
    the board, the block and the slab keep their relative placements."""

    def build(self):
        self.a = A().at(*_placed((0.0, 0.0, 0.0)), turn=TURN * deg)
        self.b = Block().at(*_placed((55.0, 30.0, -5.0)), turn=TURN * deg)
        self.c = Box5x50().at(*_placed((0.0, 0.0, 0.0)), turn=TURN * deg)
        self.c1 = Cut(self.a, by=self.b)
        self.c2 = Cut(self.b, by=self.c)


class TurnedWorld(Assembly):
    def build(self):
        self.box = TurnedOrdered().at(12 * mm, 5 * mm, 0 * mm, turn=37 * deg)


def test_a_tool_that_is_itself_cut_under_turned_placements():
    result = build(TurnedWorld())
    assert result.ok, str(result)
    box = result.built.children["box"]
    assert vol(box.children["b"].body.shape) == pytest.approx(30 ** 3 - 5 * 30 * 30, rel=REL)
    assert vol(box.children["a"].body.shape) == pytest.approx(BOARD - 5 * 10 * 20, rel=REL)
    assert measure(result, "turned_world.box.c1.removed")["value"]["value"] == pytest.approx(1000, rel=REL)
    assert measure(result, "turned_world.box.c2.removed")["value"]["value"] == pytest.approx(5 * 30 * 30, rel=REL)


def test_bbox_of_a_cut_under_turns():
    """The removed region is x 40..50, y 15..25, z 0..20 in the board's
    frame; the board is turned 20deg at (7, -3, 2) inside `Turned`, which is
    turned 37deg at (12, 5, 0) inside `World`. Its box is that of its eight
    corners carried out by the two placements."""
    result = build(World())
    assert result.ok, str(result)
    corners = []
    for x in (40.0, 50.0):
        for y in (15.0, 25.0):
            for z in (0.0, 20.0):
                p = rot_z((x, y, z), 20.0)
                p = rot_z((p[0] + 7.0, p[1] - 3.0, p[2] + 2.0), 37.0)
                corners.append((p[0] + 12.0, p[1] + 5.0, p[2]))
    box = measure(result, "bbox(world.box.c1)")["value"]
    assert [c["value"] for c in box["min"]] == pytest.approx([min(c[i] for c in corners) for i in range(3)], abs=1e-6)
    assert [c["value"] for c in box["max"]] == pytest.approx([max(c[i] for c in corners) for i in range(3)], abs=1e-6)


def test_a_tangent_tool_is_no_effect():
    """The block (x 50..80, y 25..55, z 10..40) meets the board (x -50..50,
    y -25..25, z 0..20) along one edge only: the line x = 50, y = 25."""

    class Tangent(Assembly):
        def build(self):
            self.side = A()
            self.front = Block().at(65 * mm, 40 * mm, 10 * mm)
            self.c1 = Cut(self.side, by=self.front)

    err = _cycle(Tangent())
    assert err.code == "no-effect"
    assert err.message == "tangent.c1 removes nothing from tangent.side: tangent.front does not overlap it", \
        err.message


class Huge(Part):
    def build(self):
        self.base = Box(200 * mm, 200 * mm, 200 * mm)


def test_a_tool_that_swallows_the_target_is_feature_failed():
    class Swallow(Assembly):
        def build(self):
            self.side = A()
            self.front = Huge()
            self.c1 = Cut(self.side, by=self.front)

    err = _cycle(Swallow())
    assert err.code == "feature-failed"
    assert err.path == "swallow.c1"
    assert err.message.startswith("swallow.c1: swallow.front removes all of swallow.side; a Cut must leave material"), \
        err.message


def test_a_tool_wholly_inside_its_target_leaves_a_void():
    """Built as asked (spec §3.1): a 10mm cube inside the board, x -5..5,
    y -5..5, z 5..15, leaves one solid with a closed cavity (and an
    `internal-void` warning: `test_m2d_final_review_geometry.py`)."""

    class Cube(Part):
        def build(self):
            self.base = Box(10 * mm, 10 * mm, 10 * mm)

    class Hollowed(Assembly):
        def build(self):
            self.side = A()
            self.core = Cube().at(0 * mm, 0 * mm, 5 * mm)
            self.c1 = Cut(self.side, by=self.core)

    built = evaluate(Hollowed())
    side = built.children["side"].body.shape
    assert len(solids_of(side)) == 1
    assert vol(side) == pytest.approx(BOARD - 10 ** 3, rel=REL)
