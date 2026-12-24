"""W5 fix batch 3 (spec §9, criterion 1, on the real machine): `wiring_ok` on the recorded router (no OCCT build), each
seeded fault failing naming its fix: a swapped phase, a reversed feed, ENA made needed, a floating return, step and dir
swapped, a reversed opto, a PWM output onto the governor's 0-10V input, a reversed spindle (the governor's low-side
switched M-, `common=False`: reversed, never a ground short), the DLC32's step at 3.3V on the DM556T's 4 to 5V high
window; and a declared copy of every landing the router matches passes. Each seed patches the router's own source
text (as a user would write it) or a recorded port's pins, then records it again."""
import dataclasses
import types
from pathlib import Path

import pytest

from aicad import V
from aicad.checks import PASS
from aicad.kits.wiring import wiring_ok
from aicad.kits.wiring.landing import landings
from aicad.kits.wiring.nets import Nets, nets, node_label
from aicad.kits.wiring.wiring_checks import measure

ROOT = Path(__file__).parents[2] / "examples" / "router"
SOURCE = (ROOT / "parts" / "router.py").read_text()

STEP = 'setattr(self, f"{name}_step", Cable("CF9_3X014", ends=(getattr(self.board, f"{name}_step"), drv.control),'
FEED = 'setattr(self, f"{name}_feed", Cable("CF9_4X05", ends=(self.psu.dc_out, drv.dc_in)))'
XC = 'self.x_cable = Cable("CF9_4X05", ends=(self.x.mplate.x_join, self.drv_x.motor))'
PWM = ('self.pwm = Cable("CF9_3X014", ends=(self.board.spindle_ttl, self.converter.pwm), via=[self.zc2],\n'
       '                         over=[self.c_gov])')
SPEED = 'self.speed = Cable("CF9_3X014", ends=(self.converter.out, self.governor.control), via=[self.foot])'
SPINDLE = 'self.sp_cable = Cable("CF10_4G15C", ends=(self.x.spindle.lead, self.governor.spindle),'


def _x_step(wiring: str) -> list:
    """X's step cable declared `wiring` (Python text), Y's and Z's matched."""
    return [(STEP, STEP[:-1] + ', **({' + wiring + '} if name == "x" else {}),')]


@pytest.fixture
def router(monkeypatch):
    """`router(patches)`: the router recorded from its source with `patches` `[(old, new)]` applied (each `old` must
    be in it), its example's `lib` package on the path."""
    from tests.helpers import example_lib

    def make(patches=()):
        text = SOURCE
        for old, new in patches:
            assert old in text, old[:60]
            text = text.replace(old, new)
        mod = types.ModuleType("w5_router_seeded")
        mod.__file__ = str(ROOT / "parts" / "router.py")
        with example_lib(ROOT):
            exec(compile(text, mod.__file__, "exec"), mod.__dict__)
            r = mod.Router()
            r.record()
        return r

    return make


def failures(machine, found=None) -> dict:
    found = found or nets(machine)
    out = {}
    for d in wiring_ok(machine):
        status, message, _, _ = measure(d, found)
        if status != PASS:
            out[d.label] = message
    return out


def test_a_swapped_phase_fails_the_motor_will_not_turn(router):
    got = failures(router([(XC, XC[:-1] + ', wiring={1: ("1", "A+"), 2: ("2", "B+"), 3: ("3", "A-"), '
                                          '4: ("4", "B-")})')]))
    assert set(got) == {"wiring_ok(polarity, drv_x.motor.A+)", "wiring_ok(polarity, drv_x.motor.A-)"}, got
    assert "two different driver phases: the motor will not turn" in got["wiring_ok(polarity, drv_x.motor.A+)"]


def test_a_reversed_feed_fails_reversed_on_the_supplys_rail(router):
    got = failures(router([(FEED, 'setattr(self, f"{name}_feed", Cable("CF9_4X05", ends=(self.psu.dc_out, '
                                  'drv.dc_in), **({"wiring": {1: ("-V(1)", "+V"), 2: ("+V(1)", "GND")}, "spare": '
                                  '(3, 4)} if name == "y" else {})))')]))
    assert set(got) == {"wiring_ok(polarity, psu.dc_out.-V(1))", "wiring_ok(polarity, psu.dc_out.+V(1))"}, got
    assert "reversed: drv_y.dc_in.+V (+) on psu.dc_out.-V(1) (-): land each + on a + and each - on a -" in \
        got["wiring_ok(polarity, psu.dc_out.-V(1))"]


def test_ena_made_needed_fails_cores_on_each_three_core_step_cable(router, monkeypatch):
    from aicad.kits.devices import devices as elec

    plain = elec.driver_pins

    def needed_ena(spec):
        out = plain(spec)
        out["control"] = tuple(dataclasses.replace(p, open_ok=False) for p in out["control"])
        return out

    monkeypatch.setattr(elec, "driver_pins", needed_ena)
    got = failures(router())
    assert set(got) == {f"wiring_ok(cores, {a}_step)" for a in "xyz"}, got
    message = got["wiring_ok(cores, x_step)"]
    assert "4 cores needed, the cable has 3 (CF9_3X014)" in message and "CF10_4X025C" in message, message
    assert "open_ok=True" in message  # a signal's pins: the sheet may let them stay open


def test_a_speed_cable_with_no_return_core_floats(router):
    got = failures(router([(SPEED, SPEED[:-1] + ', wiring={1: ("out", "0-10V")}, spare=(2, 3))')]))
    assert "no return: the signal floats" in got["wiring_ok(reference, converter.out.out)"], got
    assert "governor.control.GND (-) is needed" in got["wiring_ok(landed, speed)"]
    assert "open_ok" not in got["wiring_ok(landed, speed)"]  # minor 4: a rail is never left open by choice


