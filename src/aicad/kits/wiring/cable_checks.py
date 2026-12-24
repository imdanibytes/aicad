"""`cables_ok(self, by=[...])` (W1 spec §6): one call checking every cable below this assembly and every chain that
carries one, each rule a check of its own, named, sourced and measured on the solved cables
(`aicad.kits.wiring.kernel.measured`). `by` names the motions, as `turns` takes them: the poses the worst and the shortest
lengths are sampled over. Pure Python.

    yield from cables_ok(self, by=[self.x.travel, self.y.travel, self.x.ztravel])"""
from dataclasses import dataclass

from aicad.checks import Declaration, Measured, declares, short_name
from aicad.core.graph import ModelError, is_below
from aicad.core.part import Assembly, port_origin
from aicad.core.part_class import build_name
from aicad.core.units import is_number, value_text
from aicad.core.part_fields import optional
from aicad.errors import caller_source

# W2: span and lead_in; sheaths spec §3: apart; crossings spec §4: crossing
RULES = ("bend", "turn", "seated", "clear", "rated", "reaches", "strain", "length", "slack", "current", "resistance",
         "life", "span", "lead_in", "apart", "crossing")
CHAIN_RULES = ("slot", "width", "stack", "fill", "narrow", "mass")
CLIP_RULES = ("fits", "tie", "mount", "adhesive", "hold", "clear")  # W2 spec §7: per clip; clear: W2 fix E2
SHEATH_RULES = ("clear", "members")  # sheaths spec §2: per sheath


@dataclass(frozen=True, eq=False)
class CableRule(Declaration):
    """One of `cables_ok`'s per-cable rules (`RULES`) for `cable` (a `Cable` below `machine`), sampled over
    `motions` (`by=`). `alongside`: the other cables its rules read (`alongside`), wherever each is declared, so the
    check cache keys them (`aicad.check_cache`: by its path from `machine`, and one declared above it by the tree that holds both)."""

    measured_by = Measured("aicad.kits.wiring.kernel.measured:run_cable_rule")
    scope = "assembly"

    machine: object = None
    cable: object = None
    rule: str = ""
    motions: tuple = ()
    down: tuple = (0.0, 0.0, -1.0)  # W2: gravity in `machine`'s axes (the span table's orientation)
    alongside: tuple = ()
    ambient: float = 40  # W3: the room's °C, the conductors' ratings read at it (`current`)
    circuit: tuple = ()  # W3: the cables the current and its drop read (`circuit_cables`), so the cache keys them

    def default_name(self) -> str:
        return f"cables_ok({short_name(self.cable)}): {self.rule}"

    def warn_flags(self) -> frozenset:
        """What its warning flags: its cable, so `allow("cable-current", on=self.lead, ...)` in the assembly that
        records the cable covers that cable's current only."""
        return frozenset({self.cable})

    def facet_reads(self) -> tuple:
        """The facets it reads (P4: the check cache leaves it unkept in a run that solves one): its cable's
        `temperature` for the current rule, and for the span rule any part's (a host it offers a clip on)."""
        return {"current": (("temperature", self.cable),), "span": (("temperature", None),)}.get(self.rule, ())


@dataclass(frozen=True, eq=False)
class ChainRule(Declaration):
    """One of `cables_ok`'s per-chain rules (`CHAIN_RULES`) for `chain` (a `DragChain`) and the `cables` in the model
    riding it."""

    measured_by = Measured("aicad.kits.wiring.kernel.measured:run_chain_rule")
    scope = "assembly"

    machine: object = None
    chain: object = None
    cables: tuple = ()
    rule: str = ""

    def default_name(self) -> str:
        return f"cables_ok({short_name(self.chain)}): {self.rule}"


@dataclass(frozen=True, eq=False)
class ClipRule(Declaration):
    """One of `cables_ok`'s per-clip rules (`CLIP_RULES`, W2 spec §7) for `clip` (a `Clip` below `machine`), the
    `cables` through it, sampled over `motions`, gravity `down` (a direction in `machine`'s axes)."""

    measured_by = Measured("aicad.kits.wiring.kernel.clip_measured:run_clip_rule")
    scope = "assembly"

    machine: object = None
    clip: object = None
    cables: tuple = ()
    rule: str = ""
    motions: tuple = ()
    down: tuple = (0.0, 0.0, -1.0)

    def default_name(self) -> str:
        return f"cables_ok({short_name(self.clip)}): {self.rule}"

    def facet_reads(self) -> tuple:
        """Its host's `temperature`: the adhesive's, and that of every row it offers instead."""
        return (("temperature", self.clip.host),)


