"""The electrics kit's loss figures (analysis layer heat round two, P7's carry-over): the heat a load gives off where
its catalogue row has no efficiency, by what it is (its spec's catalogue class, core's: the kit imports no other
kit's devices; a kit's own spec states its loss itself). Each rule gives `(watts, words)` from the load's draw on its circuit; every figure it assumes is
named, with its kind (`Source`), in the words.

- **A stepper motor** (a catalogue row of kind `motor`, the mech kit's `NemaSpec`, with a winding resistance,
  `spec.torque.resistance`): both phases at its set
  current, 2·I²·R (full step: the most a two-phase winding gives off at its current; sine microstepping gives half),
  its catalogue phase resistance at 20°C (derived; iron losses left out).
- **A stepper driver** (a `DriverSpec`): a bipolar chopper's bridges and logic at its motor's current I and
  its supply's V: `DRIVER_LOGIC_W` + 2·`DRIVER_BRIDGE_OHM`·I² (each phase through two switches) + 2·`DRIVER_SWITCHING`·V·I
  (each phase's switching loss), all assumed: no maker of these drivers publishes a loss or an efficiency.
- **A speed controller** (a `ControllerSpec`, a motor's supply and governor): (1 − η)/η of what it gives its
  output, η `GOVERNOR_ETA` (assumed: a mains supply and its PWM stage).
- **A contactor** (a `ContactorSpec`): its sealed coil's VA at `COIL_PF` (assumed) and each pole's I²·`CONTACT_OHM`.
- **A pushbutton** (a `ButtonSpec`): its contacts' I²·`CONTACT_OHM`.
- **A spec that gives its own** (its class defines `loss_in_body(volts, amps) -> (watts, words)`): what it states
  (the CNC kit's cutting motors: their catalogue power in and out, and the share their own fan leaves in the body).
- **A part of your own** whose class says `heat_share = <0..1>`: that share of its draw's V·I (a fan, a board: 1).

`rule_loss` gives `(watts, words)` or None where no rule covers the load (a `thermal.source` line then states it)."""
from aicad.core.part_fields import optional
from aicad.core.sources import Source
from aicad.kits.devices.device_catalogue import ControllerSpec, DriverSpec
from aicad.kits.devices.mains_catalogue import ButtonSpec, ContactorSpec

ASSUMED = Source("heat round two's loss figures", "aicad.kits.electrics_facets.loss_data", "typical",
                 note="assumed: common figures for the device class, none from the device's maker")

DRIVER_LOGIC_W = 1.0  # W: a driver's opto inputs, regulator and controller (assumed)
DRIVER_BRIDGE_OHM = 0.1  # Ω: two switches' on-resistance in a phase's path (assumed: about 0.05Ω each)
DRIVER_SWITCHING = 4e-3  # s·Hz: rise plus fall, 200ns, at a 20kHz chopping frequency (assumed)
GOVERNOR_ETA = 0.9  # a mains supply and PWM governor's efficiency (assumed)
COIL_PF = 0.5  # a sealed AC coil's power factor (assumed: 0.3 to 0.6 is common)
CONTACT_OHM = 0.003  # Ω: a pole's contact and its two terminals (assumed)


def _amps(ld) -> float | None:
    return None if ld.amps is None else float(ld.amps.value)


def _volts(circuit) -> float | None:
    return None if circuit.volts is None else float(circuit.volts.value)


def _motor(spec, ld, circuit, owner, walk) -> tuple | None:
    ohm = None if spec.torque is None else spec.torque.resistance
    amps = _amps(ld)
    if ohm is None or amps is None:
        return None
    return 2 * amps * amps * ohm, (f"2 x {amps:.3g}A² x {ohm:g}Ω: both phases at its set current (full step, the "
                                   f"most), its catalogue phase resistance at 20°C")


