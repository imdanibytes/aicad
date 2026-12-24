"""`electrics_ok`'s rules measured (W3 spec §5, plan Decision 29): thin, since the circuit walk is pure
(`aicad.kits.wiring.circuits`, walked once per run by `electrics.circuits.circuits_for`) and so are the links
(`aicad.kits.wiring.links`, read as `cables_ok`'s `current` rule reads them). Each rule returns `(status, message, code,
inputs)`: the code a failure's or a passing rule's warning (`limit-no`, `driver-current`), the inputs each figure
with its source; every message names its fix."""
from aicad.analysis.kernel.backbone_reader import air_reading, cable_temperature
from aicad.checks import FAIL, PASS, Input
from aicad.core.part import port_origin
from aicad.core.pins import pins_of, takes
from aicad.core.units import Quantity
from aicad.errors import AicadError
from aicad.kernel.units import rel
from aicad.kits.wiring.electrics_checks import (
    GRBL_WIRING,
    MARGIN,
    THRESHOLD,
    margin_text,
    power_of,
    powered_ports,
    subject_name,
)
from aicad.core.graph import is_below as _below_part
from aicad.core.graph import root_of as _root
from aicad.core.part_fields import optional

EPS = 1e-9
RAILS = (5, 12, 24, 48)  # the common DC rails a feed is named from
CONTACT_AMBIENT = 40.0  # W4: IEC 60947-1's surrounding air for a switch's or contactor's rated current, °C


def _walk(decl):
    from aicad.kits.wiring.circuits import circuits_for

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


def _misfed(circuit, names) -> list:
    """What a supply `circuit` does to each signal input wired straight onto it: mains, or a rail over what the input
    publishes that it takes (its header's feed, its pull-up level, a pin's level), destroys it (`wiring_ok`'s `levels`
    rule holds the same by the pin)."""
    if circuit is None or circuit.kind != "power":
        return []
    source, volts, out = names(circuit.source), circuit.volts, []
    for ld in circuit.loads:
        pw = power_of(ld.port)
        if pw.role != "signal_in":
            continue
        given = "no rail volts" if volts is None else _volts_text(volts)
        if circuit.ac:
            why, unless = f"mains ({given})", ""
        elif volts is not None and (any(takes(p, volts) for p in pins_of(ld.port) if p.role in ("in", "in+"))
                                    or _supplied(pw, volts)):
            continue
        else:
            why = f"its {given}, which the input's published levels don't take"
            unless = ", or, where its sheet lets it take the rail, give its pin's level (Pin(..., level=))"
        out.append(f"{source} is wired straight into {names(ld.port)}, a signal input: {why}: land it on its signal's "
                   f"output{unless}")
    return out


def _supplied(pw, volts) -> bool:
    """Whether `volts` is within a signal input's own feed (`supply=`), or at most its pull-up level (`volts=`)."""
    low, high = pw.supply if isinstance(pw.supply, tuple) else (pw.supply, pw.supply)
    return (low is not None and low.value - EPS <= volts.value <= high.value + EPS) or (
        pw.volts is not None and volts.value <= pw.window[1].value + EPS)


def _volts_text(q) -> str:
    return f"{q.value:g}V"


def _window_text(window) -> str:
    lo, hi = window
    return _volts_text(lo) if abs(lo.value - hi.value) < EPS else f"{lo.value:g} to {hi.value:g}V"


# --- supply -----------------------------------------------------------------------------------------------------------

