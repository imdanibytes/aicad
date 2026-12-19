"""Freeform round two (2026-10-28): `Skin.network`, the Gordon surface through rings and guides
(`aicad.core.network`), and its refusals.

Expected values come from the shapes: a half ellipsoid of semi-axes a, b, c holds 2/3·pi·a·b·c, and a network of its
own level rings and meridians is that ellipsoid within the interpolation's error; the surface runs through every
guide's points."""
import math

import pytest

from aicad import Part, Skin, build, mm
from aicad.core.graph import ModelError
from aicad.kernel.faces import exact_volume as volume, is_valid
from aicad.profile import Profile

A, B, C = 30.0, 20.0, 15.0
DOME = 2 / 3 * math.pi * A * B * C


def _p(th, ph):
    return (A * math.cos(ph) * math.cos(th), B * math.cos(ph) * math.sin(th), C * math.sin(ph))


def _mm(p):
    return tuple(x * mm for x in p)


def _ring(ph, n=12):
    return [_mm(_p(2 * math.pi * k / n, ph)) for k in range(n)]


def _guide(th, n=7):
    return [_mm(_p(th, math.pi / 2 * q / (n - 1))) for q in range(n)]


def _built(body):
    class Shape(Part):
        def build(self):
            self.body = body()

    part = Shape()
    return part, build(part, Profile(process="none"))


def _dome(rings=None, guides=None, **kw):
    rings = rings or [_ring(0.0), _ring(0.5), _ring(1.0), _mm((0, 0, C))]
    guides = guides or [_guide(2 * math.pi * j / 4) for j in range(4)]
    return lambda: Skin.network(rings, guides, **kw)


def test_a_network_of_an_ellipsoid_is_the_ellipsoid():
    _, result = _built(_dome())
    assert not [d for d in result.diagnostics if d.level == "error"]
    shape = result.built.body.shape
    assert is_valid(shape)
    assert volume(shape) == pytest.approx(DOME, rel=5e-4)


def test_the_guides_shape_the_surface():
    """The rings alone (a plain Skin through them) cut the dome's shoulders between rings; the network, with the
    meridians, holds them: it is nearer the ellipsoid."""
    rings = [_ring(0.0), _ring(0.5), _ring(1.0), _mm((0, 0, C))]
    _, plain = _built(lambda: Skin(rings))
    _, net = _built(_dome())
    assert abs(volume(net.built.body.shape) - DOME) < abs(volume(plain.built.body.shape) - DOME) / 3


def test_the_surface_runs_through_every_guide():
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    from OCP.gp import gp_Pnt

    _, result = _built(_dome())
    shape = result.built.body.shape
    for j in range(4):
        for q in range(1, 6):
            p = _p(2 * math.pi * j / 4 + 0.0, math.pi / 2 * q / 6)  # between the guides' given points
            d = BRepExtrema_DistShapeShape(shape, BRepBuilderAPI_MakeVertex(gp_Pnt(*p)).Vertex())
            assert d.Value() < 0.02


def test_rings_need_not_share_a_point_count():
    """Each ring through the guides' crossings (a multiple of 4 points); the 8-point ring's own spline lies off the
    ellipse by up to 0.2mm between them, so the dome is within 1e-3."""
    _, result = _built(_dome(rings=[_ring(0.0, 16), _ring(0.5, 8), _ring(1.0, 20), _mm((0, 0, C))]))
    assert volume(result.built.body.shape) == pytest.approx(DOME, rel=1e-3)


def test_a_hollow_network():
    _, result = _built(_dome(wall=1.5 * mm, open="start"))
    assert not [d for d in result.diagnostics if d.level == "error"]
    shape = result.built.body.shape
    assert is_valid(shape) and 0.15 * DOME < volume(shape) < 0.25 * DOME  # about its area times the wall


def test_a_guide_off_a_ring_is_refused():
    guides = [_guide(2 * math.pi * j / 4) for j in range(4)]
    guides[2] = [_mm((p[0] - 1, p[1], p[2])) for p in _p_list(guides[2])]
    with pytest.raises(ModelError, match=r"guide 2 passes .*mm from ring 0"):
        _dome(guides=guides)()


def _p_list(points):
    return [tuple(c.value for c in p) for p in points]


def test_guides_out_of_order_are_refused():
    guides = [_guide(2 * math.pi * j / 4) for j in (0, 2, 1, 3)]
    with pytest.raises(ModelError, match="out of order"):
        _dome(guides=guides)()


def test_a_guide_drawn_backwards_is_refused():
    guides = [_guide(2 * math.pi * j / 4) for j in range(4)]
    guides[1] = list(reversed(guides[1]))
    with pytest.raises(ModelError, match="guide 1 does not cross the rings in order"):
        _dome(guides=guides)()


def test_two_guides_are_too_few():
    with pytest.raises(ModelError, match="at least 3"):
        _dome(guides=[_guide(0.0), _guide(math.pi)])()
