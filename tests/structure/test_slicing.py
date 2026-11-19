"""Slicing a placed part (E1 Task 2, spec §3): exact integrals of a slice against the textbook values, the classes,
the walls and infill, stations at every step of a box-built part."""
import math

import pytest

from aicad import Box, Cylinder, Extrude, Holes, Length, Part, Sketch, build, mm, xyz
from aicad.structure.kernel.sections_solved import breakpoints, slice_regions, stations


def _shape(part):
    result = build(part)
    assert result.ok, result
    return result.built.shape


class Bar(Part):
    process = "fdm"
    material = "petg"

    def build(self):
        self.body = Box(20 * mm, 10 * mm, 100 * mm)


class Tube(Part):
    def build(self):
        self.body = Box(20 * mm, 20 * mm, 50 * mm)
        self.bore = Holes(18 * mm).through(self.body.top)


class Rod(Part):
    def build(self):
        self.body = Cylinder(4 * mm, 50 * mm)


class Step(Part):
    """A 40 x 40 x 10 foot under a 10 x 10 x 60 post: a step."""

    def build(self):
        self.foot = Box(40 * mm, 40 * mm, 10 * mm)
        self.post = Box(10 * mm, 10 * mm, 60 * mm).at(0 * mm, 0 * mm, 10 * mm)


def test_a_bars_slice_is_exact():
    [s] = slice_regions(_shape(Bar()), (0, 0, 1), 50.0)
    assert s.area == pytest.approx(200) and s.centre == pytest.approx((0, 0, 50))
    assert s.i1 == pytest.approx(10 * 20 ** 3 / 12) and s.i2 == pytest.approx(20 * 10 ** 3 / 12)
    assert s.kind == "solid" and s.j == pytest.approx(20 * 1000 / 3 - 0.21e4 + 0.0175e8 / 20 ** 4)
    assert s.extent((1, 0, 0)) == pytest.approx(20) and s.extent((0, 1, 0)) == pytest.approx(10)
    assert s.area_eff == s.area and s.holes == 0


def test_walls_and_infill_reduce_the_section():
    [s] = slice_regions(_shape(Bar()), (0, 0, 1), 50.0, walls_t=1.2, phi=0.563)
    core = (20 - 2.4) * (10 - 2.4)
    assert s.area_eff == pytest.approx(200 - (1 - 0.563) * core, rel=1e-6)
    assert s.i1_eff == pytest.approx(10 * 20 ** 3 / 12 - (1 - 0.563) * 7.6 * 17.6 ** 3 / 12, rel=1e-6)
    [tube] = slice_regions(_shape(Tube()), (0, 0, 1), 25.0, walls_t=1.2, phi=0.563)
    assert tube.area - 15 < tube.area_eff < tube.area - 5  # its 1mm sides are all walls: a core only in its corners
    [thin] = slice_regions(_shape(Tube()), (0, 0, 1), 25.0, walls_t=6.0, phi=0.563)
    assert thin.area_eff == pytest.approx(thin.area)  # walls thicker than the section: no core


def test_a_tube_is_closed_and_a_rod_round():
    [t] = slice_regions(_shape(Tube()), (0, 0, 1), 25.0)
    assert t.kind == "closed" and t.holes == 1
    # Bredt's 4·A_m²/∮ds/t, the wall's thickness read all round (1mm at the sides, 5mm at the corners): the Prandtl
    # stress function's 11028 (5-point FD, Richardson; the Task 2 review), where the mean wall gave 13373 (+21%)
    assert t.j == pytest.approx(11028, rel=0.02)
    [r] = slice_regions(_shape(Rod()), (0, 0, 1), 25.0)
    assert r.kind == "round" and r.j == pytest.approx(math.pi * 8 ** 4 / 32, rel=1e-6)


def test_every_step_has_a_station():
    shape = _shape(Step())
    assert breakpoints(shape, (0, 0, 1)) == pytest.approx([0.0, 10.0, 70.0])
    found = stations(shape, (0, 0, 1), 10)
    assert any(0 < s < 10 for s, _ in found) and sum(w for _, w in found) == pytest.approx(70)
    assert max(w for _, w in found) <= 7.0 + 1e-9
    [foot] = slice_regions(shape, (0, 0, 1), 5.0)
    [post] = slice_regions(shape, (0, 0, 1), 40.0)
    assert foot.area == pytest.approx(1600) and post.area == pytest.approx(100)


# --- E1 Fix A (Task 2 review): hollow cores, Bredt's varying wall, an off-centre hole, extents, convex J -----------

class RoundTube(Part):
    def build(self):
        self.body = Cylinder(10 * mm, 50 * mm)
        self.bore = Holes(16 * mm).through(self.body.top)


