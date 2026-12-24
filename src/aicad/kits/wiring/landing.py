"""Cores on pins (W5 spec §2): which core of a cable lands on which pin at each of its ends, its `Landing`, found once
per build for every cable below a root (`landings(root)`, kept by a check run as the circuit walk is:
`landings_for`) and read by the nets, `wiring_ok` and the outputs.

- **Ends.** Each end's port is followed down to the port it forwards (`port_origin`); a pin is keyed on
  `(origin port, pin.name)` (a `LandedPin`). Its pins are `pins_of(end port)` (declared, else derived from its Power), and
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
  A pair is optional when either pin is (`needed`: a board's E on the DM556T's `open_ok` ENA+), except that a pin
  needing a rail the other end offers takes it (`pins.offered`: a fed sensor's + on a header's 5V is needed). The
  needed pairs take cores first, then the optional ones (a header's 5V, an ENA), each only while cores remain (an
  optional pair whose `in-` needs a common core of its own takes two), each in a canonical order, the same whichever
  way the cable runs (`_Pair.key`: a signal by its output end's pin order, a common cathode after its last parent,
  any other pair by its two pins' places), so with too few cores the same pair goes short. A stock lead's
  `pins` (LEAD_17HS19's A+ A- B+ B-) fix which core is which; a cable with an earth core (`earth=True`, a `4G`) keeps it
  (its `GNYE` colour, else its last core) for a `PE` pair or its `pe=` ports. Cores left over are spares. A DC pair
  (W3 Decision 7) falls out: a 4-core cable on two-pin DC ports lands one pair, two spare.
- **Declared** (`Cable(wiring=, spare=)`, checked at the cable's line, `cables.WiringError`): each core on the pins
  named, a tuple at one end a bridge, None that end not landed; what is optional is what matching would pair as
  optional (the board's E with an open_ok ENA+), so a declared copy of a matched landing lands alike.
- **Junctions and shared nodes** (`Landings`). A port two or more cables end at, at any of their ends, is a junction
  only when it is a pass-through: no pins of its own, no Power, no `Socket` (a `Terminal` housing: the router's
  `x_join`). Its pins are `"1"` to `"n"` (n its terminal's `pins`, else the first cable's cores). The cable whose
  far end is pinned lands first, core i on pin i (each pin takes the role and net of what lands on it at the cable's
  other end, its optional pins too while cores remain); every other cable there is matched against those pins as
  landed, so a net runs through. Any other port shared by cables (a device port with pins and no socket, a strip) is
  a shared node: each cable is matched against its real pins.
- **An unpinned end** (a port with no pins, no Power, not a junction: W1's tray; a junction whose first cable lands
  nothing there) is left unlanded; the other end's needed pins take the cores. Neither end pinned: an empty landing
  (`how` "unpinned").
- **A fan-out.** A needed pin with no candidate at the far end, where the far end has nothing needed left over (the
  router's inlet L and N on a contactor's one pole), is `open`, not refused: another cable at that port may land it
  (W5 Task 3's `landed` rule holds each node over every cable at a port). Needed pins left over at both ends, an
  opto's `in-` left over (its return runs on its in+'s cable) and a pin with two candidates are refused.
- **A mains cord's neutral.** A cord that lands a line (`L`) and has a core left over (its blue, else the first that
  is not its earth) keeps that core as `how` "unmodelled" (`NEUTRAL_RULE`: W4 models one line a circuit), landed on
  an `N` left open at an end that has one, never a spare to cut back.

What cannot be landed is text, never raised at record time: `Landing.refusal` (needed pins left over at both ends, a
pin with two candidates, a declared name a junction does not carry, more cores than a junction's pins), naming the
pins and a `wiring=` that would land them (leftovers paired only with a leftover of their role; where an output and
an input of another signal are left over, a PWM output on a 0-10V input, a converter between them instead: no
`wiring=` lands them), raised by the checks
that read it (`Landing.check()`, `bad-wiring` at the cable's line). Needed pins no core lands on are `Landing.open`,
optional ones `Landing.optional_open`; needed pairs the cable had no core left for `Landing.short` (the `cores`
rule's, W5 spec §4). `Landings.at(key)` is what lands on one pin over every cable.

Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass, replace

from aicad.core.part import port_origin
from aicad.core.pins import Pin, needed, offered, pins_of
from aicad.kits.wiring.circuits import cables_below

RAILS = ("+", "-", "L", "N", "PE")
EARTH_COLORS = ("GNYE", "GN/YE", "GN-YE", "GNYL", "YEGN", "GY/GN", "GREEN/YELLOW", "GREEN-YELLOW")


@dataclass(frozen=True)
class LandedPin:
    """One pin a core lands on: `port` its end's origin port (`port_origin`), `pin` the `Pin`, `needed` whether a
    cable to it must land it. `key` is the node the nets read, `(port, pin.name)`."""

    port: object
    pin: Pin
    needed: bool = True
    offers: bool = False  # a rail its part offers (`pins.offered`: a header's 5V): optional, but a pin needing it takes it

    @property
    def key(self) -> tuple:
        return self.port, self.pin.name

    def __str__(self) -> str:
        return f"{_label(self.port)} {self.pin.name}"

    __repr__ = __str__


@dataclass(frozen=True)
class Core:
    """One core of a landing: `number` (1 to the cable's cores), `color` its spec's colour (None: unnumbered), `a` and
    `b` the `LandedPin`s it lands on at each end (two or more: a bridge at that terminal; none: not landed), `how`
    "matched", "declared", "spare" (cut back and insulated at both ends) or "unmodelled" (a mains cord's neutral: not
    a spare, never cut back; landed on an `N` pin left open where an end has one; `NEUTRAL_RULE`), `rule` the rule that
    landed it ("1 same role", "1 same net", "2 signal", "2 common cathode", "3 contact", "3 contact common",
    "junction", "unpinned end", "earth (pe=)", "declared"; "spare"; `NEUTRAL_RULE`)."""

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

    def links(self, end: int) -> tuple:
        """The link wires of its bridge at `end`, each `(LandedPin, LandedPin)`: a daisy chain from the pin the core
        lands on, pin to pin, so no terminal holds more than two conductors for it (none where it lands on one)."""
        return tuple(zip(self.at(end), self.at(end)[1:]))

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
    per end whether it is a junction; `unpinned` the ends left unlanded for want of pins; `optional_open` `((end,
    Term), ...)` the optional pins (one per rail group) no core lands on at a pinned end (the DM556T's open_ok ENA+
    and ENA-, a header's 5V, an ac load's N where no neutral core lands on it)."""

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
    optional_open: tuple = ()

    @property
    def landed(self) -> tuple:
        """The cores landed by the match or the declaration (not a spare, not an unmodelled neutral)."""
        return tuple(c for c in self.cores if c.how in ("matched", "declared"))

    @property
    def unmodelled(self) -> tuple:
        """A mains cord's neutral core, neither landed by the model nor a spare (`NEUTRAL_RULE`)."""
        return tuple(c for c in self.cores if c.how == "unmodelled")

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
            from aicad.kits.wiring.cables import WiringError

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

    @property
    def offers(self) -> bool:
        return any(t.offers for t in self.terms)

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


def _pick(group: _Group, use: dict) -> LandedPin:
    """The pin of `group` with the fewest cores landed so far (the cables before it), the first on a tie."""
    return min(group.terms, key=lambda t: (use.get(t.key, 0), group.terms.index(t)))


def _image(template: LandedPin, port, name: str) -> LandedPin:
    """Junction pin `name` of `port` carrying what `template` (the pin at the cable's other end) is."""
    pin = replace(template.pin, name=name, firmware=None,
                  source=f"a junction pin: as landed from {_label(template.port)} {template.pin.name}")
    return LandedPin(port, pin, template.needed, template.offers)


# ---- the matched pairs -------------------------------------------------------------------------------------------

@dataclass(eq=False)
class _Pair:
    a: list  # Terms at end a
    b: list
    rule: str
    needed: bool
    ia: int  # its pin's place in end a's order (its group's first pin)
    ib: int  # in end b's
    parents: list = None  # [(side, Term, parent _Pair)]: the in- pins it bridges (a common cathode)
    out: int | None = None  # a signal's (or a contact's) output side, 0 or 1

    def key(self, lead: int = 0) -> tuple:
        """Its place in the canonical order the cores are given in, the same whichever way the cable runs (M1): a
        signal (or a contact to an input) by its output end's pin order, a common cathode after its last parent, any
        other pair by its two pins' places (the lower first), then its pins' names; a tie left (two pairs that are
        mirror images, a's S to b's Si and b's S to a's Si) goes to the pair led from end `lead` (`_lead`: the end
        whose pins sort first, so the same end whichever way the cable runs; end a where both ends are alike)."""
        names = tuple(sorted(t.pin.name for t in (*self.a, *self.b)))
        if self.rule == "2 common cathode" and self.parents:
            last = max(parent.key(lead) for _, _, parent in self.parents)
            return (last[0], last[1], 1, names, last[4])
        if self.out is not None:
            first, second = (self.ia, self.ib) if self.out == 0 else (self.ib, self.ia)
            return (first, second, 0, names, 0 if self.out == lead else 1)
        led = (self.ia <= self.ib) if lead == 0 else (self.ib <= self.ia)
        return (min(self.ia, self.ib), max(self.ia, self.ib), 0, names, 0 if led else 1)


def _lead(A: list, B: list) -> int:
    """The end whose pins sort first by (role, net, name) in order (0 where both ends are alike): `_Pair.key`'s tie."""
    def sig(groups):
        return tuple((t.pin.role, t.pin.net or "", t.pin.name) for g in groups for t in g.terms)

    return 1 if sig(B) < sig(A) else 0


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
        ia, ib = (ga.index, gb.index) if sa == 0 else (gb.index, ga.index)
        out = sa if rule in ("2 signal", "3 contact") else None
        # optional when either pin is (a board's E on the DM556T's open_ok ENA+), but a pin that needs a rail the other
        # offers takes it (a fed sensor's + on a header's 5V: needed)
        need = (ga.needed and (gb.needed or gb.offers)) or (gb.needed and ga.offers)
        p = _Pair(a, b, rule, need, ia, ib, out=out)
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
        far = min(g.index for g, _ in cathodes[s])
        ia, ib = (ground[0].index, far) if s == 0 else (far, ground[0].index)
        p = _Pair(a, b, "2 common cathode", any(parent.needed for _, parent in joined), ia, ib,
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


def _number(pairs: list, spec, reserved: set, lead: int = 0):
    """Give the pairs cores: needed pairs first, in the canonical order (`_Pair.key`: the same whichever way the cable
    runs, so with too few cores the same pair goes short), then the optional ones while cores remain (an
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
    for p in sorted((p for p in pairs if p.needed), key=lambda p: p.key(lead)):
        k = take(p)
        if k is None:
            short.append(p)
        else:
            landed.append((k, p))
        done.add(id(p))
    for p in sorted((p for p in pairs if not p.needed), key=lambda p: p.key(lead)):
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
    junction: bool = False  # at a junction (an unpinned one too: its first cable landed nothing there)


def _land_one(cable, a: _End, b: _End, use: dict) -> Landing:
    spec = cable.spec
    ends = (a, b)
    earth = earth_core(spec)
    pe = getattr(cable, "pe", None)
    pe_terms = None
    if pe is not None and earth is not None:
        pe_terms = tuple(_pe_term(p) for p in pe)
    if getattr(cable, "returns", False):  # fab gaps 2026-11-07: a return wire lands on its ends' N pins only
        ends = tuple(replace(e, terms=tuple(t for t in e.terms if t.pin.role == "N")) if e.kind == "pinned" else e
                     for e in ends)
        a, b = ends
    declared_n = getattr(cable, "neutral", None)
    if declared_n is not None:  # its neutral goes where neutral= says: an end's own N only where that is its port
        ends = tuple(replace(e, terms=tuple(t for t in e.terms if t.pin.role != "N"))
                     if e.kind == "pinned" and port_origin(declared_n[s]) is not e.origin else e
                     for s, e in enumerate(ends))
        a, b = ends
    junction = tuple(e.kind in ("virtual", "raw") or e.junction for e in ends)
    if a.kind not in ("pinned", "virtual") and b.kind not in ("pinned", "virtual"):
        if pe_terms is None:
            return Landing(cable, (a.origin, b.origin), "unpinned", junction=junction, unpinned=(0, 1))
    declared = getattr(cable, "wiring", None)
    if declared:
        return _declared(cable, ends, use, pe_terms, junction)
    return _matched(cable, ends, use, pe_terms, junction)


def _pe_term(port) -> LandedPin:
    origin = port_origin(port)
    pin = next((p for p in pins_of(port) if p.role == "PE"), None) or Pin("PE", "PE", source="the port's earth")
    return LandedPin(origin, pin, True)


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
    else:  # one end only: each of its needed groups takes a core, landed at a junction's pin i or not at all; at a
        # junction its optional groups too, while cores remain (as a matched pair's), so the next cable can take them
        s = 0 if landable[0] else 1
        raw = ends[1 - s].kind == "raw"
        pairs, ambiguous, left = [], [], []
        for g in G[s]:
            if not g.needed and not raw:
                continue
            t = _pick(g, use)
            rule = "junction" if raw else "unpinned end"
            pairs.append(_Pair([t] if s == 0 else [], [t] if s == 1 else [], rule, g.needed, g.index, g.index))
    landed, short = _number(pairs, spec, reserved, _lead(G[0], G[1]))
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
    made = _neutral(made, ends, G, earth, getattr(cable, "neutral", None), use)
    # what is open: needed groups (one per rail group) no core lands on
    optional = _optional_keys(pairs)
    open_ = _open(made, ends, G, optional)
    for g, cands in ambiguous:
        problems.append(f"{g.text()} has {len(cands)} candidates at the other end: "
                        f"{', '.join(c.text() for c in cands)}")
    # A needed group with no candidate at the far end: a fan-out, open (the node is another cable's to land: the
    # `landed` rule holds each node over every cable at its port), unless both ends have such groups (a mismatch, not
    # a fan-out) or it is an opto's in- (its return runs on this cable, with its in+)
    minus = [(s, g) for s, g in left if g.role == "in-"]
    rest = [(s, g) for s, g in left if g.role != "in-"]
    refused = minus + (rest if len({s for s, _ in rest}) == 2 else [])
    if refused:
        problems.append("left over with no pin to land on at the other end: " +
                        ", ".join(g.text() for _, g in refused))
        if minus:
            problems.append("an opto's in- returns to its output's - on the same port (common cathode): give the "
                            "output's port its - pin (its G, GND), or land the in- by wiring=")
    refusal = None
    # an output left over at one end and an input of another signal at the other (a PWM output on a 0-10V input):
    # no wiring= lands them as one signal: a converter between them
    crossed = [(ga, gb) for sa, ga in left if ga.role == "out" for sb, gb in left
               if sb != sa and gb.role in ("in", "in+") and ga.net is not None and gb.net is not None
               and ga.net != gb.net]
    if crossed:
        said = "; ".join(f"{ga.text()} and {gb.text()}" for ga, gb in crossed)
        refusal = (f"{_cable_label(cable)}: its ends carry different signals ({said}): a converter between them (a "
                   f"part of your own, its ports' power= and pins=, each end on its own cable to it), not a wiring=")
    elif problems:
        entries = [(c.a, c.b) for c in made if c.how == "matched" and c.rule != "earth (pe=)"]
        entries += [(_cathode_terms(p, landed_ids, short_ids)) for p in short]
        for g, cands in ambiguous:
            pick = (tuple(g.terms[:1]), tuple(cands[0].terms[:1]))
            side = next((s for s in (0, 1) if any(x is g for x in G[s])), 0)
            if not any(t in (*x, *y) for x, y in entries for t in (*pick[0], *pick[1])):
                entries.append(pick if side == 0 else (pick[1], pick[0]))
        entries += _leftover_entries(left)
        refusal = (f"{_cable_label(cable)}: its cores can't be matched to its ends' pins ({'; '.join(problems)}): "
                   f"declare them, Cable(..., {wiring_text(entries, spec.cores, earth if pe_terms is not None else None)})"
                   f" (each core's pin at end a, at end b; a tuple at one end a bridge; check each against the parts' "
                   f"sheets)")
    _count(made, use)
    return Landing(cable, tuple(e.origin for e in ends), "matched", tuple(made), refusal, open_,
                   tuple((*_cathode_terms(p, landed_ids, short_ids), p.rule) for p in short),
                   sum(1 for _, p in landed if p.needed) + len(short) + (1 if pe_terms is not None else 0),
                   junction, tuple(s for s, e in enumerate(ends) if e.kind == "unpinned"),
                   _optional_open(made, ends, G, optional))


def _leftover_entries(left) -> list:
    """The suggested `wiring=` entries for groups left over (M3): a group at end a with a same-role (and compatible
    net) group at end b in one entry, in turn; any other alone, `(x, None)` or `(None, y)`."""
    la = [g for s, g in left if s == 0]
    lb = [g for s, g in left if s == 1]
    out, taken = [], set()
    for ga in la:
        gb = next((g for g in lb if id(g) not in taken and g.role == ga.role and _compat(g, ga)), None)
        if gb is not None:
            taken.add(id(gb))
        out.append((tuple(ga.terms[:1]), tuple(gb.terms[:1]) if gb is not None else ()))
    out += [((), tuple(g.terms[:1])) for g in lb if id(g) not in taken]
    return out


NEUTRAL_RULE = "N: not modelled (W4's single-line mains: give the cord neutral=(a, b))"
NEUTRAL_DECLARED = "neutral (neutral=)"
NEUTRAL_COLORS = ("BU", "BL", "BLUE")


def _neutral(made: list, ends, G, earth: int | None, declared=None, use=None) -> list:
    """A mains cord's neutral core (I3): where a cable lands a line (`L`) and has a core left over that is a cord's
    neutral (its blue, `BU`, else the first core left that is not its earth, in a cord with an earth core), that core
    is not a spare to cut back: it is `how` "unmodelled" (`NEUTRAL_RULE`), landed on the `N` pin left open at
    whichever end has one (an ac load's optional N), else at neither. Fab gaps 2026-11-07: a cord with `neutral=(a,
    b)` lands that core instead (`how` "matched", `NEUTRAL_DECLARED`): on the `N` pin of port a with the fewest cores
    so far (a neutral splice's) to that of port b (end b's own N, left open by its line)."""
    if not any(c.how == "matched" and any(t.pin.role == "L" for t in (*c.a, *c.b)) for c in made):
        return made
    spare = [c for c in made if c.spare and c.number != earth]
    blue = [c for c in spare if (c.color or "").strip().upper() in NEUTRAL_COLORS]
    core = (blue or (spare if earth is not None else []) or [None])[0]
    if core is None:
        return made
    landed = {(s, t.key) for c in made for s in (0, 1) for t in c.at(s)}
    at = [(), ()]
    for s, groups in enumerate(G):
        if ends[s].kind != "pinned":
            continue
        g = next((g for g in groups if g.role == "N" and not any((s, t.key) in landed for t in g.terms)), None)
        if g is not None:
            at[s] = tuple(g.terms[:1])
    if declared is not None:
        for s, port in enumerate(declared):
            origin = port_origin(port)
            if ends[s].kind == "pinned" and ends[s].origin is origin and at[s]:
                continue
            free = [LandedPin(origin, p) for p in pins_of(port) if p.role == "N"
                    and not any((side, (origin, p.name)) in landed for side in (0, 1))]
            if not free:
                return made  # no N pin there: left unmodelled, its open N says so
            at[s] = (min(free, key=lambda t: (use or {}).get(t.key, 0)),)
        return [replace(c, a=at[0], b=at[1], how="matched", rule=NEUTRAL_DECLARED) if c is core else c for c in made]
    return [replace(c, a=at[0], b=at[1], how="unmodelled", rule=NEUTRAL_RULE) if c is core else c for c in made]


def _optional_keys(pairs) -> set:
    """`(side, key)` of every pin in an optional pair (a needed pin paired with an optional one is optional on this
    cable: the board's E with the DM556T's open_ok ENA+), and of the in- pins an optional pair bridges."""
    out = set()
    for p in pairs:
        if not p.needed:
            out |= {(0, t.key) for t in p.a} | {(1, t.key) for t in p.b}
        for side, t, parent in p.parents or ():
            if not parent.needed:
                out.add((side, t.key))
    return out


def _open(made, ends, G, optional: set = frozenset()) -> tuple:
    """The needed groups no core lands on, `((end, Term), ...)`, one per group; a group in an optional pair
    (`_optional_keys`) is optional here."""
    keys = {(s, t.key) for c in made for s in (0, 1) for t in c.at(s)}
    out = []
    for s, groups in enumerate(G):
        if ends[s].kind not in ("pinned", "virtual"):
            continue
        for g in groups:
            if g.needed and not any((s, t.key) in optional for t in g.terms) \
                    and not any((s, t.key) in keys for t in g.terms):
                out.append((s, g.terms[0]))
    return tuple(out)


def _optional_open(made, ends, G, optional: set = frozenset()) -> tuple:
    """The optional groups (`needed` False: an `open_ok` ENA+, a header's 5V, an ac load's N; or in an optional
    pair: the board's E on an open_ok ENA+) no core lands on, at the pinned ends: `((end, Term), ...)`, one per
    group."""
    keys = {(s, t.key) for c in made for s in (0, 1) for t in c.at(s)}
    out = []
    for s, groups in enumerate(G):
        if ends[s].kind != "pinned":
            continue
        for g in groups:
            if (not g.needed or any((s, t.key) in optional for t in g.terms)) \
                    and not any((s, t.key) in keys for t in g.terms):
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
                template = far[0] if far else LandedPin(e.origin, Pin(name, "unused"), False)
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
    # what is optional as matching would pair it: a needed pin a match pairs with an optional one (the
    # board's E with the DM556T's open_ok ENA+) is optional here too, so a declared copy of a matched landing lands
    optional = _optional_keys(_pairs(G[0], G[1], use)[0]) if G[0] and G[1] else set()
    _count(cores, use)
    return Landing(cable, tuple(e.origin for e in ends), "declared", cores, refusal, _open(cores, ends, G, optional),
                   (), len(wiring) + (1 if pe_terms is not None else 0), junction,
                   tuple(s for s, e in enumerate(ends) if e.kind == "unpinned"),
                   _optional_open(cores, ends, G, optional))


# ---- every cable below a root -------------------------------------------------------------------------------------

class Landings:
    """The landings of every cable below `root` (`landings(root)`): `of(cable)` its `Landing` (None: not below the
    root), `at(key)` what lands on a pin, `refusals` each refusal's text, iterable over the landings in tree order.

    Ends are indexed once by their origin port (`port_origin`). A port two or more cables end at is a **junction**
    only when it is a pass-through: no pins of its own (none declared, no `Power` to derive them from) and no
    `Socket` (a `Terminal` housing: the router's `x_join`); any other shared port (a device port with pins and no
    socket, the router's `board.dc_in` were it daisy-chained) is a **shared node**: each cable is matched against its
    real pins. At a junction the cable whose far end is pinned lands first (else one whose far end is another
    junction, else the first in tree order), its cores on the junction's pins 1 to n (each an image of what its far
    end lands, at whichever of its ends touches the junction); every other cable there is matched against those pins
    as landed, so a net runs through. A junction whose first cable lands nothing there is unpinned for the rest (a
    tray's run on to a driver: the driver's end takes the cores). The cables share a strip's pins in tree order.

    What a landing is depends on every cable below the root (a junction's first cable, a strip's pins shared out):
    every consumer lands from the machine's root (`landings_for(root)`, as `electrics_ok` walks
    its circuits from it), never from a sub-assembly on its own."""

    def __init__(self, root):
        from aicad.kits.wiring.cables import is_socket

        self.root = root
        self.cables = cables_below(root)
        self._order = {id(c): n for n, c in enumerate(self.cables)}
        self._of: dict = {}
        self._use: dict = {}
        self._busy: set = set()
        self._is_socket = is_socket
        self._ends: dict = {}  # id(origin) -> [(cable, end index)], in tree order: O(cables)
        for c in self.cables:
            for i, port in enumerate(c.ends):
                self._ends.setdefault(id(port_origin(port)), []).append((c, i))
        self._junctions: dict = {}  # id(origin) -> its first (cable, end), or None: not a junction
        for c in self.cables:
            self._land(c)
        self.refusals = [ld.refusal for ld in self if ld.refusal is not None]
        self._at: dict = {}
        for ld in self:
            for c in ld.cores:
                for e in (0, 1):
                    for t in c.at(e):
                        self._at.setdefault(t.key, []).append((ld, c, e))

    def _junction(self, cable, i):
        """The first `(cable, end)` at the junction `cable.ends[i]` is at, else None (not a junction)."""
        origin = port_origin(cable.ends[i])
        key = id(origin)
        if key in self._junctions:
            return self._junctions[key]
        there = self._ends.get(key, ())
        first = None
        if len(there) >= 2 and not _has_pins(origin) and not any(self._is_socket(c.ends[e]) for c, e in there) \
                and not self._is_socket(origin):
            first = min(there, key=lambda ce: (self._rank(*ce), self._order[id(ce[0])], ce[1]))
        self._junctions[key] = first
        return first

    def _rank(self, cable, i) -> int:
        """How good a first cable at a junction `cable` (ending there at `i`) is: 0 its far end pinned, 1 another
        junction, 2 neither (a tray)."""
        far = port_origin(cable.ends[1 - i])
        if _has_pins(far):
            return 0
        there = self._ends.get(id(far), ())
        return 1 if len(there) >= 2 and not any(self._is_socket(c.ends[e]) for c, e in there) else 2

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
            first = self._junction(cable, i)
            if first is not None and first[0] is cable and first[1] == i:
                ends.append(_End(port, origin, "raw", names=_junction_names(origin, cable)))
                continue
            if first is not None:
                fc, fe = first
                before = self._land(fc)
                carried = {} if before is None else {t.pin.name: t for c in before.cores for t in c.at(fe)}
                if not carried:  # its first cable lands nothing there (a tray's run): this end is unpinned
                    ends.append(_End(port, origin, "unpinned", junction=True))
                    continue
                names = _junction_names(origin, fc)
                terms = tuple(carried.get(n) or LandedPin(origin, Pin(n, "unused"), False) for n in names)
                ends.append(_End(port, origin, "virtual", terms))
                continue
            pins = pins_of(port)
            if pins:
                ends.append(_End(port, origin, "pinned", tuple(LandedPin(origin, p, needed(port, p), offered(port, p))
                                                               for p in pins)))
            else:
                ends.append(_End(port, origin, "unpinned"))
        landing = _land_one(cable, ends[0], ends[1], self._use)
        self._of[id(cable)] = landing
        self._busy.discard(id(cable))
        return landing

    def of(self, cable) -> Landing | None:
        return self._of.get(id(cable))

    def at(self, key: tuple) -> list:
        """What lands on the pin keyed `key` (`(origin port, pin name)`, a `LandedPin.key`), over every cable: `[(landing,
        core, end), ...]` in tree order."""
        return list(self._at.get(key, ()))

    def __iter__(self):
        return iter(self._of[id(c)] for c in self.cables if id(c) in self._of)


def _has_pins(origin) -> bool:
    """Whether a port has pins of its own: declared, or derived from its `Power`."""
    return bool(getattr(origin, "pins", ())) or getattr(origin, "power", None) is not None


def _junction_names(origin, first) -> tuple:
    """A junction's pin names: "1" to "n" (n its terminal's `pins`, else the first cable's cores)."""
    n = getattr(getattr(origin, "hardware", None), "pins", None)
    if not isinstance(n, int) or isinstance(n, bool) or n < 1:
        n = first.spec.cores
    return tuple(str(i) for i in range(1, n + 1))


# ---- why a pin is open --------------------------------------------------------------------------------------------

def sheet_words(source: str | None) -> str:
    """The quoted words of an `open_ok` pin's `source` that say it may stay unconnected (the DM556T's "'By default it
    is left UNCONNECTED (ENABLED)'"), as "its sheet: '...'", else its first clause."""
    import re

    source = source or ""
    hit = re.search(r"'[^']*(?:UNCONNECTED|unconnected)[^']*'", source)
    return f"its sheet: {hit.group(0)}" if hit else source.split(";")[0]


def partner(ld, end, t):
    """The `open_ok` `LandedPin` at `ld`'s other end that leaves `t` optional (the DM556T's ENA+ for the board's E), else
    None."""
    for e, o in ld.optional_open:
        if e != end and o.pin.open_ok and t.pin.net is not None and o.pin.net == t.pin.net:
            return o
    return None


OPEN_KINDS = ("unused", "node", "neutral", "open_ok", "contact", "offered", "optional", "far_open", "earth",
              "needed")


def open_reason(term, landings, on=None) -> tuple:
    """`(kind, text)`: why no core lands on `term`'s pin (`OPEN_KINDS`), read by `wiring.md`'s notes and terminal
    tables (`aicad.kits.wiring.wiring_tables`) and the wiring diagram's `open:` marks (`aicad.kits.wiring.wiring_drawing`), each wording it its
    own way. `on` `(landing, end)` names the cable whose pairing to read (else the first that leaves the pin optional):

    - "unused" (its role); "node": a rail pin whose strip's other pins of its role are landed ("one node with -V(2)
      inside the part"); "neutral": an `N` (`NEUTRAL_RULE`, W4's single line);
    - "open_ok": its sheet lets it stay unconnected (the sheet's words); "contact": a switch contact its wiring leaves
      ("the switch is wired NC"); "offered": a rail its part offers, not needed; "optional": not needed;
    - "far_open": optional on a cable whose other end may stay unconnected (text: its pair, as "its pair, drv_x.control
      ENA+, may stay unconnected", or "what it pairs with at the other end may stay unconnected");
    - "earth": a `PE` (earthing is `electrics_ok`'s, by `pe=` cores); "needed": a needed pin no core lands on (its fix
      `wiring_ok`'s landed rule's)."""
    port, pin = term.port, term.pin
    if pin.role == "unused":
        return "unused", "unused"
    if pin.role in RAILS:
        same = [p.name for p in pins_of(port) if p.role == pin.role and p.name != pin.name
                and landings.at((port, p.name))]
        if same:
            return "node", f"one node with {', '.join(same)} inside the part"
    if pin.role == "N":
        return "neutral", NEUTRAL_RULE
    if pin.open_ok:
        return "open_ok", f"the part works with it unconnected ({sheet_words(pin.source)})"
    want = needed(port, pin)
    if on is None:
        on = next(((ld, e) for ld in landings for e, t in ld.optional_open if t.key == term.key), None)
    if pin.role in ("no", "nc") and (not want or on is not None):  # the contact the switch's wiring leaves
        return "contact", f"the switch is wired {'NC' if pin.role == 'no' else 'NO'}"
    if not want and offered(port, pin):
        return "offered", "a rail its part offers"
    if on is not None:
        ld, end = on
        here = next((t for e, t in ld.optional_open if e == end and t.key == term.key), term)
        o = partner(ld, end, here)
        if o is not None:
            return "far_open", f"its pair, {o}, may stay unconnected"
        if want:
            return "far_open", "what it pairs with at the other end may stay unconnected"
    if not want:
        return "optional", "optional"
    if pin.role == "PE":
        return "earth", "earthing is electrics_ok's (pe= cores)"
    return "needed", "wiring_ok's landed rule names the fix"


def landings_for(root) -> Landings:
    """`root`'s `Landings`, landed once per check run as the circuits are walked (the run's `landings` memo,
    `aicad.check_run`), fresh outside one, and again for a root re-recorded since (its cables are new). Pure: the
    declaration (`wiring_ok`) and the measures (`aicad.kits.wiring.landing.landings_for`) read one object a run.

    Every consumer (the nets, `wiring_ok`, the outputs) lands from the machine's root, as `electrics_ok` walks its
    circuits from it: a landing depends on every cable below the root (which cable lands first at a junction, how a
    strip's pins are shared out), so a sub-assembly landed on its own may land differently."""
    from aicad.check_run import memo

    store = memo("landings")  # by the root's id
    if store is None:
        return landings(root)
    found = store.get(id(root))
    if found is None or found[0] is not root or not _same_cables(found[1].cables, cables_below(root)):
        found = store[id(root)] = (root, landings(root))
    return found[1]


def _same_cables(kept: tuple, now: tuple) -> bool:
    """Whether the cables a kept landing was made from are still `now`'s, one for one (a re-record makes new ones;
    the kept ones are held by it, so their ids are not reused)."""
    return len(kept) == len(now) and all(a is b for a, b in zip(kept, now))


def landings(root) -> Landings:
    """The landings of every cable below `root`'s recorded tree (pure; linear in cores). `root` is the machine's root
    (see `Landings`)."""
    return Landings(root)
