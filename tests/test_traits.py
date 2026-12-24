"""Part traits (part traits spec; open core spec §4.6): the kernel reads what a part is from `Part.traits`
(`aicad.traits.has`, and a kit's role by the capabilities its trait declares, `capable`), never by asking which
catalogue class it is, so a part of your own that declares a trait gets the catalogue part's treatment."""
import ast
import inspect
from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st

import aicad.parts as parts_pkg
from aicad.core.part import Part
from aicad.kit import every_kit
from aicad.traits import CAPABILITIES, CORE, TRAITS, capable, has, owner
from aicad.help.trait_kinds import traits_text

every_kit()  # the kits' traits registered (the registry loads them on first read too)

SRC = Path(__file__).resolve().parents[1] / "src" / "aicad"


def _kernel_files() -> list[Path]:
    """The kernel's modules: `aicad.kernel` and every domain's kernel side (`aicad.<domain>.kernel`)."""
    return [p for p in sorted(SRC.rglob("*.py")) if "kernel" in p.relative_to(SRC).parts[:-1]]


def _catalogue_classes() -> dict:
    """Every aicad.parts class, and every mech, fluid and weld kit part (the reducer: SpurGear, RingGear, Key; the hose
    valve: CoilSpring, ORing; the bike's Tube), that declares traits of its own, by name."""
    import importlib
    import pkgutil

    import aicad.kits.fluid as fluid_pkg
    import aicad.kits.mech as mech_pkg
    import aicad.kits.mech.catalogue as mech_catalogue

    out = {}
    modules = [f"aicad.parts.{m.name}" for m in pkgutil.iter_modules(parts_pkg.__path__)]
    modules += [f"aicad.kits.mech.{m.name}" for m in pkgutil.iter_modules(mech_pkg.__path__)]
    modules += [f"aicad.kits.mech.catalogue.{m.name}" for m in pkgutil.iter_modules(mech_catalogue.__path__)]
    modules += [f"aicad.kits.fluid.{m.name}" for m in pkgutil.iter_modules(fluid_pkg.__path__)]
    modules += ["aicad.kits.weld"]  # the welded Tube (trait "tube")
    # the catalogue's classes that live in the cables and electrics domains and the CNC kit (once read as aicad.parts.*)
    modules += ["aicad.kits.wiring.cables",
                "aicad.kits.wiring.cable_catalogue",
                "aicad.kits.wiring.clip_catalogue",
                "aicad.kits.wiring.clip_rules",
                "aicad.kits.wiring.clips",
                "aicad.kits.wiring.crossing_path",
                "aicad.kits.wiring.cable_checks",
                "aicad.kits.wiring.path",
                "aicad.kits.wiring.rules",
                "aicad.kits.wiring.sheaths",
                "aicad.kits.wiring.ampacity",
                "aicad.kits.wiring.circuits",
                "aicad.kits.devices.device_catalogue",
                "aicad.kits.devices.devices",
                "aicad.kits.wiring.elec_help",
                "aicad.kits.wiring.electrics_checks",
                "aicad.kits.wiring.landing",
                "aicad.kits.wiring.links",
                "aicad.kits.devices.mains",
                "aicad.kits.devices.mains_catalogue",
                "aicad.kits.wiring.nets",
                "aicad.kits.wiring.wiring_help",
                "aicad.kits.wiring.wiring_checks",
                "aicad.kits.cnc.chains",
                "aicad.kits.cnc.controller",
                "aicad.kits.cnc.cutting",
                "aicad.kits.cnc.tool_data",
                "aicad.kits.cnc.tools",
                "aicad.kits.cnc.frame",
                "aicad.kits.cnc.boards"]
    for name_ in modules:
        mod = importlib.import_module(name_)
        for name, cls in inspect.getmembers(mod, inspect.isclass):
            if issubclass(cls, Part) and cls.__module__ == mod.__name__ and "traits" in vars(cls):
                out[name] = cls
    return out


CATALOGUE = _catalogue_classes()


def test_the_catalogue_declares_traits():
    assert {"Rod", "LinearBearing", "Rail", "Carriage", "BallScrew", "BallNut", "EndSupport", "Nema", "Coupler",
            "Extrusion", "TNut", "Bracket", "DragChain", "FlangeNut", "Spindle", "EndMill", "Foot"} <= set(CATALOGUE)


def test_every_declared_trait_is_known():
    for name, cls in CATALOGUE.items():
        assert isinstance(cls.traits, frozenset), name
        assert cls.traits <= set(TRAITS), (name, cls.traits - set(TRAITS))


def test_the_help_names_each_traits_catalogue_classes():
    """`aicad help traits` lists the catalogue's classes that declare each trait, read from the classes."""
    from aicad.help.trait_kinds import declared_by

    by = declared_by()
    for t in TRAITS.values():
        named = {c.rpartition(".")[2] for c in by.get(t.name, ())}
        declaring = {n for n, cls in CATALOGUE.items() if t.name in cls.traits}
        assert declaring <= named, (t.name, declaring - named)


# E7: the pure modules whose trait reads the kernel calls (a cable's own exit, a DC motor's polarity); O5: the mech
# kit's slings and pin plates, which read the weld kit's tube by its capability
READERS = ("kits/wiring/cables.py", "kits/wiring/wiring_checks.py", "kits/mech/stands.py")


