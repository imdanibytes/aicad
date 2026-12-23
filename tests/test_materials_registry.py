"""Open core O4 T1-T2 (spec §4.5, plan: the materials
registry, `aicad.materials`, and `mechanical_of` built from it.

Values unchanged: `tests/fixtures/materials_o4.json.gz` was recorded before the registry (e474897), from
`aicad.process.MATERIALS` and `aicad.structure.data.PRINTED`/`METAL`: every material's name and density, and its
`mechanical_of` with every field and every field's source. Each is compared field by field, under every process."""
import gzip
import json
from dataclasses import fields, is_dataclass
from pathlib import Path

import pytest

from aicad import materials as registry
from aicad.core.part import Part
from aicad.core.sources import Factor, Source
from aicad.core.units import Quantity
from aicad.kit import Kit, KitError, registered
from aicad.materials import Material, MaterialError, Model, Property, Value, Values, dense
from aicad.process import material_density, material_names, mechanical_of, processes
from aicad.profile import Profile
from aicad.structure import data as d

FIXTURE = Path(__file__).parent / "fixtures" / "materials_o4.json.gz"
SPECIAL = ("extrusion_custom_item_8_4040", "nothing_here")  # read by `aicad.structure.data.material` alone


def _recorded() -> dict:
    with gzip.open(FIXTURE, "rt", encoding="utf-8") as f:
        return json.load(f)


def _enc(v):
    """A value as the fixture records it: a source by its fields, a quantity by its value, dimension and type (and a
    `Sourced`'s source, tolerance and typical flag), a dataclass by its fields."""
    if v is None or isinstance(v, (str, int, float, bool)):
        return v
    if isinstance(v, tuple):
        return [_enc(x) for x in v]
    if isinstance(v, Source):
        return {"source": [v.title, v.where, v.kind, v.url, v.note]}
    if isinstance(v, Factor):
        return {"factor": v.value, "source": _enc(v.source)}
    if isinstance(v, Quantity):
        out = {"q": v.value, "dim": v.dim, "type": type(v).__name__}
        for k in ("source", "tolerance", "typical"):
            if hasattr(v, k):
                out[k] = _enc(getattr(v, k))
        return out
    if is_dataclass(v):
        return {"type": type(v).__name__, **{f.name: _enc(getattr(v, f.name)) for f in fields(v)}}
    raise TypeError(type(v))


def _of_then(data, recorded) -> dict | None:
    """`data` in the fields the recording has: `k_temp` and a metal's `limit` came after it."""
    got = _enc(data)
    return got if got is None or recorded is None else {k: got[k] for k in recorded}


def _probe(name: str, kind: str) -> Part:
    class Probe(Part):
        material = name
        process = kind

        def build(self):
            pass

    return Probe()


def test_every_material_and_its_density_is_unchanged():
    recorded, profile = _recorded(), Profile()
    # declared after the recording: the engine's mech rows, the built-in cast aluminium (the grown bodies probe) and
    # the standard servos' effective densities (W9, #31), FDM's TPU (a 0.1.0 tester's), the resins
    added = {"alsn20", "cupb24sn4", "snsb8cu4", "htd_belt", "aluminium_a356", "servo_ds3218", "servo_ds3225",
             "servo_ds3235", "tpu", "eva_foam", "pe_foam", "pu_foam", "resin_standard", "resin_tough",
             "hdpe", "ldpe", "uhmw", "pp", "polycarbonate", "pmma", "pom", "pvc", "ptfe", "peek"}  # and one name a plastic
    assert [n for n in material_names(profile) if n not in added] == recorded["names"]
    assert added <= set(material_names(profile)) and not added & set(recorded["names"])
    for name, want in recorded["density"].items():
        got = material_density(name, profile)
        assert (None if got is None else [got.value, got.dim]) == want, name


def test_every_mechanical_of_is_unchanged_field_by_field_under_every_process():
    recorded, profile = _recorded(), Profile()
    for name, want in recorded["mech"].items():
        if name in SPECIAL:
            assert [name, _of_then(d.material(name), want[1])] == want, name
            continue
        for kind in processes():
            title, data = mechanical_of(_probe(name, kind), profile)
            assert [title, _of_then(data, want[1])] == want, (name, kind)


