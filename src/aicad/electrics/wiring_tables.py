"""`wiring.md` and the harness's landed wires (W5 spec §5): written from the machine's landings and nets
(`aicad.electrics.landing`, `aicad.electrics.nets`, landed once per check run from the machine's root:
`aicad.kernel.measure.landings_for`, `nets_for`), never landed again here. Pure text; the kernel glue
(`aicad.cables.kernel.harness.wiring_of`) reads the cables' terminals off `cables_ok`'s records.

- **Per cable** a table: each core, its colour, the pin it lands on at each end (`part.port pin`), the terminal at each
  end (the record's ferrule, crimp housing or ring; the twin ferrule a pin holding two conductors takes; "not read"
  where the build ran no `cables_ok`, `NO_TERMINALS`), how it was landed (matched, declared, spare, unmodelled) and the
  rule that landed it; under it the cable's bridges (one core on two pins at a terminal: a link wire, and where its
  socket takes ferrules, the core and the link crimped in one twin ferrule), its spares (cut back and insulated at
  both ends), the optional pins it leaves open (with the sheet that says the part works so: the DM556T's ENA+), the
  needed pins another cable lands, and a mains cord's neutral where it has no `neutral=` (unmodelled).
- **Per part** a terminal table: each cabled port's pins in the part's order, what lands on each (cable, core, colour)
  and where that core comes from (destination addressing, as a control panel is wired: `drv_x.control PUL+` from
  `x_step core 1 BK`, `board.x_step S`), its net, and `-` where nothing lands, with why (unused, optional, the same
  node as a landed pin of its strip: `parts.landing.open_reason`). A pin holding two conductors says how
  (`wiring_ok`'s landed rule: a twin ferrule, or what its block takes).
- **The BOM's wiring rows** (`sundries`): each bridge's link wire, each twin ferrule, naming their pins (the fab
  pack's `bom.md` section "Wiring", `aicad.kernel.fab_bom`).
- **The harness's wires** (`harness_wires`): for `kernel.cable_export.harness`, each landed cable's connectors' pins
  (the port's pins in order, a junction's numbered), its cores to the real pins by number, its bridges as WireViz
  `loops` (two pins each, 0.4.1's `syntax.md`).

Pure Python: never imports OCP or `aicad.kernel`."""
from aicad.core.pins import needed, offered, pins_of
from aicad.electrics.landing import (  # noqa: F401 (re-exported)
    NEUTRAL_RULE,
    RAILS,
    LandedPin,
    open_reason,
    sheet_words,
)
from aicad.electrics.nets import port_label
from aicad.core.wording import md_cell as _cell
from aicad.core.part_fields import optional

FILE = "wiring.md"
NO_TERMINALS = "not read: no cables_ok (its records name each end's terminal)"
HOWS = ("matched", "declared", "spare", "unmodelled")
CABLE_COLUMNS = ("core", "colour", "from", "to", "terminal from", "terminal to", "how", "rule")
TERMINAL_COLUMNS = ("port", "pin", "role", "lands", "from", "net", "note")
NEUTRAL_NOTE = (f"{NEUTRAL_RULE}: its return is not checked; land it on the N terminals as the parts' sheets show, "
                f"or give the cord neutral=(a, b) and the returns returns=True")


def connector_name(port) -> str:
    """A port's connector name, its owner's path and its name, as `cables_ok` records a cable's ends (`port a`); the
    harness names a landed cable's connectors by their origin ports (`port_origin`: a forwarded port's terminal is
    its child's), as `wiring.md` does."""
    return f"{port.owner.path}.{port.name}"


def cable_label(cable) -> str:
    """A cable as `wiring.md` and the diagram name it: its path below the root (`x_step`)."""
    return (getattr(cable, "path", None) or "cable").split(".", 1)[-1]


def term_text(t) -> str:
    return f"{port_label(t.port)} {t.pin.name}"


def _core_name(ld, c) -> str:
    return f"{cable_label(ld.cable)} core {c.number}" + (f" {c.color}" if c.color else "")


def _end_cell(terms) -> str:
    if not terms:
        return "-"
    port = port_label(terms[0].port)
    names = ", ".join(t.pin.name for t in terms)
    return f"{port} {names}" + (" (bridged)" if len(terms) > 1 else "")


