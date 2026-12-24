"""W3 Task 6 (spec §4; Decisions 6, 7, 13 to 16): `cables_ok`'s current rule reads every link a cable's current
passes, each failing alone on its own fixture and naming its fix: the conductor, a housing, a socket (a ferrule
reading its socket), a terminal's fit, a socket's fit, a socket's conductors, a device port rated by its maker, the
chain's grouping, a signal circuit's fits, the drop's info line and the ambient (with the check cache keying it)."""
from types import SimpleNamespace

import pytest

from aicad import A, Assembly, Box, Datum, Part, Power, V, mm
from aicad.cache import BuildCache
from aicad.checks import FAIL, PASS
from aicad.core.graph import ModelError
from aicad.core.units import mm2
from aicad.kits.wiring.kernel.cable_lengths import _current, _resistance
from aicad.kits.cnc import Board
from aicad.kits.devices import LimitSwitch, PowerSupply
from aicad.kits.wiring import Cable, cables_ok
from aicad.kits.wiring.cable_catalogue import FERRULE_05, JST_VH, JST_XH, CableSpec
from aicad.kits.cnc.board_data import MKS_DLC32
from aicad.kits.wiring.device_sockets import Socket, socket
from aicad.project import build_file
from tests.w3_fixtures import FIXTURE, Junction, Load, Src

# a block of the test's own that takes a bare core or a ferrule, any number of conductors
BARE = Socket("FIX_BARE", rating=16.0, volts=300.0, wire=(0.1, 2.5), takes=("bare", "ferrule"), pitch=5.08,
              what="a fixture's lever block", source=FIXTURE)
TWO_CORE_10 = CableSpec("FIX_2X10", od=6 * mm, cores=2, k_moving=7.5, k_fixed=4, mm2=1.0 * mm2,
                        source="the test's own 2 x 1.0mm² cable")


class Into(Part):
    """A load on a catalogue socket (`Into("DG381A_35", amps=12*A)`) at -x."""

    process = "none"
    material = "aluminium_6061"

    def __init__(self, sock="KF301_508", amps=1 * A, **params):
        super().__init__(**params)
        self.sock, self.amps = sock, amps

    def build(self):
        self.body = Box(40 * mm, 30 * mm, 20 * mm)
        self.in_frame = Datum.frame(at=(-20 * mm, 0 * mm, 10 * mm), normal="-x")
        self.port("dc_in", self.in_frame, hardware=socket(self.sock) if isinstance(self.sock, str) else self.sock,
                  power=Power.into(24 * V, amps=self.amps, source=FIXTURE))


class OutOn(Part):
    """A 24V source on a catalogue socket (`OutOn("KF301_508")`) at +x."""

    process = "none"
    material = "aluminium_6061"

    def __init__(self, sock="KF301_508", **params):
        super().__init__(**params)
        self.sock = sock

    def build(self):
        self.body = Box(60 * mm, 40 * mm, 20 * mm)
        self.out_frame = Datum.frame(at=(30 * mm, 0 * mm, 10 * mm), normal="+x")
        self.port("dc_out", self.out_frame, hardware=socket(self.sock) if isinstance(self.sock, str) else self.sock,
                  power=Power.out(24 * V, 30 * A, source=FIXTURE))


def _run(make):
    a = make()
    a.record()
    return a


def _rule(a, cable, ambient=40, rule=_current):
    status, message, warns, inputs = rule(SimpleNamespace(part=a), SimpleNamespace(cable=cable, ambient=ambient),
                                          None)
    return status, message, warns, {i.name: i for i in inputs}


def _one(spec, amps, **cable):
    class One(Assembly):
        def build(self):
            self.src = Src()
            self.load = Load(amps=amps).at(200 * mm, 0 * mm, 0 * mm)
            self.c = Cable(spec, ends=(self.src.dc_out, self.load.dc_in), **cable)

    return _run(One)


