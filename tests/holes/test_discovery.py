"""Finding the hole vocabulary (M6a Task 8, spec §6): aicad help holes and its MCP resource, equal; the
holes-available hint on a bare diameter that is a named catalog screw's clearance or an insert's hole, and on
nothing else (Decision 22). Every snippet the help text shows is built here."""
import pytest

from aicad import build_file, hole
from aicad.cli import main


def test_help_holes_is_the_text_the_mcp_resource_serves(capsys):
    assert main(["help", "holes"], supervise=False) == 0
    assert capsys.readouterr().out.rstrip("\n") == hole.holes_text()
    pytest.importorskip("mcp")
    import anyio

    from aicad.mcp_server import HOLES_URI, INSTRUCTIONS, create_server

    assert HOLES_URI == "aicad://reference/holes" and HOLES_URI in INSTRUCTIONS
    [content] = list(anyio.run(create_server().read_resource, HOLES_URI))
    assert content.content == hole.holes_text()


def test_help_holes_covers_the_vocabulary_the_process_the_checks_and_an_example():
    text = hole.holes_text()
    for words in ("hole.clearance(screw", "hole.tapped(screw)", "hole.pilot(screw, kind)", "hole.insert(insert)",
                  "hole.bore(shaft", "hole.panel(part)", "[fits] hole", "teardrop", "insert wall", "pilot wall",
                  "under seat", "panel", "screw_fits", "allow=", "export --each", "explain()", "bad-hole",
                  "unknown-hardware", "M3_FLAT", "D_SHAFT_6", "PANEL_M8"):
        assert words in text, words
    assert not text.endswith("\n")
    assert 'recess=None' in text and "recess=0.2*mm" not in text  # the code's default: 0.2mm, with a seat only
    assert "every circle and D but a bore's" in text


def _project(tmp_path, body: str):
    (tmp_path / "project.toml").write_text('[project]\nprocess = "fdm"\n')
    (tmp_path / "parts").mkdir()
    (tmp_path / "parts" / "p.py").write_text(
        "from aicad import M3, M3_HEATSET, Box, Holes, Part, clearance, hole, insert_hole, mm\n\n\n"
        "class Plate(Part):\n    def build(self):\n        self.body = Box(30 * mm, 30 * mm, 10 * mm)\n" + body)
    return build_file("parts/p.py", root=tmp_path)


def hints(result) -> list:
    return [d for d in result.diagnostics if d.code == "holes-available"]


def test_a_bare_clearance_with_the_old_allowance_gets_the_hint(tmp_path):
    [hint] = hints(_project(tmp_path, "        self.h = Holes(3.7 * mm).through(self.body.top)\n"))
    assert hint.level == "info" and hint.source.endswith("p.py:7") and hint.path == "plate"
    assert hint.message == ("Holes(3.7mm): hole.clearance(M3) knows the screw, the process and its checks (aicad "
                            "help holes, aicad://reference/holes)")


def test_a_bare_close_fit_and_an_insert_hole_get_it(tmp_path):
    [hint] = hints(_project(tmp_path, "        self.h = Holes(3.2 * mm).through(self.body.top)\n"))
    assert "hole.clearance(M3, 'close')" in hint.message
    (tmp_path / "b").mkdir()
    [hint] = hints(_project(tmp_path / "b", "        self.h = Holes(4.0 * mm, 6.7 * mm).through(self.body.top)\n"))
    assert "hole.insert(M3_HEATSET)" in hint.message


@pytest.mark.parametrize("body", [
    "        self.h = Holes(clearance(M3)).through(self.body.top)\n",  # computed, not bare
    "        self.h = Holes(*insert_hole(M3_HEATSET)).through(self.body.top)\n",
    "        self.h = Holes(hole.clearance(M3)).through(self.body.top)\n",
    "        self.h = Holes(5 * mm).through(self.body.top)\n",  # no catalog size
])
def test_no_hint_otherwise(tmp_path, body):
    assert hints(_project(tmp_path, body)) == []


