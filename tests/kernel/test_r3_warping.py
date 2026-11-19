"""R3 plan Task 5 (spec §2, §10.1 "Sections"): the warping-function section solve (`aicad.structure.kernel.warping`) against
the textbook (Roark's rectangle and πd⁴/32 within 1%, a thin strip's bt³/3 within 2%) and the feasibility study's
drawn 40 x 40 T-slot; `region` reading the solve on every slice but a plain rectangle, a circle or an annulus, with
its C_w, shear centre and words; the store keyed so a moved or mirrored polygon hits, a corrupt entry a miss; and the
class rule as the fallback, labelled (Decision 7)."""
import math

import numpy as np
import pytest
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.BRepBuilderAPI import (BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon,
                                BRepBuilderAPI_MakeWire, BRepBuilderAPI_Transform)
from OCP.TopAbs import TopAbs_FACE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS
from OCP.gp import gp_Ax2, gp_Circ, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec

from aicad.kernel import solve_store
from aicad.structure.kernel import warping
from aicad.structure.kernel.sections_solved import props, region
from aicad.structure.sections import roark_rectangle

Z = np.array([0.0, 0.0, 1.0])


def _poly(points):
    p = BRepBuilderAPI_MakePolygon()
    for x, y in points:
        p.Add(gp_Pnt(x, y, 0))
    p.Close()
    return BRepBuilderAPI_MakeFace(p.Wire(), True).Face()


def _rect(x0, x1, y0, y1):
    return _poly(((x0, y0), (x1, y0), (x1, y1), (x0, y1)))


def _circle(r, hole=False):
    e = BRepBuilderAPI_MakeEdge(gp_Circ(gp_Ax2(gp_Pnt(0, 0, 0), gp_Dir(0, 0, -1 if hole else 1)), r)).Edge()
    return BRepBuilderAPI_MakeWire(e).Wire()


def _first_face(shape):
    walk = TopExp_Explorer(shape, TopAbs_FACE)
    return TopoDS.Face(walk.Current())


def _disc(r, bore=0.0):
    made = BRepBuilderAPI_MakeFace(_circle(r), True)
    if bore:
        made.Add(_circle(bore, hole=True))
    return made.Face()


def _t_slot(bore: bool):
    """The feasibility study's drawn 40 x 40 T-slot section (mouth 8, lip 4.5, head 14 x 7; an Ø8 bore or none):
    tests/structure/test_r2_members.py's."""
    shape = _rect(-20, 20, -20, 20)
    for s in (1, -1):
        for x0, x1, y0, y1 in ((s * 20 - s * 4.5, s * 20, -4, 4), (s * 8.5, s * 15.5, -7, 7),
                               (-4, 4, s * 20 - s * 4.5, s * 20), (-7, 7, s * 8.5, s * 15.5)):
            shape = BRepAlgoAPI_Cut(shape, _rect(min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1))).Shape()
    if bore:
        shape = BRepAlgoAPI_Cut(shape, _disc(4)).Shape()
    return _first_face(shape)


def _angle(t=3.0, size=40.0):
    """An L size x size x t, its corner at the origin."""
    return _poly(((0, 0), (size, 0), (size, t), (t, t), (t, size), (0, size)))


def _moved(face, dx, dy, dz=0.0):
    tr = gp_Trsf()
    tr.SetTranslation(gp_Vec(dx, dy, dz))
    return TopoDS.Face(BRepBuilderAPI_Transform(face, tr, True).Shape())


def _mirrored(face, along):
    """`face` mirrored through the plane through the origin square to the in-plane `along` (the normal kept)."""
    tr = gp_Trsf()
    tr.SetMirror(gp_Ax2(gp_Pnt(0, 0, 0), gp_Dir(*along)))
    return TopoDS.Face(BRepBuilderAPI_Transform(face, tr, True).Shape())


