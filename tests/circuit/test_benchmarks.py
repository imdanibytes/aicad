"""ngspice, a separate program, as the circuit kit asks it, against closed forms and sums of its own. Skipped where it is not
installed."""
import math
import shutil
from dataclasses import replace

import numpy as np
import pytest
from scipy.integrate import solve_ivp
from scipy.optimize import brentq

from aicad.analysis.facets import AnalysisError
from aicad.analysis.program import ProgramError
from aicad.kits.circuit import spice_run
from aicad.kits.circuit.components import BOLTZMANN, CircuitElement
from aicad.kits.circuit.cores import T106_26, coil_by, coil_on
from aicad.kits.circuit.spice_run import CircuitCase
from aicad.kits.circuit.spread import ValueRange, solve_over

pytestmark = pytest.mark.skipif(shutil.which("ngspice") is None, reason="needs ngspice")
AB = ("a", "b")


def resistor(ohms, **more):
    return CircuitElement("r", "resistor", AB, ohms, **more)


def supply(volts, **more):
    return CircuitElement("s", "supply", ("plus", "minus"), volts, **more)


def capacitor(farads, **more):
    return CircuitElement("c", "capacitor", AB, farads, **more)


def inductor(henries, **more):
    return CircuitElement("l", "inductor", AB, henries, **more)


def device(letter, name, text, pins=AB, settings=""):
    return CircuitElement("d", "device", pins, model=(letter, name, settings, text))


def square(period, on, edge, after=0.0):
    return "square", period, edge, on * period - edge, after


def case(*placed, celsius=25.0):
    """Each `(element, the junctions of its pins)`."""
    return CircuitCase(tuple(e for e, _ in placed), tuple(at for _, at in placed), celsius)


def solved(circuit, *ranges, **how):
    return solve_over(circuit, ranges, **how).value


def test_a_divider_over_what_its_resistors_may_be():
    got = solved(case((supply(12.0, ohms=0.5), (1, 0)), (resistor(1000.0), (1, 2)), (resistor(500.0), (2, 0))),
                 ValueRange(0, 11.0, 13.0), ValueRange(1, 990.0, 1010.0), ValueRange(2, 495.0, 505.0))
    assert got.figures[2] == pytest.approx(12 * 500 / 1500.5)
    assert got.low[2] == pytest.approx(11 * 495 / (495 + 1010.5))
    assert got.high[2] == pytest.approx(13 * 505 / (505 + 990.5))
    assert [got.nominal.heat(i) for i in range(3)] == pytest.approx([(12 / 1500.5) ** 2 * r for r in (0.5, 1000, 500)])


@pytest.mark.parametrize("celsius", [25.0, 85.0])
def test_a_diode_drops_what_shockley_s_law_says(celsius):
    leak, n, ohms = 1e-9, 1.8, 330.0
    diode = device("D", "DX", ".model DX D(IS=1e-9 N=1.8 TNOM=25 EG=1.11 XTI=3)")
    got = solved(case((supply(5.0), (1, 0)), (resistor(ohms), (1, 2)), (diode, (2, 0)), celsius=celsius))
    now, was = celsius + 273.15, 298.15
    leak *= (now / was) ** (3 / n) * math.exp((now / was - 1) * 1.11 / (n * BOLTZMANN * now))
    drop = brentq(lambda v: (5 - v) / ohms - leak * math.expm1(v / (n * BOLTZMANN * now)), 0, 5)
    assert got.figures[2] == pytest.approx(drop, abs=1e-3)
    assert got.nominal.heat(2) == pytest.approx(drop * (5 - drop) / ohms, rel=1e-3)


def test_a_transistor_that_pulls_a_load_down():
    """The square law, saturated: i = K/2 (vgs - vto)²."""
    fet = device("M", "FET", ".model FET NMOS(VTO=2 KP=0.05 LAMBDA=0 TNOM=25)", ("drain", "gate", "source", "bulk"), "W=1 L=1")
    got = solved(case((supply(12.0), (1, 0)), (supply(3.0), (2, 0)), (resistor(200.0), (1, 3)), (fet, (3, 2, 0, 0))))
    assert got.figures[3] == pytest.approx(12 - 200 * 0.025, rel=1e-4)
    assert got.nominal.heat(3) == pytest.approx(7 * 0.025, rel=1e-4)


def test_a_filtered_square_wave_s_ripple():
    """A capacitor charged through a resistor for the share d of T, and let out for the rest, between two exponentials."""
    volts, ohms, farads, period, on = 5.0, 1000.0, 1e-6, 1e-3, 0.3
    got = solved(case((supply(volts, wave=square(period, on, 1e-7)), (1, 0)), (resistor(ohms), (1, 2)), (capacitor(farads), (2, 0))))
    tau = ohms * farads
    most = volts * (1 - math.exp(-on * period / tau)) / (1 - math.exp(-period / tau))
    mean, low, high, swing = (got.figures[k * 3 + 2] for k in range(4))
    assert mean == pytest.approx(on * volts, rel=2e-3)
    assert swing == pytest.approx(most * (1 - math.exp(-(1 - on) * period / tau)), rel=5e-3)
    assert high == pytest.approx(most, rel=5e-3) and low == pytest.approx(most * math.exp(-(1 - on) * period / tau), rel=5e-3)


