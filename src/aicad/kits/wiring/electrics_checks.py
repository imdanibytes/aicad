"""`electrics_ok(self)` (W3 spec §5, plan Decisions 3, 13, 14, 29): a machine's electrical side held to its sources,
one declaration per rule per subject, as `cables_ok`'s `CableRule`, each measured by `aicad.kits.wiring.kernel.electrics_measured` from the
circuit walk (`aicad.kits.wiring.circuits`, once per run) and the links (`aicad.kits.wiring.links`):

- `supply`, per source (a `Power.out` port whose current is not its load's): the draw of every load at once
  (Decision 2) against its rating derated at `ambient` by its curve (a `SupplySpec`'s `derate`), with `margin`
  headroom (default 0.2, Jameco's "at least 10% to 20%"; Mean Well's 70% load is `margin=0.3`). Over: the catalogue
  supply at the same volts that carries it, or a second supply. A supply wired straight onto a signal input that does
  not publish that it takes it (mains never) fails;
- `volts`, per load (`Power.into`): its circuit's volts inside its window; off it, a supply in it or a converter;
- `fed`, per load: a source reaches it (a motor's lead on a signal header, a spindle with no controller fail);
- `wired`, per signal output (a switch's or sensor's contacts, and any other signal output with a cable) and per
  driver output (`Power.out(set_by="motor")` with a cable): it reaches an input, and the input fits it (a powered
  sensor's window holds the header's feed, a 2-wire sensor's residual is under the input's threshold, an input taking
  two signals is `shared=True`, a PWM output is not on an analog input); `LimitSwitch(wiring="no")` warns `limit-no`;
  a motor over its driver's current warns `driver-current`;
- `rated`, once: every link on a power circuit nobody rated (a conductor with no table, a terminal or socket with no
  rating, any of them rated from a table or a figure that is not its maker's, a terminal whose wire range is
  unpublished), each
  source whose derating at the ambient was not read (a `SupplySpec` with no curve, or a source with no supply row at
  all: a `SpeedController`'s output, a supply part of your own) and each load on a power circuit whose draw is not
  published, which no supply's verdict counts. Listed and passing by default; `rated="all"` fails while any remains.

`supply` holds each source port against that port's own rating: a part with two `Power.out` ports is two subjects,
since no rating of the part as a whole is published anywhere to hold them to jointly (no catalogue row has two
outputs; a dual-output supply of your own rates each output in its port's `Power`).

W4 (mains): a cabled mains input is walked and checked like any load (`volts`, `fed`, its draw counted against the
inlet's fuse, each contactor's and switch's pole by the `supply` rule); one with no cable stays "not checked:
mains". Two more rules:

- `earthed`, per protective-earth bond (`Power.earth()`) and per cabled mains input: the bond reaches the PE's origin
  (`Power.earth("source")`, an inlet's earth tab) through earth conductors only (a cable whose spec has a
  green-yellow core, `CableSpec(earth=True)`), each at least the section of the line conductors feeding the part
  (IEC 60204-1 Table 1 to 16mm²) and, a single core run on its own, at least 2.5mm² (IEC 60204-1 8.2.2: protected
  against damage, inside the enclosure); a mains input's part has an earth bond of its own, unless it is double
  insulated (`class_ii = True` on the part: a plastic-cased switch or contactor);
- `estop_ok(self, stop, cuts=[...])` (its own declaration): each port in `cuts` (a driver's motor output, a spindle's)
  loses its power when `stop` is pressed, through electromechanical contacts (IEC 60204-1 stop category 0): walking up
  from it through each pass-through's input and each contactor pole's coil, `stop`'s NC contact is met; it can start
  from rest (a hold-in contact alone holds what runs, never starts it); and nothing restarts on its own (IEC 60204-1
  7.5): each contactor met holds in through a contact of its own in parallel with a momentary start (`momentary=True` on
  the button part), so it drops out on a power cut and stays out until restarted.

Pure Python: never imports OCP or `aicad.kernel`.

    yield from electrics_ok(self, ambient=40)"""
from dataclasses import dataclass

from aicad.cards._core import Source
from aicad.checks import Declaration, Measured, declares, short_name
from aicad.core.graph import ModelError
from aicad.core.part import Assembly, port_origin
from aicad.core.units import is_number, value_text
from aicad.errors import caller_source
from aicad.core.graph import is_below as _below