def test_a_size_whose_screw_the_file_never_names_gets_no_hint(tmp_path):
    (tmp_path / "project.toml").write_text('[project]\nprocess = "fdm"\n')
    (tmp_path / "parts").mkdir()
    code = ("from aicad import Box, Holes, Part, mm\n\n\nclass Plate(Part):\n    def build(self):\n"
            "        self.body = Box(30 * mm, 30 * mm, 10 * mm)\n"
            "        self.h = Holes(5.5 * mm).through(self.body.top)\n")
    (tmp_path / "parts" / "p.py").write_text(code)
    assert hints(build_file("parts/p.py", root=tmp_path)) == []  # M5's normal clearance, but no M5 in the file
    (tmp_path / "parts" / "p.py").write_text(code.replace("import Box,", "import M5, Box,"))
    [hint] = hints(build_file("parts/p.py", root=tmp_path))  # the same file naming M5 does
    assert "hole.clearance(M5)" in hint.message


def _message(tmp_path, imports: str, diameter: str) -> str:
    (tmp_path / "project.toml").write_text('[project]\nprocess = "fdm"\n')
    (tmp_path / "parts").mkdir()
    (tmp_path / "parts" / "p.py").write_text(
        f"from aicad import {imports}, Box, Holes, Part, mm\n\n\nclass Plate(Part):\n    def build(self):\n"
        f"        self.body = Box(30 * mm, 30 * mm, 10 * mm)\n"
        f"        self.h = Holes({diameter}).through(self.body.top)\n")
    [hint] = hints(build_file("parts/p.py", root=tmp_path))
    return hint.message


def test_a_printed_size_names_first_the_call_that_prints_it(tmp_path):
    # 3.6 is what hole.clearance(M3) prints on FDM (3.4 + [fits] hole), and also ISO 273's unprinted loose M3
    assert _message(tmp_path, "M3", "3.6 * mm") == (
        "Holes(3.6mm): hole.clearance(M3) or hole.clearance(M3, 'loose') (3.6mm is ISO 273's unprinted size: the "
        "spec adds [fits] hole and prints 3.8mm) knows the screw, the process and its checks (aicad help holes, "
        "aicad://reference/holes)")


def test_an_unprinted_iso_size_says_what_the_spec_prints(tmp_path):
    # 4.5 is M4's unprinted normal clearance; printed, it is also hole.clearance(M4, 'close') (4.3 + 0.2)
    message = _message(tmp_path, "M4", "4.5 * mm")
    assert message.startswith("Holes(4.5mm): hole.clearance(M4, 'close') or hole.clearance(M4) (4.5mm is ISO 273's "
                              "unprinted size: the spec adds [fits] hole and prints 4.7mm) knows")


def test_the_old_clearance_size_names_the_spec_plainly(tmp_path):
    assert _message(tmp_path, "M3", "3.7 * mm").startswith("Holes(3.7mm): hole.clearance(M3) knows")


def test_an_unprinted_insert_hole_says_what_the_spec_prints(tmp_path):
    assert _message(tmp_path, "M3_HEATSET", "4 * mm").startswith(
        "Holes(4mm): hole.insert(M3_HEATSET) (4mm is the insert's unprinted hole: the spec adds [fits] hole and "
        "prints 4.2mm) knows")
    (tmp_path / "b").mkdir()
    assert _message(tmp_path / "b", "M3_HEATSET", "4.2 * mm").startswith("Holes(4.2mm): hole.insert(M3_HEATSET) knows")


