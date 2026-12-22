"""cutting_force (R1 spec §4, §7): the mean tangential force F̄t = kc·ap·ae·fz·z/(π·D) (Sandvik), kc by Kienzle for
6061 and by unit power for wood and plastics, its slot means, its coefficient's source and spread, the spindle's power
cap; no default force. The research's table, row by row."""
import pytest

from aicad import N, mm, rpm
from aicad.core.graph import ModelError
from aicad.core.units import Quantity, UnitError, force_text
from aicad.kits.cnc import EndMill
from aicad.kits.cnc import cutting_force
from aicad.kits.cnc import cutting, tool_data as td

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
    assert cutting.KIENZLE_AL.kind == "public" and cutting.PLASTICS_ASSUMED.note.startswith("assumed:")


def test_the_spindles_power_caps_the_force():
    """A 52mm DC spindle's 173W at the cutter, 6mm at 12,000rpm (3.77m/s): at most about 46N."""
    cut = cutting_force("hardwood", C6_2, fz=0.1 * mm, ap=8 * mm, ae=6 * mm, spindle=td.DC52_500W, rpm=12000 * rpm)
    assert cut.cap.to(N) == pytest.approx(173 / (3.14159265 * 0.006 * 200), rel=1e-6)
    assert "DC52_500W's 173W at the cutter caps F̄t at 45.9N at 12000rpm" in str(cut)
    heavy = cutting_force("hardwood", C6_2, fz=0.2 * mm, ap=12 * mm, ae=6 * mm, spindle=td.DC52_500W)
    assert "the spindle stalls: a lighter cut" in str(heavy)


def test_a_spindle_below_its_top_speed_gives_its_top_speeds_torque_not_its_power():
    """Audit m12: the cap held the power constant, so a VFD80 at 7500rpm capped F̄t at 882N; a VFD spindle is
    constant-torque below its base speed (the R1 research), P·n/n_max: 687.5W at 7500rpm, about 276N on a 1/4in
    cutter (2.49m/s). At its top speed the cap is unchanged."""
    import math

    cut = cutting_force("hardwood", td.C3D_201, fz=0.05 * mm, ap=2 * mm, ae=6.35 * mm, spindle=td.VFD80_2200W,
                        rpm=7500 * rpm)
    vc = math.pi * 6.35 / 1000 * 7500 / 60
    assert cut.cap.to(N) == pytest.approx(2200 * 7500 / 24000 / vc, rel=1e-6)
    text = str(cut)
    assert "VFD80_2200W's 2200W at the cutter at 24000rpm, 687.5W at 7500rpm (derived: constant torque below its top " \
           "speed) caps F̄t at 276N at 7500rpm" in text, text
    top = cutting_force("hardwood", td.C3D_201, fz=0.05 * mm, ap=2 * mm, ae=6.35 * mm, spindle=td.VFD80_2200W)
    assert top.cap.to(N) == pytest.approx(2200 / (math.pi * 6.35 / 1000 * 400), rel=1e-6)
    assert "derived" not in str(top).split("caps")[0].split("VFD80_2200W's")[1], str(top)


def test_an_endmill_part_is_its_spec_and_a_coefficient_of_your_own():
    part = EndMill("C3D_201")
    a = cutting_force("hardwood", part, fz=0.1 * mm, ap=4 * mm, ae=6 * mm)
    b = cutting_force("hardwood", td.C3D_201, fz=0.1 * mm, ap=4 * mm, ae=6 * mm)
    assert a.ft.to(N) == pytest.approx(b.ft.to(N), rel=1e-12)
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


# --- the batch-3 review (T7-I1..I3 and minors) ------------------------------------------------------------------------


def test_a_slot_a_hair_wider_than_the_cutter_is_the_slot():
    """T7-I1: a width computed from a diameter (float noise over D) is the slot, not a stray ValueError from acos."""
    slot = cutting_force("hardwood", C6_2, fz=0.1 * mm, ap=2 * mm, ae=6 * mm)
    noisy = cutting_force("hardwood", C6_2, fz=0.1 * mm, ap=2 * mm, ae=6 * (1 + 1e-12) * mm)
    assert noisy.ft.to(N) == pytest.approx(slot.ft.to(N), rel=1e-9)
    assert noisy.hm == slot.hm is None and "slot means" in str(noisy)


