"""Fuzz the grown body's solid (`aicad.kits.grown.kernel.apply`, `aicad.kits.grown.kernel.draft`, plan T3): random lattice layouts
drawn in every form (`test_fuzz_grow_form.cases`) made a face and swept. Square (no taper), the solid is valid and its
two caps are the region (their areas its area, so its volume the area times the thickness: OCCT's volume integral of a
spline prism is not trusted, OCCT-781); tapered (a casting's draft), it is one valid solid whose far cap is smaller by
about the taper's strip round the outline. Either way it lies inside the space's prism and out of the avoid's. `ci` profile in the suite;
`--hypothesis-profile=fuzz` for the long run."""
import math

import pytest
from hypothesis import example, given
from hypothesis import strategies as st
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakePrism
from OCP.gp import gp_Pnt, gp_Vec
from shapely.geometry import Polygon

from aicad.kits.grown.kernel.form import TOL, draw, region_polygon
from aicad.kernel.faces import bounds, faces_of, is_planar, is_valid, surface_props
from aicad.kernel.frames import Frame, face_frame
from aicad.kits.grown.kernel.apply import region_face
from aicad.kits.grown.kernel.draft import drafted
from aicad.kernel.nondestructive import nd_common, nd_cut
from aicad.kernel.ops import extrude
from aicad.kernel.tagged import KernelOpError
from tests.grow.test_fuzz_grow_form import HUGE_ARC_CASES, cases

FLAT = Frame((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
DEPTH = 12.0


def _caps(solid) -> list:
    """The areas of the solid's faces square to z (its start and end caps), lowest first."""
    out = []
    for face in faces_of(solid):
        if is_planar(face) and abs(face_frame(face).n[2]) > 0.999:
            out.append((bounds(face)[2], surface_props(face).Mass()))
    return [a for _, a in sorted(out)]


def _space_box(brief):
    xs, ys = [p[0] for p in brief.space[0]], [p[1] for p in brief.space[0]]
    return BRepPrimAPI_MakeBox(gp_Pnt(min(xs), min(ys), 0), gp_Pnt(max(xs), max(ys), DEPTH)).Shape()


def _avoid_prisms(loop, inset: float = TOL) -> list:
    """Prisms for the part of `loop` strictly beyond `TOL` inside the avoid: the 2D contract (`test_grow_form`) lets
    a fitted arc graze the avoid's polygon within `TOL`."""
    shrunk = Polygon(loop).buffer(-inset)
    if shrunk.is_empty:
        return []
    polys = [g for g in getattr(shrunk, "geoms", (shrunk,)) if g.geom_type == "Polygon" and not g.is_empty]
    out = []
    for p in polys:
        poly = BRepBuilderAPI_MakePolygon()
        for x, y in list(p.exterior.coords)[:-1]:
            poly.Add(gp_Pnt(x, y, 0))
        poly.Close()
        face_maker = BRepBuilderAPI_MakeFace(poly.Wire())
        for interior in p.interiors:
            hole = BRepBuilderAPI_MakePolygon()
            for x, y in list(interior.coords)[:-1]:
                hole.Add(gp_Pnt(x, y, 0))
            hole.Close()
            face_maker.Add(hole.Wire())
        out.append(BRepPrimAPI_MakePrism(face_maker.Face(), gp_Vec(0, 0, DEPTH)).Shape())
    return out


def _within(solid, brief):
    lo, slack = bounds(solid), 1e-4  # a box's bounds take in the edges' tolerance
    xs, ys = [p[0] for p in brief.space[0]], [p[1] for p in brief.space[0]]
    assert min(xs) - slack <= lo[0] and lo[3] <= max(xs) + slack
    assert min(ys) - slack <= lo[1] and lo[4] <= max(ys) + slack
    assert -slack <= lo[2] and lo[5] <= DEPTH + slack
    assert not faces_of(nd_cut(solid, _space_box(brief)).Shape())
    for loop in brief.avoid:  # the avoid's polygon inset by TOL: what the 2D contract promises the region keeps out of
        for prism in _avoid_prisms(loop):
            assert all(surface_props(f).Mass() < 1e-3 for f in faces_of(nd_common(solid, prism).Shape()))


@pytest.mark.parametrize("form", ["soft", "boxy", "smooth"])
@given(case=cases())
@example(case=HUGE_ARC_CASES[0])
@example(case=HUGE_ARC_CASES[1])
@example(case=HUGE_ARC_CASES[2])
@example(case=HUGE_ARC_CASES[3])
def test_square_volume_is_area_times_thickness(form, case):
    lay, brief, rules = case
    region = draw(lay, brief, rules, form)
    sf = region_face("fuzz", region, FLAT)
    solid = extrude("fuzz", sf, DEPTH).shape
    assert is_valid(solid)
    area = region_polygon(region, 0.01).area
    caps = _caps(solid)
    assert len(caps) == 2
    assert all(math.isclose(a, area, rel_tol=1e-4) for a in caps), (caps, area)
    _within(solid, brief)


@pytest.mark.parametrize("form", ["soft", "boxy", "smooth"])
@given(case=cases(), taper=st.sampled_from([0.5, 1.0, 2.0]))
@example(case=HUGE_ARC_CASES[0], taper=0.5)
@example(case=HUGE_ARC_CASES[1], taper=0.5)
@example(case=HUGE_ARC_CASES[2], taper=0.5)
@example(case=HUGE_ARC_CASES[3], taper=0.5)
def test_tapered_is_one_valid_solid_inside_the_square_one(form, case, taper):
    lay, brief, rules = case
    region = draw(lay, brief, rules, form)
    sf = region_face("fuzz", region, FLAT)
    try:
        solid = drafted("fuzz", region, FLAT, sf.edges, sf.face, DEPTH, taper, "fuzz").shape
    except KernelOpError as err:  # a taper that closes a short side is refused, naming it
        assert "closes the outline" in str(err) or "do not meet" in str(err), str(err)
        return
    assert is_valid(solid)
    poly = region_polygon(region, 0.01)
    start, end = _caps(solid)
    assert math.isclose(start, poly.area, rel_tol=1e-4)
    strip = poly.length * DEPTH * math.tan(math.radians(taper))
    assert poly.area - 1.5 * strip < end < poly.area - 0.5 * strip
    _within(solid, brief)