def test_a_part_not_printed_gets_no_hint(tmp_path):
    # under none, cnc or sls a bare ISO 273 diameter is already the spec's nominal size: no allowance, no teardrop
    (tmp_path / "project.toml").write_text('[project]\nprocess = "fdm"\n')
    (tmp_path / "parts").mkdir()
    (tmp_path / "parts" / "p.py").write_text(
        "from aicad import M3, Box, Holes, Part, mm\n\n\nclass Plate(Part):\n    process = \"none\"\n\n"
        "    def build(self):\n        self.body = Box(30 * mm, 30 * mm, 10 * mm)\n"
        "        self.h = Holes(3.4 * mm).through(self.body.top)\n")
    result = build_file("parts/p.py", root=tmp_path)
    assert result.ok and hints(result) == []
    (tmp_path / "parts" / "p.py").write_text((tmp_path / "parts" / "p.py").read_text().replace('"none"', '"fdm"'))
    [hint] = hints(build_file("parts/p.py", root=tmp_path))
    assert "hole.clearance(M3) (3.4mm is ISO 273's unprinted size: the spec adds [fits] hole and prints 3.6mm)" \
        in hint.message


# --- the help's snippets, built ----------------------------------------------------------------------------------

# Every code snippet `aicad help holes` shows, verbatim: each is in the text and in WORKED (or run below), which
# builds with every check passing.
SNIPPETS = (
    'self.inserts = Holes(hole.insert(M3_HEATSET), at=corners).through(self.body.top)',
    'self.screws = Holes(hole.clearance(M3_FLAT, seat="countersink"), at=corners).through(self.plate.top)',
    'self.bore = Holes(hole.bore(D_SHAFT_6, fit="press")).through(self.body.bottom)',
    'self.mounting = Holes(hole.clearance(M3, "close"), at=corners).through(self.board.top)',
    'yield screw_fits(M3_FLAT, 8*mm, through=self.lid.screws, into=self.case.inserts)',
    'yield no_interference(self.knob, self.shaft)',
    'yield no_interference(self.pin, self.hub, allow=8*mm3)',
)
EXPLAIN = 'print(hole.clearance(M3_FLAT, seat="countersink").explain(process="fdm"))'
EXPORT = "aicad export parts/case.py --format stl --each"

WORKED = '''"""The help's worked case: a printed case and lid screwed together, a knob on a pot's shaft, a drilled
board and a machined press fit."""
from aicad import (D_SHAFT_6, M3, M3_FLAT, M3_HEATSET, Assembly, Box, Cylinder, Extrude, Holes, Part, Sketch, hole,
                   mm, mm3, no_interference, screw_fits)

corners = [(-11 * mm, -11 * mm), (11 * mm, -11 * mm), (11 * mm, 11 * mm), (-11 * mm, 11 * mm)]


class Case(Part):
    def build(self):
        self.body = Box(32 * mm, 32 * mm, 12 * mm)
        self.inserts = Holes(hole.insert(M3_HEATSET), at=corners).through(self.body.top)


class Lid(Part):
    def build(self):
        self.plate = Box(32 * mm, 32 * mm, 3.2 * mm)
        self.screws = Holes(hole.clearance(M3_FLAT, seat="countersink"), at=corners).through(self.plate.top)


class Knob(Part):
    def build(self):
        self.body = Cylinder(8 * mm, 14 * mm)
        self.bore = Holes(hole.bore(D_SHAFT_6, fit="press")).through(self.body.bottom)


class PotShaft(Part):
    process = "none"

    def build(self):
        self.body = Extrude(Sketch.d_shape(D_SHAFT_6.d, D_SHAFT_6.flat), 12 * mm)


class Board(Part):
    process = "none"  # FR4, drilled

    def build(self):
        self.board = Box(30 * mm, 30 * mm, 1.6 * mm)
        self.mounting = Holes(hole.clearance(M3, "close"), at=corners).through(self.board.top)


class Hub(Part):
    process = "cnc"

    def build(self):
        self.body = Box(16 * mm, 16 * mm, 10 * mm)
        self.bore = Holes(hole.bore(6 * mm, fit="press")).through(self.body.top)


class Pin(Part):
    process = "cnc"

    def build(self):
        self.body = Cylinder(3.03 * mm, 10 * mm)  # modelled with its interference: 5.7mm3


class Kit(Assembly):
    def build(self):
        self.case = Case()
        self.lid = Lid().at(0 * mm, 0 * mm, 12 * mm)
        self.shaft = PotShaft().at(40 * mm, 0 * mm, 0 * mm)
        self.knob = Knob().at(40 * mm, 0 * mm, 2 * mm)
        self.board = Board().at(-50 * mm, 0 * mm, 0 * mm)
        self.hub = Hub().at(0 * mm, 60 * mm, 0 * mm)
        self.pin = Pin().at(0 * mm, 60 * mm, 0 * mm)

    def checks(self):
        yield screw_fits(M3_FLAT, 8*mm, through=self.lid.screws, into=self.case.inserts)
        yield no_interference(self.knob, self.shaft)
        yield no_interference(self.pin, self.hub, allow=8*mm3)


__main_part__ = Kit
'''


