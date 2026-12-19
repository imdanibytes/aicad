"""Freeform round two (2026-10-28): a `Loft`'s spline sections interpolated at parameters they share (OCCT-350's way
round, as a `Skin`'s rings are: `evaluate._shared_params`), so the lofted surface has one section's knots, not every
section's; and through the same points, a loft of sections already spaced alike is unchanged."""
import math

import pytest

from aicad import Loft, Part, Sketch, build, mm
from aicad.kernel.faces import exact_volume as volume, faces_of, is_valid
from aicad.profile import Profile
from OCP.BRep import BRep_Tool


def _ring(k, z, uneven=0.35):
    pts = []
    for i in range(16):
        t = 2 * math.pi * (i + uneven * math.sin(2 * math.pi * i / 16 + k)) / 16
        pts.append(((20 + 3 * k) * math.cos(t) * mm, (14 + k) * math.sin(t) * mm))
    return Sketch.spline(pts).at(0 * mm, 0 * mm, z * mm)


def _arch(k, z):
    w = 20 + 2 * k
    over = [(w * 0.9, 6 + k), (w * 0.3 * (1 + 0.2 * k), 12 + k), (-w * 0.5, 10 + 0.5 * k), (-w * 0.95, 4)]
    return (Sketch.path(start=(-w * mm, 0 * mm)).line_to((w * mm, 0 * mm), key="foot")
            .spline_through([(u * mm, v * mm) for u, v in over], key="top").close()).at(0 * mm, 0 * mm, z * mm)


def _loft(sections):
    class Lofted(Part):
        def build(self):
            self.body = Loft(sections)

    result = build(Lofted(), Profile(process="none"))
    assert not [d for d in result.diagnostics if d.level == "error"]
    return result.built.body.shape


def _poles_round(shape) -> int:
    return max(BRep_Tool.Surface_s(f).NbUPoles() for f in faces_of(shape)
               if BRep_Tool.Surface_s(f).DynamicType().Name() == "Geom_BSplineSurface")


@pytest.mark.parametrize("make, most", [(_ring, 19), (_arch, 7)])
def test_a_loft_of_unevenly_spaced_splines_keeps_one_sections_knots(make, most):
    """16 points round (19 poles, periodic); the arch's spline 6 points (7 poles with its end tangents free); each
    section's own chord lengths gave 64 and 16."""
    shape = _loft([make(k, 12 * k) for k in range(4)])
    assert is_valid(shape)
    assert _poles_round(shape) <= most


def test_sections_spaced_alike_loft_as_before():
    """Rings of one spacing (uneven 0): their shared parameters are their own, so the loft is the plain one, a
    elliptic frustum's stack within the interpolation's error."""
    shape = _loft([_ring(0, 0, 0.0), _ring(1, 12, 0.0)])
    # two sections: a ruled-like skin between ellipses 20 x 14 and 23 x 15, 12 high
    a0, b0, a1, b1, h = 20, 14, 23, 15, 12
    exact = math.pi * h * (2 * a0 * b0 + a0 * b1 + a1 * b0 + 2 * a1 * b1) / 6
    assert volume(shape) == pytest.approx(exact, rel=2e-3)