class Index:
    """What the writers read of `nets` (a `Nets`, its `landings`), indexed once: the cabled ports in tree order (each
    cable's ends, then the ports its cores land on: a cord's earth core's `pe=` ports), each port's pins (a junction's numbered, as landed), and which ports are junctions."""

    def __init__(self, nets):
        self.nets = nets
        self.landings = nets.landings
        self.ports: list = []  # origins, in the order met: each cable's ends, then the ports its cores land on
        seen, landed = set(), {}
        for ld in self.landings:  # (a cord's earth core lands on the ports its pe= names: psu.fg, governor.pe)
            for c in ld.cores:
                for s in (0, 1):
                    for t in c.at(s):
                        landed.setdefault(id(t.port), set()).add(t.pin.name)
            for origin in (*ld.ends, *(t.port for c in ld.cores for s in (0, 1) for t in c.at(s))):
                if id(origin) not in seen:
                    seen.add(id(origin))
                    self.ports.append(origin)
        self.optional: dict = {}  # key -> the first landing that leaves it open, optional (`Landing.optional_open`)
        for ld in self.landings:
            for _, t in ld.optional_open:
                self.optional.setdefault(t.key, ld)
        self._names: dict = {}
        self.junction: set = set()
        for origin in self.ports:
            pins = pins_of(origin)
            if pins:
                self._names[id(origin)] = tuple(p.name for p in pins)
                continue
            got = landed.get(id(origin), set())
            if not got:
                self._names[id(origin)] = ()
                continue
            self.junction.add(id(origin))
            n = getattr(getattr(origin, "hardware", None), "pins", None)
            top = max((int(x) for x in got if x.isdigit()), default=0)
            n = n if isinstance(n, int) and not isinstance(n, bool) and n >= top else top
            self._names[id(origin)] = tuple(str(i) for i in range(1, n + 1))

    def names(self, origin) -> tuple:
        """The port's pin names in its part's order (a junction's "1" to "n"; a port no cable ends at, a cord's
        earth's `pe=` port, its own pins)."""
        found = self._names.get(id(origin))
        if found is None:
            found = self._names[id(origin)] = tuple(p.name for p in pins_of(origin))
        return found

    def number(self, t) -> int | None:
        """A term's pin number on its connector (1 first), None where the port does not list it."""
        names = self.names(t.port)
        return names.index(t.pin.name) + 1 if t.pin.name in names else None

    def pin(self, origin, name):
        return next((p for p in pins_of(origin) if p.name == name), None)


def _twin(nets, key) -> str | None:
    """What `wiring_ok`'s landed rule says of the conductors on pin `key` (a twin ferrule, a block's per-pole limit),
    None where it holds one."""
    from aicad.electrics.wiring_ok import analysis, pin_conductors

    an = analysis(nets)
    if an.count.get(key, 0) < 2:
        return None
    problem, note = pin_conductors(key, an)
    return note or problem


def twin_ferrule(nets, key) -> str | None:
    """The twin ferrule pin `key` takes, where `wiring_ok`'s landed rule says it holds two conductors in one: its
    catalogue designation (`cable_data.TWIN_FERRULES`, by the conductors' section), else "a twin ferrule for 2 x
    S mm²" (S "its section unpublished" where a core's is); None where the rule names none (one conductor, or a fail)."""
    from aicad.cables.catalogue import TWIN_FERRULES
    from aicad.electrics.wiring_ok import analysis

    twin = analysis(nets).twins.get(key)
    if twin is None or twin.problem is not None:
        return None
    if None in twin.sections:
        return "a twin ferrule for its two conductors (a section unpublished)"
    mm2 = twin.sections[0]
    found = next((name for mm, (name, _, _) in TWIN_FERRULES.items() if abs(mm - mm2) < 1e-9), None)
    return found or f"a twin ferrule for 2 x {mm2:g}mm²"


def _links_text(core, end) -> str:
    """A bridge's link wires as the daisy chain they are: `P1 to P2, P2 to P3`."""
    return ", ".join(f"{a.pin.name} to {b.pin.name}" for a, b in core.links(end))


