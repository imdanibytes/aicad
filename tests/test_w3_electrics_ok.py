"""W3 Task 7 (spec §5; Decisions 3, 13, 14, 29): `electrics_ok`'s five rules, each failing alone on its own fixture
and passing on its fix: `supply` (the draw against the derated rating with a margin), `volts` (a load's window),
`fed` (a source reaches each load), `wired` (a signal output reaches an input that fits it; a driver's motor current)
and `rated` (the links on power circuits nobody rated, listed; `rated="all"` fails while any remains). Plus the
mains input, the refusals, the dispatch and the check cache's key."""
from dataclasses import replace
from types import SimpleNamespace

import pytest

from aicad import A, Assembly, Box, Datum, Part, Power, V, mm
from aicad.check_cache import _canon, _Context
from aicad.checks import FAIL, PASS
from aicad.core.graph import ModelError
from aicad.kernel.electrics import measure_rule
from aicad.parts import Board, Cable, LimitSwitch, PowerSupply, SpeedController, Spindle, electrics_ok
from aicad.parts.drive_data import MKS_DLC32
from aicad.parts.elec import _contact_power
from aicad.parts.elec_data import supply, switch
from aicad.parts.electrics import RULES, ElectricsRule
from tests.w3_fixtures import FIXTURE, BLOCK, Junction, Load, Pass, Src


def _run(make):
    a = make() if isinstance(make, type) else make
    a.record()
    return a


def _decls(a, **kw) -> dict:
    return {d.label: d for d in electrics_ok(a, **kw)}


def _rule(a, label, **kw):
    """`(status, message, code, inputs by name)` of the rule labelled `label`."""
    decls = _decls(a, **kw)
    assert label in decls, sorted(decls)
    status, message, code, inputs = measure_rule(SimpleNamespace(part=a), decls[label])
    return status, message, code, {i.name: i for i in inputs}


# --- fixtures of this file's own -------------------------------------------------------------------------------------

class Input(Part):
    """A signal input of the test's own (`Input(volts=3.3*V, supply=24*V)`) on a screw block: a controller's limit
    input with a pull-up to `volts` and a feed of `supply` on its header."""

    process = "none"
    material = "aluminium_6061"

    def __init__(self, volts=3.3 * V, supply=24 * V, shared=False, form="logic", **params):
        super().__init__(**params)
        self.volts, self.supply, self.shared, self.form = volts, supply, shared, form

    def build(self):
        self.body = Box(40 * mm, 30 * mm, 10 * mm)
        self.in_frame = Datum.frame(at=(-20 * mm, 0 * mm, 5 * mm), normal="-x")
        self.port("sig", self.in_frame, hardware=BLOCK,
                  power=Power.signal("in", volts=self.volts, supply=self.supply, shared=self.shared, form=self.form,
                                     source=FIXTURE))


class Sensor(Part):
    """A sensor whose output is a catalogue row's (`Sensor("E2E-X4MD1")`): the row's own `Power` on a screw block."""

    process = "none"
    material = "aluminium_6061"

    def __init__(self, row="E2E-X4MD1", **params):
        super().__init__(**params)
        self.row = row

    def build(self):
        self.body = Box(30 * mm, 10 * mm, 10 * mm)
        self.out_frame = Datum.frame(at=(15 * mm, 0 * mm, 5 * mm), normal="+x")
        self.port("out", self.out_frame, hardware=BLOCK, power=_contact_power(switch(self.row)))


class Winding(Part):
    """A motor's lead of the test's own: it draws `amps` at the volts its driver sets."""

    process = "none"
    material = "aluminium_6061"

    def __init__(self, amps=2 * A, **params):
        super().__init__(**params)
        self.amps = amps

    def build(self):
        self.body = Box(42 * mm, 42 * mm, 40 * mm)
        self.lead_frame = Datum.frame(at=(-21 * mm, 0 * mm, 20 * mm), normal="-x")
        self.port("lead", self.lead_frame, hardware=BLOCK, power=Power.into(None, amps=self.amps, source=FIXTURE))


class SmallDriver(Part):
    """A driver of the test's own whose motor output sets at most 1.25A (a board's own driver)."""

    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(60 * mm, 40 * mm, 20 * mm)
        self.dc_frame = Datum.frame(at=(-30 * mm, 0 * mm, 10 * mm), normal="-x")
        self.motor_frame = Datum.frame(at=(30 * mm, 0 * mm, 10 * mm), normal="+x")
        self.port("dc_in", self.dc_frame, hardware=BLOCK,
                  power=Power.into((10 * V, 30 * V), feeds=("motor",), share=0.67, source=FIXTURE))
        self.port("motor", self.motor_frame, hardware=BLOCK,
                  power=Power.out(None, 1.25 * A, set_by="motor", source=FIXTURE))


