"""M2d Task 8, the discoverability and friction sweep: one test per fixed
friction item (`docs/superpowers/friction-log.md`), named after it."""
import shutil
from io import BytesIO
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from aicad import Box, Part, build, mm
from aicad.cli import main
from aicad.errors import AicadError

FIXTURES = Path(__file__).parent / "fixtures" / "projects"


@pytest.fixture
def enclosure(tmp_path, monkeypatch) -> Path:
    root = Path(shutil.copytree(FIXTURES / "enclosure", tmp_path / "enclosure"))
    monkeypatch.chdir(root)
    return root


def _run(capsys, *argv) -> tuple[int, str]:
    code = main(list(argv))
    out, _ = capsys.readouterr()
    return code, out


class Cube(Part):
    def build(self):
        self.body = Box(20 * mm, 20 * mm, 20 * mm)


@pytest.fixture(scope="module")
def cube():
    result = build(Cube())
    assert result.built is not None
    return result


def _hatched(view) -> int:
    from aicad.kernel.render import HATCH

    pixels = np.asarray(Image.open(BytesIO(view.png)).convert("RGB")).astype(int)
    return int(np.all(np.abs(pixels - np.array(HATCH)) <= 12, axis=2).sum())


# --- 22, 45: a section has its own file and keeps the plain views -----------------------------------------


def test_22_a_section_writes_its_own_file_and_keeps_the_plain_view(enclosure, capsys):
    code, out = _run(capsys, "render", "parts/enclosure.py", "--views", "iso", "--size", "160x120")
    assert code == 0, out
    plain = (enclosure / "out" / "enclosure-iso.png").read_bytes()
    code, out = _run(capsys, "render", "parts/enclosure.py", "--views", "iso", "--size", "160x120",
                     "--section", "xz")
    assert code == 0, out
    assert (enclosure / "out" / "enclosure-iso.png").read_bytes() == plain
    section = enclosure / "out" / "enclosure-iso-section-xz.png"
    assert section.is_file() and str(section) in out
    code, out = _run(capsys, "render", "parts/enclosure.py", "--views", "front", "--size", "160x120",
                     "--section", "xz:1.5mm", "--flip")
    assert code == 0, out
    assert (enclosure / "out" / "enclosure-front-section-xz-1.5mm-flip.png").is_file()


def test_22_the_render_help_names_the_planes_and_the_side_shown(capsys):
    with pytest.raises(SystemExit):
        main(["render", "--help"])
    out = capsys.readouterr().out
    text = " ".join(out.split())
    for words in ("xy", "yz", "xz", "faces the camera", "--flip", "along+x", "from+x-y+z",
                  "-section-"):
        assert words in text, words


# --- 46: every view looks at the cut; a plane that misses is refused ------------------------------------------


@pytest.mark.parametrize("view", ["iso", "front", "back", "left", "right"])
def test_46_every_view_looks_at_the_cut_face(cube, view):
    from aicad.kernel.render import render

    plane = "xz" if view in ("iso", "front", "back") else "yz"
    (shown,) = render(cube, views=(view,), size=(200, 150), section={"plane": plane, "offset": 0})
    assert _hatched(shown) > 500, view


def test_46_flip_shows_the_outside_of_what_is_left(cube):
    from aicad.kernel.render import render

    (shown,) = render(cube, views=("front",), size=(200, 150), section={"plane": "xz", "offset": 0, "flip": True})
    assert _hatched(shown) == 0


def test_46_a_plane_that_misses_every_body_is_refused(cube):
    from aicad.kernel.render import render

    with pytest.raises(AicadError) as err:
        render(cube, views=("iso",), size=(200, 150), section={"plane": "xy", "offset": 50})
    assert err.value.code == "bad-render-args"
    assert "misses" in str(err.value) and "z" in str(err.value) and "0mm" in str(err.value)


# --- 26, 61, 99: views along a direction, and from any corner ------------------------------------------------


@pytest.mark.parametrize("view", ["along+x", "along-z", "along+y", "from+x-y+z", "from-x-y-z"])
def test_26_a_view_along_a_direction_or_from_a_corner(cube, view):
    from aicad.kernel.render import render

    (shown,) = render(cube, views=(view,), size=(120, 90))
    assert shown.view == view and shown.png


