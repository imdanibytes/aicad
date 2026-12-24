"""Behaviour in time (`aicad.analysis.march`) against exact answers: a block cooling in air, a heater whose own warmth
changes it, and a pulse far shorter than the steps round it."""
import math
from dataclasses import dataclass

import numpy as np
import pytest
from scipy.integrate import solve_ivp

from aicad.analysis import Backbone, Facet, FacetValue, PartKey, facets, scheduler
from aicad.analysis.facets import AnalysisError
from aicad.analysis.march import SWITCH, Stage, march
from aicad.analysis.plugin import Coupled, FacetCourse

BLOCK = PartKey("rig.block")
AIR = 20.0


@pytest.fixture(autouse=True)
def _facets(monkeypatch):
    len(facets.FACETS)
    monkeypatch.setitem(facets.FACETS, "warmth", Facet("warmth", ("part",), "°C", tol=0.01))
    monkeypatch.setitem(facets.FACETS, "power", Facet("power", ("part",), "W", tol=0.001))


@dataclass(frozen=True)
class Warmth:
    """C dT/dt = P − g (T − air), backward Euler; settled without a step."""

    holds: float = 500.0  # J/K
    sheds: float = 2.0  # W/K
    name: str = "toy.warmth"
    version: int = 1
    source: object = None
    reads: tuple = ("power",)
    writes: tuple = ("warmth",)
    remembers: tuple = ("warmth",)

    def solve(self, view):
        p = view["power"].values[BLOCK]
        c, before = (0.0, 0.0) if view.now is None else (self.holds / view.now.lasting,
                                                         view.now.before["warmth"].values[BLOCK])
        return {"warmth": FacetValue({BLOCK: (p + self.sheds * AIR + c * before) / (self.sheds + c)}, self.name)}


@dataclass(frozen=True)
class Heater:
    """`watts`, falling by `drop` of itself each K over 20 °C."""

    watts: float = 0.0
    drop: float = 0.0
    name: str = "toy.heater"
    version: int = 1
    source: object = None
    reads: tuple = (Coupled("warmth", why="its resistance follows its temperature"),)
    writes: tuple = ("power",)

    def solve(self, view):
        t = view["warmth"].values.get(BLOCK, AIR)
        return {"power": FacetValue({BLOCK: self.watts / (1 + self.drop * (t - 20.0))}, self.name)}


@dataclass(frozen=True)
class Unsure:
    """20 W, give or take a tenth."""

    name: str = "toy.unsure"
    version: int = 1
    source: object = None
    reads: tuple = ()
    writes: tuple = ("power",)

    def solve(self, view):
        return {"power": FacetValue({BLOCK: 20.0}, self.name, bands={BLOCK: (18.0, 22.0)})}


def stage(until, **heater):
    return Stage(until, scheduler.schedule([Warmth(), Heater(**heater)], wanted=["warmth"]),
                 Backbone({"part": [BLOCK]}))


def at(value):
    return {"warmth": FacetValue({BLOCK: value}, "start")}


def test_a_block_cools_as_it_does_by_hand():
    out = march([stage(1000.0)], at(90.0))
    exact = AIR + 70 * np.exp(-np.array(out.times) / 250.0)
    assert out.times[-1] == 1000.0 and len(out.times) < 120
    assert np.abs(out.of("warmth", BLOCK) - exact).max() < 0.02


def test_a_heater_that_its_own_warmth_changes():
    out = march([stage(600.0, watts=100.0, drop=0.01)], at(20.0))
    exact = solve_ivp(lambda _, t: (100 / (1 + 0.01 * (t - 20)) - 2 * (t - AIR)) / 500, (0, 600), [20.0], rtol=1e-10,
                      atol=1e-10, dense_output=True).sol(np.array(out.times))[0]
    assert np.abs(out.of("warmth", BLOCK) - exact).max() < 0.02


def test_a_short_pulse_in_a_long_day_is_not_stepped_over():
    out = march([stage(30000.0), stage(30060.0, watts=400.0), stage(60000.0)], at(AIR))
    assert 30000.0 in out.times and 30060.0 in out.times
    peak = AIR + 200 * (1 - math.exp(-60 / 250.0))
    assert max(out.of("warmth", BLOCK)) == pytest.approx(peak, abs=0.02)
    assert out.at("warmth", BLOCK, 60000.0) == pytest.approx(AIR, abs=0.01)


def test_it_starts_from_the_settled_state_and_stays_there():
    out = march([stage(1000.0, watts=20.0)])
    assert np.allclose(out.of("warmth", BLOCK), 30.0, atol=0.01) and len(out.times) < 12


@pytest.mark.parametrize("off", [43.069, 33.9, 53.345, 42.127])
def test_a_switch_found_on_the_edge_of_a_step_does_not_stop_time(off, monkeypatch):
    monkeypatch.setitem(facets.FACETS, "running", Facet("running", ("part",), "1", tol=0.01))
    plan = scheduler.schedule([Warmth(), Switched(300.0), Thermostat(25.0, off)], wanted=["warmth"])
    start = {**at(30.0), "running": FacetValue({BLOCK: 1.0}, "start"), "power": FacetValue({BLOCK: 300.0}, "start")}
    out = march([Stage(4000.0, plan, Backbone({"part": [BLOCK]}))], start)
    late = 300.0 / 500.0 * SWITCH * 4000.0  # as far as it warms in the time a switch is found to
    assert out.times[-1] == 4000.0 and off - 0.01 <= max(out.of("warmth", BLOCK)) <= off + late + 0.01


