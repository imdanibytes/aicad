"""`electrics_ok`'s rules measured (W3 spec §5, plan Decision 29): thin, since the circuit walk is pure
(`aicad.parts.circuits`, walked once per run by `kernel.measure.circuits_for`) and so are the links
(`aicad.parts.links`, read as `cables_ok`'s `current` rule reads them). Each rule returns `(status, message, code,
inputs)`: the code a failure's or a passing rule's warning (`limit-no`, `driver-current`), the inputs each figure
with its source; every message names its fix."""
from aicad.checks import FAIL, PASS, Input
from aicad.core.part import port_origin
from aicad.errors import AicadError
from aicad.kernel.units import rel
from aicad.parts.electrics import (
    GRBL_WIRING,
    MARGIN,
    THRESHOLD,
    margin_text,
    power_of,
    powered_ports,
    subject_name,
)

EPS = 1e-9
RAILS = (5, 12, 24, 48)  # the common DC rails a feed is named from


def _root(part):
    while part.owner is not None:
        part = part.owner
    return part


def _walk(decl):
    from aicad.kernel.measure import circuits_for

    return circuits_for(_root(decl.machine))


class _Names:
    """Ports as a record names them: a powered port below the machine by its forwarded name (`s0.contacts`, not
    `s0.case.contacts`), any other by its owner's path below the checking node."""

    def __init__(self, node, machine):
        self.node = node
        self.own = {id(port_origin(p)): subject_name(machine, p) for p in powered_ports(machine)}

    def __call__(self, port) -> str:
        return self.own.get(id(port_origin(port))) or f"{rel(self.node, port.owner)}.{port.name}"


def _src(source) -> str:
    """A `Source` as an input's source text: its title and URL."""
    if source is None:
        return ""
    if isinstance(source, str):
        return source
    return f"{source.title} ({source.url})" if getattr(source, "url", "") else source.title


def _at(walk, port) -> tuple:
    """`(cables at port, its circuit or None, the refusal or None)`."""
    origin = port_origin(port)
    cables = [c for c in walk.cables if any(port_origin(p) is origin for p in c.ends)]
    refused = next((r for r in (walk.refused(c) for c in cables) if r is not None), None)
    circuit = next((k for k in (walk.of(c) for c in cables) if k is not None), None)
    return cables, circuit, refused


def _load(circuit, port):
    origin = port_origin(port)
    return next((ld for ld in circuit.loads if port_origin(ld.port) is origin), None)


def _supply_spec(port):
    """The `SupplySpec` behind a source port (its owner's `spec` when it has a derating), or None."""
    spec = getattr(port_origin(port).owner, "spec", None)
    return spec if callable(getattr(spec, "derate", None)) else None


def _volts_text(q) -> str:
    return f"{q.value:g}V"


def _window_text(window) -> str:
    lo, hi = window
    return _volts_text(lo) if abs(lo.value - hi.value) < EPS else f"{lo.value:g} to {hi.value:g}V"


# --- supply -----------------------------------------------------------------------------------------------------------

def _bigger_supply(volts, used, ambient, margin) -> str:
    """The catalogue supply at `volts` that carries `used` amps at `ambient` within `margin` (the least watts), or a
    second supply."""
    from aicad.parts.elec_data import SUPPLIES

    found = []
    if volts is not None:
        for s in SUPPLIES.values():
            if abs(s.volts - volts) > EPS:
                continue
            frac, _ = s.derate(ambient)
            if frac is not None and s.amps * frac * (1 - margin) >= used - EPS:
                found.append((s.watts, s.name, s, frac))
    if found:
        _, _, s, frac = min(found)
        return (f"the catalogue's {s.name} carries it ({s.amps:g}A, {s.amps * frac * (1 - margin):.3g}A within the "
                f"margin at {ambient:g}°C), or a second supply sharing its loads")
    return "a second supply sharing its loads, or a source rated for it"