def test_26_a_bad_direction_view_names_the_spellings(cube):
    from aicad.kernel.render import render

    with pytest.raises(AicadError) as err:
        render(cube, views=("along+w",), size=(120, 90))
    assert err.value.code == "bad-render-args"
    assert "along+x" in str(err.value) and "from+x-y+z" in str(err.value)


# --- 23, 88: which way a cut runs ------------------------------------------------------------------------------

def _project(tmp_path, monkeypatch, files: dict[str, str]) -> Path:
    root = tmp_path / "p"
    for rel, text in {"project.toml": "", **files}.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(text)
    monkeypatch.chdir(root)
    return root


POCKET = """from aicad import Box, Datum, Extrude, Part, Sketch, mm


class Pocket(Part):
    def build(self):
        self.body = Box(20 * mm, 20 * mm, 10 * mm)
        self.level = Datum.offset(self.origin, {level})
        self.pocket = Extrude(Sketch.rect(5 * mm, 5 * mm){on}, 3 * mm, cut=True)
"""


def test_23_inspect_shows_which_way_a_cut_runs(tmp_path, monkeypatch, capsys):
    _project(tmp_path, monkeypatch, {"parts/pocket.py": POCKET.format(level="10 * mm", on=".on(self.level)")})
    code, out = _run(capsys, "inspect", "parts/pocket.py", "pocket.pocket")
    assert code == 0, out
    assert "cuts along -z, against its plane's n (+z)" in out


def test_23_a_cut_that_misses_names_its_direction_and_the_body_side(tmp_path, monkeypatch, capsys):
    _project(tmp_path, monkeypatch, {"parts/pocket.py": POCKET.format(level="-1 * mm", on=".on(self.level)")})
    code, out = _run(capsys, "build", "parts/pocket.py")
    assert code == 1
    text = " ".join(out.split())
    assert "no-effect" in text
    assert "Extrude(cut=True) runs along -z, against its plane's n (+z)" in text
    assert "the body lies on the plane's n side (+z)" in text


def test_88_a_cut_with_no_on_says_its_plane_is_the_origin(tmp_path, monkeypatch, capsys):
    _project(tmp_path, monkeypatch, {"parts/pocket.py": POCKET.format(level="1 * mm", on="")})
    code, out = _run(capsys, "build", "parts/pocket.py")
    assert code == 1
    assert "the sketch has no .on(), so its plane is the part's origin" in " ".join(out.split())


def test_23_the_features_reference_says_a_cut_runs_against_n():
    from aicad.reference import features_text

    text = features_text()
    assert "cut=True runs against its plane's n" in text
    assert "Datum.frame(" in text.split("cut=True runs against its plane's n", 1)[1].split("\n", 1)[0]


# --- 24: Sketch.slot's arguments and its turned form -----------------------------------------------------------


def _size(result, expr) -> list[float]:
    from aicad.kernel.measure_expr import measure

    out = measure(result, expr)
    assert "error" not in out, out
    box = out["value"]
    return [round(hi["value"] - lo["value"], 6) for lo, hi in zip(box["min"], box["max"])]


def test_24_a_slot_along_v_is_the_slot_turned():
    from aicad import Extrude, Sketch

    class SlotU(Part):
        def build(self):
            self.body = Extrude(Sketch.slot(length=14 * mm, width=5 * mm), 2 * mm)
            self.port("end", self.body.side["+u"])

    class SlotV(Part):
        def build(self):
            self.body = Extrude(Sketch.slot(length=14 * mm, width=5 * mm, along="v"), 2 * mm)
            self.port("end", self.body.side["+v"])

    u, v = build(SlotU()), build(SlotV())
    assert u.ok and v.ok, (u.errors, v.errors)
    assert _size(u, "bbox(slot_u)") == [14.0, 5.0, 2.0]
    assert _size(v, "bbox(slot_v)") == [5.0, 14.0, 2.0]
    assert _size(v, "bbox(slot_v.body.side[+v])") == [5.0, 2.5, 2.0]  # the round end faces +v