def test_a_sine_warms_a_resistor_by_half_of_its_peak():
    got = solved(case((supply(17.0, wave=("sine", 0.02, 0.0, 0.0, 0.0)), (1, 0)), (resistor(50.0), (1, 0))))
    assert got.nominal.heat(1) == pytest.approx(17**2 / 2 / 50, rel=1e-3)
    assert got.figures[1] == pytest.approx(0, abs=0.02) and got.figures[5] == pytest.approx(17, rel=1e-3)


def test_a_rectifier_s_ripple_and_inrush():
    """Against the same equation solved by scipy: C dv/dt = i(diode) - v/R."""
    leak, n, ohms, farads, load, period = 1e-9, 1.8, 0.5, 1e-3, 40.0, 0.02
    diode = device("D", "DX", ".model DX D(IS=1e-9 N=1.8 TNOM=25)")
    got = solved(case((supply(17.0, ohms=ohms, wave=("sine", period, 0.0, 0.0, 0.0)), (1, 0)), (diode, (1, 2)),
                      (capacitor(farads), (2, 0)), (resistor(load), (2, 0))))
    vt = n * BOLTZMANN * 298.15

    def through(t, v):
        over = 17 * math.sin(2 * math.pi * t / period) - v
        if over <= 0:
            return 0.0
        return brentq(lambda i: vt * math.log1p(i / leak) + i * ohms - over, 0, over / ohms)
    run = solve_ivp(lambda t, v: [(through(t, v[0]) - v[0] / load) / farads], (0, 0.3), [15.0], max_step=1e-4, rtol=1e-7,
                    t_eval=np.linspace(0.28, 0.3, 401))
    assert (got.figures[5], got.figures[8]) == pytest.approx((run.y.min(), run.y.max()), rel=5e-3)
    assert np.abs(got.nominal.amps[1]).max() == pytest.approx(max(map(through, run.t, run.y[0])), rel=2e-2)


def test_a_buck_converter_gives_its_share_of_the_supply():
    """What a coil's volts come to over a period is nothing: the output is the input's share, less what the coil's wire drops."""
    diode = device("D", "DS", ".model DS D(IS=1e-6 N=1.05)")
    got = solved(case((supply(12.0, ohms=0.01, wave=square(1e-5, 0.4, 5e-8)), (1, 0)), (diode, (0, 1)),
                      (inductor(47e-6, ohms=0.05), (1, 2)), (capacitor(1e-4, ohms=0.02), (2, 0)), (resistor(5.0), (2, 0))))
    assert got.figures[2] == pytest.approx(0.4 * 12 * 5 / 5.06, rel=2e-3)
    ripple = 12 * 0.4 * 0.6 * 1e-5 / 47e-6  # the coil's current, peak to peak
    amps = got.nominal.amps[2][0]
    assert amps.max() - amps.min() == pytest.approx(ripple, rel=2e-2)


def bucked(coil, amps, volts=12.0, on=0.4, period=1e-5, henries=47e-6):
    """A supply that is `on` and off, a coil and a load that takes `amps`: the coil's current over a period."""
    got = solved(case((supply(volts, wave=square(period, on, 5e-9)), (1, 0)), (inductor(henries, ohms=0.05, coil=coil), (1, 2)),
                      (capacitor(1e-4, ohms=0.02), (2, 0)), (CircuitElement("d", "draw", ("plus", "minus"), amps), (2, 0))))
    return got.nominal


@pytest.mark.parametrize("amps", [2.0, 5.0])
def test_a_coil_that_gives_up_inductance_ripples_by_as_much(amps):
    """Half of it left at 8A, evenly: the flux at i is L(i - i²/32), and the volts on it swing that by V·d·(1-d)·T."""
    got = bucked(coil_by(((8.0, 0.5),)), amps).amps[1][0]
    swing = 12 * 0.4 * 0.6 * 1e-5 / 47e-6

    def flux(i):
        return i - i * i / 32
    assert flux(got.max()) - flux(got.min()) == pytest.approx(swing, rel=1e-2)
    assert got.max() - got.min() == pytest.approx(swing / (1 - amps / 16), rel=2e-2)


