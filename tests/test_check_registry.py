"""The check registry and the run context (check registry spec): every declaration type names where the kernel
measures it (`Declaration.measured_by`) and which declarations of the same `checks()` it depends on
(`Declaration.depends_on`), which is exactly what the check cache keys it on; a check run's memos are one
`aicad.check_run.CheckRun`."""
import importlib
import pkgutil

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

import aicad
from aicad import Box, Part, mm
from aicad.cache import BuildCache
from aicad.check_cache import CheckStore
from aicad.check_run import CheckRun, current, memo, running
from aicad.checks import Declaration, MaxOverhang, MinWall, NoInterference, ThreadsMate
from aicad.kernel.evaluate import evaluate
from aicad.kernel.measure import run_checks
from aicad.kit import function
from aicad.profile import Profile

FUZZ = settings.default.max_examples >= 1000


def examples(ci: int) -> settings:
    """`ci` examples under the `ci` profile; the profile's own count under `fuzz`."""
    return settings(max_examples=settings.default.max_examples if FUZZ else ci, deadline=None)


def _declaration_types() -> list[type]:
    for m in pkgutil.walk_packages(aicad.__path__, "aicad."):
        if ".skills" not in m.name:
            importlib.import_module(m.name)

    def below(c):
        for s in c.__subclasses__():
            yield s
            yield from below(s)

    return sorted({c for c in below(Declaration) if c.__module__.startswith("aicad.")}, key=lambda c: c.__qualname__)


@pytest.mark.parametrize("kind", _declaration_types(), ids=lambda c: c.__name__)
def test_every_declaration_type_names_a_measurer_that_imports(kind):
    how = kind.measured_by
    assert how is not None, f"{kind.__module__}.{kind.__name__} has no measured_by"
    for where in (how.measure, how.names):
        if where is not None:
            assert callable(function(where)), where


class Slab(Part):
    def build(self):
        self.body = Box(30 * mm, 20 * mm, 4 * mm)


class _Unmeasured(Declaration):
    def default_name(self) -> str:
        return "unmeasured"


class Declares(Part):
    def build(self):
        self.body = Box(10 * mm, 10 * mm, 10 * mm)

    def checks(self):
        yield _Unmeasured()


def test_a_declaration_with_no_measurer_is_an_unsupported_check():
    (result,) = run_checks(evaluate(Declares()), Profile())
    assert result.status == "fail" and result.code == "unsupported-check", result


_NARROWED = st.builds(lambda on, t: MinWall(t=t * mm, on=on), st.sampled_from(("a", "b", "c")),
                      st.sampled_from((1.0, 1.5, 2.0)))
_OTHER = st.one_of(st.builds(lambda a: MaxOverhang(a=a * aicad.deg), st.sampled_from((30.0, 45.0, 60.0))),
                   st.just(MinWall()), st.builds(lambda n: ThreadsMate(screw=n, nut="nut"), st.sampled_from("xy")),
                   st.just(NoInterference()))
_DECLARED = st.lists(st.one_of(_NARROWED, _OTHER), max_size=8)


@given(_DECLARED)
@examples(ci=40)
def test_what_a_check_depends_on_is_a_subsequence_of_what_is_declared(declared):
    for d in declared:
        reads = d.depends_on(declared)
        it = iter(declared)
        assert all(any(r is x for x in it) for r in reads), (d, reads)


SLAB = """from aicad import Box, Part, mm


class Slab(Part):
    def build(self):
        self.body = Box(30 * mm, 20 * mm, 4 * mm)
"""


@pytest.fixture(scope="module")
def slab(tmp_path_factory):
    """A slab built from a project file, and its build cache: a check is keyed on its parts' stored bodies."""
    from aicad.project import build_file

    root = tmp_path_factory.mktemp("slab")
    (root / "parts").mkdir()
    (root / "parts" / "slab.py").write_text(SLAB)
    (root / "project.toml").write_text('[project]\nprocess = "fdm"\n')
    cache = BuildCache(None)
    result = build_file("parts/slab.py", root=root, cache=cache, checks=False)
    assert result.ok, str(result)
    return result.built, cache


@given(_DECLARED, _DECLARED)
@examples(ci=25)
def test_a_check_is_keyed_on_exactly_what_it_depends_on(slab, first, second):
    """`min_wall` depends on the narrowed `min_wall`s beside it: two checks() that differ in those key it apart, and
    two that differ only in the rest key it alike."""
    built, cache = slab
    plain = MinWall()
    store = CheckStore(cache, Profile())
    a, b = [plain, *first], [plain, *second]
    narrowed = [(d.t, d.on) for d in plain.depends_on(a)], [(d.t, d.on) for d in plain.depends_on(b)]
    ka, kb = store.key(built, plain, a), store.key(built, plain, b)
    assert ka is not None and kb is not None, store.uncached
    assert (ka == kb) == (narrowed[0] == narrowed[1])


def test_outside_a_run_there_is_no_run_and_no_memo():
    assert current() is None
    assert memo("units") is None


@given(st.sampled_from(("units", "views", "memo", "graphs", "plans", "facts", "circuits", "loops", "records")))
@examples(ci=9)
def test_a_run_installs_its_memos_and_removes_them(name):
    run = CheckRun()
    with running(run):
        assert current() is run
        assert memo(name) == {} and memo(name) is memo(name)
        assert memo(name) is (getattr(run, name) if hasattr(run, name) else run.kept[name])
        inner = CheckRun()
        with running(inner):
            assert current() is inner
        assert current() is run
    assert current() is None


