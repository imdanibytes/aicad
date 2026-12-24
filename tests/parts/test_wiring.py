"""W5 Task 3 (spec §3, §4; criterion 1): the nets (`aicad.kits.wiring.nets`) and `wiring_ok`'s rules on the bed's small
machines (`tests/parts/w5_bed.py`): each passes as wired, and each seeded fault fails naming its fix: a swapped phase
(A+ and B+ on one winding), a reversed feed (+ on GND), a 3-core cable on a four-pin landing, a floating single-ended
input, two outputs on a net, an over-voltage opto; a reversed winding passes with `winding-reversed`; an unpublished
level is listed on `rated`. Then the router and the plotter, the declaration's refusals, the run's memo, a build."""
from types import SimpleNamespace

import pytest

from aicad import A, Assembly, Pin, Power, V, mm
from aicad.check_run import CheckRun, running
from aicad.checks import FAIL, PASS
from aicad.core.graph import ModelError
from aicad.kits.wiring.landing import landings_for
from aicad.kits.wiring.nets import nets_for
from aicad.kits.wiring.cable_catalogue import CableSpec
from aicad.kits.wiring.kernel.wiring_measured import measure_wiring
from aicad.kits.wiring import Cable, wiring_ok
from aicad.kits.wiring.nets import nets, node_label
from aicad.kits.wiring.wiring_checks import RULES, WiringRule, analysis, measure
from tests.parts import w5_bed as bed

SWAPPED = {1: ("A+", "A+"), 2: ("A-", "B+"), 3: ("B+", "A-"), 4: ("B-", "B-")}
REVERSED = {1: ("A+", "A-"), 2: ("A-", "A+"), 3: ("B+", "B+"), 4: ("B-", "B-")}


def results(asm, **kw) -> dict:
    """`{label: (status, message, code, inputs by name)}` of every wiring_ok rule on `asm`."""
    found = nets(asm)
    out = {}
    for d in wiring_ok(asm, **kw):
        status, message, code, inputs = measure(d, found)
        out[d.label] = (status, message, code, {i.name: i for i in inputs})
    return out


def failures(asm, **kw) -> dict:
    return {k: v[1] for k, v in results(asm, **kw).items() if v[0] != PASS}


# ---- nets -----------------------------------------------------------------------------------------------------

def test_the_nets_join_cores_commons_and_name_each_by_its_source():
    asm = bed.step()
    found = nets(asm)
    by = {n.name: sorted(node_label(k) for k in n.nodes) for n in found}
    # the supply's - joins the board's G through its ground plane (its commons) and the driver's PUL-/DIR- bridged
    assert by["psu.dc_out.GND"] == sorted(["psu.dc_out.GND", "board.dc_in.GND", "board.x_step.G", "board.limit.GND",
                                           "drv.dc_in.GND", "drv.control.PUL-", "drv.control.DIR-"])
    assert by["board.x_step.S"] == ["board.x_step.S", "drv.control.PUL+"]  # a signal's net is its output's
    assert by["psu.dc_out.+V"] == ["board.dc_in.+V", "drv.dc_in.+V", "psu.dc_out.+V"]  # a Power.out's pin
    key = (asm.drv.control, "PUL-")
    assert found.of(key) is found.named("psu.dc_out.GND") and found.of((asm.drv.control, "ENA+")) is None


def test_an_isolated_ports_minus_is_not_its_parts_common():
    asm = bed.step()
    found = nets(asm)
    # the driver's opto P1 is isolated: its PUL- is on the board's ground only through the cable's G core, so the
    # driver's own GND joins it here through the supply, never through the driver
    assert asm.drv.control.isolated
    drv_gnd = found.of((asm.drv.dc_in, "GND"))
    assert drv_gnd is found.of((asm.drv.control, "PUL-"))
    alone = bed.drive()
    assert nets(alone).of((alone.drv.control, "PUL-")) is None  # no core lands there, and no common takes it


def test_nets_are_kept_once_per_run_and_rebuilt_with_new_landings():
    asm = bed.drive()
    assert nets_for(asm) is not nets_for(asm)
    with running(CheckRun()):
        first = nets_for(asm)
        assert nets_for(asm) is first and first.landings is landings_for(asm)


# ---- each machine passes as wired ---------------------------------------------------------------------------------

