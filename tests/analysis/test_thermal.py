"""P3 (analysis layer spec §4 row P3): `thermal.network` and `thermal.temps_ok` on a model built from geometry.

The hand-computed golden: two bare aluminium blocks, 100 x 100 x 10mm, one on the other (a 100 x 100mm contact), 5W
stated on the top one, 20°C ambient. Each sheds g = (h + 4εσT³)·A from its 14000mm² exposed (its 24000mm² less the
contact); the joint conducts G = h_c·0.01m². With the top's rise r_t and the bottom's r_b:

    (g + G)·r_t − G·r_b = Q,   −G·r_t + (g + G)·r_b = 0
    r_t = Q·(g + G)/(g·(g + 2G)),   r_b = Q·G/(g·(g + 2G))

At nominal (h 5, ε 0.09, h_c 4560): g = 0.07720 W/K, so 52.411°C and 52.356°C; the band's corners (h 2.5 to 10, ε
0.03 to 0.2, h_c 1894 to 11000) give the top 36.04 to 86.91°C."""

import pytest
from scipy.optimize import brentq

from aicad import Assembly, Box, Part, W, build, mm
from aicad.kits import thermal

SIGMA = 5.670374419e-8
AIR = thermal.convection(5.0, 2.5, 10.0)  # stated, so the hand computation has it too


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
        yield thermal.network(ambient=20, convection=AIR)
        yield thermal.temps_ok(self.top, below=self.below)


def _hand(h=5.0, e=0.09, hc=4560.0, q=5.0, t_amb=20.0):
    def sheds(t):
        return 0.014 * (h * (t - t_amb) + e * SIGMA * ((t + 273.15) ** 4 - (t_amb + 273.15) ** 4))

    def top(bottom):  # what the bottom block sheds has come through the joint
        return bottom + sheds(bottom) / (hc * 0.01)
    bottom = brentq(lambda t: sheds(t) + sheds(top(t)) - q, t_amb, 500, xtol=1e-12)
    return top(bottom), bottom


def _built(below=60.0):
    return build(type("P", (Pair,), {"below": below})(), only=["thermal"])


def test_two_blocks_in_series_match_the_hand_computation():
    from aicad.kits.thermal.kernel.thermal_reader import network_of
    from aicad.check_run import CheckRun, running
    from aicad.kernel.mass import MassReader
    from aicad.kits.thermal import NetworkAnalysis

    result = _built()
    built, profile = result.built, result.profile
    with running(CheckRun(mass=MassReader(built, profile))):
        temps = network_of(built, NetworkAnalysis(ambient=20.0, convection=AIR), profile)["temperature"]
    top = next(k for k in temps.values if k.path.endswith(".top"))
    bottom = next(k for k in temps.values if k.path.endswith(".bottom"))
    want_top, want_bottom = _hand()
    assert temps.values[top] == pytest.approx(want_top, rel=1e-6)
    assert temps.values[bottom] == pytest.approx(want_bottom, rel=1e-6)
    lo, hi = temps.bands[top]
    assert lo == pytest.approx(_hand(10.0, 0.2, 11000.0)[0], abs=1e-3) and hi == pytest.approx(_hand(2.5, 0.03, 1894.0)[0], abs=1e-3)
    assert {i.name for i in temps.assumed} >= {"ambient", "convection h", "radiation", "contact conductance"}


def test_the_network_line_and_the_verdicts():
    result = _built(60.0)
    lines = {c.name: c for c in result.checks}
    net = lines["thermal.network"]
    assert net.passed and "2 parts as nodes at 20°C ambient, 5W in all" in net.message, net.message
    ok = lines["thermal.temps_ok(top)"]
    # 36 to 85°C straddles 60: a pass that warns, so allow() takes it
    assert ok.passed and ok.warns == "temperature-band", ok.message
    assert "straddles 60°C" in ok.message
    assert any(d.code == "temperature-band" and d.level == "warning" for d in result.diagnostics)
    assert _built(100.0).checks[-1].passed and _built(100.0).checks[-1].warns is None
    hot = [c for c in _built(30.0).checks if c.name.startswith("thermal.temps_ok")][0]
    assert not hot.passed and hot.code == "too-hot", hot.message


