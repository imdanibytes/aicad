"""W3 Task 4 (spec §3; Decisions 19-21): a limit switch is a case and its actuator, the actuator its swept envelope
and supplied with the case; the supply, driver and controller carry their ports' power; the DLC32's ports; a
motor's and a spindle's lead carry their load."""
import pytest

from aicad import A, Assembly, V, build, mm
from aicad.core.graph import ModelError
from aicad.errors import AicadError
from aicad.kernel.evaluate import evaluate, port_frame
from aicad.kernel.faces import bounds, is_valid, solids_of
from aicad.kits.devices import (CONTROLLERS, DRIVERS, SUPPLIES, SWITCHES, LimitSwitch, PowerSupply, SpeedController,
                                StepperDriver)
from aicad.kits.cnc import Board, Spindle
from aicad.kits.mech import Nema
from aicad.kits.cnc.board_data import EIBOTBOARD, MKS_DLC32, BoardPort
from aicad.kits.devices.device_catalogue import switch


def _frame(built, name):
    return port_frame(built, built.part.ports[name])


def test_a_lever_is_a_case_and_its_actuator():
    s = LimitSwitch("D2HW_LONG_HINGE")
    s.record()
    assert set(s.children) == {"case", "travel"}  # the port "actuator" is the contact frame: one namespace
    assert type(s.travel).supplied_with == "SwitchCase"
    assert s.ports["contacts"].power.role == "signal_out" and s.wiring == "nc" and not s.adjusted
    # fix 5 (review M2): every DC row is kept; `rating` is the highest-volts row (it covers every circuit to 42V) and
    # `rating_for` the row for a circuit's volts (D2HW's 2A at 12VDC for a 12V circuit)
    p = s.ports["contacts"].power
    assert p.ratings == ((2 * A, 12 * V), (1 * A, 24 * V), (0.5 * A, 42 * V))
    assert p.rating == (0.5 * A, 42 * V)
    assert p.rating_for(12 * V) == (2 * A, 12 * V) and p.rating_for(24 * V) == (1 * A, 24 * V)
    assert p.rating_for(5 * V) == (2 * A, 12 * V) and p.rating_for(48 * V) is None
    assert s.ports["mount"].hardware.name == "M3"


def test_the_actuator_spans_free_position_to_total_travel():
    built = evaluate(LimitSwitch("SS-5GL"))
    spec = switch("SS-5GL")
    tip = _frame(built, "actuator")
    assert tip.origin[2] == pytest.approx(spec.fp, abs=0.05)  # the tip at FP, from the holes' plane
    assert tuple(tip.n) == pytest.approx((0, 0, 1))  # along the stroke, out of the switch
    box = bounds(built.children["travel"].body.shape)
    assert box[5] == pytest.approx(spec.fp, abs=0.05)
    assert box[2] == pytest.approx(spec.op - spec.ot, abs=0.05)  # total travel: OP less OT
    case = bounds(built.children["case"].body.shape)
    assert case[5] <= box[2] + 1e-6  # no actuator of the family enters its case


def test_the_d2f_case_stands_5mm_over_its_holes():
    built = evaluate(LimitSwitch("D2F-L"))
    x0, y0, z0, x1, y1, z1 = bounds(built.children["case"].body.shape)
    assert (z1, z1 - z0, x1 - x0, y1 - y0) == pytest.approx((5.0, 6.5, 12.7, 5.8), abs=0.01)
    holes = _frame(built, "mount")
    assert tuple(holes.n) == pytest.approx((0, -1, 0))  # the mounting face, -y; the stroke stays +z
    assert len(holes.points) == 2 and abs(holes.points[0][0] - holes.points[1][0]) == pytest.approx(6.5)


def test_an_inductive_sensor_has_no_actuator_part():
    s = LimitSwitch("LJ12A3-4-Z/BX", wiring="no")
    s.record()
    assert set(s.children) == {"case"} and "actuator" in s.ports  # the face's frame, never exempt
    p = s.ports["contacts"].power
    assert p.form == "npn" and p.supply == (6 * V, 36 * V)


def test_a_no_only_sensor_refuses_nc_and_wiring_is_checked():
    with pytest.raises(AicadError, match='wiring="no"'):
        LimitSwitch("LJ12A3-4-Z/BX").record()
    with pytest.raises(AicadError, match='wiring= is "nc"'):
        LimitSwitch("SS-5GL", wiring="closed")
    with pytest.raises(AicadError, match="adjusted= is True"):
        LimitSwitch("SS-5GL", adjusted="yes")


def test_a_row_with_no_outline_names_the_field():
    with pytest.raises(AicadError, match="body="):
        LimitSwitch("EE-SX670").record()
    with pytest.raises(AicadError, match="length="):
        LimitSwitch("E2E-X4MD1", wiring="no").record()