def test_a_settled_start_is_as_unsure_as_what_settles_it_and_no_more():
    plan = scheduler.schedule([Warmth(), Unsure()], wanted=["warmth"])
    stages = [Stage(1000.0, plan, Backbone({"part": [BLOCK]}))]
    settled = scheduler.run(plan, stages[0].backbone)["warmth"].bands[BLOCK]
    first, last = (march(stages).states[i]["warmth"].bands[BLOCK] for i in (0, -1))
    assert first == pytest.approx(settled, abs=0.01) and last == pytest.approx(settled, abs=0.01)


def test_a_start_that_says_nothing_of_what_is_remembered_is_refused():
    with pytest.raises(AnalysisError, match="nothing says what warmth is"):
        march([stage(10.0)], {})


@dataclass(frozen=True)
class Thermostat:
    """1 until the block is over `off`, then 0 until it is under `on`."""

    on: float
    off: float
    name: str = "toy.thermostat"
    version: int = 1
    source: object = None
    reads: tuple = (Coupled("warmth", why="what it switches warms the block"),)
    writes: tuple = ("running",)
    remembers: tuple = ("running",)
    switches: tuple = ("running",)

    def solve(self, view):
        t, was = view["warmth"].values.get(BLOCK, AIR), None if view.now is None else view.now.before["running"].values[BLOCK]
        now = 1.0 if t < self.on else 0.0 if t > self.off or was is None else was
        return {"running": FacetValue({BLOCK: now}, self.name)}


@dataclass(frozen=True)
class Switched:
    watts: float
    band: float = 0.0
    name: str = "toy.switched"
    version: int = 1
    source: object = None
    reads: tuple = ("running",)
    writes: tuple = ("power",)

    def solve(self, view):
        p = self.watts * view["running"].values[BLOCK]
        return {"power": FacetValue({BLOCK: p}, self.name, bands={BLOCK: (p * (1 - self.band), p * (1 + self.band))}
                                    if self.band else {})}


def switching(until, band=0.0):
    plan = scheduler.schedule([Warmth(), Switched(100.0, band), Thermostat(40.0, 45.0)], wanted=["warmth"])
    start = {**at(30.0), "running": FacetValue({BLOCK: 1.0}, "start"), "power": FacetValue({BLOCK: 100.0}, "start")}
    return march([Stage(until, plan, Backbone({"part": [BLOCK]}))], start)


def test_a_thermostat_switches_when_it_should(monkeypatch):
    monkeypatch.setitem(facets.FACETS, "running", Facet("running", ("part",), "1", tol=0.01))
    out = switching(1980.0)
    on = out.of("running", BLOCK)
    found = [t for t, a, b in zip(out.times[1:], on, on[1:]) if a != b]
    # 500 J/K, 2 W/K: up towards 70 at 250 s a factor e, down towards 20
    up, down = lambda a, b: 250 * math.log((70 - a) / (70 - b)), lambda a, b: 250 * math.log((a - 20) / (b - 20))
    legs, by_hand = [up(30, 45)], []
    while sum(legs) < 1980:
        by_hand.append(sum(legs))
        legs.append(down(45, 40) if len(legs) % 2 else up(40, 45))
    assert len(found) == len(by_hand) and found == pytest.approx(by_hand, rel=2e-3)
    assert out.of("warmth", BLOCK)[-1] < 45.1


def test_what_is_not_known_of_a_heater_does_not_grow_with_every_switch(monkeypatch):
    monkeypatch.setitem(facets.FACETS, "running", Facet("running", ("part",), "1", tol=0.01))
    out = switching(2000.0, band=0.1)
    late = [s["warmth"].bands[BLOCK] for t, s in zip(out.times, out.states) if t > 500]
    assert min(low for low, _ in late) > 39.9 and max(high for _, high in late) < 45.1


def test_a_level_stretch_has_one_moment_whatever_its_last_digits():
    """A value that stays level turns nowhere: rounding, which differs between machines, must not add a moment to read."""
    times = (0.0, 1.0, 2.0, 3.0, 4.0)

    def course(*values):
        return FacetCourse("warmth", times, tuple(FacetValue({BLOCK: v}, "a room") for v in values))

    for up in (0, 1, 2, 3):  # one of the level moments a digit above the others, or below
        for by in (1e-13, -1e-13):
            level = [35.0 + (by if i == up else 0.0) for i in range(4)]
            assert course(*level, 30.0).extremes() == {0.0, 4.0}
    assert course(35.0, 35.0, 35.001, 35.0, 30.0).extremes() == {2.0, 4.0}  # a turn is still found


# --- what is not known, between the ends of its band (#327) -----------------------------------------------------------