@pytest.mark.parametrize("make", [bed.drive, bed.step, bed.limit, bed.mains, bed.analog])
def test_each_bed_machine_passes_as_wired(make):
    asm = make()
    got = results(asm)
    assert {k: v[1] for k, v in got.items() if v[0] != PASS} == {}
    assert all(v[2] is None for v in got.values()), {k: v[2] for k, v in got.items() if v[2]}
    assert {k.split("(", 1)[1].split(",")[0] for k in got} >= {"landed", "cores", "polarity", "rated"}


def test_the_rules_and_their_subjects():
    assert RULES == ("landed", "cores", "polarity", "levels", "reference", "firmware", "rated")
    labels = set(results(bed.step()))
    assert {"wiring_ok(landed, x_step)", "wiring_ok(cores, x_step)", "wiring_ok(polarity, board.x_step.S)",
            "wiring_ok(levels, board.x_step.S)", "wiring_ok(rated, bed)"} <= labels
    assert "wiring_ok(reference, board.pwm.IO32)" in set(results(bed.analog()))


def test_the_step_cable_lands_three_cores_bridges_the_common_and_says_the_twin_ferrule():
    status, message, _, inputs = results(bed.step())["wiring_ok(landed, x_step)"]
    assert status == PASS and "3 cores landed" in message
    assert "drv.control.PUL- holds 2 conductors" in message and "twin ferrule (0.14 + 0.14mm²)" in message, message
    assert "left open, optional: board.x_step.E, drv.control.ENA+, drv.control.ENA-" in message
    # the record: each core's pins and its nets, for wiring.md
    assert inputs["core 3"].value.startswith("board.x_step.G > drv.control.PUL-/drv.control.DIR-"), inputs["core 3"]
    assert any(i.value.startswith("psu.dc_out.GND: ") for n, i in inputs.items() if n.startswith("net "))


def test_a_limit_switch_lands_nc_on_io_and_its_net_is_named_by_the_contact():
    got = results(bed.limit())
    status, message, _, inputs = got["wiring_ok(polarity, sw.contacts.NC)"]
    assert status == PASS and "(in, nc)" in message
    assert inputs["node 2"].value == "board.limit.IO36: in limit 0 to 3.3V firmware gpio.36"


def test_the_inlets_neutral_is_w4s_single_line_said_not_failed():
    status, message, _, _ = results(bed.mains())["wiring_ok(landed, w_in)"]
    assert status == PASS and "inlet.line.N: N: not modelled (W4's single-line mains" in message, message


def test_firmware_lists_each_landed_controller_pin_and_its_gaps(monkeypatch):
    import aicad.kits.wiring.wiring_checks as w

    assert "wiring_ok(firmware, bed)" not in results(bed.step())  # a plain part: no Board, no firmware rule
    monkeypatch.setattr(w, "_is_board", lambda port: type(getattr(port, "owner", None)).__name__ == "Controller")
    status, message, _, inputs = results(bed.step())["wiring_ok(firmware, bed)"]
    assert status == PASS and message == "board.x_step.S I2SO.1; board.x_step.D I2SO.2", message
    assert inputs["board.x_step.S"].value == "I2SO.1"
    status, message, _, _ = results(bed.step(firmware=False))["wiring_ok(firmware, bed)"]
    assert status == PASS and "gaps (no firmware name: the controller file can't name them): board.x_step.S, " \
        "board.x_step.D" in message, message


# ---- criterion 1: the seeded faults --------------------------------------------------------------------------------

def test_a_swapped_phase_fails_the_motor_will_not_turn():
    got = failures(bed.drive(motor_wiring=SWAPPED))
    assert set(got) == {"wiring_ok(polarity, drv.motor.A+)", "wiring_ok(polarity, drv.motor.A-)"}, got
    message = got["wiring_ok(polarity, drv.motor.A+)"]
    assert "winding A (A+ and A-) lands on drv.motor.A+ and drv.motor.B+" in message
    assert "the motor will not turn" in message and "one phase's + and -" in message, message


def test_a_reversed_winding_passes_with_winding_reversed():
    got = results(bed.drive(motor_wiring=REVERSED))
    status, message, code, _ = got["wiring_ok(polarity, drv.motor.A-)"]
    assert status == PASS and code == "winding-reversed", (status, message)
    assert "turns the other way: swap A+ and A- or invert the axis in firmware ($3)" in message
    assert not failures(bed.drive(motor_wiring=REVERSED))


