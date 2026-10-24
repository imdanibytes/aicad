"""What the fab pack says of a model's electrics (W3 spec §7, plan Task 9 and Decisions 25 and 31), read from the
checked build and the circuit walk, never typed in:

- `electrics_gaps`: one `GAPS.md` line for each link `electrics_ok` couldn't rate (`kernel.electrics.unrated`), each
  source whose derating at the ambient was not read, each load whose draw is not published (nobody counted it), each
  link whose fit nobody read (`unread_fits`) and each mains input ("not checked: mains": its wiring is out of aicad's
  scope, spec §9);
- `adjusted_notes`: the build-order note for each switch set at assembly (`LimitSwitch(adjusted=True)` with a passing
  `mech.trips`: Decision 25, t takes no mount tolerance, so the switch is slid to trip where the record says);
- `seek_only_notes`, `seek_only_gaps` (W3 fix batch 14): for each switch whose `mech.trips` passed with
  `seek_only=True`, a commissioning note at its build-order step and a `GAPS.md` line: the pass leans on the
  controller's soft limits and homing seek rate, which no part holds.

A model that does not call `electrics_ok` has no electrics lines: nothing declares what it should hold.

Kernel."""
import re

from aicad.fab.gaps import Gap
from aicad.parts.electrics import power_of, powered_ports, subject_name

AMBIENT = 40.0
MAINS_FIX = ("wire and protect the mains side to your local code (inlet, fuse, switch, earth bonding): aicad checks "
             "none of it")


def _walk(node):
    yield node
    for child in node.children.values():
        yield from _walk(child)


def _node(result, path: str):
    return next((n for n in _walk(result.built) if n.part.path == path), None)


def ambient_of(result, path: str) -> float:
    """The `ambient` `electrics_ok` ran at on the machine at `path`, read from its supply records (40 where it has
    none)."""
    for c in result.checks:
        if c.path == path and c.name.startswith("electrics_ok(supply"):
            for i in c.inputs:
                if i.name == "ambient":
                    found = re.match(r"-?[\d.]+", str(i.value))
                    if found:
                        return float(found.group())
    return AMBIENT


def machines(result) -> list:
    """`(node, ambient)` for each machine that called `electrics_ok` (its `rated` line is the mark), root-most first."""
    out = []
    for c in sorted(result.checks, key=lambda c: c.path.count(".")):
        if c.name.startswith("electrics_ok(rated"):
            node = _node(result, c.path)
            if node is not None and all(n is not node for n, _ in out):
                out.append((node, ambient_of(result, c.path)))
    return out


def _gap(what: str, fix: str) -> Gap:
    where, _, rest = what.partition(": ")
    return Gap(where, rest or what, fix)


def electrics_gaps(result) -> list:
    """The `GAPS.md` lines for `result`'s electrics (see the module)."""
    from aicad.kernel.electrics import unrated, unread_fits

    gaps, seen = [], set()
    for node, ambient in machines(result):
        machine = node.part
        links, supplies, loads, _ = unrated(node, machine, ambient)
        for what, fix in [*links, *supplies, *loads, *unread_fits(node, machine, ambient)]:
            if what not in seen:
                seen.add(what)
                gaps.append(_gap(what, fix))
        for port in powered_ports(machine):
            if power_of(port).ac:
                name = subject_name(machine, port)
                what = f"{name}: not checked: mains (its window and its wiring are out of aicad's scope)"
                if what not in seen:
                    seen.add(what)
                    gaps.append(_gap(what, MAINS_FIX))
    return gaps


def _adjusted(result) -> list:
    """`(switch node, its passing trips record)` for each adjusted `LimitSwitch` below `result.built` with one."""
    return _switch_trips(result, lambda part: part.adjusted)


def _switch_trips(result, which=lambda part: True) -> list:
    """`(switch node, its passing trips record)` for each `LimitSwitch` below `result.built` that `which` keeps, with
    one: the record is the check `trips(<the switch as short_name names it>)` of a part above it: its path below that
    part, or its bare name where no other kept switch below that part has it."""
    from aicad.parts.elec import LimitSwitch

    switches = [n for n in _walk(result.built) if isinstance(n.part, LimitSwitch) and which(n.part)]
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
        else:  # W3 fix batch 15 (review M6): the setting's budget, and what the pass leaves past it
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
    with `seek_only=True` (W3 fix batch 14)."""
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
    return [Gap(node.part.path, f"not checked: the controller's settings: {seek.source}",
                "turn soft limits on and set the max travel and the homing seek as it says, before the first job "
                "(the build order's note at the switch's step)") for node, _, seek in _seek_only(result)]