def supplied(psu="LRS-50-24", n=4, amps=3.0, spec=None):
    """`n` loads of `amps` each on their own cable from a catalogue supply's `dc_out` (`psu`, or its `spec`)."""
    class Supplied(Assembly):
        def build(self):
            self.psu = PowerSupply(psu) if spec is None else PowerSupply(spec=spec)
            for i in range(n):
                load = Load(amps=amps * A).at(400 * mm, (i * 60) * mm, 0 * mm)
                setattr(self, f"load{i}", load)
                setattr(self, f"c{i}", Cable("CF9_4X05", ends=(self.psu.dc_out, load.dc_in)))

    return _run(Supplied)


# --- supply ----------------------------------------------------------------------------------------------------------

def test_a_supply_over_its_rating_fails_naming_the_supply_that_carries_it():
    """Four 3A loads, 12A, on an LRS-50-24 (Mean Well's 2.2A): over. The catalogue's 24V supply that carries 12A at
    40°C with a 20% margin (9.6A ... 15A of rating needed) is the LRS-600-24 (25A); the LRS-350-24's 14.6A carries it
    at 82%, inside 90% but not 80% (see the next test)."""
    a = supplied("LRS-50-24")
    status, message, code, inputs = _rule(a, "electrics_ok(supply, psu.dc_out)")
    assert status == FAIL, message
    assert "12A" in message and "2.2A" in message and "LRS-600-24" in message, message
    assert inputs["draw"].value.value == pytest.approx(12.0)
    assert "Jameco" in inputs["margin"].source and "Mean Well" in message, message
    status, message, _, _ = _rule(supplied("LRS-600-24"), "electrics_ok(supply, psu.dc_out)")
    assert status == PASS and "48%" in message, message


def test_the_margin_is_an_argument():
    """The LRS-350-24 at 12 of 14.6A (82%): over the default 20% margin, inside Jameco's 10% (margin=0.1)."""
    a = supplied("LRS-350-24")
    status, message, _, _ = _rule(a, "electrics_ok(supply, psu.dc_out)")
    assert status == FAIL and "82%" in message and "LRS-600-24" in message, message
    status, message, _, inputs = _rule(a, "electrics_ok(supply, psu.dc_out)", margin=0.1)
    assert status == PASS and "82%" in message and "Jameco's lower bound" in inputs["margin"].value, message


def test_margin_0_3_reads_mean_wells_70_percent():
    status, message, _, inputs = _rule(supplied("LRS-600-24"), "electrics_ok(supply, psu.dc_out)", margin=0.3)
    assert status == PASS, message
    assert "Mean Well's 70%" in inputs["margin"].value and "FAQ" in inputs["margin"].source, inputs["margin"]


def test_a_hot_bay_derates_the_supply_by_its_curve():
    """At 60°C the LRS-350-24's curve (100% to 50°C, 60% at 70°C, read by eye) gives 80%: 11.7A; four 2A loads (8A)
    pass at 40°C (55%) and read 68% at 60°C, the record naming the curve's source."""
    a = supplied("LRS-350-24", amps=2.0)
    status, message, _, inputs = _rule(a, "electrics_ok(supply, psu.dc_out)")
    assert status == PASS and "55%" in message, message
    status, message, _, inputs = _rule(a, "electrics_ok(supply, psu.dc_out)", ambient=60)
    assert status == PASS and "68%" in message and "11.7A" in message, message
    assert "read by eye" in inputs["derating"].value and "Mean Well LRS-350" in inputs["derating"].source


def test_a_supply_with_no_curve_is_rated_at_25c_and_counted_by_rated():
    """A supply row with no derating curve passes with "derating not read: rated at 25°C", and `rated` counts it as one
    link nobody rated (the controller's note after Task 3: keyed on `curve is None`)."""
    own = replace(supply("LRS-350-24"), name="MY_LRS", curve=None)
    a = supplied(spec=own, amps=2.0)
    status, message, _, _ = _rule(a, "electrics_ok(supply, psu.dc_out)")
    assert status == PASS and "derating not read: rated at 25°C" in message, message
    status, message, _, _ = _rule(a, "electrics_ok(rated, supplied)", rated="all")
    assert status == FAIL and "MY_LRS" in message and "curve=" in message, message