def test_a_reversed_feed_fails_reversed_naming_the_load_on_the_supplys_rail():
    got = failures(bed.drive(feed_wiring={1: ("+V", "GND"), 2: ("GND", "+V")}))
    assert set(got) == {"wiring_ok(polarity, psu.dc_out.+V)", "wiring_ok(polarity, psu.dc_out.GND)"}, got
    # fix batch 3, minor 1: a load's - on a supply's + is reversed, not a short (no one part's + meets its own -)
    assert "reversed: drv.dc_in.GND (-) on psu.dc_out.+V (+)" in got["wiring_ok(polarity, psu.dc_out.+V)"]
    assert "land each + on a + and each - on a -" in got["wiring_ok(polarity, psu.dc_out.+V)"]
    assert "a short" not in got["wiring_ok(polarity, psu.dc_out.+V)"]


def test_a_three_core_cable_on_a_four_pin_landing_fails_cores_naming_a_bigger_cable():
    got = failures(bed.step(strict=True))
    assert set(got) == {"wiring_ok(cores, x_step)"}, got  # once: landed leaves the short pins to the cores rule
    message = got["wiring_ok(cores, x_step)"]
    assert "4 cores needed, the cable has 3 (CF9_3X014)" in message, message
    assert "board.x_step.G > drv.control.PUL-/drv.control.DIR-/drv.control.ENA-" in message
    assert "a cable with 4 cores (the catalogue's CF10_4X025C)" in message and "open_ok=True" in message


def test_a_floating_single_ended_input_fails_no_return():
    assert not failures(bed.analog())
    got = failures(bed.analog(floating=True))
    assert set(got) == {"wiring_ok(reference, board.pwm.IO32)"}, got
    message = got["wiring_ok(reference, board.pwm.IO32)"]
    assert "no return: the signal floats" in message and "a return core from board.dc_in.GND to conv.dc_in.GND" in \
        message, message


def test_two_outputs_on_one_net_fail():
    got = failures(bed.two_outputs())
    assert "two outputs on one net (a.x_step.S, b.x_step.S)" in got["wiring_ok(polarity, a.x_step.S)"]


def test_an_opto_over_its_rated_volts_fails_naming_its_sources_resistor():
    got = failures(bed.step(volts=12 * V))
    assert set(got) == {"wiring_ok(levels, board.x_step.S)", "wiring_ok(levels, board.x_step.D)"}, got
    message = got["wiring_ok(levels, board.x_step.S)"]
    assert "12V on an opto input rated 5V with no series resistor: add a series resistor: 1k at 12V, 2k at 24V" in \
        message, message


def test_an_opto_under_its_volts_fails_when_it_cannot_reach_its_current_and_is_estimated_when_it_can():
    low = failures(bed.step(volts=2 * V))  # (2 - 1.2) / (5 - 1.2) x 16mA = 3.4mA, under 7mA
    assert "under its 7mA" in low["wiring_ok(levels, board.x_step.S)"], low
    got = results(bed.step(volts=3.3 * V))  # 8.8mA at best (no typical published): inside, estimated, listed
    status, message, _, _ = got["wiring_ok(levels, board.x_step.S)"]
    assert status == PASS and "estimated" in message and "its 16mA, its best case" in message, message
    assert "its current estimated at 8.84mA" in got["wiring_ok(rated, bed)"][1]


def test_an_unpublished_level_is_listed_never_passed_silently():
    got = results(bed.step(opto_level=None))
    status, message, _, _ = got["wiring_ok(levels, board.x_step.S)"]
    assert status == PASS and "not read (drv.control.PUL+'s level unpublished; listed on wiring_ok(rated))" in message
    rated = got["wiring_ok(rated, bed)"][1]
    assert "drv.control.PUL+'s level unpublished" in rated and "Pin(..., level=)" in rated, rated
    strict = failures(bed.step(opto_level=None), rated="all")
    assert set(strict) == {"wiring_ok(rated, bed)"} and strict["wiring_ok(rated, bed)"].startswith('rated="all"')


def test_a_window_holds_an_outputs_level():
    def window(level):
        from tests.parts.w5_bed import FIX, Power, device, supply

        def build(self):
            self.psu = supply(0)
            self.board = bed.board(100)
            self.conv = device("Converter", [("dc_in", Power.into(24 * V, amps=0.1 * bed.A, source=FIX), bed.DC,
                                              False),
                                             ("pwm", Power.signal("in", form="logic"),
                                              (Pin("IN", "in", net="pwm", level=level, source=FIX),), False)], 300)
            self.f1 = Cable("CF9_4X05", ends=(self.psu.dc_out, self.board.dc_in))
            self.f2 = Cable("CF9_4X05", ends=(self.psu.dc_out, self.conv.dc_in))
            self.pwm = Cable(bed.ONE, ends=(self.board.pwm, self.conv.pwm))

        return bed._machine(build)

    assert not failures(window((0 * V, 5.5 * V)))
    got = failures(window((0 * V, 3.3 * V)))
    assert "5V outside its 0 to 3.3V window: a level shifter or a divider" in got["wiring_ok(levels, board.pwm.IO32)"]


