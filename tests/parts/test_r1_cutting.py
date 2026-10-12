"""cutting_force (R1 spec §4, §7): the mean tangential force F̄t = kc·ap·ae·fz·z/(π·D) (Sandvik), kc by Kienzle for
6061 and by unit power for wood and plastics, its slot means, its coefficient's source and spread, the spindle's power
cap; no default force. The research's table, row by row."""
import pytest

from aicad import N, mm, rpm
from aicad.core.graph import ModelError
from aicad.core.units import Quantity
from aicad.parts import EndMill, cutting, cutting_force, tool_data as td

C6_2 = td.EndMillSpec("MY_6MM_2F", 6 * mm, 6 * mm, 20 * mm, 50 * mm, 2)  # the research's 6mm two-flute
C6_1 = td.EndMillSpec("MY_6MM_1F", 6 * mm, 6 * mm, 20 * mm, 50 * mm, 1)  # and single flute


@pytest.mark.parametrize("material, cutter, fz, ap, ae, kc, ft", [
    ("aluminium_6061", td.C3D_274Z, 0.025, 0.3, 3.175, 985, 2.35),  # 1/8in single flute, slot
    ("aluminium_6061", C6_2, 0.03, 0.5, 6, 941, 8.99),               # slot
    ("aluminium_6061", C6_2, 0.03, 6, 0.6, 1126, 12.91),             # adaptive
    ("pmma", C6_1, 0.1, 2, 6, 273, 17.38),                          # slot (PMMA with the hardwoods: assumed)
    ("hardwood", td.C3D_251, 0.05, 3, 6.35, 273, 26.07),             # 1/4in two-flute, slot
    ("mdf", td.C3D_251, 0.1, 6, 6.35, 91, 34.76),                    # slot 1xD deep
])
def test_the_research_table(material, cutter, fz, ap, ae, kc, ft):
    """The research's six cuts (its table), each F̄t = kc·ap·ae·fz·z/(π·D) with kc by Kienzle (6061) or unit power."""
    cut = cutting_force(material, cutter, fz=fz * mm, ap=ap * mm, ae=ae * mm)
    assert cut.kc == pytest.approx(kc, abs=1) and cut.ft.to(N) == pytest.approx(ft, abs=0.01), str(cut)


def test_sienci_s_maple_slot():
    """Sienci's maple (the only measured hobby force): a 1/4in two-flute, 0.103mm a tooth, 2mm deep, slotting: F̄t about
    36N; its mean along the feed (π/4)·0.5·F̄t about 14N, against Sienci's 10 to 15N."""
    cut = cutting_force("hardwood", td.C3D_251, fz=0.103 * mm, ap=2 * mm, ae=6.35 * mm)
    assert cut.ft.to(N) == pytest.approx(35.80, abs=0.01) and cut.feed.to(N) == pytest.approx(14.06, abs=0.01)


def test_the_cut_names_its_coefficient_source_and_spread():
    cut = cutting_force("aluminium_6061", C6_2, fz=0.03 * mm, ap=0.5 * mm, ae=6 * mm)
    text = str(cut)
    assert "Kienzle kc1.1 350N/mm²" in text and "spread ±35%" in text and "state the force you design to" in text
    assert cut.hm == pytest.approx(2 * 0.03 * 6 / (6 * 3.14159265), rel=1e-6)  # a slot: φe = π
    assert cut.across.to(N) == pytest.approx(3.14159265 / 4 * cut.ft.to(N), rel=1e-6)
    assert cut.axial.to(N) == pytest.approx(0.3 * cut.ft.to(N), rel=1e-6)
    assert cutting.KIENZLE_AL.kind == "public" and cutting.PLASTICS_ASSUMED.note.startswith("assumed")


def test_the_spindles_power_caps_the_force():
    """A 52mm DC spindle's 190W at the cutter, 6mm at 12,000rpm (3.77m/s): at most about 50N."""
    cut = cutting_force("hardwood", C6_2, fz=0.1 * mm, ap=8 * mm, ae=6 * mm, spindle=td.DC52_500W, rpm=12000 * rpm)
    assert cut.cap.to(N) == pytest.approx(190 / (3.14159265 * 0.006 * 200), rel=1e-6)
    assert "DC52_500W's 190W at the cutter caps F̄t at 50.4N at 12000rpm" in str(cut)
    heavy = cutting_force("hardwood", C6_2, fz=0.2 * mm, ap=12 * mm, ae=6 * mm, spindle=td.DC52_500W)
    assert "the spindle stalls: a lighter cut" in str(heavy)


def test_an_endmill_part_is_its_spec_and_a_coefficient_of_your_own():
    part = EndMill("C3D_201")
    a = cutting_force("hardwood", part, fz=0.1 * mm, ap=4 * mm, ae=6 * mm)
    b = cutting_force("hardwood", td.C3D_201, fz=0.1 * mm, ap=4 * mm, ae=6 * mm)
    assert a.ft == b.ft
    own = cutting_force("walnut", C6_2, fz=0.1 * mm, ap=4 * mm, ae=6 * mm, kc=Quantity(300, "stress"))
    assert own.kc == 300 and "your kc" in str(own)


@pytest.mark.parametrize("call, words", [
    (lambda: cutting_force("walnut", C6_2, fz=0.1 * mm, ap=4 * mm, ae=6 * mm), "aicad has aluminium_6061, hardwood"),
    (lambda: cutting_force("hardwood", C6_2, fz=0.1 * mm, ap=4 * mm, ae=7 * mm), "at most the cutter's 6mm"),
    (lambda: cutting_force("hardwood", "C3D_201", fz=0.1 * mm, ap=4 * mm, ae=6 * mm), "cutter is an EndMill"),
])
def test_refusals_name_the_fix(call, words):
    with pytest.raises(ModelError) as exc:
        call()
    assert words in exc.value.message, exc.value.message
