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
    from aicad.kernel.render_scene import HATCH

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


def test_22_a_negative_offset_is_written_with_an_m():
    from aicad.replies import render_file

    assert render_file("box", "front", {"plane": "xz", "offset": -5.0}) == "box-front-section-xz-m5mm.png"
    assert render_file("box", "front", {"plane": "xz", "offset": -0.5, "flip": True}) == \
        "box-front-section-xz-m0.5mm-flip.png"
    assert render_file("box", "front", {"plane": "xz", "offset": 5.0}) == "box-front-section-xz-5mm.png"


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


def test_46_a_plane_in_the_gap_between_two_bodies_is_refused():
    from aicad import Assembly
    from aicad.kernel.render import render

    class Pair(Assembly):
        def build(self):
            self.a = Cube()
            self.b = Cube().at(40 * mm, 0 * mm)  # x from 30mm to 50mm; a's from -10mm to 10mm

    result = build(Pair())
    with pytest.raises(AicadError) as err:
        render(result, views=("iso",), size=(200, 150), section={"plane": "yz", "offset": 18})
    assert err.value.code == "bad-render-args"
    assert str(err.value) == ("section yz at 18mm misses every body: it falls between them; the nearest, pair.a, runs "
                              "along x from -10mm to 10mm; give an offset within a body, e.g. yz:0")
    (shown,) = render(result, views=("front",), size=(200, 150), section={"plane": "yz", "offset": 40})
    assert shown.png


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


def test_88_a_cut_on_the_origin_does_not_say_it_has_no_on(tmp_path, monkeypatch, capsys):
    _project(tmp_path, monkeypatch, {"parts/pocket.py": POCKET.format(level="1 * mm", on=".on(self.origin)")})
    code, out = _run(capsys, "build", "parts/pocket.py")
    assert code == 1
    text = " ".join(out.split())
    assert "no-effect" in text
    assert "the sketch is on the part's origin, so its plane is z=0, n +z" in text
    assert "has no .on()" not in text


def test_88_a_cut_lifted_by_at_states_its_plane_height_not_the_origin(tmp_path, monkeypatch, capsys):
    _project(tmp_path, monkeypatch, {"parts/pocket.py": POCKET.format(level="1 * mm",
                                                                      on=".at(0 * mm, 0 * mm, 15 * mm)")})
    code, out = _run(capsys, "build", "parts/pocket.py")
    assert code == 1
    text = " ".join(out.split())
    assert "no-effect" in text
    assert "its plane is the part's origin plane raised to z=15mm (n +z)" in text
    assert "(z=0, n +z)" not in text


def test_88_inspect_states_a_lifted_cut_plane_height(tmp_path, monkeypatch, capsys):
    _project(tmp_path, monkeypatch, {"parts/pocket.py": POCKET.format(level="1 * mm",
                                                                      on=".at(0 * mm, 0 * mm, 10 * mm)")})
    code, out = _run(capsys, "inspect", "parts/pocket.py", "pocket.pocket")
    assert code == 0, out
    text = " ".join(out.split())
    assert "cuts along -z, against its plane's n (+z)" in text
    assert "its plane is the part's origin plane raised to z=10mm (n +z)" in text
    assert "(z=0, n +z)" not in text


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
    assert "Length, Angle, Force, Pressure, Torque or a catalog type" in text and "class Other(Wall): grooved = ..." in text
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


@pytest.mark.parametrize("how", ["add", "assign"])
@pytest.mark.parametrize("name", ["params", "port", "allow", "checks"])
def test_35_a_part_method_name_is_reserved(name, how):
    """`self.params = ...` (or `self.add("params", ...)`) shadowed the method
    the build calls, and the build crashed with a bare TypeError."""
    class Bad(Part):
        def build(self):
            self.body = Box(1 * mm, 1 * mm, 1 * mm)
            if how == "add":
                self.add(name, Box(1 * mm, 1 * mm, 1 * mm))
            else:
                setattr(self, name, 3)

    result = build(Bad())
    (error,) = [d for d in result.diagnostics if d.level == "error"]
    assert error.code == "reserved-name" and error.path == "bad"
    assert error.message.startswith(f"'{name}' is reserved by aicad (it is a method of every part, {name}(), "), \
        error.message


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
    assert "offset=xyz(x=0*mm, z=h)" in idioms and "h - H/2" not in idioms  # L1: a point, not a hand (u, v)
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