def test_a_pin_holding_more_conductors_than_its_socket_fails_naming_a_bigger_block():
    def build(self):
        self.psu = bed.supply(0)
        for i in range(3):
            d = bed.driver(200 + 50 * i)
            setattr(self, f"d{i}", d)
            setattr(self, f"f{i}", Cable("CF9_4X05", ends=(self.psu.dc_out, d.dc_in)))

    asm = bed._machine(build)
    got = failures(asm)
    assert set(got) == {"wiring_ok(landed, f0)"}, got  # said on the first cable to land there
    assert "psu.dc_out.+V holds 3 conductors, and W5_BED_BLOCK takes 1 conductor a pole (a twin ferrule holds two)" \
        in got["wiring_ok(landed, f0)"] and "distribution block" in got["wiring_ok(landed, f0)"]


def test_a_landing_refusal_fails_landed_as_bad_wiring():
    def build(self):
        self.psu = bed.supply(0)
        self.sig = bed.device("Odd", [("p", None, (Pin("S", "out", net="step", source=bed.FIX),
                                                   Pin("X", "-", source=bed.FIX)), False)], 200)
        self.c = Cable("CF9_4X05", ends=(self.psu.dc_out, self.sig.p))

    got = results(bed._machine(build))
    status, message, code, _ = got["wiring_ok(landed, c)"]
    assert status == FAIL and code == "bad-wiring" and "declare them, Cable(..., wiring=" in message, message


def test_a_needed_pin_no_cable_lands_fails_and_one_another_cable_lands_passes():
    def build(self, both):
        self.psu = bed.supply(0)
        self.drv = bed.driver(200)
        one = bed.CableSpec(name="W5_BED_ONE_RED", od=3 * mm, cores=1, k_moving=7.5, k_fixed=4, source=bed.FIX)
        self.plus = Cable(one, ends=(self.psu.dc_out, self.drv.dc_in), wiring={1: ("+V", "+V")})
        if both:
            self.minus = Cable(one, ends=(self.psu.dc_out, self.drv.dc_in), wiring={1: ("GND", "GND")})

    open_ = failures(bed._machine(lambda self: build(self, False)))
    assert "drv.dc_in.GND (-) is needed and no core of any cable at drv.dc_in lands on it" in \
        open_["wiring_ok(landed, plus)"], open_
    assert not {k for k in failures(bed._machine(lambda self: build(self, True))) if "landed" in k}


# ---- the declaration -----------------------------------------------------------------------------------------------

def test_wiring_ok_refuses_a_part_a_bad_rated_and_a_machine_with_no_landed_pin():
    from aicad import Assembly

    with pytest.raises(ModelError, match="wiring_ok takes the machine"):
        wiring_ok(bed.supply())
    with pytest.raises(ModelError, match="rated is"):
        wiring_ok(bed.drive(), rated="some")

    class Empty(Assembly):
        def build(self):
            self.psu = bed.supply(0)

    e = Empty()
    e.record()
    with pytest.raises(ModelError, match="no cable below"):
        wiring_ok(e)


def test_the_kernel_measures_a_rule_as_a_check_result():
    asm = bed.drive(motor_wiring=REVERSED)
    decl = next(d for d in wiring_ok(asm) if d.label == "wiring_ok(polarity, drv.motor.A-)")
    assert isinstance(decl, WiringRule) and decl.function == "wiring_ok"
    node = SimpleNamespace(part=asm, to_local=lambda p: p)
    result = measure_wiring(node, decl)
    assert result.passed and result.warns == "winding-reversed" and result.code is None
    assert any(i.name == "node 1" for i in result.inputs)


def test_a_build_runs_wiring_ok_and_warns_a_reversed_winding():
    from aicad import Assembly, build

    class Reversed(Assembly):
        def build(self):
            self.psu = bed.supply(0)
            self.drv = bed.driver(200)
            self.mot = bed.motor(400)
            self.feed = Cable("CF9_4X05", ends=(self.psu.dc_out, self.drv.dc_in))
            self.motor_cable = Cable("CF9_4X05", ends=(self.drv.motor, self.mot.lead), wiring=REVERSED)

        def checks(self):
            yield from wiring_ok(self)

    result = build(Reversed())
    mine = [c for c in result.checks if c.name.startswith("wiring_ok(")]
    assert mine and all(c.passed for c in mine), [c.message for c in mine if not c.passed]
    assert [d.code for d in result.diagnostics if d.code == "winding-reversed"] == ["winding-reversed"]