@dataclass(frozen=True, eq=False)
class SheathRule(Declaration):
    """One of `cables_ok`'s per-sheath rules (`SHEATH_RULES`, sheaths spec §2) for `sheath` (a `Sheath` below
    `machine`) and its `members`, sampled over `motions`."""

    measured_by = Measured("aicad.kits.wiring.kernel.sheath_measured:run_sheath_rule")
    scope = "assembly"

    machine: object = None
    sheath: object = None
    members: tuple = ()
    rule: str = ""
    motions: tuple = ()

    def default_name(self) -> str:
        return f"cables_ok({short_name(self.sheath)}): {self.rule}"


def sheaths_below(machine) -> tuple:
    """Every `Sheath` below `machine`, at any depth, in tree order."""
    from aicad.kits.wiring.sheaths import is_sheath

    out = []

    def walk(part):
        for child in part.children.values():
            if is_sheath(child):
                out.append(child)
            elif child.kind == "assembly":
                walk(child)

    walk(machine)
    return tuple(out)


def clips_below(machine) -> tuple:
    """Every `Clip` below `machine`, at any depth, in tree order (W2: each is checked, a clip no cable passes said
    so)."""
    from aicad.kits.wiring.clips import Clip

    out = []

    def walk(part):
        for child in part.children.values():
            if isinstance(child, Clip):
                out.append(child)
            elif child.kind == "assembly":
                walk(child)

    walk(machine)
    return tuple(out)


def cables_below(machine) -> tuple:
    """Every `Cable` below `machine`, at any depth, in tree order."""
    from aicad.kits.wiring.cables import Cable

    out = []

    def walk(part):
        for child in part.children.values():
            if isinstance(child, Cable):
                out.append(child)
            elif child.kind == "assembly":
                walk(child)

    walk(machine)
    return tuple(out)


def chains_of(cables) -> tuple:
    """The drag chains `cables` ride, once each, in order."""
    return tuple({id(c): c for cable in cables for c in cable.chains}.values())


def alongside(cable) -> tuple:
    """Every other cable in the model whose declaration `cable`'s rules read, in tree order, wherever it is declared
    (`via` follows exports, so a cable above `cables_ok`'s assembly can pass a clip or ride a chain below it): those
    through a catalogue clip it passes (their bundle's D sets its height in the clip, a span they share, its lane: W2
    spec §5), those riding a chain it rides (the chain's layout lays its slot) and those joined to it through
    junctions, in turn (the motors and the currents at their ends). Crossings spec §2: and every cable its humps are
    laid over (`over_reach`), with each of those's own."""
    from aicad.kits.wiring.cables import model_cables

    others = model_cables(cable)
    found = {id(o) for o in _alongside(cable, others)}
    for b in over_reach(cable):
        found.add(id(b))
        found |= {id(o) for o in _alongside(b, others)}
    return tuple(o for o in others if o is not cable and id(o) in found)


def _alongside(cable, others) -> tuple:
    """`alongside` less the crossings: the cables through its clips, on its chains and joined to it."""
    from aicad.kits.wiring.cables import _same
    from aicad.kits.wiring.clips import is_clip

    clips = [v for v in cable.via if is_clip(v)]
    joined, todo = {id(cable)}, [cable]
    while todo:
        c = todo.pop()
        for other in others:
            if id(other) not in joined and any(_same(p, q) for p in c.ends for q in other.ends):
                joined.add(id(other))
                todo.append(other)
    return tuple(o for o in others if o is not cable and (
        id(o) in joined or any(v is k for v in o.via for k in clips)
        or any(x is ch for x in o.chains for ch in cable.chains)))


def span_mates(cable) -> tuple:
    """The other cables of `cable`'s assembly that run straight between two catalogue clips with it (a span sheath's
    members: sheaths spec §1)."""
    from aicad.kits.wiring.cables import Cable
    from aicad.kits.wiring.clips import is_clip
    from aicad.kits.wiring.sheaths import passes

    pairs = [(x, y) for x, y in zip(cable.via, cable.via[1:]) if is_clip(x) and is_clip(y)]
    if not pairs or cable.owner is None:
        return ()
    return tuple(o for o in cable.owner.children.values() if o is not cable and isinstance(o, Cable)
                 and any(passes(o, p) for p in pairs))


