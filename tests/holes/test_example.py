"""examples/enclosure takes the hole vocabulary (M6a Task 9, spec §6, §9 criteria 3 and 4): countersunk M3_FLAT lid
screws into heat-set inserts, a press-fit knob on a D_SHAFT_6, the screw stack checked, every check passing, and
each printed piece exported on its bed face."""
import re
import shutil
import struct
from pathlib import Path

import pytest

from aicad import build_file
from aicad.kernel.export import export

EXAMPLE = Path(__file__).resolve().parents[2] / "examples" / "enclosure"


def stl_points(path: Path) -> list:
    data = path.read_bytes()
    (n,) = struct.unpack_from("<I", data, 80)
    return [struct.unpack_from("<3f", data, 84 + 50 * i + 12 + 12 * k) for i in range(n) for k in range(3)]


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    root = Path(shutil.copytree(EXAMPLE, tmp_path_factory.mktemp("example") / "enclosure",
                                ignore=shutil.ignore_patterns("out", ".aicad", "__pycache__")))
    result = build_file("parts/enclosure.py", root=root)
    assert result.ok, str(result)
    return result


def test_the_enclosure_names_its_hardware_not_its_numbers():
    text = (EXAMPLE / "parts" / "enclosure.py").read_text() + (EXAMPLE / "parts" / "pcb.py").read_text()
    for words in ('hole.clearance(self.screw, seat="countersink")', "hole.insert(self.insert)",
                  'hole.bore(D_SHAFT_6, fit="press")', 'hole.clearance(self.bolt, "close")', "screw_fits(M3_FLAT",
                  "--each"):
        assert words in text, words
    assert "insert_hole(" not in text


def test_every_check_passes_the_holes_own_among_them(built):
    names = {c.name for c in built.checks}
    assert {"inserts: insert wall", "lid_inserts: insert wall", "screws: under seat", "screw_fits(M3x8)",
            "no_interference(knob, pcb)"} <= names
    assert all(c.passed for c in built.checks), [c.message for c in built.checks if not c.passed]
    assert not [d for d in built.diagnostics if d.code == "holes-available"]


def test_each_printed_piece_lies_on_its_bed_face(built, tmp_path):
    out = export(built, "stl", out_dir=tmp_path, each=True)
    parts = {f["part"] for f in out["files"]}
    assert {"enclosure.case", "enclosure.lid", "enclosure.knob"} == parts  # the tools left out
    assert out["skipped"] == [{"part": "enclosure.pcb", "process": "none", "why": "bought in"}]  # the board too
    for name in ("enclosure.case", "enclosure.lid", "enclosure.knob"):
        assert min(p[2] for p in stl_points(tmp_path / "print" / f"{name}.stl")) == pytest.approx(0, abs=1e-5)


# --- every hole call the docs show builds: the README and its guides, the design guides in docs/sources and the
# skills ----------------------------------------------------------------------------------------------------------

REPO = EXAMPLE.parents[1]
DOCS = [REPO / "README.md", *sorted((REPO / "docs" / "guide").glob("*.md")),
        REPO / "docs" / "sources" / "design-guides" / "fdm-enclosures.md",
        *sorted((REPO / "src" / "aicad" / "skills").rglob("*.md"))]
PLACEHOLDERS = ("...", "=)", "=,", "self.", "screw", "shaft", "bearing", "depth")  # a signature or a call inside a part


def _hole_calls(text: str) -> list[str]:
    """Each `hole.<kind>(...)` call in `text`, its parentheses balanced; a signature or a call that needs a part
    round it (`hole.clearance(screw, fit=, seat=)`, `hole.insert(self.insert)`) left out."""
    out = []
    for m in re.finditer(r"\bhole\.(clearance|tapped|pilot|insert|bore|panel)\(", text):
        depth, end = 0, m.end() - 1
        for end in range(m.end() - 1, len(text)):
            depth += {"(": 1, ")": -1}.get(text[end], 0)
            if depth == 0:
                break
        call = text[m.start():end + 1]
        inner = call[call.index("(") + 1:-1]
        if inner.strip() and "\n" not in call and not any(p in inner for p in PLACEHOLDERS):
            out.append(call)
    return out