@pytest.mark.parametrize("kwargs, words", [
    ({"spindle": "DC52_500W"}, ["cutting_force spindle is a Spindle", "parts.spindle('DC52_500W')"]),
    ({"spindle": td.DC52_500W, "rpm": 0 * rpm}, ["DC52_500W runs 3000rpm to 12000rpm", "rpm=12000*rpm"]),
    ({"spindle": td.DC52_500W, "rpm": -100 * rpm}, ["DC52_500W runs 3000rpm to 12000rpm"]),
    ({"spindle": td.DC52_500W, "rpm": 20000 * rpm}, ["DC52_500W runs 3000rpm to 12000rpm", "leave rpm= off"]),
    ({"rpm": 12000 * rpm}, ["rpm= is the spindle's speed", "spindle=parts.spindle('DC52_500W')"]),
    ({"ap": 21 * mm}, ["deeper than the MY_6MM_2F's 20mm of flutes", "passes of at most 20mm"]),
    ({"kc": Quantity(0, "stress")}, ["kc is a specific cutting force over 0", "kc=300*N/mm**2"]),
    ({"kc": Quantity(-50, "stress")}, ["kc is a specific cutting force over 0"]),
])
def test_a_spindle_speed_depth_or_coefficient_it_cannot_take_is_refused_naming_the_fix(kwargs, words):
    """T7-I2 and the minors: a string for the spindle, a speed it does not run at (0, negative, over its top), a
    speed with no spindle, a depth past the flutes, a coefficient of 0 or less: each a ModelError naming the fix."""
    cut = {"fz": 0.1 * mm, "ap": 4 * mm, "ae": 6 * mm, **kwargs}
    with pytest.raises(ModelError) as exc:
        cutting_force("hardwood", C6_2, **cut)
    assert exc.value.code == "bad-check-args"
    for word in words:
        assert word in exc.value.message, exc.value.message


def test_a_depth_past_a_catalogue_cutters_flutes_names_a_longer_one():
    with pytest.raises(ModelError) as exc:
        cutting_force("hardwood", td.C3D_201, fz=0.05 * mm, ap=22 * mm, ae=6.35 * mm)
    assert "C3D_205E" in exc.value.message and "19.05mm of flutes" in exc.value.message, exc.value.message


def test_the_forces_print_as_forces_never_in_scientific_notation():
    """T7-I3: a heavy cut (1in of flutes deep in 6061) prints its forces through force_text: kN, never 1.6e+02N."""
    cut = cutting_force("aluminium_6061", td.C3D_205E, fz=0.2 * mm, ap=25 * mm, ae=6.35 * mm,
                        spindle=td.VFD65_1500W)
    text = str(cut)
    assert "e+0" not in text and "e-0" not in text, text
    for q in (cut.ft, cut.feed, cut.across, cut.axial, cut.cap):
        assert force_text(q) in text, (force_text(q), text)
    assert force_text(cut.ft).endswith("kN"), text


def test_a_cut_under_the_spindles_power_does_not_stall_it():
    cut = cutting_force("hardwood", C6_2, fz=0.05 * mm, ap=1 * mm, ae=6 * mm, spindle=td.DC52_500W,
                        rpm=12000 * rpm)
    assert cut.ft.to(N) < cut.cap.to(N) and "caps F̄t at 45.9N at 12000rpm" in str(cut)
    assert "stalls" not in str(cut), str(cut)


def test_a_wood_or_plastic_cut_prints_its_band_and_a_plastic_says_assumed():
    wood = str(cutting_force("hardwood", C6_2, fz=0.1 * mm, ap=2 * mm, ae=6 * mm))
    plastic = str(cutting_force("hdpe", C6_2, fz=0.1 * mm, ap=2 * mm, ae=6 * mm))
    assert "spread ±40%" in wood and "spread ±40%" in plastic and "assumed: " in plastic, plastic
    assert "assumed" not in wood, wood


def test_mdf_names_tengs_conflicting_figure():
    """The research's other MDF figure (Teng 2014: 800 to 1600N/mm² in orthogonal cutting) is noted beside the 91."""
    text = str(cutting_force("mdf", td.C3D_251, fz=0.1 * mm, ap=6 * mm, ae=6.35 * mm))
    assert "Teng" in text and "800 to 1600N/mm²" in text, text


