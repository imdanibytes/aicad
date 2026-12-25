"""P1 (analysis layer spec §2.1-§2.4, §4 row P1): the facet registry, entity keys, the plugin contract and its view,
the scheduler (one writer, name-ordered ties, loops refused by name), the fallback writers, and the backbone read
from a part tree once per run."""
from dataclasses import dataclass
from typing import ClassVar

import pytest

from aicad import Assembly, Box, Part, mm
from aicad.analysis import (FACETS, Backbone, CableKey, CoordKey, Coupled, DeclaredModulus, DeclaredStrength,
                            DeclaredTemperature,
                            AnalysisError, EntityKey, FacetValue, MemberKey, PartKey, Plugin, PortKey, facet_named, run,
                            schedule)
from aicad.errors import AicadError
from aicad.profile import Profile
from aicad.strength.data import Heat


@dataclass(frozen=True)
class Stub:
    """A plugin for the tests: writes each of its facets as `k` per part (its reads' sum plus `k`)."""

    name: str
    reads: tuple = ()
    writes: tuple = ()
    k: float = 1.0
    source: str | None = None
    version: ClassVar[int] = 1

    def solve(self, view):
        parts = view.entities("part")
        base = {key: sum(view.read(r if isinstance(r, str) else r.facet).values[key] for r in self.reads)
                for key in parts}
        return {f: FacetValue({key: base[key] + self.k for key in parts}, self.name) for f in self.writes}


BONE = Backbone({"part": [PartKey("a.x"), PartKey("a.y")], "cable": [CableKey("a.c")]},
                {"service_temp": lambda: ({PartKey("a.x"): (50.0, "a.py:3"), PartKey("a.y"): (25.0, "project")}, {}),
                 "modulus": lambda: ({PartKey("a.x"): (1500.0, "petg: aicad.strength.data")}, {}),
                 "strength": lambda: ({PartKey("a.x"): (40.0, "petg: aicad.strength.data")}, {}),
                 "heat": lambda: ({PartKey("a.x"): (HALVED, "petg: aicad.strength.data")}, {})})
HALVED = Heat(((0.0, 1.0), (100.0, 0.0)), ((0.0, 1.0), (100.0, 0.5)), None, "melted")
WARM = {"temperature": DeclaredTemperature(), "modulus": DeclaredModulus(), "strength": DeclaredStrength()}


def test_the_registry_has_temperature_and_modulus_with_fallbacks():
    t, e = FACETS["temperature"], FACETS["modulus"]
    assert t.per == ("part", "cable", "thing", "flow_port") and t.unit == "°C" and t.fallback == "declared.temperature"
    assert e.per == ("part",) and e.unit == "MPa" and e.fallback == "declared.modulus"
    with pytest.raises(AnalysisError, match="no facet 'no_such_facet'") as err:
        facet_named("no_such_facet")
    assert err.value.code == "bad-analysis"


def test_keys_of_two_kinds_never_meet():
    assert PartKey("r.c") != CableKey("r.c") and len({PartKey("r.c"), CableKey("r.c"), PartKey("r.c")}) == 2
    assert {PortKey("p").kind, MemberKey("m").kind, CoordKey("x_pos").kind} == {"port", "member", "coordinate"}
    assert str(PartKey("router.x.driver")) == "router.x.driver"
    with pytest.raises(AnalysisError):
        PartKey("")


def test_plugins_follow_the_protocol():
    assert isinstance(Stub("s"), Plugin) and isinstance(DeclaredTemperature(), Plugin)
    assert isinstance(DeclaredModulus(), Plugin)


def test_order_follows_reads_and_breaks_ties_by_name():
    plugins = [Stub("z.last", reads=("modulus",), writes=("temperature",)), Stub("b.first", writes=("modulus",))]
    plan = schedule(plugins, wanted=["temperature"])
    assert plan.names == ("b.first", "z.last")
    values = run(plan, BONE)
    assert values["temperature"].values[PartKey("a.x")] == 2.0 and values["temperature"].writer == "z.last"
    assert values["temperature"].inputs_digest and values["modulus"].writer == "b.first"


def test_two_writers_are_refused_naming_both_lines():
    with pytest.raises(AnalysisError) as err:
        schedule([Stub("one", writes=("temperature",), source="case.py:4"),
                  Stub("two", writes=("temperature",), source="case.py:9")], wanted=["temperature"])
    assert err.value.code == "facet-two-writers"
    assert "one (case.py:4)" in err.value.message and "two (case.py:9)" in err.value.message


