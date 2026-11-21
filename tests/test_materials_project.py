"""Open core O4 T4 and the T1/T2 fix batch (spec §4.5): a project's own materials join the registry for its builds; a
value its property's readers need a source of is refused without one; `aicad.structure.data` reads the per-process
model a kit declares (no kit's model or property named in the core), and keeps one object per material from its very
first read."""
import subprocess
import sys

import pytest

from aicad import Box, Part, materials as registry, mm
from aicad.core.sources import Source
from aicad.kit import Kit, KitError, registered
from aicad.materials import Material, Model, Property, Value
from aicad.process import mechanical_of, project_materials
from aicad.profile import Profile, load_profile
from aicad.structure import data as d

SRC = Source("a test", "its figures", "typical")


def _part(name: str, kind: str = "none") -> Part:
    class Probe(Part):
        material = name
        process = kind

        def build(self):
            self.body = Box(10 * mm, 10 * mm, 10 * mm)

    return Probe()


def _profile(tmp_path, body: str) -> Profile:
    (tmp_path / "project.toml").write_text(body)
    return load_profile(tmp_path / "project.toml")


# --- 1. a value its readers cite the source of has one --------------------------------------------------------------


@pytest.mark.parametrize(("prop", "owner"), [("modulus", "core"), ("yield_strength", "core"), ("hdt", "fdm"),
                                             ("shrinkage_radial", "wood")])
def test_an_unsourced_value_of_a_sourced_property_is_refused_at_registration(prop, owner):
    """`Value(source=None)` of a property whose readers cite its source (`Property.sourced`: `mechanical_of`'s
    `sourced()` raised `CardError` at check time) is refused when the kit registers, naming the material, the property
    and its owner."""
    unit = registry.properties()[prop].unit
    kit = Kit(name="clay", module=__name__, summary="a test kit",
              materials=(Material("slip", "metal", values={"density": Value(1.8, "g/cm³"), prop: Value(10.0, unit)}),))
    with pytest.raises(KitError, match=rf"kit 'clay' \(.*\): slip's {prop} has no source: the {owner} property "
                                       rf"'{prop}' is read with its source"):
        with registered(kit):
            pass
    assert not registry.known("slip")


def test_every_value_of_a_sourced_property_has_a_source():
    """The core's and every built-in kit's: what registration asks of a kit, the core's own declarations keep too."""
    every = registry.properties()
    index = registry._index()
    bare = [registry.said(k) for k, v in index.values.items() if every[k[2]].sourced and v.source is None]
    assert not bare, bare
    assert {p for p, q in every.items() if q.sourced} >= {"modulus", "yield_strength", "shear_modulus", "hdt",
                                                          "expansion", "conductivity", "emissivity"}
    assert not every["density"].sourced and not every["bond_band"].sourced


# --- 2. one object from the first read on ----------------------------------------------------------------------------


def test_the_first_read_of_a_fresh_process_is_the_object_kept():
    """`material` reads the registry's generation after the kits load (the first read loads them), so the first call's
    object is the one the second gets."""
    code = ("from aicad.structure.data import material, metals, printed\n"
            "a = material('pla'); b = material('pla'); s = material('steel')\n"
            "print(a is b, s is material('steel'), printed()['pla'] is a, metals()['steel'] is s)")
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=300, check=True)
    assert out.stdout.split() == ["True"] * 4


# --- 3. the core reads the per-process model a kit declares -----------------------------------------------------------


class Cured:
    """A test kit's per-process object (as the fdm kit's `Printed`)."""

    def __init__(self, name, values):
        self.name, self.values = name, values


def cured(name: str, values: dict) -> Cured:
    return Cured(name, values)


def test_a_kits_per_process_model_is_built_by_its_own_builder():
    """A kit's model with a `build` makes a material's object from its values under a process: the core names
    neither the model nor its properties (the fdm kit's `printed` is one such)."""
    kit = Kit(name="resin", module=__name__, summary="a test kit",
              properties=(Property("cure_ratio", "1", "a cured share", "resin", sourced=True),),
              models=(Model("cured", ("modulus", "cure_ratio"), optional=("hdt",),
                            build=f"{__name__}:cured"),),
              materials=(Material("resin_body", "plastic", values={"density": Value(1.1, "g/cm³")},
                                  process_values={("cnc", "modulus"): Value(2000.0, "MPa", SRC),
                                                  ("cnc", "cure_ratio"): Value(0.9, "1", SRC)}),))
    with registered(kit):
        got = d.material("resin_body")
        assert isinstance(got, Cured) and set(got.values) == {"modulus", "cure_ratio"}
        assert got.values["modulus"].number == 2000.0 and d.material("resin_body", "fdm") is got
        assert "resin_body" not in d.printed() and isinstance(d.material("pla"), d.Printed)
        assert d.per_process("resin_body") == (registry.models()["cured"], "cnc")