def test_every_snippet_is_in_the_text_and_in_the_worked_case():
    text = hole.holes_text()
    for snippet in (*SNIPPETS, EXPLAIN, EXPORT):
        assert snippet in text, snippet
    for snippet in SNIPPETS:
        assert snippet in WORKED, snippet
    # no code line of the text escapes this list
    markers = ("Holes(hole.", "yield ", ".explain(process", "aicad export")
    for line in text.splitlines():
        if any(m in line for m in markers):
            assert any(s in line for s in (*SNIPPETS, EXPLAIN, EXPORT)), line


@pytest.fixture(scope="module")
def worked(tmp_path_factory):
    root = tmp_path_factory.mktemp("worked")
    (root / "project.toml").write_text('[project]\nprocess = "fdm"\n\n[fdm]\nmin_wall = "1.2mm"\n')
    (root / "parts").mkdir()
    (root / "parts" / "case.py").write_text(WORKED)
    return root, build_file("parts/case.py", root=root)


def test_the_worked_case_builds_with_every_check_passing(worked):
    _, result = worked
    assert result.ok, str(result)
    names = {c.name for c in result.checks}
    assert {"inserts: insert wall", "screws: under seat", "screw_fits(M3x8)", "no_interference(knob, shaft)",
            "no_interference(pin, hub)"} <= names, names
    assert all(c.passed for c in result.checks), [c.message for c in result.checks if not c.passed]
    [fits] = [c for c in result.checks if c.name == "screw_fits(M3x8)"]
    assert fits.message.startswith("M3x8 engages 5.0mm in the 6.7mm insert hole")
    assert not hints(result)
    assert not [d for d in result.diagnostics if d.level == "warning"], [d.message for d in result.diagnostics]


def test_the_export_line_writes_each_part_in_its_print_pose(worked, monkeypatch):
    root, _ = worked
    monkeypatch.chdir(root)
    assert main([*EXPORT.split()[1:]], supervise=False) == 0
    for name in ("case", "lid", "knob"):
        assert (root / "out" / "print" / f"kit.{name}.stl").is_file(), name
    for name in ("hub", "pin"):  # machined (cnc): no print, its STEP as modelled (router probe)
        assert (root / "out" / "machine" / f"kit.{name}.step").is_file(), name
        assert not (root / "out" / "print" / f"kit.{name}.stl").exists(), name
    for name in ("shaft", "board"):  # bought in (process none) beside made parts: skipped (P4)
        assert not (root / "out" / "print" / f"kit.{name}.stl").exists(), name


def test_the_explain_line_prints_each_number_with_its_source(capsys):
    import aicad

    exec(EXPLAIN, vars(aicad).copy())
    out = capsys.readouterr().out
    assert "= 7.32mm" in out and "1.86mm deep" in out and "ISO 10642" in out and "sources:" in out


