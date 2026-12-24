"""What the fab pack says of a model's electrics (W3 spec §7, plan Task 9 and Decisions 25 and 31), read from the
checked build and the circuit walk, never typed in:

- `electrics_gaps`: one `GAPS.md` line for each link `electrics_ok` couldn't rate (`kernel.electrics.unrated`), each
  source whose derating at the ambient was not read, each load whose draw is not published (nobody counted it), each
  link whose fit nobody read (`unread_fits`) and each mains input no cable reaches ("not checked: mains": its wiring
  is out of aicad's scope, spec §9); W4: a machine with a cabled mains input has one line for what of its mains
  side aicad still does not hold (`MAINS_CABLED`: the neutral, the coil's return, the commissioning tests);
- `adjusted_notes`: the build-order note for each switch set at assembly (`LimitSwitch(adjusted=True)` with a passing
  `mech.trips_ok`: Decision 25, t takes no mount tolerance, so the switch is slid to trip where the record says);
- `seek_only_notes`, `seek_only_gaps`: for each switch whose `mech.trips_ok` passed with
  `seek_only=True`, a commissioning note at its build-order step and a `GAPS.md` line: the pass leans on the
  controller's soft limits and homing seek rate, which no part holds.

A model that does not call `electrics_ok` has no electrics lines: nothing declares what it should hold.

Kernel."""
from aicad.fab.gaps import FabGap
from aicad.kits.wiring.electrics_checks import power_of, powered_ports, subject_name
from aicad.core.graph import walk as _walk
from aicad.core.part_fields import optional

MAINS_FIX = ("wire and protect the mains side to your local code (inlet, fuse, switch, earth bonding): aicad checks "
             "none of it")
# W4: a cabled mains side is walked (volts, current, fuse, earth, the e-stop's cut); what is still not modelled
MAINS_CABLED = ("the mains side: its line conductors, fuse, earth bonds and e-stop are checked; its neutral, the "
                "contactor coil's return (A2) and the frame's bonding through its screws are not modelled",
                "wire the neutral and A2 beside each line to the circuit as built and your local code; at commissioning "
                "test the protective bonding's continuity from the inlet's earth pin to each bonded part and to the "
                "frame (IEC 60204-1 18.2), and the e-stop: pressed, each cut supply dead; released, nothing restarts "
                "until start is pressed")


def _node(result, path: str):
    return next((n for n in _walk(result.built) if n.part.path == path), None)


def ambient_of(rated) -> float | None:
    """The `ambient` `electrics_ok` ran at, read from its `rated` record's own input (the final
    never an assumed figure); None for a record with no inputs (a check that errored, its line already
    failing the build)."""
    return next((float(i.value) for i in rated.inputs if i.name == "ambient"), None)


def machines(result) -> list:
    """`(node, ambient)` for each machine that called `electrics_ok` (its `rated` line is the mark), root-most first."""
    out = []
    for c in sorted(result.checks, key=lambda c: c.path.count(".")):
        if c.name.startswith("electrics_ok(rated"):
            node = _node(result, c.path)
            ambient = ambient_of(c)
            if node is not None and ambient is not None and all(n is not node for n, _ in out):
                out.append((node, ambient))
    return out


def _gap(what: str, fix: str) -> FabGap:
    where, _, rest = what.partition(": ")
    return FabGap(where, rest or what, fix)


def electrics_gaps(result) -> list:
    """The `GAPS.md` lines for `result`'s electrics (see the module)."""
    from aicad.kits.wiring.kernel.electrics_measured import unrated, unread_fits
    from aicad.kits.wiring.cables import _same, model_cables

    gaps, seen = [], set()
    for node, ambient in machines(result):
        machine = node.part
        links, supplies, loads, _, draws = unrated(node, machine, ambient)
        for what, fix in [*links, *supplies, *loads, *draws, *unread_fits(node, machine, ambient)]:
            if what not in seen:
                seen.add(what)
                gaps.append(_gap(what, fix))
        ends = [e for c in model_cables(machine) for e in c.ends]
        cabled = False
        for port in powered_ports(machine):
            if power_of(port).ac and any(_same(port, e) for e in ends):
                cabled = True
            elif power_of(port).ac:
                name = subject_name(machine, port)
                what = f"{name}: not checked: mains (its window and its wiring are out of aicad's scope)"
                if what not in seen:
                    seen.add(what)
                    gaps.append(_gap(what, MAINS_FIX))
        if cabled and (machine.path, MAINS_CABLED[0]) not in seen:
            seen.add((machine.path, MAINS_CABLED[0]))
            gaps.append(FabGap(machine.path, *MAINS_CABLED))
    return gaps


