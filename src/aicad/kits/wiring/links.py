"""The links a cable's current passes (W3 spec §4, plan Decisions 3, 6, 7, 9, 13 to 15): the conductor, each end's
terminal, each end's socket (a device's block or header), the conductors a socket takes, and a junction's mate. Each
`ElectricLink` says what it is rated for at the cable's current and whether it fits what it holds:

1. **conductor:** `ampacity.rated_amps` at the ambient, its loaded cores and the grouping (0.8 where another loaded
   cable rides the same chain); over the current: the smallest-od catalogue cable whose rating carries it at the same
   ambient; no table: "not rated".
2. **terminal:** a housing's `rating` (per contact); a ferrule or a ring lug "passes to its socket" (Decision 3); its
   fit: `Terminal.wire` holds the core's section, else `cable-fit` naming the terminal that does.
3. **socket** (a port whose hardware is a `Socket`): its `rating`, else the port's own `Power.out` amps ("the maker's
   rating of this port", Decision 14), else "not rated"; `Socket.holds(terminal, mm2)`, else `cable-fit`;
4. **conductors:** at a socket with `poles`, the loaded cores of every cable that lands there, against `poles x
   per_pole` (Decision 9); on a DC circuit (a power circuit with rail volts) a cable lands 2 of them at most, a DC
   pair (Decision 7: the rest are cut back), and the link says so;
5. **mate:** at a junction both cables are crimped with the port's terminal; the other cable's core is stated
   (its own rule fails it: one misfit is one failure).

On a signal circuit (Decision 13) only the fits are held, at its input's pull-up (`aicad.kits.wiring.pull_ups`). A fit never depends on the
current, not even on whether one is known (`amps=None` still reads every fit), and a rating fails at any current over
it (the fuzz property: the verdict is monotone in the current). A rated link's `provenance` follows its source's kind
("datasheet" from a maker or a standard, else "typical": a public table, an assumed gauge), for a conductor, a
terminal and a socket alike: `electrics_ok`'s `rated` lists every link whose rating is not "datasheet".

Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass

from aicad.kits.wiring.ampacity import ambient_factor, rated_amps

EPS = 1e-9


@dataclass(frozen=True)
class ElectricLink:
    """One link: `kind` ("conductor", "terminal", "socket", "conductors" or "mate"), `name` what it is (and where),
    `rating` the amps it is rated for (None: not rated, or not read on a signal circuit), `amps` the current it is held
    to, `fits` None where it holds what it takes (or its fit is not read), else the `cable-fit` sentence naming the
    fix, `source` the rating's source, `basis` how the rating was found (or why there is none), `over` the fix when
    `amps` is over `rating` (the `cable-current` warning's words), `counted` False for a link whose misfit another
    cable's rule fails (a junction's mate), `provenance` the rating's for a record's input ("datasheet" from a maker
    or a standard, "typical" from a public table or an assumed figure, "declared" a port's own `Power` with no source
    text; "derived" where there is no rating).

    The fields a reader classifies a link by, so that nobody reads `basis`'s words: `exit` the end is
    a part's own lead (no terminal to rate), `to_socket` a ferrule's or a ring's rating passes to its socket
    (Decision 3), `wire_read` the terminal's wire range against the core, a terminal's or a junction's mate's (True
    read, False its range is unpublished, None the core's section is unpublished: that gap is the conductor's),
    `hardware` the `Terminal` or `Socket` this
    link is (None: none at that end, whether or not the catalogue knows the part), `crimped` the terminal a socket
    link holds."""

    kind: str
    name: str
    rating: float | None
    amps: float | None
    fits: str | None
    source: str = ""
    basis: str = ""
    over: str | None = None
    counted: bool = True
    provenance: str = "derived"
    exit: bool = False
    to_socket: bool = False
    wire_read: bool | None = None
    hardware: object = None
    crimped: object = None

    @property
    def failed(self) -> bool:
        return self.fits is not None and self.counted

    def text(self) -> str:
        """The link as the record's line names it."""
        if self.fits is not None:
            return self.fits if self.counted else f"{self.name}: {self.fits}"
        if self.rating is not None and self.kind == "conductor":
            return f"{self.name} rated {self.rating:.3g}A {self.basis}"
        if self.rating is not None:
            return f"{self.name} rated {self.rating:.3g}A ({self.source}){self.basis and ', ' + self.basis}"
        return f"{self.name}: {self.basis}" if self.basis else self.name

    def field_text(self) -> str:
        """Its fields for the record's input: kind, name, rating, amps, fits and source."""
        rating = "not rated" if self.rating is None else f"{self.rating:.3g}A"
        amps = "unknown" if self.amps is None else f"{self.amps:.3g}A"
        fits = "yes" if self.fits is None else ("no: " if self.counted else "the mate's: ") + self.fits
        return f"kind {self.kind}; {self.name}; rating {rating}; amps {amps}; fits {fits}"


