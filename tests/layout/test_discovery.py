"""`aicad help layout` (L1 spec §9): Stack, xyz, the measure reductions, gap() to a plane and a part's own print
direction, one text for the CLI and the MCP resource; every snippet in it is in a worked part file this test
builds with every check passing."""
import ast
import shutil
from pathlib import Path

import anyio
import pytest

from aicad import skills
from aicad.cli import main
from aicad.kernel.measure_expr import measure
from aicad.help.layouts import layout_text
from aicad.project import build_file
from aicad.reference import features_text, frames_text
from tests.test_meta import _imports, _modules

SNIPPETS = (
    'LEVELS = Stack(floor=2 * mm, standoff=5 * mm, board=1.6 * mm, headroom=8 * mm)',
    'yield LEVELS.check("board", self.board)',
    'offset=xyz(y=0 * mm, z=LEVELS.top("board") + USB_C.socket_h / 2)',
    'Holes(hole.clearance(M3), at=[xyz(x=-20 * mm, y=15 * mm), xyz(x=20 * mm, y=-15 * mm)])',
    'yield gap(self.board.top, self.lid.lip_end, at_least=5 * mm)',
    'print_direction = (0, 0, -1)',
)
MEASURE = 'aicad measure parts/kit.py "kit.tray.pocket.area"'

WORKED = '''"""A tray for a 40 x 30mm board: its heights from one Stack, its openings placed in its own axes, and a lid that
prints plate down."""
from aicad import (M3, USB_C, Assembly, Box, Datum, Extrude, Holes, Part, Sketch, Stack, gap, hole, joint, mm,
                   no_interference, xyz)

LEVELS = Stack(floor=2 * mm, standoff=5 * mm, board=1.6 * mm, headroom=8 * mm)


class Board(Part):
    process = "none"

    def build(self):
        self.board = Box(40 * mm, 30 * mm, LEVELS.thickness("board"))
        self.port("underside", self.board.bottom)
        self.port("top", self.board.top)


class Tray(Part):
    def build(self):
        self.body = Box(50 * mm, 40 * mm, LEVELS.height)
        self.pocket = Extrude(Sketch.rect(46 * mm, 36 * mm).on(self.body.top),
                              LEVELS.height - LEVELS.thickness("floor"), cut=True)
        self.usb = Extrude(Sketch.circle(1.5 * mm).on(
            self.body.left, offset=xyz(y=0 * mm, z=LEVELS.top("board") + USB_C.socket_h / 2)), 3 * mm, cut=True)
        self.holes = Holes(hole.clearance(M3), at=[xyz(x=-20 * mm, y=15 * mm), xyz(x=20 * mm, y=-15 * mm)]).through(
            self.body.bottom)
        self.board_seat = Datum.offset(self.origin, LEVELS.bottom("board"))
        self.port("seat", self.board_seat)
        self.port("rim", self.body.top)


class Lid(Part):
    print_direction = (0, 0, -1)  # modelled as assembled, plate on top: it prints plate down

    def build(self):
        self.plate = Box(50 * mm, 40 * mm, 2 * mm)
        self.lip = Box(45.4 * mm, 35.4 * mm, 2 * mm).on(self.plate.bottom)
        self.lip_plane = Datum.offset(self.plate.bottom, 2 * mm)  # the plane the lip reaches down to
        self.port("seat", self.plate.bottom)
        self.port("lip_end", self.lip_plane)


class Kit(Assembly):
    def build(self):
        self.tray = Tray()
        self.board = Board()
        self.lid = Lid()
        joint(self.tray.seat, self.board.underside)
        joint(self.tray.rim, self.lid.seat)

    def checks(self):
        yield LEVELS.check("board", self.board)
        yield gap(self.board.top, self.lid.lip_end, at_least=5 * mm)  # room for the board's parts
        yield no_interference(self.lid, self.tray)


__main_part__ = Kit
'''


def test_help_layout_is_the_text_the_mcp_resource_serves(capsys):
    assert main(["help", "layout"], supervise=False) == 0
    assert capsys.readouterr().out.rstrip("\n") == layout_text()
    pytest.importorskip("mcp")
    from aicad.mcp_server import INSTRUCTIONS, LAYOUT_URI, create_server

    assert LAYOUT_URI == "aicad://reference/layout" and LAYOUT_URI in INSTRUCTIONS
    [served] = list(anyio.run(create_server().read_resource, LAYOUT_URI))
    assert served.content == layout_text()


def test_help_layout_covers_what_the_spec_names():
    text = layout_text()
    for word in ("Stack", "levels.check", "explain()", "with_", "between", "xyz", "0.01mm", "bad-stack", "bad-point",
                 "as its", "split", ".axis", ".bbox_center", ".center", "gap(", "plane", "print_direction",
                 "render", "--print", "mm2", "sqrt", "hypot", "--checks"):
        assert word in text, word
    assert not text.endswith("\n")


def test_every_snippet_is_in_the_text_and_in_the_worked_file():
    text = layout_text()
    for snippet in (*SNIPPETS, MEASURE):
        assert snippet in text, snippet
    for snippet in SNIPPETS:
        assert snippet in WORKED, snippet


@pytest.fixture(scope="module")
def worked(tmp_path_factory) -> Path:
    root = tmp_path_factory.mktemp("layout")
    (root / "parts").mkdir()
    (root / "project.toml").write_text('[project]\nprocess = "fdm"\n')
    (root / "parts" / "kit.py").write_text(WORKED)
    return root


