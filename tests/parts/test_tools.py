"""Spindles, collets and cutters, and the tool tip (R1 spec §2, §4): the stickout a collet's hold leaves, an 8mm shank
refused by an ER11, a nose no maker publishes as a parameter, the Kress's drawn nose, each head weighing its catalogue
mass, the tip where a head assembly puts it; the power unit."""
import dataclasses

import pytest

from aicad import W, Assembly, build, evaluate, joint, mm
from aicad.core.units import N, Quantity, g, m, rpm, s
from aicad.kernel.evaluate import port_frame
from aicad.kernel.faces import volume_props
from aicad.kits.cnc import EndMill, Spindle
from aicad.parts import PartError
from aicad.kits.cnc import tool_data as td
from aicad.materials import density, names
from aicad.process import material_of
from aicad.profile import Profile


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
    for fix in ('collet="ER20"', '"C3D_ER11_8"'):  # the collets a catalogue head takes that hold 8mm (batch 8: no ER16)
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
    assert 'collet="ER11"' in message and '"ER20"' in message, message  # ER collets that hold a 1/4in shank
    assert "ER16" not in message, message  # batch 8: no catalogue head takes one
    assert "C3D_211" in message, message  # the cutter this collet holds


def test_a_catalog_hint_names_a_collet_that_holds_the_shank():
    """T4 concern: the catalog's `place it:` line for the 8mm C3D_211 read collet="ER11", which EndMill refuses."""
    for name, spec in td.END_MILLS.items():
        placed = eval(spec.part, {"EndMill": EndMill})
        assert placed.record() is not None, (name, spec.part)
    assert 'collet="C3D_ER11_8"' in td.C3D_211.part and 'collet="ER11"' in td.C3D_201.part  # batch 8: no ER16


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
    grams = volume_props(body).Mass() / 1000 * density(part.material)
    assert grams == pytest.approx(spec.mass.value, rel=0.01), (grams, spec.mass)


@pytest.mark.parametrize("name", list(td.SPINDLES))
def test_process_py_densities_are_the_specs_own_mass_over_body(name):
    """The six hand-computed densities in `process.py` equal what the spec's mass over its modelled body gives (a
    cylinder clamp_d x body_l, a Kress its collar and its section's box)."""
    spec = td.spindle(name)
    assert density(spec.material) == pytest.approx(spec.effective_density(), rel=0.001), name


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
    assert (s52.power_in, s52.power_out) == (500 * W, 173 * W) and s52.collet == "ERM11"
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
    its own mass over its body (not a material the registry lacks), which the part carries itself (batch 3: the
    registry, `aicad.materials`, is not written)."""
    part = Spindle(spec=_mine(), nose=1 * mm)
    built = evaluate(part)
    grams = volume_props(built.body.shape).Mass() / 1000 * material_of(part, Profile()).density.value
    assert grams == pytest.approx(2000, rel=0.01), grams
    assert build(part).ok


def test_a_spindle_of_your_own_named_like_a_catalogue_head_does_not_change_the_catalogue_s():
    """The custom density has its own material name: building a spec called DC52_500W with another mass leaves the
    catalogue head's `spindle_dc52_500w` alone."""
    before = density("spindle_dc52_500w")
    mine = dataclasses.replace(td.DC52_500W, mass=3000 * g)  # same name, another mass: not the catalogue's
    part = Spindle(spec=mine, nose=1 * mm)
    key = part.material
    assert key != "spindle_dc52_500w"
    assert material_of(part, Profile()).density.value == pytest.approx(before * 3000 / 1400, rel=1e-3)
    assert density("spindle_dc52_500w") == before and Spindle("DC52_500W").material == "spindle_dc52_500w"


def test_a_spindle_of_your_own_leaves_the_material_registry_alone():
    """B2 concern: reading a custom head's material (and building it) does not write the registry (`aicad.materials`),
    so a long-lived worker does not grow it; two specs of one name keep their own densities."""
    before = {n: density(n) for n in names()}
    light = Spindle(spec=_mine(), nose=1 * mm)
    heavy = Spindle(spec=dataclasses.replace(_mine(), mass=3000 * g), nose=1 * mm)
    assert light.material == heavy.material and build(light).ok and build(heavy).ok
    assert {n: density(n) for n in names()} == before
    ratio = material_of(heavy, Profile()).density.value / material_of(light, Profile()).density.value
    assert ratio == pytest.approx(1.5, rel=1e-9)
    assert material_of(light, Profile()).to_dict().get("density") is not None  # the tree shows it


