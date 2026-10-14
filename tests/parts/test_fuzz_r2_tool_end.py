"""R2 Task 3's properties: every catalogue cutter's band is ordered at any stickout (the stepped rod never softer than
the whole one at 0.8·D, the soft end the whole stickout's cube law); an ER collet takes any insertion from two thirds
of its length to its length, and refuses one under it."""
import math

import pytest
from hypothesis import given
from hypothesis import strategies as st

from aicad import mm
from aicad.parts import EndMill, PartError
from aicad.parts import tool_data as td
from aicad.structure import springs as sp


@given(st.sampled_from(sorted(td.END_MILLS)), st.floats(0.05, 0.95))
def test_a_cutters_band_is_ordered_at_any_stickout(name, share):
    spec = td.END_MILLS[name]
    out = share * spec.oal.value
    band = sp.cutter(spec, out)
    for d in range(6):
        assert band.soft[d] <= band.centre[d] * (1 + 1e-12) <= band.stiff[d] * (1 + 1e-12)
    whole_08 = 3 * 600000.0 * math.pi * (0.8 * spec.d.value) ** 4 / 64 / out ** 3
    assert band.stiff[1] >= whole_08 * (1 - 1e-9)  # the shank is at least the flutes' 0.8·D
    twice = sp.cutter(spec, out / 2) if out / 2 > 0 else band
    assert twice.soft[1] == pytest.approx(8 * band.soft[1], rel=1e-9)  # the whole rod's L³


@given(st.sampled_from(["ER11", "ERM11", "ER20"]), st.floats(0.0, 1.0))
def test_an_er_collet_takes_two_thirds_of_it_to_all_of_it(name, share):
    holder = td.COLLETS[name]
    lo, hi = holder.insert_min.value, holder.length.value
    assert lo == pytest.approx(2 * hi / 3)
    spec = td.C3D_201 if holder.holds(td.C3D_201.shank) else td.C3D_211
    insert = lo + share * (hi - lo)
    assert td.stickout(spec, holder, insert * mm).value == pytest.approx(spec.oal.value - insert)
    with pytest.raises(PartError, match="least insertion"):
        EndMill(spec.name, collet=name, insert=(lo - 0.5) * mm).record()