BUILDABLE = [n for n in SWITCHES if n not in ("EE-SX670", "E2E-X4MD1")]


@pytest.mark.parametrize("name", BUILDABLE)
def test_each_switch_row_builds_valid_solids(name):
    wiring = "no" if SWITCHES[name].contact == "NO" else "nc"
    part = LimitSwitch(name, wiring=wiring)
    built = evaluate(part)
    for child in built.children.values():
        assert is_valid(child.body.shape) and len(solids_of(child.body.shape)) == 1
        assert child.part.process == "none"
    result = build(part)
    assert result.ok and not [d for d in result.diagnostics if d.level == "warning"]


@pytest.mark.parametrize("make", [*(lambda n=n: PowerSupply(n) for n in SUPPLIES),
                                  *(lambda n=n: StepperDriver(n) for n in DRIVERS),
                                  *(lambda n=n: SpeedController(n) for n in CONTROLLERS)])
def test_each_power_row_builds_one_valid_solid(make):
    part = make()
    body = evaluate(part).body.shape
    assert is_valid(body) and len(solids_of(body)) == 1 and part.process == "none"
    x0, y0, z0, x1, y1, z1 = bounds(body)
    assert (x1 - x0, y1 - y0, z1 - z0) == pytest.approx(part.spec.size, abs=0.01)
    result = build(part)
    assert result.ok and not [d for d in result.diagnostics if d.level == "warning"]


def test_the_supply_and_driver_ports():
    p = PowerSupply("LRS-350-48")
    p.record()
    assert p.ports["dc_out"].power.volts == 48 * V and p.ports["dc_out"].power.amps == 7.3 * A
    assert p.ports["dc_out"].power.peak == pytest.approx(1.5 * 7.3 * A)  # note 7: 150% for a second
    assert p.ports["ac_in"].power.ac and p.ports["ac_in"].power.window == (90 * V, 264 * V)
    assert p.ports["dc_out"].hardware.name == "MW_BARRIER" and p.ports["mount"].hardware.name == "M4"
    d = StepperDriver("DM556")
    d.record()
    assert d.ports["dc_in"].power.share == 0.67 and d.ports["motor"].power.set_by == "motor"
    assert d.ports["dc_in"].power.window == (20 * V, 45 * V) and d.ports["motor"].power.amps == 5.6 * A
    assert d.ports["motor"].hardware.name == "BLOCK_508_DEVICE"


def test_the_lrs350s_base_holes_are_the_drawings():
    built = evaluate(PowerSupply("LRS-350-48"))
    holes = _frame(built, "mount")
    pts = sorted((round(p[0], 3), round(p[1], 3)) for p in holes.points)
    assert pts == [(-75, -25), (-75, 25), (75, -25), (75, 25)]  # 150 x 50, from the terminal end 32.5 and 182.5
    assert tuple(holes.n) == pytest.approx((0, 0, -1))


def test_the_governor_takes_zero_to_ten_volts():
    g = SpeedController("KIT_GOVERNOR_500W")
    g.record()
    assert g.ports["control"].power.form == "analog" and g.ports["control"].power.volts == 10 * V
    assert g.ports["spindle"].power.volts == 100 * V and g.ports["spindle"].power.amps == 6 * A
    assert g.ports["ac_in"].power.ac and "dc_in" not in g.ports
    k = SpeedController("PWM_10_50V_40A")
    k.record()
    assert "control" not in k.ports and k.ports["dc_in"].power.feeds == ("spindle",)  # a knob-only board


def test_the_dlc32_has_its_three_limit_inputs():
    names = {p.name for p in MKS_DLC32.ports}
    assert {"dc_in", "x_limit", "y_limit", "z_limit", "spindle"} <= names
    b = Board(spec=MKS_DLC32)
    b.record()
    lim = b.ports["x_limit"].power
    assert lim.volts == 3.3 * V and lim.supply == 5 * V and not lim.shared
    assert b.ports["spindle"].power.form == "pwm"  # its spindle output is PWM only: no 0-10V (Task 11's stage)
    assert b.ports["dc_in"].power.window == (12 * V, 24 * V)
    assert b.ports["x_limit"].hardware.name == "JST_XH_HEADER"


def test_the_dlc32_ports_sit_where_the_pin_sheet_draws_them():
    built = evaluate(Board(spec=MKS_DLC32))
    x = _frame(built, "x_limit")
    assert (x.origin[0], x.origin[1]) == pytest.approx((86.34 - 45, 56.58 - 35), abs=0.01)
    assert tuple(x.n) == pytest.approx((0, 0, 1))
    jack = _frame(built, "dc_in")
    assert jack.origin[1] == pytest.approx(-35) and tuple(jack.n) == pytest.approx((0, -1, 0))  # its mouth, the edge


