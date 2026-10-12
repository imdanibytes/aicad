"""Spindles, collets and cutters, and the tool tip (R1 spec §2, §4): the stickout a collet's hold leaves, an 8mm shank
refused by an ER11, a nose no maker publishes as a parameter, the Kress's drawn nose, each head weighing its catalogue
mass, the tip where a head assembly puts it; the power unit."""
import dataclasses

import pytest

from aicad import W, Assembly, build, evaluate, joint, mm
from aicad.core.units import N, Quantity, g, m, s
from aicad.kernel.evaluate import port_frame
from aicad.kernel.faces import volume_props
from aicad.parts import EndMill, PartError, Spindle, tool_data as td
from aicad.process import MATERIALS


@pytest.mark.parametrize("cutter, holder, out", [
    ("C3D_201", "ER11", 45.5),  # 63.5 overall, held 18 (the ER11's length): 45.5 out
    ("C3D_102", "ER11", 20.1),  # 38.1 overall, held 18
    ("C3D_211", "ER16", 47.5),  # 75 overall, held 27.5
])
def test_the_stickout_is_overall_less_what_the_collet_holds(cutter, holder, out):
    assert td.stickout(td.end_mill(cutter), td.collet(holder)).value == pytest.approx(out, abs=0.01)
    assert EndMill(cutter, collet=holder).stickout.value == pytest.approx(out, abs=0.01)


def test_a_router_collet_holds_bosch_s_least_insertion():
    assert td.stickout(td.C3D_201, td.ROUTER_1_4).value == pytest.approx(63.5 - 20)
    assert td.ROUTER_1_4.insert_min.source is td.BOSCH_INSERT


def test_an_8mm_shank_in_an_er11_is_refused_naming_collets_that_hold_it():
    with pytest.raises(PartError) as exc:
        EndMill("C3D_211", collet="ER11").record()
    message = exc.value.message
    assert "its 8mm shank is outside the ER11's 0.5mm to 7mm" in message, message
    for fix in ('collet="ER16"', '"ER20"', '"C3D_ER11_8"'):  # the collets of its system that hold 8mm
        assert fix in message, message
    assert 'collet="ERM11"' not in message and 'collet="ER11"' not in message, message  # neither holds it
    assert EndMill("C3D_211", collet="C3D_ER11_8").stickout.value == pytest.approx(75 - 18)


def test_a_shank_a_routers_collet_cannot_hold_names_the_cutters_it_can_not_spindle_collets():
    """T4-I1: a 1/8in cutter in a Makita's 1/4in collet: an ER16 does not fit a Makita, so the fix is a cutter the
    collet holds (1/4in shanks) or a collet of the router maker's own."""
    with pytest.raises(PartError) as exc:
        EndMill("C3D_102", collet="ROUTER_1_4").record()
    message = exc.value.message
    assert "its 3.175mm shank is outside the ROUTER_1_4's 6.35mm to 6.35mm" in message, message
    assert "C3D_201" in message and "C3D_251" in message, message  # the cutters it holds
    assert "ER16" not in message and "ER20" not in message and "C3D_ER11_8" not in message, message
    assert "ColletSpec(" in message, message  # a collet of your router maker's own


def test_a_quarter_inch_shank_in_the_vendors_8mm_collet_does_not_name_that_collet():
    """T4-I1: the fix for a 1/4in cutter in C3D_ER11_8 is not C3D_ER11_8; it is an ER collet that holds 1/4in, or the
    8mm cutter this collet holds."""
    with pytest.raises(PartError) as exc:
        EndMill("C3D_201", collet="C3D_ER11_8").record()
    message = exc.value.message
    assert "its 6.35mm shank is outside the C3D_ER11_8's 8mm to 8mm" in message, message
    assert 'collet="C3D_ER11_8"' not in message, message
    assert 'collet="ER11"' in message and '"ER16"' in message, message  # ER collets that hold a 1/4in shank
    assert "C3D_211" in message, message  # the cutter this collet holds


def test_a_catalog_hint_names_a_collet_that_holds_the_shank():
    """T4 concern: the catalog's `place it:` line for the 8mm C3D_211 read collet="ER11", which EndMill refuses."""
    for name, spec in td.END_MILLS.items():
        placed = eval(spec.part, {"EndMill": EndMill})
        assert placed.record() is not None, (name, spec.part)
    assert 'collet="ER16"' in td.C3D_211.part and 'collet="ER11"' in td.C3D_201.part


def test_a_collet_with_no_length_or_least_insertion_is_refused_naming_the_field():
    """T4-I3: the `ColletSpec(...)` the refusal tells you to write may omit both; the stickout then names the field."""
    mine = td.ColletSpec("MY_ER", 0.5 * mm, 7 * mm, 19 * mm, 11.3 * mm)
    for call in (lambda: td.stickout(td.C3D_201, mine), lambda: EndMill("C3D_201", collet=mine).stickout):
        with pytest.raises(PartError) as exc:
            call()
        assert "MY_ER" in exc.value.message and "length=" in exc.value.message \
            and "insert_min=" in exc.value.message and "EndMill(..., insert=" in exc.value.message, exc.value.message
    assert td.stickout(td.C3D_201, mine, insert=18 * mm).value == pytest.approx(45.5)  # insert= is a way out


