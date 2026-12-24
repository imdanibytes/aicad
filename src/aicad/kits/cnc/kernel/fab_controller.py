"""What the fab pack writes of a model's controller (controller settings spec §3), read from the checked build, never
typed in: each passing `controller_ok` record's inputs (the axes' steps/mm, rates, strokes, homing) and each homing
switch's `trips` record (where it trips past the travel's end, and its tolerance: the max travel), as
`fab.controller.ControllerSettings`; `controller_gaps` the lines no writer fills (the FluidNC pins, each driver's switch table,
the motor directions). A model with no `controller_ok` has no `controller/`. Kernel."""
import math

from aicad.kits.cnc import controller_tables as fc
from aicad.kits.cnc.controller_tables import AxisSettings, ControllerSettings
from aicad.fab.gaps import FabGap
from aicad.fab.pack import KitPack
from aicad.kits.wiring.kernel.fab_electrics import _switch_trips
from aicad.kits.cnc import controller as ct
from aicad.core.part_fields import optional


def _value(v):
    return getattr(v, "value", v)


def controller_records(result) -> list:
    """The passing `controller_ok` records, root-most first."""
    return sorted((c for c in result.checks if c.passed and any(i.name == ct.MARK for i in c.inputs)),
                  key=lambda c: c.path.count("."))


def settings_of(result) -> ControllerSettings | None:
    """The root-most passing `controller_ok`'s `ControllerSettings`, or None when the model declares none."""
    records = controller_records(result)
    if not records:
        return None
    rec = records[0]
    got = {i.name: i for i in rec.inputs}
    trips = {node.part.path: c for node, c in _switch_trips(result)}
    axes = []
    for name in got:
        if not name.endswith(" steps/mm"):
            continue
        L = name.split(" ")[0]

        def g(key, L=L):
            return _value(got[f"{L} {key}"].value)

        switch = g("switch")
        tr = {i.name: i for i in trips[switch].inputs} if switch in trips else {}
        # the earliest trip past the end, measured along the travel (a lever's t is in depression: a dog's ramp
        # turns it into more travel); none read: the stroke alone (the far limit short by the trip's offset)
        past = _value(tr["earliest past the end"].value) if "earliest past the end" in tr else 0.0
        t = 0.0
        axes.append(AxisSettings(
            letter=L.lower(), steps_mm=g("steps/mm"), rate=g("max rate") * 60, accel=g("accel"), stroke=g("stroke"),
            past=past, t=t, negative=g("homes") == "-", pull_off=g("pull-off"), motor=g("motor"), driver=g("driver"),
            microsteps=g("microsteps"), switch=switch,
            why={"steps/mm": got[f"{L} steps/mm"].source, "max rate": f"{got[f'{L} max rate'].source}, in mm/min",
                 "accel": got[f"{L} accel"].source, "seek": got[f"{L} seek"].source}))
    order = "xyzabc"
    axes.sort(key=lambda a: order.index(a.letter))
    cycles = tuple(tuple(k.lower() for k in group.split(" ")) for group in _value(got["homing cycle"].value)
                   .split(", then "))
    return ControllerSettings(rec.path, _value(got[ct.MARK].value), tuple(axes), int(_value(got["limit invert"].value)),
                    _value(got["homing seek"].value) * 60, _value(got["pull-off"].value), cycles)


def controller_gaps(settings: ControllerSettings | None, pins=None) -> list:
    """The `GAPS.md` lines for the controller settings: what the pack's files leave to the builder. W5: with `pins`
    (`fluidnc_pins`), the FluidNC pins are a gap only where an axis's step, direction or limit is NO_PIN."""
    if settings is None:
        return []
    root = settings.root
    gaps = [FabGap(a.driver, f"not read: {a.driver.rsplit('.', 1)[-1]}'s microstep switch table (controller/ sets "
                          f"{a.microsteps} microsteps)",
                "set its switches to that many microsteps from its maker's table, and check the table offers it")
            for a in settings.axes]
    gaps += [FabGap(root, "not modelled: the motors' directions (grbl's $3; a coil pair's order is not in the model)",
                 "jog each axis +1mm and set $3 where it moves the wrong way (controller/README.md, step 4)")]
    if pins is None:
        gaps.append(FabGap(root, "not modelled: the board's pins in controller/fluidnc-axes.yaml (NO_PIN)",
                        "take the step, direction and limit pins from your board's FluidNC config, or use "
                        "controller/grbl-settings.txt on its stock firmware"))
        return gaps
    for a in settings.axes:
        p = pins.axes.get(a.letter)
        missing = [k for k in ("step", "direction", "limit") if p is None or getattr(p, k) is None]
        if missing:
            gaps.append(FabGap(root, f"not landed: {a.letter.upper()}'s {', '.join(missing)} pin in "
                                  f"controller/fluidnc-axes.yaml (NO_PIN)",
                            "cable the board's pin to it (wiring.md), or take it from your board's FluidNC config"))
    return gaps


