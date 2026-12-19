"""R3 Task 6: properties of the warping band (`member_bands.vlasov`, `warping_band`, `thin_walled`) and Misumi's solved
It bands. `--hypothesis-profile=fuzz` for the long run."""
import pytest
from hypothesis import given
from hypothesis import strategies as st

from aicad.structure import member_bands as mb

E, G = 69000.0, 26000.0
J = st.floats(1.0, 1e7)
CW = st.floats(1e-3, 1e12)
LENGTH = st.floats(1.0, 5000.0)
FORM = st.sampled_from(["mid-span", "end"])


@given(J, CW, LENGTH, LENGTH, FORM)
def test_the_factor_is_in_zero_one_and_rises_with_the_length(j, cw, l1, l2, form):
    a, b = sorted((l1, l2))
    fa, fb = mb.vlasov(j, cw, E, G, a, form), mb.vlasov(j, cw, E, G, b, form)
    assert 0 < fa <= 1 and 0 < fb <= 1
    assert fa <= fb * (1 + 1e-12)


@given(J, CW, LENGTH)
def test_a_torque_at_an_end_is_credited_less_than_one_at_mid_span(j, cw, length):
    """The end form's x is kL/2, twice mid-span's kL/4: the factor (rising in x) is the larger, the credit the less."""
    assert mb.vlasov(j, cw, E, G, length, "end") >= mb.vlasov(j, cw, E, G, length, "mid-span") * (1 - 1e-12)


@given(J, CW, LENGTH, FORM, st.sampled_from(["single", "cells", "typical", "maker"]), st.floats(0.01, 10.0))
def test_warping_only_stiffens_the_stiff_end(j, cw, length, form, how, ratio):
    """The band's soft end is St Venant's (x1), its stiff end at most 1; on a torsion band it multiplies the stiff end
    alone, so the band stays ordered and its soft end unchanged."""
    warp = mb.warping_band(j, cw, E, G, length, form)
    assert warp.torsion[1] == 1.0 and 0 < warp.torsion[0] <= 1
    i_min = j / ratio
    base = (mb.torsion(j, i_min, typical=True) if how == "typical" else mb.torsion(j, i_min) if how == "maker" else
            mb.torsion(j, i_min, solved=how))
    both = mb.with_warping(base, warp)
    assert both.torsion[1] == base.torsion[1] and both.torsion[0] <= base.torsion[0] <= both.torsion[1]


@given(J, CW, st.floats(1.0, 500.0), st.floats(0.01, 100.0))
def test_open_thin_walled_reads_the_same_at_any_scale(j, cw, depth, s):
    """C_w/(J·d²) is dimensionless (C_w ~ L⁶, J ~ L⁴): a section scaled by s reads the same, away from the
    threshold's own rounding."""
    ratio = cw / (j * depth ** 2)
    if abs(ratio / mb.OPEN_RATIO - 1) < 1e-9:
        return
    assert mb.thin_walled(j, cw, depth) is mb.thin_walled(j * s ** 4, cw * s ** 6, depth * s)


@pytest.mark.parametrize("form", ["mid-span", "end"])
def test_the_factor_has_no_cancellation_at_a_tiny_kl(form):
    """A huge C_w (kL → 0): the factor tends to (kL/4)²/3 from its series, never 0 or negative."""
    f = mb.vlasov(1.0, 1e30, E, G, 1.0, form)
    assert 0 < f < 1e-12
