"""W3 Task 5 (spec §2 circuits; Decisions 3, 8-13): each cable's current from its circuit, on a star, a daisy chain,
a pass-through and a junction; loops and two sources refused naming their cables; terminals= at a socket port."""
from types import SimpleNamespace

import pytest

from aicad import A, Assembly, V, W, mm
from aicad.errors import AicadError
from aicad.kits.cnc import Board
from aicad.kits.devices import LimitSwitch
from aicad.kits.wiring import Cable
from aicad.kits.wiring.cables import end_sense
from aicad.kits.wiring.circuits import circuits
from aicad.kits.cnc.pull_up import SIGNAL_AMPS
from aicad.kits.cnc.board_data import MKS_DLC32
from tests.w3_fixtures import Junction, Load, Pass, Src, motor_on


def _rec(a):
    a.record()
    return circuits(a)


class Star(Assembly):
    def build(self):
        self.src = Src()
        self.a, self.b = Load(amps=2 * A).at(100 * mm, 0 * mm, 0 * mm), Load(amps=3 * A).at(0 * mm, 100 * mm, 0 * mm)
        self.ca = Cable("CF9_4X05", ends=(self.src.dc_out, self.a.dc_in))
        self.cb = Cable("CF9_4X05", ends=(self.src.dc_out, self.b.dc_in))  # two cables at one socket port


def test_a_star_carries_each_branch_and_the_supply_draws_both():
    star = Star()
    c = _rec(star)
    assert c.current(star.ca).amps == 2 * A and c.current(star.cb).amps == 3 * A
    assert c.draw(star.src.ports["dc_out"]).amps == 5 * A
    assert c.draw(star.src.ports["dc_out"]).watts == 120 * W  # at the source's 24V
    assert c.of(star.ca) is c.of(star.cb) and c.of(star.ca).kind == "power" and c.of(star.ca).volts == 24 * V
    assert not c.refusals


class Chain(Assembly):
    def build(self):
        self.src = Src()
        self.a = Load(amps=2 * A, through=True).at(100 * mm, 0 * mm, 0 * mm)  # its in and out on one block
        self.b = Load(amps=3 * A).at(200 * mm, 0 * mm, 0 * mm)
        self.c1 = Cable("CF9_4X05", ends=(self.src.dc_out, self.a.dc_in))
        self.c2 = Cable("CF9_4X05", ends=(self.a.dc_in, self.b.dc_in))


def test_a_daisy_chain_carries_more_nearer_the_source():
    ch = Chain()
    c = _rec(ch)
    assert c.current(ch.c1).amps == 5 * A and c.current(ch.c2).amps == 3 * A


def test_a_driver_draws_its_share_of_its_motors_current():
    a = motor_on(Pass, "LEAD_23HS22", junction="JST_VH")
    c = _rec(a)
    motor_amps = a.motor.ports["lead"].power.amps
    assert c.current(a.motor_cable).amps == motor_amps  # through the junction, the lead and the chain cable alike
    assert c.current(a.lead).amps == motor_amps
    assert c.current(a.feed).amps == pytest.approx(0.67 * motor_amps)
    assert "Gecko" in c.current(a.feed).source.title
    assert c.draw(a.driver.ports["motor"]).watts is None  # a driver's motor output has no rail volts
    assert c.of(a.lead) is c.of(a.motor_cable) and c.of(a.lead) is not c.of(a.feed)


def test_a_loop_is_refused_naming_its_two_cables():
    class Loop(Star):
        def build(self):
            super().build()
            self.cc = Cable("CF9_4X05", ends=(self.a.dc_in, self.b.dc_in))

    loop = Loop()
    c = _rec(loop)
    [why] = c.refusals
    # fix batch 6 (Task 5's M5): cables and ports named alike, below the root
    assert "loop" in why and ("cc and cb" in why or "cc and ca" in why) and "src.dc_out" in why and "loop." not in why
    assert c.of(loop.ca) is None and c.refused(loop.cc) == why  # still recorded; the checks raise it


def test_two_sources_are_refused_naming_both_ports():
    class Two(Assembly):
        def build(self):
            self.s1, self.s2 = Src(), Src().at(0 * mm, 200 * mm, 0 * mm)
            self.c = Cable("CF9_4X05", ends=(self.s1.dc_out, self.s2.dc_out))

    [why] = _rec(Two()).refusals
    assert "s1.dc_out" in why and "s2.dc_out" in why


