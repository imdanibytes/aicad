"""What a tester of 0.1.0 found: a placed bolt's step in `build-order.md` (its BOM row named, "put through" its
clearance holes, not "slid along" them), `build_order(base=)` keeping the frame still in an exploded view, and a
built-in `tpu`."""
import pytest

from aicad import (M4, M4_HEATSET, Assembly, Box, Cylinder, Datum, Extrude, Holes, Part, Revolve, Sketch, build,
                   build_order, g, hole, mm, screw_fits)
from aicad.explode import ExplodeNode, ExplodeStep, level_offsets, offsets
from aicad.parts import Screw


class Base(Part):
    material = "pla"
    process = "fdm"

    def build(self):
        self.body = Box(120 * mm, 40 * mm, 10 * mm)
        self.taps = Holes(hole.insert(M4_HEATSET), 10 * mm,
                          at=[(-50 * mm, -10 * mm), (-50 * mm, 10 * mm)]).through(self.body.top)


class Block(Part):
    material = "pla"
    process = "fdm"

    def build(self):
        self.body = Box(10 * mm, 40 * mm, 20 * mm)
        self.holes = Holes(hole.clearance(M4), 20 * mm, at=[(0 * mm, -10 * mm), (0 * mm, 10 * mm)]).through(
            self.body.top)


class Pad(Part):
    material = "pla"
    process = "fdm"

    def build(self):
        self.body = Box(5 * mm, 40 * mm, 15 * mm)


class Vise(Assembly):
    def build(self):
        self.base = Base()
        self.thrust_block = Block().at(-50 * mm, 0 * mm, 10 * mm)
        self.pad = Pad().at(50 * mm, 0 * mm, 10 * mm)
        self.screw_l = Screw("ISO 4762 M4", 30 * mm).at(-50 * mm, -10 * mm, 30 * mm, axis="-z")
        self.screw_r = Screw("ISO 4762 M4", 30 * mm).at(-50 * mm, 10 * mm, 30 * mm, axis="-z")

    def checks(self):
        yield screw_fits(M4, 30 * mm, through=self.thrust_block.holes, into=self.base.taps)
        yield build_order(self)


def test_a_placed_bolts_steps_name_its_row_and_say_it_is_put_through(tmp_path):
    from aicad.kernel.fab_export import export_fab

    result = build(Vise(), level="heavy")
    assert result.ok, str(result)
    export_fab(result, tmp_path)
    text = (tmp_path / "fab" / "build-order.md").read_text()
    block = next(x for x in text.splitlines() if " thrust_block (" in x)
    assert "screws 2 x B" in block and " x ?" not in text, text  # the placed bolts' own row, not an unknown
    bolts = next(x for x in text.splitlines() if "screw_l" in x)
    assert "put through thrust_block" in bolts and "slid along" not in bolts, text


def test_a_base_that_is_not_a_child_is_refused():
    class Other(Vise):
        def checks(self):
            yield build_order(self, base=Pad())

    result = build(Other(), level="heavy")
    assert any(not c.passed and "build_order(base=) is one of this assembly's direct children" in c.message
               for c in result.checks), str(result)


def _bench_first(base=None):
    """A jaw put together on the bench goes on first (step 1); the frame goes on under it, off along -z."""
    up, down = (0.0, 0.0, 1.0), (0.0, 0.0, -1.0)
    steps = (ExplodeStep("jaw", direction=up, travel=30.0, supports=(), extent=20.0),
             ExplodeStep("frame", direction=down, travel=40.0, supports=("jaw",), extent=20.0),
             ExplodeStep("pad", direction=up, travel=10.0, supports=("frame",), extent=5.0))
    return ExplodeNode("vise", steps=steps, base=base)


def test_build_order_base_keeps_the_frame_still_and_moves_the_rest_back():
    plain, _ = level_offsets(_bench_first())
    assert "jaw" not in plain and plain["frame"][2] < 0  # step 1 stays, the frame flies off below it
    based, skipped = level_offsets(_bench_first("frame"))
    assert "frame" not in based and skipped == []
    for name in ("jaw", "pad"):  # the same picture, seen from the frame
        want = tuple(a - b for a, b in zip(plain.get(name, (0.0, 0.0, 0.0)), plain["frame"]))
        assert based[name] == pytest.approx(want)
    world, _ = offsets([_bench_first("frame")])
    assert world["vise.frame"] == (0.0, 0.0, 0.0)


def test_a_base_that_would_not_move_changes_nothing():
    assert level_offsets(_bench_first("jaw")) == level_offsets(_bench_first())


def test_an_unknown_base_is_bad_render_args():
    from aicad.errors import AicadError

    with pytest.raises(AicadError) as exc:
        level_offsets(_bench_first("bench"))
    assert exc.value.code == "bad-render-args"


