"""E7 (engine spec §2.7): the CNC layer lives in `aicad.kits.cnc`, today's names kept as aliases; a limit switch's
homing is its controller's (`mech.trips_ok(..., homing=)`, grbl's by default); an input may state its own pull-up
(`Power.signal("in", amps=)`); a part of your own takes a cable exit or a DC motor's polarity by its traits."""
import importlib

import pytest
from hypothesis import given
from hypothesis import strategies as st

from aicad import Datum, Part, build, mm, s
from aicad.kits import cnc, mech
from aicad.kits.cnc.homing import GRBL, Homing
from tests.w3_trips_bed import bed

# (old module path, the kit's module it is)
MOVED = [
    ("aicad.parts.tools", "aicad.kits.cnc.tools"),
    ("aicad.parts.tool_data", "aicad.kits.cnc.tool_data"),
    ("aicad.parts.cutting", "aicad.kits.cnc.cutting"),
    ("aicad.parts.controller", "aicad.kits.cnc.controller"),
    ("aicad.electrics.controller_ok", "aicad.kits.cnc.controller"),
    ("aicad.electrics.controller_tables", "aicad.kits.cnc.controller_tables"),
    ("aicad.fab.controller", "aicad.kits.cnc.controller_tables"),
    ("aicad.electrics.kernel.controller_measured", "aicad.kits.cnc.kernel.controller_measured"),
    ("aicad.kernel.controller", "aicad.kits.cnc.kernel.controller_measured"),
    ("aicad.electrics.kernel.fab_controller", "aicad.kits.cnc.kernel.fab_controller"),
    ("aicad.kernel.fab_controller", "aicad.kits.cnc.kernel.fab_controller"),
    ("aicad.kits.mech.tip", "aicad.kits.cnc.tip"),
    ("aicad.kits.mech.kernel.tip_tool", "aicad.kits.cnc.kernel.tip_tool"),
    ("aicad.structure.tip_data", "aicad.kits.cnc.tip_data"),
]


@pytest.mark.parametrize("old,new", MOVED, ids=[m[0] for m in MOVED])
def test_every_old_module_path_is_the_kits_module(old, new):
    assert importlib.import_module(old) is importlib.import_module(new)


def test_todays_names_are_the_kits():
    import aicad
    import aicad.parts as parts
    trips = importlib.import_module("aicad.kits.mech.trips")  # the module (mech.trips is the old function)
    from aicad.structure import springs, tip_data

    from aicad.kits.cnc import tool_data

    assert parts.Spindle is cnc.Spindle and parts.EndMill is cnc.EndMill and parts.C3D_201 is tool_data.C3D_201
    assert parts.cutting_force is cnc.cutting_force and parts.controller_ok is cnc.controller_ok
    assert aicad.controller_ok is cnc.controller_ok
    assert mech.tip_ok is cnc.tip_ok and mech.Dial is cnc.Dial
    from aicad.kits.cnc import tool_springs

    assert springs.nose is tool_springs.nose and springs.cutter is tool_springs.cutter
    assert springs.FLUTE_STIFF == tool_springs.FLUTE_STIFF
    assert trips.SEEK_SPEED == GRBL.seek and trips.PULL_OFF == GRBL.pull_off and trips.GRBL_DEFAULTS is GRBL.defaults
    assert tip_data.FIRST_MODE_FLAG == 30.0 and callable(tip_data.cutter_fix)
    with pytest.raises(AttributeError):
        springs.no_such_name  # noqa: B018


def test_the_core_does_not_load_the_kit():
    """`aicad.kits.mech` and `aicad.structure` read the kit's names only when asked (a fresh process)."""
    import subprocess
    import sys

    probe = ("import sys, aicad.kits.mech, aicad.structure, aicad.structure.springs, aicad.kits.mech.trips; "
             "print(sorted(m for m in sys.modules if m.startswith('aicad.kits.cnc')))")
    out = subprocess.run([sys.executable, "-c", probe], capture_output=True, text=True, check=True)
    # aicad.parts loads the kit's parts under their old names (Spindle, EndMill, controller_ok), never tip_ok
    loaded = eval(out.stdout.strip().splitlines()[-1])
    assert not [m for m in loaded if m.startswith(("aicad.kits.cnc.tip", "aicad.kits.cnc.kernel"))], loaded


