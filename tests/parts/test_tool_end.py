"""R2 Task 3 (spec §1 "The tool end", §11.1 "The cutter"): the cutter as a band from a stepped rod to the whole
stickout at 0.7·D, an ER collet's least insertion (two thirds of it, REGO-FIX), a cutter set past its collet needing
the spindle's bore, the spindle's nose stiffness and the motor's holding stiffness as stated parameters, the `um`
unit, and the shorter catalogue cutter the router's showcase takes."""
import pytest

from aicad import Assembly, N, build, joint, m, mm, um
from aicad.kits.cnc import EndMill, Spindle
from aicad.kits.mech import Nema
from aicad.parts import PartError
from aicad.kits.cnc import tool_data as td
from aicad.kits.cnc import tool_springs as sp


def _um(k: float, force: float = 30.0) -> float:
    """A tip spring's deflection (µm) under `force` (N) from its stiffness (N/mm)."""
    return force / k * 1000


def test_the_201_45mm_out_bands_from_a_stepped_rod_to_the_whole_stickout():
    """The feasibility study's 21.8 (stepped: flutes 19.05mm at 0.8·D, shank 26.45mm at 6.35) at 30N. R2 fix B (T3 I2):
    the #201 has 3 flutes, under Mitsubishi's 4: its soft end is the whole stickout at the study's 0.6·D (assumed),
    81.9µm x (0.7/0.6)⁴ = 151.8µm, and its words say so."""
    band = sp.cutter(td.C3D_201, 45.5)
    assert _um(band.stiff[1]) == pytest.approx(21.75, abs=0.01)
    assert _um(band.soft[1]) == pytest.approx(81.93 * (0.7 / 0.6) ** 4, abs=0.02)
    assert band.stiff[1] == band.stiff[2] and band.soft[1] == band.soft[2]  # both ways across the tool
    # R2 fix B2 (fix-B-rereview m2): its soft end rests on the study's assumed 0.6·D (FEW_FLUTES, typical): the band
    # is as weak as that (KINDS), was "derived"
    assert band.kind == "typical" and "test: a dial at the tip" in band.model and "4-flute" in band.model
    assert "3 flutes" in band.model and "assumed:" in band.model, band.model
    assert any(s.note.startswith("assumed:") for s in band.sources if s.note)


def test_a_cutter_of_4_flutes_or_more_keeps_mitsubishis_0_7d():
    four = td.EndMillSpec("FOUR", 6.35 * mm, 6.35 * mm, 19.05 * mm, 63.5 * mm, 4)
    band = sp.cutter(four, 45.5)
    assert _um(band.soft[1]) == pytest.approx(81.93, abs=0.01)
    assert "assumed:" not in band.model and "flutes" in band.model
    assert band.kind == "derived"  # R2 fix B2: Mitsubishi's figure, nothing assumed


def test_the_onsruds_one_flute_soft_end_is_the_studys_56_9um():
    """r2_feasibility.md §2.5: at an illustrative 0.6·D for a 1-flute gullet the Onsrud's whole stickout is 56.9µm."""
    band = sp.cutter(td.ONSRUD_63_620, 32.8)
    assert _um(band.soft[1]) == pytest.approx(56.9, abs=0.05)
    assert "1 flute" in band.model, band.model
    assert band.kind == "typical"  # R2 fix B2 (m2): as weak as the assumed 0.6·D it rests on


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


def test_a_spindles_stiffness_and_bore_survive_copies_and_patterns():
    """R2 fix B (T3 I1): kept as `Nema(holding=)` keeps its own: a fresh copy, `_copy_of`, `.at_each`, the cache key."""
    from aicad import Part, xyz
    from aicad._build import _fresh_copy
    from aicad.core.part import _copy_of

    s = Spindle("DC52_500W", nose=45 * mm, stiffness=2 * N / um, bore=5 * mm)
    for copy in (_fresh_copy(s), _copy_of(s)):
        assert copy.stiffness.value == pytest.approx(2000.0) and copy.bore.value == pytest.approx(5.0)

    class Two(Part):
        def build(self):
            self.heads = Spindle("DC52_500W", nose=45 * mm, stiffness=2 * N / um, bore=5 * mm).at_each(
                [xyz(x=0 * mm), xyz(x=100 * mm)])

    two = Two()
    two.record()
    assert [h.stiffness.value for h in two.heads] == pytest.approx([2000.0, 2000.0])
    assert [h.bore.value for h in two.heads] == pytest.approx([5.0, 5.0])
    assert s._inputs() != Spindle("DC52_500W", nose=45 * mm)._inputs()  # the build cache keys them