RULES = ("supply", "volts", "fed", "wired", "earthed", "rated")
SWITCH_FORMS = ("contact", "npn", "pnp", "two_wire")  # a switch's or a sensor's output: it must reach an input
MARGIN = 0.2

JAMECO = Source("Jameco, high-wattage power supply selection", "leave 'at least 10% to 20%' headroom", "typical",
                url="https://www.jameco.com/Jameco/content/high-wattage-power-supply-selection.html",
                note="a reseller's guide (Power and wiring ratings.md, Budget): margin=0.2 its top, 0.1 its bottom")
MEAN_WELL_70 = Source("Mean Well FAQ Q30", "'Most of the AC/DC power supply are suggested to use at 70% load'", "maker",
                      url="https://www.meanwell.com/es/qa.aspx?c=10",
                      note="the stricter reading: margin=0.3 (Power and wiring ratings.md, Budget)")
GRBL_WIRING = Source("grbl wiki, Wiring Limit Switches", "'Use NC switches': a broken NC wire is caught, a failed NO "
                     "switch lets 'the machine crash'", "public",
                     url="https://github.com/gnea/grbl/wiki/Wiring-Limit-Switches",
                     note="docs/sources/reports/Limit switches and homing.md, NO / NC")
THRESHOLD = Source("assumed: an input's logic-low threshold is half its pull-up level", "a 2-wire sensor's residual "
                   "must read as low", "typical",
                   note="plan Decision 29: no board publishes its threshold; half the pull-up is a CMOS input's middle")


def margin_text(margin: float | None) -> tuple:
    """`(what the margin is, its Source)`: Jameco's 20% by default, Mean Well's 70% at 0.3, Jameco's 10% at 0.1; any
    other margin is the declaration's own, with no Source (None): nobody but the user stands behind it."""
    if margin is None:
        return (f"{MARGIN:.0%} (default: Jameco's 'at least 10% to 20%'; Mean Well's 70% load, margin=0.3, the "
                f"stricter reading)"), JAMECO
    if abs(margin - 0.3) < 1e-9:
        return "30% (margin=0.3: Mean Well's 70% load, FAQ Q30)", MEAN_WELL_70
    if abs(margin - 0.1) < 1e-9:
        return "10% (margin=0.1: Jameco's lower bound, 'at least 10% to 20%')", JAMECO
    return f"{margin:.0%} (margin={margin:g}, given)", None


@dataclass(frozen=True, eq=False)
class ElectricsRule(Declaration):
    """One of `electrics_ok`'s rules (`RULES`) for `subject` (a port below `machine`; `machine` itself for `rated`), at
    `ambient` °C, with `margin` (None: 0.2) and `rated` ("list" or "all"). `reads`: the cables declared outside
    `machine`'s tree that its circuits reach, so the check cache keys the result on them too (`CheckStore._above`)."""

    measured_by = Measured("aicad.kits.wiring.kernel.electrics_measured:run_electrics")
    scope = "assembly"

    machine: object = None
    rule: str = ""
    subject: object = None
    ambient: float = 40
    margin: float | None = None
    rated: str = "list"
    reads: tuple = ()
    cuts: tuple = ()  # W4: estop_ok's ports its stop must cut

    def default_name(self) -> str:
        if self.rule == "estop":
            return f"estop_ok({subject_name(self.machine, self.subject)})"
        return f"electrics_ok({self.rule}, {subject_name(self.machine, self.subject)})"

    def depends_on(self, declared: list) -> list:
        """The `rated` rule reads the `cables_ok` current rules of the same checks(), whose ambient it holds its own
        to (`kernel.electrics.ambient_clash`); the other rules read none."""
        if self.rule != "rated":
            return []
        from aicad.kits.wiring.cable_checks import CableRule

        return [d for d in declared if isinstance(d, CableRule) and d.rule == "current"]

    def facet_reads(self) -> tuple:
        """The facets it reads (P4: the check cache leaves it unkept in a run that solves one): the `air` round its
        source for the supply rule, any source's for the volts rule (the supply it names), and each cable's
        `temperature` for the rated rule."""
        if self.rule == "supply":
            return (("air", port_origin(self.subject).owner),)
        return {"volts": (("air", None),), "rated": (("temperature", None),)}.get(self.rule, ())

    def warn_flags(self) -> frozenset:
        """What its warning flags: its subject port, so `allow("driver-current", on=self.board, ...)` (or on= that
        port) in the assembly that holds the board covers that board's outputs only."""
        return frozenset({self.subject}) if self.subject is not None and self.subject is not self.machine else \
            frozenset()