def over_reach(cable) -> tuple:
    """Crossings spec §2: the cables `cable`'s drawn path is humped over: those in its `over=` and its span-sheath
    mates' (`span_mates`), and theirs in turn (each is solved, humps first, before it is read)."""
    seen, out, todo = {id(cable)}, [], [cable]
    while todo:
        c = todo.pop()
        for holder in (c, *span_mates(c)):
            for b, _ in holder.over:
                if id(b) not in seen:
                    seen.add(id(b))
                    out.append(b)
                    todo.append(b)
    return tuple(out)


def lies_over_any(cable) -> bool:
    """Whether `cable` or a cable beside it (its only span-sheath mates: two clips or more) declares `over=`."""
    return bool(cable.over) or (len(cable.clips) >= 2 and cable.owner is not None and any(
        getattr(o, "over", ()) for o in cable.owner.children.values()))


def over_holders(cable) -> tuple:
    """What moves `cable`'s drawn body (`Cable.holders`), and what moves each cable its humps are laid over
    (`over_reach`, crossings spec §2): a sweep re-solves the cable when any of them moves, and moves a solve rigidly
    only when all of them move together."""
    if not lies_over_any(cable):
        return cable.holders
    found = {id(p): p for p in cable.holders}
    for b in over_reach(cable):
        found.update((id(p), p) for p in b.holders)
    return tuple(found.values())


def rests_on(cable, top) -> tuple:
    """What `cable` is never swept against (W1): its chains (their fit is cables_ok's slot and width) and the parts every
    free span of it has a stop on (`seated_by_every_span`: a stop sits on its own part and the parts jointed to it that
    the same motions move, declared in `top` or below; the board under a tray's terminal), parts only. A part only
    some spans' stops sit on is swept against the others: the kernel leaves out of the cable's pair with it only the
    spans cables_ok's clear reads it against, the ones a stop of which sits on it or whose ends never move apart from it
    (`kernel.measure._Bands.cleared`; a carriage holding the junction ran its skirt through the same cable's span along
    the base, which neither check read)."""
    found = {id(p): p for p in (*seated_by_every_span(cable, top), *cable.chains)}
    return tuple(p for p in found.values() if getattr(p, "kind", None) != "assembly")


def circuit_cables(cable) -> tuple:
    """W3: every other cable in the model `cable`'s current can depend on, in tree order: those sharing a port with it
    (a junction, a socket several cables land at), in turn, and across a pass-through, those of its feeds (a driver's
    `dc_in` draws its share of what its `motor` output carries: the motor's cable). The same for each cable riding a
    chain it rides (the grouping reads whether they carry current). The check cache keys a `current` or `resistance`
    rule on them (W3 Task 5's review I1: a feed cable's current is its motor circuit's)."""
    from aicad.kits.wiring.cables import model_cables

    others = model_cables(cable)
    at: dict = {}
    for c in others:
        for p in c.ends:
            at.setdefault(id(port_origin(p)), []).append(c)
    seen, todo = {id(cable): cable}, [cable]
    for chain in cable.chains:
        for c in others:
            if id(c) not in seen and any(x is chain for x in c.chains):
                seen[id(c)] = c
                todo.append(c)
    while todo:
        c = todo.pop()
        for p in c.ends:
            origin = port_origin(p)
            ports = [origin]
            power = origin.power if getattr(p, "power", None) is None else p.power
            for feed in getattr(power, "feeds", ()) or ():
                out = origin.owner.ports.get(feed) if hasattr(origin.owner, "ports") else None
                if out is not None:
                    ports.append(port_origin(out))
            for q in ports:
                for other in at.get(id(q), ()):
                    if id(other) not in seen:
                        seen[id(other)] = other
                        todo.append(other)
    return tuple(o for o in others if o is not cable and id(o) in seen)


def chain_cables(chain) -> tuple:
    """Every cable in the model that rides `chain`, in tree order (Decision 19): a chain's rules read them all, and
    its layout lays them all (`aicad.kits.wiring.kernel.measured.chain_layout`)."""
    from aicad.kits.wiring.cables import model_cables

    return tuple(c for c in model_cables(chain) if any(chain is x for x in c.chains))