# ---- the router and the plotter ------------------------------------------------------------------------------------

def _example(monkeypatch, name, cls, file):
    import importlib.util
    from pathlib import Path


    from tests.helpers import example_lib

    root = Path(__file__).parents[2] / "examples" / name
    with example_lib(root):  # each example's own lib package, dropped again after
        spec = importlib.util.spec_from_file_location(f"w5_wiring_{name}", root / "parts" / file)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        m = getattr(mod, cls)()
        m.record()
    return m


def test_the_router_passes_wiring_ok_as_landed(monkeypatch):
    """Criterion 1's pass: every core of the router's 34 cables landed, its nets' polarity, the step signals' 5V on
    the DM556T's 5V optos, the converter's and governor's returns; rated lists the converter's derived pins and
    levels and the drivers' bridged PUL- on a P1 with no Socket."""
    import time

    router = _example(monkeypatch, "router", "Router", "router.py")
    start = time.process_time()
    got = results(router)
    assert time.process_time() - start < 1.0
    assert {k: v[1] for k, v in got.items() if v[0] != PASS} == {}
    # fix batch 3: the governor's M- its own net; fab gaps 2026-11-07: the fan's feed, the neutral's two returns and
    # its one net
    assert len(got) == 116 and not any(v[2] for v in got.values())
    assert "mains.inlet.line.N lands on another cable" in got["wiring_ok(landed, w_in)"][1]
    assert got["wiring_ok(polarity, mains.inlet.line.N)"][1] == "net mains.inlet.line.N: 10 pins (N), polarity holds"
    fw = got["wiring_ok(firmware, router)"][1]
    assert "board.x_step.S I2SO.1" in fw and "board.x_limit.IO36 gpio.36" in fw and "gaps" not in fw
    rated = got["wiring_ok(rated, router)"][1]
    assert rated.startswith("15 pins or levels not read") and "converter.pwm.in is derived" in rated
    # fix batch 3: the LRS-50's barrier strip gives no ferrule_max or wire range, so its twin ferrules are listed
    assert "psu24.dc_out.+V: 2 conductors in one twin ferrule, and MW_BARRIER_5 gives no ferrule_max or wire range: " \
        "the strip's twin-ferrule fit not read" in rated
    assert "drv_x.control.PUL-: 2 conductors on one pin, its port's hardware no Socket" in rated
    assert "5V, its rated volts (7mA to 16mA)" in got["wiring_ok(levels, board.x_step.S)"][1]


def test_the_plotter_passes_wiring_ok(monkeypatch):
    plotter = _example(monkeypatch, "plotter", "Plotter", "plotter.py")
    got = results(plotter)
    assert {k: v[1] for k, v in got.items() if v[0] != PASS} == {}
    assert "winding A (BK and GN) on board.motor1.M1_OUT1A and board.motor1.M1_OUT1B" in \
        got["wiring_ok(polarity, board.motor1.M1_OUT1A)"][1]


# ---- fix batch 3 -----------------------------------------------------------------------------------------------------

SWAPPED_AB = {1: ("A+", "B+"), 2: ("A-", "B-"), 3: ("B+", "A+"), 4: ("B-", "A-")}  # the windings swapped
BOTH_REVERSED = {1: ("A+", "A-"), 2: ("A-", "A+"), 3: ("B+", "B-"), 4: ("B-", "B+")}
SWAPPED_AND_REVERSED = {1: ("A+", "B-"), 2: ("A-", "B+"), 3: ("B+", "A+"), 4: ("B-", "A-")}


def test_a_motors_direction_is_read_by_parity_and_warned_once():
    """Minor 2: winding A reversed, B reversed and A and B swapped each turn the motor the other way, two cancel; the
    warning once a motor, on its A+'s net."""
    got = results(bed.drive(motor_wiring=SWAPPED_AB))
    warned = {k: v for k, v in got.items() if v[2]}
    assert set(warned) == {"wiring_ok(polarity, drv.motor.B+)"} and not failures(bed.drive(motor_wiring=SWAPPED_AB))
    assert "mot.lead turns the other way: swap B+ and B- or invert the axis in firmware ($3) (windings A and B " \
        "swapped" in warned["wiring_ok(polarity, drv.motor.B+)"][1]
    for wiring in (BOTH_REVERSED, SWAPPED_AND_REVERSED):
        got = results(bed.drive(motor_wiring=wiring))
        assert not any(v[2] for v in got.values()) and not failures(bed.drive(motor_wiring=wiring))
        assert any("turns its usual way" in v[1] and "cancel" in v[1] for v in got.values())


