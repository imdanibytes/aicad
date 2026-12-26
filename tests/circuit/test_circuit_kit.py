"""The circuit kit read from a design: its circuits found, solved over what each value may be, their voltages held to limits and
their heat given to the parts that hold them. ngspice is stood in for by a sum of its own (`by_hand`: resistors and steady
supplies) but in the tests that say they need it; `test_benchmarks` holds the real one to closed forms."""
import shutil

import numpy as np
import pytest

from aicad import A, Assembly, Box, Part, Sim, V, W, build, connect, given, limit, mm, s
from aicad.analyse import analyse, text_lines
from aicad.analysis.program import Program
from aicad.checks import Input
from aicad.core.graph import ModelError
from aicad.kits import circuit, thermal
from aicad.kits.circuit import solved
from aicad.kits.circuit.spice_run import CircuitRun, Solving, _signs
from aicad.kits.wiring import Cable
from tests.w3_fixtures import Load, Src

real = pytest.mark.skipif(shutil.which("ngspice") is None, reason="needs ngspice")


def _nodal(case) -> CircuitRun:
    """Every junction's current adds up, each element a conductance and a source."""
    n = case.count
    g, into = np.zeros((n, n)), np.zeros(n)
    rows = []
    for e, (a, b) in zip(case.elements, case.nodes):
        ohms, emf = (e.ohms or 1e-9, e.value) if e.kind == "supply" else (e.value, 0.0)
        rows.append((a, b, 1 / ohms, emf))
        for x, y in ((a, b), (b, a)):
            g[x, x] += 1 / ohms
            g[x, y] -= 1 / ohms
        into[a] += emf / ohms
        into[b] -= emf / ohms
    volts = np.concatenate([[0.0], np.linalg.solve(g[1:, 1:], into[1:])])
    amps = [(volts[a] - volts[b] - emf) * k for a, b, k, emf in rows]
    return CircuitRun(case, np.zeros(1), volts[:, None], tuple(np.array([[i], [-i]]) for i in amps))


@pytest.fixture
def by_hand(monkeypatch):
    """ngspice's place taken; the cases it was asked for."""
    asked = []

    def each(self, cases, first=0, begun=None):
        asked.extend(cases)
        return [(got, _signs(got), "") for got in map(_nodal, cases)]
    monkeypatch.setattr(Solving, "each", each)
    monkeypatch.setattr(Program, "ask", lambda self, work, timeout=None: work(None))
    monkeypatch.setattr(Program, "used", lambda self: Input("program", "by hand", "derived"))
    solved._solved.cache_clear()
    yield asked
    solved._solved.cache_clear()


@pytest.fixture
def ngspice():
    solved._solved.cache_clear()
    yield
    solved._solved.cache_clear()


class Divider(Assembly):
    """12V over 10k and 2k: 2V in the middle."""

    asks = {"at_least": 1.8 * V, "at_most": 2.2 * V}
    within = 0.01

    def build(self):
        self.supply = circuit.Supply(volts=12 * V)
        self.top, self.low = circuit.Resistor(ohms=10e3, within=self.within), circuit.Resistor(ohms=2e3, within=self.within)
        self.ground = circuit.Ground()
        connect(self.supply.plus, self.top.a)
        connect(self.top.b, self.low.a)
        connect(self.low.b, self.supply.minus, self.ground.pin)
        limit(self.low.a, "voltage", **self.asks)


class Board(Part):
    """A plate a 36 ohm resistor warms by 4W."""

    material = "aluminium_6061"
    process = "none"
    celsius = (25, 25)
    more = {}

    def build(self):
        self.body = Box(60 * mm, 40 * mm, 2 * mm)
        self.supply = circuit.Supply(volts=12 * V)
        self.hot = circuit.Resistor(ohms=36.0, celsius=self.celsius, **self.more)
        self.ground = circuit.Ground()
        connect(self.supply.plus, self.hot.a)
        connect(self.hot.b, self.supply.minus, self.ground.pin)


def made(base, **how):
    return type(base.__name__, (base,), how)


def straddles(model) -> bool:
    """Whether a limit is met as written and not over all that the values may be (a pass that warns)."""
    return any(d.code == "limit-band" for d in build(model, level="heavy").diagnostics)


def results(model, level="heavy") -> dict:
    got = build(model, level=level)
    assert not [d for d in got.diagnostics if d.level == "error"], got.diagnostics
    return {c.name: c for c in got.checks}


def one(model):
    (check,) = results(model).values()
    return check


def refused(model, words) -> None:
    got = build(model, level="heavy")
    said = [*(c.message for c in got.checks if not c.passed),
            *(d.message for d in got.diagnostics if d.level == "error")]
    assert any(words in m for m in said), said