def test_37_a_hole_merged_with_its_neighbour_is_refused():
    from aicad import Holes
    from aicad.kernel.measure_expr import measure

    class Slotted(Part):
        def build(self):
            self.plate = Box(60 * mm, 20 * mm, 5 * mm)
            # 0 and 1 overlap (8mm apart, 9mm across); 2 and 3 stand alone
            self.bolts = Holes(9 * mm, at=[(-20 * mm, 0 * mm), (-12 * mm, 0 * mm), (5 * mm, 0 * mm),
                                           (20 * mm, 0 * mm)]).through(self.plate.top)

    result = build(Slotted())
    assert result.ok
    for i in (0, 1):
        out = measure(result, f"bbox(slotted.bolts[{i}])")
        other = 1 - i
        assert out["error"]["code"] == "not-measurable", out
        assert out["error"]["message"].startswith(
            f"slotted.bolts[{i}] merged with slotted.bolts[{other}] (the holes overlap): one hole of them cannot be "
            "measured; measure slotted.bolts, or move them apart"), out["error"]["message"]
    for i in (2, 3):
        assert "error" not in measure(result, f"bbox(slotted.bolts[{i}])")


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


def test_41_mcp_measure_list_is_an_error_when_an_expression_is_a_bad_request(enclosure):
    """A list is flagged as one expression alone would be: `isError` when any
    of them is a request error (a bad expression, an unknown path), the
    CLI's exit 1; `not-measurable` on a failed build stays a normal result."""
    pytest.importorskip("mcp")
    import anyio

    from aicad.client import WorkerClient
    from aicad.mcp_server import AicadTools

    client = WorkerClient(timeout=120)
    try:
        tools = AicadTools(client)

        def call(file, expr):
            return anyio.run(lambda: tools.measure(file=file, expr=expr))

        good = call("parts/enclosure.py", ["enclosure.lid.volume", "bbox(enclosure)"])
        assert not good.is_error
        bad = call("parts/enclosure.py", ["enclosure.lid.volume", "gap(a, b)"])
        assert bad.is_error
        assert [r.get("error", {}).get("code") for r in bad.structured_content["results"]] == [None, "bad-expression"]
        (enclosure / "parts" / "broken.py").write_text(
            "from aicad import Box, Part, mm\n\n\nclass Broken(Part):\n    def build(self):\n"
            "        self.body = Box(10 * mm, 10 * mm, -1 * mm)\n")
        failed = call("parts/broken.py", ["bbox(broken)", "broken.volume"])
        assert {r["error"]["code"] for r in failed.structured_content["results"]} == {"not-measurable"}
        assert not failed.is_error
    finally:
        client.close()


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


def _flush_lipped(declare, front: float = 1.0):
    """A 40 x 40 x 20mm box with a 34 x 36mm pocket moved toward -y so the
    front wall is `front` mm (the others 3mm), and a 0.6mm lip on the front
    wall's top, flush with the pocket's inner face (the two faces merge)."""
    from aicad import Extrude, Sketch, min_wall

    class Tray(Part):
        process = "fdm"

        def build(self):
            self.body = Box(40 * mm, 40 * mm, 20 * mm)
            self.pocket = Extrude(Sketch.rect(34 * mm, 36 * mm).on(self.body.top, offset=(0 * mm, (front - 2) * mm)),
                                  15 * mm, cut=True)
            self.lip = Extrude(Sketch.rect(34 * mm, 0.6 * mm).on(self.body.top, offset=(0 * mm, (front - 20.3) * mm)),
                               3 * mm)
            self.allow("thin-wall", on=self.lip, reason="the standard's 0.6mm lip")

        def checks(self):
            yield from declare(self, min_wall)

    return build(Tray())