@pytest.mark.parametrize("changes, words", [
    ({"body_l": 0 * mm}, ["MY_SPINDLE", "body_l"]),
    ({"band": 20 * mm}, ["MY_SPINDLE", "section_w=", "section_h="]),  # a collar needs the body's section
])
def test_a_spindle_with_no_body_is_refused_naming_the_field(changes, words):
    """The build refuses it (a diagnostic at the user's line, not a traceback from the tree, which still reads a
    material for it)."""
    part = Spindle(spec=_mine(**changes), nose=1 * mm)
    result = build(part)
    assert not result.ok
    for word in words:
        assert word in result.diagnostics[0].message, result.diagnostics[0].message
    assert part.material == "default"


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
    assert cutter.material == "carbide" and density("carbide") == pytest.approx(14.95)
    grams = volume_props(evaluate(cutter).body.shape).Mass() / 1000 * density(cutter.material)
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



# --- the batch-3 review (B2-I1, the B2 minors and follow-ups) ---------------------------------------------------------


@pytest.mark.parametrize("cutter, holder, other_router, held", [
    ("C3D_211", "ROUTER_1_4", "ROUTER_8MM", ["C3D_201", "C3D_251"]),  # 8mm in a Makita's 1/4in: not the Kress's
    ("C3D_201", "ROUTER_8MM", "ROUTER_1_4", ["C3D_211"]),  # 1/4in in the Kress's 8mm: not the Makita's
])
def test_a_routers_collet_never_names_another_routers_collet(cutter, holder, other_router, held):
    """B2-I1: a router's collet is its maker's: another router's collet does not fit it, so the fix is a cutter this
    collet holds or a ColletSpec of the router maker's own, marked system="router"."""
    with pytest.raises(PartError) as exc:
        EndMill(cutter, collet=holder).record()
    message = exc.value.message
    assert other_router not in message and "collet=" not in message.split("use ")[1], message
    for name in held:
        assert name in message, message
    assert 'ColletSpec(..., system="router")' in message, message


def test_an_8mm_shank_in_an_er11_names_the_collet_its_nut_takes_first():
    """B2 minor: an ER16 or ER20 does not fit an ER11's nut: the vendor's 8mm ER11 collet (C3D_ER11_8, the ER11 nut)
    is the collet for this head; an ER16 or ER20 is a head with that nut."""
    with pytest.raises(PartError) as exc:
        EndMill("C3D_211", collet="ER11").record()
    message = exc.value.message
    assert 'a collet that holds it in this nut (collet="C3D_ER11_8")' in message, message
    assert 'in a head with another nut (collet="ER20": the VFD80_2200W takes ER20)' in message, message  # batch 8
    assert message.index("C3D_ER11_8") < message.index("ER20") and "ER16" not in message, message


def test_an_8mm_shank_in_the_mini_nut_names_no_collet_for_that_nut():
    """The ERM11 (the DC52's mini nut, M13x0.75) takes no 8mm collet in aicad.parts: every collet that holds 8mm is
    for another nut."""
    with pytest.raises(PartError) as exc:
        EndMill("C3D_211", collet="ERM11").record()
    message = exc.value.message
    assert "in this nut" not in message and 'in a head with another nut (collet="ER20" or "C3D_ER11_8"' in \
        message, message


def test_a_band_longer_than_the_body_is_refused():
    part = Spindle(spec=_mine(band=200 * mm, section_w=50 * mm, section_h=50 * mm), nose=1 * mm)
    result = build(part)
    assert not result.ok
    message = result.diagnostics[0].message
    assert "MY_SPINDLE" in message and "band= 200mm" in message and "body_l= 155mm" in message, message


