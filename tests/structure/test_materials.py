"""Printed materials, allowables and the [fdm] keys (E1 Task 1, spec §1, §9.1): PETG's E and strengths from the
datasheet table, the sustained allowable along (~12MPa) and across (~6MPa) the layers, the lower across-layer share
governing, the infill and heat factors, the profile's walls, infill and safety, service_temp."""
import pytest

from aicad import Box, Part, build, mm
from aicad.core.units import Quantity
from aicad.errors import AicadError
from aicad.materials import density
from aicad.process import mechanical_of, service_temp_of
from aicad.profile import Profile, load_profile
from aicad.settings import ProfileError
from aicad.structure import data as d

MPA = Quantity(1.0, "stress")


def test_petg_from_the_datasheet_table():
    p = d.material("petg")
    assert p.e == 1500 * MPA and p.e.source.kind == "maker" and "Prusament PETG" in p.e.source.title
    assert p.s_xy == 47 * MPA and p.z_ratio.value == 0.81 and "Bambu" in p.z_ratio.source.title
    assert abs(p.s_z.value - 23.5) < 1e-9  # 47 x min(0.5, 0.81)
    assert p.s_c.value == pytest.approx(65.94) and p.s_c.source.kind == "public"  # Amza, peer-reviewed
    assert p.hdt.value == 68 and p.creep.value == 0.8 and p.mu.value == pytest.approx(0.098)


def test_the_petg_sustained_allowable_is_about_12_along_and_6_across():
    along = d.allowable(d.material("petg"), True, "sustained")
    across = d.allowable(d.material("petg"), False, "sustained")
    assert along.value.value == pytest.approx(11.75) and across.value.value == pytest.approx(5.875)
    assert along.sf.value == 4 and "design choice" in along.sf.source.note
    assert across.k_orient.value == 0.5 and "assumed" in across.k_orient.source.note
    assert along.text().startswith("11.8MPa: σ_XY 47MPa (Prusament PETG technical data sheet v1.1 (2022), maker) x "
                                   "k_orient 1 along the layers")  # each term's source: the final review's I3
    assert d.allowable(d.material("petg"), True, "short").value.value == pytest.approx(18.8)


def test_the_lower_across_layer_share_governs():
    wet = d.allowable(d.material("pa_wet"), False, "sustained")  # the datasheet's Z 0.40 under the proposal's 0.5
    assert wet.k_orient.value == 0.40 and wet.value.value == pytest.approx(34.3 * 0.40 / 4)
    abs_ = d.allowable(d.material("abs"), False, "sustained")  # unenclosed ABS/ASA: CNC Kitchen's 0.3
    assert abs_.k_orient.value == 0.3


def test_infill_and_heat_factors():
    assert d.core_stiffness(0.4).value == pytest.approx(1084 / 1924)
    assert d.infill_strength(0.2).value == pytest.approx(23.43 / 43.56)  # ~0.54 at 20% (the research's 0.55)
    petg, pla = d.material("petg"), d.material("pla")
    assert petg.at(25) is petg and petg.k_temp.value == 1.0
    assert pla.at(50).k_temp.value == 0.0 and pla.at(50).melted  # PLA at 50°C: do not use
    assert petg.at(50).k_temp.value == pytest.approx(0.52)  # ~0.5 at 50–60°C
    assert "assumed" in petg.at(50).k_temp.source.note
    warm = petg.at(50)  # every strength it has falls together, and its stiffness on its own curve
    assert warm.s_z.value == pytest.approx(0.52 * petg.s_z.value)
    assert warm.compressive.value == pytest.approx(0.52 * petg.compressive.value)
    assert petg.at(68).e.value == pytest.approx(225) == petg.at(200).e.value < warm.e.value < petg.e.value


def test_a_metal_keeps_its_room_figures_to_its_highest_use_and_has_none_over_it():
    alu = d.material("aluminium_6061")
    assert alu.limit.value == 170 and "6061-T6" in alu.limit.source.title
    assert alu.at(170) is alu and alu.at(171).melted and alu.at(171).e == alu.e
    hot = d.allowable(alu.at(300), True, "short")
    assert hot.use(1.0) == float("inf") and "holds to 170°C" in hot.brief() and "x k_temp 0" in hot.text()
    assert "k_temp" not in d.allowable(alu, True, "short").text()
    assert d.Metal("mine", alu.e, alu.yield_).at(101).melted  # no max_service_temp: assumed to 100°C


