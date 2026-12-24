"""The small gaps from the test objects (2026-10-27): a pattern's batch that fell back to one instance at a time
says so (LEGO findings 4); a bought part's BOM row carries the material it names (LEGO 6); moulded and SLS parts are
made parts (tire 7); a part's colour reaches the renders, the STEP and the BOM (LEGO 5); a clip's blind M3 tap is
drilled 0.5·D past its thread (the router's buildability item 5)."""
from pathlib import Path
from types import SimpleNamespace

import pytest

from aicad import Assembly, Box, Cylinder, Part, Pose, build, deg, mm
from aicad.colour import ColourError, colour_of, parse, rgb
from aicad.fab.bom import bom_csv, bom_md
from aicad.kernel import feature_apply
from aicad.kernel.fab_bom import bom_rows
from aicad.kernel.tagged import KernelOpError
from aicad.kits.wiring import clip_rules as clr
from aicad.kits.wiring.clip_catalogue import CLIPS

# --- the batch's fallback ----------------------------------------------------------------------------------------


class Studs(Part):
    process = "cnc"

    def build(self):
        self.body = Box(40 * mm, 10 * mm, 5 * mm)
        self.studs = Cylinder(2 * mm, 3 * mm).at_each([(x * mm, 0 * mm, 5 * mm) for x in (-12, 0, 12)])


class Rings(Part):
    """Two posts turned about their own axes, joined by a bar (as `tests/kernel/test_revolve.py`'s)."""

    def build(self):
        from aicad import Datum, Revolve, Sketch

        self.axial = Datum.frame(normal="-y")
        self.bar = Box(30 * mm, 1 * mm, 1 * mm).at(0 * mm, 0 * mm, -0.5 * mm)
        self.posts = Revolve(Sketch.rect(3 * mm, 5 * mm).on(self.axial).at_each(
            [Pose(-10 * mm, 0 * mm), Pose(10 * mm, 0 * mm, turn=90 * deg)]), offset=-1.5 * mm)


def _notes(result, code="batch-fallback"):
    return [d for d in result.diagnostics if d.code == code]


def test_a_batch_that_falls_back_leaves_an_info_note_with_both_times(monkeypatch):
    assert not _notes(build(Studs(), checks=False))  # the batch joined them: nothing to say

    def failing(*_args, **_kwargs):
        raise KernelOpError("studs", "the batch's boolean failed")

    monkeypatch.setattr(feature_apply, "_apply_batch", failing)
    result = build(Studs(), checks=False)
    assert result.ok
    [note] = _notes(result)
    assert note.level == "info" and note.path.endswith("studs"), note
    assert "its 3 instances' one boolean failed (feature-failed: " in note.message
    assert "the batch took " in note.message and "s and the fallback " in note.message, note.message


def test_a_revolve_batch_that_falls_back_says_so_too(monkeypatch):
    def failing(*_args, **_kwargs):
        raise KernelOpError("rings", "the batch's fuse failed")

    monkeypatch.setattr(feature_apply, "_fuse_batch", failing)
    result = build(Rings(), checks=False)
    assert result.ok
    [note] = _notes(result)
    assert "its 2 instances' one boolean failed" in note.message


def test_a_fallback_that_fails_too_reports_the_fault_not_the_note(monkeypatch):
    def failing(*_args, **_kwargs):
        raise KernelOpError("studs", "the batch's boolean failed")

    monkeypatch.setattr(feature_apply, "_apply_batch", failing)
    monkeypatch.setattr(feature_apply, "fuse", failing)
    result = build(Studs(), checks=False)
    assert not result.ok and not _notes(result)


# --- colours -----------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("value, name, hexed", [
    ("#c91a09", "#C91A09", "#C91A09"),
    ("#fa0", "#FFAA00", "#FFAA00"),
    ("red", "red", "#FF0000"),
    ("Dark  Grey", "Dark Grey", "#A9A9A9"),
    ("LEGO bright red #C91A09", "LEGO bright red", "#C91A09"),
])
def test_a_colour_reads_in_each_form(value, name, hexed):
    assert parse(value) == (name, hexed)


@pytest.mark.parametrize("value", ["crimson-ish", "#12345", "", "red #GGGGGG", 7, ("#FFFFFF",)])
def test_anything_else_is_bad_colour(value):
    with pytest.raises(ColourError) as err:
        parse(value)
    assert err.value.code == "bad-colour" and "#RRGGBB" in err.value.message


class Red(Part):
    process = "cnc"
    colour = "red"

    def build(self):
        self.body = Box(10 * mm, 10 * mm, 10 * mm)


class Plain(Part):
    process = "cnc"

    def build(self):
        self.body = Box(10 * mm, 10 * mm, 10 * mm)


class Painted(Assembly):
    colour = "#00FF00"

    def build(self):
        self.red = Red()
        self.kid = Plain().at(20 * mm, 0 * mm, 0 * mm)  # its owner's green
        self.blue = Plain(colour="blue").at(40 * mm, 0 * mm, 0 * mm)


