"""The process section of a kit (open core spec §4.3, `aicad.process_kits`): a kit declares its processes on
`Kit(processes=...)`, the registry (`aicad.process.processes()`) has them in the kits' order with the core's `none`
last, and a kind has one owner: a second kit taking one, or a kit taking the core's, is refused naming both."""
import pytest

from aicad import kit as registry
from aicad.kit import Kit, KitError
from aicad.process import PROCESSES, Process, known, process_kinds, processes

BUILT_IN = {"fdm": ("fdm", "sls"), "machining": ("cnc", "turn", "gear"), "cast": ("cast",), "mould": ("mould",),
            "sheet": ("sheet",), "cut": ("cut",), "framing": ("timber", "board"), "wood": ("wood",),
            "weld": ("tube",), "sewn": ("sewn",), "composite": ("wound",)}


def _slipcast(kind="slipcast"):
    return Process(kind, "slip cast in a plaster mould", None, ("hole-edge",), scopable=("hole-edge",))


def test_each_built_in_process_is_its_kits():
    every = processes()
    owners = {p.kind: k.name for k in registry.kits() for p in k.processes}
    assert owners == {kind: kit for kit, kinds in BUILT_IN.items() for kind in kinds}
    assert set(every) == {*owners, "none"}
    assert all(every[p.kind] is p for k in registry.kits() for p in k.processes)


def test_the_registry_is_in_the_kits_order_with_the_cores_last():
    order = [p.kind for k in registry.kits() for p in k.processes]
    assert list(processes()) == [*order, "none"]
    assert process_kinds() == ", ".join([*order, "none"])


def test_a_kits_process_is_registered_and_taken_out_again():
    with registry.registered(Kit(name="pottery_t2", module="tests.pottery_t2", processes=(_slipcast(),))):
        assert "slipcast" in processes() and list(processes())[-1] == "none" and known("slipcast")
    assert "slipcast" not in processes() and not known("slipcast")


def test_a_kind_another_kit_has_is_refused_naming_both():
    with pytest.raises(KitError, match=r"kit 'lathe_t2' \(tests.lathe_t2\): its process 'turn' is the machining "
                                       r"kit's \(aicad.kits.machining\); a name has one kit") as err:
        registry.register(Kit(name="lathe_t2", module="tests.lathe_t2", processes=(_slipcast("turn"),)))
    assert err.value.code == "bad-kit"
    assert "lathe_t2" not in registry.KITS and processes()["turn"].lints_module.startswith("aicad.kits.machining")


def test_the_cores_none_is_refused():
    with pytest.raises(KitError, match="its process 'none' is the core's"):
        registry.register(Kit(name="nothing_t2", module="tests.nothing_t2", processes=(_slipcast("none"),)))
    assert PROCESSES["none"].machined is None


@pytest.mark.parametrize("processes_, why", [
    ([_slipcast()], "processes is a tuple of aicad.process.Process"),
    (("slipcast",), "processes is a tuple of aicad.process.Process"),
    ((_slipcast(), _slipcast()), "its process 'slipcast' is declared twice"),
])
def test_a_malformed_process_section_is_refused(processes_, why):
    with pytest.raises(KitError, match=why):
        Kit(name="bad_t2", module="tests.bad_t2", processes=processes_)