def _bigger_supply(volts, used, ambient, margin) -> str:
    """The catalogue supply at `volts` that carries `used` amps at `ambient` within `margin` (the least watts), or a
    second supply."""
    from aicad.library.catalogue_search import rows

    SUPPLIES = rows("power_supply")  # the catalogue's supplies (the devices kit's)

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
    _, circuit, refused = _at(walk, port)
    draw = walk.draw(port)
    if refused is not None or draw is None:
        return FAIL, f"{name}: on a circuit aicad can't walk: {refused}", None, ()
    misfed = _misfed(circuit, names)
    margin = MARGIN if decl.margin is None else decl.margin
    m_text, m_src = margin_text(decl.margin)
    if pw.margin is not None and pw.margin > margin + EPS:  # W4: a source's own, a fuse's 25%, where it is more
        margin, m_text, m_src = pw.margin, f"{pw.margin:.0%} (its own Power.out(margin=): {pw.source or 'given'})", \
            pw.source
    spec = _supply_spec(port)
    air, solved = air_reading(port_origin(port).owner, decl.ambient)
    if spec is not None:
        frac, basis = spec.derate(air)
        d_src = _src(spec.source_of("curve")) if spec.curve is not None else f"{spec.name}: no curve read"
    elif pw.passes is not None:  # W4: a contact's rating, IEC 60947-1's at up to 40°C around the device
        frac = 1.0 if air <= CONTACT_AMBIENT + EPS else None
        basis = (f"a contact's rating, its maker's at up to {CONTACT_AMBIENT:g}°C around it (IEC 60947-1's rated "
                 f"conditions)" if frac is not None else
                 f"a contact's rating holds up to {CONTACT_AMBIENT:g}°C around it (IEC 60947-1), not "
                 f"{air:g}°C")
        d_src = "IEC 60947-1, 7.1.1: surrounding air up to +40°C"
    else:  # no supply row: nobody published an ambient this rating holds at, so claim none
        frac, basis = 1.0, "derating not read (no supply row): its rating taken at any ambient"
        d_src = "no supply row: the port's own figure (the rated rule lists it)"
    volts = None if circuit is None else circuit.volts
    rated = pw.amps_at(volts)
    rating, used = rated.value, draw.amps.value
    known = [ld for ld in draw.loads if ld.amps is not None]
    unknown = [ld for ld in draw.loads if ld.amps is None]
    inputs = [Input("draw", draw.amps, "derived", "the circuit walk: " + ("; ".join(ld.rule for ld in known)
                                                                         or "no load")),
              Input("rating", rated, "datasheet" if spec is not None else "declared", pw.source or ""),
              Input("derating", basis if frac is None else f"{frac:.3g} ({basis})",
                    "datasheet" if spec is not None and spec.curve is not None else "typical", d_src),
              # the margin and the ambient as the numbers the verdict used,
              # so a reader (the power table) never parses them back from text; the margin's words in its source
              Input("margin", float(margin), "typical" if m_src is not None else "declared",
                    f"{m_text}: {_src(m_src) or 'electrics_ok(margin=)'}"),
              Input("ambient", air, "declared" if solved is None else "derived",
                    "electrics_ok(ambient=), in °C" if solved is None else f"the air round it, °C: {solved}")]
    if misfed:
        return FAIL, "; ".join(misfed), None, inputs
    if rating <= 0:
        return FAIL, (f"{name} is on a {_volts_text(volts)} circuit, over the {_volts_text(pw.ratings[-1][1])} its "
                      f"contact is rated for ({pw.source or 'its ratings='}): a part rated at {_volts_text(volts)} or "
                      f"more"), None, inputs
    if frac is None:
        return FAIL, (f"{name} is not rated at {air:g}°C: {basis} ({d_src}): a cooler bay ("
                      f"{'ambient=' if solved is None else 'the air round it ' + solved}), or a "
                      f"supply rated there"), None, inputs
    avail = rating * frac
    allowed = avail * (1 - margin)
    derated = "" if abs(frac - 1.0) < EPS else f", derated to {avail:.3g}A at {air:g}°C"
    pct = used / avail if avail > 0 else float("inf")
    basis = basis if solved is None else f"{basis}; the air round it {solved}"
    head = f"{name} gives {used:.3g}A of its {rating:g}A{derated} ({pct:.0%}; {basis})"
    loads = "; ".join(ld.rule for ld in known) or "no load"
    left = "" if not unknown else (f"; not counted ({len(unknown)}, no figure): "
                                   + "; ".join(ld.rule for ld in unknown))
    # a load's short-term draw (a servo's stall) is reported beside the verdict, never counted in it
    peaks = [ld for ld in known if ld.peak is not None]
    if peaks:
        said = "; ".join(f"{names(ld.port)} {ld.peak.value:.3g}A over its {ld.amps.value:.3g}A"
                         + (f", over the {avail:.3g}A available" if ld.peak.value > avail + EPS else "")
                         for ld in peaks)
        left += f"; peaks not counted (Power.into(peak=): a stall or a start, short-term): {said}"
        inputs.append(Input("peaks", said, "derived", "the loads' Power.into(peak=)"))
    if used > allowed + EPS:
        volts = pw.volts.value if pw.volts is not None and not isinstance(pw.volts, tuple) else None
        fix = _bigger_supply(volts, used, air, margin)
        return FAIL, (f"{head}: over {1 - margin:.0%} of it ({allowed:.3g}A) at a margin of {m_text}: {fix}; its "
                      f"loads: {loads}{left}"), None, inputs
    return PASS, f"{head}, within {1 - margin:.0%} at a margin of {m_text}: {loads}{left}", None, inputs


# --- volts ------------------------------------------------------------------------------------------------------------

def _supply_in(window, draw, over: bool, volts, ambient: float, margin: float) -> str:
    """A catalogue supply in `window` (its top rail first, the least watts that carries `draw` at `ambient`, derated
    by its own curve, within `margin`: the declaration's, so the supply named here is one the `supply` rule passes),
    and the converter of your own."""
    from aicad.library.catalogue_search import rows

    SUPPLIES = rows("power_supply")  # the catalogue's supplies (the devices kit's)

    lo, hi = window[0].value, window[1].value
    rails = sorted({s.volts for s in SUPPLIES.values() if lo - EPS <= s.volts <= hi + EPS}, reverse=True)
    conv = f"a {'buck' if over else 'boost'} converter of your own from {volts:g}V"
    if not rails:
        return conv

    def carries(s) -> bool:
        frac, _ = s.derate(ambient)
        return frac is not None and (draw is None or s.amps * frac * (1 - margin) >= draw - EPS)

    for rail in rails:  # the top rail first; a lower one only where no row at the top carries it
        rows = sorted((s for s in SUPPLIES.values() if abs(s.volts - rail) < EPS), key=lambda s: (s.watts, s.name))
        fit = [s for s in rows if carries(s)]
        if fit:
            return f"a {rail:g}V supply ({fit[0].name}) or {conv}"
    # never a row the supply rule would fail (the Task 10 review's Minor 3)
    what = "its draw" if draw is None else f"{draw:.3g}A"
    return (f"a {rails[0]:g}V supply and a second sharing its loads (no catalogue supply in the window carries {what} "
            f"at {ambient:g}°C within the margin), or {conv}")