def test_a_plan_record_keeps_its_base():
    from aicad.kernel.build_order import Plan, _plain_plan, orders_of
    from aicad.checks import CheckResult

    plan = Plan("vise", (), True, False, None, 1, base="frame")
    check = CheckResult("build_order", "vise", "pass", "", measured=_plain_plan(plan))
    assert orders_of([check])[0].base == "frame"
    plain = Plan("vise", (), True, False, None, 1)
    assert _plain_plan(plain) == ("build_order", "vise", True, False, 1, (), ())  # unchanged without a base


def test_tpu_is_built_in():
    from aicad.materials import density, known

    assert known("tpu") and density("tpu") == pytest.approx(1.22)


def test_a_shouldered_bearing_bores_fit_is_on_its_seat_not_the_lip():
    from aicad.drawing.callouts import hole_text
    from aicad.fab.tables import HoleCall

    call = HoleCall("bore", "bore", 20.0, None, seats=(("cyl", 22.0, 7.0, None),), fit="H7", nominal=22.0)
    text, gaps = hole_text(call)
    assert text == "⌀20 THRU, ⌴ ⌀22 H7 (+0.021/0) ↧7" and gaps == [], text
    plain = HoleCall("bore", "bore", 8.0, None, fit="H7", nominal=8.0)
    assert hole_text(plain)[0] == "⌀8 H7 (+0.015/0) THRU"


def test_a_bom_md_says_none_in_the_model_in_a_line():
    from aicad.fab.bom import Row, bom_md

    rows = [Row("F01", "fastener", "washers: 0, none in the model", 0, "each", "", "", "", "", "", "model")]
    md = bom_md(rows, {})
    assert "| F01 |" not in md and "None in the model: washers." in md, md


def test_a_ball_bearing_by_number_or_spec_alike():
    from aicad.kits.mech import BallBearing
    from aicad.kits.mech.catalogue.data import B608

    assert hole.bore("608", shoulder=True).segments == hole.bore(B608, shoulder=True).segments
    assert BallBearing(B608).spec == BallBearing("608").spec


def test_a_pose_has_u_and_v_and_says_so_for_x():
    from aicad import Pose

    with pytest.raises(AttributeError) as exc:
        Pose(1 * mm, 2 * mm).x
    assert "pose.u" in str(exc.value)


class Camera(Part):
    """A payload built around, not supplied."""

    reference = True
    weighs = 900 * g
    weighs_at = (10 * mm, 0 * mm, 40 * mm)

    def build(self):
        self.body = Box(130 * mm, 80 * mm, 100 * mm)


class Tray(Part):
    material = "aluminium_6061"
    process = "cnc"

    def build(self):
        self.body = Box(150 * mm, 90 * mm, 6 * mm)


class Rig(Assembly):
    def build(self):
        self.tray = Tray()
        self.camera = Camera().at(0 * mm, 0 * mm, 6 * mm)


def test_a_reference_part_weighs_what_it_is_given_at_its_given_centre():
    from aicad.kernel.mass import mass_and_centre

    result = build(Rig())
    assert result.ok, str(result)
    grams, centre = mass_and_centre([result.built.children["camera"]], result.profile)
    assert grams == pytest.approx(900) and centre == pytest.approx((10, 0, 46), abs=1e-6)
    tray = mass_and_centre([result.built.children["tray"]], result.profile)[0]
    assert mass_and_centre([result.built], result.profile)[0] == pytest.approx(900 + tray)


def test_a_reference_part_is_an_r_row_with_no_process_not_made_or_bought():
    from aicad.kernel.fab_bom import bom_build
    from aicad.process import process_of

    result = build(Rig())
    assert process_of(Camera(), result.profile).value == "none"
    bom = bom_build(result, result.profile)
    refs = [r for r in bom.rows if r.kind == "reference"]
    assert [r.id for r in refs] == ["R01"] and "reference, not supplied" in refs[0].note and "900g" in refs[0].note
    assert all(r.kind == "reference" or "camera" not in r.used_on for r in bom.rows)
    assert [p for p, row in bom.row_of.items() if row.id == "R01"] == ["rig.camera"], bom.row_of


def test_a_reference_class_attribute_is_read_without_recording_a_broken_part():
    class Broken(Part):
        def build(self):
            self.body = Cylinder(40 * mm, 30 * mm)
            self.axial = Datum.axial("+z")
            self.cut = Revolve(Sketch.rect(25 * mm, 12 * mm).on(self.axial, offset=(0 * mm, 15 * mm)), cut=True)

    result = build(Broken())  # the sketch crosses its axis: a diagnostic, not an exception from the part's tree
    assert not result.ok and any(d.code == "invalid-sketch" for d in result.diagnostics), str(result)