def test_the_router_collets_numbers_say_whose_they_are():
    """B2 follow-ups: the nose's typical Ø names both routers' nuts; the speed floors cite a source that gives them;
    the ER collets' runout is DIN 6499's class for their bores (0.020 past 10mm: the ER20's); the vendor's 8mm ER11
    collet's length is the DIN ER11's, borrowed, and says so."""
    assert "Ø25" in td.NOSE_ASSUMED.where and "Ø20" in td.NOSE_ASSUMED.where
    assert "3000" in td.DC52_500W.rpm_min.source.where and td.DC52_500W.rpm_min.source.url
    assert "8000" in td.VFD65_1500W.rpm_min.source.where and td.VFD65_1500W.rpm_min.source.url
    assert "7500" in td.VFD80_2200W.rpm_min.source.where and td.VFD80_2200W.rpm_min.source.url
    assert td.ER11.runout.value == pytest.approx(0.015) and td.ER16.runout.value == pytest.approx(0.015)
    assert td.ER20.runout.value == pytest.approx(0.020) and "Form B" in td.ER20.runout.source.where
    assert td.C3D_ER11_8.length.source.note.startswith("assumed:"), td.C3D_ER11_8.length.source.note


def test_a_cutter_on_a_holds_path_has_carbides_stiffness_and_strength():
    """B2 minor: an EndMill is carbide, and carbide has E and a strength (typical, a handbook's WC-6%Co): a holds path
    through a cutter is not refused for want of data."""
    from aicad.strength import data as sdata

    carbide = sdata.material("carbide")
    assert carbide.e.value == pytest.approx(600000) and carbide.yield_.value == pytest.approx(1440)
    assert carbide.e.source.kind == "typical" and carbide.e.source.note.startswith("assumed:")
    assert "azom.com" in carbide.e.source.url


class CutterRig(Assembly):
    """A #201 held at its nut, 50N across its tip, on a holds path."""

    def build(self):
        self.cutter = EndMill("C3D_201", collet="ER11")

    def checks(self):
        from aicad.kits.structure import Load, Support, holds_ok

        yield holds_ok(self.cutter, loads=Load(self.cutter.tip, (50 * N, 0 * N, 0 * N), kind="short"),
                    supports=Support(self.cutter.nut, "fixed"), deflection=0.001 * mm)


def test_a_cutter_on_a_holds_path_is_a_rod_of_its_equivalent_diameter():
    """Audit m3: a cutter on a holds path was a solid carbide rod of its cutting diameter, 1.1 to 1.8 x too stiff.
    Mitsubishi Materials' rule (the R1 research's default): a round rod of 0.8·D over its stickout, so 3EI/L³ with
    I = π(0.8·D)⁴/64: 50N at the tip of a #201 45.5mm out of an ER11 deflects it about 0.080mm (0.033 as full D)."""
    import math

    from aicad.profile import Profile

    sec = EndMill("C3D_201").catalog_section()
    de = td.EQUIVALENT_D.value * 0.25 * 25.4
    assert td.EQUIVALENT_D.value == pytest.approx(0.8) and td.EQUIVALENT_D.source is td.MMC_ROD
    assert sec["ix"] == pytest.approx(math.pi * de ** 4 / 64) and sec["j"] == pytest.approx(2 * sec["ix"])
    assert sec["source"] is td.MMC_ROD and "0.7" in td.MMC_ROD.where and td.MMC_ROD.url
    [c] = build(CutterRig(), Profile(process="fdm", material="petg")).checks
    expected = 50 * 45.5 ** 3 / (3 * 600000 * math.pi * de ** 4 / 64)
    assert c.measured.value == pytest.approx(expected, rel=0.05), (c.measured, expected, c.message)


def test_a_vfd_heads_nose_and_input_power_say_where_they_come_from():
    """Audit m6: the VFD heads' nose Ø (19, 35) and input power (their rated output) were credited to listings that do
    not state them: the 65mm's nose is REGO-FIX's ER11 nut, the 80mm's an ER20-A nut (typical), and each input power
    says it is assumed equal to the rating."""
    assert td.VFD65_1500W.nose_d.source is td.REGO_FIX
    nut = td.VFD80_2200W.nose_d.source
    assert nut is td.ER20A_NUT and "ER20-A" in nut.where and "35" in nut.where and nut.kind == "typical" and nut.url
    for spec in (td.VFD65_1500W, td.VFD80_2200W):
        assert spec.power_in.source.note.startswith("assumed:"), spec.power_in.source.note
        assert spec.power_in == spec.power_out


def test_the_rego_fix_catalogue_is_cited_at_a_url_that_answers():
    """Fact-check: the productivity.com copy of COL1125 answered "Page not found" to the checkers: every REGO-FIX
    source cites the archive.org copy of it."""
    for source in (td.REGO_FIX, td.DIN_RUNOUT):
        assert source.url.startswith("https://web.archive.org/web/") and "Rego-Fix-_ER_System" in source.url


