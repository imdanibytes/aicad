"""W5 Task 4 (spec §1, §6): the catalogue's electrical parts declare their pins, each pin set with its source (its
kind first: "maker: ..." or "typical: ..."), and `check_pins` holds every one against its port's Power and socket. The
key facts: the DM556T's P1 names and opto level, the MKS DLC32's firmware names, the LRS strip's nine terminals."""
import pytest

from aicad import A, V, mm
from aicad.core.pins import check_pins, commons, pins_of
from aicad.kits.devices import (BUTTONS, CONTACTORS, CONTROLLERS, DRIVERS, INLETS, SUPPLIES, SWITCHES, Contactor,
                                EarthStud, IecInlet, LimitSwitch, MainsButton, PowerSupply, SpeedController,
                                StepperDriver)
from aicad.kits.mech import NEMA23_MODELS, SERVOS, Nema, Servo
from aicad.kits.cnc import SPINDLES, Board, Spindle
from aicad.kits.cnc.board_data import BOARDS, BoardPort

# the rows whose solids are not drawn (no length, no body: W3's test_elec_parts.BUILDABLE): their pins are held
# against their Power by `test_an_unbuilt_sensors_pins_pass_check_pins`
UNBUILT = ("EE-SX670", "E2E-X4MD1")
BUILDABLE = [n for n in SWITCHES if n not in UNBUILT]


def _switch(name):
    return LimitSwitch(name, wiring="no" if SWITCHES[name].contact == "NO" else "nc")


MAKERS = {
    **{f"supply {n}": (lambda n=n: PowerSupply(n)) for n in SUPPLIES},
    **{f"driver {n}": (lambda n=n: StepperDriver(n)) for n in DRIVERS},
    **{f"controller {n}": (lambda n=n: SpeedController(n)) for n in CONTROLLERS},
    **{f"switch {n}": (lambda n=n: _switch(n)) for n in BUILDABLE},
    **{f"board {n}": (lambda b=b: Board(spec=b)) for n, b in BOARDS.items() if b.ports},
    "nema 17 LEAD_17HS19": lambda: Nema(17, 40 * mm, lead="LEAD_17HS19"),
    **{f"nema 23 {n}": (lambda n=n: Nema(23, model=n)) for n in NEMA23_MODELS},
    **{f"spindle {n}": (lambda n=n: Spindle(n, nose=45 * mm)) for n, s in SPINDLES.items() if s.volts is not None},
    **{f"servo {n}": (lambda n=n: Servo(n)) for n, s in SERVOS.items() if s.volts and s.run_amps is not None},
    **{f"inlet {n}": (lambda n=n: IecInlet(n)) for n in INLETS},
    **{f"button {n}": (lambda n=n: MainsButton(n)) for n in BUTTONS},
    **{f"contactor {n}": (lambda n=n: Contactor(n)) for n in CONTACTORS},
    "earth stud": EarthStud,
}


def _powered(part):
    """Every own port of `part` and its children with `power=` (a forwarded port's pins are its child's)."""
    out = []
    for p in (part, *getattr(part, "children", {}).values()):
        out += [(f"{p.path}.{n}", port) for n, port in p.ports.items()
                if port.power is not None and getattr(port, "via", None) is None]
    return out


def _record(make):
    part = make()
    part.record()
    return part


@pytest.mark.parametrize("kind", list(MAKERS))
def test_every_catalogue_power_port_declares_sourced_pins_that_pass_check_pins(kind):
    part = _record(MAKERS[kind])
    ports = _powered(part)
    assert ports, f"{kind}: no power ports"
    for where, port in ports:
        assert port.pins, f"{where}: its pins are derived, not declared"
        assert check_pins(port.pins, port.power, port.hardware) == port.pins
        for pin in port.pins:
            assert not pin.derived and pin.source, f"{where}.{pin.name}: no source"
            assert pin.source.startswith(("maker: ", "typical: ", "standard: ", "public: ")), pin.source
        assert pins_of(port) == port.pins


@pytest.mark.parametrize("name", UNBUILT)
def test_an_unbuilt_sensors_pins_pass_check_pins(name):
    from aicad.kits.devices.devices import _contact_power
    from aicad.kits.devices.device_catalogue import switch, switch_pins

    pins = switch_pins(switch(name))
    assert pins and check_pins(pins, _contact_power(switch(name))) == pins
    assert all(p.source.startswith("typical:") for p in pins)


@pytest.mark.parametrize("kind", ["switch D2HW_ROLLER", "switch LJ12A3-4-Z-BX", "board mks_dlc32",
                                  "nema 23 23HS22-2804S"])