@pytest.mark.parametrize("insert, words", [
    (80 * mm, "more than its 44.45mm of shank"),  # past the whole cutter: a negative stickout
    (60 * mm, "more than its 44.45mm of shank"),  # the flutes inside the collet
    (-5 * mm, "is negative"),
])
def test_an_insertion_that_buries_the_flutes_or_is_negative_is_refused(insert, words):
    with pytest.raises(PartError) as exc:
        EndMill("C3D_201", collet="ROUTER_1_4", insert=insert).record()
    assert words in exc.value.message and "insert=" in exc.value.message, exc.value.message


def test_an_insertion_inside_the_shank_sets_the_stickout():
    assert EndMill("C3D_201", collet="ROUTER_1_4", insert=30 * mm).stickout.value == pytest.approx(63.5 - 30)
    assert EndMill("C3D_201", collet="ROUTER_1_4", insert=44.45 * mm).stickout.value == pytest.approx(19.05)


def test_a_nose_no_maker_publishes_is_a_parameter():
    with pytest.raises(PartError) as exc:
        Spindle("DC52_500W").record()
    assert 'Spindle("DC52_500W") needs nose=' in exc.value.message and "measure yours" in exc.value.message
    assert td.KRESS_800.nose.value == pytest.approx(27.7) and td.KRESS_800.nose.source is td.KRESS
    assert Spindle("KRESS_800").record() is not None  # its own, from the drawing


@pytest.mark.parametrize("name", list(td.SPINDLES))
def test_each_head_weighs_its_catalogue_mass(name):
    """Its body at its effective density weighs the catalogue's mass: built with a 1mm nose (the nose, a parameter,
    adds a little), to within 1%; a 1% drift of any of `process.py`'s six densities fails it."""
    spec = td.spindle(name)
    part = Spindle(name, nose=1 * mm)
    body = evaluate(part).body.shape
    grams = volume_props(body).Mass() / 1000 * MATERIALS[part.material]
    assert grams == pytest.approx(spec.mass.value, rel=0.01), (grams, spec.mass)


@pytest.mark.parametrize("name", list(td.SPINDLES))
def test_process_py_densities_are_the_specs_own_mass_over_body(name):
    """The six hand-computed densities in `process.py` equal what the spec's mass over its modelled body gives (a
    cylinder clamp_d x body_l, a Kress its collar and its section's box)."""
    spec = td.spindle(name)
    assert MATERIALS[spec.material] == pytest.approx(spec.effective_density(), rel=0.001), name


class Head(Assembly):
    def build(self):
        self.spindle = Spindle("DC52_500W", nose=45 * mm)
        self.cutter = EndMill("C3D_201", collet="ERM11")
        joint(self.spindle.nut, self.cutter.nut)


def test_the_tip_is_the_nut_face_less_the_stickout():
    result = build(Head())
    assert result.ok
    tip = port_frame(result.built.children["cutter"], result.built.part.cutter.tip)
    assert tip.origin == pytest.approx((0.0, 0.0, -45 - 45.5), abs=1e-6) and tip.n == pytest.approx((0, 0, -1))


def test_the_spindle_data_names_its_power_and_speed():
    s52 = td.DC52_500W
    assert (s52.power_in, s52.power_out) == (500 * W, 190 * W) and s52.collet == "ERM11"
    assert s52.power_out.source.kind == "typical"  # derived from the stall torque and free speed
    assert td.VFD80_2200W.collet == "ER20" and td.MAKITA_RT0701C.clamp_d.value == pytest.approx(65)


def test_the_watt_is_a_newton_metre_per_second():
    assert (500 * W).to(N * m / s) == pytest.approx(500) and str(500 * W) == "500W"
    assert isinstance(2 * N * 3 * m / s, Quantity) and str(2 * N * 3 * m / s) == "6W"
class Head(Assembly):
    def build(self):
        self.spindle = Spindle("DC52_500W", nose=45 * mm)
        self.cutter = EndMill("C3D_201", collet="ERM11")
        joint(self.spindle.nut, self.cutter.nut)


def test_the_tip_is_the_nut_face_less_the_stickout():
    result = build(Head())
    assert result.ok
    tip = port_frame(result.built.children["cutter"], result.built.part.cutter.tip)
    assert tip.origin == pytest.approx((0.0, 0.0, -45 - 45.5), abs=1e-6) and tip.n == pytest.approx((0, 0, -1))


def test_the_spindle_data_names_its_power_and_speed():
    s52 = td.DC52_500W
    assert (s52.power_in, s52.power_out) == (500 * W, 190 * W) and s52.collet == "ERM11"
    assert s52.power_out.source.kind == "typical"  # derived from the stall torque and free speed
    assert td.VFD80_2200W.collet == "ER20" and td.MAKITA_RT0701C.clamp_d.value == pytest.approx(65)


