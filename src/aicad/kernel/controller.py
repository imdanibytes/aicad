"""`controller_ok` measured (controller settings spec §2): pure arithmetic over the built tree and the declarations,
no shape read but the slides' placed directions.

The `drives` and `trips` it reads are those of the machine's own `checks()` (`declared`, its siblings) and of every
part below it, each part's `checks()` read again (as `measure.records_of` reads the `step_note`s): user code runs
while it measures, so the check cache never stores it (`check_cache._Watch`), and an edit in any `checks()` below is
read at once. Then, for each `<letter>_step` output of the board on a signal circuit: the `StepperDriver` it drives,
the `Nema` on that driver's motor circuit (through any junctions), the motor's `drives` (its slide, its link, its
speed and accel), the driver's `microsteps`, the slide's world direction against the letter's axis, the step rate
against the firmware's ceiling, and the `trips` on the slide (its switch wired to the board's `<letter>_limit`)."""
import importlib
import math

from aicad.checks import FAIL, PASS, Input
from aicad.core.part import port_origin
from aicad.core.units import Quantity
from aicad.parts import controller as ct
from aicad.traits import has

LETTER_AXES = {"x": (1.0, 0.0, 0.0), "y": (0.0, 1.0, 0.0), "z": (0.0, 0.0, 1.0)}


def _below(node):
    for child in node.children.values():
        yield child
        yield from _below(child)


def declared_below(node) -> list:
    """The declarations each part below `node` yields from its `checks()` (read again, not run; a `checks()` that
    fails keeps what it yielded before; records and refusals left out)."""
    from aicad.checks import _CHECKING, Declaration

    out = []
    for child in _below(node):
        token = _CHECKING.set(child.part)
        try:
            made = child.part.checks()
            for d in () if made is None else [made] if isinstance(made, Declaration) else made:
                if isinstance(d, Declaration):
                    out.append(d)
        except (Exception, SystemExit):  # noqa: BLE001 - the build reports a failing checks() at its own part
            pass
        finally:
            _CHECKING.reset(token)
    return out


def _owner_of(port, kind):
    """The part `kind` (a class, or a trait's name: `aicad.traits`) that holds `port` (its own part, or the nearest
    one above it), None for none."""
    part = port_origin(port).owner
    while part is not None and not (has(part, kind) if isinstance(kind, str) else isinstance(part, kind)):
        part = part.owner
    return part


def _circuit_from(circuits, port):
    """The circuit one of whose sources is `port` (followed down to its origin; two NC switches in series on one
    input are one signal circuit, each a source), None."""
    origin = port_origin(port)
    return next((c for c in circuits if any(s is not None and port_origin(s) is origin
                                            for s in (c.sources or (c.source,)))), None)


def _carries_tool(slide, tool=None) -> bool:
    """Whether `slide` moves the `tool` (a part), or with none an `EndMill` or a `Spindle`."""
    stack = list(slide.moving)
    while stack:
        part = stack.pop()
        if part is tool or (tool is None and has(part, "cutter", "tool-holder")):
            return True
        stack.extend(part.children.values())
    return False


def _fmt(v: float) -> str:
    return f"{v:.4f}".rstrip("0").rstrip(".")