# ---- W5: the pins and the commissioning, from the nets --------------------------------------------------------------

def _owned(path: str, port) -> bool:
    owner = getattr(port, "owner", None)
    p = getattr(owner, "path", None) or ""
    return p == path or p.startswith(path + ".")


def _ends(nets, path: str) -> list:
    """`[(landing, end)]` of every cable end at a port of the part `path` (or below it)."""
    return [(ld, s) for ld in nets.landings for s, o in enumerate(ld.ends) if _owned(path, o)]


def _board_pin(nets, key, role: str):
    """The node on `key`'s net that is a `Board`'s pin of `role` with a firmware name: `(node, Pin)`, else None."""
    from aicad.kits.cnc.boards import Board

    net = nets.of(key)
    if net is None:
        return None
    for k in net.real:
        pin = net.pins[k]
        if pin.role == role and isinstance(getattr(k[0], "owner", None), Board) and pin.firmware:
            return k, pin
    return None


def _via(nets, key) -> str:
    """The cables whose cores make `key`'s net, as `x_step core 1`."""
    from aicad.kits.wiring.wiring_tables import cable_label

    net = nets.of(key)
    if net is None:
        return ""
    return ", ".join(dict.fromkeys(f"{cable_label(ld.cable)} core {c.number}" for ld, c in net.cores))


def _signal(nets, ld_ends, net_name: str):
    """`(board node, Pin, driver node)` for the opto input `in+` of net `net_name` at the driver's ends, else None
    with the driver's node."""
    from aicad.core.pins import pins_of

    for ld, s in ld_ends:
        origin = ld.ends[s]
        for pin in pins_of(origin):
            if pin.role in ("in+", "in") and pin.net == net_name:
                key = (origin, pin.name)
                found = _board_pin(nets, key, "out")
                return (found, key) if found is not None else (None, key)
    return None, None


def _switch_input(nets, path: str):
    """`(board node, Pin, contact role, common's role, contact node)` for the switch `path`'s wired contact, else
    None."""
    for ld, s in _ends(nets, path):
        for c in ld.cores:
            for t in c.at(s):
                if t.pin.role not in ("no", "nc"):
                    continue
                found = _board_pin(nets, t.key, "in")
                if found is None:
                    continue
                common = "-"
                for c2 in ld.cores:
                    for t2 in c2.at(s):
                        if t2.pin.role == "com":
                            net = nets.of(t2.key)
                            roles = {net.pins[k].role for k in net.real if k != t2.key} if net else set()
                            common = "+" if "+" in roles and "-" not in roles else "-"
                return found[0], found[1], t.pin.role, common, t.key
    return None


def _pulled_up(port) -> bool:
    fw = getattr(getattr(getattr(port, "owner", None), "spec", None), "fluidnc", None)
    return fw is not None and port.name in fw.pulled_up