def test_the_numbers_the_text_gives_are_the_ones_aicad_resolves():
    from aicad import D_SHAFT_6, M3, M3_FLAT, M3_HEATSET

    def sizes(spec, process):
        return [(round(s.d, 3), s.length and round(s.length, 3), s.flat and round(s.flat, 3))
                for s in spec.resolve(process).segments]

    assert sizes(hole.clearance(M3), "fdm") == [(3.6, None, None)] and sizes(hole.clearance(M3), "none") == \
        [(3.4, None, None)]
    assert sizes(hole.clearance(M3_FLAT, seat="countersink"), "fdm")[0][:2] == (7.32, 1.86)
    assert sizes(hole.clearance(M3_FLAT, seat="countersink"), "none")[0][:2] == (7.12, 1.86)
    assert sizes(hole.clearance(M3, seat="counterbore"), "fdm")[0][:2] == (6.2, 3.2)
    assert sizes(hole.clearance(M3, seat="counterbore"), "none")[0][:2] == (6.0, 3.2)
    assert sizes(hole.insert(M3_HEATSET), "fdm") == [(4.2, 6.7, None)]
    assert sizes(hole.insert(M3_HEATSET), "none") == [(4.0, 6.7, None)]
    assert sizes(hole.bore(D_SHAFT_6), "fdm") == [(6.25, None, 4.75)]
    assert sizes(hole.bore(D_SHAFT_6), "none") == [(6.0, None, 4.5)]
    assert sizes(hole.clearance(M3, "close"), "none") == [(3.2, None, None)]
    text = hole.holes_text()
    for words in ("M3 3.6 / 3.4", "M3_FLAT mouth 7.32 / 7.12, 1.86 deep", "M3 counterbore 6.2 x 3.2 / 6.0 x 3.2",
                  "M3_HEATSET 4.2 x 6.7 / 4.0 x 6.7", "D_SHAFT_6 snug 6.25, flat 4.75 / 6.0, flat 4.5"):
        assert words in text, words


def test_your_own_hardware_as_the_text_spells_it():
    from aicad import Bolt, Insert, PanelPart, Shaft, deg, mm

    bolt = Bolt("M3_FLAT_MINE", 3 * mm, 6.72 * mm, 1.86 * mm, 5.5 * mm, 2.4 * mm, head="flat", head_angle=90 * deg,
                pitch=0.5 * mm)
    assert hole.clearance(bolt, seat="countersink").resolve("none").segments[0].d == pytest.approx(7.12)
    assert hole.tapped(bolt).thread == "M3x0.5"
    insert = Insert("MINE_HEATSET", bolt, 4 * mm, 5 * mm, min_wall=1.6 * mm)
    assert [c.kind for c in hole.insert(insert).checks] == ["insert wall"]
    assert hole.bore(Shaft("MY_SHAFT", 5 * mm, "the motor's datasheet", flat=4.5 * mm)).segments[0].shape == "d"
    part = PanelPart("MY_JACK", "M8x0.75", 8.2 * mm, 1 * mm, 3 * mm, "the jack's datasheet")
    assert [c.kind for c in hole.panel(part).checks] == ["panel"]
    text = hole.holes_text()
    for words in ('Bolt(..., head="flat", head_angle=90*deg, pitch=0.5*mm)', "Insert(..., min_wall=1.6*mm)",
                  "Shaft(name, d, source, flat=None)", "PanelPart(name, thread, hole_d, panel_min, panel_max, source, "
                  "flat=None)"):
        assert words in text, words


def test_the_help_names_a_failing_hole_as_the_worked_case_prints_it(tmp_path):
    """Minor 9: the help's name for a failing hole is the worked case's own (`kit.case.inserts hole 0 at (-11mm,
    -11mm)`, one face's several at=), beside a pattern instance's `path[i]`."""
    import re

    text = hole.holes_text()
    assert "kit.case.inserts hole 0 at (-11mm, -11mm)" in text and "path[i]" in text
    (tmp_path / "project.toml").write_text('[project]\nprocess = "fdm"\n\n[fdm]\nmin_wall = "1.2mm"\n')
    (tmp_path / "parts").mkdir()
    (tmp_path / "parts" / "case.py").write_text(WORKED.replace("Box(32 * mm, 32 * mm, 12 * mm)",
                                                               "Box(28 * mm, 28 * mm, 12 * mm)"))
    result = build_file("parts/case.py", root=tmp_path)
    [c] = [c for c in result.checks if c.name == "inserts: insert wall"]
    assert not c.passed and re.search(r"\(in kit\.case\.inserts hole \d at \(-?11mm, -?11mm\)\)", c.message), c.message
