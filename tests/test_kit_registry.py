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
    for module in written:
        sys.modules.pop(module, None)
    registry.unregister(*(name for module, name in written.items()
                          if name in registry.KITS and registry.KITS[name].module == module))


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
    from aicad.profile import load_profile
    from aicad.settings import ProfileError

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


def _entry_points(monkeypatch, eps):
    """`importlib.metadata.entry_points` giving `eps`, the entry points read afresh on the next load."""
    import importlib.metadata

    monkeypatch.setattr(importlib.metadata, "entry_points",
                        lambda group=None: [e for e in eps if group in (None, e.group)])
    monkeypatch.setitem(registry._STATE, "loaded", False)
    monkeypatch.setitem(registry._STATE, "entries", None)
    monkeypatch.setitem(registry._STATE, "dists", {})
    monkeypatch.setattr(facets, "_LOADED", [False])


def _ep(name, value, dist=None):
    """An entry point of the group, from the distribution `dist` (its name) or none."""
    from types import SimpleNamespace

    return SimpleNamespace(name=name, value=value, group=registry.GROUP,
                           dist=SimpleNamespace(name=dist) if dist else None)


def test_an_entry_point_whose_module_is_missing_is_refused_naming_its_package(monkeypatch):
    """A broken installed kit: every read of the registry refuses it by its package, never a bare import error."""
    registry.load_builtin()
    before = list(registry.KITS)
    _entry_points(monkeypatch, [_ep("kiln", "no_such_kiln_module", dist="aicad-kiln")])
    for _ in range(2):  # the next read tries again, and fails the same way
        with pytest.raises(KitError) as err:
            registry.kits()
        assert "entry point 'kiln' of the package aicad-kiln" in err.value.message, err.value.message
        assert "ModuleNotFoundError" in err.value.message and "no_such_kiln_module" in err.value.message
        assert isinstance(err.value.__cause__, ModuleNotFoundError)
        assert not registry._STATE["loaded"] and list(registry.KITS) == before


def test_a_kit_module_failing_after_it_registers_leaves_no_kit_behind(modules, monkeypatch, tmp_path):
    registry.load_builtin()
    module = modules("kiln_half", "kiln")
    path = tmp_path / f"{module}.py"
    path.write_text(path.read_text(encoding="utf-8") + "raise RuntimeError('half written')\n", encoding="utf-8")
    _entry_points(monkeypatch, [_ep("kiln", module, dist="aicad-kiln")])
    for _ in range(2):
        with pytest.raises(KitError, match="fails to import: RuntimeError: half written"):
            registry.load_builtin()
        assert "kiln" not in registry.KITS and module not in sys.modules


def test_one_entry_point_name_from_two_packages_is_refused_naming_both(monkeypatch):
    registry.load_builtin()
    _entry_points(monkeypatch, [_ep("kiln", "kiln_a", dist="aicad-kiln"), _ep("kiln", "kiln_b", dist="kiln-fork")])
    with pytest.raises(KitError) as err:
        registry.load_builtin()
    msg = err.value.message
    assert "'kiln' is given twice" in msg and "kiln_a" in msg and "kiln_b" in msg, msg
    assert "aicad-kiln" in msg and "kiln-fork" in msg, msg


def test_an_entry_point_whose_kit_comes_from_another_module_is_refused(modules, monkeypatch, tmp_path):
    """The entry point names a module that imports the real kit module, which registers the kit: the kit's module
    is not the one the entry point names."""
    registry.load_builtin()
    real = modules("kiln_real", "kiln")
    (tmp_path / "kiln_front.py").write_text(f"import {real}\n", encoding="utf-8")
    monkeypatch.delitem(sys.modules, "kiln_front", raising=False)
    _entry_points(monkeypatch, [_ep("kiln", "kiln_front")])
    try:
        with pytest.raises(KitError, match="names the kit 'kiln' \\(kiln_front\\), but its module registers the kit "
                                           "of kiln_real"):
            registry.load_builtin()
    finally:
        sys.modules.pop("kiln_front", None)


def test_registered_over_a_kit_of_its_module_puts_the_old_one_back():
    registry.load_builtin()
    old = Kit(name="kiln", module="tests.kiln", summary="old")
    with registry.registered(old):
        with registry.registered(Kit(name="kiln", module="tests.kiln", summary="new")):
            assert registry.KITS["kiln"].summary == "new"
        assert registry.KITS["kiln"] is old
    assert "kiln" not in registry.KITS


def test_unregistering_a_kit_another_requires_is_refused():
    registry.load_builtin()
    with registry.registered(Kit(name="kiln", module="tests.kiln")):
        with registry.registered(Kit(name="glaze", module="tests.glaze", requires=("kiln",))):
            with pytest.raises(KitError, match="kit 'kiln' cannot be unregistered: the kit 'glaze'"):
                registry.unregister("kiln")
            assert "kiln" in registry.KITS and "glaze" in registry.KITS
            with pytest.raises(KitError, match="kit 'mech' cannot be unregistered: the kit 'cnc'"):
                registry.unregister("mech")  # a built-in kit the cnc kit requires
        assert "mech" in registry.KITS and "kiln" in registry.KITS
    assert "kiln" not in registry.KITS


def test_kits_that_require_each_other_unregister_together():
    registry.load_builtin()
    registry.register(Kit(name="kiln", module="tests.kiln"))
    registry.register(Kit(name="glaze", module="tests.glaze", requires=("kiln",)))
    registry.unregister("kiln", "glaze")
    assert "kiln" not in registry.KITS and "glaze" not in registry.KITS


def test_an_entry_point_taking_a_built_in_kits_name_is_refused(modules, monkeypatch):
    registry.load_builtin()
    monkeypatch.setitem(registry._STATE, "loaded", False)
    monkeypatch.setattr(facets, "_LOADED", [False])
    monkeypatch.setitem(registry._STATE, "entries", {"mech": modules("fake_mech", "mech")})
    with pytest.raises(KitError, match="the name is the aicad.kits.mech kit's"):
        registry.load_builtin()
    assert registry.KITS["mech"].module == "aicad.kits.mech"