def _supply(node, decl):
    port, names, walk = decl.subject, _Names(node, decl.machine), _walk(decl)
    pw, name = power_of(port), names(port)
    _, _, refused = _at(walk, port)
    draw = walk.draw(port)
    if refused is not None or draw is None:
        return FAIL, f"{name}: on a circuit aicad can't walk: {refused}", None, ()
    margin = MARGIN if decl.margin is None else decl.margin
    m_text, m_src = margin_text(decl.margin)
    spec = _supply_spec(port)
    if spec is not None:
        frac, basis = spec.derate(decl.ambient)
        d_src = _src(spec.source_of("curve")) if spec.curve is not None else f"{spec.name}: no curve read"
    else:
        frac, basis, d_src = 1.0, "derating not read: rated at 25°C", "no supply row: the port's own figure"
    rating = pw.amps.value
    used = draw.amps.value
    known = [ld for ld in draw.loads if ld.amps is not None]
    unknown = [ld for ld in draw.loads if ld.amps is None]
    inputs = [Input("draw", draw.amps, "derived", "the circuit walk: " + ("; ".join(ld.rule for ld in known)
                                                                         or "no load")),
              Input("rating", pw.amps, "datasheet" if spec is not None else "declared", pw.source or ""),
              Input("derating", basis if frac is None else f"{frac:.3g} ({basis})",
                    "datasheet" if spec is not None and spec.curve is not None else "typical", d_src),
              Input("margin", m_text, "typical", _src(m_src)),
              Input("ambient", f"{decl.ambient:g}°C", "declared", "electrics_ok(ambient=)")]
    if frac is None:
        return FAIL, (f"{name} is not rated at {decl.ambient:g}°C: {basis} ({d_src}): a cooler bay (ambient=), or a "
                      f"supply rated there"), None, inputs
    avail = rating * frac
    allowed = avail * (1 - margin)
    derated = "" if abs(frac - 1.0) < EPS else f", derated to {avail:.3g}A at {decl.ambient:g}°C"
    pct = used / avail if avail > 0 else float("inf")
    head = f"{name} gives {used:.3g}A of its {rating:g}A{derated} ({pct:.0%}; {basis})"
    loads = "; ".join(ld.rule for ld in known) or "no load"
    left = "" if not unknown else (f"; not counted ({len(unknown)}, no figure): "
                                   + "; ".join(ld.rule for ld in unknown))
    if used > allowed + EPS:
        volts = pw.volts.value if pw.volts is not None and not isinstance(pw.volts, tuple) else None
        fix = _bigger_supply(volts, used, decl.ambient, margin)
        return FAIL, (f"{head}: over {1 - margin:.0%} of it ({allowed:.3g}A) at a margin of {m_text}: {fix}; its "
                      f"loads: {loads}{left}"), None, inputs
    return PASS, f"{head}, within {1 - margin:.0%} at a margin of {m_text}: {loads}{left}", None, inputs


# --- volts ------------------------------------------------------------------------------------------------------------

def _supply_in(window, draw, over: bool, volts) -> str:
    """A catalogue supply in `window` (its top rail first, the least watts that carries `draw` at the default
    margin), and the converter of your own."""
    from aicad.parts.elec_data import SUPPLIES

    lo, hi = window[0].value, window[1].value
    rails = sorted({s.volts for s in SUPPLIES.values() if lo - EPS <= s.volts <= hi + EPS}, reverse=True)
    conv = f"a {'buck' if over else 'boost'} converter of your own from {volts:g}V"
    if not rails:
        return conv
    rows = sorted((s for s in SUPPLIES.values() if abs(s.volts - rails[0]) < EPS), key=lambda s: (s.watts, s.name))
    fit = [s for s in rows if draw is None or s.amps * (1 - MARGIN) >= draw - EPS] or rows
    return f"a {rails[0]:g}V supply ({fit[0].name}) or {conv}"