def _volts(node, decl):
    port, names, walk = decl.subject, _Names(node, decl.machine), _walk(decl)
    pw, name = power_of(port), names(port)
    window = pw.window
    inputs = [Input("window", "its source's" if window is None else _window_text(window), "datasheet",
                    pw.source or "")]
    cables, circuit, refused = _at(walk, port)
    if pw.ac and not cables:  # W4: a mains input with no cable is the one mains aicad doesn't check
        what = "its source's" if window is None else _window_text(window)  # a pass-through's: none of its own
        return PASS, (f"{name}: not checked: mains, no cable reaches it (its window {what}): wire it "
                      f"from a mains source, a Power.out(..., ac=True) (an IecInlet's line)"), None, inputs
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
    fix = _supply_in(window, draw, volts.value > hi.value, volts.value,
                     air_reading(port_origin(circuit.source).owner, decl.ambient)[0],
                     MARGIN if decl.margin is None else decl.margin)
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
    if pw.ac and not _at(walk, port)[0]:  # W4: an uncabled mains input stays unchecked, and GAPS.md names it
        return PASS, (f"{name}: not checked: mains, no cable reaches it: wire it from a mains source, a "
                      f"Power.out(..., ac=True) (an IecInlet's line)"), None, inputs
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
        why = load.rule if load is not None else f"{name}'s draw is not found"
        return PASS, (f"{name} is fed from {src}{at}; {why} (the supply rule leaves it out, and the rated rule lists "
                      f"it)"), None, inputs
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
    _, circuit, refused = _at(walk, port)
    draw = walk.draw(port)
    if refused is not None or draw is None:
        return FAIL, f"{name}: its circuit can't be walked: {refused}", None, ()
    misfed = _misfed(circuit, names)
    if misfed:
        return FAIL, "; ".join(misfed), None, ()
    top = pw.amps.value
    # the walk holds a load over the top at the top (every check reads that one figure); what the
    # motor asks is its own, `Load.asked`
    used = sum((ld.asked or ld.amps).value for ld in draw.loads if ld.amps is not None)
    loads = "; ".join(ld.rule for ld in draw.loads if ld.amps is not None) or "no load"
    unknown = [ld.rule for ld in draw.loads if ld.amps is None]
    left = "" if not unknown else "; not counted: " + "; ".join(unknown)
    inputs = [Input("range", pw.amps, "datasheet", pw.source or ""),
              Input("motor", Quantity(used, "current"), "derived", "the circuit walk: " + loads)]
    if used > top + EPS:
        from aicad.library.catalogue_search import rows

        DRIVERS = rows("stepper_driver")  # the catalogue's drivers (the devices kit's)

        rated = sorted((d for d in DRIVERS.values() if d.amps[1] >= used - EPS), key=lambda d: (d.amps[1], d.name))
        other = f"a driver rated for it ({rated[0].name}, to {rated[0].amps[1]:g}A)" if rated else \
            "a driver rated for it"
        owner = name.rpartition(".")[0]  # the allow scoped to the driver that sets it
        on = f"on=self.{owner}, " if owner else ""
        return PASS, (f"{name} sets at most {top:g}A ({pw.source or 'its power='}), and its motor asks {used:g}A "
                      f"({loads}): the driver runs it at most at {top:g}A, under its rating, at less torque (every check "
                      f"reads it at most at {top:g}A, the range's top, not a set current: drives' torque, the cables' current, the supply's draw); {other}, or "
                      f"allow('driver-current', {on}reason=...){left}"), "driver-current", inputs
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