def test_a_common_anode_opto_passes_and_one_with_no_output_is_open():
    def build(self, port, wiring):
        self.psu = bed.supply(0)
        self.drv = bed.driver(200)
        self.src = bed.device("Sink", [("p", bed.Power.signal("out", volts=5 * V, form="logic"),
                                        (Pin("5V", "+", source=bed.FIX),
                                         Pin("S", "out", net="step", level=5 * V, source=bed.FIX)), False),
                                       ("q", bed.Power.signal("in", form="logic"),
                                        (Pin("IN", "in", net="step", source=bed.FIX), Pin("G", "-", source=bed.FIX)),
                                        False)], 100)
        self.c = Cable("CF9_3X014", ends=(getattr(self.src, port), self.drv.control), wiring=wiring,
                       spare=tuple(k for k in (1, 2, 3) if k not in wiring))

    anode = bed._machine(lambda self: build(self, "p", {1: ("5V", "PUL+"), 2: ("S", "PUL-")}))
    got = {k: v for k, v in failures(anode).items() if "polarity" in k}
    assert got == {}, got  # common anode: its in+ on the + rail, its in- sunk by the output
    open_ = bed._machine(lambda self: build(self, "q", {1: ("IN", "PUL+")}))
    got = failures(open_)
    assert any("drv.control.PUL+ (in+ step) has no output on its net: the opto is open, never lit" in v
               for k, v in got.items() if "polarity" in k), got


def test_an_opto_over_its_volts_names_its_sources_resistor_for_those_volts_first_else_computes_one():
    """Minor 3: the source's resistors once each, the one for the output's volts first; for volts it gives none,
    (V - V_rated) / i (its typical, else the middle of its range)."""
    at24 = failures(bed.step(volts=24 * V))["wiring_ok(levels, board.x_step.S)"]
    assert "add a series resistor: 2k at 24V, 1k at 12V (its source)" in at24, at24
    at9 = failures(bed.step(volts=9 * V))["wiring_ok(levels, board.x_step.S)"]
    assert "a series resistor of about 348 ohm ((9 - 5)V / 11.5mA, the middle of its 7mA to 16mA); its source " \
        "gives 1k at 12V, 2k at 24V" in at9, at9


def test_a_twin_ferrule_on_a_strip_that_gives_no_ferrule_max_or_wire_range_is_listed(monkeypatch):
    """Important 4: the twin ferrule's fit is not read where the socket gives neither figure: said and rated."""
    strip = bed.Socket("W5_BED_STRIP", rating=16.0, volts=300.0, takes=("ferrule",), pitch=5.08,
                       what="a bed's strip with no ferrule_max or wire range", source=bed.FIX)
    monkeypatch.setattr(bed, "BLOCK", strip)
    got = results(bed.step())
    status, message, _, _ = got["wiring_ok(landed, x_step)"]
    assert status == PASS and "a twin ferrule (0.14 + 0.14mm²; its fit not read: W5_BED_STRIP gives no " \
        "ferrule_max or wire range)" in message, message
    assert "drv.control.PUL-: 2 conductors in one twin ferrule, and W5_BED_STRIP gives no ferrule_max or wire " \
        "range: the strip's twin-ferrule fit not read" in got["wiring_ok(rated, bed)"][1]


def test_an_ac_loads_open_neutral_is_said_as_w4s_single_line():
    """Minor 5: the supply's N (an ac load's, optional) left open is said with NEUTRAL_RULE, not as an optional
    pin."""
    message = results(bed.mains())["wiring_ok(landed, w_out)"][1]
    assert "psu.ac_in.N: N: not modelled (W4's single-line mains" in message, message
    assert "optional: psu.ac_in.N" not in message


