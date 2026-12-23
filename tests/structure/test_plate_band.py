"""R2 Task 5 (spec §3, §11.1 "Plates", §11.3 "A drawn 40x40"): the plate band's coefficients against aicad's E·I
member (Batista within 1%, the corner rule's 1.78 and Li et al.'s 1.71, the stiff end 0.284), which members are
plates, a typical It's band, a drawn T-slot section read open (never Bredt's; R3: its J its own solve), and
`_core`'s wrong offset loop refused and read loop by loop (OCCT-053)."""
import numpy as np
import pytest
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common, BRepAlgoAPI_Cut
from OCP.BRepBuilderAPI import (BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon,
                                BRepBuilderAPI_MakeWire)
from OCP.TopAbs import TopAbs_FACE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS
from OCP.gp import gp_Ax2, gp_Circ, gp_Dir, gp_Pln, gp_Pnt

from aicad.structure.kernel.sections_solved import region
from aicad.kits.cnc.frame_data import EXTRUSIONS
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


def test_a_plate_read_across_its_short_span_is_bounded_by_the_ritz_short_side_factor():
    """R2 fix C, T5 I2 (spec §3: "a plate the slicer can only read along its short span is refused the band and
    held bounded"): corner supports give 1.01x an E·I member along an a x 2a plate's long side but 16x along its
    short side (the feasibility study's Ritz). A member running across the short span, once that factor passes the
    band's x2 (width/length about 1.056), is "bounded": its soft end the Ritz's corner factor at its aspect, never
    the x2 that does not hold there. The router's X plate (245 wide, read 150 long) is one."""
    assert mb.short_side(1.0) == pytest.approx(1.783, abs=1e-3) and mb.short_side(2.0) == pytest.approx(16.16)
    assert mb.short_side(1.5) == pytest.approx(5.579) and mb.short_side(6.0) == pytest.approx(620.9 * 1.2 ** 4)
    across = mb.plate(width=245.0, depth=12.0, length=150.0)
    assert across.kind == "bounded" and "across its short span" in across.model
    f = mb.short_side(245 / 150)
    assert 5.579 < f < 9.726  # between the Ritz's 1.5 and 1.75
    assert across.strong == pytest.approx((0.284, f)) and across.weak == pytest.approx((0.284, 1.5 * f))
    # the long way, square, or just past square (the factor still under x2): the plate band as before
    for w, length in ((200.0, 300.0), (340.0, 340.0), (205.0, 200.0)):
        band = mb.plate(width=w, depth=12.0, length=length)
        assert band.kind == "derived" and band.strong == (0.284, 2.0) and band.weak == (0.284, 3.0), (w, length)


def test_a_short_span_plates_in_plane_end_is_labelled_an_assumed_extrapolation():
    """R2 fix C2 (fix-C-rereview minor 2): the short-span soft end in plane (x7.58 on the router's X plate) applies a
    corner-supported plate's out-of-plane Ritz coefficient to its strong axis; the research checked that mapping by
    FE only for the near-square base. Its source's note and the band's words say "assumed:"."""
    assert "assumed: its in-plane use" in mb.SHORT_SIDE.note
    band = mb.plate(245, 10, 150)
    assert band.kind == "bounded" and "in plane (assumed: the out-of-plane coefficient extrapolated)" in band.model


def test_a_typical_it_is_a_band_of_ten_to_fifteen_percent_of_i():
    spec = EXTRUSIONS["HFS5-4040"]
    i_min = min(spec.ix.value, spec.iy.value)
    # R3 Task 6: the catalogue's J is now its traced outline's solve (tests/structure/test_warping_band.py); a
    # typical 0.1·I, still a J of your own's band, is read here on that J. Was `spec.j.value`, then 0.1·I
    band = mb.torsion(0.1 * i_min, i_min, typical=True)
    assert band.torsion == pytest.approx((0.1 / 0.15, 1.0))  # the J carried is 0.1·I: its stiff end 0.15·I
    assert band.kind == "typical" and "no warping credit" in band.model
    assert mb.torsion(18800.0, 139600.0, typical=False).torsion == (1.0, 1.0)
    # R2 fix C, T5 m6: an I of zero is no section to band: the member's own J, not a ZeroDivisionError
    assert mb.torsion(18800.0, 0.0, typical=True).torsion == (1.0, 1.0)


