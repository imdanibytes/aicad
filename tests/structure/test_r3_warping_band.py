"""R3 Task 6 (spec §2, last three bullets): Misumi's six profiles carry their traced outlines and the warping solve's It
as data (`aicad.kits.cnc.frame_data`), banded by what the fixtures support (`member_bands.torsion`): a single-module
profile ±7%, a multi-module one from its solve to the typical 0.10·I. An open thin-walled member joined at both ends
by spread patterns takes Vlasov's factor at its stiff end (`member_bands.warping_band`), St Venant's at its soft
end. Pure: the kernel's solve of the same outlines is tests/kernel/test_r3_sections.py."""
import math

import pytest

from aicad.cards._core import Source, sourced
from aicad.core.units import Quantity
from aicad.kits.cnc import frame_data as fd
from aicad.structure import member_bands as mb

E, G = 69000.0, 26000.0  # 6061, the feasibility study's A4
U = (6.063e5, 1.787e9)  # the router's X bed U, plain station: the study's FE J (mm⁴) and C_w (mm⁶)


def test_the_six_misumi_profiles_carry_their_traced_outlines_with_each_dimensions_status():
    assert set(fd.OUTLINES) == set(fd.EXTRUSIONS) and len(fd.OUTLINES) == 6
    for name, spec in fd.EXTRUSIONS.items():
        o = spec.outline
        assert o is fd.OUTLINES[name] and o.source is fd.TRACED and o.outer and o.holes
        assert all(seg[0] in ("line", "arc") for loop in (o.outer, *o.holes) for seg in loop)
        assert o.dimensions and all(status.startswith(("stated", "inferred", "not modelled"))
                                    for _, _, status in o.dimensions), [s for _, _, s in o.dimensions]
        # the trace's area against Misumi's: within 1.5%, but the 4040's interior, unknown (+5.8%)
        assert abs(o.area / o.published - 1) < (0.06 if name == "HFS5-4040" else 0.015), (name, o.area)
    assert fd.TRACED.note.startswith("derived:")


def test_each_profiles_it_is_its_solve_labelled_single_or_multi_module():
    """Misumi publishes no It: each profile's J is the solve's (`SOLVED`, its mesh and solver named in its source),
    a multi-module one's source saying its joint cells are closed and untested."""
    for name, spec in fd.EXTRUSIONS.items():
        j, cw, _ = fd.SOLVED[name]
        assert spec.j.value == j and spec.cw == cw
        single = spec.modules == 1
        assert spec.j.source is (fd.TORSION_SOLVED if single else fd.TORSION_SOLVED_CELLS), name
        assert fd.SOLVED_WITH in spec.j.source.note and "mesh A/2000" in fd.SOLVED_WITH
    assert [n for n, s in fd.EXTRUSIONS.items() if s.modules == 1] == ["HFS5-2020", "HFS6-3030"]
    assert fd.SOLVED["HFS5-2020"][0] == pytest.approx(811, rel=0.005)  # the research's 0.1mm² solve
    assert fd.SOLVED["HFS5-2040"][0] == pytest.approx(7886, rel=0.005)  # 0.58·Iy, not 0.1


def test_a_profile_of_your_own_has_no_outline_and_no_warping_constant():
    src = Source("my profile", "its drawing", "maker")
    v = lambda x, dim="length": sourced(Quantity(x, dim), src)  # noqa: E731
    own = fd.ExtrusionSpec("HFS5-2020", v(20), v(20), v(20), v(6), v(6), v(183, "area"), v(7420, "L4 M0 T0 A0"),
                           v(7420, "L4 M0 T0 A0"), v(700, "L4 M0 T0 A0"), v(500, "linear density"))
    assert own.outline is None and own.cw is None  # its name is Misumi's, its values its own


def test_a_single_module_profiles_band_is_the_fixtures_error():
    """item's 20x20 and 40x40 solved 5.2% and 6.8% under their published It (the kernel's): ±7% on the J carried's
    compliance, the error being solve/published − 1 (the 40x40's 0.932 inside the stiff end's 0.93)."""
    spec = fd.HFS5_2020
    band = mb.torsion(spec.j.value, spec.iy.value, solved="single")
    assert band.torsion == pytest.approx((0.93, 1.07)) and band.kind == "derived"
    assert "±7%" in band.model and "5.2% and 6.8%" in band.model and band.short == "It solved ±7%"