def fluidnc_pins(result, settings: ControllerSettings | None):
    """W5 (spec §5): the machine's `FluidPins` read off its nets (`nets_for(root)`): each axis's step and direction
    from the board pins its driver's PUL+ and DIR+ land on, its limit from the input its switch's wired contact lands
    on (`limit_modifiers`), the shared disable where every driver's ENA+ lands on one board pin, the board's `i2so:`
    bus where an `I2SO.n` pin is written, the probe and the spindle's PWM output where wired. None with no settings."""
    from aicad.kits.cnc.controller_tables import AxisPins, FluidPins, limit_modifiers
    from aicad.kits.wiring.nets import nets_for
    from aicad.kits.cnc.boards import Board
    from aicad.kits.wiring.landing import sheet_words
    from aicad.kits.wiring.nets import node_label

    if settings is None:
        return None
    root = result.built.part
    nets = nets_for(root)
    if not any(ld.how != "unpinned" for ld in nets.landings):  # nothing landed to the pin: the old NO_PIN file
        return None
    axes, enables, open_enable, boards = {}, [], [], []
    for a in settings.axes:
        ends = _ends(nets, a.driver)
        p, why = {}, {}
        for key, net_name in (("step", "step"), ("direction", "dir"), ("disable", "enable")):
            found, drv = _signal(nets, ends, net_name)
            if found is not None:
                node, pin = found
                p[key] = pin.firmware
                why[key] = f"{node_label(node)} to {node_label(drv)} ({_via(nets, drv)})"
                if getattr(node[0], "owner", None) not in boards:
                    boards.append(node[0].owner)
                if key == "disable":
                    enables.append(pin.firmware)
            elif key == "disable":
                open_enable.append(node_label(drv) if drv is not None else a.driver)
            else:
                why[key] = (f"NO_PIN: no board output lands on {node_label(drv)}" if drv is not None else
                            f"NO_PIN: {a.driver} has no {net_name} input cabled")
        sw = _switch_input(nets, a.switch) if a.switch else None
        if sw is not None:
            node, pin, contact, common, contact_key = sw
            mods, said = limit_modifiers(contact, common, _pulled_up(node[0]))
            p["limit"] = pin.firmware + mods
            why["limit"] = f"{node_label(contact_key)} to {node_label(node)} ({_via(nets, node)}): {said}"
            if _pulled_up(node[0]):
                fw = node[0].owner.spec.fluidnc
                why["limit"] += f" ({fw.pull_source.title})" if fw.pull_source is not None else ""
        else:
            why["limit"] = f"NO_PIN: {a.switch or 'no switch'}'s contact lands on no board input"
        axes[a.letter] = AxisPins(a.letter, p.get("step"), p.get("direction"), None, p.get("limit"), why)
    shared = enables[0] if enables and len(set(enables)) == 1 and not open_enable else None
    if shared is not None:
        disable_why = f"every driver's ENA+ on the board's {shared}"
    elif enables:  # landed, but not one pin: each motor its own
        for a in settings.axes:
            ends = _ends(nets, a.driver)
            found, _ = _signal(nets, ends, "enable")
            if found is not None:
                old = axes[a.letter]
                axes[a.letter] = AxisPins(old.letter, old.step, old.direction, found[1].firmware, old.limit,
                                          {**old.why, "disable": f"{node_label(found[0])}"})
        disable_why = "the drivers' ENA+ land on separate board pins: each motor's disable_pin"
    else:
        src = ""
        for a in settings.axes:
            for ld, s in _ends(nets, a.driver):
                for _, t in ld.optional_open:
                    if t.pin.role == "in+" and t.pin.net == "enable" and t.pin.open_ok:
                        src = t.pin.source
        disable_why = ("nothing lands on the drivers' ENA (" + ", ".join(open_enable) + "), so the board's E "
                       "is not wired" + (f": the driver is enabled when ENA is unconnected ({sheet_words(src)})"
                                          if src else ""))
    board = boards[0] if boards else next((ld.ends[s].owner for ld in nets.landings for s in (0, 1)
                                           if isinstance(getattr(ld.ends[s], "owner", None), Board)), None)
    fw = getattr(getattr(board, "spec", None), "fluidnc", None)
    written = [v for a in axes.values() for v in (a.step, a.direction, a.disable) if v] + ([shared] if shared else [])
    i2so, i2so_why = (), ""
    if fw is not None and fw.i2so and any(v.upper().startswith("I2SO.") for v in written):
        i2so = fw.i2so
        kind = getattr(fw.source, "kind", "")
        i2so_why = (f"the board's I2S output shift register (its step and dir pins are I2SO.n): "
                    f"{getattr(fw.source, 'title', fw.source)}" + (f" ({kind})" if kind else ""))
    stepping = []
    if i2so:
        stepping.append(("engine", "I2S_STATIC", "the step and dir pins are I2SO.n: FluidNC steps them over the I2S "
                                                 "bus only with an I2S engine (Stepping.cpp)"))
    timing = _step_timing(nets, settings)
    if timing is not None:
        us, drivers, src = timing
        stepping.append(("dir_delay_us", f"{math.ceil(us - 1e-9)}",
                         f"{drivers}: its direction set up at least {us:g}μs before a step ({src.title}: {src.where}); "
                         f"FluidNC's default is 0"))
    probe, probe_why, spindle, spindle_why = None, "", None, ""
    for ld in nets.landings:
        for c in ld.cores:
            for s in (0, 1):
                for t in c.at(s):
                    if not isinstance(getattr(t.port, "owner", None), Board) or not t.pin.firmware:
                        continue
                    if t.pin.role == "out" and t.pin.net == "pwm" and spindle is None:
                        spindle = t.pin.firmware
                        spindle_why = f"the spindle's PWM: {node_label(t.key)} ({_via(nets, t.key)})"
                    if t.pin.role == "in" and t.pin.net == "probe" and probe is None:
                        net = nets.of(t.key)
                        contact = next((net.pins[k].role for k in net.real if net.pins[k].role in ("no", "nc")),
                                       "no") if net else "no"
                        mods, said = limit_modifiers(contact, "-", _pulled_up(t.port))
                        probe = t.pin.firmware + mods
                        probe_why = f"the probe: {node_label(t.key)} ({_via(nets, t.key)}): {said}"
    if probe is None:
        probe_why = "no probe is cabled to the board's probe input"
    if spindle is None:
        spindle_why = "no spindle PWM output is cabled"
    return FluidPins(axes, shared, disable_why, i2so, i2so_why, probe, probe_why, spindle, spindle_why,
                     tuple(stepping))