def test_a_partial_width_cut_says_its_components_are_the_slots_ratios():
    """The components are the slot's means (π/4 splits): exact for ae = D only; F̄t holds at any width."""
    adaptive = str(cutting_force("aluminium_6061", C6_2, fz=0.03 * mm, ap=6 * mm, ae=0.6 * mm))
    assert "slot means" not in adaptive and "the slot's ratios" in adaptive, adaptive
    assert "the research" not in adaptive and "published for a slot" in adaptive, adaptive  # batch 4: the agent's words
    assert "slot means" in str(cutting_force("aluminium_6061", C6_2, fz=0.03 * mm, ap=0.5 * mm, ae=6 * mm))


def test_kienzles_band_is_said_to_widen_outside_the_measured_chip_thickness():
    """Kienzle's (350, 0.25) is within ±35% of Rubeo and Schmitz's 6061 at hm 0.016 to 0.078mm; a 0.6µm chip is past
    it, and the text says so."""
    thin = cutting_force("aluminium_6061", C6_2, fz=0.03 * mm, ap=1 * mm, ae=0.001 * mm)
    assert thin.hm < 0.016 and "outside the measured hm 0.016 to 0.078mm" in str(thin), str(thin)
    inside = cutting_force("aluminium_6061", C6_2, fz=0.05 * mm, ap=1 * mm, ae=6 * mm)
    assert 0.016 <= inside.hm <= 0.078 and "outside the measured" not in str(inside), str(inside)


def test_a_width_too_thin_to_engage_the_cutter_is_refused():
    """Batch 4 (B3 minor): ae under about 1e-16 x D read an engagement angle of 0 and divided by it."""
    with pytest.raises(ModelError) as exc:
        cutting_force("aluminium_6061", C6_2, fz=0.03 * mm, ap=1 * mm, ae=1e-17 * mm)
    assert exc.value.code == "bad-check-args" and "too narrow" in exc.value.message, exc.value.message
    assert "ae=6*mm" in exc.value.message


@pytest.mark.parametrize("kw, words", [
    ({"fz": float("inf") * mm}, "cutting_force fz: must be a finite length, got infmm"),
    ({"kc": Quantity(float("inf"), "stress")}, "cutting_force kc: must be a finite stress"),
])
def test_an_infinite_feed_or_coefficient_is_refused(kw, words):
    """Batch 10 (fuzz B15): an infinite fz= or kc= passed `> 0` and returned F̄t infN."""
    args = {"fz": 0.1 * mm, "ap": 2 * mm, "ae": 3 * mm, **kw}
    with pytest.raises(UnitError) as exc:
        cutting_force("hardwood", td.C3D_201, **args)
    assert exc.value.code == "invalid-size" and words in exc.value.message, exc.value.message


@pytest.mark.parametrize("field, value, words", [
    ("flutes", 0, "flutes= is a whole number of 1 or more (flutes=2), got 0"),
    ("flutes", -2, "flutes= is a whole number of 1 or more (flutes=2), got -2"),
    ("flutes", 2.5, "flutes= is a whole number of 1 or more (flutes=2), got 2.5"),
    ("flutes", None, "flutes= is a whole number of 1 or more (flutes=2), got None"),
    ("d", 6.0, "d= is a length over 0 from the maker's drawing (d=6*mm), got 6"),
    ("flute_l", None, "flute_l= is a length over 0 from the maker's drawing (flute_l=6*mm), got None"),
    ("d", -6 * mm, "d= is a length over 0 from the maker's drawing (d=6*mm), got -6mm"),
])
def test_a_cutter_of_your_own_with_a_bad_field_is_refused_naming_it(field, value, words):
    """Batch 10 (fuzz B16): EndMillSpec checked nothing: flutes=0 cut 0N, -2 a negative force, 2.5 a fractional one;
    a plain number or None crashed with a bare AttributeError or TypeError. cutting_force and EndMill refuse it,
    naming the field."""
    from dataclasses import replace

    from aicad import build

    spec = replace(C6_2, **{field: value})
    with pytest.raises(ModelError) as exc:
        cutting_force("hardwood", spec, fz=0.1 * mm, ap=2 * mm, ae=3 * mm)
    assert exc.value.code == "bad-check-args" and words in exc.value.message, exc.value.message
    assert "EndMillSpec MY_6MM_2F" in exc.value.message, exc.value.message
    result = build(EndMill(spec=spec, collet=td.ER11))
    assert not result.ok and words in result.diagnostics[0].message, result.diagnostics[0].message
    assert C6_2.fault() is None and all(e.fault() is None for e in td.END_MILLS.values())