def jointed(part) -> tuple:
    """The parts jointed to `part` (W1: a stop is seated on its part or on one of these, a board on its
    tray), either side of a joint in any assembly above it, a forwarded port followed to its own; no assembly, and no
    drag chain, belt or cable (they bend: nothing sits on them)."""
    from aicad.core.part import Port

    out = {}
    owner = part.owner
    while owner is not None:
        for j in owner.joints:
            for mine, other in ((j.anchor, j.moving), (j.moving, j.anchor)):
                if not (isinstance(mine, Port) and isinstance(other, Port)) or port_origin(mine).owner is not part:
                    continue
                found = port_origin(other).owner
                if found is not part and found.kind != "assembly" and optional(found, "flexible") is None:
                    out[id(found)] = found
        owner = owner.owner
    return tuple(out.values())


def sits_on(port, top, motions=None) -> tuple:
    """The parts a stop `port` sits on: its own part (the part of the port it forwards) and the parts jointed to it
    (`jointed`: a board on its tray) that the same motions move (declared in `top` or below it: `motions`, a part's
    motion ids, `parts.cables.motions_of`'s by default). One rule for `cables_ok`'s seated and clear and for `turns`
    (a terminal on its board's edge passed seated and clear, which read the board as
    its part, while turns, which left out the tray only, swept the cable into the board): turns leaves these out of the
    sweep of each span the stop ends (`seated_by_every_span`, `kernel.measure._Bands.cleared`), and clear
    reads each span against its stops' ones, less its first and last d/2 there."""
    from aicad.kits.wiring.cables import motions_of

    if motions is None:
        def motions(p):
            return motions_of(p, top)[0]

    from aicad.kits.wiring.clips import is_clip

    own = port_origin(port).owner
    moved = motions(own)
    host = (own.host,) if is_clip(own) else ()  # W2: a catalogue clip sits on its host (it moves with it)
    return (own, *host, *(p for p in jointed(own) if motions(p) == moved))


def span_stops(cable, enter) -> tuple:
    """Each free span's two stops along `cable`, in order, as `kernel.cables` lays its spans out (ends[0], `route`'s
    clips, clamps and chains, each chain entered by its bracket in `enter`, ends[1]): a port, or None at a chain's
    mouth."""
    from aicad.core.part import Port
    from aicad.kits.wiring.cables import route

    seq = [cable.ends[0], *(item for item, _ in route(cable, enter)), cable.ends[1]]
    return tuple(tuple(s if isinstance(s, Port) else None for s in pair) for pair in zip(seq, seq[1:]))


def seated_by_every_span(cable, top) -> tuple:
    """The parts that each free span of `cable` has a stop on (`sits_on`), whichever bracket each of its chains is
    entered by (`span_stops`): `turns` leaves these out of the cable's whole sweep. Any other part a
    stop sits on is swept against the spans `cables_ok`'s clear doesn't read it against: those none of whose own two
    stops sits on it, and whose ends move apart from it (`kernel.measure._Bands.cleared`). leaving every stop's parts out of the whole cable, a carriage holding the cable's junction ran its skirt through
    the same cable's span along the base, and neither check read it."""
    import itertools

    seats: dict = {}

    def on(port) -> dict:
        if id(port) not in seats:
            seats[id(port)] = {id(p): p for p in sits_on(port, top)}
        return seats[id(port)]

    found = None
    chains = cable.chains
    for sides in itertools.product(("fixed", "moving"), repeat=len(chains)):
        for stops in span_stops(cable, {id(c): side for c, side in zip(chains, sides)}):
            here = {k: p for s in stops if s is not None for k, p in on(s).items()}
            found = here if found is None else {k: p for k, p in found.items() if k in here}
    return tuple((found or {}).values())


def _assemblies(top) -> list:
    out = [top]
    for c in top.children.values():
        if c.kind == "assembly":
            out += _assemblies(c)
    return out


def waypoint_motions(cable) -> list:
    """`[(what, motion, part), ...]`: each motion its build() declares (`aicad.mechanism.moving.declared_motions`, at or below
    the cable's assembly) that moves one of the cable's ends, clips or chains (`what`, the port or chain), with the
    part on its line it moves (the lowest; for a chain a slide rolls, the chain), once per waypoint."""
    from aicad.mechanism.moving import declared_motions

    found = []
    for what, part in [(p, port_origin(p).owner) for p in cable.stops] + [(c, c) for c in cable.chains]:
        line = [part]
        while line[-1] is not cable.owner and line[-1].owner is not None:
            line.append(line[-1].owner)
        seen = set()
        for k, holder in enumerate(line[1:], start=1):
            for m in declared_motions(holder):
                mover = next((x for x in line[:k] if any(x is y for y in m.moving)), None)
                if mover is None and any(part is c for c in getattr(m, "chains", ())):
                    mover = part  # it rolls the chain: its moving bracket
                if mover is not None and id(m) not in seen:
                    seen.add(id(m))
                    found.append((what, m, mover))
    return found