def _step_timing(nets, settings):
    """`(direction setup μs, the drivers' names, its Source)`: the longest direction setup the axes' drivers' makers
    give (`elec_data.STEP_TIMING`), None where none gives one."""
    from aicad.kits.devices.device_catalogue import STEP_TIMING

    found, names, src = None, [], None
    for a in settings.axes:
        for ld, s in _ends(nets, a.driver):
            name = getattr(getattr(ld.ends[s].owner, "spec", None), "name", None)
            got = STEP_TIMING.get(name) if isinstance(name, str) else None
            if got is None:
                continue
            if name not in names:
                names.append(name)
            if found is None or got[1] > found:
                found, src = got[1], got[2]
            break
    return None if found is None else (found, " and ".join(f"the {n}" for n in names), src)


def commissioning(result, settings: ControllerSettings | None):
    """W5 (spec §5): the README's `Commissioning`, read off the nets: per net, its source node to every other node a
    core lands on; per supply output (a DC `Power.out` with volts), each of its + and - to the load pin its cores
    land on; each axis's driver with its microsteps and its motor's rated current (its lead's `Power`); each motor's
    cable at its driver, to unplug for the first power. None with no settings."""
    from aicad.kits.cnc.controller_tables import Commissioning
    from aicad.kits.wiring.wiring_tables import cable_label
    from aicad.kits.wiring.nets import nets_for
    from aicad.kits.wiring.nets import node_label, port_label

    if settings is None:
        return None
    nets = nets_for(result.built.part)
    lands = nets.landings
    continuity, bonding = [], []
    for net in nets:
        cored = [k for k in net.real if lands.at(k)]
        if len(cored) < 2:
            continue
        src = next((k for k in net.real if node_label(k) == net.name and k in cored), cored[0])
        continuity += [(net.name, node_label(src), node_label(k)) for k in cored if k != src]
        if all(net.pins[k].role == "PE" for k in cored):  # the protective earth: its bonding test, not a beep
            bonding.append(net.name)
    polarity, seen, motor_loads = [], set(), []
    for ld in lands:
        for s, origin in enumerate(ld.ends):
            power = getattr(origin, "power", None)
            if power is None or power.role != "out" or getattr(power, "ac", False) or power.volts is None \
                    or getattr(power, "set_by", None) == "motor":
                continue
            rows = []
            for c in ld.cores:
                for t in c.at(s):
                    if t.pin.role in ("+", "-"):
                        rows += [(node_label(t.key), node_label(f.key), cable_label(ld.cable)) for f in c.at(1 - s)]
            if not rows:
                continue
            label = port_label(origin)
            far = ld.ends[1 - s]
            if _motor_lead(far):  # a DC motor's armature across + and - reads about an ohm: unplug it first
                found = (port_label(far), cable_label(ld.cable))
                got = next((m for m in motor_loads if m[0] == label), None)
                if got is None:
                    motor_loads.append((label, [found]))
                elif found not in got[1]:
                    got[1].append(found)
            volts = getattr(power.volts, "value", None)
            if label not in seen:
                seen.add(label)
                polarity.append([label, f"{volts:g}V" if isinstance(volts, (int, float)) else "its volts", []])
            next(p for p in polarity if p[0] == label)[2].extend(rows)
    polarity = tuple((a, b, tuple(rows)) for a, b, rows in polarity)
    drivers, motors = [], []
    for a in settings.axes:
        driver_what, current, cable = "", "the motor's rated current: not read (GAPS.md)", ""
        for ld, s in _ends(nets, a.motor):
            power = getattr(ld.ends[s], "power", None)
            amps = getattr(getattr(power, "amps", None), "value", None)
            if amps:
                current = (f"set to the motor's {amps:g}A rated current a phase ({power.source or 'its lead'}), "
                           f"from its maker's switch table (peak or RMS as the table says: GAPS.md)")
        for ld, s in _ends(nets, a.driver):
            owner = ld.ends[s].owner
            driver_what = getattr(optional(owner, "spec"), "name", "") or type(owner).__name__
            power = getattr(ld.ends[s], "power", None)
            if getattr(power, "set_by", None) == "motor":
                cable = cable_label(ld.cable)
        full = 200
        for ld, s in _ends(nets, a.motor):
            full = getattr(getattr(ld.ends[s].owner, "spec", None), "full_steps", None) or full
        drivers.append((a.driver.split(".", 1)[-1], driver_what, a.microsteps, full * a.microsteps, current))
        motors.append((a.letter, a.motor.split(".", 1)[-1], a.driver.split(".", 1)[-1], cable or "its motor cable"))
    return Commissioning(tuple(continuity), polarity, tuple(drivers), tuple(motors), tuple(bonding),
                         tuple((a, tuple(b)) for a, b in motor_loads))


