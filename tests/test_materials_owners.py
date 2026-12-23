"""Open core O4 T3 (spec §4.5, plan: the other
material data moved into the registry's owners, values unchanged.

`tests/fixtures/materials_o4_t3.json.gz` was recorded at b854c95, before the move, from the tables each reader read
then: the growth kit's expansion (`growth_data.figures`, a name-pattern table), the thermal kit's conductivity and
emissivity (`thermal_data.thermal_material`, another), the wood kit's species movement (`wood_rules.SPECIES`), the
framing kit's characteristic densities and shear strengths (`RHO_K`, `RHO_K_OSB`, `RHO_K_PLYWOOD`, `FV_K`) and the
extension springs' wire densities (`WIRE_DENSITY`): for every registered material, and for names the registry does not
have (a project's own), which read as the family their name says, as before. Each reader's answer now is compared with
it, every figure with its band and its source."""
import gzip
import json
from pathlib import Path

import pytest

from aicad import materials as registry
from aicad.analysis.kits import material_property
from aicad.kits.framing import framing_rules
from aicad.kits.growth.growth_data import figures
from aicad.kits.mech.spring import WIRES
from aicad.kits.thermal.thermal_data import thermal_material
from aicad.kits.wood import wood_rules

FIXTURE = Path(__file__).parent / "fixtures" / "materials_o4_t3.json.gz"


def _recorded() -> dict:
    with gzip.open(FIXTURE, "rt", encoding="utf-8") as f:
        return json.load(f)


RECORDED = _recorded()
NAMES = sorted(RECORDED["expansion"])


def _name(key: str):
    return None if key == "None" else key


def _figure(f) -> list | None:
    """A figure as the fixture records it: nominal, low, high, its source's words, kind, url and note."""
    if f is None:
        return None
    if isinstance(f, registry.Value):
        low, high = f.band if f.band is not None else (f.number, f.number)
        nominal = f.number
    else:  # a ThermalFigure
        nominal, low, high = f.nominal, f.low, f.high
    return [nominal, low, high, str(f.source), f.source.kind, f.source.url, f.source.note]


# materials declared after the recording: the mech kit's bearing linings and its HTD belt (the engine), and the built-in
# cast aluminium (the grown bodies after-probe), and the standard servos' effective densities (W9, #31)
ADDED = {"alsn20", "cupb24sn4", "snsb8cu4", "htd_belt", "aluminium_a356", "servo_ds3218", "servo_ds3225",
         "servo_ds3235", "eva_foam", "pe_foam", "pu_foam", "resin_standard", "resin_tough",
         "hdpe", "ldpe", "uhmw", "pmma", "pvc", "ptfe", "peek"}
REGISTERED = {"polycarbonate", "pom", "pp"}  # recorded as names no kit had; the core's materials since, with a conductivity


def test_every_name_was_recorded_and_every_registered_material_is_among_them():
    assert set(registry.names()) <= set(NAMES) | ADDED
    assert not ADDED & set(NAMES)
    assert {"pc", "birch_plywood", "steel_c45", "extrusion_foo", "x_compound", "None"} <= set(NAMES)


@pytest.mark.parametrize("key", NAMES)
def test_expansion_is_unchanged(key):
    across, along = figures(_name(key))
    assert [_figure(across), _figure(along)] == RECORDED["expansion"][key]


@pytest.mark.parametrize("key", [n for n in NAMES if n not in REGISTERED])
def test_conductivity_and_emissivity_are_unchanged(key):
    m = thermal_material(_name(key))
    assert [m.name, _figure(m.conductivity), _figure(m.emissivity)] == RECORDED["thermal"][key]


@pytest.mark.parametrize("key", [n for n in NAMES if registry.known(n) and n not in REGISTERED])
def test_a_registered_materials_property_reads_its_registry_value(key):
    """`[materials.<name>] expansion` and `conductivity`'s default for a built-in: the old tables' (the figure, and
    the source words they gave)."""
    for prop, recorded, words in (("expansion", RECORDED["expansion_of"][key], str),
                                  ("conductivity", RECORDED["conductivity_of"][key], None)):
        got = material_property(prop, key)
        if recorded is None:
            assert got is None, (prop, key)
        else:
            assert got[0] == recorded[0] and not got[2], (prop, key)
            if words is str:
                assert got[1] == recorded[1], (prop, key)


@pytest.mark.parametrize("key", NAMES)
def test_species_movement_is_unchanged(key):
    sp = wood_rules.species(_name(key))
    assert (None if sp is None else [sp.title, sp.radial, sp.tangential, sp.stable]) == RECORDED["species"][key]


def test_the_species_with_movement_are_the_same():
    names = wood_rules.species_names()
    assert sorted(n for n in names if not wood_rules.species(n).stable) == RECORDED["species_unstable"]
    assert {k for k, v in RECORDED["species"].items() if v is not None} == set(names)


def test_framing_characteristic_values_are_unchanged():
    assert {g: framing_rules.rho_k(g or None) for g in RECORDED["rho_k"]} == RECORDED["rho_k"]
    assert {k: framing_rules.sheet_rho_k(k) for k in RECORDED["rho_k_sheet"]} == RECORDED["rho_k_sheet"]
    assert {g: framing_rules.fv_k(g or None) for g in RECORDED["fv_k"]} == RECORDED["fv_k"]
    assert sorted(m.upper() for m, kind in registry.given("fv_k") if kind is None) == RECORDED["fv_k_listed"]


def test_spring_wire_densities_are_their_materials():
    assert {w: registry.density(WIRES[w][4]) for w in RECORDED["wire_density"]} == RECORDED["wire_density"]


def test_the_moved_values_have_their_owners():
    assert registry.owner("pla", "expansion") == "growth" and registry.owner("oak", "expansion_along") == "growth"
    assert registry.owner("brass", "conductivity") == "thermal"
    assert registry.owner("extrusion_hfs5_2020", "emissivity") == "thermal"
    assert registry.owner("oak", "shrinkage_tangential") == "wood" and registry.owner("mdf", "shrinkage_radial") == \
        "framing"
    assert registry.owner("c16", "rho_k") == "framing"
    assert registry.properties()["emissivity"].owner == "thermal"
    assert registry.properties()["shrinkage_radial"].owner == "wood"
    # an extrusion's conductivity and expansion are EN AW-6063's (`extends`); its emissivity its own (sold anodised)
    assert registry.value("extrusion_hfs5_2040", "conductivity") is registry.value("aluminium_6063", "conductivity")
    assert registry.value("extrusion_hfs5_2040", "emissivity").number == 0.9


def test_the_thermal_and_expansion_models_read_the_moved_values():
    assert registry.model("aluminium_6061", "expansion")["expansion"].number == pytest.approx(23.1e-6)
    with pytest.raises(registry.MaterialError, match="carbon_epoxy has no specific_heat, which the thermal model needs"):
        registry.model("carbon_epoxy", "thermal")