def motions_above(cable) -> list:
    """`[(what, motion, part, holder), ...]`: each motion declared above the cable's assembly (in `holder`'s build(),
    up to the root) that moves one of its ends, clips or chains through a part below that assembly (`part`, the
    lowest on its line), not the assembly whole (the owner gap's residual).
    The cable's own cables_ok can't sample it, and laid without it the span is k_fixed and one length, short by up to
    its travel."""
    from aicad.mechanism.moving import declared_motions

    found, seen = [], set()
    for what, part in [(p, port_origin(p).owner) for p in cable.stops] + [(c, c) for c in cable.chains]:
        line = [part]
        while line[-1] is not cable.owner and line[-1].owner is not None:
            line.append(line[-1].owner)
        if line[-1] is not cable.owner:
            continue  # not below it: the gate's refusal
        below = line[:-1]  # the waypoint's part up to, not including, the cable's assembly
        holder = cable.owner.owner
        while holder is not None:
            for m in declared_motions(holder):
                mover = next((x for x in below if any(x is y for y in m.moving)), None)
                if mover is not None and id(m) not in seen:
                    seen.add(id(m))
                    found.append((what, m, mover, holder))
            holder = holder.owner
    return found


def _carrier(motion, listed: set, top):
    """The first motion sampled itself (`sampled`) that carries `motion`, however deep, and that by= does not list
    (`listed`, the ids it does) or that is declared above `top` (the cable's assembly: a motion there can't be sampled
    with its spans, as `motions_above`'s): `(carried, carrier, holder)`, `carried` the one whose ground it moves
    (`MotionKind.base`: a linkage's ground link, a swing's rides), `motion` itself or a listed carrier of it, `holder`
    the assembly declaring the carrier; None when every carrier is listed. The lamp's lower arm under the upper's
    elbow block, a Slide under the lower's ground. Carriers are looked for in every assembly from the ground's up to
    the model's root. Slides on slides are not carriers (their shifts sum, as `combine`'s)."""
    above = set()
    node = top.owner
    while node is not None:
        above.add(id(node))
        node = node.owner
    todo, seen = [motion], {id(motion)}
    while todo:
        m = todo.pop(0)
        for o, holder in _carriers(m):
            if id(o) not in listed or id(holder) in above:
                return m, o, holder
            if id(o) not in seen:
                seen.add(id(o))
                todo.append(o)
    return None


def _carriers(motion) -> list:
    """`[(carrier, holder), ...]`: the motions sampled itself (`sampled`) that move `motion`'s ground
    (`MotionKind.base`), each with the assembly declaring it, any holding the ground up to the root: one level of
    `_carrier`."""
    from aicad.mechanism.moving import declared_motions

    kind = motion.kinematics()
    base = kind.base()
    holders = []
    for unit in base:
        node = unit.owner
        while node is not None:
            holders.append(node)
            node = node.owner
    out = []
    for holder in dict.fromkeys(holders):
        for o in declared_motions(holder):
            if o is motion or not sampled(o) or o.kinematics().word == kind.word == "slide":
                continue
            if any(_moved(o, u) for u in base) and all(o is not x for x, _ in out):
                out.append((o, holder))
    return out


def _moved(motion, part) -> bool:
    """Whether `part`, or an assembly holding it, is among `motion`'s moving parts."""
    while part is not None:
        if any(part is x for x in motion.moving):
            return True
        part = part.owner
    return False


def _kept(machine) -> set:
    """The ids of every motion a build() in `machine`'s model keeps (`aicad.mechanism.moving.declared_motions`): the motions a
    cable's spans are laid from (Decision 6)."""
    from aicad.mechanism.moving import declared_motions

    root = machine
    while root.owner is not None:
        root = root.owner
    return {id(m) for holder in _assemblies(root) for m in declared_motions(holder)}