def test_run_checks_reports_its_overlap_checks_and_leaves_no_run_behind():
    class Two(aicad.Assembly):
        def build(self):
            self.a = Slab()
            self.b = Slab().at(0 * mm, 0 * mm, 10 * mm)

        def checks(self):
            yield aicad.no_interference(self.a, self.b)

    built = evaluate(Two())
    overlap_checks = []
    (result,) = run_checks(built, Profile(), overlap_checks=overlap_checks)
    assert result.status == "pass", result
    assert [(d.a.name, d.b.name) for d in overlap_checks] == [("a", "b")]
    assert current() is None


def _pool() -> list:
    """One of each declaration a check may depend on, and a few it never does, mixed."""
    from aicad.checks import Reach, RigidSweep, Swept
    from aicad.hole.screw_fits import ScrewFits
    from aicad.fab.declare import BuildOrder
    from aicad.kits.mech.belt_checks import BeltRule
    from aicad.kits.mech.sizing import Drives
    from aicad.kits.cnc.tip import TipOk
    from aicad.kits.mech.trips import Trips
    from aicad.kits.wiring.cable_checks import CableRule
    from aicad.kits.cnc.controller import ControllerOk
    from aicad.kits.wiring.electrics_checks import ElectricsRule
    from aicad.kits.structure.holds import Holds

    return [MinWall(), MinWall(on="a"), MaxOverhang(), NoInterference(), ThreadsMate(), ScrewFits(),
            ScrewFits(torque=1), Drives(), Trips(), TipOk(), Holds(), BuildOrder(), Reach(), RigidSweep(), Swept(),
            BeltRule(rule="frame"), BeltRule(rule="tension"), CableRule(rule="current"), CableRule(rule="bend"),
            ElectricsRule(rule="rated"), ElectricsRule(rule="supply"), ControllerOk()]


def _old_siblings(decl, declared: list) -> list:
    """The by-name table `check_cache._siblings` kept before the registry, as the oracle."""
    name = type(decl).__name__

    def of(*names):
        return [d for d in declared if type(d).__name__ in names]

    if name == "MinWall":
        return [d for d in of("MinWall") if d.on is not None]
    if name == "NoInterference":
        return of("ThreadsMate")
    if name == "Holds":
        return of("Drives")
    if name == "BeltRule":
        return of("Holds", "Drives")
    if name == "TipOk":
        return [d for d in of("ScrewFits") if getattr(d, "torque", None) is not None]
    if name == "BuildOrder":
        return of("Reach")
    if name in ("RigidSweep", "Swept"):
        return of("Trips")
    if name == "ElectricsRule" and getattr(decl, "rule", None) == "rated":
        return [d for d in of("CableRule") if d.rule == "current"]
    if name == "ControllerOk":
        return of("Drives", "Trips")
    if name == "Trips":
        return of("Drives", "RigidSweep", "Swept")
    return []


@given(st.permutations(range(22)))
@examples(ci=20)
def test_each_type_depends_on_what_the_cache_keyed_it_on_before(order):
    pool = _pool()
    declared = [pool[i] for i in order]
    for d in declared:
        assert [id(x) for x in d.depends_on(declared)] == [id(x) for x in _old_siblings(d, declared)], d


class Reaches(aicad.Assembly):
    """A slab, and a part below it that it does not export."""

    def build(self):
        self.a = Slab()
        self.b = Two()

    def checks(self):
        yield aicad.no_interference(self.a, self.b.a)  # named before the guard: the build's on_error judges it
        from aicad.kits.structure import holds_ok

        yield holds_ok(self.a, self.b.a)  # named inside the guard: the check's own failure


class Two(aicad.Assembly):
    def build(self):
        self.a = Slab()
        self.b = Slab().at(0 * mm, 0 * mm, 10 * mm)


def test_a_check_naming_an_unexported_part_fails_on_its_own_either_side_of_the_guard():
    results = run_checks(evaluate(Reaches()), Profile())
    by_name = {r.name.split("(")[0]: r for r in results}
    assert {r.status for r in results} == {"fail"}, results
    assert by_name["no_interference"].code == "encapsulation", by_name["no_interference"]
    # the guarded failure is worded as the check's own (its label first), the unguarded one as the build words it
    assert by_name["holds"].code == "encapsulation" and by_name["holds"].message.startswith("holds(a, b.a): ")
    assert not by_name["no_interference"].message.startswith("no_interference(")


def test_run_checks_lists_the_heavier_checks_it_left_above_its_level():
    from aicad.fab.declare import build_order

    class Ordered(aicad.Assembly):
        def build(self):
            self.a = Slab()
            self.b = Slab().at(0 * mm, 0 * mm, 10 * mm)

        def checks(self):
            yield build_order(self)

    above = []
    assert run_checks(evaluate(Ordered()), Profile(), above=above) == []
    assert [(a.level, a.form, a.path, a.label, a.keys) for a in above] == [
        ("heavy", "heavy", "ordered", "build_order", ())], above  # no store: no keys
    assert [r.name for r in run_checks(evaluate(Ordered()), Profile(), level="heavy")] == ["build_order"]