def test_struts_buckle_by_euler_and_johnson():
    import math

    rod = d.strut_load(200000, math.pi * 8 ** 4 / 64, math.pi * 16, 324, d.K_PINNED.value, 250)
    assert rod == pytest.approx(3781, rel=1e-3)  # the research's 324mm X rod: 3.8kN
    stocky = d.strut_load(1500, 10 * 10 ** 3 / 12, 100, 20, 1.0, 47)  # a 10mm PETG square, 20mm long: Johnson
    assert 0.9 * 4700 < stocky < 4700 and d.K_FIXED_FREE.value == 2.1 and d.K_PINNED.source.kind == "public"


def test_new_materials_and_the_lookup():
    assert density("asa") == 1.07 and density("pa") == 1.12 and density("pa_wet") == 1.12
    assert d.material("steel").e.value == 200000 and d.material("plywood") is None

    class Printed(Part):
        material = "petg"

        def build(self):
            self.body = Box(10 * mm, 10 * mm, 10 * mm)

    result = build(Printed())
    name, data = mechanical_of(result.built.part, result.profile)
    assert name == "petg" and data is d.material("petg")


def test_service_temp():
    class Warm(Part):
        service_temp = 50

        def build(self):
            self.body = Box(10 * mm, 10 * mm, 10 * mm)

    class Cold(Part):
        def build(self):
            self.body = Box(10 * mm, 10 * mm, 10 * mm)

    assert service_temp_of(Warm(), Profile()).value == 50.0
    assert service_temp_of(Cold(), Profile()).value == 25.0

    class Bad(Part):
        service_temp = "hot"

        def build(self):
            self.body = Box(10 * mm, 10 * mm, 10 * mm)

    [diag] = build(Bad()).diagnostics
    assert diag.code == "bad-profile" and "service_temp" in diag.message and "°C" in diag.message


def test_the_fdm_keys(tmp_path):
    toml = tmp_path / "project.toml"
    toml.write_text('[fdm]\nwalls = 4\ninfill = 1.0\nsafety = { short = 2, sustained = 3 }\n')
    p = load_profile(toml)
    assert (p.settings("fdm").walls, p.settings("fdm").infill, p.settings("fdm").safety) == (4, 1.0, (2.0, 3.0))
    toml.write_text("[fdm]\nsafety = 3\n")
    assert load_profile(toml).settings("fdm").safety == (3.0, 3.0)
    fdm = Profile().settings("fdm")
    assert (fdm.walls, fdm.infill, fdm.safety) == (3, 0.4, None)
    assert d.safety("sustained", load_profile(toml)).value == 3.0
    for bad, words in (("walls = 0", "whole number"), ("infill = 1.5", "at most 1"), ("safety = 0.5", "1 or more"),
                       ("safety = { short = 2 }", "short = 2.5, sustained = 4")):
        toml.write_text(f"[fdm]\n{bad}\n")
        with pytest.raises(ProfileError, match=words):
            load_profile(toml)


def test_help_materials_has_the_strength_table():
    from aicad.help.pages import materials_text

    text = materials_text()
    assert "  petg  1.27g/cm³" in text.splitlines()  # the density lines unchanged (D1's pin)
    assert "  petg  1500MPa  x0.77  47MPa  23.5MPa (x0.5)  65.94MPa  68°C  0.8" in text
    assert "Prusament PETG technical data sheet" in text and "Amza et al." in text
    assert "11.8MPa along the layers, 5.88MPa across" in text


# --- E1 Fix B (the Task 1 review): labels that say what each number is


def test_the_metals_are_labelled_assumed_not_from_the_research():
    src = d.material("steel").e.source
    assert src.note.startswith("assumed:") and "not in the E1 research" in src.note


def test_abs_and_asas_hdt_is_a_hook_tests_softening_temperature():
    asa, abs_ = d.material("asa").hdt.source, d.material("abs").hdt.source
    assert asa.note.startswith("assumed:") and "hook" in asa.note and "not an HDT" in asa.note
    assert abs_.note.startswith("assumed:") and "ASA's" in abs_.note
    assert "dry" in d.material("pa_wet").hdt.source.note  # the wet nylon's HDT is the dry one's


def test_the_week_of_clamp_left_is_derived_from_amza():
    for name, loss in (("pla", "3.3%"), ("petg", "11.5%")):
        src = d.material(name).creep.source
        assert src.note.startswith("derived:") and loss in src.note and "Amza" in src.title


def test_the_infill_curves_are_asa_applied_to_every_material():
    assert d.core_stiffness(0.4).source.note.startswith("assumed:") and "every material" in d.core_stiffness(0.4).source.note
    assert d.infill_strength(1.0).value == 1.0 and "definition" in d.infill_strength(1.0).source.note