def _link_gap(lk, cable, amps, ambient, grouped) -> tuple | None:
    """`(why)` for a link on a power circuit nobody rated, or None where it is rated. Read from the link's own
    fields (`provenance`, `exit`, `to_socket`, `wire_read`, `hardware`), never from its `basis` text: a reworded
    basis must not quietly stop counting a gap (the Task 7 review's Important 4 and Minor 1 and 2).

    A rating is its maker's or it is a gap, the same for every link (the Task 10 review's Minor 1): a
    conductor rated only from VDE 0298-4's table or an assumed gauge, a housing or a socket rated from a public table
    (JST XH's and Micro-Fit's distributors, the KF301's) or a typical figure (GX16's sellers), your own with only
    `source=` text, and a device port's `Power.out` with no `source=` ("declared"). Each fix names a catalogue link its
    maker rates, so following it closes the gap."""
    from aicad.kits.wiring.links import _wire_text, cable_for, socket_for, terminal_for

    spec = cable.spec
    mm2 = None if spec.mm2 is None else spec.mm2.value
    if not lk.counted or lk.kind not in ("conductor", "terminal", "socket"):
        return None
    if lk.kind == "conductor":
        if lk.rating is None:
            found = cable_for(spec, amps or 0.0, ambient=ambient, grouped=grouped, needs=2, maker=True)
            fix = (f"{found[0].name} ({found[1]:.3g}A at {ambient:g}°C)" if found else
                   "a cable with a maker's table (CableSpec(..., amps=, amps_source=))")
            return f"conductor {spec.name}: {lk.basis}", fix
        if lk.provenance != "datasheet":  # a public table or an assumed gauge: nobody rated this core
            fix = ("its gauge read from the maker (CableSpec(..., amps=, amps_source=)), or a junction by the motor and "
                   "a rated cable on from there" if spec.stock is not None else
                   "the maker's table (CableSpec(..., amps=, amps_source=))")
            return f"conductor {spec.name}: rated {lk.rating:.3g}A, not by its maker ({lk.source})", fix
        return None
    if lk.kind == "terminal":
        b, term = lk.basis, lk.hardware
        if lk.exit:  # a part's own lead: there is no terminal to rate
            return None
        rated = lk.rating is not None or lk.to_socket  # a ferrule's or a ring's rating is its socket's link
        unread = lk.wire_read is False  # its wire range is unpublished: its fit to the core was not read
        maker = lk.rating is None or lk.provenance == "datasheet"
        if rated and not unread and maker:
            return None
        if term is None:  # no terminal at that end: the link's name is the port
            return f"terminal at {lk.name}: {b}", "a terminal at that end (Cable(terminals=(...)))"
        if term.form in ("ferrule", "ring") and not rated:
            return (f"terminal {lk.name}: {b}", "a Socket rated for it on the port (its hardware=), or the port's "
                    "Power.out(..., amps=) where the maker rates the port")
        fix = terminal_for(term, mm2, amps, spec.cores, maker=True)
        use = (f"crimp {fix.name} ({fix.rating:g}A, {_wire_text(fix.wire)})" if fix is not None and fix.rating
               else f"crimp {fix.name} ({_wire_text(fix.wire)})" if fix is not None else
               "a terminal with a published rating and wire range (Terminal(..., rating=, wire=))")
        if lk.rating is None:
            why = b
        else:
            parts = [f"rated {lk.rating:g}A" + ("" if maker else f", not by its maker ({lk.source})")]
            if unread:
                parts.append("its wire range is unpublished: its fit to the core not read")
            why = "; ".join(parts)
            if not maker:
                use += ", or its rating read from its maker (Terminal(..., rating=, rating_source=))"
        return f"terminal {lk.name}: {why}", use
    sock = lk.hardware  # a socket
    if lk.rating is not None and lk.provenance == "datasheet":
        return None
    fix = None if sock is None else socket_for(sock, lk.crimped, mm2, amps, None, maker=True)
    if lk.rating is None:
        use = (f"{fix.name} ({fix.rating:g}A)" if fix is not None else
               "a socket rated for it (Socket(..., rating=)), or the port's Power.out(..., amps=) where the maker "
               "rates the port")
        return f"socket {lk.name}: {lk.basis}", use
    own = ("source= on the port's Power.out(..., amps=), naming the maker's sheet" if lk.provenance == "declared"
           else "its rating read from its maker (Socket(..., rating=, rating_source=))")
    use = f"{fix.name} ({fix.rating:g}A), or {own}" if fix is not None else own
    return f"socket {lk.name}: rated {lk.rating:.3g}A, not by its maker ({lk.source})", use