# --- volts -----------------------------------------------------------------------------------------------------------

def _board_on(psu):
    class OnBoard(Assembly):
        def build(self):
            self.psu = PowerSupply(psu)
            self.board = Board(spec=MKS_DLC32).at(400 * mm, 0 * mm, 0 * mm)
            self.c = Cable("CF9_4X05", ends=(self.psu.dc_out, self.board.dc_in))

    return _run(OnBoard)


def test_a_load_off_its_window_fails_naming_a_supply_in_it():
    status, message, _, inputs = _rule(_board_on("LRS-350-48"), "electrics_ok(volts, board.dc_in)")
    assert status == FAIL, message
    assert "48V" in message and "12 to 24V" in message and "LRS-50-24" in message, message
    assert "a buck converter of your own" in message, message
    assert "MKS DLC32" in inputs["window"].source
    status, message, _, _ = _rule(_board_on("LRS-50-24"), "electrics_ok(volts, board.dc_in)")
    assert status == PASS and "24V" in message, message


def test_a_load_whose_draw_is_unpublished_is_fed_and_named():
    """The DLC32's draw is not published: `fed` passes (a source reaches it) naming what to give, and the supply's
    record says the load is not counted."""
    a = _board_on("LRS-50-24")
    status, message, _, _ = _rule(a, "electrics_ok(fed, board.dc_in)")
    assert status == PASS and "fed from psu.dc_out" in message and "amps=" in message, message
    status, message, _, _ = _rule(a, "electrics_ok(supply, psu.dc_out)")
    assert status == PASS and "not counted" in message and "board.dc_in" in message, message


# --- fed -------------------------------------------------------------------------------------------------------------

def test_a_motor_on_a_signal_header_is_not_fed():
    class Miswired(Assembly):
        def build(self):
            self.board = Board(spec=MKS_DLC32)
            self.motor = Winding().at(300 * mm, 0 * mm, 0 * mm)
            self.c = Cable("CF9_4X05", ends=(self.motor.lead, self.board.x_limit))

    status, message, _, _ = _rule(_run(Miswired), "electrics_ok(fed, motor.lead)")
    assert status == FAIL and "not fed" in message and "board.x_limit (a signal input)" in message, message


def test_a_spindle_with_no_controller_is_not_fed_and_its_controller_feeds_it():
    class Bare(Assembly):
        def build(self):
            self.spindle = Spindle(nose=45 * mm)

    status, message, _, _ = _rule(_run(Bare), "electrics_ok(fed, spindle.lead)")
    assert status == FAIL and "not fed" in message and "no cable" in message, message

    class Governed(Assembly):
        def build(self):
            self.spindle = Spindle(nose=45 * mm)
            self.governor = SpeedController("KIT_GOVERNOR_500W").at(400 * mm, 0 * mm, 0 * mm)
            self.c = Cable("CF9_4X05", ends=(self.governor.spindle, self.spindle.lead))

    a = _run(Governed)
    status, message, _, _ = _rule(a, "electrics_ok(fed, spindle.lead)")
    assert status == PASS and "fed from governor.spindle" in message and "5A" in message, message
    status, message, _, _ = _rule(a, "electrics_ok(volts, spindle.lead)")
    assert status == PASS and "100V" in message, message
    # the governor's 5.0A of 6A (83%): over a 20% margin, inside Jameco's 10%
    status, message, _, _ = _rule(a, "electrics_ok(supply, governor.spindle)")
    assert status == FAIL and "83%" in message, message
    assert _rule(a, "electrics_ok(supply, governor.spindle)", margin=0.1)[0] == PASS


def test_the_mains_input_is_not_checked():
    a = supplied("LRS-50-24", n=1, amps=1.0)
    for rule in ("fed", "volts"):
        status, message, _, _ = _rule(a, f"electrics_ok({rule}, psu.ac_in)")
        assert status == PASS and "not checked: mains" in message, message


# --- wired -----------------------------------------------------------------------------------------------------------