def test_the_conductor_over_its_rating_warns_naming_the_cable_that_carries_it():
    """12A on CF9_4X05 (igus' 10A at 30°C, 8.7A at 40°C): the smallest-od catalogue cable with two loaded cores (a DC
    pair) that carries 12A at 40°C is CF10_4G15C (21A at 30°C: 18.3A)."""
    a = _one("CF9_4X05", 12 * A)
    status, message, warns, inputs = _rule(a, a.c)
    assert status == PASS and warns == "cable-current", message
    assert "on CF9_4X05, rated 8.7A at 40°C (igus CF9" in message and "CF10_4G15C (18.3A at 40°C)" in message, message
    [conductor] = [i for k, i in inputs.items() if k.startswith("conductor")]
    assert "igus" in conductor.source and "rating 8.7A" in conductor.value and "amps 12A" in conductor.value
    assert "Kollmorgen, 40°C base" in message, message


def test_a_housing_over_its_rating_warns():
    """4A through a JST_XH junction on CF10_4X025C's 0.25mm² cores (rated 4.35A at 40°C): XH's 3A is over. The fix is
    the lowest-rated housing that carries 4A and holds 0.25mm²: MICROFIT_3 (5A, AWG 24 to 20). JST_VH (7A) does not
    hold 0.25mm² (AWG 22 to 16), so it is not named (the plan's sketch said JST_VH)."""
    class Joined(Assembly):
        def build(self):
            self.src = OutOn(BARE)
            self.join = Junction().at(150 * mm, 0 * mm, 5 * mm)
            self.load = Into(BARE, amps=4 * A).at(300 * mm, 0 * mm, 0 * mm)
            self.c1 = Cable("CF10_4X025C", ends=(self.src.dc_out, self.join.j))
            self.c2 = Cable("CF10_4X025C", ends=(self.join.j, self.load.dc_in))

    a = _run(Joined)
    for c in (a.c1, a.c2):
        status, message, warns, _ = _rule(a, c)
        assert status == PASS and warns == "cable-current", message
        assert "on JST_XH, rated 3A (Digi-Key" in message and "MICROFIT_3 (5A), or allow('cable-current'" in message, \
            message
        assert "mated with" in message  # the junction's other cable, its core held


def test_a_socket_over_its_rating_warns_and_a_ferrule_reads_its_socket():
    """12A into a Degson DG381A (10A IEC) through the 1.0mm² core's FERRULE_10: the socket is over, KF301_508 (16A,
    the smallest pitch rated for it that takes the ferrule) is named; the ferrule passes to its socket."""
    class Block(Assembly):
        def build(self):
            self.src = Src()
            self.load = Into("DG381A_35", amps=12 * A).at(200 * mm, 0 * mm, 0 * mm)
            self.c = Cable(TWO_CORE_10, ends=(self.src.dc_out, self.load.dc_in))

    a = _run(Block)
    status, message, warns, _ = _rule(a, a.c)
    assert status == PASS and warns == "cable-current", message
    assert "on DG381A_35 at load.dc_in, rated 10A (Degson" in message and ": KF301_508 (16A)" in message, message
    assert "FERRULE_10: a ferrule passes to its socket (DG381A_35)" in message, message


def test_a_terminal_that_does_not_hold_its_core_fails_cable_fit():
    """Spec §1's own example: FERRULE_05 on CF10_4G15C's 1.5mm² core, naming FERRULE_15."""
    a = _one("CF10_4G15C", 2 * A, terminals=("FERRULE_05", None))
    status, message, warns, _ = _rule(a, a.c)
    assert status == FAIL and warns == "cable-fit", message
    assert "FERRULE_05 at src.dc_out holds 0.5mm², not CF10_4G15C's 1.5mm² core: crimp FERRULE_15 (1.5mm²)" in \
        message, message