def test_a_fallback_is_no_second_writer():
    plan = schedule([Stub("thermal", writes=("temperature",))], wanted=["temperature"],
                    fallbacks={"temperature": DeclaredTemperature()})
    assert plan.names == ("thermal",)
    plan = schedule([], wanted=["temperature"], fallbacks={"temperature": DeclaredTemperature(40)})
    assert plan.names == ("declared.temperature",)


def test_an_undeclared_loop_is_refused_naming_it():
    plugins = [Stub("electrics.losses", reads=("temperature",), writes=("modulus",)),
               Stub("thermal.network", reads=("modulus",), writes=("temperature",))]
    with pytest.raises(AnalysisError) as err:
        schedule(plugins, wanted=["temperature"])
    assert err.value.code == "analysis-loop"
    assert "electrics.losses -> thermal.network -> electrics.losses" in err.value.message
    with pytest.raises(AnalysisError, match="self.loop -> self.loop") as err:
        schedule([Stub("self.loop", reads=("temperature",), writes=("temperature",))], wanted=["temperature"])


def test_a_declared_coupling_group_is_scheduled_as_one_group():
    """P7: a loop whose back edge is declared Coupled is a coupling group, its members in their one-way order."""
    plugins = [Stub("electrics.losses", reads=(Coupled("temperature", why="R rises with T"),), writes=("modulus",)),
               Stub("thermal.network", reads=("modulus",), writes=("temperature",))]
    plan = schedule(plugins, wanted=["temperature"])
    assert plan.names == ("electrics.losses", "thermal.network")
    (group,) = plan.groups
    assert group.coupled == ("temperature",) and group.label == "electrics.losses ⇄ thermal.network"


def test_reading_an_undeclared_facet_is_refused():
    @dataclass(frozen=True)
    class Sneak(Stub):
        def solve(self, view):
            view.read("modulus")
            return {}

    plan = schedule([Sneak("sneak", writes=("temperature",)), Stub("m", writes=("modulus",))],
                    wanted=["temperature", "modulus"])
    with pytest.raises(AnalysisError, match="sneak read 'modulus', which it does not declare") as err:
        run(plan, BONE)
    assert err.value.code == "undeclared-read"


def test_a_facet_nothing_writes_is_a_missing_input():
    with pytest.raises(AnalysisError, match="nothing writes it here and its fallback") as err:
        schedule([Stub("needs", reads=("modulus",), writes=("temperature",))], wanted=["temperature"])
    assert err.value.code == "missing-input"


@pytest.mark.parametrize("values, why", [
    ({PartKey("a.z"): 1.0}, "is no part/cable/thing/flow_port of the model"),
    ({PartKey("a.x"): float("nan")}, "not a finite scalar"),
    ({PortKey("a.p"): 1.0}, "is no part/cable"),
])
def test_a_plugin_that_writes_off_the_model_is_refused(values, why):
    @dataclass(frozen=True)
    class Off(Stub):
        def solve(self, view):
            return {"temperature": FacetValue(values, self.name)}

    with pytest.raises(AnalysisError, match=why) as err:
        run(schedule([Off("off", writes=("temperature",))], wanted=["temperature"]), BONE)
    assert err.value.code == "bad-analysis"


def test_the_fallbacks_give_the_declared_numbers():
    got = run(schedule(wanted=["temperature", "modulus"],
                       fallbacks={"temperature": DeclaredTemperature(40), "modulus": DeclaredModulus()}), BONE)
    t = got["temperature"]
    assert t.values == {PartKey("a.x"): 50.0, PartKey("a.y"): 25.0, CableKey("a.c"): 40.0}
    assert t.origins[PartKey("a.y")] == "project" and t.origins[CableKey("a.c")] == "cables_ok(ambient=)"
    assert [str(i) for i in t.assumed] == ["ambient = 40 (declared: cables_ok(ambient=), in °C)"]
    assert got["modulus"].values == {PartKey("a.x"): 1125.0}  # at 50°C its curve keeps 0.75
    strength = run(schedule(wanted=["strength"], fallbacks=WARM), BONE)["strength"]
    assert strength.values == {PartKey("a.x"): 20.0} and "x0.5 at 50°C" in strength.origins[PartKey("a.x")]
    assert BONE.solve(["temperature"], fallbacks={"temperature": DeclaredTemperature(40)}) is \
        BONE.solve(["temperature"], fallbacks={"temperature": DeclaredTemperature(40)})