def test_a_cuts_peak_is_its_largest_instant_force():
    """R2 fix B (T8 I2): the mean (Sandvik) spreads a tooth's kc·ap·fz·sinφ over the turn. In a full slot three
    flutes at 0.04mm peak at kc·ap·fz = 27.3N (mean 26.1N); one flute at the same feed rate (fz 0.12mm) also means
    26.1N but peaks at 81.9N, π times its mean. (R2 fix B2: the three flutes with no runout, runout=0*mm: at the
    research's 30µm their 0.04mm is one effective tooth, the next test.)"""
    from aicad.kits.cnc.cutting import cutting_force

    three = cutting_force("hardwood", td.C3D_201, fz=0.04 * mm, ap=2.5 * mm, ae=6.35 * mm, runout=0 * mm)
    one = cutting_force("hardwood", td.ONSRUD_63_620, fz=0.12 * mm, ap=2.5 * mm, ae=6.35 * mm)
    assert three.ft.value == pytest.approx(one.ft.value, rel=1e-9) == pytest.approx(26.07, abs=0.01)
    assert three.peak.value == pytest.approx(273 * 2.5 * 0.04, rel=1e-4)
    assert one.peak.value == pytest.approx(273 * 2.5 * 0.12, rel=1e-4)
    assert one.peak.value / one.ft.value == pytest.approx(3.14159, rel=1e-4)
    assert "peak 81.9N" in one.text and "1 flute" in one.text, one.text


# --- R2 fix B2: one effective tooth under twice the runout -----------------------------------------------------------


def test_a_cutter_cuts_on_one_effective_tooth_when_fz_is_under_twice_the_runout():
    """The R1 research (Rubeo and Schmitz): runout of 10 to 30µm is a hobby chip load's size, so a force estimate
    takes one effective tooth when fz is under about twice the runout. With none stated, the research's 30µm (its top,
    assumed): the #201's three flutes at 0.04mm put the whole 0.12mm a turn on one flute and peak at 81.9N, as the
    Onsrud's one flute does at the same feed rate; the mean is the same 26.1N. At a stated 10µm they cut on all three."""
    from aicad.kits.cnc.cutting import cutting_force

    slot = dict(ap=2.5 * mm, ae=6.35 * mm)
    three = cutting_force("hardwood", td.C3D_201, fz=0.04 * mm, **slot)
    one = cutting_force("hardwood", td.ONSRUD_63_620, fz=0.12 * mm, **slot)
    assert three.teeth == 1 and three.peak.value == pytest.approx(273 * 2.5 * 0.12, rel=1e-4)
    assert three.peak.value == pytest.approx(one.peak.value, rel=1e-9)
    assert three.ft.value == pytest.approx(26.07, abs=0.01)
    assert "one effective tooth: fz 0.04mm under twice the runout 0.03mm" in three.text, three.text
    assert "assumed: the R1 research's 10 to 30µm, its top" in three.text, three.text
    tight = cutting_force("hardwood", td.C3D_201, fz=0.04 * mm, runout=0.01 * mm, **slot)
    assert tight.teeth == 3 and tight.peak.value == pytest.approx(273 * 2.5 * 0.04, rel=1e-4)
    assert tight.ft.value == pytest.approx(three.ft.value, rel=1e-12)
    assert "runout 0.01mm (stated)" in tight.text and "one effective tooth" not in tight.text, tight.text