def test_the_plate_ratio_is_e1s_one_constant():
    """T5 m1: `member_bands.PLATE_RATIO` is `structure.data.PLATE_RATIO`, not a copy that can drift."""
    from aicad.structure import data

    assert mb.PLATE_RATIO is data.PLATE_RATIO or mb.PLATE_RATIO == data.PLATE_RATIO
    import inspect

    assert "PLATE_RATIO = " not in inspect.getsource(mb)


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


def test_a_drawn_t_slot_section_reads_its_own_solve():
    """E1's classifier read the bored section closed, 7.61cm⁴ (Bredt): at least 2.56x its own J, 4.0x item's 1.88.
    R3 (spec §2, plan Task 5): R2 held it to its outline's open wall, 3.27cm⁴ bored or not, 10 to 11.5% over its own
    warping solve (study A2: a class rule's known miss, on the unsafe side); it now reads the solve, 2.94cm⁴ bored and
    2.98 plain (the study's 2.933 and 2.973 at its finest mesh, A/400 converging from above)."""
    bored, plain = region(_t_slot(True), Z), region(_t_slot(False), Z)
    assert bored.kind == plain.kind == "open"  # the class still names it: open, never Bredt's closed cell
    assert bored.j / 1e4 == pytest.approx(2.933, rel=0.01) and plain.j / 1e4 == pytest.approx(2.973, rel=0.01)
    assert bored.j < plain.j and bored.j_source.startswith("the warping solve")
    assert bored.j < 76080 / 2.3
    # R2 fix C, T5 m5: and not collapsed: spec §3 compares it with item's 1.88cm⁴ for the real profile, whose drawing
    # this simplifies; the drawn section's solve reads 1.56x it (R2's open wall 1.74x)
    assert bored.j / 18800 == pytest.approx(1.565, abs=0.02)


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



@pytest.mark.parametrize("t, occt, under", [(2.6, 376.3, 0.17), (3.0, 282.9, 0.27)])
def test_occt_053s_second_case_is_refused_past_the_pinch(t, occt, under):
    """R2 fix C, T5 I1: a disc r20 with an r10 hole 5mm off centre, past its pinch (t over 2.5): OCCT's one loop
    (376.3, 282.9mm² net) was accepted under the old 0.2·t·P + 8t² band, 17% and 27% under the true crescent. The
    band on a holed face is now the face less t·P plus its corners' exact t² term, within 0.03·t·P + t²: refused,
    read loop by loop (R2 fix H1: a holed face is never offset whole, OCCT-059, so `_core` is not asked)."""
    from aicad.structure.kernel.sections_solved import _loops_core, _offset_area

    made = BRepBuilderAPI_MakeFace(gp_Pln(), _disc(20))
    made.Add(_disc(10, 5, 0, hole=True))
    face = made.Face()
    truth = sum(s * a for a, _, _, s in _loops_core(face, t))
    assert 1 - occt / truth == pytest.approx(under, abs=0.005)
    expected, band = np.pi * (400 - 100) - t * 2 * np.pi * 30, 0.03 * t * 2 * np.pi * 30 + t * t
    assert abs(occt - expected) > band  # OCCT's loop is outside it
    assert _offset_area(face, t) == pytest.approx(np.pi * (400 - 100) - t * 2 * np.pi * 30)  # the corner terms cancel
    sec = region(face, Z, walls_t=t, phi=0.5)
    assert sec.core == "loops"