def _volts(node, decl):
    port, names, walk = decl.subject, _Names(node, decl.machine), _walk(decl)
    pw, name = power_of(port), names(port)
    window = pw.window
    inputs = [Input("window", "its source's" if window is None else _window_text(window), "datasheet",
                    pw.source or "")]
    if pw.ac:
        return PASS, (f"{name}: not checked: mains (its window {_window_text(window)}; mains wiring is out of "
                      f"aicad's scope)"), None, inputs
    _, circuit, refused = _at(walk, port)
    if refused is not None or circuit is None or circuit.kind != "power":
        return PASS, f"{name}: not checked: no source reaches it (the fed rule names why)", None, inputs
    src, volts = names(circuit.source), circuit.volts
    inputs.append(Input("volts", "set by its load" if volts is None else volts, "datasheet",
                        power_of(circuit.source).source or ""))
    if window is None:
        at = "" if volts is None else f" ({_volts_text(volts)})"
        return PASS, f"{name} takes its source's volts: {src}{at}", None, inputs
    if volts is None:
        return PASS, (f"{name}: not checked: {src} sets no rail volts (a driver's motor output); its window "
                      f"{_window_text(window)}"), None, inputs
    lo, hi = window
    if lo.value - EPS <= volts.value <= hi.value + EPS:
        return PASS, f"{name} takes {_window_text(window)}, and {src} gives {_volts_text(volts)}", None, inputs
    load = _load(circuit, port)
    draw = None if load is None or load.amps is None else load.amps.value
    fix = _supply_in(window, draw, volts.value > hi.value, volts.value)
    return FAIL, (f"{name} takes {_window_text(window)} ({pw.source or 'its power='}), and {src} gives "
                  f"{_volts_text(volts)}: feed it from {fix}"), None, inputs


# --- fed --------------------------------------------------------------------------------------------------------------

_KINDS = {"into": "a load", "signal_in": "a signal input", "signal_out": "a signal output", "out": "a source"}


def _reached(walk, port, names) -> list:
    """The other ports `port`'s cables reach, through every port in turn, each with what it is."""
    origin = port_origin(port)
    seen, todo, out = {id(origin)}, [origin], []
    while todo:
        here = todo.pop()
        for c in walk.cables:
            ends = [port_origin(p) for p in c.ends]
            if any(o is here for o in ends):
                for o in ends:
                    if id(o) not in seen:
                        seen.add(id(o))
                        todo.append(o)
                        pw = o.power
                        out.append(f"{names(o)} ({_KINDS.get(pw.role, 'no power=') if pw is not None else 'no power='})")
    return out


def _fed(node, decl):
    port, names, walk = decl.subject, _Names(node, decl.machine), _walk(decl)
    pw, name = power_of(port), names(port)
    inputs = [Input("load", pw.window and _window_text(pw.window) or "its source's volts", "datasheet",
                    pw.source or "")]
    if pw.ac:
        return PASS, f"{name}: not checked: mains (mains wiring is out of aicad's scope)", None, inputs
    fix = ("a Cable from a source's Power.out port to it (a PowerSupply's dc_out, a StepperDriver's motor, a "
           "SpeedController's spindle)")
    cables, circuit, refused = _at(walk, port)
    if not cables:
        return FAIL, f"{name} is not fed: no cable reaches it: {fix}", None, inputs
    if refused is not None:
        return FAIL, f"{name} is not fed: its circuit can't be walked: {refused}", None, inputs
    if circuit is None:
        reached = _reached(walk, port, names)
        return FAIL, (f"{name} is not fed: its cables ({', '.join(rel(node, c) for c in cables)}) reach no source, "
                      f"only {', '.join(reached) or 'each other'}: {fix}"), None, inputs
    src = names(circuit.source)
    if circuit.kind != "power":
        return FAIL, (f"{name} is not fed: it is on the signal circuit from {src} (a signal output), which carries "
                      f"no power: {fix}"), None, inputs
    load = _load(circuit, port)
    at = "" if circuit.volts is None else f" at {_volts_text(circuit.volts)}"
    inputs.append(Input("source", src, "declared", power_of(circuit.source).source or ""))
    if load is None or load.amps is None:
        why = load.rule if load is not None else "its draw is not found"
        return PASS, f"{name} is fed from {src}{at}; its draw is not found: {why} (the supply rule leaves it out)", \
            None, inputs
    inputs.append(Input("draw", load.amps, "derived", load.rule))
    return PASS, f"{name} is fed from {src}{at}: {load.rule}", None, inputs


