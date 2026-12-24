"""Manufacturing process and material, per part (`aicad.process`, spec §3.1,
§4.4): the `process` / `material` class attributes, their inheritance down
the tree and the project defaults, the lints each process gets, `mass()`
per material, what the tree and `inspect` show, and the build cache."""
import json
from pathlib import Path

import pytest

from aicad import Box, Part, build, min_wall, mm
from aicad.cache import BuildCache
from aicad.core.units import Quantity
from aicad.kernel.measure_expr import measure
from aicad.materials import dense, density, names
from aicad.process import material_of, process_kinds, process_of, processes
from aicad.profile import Profile, load_profile
from aicad.project import build_file
from tests.helpers import without_deprecated

HERE = __file__


def line_containing(marker: str) -> int:
    """The line number of the one line holding `marker` in a comment."""
    (n,) = [i for i, line in enumerate(Path(HERE).read_text().splitlines(), 1) if line.endswith(f"# {marker}")]
    return n


def line_of(start: str) -> int:
    """The line number of the one line in this file starting with `start`."""
    (n,) = [i for i, line in enumerate(Path(HERE).read_text().splitlines(), 1) if line.startswith(start)]
    return n


# --- fixtures --------------------------------------------------------------------------------


class Slab(Part):
    """Thin, so an FDM slab gets `thin-wall`."""

    def build(self):
        self.body = Box(20 * mm, 20 * mm, 0.5 * mm)


class PrintedSlab(Slab):
    process = "fdm"
    material = "pla"


class MilledSlab(Slab):
    process = "cnc"
    material = "aluminium_6061"