# --- at rest and in a sim -------------------------------------------------------------------------------------------


def test_a_voltage_is_held_to_its_limit_over_what_each_value_may_be(by_hand):
    assert one(Divider()).passed and not straddles(Divider())
    tight = {"at_least": 1.99 * V, "at_most": 2.01 * V}
    assert straddles(made(Divider, asks=tight)()) and not straddles(made(Divider, asks=tight, within=0.0)())
    assert "2 (1.967 to 2.034) V" in one(made(Divider, asks=tight)()).message
    assert not one(made(Divider, asks={"at_least": 2.04 * V})()).passed


def test_a_sim_says_what_a_supply_gives_and_whether_a_switch_is_on(by_hand):
    class Switched(Divider):
        def build(self):
            super().build()
            self.key = circuit.Switch(ohms=1.0)
            self.lamp = circuit.Resistor(ohms=99.0)
            connect(self.supply.plus, self.key.a)
            connect(self.key.b, self.lamp.a)
            connect(self.lamp.b, self.ground.pin)
            limit(self.lamp.a, "voltage", at_least=10 * V)

        def sims(self):
            yield Sim("flat", given(self.supply, emf=9 * V))
            yield Sim("off", given(self.key, closed=0))
    said = " | ".join(c.message for c in results(Switched()).values() if not c.passed)
    assert "flat" in said and "off" in said and "1.5" in said and "8.91" in said, said


@pytest.mark.parametrize("bears, wrong", [
    ({"most_volts": 11 * V}, "peak_volts"), ({"most_amps": 0.3 * A}, "peak_amps"), ({"most_watts": 3 * W}, "heat"),
    ({"most_volts": 13 * V, "most_amps": 0.4 * A, "most_watts": 5 * W}, None),
])
def test_what_a_component_bears_is_held(by_hand, bears, wrong):
    class Rig(Assembly):
        def build(self):
            self.board = made(Board, more=bears)()
    failed = [c.message for c in results(Rig()).values() if not c.passed]
    assert len(failed) == (wrong is not None) and all("hot" in m for m in failed), failed


def test_two_circuits_with_one_ground_are_solved_apart(by_hand):
    class Two(Divider):
        def build(self):
            super().build()
            self.other, self.load = circuit.Supply(volts=5 * V), circuit.Resistor(ohms=10.0)
            connect(self.other.plus, self.load.a)
            connect(self.other.minus, self.load.b, self.ground.pin)
    assert one(Two()).passed
    assert {len(case.elements) for case in by_hand} == {3, 2}


# --- what it warms ---------------------------------------------------------------------------------------------------


class Warm(Assembly):
    celsius = (25, 25)

    def build(self):
        self.board = made(Board, celsius=self.celsius)()

    def checks(self):
        yield thermal.network(ambient=25)
        yield circuit.temps_ok(name="as warm as solved")


def test_a_circuit_s_heat_warms_its_part_and_the_warmth_is_held_to_what_was_solved(by_hand):
    check = results(Warm())["as warm as solved"]
    assert not check.passed and check.code == "circuit-warmth" and check.measured > 60
    assert results(made(Warm, celsius=(20, check.measured + 5))())["as warm as solved"].passed


def test_a_cable_of_the_design_is_a_resistance_in_its_circuit(by_hand):
    class Wired(Assembly):
        def build(self):
            self.src, self.load = Src(), Load(amps=1 * A).at(300 * mm, 0 * mm, 0 * mm)
            self.feed = Cable("CF9_4X05", ends=(self.src.dc_out, self.load.dc_in))
            self.supply, self.wire = circuit.Supply(volts=24 * V), circuit.Lead(of=self.feed)
            self.draw, self.ground = circuit.Resistor(ohms=12.0), circuit.Ground()
            connect(self.supply.plus, self.wire.a)
            connect(self.wire.b, self.draw.a)
            connect(self.draw.b, self.supply.minus, self.ground.pin)
            limit(self.draw.a, "voltage", at_least=23.97 * V)
    refused(Wired(), "draw.a")
    lead = next(e for e in by_hand[0].elements if e.cable)
    assert 0.01 < lead.value < 0.1  # 0.3m of 0.5mm², out and back


def divider_project(folder):
    (folder / "project.toml").write_text('[project]\nprocess = "none"\n')
    (folder / "divider.py").write_text("""from aicad import Assembly, V, connect
from aicad.kits import circuit


class Divider(Assembly):
    def build(self):
        self.supply, self.ground = circuit.Supply(volts=12 * V), circuit.Ground()
        self.top, self.low = circuit.Resistor(ohms=10e3), circuit.Resistor(ohms=2e3)
        connect(self.supply.plus, self.top.a)
        connect(self.top.b, self.low.a)
        connect(self.low.b, self.supply.minus, self.ground.pin)
""")
    return folder