def test_a_per_process_modulus_with_no_model_to_build_it_is_no_printed(monkeypatch):
    """With no per-process model registered (the fdm kit's gone), a kit's per-process modulus reads as no data, and
    nothing names fdm's `printed` model (it raised "no material model 'printed'")."""
    kit = Kit(name="resin", module=__name__, summary="a test kit",
              materials=(Material("resin_body", "plastic", values={"density": Value(1.1, "g/cm³")},
                                  process_values={("cnc", "modulus"): Value(2000.0, "MPa", SRC)}),))
    with registered(kit):
        everything = registry.models()
        monkeypatch.setattr(registry, "models", lambda: {n: m for n, m in everything.items() if m.build is None})
        registry.changed()
        try:
            assert d.material("resin_body") is None and d.material("pla") is None and d.printed() == {}
            assert isinstance(d.material("steel"), d.Metal)
            assert mechanical_of(_part("resin_body", "cnc"), Profile()) == ("resin_body", None)
        finally:
            monkeypatch.undo()
            registry.changed()  # what was built without the model is dropped
    assert isinstance(d.material("pla"), d.Printed)


# --- T4: a project's own materials ------------------------------------------------------------------------------------


def test_a_projects_values_join_the_registry_for_its_builds(tmp_path):
    """`[materials.<name>]` takes any declared property and `extends`: `mechanical_of` and `model()` read the project's
    values laid over the registry, each sourced to its project.toml line."""
    profile = _profile(tmp_path, '[materials.steel]\nmodulus = 210000\n\n[materials.my_alloy]\nextends = "steel"\n'
                                 'yield_strength = "300 MPa"\n\n[materials.tough_pla]\nextends = "pla"\n'
                                 'density = "1.3g/cm3"\n')
    project = project_materials(profile)
    name, steel = mechanical_of(_part("steel"), profile)
    assert (name, steel.e.value, steel.yield_.value) == ("steel", 210000, 250)
    assert str(steel.e.source) == "project.toml, [materials.steel] modulus"
    _, alloy = mechanical_of(_part("my_alloy"), profile)
    assert isinstance(alloy, d.Metal) and (alloy.e.value, alloy.yield_.value) == (210000, 300)
    _, tough = mechanical_of(_part("tough_pla", "fdm"), profile)
    assert isinstance(tough, d.Printed) and tough.e is d.material("pla").e  # pla's coupons, through `extends`
    assert registry.model("my_alloy", "strength", project=project)["yield_strength"].number == 300
    assert registry.owner("steel", project=project) == "core"  # a built-in keeps its owner and family
    assert registry.material("steel", project).family == "metal"
    assert registry.owner("my_alloy", project=project) == "project"
    assert mechanical_of(_part("steel"), Profile())[1].e.value == 200000  # the registry itself is unchanged
    assert registry.value("steel", "modulus").number == 200000


def test_a_models_refusal_names_what_is_missing_and_the_lines(tmp_path):
    """`model()` names every property the material lacks and the project.toml line of each, in its unit; the project's
    own value completes it."""
    profile = _profile(tmp_path, '[materials.cork]\ndensity = "0.24g/cm3"\n')
    kit = Kit(name="frames", module=__name__, summary="a test kit", models=(Model("frame", ("modulus",
                                                                                           "yield_strength")),))
    with registered(kit):
        with pytest.raises(registry.MaterialError, match=r"cork has no modulus, yield_strength, which the frame model "
                                                         r"needs: give them in project.toml as \[materials.cork\] "
                                                         r"modulus = 200000; yield_strength = 250 \(each in its unit: "
                                                         r"modulus MPa, yield_strength MPa\)"):
            registry.model("cork", "frame", project=project_materials(profile))
    with pytest.raises(registry.MaterialError, match=r"cork has no modulus, which the elastic model needs: give them "
                                                     r"in project.toml as \[materials.cork\] modulus = 200000 \(each "
                                                     r"in its unit: modulus MPa\)"):
        registry.model("cork", "elastic", project=project_materials(profile))
    given = _profile(tmp_path, '[materials.cork]\ndensity = "0.24g/cm3"\nmodulus = 30\n')
    assert registry.model("cork", "elastic", project=project_materials(given))["modulus"].number == 30


@pytest.mark.parametrize(("body", "path", "says"), [
    ('[materials.cork]\ndensity = "0.24g/cm3"\nstiffness = 5\n', "materials.cork.stiffness",
     "unknown key (keys: extends, then the declared properties: density, modulus, "),
    ('[materials.cork]\nmodulus = 5\n', "materials.cork", "missing density"),
    ('[materials.cork]\nextends = "balsa"\n', "materials.cork.extends", "unknown material 'balsa'"),
    ('[materials.cork]\nextends = 3\n', "materials.cork.extends", "expected a material's name"),
    ('[materials.cork]\nextends = "bark"\n\n[materials.bark]\nextends = "cork"\n', "materials.cork.extends",
     "extends itself: cork -> bark -> cork"),
    ('[materials.cork]\ndensity = "0.24g/cm3"\nmodulus = "5 GPa"\n', "materials.cork.modulus",
     "expected its elastic (Young's) modulus E, in MPa: a number like 200000 or \"200000 MPa\", got '5 GPa'"),
    ('[materials.cork]\ndensity = "0.24g/cm3"\nmodulus = true\n', "materials.cork.modulus", "expected its elastic"),
])
def test_a_bad_project_material_is_refused_by_line(tmp_path, body, path, says):
    from aicad.settings import ProfileError

    with pytest.raises(ProfileError) as err:
        _profile(tmp_path, body)
    assert err.value.path == path and err.value.message.startswith(says), err.value.message


def test_a_project_material_takes_its_density_through_extends(tmp_path):
    from aicad.process import material_density

    profile = _profile(tmp_path, '[materials.cork]\nextends = "steel"\n')
    assert material_density("cork", profile).value == 7.85 and registry.density("cork") is None