def test_stickout_refuses_an_insertion_that_is_not_a_length():
    """Audit m9: stickout(..., insert=5) raised a bare AttributeError."""
    from aicad.errors import AicadError

    with pytest.raises(AicadError) as exc:
        td.stickout(td.C3D_201, td.ER11, insert=5)
    assert "insert" in exc.value.message and "18*mm" in exc.value.message, exc.value.message


def test_a_spindle_weighs_its_catalogue_mass_and_its_nose():
    """Audit m14: the nose (a parameter) is drawn at the head's density over its catalogue mass: a 45mm nose adds its
    own volume's worth (about 3% on a DC52), and the docstring says so."""
    import math

    spec = td.DC52_500W
    part = Spindle("DC52_500W", nose=45 * mm)
    grams = volume_props(evaluate(part).body.shape).Mass() / 1000 * density(part.material)
    nose = math.pi * (spec.nose_d.value / 2) ** 2 * 45 / 1000 * density(part.material)
    assert grams == pytest.approx(spec.mass.value + nose, rel=0.01), (grams, spec.mass, nose)
    assert "nose adds" in " ".join(Spindle.__doc__.split())


def test_a_collet_for_another_nut_names_each_head_that_takes_one():
    """Batch 4 (B3 minor): heads were matched by their collet's name, so the C3D_ER11_8 (the ER11 nut's) named no
    head; each head is named by its nut, with the collet it takes."""
    with pytest.raises(PartError) as exc:
        EndMill("C3D_211", collet="ERM11").record()
    message = exc.value.message
    assert "the VFD65_1500W takes C3D_ER11_8" in message and "the VFD80_2200W takes ER20" in message, message


# --- batch 8 (M1): the head's nut decides the collet ----------------------------------------------------------------


def _seated(head, cutter, holder, nose=45 * mm):
    class Seated(Assembly):
        def build(self):
            self.spindle = Spindle(head, nose=nose)
            self.cutter = EndMill(cutter, collet=holder)
            joint(self.spindle.nut, self.cutter.nut)

    return Seated()


@pytest.mark.parametrize("head, cutter, holder, fix", [
    ("DC52_500W", "C3D_211", "ER20", "the VFD80_2200W takes ER20"),  # no collet for the mini nut holds 8mm
    ("DC52_500W", "C3D_211", "ER16", "the VFD65_1500W takes C3D_ER11_8"),
    ("DC52_500W", "C3D_211", "ROUTER_8MM", "a cutter the DC52_500W's ERM11 holds (C3D_102"),
    ("DC52_500W", "C3D_201", "ER11", 'EndMill("C3D_201", collet="ERM11")'),  # the ER11's nut is not the mini nut
    ("MAKITA_RT0701C", "C3D_211", "ER16", "a cutter the MAKITA_RT0701C's ROUTER_1_4 holds (C3D_201"),
    ("MAKITA_RT0701C", "C3D_201", "ER11", 'EndMill("C3D_201", collet="ROUTER_1_4")'),
    ("KRESS_800", "C3D_201", "ROUTER_1_4", "a cutter the KRESS_800's ROUTER_8MM holds (C3D_211)"),
])
def test_a_cutter_in_a_collet_its_head_does_not_take_is_refused_naming_the_fix(head, cutter, holder, fix):
    """M1: the head's nut decides the collet: a cutter jointed into a head in another nut's collet (or a spindle's
    collet in a router, a router's in a spindle) is refused at the joint, naming the head's collet and what fits it;
    never an ER16, which no catalogue head takes."""
    result = build(_seated(head, cutter, holder))
    assert not result.ok
    message = result.diagnostics[0].message
    assert head in message and td.spindle(head).collet in message and fix in message, message
    assert "ER16" not in message.split(": use ")[-1].replace(f'collet="{holder}"', ""), message
    assert result.diagnostics[0].code == "bad-part"


@pytest.mark.parametrize("head, cutter, holder, out", [
    ("VFD65_1500W", "C3D_211", "C3D_ER11_8", 57.0),  # the vendor's 8mm collet in the ER11 nut: 75 - 18
    ("DC52_500W", "C3D_201", "ERM11", 45.5),
    ("VFD80_2200W", "C3D_211", "ER20", 75 - 31.5),
    ("MAKITA_RT0701C", "C3D_201", "ROUTER_1_4", 63.5 - 20),
])
def test_a_cutter_in_its_heads_own_nut_builds_at_its_stickout(head, cutter, holder, out):
    result = build(_seated(head, cutter, holder))
    assert result.ok, [d.message for d in result.diagnostics]
    tip = port_frame(result.built.children["cutter"], result.built.part.cutter.tip)
    assert tip.origin[2] == pytest.approx(-45 - out, abs=1e-6)