def _switches_on(*switches, inp=None):
    """Each `LimitSwitch` (or `Sensor`) in `switches` cabled to the DLC32's `x_limit`, or to `inp` (an `Input`)."""
    class Wired(Assembly):
        def build(self):
            target = None
            if inp is None:
                self.board = Board(spec=MKS_DLC32).at(300 * mm, 0 * mm, 0 * mm)
                target = self.board.x_limit
            else:
                self.inp = inp.at(300 * mm, 0 * mm, 0 * mm)
                target = self.inp.sig
            for i, s in enumerate(switches):
                setattr(self, f"s{i}", s.at(0 * mm, (i * 60) * mm, 0 * mm))
                port = s.contacts if hasattr(s, "contacts") else s.out
                setattr(self, f"c{i}", Cable("CF10_4X025C", ends=(port, target)))

    return _run(Wired)


def test_a_powered_sensor_off_its_inputs_feed_fails_naming_a_feed():
    a = _switches_on(LimitSwitch("LJ12A3-4-Z/BX", wiring="no"))
    status, message, _, _ = _rule(a, "electrics_ok(wired, s0.contacts)")
    assert status == FAIL and "6 to 36V" in message and "a 12 or 24V feed" in message, message
    assert "board.x_limit" in message and "5V" in message, message
    # its fix: an input whose header feeds 24V; the NO wiring still warns
    a = _switches_on(LimitSwitch("LJ12A3-4-Z/BX", wiring="no"), inp=Input(supply=24 * V))
    status, message, code, _ = _rule(a, "electrics_ok(wired, s0.contacts)")
    assert status == PASS and code == "limit-no", message


def test_a_two_wire_sensors_residual_over_the_inputs_threshold_fails():
    a = _switches_on(Sensor("E2E-X4MD1"), inp=Input(volts=3.3 * V, supply=24 * V))
    status, message, _, inputs = _rule(a, "electrics_ok(wired, s0.out)")
    assert status == FAIL and "3V residual" in message and "1.65V" in message, message
    assert "assumed" in inputs["threshold"].source
    a = _switches_on(Sensor("E2E-X4MD1"), inp=Input(volts=24 * V, supply=24 * V))
    status, message, _, _ = _rule(a, "electrics_ok(wired, s0.out)")
    assert status == PASS, message


def test_two_switches_on_one_input_fail_unless_it_is_shared():
    a = _switches_on(LimitSwitch("D2HW_ROLLER"), LimitSwitch("D2HW_ROLLER"))
    for s in ("s0", "s1"):
        status, message, _, _ = _rule(a, f"electrics_ok(wired, {s}.contacts)")
        assert status == FAIL and "shared=True" in message and "s0.contacts and s1.contacts" in message, message
    a = _switches_on(LimitSwitch("D2HW_ROLLER"), LimitSwitch("D2HW_ROLLER"), inp=Input(shared=True))
    status, message, code, _ = _rule(a, "electrics_ok(wired, s0.contacts)")
    assert status == PASS and code is None, message


def test_a_normally_open_limit_switch_warns_limit_no():
    a = _switches_on(LimitSwitch("D2HW_ROLLER", wiring="no"))
    status, message, code, inputs = _rule(a, "electrics_ok(wired, s0.contacts)")
    assert status == PASS and code == "limit-no", message
    assert "Use NC switches" in message and "allow('limit-no'" in message, message
    assert "Wiring-Limit-Switches" in inputs["wiring"].source
    status, message, code, _ = _rule(_switches_on(LimitSwitch("D2HW_ROLLER")), "electrics_ok(wired, s0.contacts)")
    assert status == PASS and code is None and "board.x_limit" in message, message


def test_an_unwired_switch_fails():
    class Loose(Assembly):
        def build(self):
            self.s = LimitSwitch("D2HW_ROLLER")
            self.src = Src().at(300 * mm, 0 * mm, 0 * mm)  # something powered, so the machine has power
            self.load = Load(amps=1 * A).at(500 * mm, 0 * mm, 0 * mm)
            self.c = Cable("CF9_4X05", ends=(self.src.dc_out, self.load.dc_in))

    status, message, _, _ = _rule(_run(Loose), "electrics_ok(wired, s.contacts)")
    assert status == FAIL and "not wired" in message, message


def _motor_on(driver):
    class Driven(Assembly):
        def build(self):
            self.src = Src()
            self.driver = driver.at(200 * mm, 0 * mm, 0 * mm)
            self.motor = Winding(2 * A).at(450 * mm, 0 * mm, 0 * mm)
            self.feed = Cable("CF9_4X05", ends=(self.src.dc_out, self.driver.dc_in))
            self.lead = Cable("CF9_4X05", ends=(self.driver.motor, self.motor.lead))

    return _run(Driven)