def test_a_socket_that_does_not_take_the_terminal_fails_cable_fit():
    class Header(Assembly):
        def build(self):
            self.src = Src()
            self.load = Into("JST_XH_HEADER").at(200 * mm, 0 * mm, 0 * mm)
            self.c = Cable("CF10_4G15C", ends=(self.src.dc_out, self.load.dc_in), terminals=(None, "FERRULE_15"))

    a = _run(Header)
    status, message, warns, _ = _rule(a, a.c)
    assert status == FAIL and warns == "cable-fit", message
    assert "JST_XH_HEADER takes only a JST_XH housing, not FERRULE_15" in message and "at load.dc_in" in message, \
        message


def test_too_many_conductors_on_a_socket_fail_cable_fit():
    """Decision 9: three 4-core cables land 12 loaded cores on a 2-pole KF301_508 (2 conductors)."""
    class Three(Assembly):
        def build(self):
            self.src = OutOn("KF301_508")
            for k in range(3):
                setattr(self, f"load{k}", Load(amps=1 * A).at(200 * mm, (k - 1) * 100 * mm, 0 * mm))
                setattr(self, f"c{k}", Cable("CF9_4X05", ends=(self.src.dc_out, getattr(self, f"load{k}").dc_in)))

    a = _run(Three)
    status, message, warns, _ = _rule(a, a.c0)
    assert status == FAIL and warns == "cable-fit", message
    # fix batch 7 (I2): on the 24V DC circuit each 4-core cable lands a DC pair (Decision 7), 3 x 2 = 6, still over 2
    assert "KF301_508 at src.dc_out takes 2 conductors (2 poles x 1), and the cables there land 6 loaded cores (2 of " \
           "CF9_4X05's 4 loaded cores: a DC pair, the rest cut back)" in message, message


class Plain(Part):
    """A port on catalogue socket `sock` with no power (a W1 end: its cable's current is its own `current=`)."""

    process = "none"
    material = "aluminium_6061"

    def __init__(self, sock="KF301_508", **params):
        super().__init__(**params)
        self.sock = sock

    def build(self):
        self.body = Box(40 * mm, 30 * mm, 20 * mm)
        self.p_frame = Datum.frame(at=(20 * mm, 0 * mm, 10 * mm), normal="+x")
        self.port("p", self.p_frame, hardware=socket(self.sock))


def test_a_dc_pair_lands_two_conductors_and_any_other_cable_its_loaded_cores():
    """Decision 7 (fix batch 7, I2): one CF9_4X05 feeding a 2A DC load from a 2-pole block lands a DC pair, 2 of its
    4 loaded cores, and passes; the same cable on the same block with no circuit (W1: its own current=) lands all 4."""
    class Pair(Assembly):
        def build(self):
            self.src = OutOn("KF301_508")
            self.load = Load(amps=2 * A).at(200 * mm, 0 * mm, 0 * mm)
            self.c = Cable("CF9_4X05", ends=(self.src.dc_out, self.load.dc_in))

    a = _run(Pair)
    status, message, warns, inputs = _rule(a, a.c)
    assert status == PASS and warns is None, message
    assert "KF301_508 at src.dc_out: 2 of its 2 conductors (2 of CF9_4X05's 4 loaded cores: a DC pair, the rest cut " \
           "back)" in message, message
    assert any(k.startswith("conductors: KF301_508") and "fits yes" in i.value for k, i in inputs.items()), inputs

    class NoCircuit(Assembly):
        def build(self):
            self.a = Plain("KF301_508")
            self.b = Junction(FERRULE_05).at(200 * mm, 0 * mm, 0 * mm)
            self.c = Cable("CF9_4X05", ends=(self.a.p, self.b.j), current=1 * A)

    a = _run(NoCircuit)
    status, message, warns, _ = _rule(a, a.c)
    assert status == FAIL and warns == "cable-fit", message
    assert "KF301_508 at a.p takes 2 conductors (2 poles x 1), and the cables there land 4 loaded cores:" in message, \
        message
    assert "DC pair" not in message, message