class SquareTube(Part):
    def build(self):
        self.body = Box(20 * mm, 20 * mm, 50 * mm)
        self.bore = Extrude(Sketch.rect(18 * mm, 18 * mm).on(self.body.top), 50 * mm, cut=True)


class ThickTube(Part):
    def build(self):
        self.body = Box(20 * mm, 20 * mm, 50 * mm)
        self.bore = Holes(10 * mm).through(self.body.top)


class OffCentre(Part):
    def build(self):
        self.body = Cylinder(10 * mm, 50 * mm)
        self.bore = Holes(6 * mm, at=[xyz(x=5 * mm, y=0 * mm)]).through(self.body.top)


class Plate(Part):
    """60 x 10: a 6:1 solid rectangle (Roark's exact form, not the thin open wall's)."""

    def build(self):
        self.body = Box(60 * mm, 10 * mm, 50 * mm)


class Pin(Part):
    def build(self):
        self.body = Cylinder(1.5 * mm, 50 * mm)


def _face(part):
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
    from OCP.gp import gp_Dir, gp_Pln, gp_Pnt

    from aicad.kernel.faces import faces_of

    plane = BRepBuilderAPI_MakeFace(gp_Pln(gp_Pnt(0, 0, 25), gp_Dir(0, 0, 1)), -1e3, 1e3, -1e3, 1e3).Face()
    [face] = faces_of(BRepAlgoAPI_Common(_shape(part), plane).Shape())
    return face


def test_occt048_offset_refuses_a_face_whose_hole_is_concentric():
    """OCCT-048: `BRepOffsetAPI_MakeOffset` is not done on an annulus (any t, either join) or, with the
    intersection join, on a square tube's slice; an off-centre hole offsets. The guard: an annulus' core is
    analytic, and a holed face's core is its outline offset in, less each hole offset out."""
    from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeOffset
    from OCP.GeomAbs import GeomAbs_Arc, GeomAbs_Intersection

    def done(face, join, t):
        made = BRepOffsetAPI_MakeOffset(face, join)
        made.Perform(-t)
        return made.IsDone()

    annulus, square, eccentric = _face(RoundTube()), _face(SquareTube()), _face(OffCentre())
    assert not any(done(annulus, j, t) for j in (GeomAbs_Intersection, GeomAbs_Arc) for t in (0.2, 0.8))
    assert not done(square, GeomAbs_Intersection, 0.2)
    assert done(eccentric, GeomAbs_Intersection, 0.8)


def test_a_round_tubes_core_is_an_annulus():
    """Ø20/16, walls 0.8, φ 0.3: the core between Ø18.4 and Ø17.6 (the equivalent rectangle's core gave 62.7mm²,
    −36%); walls 1.2 fill its 2mm wall: no core."""
    shape = _shape(RoundTube())
    [s] = slice_regions(shape, (0, 0, 1), 25.0, walls_t=0.8, phi=0.3)
    core = math.pi / 4 * (18.4 ** 2 - 17.6 ** 2)
    assert s.kind == "round" and s.core == "annulus"
    assert s.area_eff == pytest.approx(math.pi / 4 * (20 ** 2 - 16 ** 2) - 0.7 * core, rel=1e-6)
    assert s.i1_eff == pytest.approx(math.pi / 64 * (20 ** 4 - 16 ** 4 - 0.7 * (18.4 ** 4 - 17.6 ** 4)), rel=1e-6)
    [full] = slice_regions(shape, (0, 0, 1), 25.0, walls_t=1.2, phi=0.3)
    assert full.area_eff == pytest.approx(full.area)


def test_a_holed_face_the_offset_refuses_takes_its_loops_core():
    """A 20 x 20 x 1 square tube, walls 0.2: OCCT refuses the whole face (OCCT-048); its core is the ring between
    19.6 and 18.4 square, not an equivalent rectangle's."""
    [s] = slice_regions(_shape(SquareTube()), (0, 0, 1), 25.0, walls_t=0.2, phi=0.3)
    assert s.core == "loops"
    assert s.area_eff == pytest.approx(76 - 0.7 * (19.6 ** 2 - 18.4 ** 2), rel=1e-6)
    [bar] = slice_regions(_shape(Bar()), (0, 0, 1), 50.0, walls_t=1.2, phi=0.563)
    assert bar.core == "offset"