def test_step_and_dir_swapped_fail_naming_the_cores(router):
    got = failures(router(_x_step('"wiring": {1: ("S", "DIR+"), 2: ("D", "PUL+"), 3: ("G", ("PUL-", "DIR-"))}')))
    assert set(got) == {"wiring_ok(polarity, board.x_step.S)", "wiring_ok(polarity, board.x_step.D)"}, got
    assert "step onto dir: board.x_step.S (step) lands on drv_x.control.DIR+ (dir): swap cores 1 and 2 of x_step" in \
        got["wiring_ok(polarity, board.x_step.S)"]


def test_a_reversed_opto_fails_its_led_never_conducts(router):
    got = failures(router(_x_step('"wiring": {1: ("S", "PUL-"), 2: ("D", "DIR+"), 3: ("G", ("PUL+", "DIR-"))}')))
    assert "drv_x.control.PUL+ (in+ step) on a - (" in got["wiring_ok(polarity, psu24.dc_out.-V)"], got
    assert "the opto is reversed: its LED never conducts: swap PUL+ and PUL-" in \
        got["wiring_ok(polarity, psu24.dc_out.-V)"]
    assert "drv_x.control.PUL- (in- step) driven by board.x_step.S: the opto is reversed" in \
        got["wiring_ok(polarity, board.x_step.S)"]


def test_pwm_onto_the_governors_0_10v_input_fails_naming_a_converter(router):
    declared = router([(PWM, 'self.pwm = Cable("CF9_3X014", ends=(self.board.spindle_ttl, self.governor.control), '
                             'via=[self.zc2], wiring={1: ("GND", "GND"), 2: ("IO32", "0-10V")}, spare=(3,))'),
                       (SPEED, "")])
    got = failures(declared)
    assert set(got) == {"wiring_ok(levels, board.spindle_ttl.IO32)"}, got
    assert "a pwm output on an analog input: a converter between them (a PWM to 0-10V module" in \
        got["wiring_ok(levels, board.spindle_ttl.IO32)"]
    matched = failures(router([(PWM, 'self.pwm = Cable("CF9_3X014", ends=(self.board.spindle_ttl, '
                                     'self.governor.control), via=[self.zc2])'), (SPEED, "")]))
    assert "its ends carry different signals (board.spindle_ttl IO32 (out pwm) and governor.control 0-10V (in " \
        "speed)): a converter between them" in matched["wiring_ok(landed, pwm)"], matched


def test_a_reversed_spindle_is_reversed_not_a_ground_short(router):
    """Critical 1: the governor's spindle output is low-side switched (`common=False`): its M- is not its control's
    GND, so a reversed 2-core spindle fails as reversed (the motor turns backwards), never as a short to psu24's 0V."""
    r = router()
    found = nets(r)
    minus = found.of((r.governor.spindle, "-"))
    assert {node_label(k) for k in minus.nodes} == {"governor.spindle.-", "x.z.spindle.lead.-"}
    assert minus is not found.of((r.governor.control, "GND"))
    assert "low-side switched: M- is not GND" in r.governor.spindle.pins[1].source
    got = failures(router([(SPINDLE, SPINDLE[:-1] + ', wiring={1: ("+", "-"), 2: ("-", "+")}, spare=(3, 4),')]))
    assert set(got) == {"wiring_ok(polarity, governor.spindle.-)", "wiring_ok(polarity, governor.spindle.+)"}, got
    message = got["wiring_ok(polarity, governor.spindle.-)"]
    assert "reversed: x.z.spindle.lead.+ (+) on governor.spindle.- (-): the motor turns backwards" in message
    assert "short" not in message and "psu24" not in message


def test_a_33v_step_on_the_dm556t_fails_under_its_high_window(router):
    r = router()
    port = r.board.x_step
    object.__setattr__(port, "pins", tuple(dataclasses.replace(p, level=3.3 * V) if p.role == "out" else p
                                           for p in port.pins))
    got = failures(r)
    message = got["wiring_ok(levels, board.x_step.S)"]
    assert "3.3V under its 4 to 5V high window" in message and "5.53mA" in message, message
    assert "typical 10mA" in message


def test_a_declared_copy_of_every_matched_landing_passes(router):
    """Important 1: each matched landing written out as wiring= (its cores' pins at each end, the rest spare) lands
    the same nets and passes, the optional pairs (the board's E on the DM556T's open_ok ENA+) optional as matched."""
    r = router()
    before = nets(r)
    shape = sorted(sorted(node_label(k) for k in n.nodes) for n in before)
    declared = []
    for ld in before.landings:
        if ld.how != "matched" or ld.refusal or ld.cable.neutral is not None:
            continue  # a cord's neutral= lands beside its ends: wiring= names only its ends' pins
        wiring = {c.number: (tuple(t.pin.name for t in c.a), tuple(t.pin.name for t in c.b)) for c in ld.cores
                  if c.how in ("matched", "unmodelled") and c.rule != "earth (pe=)" and (c.a or c.b)}
        spare = tuple(c.number for c in ld.cores if c.number not in wiring and c.rule != "earth (pe=)")
        object.__setattr__(ld.cable, "_wiring", wiring)
        object.__setattr__(ld.cable, "_spare", spare)
        declared.append(ld.cable)
    assert len(declared) >= 25
    after = Nets(landings(r))
    assert all(after.landings.of(c).how == "declared" for c in declared)
    assert sorted(sorted(node_label(k) for k in n.nodes) for n in after) == shape
    assert failures(r, after) == {}