def test_24_the_reference_names_the_slot_arguments_and_axis():
    from aicad.reference import features_text

    text = features_text()
    assert 'Sketch.slot(length, width, *, along="u")' in text
    assert "length is end to end and runs along u" in text


def test_36_the_sketch_help_shows_at_beside_circle():
    from aicad.reference import features_text

    line = features_text().split("Sketch.circle(r)", 1)[1].split("Sketch.slot", 1)[0]
    assert ".at(x, y)" in line and "Sketch.circle(3*mm).at(10*mm, 5*mm)" in line


# --- 25, 40: refusals that name the fix ------------------------------------------------------------------------


def test_25_an_inline_datum_refusal_names_datum_offsets():
    from aicad import Datum, Extrude, Sketch

    class Inline(Part):
        def build(self):
            self.body = Box(20 * mm, 20 * mm, 10 * mm)
            self.cut = Extrude(Sketch.rect(5 * mm, 5 * mm).on(Datum.offset(self.origin, 10 * mm)), 3 * mm, cut=True)

    result = build(Inline())
    (error,) = [d for d in result.diagnostics if d.level == "error"]
    assert error.code == "unassigned-feature"
    assert "self.level = Datum.offset(" in error.message and "Datum.offsets(" in error.message


def test_25_the_reference_has_a_datum_offsets_loop():
    from aicad.reference import features_text

    text = features_text()
    assert "for i, h in enumerate(" in text and ".on(self.levels[i])" in text


def test_40_a_loft_that_touches_nothing_yet_names_the_order():
    from aicad import Datum, Loft, Sketch

    class Feet(Part):
        def build(self):
            self.levels = Datum.offsets(self.origin, [5 * mm])
            self.foot_a = Loft([Sketch.rect(4 * mm, 4 * mm).at(-10 * mm, 0 * mm),
                                Sketch.rect(6 * mm, 6 * mm).on(self.levels[0], offset=(-10 * mm, 0 * mm))])
            self.foot_b = Loft([Sketch.rect(4 * mm, 4 * mm).at(10 * mm, 0 * mm),
                                Sketch.rect(6 * mm, 6 * mm).on(self.levels[0], offset=(10 * mm, 0 * mm))])
            self.bin = Box(30 * mm, 10 * mm, 5 * mm).at(0 * mm, 0 * mm, 5 * mm)

    result = build(Feet())
    (error,) = [d for d in result.diagnostics if d.level == "error"]
    assert error.code == "invalid-solid" and error.path == "feet.foot_b"
    assert "in the order build() assigns them" in error.message
    from aicad.reference import features_text

    assert "comes after that feature" in features_text().split("Loft(", 1)[1].split("Holes(", 1)[0]


# --- 55: the parameter types -----------------------------------------------------------------------------------


def test_55_a_bool_param_refusal_names_the_allowed_types():
    from aicad.core.part import ParamError

    class Wall(Part):
        grooved: bool = False

        def build(self):
            self.body = Box(20 * mm, 20 * mm, 10 * mm)

    with pytest.raises(ParamError) as err:
        Wall(grooved=True)
    text = str(err.value)
    assert "grooved: bool is a plain class attribute, not a parameter" in text
    assert "Length, Angle or a catalog type" in text and "class Other(Wall): grooved = ..." in text
    with pytest.raises(ParamError) as err:
        Wall(carries=True)
    assert "a bool, int, str or tuple option is a plain class attribute" in str(err.value)


# --- 35, 38: Part.add, and the idioms in the reference ----------------------------------------------------------


def test_35_part_add_registers_each_feature_and_returns_it():
    from aicad import Extrude, Sketch

    class Organizer(Part):
        SIZES = (4 * mm, 6 * mm, 8 * mm)

        def build(self):
            self.body = Box(60 * mm, 20 * mm, 10 * mm)
            made = []
            for i, size in enumerate(self.SIZES):
                made.append(self.add(f"pocket_{i}", Extrude(
                    Sketch.polygon(6, across_flats=size).on(self.body.top, offset=((i - 1) * 18 * mm, 0 * mm)),
                    5 * mm, cut=True)))
            assert made[1] is self.pocket_1

    result = build(Organizer())
    assert result.ok
    assert [f["path"] for f in result.tree["features"]][1:] == [f"organizer.pocket_{i}" for i in range(3)]


