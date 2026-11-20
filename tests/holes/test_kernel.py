"""Holes cut from a HoleSpec (M6a Task 4, spec §3, §9 criterion 2): the built bore and seat match the resolution,
FDM and none; the countersink's cone is 90deg; a horizontal FDM bore is a teardrop clipped at 1.2r, with no
overhang warning; a D-bore keeps its flat on +v; a diameter hole is today's; tapped on FDM is refused at its line."""
import math

import pytest
from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
from OCP.GeomAbs import GeomAbs_Circle, GeomAbs_Cone, GeomAbs_Cylinder, GeomAbs_Plane

from aicad import (D_SHAFT_6, M3, M3_FLAT, M3_HEATSET, PANEL_M8, Box, Cylinder, Holes, Part, build, hole, max_overhang, mm)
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
    [d] = [d for d in result.diagnostics if d.code == "bad-thread"]  # G2a: modelled on FDM, M3 below the floor
    assert d.message == ("M3x0.5: printed threads below M5 do not hold; use hole.insert(M3_HEATSET) or a pilot, "
                         "hole.pilot(M3, kind='machine')")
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
    from aicad.hole.kernel.holes import _section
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
    from aicad.hole.kernel.holes import cut_radius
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


def upright(spec, **kw):
    """An FDM box 60 x 40 x 30mm hollowed 2mm, open at its top, `spec` drilled through its front wall (y -20 to
    -18) at mid-height (z=15): a horizontal axis, the print direction +z."""
    from aicad import Shell

    class Case(Part):
        process = "fdm"

        def build(self):
            self.body = Box(60 * mm, 40 * mm, 30 * mm)
            self.cavity = Shell(self.body.top, 2 * mm)
            self.h = Holes(spec, **kw).through(self.body.front)

    return Case()


def test_a_panel_d_in_an_upright_fdm_wall_needs_no_allow():
    """P2: the D's flat faces up (the print direction), the round part rises in the teardrop's sides to it, and the
    flat is tagged like a teardrop's clip: no potential-overhang, and max_overhang() passes."""
    from aicad.hole.kernel.holes import is_clip

    p = upright(hole.panel(PANEL_M8))
    result = build(p)
    assert result.ok, str(result)
    assert not [d for d in result.diagnostics if d.code == "potential-overhang"], str(result)
    built = result.built
    walls = faces(built, p.h.wall)
    planes = [f for f in walls if BRepAdaptor_Surface(f).GetType() == GeomAbs_Plane]
    [flat] = [f for f in planes if plane_normal(f)[2] == pytest.approx(-1)]
    lowest = min(bounds(f)[2] for f in walls)
    assert bounds(flat)[2] - lowest == pytest.approx(7.1 + 0.2)  # across the flat, from the far side
    assert radii(built, p.h.wall) == [4.2]
    sides = [f for f in planes if f is not flat]
    assert len(sides) == 2 and all(abs(plane_normal(f)[2]) == pytest.approx(math.sin(math.pi / 4)) for f in sides)
    tags = [t for key in built.faces(p.h.wall) if key.face.IsSame(flat) for t in built.body.table.faces.get(key, ())]
    assert any(is_clip(t) for t in tags)


def test_the_panel_d_passes_max_overhang():
    from aicad import Shell

    class Checked(Part):
        process = "fdm"

        def build(self):
            self.body = Box(60 * mm, 40 * mm, 30 * mm)
            self.cavity = Shell(self.body.top, 2 * mm)
            self.h = Holes(hole.panel(PANEL_M8)).through(self.body.front)

        def checks(self):
            yield max_overhang()

    result = build(Checked())
    assert all(c.passed for c in result.checks), [c.message for c in result.checks]


@pytest.mark.parametrize("up", [1, -1])
def test_a_horizontal_d_bore_whose_flat_lies_below_the_tangent_points_is_a_plain_d_flat_toward_the_print(up):
    from aicad.profile import Profile

    p = upright(hole.bore(D_SHAFT_6))  # snug: r 3.125, flat 4.75 from the far side, 1.625 above the centre
    result = build(p, Profile(sections={"fdm": {"print_direction": (0, 0, up)}}))
    built = result.built
    walls = faces(built, p.h.wall)
    assert kinds(built, p.h.wall) == ["GeomAbs_Cylinder", "GeomAbs_Plane"]
    [flat] = [f for f in walls if BRepAdaptor_Surface(f).GetType() == GeomAbs_Plane]
    assert plane_normal(flat)[2] == pytest.approx(-up)
    assert (bounds(flat)[2] - 15) * up == pytest.approx(4.75 - 3.125)


def test_a_horizontal_d_with_teardrop_false_keeps_its_flat_on_plus_v():
    p = upright(hole.panel(PANEL_M8), teardrop=False)
    built = evaluate(p)
    assert kinds(built, p.h.wall) == ["GeomAbs_Cylinder", "GeomAbs_Plane"]
    [flat] = [f for f in faces(built, p.h.wall) if BRepAdaptor_Surface(f).GetType() == GeomAbs_Plane]
    front = built.frame_of(p.body.front)
    off = sum((c - a) * v for c, a, v in zip(centroid(flat), front.origin, front.v))
    assert off == pytest.approx(7.3 - 4.2)