def _driver(spec, ld, circuit, owner, walk) -> tuple | None:
    out = owner.ports.get("motor")
    draw = None if out is None else walk.draw(out)
    amps = None if draw is None else float(draw.amps.value)
    if not amps:
        fed = _amps(ld)
        amps = None if not spec.share or fed is None else fed / spec.share
    volts = _volts(circuit)
    if amps is None or volts is None:
        return None
    logic, bridge, switching = DRIVER_LOGIC_W, 2 * DRIVER_BRIDGE_OHM * amps * amps, 2 * DRIVER_SWITCHING * volts * amps
    return logic + bridge + switching, (f"{logic:g}W logic + bridges 2 x {DRIVER_BRIDGE_OHM:g}Ω x {amps:.3g}A² + "
                                        f"switching 2 x {DRIVER_SWITCHING:g} x {volts:g}V x {amps:.3g}A (assumed: "
                                        f"{ASSUMED.title})")


def _outputs(power, owner) -> tuple:
    """The ports `power` (a load's port's) passes its supply on to: its `feeds`, else its owner's outputs."""
    if power is not None and power.feeds:
        return power.feeds
    return tuple(n for n, p in sorted(owner.ports.items()) if p.power is not None and p.power.role == "out")


def _governor(spec, ld, circuit, owner, walk) -> tuple | None:
    watts = 0.0
    for f in _outputs(ld.port.power, owner):
        port = owner.ports.get(f)
        draw = None if port is None else walk.draw(port)
        if draw is None or draw.watts is None:
            return None
        watts += float(draw.watts.value)
    if watts <= 0:
        return None
    return ((1 - GOVERNOR_ETA) / GOVERNOR_ETA * watts,
            f"(1 - {GOVERNOR_ETA:g})/{GOVERNOR_ETA:g} x {watts:.4g}W out (η assumed: {ASSUMED.title})")


def _contactor(spec, ld, circuit, owner, walk) -> tuple | None:
    amps = _amps(ld)
    if amps is None:
        return None
    power = ld.port.power
    if power is not None and not power.feeds:  # its coil: no pass-through
        if spec.coil_va is None:
            return None
        return spec.coil_va * COIL_PF, f"its coil {spec.coil_va:g}VA sealed at power factor {COIL_PF:g} (assumed)"
    return amps * amps * CONTACT_OHM, f"a pole's {amps:.3g}A² x {CONTACT_OHM:g}Ω contact (assumed)"


def _contacts(spec, ld, circuit, owner, walk) -> tuple | None:
    amps = _amps(ld)
    if amps is None:
        return None
    return amps * amps * CONTACT_OHM, f"its contacts' {amps:.3g}A² x {CONTACT_OHM:g}Ω (assumed)"


def _own(spec, ld, circuit, owner, walk) -> tuple | None:
    amps, volts = _amps(ld), _volts(circuit)
    return None if amps is None or volts is None else spec.loss_in_body(volts, amps)


RULES = ((DriverSpec, _driver), (ControllerSpec, _governor), (ContactorSpec, _contactor),
         (ButtonSpec, _contacts))


def rule_loss(owner, ld, circuit, walk) -> tuple | None:
    """`(watts, words)` the load `ld` of `owner` gives off on `circuit` (`walk` its circuits), by its class's
    `heat_share`, its spec's own `loss_in_body` or its spec's class; None where no rule covers it."""
    cls = type(owner)
    share = cls.heat_share if hasattr(cls, "heat_share") else None
    if isinstance(share, (int, float)) and not isinstance(share, bool) and 0 <= share <= 1:
        amps, volts = _amps(ld), _volts(circuit)
        if amps is None or volts is None:
            return None
        return share * volts * amps, f"{share:g} of its {volts:g}V x {amps:.3g}A ({cls.__name__}.heat_share)"
    spec = optional(owner, "spec")
    if hasattr(spec, "loss_in_body"):
        return _own(spec, ld, circuit, owner, walk)
    motor = getattr(spec, "kind", None) == "motor"  # a stepper: the mech kit's NemaSpec, read by its kind
    rule = _motor if motor else next((r for t, r in RULES if isinstance(spec, t)), None)
    return None if rule is None else rule(spec, ld, circuit, owner, walk)
