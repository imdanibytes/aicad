"""Holes cut from a HoleSpec (M6a Task 4, spec §3, §9 criterion 2): the built bore and seat match the resolution,
FDM and none; the countersink's cone is 90deg; a horizontal FDM bore is a teardrop clipped at 1.2r, with no
overhang warning; a D-bore keeps its flat on +v; a diameter hole is today's; tapped on FDM is refused at its line."""
import math

import pytest
from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
from OCP.GeomAbs import GeomAbs_Circle, GeomAbs_Cone, GeomAbs_Cylinder, GeomAbs_Plane

from aicad import (D_SHAFT_6, M3, M3_FLAT, M3_HEATSET, Box, Cylinder, Holes, Part, build, hole, max_overhang, mm)
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import bounds, centroid, edges_of, is_valid, plane_normal
from aicad.tree import part_tree


def plate(spec, process="fdm", depth=None, face="top", **kw):
    """A 30 x 30 x 10mm block of `process` with `spec` drilled into its `face` (top: down, front: along +y)."""

    class Block(Part):
        def build(self):
            self.body = Box(30 * mm, 30 * mm, 10 * mm)
            self.h = Holes(spec, depth, **kw).through(getattr(self.body, face))

    Block.process = process
    return Block()


def _line_of(text: str) -> int:
    """The 1-based line of the first line of this file containing `text`."""
    with open(__file__) as f:
        return next(i for i, line in enumerate(f, 1) if text in line)


def faces(built, ref) -> list:
    return [key.face for key in built.faces(ref)]


def kinds(built, ref) -> list:
    return sorted(BRepAdaptor_Surface(f).GetType().name for f in faces(built, ref))


def radii(built, ref) -> list:
    """Each cylindrical face's radius, rounded to 1e-6mm."""
    return sorted(round(BRepAdaptor_Surface(f).Cylinder().Radius(), 6) for f in faces(built, ref)
                  if BRepAdaptor_Surface(f).GetType() == GeomAbs_Cylinder)


def circles(face) -> list:
    return sorted({round(BRepAdaptor_Curve(e).Circle().Radius(), 6) for e in edges_of(face)
                   if BRepAdaptor_Curve(e).GetType() == GeomAbs_Circle})


@pytest.mark.parametrize("process, r", [("fdm", 1.8), ("none", 1.7)])
def test_a_clearance_bore_is_built_at_its_resolution(process, r):
    p = plate(hole.clearance(M3), process)
    built = evaluate(p)
    assert is_valid(built.body.shape)
    assert radii(built, p.h.wall) == [r]


@pytest.mark.parametrize("process, mouth, bore", [("fdm", 3.66, 1.8), ("none", 3.56, 1.7)])
def test_a_countersink_is_a_90deg_cone_of_the_heads_mouth(process, mouth, bore):
    p = plate(hole.clearance(M3_FLAT, seat="countersink"), process)
    built = evaluate(p)
    [cone] = faces(built, p.h.seat)
    surface = BRepAdaptor_Surface(cone)
    assert surface.GetType() == GeomAbs_Cone
    assert abs(math.degrees(surface.Cone().SemiAngle())) == pytest.approx(45)
    assert circles(cone) == pytest.approx([bore, mouth])
    assert radii(built, p.h.wall) == [bore]


@pytest.mark.parametrize("process, cb", [("fdm", 3.1), ("none", 3.0)])
def test_a_counterbore_is_its_din_974_diameter_head_plus_recess_deep(process, cb):
    p = plate(hole.clearance(M3, seat="counterbore"), process)
    built = evaluate(p)
    assert kinds(built, p.h.seat) == ["GeomAbs_Cylinder", "GeomAbs_Plane"]
    assert radii(built, p.h.seat) == [cb]
    [floor] = [f for f in faces(built, p.h.seat) if BRepAdaptor_Surface(f).GetType() == GeomAbs_Plane]
    assert bounds(floor)[2] == pytest.approx(10 - 3.2)


@pytest.mark.parametrize("process, r", [("fdm", 2.1), ("none", 2.0)])
def test_an_insert_hole_is_blind_its_length_plus_1mm(process, r):
    p = plate(hole.insert(M3_HEATSET), process)
    built = evaluate(p)
    assert radii(built, p.h.wall) == [r]
    [bottom] = faces(built, p.h.bottom)
    assert bounds(bottom)[2] == pytest.approx(10 - 6.7)