def unrated(node, machine, ambient: float = 40) -> tuple:
    """`(links, supplies, loads, cables, draws)`: below `machine`, each link on a power circuit nobody rated, each
    source whose derating at the ambient was not read (a `SupplySpec` with no curve, or a source with no supply row at
    all: a `SpeedController`'s output, a supply part of your own), and each load on a power circuit whose draw is not
    published (nobody counted it, so no supply verdict holds it), each as `(what, its fix)`; then how many
    power-circuit cables were read; then each load counted at a draw not read from its maker (its
    `Load.basis` typical, assumed or declared: a share of its feeds, a recalled figure, your own bare amps=). `node` is the checking node the names are below. `rated` reads it; the fab pack's
    `GAPS.md` does too (Decision 31)."""
    from aicad.kits.wiring.kernel.cable_lengths import _grouping, cable_current
    from aicad.kits.wiring.circuits import circuits_for
    from aicad.kits.wiring.cable_checks import cables_below
    from aicad.kits.wiring.links import links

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
        at = cable_temperature(cable, ambient)
        found = links(cable, circuit, amps=amps, ambient=at, grouped=grouped, riding=riding, unknown=unknown,
                      label=lambda p: f"{rel(node, p.owner)}.{p.name}")
        for lk in found:
            gap = _link_gap(lk, cable, amps, at, grouped)
            if gap is not None:
                items.append((f"{rel(node, cable)}: {gap[0]}", gap[1]))
    supplies, loads, draws = [], [], []
    for port in powered_ports(machine):
        pw = power_of(port)
        if pw.role == "out" and pw.set_by != "motor":  # every source, not only a catalogue row
            spec = _supply_spec(port)
            if spec is None and pw.passes is not None:  # W4: a contact, rated at IEC 60947-1's 40°C (the supply rule)
                pass
            elif spec is None:
                supplies.append((f"{names(port)}: its derating is not read (no supply row): its rating is taken at "
                                 f"any ambient", "the maker's rating at temperature, as PowerSupply(spec=SupplySpec("
                                 "..., curve=((50, 1.0), (70, 0.6)))) reads it"))
            elif spec.curve is None:
                supplies.append((f"{names(port)}: {spec.name}'s derating curve not read (rated at 25°C)",
                                 "SupplySpec(..., curve=((50, 1.0), (70, 0.6))) read from its datasheet's derating "
                                 "curve"))
        if pw.role == "into":  # a load nobody counted leaves its supply's verdict unknowable (I3; W4: mains too)
            _, circuit, refused = _at(walk, port)
            if refused is None and circuit is not None and circuit.kind == "power":
                load = _load(circuit, port)
                if load is not None and load.amps is None:
                    loads.append((f"{names(port)}: its draw is not published, so no supply counts it",
                                  "Power.into(..., amps=) or watts= from the maker (the fed rule names what the "
                                  "walk found)"))
                elif load is not None and load.basis not in MAKER_BASES:
                    # a draw is its maker's or it is listed, as a link's rating
                    # is: a typical or an assumed figure, or your own with no basis, counts in the verdict unread
                    through = bool(pw.feeds) and pw.amps is None and pw.watts is None
                    what = "its share of its feeds" if through and pw.share is not None else \
                        "its efficiency" if through else "its draw"
                    fix = ("its share read from the maker, Power.into(..., share=, basis=\"maker\", source=...), or "
                           "its draw (amps=)" if through else
                           "its draw read from the maker, Power.into(..., amps=, basis=\"maker\", source=...)")
                    if load.asked is not None:  # held to its source's top: the figure is the source's
                        what = f"the most {names(circuit.source)} sets"
                        fix = ("that current read from the maker (its Power.out(..., set_by=\"motor\", "
                               "basis=\"maker\", source=...))")
                    said = (f"{names(port)}: {load.amps.value:.3g}A from {what}, {load.basis}, not its maker's "
                            f"({load.source.title})")
                    draws.append((said, fix))
    return items, supplies, loads, n_power, draws


MAKER_BASES = ("maker", "standard")  # a draw read from its maker's sheet, or from a standard


def unread_fits(node, machine, ambient: float = 40) -> list:
    """`(what, its fix)` for each link of a cable below `machine` whose fit nobody read (a terminal with no wire range,
    a core with no published section, a junction's mate), on a power or a signal circuit, but those `unrated` already
    names (the fab pack's `GAPS.md`, one line each; `node` the checking node the names are below)."""
    from aicad.kits.wiring.kernel.cable_lengths import _grouping, cable_current
    from aicad.kits.wiring.circuits import circuits_for
    from aicad.kits.wiring.cable_checks import cables_below
    from aicad.kits.wiring.links import links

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
        at = cable_temperature(cable, ambient)
        found = links(cable, circuit, amps=amps, ambient=at, grouped=grouped, riding=riding, unknown=unknown,
                      label=lambda p: f"{rel(node, p.owner)}.{p.name}")
        for lk in found:
            # keyed on the link's fields, never on its basis's words (the Task 10 review's Minor 2): a
            # terminal or a junction's mate whose fit to the core was not read (`wire_read` not True), fail closed
            if lk.fits is not None or lk.kind not in ("terminal", "mate") or lk.exit or lk.wire_read is True:
                continue
            if lk.kind == "terminal" and lk.hardware is None:  # no terminal at that end: the socket's fit names it
                continue
            if circuit.kind == "power" and _link_gap(lk, cable, amps, at, grouped) is not None:
                continue
            fix = ("the core's section from the maker (CableSpec(..., mm2=))" if lk.wire_read is None
                   else "the terminal's wire range from the maker (Terminal(..., wire=(low, high)))")
            what = f"{rel(node, cable)}: {lk.kind} {lk.name}: {lk.basis}"
            if what not in seen:
                seen.add(what)
                items.append((what, fix))
    return items


def _count(items, one: str, many: str) -> str:
    return f"{len(items)} {one if len(items) == 1 else many}"