def test_a_spindles_own_runout_sets_the_effective_teeth():
    """The DC52's listed 0.01 to 0.05mm (its top kept) puts the #201 at 0.08mm a tooth on one flute; the 2.2kW
    spindle's 0.01mm keeps its three at 0.04mm. A stated runout= is used over the spindle's."""
    from aicad.kits.cnc import tool_data
    from aicad.kits.cnc.cutting import cutting_force

    slot = dict(ap=1.0 * mm, ae=6.35 * mm)
    dc = cutting_force("hardwood", td.C3D_201, fz=0.08 * mm, spindle=tool_data.DC52_500W, **slot)
    vfd = cutting_force("hardwood", td.C3D_201, fz=0.04 * mm, spindle=tool_data.VFD80_2200W, **slot)
    assert dc.teeth == 1 and "the DC52_500W's runout 0.05mm" in dc.text, dc.text
    assert vfd.teeth == 3, vfd.text
    stated = cutting_force("hardwood", td.C3D_201, fz=0.08 * mm, spindle=tool_data.DC52_500W, runout=0 * mm, **slot)
    assert stated.teeth == 3


def test_a_metals_one_tooth_peak_is_kienzles_at_the_whole_chip():
    """6061 in a slot 0.5mm deep (the research's aluminium slot) at 0.04mm a tooth on the #201: one effective tooth
    takes 0.12mm, kc1.1·h^(1-mc)·ap = 350 x 0.12^0.75 x 0.5 = 35.7N; the mean stays at the nominal chip (Kienzle's
    larger kc: the conservative reading). Its text gives the metal's formula and the radial share (m6)."""
    from aicad.kits.cnc.cutting import cutting_force

    cut = cutting_force("aluminium_6061", td.C3D_201, fz=0.04 * mm, ap=0.5 * mm, ae=6.35 * mm)
    assert cut.teeth == 1 and cut.peak.value == pytest.approx(350 * 0.12 ** 0.75 * 0.5, rel=1e-4)
    nominal = cutting_force("aluminium_6061", td.C3D_201, fz=0.04 * mm, ap=0.5 * mm, ae=6.35 * mm, runout=0 * mm)
    assert cut.ft.value == pytest.approx(nominal.ft.value, rel=1e-12)
    assert "kc1.1·h^(1-mc)·ap" in cut.text and "radial share" in cut.text and "1.12x" in cut.text, cut.text
    wood = cutting_force("hardwood", td.C3D_201, fz=0.04 * mm, ap=2.5 * mm, ae=6.35 * mm)
    assert "kc·ap·h" in wood.text and "kc1.1" not in wood.text.split("; peak ")[1].split(";")[0], wood.text


def test_a_runout_is_a_length_of_zero_or_more():
    from aicad.core.graph import ModelError
    from aicad.kits.cnc.cutting import cutting_force

    with pytest.raises(ModelError, match="runout is the cutter's runout, 0 or more") as exc:
        cutting_force("hardwood", td.C3D_201, fz=0.04 * mm, ap=2.5 * mm, ae=6.35 * mm, runout=-0.01 * mm)
    assert exc.value.code == "bad-check-args"
    from aicad.core.units import UnitError

    with pytest.raises(UnitError, match="cutting_force runout: must be a finite length"):
        cutting_force("hardwood", td.C3D_201, fz=0.04 * mm, ap=2.5 * mm, ae=6.35 * mm, runout=float("nan") * mm)

    with pytest.raises(UnitError, match="cutting_force runout: expected a length"):
        cutting_force("hardwood", td.C3D_201, fz=0.04 * mm, ap=2.5 * mm, ae=6.35 * mm, runout=3 * N)


def test_a_motors_holding_stiffness_is_stated_or_absent():
    assert Nema(23, model="23HS22-2804S").holding is None
    assert Nema(23, model="23HS22-2804S", holding=60 * N * m).holding.value == pytest.approx(60.0)  # N·m per rad
    with pytest.raises(PartError, match="holding= is its holding stiffness"):
        Nema(23, model="23HS22-2804S", holding=0 * N * m)


def test_a_micrometre_is_a_thousandth_of_a_millimetre():
    assert (1 * um).value == pytest.approx(0.001) and (2 * N / um).value == pytest.approx(2000.0)