def test_a_multi_module_profiles_band_runs_from_its_solve_to_a_tenth_of_i():
    spec = fd.HFS5_4040
    i_min = min(spec.ix.value, spec.iy.value)
    band = mb.torsion(spec.j.value, i_min, solved="cells")
    assert band.torsion == pytest.approx((1.0, spec.j.value / (0.1 * i_min)))  # 38504 / 8890: x4.33 at the soft end
    assert band.kind == "typical" and "closed joint cells" in band.model and "0.1·I at the soft end" in band.model
    # a typical It's band and a maker's It are as R2 left them
    assert mb.torsion(0.1 * i_min, i_min, typical=True).torsion == pytest.approx((0.1 / 0.15, 1.0))
    assert mb.torsion(18800.0, 139600.0).torsion == (1.0, 1.0)


@pytest.mark.parametrize("length, form, factor", [
    (500, "mid-span", 0.372), (200, "mid-span", 0.094), (700, "mid-span", 0.514),
    (500, "end", 0.649), (200, "end", 0.282), (700, "end", 0.747)])
def test_vlasovs_factor_is_the_studys_table(length, form, factor):
    """The study's A4 row for the X bed U (6061): 0.372 at 500mm with the torque at mid-span."""
    assert mb.vlasov(*U, E, G, length, form) == pytest.approx(factor, abs=1.5e-3)


def test_the_warping_bands_ends():
    band = mb.warping_band(*U, E, G, 500, "mid-span")
    assert band.torsion == (pytest.approx(0.372, abs=1.5e-3), 1.0) and band.kind == "derived"
    assert band.strong == band.weak == (1.0, 1.0)
    assert "at the stiff end (Vlasov's, both ends' warping held by their spread joints, the torque entering at " \
           "mid-span" in band.model and "St Venant's alone at the soft end" in band.model, band.model
    both = mb.with_warping(mb.torsion(fd.HFS5_2020.j.value, 7420.0, solved="single"), band)
    assert both.torsion == pytest.approx((band.torsion[0] * 0.93, 1.07))  # the stiff ends multiply
    assert both.short == f"It solved ±7%, {band.short}" and mb.with_warping(None, band) is band


@pytest.mark.parametrize("name, j, cw, depth, open_", [
    ("rect 40x10", 11234, 342926, 40, False), ("square tube 20x1.5 (closed)", 9890, 770, 20, False),
    ("tee 40x40x4", 1617, 121711, 40, False), ("angle 40x40x3", 682.5, 84692, 40, False),
    ("drawn T-slot 40x40", 29329, 6.722e6, 40, True), ("X bed U", *U, 120, True),
    ("channel 50x25x3", 841.4, 6.391e6, 50, True), ("slit tube 20/16", 144.9, 8.32e5, 20, True)])
def test_open_thin_walled_is_the_studys_split(name, j, cw, depth, open_):
    """C_w/(J·d²) ≥ 0.1: the study's open thin-walled sections over it, solids, closed cells, an angle and a tee
    (thin-wall theory's C_w ≈ 0) under it."""
    assert mb.thin_walled(j, cw, depth) is open_, (name, cw / (j * depth ** 2))


def test_misumis_single_module_profiles_are_open_thin_walled_and_its_closed_cells_not():
    for name, spec in fd.EXTRUSIONS.items():
        j, cw, _ = fd.SOLVED[name]
        assert mb.thin_walled(j, cw, max(spec.w.value, spec.h.value)) is (spec.modules == 1), name


def test_a_closed_section_gets_no_warping_credit():
    """A square tube's C_w is a thickness effect (C_w/J 0.078mm²): not thin-walled, and its factor 0.99 or more."""
    assert not mb.thin_walled(9890, 770, 20)
    assert mb.vlasov(9890, 770, E, G, 200, "mid-span") > 0.99
    assert mb.vlasov(1.0, 0.0, E, G, 500, "mid-span") == 1.0 and math.isfinite(mb.vlasov(1.0, 1e30, E, G, 1, "end"))