def test_a_boards_port_is_checked():
    with pytest.raises(AicadError, match="facing"):
        BoardPort("x", (1 * mm, 1 * mm), "up", None, None, MKS_DLC32.ports[0].source)
    # W3 Task 12 filled them; fix batch 15: named as its board file labels them (MOTOR1, MOTOR2)
    assert [p.name for p in EIBOTBOARD.ports] == ["dc_in", "motor1", "motor2", "servo"]
    # W3 fix batch 15 (review M3): the refusal names a Terminal's name as the other thing socket= takes
    with pytest.raises(AicadError, match="Terminal") as got:
        BoardPort("x", (1 * mm, 1 * mm), "+z", 42, None, MKS_DLC32.ports[0].source)
    assert "HARWIN_254" in str(got.value) and "aicad catalog socket" in str(got.value)


def test_a_misspelt_board_socket_names_the_terminals_it_may_be():
    """W3 fix batch 15 (review M3): a socket= that is neither a Socket nor a Terminal fails at the board's build
    naming both, the housings a header takes among them."""
    import dataclasses

    port = dataclasses.replace(EIBOTBOARD.ports[1], socket="HARWIN_2540")
    spec = dataclasses.replace(EIBOTBOARD, ports=(port,))
    with pytest.raises(AicadError) as got:
        evaluate(Board(spec=spec))
    text = str(got.value)
    assert "neither a catalogue Socket" in text and "HARWIN_254" in text and "JST_XH" in text, text


def test_the_eibotboards_ports_sit_where_its_board_file_puts_them():
    """W3 fix batch 15 (the review's I1): SparkFun's v2.3 .brd (its outline from -0.508, so each place is the file's +
    0.508 from the board's corner): J7, the V+ jack, at (40.64, 3.81) on the -y edge, mouth out; MOTOR1 (JP9) and
    MOTOR2 (JP10) along the +y edge, their pads' centres at (25.4, 50.8) and (41.91, 50.8); the pen servo's B1 (JP1,
    RB1) at (8.89, 52.07). Each port's source the board file, read (a maker's, its url)."""
    ports = {p.name: p for p in EIBOTBOARD.ports}
    expect = {"dc_in": ((40.64, 3.81), "-y"), "motor1": ((25.4, 50.8), "+z"), "motor2": ((41.91, 50.8), "+z"),
              "servo": ((8.89, 52.07), "+z")}
    for name, ((x, y), facing) in expect.items():
        p = ports[name]
        assert (p.at[0].value, p.at[1].value) == pytest.approx((x + 0.508, y + 0.508), abs=1e-6), name
        assert p.facing == facing, name
        assert p.source.kind == "maker" and p.source.url.endswith("EiBotBoard-v23.brd"), (name, p.source)
    assert ports["dc_in"].power.feeds == ("motor1", "motor2", "servo")
    built = evaluate(Board(spec=EIBOTBOARD))
    jack = _frame(built, "dc_in")
    assert jack.origin[1] == pytest.approx(-56.896 / 2) and tuple(jack.n) == pytest.approx((0, -1, 0))
    assert jack.origin[0] == pytest.approx(41.148 - 56.896 / 2)


def test_a_motors_lead_draws_its_winding_current():
    m = Nema(23, model="23HS22-2804S")
    m.record()
    assert m.ports["lead"].power.amps == m.spec.torque.current * A and m.ports["lead"].power.volts is None
    bare = Nema(23)  # no torque table: no figure, no power
    bare.record()
    assert bare.ports["lead"].power is None


def test_a_spindles_lead_draws_its_power_at_its_volts():
    s = Spindle("DC52_500W", nose=45 * mm)
    s.record()
    p = s.ports["lead"].power
    assert p.window == (100 * V, 100 * V) and p.watts == s.spec.power_in
    other = Spindle("VFD65_1500W", nose=40 * mm)  # no volts in its spec: no power=
    other.record()
    assert other.ports["lead"].power is None


def test_the_bom_buys_the_case_and_the_actuator_comes_with_it():
    class Bench(Assembly):
        def build(self):
            self.sw = LimitSwitch("D2HW_ROLLER")

    from aicad.kernel.fab_bom import bom_rows
    r = build(Bench(), checks=False)
    rows, _ = bom_rows(r, r.profile)
    [case] = [x for x in rows if "D2HW" in x.designation and not x.comes_with]
    assert any(x.comes_with and x.comes_with.split()[0] == case.id for x in rows)  # "B01 D2HW_ROLLER"


def test_power_parts_refuse_a_spec_of_the_wrong_kind():
    with pytest.raises(AicadError):
        PowerSupply("DM556")
    with pytest.raises((AicadError, ModelError)):
        StepperDriver("LRS-350-48")
