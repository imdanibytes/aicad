"""The organic shapes example (`examples/organic`, 2026-10-28): three forms that are not boxes, each from a few lines
of math. The vase (a radius formula with eight twisted flutes, hollow, open at the top), the propeller (three skins
through NACA airfoil rings on a hub that closes to a point) and the controller (an implicit blend of an ellipsoid
and two capsules, hollow, split into a top and a bottom shell) all build clean, each one valid solid of the size its
docstring gives, its walls the thickness asked."""
import math
import shutil
from pathlib import Path

import pytest
from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepExtrema import BRepExtrema_DistShapeShape

from aicad import build_file
from aicad.kernel.faces import is_valid, solids_of, volume_props
from aicad.refs.tags import Tag
from tests.examples.golden import golden_test

ORGANIC = Path(__file__).parents[2] / "examples" / "organic"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")

pytestmark = pytest.mark.slow


@pytest.fixture(scope="module")
def root(tmp_path_factory):
    return Path(shutil.copytree(ORGANIC, tmp_path_factory.mktemp("o") / "organic", ignore=IGNORE))


@pytest.fixture(scope="module")
def built(root):
    return {name: build_file(f"parts/{name}.py", root=root) for name in ("vase", "propeller", "controller")}


def _box(shape) -> tuple:
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(shape, box, False, False)
    lo, hi = box.CornerMin(), box.CornerMax()
    return lo.X(), lo.Y(), lo.Z(), hi.X(), hi.Y(), hi.Z()


def _solid(node):
    shape = node.local_body.shape
    assert is_valid(shape) and len(solids_of(shape)) == 1
    return shape


def test_each_builds_clean(built):
    for name, result in built.items():
        assert result.built is not None, name
        bad = [c for c in result.checks if not c.passed]
        assert not bad, [c.message for c in bad]
        loud = [d for d in result.diagnostics if d.level in ("error", "warning") and d.suppressed_reason is None]
        assert not loud, [(name, d.code, d.message[:200]) for d in loud]


def test_the_vase_is_hollow_with_a_wall_of_2_5mm(built):
    node = built["vase"].built
    shape = _solid(node)
    x0, y0, z0, x1, y1, z1 = _box(shape)
    assert (z0, z1) == (pytest.approx(0, abs=1e-3), pytest.approx(180, abs=0.05))
    assert 115 < x1 - x0 < 125  # 62mm at the belly plus a flute
    table = node.local_body.table
    [side] = table.faces_with(Tag(node.part.body, "side"))
    walls = [BRepExtrema_DistShapeShape(side.face, inner.face).Value()
             for inner in table.faces_with(Tag(node.part.body, "inner"))]
    assert min(walls) == pytest.approx(2.5, abs=0.05)  # the side's wall; the floor's corner reads more
    # a thin wall: far less than the solid the side encloses (about 1.1 litre)
    assert volume_props(shape, exact=True).Mass() == pytest.approx(145302, rel=1e-3)


def test_the_propeller_is_160mm_across_on_its_hub(built):
    shape = _solid(built["propeller"].built)
    x0, y0, z0, x1, y1, z1 = _box(shape)
    reach = max(math.hypot(x, y) for x in (x0, x1) for y in (y0, y1))
    assert 80 <= reach < 80 * math.sqrt(2)
    assert z0 == pytest.approx(0, abs=1e-3) and z1 == pytest.approx(54, abs=0.05)  # the hub's nose closes on its tip
    assert volume_props(shape, exact=True).Mass() == pytest.approx(61091, rel=1e-3)


def test_the_controller_splits_at_z_0_into_two_hollow_shells(built):
    result = built["controller"]
    top, bottom = (result.built.children[k] for k in ("top", "bottom"))
    t, b = _box(_solid(top)), _box(_solid(bottom))
    assert t[2] == pytest.approx(0, abs=5e-3) and b[5] == pytest.approx(0, abs=5e-3)  # a B-spline's tight bounds
    assert t[5] == pytest.approx(16, abs=0.1) and b[2] < -20
    assert b[3] - b[0] == pytest.approx(147, abs=1.0)  # about 150mm across the grips, which dip below the split
    for node in (top, bottom):
        assert Tag(node.part.body, "inner") in {tag for tags in node.local_body.table.faces.values() for tag in tags}


# the example's golden (tests/examples/golden.py)
test_unchanged = golden_test("organic/parts/controller.py", "organic/parts/propeller.py", "organic/parts/vase.py")