# --- wired ------------------------------------------------------------------------------------------------------------

def _wiring(port) -> str | None:
    """`"nc"` or `"no"`: the wiring of the `LimitSwitch` a contacts port belongs to (its owners, up), else None."""
    for start in (port.owner, port_origin(port).owner):
        p = start
        while p is not None:
            w = p.__dict__.get("wiring", getattr(type(p), "wiring", None))
            if w in ("nc", "no"):
                return w
            p = p.owner
    return None


def _rails(lo: float, hi: float) -> str:
    rails = [v for v in RAILS if lo - EPS <= v <= hi + EPS]
    if not rails:
        return f"{lo:g} to {hi:g}V"
    return (", ".join(f"{v:g}" for v in rails[:-1]) + " or " if len(rails) > 1 else "") + f"{rails[-1]:g}V"


def _driver(node, decl, names, walk):
    port = decl.subject
    pw, name = power_of(port), names(port)
    _, _, refused = _at(walk, port)
    draw = walk.draw(port)
    if refused is not None or draw is None:
        return FAIL, f"{name}: its circuit can't be walked: {refused}", None, ()
    top, used = pw.amps.value, draw.amps.value
    loads = "; ".join(ld.rule for ld in draw.loads if ld.amps is not None) or "no load"
    unknown = [ld.rule for ld in draw.loads if ld.amps is None]
    left = "" if not unknown else "; not counted: " + "; ".join(unknown)
    inputs = [Input("range", pw.amps, "datasheet", pw.source or ""),
              Input("motor", draw.amps, "derived", "the circuit walk: " + loads)]
    if used > top + EPS:
        from aicad.parts.elec_data import DRIVERS

        rated = sorted((d for d in DRIVERS.values() if d.amps[1] >= used - EPS), key=lambda d: (d.amps[1], d.name))
        other = f"a driver rated for it ({rated[0].name}, to {rated[0].amps[1]:g}A)" if rated else \
            "a driver rated for it"
        return PASS, (f"{name} sets at most {top:g}A ({pw.source or 'its power='}), and its motor asks {used:g}A "
                      f"({loads}): the driver runs it at {top:g}A, under its rating, at less torque (read drives at "
                      f"that current); {other}, or allow('driver-current', reason=...){left}"), "driver-current", \
            inputs
    return PASS, f"{name} sets {used:g}A of its {top:g}A: {loads}{left}", None, inputs