def _rated(node, decl):
    items, supplies, loads, n_power, draws = unrated(node, decl.machine, decl.ambient)
    # the fix belongs in the value a reader reads, not in the source the figure came from (Minor 8)
    inputs = [Input(f"link {i + 1}", f"{why}: {fix}", "derived", "the cable's links (aicad.kits.wiring.links)")
              for i, (why, fix) in enumerate(items)]
    inputs += [Input(f"supply {i + 1}", f"{why}: {fix}", "derived", "the source's supply row")
               for i, (why, fix) in enumerate(supplies)]
    inputs += [Input(f"load {i + 1}", f"{why}: {fix}", "derived", "the circuit walk") for i, (why, fix)
               in enumerate(loads)]
    inputs += [Input(f"draw {i + 1}", f"{why}: {fix}", "derived", "the circuit walk: the load's Power(basis=)")
               for i, (why, fix) in enumerate(draws)]
    # the ambient the links were rated at, a number for GAPS.md to read
    inputs.append(Input("ambient", float(decl.ambient), "declared", "electrics_ok(ambient=), in °C"))
    every = items + supplies + loads + draws
    if not every:
        return PASS, (f"every link on its {n_power} power circuit cable{'' if n_power == 1 else 's'} is rated, every "
                      f"source's derating read and every load's draw read from its maker"), None, inputs
    listed = "; ".join(f"{why}: {fix}" for why, fix in every)
    counts = ", ".join(x for x in (_count(items, "link not rated", "links not rated") if items else "",
                                   _count(supplies, "source's derating not read", "sources' deratings not read")
                                   if supplies else "",
                                   _count(loads, "load's draw not published", "loads' draws not published")
                                   if loads else "",
                                   _count(draws, "load's draw not its maker's", "loads' draws not their makers'")
                                   if draws else "") if x)
    if decl.rated == "all":
        return FAIL, f"rated=\"all\": {counts}: {listed}", None, inputs
    return PASS, f"{counts} (listed; rated=\"all\" fails while any remains): {listed}", None, inputs


def ambient_clash(node, decl, declared) -> str | None:
    """One bay, one air. The words that fail `rated` when a `cables_ok` in the
    same checks() rates a cable below this machine at another `ambient` (its `current` rule reads the conductors at
    its own, the `supply` rule derates the sources at this one), else None. Never one value quietly over the other."""
    from aicad.kits.wiring.cable_checks import cables_below

    mine = {id(c) for c in cables_below(decl.machine)}
    other = {}
    for d in declared:
        if type(d).__name__ == "CableRule" and d.rule == "current" and id(d.cable) in mine \
                and abs(float(d.ambient) - decl.ambient) > EPS:
            other.setdefault(float(d.ambient), d)
    if not other:
        return None
    theirs = ", ".join(f"{a:g}°C (cables_ok on {'self' if d.machine is node.part else rel(node, d.machine)})" for a, d in sorted(other.items()))
    return (f"one bay, two ambients: electrics_ok reads the bay's air at {decl.ambient:g}°C (the supplies' derating) "
            f"and cables_ok rates its conductors at {theirs}: give both the one figure (ambient = 40 on the machine, "
            f"cables_ok(self, ambient=self.ambient) and electrics_ok(self, ambient=self.ambient))")


# --- earthed (W4) -----------------------------------------------------------------------------------------------------

SEPARATE_PE = 2.5  # mm²: a protective conductor not in a cable's sheath, protected against damage (IEC 60204-1 8.2.2)
PE_SOURCE = "IEC 60204-1 (2016) 8.2.2 and Table 1: a PE conductor as large as its line conductors up to 16mm²; " \
            "one not part of a cable at least 2.5mm² protected against damage, 4mm² unprotected"


def _role(port):
    pw = power_of(port)
    return None if pw is None else pw.role


def _earth_ports(part) -> list:
    return [p for p in getattr(part, "ports", {}).values() if _role(p) == "earth"]


def _mains_mm2(walk, part) -> list:
    """`(cable, mm²)` of each mains cable at one of `part`'s mains ports (an ac input, or an ac output)."""
    out = []
    for p in getattr(part, "ports", {}).values():
        pw = power_of(p)
        if pw is None or not pw.ac or pw.role not in ("into", "out"):
            continue
        for c in _at(walk, p)[0]:
            if c.spec.mm2 is not None:
                out.append((c, c.spec.mm2.value))
    return out