def _adjusted(result) -> list:
    """`(switch node, its passing trips record)` for each adjusted `LimitSwitch` below `result.built` with one."""
    return _switch_trips(result, lambda part: part.adjusted)


def _is_switch(part) -> bool:
    """Whether `part` is a limit switch: the part its class's catalogue switch row makes (its `spec`, the devices
    kit's `SwitchSpec`, whose `part` is `LimitSwitch(...)`: not its case), read by the row's kind, never by a class."""
    spec = optional(type(part), "spec")
    return getattr(spec, "kind", None) == "limit_switch" and spec.part.startswith(f"{type(part).__name__}(")


def _switch_trips(result, which=lambda part: True) -> list:
    """`(switch node, its passing trips record)` for each `LimitSwitch` below `result.built` that `which` keeps, with
    one: the record is the check `trips(<the switch as short_name names it>)` of a part above it: its path below that
    part, or its bare name where no other kept switch below that part has it."""
    switches = [n for n in _walk(result.built) if _is_switch(n.part) and which(n.part)]
    out = []
    for node in switches:
        part = node.part
        found = None
        for c in result.checks:
            if not (c.passed and c.name.startswith("trips(") and part.path.startswith(c.path + ".")):
                continue
            if c.name == f"trips({part.path[len(c.path) + 1:]})":
                found = c
                break
            alike = [n for n in switches if n.part.name == part.name and n.part.path.startswith(c.path + ".")]
            if found is None and c.name == f"trips({part.name})" and len(alike) == 1:
                found = c
        if found is not None:
            out.append((node, found))
    return out


def adjusted_notes(result) -> dict:
    """`{switch path: the note}` for each adjusted switch with a `trips` (Decision 25: set at assembly, to trip where
    the record says, given as the distance past the travel's end, which a builder can set; checked with a meter)."""
    notes = {}
    for node, c in _adjusted(result):
        got = {i.name: i for i in c.inputs}
        trip, past, t = got.get("trip"), got.get("past the end"), got.get("t")
        if past is not None:
            n = getattr(past.value, "value", past.value)
            far = f"{n:.2f}".rstrip("0").rstrip(".") + "mm" if isinstance(n, float) else f"{n}"
            where = (f" with the axis {far} past the travel's end (where the record says it trips; "
                     f"{trip.value} in the model's coordinates)" if trip is not None else
                     f" with the axis {far} past the travel's end (where the record says it trips)")
        else:
            where = "" if trip is None else f" with the axis at {trip.value} (where the record says it trips)"
        slots, room = got.get("slots"), got.get("room")
        on = f": {slots.value}" if slots is not None else ""
        if t is None:
            tol = ""
        else:  # the setting's budget, and what the pass leaves past it
            t_mm = getattr(t.value, "value", t.value)
            left = getattr(room.value, "value", None) if room is not None else None
            tol = (f"; trips took no mount tolerance, so t = {t.value}, the switch's own operating tolerance: set it "
                   f"within +/-{t_mm:g}mm of that point, the budget the check passed on"
                   + (f", which leaves {left:.2f}".rstrip("0").rstrip(".") + "mm before the hard stop past its "
                      "latest trip and stopping distance" if isinstance(left, float) else ""))
        notes[node.part.path] = (f"set {node.part.name} at assembly: its mount is slotted (LimitSwitch(adjusted=True))"
                                 f"{on}; slide it until it just trips{where}, checking with a meter across its "
                                 f"contacts, then lock it{tol}")
    return notes


def _seek_only(result) -> list:
    """`(switch node, its passing trips record, the record's "seek only" input)` for each switch whose trips passed
    with `seek_only=True`."""
    out = []
    for node, c in _switch_trips(result):
        seek = next((i for i in c.inputs if i.name == "seek only"), None)
        if seek is not None:
            out.append((node, c, seek))
    return out


def seek_only_notes(result) -> dict:
    """`{switch path: the note}` for each switch whose trips passed with `seek_only=True`: the build order's
    commissioning note at the step that fits it (the design leans on the controller's settings, which no part holds)."""
    return {node.part.path: f"commission {node.part.name} before the first job: {seek.source}" for node, _, seek in
            _seek_only(result)}


def seek_only_gaps(result) -> list:
    """A `GAPS.md` line for each switch whose trips passed with `seek_only=True`: its pass rests on the controller's
    soft limits and homing seek, which the model does not hold."""
    return [FabGap(node.part.path, f"not checked: the controller's settings: {seek.source}",
                "turn soft limits on and set the max travel and the homing seek as it says, before the first job "
                "(the build order's note at the switch's step)") for node, _, seek in _seek_only(result)]
