"""The electrics kit's loss figures (analysis layer heat round two, P7's carry-over): the heat a load gives off where
its catalogue row has no efficiency, by what it is (its spec's catalogue `kind`), read by name so the kit imports no
other kit's devices. Each rule gives `(watts, words)` from the load's draw on its circuit; every figure it assumes is
named, with its kind (`Source`), in the words.

- **A stepper motor** (`kind` "motor" with a winding resistance, `spec.torque.resistance`): both phases at its set
  current, 2·I²·R (full step: the most a two-phase winding gives off at its current; sine microstepping gives half),
  its catalogue phase resistance at 20°C (derived; iron losses left out).
- **A stepper driver** (`kind` "stepper_driver"): a bipolar chopper's bridges and logic at its motor's current I and
  its supply's V: `DRIVER_LOGIC_W` + 2·`DRIVER_BRIDGE_OHM`·I² (each phase through two switches) + 2·`DRIVER_SWITCHING`·V·I
  (each phase's switching loss), all assumed: no maker of these drivers publishes a loss or an efficiency.
- **A speed controller** (`kind` "speed_controller", a spindle's supply and governor): (1 − η)/η of what it gives its
  output, η `GOVERNOR_ETA` (assumed: a mains supply and its PWM stage).
- **A contactor** (`kind` "contactor"): its sealed coil's VA at `COIL_PF` (assumed) and each pole's I²·`CONTACT_OHM`.
- **A pushbutton** (`kind` "pushbutton"): its contacts' I²·`CONTACT_OHM`.
- **A spindle** (`kind` "spindle" with `power_in` and `power_out`): its losses at its draw, (1 − out/in)·V·I, of
  which `SPINDLE_BODY_SHARE` stays in its body (assumed: its own fan blows the rest out).
- **A part of your own** whose class says `heat_share = <0..1>`: that share of its draw's V·I (a fan, a board: 1).

`rule_loss` gives `(watts, words)` or None where no rule covers the load (a `thermal.source` line then states it)."""
from aicad.core.sources import Source

ASSUMED = Source("heat round two's loss figures", "aicad.kits.electrics_facets.loss_data", "typical",
                 note="assumed: common figures for the device class, none from the device's maker")

DRIVER_LOGIC_W = 1.0  # W: a driver's opto inputs, regulator and controller (assumed)
DRIVER_BRIDGE_OHM = 0.1  # Ω: two switches' on-resistance in a phase's path (assumed: about 0.05Ω each)
DRIVER_SWITCHING = 4e-3  # s·Hz: rise plus fall, 200ns, at a 20kHz chopping frequency (assumed)
GOVERNOR_ETA = 0.9  # a mains supply and PWM governor's efficiency (assumed)
COIL_PF = 0.5  # a sealed AC coil's power factor (assumed: 0.3 to 0.6 is common)
CONTACT_OHM = 0.003  # Ω: a pole's contact and its two terminals (assumed)
SPINDLE_BODY_SHARE = 0.05  # of a fan-cooled spindle's losses, what stays in its body and its clamp (assumed)


def _amps(ld) -> float | None:
    return None if ld.amps is None else float(ld.amps.value)


def _volts(circuit) -> float | None:
    return None if circuit.volts is None else float(circuit.volts.value)


def _motor(spec, ld, circuit, owner, walk) -> tuple | None:
    torque = getattr(spec, "torque", None)
    ohm = getattr(torque, "resistance", None)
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
        share, fed = getattr(spec, "share", None), _amps(ld)
        amps = None if not share or fed is None else fed / share
    volts = _volts(circuit)
    if amps is None or volts is None:
        return None
    logic, bridge, switching = DRIVER_LOGIC_W, 2 * DRIVER_BRIDGE_OHM * amps * amps, 2 * DRIVER_SWITCHING * volts * amps
    return logic + bridge + switching, (f"{logic:g}W logic + bridges 2 x {DRIVER_BRIDGE_OHM:g}Ω x {amps:.3g}A² + "
                                        f"switching 2 x {DRIVER_SWITCHING:g} x {volts:g}V x {amps:.3g}A (assumed: "
                                        f"{ASSUMED.title})")


def _governor(spec, ld, circuit, owner, walk) -> tuple | None:
    power = ld.port.power
    feeds = getattr(power, "feeds", ()) or tuple(n for n, p in sorted(owner.ports.items())
                                                 if p.power is not None and p.power.role == "out")
    watts = 0.0
    for f in feeds:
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
    if power is not None and not getattr(power, "feeds", ()):  # its coil: no pass-through
        va = getattr(spec, "coil_va", None)
        if va is None:
            return None
        return va * COIL_PF, f"its coil {va:g}VA sealed at power factor {COIL_PF:g} (assumed)"
    return amps * amps * CONTACT_OHM, f"a pole's {amps:.3g}A² x {CONTACT_OHM:g}Ω contact (assumed)"


def _contacts(spec, ld, circuit, owner, walk) -> tuple | None:
    amps = _amps(ld)
    if amps is None:
        return None
    return amps * amps * CONTACT_OHM, f"its contacts' {amps:.3g}A² x {CONTACT_OHM:g}Ω (assumed)"


def _spindle(spec, ld, circuit, owner, walk) -> tuple | None:
    p_in, p_out = getattr(spec, "power_in", None), getattr(spec, "power_out", None)
    amps, volts = _amps(ld), _volts(circuit)
    if p_in is None or p_out is None or amps is None or volts is None or not p_in.value > 0:
        return None
    lost = max(0.0, 1.0 - float(p_out.value) / float(p_in.value))
    watts = volts * amps
    return (SPINDLE_BODY_SHARE * lost * watts,
            f"{SPINDLE_BODY_SHARE:g} of its losses in its body: {SPINDLE_BODY_SHARE:g} x (1 - "
            f"{float(p_out.value):g}/{float(p_in.value):g}) x {volts:g}V x {amps:.3g}A (its catalogue power in and "
            f"out; the share assumed: its own fan blows the rest out)")


RULES = {"motor": _motor, "stepper_driver": _driver, "speed_controller": _governor, "contactor": _contactor,
         "pushbutton": _contacts, "spindle": _spindle}


def rule_loss(owner, ld, circuit, walk) -> tuple | None:
    """`(watts, words)` the load `ld` of `owner` gives off on `circuit` (`walk` its circuits), by its spec's `kind`
    or its class's `heat_share`; None where no rule covers it."""
    share = getattr(type(owner), "heat_share", None)
    if isinstance(share, (int, float)) and not isinstance(share, bool) and 0 <= share <= 1:
        amps, volts = _amps(ld), _volts(circuit)
        if amps is None or volts is None:
            return None
        return share * volts * amps, f"{share:g} of its {volts:g}V x {amps:.3g}A ({type(owner).__name__}.heat_share)"
    spec = getattr(owner, "spec", None)
    rule = RULES.get(getattr(spec, "kind", None))
    return None if rule is None else rule(spec, ld, circuit, owner, walk)