def test_a_catalogue_part_with_pins_builds(kind):
    from aicad import build

    result = build(MAKERS[kind](), checks=False)
    assert result.ok


def test_the_dm556t_p1_and_p2_are_its_manuals_with_its_opto_level():
    d = _record(lambda: StepperDriver("DM556T"))
    control = d.ports["control"]
    assert [p.name for p in control.pins] == ["PUL+", "PUL-", "DIR+", "DIR-", "ENA+", "ENA-"]
    assert [p.role for p in control.pins] == ["in+", "in-"] * 3
    assert [p.net for p in control.pins] == ["step", "step", "dir", "dir", "enable", "enable"]
    level = control.pins[0].level  # its high window "4-5V when PUL-HIGH", its typical 10mA (W5 fix batch 3)
    assert tuple(level) == (5 * V, (0.007 * A, 0.016 * A))
    assert level.low == 4 * V and level.typical == 0.010 * A
    assert control.isolated is True
    assert "Logic signal current 7 10 16 mA" in control.pins[0].source and control.pins[0].source.startswith("maker:")
    assert [(p.name, p.role) for p in d.ports["dc_in"].pins] == [("+V", "+"), ("GND", "-")]
    assert [(p.name, p.net) for p in d.ports["motor"].pins] == [("A+", "A+"), ("A-", "A-"), ("B+", "B+"),
                                                                ("B-", "B-")]
    # the DM556 and DM542T: the same Leadshine layout, labelled typical, their level unpublished
    for name in ("DM556", "DM542T"):
        other = _record(lambda n=name: StepperDriver(n))
        assert [p.name for p in other.ports["control"].pins] == ["PUL+", "PUL-", "DIR+", "DIR-", "ENA+", "ENA-"]
        assert other.ports["control"].pins[0].source.startswith("typical:")
        assert other.ports["control"].pins[0].level is None
    assert _record(lambda: StepperDriver("DM556")).ports["dc_in"].pins[0].name == "+Vdc"  # its manual's P2


def test_the_dlc32s_pins_carry_fluidncs_names_labelled_typical():
    b = _record(lambda: Board("mks_dlc32"))
    fw = {(port, p.name): p.firmware for port in b.ports for p in b.ports[port].pins if p.firmware}
    assert fw == {("x_limit", "IO36"): "gpio.36", ("y_limit", "IO35"): "gpio.35", ("z_limit", "IO34"): "gpio.34",
                  ("probe", "IO22"): "gpio.22", ("spindle", "IO32"): "gpio.32", ("spindle_ttl", "IO32"): "gpio.32",
                  ("x_step", "E"): "I2SO.0", ("x_step", "S"): "I2SO.1", ("x_step", "D"): "I2SO.2",
                  ("y_step", "E"): "I2SO.0", ("y_step", "S"): "I2SO.5", ("y_step", "D"): "I2SO.6",
                  ("z_step", "E"): "I2SO.0", ("z_step", "S"): "I2SO.3", ("z_step", "D"): "I2SO.4"}
    for port in ("x_limit", "x_step", "spindle"):
        for p in b.ports[port].pins:
            if p.firmware:
                assert "firmware name typical" in p.source and "FluidNC" in p.source
    step = b.ports["x_step"].pins
    assert [(p.name, p.role, p.net) for p in step] == [("E", "out", "enable"), ("S", "out", "step"),
                                                       ("D", "out", "dir"), ("G", "-", None)]
    assert all(p.level == 5 * V for p in step[:3])
    limit = b.ports["x_limit"].pins
    assert [(p.name, p.role) for p in limit] == [("5V", "+"), ("GND", "-"), ("IO36", "in")]
    assert limit[2].level == (0 * V, 3.3 * V) and limit[2].net == "limit"
    assert [(p.name, p.role) for p in b.ports["spindle"].pins] == [("IO32", "out"), ("12/24V", "+")]


def test_the_lrs_strip_is_nine_terminals_across_three_ports():
    p = _record(lambda: PowerSupply("LRS-350-48"))
    assert [x.name for x in p.ports["ac_in"].pins] == ["L", "N"]
    assert [x.name for x in p.ports["fg"].pins] == ["FG"]
    assert [x.name for x in p.ports["dc_out"].pins] == ["-V(1)", "-V(2)", "-V(3)", "+V(1)", "+V(2)", "+V(3)"]
    assert sum(len(p.ports[n].pins) for n in ("ac_in", "fg", "dc_out")) == 9 == p.ports["dc_out"].hardware.poles
    assert p.ports["dc_out"].isolated is True
    assert p.ports["dc_out"].pins[0].source.startswith("maker: Mean Well LRS-350")
    nodes = {frozenset((port.name, pin.name) for port, pin in g) for g in commons(p)}
    assert frozenset({("dc_out", "+V(1)"), ("dc_out", "+V(2)"), ("dc_out", "+V(3)")}) in nodes
    assert frozenset({("dc_out", "-V(1)"), ("dc_out", "-V(2)"), ("dc_out", "-V(3)")}) in nodes  # its own node
    small = _record(lambda: PowerSupply("LRS-50-24"))
    assert [x.name for x in small.ports["dc_out"].pins] == ["-V", "+V"]
    se = _record(lambda: PowerSupply("SE-600-48"))
    assert [x.role for x in se.ports["dc_out"].pins] == ["+"] * 3 + ["-"] * 3
    assert se.ports["ac_in"].pins[0].source.startswith("typical:")  # the split block's markings unread


