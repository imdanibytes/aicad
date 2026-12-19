"""R2 Task 3's properties: every catalogue cutter's band is ordered at any stickout (the stepped rod never softer than
the whole one at 0.8·D, the soft end the whole stickout's cube law); an ER collet takes any insertion from two thirds
of its length to its length, and refuses one under it."""
import math

import pytest
from hypothesis import given
from hypothesis import strategies as st

from aicad import mm
from aicad.kits.cnc import EndMill
from aicad.parts import PartError
from aicad.kits.cnc import tool_data as td
from aicad.kits.cnc import tool_springs as sp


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


# --- R2 fix B -------------------------------------------------------------------------------------------------------


@given(st.floats(1.0, 12.0), st.integers(1, 6), st.floats(0.1, 0.9))
def test_a_cutters_soft_end_follows_its_flute_count(d, flutes, share):
    """T3 I2: under 4 flutes the whole stickout at 0.6·D (assumed, named), 4 or more at Mitsubishi's 0.7·D."""
    spec = td.EndMillSpec("MINE", d * mm, d * mm, 3 * d * mm, 10 * d * mm, flutes)
    out = share * spec.oal.value
    band = sp.cutter(spec, out)
    core = 0.6 if flutes < 4 else 0.7
    whole = 3 * 600000.0 * math.pi * (core * d) ** 4 / 64 / out ** 3
    assert band.soft[1] == pytest.approx(whole, rel=1e-9)
    assert (f"{flutes} flute" in band.model) and (("assumed:" in band.model) == (flutes < 4))
    assert band.soft[1] <= band.centre[1] <= band.stiff[1]


@given(st.sampled_from(sorted(td.END_MILLS)), st.floats(0.005, 0.2), st.floats(0.05, 1.0), st.floats(0.05, 1.0),
       st.sampled_from(["hardwood", "mdf", "aluminium_6061"]))
def test_a_cuts_peak_is_at_least_its_mean_and_at_most_every_flute_at_once(name, fz, depth, width, material):
    """T8 I2: the largest instant force is never under the mean and never over every flute at its thickest chip; one
    flute in a full slot of a flat kc peaks at π x its mean."""
    from aicad.kits.cnc.cutting import CUT_MATERIALS, cutting_force

    spec = td.END_MILLS[name]
    ap, ae = depth * spec.flute_l.value, width * spec.d.value
    cut = cutting_force(material, spec, fz=fz * mm, ap=ap * mm, ae=ae * mm)
    mat = CUT_MATERIALS[material]
    top = (mat.kc11 * fz ** (1 - mat.mc) if mat.kc11 is not None else mat.kc * fz) * ap * spec.flutes
    assert cut.ft.value * (1 - 1e-3) <= cut.peak.value <= top * (1 + 1e-9)
    if spec.flutes == 1 and width == 1.0 and mat.kc11 is None:
        assert cut.peak.value == pytest.approx(math.pi * cut.ft.value, rel=1e-4)


@given(st.sampled_from(sorted(td.END_MILLS)), st.floats(0.005, 0.2), st.floats(0.05, 1.0), st.floats(0.05, 1.0),
       st.sampled_from(["hardwood", "mdf", "aluminium_6061"]), st.floats(0.0, 0.1))
def test_one_effective_tooth_under_twice_the_runout_never_lowers_the_peak_nor_moves_the_mean(name, fz, depth, width,
                                                                                            material, runout):
    """R2 fix B2: the research's rule, one effective tooth when fz is under twice the runout; the whole z·fz on that
    tooth never peaks under the flutes sharing it, and the mean (at the nominal chip) does not move."""
    from aicad.kits.cnc.cutting import cutting_force

    spec = td.END_MILLS[name]
    ap, ae = depth * spec.flute_l.value, width * spec.d.value
    cut = cutting_force(material, spec, fz=fz * mm, ap=ap * mm, ae=ae * mm, runout=runout * mm)
    every = cutting_force(material, spec, fz=fz * mm, ap=ap * mm, ae=ae * mm, runout=0 * mm)
    assert cut.teeth == (1 if fz < 2 * runout else spec.flutes) and every.teeth == spec.flutes
    assert cut.peak.value >= every.peak.value * (1 - 1e-9)
    assert cut.ft.value == pytest.approx(every.ft.value, rel=1e-12)
    if cut.teeth == 1 and spec.flutes > 1:
        assert "one effective tooth" in cut.text, cut.text


@given(st.sampled_from(["Z0", "Z1", "unbranded"]), st.floats(0.1, 50.0), st.floats(0.0, 30.0))
def test_stated_part_params_survive_a_copy(preload, k, bore):
    """T2 I3 and T3 I1: a carriage's preload and a spindle's stiffness and bore kept by `_copy_of`."""
    from aicad import N, um
    from aicad.core.part import _copy_of
    from aicad.kits.mech import Carriage
    from aicad.kits.cnc import Spindle

    assert _copy_of(Carriage("MGN12H", preload=preload)).preload == preload
    s = _copy_of(Spindle("DC52_500W", nose=45 * mm, stiffness=k * N / um, bore=bore * mm))
    assert s.stiffness.value == pytest.approx(k * 1000) and s.bore.value == pytest.approx(bore)