def test_42_a_lip_flush_with_a_wall_does_not_take_the_wall_from_min_wall():
    result = _flush_lipped(lambda self, min_wall: [min_wall(2 * mm), min_wall(0.5 * mm, on=self.lip, name="lip")])
    checks = {c.name: c for c in result.checks}
    assert checks["min_wall"].status == "fail", checks["min_wall"].message
    assert checks["min_wall"].measured.value == pytest.approx(1.0)
    assert checks["lip"].status == "pass" and checks["lip"].measured.value == pytest.approx(0.6)


def test_42_the_lips_own_thin_wall_stays_with_min_wall_on():
    result = _flush_lipped(lambda self, min_wall: [min_wall(0.9 * mm), min_wall(0.7 * mm, on=self.lip, name="lip")])
    checks = {c.name: c for c in result.checks}
    assert checks["min_wall"].status == "pass", checks["min_wall"].message
    assert checks["min_wall"].measured.value == pytest.approx(1.0)
    assert checks["lip"].status == "fail" and checks["lip"].measured.value == pytest.approx(0.6)


def test_42_thin_wall_allowed_on_a_flush_lip_keeps_the_walls_own_warning():
    """`allow("thin-wall", on=self.lip)` reads the same walls as
    `min_wall(on=self.lip)`: the lip's, not the 1mm wall it stands on."""
    result = _flush_lipped(lambda self, min_wall: [], front=0.7)  # under the default 0.8mm min_wall
    thin = {round(d.measured.value, 6): bool(d.suppressed_reason) for d in result.diagnostics if d.code == "thin-wall"}
    assert thin == {0.6: True, 0.7: False}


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


# --- 66, 79, 80: unused-port and where an allow goes -------------------------------------------------------------


class Screwed(Part):
    def build(self):
        from aicad import M4, Holes

        self.plate = Box(40 * mm, 10 * mm, 4 * mm)
        self.holes = Holes(4.5 * mm, at=[(-10 * mm, 0 * mm), (10 * mm, 0 * mm)]).through(self.plate.top)
        self.port("fixings", self.holes, hardware=M4)
        self.port("back", self.plate.bottom)


def _rack(placed_on: bool):
    from aicad import Assembly

    class Rack(Assembly):
        def build(self):
            self.base = Screwed()
            self.top = Screwed().on(self.base.back) if placed_on else Screwed().at(0 * mm, 0 * mm, 20 * mm)

    return build(Rack())


def test_66_a_hardware_hole_pattern_is_not_an_unused_port():
    unused = [d.path for d in _rack(False).diagnostics if d.code == "unused-port"]
    assert "rack.base.fixings" not in unused and "rack.top.fixings" not in unused
    assert "rack.top.back" in unused


def test_80_a_part_placed_with_on_hears_that_joint_uses_its_port():
    (back,) = [d for d in _rack(True).diagnostics if d.code == "unused-port" and d.path == "rack.top.back"]
    assert "placed with .on(), which uses no port of its own" in back.message and "joint(" in back.message


def test_79_an_assembly_allows_a_childs_lint_by_naming_the_child():
    from aicad import Assembly

    class Rack(Assembly):
        def build(self):
            self.base = Screwed()
            self.allow("unused-port", on=self.base, reason="its back is against the wall, not modelled")

    result = build(Rack())
    (back,) = [d for d in result.diagnostics if d.code == "unused-port"]
    assert back.suppressed_reason and not [d for d in result.diagnostics if d.code == "unused-allow"]

    class Wrong(Assembly):
        def build(self):
            self.base = Screwed()
            self.allow("unused-port", on=self.base.back, reason="against the wall")

    (error,) = [d for d in build(Wrong()).diagnostics if d.level == "error"]
    assert error.code == "bad-allow"
    assert "put it in the build() of the part that owns it (wrong.base)" in error.message
    assert "on=self.base" in error.message


# --- 56, 77, 86, 100: skills listed only where they apply ---------------------------------------------------------


def _part_node(path, process="none", material="pine", **extra):
    return {"kind": "part", "path": path, "process": {"value": process}, "material": {"value": material},
            "ports": [], "children": [], **extra}


def _listed(tree) -> set[str]:
    from aicad import skills

    return {m.skill.name for m in skills.matching(tree, [])}


