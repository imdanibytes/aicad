"""The process section of a kit (open core spec §4.3, `aicad.kit.process_section`): a kit declares its processes on
`Kit(processes=...)`, the registry (`aicad.process.processes()`) has them in the kits' order with the core's `none`
last, and a kind has one owner: a second kit taking one, or a kit taking the core's, is refused naming both."""
import subprocess
import sys
from contextlib import contextmanager

import pytest

from aicad import kit as registry
from aicad.kit import Kit, KitError
from aicad.process import PROCESSES, Process, known, process_kinds, processes

# the processes the built-in kits had at O2 and their owners: a kit added since is checked by the registry's own
# rules (one owner per kind), not listed here (open core O6)
BUILT_IN = {"fdm": ("fdm", "sls"), "machining": ("cnc", "turn", "gear"), "cast": ("cast",), "mould": ("mould",),
            "sheet": ("sheet",), "cut": ("cut",), "framing": ("timber", "board"), "wood": ("wood",),
            "weld": ("tube",), "sewn": ("sewn",), "composite": ("wound",)}


def _slipcast(kind="slipcast"):
    return Process(kind, "slip cast in a plaster mould", None, ("hole-edge",), scopable=("hole-edge",))


def test_each_built_in_process_is_its_kits():
    every = processes()
    owners = {p.kind: k.name for k in registry.every_kit() for p in k.processes}
    assert {kind: kit for kit, kinds in BUILT_IN.items() for kind in kinds}.items() <= owners.items()
    kinds = [p.kind for k in registry.every_kit() for p in k.processes]
    assert len(kinds) == len(set(kinds))  # one owner each
    assert set(every) == {*owners, "none"}
    assert all(every[p.kind] is p for k in registry.every_kit() for p in k.processes)


def test_the_registry_is_in_the_kits_order_with_the_cores_last():
    order = [p.kind for k in registry.every_kit() for p in k.processes]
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
    ({"scopable": ["belt-x"]}, "scopable is a tuple of diagnostic codes"),
    ({"warnings": ("pot-x",), "scopable": ("pot-y",)}, "its scopable code 'pot-y' is none of its warnings"),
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


def test_a_kind_let_through_while_the_kits_load_is_caught_once_they_have(monkeypatch):
    """O2 fix batch: a `Profile` made while the kits load lets any kind through (`known`); a typo there is
    `unknown-process`, naming it and the kinds, wherever a part's process is read once they have loaded."""
    import aicad.process as process
    from aicad import Box, Part, build, mm
    from aicad.process import UnknownProcessError, process_of
    from aicad.profile import Profile

    with monkeypatch.context() as m:
        m.setattr(process, "loading", lambda: True)
        profile = Profile(process="shet")

    class Plate(Part):
        def build(self):
            self.body = Box(10 * mm, 10 * mm, 2 * mm)

    with pytest.raises(UnknownProcessError, match=r"unknown process 'shet' \(kinds: .*sheet") as err:
        process_of(Plate(), profile)
    assert err.value.code == "unknown-process" and err.value.path == "project.process"
    result = build(Plate(), profile)
    assert [(d.code, "'shet'" in d.message) for d in result.diagnostics if d.level == "error"] == \
        [("unknown-process", True)]


# --- a process's build hook (`Process.build`): one whose entry fails leaves the others' afters to run ---------------

_AFTERS: list = []


@contextmanager
def _failing(cache):
    raise RuntimeError("the kiln is cold")
    yield  # a generator, so a context manager


@contextmanager
def _recording(cache):
    def after(diagnostics, flat):
        _AFTERS.append(len(diagnostics))
        return diagnostics

    yield after


def test_a_build_hook_that_fails_to_enter_leaves_the_others_afters_to_run():
    """O2 fix batch: as before the hooks (the wood kit's held-flat step ran whatever the cnc findings' store did), a
    hook whose entry raises stops the lints with its error, and every other hook's after still runs after the checks."""
    from aicad import Box, Part, build, mm

    class Plate(Part):
        def build(self):
            self.body = Box(10 * mm, 10 * mm, 2 * mm)

    failing = Process("kiln_t7", "x", None, build=f"{__name__}:_failing")
    recording = Process("glaze_t7", "x", None, build=f"{__name__}:_recording")
    _AFTERS.clear()
    with registry.registered(Kit(name="kiln_t7", module="tests.kiln_t7", processes=(failing, recording))):
        result = build(Plate())
    assert len(_AFTERS) == 1, _AFTERS
    assert any("the kiln is cold" in d.message for d in result.diagnostics), result.diagnostics


