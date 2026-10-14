"""R2 Task 5 (spec §3, §11.1 "Plates", §11.3 "A drawn 40x40"): the plate band's coefficients against aicad's E·I
member (Batista within 1%, the corner rule's 1.78 and Li et al.'s 1.71, the stiff end 0.284), which members are
plates, a typical It's band, a drawn T-slot section held to its open wall's J (never Bredt's), and `_core`'s wrong
offset loop refused and read loop by loop (OCCT-053)."""
import numpy as np
import pytest
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.BRepBuilderAPI import (BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon,
                                BRepBuilderAPI_MakeWire)
from OCP.TopAbs import TopAbs_FACE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS
from OCP.gp import gp_Ax2, gp_Circ, gp_Dir, gp_Pln, gp_Pnt

from aicad.kernel.sections import region
from aicad.parts.frame_data import EXTRUSIONS
from aicad.structure import member_bands as mb

Z = np.array([0.0, 0.0, 1.0])


def test_the_plate_coefficients_against_aicads_ei_member():
    assert mb.SS2 / mb.STRIP_UNIFORM == pytest.approx(1.0, abs=0.01)  # Batista's strip against 5/384
    assert mb.versus_member(mb.SS4, mb.STRIP_UNIFORM) == pytest.approx(0.284, abs=5e-4)
    assert mb.versus_member(mb.CORNER, mb.STRIP_UNIFORM) == pytest.approx(1.78, abs=0.005)
    assert mb.versus_member(mb.CORNER_POINT, mb.STRIP_POINT) == pytest.approx(1.71, abs=0.005)
    assert mb.STIFF == 0.284 and mb.SOFT_IN_PLANE == 2.0 and mb.OUT_OF_PLANE_SOFT == 3.0


def test_which_members_are_plates():
    table = mb.plate(width=200.0, depth=12.0, length=300.0)
    assert table is not None and table.weak == (0.284, 3.0) and table.strong == (0.284, 2.0)
    assert table.factor("weak", "centre") == pytest.approx((0.284 + 3.0) / 2)
    assert mb.plate(width=100.0, depth=12.0, length=600.0) is None  # a strip 6x longer than wide: a beam
    assert mb.plate(width=20.0, depth=20.0, length=300.0) is None  # a bar


def test_a_typical_it_is_a_band_of_ten_to_fifteen_percent_of_i():
    spec = EXTRUSIONS["HFS5-4040"]
    i_min = min(spec.ix.value, spec.iy.value)
    band = mb.torsion(spec.j.value, i_min, typical=True)
    assert band.torsion == pytest.approx((0.1 / 0.15, 1.0))  # the J carried is 0.1·I: its stiff end 0.15·I
    assert band.kind == "typical" and "no warping credit" in band.model
    assert mb.torsion(18800.0, 139600.0, typical=False).torsion == (1.0, 1.0)


def _rect(x0, x1, y0, y1):
    p = BRepBuilderAPI_MakePolygon()
    for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
        p.Add(gp_Pnt(x, y, 0))
    p.Close()
    return BRepBuilderAPI_MakeFace(p.Wire(), True).Face()


def _disc(r, cx=0.0, cy=0.0, hole=False):
    e = BRepBuilderAPI_MakeEdge(gp_Circ(gp_Ax2(gp_Pnt(cx, cy, 0), gp_Dir(0, 0, -1 if hole else 1)), r)).Edge()
    return BRepBuilderAPI_MakeWire(e).Wire()