def test_a_pass_through_feeding_itself_is_refused():
    class Self(Assembly):
        def build(self):
            self.d = Pass()
            self.c = Cable("CF9_4X05", ends=(self.d.motor, self.d.dc_in))

    [why] = _rec(Self()).refusals
    assert "feeds itself" in why and "d.dc_in" in why and "d.motor" in why


def test_a_given_current_wins_and_the_record_keeps_the_circuits():
    class Given(Assembly):
        def build(self):
            self.src = Src()
            self.a = Load(amps=2 * A).at(100 * mm, 0 * mm, 0 * mm)
            self.ca = Cable("CF9_4X05", ends=(self.src.dc_out, self.a.dc_in), current=4 * A)

    g = Given()
    cur = _rec(g).current(g.ca)
    assert cur.amps == 4 * A and cur.given and "2A" in cur.rule


def test_a_watts_load_draws_watts_over_the_circuits_volts():
    class Lamp(Assembly):
        def build(self):
            self.src = Src(volts=48 * V)
            self.a = Load(watts=96 * W, volts=48 * V).at(100 * mm, 0 * mm, 0 * mm)
            self.ca = Cable("CF9_4X05", ends=(self.src.dc_out, self.a.dc_in))

    lamp = Lamp()
    cur = _rec(lamp).current(lamp.ca)
    assert cur.amps == 2 * A and "96W" in cur.rule and "48V" in cur.rule


def test_a_signal_circuit_carries_the_pull_up_current():
    class Homed(Assembly):
        def build(self):
            self.board = Board(spec=MKS_DLC32)
            self.switch = LimitSwitch("D2HW_LONG_HINGE").at(0 * mm, 200 * mm, 0 * mm)
            self.wire = Cable("CF9_3X014", ends=(self.switch.contacts, self.board.x_limit))

    h = Homed()
    c = _rec(h)
    [sig] = c.signals()
    assert sig.kind == "signal" and c.of(h.wire) is sig
    cur = c.current(h.wire)
    assert cur.amps == SIGNAL_AMPS == 0.005 * A and "grbl" in cur.rule and "grbl" in cur.source.title


def test_terminals_at_a_socket_port_default_to_the_cores_ferrule():
    star = Star()
    star.record()
    assert star.ca.terminal_at(0).name == "FERRULE_05"
    assert star.ca.terminal_at(0) is star.ca.terminal_at(1) or star.ca.terminal_at(1).name == "FERRULE_05"
    with pytest.raises(AicadError) as err:
        Cable("CF9_4X05", ends=(star.src.dc_out, star.a.dc_in), terminals=("JST_XH", None, None))
    assert "terminals=" in str(err.value) and err.value.code == "bad-cable"


def test_terminals_given_and_a_headers_mate():
    star = Star()
    star.record()
    given = Cable("CF9_4X05", ends=(star.src.dc_out, star.a.dc_in), terminals=("FERRULE_075", None))
    assert given.terminal_at(0).name == "FERRULE_075" and given.terminal_at(1).name == "FERRULE_05"
    with pytest.raises(AicadError, match="terminals="):
        Cable("CF9_4X05", ends=(star.src.dc_out, star.a.dc_in), terminals=("NO_SUCH", None))
    board = Board(spec=MKS_DLC32)
    board.record()
    header = next(p for p in board.ports.values() if getattr(p.hardware, "mate", None))
    to_header = Cable("CF9_3X014", ends=(star.src.dc_out, header))
    assert to_header.terminal_at(1).name == header.hardware.mate  # a header takes its mating housing


def test_terminals_at_a_terminal_port_must_be_its_own():
    class WithJ(Star):
        def build(self):
            super().build()
            self.j = Junction().at(0 * mm, -100 * mm, 0 * mm)

    star = WithJ()
    star.record()
    Cable("CF9_4X05", ends=(star.src.dc_out, star.j.j), terminals=(None, "JST_XH"))  # the port's own: fine
    with pytest.raises(AicadError) as err:
        Cable("CF9_4X05", ends=(star.src.dc_out, star.j.j), terminals=(None, "JST_VH"))
    assert "j.j" in str(err.value) and "terminals=" in str(err.value) and err.value.code == "bad-cable"


