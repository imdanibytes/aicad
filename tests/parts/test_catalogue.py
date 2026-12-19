"""W9, the catalogue batch: rows for the gaps the layout pilot hit (#31) and the hardware issues (#49, #59, #64):
standard-size servos, large GT2 pulleys and a made one, more rods, NEMA 17-60's torque, DIN 3760 seals to 50mm, a
hex head's socket and the DIN 911 keys 10mm and up, and the espresso machine's pump, valves, pressurestat,
thermostats, element and gauge."""
import pytest

from aicad import build, fastener, g, mm
from aicad.access import DriverTool, KeyTool, SocketTool, tool_for
from aicad.library.lookup_kinds import kinds
from aicad.errors import AicadError
from aicad.kernel.build_order import _tool_word
from aicad.kernel.evaluate import evaluate, port_frame
from aicad.kernel.faces import volume
from aicad.kits.devices import (GAUGES, PRESSURESTATS, PUMPS, THERMOSTATS, VALVES, HeatingElement, PressureGauge,
                                Pressurestat, PumpSpec, ReliefValve, Thermostat, ThermostatSpec, VibrationPump, pump)
from aicad.kits.mech import Servo
from aicad.kits.mech.catalogue import data as md
from aicad.kits.mech.catalogue import drive_data as dd
from aicad.materials import density
from aicad.parts import KEYS, PartError, hand_socket, key_for, socket_for
from aicad.parts.gearbox_data import LIP_SEALS, SKF_3760_50, lip_seal


# --- servos -----------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("name, height, stall", [("DS3218", 40.5, 18), ("DS3225", 40.5, 24.5), ("DS3235", 38.5, 29)])
def test_a_standard_servo_builds_with_four_m3_holes_and_weighs_its_sheet(name, height, stall):
    part = Servo(name)
    built = evaluate(part)
    holes = port_frame(built, built.part.tabs)
    assert len(holes.points) == 4 and built.part.tabs.hardware.name == "M3"
    xs = sorted({round(p[0], 3) for p in holes.points})
    ys = sorted({round(p[1], 3) for p in holes.points})
    assert round(xs[1] - xs[0], 3) == 48.4 and round(ys[1] - ys[0], 3) == 10.2
    assert part.spec.shaft_h.value == height and part.spec.spline_teeth == 25
    assert part.spec.stall.value == pytest.approx(stall * 0.0980665)
    grams = volume(built.body.shape) / 1000 * density(part.material)
    assert grams == pytest.approx(60, abs=0.5)
    assert part.spec.shaft_h.source.kind in ("maker", "typical") and part.spec.hole_pitch.source.kind == "typical"
    assert build(part).ok


def test_an_unknown_servo_lists_them_all():
    with pytest.raises(AicadError, match="DS3235"):
        Servo("DS9999")


# --- pulleys, rods, motors --------------------------------------------------------------------------------------------

def test_large_pulleys_by_teeth_belt_and_bore():
    p = dd.pulley(120, bore=9.525 * mm, belt=9 * mm)
    assert p.name == "GT2_120T_9_B9.525" and p.teeth == 120
    assert dd.pulley(80, bore=8 * mm).name == "GT2_80T_6_B8"  # York's metric bore
    with pytest.raises(AicadError, match="60, 62, 68"):
        dd.pulley(110, bore=8 * mm)
    with pytest.raises(AicadError, match="bore"):
        dd.pulley(120, bore=5 * mm)


def test_a_large_pulley_builds_with_its_grub_ports():
    from aicad.kits.mech import Pulley

    built = evaluate(Pulley(spec=dd.pulley(120, bore=9.525 * mm)))
    assert {"grub_a", "grub_b"} <= set(built.part.ports)


def test_a_made_pulley_by_its_teeth():
    p = dd.gt2_pulley(100, bore=8 * mm)
    assert p.pd.value == pytest.approx(100 * 2 / 3.141592653589793, abs=1e-3)
    assert p.od.value == pytest.approx(p.pd.value - 0.508, abs=1e-3)
    with pytest.raises(AicadError):
        dd.gt2_pulley(100, bore=80 * mm)


@pytest.mark.parametrize("d", [3, 4, 5, 6, 13, 15, 16, 20, 25, 30, 35, 40, 50])
def test_more_rods(d):
    assert md.rod(d * mm).d.value == d


def test_nema17_60_has_its_torque():
    t = dd.MOTOR_TORQUE[(17, 60)]
    assert t.holding.value == pytest.approx(0.83) and t.rotor.value == 123 and t.holding.source.kind == "maker"