@dataclass(frozen=True)
class CableEnd:
    """A cable's end as its links read it: `label` the port as the record names it, `terminal` what the end is
    crimped with (None: none), `why` how that was chosen, `socket` the port's `Socket` (None: a `Terminal` port or no
    hardware), `power` the port's `Power` (None), `conductors` the loaded cores of every cable landing at the socket,
    `mates` `(name, CableSpec)` of each cable joined to it at a junction, `exit` a part's own lead (no terminal),
    `paired` the words for each cable at the socket that lands a DC pair of more loaded cores (Decision 7)."""

    label: str
    terminal: object = None
    why: str = ""
    socket: object = None
    power: object = None
    conductors: int = 0
    mates: tuple = ()
    exit: bool = False
    paired: tuple = ()


def _provenance(source) -> str:
    """A rating's provenance from its `Source`'s kind: "datasheet" from a maker or a standard, else "typical" (a
    public table, common practice, an assumed gauge; your own value with only `source=` text)."""
    return "datasheet" if getattr(source, "kind", None) in ("maker", "standard") else "typical"


def _mm2(spec) -> float | None:
    return None if spec.mm2 is None else spec.mm2.value


def _holds(term, mm2) -> bool | None:
    """Whether `term` holds a core of `mm2` (None: its range or the section is not published)."""
    if term is None or term.wire is None or mm2 is None:
        return None
    return term.wire[0] - 1e-6 <= mm2 <= term.wire[1] + 1e-6


def _family(name: str) -> str:
    return name.split("_")[0]


def terminal_for(term, mm2, amps, cores, maker: bool = False) -> object | None:
    """The catalogue terminal of `term`'s form (a housing for a housing, a ferrule for a ferrule) that holds a core of
    `mm2` (when published), is rated for `amps` (a housing, when given) and takes `cores` pins: its own family first
    (JST to JST), then the lowest rating (a housing) or the narrowest range (a ferrule); None when none does.
    `maker=True` (a `rated` gap's fix) takes only a housing rated by its maker, so the fix is not a gap itself."""
    from aicad.kits.wiring.cable_catalogue import TERMINALS

    found = [t for t in TERMINALS.values() if t is not term and t.form == term.form
             and (mm2 is None or _holds(t, mm2) is True)
             and (amps is None or t.form != "housing" or (t.rating is not None and t.rating >= amps - EPS))
             and (not maker or t.form != "housing" or (t.rating is not None and _provenance(t.rating_source)
                                                         == "datasheet" and t.wire is not None))
             and (t.pins is None or t.pins >= cores)]

    def key(t):
        spread = (t.wire[1] - t.wire[0]) if t.wire else 99.0
        return (_family(t.name) != _family(term.name), (t.rating or 0.0) if t.form == "housing" else spread, t.name)

    return min(found, key=key, default=None)


def _wire_text(w) -> str:
    return f"{w[0]:.3g}mm²" if abs(w[0] - w[1]) < 1e-9 else f"{w[0]:.3g} to {w[1]:.3g}mm²"


def cable_for(spec, amps, *, ambient, grouped, needs, maker: bool = False) -> tuple | None:
    """`(CableSpec, its rating)`: the catalogue cable with the smallest od whose rating carries `amps` at `ambient` and
    `grouped`, with at least `needs` loaded cores, chain-rated and shielded where `spec` is; None when none does.
    `maker=True` (a `rated` gap's fix) takes only a cable rated from its maker's own table."""
    from aicad.kits.wiring.cable_catalogue import CABLES

    found = []
    for c in CABLES.values():
        if c is spec or c.stock is not None or c.loaded_cores() < needs or (spec.flex_rated and not c.flex_rated) or \
                (spec.shielded and not c.shielded):
            continue
        r = rated_amps(c, ambient=ambient, grouped=grouped)
        if r is not None and r.amps >= amps - EPS and (not maker or _provenance(r.source) == "datasheet"):
            found.append((c.od.value, c.name, c, r.amps))
    if not found:
        return None
    _, _, c, rated = min(found)
    return c, rated