def test_analyse_prints_a_circuit_no_check_asks_for(by_hand, tmp_path):
    """What it writes is read with every fallback of what it reads itself (a supply's volts), asked for by name or not."""
    out = analyse("divider.py", divider_project(tmp_path))
    assert not out.errors
    said = "\n".join(text_lines(out))
    assert "low.a" in said and "peak_amps[thing] A" in said and "heat[" in said, said


# --- wrong inputs ----------------------------------------------------------------------------------------------------


def test_a_loose_pin_and_a_circuit_with_no_ground_are_refused(by_hand):
    class Loose(Divider):
        def build(self):
            super().build()
            self.spare = circuit.Resistor(ohms=5.0)
            connect(self.spare.a, self.low.a)

    class Afloat(Assembly):
        def build(self):
            self.supply, self.load = circuit.Supply(volts=5 * V), circuit.Resistor(ohms=5.0)
            connect(self.supply.plus, self.load.a)
            connect(self.supply.minus, self.load.b)
            limit(self.load.a, "voltage", at_most=6 * V)
    refused(Loose(), "spare.b is joined to nothing")
    refused(Afloat(), "circuit.Ground")
    assert not by_hand


@pytest.mark.parametrize("make, words", [
    (lambda: circuit.Resistor(), "ohms="),
    (lambda: circuit.Resistor(ohms=5.0, within=5), "a share"),
    (lambda: circuit.Capacitor(farads=-1.0), "farads="),
    (lambda: circuit.CurrentDraw(), "amps="),
    (lambda: circuit.Diode(drop=0.7 * V), "amps="),
    (lambda: circuit.Diode(drop=0.7 * V, amps=1 * A, within=0.1), "would do nothing"),
    (lambda: circuit.Device(pins=("a", "b"), model="X", text=".subckt X a b\n.ends", within=0.1), "values="),
    (lambda: circuit.Device(pins=("a", "b"), model="X", text=".subckt X a b\n.ends", values={"RS": 1.0}), "does not take RS"),
    (lambda: circuit.Resistor(ohms=circuit.Between(3.0, 2.0, 4.0)), "its least"),
    (lambda: circuit.Resistor(ohms=circuit.Between(1.0, 2.0, 4.0), within=0.1), "two ranges"),
    (lambda: circuit.Capacitor(farads=1e-6, begins=12), "begins="),
    (lambda: circuit.Inductor(henries=1e-6, falls=((5 * A, 0.7), (3 * A, 0.5))), "falls="),
    (lambda: circuit.Inductor(henries=1e-6, turns=20), "core="),
    (lambda: circuit.Inductor(henries=1e-6, turns=20, core=circuit.T106_26), "leave out henries="),
    (lambda: circuit.Supply(volts=5 * V, wave="square"), "SquareWave"),
    (lambda: circuit.Lead(of="feed"), "a cable of the design"),
    (lambda: circuit.Device(pins=("a", "b"), kind="diode", model="DX", text=".model DY D()"), "no .model DX"),
    (lambda: circuit.Device(pins=("a", "b"), model="X", text=".subckt X a b\n.ends\n.include /etc/passwd"), "/etc/passwd"),
    (lambda: circuit.Device(pins=("a", "b"), model="X", text=".subckt X a b\n.ends\n.control\nshell ls\n.endc"), ".control"),
])
def test_a_component_said_wrongly_is_refused(make, words):
    class Rig(Assembly):
        def build(self):
            self.it = make()
    refused(Rig(), words)


def test_waves_are_checked_where_they_are_made():
    for wrong in ({"on": 1.0}, {"edge": 0.6 * s}, {"every": 5}, {"after": 1 * s}, {"after": 0.4995 * s}):
        with pytest.raises(ModelError):
            circuit.SquareWave(**{"every": 1 * s, **wrong})


def test_starts_ok_is_told_what_it_can_hold():
    rig = Divider()
    rig.record()
    for subject, how, words in ((rig.low, {"at_least": 1 * A}, "the most amps in it"), (rig.low.a, {}, "at_least="),
                                (rig, {"never_over": 1 * A}, "takes a pin")):
        with pytest.raises(ModelError, match=words):
            circuit.starts_ok(subject, by=1 * s, **how)