@pytest.mark.parametrize("name", ["2nd", "_private", "a b", ""])
def test_35_part_add_refuses_a_bad_name(name):
    from aicad.core.graph import ModelError

    class Bad(Part):
        def build(self):
            self.add(name, Box(1 * mm, 1 * mm, 1 * mm))

    with pytest.raises(ModelError) as err:
        Bad().record()
    assert err.value.code == "bad-feature-args" and "public Python identifier" in str(err.value)


def test_35_part_add_refuses_a_taken_name_and_a_non_node():
    from aicad.core.graph import ModelError

    class Twice(Part):
        def build(self):
            self.body = Box(1 * mm, 1 * mm, 1 * mm)
            self.add("body", Box(2 * mm, 2 * mm, 2 * mm))

    with pytest.raises(ModelError, match="already defined"):
        Twice().record()

    class NotANode(Part):
        def build(self):
            self.add("width", 3 * mm)

    with pytest.raises(ModelError, match="takes a feature"):
        NotANode().record()


def test_35_38_the_reference_lists_the_idioms():
    from aicad.reference import features_markdown, features_text

    text = features_text()
    idioms = text.split("\nIdioms\n", 1)[1].split("\n\n", 1)[0]
    assert "self.add(f\"pocket_{i}\"" in idioms and "class Divider(Rail)" in idioms
    assert "offset=(0*mm, h - H/2)" in idioms
    assert "| idiom | how |" in features_markdown()


# --- 37: Holes(at=polar(...)), and one hole measured ------------------------------------------------------------


class Flange(Part):
    def build(self):
        from aicad import Cylinder, Holes, polar

        self.disc = Cylinder(60 * mm, 8 * mm)
        self.bolts = Holes(9 * mm, at=polar(4, 42.5 * mm)).through(self.disc.top)


def test_37_holes_at_polar_builds_the_bolt_circle():
    import math

    result = build(Flange())
    assert result.ok
    from aicad.kernel.measure_expr import measure

    assert measure(result, "flange.bolts.wall.count")["value"] == 4
    for i in range(4):
        out = measure(result, f"flange.bolts[{i}].center")
        assert "error" not in out, out
        x, y, _ = (c["value"] for c in out["value"])
        a = math.radians(90 * i)
        assert (x, y) == (pytest.approx(42.5 * math.cos(a), abs=1e-6), pytest.approx(42.5 * math.sin(a), abs=1e-6))
    assert _size(result, "bbox(flange.bolts[0])") == [9.0, 9.0, 8.0]


def test_37_a_hole_index_past_the_count_is_unknown_path():
    from aicad.kernel.measure_expr import measure

    out = measure(build(Flange()), "bbox(flange.bolts[4])")
    assert out["error"]["code"] == "unknown-path" and "4 holes (0-3)" in out["error"]["message"]


# --- 41, 82, 89: several expressions per call; functions that are not measures --------------------------------


def test_41_measure_takes_several_expressions_from_one_build(enclosure, capsys, monkeypatch):
    import aicad.cli as cli

    calls = []
    real = cli._build

    def counting(*args, **kwargs):
        calls.append(kwargs.get("expr"))
        return real(*args, **kwargs)

    monkeypatch.setattr(cli, "_build", counting)
    code, out = _run(capsys, "measure", "parts/enclosure.py", "bbox(enclosure)", "enclosure.lid.volume",
                     "mass(enclosure)")
    assert code == 0, out
    lines = out.splitlines()
    assert len(lines) == 3 and len(calls) == 1
    assert [line.split(" = ")[0] for line in lines] == ["bbox(enclosure)", "enclosure.lid.volume", "mass(enclosure)"]


def test_41_one_bad_expression_among_several_is_its_own_line(enclosure, capsys):
    code, out = _run(capsys, "measure", "parts/enclosure.py", "enclosure.lid.volume", "gap(a, b)")
    assert code == 1
    first, second = out.splitlines()[:2]
    assert first.startswith("enclosure.lid.volume = ")
    assert second.startswith("gap(a, b): error: bad-expression: unknown function gap(): gap() is a check")
    assert "distance(a, b)" in second


