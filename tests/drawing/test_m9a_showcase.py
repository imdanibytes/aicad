"""M9a's exit (spec §6): the router's left upright (a machined plate, P18) and its controller tray (a printed part, P20),
each drawn with a section through a hole row: the upright cut along its bed screws' counterbores, the tray along its
inserts' bosses; every file byte-identical over two runs. One router build per module (minutes cold), so `slow`. The
review PNGs are written by a script, not here."""
import shutil
from pathlib import Path

import pytest

from aicad.drawing.decl import Section
from aicad.drawing.model import Hatch
from aicad.project import build_file

pytestmark = pytest.mark.slow

ROUTER = Path(__file__).parents[2] / "examples" / "router"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")
SHOWCASE = {"left": Section("A", "x", 226.5, "top"), "tray": Section("A", "x", 19, "top")}


@pytest.fixture(scope="module")
def router(tmp_path_factory):
    root = Path(shutil.copytree(ROUTER, tmp_path_factory.mktemp("r") / "router", ignore=IGNORE))
    result = build_file("parts/router.py", root=root, checks=False)
    assert result.built is not None, result.diagnostics
    from aicad.kernel.fab_bom import bom_build

    return result, bom_build(result, result.profile)


@pytest.mark.parametrize("part, id_, holes", [("left", "P18", 2), ("tray", "P20", 2)])
def test_the_showcase_sheets_are_byte_stable(router, tmp_path, part, id_, holes):
    from aicad.kernel.drawing import part_drawing
    from aicad.kernel.drawing_export import write_drawings

    result, bom = router
    runs = []
    for k in range(2):
        (d,) = write_drawings(result, result.profile, tmp_path / str(k), part=part, sections=[SHOWCASE[part]],
                              bom=bom)
        assert d["id"] == id_ and [Path(f).suffix for f in d["files"]] == [".svg", ".pdf", ".png"]
        runs.append([Path(f).read_bytes() for f in d["files"]])
    assert runs[0] == runs[1]
    sheet, _ = part_drawing(result, part, result.profile, sections=[SHOWCASE[part]], bom=bom)
    a = sheet.view("A")
    assert a.label == "A–A"
    hatches = [p for p in a.prims if isinstance(p, Hatch)]
    assert hatches and all(h.angle == 45.0 for h in hatches)
    # the hole row is cut along its axes: each hole draws its axis line in the section
    centre = [p for p in a.prims if getattr(p, "kind", None) == "centre"]
    assert len(centre) == holes, centre
    top = sheet.view("top")
    assert [p.text for p in top.prims if hasattr(p, "text") and p.layer != "dims"] == ["A", "A"]  # M9b's on dims