def test_a_router_collet_of_your_own_fits_its_router():
    """A ColletSpec(..., system="router") of your own (another shank for this router) is the escape hatch the refusal
    names: it builds."""
    mine = td.ColletSpec("MY_MAKITA_1_8", 3.175 * mm, 3.175 * mm, 25 * mm, 20 * mm, insert_min=20 * mm,
                         system="router")
    assert build(_seated("MAKITA_RT0701C", "C3D_102", mine)).ok


def test_no_hint_offers_a_collet_no_catalogue_head_takes():
    """M1: the ER16 holds 8mm but no catalogue head takes it: the 8mm cutter's catalog line and the ER11's refusal
    offer the C3D_ER11_8 (the VFD65's nut) or the ER20 (the VFD80's)."""
    assert 'collet="C3D_ER11_8"' in td.C3D_211.part, td.C3D_211.part
    with pytest.raises(PartError) as exc:
        EndMill("C3D_211", collet="ER11").record()
    assert "ER16" not in exc.value.message and "the VFD80_2200W takes ER20" in exc.value.message, exc.value.message


def test_an_insertion_under_the_collets_least_is_refused():
    """Carry-over 2: insert= under a router collet's least insertion (Bosch's 20mm) moved the tip down by up to 18mm
    unchecked: refused, naming the least; at the least it builds."""
    with pytest.raises(PartError) as exc:
        EndMill("C3D_201", collet="ROUTER_1_4", insert=5 * mm).record()
    message = exc.value.message
    assert "insert=5mm" in message and "20mm" in message and "insert=20*mm" in message, message
    assert EndMill("C3D_201", collet="ROUTER_1_4", insert=20 * mm).stickout.value == pytest.approx(63.5 - 20)


def test_a_collet_of_your_own_that_does_not_hold_the_shank_is_refused_not_crashed():
    """Batch 8: a ColletSpec of your own has plain numbers (no source): the refusal names the range, never an
    AttributeError."""
    mine = td.ColletSpec("MY_COLLET", 3 * mm, 3 * mm, 19 * mm, 11.3 * mm, length=18 * mm)
    with pytest.raises(PartError) as exc:
        EndMill("C3D_201", collet=mine).record()
    assert "outside the MY_COLLET's 3mm to 3mm: use" in exc.value.message, exc.value.message


def test_the_catalogs_own_er11_collet_seats_in_the_er11_head():
    """Batch 9 (review): the collet kind's "your own" line was ColletSpec("MY_ER11", ..., nut_d=16*mm, nut_l=12*mm):
    the ERM11 mini nut's size, so the ER11 head (VFD65_1500W) refused the collet its own name says it is. It has the
    ER11's nut (19 x 11.3mm) and seats there."""
    from aicad.replies import own_lines

    line = own_lines("collet")[0]
    start, depth = line.index("ColletSpec("), 0
    for i in range(start, len(line)):
        depth += 1 if line[i] == "(" else -1 if line[i] == ")" else 0
        if depth == 0 and line[i] == ")":
            break
    mine = eval(line[start:i + 1], {"ColletSpec": td.ColletSpec, "mm": mm})  # noqa: S307 (the catalog's own line)
    assert '"MY_ER11"' in line and mine.nut_d.value == pytest.approx(td.ER11.nut_d.value), line
    result = build(_seated("VFD65_1500W", "C3D_201", mine))
    assert result.ok, [d.message for d in result.diagnostics]


@pytest.mark.parametrize("speeds", [{"rpm_max": 0 * rpm}, {"rpm_max": -1 * rpm},
                                    {"rpm_min": 9000 * rpm, "rpm_max": 8000 * rpm}])
def test_a_spindle_that_turns_at_no_speed_is_refused(speeds):
    """Its top speed divides a cutting force: refused where the spec is made (#79)."""
    with pytest.raises(PartError, match="rpm_min to rpm_max"):
        dataclasses.replace(td.SPINDLES["DC52_500W"], **speeds)