def test_a_misfit_fails_cable_fit_with_no_current_known():
    """Decision 15 (fix batch 7, I1): a crimp that does not hold its core fails whatever the current. Two CF9_4X05
    cables through a JST_XH junction (AWG 22 to 30) with no motor, no power and no current=: both fail cable-fit on
    their 0.5mm² cores, the ratings still "not checked"; through a JST_VH junction (AWG 22 to 16) both pass."""
    def run(term):
        class Unpowered(Assembly):
            def build(self):
                self.a = Junction(FERRULE_05)
                self.join = Junction(term).at(150 * mm, 0 * mm, 0 * mm)
                self.b = Junction(FERRULE_05).at(300 * mm, 0 * mm, 0 * mm)
                self.c1 = Cable("CF9_4X05", ends=(self.a.j, self.join.j))
                self.c2 = Cable("CF9_4X05", ends=(self.join.j, self.b.j))

        return _run(Unpowered)

    a = run(JST_XH)
    for c in (a.c1, a.c2):
        status, message, warns, inputs = _rule(a, c)
        assert status == FAIL and warns == "cable-fit", message
        assert message.startswith("no current known (no motor at its ends or through a junction): its ratings not "
                                  "checked; give Cable(..., current=); JST_XH at join.j holds 0.0509 to 0.326mm², not "
                                  "CF9_4X05's 0.5mm² core: crimp "), message
        assert all("amps unknown" in i.value for i in inputs.values()), inputs
        assert not any(k.startswith("conductor") for k in inputs), inputs  # its rating is not read: no current
    a = run(JST_VH)
    for c in (a.c1, a.c2):
        status, message, warns, _ = _rule(a, c)
        assert status == PASS and warns is None, message
        assert message.startswith("no current known (no motor at its ends or through a junction): its ratings not "
                                  "checked"), message
        assert "its 0.5mm² core held" in message, message


def test_a_socket_with_no_terminal_chosen_says_so_not_a_bare_core():
    """Fix batch 7 (M4): CF9_3X014's 0.14mm² core into the fixture's ferrule-only block has no catalogue ferrule, so
    no terminal is chosen: cable-fit says that end has none and to give terminals=, never "a bare core"."""
    a = _one("CF9_3X014", 0.5 * A)
    status, message, warns, _ = _rule(a, a.c)
    assert status == FAIL and warns == "cable-fit", message
    assert "FIX_BLOCK_508 at src.dc_out has no terminal: no catalogue ferrule is for 0.14mm² cores: give terminals=" \
        in message, message
    assert "bare core" not in message, message


def test_a_rated_links_input_carries_its_sources_kind():
    """Fix batch 7 (M2): igus' own table is a maker's (datasheet); VDE 0298-4 group 2 from a public copy, read for a
    cable with no maker's table, is typical, as is a stock lead's rating from VDE's table at its gauge."""
    a = _one("CF9_4X05", 2 * A)
    _, _, _, inputs = _rule(a, a.c)
    [conductor] = [i for k, i in inputs.items() if k.startswith("conductor")]
    assert conductor.provenance == "datasheet" and "igus" in conductor.source, conductor
    a = _one(TWO_CORE_10, 2 * A)
    _, _, _, inputs = _rule(a, a.c)
    [conductor] = [i for k, i in inputs.items() if k.startswith("conductor")]
    assert conductor.provenance == "typical" and "VDE 0298-4" in conductor.source, conductor
    a = _run(lambda: _Lead())
    _, message, _, inputs = _rule(a, a.c)
    [conductor] = [i for k, i in inputs.items() if k.startswith("conductor")]
    assert conductor.provenance == "typical" and "then VDE 0298-4" in conductor.source, (conductor, message)