def _moves(motion, cable):
    """The first of `cable`'s ends, clips and chains that `motion` moves (it or an assembly holding it is among the
    motion's moving parts, or the motion rolls the chain), or None."""
    for what, part in [(p, port_origin(p).owner) for p in cable.stops] + [(c, c) for c in cable.chains]:
        p = part
        while p is not None:
            if any(p is x for x in motion.moving):
                return what
            p = p.owner
        if any(part is c for c in getattr(motion, "chains", ())):
            return what
    return None


def sampled(motion) -> bool:
    """Whether cables_ok samples `motion` itself (E2, read from its kind, never its class): one whose poses a
    consumer walks (`MotionKind.posed`: a Slide's travel, a Swing's turn, a Linkage's drive, any of them nested),
    over a range (not a Spin's period)."""
    kind = motion.kinematics()
    return kind.posed and len(kind.coordinates()) == 1 and not kind.coordinates()[0].sampled


def _slid(motion, part) -> bool:
    """Whether `motion` is a `Train` that moves `part` as one of its slid links' members (`Train.slide`), or as a
    part one of them carries: its motion is that link's Slide's travel, so the Slide sampled samples it. A Follower
    is never: it lifts its part along its own line, on top of whatever carries it, and that lift is never sampled
    (rules re-review N1: a kept Slide carrying the lifted part let it through)."""
    if motion.kinematics().word != "train":
        return False
    member = dict(motion.carried).get(part, part)
    return motion.slide(member) is not None


def _unsampled(lead: str, motion, part=None) -> str:
    """The one refusal for a motion cables_ok can't sample (a `Follower`, a `Train`, a `Spin`): `lead` says where it
    was met."""
    kind, word = type(motion).__name__, motion.kinematics().word
    if word == "follower":
        fix = (f"end the cable on a part a Slide, a Swing or a Linkage moves ({short_name(motion.rides_on)}, which the "
               f"Follower rides on) or on a still part, and list that motion")
    elif word == "spin":
        fix = (f"a cable can't follow a part that spins without end: end it on a part that doesn't spin (the one "
               f"{short_name(motion.part)} turns in) and leave the {kind} out of by=, or give the turn a range "
               f"(mech.Swing(..., range=...))")
    else:
        moved = short_name(part) if part is not None else "its moving member"
        fix = (f"keep the mech.Slide that carries {moved} in build() (self.travel = mech.Slide(...)) and list it in "
               f"by=: a Train's member is sampled through the Slide that carries it")
    return (f"cables_ok: {lead} a {kind} ({value_text(motion)}), which cables_ok can't sample (it samples a "
            f"mech.Slide's travel, a mech.Swing's turn and a mech.Linkage's drive, each over its range): {fix}")


def override_of(motion) -> str | None:
    """The `-o` override that sets where `motion` is (W1 spec §5, Decision 21): the parameter, at its own assembly or
    the highest above it, holding the very value given as its `at=` (`Slide(..., at=self.pos)` in an assembly built
    `XStage(pos=self.x_pos)`): a root's bare (`x_pos`), another's by its path (`router.x.pos`); None when no parameter
    holds it, or when two of that assembly's parameters hold the very same object (a shared default: which one the
    slide reads can't be told, so the pose is named by its label)."""
    value = getattr(motion, "at_value", None)
    if value is None:
        return None
    found, holder = None, motion.part.owner
    while holder is not None:
        names = [name for name in type(holder)._param_specs if vars(holder).get(name) is value]
        if names:
            found = (holder, names)
        holder = holder.owner
    if found is None or len(found[1]) > 1:
        return None
    part, [name] = found
    return name if part.owner is None else f"{part.path}.{name}"