LINK = 30  # mm: a bridge's link wire, cut to join adjacent terminals (typical)


def sundries(nets) -> list:
    """The BOM's wiring rows, read from the landings: per bridge a link wire of its cable's core
    section (`LINK` mm cut), per pin `wiring_ok`'s landed rule says holds two conductors in a twin ferrule one twin
    ferrule; `[(kind, designation, qty, used on, source, note)]`, kind "stock" (a link wire) or "bought" (a twin
    ferrule), each used-on naming its pins, in the landings' order."""
    from aicad.cables.catalogue import TWIN_FERRULES

    links: dict = {}  # section text -> [qty, [where], [cable specs]]
    for ld in nets.landings:
        mm = ld.cable.spec.mm2
        sec = f"{mm.value:g}mm²" if mm is not None else "its core's section (unpublished)"
        for c, end in ld.bridges:
            terms = c.at(end)
            got = links.setdefault(sec, [0, [], []])
            got[0] += len(c.links(end))
            got[1].append(f"{port_label(terms[0].port)} {_links_text(c, end)}")
            if ld.cable.spec.name not in got[2]:
                got[2].append(ld.cable.spec.name)
    out = []
    for sec, (n, where, specs) in links.items():
        out.append(("stock", f"link wire {sec}, {LINK}mm", n, ", ".join(where),
                    f"derived: the landings' bridges (wiring.md); the core section of {', '.join(specs)}",
                    f"{LINK}mm cut to join adjacent terminals (typical), stripped both ends; where a "
                    f"terminal holding two conductors takes ferrules, both crimped in one twin ferrule"))
    twins: dict = {}  # designation -> [qty, [where]]
    seen = set()
    for ld in nets.landings:
        for c in ld.cores:
            for end in (0, 1):
                for t in c.at(end):
                    if (id(t.port), t.pin.name) in seen:
                        continue
                    seen.add((id(t.port), t.pin.name))
                    name = twin_ferrule(nets, t.key)
                    if name is None:
                        continue
                    got = twins.setdefault(name, [0, []])
                    got[0] += 1
                    got[1].append(term_text(t))
    rows = {name: (maker, src) for name, maker, src in TWIN_FERRULES.values()}
    for name, (n, where) in twins.items():
        maker, src = rows.get(name, (None, None))
        out.append(("bought", f"{name} twin ferrule ({maker})" if maker else name, n, ", ".join(where),
                    (f"{src.url} ({src})" if src.url else str(src)) if src is not None else
                    "not in aicad's catalogue: pick one by its maker's table for the two conductors",
                    "a pin holding two conductors (wiring_ok's landed rule): both crimped in one, in place of the "
                    "two single ferrules the cut list counts there"))
    return out


# ---- the harness ---------------------------------------------------------------------------------------------------

def harness_wires(ld, index: Index) -> dict | None:
    """A landed cable's wires for the harness, None where nothing of it lands (W1's unpinned runs keep the old
    straight-through drawing): `{"ends": (connector a, connector b), "pins": {connector: its pin names}, "wires":
    [(core, (connector, pin number) or None at end a, at end b)], "loops": {connector: [[p, q], ...]}, "notes":
    [...]}`, each connector named by its origin port (`connector_name`); an end with no pins has no entry in `pins`
    (drawn straight through). A bridged core lands on its first pin, its others loops from it; a cord's earth core
    (`pe=`) on the ports it names."""
    if ld.how == "unpinned" or not any(c.a or c.b for c in ld.cores):
        return None
    wires, loops, notes, pins = [], {}, [], {}
    for s, o in enumerate(ld.ends):
        if index.names(o) and s not in ld.unpinned:
            pins[connector_name(o)] = index.names(o)
    for c in ld.cores:
        if c.spare:
            notes.append(f"core {c.number}{' ' + c.color if c.color else ''} spare: cut back and insulated at both ends")
            continue
        at = [None, None]
        for s in (0, 1):
            got = [(t.port, index.number(t)) for t in c.at(s)]
            got = [(port, n) for port, n in got if n is not None]
            if not got:
                continue
            name = connector_name(got[0][0])
            pins.setdefault(name, index.names(got[0][0]))
            at[s] = (name, got[0][1])
            for (_, p), (_, q) in zip(got, got[1:]):
                if [p, q] not in loops.setdefault(name, []):
                    loops[name].append([p, q])
        if c.how == "unmodelled":
            notes.append(f"core {c.number}{' ' + c.color if c.color else ''}: {NEUTRAL_RULE}")
        if at != [None, None]:
            wires.append((c.number, at[0], at[1]))
    return {"ends": tuple(connector_name(p) for p in ld.ends), "pins": pins, "wires": wires, "loops": loops,
            "notes": notes}


