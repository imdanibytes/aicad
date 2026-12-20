"""M9 Task 12 (spec §12) on the router: its assembly sheets, the iso of its 100-odd bodies by polygonal HLR, a
balloon on each made, bought and stock row with a visible part (leaders uncrossed, balloons apart), the hidden rows
noted, and the 79-row BOM table over two sheets; byte-stable. One router build per module (minutes cold), so `slow`."""
import math
import shutil
from pathlib import Path

import pytest

from aicad.drawing.model import Arc, Seg, Text
from aicad.drawing.pdf import write_pdf
from aicad.drawing.png import write_png
from aicad.fab.bom import none_in_model
from aicad.drawing.kernel import drawing_assembly as da
from aicad.project import build_file
from tests.drawing.test_assembly_drawing import balloon_ids, table_rows

pytestmark = pytest.mark.slow

ROUTER = Path(__file__).parents[2] / "examples" / "router"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")


@pytest.fixture(scope="module")
def router(tmp_path_factory):
    root = Path(shutil.copytree(ROUTER, tmp_path_factory.mktemp("r") / "router", ignore=IGNORE))
    result = build_file("parts/router.py", root=root, checks=False)
    assert result.built is not None, result.diagnostics
    from aicad.kernel.fab_bom import bom_build

    bom = bom_build(result, result.profile)
    return result, bom, da.assembly_drawing(result, result.profile, bom=bom)


def test_the_router_sheets(router, tmp_path):
    result, bom, (sheets, notes) = router
    assert len(sheets) >= 2 and [s.number for s in sheets] == list(range(1, len(sheets) + 1))
    # every row but a zero "none in the model" one (the router's washers), which bom.md gives as a line under its table
    zero = [r.id for r in bom.rows if none_in_model(r)]
    assert zero and all(r.qty == 0 for r in bom.rows if r.id in zero)
    assert [r[0] for s in sheets for r in table_rows(s)] == [r.id for r in bom.rows if r.id not in zero]
    seen = {da.row_for(bom, n.part.path).id for n, _ in da.view_bodies(result.built)}
    hidden = next((n.removeprefix("not visible: ").split(", ") for n in notes if n.startswith("not visible: ")), [])
    shown = balloon_ids(sheets[0])
    assert shown | set(hidden) == seen and not shown & set(hidden) and len(shown) >= 30
    assert not any(i.startswith("F") for i in seen)  # a fastener has no body
    view = sheets[0].view("iso")
    centres = {t.text: c.c for t in view.prims if isinstance(t, Text)
               for c in view.prims if isinstance(c, Arc) and c.r == da.BALLOON / 2 and math.dist(t.at, c.c) < 4}
    pts = list(centres.values())
    assert min(math.dist(a, b) for i, a in enumerate(pts) for b in pts[i + 1:]) >= da.BALLOON - 1e-6
    leaders = [p for p in view.prims if isinstance(p, Seg) and p.kind == "thin"]
    assert len(leaders) == len(shown)
    for i, a in enumerate(leaders):
        for b in leaders[i + 1:]:
            assert not da._cross(a.a, a.b, b.a, b.b)
    for k, s in enumerate(sheets):
        (tmp_path / f"assembly-{k + 1}.png").write_bytes(write_png(s))
    assert write_pdf(sheets).count(b"/Type /Page /Parent") == len(sheets)


def test_the_router_sheets_are_byte_stable(router):
    result, bom, (sheets, _) = router
    again, _ = da.assembly_drawing(result, result.profile, bom=bom)
    assert again == sheets and write_pdf(again) == write_pdf(sheets)