def test_closed_sections_j_against_the_stress_function():
    """J against the Task 2 review's Prandtl FD references: a thick wall round a small hole is capped by its solid
    outline less the hole's polar moment (21551 against 21500); a thin square tube by Bredt (7033); an off-centre
    hole is closed, not round (π(D⁴ − d⁴)/32 gave 15581, +12%, against 13881)."""
    [thick] = slice_regions(_shape(ThickTube()), (0, 0, 1), 25.0)
    assert thick.j == pytest.approx(21500, rel=0.01)
    [square] = slice_regions(_shape(SquareTube()), (0, 0, 1), 25.0)
    assert square.j == pytest.approx(7033, rel=0.02)
    [off] = slice_regions(_shape(OffCentre()), (0, 0, 1), 25.0)
    assert off.kind == "closed" and off.j == pytest.approx(13881, rel=0.03)


def test_a_convex_solid_is_roarks_at_any_aspect():
    """A 6:1 rectangle is Roark's (17900), not the thin open wall's 14694 (−18%, a step at perimeter²/area 30)."""
    from aicad.structure.sections import roark_rectangle

    [s] = slice_regions(_shape(Plate()), (0, 0, 1), 25.0)
    assert s.kind == "solid" and s.j == pytest.approx(roark_rectangle(60, 10))


def test_a_small_rods_extreme_fibres_are_on_its_edge():
    """A Ø3 pin's extent is 3mm (sampled every 2mm along its edge it read 2.71, −10%: c in M·c/I too small)."""
    [s] = slice_regions(_shape(Pin()), (0, 0, 1), 25.0)
    assert s.extent((1, 0, 0)) == pytest.approx(3.0, abs=0.01) and s.extent((0, 1, 0)) == pytest.approx(3.0, abs=0.01)


# --- the open-section J: the wall's thickness read along it (the Task 2 review's Σbt³/3 with one mean t: −11% to −39%)

class Angle(Part):
    """An L 20 x 20 x `t`: two legs sharing a corner."""

    t: Length = 3 * mm

    def build(self):
        t = self.t.value
        self.a = Box(20 * mm, t * mm, 50 * mm).at(0 * mm, (t / 2 - 10) * mm, 0 * mm)
        self.b = Box(t * mm, 20 * mm, 50 * mm).at((t / 2 - 10) * mm, 0 * mm, 0 * mm)


class Slotted(Part):
    """A 20mm square round a `bore` with a 2mm slot through its +x side: a thick open wall."""

    bore_d: Length = 18 * mm

    def build(self):
        self.body = Box(20 * mm, 20 * mm, 50 * mm)
        self.bore = Holes(self.bore_d).through(self.body.top)
        x0 = self.bore_d.value / 2 - 1
        self.slot = Extrude(Sketch.rect((11 - x0) * mm, 2 * mm).on(self.body.top, offset=((11 + x0) / 2 * mm, 0 * mm)),
                            50 * mm, cut=True)


@pytest.mark.parametrize("part, area, fd", [
    (Angle(t=3 * mm), 111.0, 322), (Angle(t=6 * mm), 204.0, 2270),
    (Slotted(bore_d=18 * mm), 400 - math.pi * 81 - 2 * (10 - math.sqrt(80)), 356),
    (Slotted(bore_d=10 * mm), 400 - math.pi * 25 - 2 * (10 - math.sqrt(24)), 3570)],
    ids=["L 20x20x3", "L 20x20x6", "slotted, 18 bore", "slotted, 10 bore"])
def test_open_sections_j_against_the_stress_function(part, area, fd):
    """J against the Task 2 review's Prandtl FD references (5-point FD, Richardson): ½∮t³/3 over both faces of the
    wall, t the inscribed circle's diameter at each point, within 10% and on the safe side (FD's own error ~1%); one
    mean wall A/(P/2) gave L 285 and 1769, slotted 217 and 2911 (−11% to −39%)."""
    [s] = slice_regions(_shape(part), (0, 0, 1), 25.0)
    assert s.kind == "open" and s.area == pytest.approx(area, rel=1e-3)
    assert 0.9 * fd < s.j <= 1.01 * fd


class LongTube(Part):
    """A 300 x 40 tube with 0.8 walls: a long thin loop, read a piece every 0.56mm."""

    def build(self):
        self.body = Box(300 * mm, 40 * mm, 50 * mm)
        self.bore = Extrude(Sketch.rect(298.4 * mm, 38.4 * mm).on(self.body.top), 50 * mm, cut=True)


def test_a_long_thin_tubes_wall_is_read_against_the_far_loops_pieces():
    """Bredt's ∮ds/t with each wall read to the far loop's pieces: 650886, as read every 0.02mm (7s); its uniform
    wall's 4·A_m²·t/L_m 650407. Read to the far loop's points it was 686901 (+5.5%, unsafe)."""
    [s] = slice_regions(_shape(LongTube()), (0, 0, 1), 25.0)
    assert s.kind == "closed" and s.j == pytest.approx(650886, rel=0.005)