# ---- wiring.md ----------------------------------------------------------------------------------------------------

def _open_text(ld, end, t, index) -> str:
    """Why an optional pin `t` this cable leaves open is open (`open_reason`), as `wiring.md`'s "Open:" note says it."""
    kind, text = open_reason(t, index.landings, on=(ld, end))
    if kind == "neutral":
        return NEUTRAL_NOTE
    if kind == "contact":
        return f"{text}, so its {t.pin.role.upper()} contact is not used"
    if kind == "offered":
        return "a rail its part offers, not needed by what lands here"
    if kind == "far_open" and text.startswith("its pair"):
        return f"{text}, so it is not wired"
    if kind in ("far_open", "optional"):
        return "optional on this cable (what it pairs with at the other end may stay unconnected)"
    return text


def _bridge_text(ld, c, end, index) -> str:
    terms = c.at(end)
    port = port_label(terms[0].port)
    names = [t.pin.name for t in terms]
    pins = " and ".join(names) if len(names) == 2 else ", ".join(names[:-1]) + f" and {names[-1]}"
    link = "a link wire from" if len(names) == 2 else f"{len(names) - 1} link wires,"
    said = f"{pins} bridged at {port} ({_core_name(ld, c)} on {names[0]}): {link} {_links_text(c, end)}"
    twins = [_twin(index.nets, a.key) for a, _ in c.links(end)]
    if None in twins:
        rest = "" if len(names) == 2 else f"; {' and '.join(names[1:-1])} {'holds' if len(names) == 3 else 'hold'} 2, " \
                                          f"both links"
        twins = [f"{names[0]} holds 2 conductors, the core and the link{rest}: {port}'s terminal is not modelled (no "
                 f"Socket), so crimp both in one twin ferrule where it takes ferrules"]
    return "; ".join((said, *twins))


def _terminal_cell(index, terms, named: str, unread: bool) -> str:
    """A core's terminal at one end: "-" where it lands nothing there, the twin ferrule its pin takes where the pin
    holds two conductors (`twin_ferrule`: one for both, not the record's single one), else the record's (blank: not
    read)."""
    if not terms:
        return "-"
    twin = twin_ferrule(index.nets, terms[0].key)
    if twin is not None:
        return f"{twin} (twin ferrule: two conductors on {terms[0].pin.name})"
    return " " if unread else (named or "none")