def _earthed(node, decl):
    port, names, walk = decl.subject, _Names(node, decl.machine), _walk(decl)
    pw, name = power_of(port), names(port)
    inputs = [Input("rule", PE_SOURCE, "datasheet", "IEC 60204-1:2016 8.2.2, Table 1")]
    if pw.role == "into":  # a cabled mains input: its part is bonded, or double insulated
        owner = port_origin(port).owner
        if optional(owner, "class_ii"):
            return PASS, f"{name}: its part is double insulated (class_ii = True): no earth bond", None, inputs
        bonds = _earth_ports(owner)
        if not bonds:
            return FAIL, (f"{name} takes mains, and {rel(node, owner)} has no earth bond: give it an earth port, "
                          f"self.port(\"pe\", ..., power=Power.earth()), cabled to the PE (an earth stud), or "
                          f"class_ii = True on a double-insulated part"), None, inputs
        return PASS, (f"{name} takes mains; {rel(node, owner)} is bonded through "
                      f"{', '.join(names(b) for b in bonds)} (its own earthed line)"), None, inputs
    origin = port_origin(port)

    def cables_at(o):  # each conductor at `o`: (cable, its two ends), a cord's green-yellow core by its pe= (W4)
        out = [(c, c.ends) for c in walk.cables if any(port_origin(q) is o for q in c.ends)]
        return out + [(c, c.pe) for c in walk.cables
                      if getattr(c, "pe", None) and any(port_origin(q) is o for q in c.pe)]

    seen, prev, todo, bad = {id(origin): None}, {}, [origin], []
    found = None
    while todo and found is None:
        here = todo.pop(0)
        for c, ends in cables_at(here):
            for q in ends:
                o = port_origin(q)
                if o is here or id(o) in seen:
                    continue
                if _role(o) != "earth":
                    bad.append(f"{rel(node, c)} joins it to {names(o)}, no earth terminal")
                    continue
                seen[id(o)] = here
                prev[id(o)] = (here, c)
                if power_of(o).pe == "source":
                    found = o
                    break
                todo.append(o)
            if found is not None:
                break
    if found is None:
        why = f" ({'; '.join(bad)})" if bad else ""
        return FAIL, (f"{name} is not bonded: no earth conductor from it reaches a PE origin "
                      f"(Power.earth(\"source\"), an inlet's earth tab){why}: a green-yellow conductor (a CableSpec "
                      f"with earth=True) from it to the earth stud, and from the stud to the inlet's PE"), None, inputs
    path, o = [], found
    while id(o) in prev:
        o, c = prev[id(o)]
        path.append(c)
    path.reverse()
    owner = origin.owner
    lines = _mains_mm2(walk, owner) or _mains_mm2(walk, found.owner)
    need = max((mm for _, mm in lines), default=None)
    problems, said = [], []
    for c in path:
        spec = c.spec
        mm = None if spec.mm2 is None else spec.mm2.value
        if not getattr(spec, "earth", None):
            problems.append(f"{rel(node, c)} ({spec.name}) has no green-yellow core: no earth conductor (a "
                            f"CableSpec with earth=True)")
            continue
        if mm is None:
            problems.append(f"{rel(node, c)} ({spec.name}): its core section is unpublished, so its size is not "
                            f"checked: CableSpec(..., mm2=)")
            continue
        if need is not None and mm < need - EPS:
            problems.append(f"{rel(node, c)} ({spec.name}) is {mm:g}mm², under the {need:g}mm² of the line "
                            f"conductors feeding {rel(node, owner if _mains_mm2(walk, owner) else found.owner)}: "
                            f"an earth conductor as large as its lines (IEC 60204-1 Table 1)")
        if spec.cores == 1 and mm < SEPARATE_PE - EPS:
            problems.append(f"{rel(node, c)} ({spec.name}) is a single core of {mm:g}mm², under the {SEPARATE_PE:g}mm² "
                            f"a protective conductor not in a cable takes (IEC 60204-1 8.2.2)")
        said.append(f"{rel(node, c)} {spec.name} {mm:g}mm²")
    inputs.append(Input("path", ", ".join(rel(node, c) for c in path), "derived", "the earth conductors' walk"))
    if need is not None:
        inputs.append(Input("line", f"{need:g}mm²", "derived", "the largest line conductor feeding the part"))
    if problems:
        return FAIL, f"{name} reaches {names(found)}, but " + "; ".join(problems), None, inputs
    against = "" if need is None else f", each at least the {need:g}mm² of its lines"
    return PASS, f"{name} bonded to {names(found)} through {'; '.join(said)}{against}", None, inputs


# --- estop (W4) -------------------------------------------------------------------------------------------------------

class _Contacts:
    """The outputs with power, as the stop and the starts are worked: `settle(live, open_, pressed)` is where they come
    to rest from `live` (the outputs with power before) with the stop's contacts `open_` and every momentary contact
    `pressed` or not. A contactor's pole closes only once its coil has power, so a hold-in contact holds what already
    runs and never starts it. Each step changes one thing (the stop, or the starts), so the outputs only gain power or
    only lose it, and settle."""

    def __init__(self, walk, stop):
        self.walk, self.stop = walk, stop
        self.outs = [port_origin(p) for p in powered_ports(walk.root) if _role(p) == "out"]
        self.sources = {}  # id(input's origin) -> the outputs on its circuit

    def feeders(self, port) -> tuple:
        """The outputs that feed the input `port` (none: no source reaches it)."""
        o = port_origin(port)
        if id(o) not in self.sources:
            circuit = _at(self.walk, o)[1]
            self.sources[id(o)] = () if circuit is None or circuit.kind != "power" else tuple(
                port_origin(s) for s in circuit.sources)
        return self.sources[id(o)]

    def live(self, port, live, open_, pressed) -> bool:
        """Whether `port` has power while the outputs `live` do."""
        o = port_origin(port)
        pw, owner = o.power, o.owner

        def fed(p) -> bool:
            return p is not None and any(f in live for f in self.feeders(p))

        if pw.role == "into":
            return fed(o)
        if pw.passes is None:
            ins = [p for p in owner.ports.values() if _role(p) == "into"]
            feeding = [p for p in ins if o.name in power_of(p).feeds] or ins
            return not feeding or any(fed(p) for p in feeding)
        if (open_ and _below_part(owner, self.stop)) or (optional(owner, "momentary") and not pressed):
            return False
        return fed(owner.ports.get(pw.passes)) and (pw.coil is None or fed(owner.ports.get(pw.coil)))

    def settle(self, live, *, open_, pressed) -> frozenset:
        while True:
            now = frozenset(o for o in self.outs if self.live(o, live, open_, pressed))
            if now == live:
                return now
            live = now

    def poles(self, port) -> list:
        """The coil-switched poles `port`'s power comes through, its own supply's before its coil's."""
        met, seen = [], set()

        def up(o):
            if id(o) in seen:
                return
            seen.add(id(o))
            pw, ports = o.power, o.owner.ports
            if pw.role == "into":
                for f in self.feeders(o):
                    up(f)
                return
            for name in ((pw.passes,) if pw.passes is not None else
                         [p.name for p in ports.values() if _role(p) == "into"]):
                if name in ports:
                    up(port_origin(ports[name]))
            if pw.coil is not None:
                met.append(o)
                if pw.coil in ports:
                    up(port_origin(ports[pw.coil]))

        up(port_origin(port))
        return met