def test_a_core_s_loss_is_its_maker_s_curve_at_the_swing_the_circuit_gives_it():
    turns, henries = 23, 93e-9 * 23**2
    coil = coil_on(T106_26, turns)
    got = bucked(coil, 2.0, henries=henries)
    gauss = 12 * 0.4 * 0.6 * 1e-5 / 2 / (turns * 65.9e-6) * 1e4
    density = 1e5 / (1e9 / gauss**3 + 1.1e8 / gauss**2.3 + 1.9e6 / gauss**1.65) + 1.9e-13 * 1e10 * gauss**2
    assert got.core_heat(1) == pytest.approx(density * 4.28e-3, rel=2e-2)
    assert got.heat(1) - got.core_heat(1) == pytest.approx(0.05 * got.mean(got.amps[1][0] ** 2))


def test_a_coil_past_what_its_curve_is_known_to_is_no_answer():
    unsettled(case((supply(12.0, wave=square(1e-5, 0.4, 5e-8)), (1, 0)), (inductor(47e-6, ohms=0.05, coil=coil_by(((3.0, 0.8),))), (1, 2)),
                   (capacitor(1e-4, ohms=0.02), (2, 0)), (CircuitElement("d", "draw", ("plus", "minus"), 4.0), (2, 0))), "its curve is known to")


def test_a_circuit_that_feeds_itself_is_running_or_off_by_where_it_begins():
    """A switch that its own output holds closed: over 2V it is 10 ohm, under that it is open."""
    held = ".subckt SELF a b\nB1 a b I=(V(a,b)/10)*(0.5+0.5*tanh((V(b)-2)*20))\n.ends"

    def out(begins):
        got = solved(case((supply(12.0, wave=square(1e-4, 0.5, 1e-7)), (1, 0)), (device("X", "SELF", held), (1, 2)),
                          (capacitor(1e-4, begins=begins), (2, 0)), (resistor(100.0), (2, 0))))
        return got.figures[2]
    assert out(None) == pytest.approx(0, abs=0.05) and out(6.0) == pytest.approx(6 * 100 / 110, rel=2e-2)


@pytest.mark.parametrize("after", [0.0, 0.3, 0.8])
def test_a_wave_that_begins_late_is_on_when_it_says(after):
    """Two of one period on one resistor: they overlap by what their places say, one of them on as the period begins."""
    period = 1e-4
    got = solved(case((supply(5.0, wave=square(period, 0.4, 1e-7)), (1, 0)), (supply(5.0, wave=square(period, 0.4, 1e-7, after * period)), (2, 1)),
                      (resistor(10.0), (2, 0))))
    both = {0.0: 0.4, 0.3: 0.1, 0.8: 0.2}[after]
    assert got.nominal.heat(2) == pytest.approx((100 * both + 25 * (0.8 - 2 * both)) / 10, rel=1e-2)
    assert got.figures[2] == pytest.approx(4.0, rel=5e-3)


def test_a_model_s_own_value_has_a_range():
    fet = CircuitElement("d", "device", AB, model=("X", "OHMS", "", ".subckt OHMS a b params: RS=1\nR1 a b {RS}\n.ends"), values=(("RS", 2.0),))
    got = solved(case((supply(10.0, ohms=1.0), (1, 0)), (fet, (1, 0))), ValueRange(1, 1.0, 4.0, "RS"), ValueRange(0, 0.5, 1.0, "ohms"))
    assert (got.low[1], got.figures[1], got.high[1]) == pytest.approx((5.0, 20 / 3, 40 / 4.5))


def test_a_coil_and_a_capacitor_ring_as_they_start():
    """A lightly damped circuit's first overshoot: 1 + exp(-πζ/√(1-ζ²))."""
    henries, farads, ohms = 1e-3, 1e-6, 4.0
    damping = ohms / 2 * math.sqrt(farads / henries)

    def read(got):
        return np.array([got.volts[2].max(), got.times[got.volts[2].argmax()]])
    got = solved(case((supply(10.0), (1, 0)), (inductor(henries, ohms=ohms), (1, 2)), (capacitor(farads), (2, 0))),
                 over=1e-3, read=read, scale=read)
    assert got.figures[0] == pytest.approx(10 * (1 + math.exp(-math.pi * damping / math.sqrt(1 - damping**2))), rel=3e-3)
    assert got.figures[1] == pytest.approx(math.pi * math.sqrt(henries * farads / (1 - damping**2)), rel=2e-2)


def unsettled(circuit, words, **how):
    with pytest.raises(ProgramError, match=words) as err:
        solved(circuit, **how)
    assert err.value.code == "program-unsettled", err.value
    return str(err.value)


def test_a_circuit_with_no_answer_is_none():
    between = case((supply(5.0), (1, 0)), (CircuitElement("near", "capacitor", AB, 1e-6), (1, 2)), (CircuitElement("far", "capacitor", AB, 1e-6), (2, 0)))
    assert "node far" in unsettled(between, "singular matrix")  # in the design's words
    unsettled(case((supply(5.0), (1, 0)), (supply(6.0), (1, 0))), "singular matrix")
    # an uncharged capacitor straight on a supply takes any current at all
    unsettled(case((supply(5.0), (1, 0)), (capacitor(1e-4), (1, 0))), "steps are half as long", over=1e-3)