def test_a_motor_over_its_drivers_current_warns_driver_current():
    status, message, code, _ = _rule(_motor_on(SmallDriver()), "electrics_ok(wired, driver.motor)")
    assert status == PASS and code == "driver-current", message
    assert "1.25A" in message and "2A" in message and "allow('driver-current'" in message, message
    status, message, code, _ = _rule(_motor_on(Pass()), "electrics_ok(wired, driver.motor)")
    assert status == PASS and code is None, message


def test_a_drivers_draw_is_its_share_of_the_motor():
    """The driver's dc_in draws Gecko's 0.67 of its motor's 2A: 1.34A from the source (Decision 3)."""
    status, message, _, inputs = _rule(_motor_on(Pass()), "electrics_ok(supply, src.dc_out)")
    assert status == PASS and inputs["draw"].value.value == pytest.approx(1.34), message


# --- rated -----------------------------------------------------------------------------------------------------------

def _through_gx16_and_harwin():
    class Through(Assembly):
        def build(self):
            self.src = Src()
            self.j1 = Junction(_term("GX16")).at(150 * mm, 0 * mm, 5 * mm)
            self.j2 = Junction(_term("HARWIN_254")).at(300 * mm, 0 * mm, 5 * mm)
            self.load = Load(amps=1 * A).at(450 * mm, 0 * mm, 0 * mm)
            self.c1 = Cable("CF9_4X05", ends=(self.src.dc_out, self.j1.j))
            self.c2 = Cable("CF9_4X05", ends=(self.j1.j, self.j2.j))
            self.c3 = Cable("CF9_4X05", ends=(self.j2.j, self.load.dc_in))

    return _run(Through)


def _term(name):
    from aicad.parts.cable_data import terminal

    return terminal(name)


def test_unrated_links_are_listed_and_fail_only_rated_all():
    a = _through_gx16_and_harwin()
    status, message, code, inputs = _rule(a, "electrics_ok(rated, through)")
    assert status == PASS and code is None, message
    assert "GX16" in message and "HARWIN_254" in message, message
    assert "c1" in message and "c2" in message and "c3" in message, message
    status, message, _, inputs = _rule(a, "electrics_ok(rated, through)", rated="all")
    assert status == FAIL and 'rated="all"' in message, message
    assert "GX16" in message and "wire range" in message and "HARWIN_254" in message and "no rating" in message, \
        message
    assert "crimp MICROFIT_3" in message, message  # each one's fix: a rated housing that holds the 0.5mm² core
    assert len([k for k in inputs if k.startswith("link")]) == 4  # GX16 on c1 and c2, HARWIN_254 on c2 and c3


def test_every_link_rated_passes_rated_all():
    status, message, _, _ = _rule(supplied("LRS-600-24", n=2, amps=2.0), "electrics_ok(rated, supplied)",
                                  rated="all")
    assert status == PASS and "every link" in message, message


def test_a_stock_leads_assumed_gauge_is_counted():
    """Task 2's LEAD_* ratings rest on an assumed gauge (their source is typical): `rated` lists them."""
    class Lead(Assembly):
        def build(self):
            self.src = Src()
            self.load = Load(amps=1 * A).at(300 * mm, 0 * mm, 0 * mm)
            self.c = Cable("LEAD_23HS22", ends=(self.src.dc_out, self.load.dc_in))

    status, message, _, _ = _rule(_run(Lead), "electrics_ok(rated, lead)", rated="all")
    assert status == FAIL and "LEAD_23HS22" in message and "assumed" in message, message


def test_a_signal_circuits_links_are_not_counted():
    status, message, _, _ = _rule(_switches_on(LimitSwitch("D2HW_ROLLER")), "electrics_ok(rated, wired)",
                                  rated="all")
    assert status == PASS, message


# --- the declarations ------------------------------------------------------------------------------------------------

def test_one_declaration_per_rule_per_subject():
    a = _motor_on(Pass())
    labels = list(_decls(a))
    assert labels == ["electrics_ok(supply, src.dc_out)", "electrics_ok(volts, driver.dc_in)",
                      "electrics_ok(volts, motor.lead)", "electrics_ok(fed, driver.dc_in)",
                      "electrics_ok(fed, motor.lead)", "electrics_ok(wired, driver.motor)",
                      "electrics_ok(rated, driven)"]
    assert RULES == ("supply", "volts", "fed", "wired", "rated")


@pytest.mark.parametrize("kw, word", [({"ambient": 40 * V}, "ambient"), ({"ambient": True}, "ambient"),
                                      ({"margin": 0.9}, "margin"), ({"margin": -0.1}, "margin"),
                                      ({"margin": "0.2"}, "margin"), ({"rated": "some"}, "rated")])