def _wired(node, decl):
    port, names, walk = decl.subject, _Names(node, decl.machine), _walk(decl)
    pw, name = power_of(port), names(port)
    if pw.role == "out":
        return _driver(node, decl, names, walk)
    inputs = [Input("output", pw.form, "datasheet", pw.source or "")]
    wiring = _wiring(port)
    if wiring is not None:
        inputs.append(Input("wiring", wiring.upper(), "declared", _src(GRBL_WIRING)))
    cables, circuit, refused = _at(walk, port)
    to = "a Cable from it to an input (a board's limit input: Power.signal(\"in\"))"
    if not cables:
        return FAIL, f"{name} is not wired: no cable reaches it: {to}", None, inputs
    if refused is not None or circuit is None:
        return FAIL, f"{name}: its circuit can't be walked: {refused}", None, inputs
    ins = [ld for ld in circuit.loads if power_of(ld.port).role == "signal_in"]
    powered = [ld for ld in circuit.loads if power_of(ld.port).role == "into"]
    if not ins:
        reached = _reached(walk, port, names)
        return FAIL, (f"{name} is not wired: its cables reach no input (only {', '.join(reached) or 'each other'}): "
                      f"{to}"), None, inputs
    problems, lines = [], []
    for ld in ins:
        q, qp = ld.port, power_of(ld.port)
        qn = names(q)
        level = "" if qp.volts is None else f", pulled up to {_volts_text(qp.volts)}"
        lines.append(f"to {qn} (a {qp.form} input{level})")
        inputs.append(Input(f"input {qn}", f"{qp.form}{level}", "datasheet", qp.source or ""))
        if isinstance(pw.supply, tuple):
            lo, hi = pw.supply[0].value, pw.supply[1].value
            feed = qp.supply
            if feed is None:
                lines.append(f"{qn}'s feed is not given: the sensor's {lo:g} to {hi:g}V not checked")
            else:
                f_lo, f_hi = (feed[0].value, feed[1].value) if isinstance(feed, tuple) else (feed.value, feed.value)
                f_text = _volts_text(feed) if not isinstance(feed, tuple) else _window_text(feed)
                if f_lo < lo - EPS or f_hi > hi + EPS:
                    problems.append(f"{name} needs a {lo:g} to {hi:g}V supply ({pw.source or 'its power='}), and "
                                    f"{qn}'s header feeds {f_text}: give it a {_rails(lo, hi)} feed of its own, its "
                                    f"output on {qn}, or an input whose header feeds that")
        if pw.residual is not None:
            if qp.volts is None:
                lines.append(f"its {pw.residual.value:g}V residual not checked: {qn} gives no pull-up level")
            else:
                th = qp.volts.value / 2
                inputs.append(Input("threshold", f"{th:.3g}V", "typical", f"{THRESHOLD.title}: {THRESHOLD.note}"))
                if pw.residual.value >= th - EPS:
                    problems.append(f"{name}'s on-state output keeps a {pw.residual.value:g}V residual "
                                    f"({pw.source or 'its power='}), over {qn}'s logic-low threshold, taken as half its "
                                    f"{_volts_text(qp.volts)} pull-up ({th:.3g}V, assumed): the input never reads it "
                                    f"as on; a 3-wire (NPN or PNP) sensor, or an input pulled up higher")
        if len(circuit.sources) > 1 and not qp.shared:
            both = " and ".join(names(s) for s in circuit.sources)
            problems.append(f"{qn} takes {len(circuit.sources)} signals ({both}) and is not shared=True: give each "
                            f"its own input, or, where the board allows it (two NC switches in series on one pin), "
                            f"its input Power.signal(\"in\", ..., shared=True)")
        if pw.form == "pwm" and qp.form == "analog":
            problems.append(f"{name} is a PWM output and {qn} an analog input"
                            f"{'' if qp.volts is None else ' (0 to ' + _volts_text(qp.volts) + ')'}: a PWM to analog "
                            f"converter between them (a part of your own, its ports' power=)")
    for ld in powered:
        problems.append(f"{name} reaches {names(ld.port)}, a power input: a signal output drives a signal input only")
    if problems:
        return FAIL, "; ".join(problems), None, inputs
    text = f"{name} wired " + "; ".join(lines)
    if wiring == "no":
        return PASS, (f"{text}: normally open (LimitSwitch(wiring=\"no\")): grbl's wiring wiki: \"Use NC switches\" "
                      f"(a broken NC wire reads as a trip; a failed NO switch lets the machine crash): wire its NC "
                      f"contact (wiring=\"nc\"; a sensor with an NC output), or allow('limit-no', reason=...)"), \
            "limit-no", inputs
    return PASS, text, None, inputs


# --- rated ------------------------------------------------------------------------------------------------------------

def _end_of(cable, label_prefix: str):
    """`(port, its terminal)` of the end whose socket a link names (`"<socket> at <port>"`)."""
    from aicad.parts.cables import is_socket

    for i, p in enumerate(cable.ends):
        if is_socket(p) and label_prefix.startswith(f"{p.hardware.name} at "):
            return p, cable.terminal_choice(i)[0]
    return None, None