ElectricsOk = ElectricsRule  # the plan's name for the declaration electrics_ok yields


def subject_name(machine, subject) -> str:
    """A subject as its label names it: a port by its owner's path below `machine` (`psu.dc_out`), `machine` itself by
    its short name."""
    if subject is machine or subject is None:
        return short_name(machine)
    if not hasattr(subject, "owner") or getattr(subject, "kind", None) in ("part", "assembly"):  # W4: a part (a stop)
        names, p = [subject.name], subject.owner
        while p is not None and p is not machine:
            names.append(p.name)
            p = p.owner
        return ".".join(reversed(names)) if p is machine else subject.path
    names, p = [], subject.owner
    while p is not None and p is not machine:
        names.append(p.name)
        p = p.owner
    owner = ".".join(reversed(names)) if p is machine and names else subject.owner.path
    return f"{owner}.{subject.name}"


def power_of(port):
    """A port's `Power`: its own, else the one it forwards."""
    return port.power if port.power is not None else port_origin(port).power


def powered_ports(machine) -> tuple:
    """Every port with `power=` below `machine` (any depth, cables left out), once each by the port it forwards, in
    tree order: each part's own ports before its children's, so a `LimitSwitch`'s `contacts` is named there."""
    from aicad.kits.wiring.cables import Cable

    out, seen = [], set()

    def walk(part):
        for child in part.children.values():
            if isinstance(child, Cable):
                continue
            for port in getattr(child, "ports", {}).values():
                if getattr(port, "power", None) is None and getattr(port_origin(port), "power", None) is None:
                    continue
                key = id(port_origin(port))
                if key not in seen:
                    seen.add(key)
                    out.append(port)
            if child.kind == "assembly":
                walk(child)

    walk(machine)
    return tuple(out)


def outside_cables(machine) -> tuple:
    """The cables of `machine`'s model declared outside `machine`'s tree that its circuits reach: from its powered
    ports, through every cable at a port reached, across each pass-through to its feeds, in turn (tree order)."""
    from aicad.kits.wiring.cables import model_cables

    if machine.owner is None:
        return ()
    cables = model_cables(machine)
    reached = {id(port_origin(p)) for p in powered_ports(machine)}
    found: dict = {}
    grew = True
    while grew:
        grew = False
        for c in cables:
            ends = [port_origin(p) for p in c.ends]
            if id(c) not in found and any(id(o) in reached for o in ends):
                found[id(c)] = c
                grew = True
                for o in ends:
                    reached.add(id(o))
                    pw = o.power
                    owner = o.owner
                    for feed in (pw.feeds if pw is not None and pw.role == "into" else ()):
                        out = getattr(owner, "ports", {}).get(feed)
                        if out is not None:
                            reached.add(id(port_origin(out)))
    return tuple(c for c in cables if id(c) in found and not _below(c, machine))


def _cabled(port, cables) -> bool:
    origin = port_origin(port)
    return any(port_origin(p) is origin for c in cables for p in c.ends)


def subjects(machine) -> list:
    """`(rule, subject)` for each rule in `RULES` order: `supply` each source, `volts` and `fed` each load, `wired`
    each switch or sensor output, each other signal output with a cable and each driver output with a cable, `earthed`
    each earth bond and each cabled mains input (where the model has a PE source), `rated` the machine."""
    from aicad.kits.wiring.cables import model_cables

    ports = powered_ports(machine)
    cables = model_cables(machine)
    # W4: `earthed` applies where the model has a PE's origin (an inlet's earth tab): a model whose mains side is not
    # modelled (no inlet) is not held to bonds it never draws
    has_pe = any(power_of(p).role == "earth" and power_of(p).pe == "source" for p in ports)
    out = []
    for rule in RULES:
        if rule == "earthed" and not has_pe:
            continue
        if rule == "rated":
            out.append((rule, machine))
            continue
        for port in ports:
            pw = power_of(port)
            if rule == "supply" and pw.role == "out" and pw.set_by != "motor":
                out.append((rule, port))
            elif rule in ("volts", "fed") and pw.role == "into":
                out.append((rule, port))
            elif rule == "wired" and ((pw.role == "signal_out" and (pw.form in SWITCH_FORMS or _cabled(port, cables)))
                                      or (pw.role == "out" and pw.set_by == "motor" and _cabled(port, cables))):
                out.append((rule, port))
            elif rule == "earthed" and ((pw.role == "earth" and pw.pe == "bond")
                                        or (pw.role == "into" and pw.ac and _cabled(port, cables))):
                out.append((rule, port))
    return out


