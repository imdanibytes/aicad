"""`controller_ok` and the fab pack's `controller/` (controller settings spec §2 to §5): the derivation on a small
machine (`controller_bed.Machine`), each failure naming its fix, the refusals, the arithmetic, the writers' text, and
the pack's composition from the records (a `controller_ok` record and a `trips` record, no build)."""
import pytest

from aicad import build, mm
from aicad.checks import CheckResult, Input
from aicad.core.graph import ModelError
from aicad.core.units import Quantity
from aicad.kits.cnc import controller_tables as fc
from aicad.kits.devices import StepperDriver
from aicad.kits.cnc import controller_ok
from aicad.kits.cnc import controller as ct
from aicad.parts.data import PartError
from tests.parts.controller_bed import Machine


def _check(**kw):
    [c] = [c for c in build(Machine(**kw), only=["controller_ok"]).checks if c.name.startswith("controller_ok")]
    return c


def _inputs(c) -> dict:
    return {i.name: i.value for i in c.inputs}


def test_derives_the_axis():
    c = _check()
    assert c.passed, c.message
    got = _inputs(c)
    assert got["X steps/mm"] == pytest.approx(200 * 8 / 2)  # 200 full steps x 8 / the Tr8x2's 2mm lead
    assert got["X max rate"].value == pytest.approx(100)
    assert got["X accel"].value == pytest.approx(1000)
    assert got["X stroke"].value == pytest.approx(100)
    assert got["X homes"] == "+"  # the switch at the high end, the slide along +x carrying the tool: + is +
    assert got["X microsteps"] == 8 and got["X switch"].endswith(".sw")
    assert got["limit invert"] == 1  # a D2HW_ROLLER wired NC
    assert got["X step rate"] == pytest.approx(800 * 100)
    assert "800 steps/mm" in c.message and "homes +" in c.message


def test_each_missing_link_fails_naming_its_fix():
    assert "microsteps=8" in _check(microsteps=0).message
    assert "mech.drives_ok(" in _check(drives=False).message
    assert "mech.trips_ok(" in _check(trips=False).message
    wrong = _check(limit="y_limit")
    assert not wrong.passed and "y_limit" in wrong.message and "x_limit" in wrong.message
    assert "tool=self.pen" in _check(tool=False).message  # no EndMill, no Spindle, none named: the sign is unknown
    skew = _check(step="y_step")  # the board's y output drives a slide along x
    assert not skew.passed and "not along y" in skew.message


def test_step_rate_over_the_firmware_ceiling_fails():
    over = _check(firmware="grbl")  # 80,000 steps/s against AVR grbl's 30kHz
    assert not over.passed and "30,000" in over.message and "fewer microsteps" in over.message
    assert _check(firmware="fluidnc").passed  # its ceiling is not read: reported, never failed


def test_refusals_name_their_fix():
    with pytest.raises(ModelError, match="controller_ok"):
        controller_ok(Machine().board)
    m = Machine()
    m.record()
    with pytest.raises(ModelError, match="grbl_esp32"):
        controller_ok(m, firmware="marlin")
    with pytest.raises(PartError, match="microsteps"):
        StepperDriver("DM556T", microsteps=0)
    with pytest.raises(PartError, match="microsteps"):
        StepperDriver("DM556T", microsteps=True)
    assert StepperDriver("DM556T", microsteps=16).microsteps == 16


def test_arithmetic():
    assert ct.steps_per_mm(200, 8, 4) == 400
    assert ct.max_travel(300, 1.6, 0.4) == pytest.approx(301.2)
    assert ct.max_travel(300, 0.2, 0.4) == 300  # never under the stroke's own
    assert ct.homes_negative("low", 1) and not ct.homes_negative("high", 1)
    assert ct.homes_negative("high", -1)  # a table's high end: the tool's - (ISO 841)
    assert ct.mask(["x", "y", "z"], lambda k: k in "xy") == 3


def _settings():
    axes = (fc.AxisSettings("x", 400, 6000, 1000, 300, 1.6, 0.4, True, 1.0, "m.x", "m.dx", 8, "m.xs",
                            {"seek": "trips(x): seek_only"}),
            fc.AxisSettings("z", 400, 1200, 500, 80, 0.8, 0.2, False, 1.0, "m.z", "m.dz", 8, "m.zs"))
    return fc.ControllerSettings("m", "grbl_esp32", axes, 1, 500, 1.0, (("z",), ("x",)))


def test_grbl_text():
    text = fc.grbl_text(_settings())
    lines = text.splitlines()
    assert all(line.startswith("$") and "=" in line and ";" not in line for line in lines)
    for want in ("$5=1", "$20=1", "$21=1", "$22=1", "$23=1", "$25=500.000", "$27=1.000", "$100=400.000",
                 "$102=400.000", "$110=6000.000", "$112=1200.000", "$120=1000.000", "$122=500.000", "$130=301.200",
                 "$132=80.600"):
        assert want in lines, want
    numbers = [int(line[1:].split("=")[0]) for line in lines]
    assert numbers == sorted(numbers)


def test_fluidnc_and_readme_text():
    y = fc.fluidnc_text(_settings())
    assert "axes:" in y and "steps_per_mm: 400.000" in y and "positive_direction: false" in y
    assert "max_travel_mm: 300.200" in y  # from the pulled-off point: grbl's less the pull-off
    assert "limit_neg_pin: NO_PIN" in y and "limit_pos_pin: NO_PIN" in y and "cycle: 1" in y
    readme = fc.readme_text(_settings(), "Grbl_Esp32")
    assert "`$130`" in readme and "Commissioning" in readme and "`$3`" in readme and "Z, then X" in readme


class _Result:
    def __init__(self, checks):
        self.checks = checks
        self.built = None


def _record(name, path, inputs):
    return CheckResult(name, path, "pass", "passed", inputs=tuple(Input(k, v, "derived") for k, v in inputs))


def test_pack_composes_the_record_and_the_trips(monkeypatch):
    from aicad.kits.cnc.kernel import fab_controller as fk

    speed, length = (lambda v: Quantity(v, "speed")), (lambda v: Quantity(v, "length"))
    rec = _record("controller_ok(board)", "m", [
        (ct.MARK, "grbl_esp32"), ("X motor", "m.mot"), ("X driver", "m.drv"), ("X microsteps", 8),
        ("X steps/mm", 400.0), ("X max rate", speed(100)), ("X accel", Quantity(1000, "acceleration")),
        ("X step rate", 40000.0), ("X stroke", length(300)), ("X sign", 1), ("X switch", "m.sw"), ("X homes", "-"),
        ("X seek", speed(500 / 60)), ("X pull-off", length(1)), ("limit invert", 1),
        ("homing seek", speed(500 / 60)), ("pull-off", length(1)), ("homing cycle", "X")])
    trip = _record("trips(sw)", "m", [("past the end", length(1.5)), ("earliest past the end", length(1.0))])

    class _Node:
        class part:
            path = "m.sw"

    monkeypatch.setattr(fk, "_switch_trips", lambda result: [(_Node, trip)])
    got = fk.settings_of(_Result([rec, trip]))
    [x] = got.axes
    assert (x.letter, x.steps_mm, x.rate, x.negative, x.travel) == ("x", 400, 6000, True, pytest.approx(301.0))
    assert got.seek == pytest.approx(500) and got.invert == 1 and got.cycles == (("x",),)
    gaps = fk.controller_gaps(got)
    assert any("microstep switch table" in g.what for g in gaps) and any("$3" in g.what for g in gaps)
    assert fk.settings_of(_Result([trip])) is None and fk.controller_gaps(None) == []
