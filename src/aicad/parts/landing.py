"""Cores on pins (W5 spec §2): which core of a cable lands on which pin at each of its ends, its `Landing`, found once
per build for every cable below a root (`landings(root)`, kept by a check run as the circuit walk is:
`aicad.kernel.measure.landings_for`) and read by the nets, `wiring_ok` and the outputs.

- **Ends.** Each end's port is followed down to the port it forwards (`port_origin`); a pin is keyed on
  `(origin port, pin.name)` (a `Term`). Its pins are `pins_of(end port)` (declared, else derived from its Power), and
  which of them a cable must land is `needed(end port, pin)`. An `unused` pin is never landed. A port's pins of one
  rail role (`+`, `-`, `L`, `N`, `PE`) are one node inside it (an LRS strip's three V+): one core lands the group, on
  its pin with the fewest cores so far (the cables below the root in tree order spread over a strip).
- **Matched** (no `wiring=`), the pairs in this order, each pin in one pair:
  1. same role and net: a rail role to the same role, a `coil` to the `coil` of its net;
  2. a signal: an `out` to an `in` or `in+` of its net (a pin with net None, a derived one, takes any single signal
     pin of the other direction), only where each is the other's one candidate; an `in+`'s `in-` takes the output
     end's `-` (common cathode: one core, bridged at the input end onto every such `in-`: the DLC32's G on the
     DM556T's PUL- and DIR-);
  3. a contact to an input: the switch's wired contact (`no` or `nc`, `needed`) to the `in`, its `com` to the
     input end's `-`.
  The pairs that take a needed pin come first, in end a's pin order, then the optional ones (a header's 5V, an ENA:
  `needed` takes a signal on net "enable" as optional, since a driver runs with its ENA open),
  each only while cores remain (an optional pair whose `in-` needs a common core of its own takes two). A stock lead's
  `pins` (LEAD_17HS19's A+ A- B+ B-) fix which core is which; a cable with an earth core (`earth=True`, a `4G`) keeps it
  (its `GNYE` colour, else its last core) for a `PE` pair or its `pe=` ports. Cores left over are spares. A DC pair
  (W3 Decision 7) falls out: a 4-core cable on two-pin DC ports lands one pair, two spare.
- **Declared** (`Cable(wiring=, spare=)`, checked at the cable's line, `cables.WiringError`): each core on the pins
  named, a tuple at one end a bridge, None that end not landed.
- **Junctions.** A `Terminal` port where one cable ends (its `ends[1]`) and the next starts (`ends[0]`) carries pins
  named by its own `pins=` where it declares them, else `"1"` to `"n"` (n its terminal's `pins`, else the first
  cable's cores). The first cable lands core i on pin i (each pin takes the role and net of what lands on it at the
  cable's other end); the next cable is matched against those pins as landed, so a net runs through.
- **An unpinned end** (a port with no pins, no Power, not a junction: W1's tray) is left unlanded; the other end's
  needed pins take the cores. Neither end pinned: an empty landing (`how` "unpinned").

What cannot be landed is text, never raised at record time: `Landing.refusal` (a needed pin left over, a pin with two
candidates, a declared name a junction does not carry, more cores than a junction's pins), naming the pins and a
`wiring=` that would land them, raised by the checks that read it (`Landing.check()`, `bad-wiring` at the cable's
line). Needed pins no core lands on are `Landing.open`; needed pairs the cable had no core left for `Landing.short`
(the `cores` rule's, W5 spec §4).

Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass, replace

from aicad.core.part import port_origin
from aicad.core.pins import Pin, needed, pins_of

RAILS = ("+", "-", "L", "N", "PE")
EARTH_COLORS = ("GNYE", "GN/YE", "GN-YE", "GNYL", "YEGN", "GY/GN", "GREEN/YELLOW", "GREEN-YELLOW")


@dataclass(frozen=True)
class Term:
    """One pin a core lands on: `port` its end's origin port (`port_origin`), `pin` the `Pin`, `needed` whether a
    cable to it must land it. `key` is the node the nets read, `(port, pin.name)`."""

    port: object
    pin: Pin
    needed: bool = True

    @property
    def key(self) -> tuple:
        return self.port, self.pin.name

    def __str__(self) -> str:
        return f"{_label(self.port)} {self.pin.name}"

    __repr__ = __str__


@dataclass(frozen=True)
class Core:
    """One core of a landing: `number` (1 to the cable's cores), `color` its spec's colour (None: unnumbered), `a` and
    `b` the `Term`s it lands on at each end (two or more: a bridge at that terminal; none: not landed), `how`
    "matched", "declared" or "spare", `rule` the rule that landed it ("1 same role", "1 same net", "2 signal", "2
    common cathode", "3 contact", "3 contact common", "junction", "earth (pe=)", "declared"; "spare")."""

    number: int
    color: str | None
    a: tuple = ()
    b: tuple = ()
    how: str = "spare"
    rule: str = "spare"

    @property
    def spare(self) -> bool:
        return self.how == "spare"

    def at(self, end: int) -> tuple:
        return self.a if end == 0 else self.b

    @property
    def name(self) -> str:
        return f"core {self.number}" + (f" {self.color}" if self.color else "")


@dataclass(frozen=True)
class Landing:
    """A cable's cores on its ends' pins (W5 spec §2). `cable`; `ends` its two ends' origin ports; `how` "matched"
    (no `wiring=`), "declared" or "unpinned" (neither end has pins: nothing to land); `cores` one `Core` per core, in
    core order (empty when unpinned); `refusal` the text of what cannot be landed (None: all landed), raised by
    `check()`; `open` `((end, Term), ...)` the needed pins (one per rail group) no core lands on; `short` the needed
    pairs no core was left for, `((a Terms), (b Terms), rule)`; `needs` the cores its needed pairs take; `junction`
    per end whether it is a junction; `unpinned` the ends left unlanded for want of pins."""

    cable: object
    ends: tuple
    how: str
    cores: tuple = ()
    refusal: str | None = None
    open: tuple = ()
    short: tuple = ()
    needs: int = 0
    junction: tuple = (False, False)
    unpinned: tuple = ()

    @property
    def landed(self) -> tuple:
        return tuple(c for c in self.cores if not c.spare)

    @property
    def spares(self) -> tuple:
        return tuple(c for c in self.cores if c.spare)

    @property
    def bridges(self) -> tuple:
        """`((core, end), ...)`: each core that lands on two or more pins at an end."""
        return tuple((c, e) for c in self.cores for e in (0, 1) if len(c.at(e)) > 1)

    def core(self, number: int) -> Core:
        return self.cores[number - 1]

    def on(self, end: int, key: tuple) -> tuple:
        """The cores landed on the pin keyed `key` (`(origin port, pin name)`) at `end`."""
        return tuple(c for c in self.cores if any(t.key == key for t in c.at(end)))

    def check(self) -> None:
        """Raise the refusal as `bad-wiring` at the cable's line (`cables.WiringError`); nothing when landed."""
        if self.refusal is not None:
            from aicad.parts.cables import WiringError

            raise WiringError(self.refusal, source=getattr(self.cable, "source", None))


def _label(port) -> str:
    return str(port).split(".", 1)[-1]


def _cable_label(cable) -> str:
    path = getattr(cable, "path", None) or "the cable"
    return path.split(".", 1)[-1]


# ---- an end's pins -----------------------------------------------------------------------------------------------

@dataclass(eq=False)
class _Group:
    """A set of interchangeable terms at one end: a rail role's pins on one port (one node), else one pin."""

    terms: list
    index: int  # the first pin's place in the end's order

    @property
    def role(self) -> str:
        return self.terms[0].pin.role

    @property
    def net(self):
        return self.terms[0].pin.net

    @property
    def needed(self) -> bool:
        return any(t.needed for t in self.terms)

    def text(self) -> str:
        names = "/".join(t.pin.name for t in self.terms)
        pin = self.terms[0].pin
        what = pin.role if pin.net is None or pin.role in RAILS else f"{pin.role} {pin.net}"
        return f"{_label(self.terms[0].port)} {names} ({what})"


def _groups(terms, rails_join: bool = True) -> list:
    """An end's groups in its pin order: a port's pins of one rail role one group (`rails_join`; a junction's pins
    are each their own), every other pin its own; `unused` pins none."""
    out, rails = [], {}
    for i, t in enumerate(terms):
        if t.pin.role == "unused":
            continue
        if t.pin.role in RAILS and rails_join:
            g = rails.get(t.pin.role)
            if g is None:
                g = rails[t.pin.role] = _Group([], i)
                out.append(g)
            g.terms.append(t)
        else:
            out.append(_Group([t], i))
    return out


def _pick(group: _Group, use: dict) -> Term:
    """The pin of `group` with the fewest cores landed so far (the cables before it), the first on a tie."""
    return min(group.terms, key=lambda t: (use.get(t.key, 0), group.terms.index(t)))


def _image(template: Term, port, name: str) -> Term:
    """Junction pin `name` of `port` carrying what `template` (the pin at the cable's other end) is."""
    pin = replace(template.pin, name=name, firmware=None,
                  source=f"a junction pin: as landed from {_label(template.port)} {template.pin.name}")
    return Term(port, pin, template.needed)


# ---- the matched pairs -------------------------------------------------------------------------------------------

@dataclass(eq=False)
class _Pair:
    a: list  # Terms at end a
    b: list
    rule: str
    needed: bool
    index: int  # its place: end a's pin order
    parents: list = None  # [(side, Term, parent _Pair)]: the in- pins it bridges (a common cathode)


def _compat(x, y) -> bool:
    return x.net is None or y.net is None or x.net == y.net


def _pairs(A: list, B: list, use: dict):
    """The matched pairs between two ends' groups (rules 1 to 3): `(pairs, ambiguous, left)`, `ambiguous`
    `[(group, [candidate groups])]` (a pin with two or more candidates), `left` `[(side, group)]` the needed groups with
    no pin to pair with (and named in no ambiguity). Symmetric under swapping `A` and `B` (mirrored)."""
    sides = (A, B)
    used = (set(), set())
    pairs, ambiguous = [], []

    def free(s, pred):
        return [g for g in sides[s] if id(g) not in used[s] and pred(g)]

    def pair(ga, gb, rule, sa=0):
        """A pair of group `ga` at side `sa` and `gb` at the other side."""
        ta, tb = _pick(ga, use), _pick(gb, use)
        used[sa].add(id(ga))
        used[1 - sa].add(id(gb))
        a, b = ([ta], [tb]) if sa == 0 else ([tb], [ta])
        ia = ga.index if sa == 0 else gb.index
        p = _Pair(a, b, rule, ga.needed or gb.needed, ia)
        pairs.append(p)
        return p

    # 1. same role and net
    for role in RAILS:
        ga, gb = free(0, lambda g: g.role == role), free(1, lambda g: g.role == role)
        if ga and gb:
            pair(ga[0], gb[0], "1 same role")
    for ga in free(0, lambda g: g.role == "coil"):
        gb = free(1, lambda g: g.role == "coil" and g.net == ga.net)
        if gb:
            pair(ga, gb[0], "1 same net")

    # 2. a signal: out to in or in+, each the other's one candidate
    cathodes = {0: [], 1: []}  # the out side -> [(in- group, its in+ pair)]
    found = []
    for s in (0, 1):
        outs = free(s, lambda g: g.role == "out")
        ins = free(1 - s, lambda g: g.role in ("in", "in+"))
        for o in outs:
            cands = [i for i in ins if _compat(o, i)]
            if len(cands) == 1 and [x for x in outs if _compat(x, cands[0])] == [o]:
                found.append((s, o, cands[0]))
            elif len(cands) > 1:
                ambiguous.append((o, cands))
        for i in ins:
            cands = [o for o in outs if _compat(o, i)]
            if len(cands) > 1 and not any(any(i is x for x in c) for _, c in ambiguous):
                ambiguous.append((i, cands))
    for s, o, i in found:
        p = pair(o, i, "2 signal", s)
        if i.role == "in+":
            minus = free(1 - s, lambda g: g.role == "in-" and g.net == i.net)
            if minus:
                used[1 - s].add(id(minus[0]))
                cathodes[s].append((minus[0], p))
    for s in (0, 1):
        if not cathodes[s]:
            continue
        ground = [g for g in sides[s] if g.role == "-"]
        if not ground:  # no return at the output's end: the in- pins stay, left over
            for g, _ in cathodes[s]:
                used[1 - s].discard(id(g))
            continue
        joined = [(_pick(g, use), parent) for g, parent in sorted(cathodes[s], key=lambda x: x[0].index)]
        existing = next((p for p in pairs if p.rule == "1 same role" and (p.a if s == 0 else p.b)[0].pin.role == "-"
                         and (p.a if s == 0 else p.b)[0] in ground[0].terms), None)
        if existing is not None:  # the - already pairs with a -: the in- pins bridge onto its far pin
            existing.parents = (existing.parents or []) + [(1 - s, t, parent) for t, parent in joined]
            continue
        t = _pick(ground[0], use)
        used[s].add(id(ground[0]))
        a, b = ([t], []) if s == 0 else ([], [t])
        p = _Pair(a, b, "2 common cathode", any(parent.needed for _, parent in joined),
                  ground[0].index if s == 0 else min(parent.index for _, parent in joined),
                  [(1 - s, t2, parent) for t2, parent in joined])
        pairs.append(p)

    # 3. a contact to an input: the wired contact to in, com to the input end's -
    for s in (0, 1):
        wired = free(s, lambda g: g.role in ("no", "nc") and g.needed)
        ins = free(1 - s, lambda g: g.role == "in")
        for w in wired:
            cands = [i for i in ins if _compat(w, i)]
            back = [x for x in wired if cands and _compat(x, cands[0])]
            if len(cands) != 1 or back != [w]:
                if len(cands) > 1:
                    ambiguous.append((w, cands))
                continue
            pair(w, cands[0], "3 contact", s)
            com = free(s, lambda g: g.role == "com")
            ground = free(1 - s, lambda g: g.role == "-")
            if len(com) == 1 and ground:
                pair(com[0], ground[0], "3 contact common", s)
            elif len(com) > 1 and ground:
                ambiguous.append((ground[0], com))
        for i in ins:
            cands = [w for w in wired if _compat(w, i)]
            if len(cands) > 1 and id(i) not in used[1 - s] and not any(any(i is x for x in c) for _, c in ambiguous):
                ambiguous.append((i, cands))
    named = {id(g) for g, c in ambiguous} | {id(x) for _, c in ambiguous for x in c}
    left = [(s, g) for s in (0, 1) for g in sides[s] if id(g) not in used[s] and g.needed and id(g) not in named]
    return pairs, ambiguous, left


# ---- cores --------------------------------------------------------------------------------------------------------

def earth_core(spec) -> int | None:
    """The number of `spec`'s protective-earth core (its green-yellow colour, else its last core), None when it has
    none (`loaded_cores() == cores`)."""
    if spec.loaded_cores() >= spec.cores:
        return None
    colors = [c.strip().upper() for c in spec.colors]
    hit = next((i for i, c in enumerate(colors) if c in EARTH_COLORS), None)
    return (hit if hit is not None else spec.cores - 1) + 1


def _color(spec, number: int):
    return spec.colors[number - 1] if spec.colors and number <= len(spec.colors) else None


def _lead_core(spec, terms) -> int | None:
    """The core a stock lead's own `pins` give the pair landing `terms` (a pin whose net, or name, it names)."""
    for i, name in enumerate(spec.pins):
        if any(name in (t.pin.net, t.pin.name) for t in terms):
            return i + 1
    return None


def _number(pairs: list, spec, reserved: set):
    """Give the pairs cores: needed pairs first, in end a's order, then the optional ones while cores remain (an
    optional pair whose `in-` needs a common-cathode core not yet landed takes two, or none). `(landed [(number,
    pair)], short [pair])`; a stock lead's `pins` fix cores; an earth core goes only to a PE pair, and a PE pair takes it
    first."""
    earth = earth_core(spec)
    free = [k for k in range(1, spec.cores + 1) if k not in reserved]
    fixed = {}
    if spec.pins:
        for p in pairs:
            k = _lead_core(spec, [*p.a, *p.b])
            if k is not None and k in free and k not in fixed.values():
                fixed[id(p)] = k
    claimed = set(fixed.values())

    def take(p):
        if id(p) in fixed:
            free.remove(fixed[id(p)])
            return fixed[id(p)]
        pe = any(t.pin.role == "PE" for t in (*p.a, *p.b))
        open_ = [k for k in free if k not in claimed]
        ok = [k for k in open_ if (k == earth) == pe] or (open_ if pe else [])
        if not ok:
            return None
        free.remove(ok[0])
        return ok[0]

    def cathode_of(p):
        return next((c for c in pairs if c.rule == "2 common cathode" and any(par is p for _, _, par in c.parents)),
                    None)

    landed, short, done = [], [], set()
    for p in sorted((p for p in pairs if p.needed), key=lambda p: p.index):
        k = take(p)
        if k is None:
            short.append(p)
        else:
            landed.append((k, p))
        done.add(id(p))
    for p in sorted((p for p in pairs if not p.needed), key=lambda p: p.index):
        if id(p) in done or p.rule == "2 common cathode":
            continue  # an optional common cathode lands with the first optional pair that needs it
        c = cathode_of(p)
        group = [p] + ([c] if c is not None and id(c) not in done else [])
        before = list(free)
        ks = [take(q) for q in group]
        if None in ks:
            free[:] = before
            continue
        for k, q in zip(ks, group):
            landed.append((k, q))
            done.add(id(q))
    return landed, short


def _cathode_terms(p: _Pair, landed_ids: set, short_ids: set) -> tuple:
    """A pair's sides with its common-cathode `in-` pins whose in+ pair landed (or is short: still needed)."""
    a, b = list(p.a), list(p.b)
    for side, t, parent in p.parents or ():
        if id(parent) in landed_ids or id(parent) in short_ids:
            (a if side == 0 else b).append(t)
    return tuple(a), tuple(b)


# ---- the text of a refusal ----------------------------------------------------------------------------------------

def _end_text(terms) -> str:
    names = [t.pin.name for t in terms]
    if not names:
        return "None"
    return f"\"{names[0]}\"" if len(names) == 1 else "(" + ", ".join(f"\"{n}\"" for n in names) + ")"


def wiring_text(entries: list, cores: int, earth: int | None = None) -> str:
    """`wiring={1: ("S", "PUL+"), ...}` (and `spare=(...)`) for `entries` `[(a Terms, b Terms)]`, numbered in turn
    from core 1, skipping the earth core."""
    numbers = [k for k in range(1, max(cores, len(entries) + (1 if earth else 0)) + 1) if k != earth]
    body = ", ".join(f"{k}: ({_end_text(a)}, {_end_text(b)})" for k, (a, b) in zip(numbers, entries))
    rest = [k for k in numbers[len(entries):] if k <= cores]
    spare = f", spare=({', '.join(map(str, rest))}{',' if len(rest) == 1 else ''})" if rest else ""
    more = f" (that is {len(entries)} cores: a cable with more)" if len(entries) > cores - (1 if earth else 0) else ""
    return f"wiring={{{body}}}{spare}{more}"


# ---- one cable ----------------------------------------------------------------------------------------------------

@dataclass
class _End:
    port: object  # the end's port as given
    origin: object
    kind: str  # "pinned", "virtual" (a junction's pins as landed), "raw" (a junction this cable lands first),
    # "unpinned"
    terms: tuple = ()
    names: tuple = ()  # a raw junction's pin names


def _land_one(cable, a: _End, b: _End, use: dict) -> Landing:
    spec = cable.spec
    ends = (a, b)
    earth = earth_core(spec)
    pe = getattr(cable, "pe", None)
    pe_terms = None
    if pe is not None and earth is not None:
        pe_terms = tuple(_pe_term(p) for p in pe)
    junction = tuple(e.kind in ("virtual", "raw") for e in ends)
    if a.kind not in ("pinned", "virtual") and b.kind not in ("pinned", "virtual"):
        if pe_terms is None:
            return Landing(cable, (a.origin, b.origin), "unpinned", junction=junction, unpinned=(0, 1))
    declared = getattr(cable, "wiring", None)
    if declared:
        return _declared(cable, ends, use, pe_terms, junction)
    return _matched(cable, ends, use, pe_terms, junction)


def _pe_term(port) -> Term:
    origin = port_origin(port)
    pin = next((p for p in pins_of(port) if p.role == "PE"), None) or Pin("PE", "PE", source="the port's earth")
    return Term(origin, pin, True)


def _drop_pe(terms, pe_terms) -> tuple:
    return tuple(t for t in terms if t.pin.role != "PE") if pe_terms is not None else tuple(terms)


def _matched(cable, ends, use, pe_terms, junction) -> Landing:
    spec = cable.spec
    earth = earth_core(spec)
    reserved = {earth} if pe_terms is not None else set()
    landable = [e.kind in ("pinned", "virtual") for e in ends]
    G = [_groups(_drop_pe(e.terms, pe_terms), e.kind == "pinned") if ok else [] for e, ok in zip(ends, landable)]
    problems = []
    if all(landable):
        pairs, ambiguous, left = _pairs(G[0], G[1], use)
    else:  # one end only: each of its needed groups takes a core, landed at a junction's pin i or not at all
        s = 0 if landable[0] else 1
        pairs, ambiguous, left = [], [], []
        for g in G[s]:
            if not g.needed:
                continue
            t = _pick(g, use)
            rule = "junction" if ends[1 - s].kind == "raw" else "unpinned end"
            pairs.append(_Pair([t] if s == 0 else [], [t] if s == 1 else [], rule, True, g.index))
    landed, short = _number(pairs, spec, reserved)
    landed_ids = {id(p) for _, p in landed}
    short_ids = {id(p) for p in short}
    cores = {}
    for k, p in landed:
        ta, tb = _cathode_terms(p, landed_ids, short_ids)
        cores[k] = [ta, tb, p.rule]
    if pe_terms is not None:
        cores[earth] = [(pe_terms[0],), (pe_terms[1],), "earth (pe=)"]
    for s, e in enumerate(ends):  # a raw junction: core k lands on its pin k
        if e.kind != "raw":
            continue
        for k, entry in cores.items():
            if entry[2] == "earth (pe=)":
                continue
            other = entry[1 - s]
            if k > len(e.names):
                problems.append(f"core {k} lands at {_label(other[0].port)} {other[0].pin.name}, but the junction "
                                f"{_label(e.origin)} has {len(e.names)} pins (1 to {len(e.names)}): a terminal with more "
                                f"pins, or fewer cores landed")
                continue
            entry[s] = (_image(other[0], e.origin, e.names[k - 1]),)
    made = []
    for k in range(1, spec.cores + 1):
        if k in cores:
            ta, tb, rule = cores[k]
            made.append(Core(k, _color(spec, k), tuple(ta), tuple(tb), "matched", rule))
        else:
            made.append(Core(k, _color(spec, k)))
    # what is open: needed groups (one per rail group) no core lands on
    open_ = _open(made, ends, G)
    for g, cands in ambiguous:
        problems.append(f"{g.text()} has {len(cands)} candidates at the other end: "
                        f"{', '.join(c.text() for c in cands)}")
    if left:
        problems.append("left over with no pin to land on at the other end: " +
                        ", ".join(g.text() for _, g in left))
        if any(g.role == "in-" for _, g in left):
            problems.append("an opto's in- returns to its output's - on the same port (common cathode): give the "
                            "output's port its - pin (its G, GND), or land the in- by wiring=")
    refusal = None
    if problems:
        entries = [(c.a, c.b) for c in made if not c.spare and c.rule != "earth (pe=)"]
        entries += [(_cathode_terms(p, landed_ids, short_ids)) for p in short]
        for g, cands in ambiguous:
            pick = (tuple(g.terms[:1]), tuple(cands[0].terms[:1]))
            side = next((s for s in (0, 1) if any(x is g for x in G[s])), 0)
            if not any(t in (*x, *y) for x, y in entries for t in (*pick[0], *pick[1])):
                entries.append(pick if side == 0 else (pick[1], pick[0]))
        la = [g for s, g in left if s == 0]
        lb = [g for s, g in left if s == 1]
        for i in range(max(len(la), len(lb))):
            ga = tuple(la[i].terms[:1]) if i < len(la) else ()
            gb = tuple(lb[i].terms[:1]) if i < len(lb) else ()
            entries.append((ga, gb))
        refusal = (f"{_cable_label(cable)}: its cores can't be matched to its ends' pins ({'; '.join(problems)}): "
                   f"declare them, Cable(..., {wiring_text(entries, spec.cores, earth if pe_terms is not None else None)})"
                   f" (each core's pin at end a, at end b; a tuple at one end a bridge; check each against the parts' "
                   f"sheets)")
    _count(made, use)
    return Landing(cable, tuple(e.origin for e in ends), "matched", tuple(made), refusal, open_,
                   tuple((tuple(p.a), tuple(p.b), p.rule) for p in short),
                   sum(1 for _, p in landed if p.needed) + len(short) + (1 if pe_terms is not None else 0),
                   junction, tuple(s for s, e in enumerate(ends) if e.kind == "unpinned"))


def _open(made, ends, G) -> tuple:
    keys = {(s, t.key) for c in made for s in (0, 1) for t in c.at(s)}
    out = []
    for s, groups in enumerate(G):
        if ends[s].kind not in ("pinned", "virtual"):
            continue
        for g in groups:
            if g.needed and not any((s, t.key) in keys for t in g.terms):
                out.append((s, g.terms[0]))
    return tuple(out)


def _count(made, use: dict) -> None:
    for c in made:
        for s in (0, 1):
            for t in c.at(s):
                use[t.key] = use.get(t.key, 0) + 1


def _declared(cable, ends, use, pe_terms, junction) -> Landing:
    spec = cable.spec
    earth = earth_core(spec)
    wiring = cable.wiring
    problems = []
    made = {}
    for k, names in wiring.items():
        resolved = [[], []]
        for s, e in enumerate(ends):
            if e.kind == "raw":
                continue
            for name in names[s]:
                if e.kind == "unpinned":
                    problems.append(f"core {k}: end {s}'s port {_label(e.origin)} has no pins to land {name!r} on "
                                    f"(no pins=, no power=): give its part's port pins=, or leave that end None")
                    continue
                t = next((t for t in e.terms if t.pin.name == name), None)
                if t is None:
                    names_there = ", ".join(x.pin.name for x in e.terms) or "none"
                    problems.append(f"core {k}: {_label(e.origin)} has no pin {name!r} (its pins: {names_there})")
                elif t.pin.role == "unused":
                    what = ("carries nothing (no core of the cable before it lands there)"
                            if e.kind == "virtual" else "is unused")
                    problems.append(f"core {k}: {_label(e.origin)} pin {name!r} {what}")
                else:
                    resolved[s].append(t)
        for s, e in enumerate(ends):
            if e.kind != "raw":
                continue
            far = resolved[1 - s]
            for name in names[s]:
                if name not in e.names:
                    problems.append(f"core {k}: the junction {_label(e.origin)} has pins "
                                    f"{', '.join(e.names)}, not {name!r}")
                    continue
                template = far[0] if far else Term(e.origin, Pin(name, "unused"), False)
                resolved[s].append(_image(template, e.origin, name))
        made[k] = Core(k, _color(spec, k), tuple(resolved[0]), tuple(resolved[1]), "declared", "declared")
    if pe_terms is not None:
        made[earth] = Core(earth, _color(spec, earth), (pe_terms[0],), (pe_terms[1],), "declared", "earth (pe=)")
    cores = tuple(made.get(k) or Core(k, _color(spec, k)) for k in range(1, spec.cores + 1))
    G = [_groups(_drop_pe(e.terms, pe_terms), e.kind == "pinned") if e.kind in ("pinned", "virtual") else []
         for e in ends]
    refusal = None
    if problems:
        refusal = f"{_cable_label(cable)}: its wiring= can't be landed: {'; '.join(problems)}"
    _count(cores, use)
    return Landing(cable, tuple(e.origin for e in ends), "declared", cores, refusal, _open(cores, ends, G), (),
                   len(wiring) + (1 if pe_terms is not None else 0), junction,
                   tuple(s for s, e in enumerate(ends) if e.kind == "unpinned"))


# ---- every cable below a root -------------------------------------------------------------------------------------

class Landings:
    """The landings of every cable below `root` (`landings(root)`): `of(cable)` its `Landing` (None: not below the
    root), `refusals` each refusal's text, iterable over the landings in tree order. A junction's first cable is landed
    before the next one; the cables share a strip's pins in tree order."""

    def __init__(self, root):
        from aicad.parts.cables import joins
        from aicad.parts.circuits import cables_below

        self.cables = cables_below(root)
        self._of: dict = {}
        self._use: dict = {}
        self._joins = joins
        self._busy: set = set()
        for c in self.cables:
            self._land(c)
        self.refusals = [ld.refusal for ld in self if ld.refusal is not None]

    def _first_at(self, cable):
        """The cable that ends (its `ends[1]`) at the junction `cable` starts at, else None."""
        return next((d for d in self.cables if d is not cable and self._joins(cable.ends[0], d.ends[1])), None)

    def _next_at(self, cable):
        return next((d for d in self.cables if d is not cable and self._joins(cable.ends[1], d.ends[0])), None)

    def _land(self, cable) -> Landing:
        found = self._of.get(id(cable))
        if found is not None:
            return found
        if id(cable) in self._busy:  # a ring of junctions: its first cable is this one again
            return None
        self._busy.add(id(cable))
        ends = []
        for i, port in enumerate(cable.ends):
            origin = port_origin(port)
            first = self._first_at(cable) if i == 0 else None
            if first is not None:
                before = self._land(first)
                terms = () if before is None else tuple(t for c in before.cores for t in c.b)
                names = _junction_names(origin, first)
                carried = {t.pin.name: t for t in terms}
                terms = tuple(carried.get(n) or Term(origin, Pin(n, "unused"), False) for n in names)
                ends.append(_End(port, origin, "virtual", terms))
                continue
            if i == 1 and self._next_at(cable) is not None:
                ends.append(_End(port, origin, "raw", names=_junction_names(origin, cable)))
                continue
            pins = pins_of(port)
            if pins:
                ends.append(_End(port, origin, "pinned", tuple(Term(origin, p, needed(port, p)) for p in pins)))
            else:
                ends.append(_End(port, origin, "unpinned"))
        landing = _land_one(cable, ends[0], ends[1], self._use)
        self._of[id(cable)] = landing
        self._busy.discard(id(cable))
        return landing

    def of(self, cable) -> Landing | None:
        return self._of.get(id(cable))

    def __iter__(self):
        return iter(self._of[id(c)] for c in self.cables if id(c) in self._of)


def _junction_names(origin, first) -> tuple:
    """A junction's pin names: its own declared pins', else "1" to "n" (n its terminal's `pins`, else the first
    cable's cores)."""
    declared = getattr(origin, "pins", ())
    if declared:
        return tuple(p.name for p in declared)
    n = getattr(getattr(origin, "hardware", None), "pins", None)
    if not isinstance(n, int) or isinstance(n, bool) or n < 1:
        n = first.spec.cores
    return tuple(str(i) for i in range(1, n + 1))


def landings(root) -> Landings:
    """The landings of every cable below `root`'s recorded tree (pure; linear in cores)."""
    return Landings(root)