def test_a_colour_is_its_own_else_its_owners(tmp_path):
    r = build(Painted(), checks=False)
    assert r.ok
    by = {n.part.path.split(".")[-1]: colour_of(n.part) for n, _ in r.built.bodies()}
    assert by == {"red": "red", "kid": "#00FF00", "blue": "blue"}, by


def test_a_bad_colour_stops_the_build_at_its_class():
    class Bad(Part):
        colour = "rouge"

        def build(self):
            self.body = Box(10 * mm, 10 * mm, 10 * mm)

    r = build(Bad(), checks=False)
    assert not r.ok
    [d] = [d for d in r.diagnostics if d.level == "error"]
    assert d.code == "bad-colour" and "rouge" in d.message and d.source is not None, d


def test_the_render_draws_a_parts_colour_and_the_palette_otherwise():
    from aicad.kernel.render_scene import PALETTE, _body_colour

    assert _body_colour(SimpleNamespace(part=Red()), 3) == (255, 0, 0)
    assert _body_colour(SimpleNamespace(part=Plain()), 3) == PALETTE[3]


def test_a_render_of_a_coloured_part_is_that_colour():
    import io

    from PIL import Image

    from aicad.kernel.render import render

    r = build(Red(), checks=False)
    [view] = render(r, views=("top",), size=(200, 150))
    img = Image.open(io.BytesIO(view.png)).convert("RGB")
    red, green, blue = img.getpixel((100, 75))
    assert red > 120 and red > 2 * green and red > 2 * blue, (red, green, blue)


def test_the_step_carries_a_parts_colour_else_its_processs(tmp_path):
    from aicad.kernel.xcaf import process_colours, read_back, write_xcaf

    r = build(Painted(), checks=False)
    path = tmp_path / "painted.step"
    write_xcaf(r.built, None, path, r.profile)
    found = sorted({n.colour for n in read_back(path).walk() if n.colour is not None})
    assert found == ["#0000FF", "#00FF00", "#FF0000"], found
    assert process_colours()["cnc"] not in found


# --- the BOM: bought materials, colours, moulded and SLS parts ---------------------------------------------------


class Brick(Part):
    process = "none"
    material = "abs"
    designation = "LEGO 3001 Brick 2 x 4"
    bought_source = "LEGO"

    def build(self):
        self.body = Box(31.8 * mm, 15.8 * mm, 9.6 * mm)


class Inherits(Part):  # bought, its material only its owner's: the BOM leaves it blank
    process = "none"
    designation = "a bought block"
    bought_source = "a catalogue"

    def build(self):
        self.body = Box(5 * mm, 5 * mm, 5 * mm)


class Moulded(Part):
    process = "mould"
    material = "abs"
    pull_direction = (0, 0, 1)

    def build(self):
        self.body = Box(30 * mm, 20 * mm, 10 * mm)


class Sintered(Part):
    process = "sls"
    material = "pa12"

    def build(self):
        self.body = Box(10 * mm, 10 * mm, 4 * mm)


class Kit(Assembly):
    material = "aluminium_6061"

    def build(self):
        self.reds = Brick(colour="Red #C91A09").at_each([Pose(x * mm, 0 * mm, 0 * mm) for x in (0, 40)])
        self.white = Brick(colour="white").at(80 * mm, 0 * mm, 0 * mm)
        self.block = Inherits().at(0 * mm, 40 * mm, 0 * mm)
        self.shell = Moulded().at(0 * mm, 80 * mm, 0 * mm)
        self.sinter = Sintered().at(0 * mm, 120 * mm, 0 * mm)


@pytest.fixture(scope="module")
def kit():
    r = build(Kit(), checks=False)
    assert r.ok, [d.message for d in r.diagnostics if d.level == "error"]
    return r


def test_a_bought_row_carries_the_material_its_part_names(kit):
    rows, _ = bom_rows(kit, kit.profile)
    bricks = [r for r in rows if r.designation == "LEGO 3001 Brick 2 x 4"]
    assert {r.material for r in bricks} == {"abs"}
    [block] = [r for r in rows if r.designation == "a bought block"]
    assert block.material == ""  # the kit's 6061 says what its made parts are, not what a bought one is


def test_alike_bought_parts_of_two_colours_are_two_rows(kit):
    rows, _ = bom_rows(kit, kit.profile)
    bricks = sorted((r.colour, r.qty, r.used_on) for r in rows if r.designation == "LEGO 3001 Brick 2 x 4")
    assert bricks == [("Red", 2, "reds"), ("white", 1, "white")], bricks
    head = bom_csv(rows).splitlines()[0].split(",")
    assert head[5:7] == ["material", "colour"]
    md = bom_md(rows, {})
    bought = md[md.index("## Bought parts"):md.index("## Fasteners")]
    assert "| colour |" in bought and "| Red |" in bought
    made = md[md.index("## Made parts"):md.index("## Bought parts")]
    assert "colour" not in made  # no made part has one: no column