def test_a_declared_core_the_cable_lacks_names_a_bigger_cable():
    from aicad.kits.wiring.cables import WiringError

    def build(self):
        self.psu = bed.supply(0)
        self.board = bed.board(100)
        self.drv = bed.driver(200)
        self.x_step = Cable("CF9_3X014", ends=(self.board.x_step, self.drv.control),
                            wiring={1: ("S", "PUL+"), 2: ("D", "DIR+"), 3: ("G", ("PUL-", "DIR-")), 4: ("E", "ENA+")})

    with pytest.raises(WiringError) as err:
        bed._machine(build)
    assert "core 4 is not one of them: a cable with 4 cores or more (the catalogue's CF10_4X025C)" in str(err.value)


def test_wiring_ok_declares_from_the_runs_own_nets():
    """Minor 7: inside a run the declaration and the measures read one `Nets` object."""
    asm = bed.step()
    with running(CheckRun()) as run:
        wiring_ok(asm)
        kept = run.kept["nets"][id(asm)][1]
        assert nets_for(asm) is kept and kept.landings is landings_for(asm)


def test_the_plotters_servo_cable_lands_its_pulse():
    """Important 5: the EiBotBoard's RB1 on the SG90's orange: all three cores of the servo's lead and cable."""
    import sys

    from tests.parts.test_wiring import _example

    mp = pytest.MonkeyPatch()
    try:
        plotter = _example(mp, "plotter", "Plotter", "plotter.py")
    finally:
        mp.undo()
        for k in [k for k in sys.modules if k == "lib" or k.startswith("lib.")]:
            sys.modules.pop(k, None)
    got = results(plotter)
    assert "servo_lead: 3 cores landed at both ends (matched), 0 spares" in got["wiring_ok(landed, servo_lead)"][1]
    assert "servo_cable: 3 cores landed at both ends (matched), 0 spares" in got["wiring_ok(landed, servo_cable)"][1]
    assert "x.servo.lead.OR returns to board.servo.RB1's - through net board.servo.GND" in \
        got["wiring_ok(reference, board.servo.RB1)"][1]
    assert "board.servo.RB1 RB1" in got["wiring_ok(firmware, plotter)"][1]


# ---- the 2026-12 review --------------------------------------------------------------------------------------------

def _onto_input(volts, level=None):
    """A `volts` rail landed on a logic input whose published window is `level`."""
    def build(self):
        self.psu = bed.device("Supply", [("dc_out", Power.out(volts, 10 * A, source=bed.FIX), bed.DC, False)])
        self.board = bed.device("Logic", [("sig", None, (Pin("IN", "in", net="limit", level=level, source=bed.FIX),
                                                         Pin("G", "-", source=bed.FIX)), False)], 100)
        self.w = Cable("CF9_4X05", ends=(self.psu.dc_out, self.board.sig),
                       wiring={1: ("+V", "IN"), 2: ("GND", "G")}, spare=(3, 4))

    return bed._machine(build)


def test_a_rail_on_a_signal_input_is_held_to_its_level():
    """#217: a supply's + is a driver as an output is: 24V on a 5V input fails, 5V passes, no level fails."""
    level = "wiring_ok(levels, psu.dc_out.+V)"
    assert "24V" in failures(_onto_input(24 * V, (2 * V, 5.5 * V)))[level]
    assert level in results(_onto_input(5 * V, (2 * V, 5.5 * V)))
    assert level not in failures(_onto_input(5 * V, (2 * V, 5.5 * V)))
    assert "a supply rail (24V) wired straight onto a signal input" in failures(_onto_input(24 * V))[level]


def test_a_twin_ferrule_takes_two_conductors_of_one_section():
    """#222: 0.5 and 1.5mm² are under the strip's 2.5mm² together, and no twin ferrule holds both."""
    from aicad.kits.wiring.wiring_tables import sundries, twin_ferrule

    def rig(*mm2s):
        def build(self):
            self.psu = bed.supply()
            for i, mm2 in enumerate(mm2s):
                spec = CableSpec(f"W5_BED_TWO_{i}", od=5 * mm, cores=2, k_moving=10, k_fixed=4, mm2=mm2 * mm * mm,
                                 source=bed.FIX)
                load = bed.device(f"Load{i}", [("dc_in", Power.into(24 * V, amps=1 * A, source=bed.FIX), bed.DC,
                                                False)], 100 * (i + 1))
                setattr(self, f"load{i}", load)
                setattr(self, f"w{i}", Cable(spec, ends=(self.psu.dc_out, load.dc_in)))

        return bed._machine(build)

    mixed, same = rig(0.5, 1.5), rig(0.75, 0.75)
    problem = failures(mixed)["wiring_ok(landed, w0)"]
    assert "one section, not 0.5 and 1.5mm²" in problem, problem
    assert failures(same) == {}
    for asm, fits in ((mixed, False), (same, True)):
        found = nets(asm)
        assert (twin_ferrule(found, (asm.psu.dc_out, "+V")) is not None) == fits  # the lists read the rule's answer
        assert any("twin ferrule" in str(row) for row in sundries(found)) == fits