@declares(many=True)
def cables_ok(machine, *, by=(), down="-z", ambient=40) -> tuple:
    """Each of `RULES` for every cable below `machine` (`self`, at any depth: the root's vouches for its
    sub-assemblies' cables) and each of `CHAIN_RULES` for every chain one rides (W1 spec §6), the poses over `by`:
    the motions (`mech.Slide`s, `mech.Swing`s and `mech.Linkage`s, or a sub-assembly's exported travel) that move
    the cables' ends, clips and chains, every one of them listed, each kept by a build() (Decision 6: the spans are
    laid from those); E2: their poses are the mechanism's (`aicad.mechanism.Mech`), a motion riding another's body
    carried by it (a linkage grounded on another's link, a swing riding a slide's carriage).
    A tuple of declarations; refused at the call for a motion left out, one no build() keeps, and a waypoint a
    `Follower` or a `Train` moves (neither can be sampled; a Train's slid member a kept Slide moves is that Slide's),
    a Follower or a Train listed in by= (one that moves no waypoint: told to leave it out).

    W2: each of `CLIP_RULES` for each catalogue clip below `machine` (a clip no cable passes too): `fits` (the bundle
    through it in its window), `tie` (its tie holding the bundle), `mount` (the clip on its host, by family and the
    host's process), `adhesive` (a stuck-on base's temperature, surface, load and hang: warnings), `hold` (the
    steady load against its tie: info) and `clear` (its body clear of every part but its host, every other clip and
    every cable it doesn't hold: W2 fix E2), each naming its source and a row or fix that passes. `down` is gravity in
    `machine`'s axes ("-z", or a vector): the span table's horizontal or vertical, and a span hanging from an adhesive
    clip.

    W3: `ambient` is the room's temperature in °C, a plain number (spec Decision 6): the `current` rule reads each
    conductor's rating at it (Kollmorgen's factors; past 60°C not rated)."""
    from aicad.mechanism.moving import unexported
    from aicad.mechanism import motion_of
    from aicad.mechanism.moving import Exported

    source = caller_source()
    if not isinstance(machine, Assembly):
        raise ModelError(f"cables_ok takes the assembly whose cables it checks, cables_ok(self, by=[...]) in its "
                         f"checks(), got {value_text(machine)}", code="bad-check-args", source=source)
    from aicad.core.directions import direction

    try:  # W2: gravity in this assembly's axes, for the span table and an adhesive mount's hang
        down_v = direction(down, "cables_ok down", source)
    except ModelError:
        raise ModelError(f"cables_ok down is gravity in this assembly's axes (\"-z\", or a vector), got "
                         f"{value_text(down)}", code="bad-check-args", source=source) from None

    if not is_number(ambient):
        raise ModelError(f"cables_ok ambient is the room's temperature in °C, a plain number (ambient=40), got "
                         f"{value_text(ambient)}", code="bad-check-args", source=source)
    motions = tuple(motion_of(m, "cables_ok by", source) for m in (by if isinstance(by, (list, tuple)) else [by]))
    motions = tuple({id(m): m for m in motions}.values())  # once each: a slide listed twice is one axis, not two
    cables = cables_below(machine)
    if not cables:  #: first, before anything by= lists
        raise ModelError(f"cables_ok: {machine.path} has no Cable below it: declare one in build(), "
                         f"Cable(\"CF10_4X05C\", ends=(a, b), via=[...])", code="bad-check-args", source=source)
    for m in motions:
        if not isinstance(m, Exported) or not hasattr(m, "moving"):
            raise ModelError(f"cables_ok by= lists the motions that move the cables' ends (mech.Slide, mech.Swing, "
                             f"mech.Linkage, or a sub-assembly's exported travel: self.x.travel), got {value_text(m)}",
                             code="bad-check-args", source=source)
        if not sampled(m):
            if not any(_moves(m, c) is not None for c in cables):  # (rules re-review M1)
                raise ModelError(f"cables_ok: by= lists a {type(m).__name__} ({value_text(m)}), which moves no "
                                 f"cable's end, clip or chain here: leave it out of by= (it lists the motions that "
                                 f"move them)", code="bad-check-args", source=source)
            raise ModelError(_unsampled("by= lists", m), code="bad-check-args", source=source)
        if m.tie is not None or m.ties:
            raise ModelError(f"cables_ok by= lists {value_text(m)}, which is tied to another motion (mech.tie): a "
                             f"cable is sampled over each motion's range on its own, and a tied family moves as one; "
                             f"list untied motions", code="bad-check-args", source=source)
        fix = unexported(machine, m)
        if fix is not None:
            raise ModelError(f"cables_ok by: {short_name(m.part)}'s motion is inside a sub-assembly that does not "
                             f"export it: {fix}", code="encapsulation", source=source)
    kept = _kept(machine)
    for m in motions:  # Decision 6: a cable's spans are laid from the motions build() keeps
        hit = next(((c, w) for c, w in ((c, _moves(m, c)) for c in cables) if w is not None), None)
        if id(m) not in kept and hit is not None:
            raise ModelError(f"cables_ok by= lists {value_text(m)}, which no build() keeps (made in checks() or by a "
                             f"method): it moves {short_name(hit[0])}'s {getattr(hit[1], 'name', hit[1])}, and a "
                             f"cable's spans are laid from the motions build() keeps (k_moving where they move a "
                             f"span's ends apart), so its spans would be laid as if it moved nothing: make it in "
                             f"build() (self.slide = mech.Slide(...), "
                             f"exported as self.port(\"travel\", self.slide) for a parent) and list that",
                             code="bad-check-args", source=source)
    listed = {id(m) for m in motions}
    for cable in cables:
        for what, m, part, holder in motions_above(cable):  #
            fix = unexported(holder, m) or f"declare it in {build_name(cable.owner)} and export it"
            raise ModelError(f"cables_ok: {short_name(cable)}'s {getattr(what, 'name', what)} moves with "
                             f"{short_name(part)}'s motion, declared above {short_name(cable.owner)} in "
                             f"{build_name(holder)}: it can't be sampled here (the motions a cable's spans are laid "
                             f"from are its assembly's): {fix}", code="encapsulation", source=source)
        found = waypoint_motions(cable)
        took = [(what, part) for what, m, part in found if sampled(m)]
        for what, m, part in found:
            name = getattr(what, "name", what)
            if not sampled(m):
                if _slid(m, part) and any(w is what and p is part for w, p in took):
                    continue  # a Train's slid member a Slide also moves: that Slide's travel is the Train's motion
                raise ModelError(_unsampled(f"{short_name(cable)}'s {name} moves with {short_name(part)}'s motion,",
                                            m, part), code="bad-check-args", source=source)
            if id(m) not in listed:
                raise ModelError(f"cables_ok: {short_name(cable)}'s {name} moves with "
                                 f"{short_name(m.part)}'s motion, which by= does not list: add its travel (exported: "
                                 f"self.<child>.travel) to cables_ok(self, by=[...])", code="bad-check-args",
                                 source=source)
            hit = _carrier(m, listed, cable.owner)  # E2: a listed motion riding another's, however deep: listed too
            if hit is not None:
                via = "," if hit[0] is m else (f", carried by {short_name(hit[0].part)}'s motion "
                                              f"({value_text(hit[0])}),")
                if not is_below(hit[2], cable.owner):  # declared above: listed or not, never sampled here
                    raise ModelError(f"cables_ok: {short_name(cable)}'s {name} moves with {short_name(part)}'s "
                                     f"motion{via} which rides on {short_name(hit[1].part)}'s motion "
                                     f"({value_text(hit[1])}), declared above {short_name(cable.owner)} in "
                                     f"{build_name(hit[2])}: it can't be sampled here (the motions a cable's spans "
                                     f"are laid from are its assembly's): declare it in {build_name(cable.owner)}, "
                                     f"exported, and list it", code="encapsulation", source=source)
                raise ModelError(f"cables_ok: {short_name(cable)}'s {name} moves with "
                                 f"{short_name(part)}'s motion{via} which rides on {short_name(hit[1].part)}'s motion "
                                 f"({value_text(hit[1])}), which by= does not list: add it (exported: "
                                 f"self.<child>.travel) to cables_ok(self, by=[...]), the motions carried and carrying "
                                 f"together", code="bad-check-args", source=source)
    circuit = {id(c): circuit_cables(c) for c in cables}
    out = [CableRule(machine, c, rule, motions, down_v, alongside(c), ambient,
                     circuit[id(c)] if rule in ("current", "resistance") else (),
                     name=f"cables_ok({short_name(c)}): {rule}", source=source) for c in cables for rule in RULES]
    for chain in chains_of(cables):
        out += [ChainRule(machine, chain, chain_cables(chain), rule, name=f"cables_ok({short_name(chain)}): {rule}", source=source)
                for rule in CHAIN_RULES]
    from aicad.kits.wiring.clips import clip_cables

    for clip_ in clips_below(machine):  # W2 spec §7
        out += [ClipRule(machine, clip_, clip_cables(clip_), rule, motions, down_v,
                         name=f"cables_ok({short_name(clip_)}): {rule}", source=source) for rule in CLIP_RULES]
    for sheath in sheaths_below(machine):  # sheaths spec §2
        out += [SheathRule(machine, sheath, sheath.members, rule, motions,
                           name=f"cables_ok({short_name(sheath)}): {rule}", source=source) for rule in SHEATH_RULES]
    return tuple(out)