# --- an export format the core has, a second in-house process, a field of the wrong type (O2 fix batch) ------------

@pytest.mark.parametrize("fmt", ["step", "fab", "STL"])
def test_an_export_format_the_core_has_is_refused_naming_it(fmt):
    p = Process("slipcast", "x", None, exports=((fmt, "tests.x:export"),))
    with pytest.raises(KitError, match=rf"kit 'export_t8' \(tests.export_t8\): its export format '{fmt}' is the "
                                       rf"core's \(aicad export --format {fmt.lower()}\); a name has one kit"):
        registry.register(Kit(name="export_t8", module="tests.export_t8", processes=(p,)))
    assert "export_t8" not in registry.KITS


def test_an_export_format_another_kit_has_is_refused_naming_it():
    p = Process("slipcast", "x", None, exports=(("flat", "tests.x:export"),))
    with pytest.raises(KitError, match=r"its export format 'flat' is the sheet kit's \(aicad.kits.sheet\)"):
        registry.register(Kit(name="export_t8", module="tests.export_t8", processes=(p,)))


def test_a_second_in_house_process_is_refused_naming_both():
    from aicad.process import CutterReach, in_house_process

    reach = CutterReach(4.0, 16.0)
    with pytest.raises(KitError, match=r"kit 'mill_t8' \(tests.mill_t8\): its process flag 'in_house' is "
                                       r"the machining kit's \(aicad.kits.machining\)"):
        registry.register(Kit(name="mill_t8", module="tests.mill_t8",
                              processes=(Process("slipcast", "x", None, in_house=True, reach=reach),)))
    assert "mill_t8" not in registry.KITS and in_house_process().kind == "cnc"
    with pytest.raises(KitError, match=r"its processes 'a' and 'b' are both in_house"):
        Kit(name="mill_t8", module="tests.mill_t8", processes=(Process("a", "x", None, in_house=True, reach=reach),
                                                               Process("b", "x", None, in_house=True, reach=reach)))


def test_a_second_default_when_given_is_refused_and_one_needs_its_section():
    from dataclasses import dataclass
    from typing import ClassVar

    from aicad.settings import Settings

    @dataclass(frozen=True)
    class Kiln(Settings):
        section: ClassVar[str] = "kiln_t8"

    with pytest.raises(KitError, match=r"its process flag 'default_when_given' is the fdm kit's "
                                       r"\(aicad.kits.fdm\)"):
        registry.register(Kit(name="kiln_t8", module="tests.kiln_t8", settings=(Kiln,),
                              processes=(Process("slipcast", "x", "kiln_t8", default_when_given=True),)))
    assert "kiln_t8" not in registry.KITS
    with pytest.raises(KitError, match=r"default_when_given needs its settings section"):
        Kit(name="kiln_t8", module="tests.kiln_t8", processes=(Process("slipcast", "x", None, default_when_given=True),))


def test_a_tapped_hole_is_the_shops_machines_where_its_process_has_no_tapping():
    from aicad.process import tapping_of

    assert processes()["cnc"].tapping is not None and processes()["sheet"].tapping is None
    for kind in ("cnc", "sheet", "cast", "none", "no_such_kind"):
        assert tapping_of(kind)(6.0) == (3.0, 1.5), kind  # Hubs' 0.5·D, its 1.5mm wall
    with registry.registered(Kit(name="kiln_t8", module="tests.kiln_t8", processes=(
            Process("slipcast", "x", None, tapping="tests.test_process_kits:_no_relief"),))):
        assert tapping_of("slipcast")(6.0) == (0.0, 2.0)


def _no_relief(d):
    return 0.0, 2.0