def _motor_lead(port) -> bool:
    """Whether `port` is a motor's own lead (a stepper's, `motor`; a spindle's, a `tool-holder` with a lead): a
    winding across its pins, so a supply output feeding it reads continuity from + to - until it is unplugged."""
    from aicad.traits import has

    return port.name == "lead" and has(getattr(port, "owner", None), "motor", "tool-holder")


# ---- the fab pack's `controller/` (a kit pack: the cnc kit's `packs`) --------------------------------------

README_ROW = ("controller/", "the controller's settings from controller_ok: grbl's `$` settings "
                             "(`grbl-settings.txt`), FluidNC's `axes:` block with the board's pins as the "
                             "cables land on them (`fluidnc-axes.yaml`) and the commissioning steps: continuity "
                             "and polarity before power, the drivers' switches, the first power (`README.md`)")


class ControllerPack(KitPack):
    """The fab pack's `controller/` for a model with a passing `controller_ok` (`pack_of`), an
    `aicad.fab.pack.KitPack`: `settled` the switches whose settings it writes,
    `note` a seek_only switch's build-order note pointing at them, `write` its files (the board's pins read as the
    cables land on them, W5), `gaps` the lines its files leave to the builder, `readme` its line."""

    def __init__(self, result, settings: ControllerSettings):
        self.result, self.settings, self.pins = result, settings, None
        self.settled = {a.switch for a in settings.axes}

    def note(self, note: str) -> str:
        return (f"{note}; controller/grbl-settings.txt holds these settings: send it before the first move "
                f"(controller/README.md)")

    def write(self, folder, write) -> None:
        s = self.settings
        write(folder / fc.DIR / fc.GRBL_FILE, fc.grbl_text(s).encode())
        self.pins = fluidnc_pins(self.result, s)  # W5: the board's pins as the cables land on them
        write(folder / fc.DIR / fc.FLUIDNC_FILE, fc.fluidnc_text(s, self.pins).encode())
        write(folder / fc.DIR / fc.README_FILE,
              fc.readme_text(s, ct.FIRMWARES[s.firmware].what, self.pins, commissioning(self.result, s)).encode())

    def gaps(self) -> list:
        return controller_gaps(self.settings, self.pins)

    def readme(self) -> tuple:
        return [README_ROW], []


def pack_of(result) -> ControllerPack | None:
    """The model's `controller/`, or None when it declares no passing `controller_ok`."""
    settings = settings_of(result)
    return None if settings is None else ControllerPack(result, settings)