def test_an_o_ring_is_sourced_to_its_size_standard():
    from aicad.kernel.fab_bom import _spec_source
    from aicad.kits.fluid.seals import QUAD, SIZES, Gland, ORing, oring, xring

    ring = ORing(Gland(oring(17.4 * mm, 2 * mm), "piston", 20 * mm))
    assert ring.bought_source is SIZES and "ISO 3601-1" in _spec_source(ring)
    assert ORing(Gland(xring(20 * mm, 2.62 * mm), "piston", 25 * mm)).bought_source is QUAD


class Dome(Part):
    material = "aluminium_6061"
    process = "cnc"

    def build(self):
        self.body = Cylinder(40 * mm, 30 * mm)
        self.axial = Datum.axial("+z")
        cap = Sketch.path((0 * mm, 10 * mm)).arc_to((20 * mm, 30 * mm), centre=(0 * mm, 30 * mm)).line_to(
            (0 * mm, 30 * mm)).close()
        self.cavity = Revolve(cap.on(self.axial), cut=True)


def test_a_dome_cavity_is_located_and_sized_on_its_drawing(tmp_path):
    from aicad.kernel.fab_export import export_fab

    result = build(Dome(), level="heavy")
    assert result.ok, str(result)
    export_fab(result, tmp_path)
    gaps = (tmp_path / "fab" / "GAPS.md").read_text()
    assert "dome.cavity" not in gaps, gaps  # its mouth's diameter and its depth by an ordinate


def test_a_hole_id_with_no_room_beside_its_hole_goes_out_on_a_leader():
    from aicad.drawing.dimension import LabelMark
    from aicad.drawing.model import Seg, Text
    from aicad.drawing.place import place_marks

    steps = [x * 1.5 for x in range(-6, 7) if abs(x * 1.5) > 2.5]  # lines all round the hole, where its id would go
    lines = [Seg((41.0, 50.0 + d), (59.0, 50.0 + d)) for d in steps] + [Seg((50.0 + d, 41.0), (50.0 + d, 59.0))
                                                                         for d in steps]
    got = place_marks((0.0, 0.0, 100.0, 100.0), [LabelMark((50.0, 50.0), "B1", 2.0)], (0.0, 0.0), 1.0, lines=lines,
                      name="front")
    assert not any(n.startswith("not placed") for n in got.notes), got.notes
    assert any(isinstance(p, Text) and p.text == "B1" for p in got.prims)
    assert any(isinstance(p, Seg) and p.kind == "dim" and abs(abs(p.a[0] - 50) + abs(p.a[1] - 50) - 2.0) < 1e-6
               for p in got.prims)  # its leader starts on its circle


@pytest.mark.parametrize("lens", [4 * mm, 24 * mm])
def test_min_wall_fails_a_thin_plate_with_holes_through_its_middle(lens):
    from aicad import M3, Length, clearance, min_wall

    class Mount(Part):
        process = "fdm"
        material = "pla"
        wall: Length = 0.5 * mm

        def build(self):
            self.plate = Box(42 * mm, 42 * mm, self.wall)
            self.lens = Holes(lens, at=[(0 * mm, 0 * mm)]).through(self.plate.top)
            self.screws = Holes(clearance(M3), at=[(i * 16 * mm, j * 16 * mm) for i in (-1, 1) for j in (-1, 1)]
                                ).through(self.plate.top)

        def checks(self):
            yield min_wall(1 * mm)

    result = build(Mount())
    check = next(c for c in result.checks if c.name == "min_wall")
    assert check.status == "fail" and "0.5mm" in check.message, check


def test_a_wrong_argument_to_aicad_is_a_coded_diagnostic_naming_what_it_takes():
    from aicad import M4

    class OnHoles(Part):
        def build(self):
            self.body = Box(40 * mm, 40 * mm, 10 * mm)
            self.h = Holes(5 * mm, at=[(0 * mm, 0 * mm)], on=self.body.top)

    class DeepTap(Part):
        def build(self):
            self.body = Box(40 * mm, 40 * mm, 10 * mm)
            self.h = Holes(hole.tapped(M4, depth=8 * mm), at=[(0 * mm, 0 * mm)]).through(self.body.top)

    for part, said in ((OnHoles(), "Holes() got an unexpected keyword argument 'on'; it takes Holes(diameter, "),
                       (DeepTap(), "tapped() got an unexpected keyword argument 'depth'; it takes tapped(screw, ")):
        result = build(part)
        (d,) = [d for d in result.diagnostics if d.level == "error"]
        assert d.code == "bad-call-args" and d.message.startswith(said) and "test_tester_feedback" in d.source, d