def _cable_section(ld, index, terminals: dict) -> list:
    cable = ld.cable
    spec = cable.spec
    unread = terminals is None  # the build ran no cables_ok: its records name no terminal
    ta, tb = ("", "") if unread else terminals.get(cable.path, ("", ""))
    a, b = (port_label(o) for o in ld.ends)
    said = (f"; terminals {NO_TERMINALS}" if unread else f"; terminals: {a} {ta or 'none'}, {b} {tb or 'none'}")
    lines = [f"### `{cable_label(cable)}`: {a} to {b}", "",
             f"{spec.name}, {spec.cores} core{'s' if spec.cores != 1 else ''}, {ld.how}"
             + (said if ld.how != "unpinned" else
                ": neither end has pins (no pins=, no power=), so nothing is landed: wire it as its ends' parts "
                "say"), ""]
    if ld.how == "unpinned":
        return lines
    lines += ["| " + " | ".join(CABLE_COLUMNS) + " |", "|" + "---|" * len(CABLE_COLUMNS)]
    for c in ld.cores:
        if c.spare:
            row = (c.number, c.color or "-", "-", "-", "-", "-", "spare", "cut back and insulate at both ends")
        else:
            row = (c.number, c.color or "-", _end_cell(c.a), _end_cell(c.b),
                   _terminal_cell(index, c.a, ta, unread), _terminal_cell(index, c.b, tb, unread), c.how, c.rule)
        lines.append("| " + " | ".join(_cell(x) for x in row) + " |")
    notes = []
    if ld.refusal:
        notes.append(f"Refused: {ld.refusal}")
    for c, end in ld.bridges:
        notes.append(f"Bridged: {_bridge_text(ld, c, end, index)}.")
    for c in ld.spares:
        notes.append(f"Spare: core {c.number}{' ' + c.color if c.color else ''}: cut back and insulate at both ends.")
    for c in ld.unmodelled:
        on = _end_cell(c.a if c.a else c.b) if (c.a or c.b) else "no pin in the model"
        notes.append(f"Unmodelled: core {c.number}{' ' + c.color if c.color else ''} (on {on}): {NEUTRAL_NOTE}.")
    by_port: dict = {}
    for end, t in ld.optional_open:
        by_port.setdefault((end, id(t.port)), []).append(t)
    for (end, _), terms in by_port.items():
        for t in terms:
            if index.landings.at(t.key):  # fab gaps 2026-11-07: an optional pin another cable lands (a coil's A2)
                notes.append(f"Landed by another cable: {term_text(t)} (at {port_label(t.port)}).")
                continue
            names = [t.pin.name]
            if t.pin.open_ok and t.pin.net:  # an opto's pair: ENA+ and ENA- said once
                names = [x.name for x in pins_of(t.port) if x.open_ok and x.net == t.pin.net]
                if names and names[0] != t.pin.name:
                    continue
            notes.append(f"Open: {'/'.join(names)} at {port_label(t.port)}: {_open_text(ld, end, t, index)}.")
    short = {x.key for pa, pb, _ in ld.short for x in (*pa, *pb)}
    for end, t in ld.open:
        if t.key in short:
            notes.append(f"Short: {term_text(t)}: the cable has no core left for it (wiring_ok's cores rule).")
        elif index.landings.at(t.key) or any(index.landings.at((t.port, p.name)) for p in pins_of(t.port)
                                              if t.pin.role in RAILS and p.role == t.pin.role):
            notes.append(f"Landed by another cable: {term_text(t)} (at {port_label(t.port)}).")
        elif t.pin.role == "N":
            notes.append(f"Unmodelled: {term_text(t)}: {NEUTRAL_NOTE}.")
        else:
            notes.append(f"Not landed: {term_text(t)} is needed and no cable lands it (wiring_ok's landed rule).")
    if notes:
        lines += [""] + [f"- {n}" for n in notes]
    lines.append("")
    return lines


def _role(pin) -> str:
    return pin.role + (f" {pin.net}" if pin.net and pin.role not in RAILS and pin.net != pin.name else "")


def _nothing(origin, name, index, junction: bool) -> str:
    """A terminal-table note for a pin nothing lands on (`open_reason`), a junction's "spare terminal"."""
    if junction:
        return "spare terminal"
    pin = index.pin(origin, name)
    if pin is None:
        return " "
    kind, text = open_reason(LandedPin(origin, pin, needed(origin, pin), offered(origin, pin)), index.landings)
    if kind in ("unused", "node"):
        return text
    if kind == "contact":
        return f"not used: {text}"
    if kind in ("open_ok", "offered"):
        return f"open, optional: {text}"
    if kind == "optional":
        return "open, optional"
    if kind == "far_open":
        ld = index.optional.get((origin, name))
        return f"open, optional on {cable_label(ld.cable)}: {text}" if ld is not None else f"open, optional: {text}"
    return f"open{', needed' if kind == 'needed' else ''}: {text}"


def _part_label(origin) -> str:
    return port_label(origin).rpartition(".")[0] or port_label(origin)