def test_an_isolated_input_does_not_return_through_its_parts_common():
    """#236: an isolated input (or one with `common=False`) with no `-` of its own floats, whatever its part's supply
    shares with the output's."""
    def build(self, isolated):
        self.src = bed.device("Src", [("pwr", None, bed.DC, False),
                                      ("sig", None, (Pin("S", "out", net="step", level=5 * V, source=bed.FIX),),
                                       False)])
        self.dst = bed.device("Dst", [("pwr", None, bed.DC, False),
                                      ("sig", None, (Pin("IN", "in", net="step", level=(2 * V, 5 * V),
                                                         source=bed.FIX),), isolated)], 100)
        self.w_sig = Cable(bed.ONE, ends=(self.src.sig, self.dst.sig))
        self.w_g = Cable("CF9_4X05", ends=(self.src.pwr, self.dst.pwr))

    rule = "wiring_ok(reference, src.sig.S)"
    assert "floats" in failures(bed._machine(lambda self: build(self, True)))[rule]
    assert rule not in failures(bed._machine(lambda self: build(self, False)))


def test_a_sub_assemblys_rules_read_its_own_pins():
    """#237: `wiring_ok` on one of two machines lists its own firmware pins and unread levels, not the other's."""
    def build(self):
        self.a = quiet()
        self.b = type("B", (Assembly,), {"build": _step_build})().at(0 * mm, 500 * mm, 0 * mm)

    def quiet():
        def inner(self):
            self.psu = bed.supply(0)
            self.drv = bed.driver(200)
            self.feed = Cable("CF9_4X05", ends=(self.psu.dc_out, self.drv.dc_in))

        return type("A", (Assembly,), {"build": inner})()

    def _step_build(self):
        self.board = bed.device("Board", [("x_step", None, bed.esdg(None), False)], spec=SimpleNamespace(
            kind="board", name="BED"))
        self.drv = bed.driver(200)
        self.x_step = Cable("CF9_3X014", ends=(self.board.x_step, self.drv.control))

    asm = bed._machine(build)
    found = nets(asm)

    def read(machine):
        return {d.label: measure(d, found)[1] for d in wiring_ok(machine)}

    mine, other = read(asm.a), read(asm.b)
    assert any("firmware" in k for k in other) and not any("firmware" in k for k in mine)
    assert not [m for m in mine.values() if "b.board" in m]
    assert any("b.board.x_step.S's high volts" in m for k, m in other.items() if "rated" in k), other


def test_a_bridge_is_one_daisy_chain_in_every_output():
    """#238: a core on three pins is two link wires, pin to pin: the count, the wire list, the sundries and the
    diagram say the same ones (a star put three conductors in the first terminal)."""
    from aicad.kits.wiring.wiring_drawing import _dest
    from aicad.kits.wiring.wiring_tables import _bridge_text, sundries

    def build(self):
        self.src = bed.device("Src", [("p", None, (Pin("G", "-", source=bed.FIX),), False)])
        self.dst = bed.device("Dst", [("p", None, tuple(Pin(n, "-", source=bed.FIX) for n in ("P1", "P2", "P3")),
                                       False)], 100)
        self.w = Cable(bed.ONE, ends=(self.src.p, self.dst.p), wiring={1: ("G", ("P1", "P2", "P3"))})

    asm = bed._machine(build)
    found = nets(asm)
    landing = found.landings.of(asm.w)
    (core, end), = landing.bridges
    assert [(a.pin.name, b.pin.name) for a, b in core.links(end)] == [("P1", "P2"), ("P2", "P3")]
    count = analysis(found).count
    assert [count[asm.dst.p, n] for n in ("P1", "P2", "P3")] == [2, 2, 1]
    text = _bridge_text(landing, core, end, SimpleNamespace(nets=found))
    assert "P1" in text and "P2" in text and "P3" in text
    assert any("2" in str(row) and "link" in str(row) for row in sundries(found)), sundries(found)
    said = {n: _dest("dst", asm.dst.p, n, landing, core, end).text for n in ("P1", "P2", "P3")}
    assert "P2" in said["P1"] and "P3" not in said["P1"] and "P3" in said["P2"] and "P2" in said["P3"], said