@pytest.fixture
def counted(monkeypatch, tmp_path):
    """Every solve counted, the in-process memo and the store empty (a store of this test's own)."""
    monkeypatch.setenv("AICAD_CACHE_DIR", str(tmp_path / "store"))
    calls = []
    solve = warping._solve

    def counting(poly):
        calls.append(poly.area)
        return solve(poly)

    monkeypatch.setattr(warping, "_solve", counting)
    monkeypatch.setattr(warping, "_memo", {})
    return calls


# --- against the textbook ---------------------------------------------------------------------------------------------

@pytest.mark.parametrize("w, h", [(40, 10), (20, 20)])
def test_the_solve_is_roarks_rectangle(w, h):
    assert warping.solve_section(_rect(-w / 2, w / 2, -h / 2, h / 2), Z).j == pytest.approx(roark_rectangle(w, h),
                                                                                            rel=0.01)


@pytest.mark.parametrize("d, bore", [(20, 0), (20, 16)], ids=["rod", "tube"])
def test_the_solve_is_a_rounds_polar_moment(d, bore):
    s = warping.solve_section(_disc(d / 2, bore / 2), Z)
    assert s.j == pytest.approx(math.pi * (d ** 4 - bore ** 4) / 32, rel=0.01)
    assert s.cw < 1e-6 * s.j and np.linalg.norm(s.shear_centre) < 1e-3  # a round neither warps nor sits off


def test_a_thin_strips_solve_is_bt3_over_3():
    s = warping.solve_section(_rect(-50, 50, -0.5, 0.5), Z)
    assert s.j == pytest.approx(100 * 1 ** 3 / 3, rel=0.02)


@pytest.mark.parametrize("bore, study", [(False, 2.973e4), (True, 2.933e4)], ids=["no bore", "Ø8 bore"])
def test_the_drawn_t_slot_against_the_study(bore, study):
    """Study A2: the drawn 40 x 40's FE J (its convergence run's finest mesh), and its C_w 6.72e6mm⁶; symmetric, so
    its shear centre on its centroid."""
    s = warping.solve_section(_t_slot(bore), Z)
    assert s.j == pytest.approx(study, rel=0.01)
    assert s.cw == pytest.approx(6.72e6, rel=0.02) and np.linalg.norm(s.shear_centre) < 0.01
    # R3 Task 6 (Task 5's review): the slices' mesh is A/200 (was "A/400")
    assert s.mesh > 100 and "the warping solve (sectionproperties 3.10" in s.source and "A/200" in s.source


def test_an_angles_shear_centre_is_at_its_corner():
    """Study A2: an L 40 x 40 x 3's shear centre 13.5mm off its centroid, at (9.54, 9.54) from it: the legs' meeting
    (thin-wall theory puts it at the corner of the midlines, (1.5, 1.5) here), J 682.5mm⁴."""
    face = _angle()
    s = warping.solve_section(face, Z)
    _, c, _ = props(face)
    a, b = warping._basis(Z)
    sc = c + np.asarray(s.shear_centre)
    assert float(np.linalg.norm(s.shear_centre)) == pytest.approx(13.5, rel=0.02)
    assert float(sc @ a) ** 2 + float(sc @ b) ** 2 == pytest.approx(2 * 1.5 ** 2, abs=0.5)
    assert s.j == pytest.approx(682.5, rel=0.01)


# --- in region -------------------------------------------------------------------------------------------------------

def test_region_reads_the_solve_on_a_drawn_t_slot():
    """Spec §2: a drawn section reads its own solve; R2's open-wall hold (3.27cm⁴, 10 to 11.5% over it) goes. Its
    kind keeps the class's name for its other readings."""
    sec = region(_t_slot(True), Z)
    solved = warping.solve_section(_t_slot(True), Z)
    assert sec.kind == "open" and sec.j == solved.j and sec.cw == solved.cw
    assert sec.j_source == solved.source
    assert np.allclose(sec.shear_centre, sec.centre, atol=0.01)