class Frame(Part):
    """A cnc frame: its plain `Slab` child inherits cnc and aluminium."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.base = Box(40 * mm, 40 * mm, 10 * mm)
        self.slab = Slab()


class Rig(Part):
    """No process of its own: an fdm child, a cnc child, a cnc frame whose
    child inherits, and a plain child that falls back to the project."""

    def build(self):
        self.base = Box(10 * mm, 10 * mm, 10 * mm)
        self.printed = PrintedSlab()
        self.milled = MilledSlab()
        self.frame = Frame()
        self.plain = Slab()


def parts(result) -> dict:
    out = {}

    def walk(node):
        out[node.part.path] = node.part
        for child in node.children.values():
            walk(child)

    walk(result.built)
    return out


# --- resolution ------------------------------------------------------------------------------


def test_part_attributes_default_to_none():
    assert Part.process is None and Part.material is None


def test_process_resolves_own_then_ancestor_then_project():
    result = build(Rig(), Profile(process="sls"))
    p = parts(result)
    got = {path: (r.value, r.origin) for path, r in ((path, process_of(part, result.profile)) for path, part in p.items())}
    assert got == {
        "rig": ("sls", "project"),
        "rig.printed": ("fdm", "own"),
        "rig.milled": ("cnc", "own"),
        "rig.frame": ("cnc", "own"),
        "rig.frame.slab": ("cnc", "rig.frame"),
        "rig.plain": ("sls", "project"),
    }


@pytest.mark.parametrize("toml, kind", [
    (None, "none"),  # no project.toml
    ('[fdm]\nmin_wall = "0.8mm"\n', "fdm"),  # an [fdm] section and no process: fdm (Process.default_when_given)
    ('[cnc]\ncutter = "6mm"\n', "none"),  # a section whose process is not the default where given
    ('[project]\nprocess = "cnc"\n\n[fdm]\nmin_wall = "0.8mm"\n', "cnc"),
    ('[material]\ndensity = "1.1g/cm3"\n', "none"),
])
def test_the_project_default_process(tmp_path, toml, kind):
    if toml is not None:
        (tmp_path / "project.toml").write_text(toml)
    profile = load_profile(tmp_path / "project.toml")
    result = build(Rig(), profile)
    assert process_of(parts(result)["rig.plain"], profile).value == kind


def test_material_resolves_like_process_with_its_density():
    result = build(Rig(), Profile(material="petg"))
    p, profile = parts(result), result.profile
    got = {path: (r.value, r.origin, r.density) for path, r in ((k, material_of(v, profile)) for k, v in p.items())}
    assert got["rig.printed"] == ("pla", "own", Quantity(1.24, "density"))
    assert got["rig.frame.slab"] == ("aluminium_6061", "rig.frame", Quantity(2.70, "density"))
    assert got["rig.plain"] == ("petg", "project", Quantity(1.27, "density"))


def test_no_material_anywhere_is_the_anonymous_one():
    result = build(Slab(), Profile(density=Quantity(0.9, "density")))
    got = material_of(result.built.part, result.profile)
    assert (got.value, got.origin, got.density) == ("default", "project", Quantity(0.9, "density"))


def test_naming_the_default_material_is_the_anonymous_one():
    class Named(Slab):
        material = "default"

    result = build(Named(), Profile(density=Quantity(0.9, "density")))
    got = material_of(result.built.part, result.profile)
    assert result.ok
    assert (got.value, got.origin, got.density) == ("default", "own", Quantity(0.9, "density"))


def test_the_builtin_materials():
    assert set(names()) == {"hdpe", "ldpe", "uhmw", "pp", "polycarbonate", "pmma", "pom", "pvc", "ptfe", "peek",  # plastics
                              "pla", "petg", "abs", "asa", "pa", "pa_wet", "nylon", "pa12", "aluminium_6061", "steel",
                              "stainless_316", "grey_iron", "pine", "oak", "plywood", "brass", "fr4", "carbide", "stepper_motor", "rolling_bearing",
                              # the valve example: the O-rings' and the spring's
                              "nbr", "stainless_302",
                              # hardware spec §5: a DIN 7603 sealing ring's
                              "copper",
                              # the COPV's wound plies
                              "carbon_epoxy", "glass_epoxy",
                              # the resin kit's resins
                              "resin_standard", "resin_tough",
                              "gt2_belt", "rubber", "tpu", "eva_foam", "pe_foam", "pu_foam", "servo", "servo_mg90s", "servo_ds3218", "servo_ds3225",
                              "servo_ds3235", "pcb_assembly", "mdf", "hdf", "hardboard",
                              # R1 Task 4: the spindles' effective densities
                              "spindle_dc52_500w", "spindle_vfd65_1500w", "spindle_vfd80_2200w",
                              "spindle_makita_rt0701c", "spindle_dewalt_dwp611", "spindle_kress_800",
                                  # W3 Task 3: the 48V DC52 kit's own row
                                  "spindle_dc52_500w_48v",
                              # R1 Task 5: EN AW-6063 and the extrusions' effective densities
                              "aluminium_6063", "extrusion_hfs5_2020", "extrusion_hfs5_2040", "extrusion_hfs5_2080",
                              "extrusion_hfs5_4040", "extrusion_hfs6_3030", "extrusion_hfs6_3060",
                              # grown bodies: cast EN AC-42100 T6 (A356), sourced
                              "aluminium_a356",
                              # the tire example: the rubber compounds and the cords' fibres
                              "tread_compound", "sidewall_compound", "apex_compound", "liner_compound",
                              "skim_compound", "polyester", "pa66",
                              # the bicycle example: normalized 4130 chromoly tube
                              "steel_4130",
                              # the truss footbridge: S355 structural hollow section
                              "steel_s355",
                              # the crew capsule: Ti-6Al-4V tanks and liners, 2219 pressure shell
                              "titanium_6al4v", "aluminium_2219",
                              # the garden shed: C16 and C24 (their mean densities) and SPF
                              "c16", "c24", "spf",
                              # the table example: solid woods
                              "white_oak", "red_oak", "walnut", "cherry", "maple", "ash", "beech", "birch", "poplar",
                              "douglas_fir", "white_pine",
                              # the shed: its deck and roof sheathing
                              "osb3",
                              # plan rev 2 item 10: the chair's sewn canvas
                              "polyester_canvas",
                              # the engine: the plain bearings' linings and the HTD 8M cam belt's effective density
                              "alsn20", "cupb24sn4", "snsb8cu4", "htd_belt"}


def test_the_fibreboards_are_built_in():
    """Router probe: MDF (a spoilboard) and hardboard (a plotter's backing) were [materials.<name>] of the agent's
    own, assumed. Each is typical, from a maker's datasheet; a part of them weighs by it."""
    assert (density("mdf"), density("hdf"), density("hardboard")) == (0.75, 0.86, 0.95)

    class Spoilboard(Slab):
        material = "mdf"

    result = build(Spoilboard(), Profile())
    assert result.ok
    assert material_of(result.built.part, result.profile).density == Quantity(0.75, "density")


def test_a_project_material_overrides_a_builtin_one():
    profile = Profile(materials={"pla": dense("pla", "project", 1.3), "walnut": dense("walnut", "project", 0.65)})
    result = build(PrintedSlab(), profile)
    assert material_of(result.built.part, profile).density == Quantity(1.3, "density")

    class Walnut(Slab):
        material = "walnut"

    assert material_of(build(Walnut(), profile).built.part, profile).density == Quantity(0.65, "density")


# --- unknown kinds and names -----------------------------------------------------------------


class Lasered(Slab):
    process = "laser"


class Unobtainium(Slab):
    material = "unobtainium"


def test_an_unknown_process_stops_the_build_at_the_class_line():
    result = build(Lasered())
    [d] = result.diagnostics
    assert (d.level, d.code, d.path) == ("error", "unknown-process", "lasered")
    assert d.message == f"unknown process 'laser' (kinds: {process_kinds()})"  # the registry's (open core O6)
    assert d.source == f"{HERE}:{line_of('class Lasered(')}"
    assert not result.ok and result.built is None


def test_an_unknown_process_on_a_child_names_the_child():
    class Holder(Part):
        def build(self):
            self.base = Box(10 * mm, 10 * mm, 10 * mm)
            self.part = Lasered()

    [d] = without_deprecated(build(Holder()).diagnostics)
    assert (d.code, d.path) == ("unknown-process", "holder.part")


def test_an_unknown_material_stops_the_build_listing_the_known_ones():
    result = build(Unobtainium(), Profile(materials={"walnut": dense("walnut", "project", 0.65)}))
    [d] = result.diagnostics
    assert (d.code, d.path) == ("unknown-material", "unobtainium")
    assert d.source == f"{HERE}:{line_of('class Unobtainium(')}"
    # R1 Task 5: EN AW-6063 and the extrusions' materials join the list
    # the tire example: its compounds (apex_compound ...) too
    assert d.message.startswith("unknown material 'unobtainium' (materials: abs, alsn20, aluminium_2219, aluminium_6061, aluminium_6063, aluminium_a356, apex_compound, asa, ash, beech, birch, brass, c16, c24, carbide, carbon_epoxy, cherry, copper, cupb24sn4, default, douglas_fir, eva_foam, extrusion_hfs5_2020, extrusion_hfs5_2040, extrusion_hfs5_2080, extrusion_hfs5_4040, extrusion_hfs6_3030, extrusion_hfs6_3060, fr4, glass_epoxy, grey_iron, gt2_belt, hardboard, hdf, hdpe, htd_belt, ldpe, liner_compound, maple, mdf, nbr, nylon, oak, ")
    assert "walnut" in d.message and "[materials.<name>]" in d.message


def test_the_new_codes_stop_the_build():
    from aicad.diagnostics import STOPPING

    assert {"unknown-process", "unknown-material"} <= STOPPING


def test_process_is_not_a_param():
    assert "process" not in PrintedSlab._param_specs and "material" not in PrintedSlab._param_specs
    with pytest.raises(Exception):
        PrintedSlab(process="cnc")


# --- lints and checks ------------------------------------------------------------------------


def test_each_part_gets_its_own_process_lints():
    result = build(Rig())  # project default: none
    thin = {d.path for d in result.diagnostics if d.code == "thin-wall"}
    assert thin == {"rig.printed"}  # the same slab milled, inherited-cnc or plain gets none


def test_an_explicit_min_wall_check_still_fails_under_none():
    class Checked(Slab):
        def checks(self):
            yield min_wall()

    result = build(Checked())
    assert result.diagnostics == []  # no FDM lint: the process is none
    [c] = result.checks
    assert c.name == "min_wall" and c.status == "fail"
    assert not result.ok


# --- mass ------------------------------------------------------------------------------------


class Bench(Part):
    """An aluminium block and a pla block, side by side."""

    def build(self):
        self.base = Box(10 * mm, 10 * mm, 10 * mm)
        self.metal = Metal()
        self.plastic = Plastic()


class Metal(Part):
    material = "aluminium_6061"

    def build(self):
        self.body = Box(10 * mm, 10 * mm, 10 * mm)  # 1cm³


class Plastic(Part):
    material = "pla"

    def build(self):
        self.body = Box(20 * mm, 10 * mm, 10 * mm)  # 2cm³


def test_mass_of_a_mixed_assembly_sums_each_part_with_its_own_material():
    result = build(Bench(), Profile(density=Quantity(1.0, "density")))  # the base: 1cm³ of 1g/cm³
    mass = lambda path: measure(result, f"mass({path})")["value"]["value"]  # noqa: E731
    assert mass("bench.metal") == pytest.approx(2.70)
    assert mass("bench.plastic") == pytest.approx(2.48)
    assert mass("bench") == pytest.approx(1.0 + 2.70 + 2.48)
    assert mass("bench") == pytest.approx(sum(mass(p) for p in ("bench.metal", "bench.plastic")) + 1.0)


def test_a_bare_part_measure_shows_its_process_and_material():
    out = measure(build(Rig()), "rig.frame.slab")["value"]
    assert (out["process"], out["material"]) == ("cnc", "aluminium_6061")


# --- tree, inspect, to_dict ------------------------------------------------------------------


def test_the_tree_shows_each_parts_process_and_material_and_where_from():
    tree = build(Rig(), Profile(material="petg")).tree
    frame = next(c for c in tree["children"] if c["path"] == "rig.frame")
    slab = frame["children"][0]
    assert frame["process"] == {"value": "cnc", "inherited": False, "from": "own"}
    assert slab["process"] == {"value": "cnc", "inherited": True, "from": "rig.frame"}
    assert slab["material"] == {"value": "aluminium_6061", "inherited": True, "from": "rig.frame",
                                "density": {"value": 2.7, "unit": "g/cm3"}}
    assert tree["process"] == {"value": "none", "inherited": True, "from": "project"}
    assert tree["material"]["value"] == "petg"
    assert tree["material"]["value"] == "petg" and tree["material"]["from"] == "project"
    json.dumps(tree)


def test_to_dict_carries_the_project_defaults():
    out = build(Slab(), Profile(process="cnc", material="oak")).to_dict()
    assert out["profile"] == {"process": "cnc", "material": "oak"}


def test_inspect_text_shows_process_and_material():
    from aicad.replies import inspect_text

    tree = build(Rig()).tree
    lines = inspect_text({"kind": "part", "node": tree}, None)
    assert "  process none (project default)  material default 1.24g/cm³ (project default)" in lines
    assert ("      process cnc (inherited from rig.frame)  material aluminium_6061 2.7g/cm³ "
            "(inherited from rig.frame)") in lines


# --- the build cache -------------------------------------------------------------------------


PART = '''from aicad import Box, Part, mm


class Slab(Part):
    process = {process!r}

    def build(self):
        self.body = Box(20 * mm, 20 * mm, 0.5 * mm)
'''


def _project(root: Path, toml: str, process=None) -> None:
    (root / "parts").mkdir(exist_ok=True)
    (root / "parts" / "slab.py").write_text(PART.format(process=process))
    (root / "project.toml").write_text(toml)


def test_changing_only_the_project_process_or_material_reruns_lints_and_mass_from_the_cache(tmp_path):
    cache = BuildCache(tmp_path / "cache")
    root = tmp_path / "proj"
    root.mkdir()

    _project(root, '[project]\nprocess = "none"\nmaterial = "pla"\n')
    first = build_file("parts/slab.py", root=root, cache=cache)
    assert first.cache == {"hits": [], "misses": ["slab"]}
    assert [d.code for d in first.diagnostics] == []
    assert measure(first, "mass(slab)")["value"]["value"] == pytest.approx(0.2 * 1.24)

    _project(root, '[project]\nprocess = "fdm"\nmaterial = "steel"\n')
    second = build_file("parts/slab.py", root=root, cache=cache)
    assert second.cache == {"hits": ["slab"], "misses": []}  # the part key did not change
    assert [d.code for d in second.diagnostics] == ["thin-wall"]  # but the lints ran again
    assert measure(second, "mass(slab)")["value"]["value"] == pytest.approx(0.2 * 7.85)  # and mass is fresh

    _project(root, '[project]\nprocess = "none"\nmaterial = "steel"\n')
    third = build_file("parts/slab.py", root=root, cache=cache)
    assert third.cache == {"hits": ["slab"], "misses": []}
    assert third.diagnostics == []  # no stale thin-wall


def test_changing_the_class_attribute_changes_the_part_key(tmp_path):
    cache = BuildCache(tmp_path / "cache")
    root = tmp_path / "proj"
    root.mkdir()

    _project(root, "", process=None)
    first = build_file("parts/slab.py", root=root, cache=cache)
    assert first.cache["misses"] == ["slab"] and first.diagnostics == []

    _project(root, "", process="fdm")
    second = build_file("parts/slab.py", root=root, cache=cache)
    assert second.cache["misses"] == ["slab"]  # the class source is in the key
    assert [d.code for d in second.diagnostics] == ["thin-wall"]


def test_every_process_has_a_settings_section_or_none():
    assert {k: p.settings for k, p in processes().items()} == {"fdm": "fdm", "sls": "sls", "cnc": "cnc", "cast": "cast", "forge": "forge", "mould": "mould", "turn": "turn", "gear": "turn",
                                                                     "tube": None, "sla": "sla", "sheet": "sheet", "cut": "cut", "wire": "wire", "timber": "timber", "wood": "wood",
                                                                     "wound": None, "board": "board", "sewn": "sewn", "none": None}


# --- process and material are reserved for everything but the class attribute ----------------


def test_a_feature_named_process_is_reserved_at_its_line():
    class Root(Part):
        def build(self):
            self.process = Box(10 * mm, 10 * mm, 10 * mm)  # marker: feature-process

    [d] = build(Root()).diagnostics
    assert d.code == "reserved-name"
    assert d.source == f"{HERE}:{line_containing('marker: feature-process')}"
    assert "manufacturing process" in d.message and "object at 0x" not in d.message


def test_a_child_named_material_is_reserved_at_its_line():
    class Root(Part):
        def build(self):
            self.material = Slab()  # marker: child-material

    [d] = build(Root()).diagnostics
    assert d.code == "reserved-name"
    assert d.source == f"{HERE}:{line_containing('marker: child-material')}"
    assert "material" in d.message


def test_a_port_named_process_is_reserved_at_its_line():
    class Root(Part):
        def build(self):
            self.body = Box(10 * mm, 10 * mm, 10 * mm)
            self.port("process", self.body.top)  # marker: port-process

    [d] = build(Root()).diagnostics
    assert d.code == "reserved-name"
    assert d.source == f"{HERE}:{line_containing('marker: port-process')}"


def test_a_param_named_material_is_reserved_at_the_class():
    from aicad import Length
    from aicad.core.graph import ReservedNameError

    with pytest.raises(ReservedNameError) as exc:
        class Root(Part):  # noqa: F841
            material: Length = 3 * mm

            def build(self):
                pass

    assert exc.value.code == "reserved-name" and "'material'" in exc.value.message


def test_a_string_annotated_class_attribute_is_still_fine():
    class Root(Slab):
        process: str = "fdm"

    assert [d.code for d in build(Root()).diagnostics] == ["thin-wall"]


@pytest.mark.parametrize("attr, value, code", [
    ("process", 3, "unknown-process"), ("material", 1.5, "unknown-material"), ("process", ["fdm"], "unknown-process"),
])
def test_a_non_string_value_is_named_by_its_type(attr, value, code):
    Root = type("Root", (Slab,), {attr: value})
    [d] = build(Root()).diagnostics
    assert d.code == code
    assert f"expected a string, got {type(value).__name__}" in d.message
    assert "object at 0x" not in d.message


def test_an_unknown_process_is_reported_even_when_the_geometry_fails():
    from aicad import Fillet

    class Broken(Part):
        process = "laser"

        def build(self):
            self.base = Box(10 * mm, 10 * mm, 10 * mm)
            self.round = Fillet(30 * mm, edges_of=self.base.top)

    [d] = build(Broken()).diagnostics
    assert d.code == "unknown-process"  # checked before any geometry is built


def test_the_anonymous_material_reads_default_in_measure_and_inspect():
    from aicad.replies import inspect_text

    result = build(Slab())
    assert measure(result, "slab")["value"]["material"] == "default"
    assert result.tree["material"]["value"] == "default"
    assert "  process none (project default)  material default 1.24g/cm³ (project default)" in inspect_text(
        {"kind": "part", "node": result.tree}, None)


def test_pa12_is_an_alias_of_nylon():
    assert density("pa12") == density("nylon") == 1.01