def test_switches_and_sensors_by_family():
    lever = _record(lambda: LimitSwitch("D2HW_ROLLER"))
    assert [(p.name, p.role) for p in lever.case.ports["contacts"].pins] == [("COM", "com"), ("NO", "no"),
                                                                              ("NC", "nc")]
    npn = _record(lambda: LimitSwitch("LJ12A3-4-Z-BX", wiring="no"))
    assert [(p.name, p.role) for p in npn.case.ports["contacts"].pins] == [("BN", "+"), ("BU", "-"), ("BK", "out")]
    from aicad.kits.devices.device_catalogue import switch, switch_pins
    two = switch_pins(switch("E2E-X4MD1"))  # its solid is not drawn (no length)
    assert [(p.name, p.role) for p in two] == [("BN", "no"), ("BU", "com")]
    assert all(p.source.startswith("typical:") for p in two)


def test_motor_leads_and_loads():
    m = _record(lambda: Nema(17, 40 * mm, lead="LEAD_17HS19"))
    assert [(p.name, p.net) for p in m.ports["lead"].pins] == [("BK", "A+"), ("GN", "A-"), ("RD", "B+"), ("BU", "B-")]
    assert m.ports["lead"].pins[0].source.startswith("maker: StepperOnline 17HS19")
    m23 = _record(lambda: Nema(23, model="23HS22-2804S"))
    # W5 fix batch 4: the 23HS22's lead colours from its instruction manual (BK A+, GN A-, RD B+, BU B-)
    assert [(p.name, p.net) for p in m23.ports["lead"].pins] == [("BK", "A+"), ("GN", "A-"), ("RD", "B+"),
                                                                 ("BU", "B-")]
    assert m23.ports["lead"].pins[0].source.startswith("maker: StepperOnline 23HS22-2804S")
    assert "'Black: A+'" in m23.ports["lead"].pins[0].source
    bare = _record(lambda: Nema(23, model="PKP268D28AA"))  # no stock lead: named by phase, typical
    assert [p.name for p in bare.ports["lead"].pins] == ["A+", "A-", "B+", "B-"]
    assert bare.ports["lead"].pins[0].source.startswith("typical:")
    gov = _record(lambda: SpeedController("KIT_GOVERNOR_500W"))
    assert [(p.name, p.role) for p in gov.ports["ac_in"].pins] == [("L", "L"), ("N", "N")]
    control = gov.ports["control"].pins
    assert (control[0].role, control[0].net, control[0].level) == ("in", "speed", (0 * V, 10 * V))
    assert [p.role for p in gov.ports["spindle"].pins] == ["+", "-"]
    ebb = _record(lambda: Board("eibotboard"))
    assert [(p.name, p.net) for p in ebb.ports["motor1"].pins] == [("M1_OUT1B", "A-"), ("M1_OUT1A", "A+"),
                                                                   ("M1_OUT2A", "B+"), ("M1_OUT2B", "B-")]


def test_the_mains_parts_by_iec_numbering():
    k = _record(lambda: Contactor("FINDER_22_34_230"))
    assert [k.ports[f"{s}{i}"].pins[0].name for i in (1, 2, 3) for s in "lt"] == \
        ["1/L1", "2/T1", "3/L2", "4/T2", "5/L3", "6/T3"]
    assert all(k.ports[f"l{i}"].pins[0].role == "L" for i in (1, 2, 3))
    assert [(p.name, p.role) for p in k.ports["a1"].pins] == [("A1", "L"), ("A2", "N")]
    aux = _record(lambda: Contactor("LC1K0610P7"))
    assert (aux.ports["n13"].pins[0].name, aux.ports["n14"].pins[0].name) == ("13", "14")
    stop, start = _record(lambda: MainsButton("XB5AS8444")), _record(lambda: MainsButton("XB5AA31"))
    assert (stop.ports["line"].pins[0].name, stop.ports["load"].pins[0].name) == ("11", "12")
    assert (start.ports["line"].pins[0].name, start.ports["load"].pins[0].name) == ("13", "14")
    inlet = _record(lambda: IecInlet("SCHURTER_KD"))
    assert [p.role for p in inlet.ports["line"].pins] == ["L", "N"] and inlet.ports["pe"].pins[0].role == "PE"