def measure_controller(node, decl, declared):
    from aicad.checks import short_name
    from aicad.core.graph import ModelError
    from aicad.kernel.evaluate import placed_direction
    from aicad.kernel.measure import _result, circuits_for
    from aicad.kernel.units import frame_of
    tr = importlib.import_module("aicad.kits.mech.trips")  # the module (`aicad.kits.mech.trips` the function names it)
    from aicad.kits.mech.belt import Belt
    from aicad.parts.elec import LimitSwitch, StepperDriver

    machine, board = decl.machine, decl.board
    if machine is not node.part:
        raise ModelError(f"controller_ok({short_name(machine)}) sets the machine it is yielded in: yield "
                         f"controller_ok(self) in that machine's checks()", path=node.part.path, code="bad-check-args")
    fw = ct.FIRMWARES[decl.firmware]
    every = [*declared, *declared_below(node)]
    drives = [d for d in every if type(d).__name__ == "Drives" and not d.rule]
    trips = [d for d in every if type(d).__name__ == "Trips"]
    circuits = list(circuits_for(machine))
    fails, axes, inputs = [], [], [Input(ct.MARK, fw.name, "declared", fw.what)]

    for letter, port in ct.step_ports(board):
        L = letter.upper()
        signal = _circuit_from(circuits, port)
        if signal is None:
            continue  # an output with no cable: an axis the machine does not use
        drivers = [p for p in (_owner_of(ld.port, StepperDriver) for ld in signal.loads) if p is not None]
        if len(drivers) != 1:
            fails.append(f"{board.name}.{port.name} reaches {len(drivers)} stepper drivers' control inputs: wire it to "
                         f"one StepperDriver's control")
            continue
        driver = drivers[0]
        power = _circuit_from(circuits, driver._ports["motor"])
        motors = [] if power is None else [m for m in (_owner_of(ld.port, "motor") for ld in power.loads) if m is not None]
        if len(motors) != 1:
            fails.append(f"{short_name(driver)}'s motor output reaches {len(motors)} motors: cable it to one Nema's "
                         f"lead (through any junctions)")
            continue
        motor = motors[0]
        drive = next((d for d in drives if d.motor is motor), None)
        if drive is None:
            fails.append(f"{short_name(motor)} (on {board.name}.{port.name}) has no mech.drives: declare "
                         f"mech.drives({short_name(motor)}, slide, via=..., accel=..., speed=...) where its axis is "
                         f"built, which the speed and acceleration settings are read from")
            continue
        if not driver.microsteps:
            fails.append(f"{short_name(driver)} has no microstep setting: StepperDriver(..., microsteps=8), the setting "
                         f"on its switches, which the steps/mm are read from")
            continue
        slide = drive.slide
        if isinstance(drive.link, Belt):
            per_turn = math.pi * drive.pulley.spec.pd.value
            what = f"pi x {drive.pulley.spec.pd} PD, the {drive.pulley.spec.teeth}T pulley"
        else:
            per_turn = drive.link.lead.value
            what = f"the {drive.link.screw.name}'s lead"
        full = motor.spec.full_steps
        spm = ct.steps_per_mm(full, driver.microsteps, per_turn)
        v = placed_direction(frame_of(node, slide), slide.vector)
        along = LETTER_AXES.get(letter)
        dot = None if along is None else sum(a * b for a, b in zip(v, along))
        if dot is None:
            fails.append(f"{board.name}.{port.name} drives {short_name(motor)}: controller_ok sets the linear axes x, y "
                         f"and z only (a rotary axis's settings are not derived)")
            continue
        if abs(dot) < ct.AXIS_COS:
            fails.append(f"{L}'s slide ({short_name(slide.part)}) runs along ({', '.join(_fmt(c) for c in v)}) in "
                         f"{machine.name}'s axes, not along {letter}: the board's {letter} output drives it, so build "
                         f"the machine with that axis along the root's {letter}")
            continue
        speed, accel = drive.speed.value, drive.accel.value
        rate = spm * speed
        if fw.max_step_rate is not None and rate > fw.max_step_rate:
            fails.append(f"{L} steps at {rate:,.0f} steps/s ({_fmt(spm)} steps/mm at {_fmt(speed)}mm/s), over "
                         f"{fw.name}'s {fw.max_step_rate:,.0f} ({fw.rate_source.title}): fewer microsteps, a coarser "
                         f"lead or a slower axis")
            continue
        on_slide = [t for t in trips if t.slide is slide]
        if not on_slide:
            fails.append(f"{L} ({short_name(slide.part)}'s slide) has no mech.trips: soft limits need the axis homed, "
                         f"so give it a limit switch and mech.trips(switch, slide, \"low\" or \"high\")")
            continue
        limit = board._ports.get(f"{letter}{ct.LIMIT_PORT}")

        def reached_by(t):
            contacts = _circuit_from(circuits, t.switch._ports["contacts"])
            return [] if contacts is None else [port_origin(ld.port) for ld in contacts.loads]

        homing = [t for t in on_slide if limit is not None and port_origin(limit) in reached_by(t)]
        if len(homing) > 1 and len({t.end for t in homing}) > 1:
            fails.append(f"{L} has switches at both ends on {board.name}.{letter}{ct.LIMIT_PORT} "
                         f"({', '.join(short_name(t.switch) for t in homing)}): grbl homes toward one end, so which "
                         f"homes is not in the model; cable the other to another input")
            continue
        trip = (homing or on_slide)[0]
        switch = trip.switch
        reached = reached_by(trip)
        if limit is None or port_origin(limit) not in reached:
            where = ", ".join(sorted(f"{p.owner.name}.{p.name}" for p in reached)) or "no input"
            fails.append(f"{short_name(switch)} homes {L} but its contacts reach {where}: cable them to "
                         f"{board.name}.{letter}{ct.LIMIT_PORT}" if limit is not None else
                         f"{short_name(switch)} homes {L} but {board.name} has no {letter}{ct.LIMIT_PORT} input")
            continue
        sign = 1 if dot > 0 else -1
        tool = _carries_tool(slide, decl.tool)
        if not any(_carries_tool(d.slide, decl.tool) for d in drives):
            fails.append(f"no driven slide carries " + (f"{short_name(decl.tool)}" if decl.tool is not None else
                         "a tool (an EndMill or a Spindle below its moving parts)") + ", so which slides move the "
                         "work, and run the other way in machine terms (ISO 841), is not in the model: name the part "
                         "that does the work, controller_ok(self, tool=self.pen), on the slide that carries it")
            break
        if not tool:
            sign = -sign  # ISO 841: this slide moves the work, so the tool moves the other way
        negative = ct.homes_negative(trip.end, sign)
        seek = tr.SEEK_SPEED if trip.seek_only else (trip.speed.value if trip.speed is not None else speed)
        axes.append((letter, spm, speed, accel, rate, switch, negative, seek, trip))
        stroke = slide.hi - slide.lo
        inputs += [
            Input(f"{L} motor", motor.path, "measured", f"{board.name}.{port.name} to {driver.path}'s control, its "
                                                       f"motor output to this motor's lead"),
            Input(f"{L} driver", driver.path, "measured", f"{board.name}.{port.name} to its control"),
            Input(f"{L} microsteps", driver.microsteps, "declared", f"StepperDriver(microsteps=): its switches"),
            Input(f"{L} steps/mm", spm, "derived", f"{full} full steps a turn ({ct.FULL_STEPS.title}) x "
                                                   f"{driver.microsteps} microsteps ({driver.path}) / "
                                                   f"{_fmt(per_turn)}mm a turn ({what})"),
            Input(f"{L} max rate", drive.speed, "declared", f"{drive.label}'s speed: its torque and its screw's "
                                                            f"speed rule are checked at it"),
            Input(f"{L} accel", drive.accel, "declared", f"{drive.label}'s acceleration"),
            Input(f"{L} step rate", rate, "derived", f"steps/s at the max rate; {fw.name}'s ceiling " + (
                f"{fw.max_step_rate:,.0f} ({fw.rate_source.title})" if fw.max_step_rate is not None else "not read")),
            Input(f"{L} stroke", Quantity(stroke, "length"), "declared", f"{short_name(slide.part)}'s slide range"),
            Input(f"{L} sign", sign, "derived", "+1 where the slide's + moves the tool + along the axis relative to "
                                                "the work, -1 where it moves it - (" + (
                                                    "it carries the tool" if tool else "it carries the work")
                  + f": {ct.ISO_841.title})"),
            Input(f"{L} switch", switch.path, "measured", f"{trip.label}, at the slide's {trip.end} end, its contacts "
                                                          f"to {board.name}.{letter}{ct.LIMIT_PORT}"),
            Input(f"{L} homes", "-" if negative else "+", "derived", f"the switch at the slide's {trip.end} end, "
                                                                     f"the slide's + the machine's "
                                                                     f"{'+' if sign > 0 else '-'}"),
            Input(f"{L} seek", Quantity(seek, "speed"), "declared" if not trip.seek_only else "typical",
                  f"{trip.label}: " + (f"seek_only, grbl's homing seek ({tr.GRBL_DEFAULTS.title})"
                                       if trip.seek_only else "the speed its stopping distance was checked at")),
            Input(f"{L} pull-off", Quantity(trip.pull_off, "length"), "declared", f"{trip.label}'s pull_off"),
        ]
    if not axes and not fails:
        fails.append(f"no step output of {board.name} is wired: cable each <letter>_step to a StepperDriver's control")
    wirings = sorted({a[5].wiring for a in axes})
    if len(wirings) > 1:
        fails.append(f"the homing switches are wired both NC and NO ({', '.join(f'{short_name(a[5])} {a[5].wiring}' for a in axes)}): "
                     f"grbl inverts every limit input or none ($5), so wire them alike (NC: grbl's advice)")
    if fails:
        return _result(node, decl, FAIL, f"{decl.label}: " + "; ".join(fails))
    invert = 1 if wirings == ["nc"] else 0
    seek = min(a[7] for a in axes)
    pull = max(a[8].pull_off for a in axes)
    inputs += [Input("limit invert", invert, "derived", f"$5: the switches wired {wirings[0].upper()}; grbl's inputs "
                                                        f"pulled up read low as tripped, so an NC switch to ground "
                                                        f"(high when tripped) inverts them ({ct.GRBL_CONFIG.title})"),
               Input("homing seek", Quantity(seek, "speed"), "derived", "$25: the slowest axis's seek (one setting "
                                                                        "for every axis)"),
               Input("pull-off", Quantity(pull, "length"), "derived", "$27: the largest pull_off (one setting)"),
               Input("homing cycle", ", then ".join(" ".join(k.upper() for k in g) for g in cycles([a[0] for a in axes])),
                     "typical", f"Z alone first, then the others ({ct.FLUIDNC_KEYS.title}; grbl's default cycle)")]
    worst = max(a[4] for a in axes)
    said = "; ".join(f"{a[0].upper()} {_fmt(a[1])} steps/mm, {_fmt(a[2] * 60)}mm/min, {_fmt(a[3])}mm/s², homes "
                     f"{'-' if a[6] else '+'}" for a in axes)
    ceiling = (f" of {fw.name}'s {fw.max_step_rate:,.0f}" if fw.max_step_rate is not None else
               f" ({fw.name}'s ceiling not read)")
    return _result(node, decl, PASS, f"{fw.what}: {said}; limit inputs {'inverted (NC)' if invert else 'as wired (NO)'}"
                   f", homing seek {_fmt(seek * 60)}mm/min, pull-off {_fmt(pull)}mm; the fastest axis steps at "
                   f"{worst:,.0f} steps/s{ceiling} (the fab pack's controller/ writes the settings)",
                   inputs=inputs)


def cycles(letters: list) -> list:
    """The homing passes: Z alone first (it lifts the tool clear), then the others together."""
    rest = [k for k in letters if k != "z"]
    return ([["z"]] if "z" in letters else []) + ([rest] if rest else [])


def run_controller(node, decl, call):
    """`controller_ok`'s measurer (`aicad.checks.Measured`)."""
    return measure_controller(node, decl, call.declared)