def _t_slot(bore: bool):
    """A drawn 40 x 40 T-slot section (mouth 8, lip 4.5, head 14 x 7): the feasibility study's."""
    shape = _rect(-20, 20, -20, 20)
    for s in (1, -1):
        for r in ((s * 20 - s * 4.5, s * 20, -4, 4), (s * 8.5, s * 15.5, -7, 7),
                  (-4, 4, s * 20 - s * 4.5, s * 20), (-7, 7, s * 8.5, s * 15.5)):
            x0, x1, y0, y1 = r
            shape = BRepAlgoAPI_Cut(shape, _rect(min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1))).Shape()
    if bore:
        shape = BRepAlgoAPI_Cut(shape, BRepBuilderAPI_MakeFace(_disc(4), True).Face()).Shape()
    walk = TopExp_Explorer(shape, TopAbs_FACE)
    return TopoDS.Face(walk.Current())


def test_a_drawn_t_slot_section_is_held_to_its_open_walls_j():
    """E1's classifier read the bored section closed, 7.61cm⁴ (Bredt): at least 2.56x its own J, 4.0x item's 1.88."""
    bored, plain = region(_t_slot(True), Z), region(_t_slot(False), Z)
    assert bored.kind == plain.kind == "open"
    assert bored.j == pytest.approx(plain.j) and bored.j / 1e4 < 3.3  # the outline's open wall: 3.27cm⁴
    assert bored.j < 76080 / 2.3


def test_a_tube_is_still_a_closed_cell():
    p = BRepBuilderAPI_MakePolygon()
    for x, y in ((-10, -10), (10, -10), (10, 10), (-10, 10)):
        p.Add(gp_Pnt(x, y, 0))
    p.Close()
    q = BRepBuilderAPI_MakePolygon()
    for x, y in ((-9, -9), (-9, 9), (9, 9), (9, -9)):
        q.Add(gp_Pnt(x, y, 0))
    q.Close()
    made = BRepBuilderAPI_MakeFace(gp_Pln(), p.Wire())
    made.Add(q.Wire())
    assert region(made.Face(), Z).kind == "closed"


def test_a_wrong_offset_loop_is_refused_and_the_core_read_loop_by_loop():
    """OCCT-053: a disc r20 with a 4 x 4 hole at (3, 2): the offset's one 391.79mm² loop was taken as the core (an
    effective section 2.29x too stiff); refused, the loops' core is the r19.5 disc less the 5 x 5 hole, 1169.59."""
    hole = BRepBuilderAPI_MakePolygon()
    for x, y in ((1, 0), (1, 4), (5, 4), (5, 0)):
        hole.Add(gp_Pnt(x, y, 0))
    hole.Close()
    made = BRepBuilderAPI_MakeFace(gp_Pln(), _disc(20))
    made.Add(hole.Wire())
    sec = region(made.Face(), Z, walls_t=0.5, phi=0.5)
    assert sec.core == "loops"
    core = 1169.5906
    assert sec.area_eff == pytest.approx((sec.area - core) + 0.5 * core, rel=1e-4)



def test_an_item_40x40_twists_230um_held_at_both_ends():
    """Spec §11.1 "Torsion" (the feasibility study: St Venant only, Hydro's G 26GPa): item's 40x40 (It 1.88cm⁴),
    400mm long, both ends held against twist, 50N at mid-span 150mm below its axis: about 230µm, the beam's bending
    made rigid so the twist alone is read. (The twin beams' 8 to 31µm, by end conditions, are the study's check.)"""
    from aicad.structure.frame import Beam, Frame, Tie, solve

    f = Frame()
    a, m, b = f.node((0.0, 0.0, 0.0)), f.node((200.0, 0.0, 0.0)), f.node((400.0, 0.0, 0.0))
    tool = f.node((200.0, 0.0, -150.0))
    for i, k in ((a, m), (m, b)):
        f.beams.append(Beam(i, k, 69000.0, 26000.0, 1e9, 1e12, 1e12, 18800.0, 0.0, 0.0, (0, 1, 0)))
    f.ties.append(Tie(m, tool, arm=True))
    sol = solve(f, {a: range(6), b: range(6)}, {tool: np.array([0.0, 50.0, 0.0, 0.0, 0.0, 0.0])})
    assert sol.u[tool][1] * 1000 == pytest.approx(230.0, rel=0.005)