def test_a_board_port_refuses_pins_that_are_not_pins():
    from aicad.core.power import Power
    from aicad.parts.bought import PartError

    with pytest.raises(PartError, match="pins is its terminals"):
        BoardPort("x", (1 * mm, 1 * mm), "+z", None, Power.signal("in"), BOARDS["mks_dlc32"].ports[0].source,
                  pins=("5V",))


@pytest.mark.parametrize("kind", [k for k in MAKERS if k.startswith("nema")])
def test_a_stock_leads_colours_agree_with_a_motor_port_whose_pins_are_named_by_colour(kind):
    """Where a motor's lead pins are named by colour, each colour's phase end is the one its stock lead's own row
    gives (`CableSpec.colors` with `pins`), so a lead landed by its own pins and one landed by the motor's agree."""
    from aicad.kits.wiring import cable_catalogue as cd

    motor = _record(MAKERS[kind])
    pins = motor.ports["lead"].pins
    leads = [s for s in cd.CABLES.values() if s.colors and s.pins]
    assert leads, "no stock lead with colours"
    colours = {c for s in leads for c in s.colors}
    named = [p for p in pins if p.name in colours]
    if not named:
        assert [p.name for p in pins] == [p.net for p in pins]  # named by phase: nothing to agree
        return
    name = motor.spec.lead
    lead = cd.CABLES[name] if name in cd.CABLES else None
    for spec in ([lead] if lead is not None else leads):
        if not set(spec.colors) >= {p.name for p in named}:
            continue
        by = dict(zip(spec.colors, spec.pins))
        assert all(by[p.name] == p.net for p in named), (spec.name, [(p.name, p.net) for p in named])


# ---- fix batch 3 -----------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("name", list(CONTROLLERS))
def test_a_speed_controllers_spindle_output_is_low_side_switched_and_off_its_ground(name):
    """Critical 1: the kit governor's and the PWM board's spindle `-` is the switching MOSFET's drain, not their 0V:
    the port is `common=False`, its `-` pin's source says so, and `commons` keeps it out of the part's ground (the
    governor's control GND, the PWM board's dc_in -)."""
    gov = _record(lambda: SpeedController(name))
    spindle = gov.ports["spindle"]
    assert spindle.common is False and spindle.isolated is False
    minus = next(p for p in spindle.pins if p.role == "-")
    assert "low-side switched: M- is not GND" in minus.source and minus.source.startswith("typical:")
    ground = next((g for g in commons(gov) if any(q.role == "-" and port is not spindle for port, q in g)), ())
    assert all(port is not spindle for port, _ in ground)


def test_the_eibotboards_servo_header_carries_rb1_and_the_servos_lead_its_orange_pulse():
    """Important 5: JP1 is GND, 5V_SVO and RB1 (EBB_PADS), RB1 the pen-lift's PWM output; the SG90's lead brown -,
    red + and orange its PWM input, so a 3-core servo cable lands all three."""
    ebb = _record(lambda: Board("eibotboard"))
    assert [(p.name, p.role, p.net) for p in ebb.ports["servo"].pins] == [("GND", "-", None), ("5V_SVO", "+", None),
                                                                         ("RB1", "out", "pwm")]
    assert "RB1" in ebb.ports["servo"].pins[2].source and ebb.ports["servo"].pins[2].level is None
    servo = _record(lambda: Servo("SG90"))
    assert [(p.name, p.role, p.net) for p in servo.ports["lead"].pins] == [("BN", "-", None), ("RD", "+", None),
                                                                          ("OR", "in", "pwm")]


def test_a_dc_port_carries_one_signal_of_its_direction_beside_its_rails():
    from aicad.core.graph import ModelError
    from aicad.core.pins import Pin
    from aicad.core.power import Power

    rails = (Pin("GND", "-"), Pin("5V", "+"))
    assert check_pins((*rails, Pin("S", "out", net="pwm")), Power.out(5 * V, 0.5 * A))
    assert check_pins((*rails, Pin("S", "in", net="pwm")), Power.into(5 * V, amps=0.2 * A))
    with pytest.raises(ModelError, match="'out' pin on a DC port"):
        check_pins((*rails, Pin("S", "out", net="pwm")), Power.into(5 * V, amps=0.2 * A))