def test_the_printed_and_the_metals_keep_their_order_and_objects():
    assert list(d.printed()) == ["pla", "petg", "abs", "asa", "pa", "pa_wet"]
    assert list(d.metals()) == ["steel_s355", "steel_4130", "grey_iron", "aluminium_a356", "steel", "stainless_316",
                                "aluminium_6061", "brass", "carbide", "aluminium_6063"]
    assert d.material("petg") is d.material("petg") is d.printed()["petg"]
    assert d.material("extrusion_hfs5_2020").e is d.material("aluminium_6063").e  # through `extends`
    assert d.material("pla").k_across is d.material("petg").k_across  # one value, one object


def test_lookups_read_the_process_then_the_material_then_what_it_extends():
    assert registry.value("pla", "modulus") is None  # a printed coupon's E is per (material, process)
    assert registry.value("pla", "modulus", "fdm").number == 2300
    assert registry.value("pla", "density", "fdm").number == 1.24  # no per-process density: the material's own
    assert registry.processes_of("pla", "modulus") == ("fdm",)
    e = registry.value("extrusion_hfs5_2040", "modulus")
    assert e is registry.value("aluminium_6063", "modulus") and e.number == 69000
    assert registry.value("extrusion_hfs5_2040", "density").number == 1.507  # its own, not 6063's
    assert registry.density("oak") == 0.75 and registry.density("nothing") is None and registry.density(3) is None
    assert registry.value("pla", "bond_band", "fdm").band == (0.33, 0.55)


def test_a_model_names_what_a_material_lacks_and_the_lines_that_add_it():
    got = registry.model("steel", "elastic")
    assert got["modulus"].number == 200000
    with pytest.raises(MaterialError, match=r"oak has no modulus, which the elastic model needs: give them in "
                                            r"project.toml as \[materials.oak\] modulus = "):
        registry.model("oak", "elastic")
    with pytest.raises(MaterialError, match="pla has no modulus, across_modulus_ratio"):
        registry.model("pla", "printed")
    assert registry.model("pla", "printed", "fdm")["hdt"].number == 55.0
    with pytest.raises(MaterialError, match="unknown material 'nothing'"):
        registry.model("nothing", "elastic")
    with pytest.raises(MaterialError, match="no material model 'colour'"):
        registry.missing("pla", "colour")


@pytest.mark.parametrize(("name", "owner", "family"), [
    ("pla", "core", "plastic"), ("steel", "core", "metal"), ("carbide", "core", "metal"), ("fr4", "core", "laminate"),
    ("rubber", "core", "elastomer"), ("tpu", "core", "elastomer"), ("eva_foam", "core", "foam"), ("pe_foam", "core", "foam"),
    ("pu_foam", "core", "foam"), ("aluminium_6063", "core", "metal"),
    ("pcb_assembly", "core", "pseudo"),  # the kits' own pseudo materials are theirs (open core O5)
    ("stepper_motor", "mech", "pseudo"), ("spindle_kress_800", "cnc", "pseudo"), ("extrusion_hfs5_2020", "cnc", "pseudo"),
    ("oak", "wood", "wood"), ("white_pine", "wood", "wood"),
    ("c24", "framing", "timber"), ("plywood", "framing", "board"), ("mdf", "framing", "board"),
    ("nbr", "mould", "elastomer"), ("tread_compound", "mould", "elastomer"),
    ("carbon_epoxy", "composite", "composite"), ("polyester", "composite", "fibre"),
    ("polyester_canvas", "sewn", "textile"),
])
def test_each_material_has_its_owner_and_family(name, owner, family):
    assert registry.owner(name) == owner and registry.material(name).family == family


def test_each_value_has_its_owner():
    assert registry.owner("pla", "density") == "core" and registry.owner("steel", "modulus") == "core"
    assert registry.owner("pla", "modulus", "fdm") == "fdm" and registry.owner("pla", "modulus") is None
    assert registry.properties()["hdt"].owner == "fdm" and registry.properties()["modulus"].owner == "core"
    assert registry.properties()["expansion"].owner == "core" and registry.properties()["conductivity"].owner == "core"
    assert registry.owner("steel", "expansion") == "growth" and registry.owner("steel", "conductivity") == "thermal"