def test_region_keeps_the_exact_rules():
    """A plain rectangle (four vertices: Roark is exact enough), a circle and an annulus are never solved."""
    rect = region(_rect(-20, 20, -5, 5), Z)
    assert rect.kind == "solid" and rect.j == pytest.approx(roark_rectangle(40, 10), rel=1e-9)
    assert rect.j_source.startswith("Roark's rectangle") and rect.cw is None and rect.shear_centre is None
    turned = region(_poly(((0, 0), (40, 30), (34, 38), (-6, 8))), Z)  # a 50 x 10 rectangle turned
    assert turned.j == pytest.approx(roark_rectangle(50, 10), rel=1e-6) and turned.j_source.startswith("Roark's")
    for face, d in ((_disc(10), (20, 0)), (_disc(10, 8), (20, 16))):
        sec = region(face, Z)
        assert sec.kind == "round" and sec.j == pytest.approx(math.pi * (d[0] ** 4 - d[1] ** 4) / 32, rel=1e-6)
        assert sec.j_source.startswith("πd⁴/32") and sec.cw is None


def test_region_solves_a_quadrilateral_that_is_no_rectangle():
    """A trapezoid has four vertices but is no rectangle: Roark's equivalent rectangle is not its J."""
    sec = region(_poly(((-20, -5), (20, -5), (10, 5), (-10, 5))), Z)
    assert sec.j_source.startswith("the warping solve") and sec.cw is not None


def test_region_reads_an_angles_shear_centre():
    sec = region(_angle(), Z)
    assert sec.kind == "open" and sec.j == pytest.approx(682.5, rel=0.01)
    assert float(np.linalg.norm(np.subtract(sec.shear_centre, sec.centre))) == pytest.approx(13.5, rel=0.02)


def test_a_failed_solve_falls_back_to_the_class_rule_and_says_so(monkeypatch):
    """R3 plan Decision 7: the conversion or the solve raising is the class rule, never silent."""
    def fail(poly):
        raise RuntimeError("the mesher gave up")

    monkeypatch.setattr(warping, "_solve", fail)
    monkeypatch.setattr(warping, "_memo", {})
    monkeypatch.setenv("AICAD_CACHE_DIR", str(solve_store.store_dir() / "empty"))
    sec = region(_t_slot(True), Z)
    assert sec.kind == "open" and sec.j / 1e4 == pytest.approx(3.271, abs=0.01)  # R2's open wall (study A2)
    assert sec.j_source == "the class rule, the open wall's ½∮t³/3 (the solve failed: RuntimeError: the mesher gave up)"
    assert sec.cw is None and sec.shear_centre is None


# --- the store -------------------------------------------------------------------------------------------------------

def test_a_moved_or_mirrored_polygon_hits_the_store(counted):
    """Spec §10.1: the cache returns identical values for a mirrored or moved polygon (one solve, the canonical
    polygon's); the mirror's shear centre is mirrored."""
    face = _angle()
    first = warping.solve_section(face, Z)
    moved = warping.solve_section(_moved(face, 123.456, -78.9, 5.0), Z)
    flipped = warping.solve_section(_mirrored(face, (1, 0, 0)), Z)
    both = warping.solve_section(_mirrored(_mirrored(face, (1, 0, 0)), (0, 1, 0)), Z)
    assert len(counted) == 1
    assert first.j == moved.j == flipped.j == both.j and first.cw == moved.cw == flipped.cw == both.cw
    assert np.allclose(moved.shear_centre, first.shear_centre, atol=2e-3)
    m = np.diag([-1.0, 1.0, 1.0])
    assert np.allclose(flipped.shear_centre, m @ np.asarray(first.shear_centre), atol=2e-3)
    assert np.allclose(both.shear_centre, -np.asarray(first.shear_centre) * np.array([1, 1, 0]), atol=2e-3)