class _Lead(Assembly):
    def build(self):
        self.a = Junction(FERRULE_05)
        self.b = Junction(FERRULE_05).at(200 * mm, 0 * mm, 0 * mm)
        self.c = Cable("LEAD_17HS19", ends=(self.a.j, self.b.j), current=1 * A)


def test_a_device_port_with_no_block_rating_takes_the_ports_rating():
    """Decision 14: Mean Well's barrier strip is unrated apart; the LRS-350-48 rates its output, 7.3A, at the port."""
    class Supply(Assembly):
        def build(self):
            self.psu = PowerSupply("LRS-350-48")
            self.load = Load(amps=5 * A, volts=48 * V).at(0 * mm, -300 * mm, 0 * mm)
            self.c = Cable("CF9_4X05", ends=(self.psu.dc_out, self.load.dc_in))

    a = _run(Supply)
    status, message, warns, inputs = _rule(a, a.c)
    assert status == PASS and warns is None, message
    assert "MW_BARRIER at psu.dc_out rated 7.3A" in message and "the maker's rating of this port" in message, message
    assert any(k.startswith("socket: MW_BARRIER") and "rating 7.3A" in i.value for k, i in inputs.items())


def test_two_loaded_cables_in_one_chain_take_point_eight():
    """Decision 7 (Kollmorgen): the W1 rig's chain cable alone is rated 8.7A at 40°C; with a second cable carrying
    current through its chain, 0.8 of that, 6.96A."""
    from tests.mech import test_cable_rules as w1

    class Base2(w1.Base):
        def build(self):
            super().build()
            self.t2_frame = Datum.frame(at=(self.t_x * mm, 40 * mm, 30 * mm), normal="+x")
            self.port("t2", self.t2_frame, hardware=w1.FERRULE_05)

    class Carriage2(w1.Carriage):
        def build(self):
            super().build()
            self.j2_frame = Datum.frame(at=(-150 * mm, 30 * mm, 160 * mm), normal="+x")
            self.port("j2", self.j2_frame, hardware=w1.FERRULE_05)

    class Alone(w1.Rig):
        base_kind, carriage_kind = Base2, Carriage2

    class Grouped(Alone):
        def build(self):
            super().build()
            self.z2 = Cable("CF10_4X05C", ends=(self.carriage.j2, self.base.t2), via=[self.chain], current=2 * A)

    alone, grouped = _run(Alone), _run(Grouped)
    _, message, _, _ = _rule(alone, alone.z)
    assert "CF10_4X05C rated 8.7A at 40°C (igus CF10" in message and "x grouped 1" in message and "grouped 0.8" not in \
        message, message
    _, message, _, _ = _rule(grouped, grouped.z)
    assert "CF10_4X05C rated 6.96A at 40°C (igus CF10" in message and "x grouped 0.8" in message, message
    _, message, _, _ = _rule(grouped, grouped.z2)  # and z2 rides with the motor's 2.8A
    assert "rated 6.96A" in message, message

    class Unknown(Alone):  # fix batch 7 (M3): a chain-mate with no known current is named, not silently unloaded
        def build(self):
            super().build()
            self.z2 = Cable("CF10_4X05C", ends=(self.carriage.j2, self.base.t2), via=[self.chain])

    unknown = _run(Unknown)
    _, message, _, _ = _rule(unknown, unknown.z)
    assert "CF10_4X05C rated 8.7A at 40°C (igus CF10" in message and "x grouped 1; z2 on its chain carries no known " \
           "current: not counted in the grouping)" in message, message


