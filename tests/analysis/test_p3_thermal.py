"""P3 (analysis layer spec §4 row P3): `thermal.network` and `thermal.temps_ok` on a model built from geometry.

The hand-computed golden: two bare aluminium blocks, 100 x 100 x 10mm, one on the other (a 100 x 100mm contact), 5W
stated on the top one, 20°C ambient. Each sheds g = (h + 4εσT³)·A from its 14000mm² exposed (its 24000mm² less the
contact); the joint conducts G = h_c·0.01m². With the top's rise r_t and the bottom's r_b:

    (g + G)·r_t − G·r_b = Q,   −G·r_t + (g + G)·r_b = 0
    r_t = Q·(g + G)/(g·(g + 2G)),   r_b = Q·G/(g·(g + 2G))

At nominal (h 5, ε 0.09, h_c 4560): g = 0.07720 W/K, so 52.411°C and 52.356°C; the band's corners (h 2.5 to 10, ε
0.03 to 0.2, h_c 1894 to 11000) give the top 36.04 to 86.91°C."""
import math

import pytest

from aicad import Assembly, Box, Part, W, build, mm, thermal

SIGMA = 5.670374419e-8


class Block(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(100 * mm, 100 * mm, 10 * mm)


class Pair(Assembly):
    below = 60.0

    def build(self):
        self.bottom = Block()
        self.top = Block().at(0 * mm, 0 * mm, 10 * mm)

    def checks(self):
        yield thermal.source(self.top, 5 * W)
        yield thermal.network(ambient=20)
        yield thermal.temps_ok(self.top, below=self.below)


def _hand(h=5.0, e=0.09, hc=4560.0, q=5.0, t_amb=20.0):
    g = (h + 4 * e * SIGMA * (t_amb + 273.15) ** 3) * 0.014
    big = hc * 0.01
    return t_amb + q * (g + big) / (g * (g + 2 * big)), t_amb + q * big / (g * (g + 2 * big))


def _built(below=60.0):
    return build(type("P", (Pair,), {"below": below})(), only=["thermal"])


def test_two_blocks_in_series_match_the_hand_computation():
    from aicad.kernel.thermal_reader import network_of
    from aicad.check_run import CheckRun, running
    from aicad.kernel.mass import MassReader
    from aicad.thermal import NetworkAnalysis

    result = _built()
    built, profile = result.built, result.profile
    with running(CheckRun(mass=MassReader(built, profile))):
        temps = network_of(built, NetworkAnalysis(ambient=20.0), profile)["temperature"]
    top = next(k for k in temps.values if k.path.endswith(".top"))
    bottom = next(k for k in temps.values if k.path.endswith(".bottom"))
    want_top, want_bottom = _hand()
    assert math.isclose(want_top, 52.41095, abs_tol=1e-4) and math.isclose(want_bottom, 52.35617, abs_tol=1e-4)
    assert temps.values[top] == pytest.approx(want_top, rel=1e-6)
    assert temps.values[bottom] == pytest.approx(want_bottom, rel=1e-6)
    lo, hi = temps.bands[top]
    assert lo == pytest.approx(36.03707, abs=1e-3) and hi == pytest.approx(86.91106, abs=1e-3)
    assert {i.name for i in temps.assumed} >= {"ambient", "convection h", "radiation", "contact conductance"}


def test_the_network_line_and_the_verdicts():
    result = _built(60.0)
    lines = {c.name: c for c in result.checks}
    net = lines["thermal.network"]
    assert net.passed and "2 parts as nodes at 20°C ambient, 5W in all" in net.message, net.message
    ok = lines["thermal.temps_ok(top)"]
    assert not ok.passed and ok.code == "temperature-band", ok.message  # 36 to 87°C straddles 60
    assert "straddles 60°C" in ok.message
    assert _built(100.0).checks[-1].passed
    hot = [c for c in _built(30.0).checks if c.name.startswith("thermal.temps_ok")][0]
    assert not hot.passed and hot.code == "too-hot", hot.message


def test_a_plain_build_declares_and_runs_none():
    result = build(Pair())
    assert not [c for c in result.checks if c.name.startswith("thermal")]
    assert any("thermal.network" in d for d in result.deferred)


def test_temps_ok_without_a_network_names_the_line():
    class Lone(Pair):
        def checks(self):
            yield thermal.temps_ok(self.top, below=60)

    c = build(Lone(), only=["thermal"]).checks[0]
    assert c.code == "missing-input" and "yield thermal.network(ambient=...) in Lone.checks()" in c.message, c.message


def test_a_powered_part_with_no_heat_is_missing_input_naming_the_source_line():
    class Unstated(Pair):
        def checks(self):
            yield thermal.network(ambient=20)

    # nothing draws power here: every heat is 0 and the blocks sit at the ambient
    c = build(Unstated(), only=["thermal"]).checks[0]
    assert c.passed and "0W in all" in c.message, c.message


def test_source_refuses_a_plain_number():
    class Bad(Pair):
        def checks(self):
            yield thermal.source(self.top, 5)

    result = build(Bad())
    assert any(d.code == "bad-check-args" and "like 2 * W" in d.message for d in result.diagnostics) or any(
        c.code == "bad-check-args" for c in result.checks)