def test_the_checks_read_the_outline_the_kernel_cuts():
    """Minor 6: one outline (`kernel.holes.HoleOutline`) cuts the hole and is read by its checks: its widest reach is
    the farthest the cut wall's edges lie from the axis."""
    from OCP.BRep import BRep_Tool
    from OCP.TopAbs import TopAbs_VERTEX
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS

    import aicad.hole.kernel.hole_checks as hole_checks
    from aicad.hole.kernel.holes import HoleOutline, hole_outline
    from aicad.profile import active_profile

    assert hole_checks.HoleOutline is HoleOutline and not hasattr(hole_checks, "_teardrop_toward")
    for spec in (hole.panel(PANEL_M8), hole.clearance(M3), hole.bore(D_SHAFT_6)):
        p = upright(spec)
        built = evaluate(p)
        front = built.frame_of(p.body.front)
        resolved = spec.resolve("fdm")
        outline = hole_outline(front, resolved, p.h.teardrop, active_profile().settings("fdm").print_direction)
        far = 0.0
        for f in faces(built, p.h.wall):
            explorer = TopExp_Explorer(f, TopAbs_VERTEX)
            while explorer.More():
                q = BRep_Tool.Pnt_s(TopoDS.Vertex(explorer.Current()))
                far = max(far, math.hypot(q.X() - front.origin[0], q.Z() - front.origin[2]))
                explorer.Next()
        assert outline.widest == pytest.approx(max(far, outline.r), abs=1e-6), spec


@pytest.mark.parametrize("given", [True, False])
def test_teardrop_on_a_diameter_hole_is_bad_hole(given):
    """Minor 5: a diameter hole is cut round whatever teardrop= says, so saying it is refused, at the Holes line."""
    from aicad.hole.spec import HoleError

    with pytest.raises(HoleError) as err:
        Holes(3.4 * mm, teardrop=given)
    assert err.value.code == "bad-hole"
    assert "teardrop= applies to a hole spec" in err.value.message and "Holes(3.4mm) is cut round" in err.value.message
    assert err.value.source.startswith(__file__)


def test_a_spec_holes_teardrop_defaults_on():
    assert Holes(hole.clearance(M3)).teardrop is True and Holes(hole.clearance(M3), teardrop=False).teardrop is False


# --- round 2: the clip's bridge cap (re-review minor 3) and the turned flat's note (minor 4) -----------------------


def test_a_horizontal_d_flat_wider_than_a_short_bridge_is_linted():
    """The flat (and a teardrop's clip) is left out of the overhang lint only up to `CLIP_BRIDGE_MAX` (10mm, the
    skill's short bridge): a 14.4mm flat is a real bridge, linted as before."""
    from aicad import Shaft
    from aicad.hole.kernel.holes import CLIP_BRIDGE_MAX

    assert CLIP_BRIDGE_MAX == 10.0
    big = Shaft("BIG_D", 20 * mm, "test", flat=17 * mm)  # snug on FDM: r 10.125, flat 7.125 above: a 14.4mm chord
    result = build(upright(hole.bore(big)))
    assert [d for d in result.diagnostics if d.code == "potential-overhang"], str(result)
    small = build(upright(hole.panel(PANEL_M8)))  # a 5.7mm flat
    assert not [d for d in small.diagnostics if d.code == "potential-overhang"]


def test_the_outline_keys_a_flat_or_clip_as_a_bridge_only_up_to_the_cap():
    from aicad.kernel.frames import Frame
    from aicad.hole.kernel.holes import CLIP, HoleOutline

    frame = Frame((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
    keys = lambda o: [k for k, _ in o.section(frame)]  # noqa: E731
    assert CLIP in keys(HoleOutline(4.2, (0.0, 1.0), 45.0, 3.1))  # PANEL_M8 printed
    assert CLIP in keys(HoleOutline(20.0, (0.0, 1.0), 45.0, 24.0))  # a 40mm teardrop's clip: 8.6mm
    assert CLIP not in keys(HoleOutline(30.0, (0.0, 1.0), 45.0, 36.0))  # a 60mm teardrop's clip: 12.9mm


def test_a_horizontal_d_turned_from_plus_v_says_which_way_its_flat_faces():
    """Minor 4: a D whose flat follows the print direction, not the face's +v, says so (a shaft modelled flat on
    +v would meet its round side)."""
    from aicad.profile import Profile

    down = build(upright(hole.bore(D_SHAFT_6)), Profile(sections={"fdm": {"print_direction": (0, 0, -1)}}))
    [note] = [d for d in down.diagnostics if d.code == "hole-flat-turned"]
    assert note.level == "info" and "its flat faces the print direction, -z" in note.message
    assert "not the face's +v (+z)" in note.message and "teardrop=False" in note.message
    up = build(upright(hole.bore(D_SHAFT_6)))  # +v is up the print already
    assert not [d for d in up.diagnostics if d.code == "hole-flat-turned"]