def test_a_signal_circuit_is_fit_checked_not_rated():
    """Decision 13: a limit switch's wire carries grbl's 5mA, its links' fits held and none rated; a 0.5mm² core into
    the board's XH limit header fails its fit."""
    def homed(spec):
        class Homed(Assembly):
            def build(self):
                self.board = Board(spec=MKS_DLC32)
                self.switch = LimitSwitch("D2HW_LONG_HINGE").at(0 * mm, 200 * mm, 0 * mm)
                self.wire = Cable(spec, ends=(self.switch.contacts, self.board.x_limit))

        return _run(Homed)

    a = homed("CF9_3X014")
    status, message, warns, inputs = _rule(a, a.wire)
    assert status == PASS and warns is None, message
    assert message.startswith("signal: 5mA (grbl's pull-up): fit only, not rated: CF9_3X014: fit only"), message
    assert all("rating not rated" in i.value for i in inputs.values()), inputs
    a = homed("CF9_4X05")
    status, message, warns, _ = _rule(a, a.wire)
    assert status == FAIL and warns == "cable-fit" and "JST_XH at board.x_limit holds" in message, message


def test_a_signal_with_no_pull_up_given_says_both_ways_once():
    """O5 T3: an input on a board no kit declares a pull-up for has no current; its cable is fit-checked, and its line
    names both ways to give one once (its board's Power.signal amps=, or the cable's current=)."""
    import dataclasses

    class Mine(Assembly):
        def build(self):
            self.board = Board(spec=dataclasses.replace(MKS_DLC32, name="my_board"))
            self.switch = LimitSwitch("D2HW_LONG_HINGE").at(0 * mm, 200 * mm, 0 * mm)
            self.wire = Cable("CF9_3X014", ends=(self.switch.contacts, self.board.x_limit))

    a = _run(Mine)
    status, message, warns, _ = _rule(a, a.wire)
    assert status == PASS and warns is None, message
    assert message.startswith("board.x_limit: signal: its pull-up current is not given: fit only, not rated; give it "
                              "as Power.signal(\"in\", amps=) on the input's board or as Cable(..., current=)"), message
    assert message.count("current=") == 1 and "grbl" not in message, message


def test_the_drop_is_an_info_line():
    """Decision 16: 2000mm of CF9_4X05 out and back (0.156Ω, IEC 60228) at 5A drops 0.78V, 3.2% of the 24V source:
    an info line in the resistance record, its verdict unchanged."""
    a = _one("CF9_4X05", 5 * A, length=2000 * mm)
    status, message, warns, inputs = _rule(a, a.c, rule=_resistance)
    assert status == PASS and warns is None, message
    assert "0.156Ω out and back over 2000mm of 0.5mm²" in message and "drop 0.78V at 5A, 3.2% of 24V" in message, \
        message
    assert "drop" in inputs


def test_ambient_is_an_argument():
    """8A on CF9_4X05: 8.7A at 40°C passes, 7.13A at 50°C warns."""
    a = _one("CF9_4X05", 8 * A)
    _, at40, warns40, _ = _rule(a, a.c, ambient=40)
    _, at50, warns50, _ = _rule(a, a.c, ambient=50)
    assert warns40 is None and "rated 8.7A" in at40, at40
    assert warns50 == "cable-current" and "rated 7.13A at 50°C" in at50, at50


def test_ambient_is_a_plain_number():
    class Bad(Assembly):
        def build(self):
            self.src = Src()
            self.load = Load(amps=1 * A).at(200 * mm, 0 * mm, 0 * mm)
            self.c = Cable("CF9_4X05", ends=(self.src.dc_out, self.load.dc_in))

    a = _run(Bad)
    with pytest.raises(ModelError) as err:
        cables_ok(a, ambient=40 * V)
    assert err.value.code == "bad-check-args" and "ambient" in str(err.value)


# --- the check cache: the ambient and a pass-through's motor side are keyed ------------------------------------------

