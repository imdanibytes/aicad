"""Fuzz of freeform round two's invariants: a linear radius law removes the frustum of quarter-rounds between its
radii; a curved side drafts as its tapered twin; a band wrapped on a cylinder is its unrolled sector, raised or sunk;
a curve network of an ellipsoid's levels and meridians is the ellipsoid; a loft of unevenly spaced splines keeps one
section's knots. Expected values come from the shapes' own sizes. `ci` and `fuzz` profiles (`tests/conftest.py`):
`--hypothesis-profile=fuzz` for the long run."""
import math

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from aicad import mm
from aicad.kernel.faces import exact_volume, is_valid
from tests.kernel.test_freeform_r2_draft import Boss, _built as _draft_built, _expected
from tests.kernel.test_freeform_r2_fillets import BOX, Edge, _removed
from tests.kernel.test_freeform_r2_loft import _loft, _poles_round, _ring
from tests.kernel.test_freeform_r2_network import _built as _net_built
from tests.kernel.test_freeform_r2_wrap import DRUM, _built as _wrap_built, _drum, _sector

SLOW = max(4, settings.default.max_examples // 4)  # each example builds a part


@settings(max_examples=SLOW)
@given(st.floats(1.0, 4.0), st.floats(1.0, 4.0))
def test_a_linear_radius_law_removes_its_frustum_of_quarter_rounds(r0, r1):
    part = Edge()
    part.r = (r0 * mm, r1 * mm)
    expected = (1 - math.pi / 4) * BOX[0] * (r0 * r0 + r0 * r1 + r1 * r1) / 3
    assert _removed(part) == pytest.approx(expected, rel=0.03)  # OCCT's law runs on the spine's parameter


@settings(max_examples=SLOW)
@given(st.sampled_from(["oval", "spline", "circle"]), st.floats(-4.0, 4.0).filter(lambda a: abs(a) > 0.2))
def test_a_curved_side_drafts_as_its_tapered_twin(outline, angle):
    part = Boss()
    part.angle, part.outline = angle, outline
    result = _draft_built(part)
    assert not [d for d in result.diagnostics if d.level == "error"]
    shape = result.built.body.shape
    assert is_valid(shape)
    assert exact_volume(shape) == pytest.approx(_expected(outline, angle), rel=1e-8)


@settings(max_examples=SLOW)
@given(st.floats(4.0, 60.0), st.floats(3.0, 30.0), st.floats(0.2, 3.0), st.booleans())
def test_a_band_on_a_cylinder_is_its_unrolled_sector(w, h, t, cut):
    result = _wrap_built(_drum(w=w, h=h, t=t, cut=cut))
    assert not [d for d in result.diagnostics if d.level == "error"], [d.message for d in result.diagnostics]
    change = exact_volume(result.built.body.shape) - DRUM
    assert change == pytest.approx((-1 if cut else 1) * _sector(w, h, t, cut), rel=2e-4)


@settings(max_examples=SLOW)
@given(st.floats(10.0, 40.0), st.floats(10.0, 40.0), st.floats(5.0, 30.0))
def test_a_network_of_an_ellipsoids_curves_is_the_ellipsoid(a, b, c):
    from aicad import Skin

    def p(th, ph):
        return (a * math.cos(ph) * math.cos(th) * mm, b * math.cos(ph) * math.sin(th) * mm, c * math.sin(ph) * mm)

    rings = [[p(2 * math.pi * k / 16, ph) for k in range(16)] for ph in (0.0, 0.5, 1.0)] + [(0 * mm, 0 * mm, c * mm)]
    guides = [[p(2 * math.pi * j / 4, math.pi / 2 * q / 6) for q in range(7)] for j in range(4)]
    _, result = _net_built(lambda: Skin.network(rings, guides))
    shape = result.built.body.shape
    assert is_valid(shape)
    assert exact_volume(shape) == pytest.approx(2 / 3 * math.pi * a * b * c, rel=2e-3)


@settings(max_examples=SLOW)
@given(st.floats(0.0, 0.45), st.integers(2, 5))
def test_a_loft_of_unevenly_spaced_splines_keeps_one_sections_knots(uneven, count):
    shape = _loft([_ring(k, 12 * k, uneven) for k in range(count)])
    assert is_valid(shape)
    assert _poles_round(shape) <= 19
