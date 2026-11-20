"""Open core O3 T2 (spec §4.3): a hole's and a thread's printed rules are a process's (`Process(holes=, threads=,
extruded=)`, the fdm kit's), never the core's `== "fdm"`; `process` is a required keyword on a free-standing spec's
methods (a hole on a part resolves for that part's process); the mech kit reads the process of the part whose checks
run, not the project's."""
import pytest

from aicad import hole, mm
from aicad.kits import mech
from aicad import kit as registry
from aicad.catalog import M3, M10
from aicad.kit import Kit, KitError
from aicad.lints import LintInfo, lints, processes_of
from aicad.process import HoleRules, Process, ThreadRules, processes
from aicad.profile import Profile, using
from aicad.run_context import checking_part
from aicad.thread import metric

PRINTED = dict(holes=HoleRules(allowance=True, teardrop=True, roof=True),
               threads=ThreadRules(modelled=True, printed=True), extruded=True)


def _kit(name="paste_t2", kind="paste", **rules):
    return Kit(name=name, module=f"tests.{name}",
               processes=(Process(kind, "paste extruded in layers", None, ("hole-edge",), scopable=("hole-edge",),
                                  **rules),))


def _sizes(resolved):
    return [(s.shape, round(s.d, 6), s.length) for s in resolved.segments]


def test_the_fdm_kit_declares_fdms_rules_and_every_other_process_the_nominal_ones():
    every = processes()
    assert (every["fdm"].holes, every["fdm"].threads, every["fdm"].extruded) == tuple(PRINTED.values())
    others = [k for k in every if k != "fdm"]
    assert all(every[k].holes == HoleRules() and every[k].threads == ThreadRules() and not every[k].extruded
               for k in others), others


def test_a_process_with_fdms_rules_gets_fdms_holes_and_threads_whatever_its_name():
    fdm = Profile(process="fdm")
    with registry.registered(_kit(**PRINTED)), using(fdm):
        for spec in (hole.clearance(M3), hole.nut_trap(M3), hole.bore(6 * mm, fit="slide")):
            mine, theirs = spec.resolve("paste", fdm), spec.resolve("fdm", fdm)
            assert _sizes(mine) == _sizes(theirs) and mine.teardrop == theirs.teardrop and mine.rules == theirs.rules
            assert spec.explain(process="paste", profile=fdm).replace("paste", "fdm") == \
                spec.explain(process="fdm", profile=fdm)
        assert hole.tapped(M10).resolve("paste", fdm).thread is not None  # modelled, as on FDM
        t = metric("M10")
        assert t.form(process="paste").clearance == t.form(process="fdm").clearance > 0
        assert t.clearance(process="paste") == t.clearance(process="fdm")
        assert "paste" in processes_of(lints()["load-across-layers"])


def test_a_process_without_rules_gets_the_nominal_sizes():
    with registry.registered(_kit()):
        r = hole.clearance(M3).resolve("paste", Profile())
        assert _sizes(r) == _sizes(hole.clearance(M3).resolve("cnc", Profile())) and not r.teardrop
        assert hole.tapped(M10).resolve("paste", Profile()).thread is None  # cosmetic
        assert metric("M10").form(process="paste").clearance == 0 and metric("M10").form(process="paste").tolerance
        assert "paste" not in processes_of(lints()["load-across-layers"])


@pytest.mark.parametrize("rules, why", [
    (dict(holes=HoleRules(allowance=1)), "holes is an aicad.process.HoleRules of True or False fields"),
    (dict(holes=True), "holes is an aicad.process.HoleRules of True or False fields"),
    (dict(threads=HoleRules()), "threads is an aicad.process.ThreadRules of True or False fields"),
    (dict(extruded="yes"), "extruded is True or False"),
])
def test_malformed_rules_are_refused(rules, why):
    with pytest.raises(KitError, match=why):
        _kit(**rules)


def test_a_lints_flag_is_a_process_flag():
    info = LintInfo("paste-slump", "warning", None, "a paste wall that slumps", "thicken it", flag="extrudd")
    with pytest.raises(KitError, match="a lint's flag 'extrudd' is none of a Process's flags"):
        Kit(name="paste_t3", module="tests.paste_t3",
            processes=(Process("paste", "paste", None, ("paste-slump",), lint_infos=(info,)),))


@pytest.mark.parametrize("call", [
    lambda: hole.clearance(M3).explain(),
    lambda: hole.clearance(M3).explain("fdm"),
    lambda: metric("M10").form(),
    lambda: metric("M10").form(True, "fdm"),
    lambda: metric("M10").profile(),
    lambda: metric("M10").clearance(),
])
def test_a_free_standing_spec_takes_its_process_as_a_keyword(call):
    with pytest.raises(TypeError, match="process|positional"):
        call()


class _Owner:
    """A part as `process_of` reads one: its own `process`, no owner."""

    def __init__(self, process):
        self.process = process


def _checks(spec, part):
    token = checking_part.set(part)
    try:
        return {c.name: c for c in spec.checks()}
    finally:
        checking_part.reset(token)


def test_a_gears_checks_read_the_checking_parts_process_not_the_projects():
    spec = mech.GearSpec(20, 0.8 * mm)
    with using(Profile(process="fdm")):
        machined = _checks(spec, _Owner("cnc"))
        printed = _checks(spec, _Owner("fdm"))
    with using(Profile(process="cnc")):
        printed_in_cnc = _checks(spec, _Owner("fdm"))
    land = f"{spec.label}: top land"
    assert machined[land].expected == "> 0mm" and f"{spec.label}: module at least 1mm" not in machined
    assert printed[land].expected.startswith(">= ") and f"{spec.label}: module at least 1mm" in printed
    assert printed_in_cnc[land].expected == printed[land].expected


def test_a_worms_and_a_racks_checks_read_the_parts_process_too():
    worm = mech.WormPair(module=1.5 * mm, starts=1, wheel_teeth=30, worm_d=14 * mm)
    rack = mech.RackSpec(1 * mm)
    with using(Profile(process="fdm")):
        on_cnc = [c.name for c in _iter(worm.checks, _Owner("cnc"))]
        on_fdm = [c.name for c in _iter(worm.checks, _Owner("fdm"))]
        cnc_land = [c.expected for c in _iter(rack.checks, _Owner("cnc")) if c.name.endswith("top land")]
        fdm_land = [c.expected for c in _iter(rack.checks, _Owner("fdm")) if c.name.endswith("top land")]
    assert any("module at least 1mm" in n for n in on_fdm) and not any("module at least 1mm" in n for n in on_cnc)
    assert cnc_land == ["> 0mm"] and fdm_land[0].startswith(">= ")


def _iter(checks, part):
    token = checking_part.set(part)
    try:
        return list(checks())
    finally:
        checking_part.reset(token)