def test_the_offset_area_carries_each_corners_exact_t_squared_term():
    """A t-offset's area: A − t·P + t²·Σtan(φ/2) over its corners (φ each turn, + where the material is convex)
    plus half each curved edge's turning: a 40mm square (4t²), a disc (πt²), a square hole (−4t²), exact."""
    from aicad.structure.kernel.sections_solved import _offset_area

    assert _offset_area(_rect(-20, 20, -20, 20), 3.0) == pytest.approx(34.0 ** 2)
    disc = BRepBuilderAPI_MakeFace(_disc(20), True).Face()
    assert _offset_area(disc, 3.0) == pytest.approx(np.pi * 17 ** 2)
    hole = BRepBuilderAPI_MakePolygon()
    for x, y in ((-2, -2), (-2, 2), (2, 2), (2, -2)):
        hole.Add(gp_Pnt(x, y, 0))
    hole.Close()
    made = BRepBuilderAPI_MakeFace(gp_Pln(), _disc(20))
    made.Add(hole.Wire())
    assert _offset_area(made.Face(), 1.0) == pytest.approx(np.pi * 19 ** 2 - 6 ** 2)


def test_a_slices_hole_loop_grows_in_the_loops_core():
    """R2 fix C (found with T5 I1's tighter guard, which sends more holed faces loop by loop): a 20mm square tube
    with an Ø18 bore, sliced, at walls 1.2: `MakeFace` laid the bore's loop on the slice's own plane, a valid FORWARD
    face holding the loop REVERSED, and OCCT's offset ignored that, so growing it by 1.2 shrank it to Ø15.6, a core of
    118.6mm² where the four corners left are 21.5 (OCCT-056: OpenCascade's, not aicad's misuse, as R2 fix C first
    said). R2 fix C3: a round loop is grown exactly (`_disc`), never by OpenCascade (it segfaults on small circles laid
    turned over, OCCT-060, C2's retry for this case)."""
    from aicad.kernel.faces import faces_of
    from aicad.structure.kernel.sections_solved import _loops_core
    from tests.structure.test_slicing import Tube, _shape

    plane = BRepBuilderAPI_MakeFace(gp_Pln(gp_Pnt(0, 0, 25), gp_Dir(0, 0, 1)), -1e3, 1e3, -1e3, 1e3).Face()
    [face] = faces_of(BRepAlgoAPI_Common(_shape(Tube()), plane).Shape())
    segment = 10.2 ** 2 * np.arccos(8.8 / 10.2) - 8.8 * np.sqrt(10.2 ** 2 - 8.8 ** 2)  # the grown bore past a side
    corners = 17.6 ** 2 - (np.pi * 10.2 ** 2 - 4 * segment)
    assert sum(s * a for a, _, _, s in _loops_core(face, 1.2)) == pytest.approx(corners, rel=1e-4)  # 21.5


def test_an_item_40x40_twists_230um_held_at_both_ends():
    """Spec §11.1 "Torsion" (the feasibility study: St Venant only, Hydro's G 26GPa): item's 40x40 (It 1.88cm⁴),
    400mm long, both ends held against twist, 50N at mid-span 150mm below its axis: about 230µm, the beam's bending
    made rigid so the twist alone is read. (The twin beams' 8 to 31µm, by end conditions, are the study's check.)"""
    from aicad.structure.frame import Beam, BeamFrame, Tie, solve

    f = BeamFrame()
    a, m, b = f.node((0.0, 0.0, 0.0)), f.node((200.0, 0.0, 0.0)), f.node((400.0, 0.0, 0.0))
    tool = f.node((200.0, 0.0, -150.0))
    for i, k in ((a, m), (m, b)):
        f.beams.append(Beam(i, k, 69000.0, 26000.0, 1e9, 1e12, 1e12, 18800.0, 0.0, 0.0, (0, 1, 0)))
    f.ties.append(Tie(m, tool, arm=True))
    sol = solve(f, {a: range(6), b: range(6)}, {tool: np.array([0.0, 50.0, 0.0, 0.0, 0.0, 0.0])})
    assert sol.u[tool][1] * 1000 == pytest.approx(230.0, rel=0.005)


def test_a_section_five_times_as_wide_as_deep_is_a_plate_however_its_sides_round():
    assert mb.plate(50.0, 10.0, 40.0) and mb.plate(50.0 - 1e-9, 10.0 + 1e-9, 40.0)
    assert mb.plate(49.9, 10.0, 40.0) is None
