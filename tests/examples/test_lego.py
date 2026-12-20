"""The Lego example (`examples/lego`): a small house (8 x 6 studs, 3 courses: 40 elements) builds clean, its checks
passing and no element overlapping another as placed; the elements are instanced (one body per class); a 1 x 4
brick is LEGO's size, 0.1mm short each side, and weighs what its geometry gives in ABS; a stud sits by its tube at
the nominal line contact. The street builds its cottages as one, instanced."""
import shutil
from pathlib import Path

import pytest
from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepExtrema import BRepExtrema_DistShapeShape

from aicad import build_file
from aicad.cache import BuildCache
from aicad.kernel.measure_expr import measure
from tests.examples.golden import golden_test

LEGO = Path(__file__).parents[2] / "examples" / "lego"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")
SMALL = {"width": "64mm", "depth": "48mm", "courses": "28.8mm"}

pytestmark = pytest.mark.slow


@pytest.fixture(scope="module")
def root(tmp_path_factory):
    return Path(shutil.copytree(LEGO, tmp_path_factory.mktemp("l") / "lego", ignore=IGNORE))


@pytest.fixture(scope="module")
def result(root):
    return build_file("parts/house.py", root=root, overrides=SMALL, cache=BuildCache.for_root(root))


def test_it_builds_clean(result):
    assert result.built is not None
    bad = [c for c in result.checks if not c.passed]
    assert not bad, [c.message for c in bad]
    loud = [d for d in result.diagnostics if d.level in ("error", "warning")]
    assert not loud, [(d.code, d.message[:200]) for d in loud]  # parts-overlap read every pair: none overlap
    assert len(result.checks) == 2


def test_it_has_the_elements_the_layout_placed(result):
    kids = list(result.built.children)
    assert sum(k.startswith("brick1x4s[") for k in kids) == 7 and sum(k.startswith("slope4x2s[") for k in kids) == 6
    leaves = [n for n, _ in result.built.bodies()]
    assert len(leaves) == 40
    shapes = {}
    for node, body in result.built.bodies():  # one body per class, placed (M6c instancing, with a cache)
        shapes.setdefault(type(node.part).__name__, []).append(body.shape)
    for kind, bodies in shapes.items():
        assert all(b.IsPartner(bodies[0]) for b in bodies), kind


def test_a_brick_is_legos_size_and_weight(result):
    brick = next(n for n, _ in result.built.bodies() if type(n.part).__name__ == "Brick1x4")
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(brick.local_body.shape, box, False, False)
    lo, hi = box.CornerMin(), box.CornerMax()
    sizes = sorted([hi.X() - lo.X(), hi.Y() - lo.Y()])
    assert sizes == pytest.approx([7.8, 31.8], abs=1e-6)  # 0.1mm of play each side
    assert hi.Z() - lo.Z() == pytest.approx(9.6 + 1.7, abs=1e-6)  # the brick and its studs
    out = measure(result, "mass(brick1x4s[0])")["value"]
    assert out["value"] == pytest.approx(1.40, abs=0.01)  # g, ABS at 1.04g/cm³


def test_the_street_is_one_cottage_instanced(root):
    street = build_file("parts/street.py", root=root, overrides={"count": "512mm"},  # two cottages
                        cache=BuildCache.for_root(root))
    assert street.built is not None and all(c.passed for c in street.checks)
    assert len(list(street.built.bodies())) == 2 * 257
    a, b = (street.built.children[f"cottages[{k}]"] for k in (0, 1))
    sa, sb = a.children["base"].local_body.shape, b.children["base"].local_body.shape
    assert sa.IsPartner(sb)


def test_the_tube_clears_four_studs_by_the_published_microns():
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt

    from tests.helpers import example_lib

    with example_lib(LEGO):
        from lib import lego
    tube = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1)), lego.TUBE_R, 5).Shape()
    stud = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(4, 4, 0), gp_Dir(0, 0, 1)), lego.STUD_R, 5).Shape()
    gap = BRepExtrema_DistShapeShape(tube, stud).Value()
    assert gap == pytest.approx(4 * 2 ** 0.5 - lego.STUD_R - lego.TUBE_R, abs=1e-6)
    assert 0 < gap < 0.005  # 2µm: a line contact, the plastic's give is the clutch


def test_the_graphs_contacts_read_once_a_place_are_each_pairs_own(result):
    """`Graph` reads the contacts of a pair of bodies once for each relative place (`PlacedPairs`) and carries them
    to where each like pair stands: the same contacts, pair by pair, as reading each pair itself."""
    from aicad.kernel.boxes import bnd_meeting
    from aicad.kernel.connections import Graph, contacts

    g = Graph(result.built)
    names = sorted(g.kids)
    pairs = bnd_meeting([g.boxes[n] for n in names])
    assert len(pairs) > 100
    for i, j in pairs:
        got, want = g.link(names[i], names[j]).contacts, contacts(g.kids[names[i]], g.kids[names[j]])
        assert [(c.a, c.b) for c in got] == [(c.a, c.b) for c in want]
        for c, w in zip(got, want):
            assert c.centre == pytest.approx(w.centre, abs=1e-6) and c.normal == pytest.approx(w.normal, abs=1e-9)
            assert c.area == pytest.approx(w.area, rel=1e-9) and len(c.faces) == len(w.faces)
    assert len(g._placed.values) < len(pairs)  # like pairs share a reading (93 places of 124 pairs, a small house)


# the example's golden (tests/examples/golden.py)
test_unchanged = golden_test("lego/parts/house.py", "lego/parts/street.py")