def test_a_socket_port_takes_several_cables_and_is_no_junction():
    star = Star()
    star.record()
    assert end_sense(star.ca) == -1 and end_sense(star.cb) == -1  # both start at dc_out: no refusal
    ch = Chain()
    ch.record()
    assert end_sense(ch.c1) == -1  # c2 starts where c1 ends, on a block: c1 arrives as at any terminal


def test_a_w1_cable_with_no_power_keeps_its_rules():
    from tests.w3_fixtures import w1_motor_to_tray
    a = w1_motor_to_tray()
    c = _rec(a)
    assert c.of(a.cable) is None  # no source: cable_current's W1 rules apply, unchanged


def test_cable_current_reads_the_walk_first():
    from aicad.kits.wiring.kernel.cable_lengths import _current, cable_current

    star = Star()
    star.record()
    node = SimpleNamespace(part=star)
    amps, origin = cable_current(node, star.ca)
    assert amps == 2.0 and "src.dc_out" in origin and "a.dc_in" in origin
    _, message, warns, _ = _current(node, SimpleNamespace(cable=star.cb), None)
    assert message.startswith("3A (") and "FERRULE_05" in message and warns is None


def test_cable_current_on_no_circuit_is_w1s():
    from aicad.kits.wiring.kernel.cable_lengths import cable_current
    from tests.w3_fixtures import w1_motor_to_tray

    a = w1_motor_to_tray()
    a.record()
    assert cable_current(SimpleNamespace(part=a), a.cable) == (2.8, "motor's winding")


def test_cable_current_raises_a_refused_circuit():
    from aicad.kits.wiring.kernel.cable_lengths import cable_current

    class Two(Assembly):
        def build(self):
            self.s1, self.s2 = Src(), Src().at(0 * mm, 200 * mm, 0 * mm)
            self.c = Cable("CF9_4X05", ends=(self.s1.dc_out, self.s2.dc_out))

    two = Two()
    two.record()
    with pytest.raises(AicadError, match="s2.dc_out") as err:
        cable_current(SimpleNamespace(part=two), two.c)
    assert err.value.code == "bad-cable"


def test_two_switches_on_one_input_make_one_signal_circuit():
    """Two NC switches in series on one input are not two sources refused: `wired` (Task 7) reads `sources`."""
    class Series(Assembly):
        def build(self):
            self.board = Board(spec=MKS_DLC32)
            self.s1 = LimitSwitch("D2HW_LONG_HINGE").at(0 * mm, 200 * mm, 0 * mm)
            self.s2 = LimitSwitch("D2HW_LONG_HINGE").at(0 * mm, 300 * mm, 0 * mm)
            self.w1 = Cable("CF9_3X014", ends=(self.s1.contacts, self.s2.contacts))
            self.w2 = Cable("CF9_3X014", ends=(self.s2.contacts, self.board.x_limit))

    s = Series()
    c = _rec(s)
    assert not c.refusals
    [sig] = c.signals()
    assert [str(p).split(".", 1)[1] for p in sig.sources] == ["s1.contacts", "s2.contacts"]  # as the cables name them
    assert c.current(s.w1).amps == c.current(s.w2).amps == SIGNAL_AMPS


def test_a_power_and_a_signal_output_on_one_circuit_are_refused():
    class Mixed(Assembly):
        def build(self):
            self.src = Src()
            self.s1 = LimitSwitch("D2HW_LONG_HINGE").at(0 * mm, 200 * mm, 0 * mm)
            self.w = Cable("CF9_3X014", ends=(self.src.dc_out, self.s1.contacts))

    [why] = _rec(Mixed()).refusals
    assert "two sources" in why and "src.dc_out" in why and "s1" in why


# --- fix batch 6 (Task 5's review: I1, I2, M1, M2, M4, M5) ------------------------------------------------------------

class Unfigured(Assembly):
    """A driver whose motor output feeds a load with no amps or watts (I2's first probe)."""

    def build(self):
        self.src = Src()
        self.d = Pass().at(300 * mm, 0 * mm, 0 * mm)
        self.m = Load().at(600 * mm, 0 * mm, 0 * mm)
        self.feed = Cable("CF9_4X05", ends=(self.src.dc_out, self.d.dc_in))
        self.motor = Cable("CF9_4X05", ends=(self.d.motor, self.m.dc_in))