def _terminal_sections(index) -> list:
    parts: dict = {}
    for origin in index.ports:
        if not index.names(origin):
            continue
        parts.setdefault(_part_label(origin), []).append(origin)
    lines = []
    for part, ports in parts.items():
        owner = getattr(ports[0], "owner", None)
        what = getattr(optional(owner, "spec"), "name", None) or type(owner).__name__
        lines += [f"### `{part}` ({what})", "", "| " + " | ".join(TERMINAL_COLUMNS) + " |",
                  "|" + "---|" * len(TERMINAL_COLUMNS)]
        for origin in ports:
            junction = id(origin) in index.junction
            for name in index.names(origin):
                key = (origin, name)
                pin = index.pin(origin, name)
                role = _role(pin) if pin is not None else "junction"
                there = index.landings.at(key)
                net = index.nets.of(key)
                if not there:
                    lines.append("| " + " | ".join(_cell(x) for x in (
                        origin.name, name, role, "-", "-", net.name if net is not None else "-",
                        _nothing(origin, name, index, junction))) + " |")
                    continue
                twin = _twin(index.nets, key)
                for i, (ld, c, end) in enumerate(there):
                    far = c.at(1 - end)
                    here = c.at(end)
                    note = []
                    if len(here) > 1:
                        others = [t.pin.name for t in here if t.pin.name != name]
                        note.append(f"bridged with {', '.join(others)} (a link wire)")
                    if c.how == "unmodelled":
                        note.append(NEUTRAL_RULE)
                    if twin and i == 0:
                        note.append(twin)
                    why = ("no pins there" if 1 - end in ld.unpinned else
                           "unmodelled (W4's single-line mains)" if c.how == "unmodelled" else "declared None")
                    src = _end_cell(far) if far else f"- (not landed at {port_label(ld.ends[1 - end])}: {why})"
                    lines.append("| " + " | ".join(_cell(x) for x in (
                        origin.name, name, role, _core_name(ld, c), src, net.name if net is not None else "-",
                        "; ".join(note) or " ")) + " |")
        lines.append("")
    return lines


def wiring_md(root: str, nets, terminals: dict | None = None) -> str:
    """`wiring.md` of the machine `root` (its path) from its `nets` (`Nets`, carrying the `Landings`), `terminals`
    `{cable path: (terminal at end a, at end b)}` as the cables' records name them (a cable not in it: none); None
    where the build ran no `cables_ok` (the terminal cells blank, each cable saying so: `NO_TERMINALS`)."""
    index = Index(nets)
    lines = [f"# Wiring of {root}", "",
             "Every cable's cores on its ends' pins, read from the checked model's landings (`wiring_ok`): matched by "
             "role (plus to plus, a step output to a step input, a switch's contact to an input) or declared by "
             "`wiring=`. A pin is `part.port pin`, as printed on the part; a net is named by its source pin. Then "
             "each part's terminals, each pin with what lands on it and where that core comes from: wire from these "
             "tables, check each against the parts' sheets.", "", "## Cables", ""]
    for ld in index.landings:
        lines += _cable_section(ld, index, terminals)
    lines += ["## Terminals", "",
              "Each cabled port's pins in the order its part prints them: what lands there (cable, core, colour) and "
              "where that core comes from (its other end: destination addressing); `-` where nothing lands, and why.",
              ""]
    lines += _terminal_sections(index)
    return "\n".join(lines).rstrip("\n") + "\n"


def parse_tables(text: str) -> dict:
    """`{"cables": {cable: [row dict]}, "terminals": {part: [row dict]}}` read back from a `wiring.md` (its tests and
    the wiring diagram's): each table row by its columns."""
    out = {"cables": {}, "terminals": {}}
    section, name, head = None, None, None
    for line in text.splitlines():
        if line.startswith("## "):
            section = {"## Cables": "cables", "## Terminals": "terminals"}.get(line.strip())
            continue
        if line.startswith("### `"):
            name = line[5:].split("`", 1)[0]
            head = None
            if section is not None:
                out[section].setdefault(name, [])
            continue
        if not line.startswith("|") or section is None or name is None:
            continue
        cells = [c.strip().replace("\\|", "|") for c in line.strip().strip("|").split(" | ")]
        if head is None:
            head = cells
            continue
        if set(line.replace("|", "").strip()) <= {"-"}:
            continue
        out[section][name].append(dict(zip(head, cells)))
    return out


__all__ = ["FILE", "Index", "harness_wires", "parse_tables", "sundries", "twin_ferrule", "wiring_md"]