def test_the_store_persists_across_processes(counted):
    """A new process (the in-process memo empty) reads the solve from the store, under the store's sections/."""
    face = _rect(-20, 20, -20, 20)
    face = BRepAlgoAPI_Cut(face, _rect(-5, 15, -5, 15)).Shape()
    face = _first_face(face)
    first = warping.solve_section(face, Z)
    files = set((solve_store.store_dir() / "sections").glob("*.npz"))
    warping._memo.clear()
    again = warping.solve_section(face, Z)
    assert len(counted) == 1 and again == first and files


def test_a_corrupt_store_entry_is_a_miss(counted):
    face = _poly(((0, 0), (30, 0), (30, 4), (17, 4), (17, 20), (13, 20), (13, 4), (0, 4)))  # a tee
    first = warping.solve_section(face, Z)
    key = solve_store.digest(warping.version(), warping.normalised(warping.polygon(face, Z))[0].wkb)
    path = solve_store.store_dir() / "sections" / f"{key}.npz"
    path.write_bytes(b"garbage")
    warping._memo.clear()
    again = warping.solve_section(face, Z)
    assert len(counted) == 2 and again == first
    assert solve_store.get("sections", key) is not None  # and the fresh solve was stored over it


def test_the_key_names_the_solver():
    v = warping.version()
    assert "sectionproperties 3.10" in v and f"A/{warping.MESH}" in v and warping.RULE in v


def test_a_hole_touching_its_outline_is_never_meshed(counted):
    """The mesher (Triangle, cytriangle 3.0.2) segfaults on rings that touch, about one run in five
    (tests/kernel/test_r3_triangle_crash.py): `_apart` refuses them first, and `region` falls back, saying why."""
    from OCP.gp import gp_Ax2 as Ax2

    e = BRepBuilderAPI_MakeEdge(gp_Circ(Ax2(gp_Pnt(17, 5, 0), gp_Dir(0, 0, 1)), 3.0)).Edge()
    disc = BRepBuilderAPI_MakeFace(BRepBuilderAPI_MakeWire(e).Wire(), True).Face()
    face = _first_face(BRepAlgoAPI_Cut(_rect(0, 20, 0, 10), disc).Shape())
    with pytest.raises(warping.SolveFailed, match="a hole touches its outline"):
        warping.solve_section(face, Z)
    sec = region(face, Z)
    assert not counted and sec.cw is None
    assert sec.j_source.startswith("the class rule, ") and "(the solve failed: SolveFailed: a hole touches its " \
                                                            "outline on a 1µm grid" in sec.j_source


def test_a_members_words_name_how_its_j_was_found():
    """Spec §10.2: a solved section names its mesh; a fallback says why (Decision 7)."""
    import dataclasses

    from aicad.kernel.members import torsion_words

    solved, rect = region(_t_slot(True), Z), region(_rect(-20, 20, -5, 5), Z)
    failed = dataclasses.replace(solved, j_source="the class rule, the open wall's ½∮t³/3 (the solve failed: X)")
    words = torsion_words([solved, solved, rect, failed])
    assert words == ("J by the warping solve (sectionproperties 3.10.2, mesh A/200) at 2, an exact rule (Roark's "
                     "rectangle, πd⁴/32) at 1, the class rule, the open wall's ½∮t³/3 (the solve failed: X) at 1 of "
                     "its 4 slices' regions"), words
    assert torsion_words([failed, failed]).startswith("J by the class rule at 2 (the first the open wall's")
    assert torsion_words([]) == ""


def test_the_build_and_check_caches_key_the_solvers_version():
    """A sectionproperties upgrade can move a J, so a cached holds or tip_ok result re-runs (aicad.cache._versions,
    which the check cache keys on)."""
    from importlib.metadata import version

    from aicad.cache import _versions

    assert _versions()["sectionproperties"] == version("sectionproperties")