def socket_for(sock, term, mm2, amps, count, maker: bool = False) -> object | None:
    """The catalogue socket (never a device's own block) that takes `term` on a core of `mm2`, is rated for `amps`
    (when given) and takes `count` conductors (when given): the smallest pitch; None when none does. `maker=True` (a
    `rated` gap's fix) takes only a socket rated by its maker."""
    from aicad.kits.wiring.device_sockets import SOCKETS

    found = [s for s in SOCKETS.values() if s is not sock and not s.device and s._why(term, mm2) is None
             and (amps is None or (s.rating is not None and s.rating >= amps - EPS))
             and (not maker or (s.rating is not None and _provenance(s.rating_source) == "datasheet"))
             and (count is None or s.poles is None or s.poles * s.per_pole >= count)]
    return min(found, key=lambda s: (s.pitch is None, s.pitch or 0.0, s.name), default=None)


def _conductor(spec, amps, *, ambient, grouped, riding, needs, signal, unknown=()) -> ElectricLink:
    if signal:
        return ElectricLink("conductor", spec.name, None, amps, None, basis="fit only (a signal is not rated)")
    r = rated_amps(spec, ambient=ambient, grouped=grouped)
    if r is None:
        why = ("past Kollmorgen's table (60°C)" if ambient_factor(ambient) is None
               else "its core section is unpublished and no maker's figure was read" if spec.mm2 is None
               else f"no table for {spec.mm2.value:g}mm²")
        return ElectricLink("conductor", spec.name, None, amps, None, basis=f"not rated: {why}")
    more = "; two given, more not sourced" if grouped < 1 and riding >= 2 else ""
    if unknown:  # a chain-mate with no known current is named, never silently taken as unloaded
        more += (f"; {', '.join(unknown)} on its chain {'carries' if len(unknown) == 1 else 'carry'} no known "
                 f"current: not counted in the grouping")
    basis = f"at {ambient:g}°C ({r.basis}{more})"
    over = None
    if amps is not None and amps > r.amps + EPS:
        found = None if spec.stock is not None else cable_for(spec, amps, ambient=ambient, grouped=grouped,
                                                              needs=needs)
        fix = (f"{found[0].name} ({found[1]:.3g}A at {ambient:g}°C)" if found else
               "a stock lead comes with its motor: its gauge read from the maker (CableSpec(..., amps=)), or a "
               "junction by the motor and a cable rated for it on from there" if spec.stock is not None else
               "no catalogue cable carries it: a cable of your own (CableSpec(..., amps=)) or less current")
        over = f"on {spec.name}, rated {r.amps:.3g}A at {ambient:g}°C ({r.basis}{more}): {fix}"
    return ElectricLink("conductor", spec.name, r.amps, amps, None, r.source.title, basis, over,
                provenance=_provenance(r.source))


def _terminal(spec, end: CableEnd, amps, cores, signal) -> list:
    term, mm2 = end.terminal, _mm2(spec)
    if end.exit:
        return [ElectricLink("terminal", end.label, None, amps, None, basis="its own lead: no terminal", exit=True)]
    if term is None:
        why = f" ({end.why})" if end.why else ""
        return [ElectricLink("terminal", end.label, None, amps, None, basis=f"no terminal, not checked{why}")]
    name = term.name
    holds = _holds(term, mm2)
    # the fit as a field: read, the terminal's range unpublished, or the core's section unpublished (the conductor's)
    wire_read = True if holds is not None else (None if mm2 is None else False)
    fits = None
    if holds is False:
        fix = terminal_for(term, mm2, None if signal else amps, cores)
        what = (f"crimp {fix.name} ({_wire_text(fix.wire)})" if fix else
                "no catalogue terminal holds it: a terminal of your own (Terminal(..., wire=))")
        fits = (f"{name} at {end.label} holds {_wire_text(term.wire)}, not {spec.name}'s {mm2:g}mm² core: {what}, "
                f"or a cable whose core it holds")
    fit_note = ("" if holds is True else "its fit not read (" + ("the core's section is unpublished" if mm2 is None
                else "its wire range is unpublished") + ")")
    if term.form in ("ferrule", "ring"):
        if end.socket is not None:
            basis = f"a {term.form} passes to its socket ({end.socket.name})"
        else:
            basis = f"no rating published, not checked (a {term.form} passes to its socket, and {end.label} names none)"
        return [ElectricLink("terminal", name, None, amps, fits, basis="; ".join(x for x in (basis, fit_note) if x),
                     to_socket=end.socket is not None, wire_read=wire_read, hardware=term)]
    if signal or term.rating is None:
        basis = "no rating published, not checked" if term.rating is None else "fit only (a signal is not rated)"
        return [ElectricLink("terminal", name, None, amps, fits, basis="; ".join(x for x in (basis, fit_note) if x),
                     wire_read=wire_read, hardware=term)]
    source = term.rating_source.title if term.rating_source is not None else (term.source or "given")
    over = None
    if amps is not None and amps > term.rating + EPS:
        fix = terminal_for(term, mm2, amps, cores)
        use = f"{fix.name} ({fix.rating:g}A)" if fix else "a terminal rated for it"
        over = f"on {name}, rated {term.rating:g}A ({source}): {use}"
    return [ElectricLink("terminal", name, term.rating, amps, fits, source, fit_note, over,
                 provenance=_provenance(term.rating_source), wire_read=wire_read, hardware=term)]