# --- a kit's materials, and ownership --------------------------------------------------------------------------


def _kit(name="clay", **section) -> Kit:
    return Kit(name=name, module=__name__, summary="a test kit's materials", **section)


def test_a_kit_adds_its_materials_properties_and_values_and_takes_them_away_again():
    shrink = Property("firing_shrink", "%", "how much it shrinks fired", "clay")
    kit = _kit(properties=(shrink,), models=(Model("fired", ("firing_shrink", "density")),),
               materials=(Material("stoneware", "ceramic", values={"density": Value(2.3, "g/cm³"),
                                                                    "firing_shrink": Value(12.0, "%")}),),
               material_values=(Values("pla", {"firing_shrink": Value(0.0, "%")}),))
    with registered(kit):
        assert registry.density("stoneware") == 2.3 and registry.owner("stoneware") == "clay"
        assert registry.model("stoneware", "fired")["firing_shrink"].number == 12.0
        assert registry.owner("pla", "firing_shrink") == "clay"
        assert material_density("stoneware", Profile()).value == 2.3
    assert registry.material("stoneware") is None and "firing_shrink" not in registry.properties()
    assert registry.value("pla", "firing_shrink") is None


@pytest.mark.parametrize(("section", "says"), [
    (dict(materials=(dense("pla", "plastic", 1.0),)), "its material 'pla' is the core's"),
    (dict(properties=(Property("density", "g/cm³", "mass", "clay"),)),
     "its material property 'density' is the core's"),
    (dict(material_values=(Values("steel", {"density": Value(7.0, "g/cm³")}),)),
     "its material value \"steel's density\" is the core's"),
    (dict(material_values=(Values("pla", process_values={("fdm", "modulus"): Value(1.0, "MPa")}),)),
     "its material value \"pla's modulus under fdm\" is the fdm kit's"),
    (dict(materials=(dense("oak", "wood", 0.7),)), "its material 'oak' is the wood kit's"),
    (dict(models=(Model("elastic", ("modulus",)),)), "its material model 'elastic' is the core's"),
])
def test_a_name_has_one_owner(section, says):
    with pytest.raises(KitError, match=says.replace("(", r"\(")):
        with registered(_kit(**section)):
            pass


@pytest.mark.parametrize(("section", "says"), [
    (dict(properties=(Property("glaze", "1", "its glaze", "other"),)), "says its owner is 'other'"),
    (dict(materials=(Material("slip", ""),)), "has no family"),
    (dict(materials=(Material("slip", "ceramic", values={"density": 2.0}),)), "slip's density is an aicad.materials"),
    (dict(materials=(dense("slip", "ceramic", 1.8), dense("slip", "ceramic", 1.9))), "'slip' is declared twice"),
    (dict(material_values=(Values("pla", {"density": Value(None, "g/cm³")}),)), "neither a number nor a band"),
    (dict(materials=("slip",)), "materials is a tuple of aicad.materials.Material"),
])
def test_a_malformed_declaration_is_refused(section, says):
    with pytest.raises(KitError, match=says):
        _kit(**section)


@pytest.mark.parametrize(("section", "says"), [
    (dict(materials=(dense("slip", "ceramic", 1.8, extends="porcelain"),)), "extends 'porcelain', which no kit"),
    (dict(material_values=(Values("porcelain", {"density": Value(2.4, "g/cm³")}),)), "the material 'porcelain'"),
    (dict(materials=(Material("slip", "ceramic", values={"glaze": Value(1.0, "1")}),)), "the property 'glaze'"),
    (dict(materials=(Material("slip", "ceramic", values={"density": Value(1.8, "kg/m³")}),)),
     "is in 'kg/m³', not its property's unit, 'g/cm³'"),
    (dict(materials=(Material("slip", "ceramic", process_values={("kiln", "density"): Value(1.8, "g/cm³")}),)),
     "'kiln' is no registered process"),
    (dict(models=(Model("fired", ("glaze",)),)), "needs the property 'glaze'"),
])
def test_a_name_no_one_declares_is_refused(section, says):
    with pytest.raises(KitError, match=says):
        with registered(_kit(**section)):
            pass