def _estop(node, decl):
    stop, names, walk = decl.subject, _Names(node, decl.machine), _walk(decl)
    sname = rel(node, stop)
    inputs = [Input("rule", "IEC 60204-1 9.2.3.4.2: stop category 0 or 1, power removed by electromechanical "
                    "components; 7.5: no restart on its own after a power cut", "datasheet", "IEC 60204-1:2016")]
    positive = getattr(stop, "positive_opening", None)
    inputs.append(Input("positive opening", "yes" if positive else "not published", "datasheet" if positive else
                        "derived", getattr(stop, "row_source", "") or ""))
    problems, lines = [], []
    contacts = _Contacts(walk, stop)
    settle, dead = contacts.settle, frozenset()
    started = settle(dead, open_=False, pressed=True)  # from rest, every start held in
    running = settle(started, open_=False, pressed=False)
    stopped = settle(started, open_=True, pressed=True)
    released = settle(settle(stopped, open_=True, pressed=False), open_=False, pressed=False)
    restored = settle(dead, open_=False, pressed=False)  # after a power cut
    for cut in decl.cuts:
        cn = names(cut)
        if not contacts.live(cut, started, False, True):
            if contacts.live(cut, settle(frozenset(contacts.outs), open_=False, pressed=True), False, True):
                problems.append(f"{cn} can never start: with {sname} closed and every start held in, only a "
                                f"contactor's own hold-in contact feeds its coil: a momentary start (momentary = "
                                f"True) in parallel with the hold-in contact")
            else:
                problems.append(f"{cn} has no power with {sname} closed and started: the walk from it reaches no "
                                f"source (the fed rule names why)")
            continue
        if contacts.live(cut, stopped, True, True):
            problems.append(f"{cn} keeps its power with {sname} pressed (start held in): no NC contact of "
                            f"{sname} on its supply or its contactor's coil: wire its contact in series with them")
            continue
        if contacts.live(cut, released, False, False) or contacts.live(cut, restored, False, False):
            problems.append(f"{cn} comes back on its own once power returns or {sname} is released: no contactor "
                            f"on its supply drops out and holds in through a start button (IEC 60204-1 7.5): a "
                            f"contactor whose coil a momentary start (momentary = True) and its own hold-in "
                            f"contact feed, through {sname}")
            continue
        poles = ", ".join(names(p) for p in contacts.poles(cut)) or "no contactor"
        holds = "" if contacts.live(cut, running, False, False) else "; does not hold in once started"
        lines.append(f"{cn}: cut by {sname} (through {poles}){holds}")
    if not positive:
        problems.append(f"{sname}'s positive opening is not published (IEC 60947-5-1 Annex K): an e-stop whose NC "
                        f"contacts open positively, its row's positive_opening=True from its maker")
    if problems:
        return FAIL, "; ".join(problems), None, inputs
    return PASS, "; ".join(lines) + f"; {sname} opens positively", None, inputs


RULE_MEASURES = {"supply": _supply, "volts": _volts, "fed": _fed, "wired": _wired, "earthed": _earthed,
                 "rated": _rated, "estop": _estop}


def measure_rule(node, decl) -> tuple:
    """`(status, message, code, inputs)` of `decl` (an `ElectricsRule`)."""
    return RULE_MEASURES[decl.rule](node, decl)


def measure_electrics(node, decl, declared=None):
    """`decl` (an `ElectricsRule`) as a `CheckResult`: a failure carries no code; a passing rule its warning."""
    from aicad.kernel.measure import check_result

    status, message, code, inputs = measure_rule(node, decl)
    if decl.rule == "rated":
        clash = ambient_clash(node, decl, declared or ())
        if clash is not None:
            status, message, code = FAIL, clash + (f"; {message}" if message else ""), None
    return check_result(node, decl, status, message, code=code if status == FAIL else None,
                   warns=None if status == FAIL else code, inputs=inputs)


def run_electrics(node, decl, call):
    """`electrics_ok`'s rules' measurer (`aicad.checks.Measured`)."""
    return measure_electrics(node, decl, call.declared)