def _link_gap(lk, cable, amps, ambient, grouped) -> tuple | None:
    """`(why, fix)` for a link on a power circuit nobody rated, or None where it is rated."""
    from aicad.parts.ampacity import rated_amps
    from aicad.parts.cable_data import TERMINALS
    from aicad.parts.links import _wire_text, cable_for, socket_for, terminal_for

    spec = cable.spec
    mm2 = None if spec.mm2 is None else spec.mm2.value
    if not lk.counted or lk.kind not in ("conductor", "terminal", "socket"):
        return None
    if lk.kind == "conductor":
        if lk.rating is None:
            found = cable_for(spec, amps or 0.0, ambient=ambient, grouped=grouped, needs=2)
            fix = (f"{found[0].name} ({found[1]:.3g}A at {ambient:g}°C)" if found else
                   "a cable with a maker's table (CableSpec(..., amps=, amps_source=))")
            return f"conductor {spec.name}: {lk.basis}", fix
        r = rated_amps(spec, ambient=ambient, grouped=grouped)
        if r is not None and r.source.kind == "typical":
            fix = ("its gauge read from the maker (CableSpec(..., amps=, amps_source=)), or a junction by the motor and "
                   "a rated cable on from there" if spec.stock is not None else
                   "the maker's table (CableSpec(..., amps=, amps_source=))")
            return f"conductor {spec.name}: rated {lk.rating:.3g}A on an assumed basis ({r.source.title})", fix
        return None
    if lk.kind == "terminal":
        b = lk.basis
        if b.startswith("its own lead"):
            return None
        rated = lk.rating is not None or "passes to its socket (" in b
        unread = "wire range is unpublished" in b
        if rated and not unread:
            return None
        term = TERMINALS.get(lk.name)
        if term is None:  # no terminal at that end: the link's name is the port
            return f"terminal at {lk.name}: {b}", "a terminal at that end (Cable(terminals=(...)))"
        if term.form in ("ferrule", "ring") and not rated:
            return (f"terminal {lk.name}: {b}", "a Socket rated for it on the port (its hardware=), or the port's "
                    "Power.out(..., amps=) where the maker rates the port")
        fix = terminal_for(term, mm2, amps, spec.cores)
        use = (f"crimp {fix.name} ({fix.rating:g}A, {_wire_text(fix.wire)})" if fix is not None and fix.rating
               else f"crimp {fix.name} ({_wire_text(fix.wire)})" if fix is not None else
               "a terminal with a published rating and wire range (Terminal(..., rating=, wire=))")
        why = b if not rated else f"rated {lk.rating:g}A; its wire range is unpublished: its fit to the core not read"
        return f"terminal {lk.name}: {why}", use
    if lk.rating is None:  # a socket
        sock_port, term = _end_of(cable, lk.name)
        sock = None if sock_port is None else sock_port.hardware
        fix = None if sock is None else socket_for(sock, term, mm2, amps, None)
        use = (f"{fix.name} ({fix.rating:g}A)" if fix is not None else
               "a socket rated for it (Socket(..., rating=)), or the port's Power.out(..., amps=) where the maker "
               "rates the port")
        return f"socket {lk.name}: {lk.basis}", use
    return None


def unrated(node, machine, ambient: float = 40) -> tuple:
    """`(links, supplies, cables)`: each link on a power circuit below `machine` nobody rated and each supply whose
    derating curve was not read, as `(what, its fix)`, and how many power-circuit cables were read; `node` the checking
    node the names are below. `rated` reads it; the fab pack's `GAPS.md` may too (Decision 31)."""
    from aicad.kernel.cable_checks import _grouping, cable_current
    from aicad.kernel.measure import circuits_for
    from aicad.parts.cable_checks import cables_below
    from aicad.parts.links import links

    walk, names = circuits_for(_root(machine)), _Names(node, machine)
    items, refusals, n_power = [], [], 0
    for cable in cables_below(machine):
        refused = walk.refused(cable)
        if refused is not None:
            if refused not in refusals:
                refusals.append(refused)
                items.append((f"{rel(node, cable)}: not walked", refused))
            continue
        circuit = walk.of(cable)
        if circuit is None or circuit.kind != "power":
            continue
        n_power += 1
        try:
            amps, _ = cable_current(node, cable)
        except AicadError:
            amps = None
        grouped, riding, unknown = _grouping(node, cable)
        found = links(cable, circuit, amps=amps, ambient=ambient, grouped=grouped, riding=riding, unknown=unknown,
                      label=lambda p: f"{rel(node, p.owner)}.{p.name}")
        for lk in found:
            gap = _link_gap(lk, cable, amps, ambient, grouped)
            if gap is not None:
                items.append((f"{rel(node, cable)}: {gap[0]}", gap[1]))
    supplies = []
    for port in powered_ports(machine):
        pw = power_of(port)
        spec = _supply_spec(port)
        if pw.role == "out" and pw.set_by != "motor" and spec is not None and getattr(spec, "curve", 0) is None:
            supplies.append((f"{names(port)}: {spec.name}'s derating curve not read (rated at 25°C)",
                             "SupplySpec(..., curve=((50, 1.0), (70, 0.6))) read from its datasheet's derating "
                             "curve"))
    return items, supplies, n_power