def test_one_that_is_still_ringing_is_no_answer(monkeypatch):
    monkeypatch.setattr(spice_run, "MOST", 16)
    ringing = case((supply(5.0, wave=square(1e-5, 0.5, 1e-7)), (1, 0)), (inductor(1e-3, ohms=0.01), (1, 2)),
                   (capacitor(1e-5, ohms=0.001), (2, 0)), (resistor(1e4), (2, 0)))
    unsettled(ringing, "a capacitor or an inductor keeps|from one half")


@pytest.mark.parametrize("wrong", [
    lambda i, e: [f"R{i} p{i}_0 p{i}_1 {e.value * 1.05}"],  # another value than the design's
    lambda i, e: [f"R{i} p{i}_0 p{i}_1 {e.value}", f"RX{i} p{i}_0 0 1e4"],  # a path the design has not
])
def test_a_netlist_that_says_something_else_is_no_answer(monkeypatch, wrong):
    lines = spice_run._lines
    monkeypatch.setattr(spice_run, "_lines", lambda i, e, *rest: wrong(i, e) if e.kind == "resistor" else lines(i, e, *rest))
    unsettled(case((supply(5.0), (1, 0)), (resistor(100.0), (1, 2)), (resistor(200.0), (2, 0))), "its own law|does not add up")


def test_a_model_ngspice_cannot_read_is_a_failure():
    with pytest.raises(ProgramError) as err:
        solved(case((supply(5.0), (1, 0)), (device("X", "AMP", ".subckt AMP a b\nX1 a b NOPE\n.ends"), (1, 0))))
    assert err.value.code == "program-failed"


def test_what_a_model_holds_that_ngspice_does_not_know_is_said():
    diode = device("D", "DX", ".model DX D(IS=1e-9 VPK=40)")
    got = solved(case((supply(5.0), (1, 0)), (resistor(100.0), (1, 2)), (diode, (2, 0))))
    assert got.left_out == "vpk"


def test_two_models_of_one_name_are_refused():
    placed = [(device("D", "DX", f".model DX D(IS={leak})"), (1, 0)) for leak in (1e-9, 1e-12)]
    with pytest.raises(AnalysisError, match="two different models are called DX"):
        solved(case((supply(0.5), (1, 0)), *placed))


def test_waves_that_never_meet_are_refused():
    both = case((supply(5.0, wave=square(1e-3, 0.5, 1e-6)), (1, 0)), (supply(5.0, wave=square(1.2345678e-3, 0.5, 1e-6)), (2, 0)),
                (resistor(100.0), (1, 2)))
    with pytest.raises(AnalysisError, match="come round together"):
        solved(both)


def test_a_steady_draw_takes_its_amps_until_the_voltage_is_gone():
    def over(ohms):
        return solved(case((supply(12.0, ohms=ohms), (1, 0)), (CircuitElement("d", "draw", ("plus", "minus"), 0.5, heats=0.2), (1, 0))))
    got = over(2.0)
    assert got.figures[1] == pytest.approx(11.0) and got.nominal.heat(1) == pytest.approx(0.2 * 5.5)
    assert over(100.0).figures[1] == pytest.approx(12 / (1 + 100 * 0.5 * 10), rel=1e-4)  # under 0.1V: 5 S


def test_a_converter_with_edges_of_nanoseconds():
    """What steps at a wave's pace pass over: a diode with a capacitance of its own, switched in 3ns of 7µs."""
    diode = device("D", "DX", ".model DX D(IS=4e-7 N=1.05 TNOM=25 CJO=1e-10)")
    got = solved(case((supply(12.0, ohms=0.005, wave=square(7e-6, 0.44, 3e-9)), (1, 0)), (diode, (0, 1)),
                      (inductor(17e-6, ohms=0.05), (1, 2)), (capacitor(1.4e-5, ohms=0.02), (2, 0)), (resistor(20.0), (2, 0))))
    assert got.figures[2] == pytest.approx(0.44 * 12 * 20 / 20.05, rel=3e-3)


def test_a_capacitor_of_another_size_is_caught_in_a_wave(monkeypatch):
    lines = spice_run._lines
    monkeypatch.setattr(spice_run, "_lines", lambda i, e, *rest: lines(
        i, replace(e, value=e.value * 1.1) if e.kind == "capacitor" else e, *rest))
    unsettled(case((supply(5.0, wave=square(1e-3, 0.5, 1e-6)), (1, 0)), (resistor(1000.0), (1, 2)), (capacitor(1e-6), (2, 0))),
              "its own law")