@dataclass(frozen=True)
class Off:
    """A switch that is off all through, and warms nothing."""

    name: str = "toy.off"
    version: int = 1
    source: object = None
    reads: tuple = (Coupled("warmth", why="it feels the block"),)
    writes: tuple = ("running",)
    remembers: tuple = ("running",)
    switches: tuple = ("running",)

    def solve(self, view):
        return {"running": FacetValue({BLOCK: 0.0}, self.name)}


@dataclass(frozen=True)
class Given:
    """x = 1 ± 1.5."""

    name: str = "toy.x"
    version: int = 1
    source: object = None
    reads: tuple = ()
    writes: tuple = ("x",)

    def solve(self, view):
        return {"x": FacetValue({BLOCK: 1.0}, self.name, bands={BLOCK: (-0.5, 2.5)})}


@dataclass(frozen=True)
class PowerOf:
    """`watts` of x; or of its own figure x, which nobody writes."""

    watts: object
    own: bool = False
    name: str = "toy.power"
    version: int = 1
    source: object = None
    writes: tuple = ("power",)

    @property
    def reads(self):
        return () if self.own else ("x",)

    def solve(self, view):
        place = view.leaning("toy.power: x")
        x = view["x"].values[BLOCK] if not self.own else 1.0 if place is None else -0.5 + 3 * place
        return {"power": FacetValue({BLOCK: self.watts(x)}, self.name, figures=("toy.power: x",) if self.own else ())}


def _peak(x):
    return 10 / (abs(x) + 1)  # most, 10 W, at 0: 5 K over the air


def _line(x):
    return 4 + 2 * x


@pytest.mark.parametrize("watts, most", [(_peak, 5.0), (_line, 4.5)])
@pytest.mark.parametrize("how", ["read", "read, with a switch", "its own", "its own, with a switch"])
def test_a_worst_case_inside_a_band_is_reached_or_doubted_and_said_to_be_only_tried(watts, most, how, monkeypatch):
    monkeypatch.setitem(facets.FACETS, "running", Facet("running", ("part",), "1", tol=0.01))
    monkeypatch.setitem(facets.FACETS, "x", Facet("x", ("part",), "1", tol=0.001))
    plugins = [Warmth(), PowerOf(watts, "own" in how), *([] if "own" in how else [Given()]), *([Off()] if "switch" in how else [])]
    plan = scheduler.schedule(plugins, wanted=["warmth", *(["running"] if "switch" in how else [])])
    end = march([Stage(5000.0, plan, Backbone({"part": [BLOCK]}))]).states[-1]["warmth"]
    assert end.bands[BLOCK][1] >= AIR + most and any("not proven" in str(a) for a in end.assumed)
    assert bool(end.doubts) == (watts is _peak)  # a straight line between its ends is not doubted
    assert watts is _peak or end.bands[BLOCK][1] <= AIR + most + 3.0 / 16 + 0.01  # half a step of the eight, no more


@dataclass(frozen=True)
class Opened:
    """What a thermostat runs, and in the second stage a door open on `warm` W, a tenth either way."""

    warm: float
    name: str = "toy.opened"
    version: int = 1
    source: object = None
    reads: tuple = ("running",)
    writes: tuple = ("power",)

    def solve(self, view):
        p = 100.0 * view["running"].values[BLOCK] + self.warm
        return {"power": FacetValue({BLOCK: p}, self.name, bands={BLOCK: (0.9 * p, 1.1 * p)})}


def test_a_door_opened_at_any_point_of_a_thermostats_round_is_allowed_for_and_not_doubted(monkeypatch):
    """How hot the block gets depends on where in its round the door finds it, which no two histories share: the most of each
    jumps from one to the next, and no history of 25 worked out by themselves is past the range."""
    monkeypatch.setitem(facets.FACETS, "running", Facet("running", ("part",), "1", tol=0.01))

    def through(tenth):
        @dataclass(frozen=True)
        class Exactly(Opened):
            def solve(self, view):
                p = (1 + 0.1 * tenth) * (100.0 * view["running"].values[BLOCK] + self.warm)
                return {"power": FacetValue({BLOCK: p}, self.name)}

        heater = Opened if tenth is None else Exactly
        stages = [Stage(until, scheduler.schedule([Warmth(), heater(warm), Thermostat(40.0, 45.0)], wanted=["warmth"]),
                        Backbone({"part": [BLOCK]})) for until, warm in ((1500.0, 0.0), (1530.0, 200.0), (2500.0, 0.0))]
        start = {**at(30.0), "running": FacetValue({BLOCK: 1.0}, "start"), "power": FacetValue({BLOCK: 100.0}, "start")}
        return march(stages, start)

    got = through(None)
    most = [max(through(n / 12 - 1).of("warmth", BLOCK)) for n in range(25)]
    assert np.abs(np.diff(most)).max() > 1.0  # it does jump
    high = max(s["warmth"].bands[BLOCK][1] for s in got.states[1:])
    assert max(most) <= high + 0.01 and high <= max(most) + (max(most) - min(most))
    assert not got.states[-1]["warmth"].doubts
