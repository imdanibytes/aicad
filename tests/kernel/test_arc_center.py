"""`arc_to(p, center=c)` swept (M2c Task 1, friction 10): the rail crown
whose end was placed by the parabolic sag is one cylindrical face centred
on the axis once mirrored; a major arc; a quarter round revolved. Expected
values are closed forms written here (Pappus, circle areas), never read
from `aicad.core.sketch_path`, `sweeps` or `frames`."""
import math

import pytest
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.GeomAbs import GeomAbs_Cylinder

from aicad import Datum, Extrude, Part, Revolve, Sketch, build, mm
from aicad.kernel.measure_expr import measure

R, W, TOP = 300.0, 36.0, 40.0  # the crown radius, the head's half-width, the crown's height


def P(u, v):
    return (u * mm, v * mm)


def _built(make):
    class Sample(Part):
        def build(self):
            make(self)

    result = build(Sample())
    assert result.ok, str(result)
    return result


def value(result, expr):
    out = measure(result, expr)
    assert "error" not in out, out
    return out["value"]


def test_the_parabolic_crown_is_one_cylinder_centred_on_the_axis():
    # the end placed by the parabolic sag w^2/2R, written w * (w / R) / 2: about 8um off the circle
    sag = W * (W / R) / 2
    exact = R - math.sqrt(R * R - W * W)
    assert 5e-3 < abs(exact - sag) < 1e-2  # the friction-10 setting: micrometres off

    def make(p):
        top, r, w = TOP * mm, R * mm, W * mm
        profile = (Sketch.path(start=(0 * mm, top))
                   .arc_to((w, top - w * (w / r) / 2), center=(0 * mm, top - r), ccw=False, key="crown")
                   .line_to((w, 0 * mm), key="flank")
                   .line_to((0 * mm, 0 * mm), key="foot")
                   .mirror("v"))
        p.f = Extrude(profile, 10 * mm)

    result = _built(make)
    assert value(result, "sample.f.side[crown].count") == 1
    radius = value(result, "sample.f.side[crown].radius")
    assert radius["value"] == pytest.approx(R, abs=1e-9)
    faces = [key.face for key in result.built.faces(result.built.part.f.side["crown"])]
    assert len(faces) == 1
    surface = BRepAdaptor_Surface(faces[0])
    assert surface.GetType() == GeomAbs_Cylinder
    loc = surface.Cylinder().Location()
    assert loc.X() == pytest.approx(0.0, abs=1e-9)  # on the axis
    assert loc.Y() == pytest.approx(TOP - R, abs=1e-9)


def test_a_major_arc_builds_and_has_the_closed_form_area():
    def make(p):
        # counterclockwise from (10, 0) about the origin to (0, -10): three quarters of a turn
        p.f = Extrude(Sketch.path(start=P(0, 0)).line_to(P(10, 0)).arc_to(P(0, -10), center=P(0, 0), key="rim")
                      .close(), 5 * mm)

    result = _built(make)
    area = value(result, "sample.f.end.area")
    assert area["value"] == pytest.approx(0.75 * math.pi * 100, rel=1e-9)
    assert value(result, "sample.f.side[rim].radius")["value"] == pytest.approx(10.0, abs=1e-9)


def test_a_revolved_quarter_round_has_pappus_volume():
    r, h, c = 20.0, 15.0, 4.0

    def make(p):
        p.axial = Datum.frame(normal="-y")  # u +x, v +z
        profile = (Sketch.path(start=P(0, 0)).line_to(P(r, 0)).line_to(P(r, h - c))
                   .arc_to(P(r - c, h), center=P(r - c, h - c), key="round").line_to(P(0, h)).close())
        p.f = Revolve(profile.on(p.axial))

    result = _built(make)
    # Pappus: 2 pi times the first moment about the axis of the rectangle, minus the corner square, plus the
    # quarter disc (centroid 4c/3pi from its centre)
    moment = (r * h) * (r / 2) - c * c * (r - c / 2) + (math.pi * c * c / 4) * ((r - c) + 4 * c / (3 * math.pi))
    want = 2 * math.pi * moment
    got = value(result, "sample.volume")
    assert got["value"] == pytest.approx(want, rel=1e-7)