# --- a controller's homing -------------------------------------------------------------------------------------------

SEEK = dict(seek_only=True, accel=1000 * mm / s**2)
MARLIN = Homing("Marlin", 25.0, 2.0, GRBL.defaults, GRBL.settings, "M211", "HOMING_BUMP_MM", "M211 S1 soft endstops")


def _trips(result):
    [check] = [c for c in result.checks if c.name.startswith("trips(")]
    return {i.name: i for i in check.inputs}, check


def test_a_switch_is_read_against_grbls_homing_by_default():
    got, check = _trips(build(bed(**SEEK)))
    assert check.status == "pass", check.message
    assert got["pull_off"].value.value == pytest.approx(1.0) and "grbl's $27" in got["pull_off"].source
    assert got["d"].value.value == pytest.approx((500 / 60) ** 2 / 2000, abs=1e-4)


def test_a_switch_takes_its_controllers_homing():
    got, check = _trips(build(bed(homing=MARLIN, **SEEK)))
    assert got["pull_off"].value.value == pytest.approx(2.0) and "Marlin's HOMING_BUMP_MM" in got["pull_off"].source
    assert got["d"].value.value == pytest.approx(25.0 ** 2 / 2000, abs=1e-4)
    assert "Marlin" in got["speed"].source and "M211 S1 soft endstops" in got["seek only"].source


def test_a_homing_that_is_not_one_is_refused():
    [check] = [c for c in build(bed(homing="grbl", **SEEK)).checks if "trips" in c.name]
    assert check.status == "fail" and check.code == "bad-check-args" and "a Homing" in check.message, check.message


@given(st.floats(0.2, 9.9))
def test_fuzz_the_pull_off_fix_names_both_firmwares(at):
    words = GRBL.pull_off_fix(at)
    assert words == f"set $27 to {at:.1f} or more (grbl) or pulloff_mm (FluidNC)"


@given(st.floats(1.0, 100.0), st.floats(0.1, 5.0))
def test_fuzz_a_homing_says_its_own_seek_and_pull_off(seek, pull):
    h = Homing("fw", seek, pull, GRBL.defaults, GRBL.settings, "$S", "$P", "soft")
    assert f"{seek * 60:g}mm/min" in h.seek_words() and f"{pull:.1f}mm" in h.pull_off_words()


# --- an input's own pull-up ------------------------------------------------------------------------------------------

def test_an_input_states_its_own_pull_up():
    from aicad import A, Power
    from aicad.errors import AicadError

    p = Power.signal("in", amps=0.002 * A)
    assert p.amps.value == pytest.approx(0.002) and Power.signal("in").amps is None
    with pytest.raises(AicadError):
        Power.signal("out", amps=0.002 * A)


@given(st.floats(1e-4, 0.05))
def test_fuzz_a_signal_inputs_load_is_its_own_pull_up(amps):
    from aicad import A, Power
    from aicad.electrics.circuits import PULL_UP, SIGNAL_AMPS, Circuits

    load = Circuits.__new__(Circuits)._load  # the load rule alone: no walk needed
    port = type("P", (), {"name": "x_limit", "owner": None, "power": Power.signal("in", amps=amps * A)})()
    own = load(port, port.power, None, ())
    assert own.amps.value == pytest.approx(amps) and "its own pull-up" in own.rule
    port.power = Power.signal("in")
    stock = load(port, port.power, None, ())
    assert stock.amps == SIGNAL_AMPS and stock.source is PULL_UP


# --- traits, not classes ---------------------------------------------------------------------------------------------

def test_a_part_of_your_own_takes_a_cable_exit_and_a_dc_motors_polarity():
    from aicad.cables.cable import is_exit
    from aicad.electrics.wiring_ok import _is_motor

    class Plain(Part):
        def build(self):
            self.end = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+z")
            self.port("lead", self.end)

    class Mine(Plain):
        traits = frozenset({"lead", "dc-motor"})

    mine, plain = Mine(), Plain()
    mine.record()
    plain.record()
    assert is_exit(mine.lead) and not is_exit(plain.lead)
    assert _is_motor(mine.lead) and not _is_motor(plain.lead)