PROJECT = """\
from aicad import A, Assembly, Box, Datum, Part, Power, V, mm
from aicad.kits.wiring import Cable, cables_ok
from aicad.kits.wiring.device_sockets import Socket

BLOCK = Socket("FIX_BLOCK", rating=16.0, volts=300.0, wire=(0.2, 2.5), takes=("ferrule",), pitch=5.08,
               ferrule_max=2.5, source="a fixture")


class Src(Part):
    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(60 * mm, 40 * mm, 20 * mm)
        self.out_frame = Datum.frame(at=(30 * mm, 0 * mm, 10 * mm), normal="+x")
        self.port("dc_out", self.out_frame, hardware=BLOCK, power=Power.out(24 * V, 20 * A, source="a fixture"))


class Driver(Part):
    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(60 * mm, 40 * mm, 20 * mm)
        self.dc_frame = Datum.frame(at=(-30 * mm, 0 * mm, 10 * mm), normal="-x")
        self.motor_frame = Datum.frame(at=(30 * mm, 0 * mm, 10 * mm), normal="+x")
        self.port("dc_in", self.dc_frame, hardware=BLOCK,
                  power=Power.into(24 * V, feeds=("motor",), share=0.67, source="a fixture"))
        # W3 fix batch 16: a 12A top, so the 12A motor runs at its own (the walk holds a load over the top at it)
        self.port("motor", self.motor_frame, hardware=BLOCK, power=Power.out(None, 12 * A, set_by="motor",
                                                                             source="a fixture"))


class Motor(Part):
    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(40 * mm, 30 * mm, 20 * mm)
        self.in_frame = Datum.frame(at=(-20 * mm, 0 * mm, 10 * mm), normal="-x")
        self.port("lead", self.in_frame, hardware=BLOCK, power=Power.into(None, amps={amps} * A, source="a fixture"))


class Bay(Assembly):
    def build(self):
        self.src = Src()
        self.driver = Driver().at(200 * mm, 0 * mm, 0 * mm)
        self.feed = Cable("CF9_4X05", ends=(self.src.dc_out, self.driver.dc_in))
        self.port("motor", self.driver.motor)

    def checks(self):
        yield from cables_ok(self, ambient={ambient})


class Machine(Assembly):
    def build(self):
        self.bay = Bay()
        self.motor = Motor().at(450 * mm, 0 * mm, 0 * mm)
        self.cable = Cable("CF9_4X05", ends=(self.bay.motor, self.motor.lead))

    def checks(self):
        yield from cables_ok(self, ambient={ambient})


__main_part__ = Machine
"""


def _write(root, **state):
    (root / "parts").mkdir(parents=True, exist_ok=True)
    (root / "parts" / "machine.py").write_text(PROJECT.format(**state))
    (root / "project.toml").write_text('[project]\nprocess = "fdm"\n')


def _feed(result, path="machine.bay"):
    name = "cables_ok(feed): current" if path == "machine.bay" else "cables_ok(bay.feed): current"
    [c] = [c for c in result.checks if c.name == name and c.path == path]
    return c


def _stats(result) -> tuple:
    stats = result.check_cache
    return set(stats["hits"]), set(stats["misses"]), {label for label, _ in stats["uncached"]}


def _same(cached, fresh):
    def rows(r):
        return [[c.name, c.status, c.message, c.warns, [[i.name, repr(i.value)] for i in c.inputs]] for c in r.checks]

    assert rows(cached) == rows(fresh)