def unread_fits(node, machine, ambient: float = 40) -> list:
    """`(what, its fix)` for each link of a cable below `machine` whose fit nobody read (a terminal with no wire range,
    a core with no published section, a junction's mate), on a power or a signal circuit, but those `unrated` already
    names (W3 Task 9: the fab pack's `GAPS.md`, one line each; `node` the checking node the names are below)."""
    from aicad.kernel.cable_checks import _grouping, cable_current
    from aicad.kernel.measure import circuits_for
    from aicad.parts.cable_checks import cables_below
    from aicad.parts.links import links

    walk, items, seen = circuits_for(_root(machine)), [], set()
    for cable in cables_below(machine):
        circuit = walk.of(cable)
        if walk.refused(cable) is not None or circuit is None:
            continue
        try:
            amps, _ = cable_current(node, cable)
        except AicadError:
            amps = None
        grouped, riding, unknown = _grouping(node, cable)
        found = links(cable, circuit, amps=amps, ambient=ambient, grouped=grouped, riding=riding, unknown=unknown,
                      label=lambda p: f"{rel(node, p.owner)}.{p.name}")
        for lk in found:
            if lk.fits is not None or "fit not read" not in lk.basis:
                continue
            if circuit.kind == "power" and _link_gap(lk, cable, amps, ambient, grouped) is not None:
                continue
            fix = ("the core's section from the maker (CableSpec(..., mm2=))" if "section is unpublished" in lk.basis
                   else "the terminal's wire range from the maker (Terminal(..., wire=(low, high)))")
            what = f"{rel(node, cable)}: {lk.kind} {lk.name}: {lk.basis}"
            if what not in seen:
                seen.add(what)
                items.append((what, fix))
    return items


def _rated(node, decl):
    items, supplies, n_power = unrated(node, decl.machine, decl.ambient)
    inputs = [Input(f"link {i + 1}", why, "derived", fix) for i, (why, fix) in enumerate(items)]
    inputs += [Input(f"supply {i + 1}", why, "derived", fix) for i, (why, fix) in enumerate(supplies)]
    every = items + supplies
    if not every:
        return PASS, (f"every link on its {n_power} power circuit cable{'' if n_power == 1 else 's'} is rated, and "
                      f"every supply's derating read"), None, inputs
    listed = "; ".join(f"{why}: {fix}" for why, fix in every)
    n = len(every)
    if decl.rated == "all":
        return FAIL, f"rated=\"all\": {n} link{'' if n == 1 else 's'} not rated: {listed}", None, inputs
    return PASS, (f"{n} link{'' if n == 1 else 's'} not rated (listed; rated=\"all\" fails while any remains): "
                  f"{listed}"), None, inputs


RULE_MEASURES = {"supply": _supply, "volts": _volts, "fed": _fed, "wired": _wired, "rated": _rated}


def measure_rule(node, decl) -> tuple:
    """`(status, message, code, inputs)` of `decl` (an `ElectricsRule`)."""
    return RULE_MEASURES[decl.rule](node, decl)


def measure_electrics(node, decl, declared=None):
    """`decl` (an `ElectricsRule`) as a `CheckResult`: a failure carries no code; a passing rule its warning."""
    from aicad.kernel.measure import _result

    status, message, code, inputs = measure_rule(node, decl)
    return _result(node, decl, status, message, code=code if status == FAIL else None,
                   warns=None if status == FAIL else code, inputs=inputs)