# --- the kernel side: a tree's backbone ------------------------------------------------------------------------


class _Plain(Part):
    material = "petg"

    def build(self):
        self.body = Box(10 * mm, 10 * mm, 10 * mm)


class _Warm(_Plain):
    service_temp = 60


class _Holder(Assembly):
    def build(self):
        self.plain = _Plain()
        self.warm = _Warm()


def test_the_readers_give_service_temp_and_modulus_as_before():
    from aicad.analysis.kernel.backbone_reader import part_modulus, part_temperature
    from aicad.process import mechanical_of, service_temp_of

    holder = _Holder()
    holder.record()
    profile = Profile()
    for p in (holder.plain, holder.warm, holder):
        want = service_temp_of(p, profile)
        assert part_temperature(p, profile) == (want.value, want.origin)
    assert part_temperature(holder.plain, profile)[1] == "project"
    assert part_modulus(holder.plain, profile) == (mechanical_of(holder.plain, profile)[1].e.value,
                                                   "petg: aicad.strength.data")


def test_one_backbone_per_run():
    from aicad.analysis.kernel.backbone_reader import backbone_for
    from aicad.check_run import CheckRun, running

    holder = _Holder()
    holder.record()
    assert backbone_for(holder.plain, Profile()) is not backbone_for(holder.plain, Profile())  # outside a run
    profile = Profile()
    with running(CheckRun()):
        assert backbone_for(holder.plain, profile) is backbone_for(holder.warm, profile)


# --- the P1 review's latent defects ----------------------------------------------------------------------------


class _Inner(Assembly):
    service_temp = 45

    def build(self):
        self.a = _Plain()


class _Outer(Assembly):
    def build(self):
        self.inner = _Inner()
        self.warm = _Warm()


def test_a_part_recorded_after_the_backbone_was_kept_is_read():
    from aicad.analysis.kernel.backbone_reader import part_temperature
    from aicad.check_run import CheckRun, running
    from aicad.process import service_temp_of

    outer = _Outer()
    outer.record()
    profile = Profile()
    with running(CheckRun()):
        assert part_temperature(outer.warm, profile) == (60.0, service_temp_of(outer.warm, profile).origin)
        want = service_temp_of(outer.inner.a, profile)  # records inner after the backbone was kept
        assert part_temperature(outer.inner.a, profile) == (want.value, want.origin) and want.value == 45.0


def test_the_backbone_is_kept_per_profile():
    from aicad.analysis.kernel.backbone_reader import backbone_for
    from aicad.check_run import CheckRun, running

    holder = _Holder()
    holder.record()
    a, b = Profile(), Profile()
    with running(CheckRun()):
        assert backbone_for(holder.plain, a) is backbone_for(holder.plain, a)
        assert backbone_for(holder.plain, a) is not backbone_for(holder.plain, b)


def test_a_plugin_named_like_a_fallback_is_refused():
    with pytest.raises(AnalysisError, match="declared.temperature") as err:
        schedule([Stub("declared.temperature", reads=("temperature",), writes=("modulus",))], wanted=["modulus"],
                 fallbacks={"temperature": DeclaredTemperature(40)})
    assert err.value.code == "bad-analysis"


def test_an_unhashable_plugin_is_refused():
    @dataclass
    class Loose:
        name: str = "loose"
        reads: tuple = ()
        writes: tuple = ("modulus",)
        source: str | None = None
        version: ClassVar[int] = 1

        def solve(self, view):
            return {"modulus": FacetValue({}, self.name)}

    with pytest.raises(AnalysisError, match="frozen") as err:
        BONE.solve(["modulus"], plugins=(Loose(),))
    assert err.value.code == "bad-analysis"


def test_wanted_may_be_one_name():
    assert schedule(wanted="temperature", fallbacks=WARM).names == ("declared.temperature",)


def test_values_that_are_no_mapping_are_refused():
    @dataclass(frozen=True)
    class Listy(Stub):
        def solve(self, view):
            return {"modulus": FacetValue([1.0], self.name)}

    with pytest.raises(AnalysisError, match="values") as err:
        run(schedule([Listy("listy", writes=("modulus",))], wanted=["modulus"]), BONE)
    assert err.value.code == "bad-analysis"


def test_one_plugin_asked_for_twice_is_said_so_before_two_writers():
    with pytest.raises(AnalysisError, match="asked for twice") as err:
        schedule([Stub("p", writes=("modulus",), source="c.py:1"), Stub("p", writes=("modulus",), source="c.py:2")],
                 wanted=["modulus"])
    assert err.value.code == "bad-analysis"