def test_the_watt_is_a_newton_metre_per_second():
    assert (500 * W).to(N * m / s) == pytest.approx(500) and str(500 * W) == "500W"
    assert isinstance(2 * N * 3 * m / s, Quantity) and str(2 * N * 3 * m / s) == "6W"


# --- a head of your own (T4-I2) -------------------------------------------------------------------------------------


def _mine(**changes) -> td.ToolSpec:
    return dataclasses.replace(td.DC52_500W, name="MY_SPINDLE", mass=2000 * g, **changes)


def test_a_spindle_of_your_own_builds_and_weighs_its_mass():
    """`Spindle(spec=ToolSpec(...))` is the escape hatch `spindle()` advertises: it builds, at the effective density of
    its own mass over its body (not a material the registry lacks)."""
    part = Spindle(spec=_mine(), nose=1 * mm)
    key = part.material
    try:
        built = evaluate(part)
        grams = volume_props(built.body.shape).Mass() / 1000 * MATERIALS[key]
        assert grams == pytest.approx(2000, rel=0.01), grams
        assert build(part).ok
    finally:
        MATERIALS.pop(key, None)


def test_a_spindle_of_your_own_named_like_a_catalogue_head_does_not_change_the_catalogue_s():
    """The custom density has its own material name: building a spec called DC52_500W with another mass leaves the
    catalogue head's `spindle_dc52_500w` alone."""
    before = MATERIALS["spindle_dc52_500w"]
    mine = dataclasses.replace(td.DC52_500W, mass=3000 * g)  # same name, another mass: not the catalogue's
    part = Spindle(spec=mine, nose=1 * mm)
    key = part.material
    try:
        assert key != "spindle_dc52_500w" and MATERIALS[key] == pytest.approx(before * 3000 / 1400, rel=1e-3)
        assert MATERIALS["spindle_dc52_500w"] == before and Spindle("DC52_500W").material == "spindle_dc52_500w"
    finally:
        MATERIALS.pop(key, None)


def test_a_spindle_with_no_body_is_refused_naming_the_field():
    with pytest.raises(PartError) as exc:
        Spindle(spec=_mine(body_l=0 * mm), nose=1 * mm).material
    assert "MY_SPINDLE" in exc.value.message and "body_l" in exc.value.message, exc.value.message


def test_a_negative_nose_says_so():
    with pytest.raises(PartError) as exc:
        Spindle("DC52_500W", nose=-5 * mm).record()
    assert "nose=-5mm" in exc.value.message and "nose= is negative" in exc.value.message \
        and "Spindle(\"DC52_500W\", nose=45*mm)" in exc.value.message, exc.value.message


# --- the Kress's section, the carbide, the labelled numbers (T4-I4 and minors) --------------------------------------


def test_the_kress_body_section_is_a_sourced_field_of_its_spec():
    k = td.KRESS_800
    assert (k.section_w.value, k.section_h.value) == (pytest.approx(67.1), pytest.approx(71.4))
    assert k.section_w.source is td.KRESS and "67.1 x 71.4" in td.KRESS.where
    assert td.DC52_500W.section_w is None  # the others' bodies are round
    box = evaluate(Spindle("KRESS_800")).body.shape
    assert volume_props(box).Mass() > 0


def test_an_end_mill_is_carbide_not_steel():
    cutter = EndMill("C3D_201", collet="ER11")
    assert cutter.material == "carbide" and MATERIALS["carbide"] == pytest.approx(14.95)
    grams = volume_props(evaluate(cutter).body.shape).Mass() / 1000 * MATERIALS[cutter.material]
    assert 28 < grams < 32  # Ø6.35 x 63.5mm solid at 14.95 g/cm3 (30.1g): steel's 15.8g is not it


def test_the_derived_and_assumed_head_numbers_say_so():
    """Numbers a Source does not state itself are labelled: DeWalt's 840W is 7A x 120V; the DC52's body is the
    listing's 200mm less its 45mm collet part; the 65 and 80mm spindles' lengths are the housing as listed."""
    assert td.DEWALT_DWP611.power_in.source.note.startswith("derived: 7A x 120V")
    for spec in (td.DC52_500W, td.VFD65_1500W, td.VFD80_2200W):
        source = spec.body_l.source
        assert source.url, spec.name
        assert source.note.startswith(("derived:", "assumed:")), (spec.name, source.note)
    assert "200" in td.DC52_500W.body_l.source.note and "45" in td.DC52_500W.body_l.source.note
    assert td.DC52_500W.body_l.source.note.startswith("derived:")
    assert td.VFD65_1500W.body_l.source.note.startswith("assumed:") and td.VFD80_2200W.body_l.source.note.startswith(
        "assumed:")
    assert "body_l" in td.ToolSpec.__doc__ and "housing" in td.ToolSpec.__doc__