def test_a_check_called_with_too_few_arguments_fails_as_bad_check_args():
    from aicad import no_interference

    class Pair(Assembly):
        def build(self):
            self.a = Pad()
            self.b = Pad().at(20 * mm, 0 * mm, 0 * mm)

        def checks(self):
            yield no_interference(self)

    result = build(Pair())
    (c,) = [c for c in result.checks if c.name == "no_interference"]
    assert c.status == "fail" and "missing 1 required positional argument: 'b'" in c.message and \
        "no_interference(a, b, *more, allow=None, name=None)" in c.message, c


class Lattice(Part):
    """A plate cut through by 76 triangles: more corner values along each edge than any scale spaces apart."""

    material = "aluminium_6061"
    process = "cnc"

    def build(self):
        self.body = Box(249 * mm, 184 * mm, 12 * mm)
        pts = [((-110 + 22 * i + 3 * (j % 2)) * mm, (-75 + 22 * j + 1.5 * i) * mm) for i in range(11)
               for j in range(7)][:76]
        self.cells = Extrude(Sketch.polygon(points=[(-7 * mm, -6 * mm), (7 * mm, -6 * mm), (0 * mm, 7 * mm)])
                             .on(self.body.top).at_each(pts), 12 * mm, cut=True)


def test_a_lattice_too_dense_for_ordinates_is_dimensioned_by_a_table():
    from aicad.drawing.kernel.drawing import part_drawing

    r = build(Lattice(), checks=False)
    sheet, notes = part_drawing(r, "lattice", r.profile, sheet="A3")  # was refused: not even 1:50 held them
    assert sheet.size == "A3"
    # every cell located and sized, though its edges could not hold their ordinates
    assert not [n for n in notes if n.startswith("not placed")] and not sheet.findings
    assert "table" in {r["placed"] for r in sheet.auto}


def test_no_interference_of_several_parts_checks_each_pair():
    from aicad import no_interference

    class Row(Assembly):
        def build(self):
            self.a = Pad()
            self.b = Pad().at(20 * mm, 0 * mm, 0 * mm)
            self.c = Pad().at(2 * mm, 0 * mm, 0 * mm)  # overlaps a

        def checks(self):
            yield no_interference(self.a, self.b, self.c)

    result = build(Row())
    got = {c.name: c.status for c in result.checks if c.name.startswith("no_interference")}
    assert len(got) == 3 and sorted(got.values()) == ["fail", "pass", "pass"], got


def test_an_old_design_guides_name_says_which_skills_took_it_over():
    from aicad.skills import GUIDES, UnknownSkillError, skill

    with pytest.raises(UnknownSkillError, match="'woodwork-casework' was a design guide.*aicad skill making-joints"):
        skill("woodwork-casework")
    for names in GUIDES.values():
        for name in names:
            assert skill(name).name == name


class Cleat(Part):
    material = "oak"
    process = "cnc"
    grain = "x"

    def build(self):
        self.body = Box(200 * mm, 30 * mm, 15 * mm)


def test_a_parts_grain_is_set_by_its_call_and_keys_its_cache():
    from aicad.cache import part_key
    from aicad.kits.wood.wood_rules import grain_axis
    from aicad.profile import Profile

    across = Cleat(grain="y")
    assert grain_axis(across, (200, 30, 15))[0] == 1 and grain_axis(Cleat(), (200, 30, 15))[0] == 0
    assert part_key(across, Profile()) != part_key(Cleat(), Profile())
    assert "grain" not in Cleat(grain="x").__dict__  # the class's own: no external state


def test_wood_checks_on_an_assembly_with_no_glued_joint_declares_none():
    from aicad.kits import wood

    class Hinged(Assembly):
        def build(self):
            self.a = Cleat()
            self.b = Cleat().at(0 * mm, 40 * mm, 0 * mm)

        def checks(self):
            yield from wood.checks(self)

    result = build(Hinged())
    assert result.ok and not [c for c in result.checks if c.status == "fail"], str(result)


def test_a_frame_made_inline_to_place_a_child_is_the_assemblys_named_for_the_child():
    from aicad import Datum

    class Two(Assembly):
        def build(self):
            self.a = Pad()
            self.b = Pad().on(Datum.frame(at=(30 * mm, 0 * mm, 0 * mm), normal="+x"))
            self.c = Pad().on(Datum.frame(at=(60 * mm, 0 * mm, 0 * mm)))

    result = build(Two())
    assert result.ok, str(result)
    root = Two()
    root.record()
    assert root.b_frame._owner is root and root.c_frame._owner is root


def test_a_built_in_kit_named_in_project_kits_is_passed_over(tmp_path):
    from aicad.settings import import_project_kits

    import_project_kits(["wood", "mech"], tmp_path, "project.toml")
    with pytest.raises(Exception, match="woood: ModuleNotFoundError.*the built-in kits load by themselves"):
        import_project_kits(["woood"], tmp_path, "project.toml")