def test_41_measure_json_has_a_result_per_expression(enclosure, capsys):
    import json

    code = main(["measure", "parts/enclosure.py", "enclosure.lid.volume", "bbox(enclosure)", "--json"])
    reply = json.loads(capsys.readouterr().out)
    assert code == 0 and [r["expr"] for r in reply["results"]] == ["enclosure.lid.volume", "bbox(enclosure)"]


def test_82_89_measure_names_angle_and_says_what_gap_and_meeting_are(capsys):
    from aicad.measure_parse import ParseError, parse

    with pytest.raises(SystemExit):
        main(["measure", "--help"])
    text = " ".join(capsys.readouterr().out.split())
    assert "angle(a, b)" in text and "distance(a, b)" in text and "gap() check" in text
    with pytest.raises(ParseError, match="measured by its path, not called: box.fl_meeting.volume"):
        parse("meeting(box.a, box.b)")


# --- 42: min_wall per feature ------------------------------------------------------------------------------------


def _lipped(declare):
    from aicad import Extrude, Sketch, min_wall

    class Bin(Part):
        process = "fdm"

        def build(self):
            self.body = Box(20 * mm, 20 * mm, 10 * mm)
            self.lip = Extrude(Sketch.rect(20 * mm, 0.6 * mm).on(self.body.top), 3 * mm)
            self.allow("thin-wall", on=self.lip, reason="the standard's 0.6mm lip")

        def checks(self):
            yield from declare(self, min_wall)

    return build(Bin())


def test_42_min_wall_on_a_feature_passes_where_the_part_wide_one_fails():
    result = _lipped(lambda self, min_wall: [min_wall(2 * mm), min_wall(0.6 * mm, on=self.lip, name="lip")])
    assert {c.name: c.status for c in result.checks} == {"min_wall": "pass", "lip": "pass"}
    alone = _lipped(lambda self, min_wall: [min_wall(2 * mm)])
    assert [c.status for c in alone.checks] == ["fail"]
    narrow = _lipped(lambda self, min_wall: [min_wall(1 * mm, on=self.lip)])
    (check,) = narrow.checks
    assert check.name == "min_wall on bin.lip" and check.status == "fail"


def test_42_thin_wall_is_allowed_on_the_lip_only():
    result = _lipped(lambda self, min_wall: [])
    thin = [d for d in result.diagnostics if d.code == "thin-wall"]
    assert thin and all(d.suppressed_reason for d in thin)


def test_42_min_wall_on_takes_a_feature():
    from aicad import min_wall
    from aicad.core.graph import ModelError

    with pytest.raises(ModelError, match="takes a feature, a pattern instance or a face ref"):
        min_wall(1 * mm, on="lip")


# --- 29: a port on a face a cut split ----------------------------------------------------------------------------


def _lid_asm(groove_at):
    from aicad import Assembly, Extrude, Sketch, joint

    class Lid(Part):
        def build(self):
            self.plate = Box(40 * mm, 20 * mm, 4 * mm)
            self.port("seat", self.plate.bottom)
            self.groove = Extrude(Sketch.rect(4 * mm, 30 * mm).on(self.plate.bottom, offset=(groove_at, 0 * mm)),
                                  1 * mm, cut=True)

    class Base(Part):
        def build(self):
            self.body = Box(60 * mm, 30 * mm, 10 * mm)
            self.port("top", self.body.top)

    class Case(Assembly):
        def build(self):
            self.base = Base()
            self.lid = Lid()
            joint(self.base.top, self.lid.seat)

    return build(Case())


def test_29_a_port_on_a_split_face_resolves_to_the_piece_holding_its_origin():
    result = _lid_asm(10 * mm)
    assert result.ok, [d.message for d in result.diagnostics if d.level == "error"]
    assert _size(result, "bbox(case)")[2] == pytest.approx(14.0)


def test_29_when_no_piece_holds_the_origin_the_error_names_the_pieces():
    result = _lid_asm(0 * mm)
    (error,) = [d for d in result.diagnostics if d.level == "error"]
    assert error.code == "reference-cardinality"
    assert "the pieces' centres are (" in error.message and "anchor it on a datum instead" in error.message