def test_56_fitting_parts_is_listed_for_a_plug_not_for_any_tool():
    def tree(approach):
        tool = {"kind": "tool", "path": "box.cutter", "approach": approach, "ports": [], "children": []}
        return {**_part_node("box", "fdm", "pla"), "kind": "assembly", "children": [_part_node("box.a", "fdm", "pla"),
                                                                                     tool]}

    assert "fitting-parts" not in _listed(tree(None))
    assert "fitting-parts" in _listed(tree([0.0, 0.0, -1.0]))


def test_86_making_joints_needs_something_to_join():
    def tree(*materials):
        children = [_part_node(f"rack.p{i}", "none" if m == "pine" else "fdm", m) for i, m in enumerate(materials)]
        return {"kind": "assembly", "path": "rack", "ports": [], "children": children}

    assert "making-joints" not in _listed(tree("pine", "petg", "petg"))  # a bought-in board on printed brackets
    assert "making-joints" in _listed(tree("pine", "pine", "petg"))
    assert "making-joints" in _listed(_part_node("bookshelf"))  # one Part, all of it pine


def test_77_100_mounting_and_bracing_is_listed_for_a_load_across_its_face_only():
    from aicad import Assembly

    class Crate(Part):
        def build(self):
            self.body = Box(40 * mm, 30 * mm, 20 * mm)
            self.port("top", self.body.top, load="down")

    class Plate(Part):
        def build(self):
            self.body = Box(40 * mm, 5 * mm, 60 * mm)
            self.port("wall", self.body.back, load="up")

    class Floor(Assembly):
        def build(self):
            self.crate = Crate()

    class Wall(Assembly):
        def build(self):
            self.plate = Plate()

    floor, wall = build(Floor()), build(Wall())
    (top,) = floor.tree["children"][0]["ports"]
    (back,) = wall.tree["children"][0]["ports"]
    assert top["load_across"] is False and back["load_across"] is True
    assert "mounting-and-bracing" not in {s["name"] for s in floor.to_dict()["skills"]}
    assert "mounting-and-bracing" in {s["name"] for s in wall.to_dict()["skills"]}


def _fixed(through: str):
    """A plate loaded down on its top and screwed through `through` (its
    back: screws across the load, hung from them; its bottom: screws along
    it, a box screwed down to a base)."""
    from aicad import M4, Holes, clearance

    class Plate(Part):
        def build(self):
            self.body = Box(40 * mm, 30 * mm, 20 * mm)
            self.screws = Holes(clearance(M4), at=[(-10 * mm, 0 * mm), (10 * mm, 0 * mm)]).through(
                getattr(self.body, through))
            self.port("top", self.body.top, load="down")
            self.port("fixings", self.screws, hardware=M4)

    return build(Plate())


def test_77_a_part_hung_from_its_fixings_lists_mounting_and_bracing_without_a_load_on_them():
    hung, screwed_down = _fixed("back"), _fixed("bottom")
    ports = {p["name"]: p for p in hung.tree["ports"]}
    assert ports["top"]["load_across"] is False and ports["fixings"]["load_across"] is True
    assert {p["name"]: p.get("load_across") for p in screwed_down.tree["ports"]} == {"top": False, "fixings": False}
    hung_skills = {s["name"]: s["why"] for s in hung.to_dict()["skills"]}
    assert hung_skills["mounting-and-bracing"] == ["load across plate.fixings"]
    assert "mounting-and-bracing" not in {s["name"] for s in screwed_down.to_dict()["skills"]}


def test_77_the_wall_bracket_with_only_its_arms_load_still_lists_mounting_and_bracing(tmp_path):
    from aicad.project import build_file

    source = (Path(__file__).parents[1] / "examples" / "wall_bracket.py").read_text()
    line = 'self.port("wall", self.profile.side["back"], load="+y")'
    assert line in source
    (tmp_path / "wall_bracket.py").write_text(source.replace(line, 'self.port("wall", self.profile.side["back"])'))
    result = build_file(str(tmp_path / "wall_bracket.py"), root=tmp_path)
    assert not [d for d in result.diagnostics if d.level == "error"]
    assert "mounting-and-bracing" in {s["name"] for s in result.to_dict()["skills"]}


# --- info counted; the lints help (79, 84, 87) --------------------------------------------------------------------


def test_the_status_line_counts_info():
    from aicad.diagnostics import format_result

    assert format_result(_rack(False)).splitlines()[0].endswith(", 2 info")