def test_a_safety_factor_for_no_kind_of_load_is_refused():
    from aicad.errors import AicadError

    with pytest.raises(AicadError):
        d.safety("shrt")


def test_a_nut_traps_borrowed_figure_says_assumed():
    assert d.capacity("nut_trap", "M3", "pla").note.endswith("assumed: PETG's figure")
    assert "N·m" in d.capacity("insert", "M3", "pla").source.where  # its strip torque is the source's too


def test_service_temp_is_inherited_from_an_ancestor():
    from aicad import Assembly

    class Plain(Part):
        def build(self):
            self.body = Box(10 * mm, 10 * mm, 10 * mm)

    class Hot(Assembly):
        service_temp = 60

        def build(self):
            self.inner = Plain()

    hot = Hot()
    hot.record()
    assert service_temp_of(hot.inner, Profile()).value == 60.0


# --- E1 Fix C1: the Task 1 review's remaining minors ------------------------------------------------------------


def test_a_service_temp_that_is_no_number_is_named_by_its_type_not_its_repr():
    # _shown's rule: an arbitrary object's repr carries an address, which made the message differ run to run
    class Odd(Part):
        process = "fdm"
        service_temp = object()

    with pytest.raises(AicadError) as err:
        service_temp_of(Odd(), Profile())
    assert "(expected a number, got object)" in err.value.message and " at 0x" not in err.value.message


@pytest.mark.parametrize("args, pull, cap", [
    (("insert", "M4", "petg"), 1170.0 * 963 / 705, 3.75),  # scaled from M3 by PEM's moulded ratio
    (("insert", "M6", "pla"), 1400.0 * 2130 / 705, None),  # no torque cap past M4
    (("insert", "M3", "abs"), 705.0 * 0.7, 0.8),  # PEM's moulded mean x0.7 (SPIROL); ABS's cap
    (("insert", "M4", "asa"), 963.0 * 0.7, 2.0),
    (("pilot", "M3", "pla"), 1390.0, 0.5),
    (("pilot", "M3", "petg"), 1160.0, 0.5),
    (("nut_trap", "M3", "petg"), 1630.0, 1.0),
    (("nut_trap", "M3", "pla"), 1630.0, 1.0),  # PETG's, assumed
    (("tapped", "M3", "petg"), None, None),
    (("insert", "M3", "pa"), None, 1.5),  # no data for nylon: capacity unknown
])
def test_capacity_by_kind_size_and_material(args, pull, cap):
    got = d.capacity(*args)
    assert (got.pull is None) == (pull is None) and (pull is None or got.pull == pytest.approx(pull))
    assert (got.cap is None) == (cap is None) and (cap is None or got.cap == pytest.approx(cap))
    assert d.capacity("nut_trap", "M3", "petg", slot=True).pull == pytest.approx(840.0)


def test_preload_is_torque_over_k_d():
    assert d.preload(1.5, 3.0) == pytest.approx(1500 / (0.3 * 3))  # N·m to N·mm, K 0.3
    assert d.preload(3.75, 4.0, k=0.2) == pytest.approx(3750 / (0.2 * 4))


# --- E1 final fixes (the final review's I3): an allowable names each term's source


def test_an_allowables_text_names_each_terms_source():
    text = d.allowable(d.material("petg"), False, "sustained").text()
    assert text.startswith("5.88MPa: σ_XY 47MPa (Prusament PETG technical data sheet v1.1 (2022), maker)")
    assert "x k_orient 0.5 across the layers (E1 research: Frame strength for printed machines, typical, assumed)" \
        in text
    assert "x k_infill 1 (definition, typical)" in text and "x k_temp 1 (" in text and "assumed" in text
    assert text.endswith("/ SF 4 (E1 research: Frame strength for printed machines, typical, design choice)")


def test_a_metals_allowable_is_its_yield_over_the_safety_factor():
    text = d.allowable(d.material("steel"), True, "sustained").text()
    assert text == ("62.5MPa: yield 250MPa (Engineering ToolBox, typical, assumed) / SF 4 (E1 research: Frame "
                    "strength for printed machines, typical, design choice)")
    assert "layers" not in text and "infill" not in text


def test_the_help_labels_each_metals_values_by_their_kind():
    """Batch 4 (B3 minor): the metals line opened "assumed:" over EN AW-6063 too, a maker's value."""
    from aicad.help.pages import materials_text

    line = next(x for x in materials_text().splitlines() if x.startswith("  metals on a path"))
    assert not line.startswith("  metals on a path (assumed:"), line
    assert "steel, stainless_316, aluminium_6061 and brass assumed: textbook values" in line, line
    assert "EN AW-6063 and the extrusions the maker's, Hydro's data sheet" in line, line