def test_the_worked_file_builds_with_every_check_passing(worked):
    result = build_file("parts/kit.py", root=worked)
    assert result.ok and all(c.passed for c in result.checks), str(result)
    assert [c.name for c in result.checks] == ["stack(board, board)", "gap(board.top, lid.lip_end)",
                                               "no_interference(lid, tray)"]
    assert not [d for d in result.diagnostics if d.level == "warning" and d.suppressed_reason is None], str(result)


def test_the_measure_line_reduces_the_pocket(worked, capsys, monkeypatch):
    monkeypatch.chdir(worked)
    assert main(["measure", "parts/kit.py", "kit.tray.pocket.area"], supervise=False) == 0  # MEASURE, as argv
    out = capsys.readouterr().out
    assert out.startswith("kit.tray.pocket.area = ") and "(as its " in out


def test_layout_help_is_pure_python():
    [(module, path)] = [(name, path) for name, path in _modules() if name == "aicad.help.layouts"]
    imported = _imports(ast.parse(path.read_text()), module)
    assert not {m for m in imported if m == "OCP" or m.startswith(("OCP.", "aicad.kernel"))}, imported


# --- the stack on self, a board with parts on its level (the housing-electronics skill and its example) ----------

LEVELS_ON_SELF = 'yield self.levels.check("pcb", self.pcb)'


def test_the_skill_and_its_example_check_the_board_on_a_level_kept_on_self(tmp_path):
    skill = (skills.PACKAGE_DIR / "housing-electronics" / "SKILL.md").read_text(encoding="utf-8")
    example = skills.PACKAGE_DIR / "housing-electronics" / "example"
    code = (example / "parts" / "sensor_box.py").read_text(encoding="utf-8")
    for text in (layout_text(), skill, code):
        assert LEVELS_ON_SELF in text
    assert "self.levels = Stack(" in skill and "self.levels = Stack(" in code
    assert "1.63" not in skill and "1.63" not in code  # the socket's half-height is USB_C.socket_h / 2
    root = Path(shutil.copytree(example, tmp_path / "example", ignore=shutil.ignore_patterns("out", ".aicad")))
    result = build_file("parts/sensor_box.py", root=root)
    assert result.ok and all(c.passed for c in result.checks), str(result)
    [stack] = [c for c in result.checks if c.name == "stack(pcb, pcb)"]
    assert "pcb spans z 9..18.6mm" in stack.message
    case = measure(result, "sensor_box.case.bbox")["value"]["size"]
    assert [round(q["value"], 6) for q in case] == [70, 31.5, 23]  # as tall as before the Stack


# --- a feature at a height on a side wall: a point, not a hand (u, v) (aicad help features, aicad help frames) -----

WALLS = '''from aicad import Box, Datum, Extrude, Part, Shell, Sketch, mm, xyz


class Walls(Part):
    def build(self):
        self.body = Box(60 * mm, 40 * mm, 20 * mm)
        self.cavity = Shell(self.body.top, 2 * mm)
        self.outer_vent = Extrude(Sketch.rect(4 * mm, 2 * mm).on(self.body.front, offset=xyz(x=0 * mm, z=6 * mm)),
                                  1 * mm, cut=True)
        self.inner_vent = Extrude(Sketch.rect(4 * mm, 2 * mm).on(
            self.cavity.inner(self.body.back), offset=xyz(x=0 * mm, z=6 * mm)), 1 * mm, cut=True)
        self.inner_plane = Datum.offset(self.cavity.inner(self.body.front), 0 * mm)


__main_part__ = Walls
'''


def test_a_point_on_a_side_wall_is_xyz_and_a_shell_inner_face_frame_is_the_outer_ones_moved_in(tmp_path):
    assert "offset=xyz(x=0*mm, z=h)" in features_text() and "h - H/2" not in features_text()
    frames = frames_text()
    assert "h - H/2" not in frames and "inner(front)'s origin is at z = H/2" in frames
    (tmp_path / "parts").mkdir()
    (tmp_path / "project.toml").write_text('[project]\nprocess = "fdm"\n')
    (tmp_path / "parts" / "walls.py").write_text(WALLS)
    result = build_file("parts/walls.py", root=tmp_path)
    assert result.ok, str(result)

    def z(expr):
        return round(measure(result, expr)["value"][2]["value"], 6)

    assert z("walls.outer_vent.bbox_center") == 6 and z("walls.inner_vent.bbox_center") == 6
    assert z("walls.inner_plane.center") == 10  # H/2, not the inner face's own middle (11)



# --- L1 final fixes: the text says what the code does --------------------------------------------------------------

ANCESTOR_AXES = "an ancestor's is read in each child's own axes (not turned with it): set it on the part that prints"


def test_help_and_the_fdm_decisions_say_an_ancestors_print_direction_is_read_in_the_childs_axes():
    decisions = (skills.PACKAGE_DIR / "designing-for-fdm" / "resources" / "decisions.md").read_text(encoding="utf-8")
    assert ANCESTOR_AXES in layout_text()
    assert ANCESTOR_AXES in " ".join(decisions.split())  # the resource wraps its lines


def test_the_housing_electronics_skill_places_the_socket_by_values_not_an_example_method():
    skill = (skills.PACKAGE_DIR / "housing-electronics" / "SKILL.md").read_text(encoding="utf-8")
    assert "socket_z()" not in skill
    assert 'self.levels.bottom("pcb") + self.pcb.thickness + USB_C.socket_h / 2' in skill