def _socket(spec, end: CableEnd, amps, signal) -> list:
    sock, term, mm2 = end.socket, end.terminal, _mm2(spec)
    if sock is None:
        return []
    name = f"{sock.name} at {end.label}"
    why = sock.holds(term, mm2)
    fits = None if why is None else f"{why} (at {end.label})"
    if why is not None and term is None and end.why and not end.why.startswith("a bare core"):
        # no terminal was chosen (none given, none the socket or the core names): never read as a bare core
        fits = f"{sock.name} at {end.label} has no terminal: {end.why}"
    out = []
    power = end.power
    if signal:
        out.append(ElectricLink("socket", name, None, amps, fits, basis="fit only (a signal is not rated)",
                        hardware=sock, crimped=term))
    elif sock.rating is not None:
        source = sock.rating_source.title if sock.rating_source is not None else (sock.source or "given")
        over = None
        if amps is not None and amps > sock.rating + EPS:
            fix = socket_for(sock, term, mm2, amps, end.conductors or None)
            use = f"{fix.name} ({fix.rating:g}A)" if fix else "a socket rated for it"
            over = f"on {name}, rated {sock.rating:g}A ({source}): {use}"
        at = "" if sock.at is None else f"at {sock.at:g}mm²"
        out.append(ElectricLink("socket", name, sock.rating, amps, fits, source, at, over,
                        provenance=_provenance(sock.rating_source), hardware=sock, crimped=term))
    elif power is not None and power.role == "out" and power.amps is not None:
        rating = power.amps.value
        source = power.source or "the port's Power"
        over = None
        if amps is not None and amps > rating + EPS:
            over = f"on {name}, rated {rating:.3g}A ({source}): a source rated for it"
        out.append(ElectricLink("socket", name, rating, amps, fits, source,
                        "the maker's rating of this port (its terminals unrated apart)", over,
                        provenance="datasheet" if power.source else "declared", hardware=sock, crimped=term))
    else:
        out.append(ElectricLink("socket", name, None, amps, fits, basis="not rated (no rating for the block or the port)",
                        hardware=sock, crimped=term))
    if sock.poles is not None and end.conductors:
        cap = sock.poles * sock.per_pole
        paired = f" ({'; '.join(end.paired)})" if end.paired else ""
        if end.conductors > cap:
            fix = socket_for(sock, term, mm2, None, end.conductors)
            use = (f"{fix.name} ({fix.poles} poles)" if fix and fix.poles else f"{fix.name}" if fix else
                   "a block of more poles, or the cables split over more blocks")
            out.append(ElectricLink("conductors", name, None, amps,
                            f"{sock.name} at {end.label} takes {cap} conductor{'' if cap == 1 else 's'} ({sock.poles} "
                            f"pole{'' if sock.poles == 1 else 's'} x {sock.per_pole}), and the cables there land "
                            f"{end.conductors} loaded cores{paired}: {use}"))
        else:
            out.append(ElectricLink("conductors", name, None, amps, None,
                            basis=f"{end.conductors} of its {cap} conductors{paired}"))
    return out


def _mates(spec, end: CableEnd, amps) -> list:
    term = end.terminal
    out = []
    for other, other_spec in end.mates:
        mm2 = _mm2(other_spec)
        holds = _holds(term, mm2)
        name = f"{'its terminal' if term is None else term.name} at {end.label}, mated with {other}'s"
        # the fit as a field, as a terminal's: read, the terminal's range unpublished, or the core's section unpublished
        read = True if holds is not None else (None if mm2 is None else False)
        if holds is False:
            out.append(ElectricLink("mate", name, None, amps, f"holds {_wire_text(term.wire)}, not its {mm2:g}mm² core "
                                                     f"(that cable's own rule fails it)", counted=False,
                            wire_read=read, hardware=term))
        else:
            out.append(ElectricLink("mate", name, None, amps, None,
                            basis=f"its {mm2:g}mm² core held" if holds else "its fit not read", wire_read=read,
                            hardware=term))
    return out