@pytest.mark.parametrize("process, r, flat", [("fdm", 3.125, 4.75), ("none", 3.0, 4.5)])
def test_a_d_bore_keeps_its_flat_on_plus_v(process, r, flat):
    p = plate(hole.bore(D_SHAFT_6), process, depth=8 * mm)
    built = evaluate(p)
    assert radii(built, p.h.wall) == [r]
    [plane] = [f for f in faces(built, p.h.wall) if BRepAdaptor_Surface(f).GetType() == GeomAbs_Plane]
    top = built.frame_of(p.body.top)
    axis = top.origin
    off = sum((c - a) * v for c, a, v in zip(centroid(plane), axis, top.v))
    assert off == pytest.approx(flat - r)  # the flat stands `flat` from the far side, on +v


def test_a_horizontal_fdm_bore_is_a_teardrop_clipped_at_1_2r():
    p = plate(hole.clearance(M3), "fdm", face="front")
    result = build(p)
    assert result.ok, str(result)
    built = result.built
    [cylinder] = [f for f in faces(built, p.h.wall) if BRepAdaptor_Surface(f).GetType() == GeomAbs_Cylinder]
    r = BRepAdaptor_Surface(cylinder).Cylinder().Radius()
    centre = BRepAdaptor_Surface(cylinder).Cylinder().Axis().Location().Z()
    planes = [f for f in faces(built, p.h.wall) if BRepAdaptor_Surface(f).GetType() == GeomAbs_Plane]
    [clip] = [f for f in planes if plane_normal(f)[2] == pytest.approx(-1)]
    assert r == pytest.approx(1.8) and bounds(clip)[2] - centre == pytest.approx(1.2 * r)
    sides = [f for f in planes if f is not clip]
    assert len(sides) == 2 and all(abs(plane_normal(f)[2]) == pytest.approx(math.sin(math.pi / 4)) for f in sides)
    assert not [d for d in result.diagnostics if d.code == "potential-overhang"]


def test_the_teardrop_passes_max_overhang():
    class Checked(Part):
        process = "fdm"

        def build(self):
            self.body = Box(30 * mm, 30 * mm, 10 * mm)
            self.h = Holes(hole.clearance(M3)).through(self.body.front)

        def checks(self):
            yield max_overhang()

    result = build(Checked())
    assert all(c.passed for c in result.checks), [c.message for c in result.checks]


@pytest.mark.parametrize("make", [
    lambda: plate(hole.clearance(M3), "fdm", face="front", teardrop=False),
    lambda: plate(hole.clearance(M3), "none", face="front"),
    lambda: plate(3.4 * mm, "fdm", face="front"),
])
def test_a_round_horizontal_bore(make):
    p = make()
    built = evaluate(p)
    assert kinds(built, p.h.wall) == ["GeomAbs_Cylinder"]


def test_a_seated_horizontal_hole_is_not_teardropped():
    p = plate(hole.clearance(M3, seat="counterbore"), "fdm", face="front")
    assert kinds(evaluate(p), p.h.wall) == ["GeomAbs_Cylinder"]


def test_a_diameter_hole_is_todays_on_fdm():
    p = plate(3.4 * mm, "fdm")
    assert radii(evaluate(p), p.h.wall) == [1.7]


def test_a_tapped_hole_on_fdm_is_bad_hole_at_its_line():
    result = build(plate(hole.tapped(M3), "fdm"))
    [d] = [d for d in result.diagnostics if d.code == "bad-hole"]
    assert "printed threads below M6 fail; use hole.insert(M3_HEATSET) or hole.pilot(M3, kind='machine')" in d.message
    assert d.source is not None and d.source.startswith(__file__)
    assert d.source.endswith(f":{_line_of('self.h = Holes(spec, depth, **kw)')}")  # the Holes(...) line, not plate()'s


def test_a_tapped_hole_on_cnc_is_its_tap_drill():
    p = plate(hole.tapped(M3), "cnc")
    assert radii(evaluate(p), p.h.wall) == [1.25]


def test_a_depth_no_deeper_than_the_seat_is_bad_hole():
    result = build(plate(hole.clearance(M3, seat="counterbore"), "fdm", depth=3 * mm))
    [d] = [d for d in result.diagnostics if d.code == "bad-hole"]
    assert "no deeper than" in d.message and d.source.startswith(__file__)


def test_an_explicit_depth_is_the_whole_hole_seat_included():
    p = plate(hole.clearance(M3, seat="counterbore"), "none", depth=6 * mm)
    [bottom] = faces(evaluate(p), p.h.bottom)
    assert bounds(bottom)[2] == pytest.approx(10 - 6)