def test_every_hole_call_in_the_docs_is_a_spec_that_cuts():
    from aicad import Box, Holes, Part, build, mm
    from aicad.hole.spec import HoleSpec

    names: dict = {}
    # the names a part file imports (the catalog's load lazily), aicad.parts' bought-in parts and the mech kit's (D1:
    # LM8UU, B608, its since open core O5)
    exec("from aicad import *\nfrom aicad.parts import *\nfrom aicad.kits.mech import *", names)
    calls = sorted({c for path in DOCS for c in _hole_calls(path.read_text(encoding="utf-8"))})
    assert len(calls) >= 15, calls
    for call in calls:
        spec = eval(call, names)  # noqa: S307 - the docs' own text
        assert isinstance(spec, HoleSpec), call
        seat = sum(s.length.value for s in spec.segments[:-1] if s.length is not None)  # a bearing's seat: 24mm
        thick = 3 * mm if call.startswith("hole.panel") else max(12.0, seat + 4.0) * mm

        class Block(Part):
            process = "cnc" if call.startswith("hole.tapped") else "fdm"

            def build(self, spec=spec, thick=thick):
                self.body = Box(30 * mm, 30 * mm, thick)
                self.holes = Holes(spec).through(self.body.top)

        result = build(Block())
        assert result.built is not None and not [d for d in result.diagnostics if d.level == "error"], (call, result)
        assert all(c.passed for c in result.checks), (call, [c.message for c in result.checks if not c.passed])


def test_a_printed_board_ports_its_spec_holes_on_its_far_face(tmp_path):
    """R-I1: a hole-pattern port with `face=` reads the radius the hole was cut at (on FDM the resolved bore, not
    the nominal one), so a printed part's spec holes pass through the face it is mated on."""
    root = Path(shutil.copytree(EXAMPLE, tmp_path / "enclosure",
                                ignore=shutil.ignore_patterns("out", ".aicad", "__pycache__")))
    pcb = root / "parts" / "pcb.py"
    pcb.write_text(pcb.read_text().replace('process = "none"', 'process = "fdm"'))
    result = build_file("parts/enclosure.py", root=root)
    assert not [d for d in result.diagnostics if d.code == "bad-port"], str(result)
    assert result.ok, str(result)


# --- R-I2: one rule for a bearing seat -------------------------------------------------------------------------

SKILL = REPO / "src" / "aicad" / "skills" / "fitting-parts"


def test_the_fitting_parts_skill_gives_a_printed_bearing_seat_one_rule():
    """A printed seat is hole.bore(bearing, fit="press") (a 608: 22.1mm, never under the ring); fit() is the old
    helper, for a machined seat or an explicit allowance whose interference is declared with allow=. No line says
    a printed seat is fit(bearing, "press")."""
    skill = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    [seat] = [line for line in skill.splitlines() if line.startswith("- [ ] bearing-seat:")]
    assert 'hole.bore(bearing, fit="press")' in seat and "allow=" in seat
    [row] = [line for line in skill.splitlines() if line.startswith("| a bearing's outer ring")]
    assert 'hole.bore(BEARING_608, fit="press")' in row
    for path in (SKILL / "resources" / "decisions.md", SKILL / "resources" / "sounds-like.md",
                 REPO / "docs" / "guide" / "modelling.md"):  # the README's Modelling section, now its guide
        text = " ".join(path.read_text(encoding="utf-8").split())
        assert 'hole.bore(BEARING_608, fit="press")' in text or 'hole.bore(bearing, fit="press")' in text, path
    from aicad.hole import holes_text

    assert 'hole.bore(BEARING_608, fit="press")' in holes_text() and "fit()" in holes_text()


def test_the_skills_bearing_block_declares_its_modelled_interference(tmp_path):
    """The skill's example draws its seat in a turned section at an explicit [fits] press (fit()), so its
    interference is declared: no_interference(block, bearing, allow=) passes, the overlap reported."""
    root = Path(shutil.copytree(SKILL / "example", tmp_path / "example",
                                ignore=shutil.ignore_patterns("out", ".aicad", "__pycache__")))
    result = build_file("parts/bearing_block.py", root=root)
    assert result.ok, str(result)
    [c] = [c for c in result.checks if c.name == "no_interference(block, bearing)"]
    assert c.passed and c.measured.value > 0, c.message