def test_the_check_cache_keys_the_ambient_and_a_pass_throughs_motor_side(tmp_path):
    """Two builds, two ambients, two verdicts (8A of feed: 0.67 x 12A, at 40°C 8.7A passes, at 50°C 7.13A warns);
    then the motor at the root, beyond the bay's driver, draws less: the bay's feed current re-measures (its circuit
    names the root's motor cable), never a stale replay (W3 Task 5's review I1)."""
    root, cache = tmp_path / "m", BuildCache(None)
    _write(root, amps=12, ambient=40)
    first = build_file("parts/machine.py", root=root, cache=cache)
    assert _feed(first).warns is None and "8.04A" in _feed(first).message, _feed(first).message
    _write(root, amps=12, ambient=50)
    cached, fresh = build_file("parts/machine.py", root=root, cache=cache), build_file("parts/machine.py", root=root)
    _same(cached, fresh)
    for path in ("machine", "machine.bay"):
        assert _feed(cached, path).warns == "cable-current" and "at 50°C" in _feed(cached, path).message, \
            _feed(cached, path).message
    hits, misses, uncached = _stats(cached)
    assert "machine: cables_ok(bay.feed): current" in misses  # the root's, keyed: the ambient re-measures it
    _write(root, amps=6, ambient=50)
    cached, fresh = build_file("parts/machine.py", root=root, cache=cache), build_file("parts/machine.py", root=root)
    _same(cached, fresh)
    assert _feed(cached).warns is None and "4.02A" in _feed(cached).message, _feed(cached).message
    hits, misses, uncached = _stats(cached)
    assert "machine.bay: cables_ok(feed): bend" in hits  # the bay's tree is unchanged ...
    assert "machine.bay: cables_ok(feed): current" in misses  # ... but its feed's current reads the root's motor


SCOPED = """\
from aicad import A, Assembly, Box, Datum, Part, Power, V, mm
from aicad.kits.wiring import Cable, cables_ok
from aicad.kits.wiring.device_sockets import Socket

BLOCK = Socket("FIX_BLOCK", rating=30.0, volts=300.0, wire=(0.2, 2.5), takes=("ferrule",), pitch=5.08,
               ferrule_max=2.5, source="a fixture")


class Src(Part):
    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(60 * mm, 40 * mm, 20 * mm)
        self.out_frame = Datum.frame(at=(30 * mm, 0 * mm, 10 * mm), normal="+x")
        self.port("dc_out", self.out_frame, hardware=BLOCK, power=Power.out(24 * V, 30 * A, source="a fixture"))


class Load(Part):
    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(40 * mm, 30 * mm, 20 * mm)
        self.in_frame = Datum.frame(at=(-20 * mm, 0 * mm, 10 * mm), normal="-x")
        self.port("dc_in", self.in_frame, hardware=BLOCK, power=Power.into(24 * V, amps=12 * A, source="a fixture"))


class Machine(Assembly):
    def build(self):
        self.src = Src()
        self.load1 = Load().at(200 * mm, 0 * mm, 0 * mm)
        self.load2 = Load().at(200 * mm, 100 * mm, 0 * mm)
        self.c1 = Cable("CF9_4X05", ends=(self.src.dc_out, self.load1.dc_in))
        self.c2 = Cable("CF9_4X05", ends=(self.src.dc_out, self.load2.dc_in))
        self.allow("cable-current", on=self.c1, reason="the test's own: c1 only")

    def checks(self):
        yield from cables_ok(self)


__main_part__ = Machine
"""


def test_an_allow_on_a_cable_covers_that_cables_current_only(tmp_path):
    """Fix batch 7 (M1): `allow("cable-current", on=self.c1)` suppresses c1's over-current warning (12A on CF9_4X05's
    8.7A at 40°C), and c2's, on the same source, still warns; the same from the caches on a second build."""
    root, cache = tmp_path / "m", BuildCache(None)
    (root / "parts").mkdir(parents=True)
    (root / "parts" / "machine.py").write_text(SCOPED)
    (root / "project.toml").write_text('[project]\nprocess = "fdm"\n')
    for result in (build_file("parts/machine.py", root=root, cache=cache),
                   build_file("parts/machine.py", root=root, cache=cache)):
        found = {d.message.split(":")[0]: d for d in result.diagnostics if d.code == "cable-current"}
        assert set(found) == {"cables_ok(c1)", "cables_ok(c2)"}, [d.message for d in result.diagnostics]
        assert found["cables_ok(c1)"].suppressed_reason == "the test's own: c1 only"
        assert found["cables_ok(c2)"].suppressed_reason is None
        assert not any(d.code == "unused-allow" for d in result.diagnostics)