def test_a_kept_refusal_starts_its_traceback_at_each_reader():
    from aicad.analysis.kernel.backbone_reader import part_temperature
    from aicad.check_run import CheckRun, running

    class _Odd(_Plain):
        service_temp = 999

    class _Holds(Assembly):
        def build(self):
            self.odd = _Odd()

    h = _Holds()
    h.record()
    with running(CheckRun()):
        depths = []
        for _ in range(3):
            with pytest.raises(AicadError) as err:
                part_temperature(h.odd, Profile())
            assert err.value.code == "bad-profile"
            tb, n = err.value.__traceback__, 0
            while tb is not None:
                tb, n = tb.tb_next, n + 1
            depths.append(n)
    assert depths[0] == depths[1] == depths[2]


# --- one reader, one backbone (#82, #96) ---------------------------------------------------------------------------


def test_a_solved_temperature_reaches_every_check_that_reads_a_parts():
    """`part_temperature` gives what an analysis this run solves, as `facet` does, its assumptions on the check's
    record; and the checks that read it say so, so none is replayed over a solve (#82)."""
    from types import SimpleNamespace

    from aicad.analysis.kernel.backbone_reader import facet, part_temperature
    from aicad.check_run import CheckRun, running
    from aicad.checks import Input
    from aicad.run_context import facet_inputs
    from aicad.kits.structure.holds import Holds

    holder = _Holder()
    holder.record()
    key, profile = PartKey(holder.warm.path), Profile()
    solved = FacetValue({key: 85.0}, "net", {key: "net"}, (Input("losses", "5W", "assumed", "a guess"),))
    kept: list = []
    with running(CheckRun(solves=[(SimpleNamespace(part=holder), None, lambda: {"temperature": solved})])):
        token = facet_inputs.set(kept)
        try:
            got = part_temperature(holder.warm, profile)
        finally:
            facet_inputs.reset(token)
        assert got == (85.0, "net") == facet(holder.warm, "temperature", profile=profile)
        assert part_temperature(holder.plain, profile) == (25.0, "project")  # no value solved for it: its own
    assert [i.name for i in kept] == ["losses"]
    assert ("temperature", None) in Holds().facet_reads()


def _pads(sub) -> list:
    """A kit's own kind, read from the evaluated tree: each leaf's."""
    return [EntityKey("one_pad", k.path) for k in sub.leaves]


class _Ones:
    """A fallback that writes 1 for every entity of its facet's kind."""

    version, reads, source = 1, (), None
    kind = ""

    def solve(self, view):
        return {self.writes[0]: FacetValue(dict.fromkeys(view.entities(self.kind), 1.0), self.name)}


class _PortOnes(_Ones):
    name, writes, kind = "one.port", ("one_port",), "port"


class _PadOnes(_Ones):
    name, writes, kind = "one.pad", ("one_pad_f",), "one_pad"


def test_a_facet_of_a_port_or_a_kits_own_kind_falls_back_too():
    """The backbone a check falls back on has the same entities an analysis's has: the ports, and a kit's kinds, read
    from the run's evaluated tree (#96)."""
    from aicad import Datum, build
    from aicad.analysis.facets import Facet
    from aicad.analysis.kernel.backbone_reader import facet
    from aicad.check_run import CheckRun, running
    from aicad.kernel.mass import MassReader
    from aicad.kit import Kit, registered

    class Port(_Plain):
        def build(self):
            super().build()
            self.at0 = Datum.frame(normal="+z")
            self.port("out", self.at0)

    kit = Kit(name="one", module=__name__, entities={"one_pad": f"{__name__}:_pads"},
              facets=(Facet("one_port", ("port",), "mm", fallback="one.port", tol=0.1),
                      Facet("one_pad_f", ("one_pad",), "mm", fallback="one.pad", tol=0.1)),
              fallbacks=(_PortOnes, _PadOnes))
    result = build(Port(), checks=False)
    part, profile = result.built.part, result.profile
    with registered(kit):
        assert facet(part.out, "one_port", profile=profile) == (1.0, "one.port")
        with pytest.raises(AnalysisError, match="not evaluated here"):
            facet(part, "one_pad_f", profile=profile, kind="one_pad")
        with running(CheckRun(mass=MassReader(result.built, profile))):
            assert facet(part, "one_pad_f", profile=profile, kind="one_pad") == (1.0, "one.pad")