def test_a_plain_hole_has_no_seat_and_says_why():
    p = plate(hole.clearance(M3), "fdm")
    built = evaluate(p)
    assert "the hole has no seat" in built.why_no_face(p.h.seat)


def test_a_pattern_of_spec_holes_tags_each_instance():
    class Bosses(Part):
        process = "fdm"

        def build(self):
            self.base = Box(40 * mm, 20 * mm, 3 * mm)
            self.bosses = Cylinder(4 * mm, 8 * mm).on(self.base.top).at_each([(-10 * mm, 0 * mm), (10 * mm, 0 * mm)])
            self.inserts = Holes(hole.insert(M3_HEATSET)).through(self.bosses.top)

    p = Bosses()
    built = evaluate(p)
    assert radii(built, p.inserts[1].wall) == [2.1] and len(faces(built, p.inserts.bottom)) == 2


def test_the_tree_records_the_spec():
    p = plate(hole.clearance(M3_FLAT, seat="countersink"), "fdm")
    tree = part_tree(p.record())
    [record] = [f for f in tree["features"] if f["name"] == "h"]
    assert record["hole"] == "hole.clearance(M3_FLAT, seat='countersink')" and "seat" in record["roles"]


def test_a_section_that_fails_is_an_error_at_the_holes_line():
    from aicad.kernel.holes import _section
    from aicad.kernel.frames import Frame
    from aicad.kernel.sketch import _line
    from aicad.kernel.tagged import KernelOpError

    p = plate(hole.clearance(M3))
    p.record()
    frame = Frame((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
    apart = [("a", _line(frame, (0, 0), (1, 0))), ("b", _line(frame, (5, 5), (6, 5)))]
    with pytest.raises(KernelOpError) as err:
        _section(frame, apart, p.h)
    assert err.value.path == p.h.path and err.value.source == p.h._source
    assert err.value.source.endswith(f":{_line_of('self.h = Holes(spec, depth, **kw)')}")


def test_a_body_thinner_than_the_seat_says_so_with_numbers_and_the_fix():
    class Thin(Part):
        def build(self):
            self.body = Box(30 * mm, 30 * mm, 1.5 * mm)
            self.h = Holes(hole.clearance(M3_FLAT, seat="countersink")).through(self.body.top)

    Thin.process = "none"
    result = build(Thin())
    [d] = [d for d in result.diagnostics if d.code == "bad-hole"]
    assert "1.5mm thick at this hole" in d.message and "1.86mm deep" in d.message
    assert "thicken the body to more than 1.86mm" in d.message and "smaller screw" in d.message
    assert "no deeper than" not in d.message
    assert d.source.endswith(f":{_line_of('self.h = Holes(hole.clearance(M3_FLAT, seat="countersink")).through(self.body.top)')}")


def test_a_body_no_thicker_than_the_seat_is_refused_but_one_thicker_is_cut():
    for thick, refused in ((1.85, True), (2.5, False)):
        class Body(Part):
            def build(self):
                self.body = Box(30 * mm, 30 * mm, thick * mm)
                self.h = Holes(hole.clearance(M3_FLAT, seat="countersink")).through(self.body.top)

        Body.process = "none"
        codes = [d.code for d in build(Body()).diagnostics]
        assert ("bad-hole" in codes) is refused


def test_a_horizontal_through_hole_is_measured_along_its_own_axis():
    p = plate(hole.clearance(M3_FLAT, seat="countersink"), "none", face="front")  # 30mm deep along y
    assert not [d for d in build(p).diagnostics if d.code == "bad-hole"]


def test_a_spec_hole_has_no_one_radius_but_its_cut_radius():
    """R-I1: `Holes(spec).r` is None (its size depends on the part's process), and `cut_radius` is the widest
    resolved segment: on FDM a clearance bore with [fits] hole, a countersink's mouth."""
    from aicad.kernel.holes import cut_radius
    from aicad.profile import active_profile

    for process, bore, mouth in (("fdm", 1.8, 3.66), ("none", 1.7, 3.56)):
        p = plate(hole.clearance(M3), process)
        q = plate(hole.clearance(M3_FLAT, seat="countersink"), process)
        p.record(), q.record()
        assert p.h.r is None
        assert cut_radius(p.h, p, active_profile()) == pytest.approx(bore)
        assert cut_radius(q.h, q, active_profile()) == pytest.approx(mouth)
    d = plate(3.4 * mm, "fdm")
    d.record()
    assert d.h.r == pytest.approx(1.7) and cut_radius(d.h, d, active_profile()) == pytest.approx(1.7)