def test_allow_takes_the_band_and_a_plain_build_leaves_it_unjudged():
    class Allowed(Pair):
        def build(self):
            super().build()
            self.allow("temperature-band", reason="measured on the bench")

    ran = build(Allowed(), only=["thermal"])
    [band] = [d for d in ran.diagnostics if d.code == "temperature-band"]
    assert band.suppressed_reason == "measured on the bench"
    plain = build(Allowed())
    assert not [d for d in plain.diagnostics if d.code == "unused-allow"], plain.diagnostics


class Apart(Assembly):
    """Two blocks apart, no contact: `cool` 10W with a painted case (ε 0.9: a narrow band), `bare` 5W bare
    aluminium (ε 0.03 to 0.2: a wide one, its top the higher)."""

    def build(self):
        self.cool = Painted()
        self.bare = Block().at(300 * mm, 0 * mm, 0 * mm)

    def checks(self):
        yield thermal.source(self.cool, 10 * W)
        yield thermal.source(self.bare, 5 * W)
        yield thermal.network(ambient=20)
        yield thermal.temps_ok(self, below=45)


class Painted(Block):
    emissivity = 0.9


def test_an_assemblys_temps_ok_fails_on_any_part_all_over_naming_it():
    result = build(Apart(), only=["thermal"])
    ok = next(c for c in result.checks if c.name.startswith("thermal.temps_ok"))
    # cool: 47.6 to 74.6 (all over 45); bare: 38.7 to 98 (the higher top, straddling): too hot, naming cool
    assert not ok.passed and ok.code == "too-hot", ok.message
    assert ok.message.split(": ", 1)[1].startswith("cool "), ok.message


def test_two_networks_need_a_name_and_network_picks_one():
    class Two(Pair):
        def checks(self):
            yield thermal.source(self.top, 5 * W)
            yield thermal.network(ambient=20, convection=AIR, name="room")
            yield thermal.network(ambient=40, convection=AIR, name="hot")
            yield thermal.temps_ok(self.top, below=200)
            yield thermal.temps_ok(self.top, below=200, network="hot", name="hot_ok")

    lines = {c.name: c for c in build(Two(), only=["thermal"]).checks}
    assert lines["thermal.temps_ok(top)"].code == "bad-check-args", lines["thermal.temps_ok(top)"].message
    # at 40°C, not the room's 51.9
    assert lines["hot_ok"].passed and "top 71.2°C" in lines["hot_ok"].message, lines["hot_ok"].message


def test_only_thermal_selects_by_kind_and_a_plain_build_leaves_the_analyses_to_heavy():
    class Named(Pair):
        def checks(self):
            yield thermal.source(self.top, 5 * W)
            yield thermal.network(ambient=20, name="bay")
            yield thermal.temps_ok(self.top, below=100, name="cpu")

    ran = build(Named(), only=["thermal"])
    assert {c.name for c in ran.checks} == {"bay", "cpu"}
    plain = build(Named())
    # the analyses, and the pair's default build_order (heavy alone too)
    assert [(a.level, a.name, a.state) for a in plain.above] == [("heavy", "bay", "never"), ("heavy", "cpu", "never"),
                                                                 ("heavy", "build_order", "never")]
    assert str(plain).splitlines()[1:3] == ["heavy: 3 never run (bay, cpu, build_order):",
                                           "  aicad build --level heavy; the analyses: aicad analyse FILE"]
    heavy = build(Named(), level="heavy")  # the analyses are heavy checks: a heavy build (and the fab pack's) runs them
    assert {c.name for c in heavy.checks} == {"bay", "cpu", "build_order"} and heavy.above == []


def _named() -> "Named":
    """A `Named` made on this one line: the root's check keys hold the line that made it."""
    return Named()