def links_of(spec, ends, *, amps, ambient=40, grouped=1.0, riding=0, needs=None, signal=False, unknown=()) -> list:
    """Every link of a cable of `spec` whose `ends` (`CableEnd`s) carry `amps` (a float; None: unknown, the fits still
    read), at `ambient` °C, `grouped` (0.8 where `riding` other loaded cables share its chain; `unknown` names the
    chain-mates whose current is not known, not counted), `needs` the loaded cores its circuit uses (the cable named
    for a fix has as many; default its own), on a `signal` circuit or not."""
    needs = spec.loaded_cores() if needs is None else needs
    out = [_conductor(spec, amps, ambient=ambient, grouped=grouped, riding=riding, needs=needs, signal=signal,
                      unknown=unknown)]
    for end in ends:
        out += _terminal(spec, end, amps, spec.cores, signal)
    for end in ends:
        out += _socket(spec, end, amps, signal)
    for end in ends:
        out += _mates(spec, end, amps)
    return out


def is_dc(circ) -> bool:
    """Whether circuit `circ` (a `circuits.Circuit`, or None) is DC: a power circuit with rail volts, not a mains one
    (Decision 7)."""
    return circ is not None and circ.kind == "power" and circ.volts is not None and not circ.ac


def lands(spec, dc: bool) -> int:
    """The cores a cable of `spec` lands at a socket: on a DC circuit min(its loaded cores, 2), a DC pair (Decision 7:
    the rest are cut back), else its loaded cores."""
    return min(spec.loaded_cores(), 2) if dc else spec.loaded_cores()


def links(cable, circ=None, *, amps=None, ambient=40, grouped=1.0, riding=0, unknown=(), label=None,
          known=True) -> list:
    """The links of `cable` (a recorded `Cable`) on its circuit `circ` (a `circuits.Circuit`, or None: a W1 cable,
    today's rules give `amps`), in order: the conductor, each end's terminal, each end's socket and its conductors,
    each junction's mate. `amps` the current (default: the circuit's for the cable; with `known=False` none is
    read: the fits only); `label(port)` names a port (by default its path below the root). On a DC circuit (power,
    with rail volts) each cable at a socket lands min(its loaded cores, 2), a DC pair (Decision 7)."""
    from aicad.core.part import port_origin
    from aicad.kits.wiring.cables import _same, is_exit, is_socket, joins, model_cables

    label = label or (lambda p: str(p).split(".", 1)[-1])
    signal = circ is not None and circ.kind == "signal"
    if amps is None and known and circ is not None and id(cable) in circ.currents:
        found = circ.currents[id(cable)].amps
        amps = None if found is None else found.value
    others = [c for c in model_cables(cable) if c is not cable]
    dc = is_dc(circ)
    ends = []
    for i, port in enumerate(cable.ends):
        term, why = cable.terminal_choice(i)
        sock = port.hardware if is_socket(port) else None
        power = port.power if port.power is not None else port_origin(port).power
        landing, paired = 0, ()
        if sock is not None:
            there = [c for c in (cable, *others) for p in c.ends if _same(p, port)]
            landing = sum(lands(c.spec, dc) for c in there)
            if dc:
                paired = tuple(dict.fromkeys(f"2 of {c.spec.name}'s {c.spec.loaded_cores()} loaded cores: a DC pair, "
                                             f"the rest cut back" for c in there if c.spec.loaded_cores() > 2))
        mates = () if sock is not None else tuple(
            (o.path.split(".", 1)[-1], o.spec) for o in others if any(joins(port, q) for q in o.ends))
        ends.append(CableEnd(label(port), term, why, sock, power, landing, mates, is_exit(port), paired))
    needs = 2 if dc else None
    return links_of(cable.spec, ends, amps=amps, ambient=ambient, grouped=grouped, riding=riding, needs=needs,
                    signal=signal, unknown=unknown)


def verdict(found: list) -> tuple:
    """`(fails, overs)`: the `cable-fit` sentences and the `cable-current` fixes of `found` (the links)."""
    return [lk.fits for lk in found if lk.failed], [lk.over for lk in found if lk.over is not None]


__all__ = ["CableEnd", "ElectricLink", "cable_for", "links", "links_of", "socket_for", "terminal_for", "verdict"]
