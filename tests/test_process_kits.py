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


# --- a process's lints: its kit's codes (T2 review: owned at registration, whichever kit registers first) ----------

def _with_lint(kind="slipcast", code="slip-wall"):
    from aicad.lints import LintInfo

    info = LintInfo(code, "warning", (kind,), "a slip-cast wall thinner than the plaster draws", "thicken it")
    return Process(kind, "slip cast in a plaster mould", None, (code, "hole-edge"), lint_infos=(info,),
                   scopable=("hole-edge",))


def test_a_kits_lint_is_in_the_registry_as_its_and_taken_out_again():
    from aicad.diagnostics import allowable
    from aicad.lints import lints

    with registry.registered(Kit(name="pottery_t3", module="tests.pottery_t3", processes=(_with_lint(),))):
        assert lints()["slip-wall"].origin == "tests.pottery_t3" and list(lints())[-1] == "slip-wall"
        assert "slip-wall" in allowable()
    assert "slip-wall" not in lints() and "slip-wall" not in allowable()


def test_an_analysis_kits_code_a_process_kit_has_is_refused_naming_the_kit():
    from aicad.analysis.kits import Code
    from aicad.errors import AicadError

    with pytest.raises(AicadError, match=r"its code 'cnc-stock' is the machining kit's \(aicad.kits.machining\)"):
        registry.register(Kit(name="stock_t3", module="tests.stock_t3", codes=(Code("cnc-stock", "a stock"),)))
    assert "stock_t3" not in registry.KITS


def test_a_process_kits_lint_an_analysis_kit_has_is_refused_naming_it():
    from aicad.analysis.kits import Code

    with registry.registered(Kit(name="glaze_t3", module="tests.glaze_t3", codes=(Code("slip-wall", "a wall"),))):
        with pytest.raises(KitError, match=r"its code 'slip-wall' is the glaze_t3 kit's \(tests.glaze_t3\)"):
            registry.register(Kit(name="pottery_t3", module="tests.pottery_t3", processes=(_with_lint(),)))
    assert "pottery_t3" not in registry.KITS


def test_a_lint_the_core_has_is_refused_as_the_cores():
    with pytest.raises(KitError, match="its code 'parts-overlap' is the core's"):
        registry.register(Kit(name="overlap_t3", module="tests.overlap_t3",
                              processes=(_with_lint(code="parts-overlap"),)))
    with pytest.raises(KitError, match="its code 'unused-port' is the core's"):
        registry.register(Kit(name="port_t3", module="tests.port_t3", warnings=("unused-port",)))


def test_two_kits_one_warning_code_is_refused():
    with pytest.raises(KitError, match=r"its code 'weld-acute' is the weld kit's \(aicad.kits.weld\)"):
        registry.register(Kit(name="acute_t3", module="tests.acute_t3", warnings=("weld-acute",)))


@pytest.mark.parametrize("fields, why", [
    ({"packs": ["aicad.x"]}, "packs is a tuple of module names"),
    ({"warnings": ("",)}, "warnings is a tuple of diagnostic codes"),
    ({"processes": (Process("slipcast", "x", None, lint_infos=("slip-wall",)),)},
     "process 'slipcast': lint_infos is a tuple of aicad.lints.LintInfo"),
    ({"processes": (Process("slipcast", "x", None, drawing="notes"),)},
     "process 'slipcast': drawing is a 'module:function' or None"),
    ({"processes": (Process("slipcast", "x", None, features=(("a.b:Foot",),)),)},
     "process 'slipcast': features is a tuple of \\(name, 'module:function'\\) pairs"),
])
def test_a_malformed_process_hook_is_refused(fields, why):
    with pytest.raises(KitError, match=why):
        Kit(name="bad_t3", module="tests.bad_t3", **fields)


def test_known_lets_any_kind_through_while_the_kits_load(monkeypatch):
    import aicad.process as process

    monkeypatch.setattr(process, "loading", lambda: True)
    assert known("slipcast") and not known(3)