def test_a_pass_through_over_a_load_with_no_figure_draws_no_figure():
    """I2: the feed's current is not known (None, naming the load), never a found 0A; cable_current keeps the walk's
    reason (M1) and the current rule says it."""
    from aicad.kits.wiring.kernel.cable_lengths import _current, cable_current

    a = Unfigured()
    c = _rec(a)
    assert c.current(a.motor).amps is None
    feed = c.current(a.feed)
    assert feed.amps is None and "m.dc_in" in feed.rule and "not known" in feed.rule, feed.rule
    a_node = SimpleNamespace(part=a)
    amps, why = cable_current(a_node, a.feed)
    assert amps is None and "m.dc_in" in why, why
    _, message, warns, _ = _current(a_node, SimpleNamespace(cable=a.feed), None)
    assert message.startswith("no current known (the circuit from src.dc_out: ") and warns is None, message


def test_two_drivers_feeding_each_other_leave_no_figure():
    """I2's second probe: a's motor output feeds b's input and b's feeds a's: refused, and no cable gets 0A."""
    class Pair(Assembly):
        def build(self):
            self.src = Src()
            self.a = Pass().at(300 * mm, 0 * mm, 0 * mm)
            self.b = Pass().at(300 * mm, 300 * mm, 0 * mm)
            self.feed = Cable("CF9_4X05", ends=(self.src.dc_out, self.a.dc_in))
            self.ab = Cable("CF9_4X05", ends=(self.a.motor, self.b.dc_in))
            self.ba = Cable("CF9_4X05", ends=(self.b.motor, self.a.dc_in))

    p = Pair()
    c = _rec(p)
    assert c.refusals
    for cable in (p.feed, p.ab, p.ba):
        cur = c.current(cable)
        assert cur is None or cur.amps is None or cur.amps.value > 0, (cable.path, cur)


def test_a_refused_circuits_source_has_no_draw():
    """M4: two sources refused: neither states a 0A draw."""
    class Two(Assembly):
        def build(self):
            self.s1, self.s2 = Src(), Src().at(0 * mm, 200 * mm, 0 * mm)
            self.c = Cable("CF9_4X05", ends=(self.s1.dc_out, self.s2.dc_out))

    two = Two()
    c = _rec(two)
    assert c.draw(two.s1.ports["dc_out"]) is None and c.draw(two.s2.ports["dc_out"]) is None
    [why] = c.refusals
    assert "s1.dc_out and s2.dc_out both give power" in why and "two." not in why, why


def test_the_refusal_texts_read():
    """M5: a cable whose two ends are one port, and a power and a signal output on one circuit."""
    class Same(Assembly):
        def build(self):
            self.src = Src()
            self.c = Cable("CF9_4X05", ends=(self.src.dc_out, self.src.dc_out))

    [why] = _rec(Same()).refusals
    assert "c ends where it starts, at src.dc_out" in why and "take it out" in why, why

    class Mixed(Assembly):
        def build(self):
            self.src = Src()
            self.s1 = LimitSwitch("D2HW_LONG_HINGE").at(0 * mm, 200 * mm, 0 * mm)
            self.w = Cable("CF9_3X014", ends=(self.src.dc_out, self.s1.contacts))

    [why] = _rec(Mixed()).refusals
    assert "are a power output and a signal output" in why and "give power" not in why, why


def test_the_pull_up_is_a_derived_figure():
    """M2: grbl's wiki is firmware documentation, the 5mA derived from it: typical, its note saying so (the cnc
    kit's since O5 T3)."""
    from aicad.kits.cnc.pull_up import PULL_UP

    assert PULL_UP.kind == "typical" and PULL_UP.note.startswith("derived:")


def test_a_feeds_current_rule_names_its_motor_cable():
    """I1: a feed's current depends on its driver's motor circuit; cables_ok's current and resistance rules name
    those cables (CableRule.circuit), so the check cache keys them (tests/test_current.py builds it twice)."""
    from aicad.kits.wiring import cables_ok
    from aicad.kits.wiring.cable_checks import circuit_cables

    a = Unfigured()
    a.record()
    assert a.motor in circuit_cables(a.feed)
    rules = {r.rule: r for r in cables_ok(a) if r.cable is a.feed}
    assert a.motor in rules["current"].circuit and a.motor in rules["resistance"].circuit
    assert rules["bend"].circuit == ()
