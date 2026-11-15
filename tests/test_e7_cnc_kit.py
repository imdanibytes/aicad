"""E7 (engine spec §2.7): the CNC layer lives in `aicad.kits.cnc`, today's names kept as aliases; a limit switch's
homing is its controller's (`mech.trips_ok(..., homing=)`, grbl's by default); an input may state its own pull-up
(`Power.signal("in", amps=)`); a part of your own takes a cable exit or a DC motor's polarity by its traits."""
import importlib
from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st

from aicad import Datum, Part, build, mm, s
from aicad.kits import cnc, mech
from aicad.kits.cnc.homing import GRBL, Homing
from tests.w3_trips_bed import bed

REPO = Path(__file__).resolve().parents[1]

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
MARLIN = Homing("Marlin", seek=25 * mm / s, pull_off=2 * mm, defaults=GRBL.defaults, settings=GRBL.settings,
                seek_setting="M211", pull_off_setting="HOMING_BUMP_MM", soft_limits="M211 S1 soft endstops")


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
    h = Homing("fw", seek=seek * mm / s, pull_off=pull * mm, seek_setting="$S", pull_off_setting="$P",
               soft_limits="soft")
    assert f"{seek * 60:g}mm/min" in h.seek_words() and f"{pull:.1f}mm" in h.pull_off_words()
    assert h.seek == pytest.approx(seek) and h.pull_off == pytest.approx(pull)


@pytest.mark.parametrize("seek, pull_off, words", [
    (25.0, 2 * mm, "Homing seek: expected a speed"),  # a bare number
    (1000 * mm, 2 * mm, "Homing seek: expected a speed"),  # a length for a speed (was "60000mmmm/min")
    (25 * mm / s, 2 * mm * mm, "Homing pull_off: expected a length"),  # an area (was mm² read as mm)
    (25 * mm / s, 0 * mm, "over 0"),
])
def test_a_homing_takes_a_speed_and_a_length(seek, pull_off, words):
    from aicad.errors import AicadError

    with pytest.raises(AicadError, match=words):
        Homing("fw", seek=seek, pull_off=pull_off)


def test_a_homing_of_your_own_needs_only_its_figures():
    """`cnc.Homing(seek=, pull_off=)`: its sources default to settings you give, and a look-alike is refused."""
    h = Homing("Marlin", seek=25 * mm / s, pull_off=2 * mm)
    assert h.seek_words() == "Marlin's homing seek, 1500mm/min (your controller's homing settings)"
    assert h.pull_off_fix(2.5) == "set pull-off to 2.5 or more (Marlin)"
    got, check = _trips(build(bed(homing=h, **SEEK)))
    assert got["pull_off"].value.value == pytest.approx(2.0) and "Marlin's pull-off" in got["pull_off"].source

    class LookAlike:
        seek, pull_off = 8.3, 1.0

        def seek_words(self):
            return ""

        def pull_off_fix(self, at):
            return ""

    [check] = [c for c in build(bed(homing=LookAlike(), **SEEK)).checks if "trips" in c.name]
    assert check.status == "fail" and check.code == "bad-check-args", check.message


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


# --- the CNC skill is listed where it applies ------------------------------------------------------------------------

def _listed(project: str, target: str) -> dict:
    from aicad import skills
    from aicad.project import load_part_class
    from aicad.tree import part_tree

    part = load_part_class(target, root=REPO / project)()
    part.record()
    return {m.skill.name: m for m in skills.matching(part_tree(part), [])}


@pytest.mark.parametrize("project, target, why", [
    ("examples/plotter", "parts/plotter.py", "hardware eibotboard on plotter.board"),  # a board's spec, no port's
    ("examples/router", "parts/router.py", "hardware mks_dlc32 on router.board"),
])
def test_a_plotter_and_a_router_list_the_cnc_skill(project, target, why):
    found = _listed(project, target)
    assert "building-a-cnc-machine" in found and "building-mechanisms" in found, sorted(found)
    assert why in found["building-a-cnc-machine"].why


def test_a_servo_axis_keeps_its_pen_lift_item():
    """plotter_axis: a servo pen lift on one belt axis, no board: building-mechanisms lists it, its pen-lift item
    with it (a servo lift is a mechanism, not a CNC machine's alone)."""
    found = _listed("examples/plotter_axis", "parts/axis.py")
    assert "building-a-cnc-machine" not in found
    assert "pen-lift" in [c.id for c in found["building-mechanisms"].skill.checks]


def test_the_old_submodules_read_as_package_attributes():
    """`aicad.parts.tools` and the rest, read off the imported package (never imported by path first), are the kit's
    modules, as they were the old ones on master (a fresh process: nothing else imported them)."""
    import subprocess
    import sys

    probe = ("import aicad.parts, aicad.kits.mech, aicad.structure, aicad.electrics; "
             "print(aicad.parts.tools.__name__, aicad.parts.cutting.__name__, aicad.kits.mech.tip.__name__, "
             "aicad.structure.tip_data.__name__, aicad.electrics.controller_ok.__name__)")
    out = subprocess.run([sys.executable, "-c", probe], capture_output=True, text=True, check=True)
    assert out.stdout.split() == ["aicad.kits.cnc.tools", "aicad.kits.cnc.cutting", "aicad.kits.cnc.tip",
                                  "aicad.kits.cnc.tip_data", "aicad.kits.cnc.controller"]
    with pytest.raises(AttributeError):
        aicad_parts = importlib.import_module("aicad.parts")
        aicad_parts.no_such_module  # noqa: B018


def test_a_signal_cables_current_names_the_input_that_states_its_pull_up():
    """cable_lengths' signal circuit (W3 Decision 13): the stock input reads grbl's 5mA pull-up; an input that states
    its own (`Power.signal("in", amps=)`) is named with its figure, never the stock words."""
    from types import SimpleNamespace

    from aicad import A, Assembly, Power
    from aicad.electrics.circuits import SIGNAL_RULE
    from aicad.kernel.cable_checks import cable_current
    from aicad.parts import Cable, LimitSwitch

    class Input(Part):
        amps = None

        def build(self):
            self.end = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+z")
            self.port("x_limit", self.end, power=Power.signal("in", amps=self.amps))

    class Stated(Input):
        amps = 0.002 * A

    def wired(board):
        class Wired(Assembly):
            def build(self):
                self.board = board
                self.s = LimitSwitch("D2HW_LONG_HINGE").at(0 * mm, 200 * mm, 0 * mm)
                self.w = Cable("CF9_3X014", ends=(self.s.contacts, self.board.x_limit))

        a = Wired()
        a.record()
        return cable_current(SimpleNamespace(part=a), a.w)

    assert wired(Input()) == (pytest.approx(0.005), SIGNAL_RULE)
    amps, rule = wired(Stated())
    assert amps == pytest.approx(0.002) and "its own pull-up" in rule and "x_limit" in rule and "grbl" not in rule
