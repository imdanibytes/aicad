"""The kit registry's discovery and requirements (open core spec §4.2, `aicad.kit`): `requires=` loads a kit's
requirements first and refuses a missing one by name and a cycle with its path; a project's kit gets its requirements
with it; installed packages are found through the `aicad.kits` entry-point group."""
import sys
from importlib.metadata import EntryPoint

import pytest

from aicad import kit as registry
from aicad.analysis import facets
from aicad.kit import Kit, KitError


@pytest.fixture
def modules(tmp_path, monkeypatch):
    """Write kit modules into a folder on the path; each is dropped from `sys.modules` and its kit unregistered
    after the test."""
    monkeypatch.syspath_prepend(str(tmp_path))
    written: dict = {}

    def write(module: str, name: str, requires=()):
        (tmp_path / f"{module}.py").write_text(
            "from aicad.kit import Kit, register\n\n"
            f"KIT = register(Kit(name={name!r}, module=__name__, requires={tuple(requires)!r}))\n", encoding="utf-8")
        written[module] = name
        return module

    yield write
    for module, name in written.items():
        sys.modules.pop(module, None)
        if name in registry.KITS and registry.KITS[name].module == module:
            registry.unregister(name)


def test_a_missing_requirement_is_refused_naming_both():
    registry.load_builtin()
    with pytest.raises(KitError, match="kit 'glaze' needs 'kiln', which is not registered"):
        registry.register(Kit(name="glaze", module="tests.glaze", requires=("kiln",)))
    assert "glaze" not in registry.KITS


def test_a_requirement_comes_first_whatever_the_order(modules):
    registry.load_builtin()
    with registry.registered(Kit(name="glaze", module="tests.glaze", requires=("mech", "weld"))):
        order = list(registry.KITS)
        assert order.index("mech") < order.index("weld") < order.index("glaze")


def test_the_built_in_kits_come_after_what_they_require():
    order = list(k.name for k in registry.kits())
    for kit in registry.kits():
        for req in kit.requires:
            assert order.index(req) < order.index(kit.name), (kit.name, req)
    assert registry.cycle({k.name: k.requires for k in registry.kits()}) is None


def test_a_cycle_is_refused_with_its_path(modules, monkeypatch):
    registry.load_builtin()
    monkeypatch.setitem(registry._STATE, "entries", {"cyc_a": modules("cyc_a_kit", "cyc_a", ("cyc_b",)),
                                                     "cyc_b": modules("cyc_b_kit", "cyc_b", ("cyc_a",))})
    with pytest.raises(KitError, match=r"its requirements make a cycle \(cyc_a -> cyc_b -> cyc_a\)"):
        __import__("cyc_a_kit")
    assert "cyc_a" not in registry.KITS and "cyc_b" not in registry.KITS


def test_a_kit_replaced_into_a_cycle_is_refused():
    registry.load_builtin()
    with registry.registered(Kit(name="cy1", module="tests.cy1")), \
            registry.registered(Kit(name="cy2", module="tests.cy2", requires=("cy1",))):
        with pytest.raises(KitError, match=r"cycle \(cy1 -> cy2 -> cy1\)"):
            registry.register(Kit(name="cy1", module="tests.cy1", requires=("cy2",)))
        assert registry.KITS["cy1"].requires == ()


def test_the_cycle_finder():
    assert registry.cycle({"a": ("b",), "b": ("c",), "c": ("a",)}) == ["a", "b", "c", "a"]
    assert registry.cycle({"a": ("b",), "b": (), "c": ("a", "zz")}) is None


def test_a_kit_requiring_itself_is_refused():
    with pytest.raises(KitError, match="requires itself"):
        Kit(name="loop", module="tests.loop", requires=("loop",))


def test_a_projects_kit_gets_its_requirement_with_it(modules, monkeypatch, tmp_path):
    from aicad.profile import load_profile

    registry.load_builtin()
    monkeypatch.setitem(registry._STATE, "entries", {"pottery": modules("pottery_installed", "pottery")})
    modules("glaze_kit", "glaze", ("pottery",))
    (tmp_path / "project.toml").write_text('[project]\nkits = ["glaze_kit"]\n', encoding="utf-8")
    load_profile(tmp_path / "project.toml")
    order = list(registry.KITS)
    assert order.index("pottery") < order.index("glaze")


def test_a_projects_kit_missing_its_requirement_is_refused(modules, tmp_path):
    from aicad.profile import ProfileError, load_profile

    registry.load_builtin()
    modules("glaze_kit", "glaze", ("no_such_kit",))
    (tmp_path / "project.toml").write_text('[project]\nkits = ["glaze_kit"]\n', encoding="utf-8")
    with pytest.raises(ProfileError, match="kit 'glaze' needs 'no_such_kit', which is not registered"):
        load_profile(tmp_path / "project.toml")


def test_an_installed_kit_is_found_by_its_entry_point(modules, monkeypatch):
    import importlib.metadata

    installed = modules("pottery_installed", "pottery")
    eps = [EntryPoint(name="pottery", value=installed, group=registry.GROUP)]
    monkeypatch.setattr(importlib.metadata, "entry_points",
                        lambda group=None: [e for e in eps if group in (None, e.group)])
    registry.load_builtin()
    monkeypatch.setitem(registry._STATE, "loaded", False)
    monkeypatch.setitem(registry._STATE, "entries", None)
    monkeypatch.setattr(facets, "_LOADED", [False])
    registry.load_builtin()
    assert registry.KITS["pottery"].module == installed and list(registry.KITS)[-1] == "pottery"
    assert registry.entry_kits() == {"pottery": installed}


def test_an_entry_point_that_registers_no_kit_of_its_name_is_refused(modules, monkeypatch):
    registry.load_builtin()
    monkeypatch.setitem(registry._STATE, "loaded", False)
    monkeypatch.setattr(facets, "_LOADED", [False])
    monkeypatch.setitem(registry._STATE, "entries", {"kiln": modules("kiln_installed", "not_kiln")})
    with pytest.raises(KitError, match="entry point 'kiln' names the kit 'kiln'"):
        registry.load_builtin()
    assert not registry._STATE["loaded"]


def test_an_entry_point_taking_a_built_in_kits_name_is_refused(modules, monkeypatch):
    registry.load_builtin()
    monkeypatch.setitem(registry._STATE, "loaded", False)
    monkeypatch.setattr(facets, "_LOADED", [False])
    monkeypatch.setitem(registry._STATE, "entries", {"mech": modules("fake_mech", "mech")})
    with pytest.raises(KitError, match="the name is the aicad.kits.mech kit's"):
        registry.load_builtin()
    assert registry.KITS["mech"].module == "aicad.kits.mech"