def test_bad_arguments_are_refused(kw, word):
    a = supplied(n=1, amps=1.0)
    with pytest.raises(ModelError) as err:
        electrics_ok(a, **kw)
    assert err.value.code == "bad-check-args" and word in str(err.value)


def test_a_machine_with_no_power_is_refused():
    class Dark(Assembly):
        def build(self):
            self.j = Junction()

    with pytest.raises(ModelError) as err:
        electrics_ok(_run(Dark))
    assert err.value.code == "bad-check-args" and "power=" in str(err.value)


def test_the_key_holds_its_arguments_and_refuses_a_cable_above_the_machine():
    """`ElectricsRule` is keyed by value (its ambient, margin and rated), on its machine's subtree; a cable declared
    above the machine that its circuits reach is named in it (`reads`), so the check is never stored."""
    a = supplied(n=1, amps=1.0)
    d1, d2 = (next(iter(electrics_ok(a, ambient=t))) for t in (40, 50))
    assert isinstance(d1, ElectricsRule)
    assert _canon(d1, _Context(a)) != _canon(d2, _Context(a))
    d3 = next(iter(electrics_ok(a, margin=0.3)))
    assert _canon(d1, _Context(a)) != _canon(d3, _Context(a))

    class Bay(Assembly):
        def build(self):
            self.src = Src()
            self.port("out", self.src.dc_out)

    class Outer(Assembly):
        def build(self):
            self.bay = Bay()
            self.load = Load(amps=1 * A).at(300 * mm, 0 * mm, 0 * mm)
            self.c = Cable("CF9_4X05", ends=(self.bay.out, self.load.dc_in))

    outer = _run(Outer)
    [decl, *_] = electrics_ok(outer.bay)
    assert decl.reads == (outer.c,)
    ctx = _Context(outer.bay)
    _canon(decl, ctx)
    assert ctx.reach > 0  # CheckStore.key: "it names a part outside the checking part's tree", never stored


PROJECT = """\
from aicad import A, Assembly, Box, Datum, Part, Power, V, mm
from aicad.parts import Cable, PowerSupply, electrics_ok
from aicad.parts.elec_data import Socket

BLOCK = Socket("FIX_BLOCK", rating=16.0, volts=300.0, wire=(0.2, 2.5), takes=("ferrule",), pitch=5.08,
               ferrule_max=2.5, source="a fixture")


class Load(Part):
    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(40 * mm, 30 * mm, 20 * mm)
        self.in_frame = Datum.frame(at=(-20 * mm, 0 * mm, 10 * mm), normal="-x")
        self.port("dc_in", self.in_frame, hardware=BLOCK, power=Power.into(24 * V, amps={amps} * A, source="a fixture"))


class Machine(Assembly):
    def build(self):
        self.psu = PowerSupply("LRS-350-24")
        self.load = Load().at(300 * mm, 0 * mm, 0 * mm)
        self.c = Cable("CF9_4X05", ends=(self.psu.dc_out, self.load.dc_in))

    def checks(self):
        yield from electrics_ok(self, ambient={ambient})


__main_part__ = Machine
"""


def test_a_build_runs_the_rules_and_the_cache_keys_the_ambient(tmp_path):
    from aicad.cache import BuildCache
    from aicad.project import build_file

    root, cache = tmp_path / "m", BuildCache(None)
    (root / "parts").mkdir(parents=True)
    (root / "project.toml").write_text('[project]\nprocess = "fdm"\n')

    def build(amps, ambient):
        (root / "parts" / "machine.py").write_text(PROJECT.format(amps=amps, ambient=ambient))
        return build_file("parts/machine.py", root=root, cache=cache)

    first = build(9, 40)
    [supply_check] = [c for c in first.checks if c.name == "electrics_ok(supply, psu.dc_out)"]
    assert supply_check.status == PASS and "62%" in supply_check.message, supply_check.message
    second = build(9, 65)  # the LRS-350's curve at 65°C: 70%, 10.2A; 9A is 88%, over the margin's 80%
    [supply_check] = [c for c in second.checks if c.name == "electrics_ok(supply, psu.dc_out)"]
    assert supply_check.status == FAIL and "88%" in supply_check.message, supply_check.message
    assert "machine: electrics_ok(supply, psu.dc_out)" in set(second.check_cache["misses"])