def test_moulded_and_sintered_parts_are_made_parts_with_their_files(kit):
    rows, _ = bom_rows(kit, kit.profile)
    made = {r.used_on: r for r in rows if r.kind == "made"}
    assert set(made) == {"shell", "sinter"}, made
    assert made["shell"].process == "mould" and made["shell"].stock == "30 x 20 x 10 mm, moulded"
    assert made["shell"].file.endswith("-shell.step") and made["shell"].frame is None
    assert made["sinter"].stock.endswith(", printed") and made["sinter"].file.endswith("-sinter.stl")


def test_the_pack_writes_the_moulded_and_sintered_parts_files(kit, tmp_path):
    from aicad.kernel.fab_bom import bom_build
    from aicad.kernel.shop_frame import write_parts

    bom = bom_build(kit, kit.profile)
    reps = {bom.members[r.id][0]: r.id for r in bom.rows if r.kind == "made"}
    written = {f.name for _, _, f in write_parts(kit.built, reps, tmp_path, kit.profile)}
    want = {r.file.removeprefix("parts/") for r in bom.rows if r.kind == "made"}
    assert want <= written, (want, written)


def test_made_parts_of_two_colours_are_two_rows():
    class Pair(Assembly):
        def build(self):
            self.a = Plain(colour="red")
            self.b = Plain(colour="blue").at(20 * mm, 0 * mm, 0 * mm)
            self.c = Plain(colour="red").at(40 * mm, 0 * mm, 0 * mm)

    r = build(Pair(), checks=False)
    rows, _ = bom_rows(r, r.profile)
    made = sorted((m.colour, m.qty) for m in rows if m.kind == "made")
    assert made == [("blue", 1), ("red", 2)], made


# --- a clip's blind tap ------------------------------------------------------------------------------------------


def _tapped(wall):
    plan = clr.mount_plan(CLIPS["HT_MB4A"], "screw", None, "cnc", wall, allowance=0.2, suggest=False)
    [cyl] = [s for s in plan.shapes if hasattr(s, "d")]
    return plan, -cyl.bottom


def test_a_clips_blind_tap_is_drilled_half_a_diameter_past_its_thread():
    plan, drilled = _tapped(12.0)
    assert plan.engagement == pytest.approx(6.0) and drilled == pytest.approx(7.5)  # M3: 2·d of thread, 0.5·D more
    assert plan.thread[1] == pytest.approx(6.0)  # the screw's tip stops at the thread, not the drill
    assert "6mm of thread in a hole drilled 7.5mm" in plan.words


def test_a_wall_too_thin_for_the_relief_is_drilled_through():
    plan, drilled = _tapped(8.0)  # 7.5mm would leave 0.5mm, under Hubs' wall: through
    assert plan.engagement == pytest.approx(6.0) and drilled == pytest.approx(8.0)
    assert "drilled through" in plan.words
    plan, drilled = _tapped(9.0)  # 1.5mm left: blind
    assert drilled == pytest.approx(7.5)
    plan, drilled = _tapped(5.0)  # thinner than the thread: tapped through, as before
    assert plan.engagement == pytest.approx(5.0) and drilled == pytest.approx(5.0) and "drilled" not in plan.words


# --- LEGO colours ------------------------------------------------------------------------------------------------


def test_a_layout_makes_a_pattern_per_class_and_colour():
    from tests.helpers import example_lib

    with example_lib(Path(__file__).parent.parent / "examples" / "lego"):
        from lib.lego import Brick1x2, Brick1x4, Layout

    lay = Layout(base_colour="Green")
    lay.add(Brick1x4, 0, 0, 0, colour="Red")
    lay.add(Brick1x4, 0, 1, 0, colour="White")
    lay.add(Brick1x4, 0, 2, 0, colour="Red")
    lay.add(Brick1x2, 0, 3, 0, colour="Red")

    class Model(Assembly):
        def build(self):
            lay.place(self)

    r = build(Model(), checks=False)
    assert r.ok
    by = {path.split("[")[0]: colour_of(n.part) for n, _ in r.built.bodies() for path in [n.part.path.split(".")[-1]]}
    assert by == {"base": "Green #237841", "brick1x4s_red": "Red #C91A09", "brick1x4s_white": "White #FFFFFF",
                  "brick1x2s": "Red #C91A09"}, by
    assert rgb(by["brick1x4s_red"]) == (0xC9, 0x1A, 0x09)
    with pytest.raises(ColourError):
        lay.add(Brick1x2, 4, 0, 0, colour="Chartreuse-ish")


def test_a_turned_pattern_keeps_its_colour():
    class Model(Assembly):
        def build(self):
            self.reds = Red().at_each([Pose(x * mm, 0 * mm, 0 * mm, 90 * deg) for x in (0, 20)])

    r = build(Model(), checks=False)
    assert {colour_of(n.part) for n, _ in r.built.bodies()} == {"red"}
