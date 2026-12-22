"""Open core O3 T2 (spec §4.3): a hole's and a thread's printed rules are a process's (`Process(holes=, threads=,
extruded=)`, the fdm kit's), never the core's `== "fdm"`; `process` is a required keyword on a free-standing spec's
methods (a hole on a part resolves for that part's process); the mech kit's checks read the process each gear's part
is made by (or a given `process=`), never the project's."""
import pytest

from aicad import Assembly, Extrude, Part, Sketch, build, hole, mm
from aicad.kits import mech
from aicad import kit as registry
from aicad.catalog import M3, M10
from aicad.kit import Kit, KitError
from aicad.lints import LintInfo, lints, processes_of
from aicad.process import HoleRules, Process, ThreadRules, processes
from aicad.profile import Profile, using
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
    assert every["sla"].holes == HoleRules(allowance=True)  # a resin part's printed holes and threads, no teardrop
    assert every["sla"].threads == ThreadRules(modelled=True, printed=True)
    others = [k for k in every if k not in ("fdm", "sla")]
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


class _Disc(Part):
    """A gear's stand-in: a disc, its process the class's (None: its owner's, else the project's)."""

    def build(self):
        self.body = Extrude(Sketch.circle(5 * mm), 2 * mm)


class _CncDisc(_Disc):
    process = "cnc"


class _FdmDisc(_Disc):
    process = "fdm"


SMALL = mech.GearSpec(20, 0.8 * mm)
MATE = mech.GearSpec(30, 0.8 * mm)
LAND, MODULE = f"{SMALL.label}: top land", f"{SMALL.label}: module at least 1mm"


def _names(checks):
    return {c.name: c for c in checks}


def test_a_gears_checks_read_its_parts_process_not_the_projects():
    with using(Profile(process="fdm")):
        machined = _names(SMALL.checks(part=_CncDisc()))
        printed = _names(SMALL.checks(part=_FdmDisc()))
        inherited = _names(SMALL.checks(part=_Disc()))  # no process of its own: the project's
        given = _names(SMALL.checks(process="cnc"))
    with using(Profile(process="cnc")):
        printed_in_cnc = _names(SMALL.checks(part=_FdmDisc()))
    assert machined[LAND].expected == "> 0mm" and MODULE not in machined and given.keys() == machined.keys()
    assert printed[LAND].expected.startswith(">= ") and MODULE in printed and inherited.keys() == printed.keys()
    assert printed_in_cnc[LAND].expected == printed[LAND].expected


def test_a_mesh_holds_each_gear_to_its_own_process():
    mesh = mech.Mesh(SMALL, MATE)
    with using(Profile(process="fdm")):
        mixed = _names(mesh.checks(parts=(_CncDisc(), _FdmDisc())))
        each = _names(mesh.checks(process=("cnc", "fdm")))
    assert mixed[LAND].expected == "> 0mm" and MODULE not in mixed  # a: machined
    assert mixed[f"{MATE.label}: top land"].expected.startswith(">= ")  # b: printed
    assert f"{MATE.label}: module at least 1mm" in mixed and each.keys() == mixed.keys()


def test_a_gear_check_naming_no_process_is_refused_never_the_projects():
    with using(Profile(process="fdm")):
        for call, what in ((lambda: SMALL.checks(), "GearSpec.checks"),
                           (lambda: mech.Mesh(SMALL, MATE).checks(), "Mesh.checks"),
                           (lambda: mech.Mesh(SMALL, MATE).pair_checks(), "Mesh.pair_checks"),
                           (lambda: mech.RackSpec(1 * mm).checks(), "RackSpec.checks"),
                           (lambda: mech.WormPair(1.5 * mm, 1, 30, 14 * mm).checks(), "WormPair.checks"),
                           (lambda: mech.Planetary(15, 18, 51, 1 * mm, 3).checks(), "Planetary.checks")):
            with pytest.raises(mech.GearError, match=f"{what} reads the process") as err:
                call()
            assert err.value.code == "bad-gear" and err.value.source.startswith(__file__)
        with pytest.raises(mech.GearError, match="not both part and process"):
            SMALL.checks(part=_FdmDisc(), process="fdm")
        with pytest.raises(mech.GearError, match="process= is a process kind"):
            SMALL.checks(process="fmd")
        with pytest.raises(mech.GearError, match=r"parts= is a Part per gear \(a, b\)"):
            mech.Mesh(SMALL, MATE).checks(parts=(_FdmDisc(),))
        with pytest.raises(TypeError, match="process"):
            mech.Planetary.options(ratio=4.5, planets=3, fits_in=60 * mm)


class _Pair(Assembly):
    """The documented idiom: a mesh's checks yielded from the assembly holding its gears, a cnc gear and an fdm one in
    an fdm project."""

    def build(self):
        self.a = _CncDisc()
        self.b = _FdmDisc().at(30 * mm, 0 * mm, 0 * mm)

    def checks(self):
        yield from mech.Mesh(SMALL, MATE).checks(parts=(self.a, self.b))


def test_an_assemblys_mesh_checks_read_each_gears_part_not_the_assembly():
    checks = _names(build(_Pair(), Profile(process="fdm")).checks)
    assert checks[LAND].expected == "> 0mm" and MODULE not in checks
    assert checks[f"{MATE.label}: top land"].expected.startswith(">= ")


def test_a_worm_and_a_rack_read_their_parts_process_too():
    worm = mech.WormPair(module=1.5 * mm, starts=1, wheel_teeth=30, worm_d=14 * mm)
    rack = mech.RackSpec(1 * mm)
    with using(Profile(process="fdm")):
        on_cnc = [c.name for c in worm.checks(parts=(_CncDisc(), _CncDisc()))]
        on_fdm = [c.name for c in worm.checks(parts=(_FdmDisc(), _FdmDisc()))]
        worm_only = [c.name for c in worm.checks(process=("fdm", "cnc"))]
        cnc_land = [c.expected for c in rack.checks(part=_CncDisc()) if c.name.endswith("top land")]
        fdm_land = [c.expected for c in rack.checks(part=_FdmDisc()) if c.name.endswith("top land")]
    assert any("module at least 1mm" in n for n in on_fdm) and not any("module at least 1mm" in n for n in on_cnc)
    assert any("lead angle" in n for n in worm_only) and not any("module at least 1mm" in n for n in worm_only)
    assert cnc_land == ["> 0mm"] and fdm_land[0].startswith(">= ")


def test_a_printing_lint_no_registered_process_lists_gets_no_process(monkeypatch):
    import aicad.lints as lints_module

    every = processes()
    monkeypatch.setattr(lints_module, "processes", lambda: {k: p for k, p in every.items() if not p.printed})
    for code in ("thin-wall", "potential-overhang", "exceeds-build-volume", "load-across-layers"):
        assert processes_of(lints()[code]) == (), code
    assert processes_of(lints()["unused-port"]) is None  # every process
    text = lints_module.lints_text()
    assert "thin-wall  warning  no process registered" in text and "unused-port  info  every process" in text
