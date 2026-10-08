"""`aicad help layout` (L1 spec §9): Stack, xyz, the measure reductions, gap() to a plane and a part's own print
direction, one text for the CLI and the MCP resource; every snippet in it is in a worked part file this test
builds with every check passing."""
import ast
from pathlib import Path

import anyio
import pytest

from aicad.cli import main
from aicad.layout_help import layout_text
from aicad.project import build_file
from tests.test_meta import _imports, _modules

SNIPPETS = (
    'LEVELS = Stack(floor=2 * mm, standoff=5 * mm, board=1.6 * mm, headroom=8 * mm)',
    'yield LEVELS.check("board", self.board)',
    'offset=xyz(y=0 * mm, z=LEVELS.top("board") + 1.6 * mm)',
    'Holes(hole.clearance(M3), at=[xyz(x=-20 * mm, y=15 * mm), xyz(x=20 * mm, y=-15 * mm)])',
    'yield gap(self.tray.seat, self.board.top, at_least=1.5 * mm)',
    'print_direction = (0, 0, -1)',
)
MEASURE = 'aicad measure parts/kit.py "kit.tray.pocket.area"'

WORKED = '''"""A tray for a 40 x 30mm board: its heights from one Stack, its openings placed in its own axes, and a lid that
prints plate down."""
from aicad import M3, Assembly, Box, Datum, Extrude, Holes, Part, Sketch, Stack, gap, hole, joint, mm, no_interference, xyz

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
            self.body.left, offset=xyz(y=0 * mm, z=LEVELS.top("board") + 1.6 * mm)), 3 * mm, cut=True)
        self.holes = Holes(hole.clearance(M3), at=[xyz(x=-20 * mm, y=15 * mm), xyz(x=20 * mm, y=-15 * mm)]).through(
            self.body.bottom)
        self.board_seat = Datum.offset(self.origin, LEVELS.bottom("board"))
        self.port("seat", self.board_seat)
        self.port("rim", self.body.top)


class Lid(Part):
    print_direction = (0, 0, -1)  # printed plate down, as it is modelled upside up

    def build(self):
        self.plate = Box(50 * mm, 40 * mm, 2 * mm)
        self.lip = Box(45.4 * mm, 35.4 * mm, 2 * mm).on(self.plate.bottom)
        self.port("seat", self.plate.bottom)


class Kit(Assembly):
    def build(self):
        self.tray = Tray()
        self.board = Board()
        self.lid = Lid()
        joint(self.tray.seat, self.board.underside)
        joint(self.tray.rim, self.lid.seat)

    def checks(self):
        yield LEVELS.check("board", self.board)
        yield gap(self.tray.seat, self.board.top, at_least=1.5 * mm)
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
    assert [c.name for c in result.checks] == ["stack(board, board)", "gap(tray.seat, board.top)",
                                               "no_interference(lid, tray)"]
    assert not [d for d in result.diagnostics if d.level == "warning" and d.suppressed_reason is None], str(result)


def test_the_measure_line_reduces_the_pocket(worked, capsys, monkeypatch):
    monkeypatch.chdir(worked)
    assert main(["measure", "parts/kit.py", "kit.tray.pocket.area"], supervise=False) == 0  # MEASURE, as argv
    out = capsys.readouterr().out
    assert out.startswith("kit.tray.pocket.area = ") and "(as its " in out


def test_layout_help_is_pure_python():
    [(module, path)] = [(name, path) for name, path in _modules() if name == "aicad.layout_help"]
    imported = _imports(ast.parse(path.read_text()), module)
    assert not {m for m in imported if m == "OCP" or m.startswith(("OCP.", "aicad.kernel"))}, imported