def test_what_a_circuit_loses_is_all_but_what_its_loads_take(by_hand):
    """12V over 2k and 10k: a sixth of it is lost in the 2k."""
    class Feed(Divider):
        asks = {"at_most": 12 * V}
        how = {}

        def checks(self):
            yield circuit.loses_ok(self.top, **self.how, name="losses")
    for how, holds in (({"at_most": 0.0021 * W}, True), ({"at_most": 0.0019 * W}, False), ({"efficiency": 0.83}, True),
                       ({"efficiency": 0.8334}, False)):
        check = results(made(Feed, how=how)())["losses"]
        assert check.passed is holds and check.code == (None if holds else "circuit-losses"), check.message
    assert "0.002W" in check.message and "83.3% efficient (83.1% to 83.6%)" in check.message, check.message


def test_a_value_s_ends_need_not_be_even(by_hand):
    class Uneven(Divider):
        def build(self):
            super().build()
            self.more = circuit.Resistor(ohms=circuit.Between(1e3, 2e3, 6e3))
            connect(self.more.a, self.supply.plus)
            connect(self.more.b, self.ground.pin)
            limit(self.more, "peak_amps", at_most=0.011 * A)
    check = next(c for c in results(Uneven()).values() if "more" in c.message)
    assert "0.006" in check.message and "0.002" in check.message and "0.012" in check.message, check.message


def test_a_core_gives_up_what_its_maker_says():
    core = circuit.T106_26
    amps = 50 * 64.9 / (0.4 * np.pi / 0.1 * 20)
    assert core.share(20, amps) == pytest.approx(0.552, abs=1e-3)
    assert core.loss.density(0.014, 1e5) == pytest.approx(83, rel=5e-3)


def test_without_ngspice_the_check_fails_and_says_how_to_get_it(monkeypatch, ngspice):
    monkeypatch.setattr("aicad.analysis.program.shutil.which", lambda name: None)
    check = one(Divider())
    assert not check.passed and check.code == "program-missing" and "apt install ngspice" in check.message


def test_without_ngspice_analyse_says_so_and_still_gives_the_rest(monkeypatch, ngspice, tmp_path):
    monkeypatch.setattr("aicad.analysis.program.shutil.which", lambda name: None)
    out = analyse("divider.py", divider_project(tmp_path))
    assert [r.code for r in out.results] == ["program-missing"] and not out.errors


# --- the real program ------------------------------------------------------------------------------------------------


@real
def test_ngspice_says_the_same_as_the_sum_by_hand(ngspice):
    low, high = 12 * 1980 / 12080, 12 * 2020 / 11920
    for by, crosses in ((1e-4, False), (-1e-4, True)):
        asks = {"at_least": (low - by) * V, "at_most": (high + by) * V}
        assert straddles(made(Divider, asks=asks)()) is crosses


class Filtered(Assembly):
    """A square wave on a resistor and a capacitor."""

    wave = circuit.SquareWave(every=0.001 * s, on=0.4)

    def build(self):
        self.signal = circuit.Supply(volts=5 * V, wave=self.wave)
        self.r, self.c, self.ground = circuit.Resistor(ohms=1e3), circuit.Capacitor(farads=1e-6), circuit.Ground()
        connect(self.signal.plus, self.r.a)
        connect(self.r.b, self.c.a)
        connect(self.c.b, self.signal.minus, self.ground.pin)


@real
def test_a_voltage_that_swings_is_not_held_by_its_mean(ngspice):
    def held(facet, **asks):
        def build_(self):
            Filtered.build(self)
            limit(self.c.a, facet, **asks)
        return one(made(Filtered, build=build_)())
    mean = held("voltage", at_most=2.1 * V)
    assert not mean.passed and "voltage_least" in mean.message, mean.message
    assert not held("voltage_most", at_most=2.1 * V).passed
    assert held("voltage_most", at_most=3.0 * V).passed


@real
def test_a_start_is_held_by_when_and_by_how_much(ngspice):
    class Starts(Filtered):
        wave = None

        def checks(self):
            yield circuit.starts_ok(self.c.a, by=0.003 * s, at_least=4.7 * V, never_over=5.01 * V, name="in time")  # 5(1-e^-3)
            yield circuit.starts_ok(self.c.a, by=0.002 * s, at_least=4.7 * V, name="too soon")
            yield circuit.starts_ok(self.c, by=0.003 * s, never_over=0.0051 * A, name="inrush")
            yield circuit.starts_ok(self.c, by=0.003 * s, never_over=0.0049 * A, name="less inrush")
    got = results(Starts())
    assert {n: c.passed for n, c in got.items()} == {"in time": True, "too soon": False, "inrush": True, "less inrush": False}
    assert got["too soon"].measured.value == pytest.approx(5 * (1 - np.exp(-2)), rel=2e-3)
    assert got["too soon"].code == got["less inrush"].code == "circuit-start"