@declares(many=True)
def electrics_ok(machine, *, ambient=40, margin=None, rated="list") -> tuple:
    """The machine's electrics (see the module): one declaration per rule per subject. `ambient` is the bay's air in
    °C, a plain number (40: an unvented electronics box; the conductors and the supplies' curves are read at it);
    `margin` the headroom each source keeps (None: 0.2, Jameco's; 0.3 Mean Well's 70% load; 0.1 Jameco's lower bound),
    in [0, 0.9); `rated` "list" (the unrated links listed, passing) or "all" (failing while any remains). Yield them
    from the machine's own checks(): `yield from electrics_ok(self)`."""
    source = caller_source()
    if not isinstance(machine, Assembly):
        raise ModelError(f"electrics_ok takes the machine whose electrics it checks, electrics_ok(self) in its "
                         f"checks(), got {value_text(machine)}", code="bad-check-args", source=source)
    if not is_number(ambient):
        raise ModelError(f"electrics_ok ambient is the bay's air in °C, a plain number (ambient=40), got "
                         f"{value_text(ambient)}", code="bad-check-args", source=source)
    if margin is not None and (not is_number(margin) or not 0 <= margin < 0.9):
        raise ModelError(f"electrics_ok margin is the headroom each source keeps, a fraction from 0 up to 0.9 "
                         f"(margin=0.2, Jameco's; margin=0.3, Mean Well's 70% load), or None for 0.2; got "
                         f"{value_text(margin)}", code="bad-check-args", source=source)
    if rated not in ("list", "all"):
        raise ModelError(f"electrics_ok rated is \"list\" (the links nobody rated listed, passing) or \"all\" (failing "
                         f"while any remains), got {value_text(rated)}", code="bad-check-args", source=source)
    if not powered_ports(machine):
        raise ModelError(f"electrics_ok: {machine.path} has no port with power= below it: give its supplies, loads "
                         f"and switches their ports' power (PowerSupply, StepperDriver, LimitSwitch, or "
                         f"self.port(\"dc_in\", ..., power=Power.into(24*V, amps=0.5*A)))", code="bad-check-args",
                         source=source)
    ambient = float(ambient)
    margin = None if margin is None else float(margin)
    reads = outside_cables(machine)
    return tuple(ElectricsRule(machine, rule, subject, ambient, margin, rated, reads, source=source)
                 for rule, subject in subjects(machine))


@declares()
def estop_ok(machine, stop, *, cuts=()) -> ElectricsRule:
    """W4: `stop` (an `EStop` below `machine`) cuts the power of each port in `cuts` (a driver's motor output, a
    spindle's) through electromechanical contacts, and nothing it cuts restarts on its own (see the module). Yield it
    from the machine's checks(): `yield estop_ok(self, self.estop, cuts=[self.drv_x.motor, self.governor.spindle])`."""
    source = caller_source()
    if not isinstance(machine, Assembly):
        raise ModelError(f"estop_ok takes the machine first, estop_ok(self, self.estop, cuts=[...]) in its checks(), "
                         f"got {value_text(machine)}", code="bad-check-args", source=source)
    if not _below(stop, machine) or stop is machine or not any(
            getattr(port_origin(p), "power", None) is not None and port_origin(p).power.role == "into"
            and port_origin(p).power.feeds for p in getattr(stop, "ports", {}).values()):
        raise ModelError(f"estop_ok's stop is the emergency stop below {machine.path} whose NC contact passes power "
                         f"(an EStop: estop_ok(self, self.estop, cuts=[...])), got {value_text(stop)}",
                         code="bad-check-args", source=source)
    cuts = tuple(cuts) if isinstance(cuts, (list, tuple)) else None
    if not cuts or any(getattr(p, "power", None) is None and getattr(port_origin(p), "power", None) is None
                       for p in cuts):
        raise ModelError(f"estop_ok cuts= is the power outputs the stop must cut, a list of ports with power= "
                         f"(cuts=[self.drv_x.motor, self.governor.spindle]), got {value_text(cuts)}",
                         code="bad-check-args", source=source)
    return ElectricsRule(machine, "estop", stop, 40, None, "list", outside_cables(machine), cuts, source=source)


__all__ = ["ElectricsOk", "ElectricsRule", "RULES", "electrics_ok", "estop_ok"]
