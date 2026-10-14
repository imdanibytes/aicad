"""R2 Task 3 (spec §1 "The tool end", §11.1 "The cutter"): the cutter as a band from a stepped rod to the whole
stickout at 0.7·D, an ER collet's least insertion (two thirds of it, REGO-FIX), a cutter set past its collet needing
the spindle's bore, the spindle's nose stiffness and the motor's holding stiffness as stated parameters, the `um`
unit, and the shorter catalogue cutter the router's showcase takes."""
import pytest

from aicad import Assembly, N, build, joint, m, mm, um
from aicad.parts import EndMill, Nema, PartError, Spindle
from aicad.parts import tool_data as td
from aicad.structure import springs as sp


def _um(k: float, force: float = 30.0) -> float:
    """A tip spring's deflection (µm) under `force` (N) from its stiffness (N/mm)."""
    return force / k * 1000


def test_the_201_45mm_out_bands_from_a_stepped_rod_to_the_whole_stickout():
    """The feasibility study's 21.8 (stepped: flutes 19.05mm at 0.8·D, shank 26.45mm at 6.35) to 81.9µm (whole at
    0.7·D) at 30N."""
    band = sp.cutter(td.C3D_201, 45.5)
    assert _um(band.stiff[1]) == pytest.approx(21.75, abs=0.01)
    assert _um(band.soft[1]) == pytest.approx(81.93, abs=0.01)
    assert band.stiff[1] == band.stiff[2] and band.soft[1] == band.soft[2]  # both ways across the tool
    assert band.kind == "derived" and "test: a dial at the tip" in band.model and "4-flute" in band.model


def test_a_6mm_cutter_35mm_out_deflects_46_to_78um_at_50n_on_the_whole_stickout_rule():
    """§11.1: R1's rule over the whole stickout (its flutes longer than its stickout: no shank out of the nut)."""
    six = td.EndMillSpec("SIX", 6 * mm, 6 * mm, 40 * mm, 60 * mm, 4)
    band = sp.cutter(six, 35.0)
    assert _um(band.stiff[1], 50) == pytest.approx(45.7, abs=0.1)  # 0.8·D
    assert _um(band.soft[1], 50) == pytest.approx(78.0, abs=0.1)  # 0.7·D


def test_the_onsrud_63_620_stands_32_8mm_out_of_an_er11():
    assert td.ONSRUD_63_620.flutes == 1 and td.ONSRUD_63_620.d.source is td.ONSRUD
    out = td.stickout(td.ONSRUD_63_620, td.ERM11).value
    assert out == pytest.approx(32.8)
    whole = sp.cutter(td.ONSRUD_63_620, out).soft[1]
    assert sp.cutter(td.C3D_201, 45.5).soft[1] / whole == pytest.approx((32.8 / 45.5) ** 3, rel=1e-6)  # x0.375
    assert "ONSRUD_63_620" in td.END_MILLS


def test_an_er_collets_least_insertion_is_two_thirds_of_it():
    assert td.ER11.insert_min.value == pytest.approx(12.0) and td.ER11.insert_min.source is td.REGO_FIX_INSERT
    assert td.ER20.insert_min.value == pytest.approx(21.0)
    with pytest.raises(PartError) as exc:
        EndMill("C3D_201", collet="ERM11", insert=11 * mm).record()
    assert "under the ERM11's least insertion, 12mm (REGO-FIX" in exc.value.message, exc.value.message
    assert EndMill("C3D_201", collet="ERM11", insert=12 * mm).stickout.value == pytest.approx(51.5)


def _seated(insert, bore=None):
    class Seated(Assembly):
        def build(self):
            self.spindle = Spindle("DC52_500W", nose=45 * mm, bore=bore)
            self.cutter = EndMill("C3D_201", collet="ERM11", insert=insert)
            joint(self.spindle.nut, self.cutter.nut)

    return Seated()


def test_a_cutter_set_past_its_collet_needs_the_spindles_bore():
    refused = build(_seated(20 * mm))
    assert not refused.ok
    message = refused.diagnostics[0].message
    assert "goes 2mm past the ERM11's 18mm, into the DC52_500W's bore (no bore= stated: no maker draws it)" in message
    assert "bore=<its depth>" in message and "insert= up to 18mm" in message, message
    assert not build(_seated(20 * mm, bore=1 * mm)).ok
    assert build(_seated(20 * mm, bore=5 * mm)).ok
    assert build(_seated(18 * mm)).ok  # at the collet's length: no bore needed


def test_a_spindles_nose_stiffness_and_bore_are_stated_or_absent():
    assert Spindle("DC52_500W", nose=45 * mm).stiffness is None
    s = Spindle("DC52_500W", nose=45 * mm, stiffness=2 * N / um, bore=10 * mm)
    assert s.stiffness.value == pytest.approx(2000.0) and s.bore.value == pytest.approx(10.0)
    with pytest.raises(PartError, match="stiffness= is over 0"):
        Spindle("DC52_500W", nose=45 * mm, stiffness=0 * N / um)
    with pytest.raises(Exception, match="expected a stiffness like 80\\*N/mm"):
        Spindle("DC52_500W", nose=45 * mm, stiffness=2 * mm)
    assert sp.nose(None) is None
    band = sp.nose(2000.0)
    assert band.stiff[1] == band.soft[1] == 2000.0 and band.kind == "given"


def test_a_motors_holding_stiffness_is_stated_or_absent():
    assert Nema(23, model="23HS22-2804S").holding is None
    assert Nema(23, model="23HS22-2804S", holding=60 * N * m).holding.value == pytest.approx(60.0)  # N·m per rad
    with pytest.raises(PartError, match="holding= is its holding stiffness"):
        Nema(23, model="23HS22-2804S", holding=0 * N * m)


def test_a_micrometre_is_a_thousandth_of_a_millimetre():
    assert (1 * um).value == pytest.approx(0.001) and (2 * N / um).value == pytest.approx(2000.0)