# --- seals ------------------------------------------------------------------------------------------------------------

def test_din_3760_seals_to_50mm():
    s = lip_seal("38x52x7")
    assert (s.d1.value, s.D.value, s.b.value) == (38, 52, 7) and s.d1.source is SKF_3760_50
    assert len(LIP_SEALS) == 132 and max(v.d1.value for v in LIP_SEALS.values()) == 50
    with pytest.raises(AicadError):
        lip_seal("38x55x8")  # not in SKF's list


# --- #49: hex heads take sockets; keys 10mm and up ---------------------------------------------------------------------

def test_a_hex_head_takes_a_socket_and_never_a_key():
    bolt = fastener.screw("ISO 4017 M12")
    assert isinstance(tool_for(bolt), SocketTool)
    assert socket_for(bolt).s.value == 18 and _tool_word(bolt) == "18mm socket"
    with pytest.raises(PartError, match="socket"):
        key_for(bolt)


@pytest.mark.parametrize("size, key", [("M12", 10), ("M16", 14), ("M20", 17), ("M24", 19)])
def test_a_large_socket_head_takes_its_din_911_key(size, key):
    screw = fastener.screw(f"ISO 4762 {size}")
    assert isinstance(tool_for(screw), KeyTool) and key_for(screw).s.value == key
    assert _tool_word(screw) == f"{key}mm hex key"


def test_keys_10_and_up_are_listed_and_sorted():
    sizes = [k.s.value for k in KEYS.values()]
    assert sizes == sorted(sizes) and {10, 12, 14, 17, 19, 22, 24, 27, 32} <= set(sizes)


def test_a_hand_socket_picks_its_drive_and_the_next_size_up():
    assert hand_socket(16).drive == 0.375 and hand_socket(10).drive == 0.25 and hand_socket(30).drive == 0.5
    assert hand_socket(15.5).s.value == 16


def test_a_phillips_screw_still_takes_a_driver():
    assert isinstance(tool_for(fastener.screw("ISO 7045 M3")), DriverTool)


def test_the_new_kinds_are_listed():
    listed = {k["kind"]: k["count"] for k in kinds()}
    for kind in ("hand_socket", "ratchet", "vibration_pump", "relief_valve", "pressurestat", "thermostat",
                 "heating_element", "pressure_gauge"):
        assert listed.get(kind, 0) > 0, kind


# --- the espresso set -------------------------------------------------------------------------------------------------

def test_the_ep5_flow_curve():
    p = pump("ULKA_EP5")
    assert p.flow_at(0) == 650 and p.flow_at(9) == pytest.approx(255) and p.flow_at(15) == 0 and p.flow_at(20) == 0
    assert p.amps == pytest.approx(48 / 230) and p.source_of("flow").kind == "maker"
    assert p.duty is None  # not published for the EP5


@pytest.mark.parametrize("part", [VibrationPump("ULKA_EP5"), ReliefValve("SAFETY_1_8"), Pressurestat("XP110_1_2.5"),
                                  Thermostat("GAGGIA_107"), HeatingElement("ELEMENT_1000W"),
                                  PressureGauge("GAUGE_2_5BAR")], ids=lambda p: type(p).__name__)
def test_each_appliance_part_builds(part):
    result = build(part)
    assert result.ok and part.process == "none"


def test_the_appliance_ports():
    built = evaluate(VibrationPump("ULKA_EP5"))
    assert built.part.line.power.ac and {"inlet", "outlet", "mount", "line"} <= set(built.part.ports)
    built = evaluate(Thermostat("GAGGIA_FUSE_184"))
    assert {"line", "load", "sense", "mount"} <= set(built.part.ports)


def test_the_rows_and_their_refusals():
    assert VALVES["GAGGIA_OPV_9"].opens == 9 and VALVES["GAGGIA_OPV_9"].source_of("opens").kind == "maker"
    assert PRESSURESTATS["XP110_1_2.5"].cut_in == pytest.approx(2.3)
    assert THERMOSTATS["KSD301_50"].resets == 35 and THERMOSTATS["GAGGIA_FUSE_184"].reset == "one-shot"
    assert GAUGES["GAUGE_16BAR"].reads_to == 12
    assert len(PUMPS) == 2
    with pytest.raises(PartError, match="flow"):
        PumpSpec("P", 230, 50, 48, 15, ((0, 100), (5, 200)))
    with pytest.raises(PartError, match="resets"):
        ThermostatSpec("T", 100, 10, 250, resets=120)
    with pytest.raises(AicadError, match="ULKA_EP5"):
        pump("EP9")