def test_every_trait_is_read_by_the_kernel():
    """Each trait is read by its name or by a capability it declares; each capability is read."""
    text = "\n".join(p.read_text() for p in [*_kernel_files(), *(SRC / r for r in READERS)])
    for name, t in TRAITS.items():
        assert f'"{name}"' in text or any(f'"{c}"' in text for c in t.capabilities), name
    for c in CAPABILITIES:
        assert f'"{c}"' in text, c


def test_the_registry():
    """The core's traits first, then each kit's; one owner each; the machine roles are the kits'."""
    assert list(TRAITS)[:len(CORE)] == list(CORE)
    assert {"seal", "spring", "foot", "section", "cable", "belt", "member"} <= set(CORE)
    for name, kit in (("rail", "mech"), ("carriage", "mech"), ("ball-screw", "mech"), ("ball-nut", "mech"),
                      ("screw-support", "mech"), ("drive", "mech"), ("rod", "mech"), ("bushing", "mech"),
                      ("gear", "mech"), ("cutter", "cnc"), ("tool-holder", "cnc"), ("slotted", "cnc"),
                      ("slot-nut", "cnc"), ("bracket", "cnc"), ("tube", "weld")):
        assert name not in CORE and owner(name) == kit, name
    assert all(t.capabilities <= set(CAPABILITIES) for t in TRAITS.values())
    declaring = lambda c: {n for n, t in TRAITS.items() if c in t.capabilities}  # noqa: E731
    assert declaring("rail-track") == {"rail"} and declaring("meshes") == {"gear", "teeth"}


def test_capable():
    class Mine(Part):
        traits = frozenset({"carriage", "foot"})

    assert capable(Mine, "rail-runner") and capable(Mine, "rail-track", "rail-runner")
    assert not capable(Mine, "rail-track") and not capable(None, "rail-runner") and not capable(Mine(), "meshes")
    with pytest.raises(KeyError):
        capable(Mine, "carriage")  # a trait's name, not a capability


def test_the_kernel_never_asks_for_a_trait_declaring_class():
    """No isinstance (or issubclass) of a catalogue class that declares traits is left in aicad.kernel."""
    hits = []
    for path in _kernel_files():
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, ast.Call) and getattr(node.func, "id", None) in ("isinstance", "issubclass") \
                    and len(node.args) == 2:
                arg = node.args[1]
                for el in arg.elts if isinstance(arg, ast.Tuple) else [arg]:
                    name = el.id if isinstance(el, ast.Name) else getattr(el, "attr", None)
                    if name in CATALOGUE:
                        hits.append(f"{path.relative_to(SRC)}:{node.lineno} {name}")
    assert hits == []


def test_has():
    class Mine(Part):
        traits = frozenset({"rail", "section"})

    assert has(Mine, "rail") and has(Mine, "carriage", "section") and not has(Mine, "carriage")
    assert not has(None, "rail") and not has(object(), "rail")
    with pytest.raises(KeyError):
        has(Mine, "rails")


def test_traits_are_inherited():
    from aicad.kits.mech.catalogue.linear import Carriage

    class MyCarriage(Carriage):
        pass

    assert has(MyCarriage, "carriage")


def test_help_topic():
    from aicad.help.pages import TOPICS

    assert "traits" in {t[0] for t in TOPICS}
    text = traits_text()
    for name in TRAITS:
        assert f"\n{name}\n" in text + "\n"
    assert max(len(line) for line in text.splitlines()) <= 120


# --- a part of your own gets the treatment ---------------------------------------------------------------------------


def _part(traits) -> Part:
    """A hand-made part (no catalogue class) with `traits`, never built."""
    cls = type("Mine", (Part,), {"traits": frozenset(traits), "build": lambda self: None})
    return cls()


def _tip_reference(t: frozenset) -> str:
    """tip `_kind` as the catalogue classes it replaced read it (the order of its tests)."""
    if t & {"cable-carrier", "foot", "belt", "cable", "sheath", "clip"}:  # wiring, clips and belts were never on it
        return "skip"
    for trait, kind in (("carriage", "carriage"), ("rail", "rail"), ("cutter", "tool"), ("drive", "drive"),
                        ("section", "member"), ("tool-holder", "block")):
        if trait in t:
            return kind
    return "member"


SUBSETS = st.frozensets(st.sampled_from(sorted(TRAITS)), max_size=4)


@given(SUBSETS)
def test_fuzz_tip_kind(t):
    from aicad.kits.cnc.kernel.tip_tool import tool_kind  # E6: a tip's loop kinds (the generic ones and "tool")

    assert tool_kind(_part(t)) == _tip_reference(t)


@given(SUBSETS, SUBSETS)
def test_fuzz_guide_kind(a, b):
    from aicad.kernel.states import _guide_kind

    def pair(x, y):
        return ("carriage" in x and "rail" in y) or ("rail" in x and "carriage" in y)

    def screw(x, y):
        return ("ball-nut" in x and "ball-screw" in y) or ("ball-screw" in x and "ball-nut" in y)

    want = "rail" if pair(a, b) else "screw" if screw(a, b) else None
    assert _guide_kind(_part(a), _part(b)) == want
    assert _guide_kind(_part(b), _part(a)) == want


@given(SUBSETS, SUBSETS)
def test_fuzz_rides(a, b):
    from types import SimpleNamespace

    from aicad.kernel.connections import _rides

    want = ("bushing" in a and "rod" in b) or ("bushing" in b and "rod" in a)
    assert _rides(SimpleNamespace(part=_part(a)), SimpleNamespace(part=_part(b))) == want