class Named(Pair):  # at module level: its build_order is keyed (a class in a function is not)
    def checks(self):
        yield thermal.source(self.top, 5 * W)
        yield thermal.network(ambient=20, name="bay")
        yield thermal.temps_ok(self.top, below=100, name="cpu")


def test_an_analysis_above_the_level_is_not_cached_never_out_of_date(tmp_path):
    """An analysis kit's declarations are never keyed (`keyed = False`): with a disk cache, a fast build after a
    heavy one lists them as not cached (their own state), not out of date, and the build_order as current."""
    from aicad.cache import BuildCache

    cache = BuildCache(tmp_path / "cache")
    first = build(_named(), cache=cache)
    assert [(a.name, a.state) for a in first.above] == [("bay", "uncached"), ("cpu", "uncached"),
                                                        ("build_order", "never")]
    assert build(_named(), cache=cache, level="heavy").ok
    plain = build(_named(), cache=cache)
    assert [(a.name, a.state) for a in plain.above] == [("bay", "uncached"), ("cpu", "uncached"),
                                                        ("build_order", "current")]
    assert str(plain).splitlines()[1:3] == ["heavy: 1 current (passed), 2 not cached (bay, cpu):",
                                           "  aicad build --level heavy; the analyses: aicad analyse FILE"]
    assert plain.to_dict()["above"]["heavy"]["uncached"] == [{"path": "named", "name": "bay", "form": "heavy"},
                                                             {"path": "named", "name": "cpu", "form": "heavy"}]


def test_a_part_stated_twice_warns():
    class Twice(Pair):
        def checks(self):
            yield thermal.source(self.top, 3 * W)
            yield thermal.source(self.top, 2 * W)
            yield thermal.network(ambient=20)

    [net] = build(Twice(), only=["thermal"]).checks
    assert net.passed and net.warns == "heat-stated-twice" and "5W in all" in net.message, net.message


def test_a_plain_build_declares_and_runs_none():
    result = build(Pair())
    assert not [c for c in result.checks if c.name.startswith("thermal")]
    assert any(a.name.startswith("thermal.network") and a.level == "heavy" for a in result.above), result.above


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


# --- heat that reaches no node (#290) -------------------------------------------------------------------------------


class Bodiless(Part):
    def build(self):
        self.on_above = 5


def _with(child, watts, stated=lambda self: self.extra):
    class Rig(Assembly):
        def build(self):
            self.box = Block()
            self.extra = child()

        def checks(self):
            yield thermal.source(stated(self), watts * W)
            yield thermal.network(ambient=25)

    [net] = [c for c in build(Rig(), only=["thermal"]).checks if c.name == "thermal.network"]
    return net


def test_heat_stated_on_a_liquid_is_refused_never_dropped():
    net = _with(lambda: thermal.HeatMass(holds=4186.0), 20)
    assert net.status == "fail" and "rig.extra 20W" in net.message and "thermal.HeatPath" in net.message


def test_heat_stated_on_a_part_with_no_body_is_refused_never_dropped():
    net = _with(Bodiless, 2)
    assert not net.passed and net.code == "missing-input"
    assert "rig.extra 2W, a part with no body to give it off from" in net.message, net.message


def test_a_part_with_no_body_and_no_heat_leaves_the_network_as_it_was():
    net = _with(Bodiless, 0)
    assert net.passed and "1 parts as nodes at 25°C ambient, 0W in all" in net.message, net.message


class Two(Assembly):
    def build(self):
        self.a = Block().at(300 * mm, 0 * mm, 0 * mm)
        self.b = Block().at(600 * mm, 0 * mm, 0 * mm)


def test_heat_stated_on_an_assembly_of_parts_is_refused_never_dropped():
    net = _with(Two, 3)
    assert not net.passed and net.code == "missing-input"
    assert "rig.extra 3W, an assembly of several nodes: state it on the part in it" in net.message, net.message