@pytest.mark.parametrize("fields, why", [
    ({"pack": 3}, "pack is a string or None"),
    ({"tapping": "nomodule"}, "tapping is a 'module:function' or None"),
    ({"default_when_given": 1}, "default_when_given is True or False"),
    ({"plate": "yes"}, "plate is True or False"),
    ({"errors": ["slip-wall"]}, "errors is a tuple of diagnostic codes"),
    ({"scopable": ("",)}, "scopable is a tuple of diagnostic codes"),
    ({"lints": "hole-edge"}, "lints is a tuple of diagnostic codes"),
    ({"machined": 1}, "machined is True, False or None"),
    ({"in_house": None}, "in_house is True or False"),
    ({"places": 1.5}, "places is a whole number of decimals"),
    ({"blank": "notes"}, "blank is a 'module:function' or None"),
    ({"part_check": "x"}, "part_check is a 'module:function' or None"),
    ({"grow": "rules"}, "grow is a 'module:function' or None"),
    ({"colour": None}, "colour is a string"),
    ({"reach": (4.0, 16.0)}, "reach is an aicad.process.CutterReach or None"),
    ({"in_house": True}, "in_house needs its reach"),  # reach_of would raise for a part of shop "self"
])
def test_a_process_field_of_the_wrong_type_is_refused(fields, why):
    with pytest.raises(KitError, match=f"process 'slipcast': {why}"):
        Kit(name="bad_t8", module="tests.bad_t8", processes=(Process("slipcast", "x", None, **fields),))


def test_the_kits_export_formats_are_in_the_export_help(capsys):
    from aicad.cli import main
    from aicad.process import EXPORT_FORMATS, export_hooks

    with pytest.raises(SystemExit):
        main(["export", "--help"])
    assert "{" + ",".join((*EXPORT_FORMATS, *export_hooks())) + "}" in capsys.readouterr().out
    assert "flat" in export_hooks()


def test_a_parts_reach_is_its_processes_else_the_in_house_ones():
    """O2 fix batch: the core reads a part's reach and setups with its process's rules (`Process.reach`: the machining
    kit's Hubs 4 x and Ø16 holder), else the in-house process's (a casting's machined faces, a bought part cut on the
    machine), never rules of its own."""
    from aicad import Part
    from aicad.kits.machining.cnc_rules import REACH
    from aicad.process import CutterReach, reach_of
    from aicad.profile import Profile

    class Milled(Part):
        process = "cnc"

    class Casting(Part):
        process = "cast"

    class Spoilboard(Part):
        shop = "self"

    assert (REACH.ratio, REACH.holder) == (4.0, 16.0)
    assert all(reach_of(cls(), Profile()) is REACH for cls in (Milled, Casting, Spoilboard))
    own = CutterReach(2.0, 10.0)

    class Spun(Part):
        process = "spin"

    with registry.registered(Kit(name="spin_t9", module="tests.spin_t9",
                                 processes=(Process("spin", "x", None, machined=True, reach=own),))):
        assert reach_of(Spun(), Profile()) is own


NO_KITS = """
from aicad import Box, Holes, M3, Part, build, hole, mm
from aicad import kit
from aicad.kit import KITS, KitError
from aicad.process import print_direction_of, print_setting, pull_direction_of, shop_of
from aicad.profile import Profile
kit.every_kit()  # imported, so none registers itself when the core reaches for it
kit._STATE.update(found={}, owners={}, unlisted=[])  # an aicad with no kit installed
kit.unregister(*KITS)

class Block(Part):
    process = "none"
    def build(self):
        self.body = Box(10 * mm, 10 * mm, 10 * mm)
        self.hole = Holes(hole.clearance(M3)).through(self.body.top)

profile = Profile(process="none")
assert print_direction_of(Block(), profile).value == pull_direction_of(Block(), profile).value == (0, 0, 1)
assert shop_of(Block(), profile).value == "send-out"
assert build(Block(), profile).ok
try:
    print_setting(Block(), profile, "min_wall")
except KitError as e:
    assert e.code == "bad-kit"
else:
    raise SystemExit("a printer's setting read with no printer")
"""


def test_the_core_builds_with_no_process_s_kit():
    """#92: the core read `[fdm]` and `[cnc]` by name, so a part of no process raised where those kits were out."""
    done = subprocess.run([sys.executable, "-c", NO_KITS], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr[-2000:]
