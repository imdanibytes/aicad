"""Open core O4 T4 and the T1/T2 fix batch (spec §4.5): a project's own materials join the registry for its builds; a
value its property's readers need a source of is refused without one; `aicad.strength.data` reads the per-process
model a kit declares (no kit's model or property named in the core), and keeps one object per material from its very
first read."""
import subprocess
import sys

import pytest

from aicad import Box, Part, cm, g, materials as registry, mm
from aicad.core.sources import Source
from aicad.kit import Kit, KitError, registered
from aicad.materials import Material, Model, Property, Value
from aicad.process import material_density, mechanical_of, project_materials
from aicad.profile import Profile, load_profile
from aicad.settings import ProfileError
from aicad.strength import data as d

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
    code = ("from aicad.strength.data import material, metals, printed\n"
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
    kit = Kit(name="cure", module=__name__, summary="a test kit",
              properties=(Property("cure_ratio", "1", "a cured share", "cure", sourced=True),),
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
    kit = Kit(name="cure", module=__name__, summary="a test kit",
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


# --- the review's fixes: a project's value wins, and every kit's reader sees it -----------------------------------


def test_a_projects_own_value_wins_over_a_kits_per_process_value(tmp_path):
    """`[materials.pla] modulus = 1000` stands for PLA whatever the process (the fdm kit's coupons' 2300 under fdm),
    and for a material extending it; the coupons' other figures stay; a number given for the bond band records no
    band."""
    profile = _profile(tmp_path, '[materials.pla]\nmodulus = 1000\nbond_band = 0.4\n\n[materials.my_pla]\n'
                                 'extends = "pla"\n')
    for name, kind in (("pla", "fdm"), ("pla", "cnc"), ("pla", "none"), ("my_pla", "fdm"), ("my_pla", "cnc")):
        _, got = mechanical_of(_part(name, kind), profile)
        assert isinstance(got, d.Printed) and got.e.value == 1000, (name, kind)
        assert str(got.e.source) == "project.toml, [materials.pla] modulus"
        assert got.s_xy.value == 51 and got.bond == (), (name, kind)
    assert mechanical_of(_part("pla", "fdm"), Profile())[1].e.value == 2300
    project = project_materials(profile)
    assert registry.where("my_pla", "modulus", "fdm", project) == ("pla", None, "modulus")
    assert registry.where("my_pla", "ultimate_strength", "fdm", project) == ("pla", "fdm", "ultimate_strength")


def test_a_metals_yield_may_be_given_with_its_ends(tmp_path):
    profile = _profile(tmp_path, '[materials.tested]\nextends = "steel"\nyield_strength = [290, "300 MPa", 330]\n\n'
                                 '[materials.plain]\nextends = "steel"\nyield_strength = 300\n')
    project = project_materials(profile)
    found = registry.value("tested", "yield_strength", project=project)
    assert (found.number, found.band) == (300, (290, 330))
    low, high, source = d.yield_varies("tested", project)
    assert (low, high) == pytest.approx((290 / 300, 1.1)) and "project.toml" in str(source)
    assert d.yield_varies("tested", project, typical=True)[:2] == pytest.approx((290 / 310, 330 / 310))
    assert d.yield_varies("plain", project) == (pytest.approx(0.86), pytest.approx(1.14), d.VARIES_SOURCE)  # its own figure: not steel's range about it
    assert d.yield_varies("pla") is None


@pytest.mark.parametrize("line", ["yield_strength = [300, 290, 330]", "yield_strength = [290, 330]", "modulus = [1, 2, 3]"])
def test_ends_that_are_no_range_are_refused(tmp_path, line):
    with pytest.raises(ProfileError, match="expected"):
        _profile(tmp_path, f'[materials.tested]\nextends = "steel"\n{line}\n')


def test_every_metals_yield_lies_between_its_ends():
    for name in d.metals():
        low, high, _ = d.yield_varies(name)
        assert low <= 1 < high, name


def test_the_kits_readers_see_the_projects_values(tmp_path):
    """The wood kit's movement, the growth kit's along-the-grain expansion, the thermal kit's emissivity, the framing
    kit's characteristic values, `material_property` and `stands`' metal read the project's own values and what a
    project material extends."""
    from aicad.analysis.kits import material_property
    from aicad.kits.framing import framing_rules
    from aicad.kits.growth.growth_data import figures
    from aicad.kits.thermal.thermal_data import thermal_material
    from aicad.kits.wood import wood_rules
    from aicad.process import active_project
    from aicad.profile import using

    profile = _profile(tmp_path, '[materials.oak]\nshrinkage_radial = 0.009\nexpansion_along = 5e-6\n\n'
                                 '[materials.my_oak]\nextends = "oak"\n\n[materials.steel]\nemissivity = 0.5\n'
                                 'yield_strength = 300\n\n[materials.myal]\nextends = "aluminium_6061"\n\n'
                                 '[materials.c24]\nfv_k = 4.5\nrho_k = 400\n\n[materials.osb3]\nrho_k = 600\n')
    project = project_materials(profile)
    oak, mine = wood_rules.species("oak", project), wood_rules.species("my_oak", project)
    assert oak.radial == mine.radial == 0.009 and oak.tangential == wood_rules.species("oak", ()).tangential
    assert wood_rules.species("oak", ()).radial != 0.009
    assert figures("oak", project)[1].number == 5e-6 and figures("my_oak", project)[1].number == 5e-6
    assert figures("myal", project)[0] is registry.value("aluminium_6061", "expansion")
    assert thermal_material("steel", project).emissivity.nominal == 0.5
    assert thermal_material("myal", project).conductivity == thermal_material("aluminium_6061").conductivity
    al = material_property("expansion", "myal", profile)
    assert al is not None and al[0] == registry.value("aluminium_6061", "expansion").number and al[2] is False
    assert framing_rules.fv_k("C24") != 4.5  # outside a build: the registry's
    with using(profile):
        assert wood_rules.species("oak").radial == 0.009  # the running build's project
        assert (framing_rules.fv_k("C24"), framing_rules.rho_k("C24"), framing_rules.sheet_rho_k("osb")) == \
            (4.5, 400, 600)
        steel = d.material("steel", project=active_project())  # what stands_ok reads its tubes' metal as
        assert steel.yield_.value == 300


def test_a_project_value_through_extends_is_the_projects(tmp_path):
    from aicad.analysis.kits import material_property

    profile = _profile(tmp_path, '[materials.base]\ndensity = "2g/cm3"\nexpansion = 2e-5\n\n[materials.child]\n'
                                 'extends = "base"\n')
    assert material_property("expansion", "child", profile) == (2e-5, "project.toml [materials.base] expansion", True)


def test_an_extends_cycle_through_built_ins_is_refused(tmp_path):
    from aicad.settings import ProfileError

    with pytest.raises(ProfileError) as err:
        _profile(tmp_path, '[materials.aluminium_6063]\nextends = "extrusion_hfs5_2040"\n')
    assert err.value.path == "materials.aluminium_6063.extends"
    assert err.value.message == "extends itself: aluminium_6063 -> extrusion_hfs5_2040 -> aluminium_6063"


def test_the_caches_keep_a_bounded_number_of_projects():
    """`processes_of`'s answers and `structure.data`'s objects are kept per project layer, as many as the layers."""
    for n in range(registry.LAYERS + 6):
        project = (Material(f"m{n}", "project", extends="pla"),)
        assert isinstance(d.material(f"m{n}", project=project), d.Printed)
        assert len(registry._STATE["kinds"]) <= registry.LAYERS and len(registry._STATE["layers"]) <= registry.LAYERS
        assert len(d._BUILT["objects"]) <= registry.LAYERS


def test_a_material_of_the_project_s_one_takes_its_density(tmp_path):
    """#102: a kit's material that extends `pla` read the kit's density where the project gives pla its own."""
    with registered(Kit(name="b102", module="b102_mod", materials=(Material("pla_variant", "polymer", extends="pla"),))):
        toml = tmp_path / "project.toml"
        toml.write_text('[materials.pla]\ndensity = "2.50g/cm3"\n', encoding="utf-8")
        profile = load_profile(toml)
        assert material_density("pla_variant", profile) == material_density("pla", profile) == 2.5 * g / cm**3


def test_a_materials_family_is_its_own_or_the_one_it_extends(tmp_path):
    project = project_materials(_profile(tmp_path, '[materials.my_alloy]\nextends = "steel"\n'))
    assert registry.family("oak") == "wood" and registry.family("nothing") is None
    assert registry.family("my_alloy") is None and registry.family("my_alloy", project) == "metal"