def test_79_84_87_the_lints_help_says_where_allow_goes_what_obstructs_and_which_processes():
    from aicad.lints import lints_text

    text = " ".join(lints_text().split())
    assert "in the build() of the part that owns what it names" in text
    # R2 Task 10 gave cnc parts their own lints (R2 spec §6): sls and none parts alone get only the shared ones
    assert "cnc parts the CNC lints" in text and "sls and none parts get only the lints for every process" in text
    assert "min_wall(t) in checks()" in text
    assert "another part standing on the face (a rail at a loaded shelf's edge, the jars on it) is never an " \
           "obstruction" in text


# --- 60, 68, 85, 90: the worked joint in help frames ----------------------------------------------------------------


def test_60_68_the_worked_joint_in_help_frames_is_what_the_build_does():
    from aicad import Assembly, joint
    from aicad.kernel.measure_expr import measure
    from aicad.reference import frames_text

    class Base(Part):
        def build(self):
            self.body = Box(100 * mm, 50 * mm, 10 * mm)
            self.port("top", self.body.top)

    class Lid(Part):
        def build(self):
            self.body = Box(40 * mm, 20 * mm, 4 * mm)
            self.port("seat", self.body.top)

    class Asm(Assembly):
        def build(self):
            self.base = Base()
            self.lid = Lid()
            joint(self.base.top, self.lid.seat, offset=(10 * mm, 5 * mm, 0 * mm))

    result = build(Asm())

    def point(expr):
        return [round(c["value"], 6) for c in measure(result, expr)["value"]]

    assert point("asm.lid.body.top.center") == [10, 5, 10]
    assert point("asm.lid.body.right.center") == [-10, 5, 12]
    assert measure(result, "asm.lid.body.right.normal")["value"] == [-1.0, 0.0, 0.0]
    text = frames_text()
    assert "at (10, 5, 10)" in text and "its right (+x) face at x=-10 facing -x" in text
    assert "u = e - W/2" in text and "whichever way they face" in text


# --- 74: whose [fits] the catalog's hole sizes include -------------------------------------------------------------


def test_74_the_catalog_says_whose_fits_its_holes_include(tmp_path, monkeypatch, capsys):
    root = _project(tmp_path, monkeypatch, {})
    (root / "project.toml").write_text('[project]\nprocess = "sls"\n[fits]\nclearance = "0.2mm"\n')
    code, out = _run(capsys, "catalog", "M5")
    assert code == 0 and "normal=5.7mm" in out
    assert f"hole sizes include the [fits] allowances of {root / 'project.toml'} (clearance 0.2mm" in out
    monkeypatch.chdir(tmp_path)
    code, out = _run(capsys, "catalog", "M5")
    assert "normal=5.8mm" in out and "aicad's defaults (no project.toml here)" in out


# --- 67, 69, 72: messages that name the accepted spelling -----------------------------------------------------------


def test_67_a_derived_face_called_in_measure_names_the_bracket_form():
    from aicad.measure_parse import ParseError, parse

    with pytest.raises(ParseError, match=r"case\.cavity\.inner\[<full path of the face>\]"):
        parse("case.cavity.inner(case.body.front).area")


def test_69_a_plug_point_past_its_cap_gives_an_accepted_line():
    from aicad import Assembly
    from aicad.catalog import USB_C
    from aicad.kits.electronics import Plug

    class Socketed(Assembly):
        def build(self):
            self.plug = Plug(connector=USB_C, point=6 * mm)

    (error,) = [d for d in build(Socketed()).diagnostics if d.level == "error"]
    assert "Plug(connector=USB_C, point=4.425*mm) is the most it takes" in error.message


def test_72_a_second_joint_names_the_two_supports_idiom():
    from aicad import Assembly, joint

    class Shelf(Assembly):
        def build(self):
            self.a, self.b, self.board = Screwed(), Screwed(), Screwed()
            joint(self.a.back, self.board.back)
            joint(self.b.back, self.board.back)

    (error,) = [d for d in build(Shelf()).diagnostics if d.level == "error"]
    assert error.code == "bad-joint" and "one part on two supports" in error.message
