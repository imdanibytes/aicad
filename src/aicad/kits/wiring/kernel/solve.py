"""Cables in the kernel (W1 spec §4, §5): a `Cable`'s waypoints read once its assembly has placed its other children
(`port_frame`), moved at a sweep's step by what holds each (`port_origin`'s owner; a chain's brackets through
`moves.rolls`), solved as free spans (`aicad.kits.wiring.path.span`) and chain sections, and its body: a circle of its
od swept along each piece of the path on its own (`BRepOffsetAPI_MakePipe`).

All lengths mm, in the solving node's frame (the declaring assembly's while it is evaluated; the world in a check)."""
import math
from dataclasses import dataclass

from OCP.BRep import BRep_Builder
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakeWire
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakePipe
from OCP.GC import GC_MakeArcOfCircle
from aicad.kernel.occt_errors import OCCT_ERRORS
from OCP.TopoDS import TopoDS_Compound
from OCP.gp import gp_Ax2, gp_Circ, gp_Dir, gp_Pnt

from aicad.core.part import Port, port_origin
from aicad.errors import AicadError
from aicad.kernel.evaluate import Built, port_frame
from aicad.kernel.faces import FaceKey, faces_of, volume
from aicad.kernel.flexible_body import StrungBody
from aicad.kernel.tagged import TaggedShape
from aicad.kernel.units import _below, fresh, rel
from aicad.kits.wiring.path import PIECE_TOL, PathLine, Way, chain_line, moved_piece, moved_spans, reversed_piece
from aicad.kits.wiring.cables import CableError, held_ways, plan_of, route, stop_port
from aicad.refs.tags import Tag, TagTable
from aicad import flexible
from aicad.traits import has
from aicad.kernel.common import moved_point as _moved

VOLUME_TOL = 0.01  # each piece's pipe within 1% of πr²·its length (OCCT-049: a pipe that stopped at a kink is short)
# mm: a piece shorter than this is left out of the body, a gap nothing resolves (OCCT-051: MakePipe along a spine
# under about 3e-4mm returns an invalid solid, a third of πr²L under 1e-4mm, or throws); the path keeps its length
DRAW_TOL = 1e-3


def is_cable(part) -> bool:

    return has(part, "cable")


def stop_way(node: Built, port, moves=None) -> Way:
    """An end's or a clip's frame as an oriented point (its origin, its n), moved at `moves` by what holds it: the
    part of the port it forwards (`port_origin`), keyed by its path below `node` (a forwarded port's owner, the
    forwarding assembly, is no unit, and no step moves it). A catalogue clip's `cable` port (W2) is lifted to the
    cable's axis: its seat plus half the bundle through it, for a clip the cable rests on (`clip_lift`)."""
    frame = port_frame(node, port)
    owner = port_origin(port).owner
    origin = frame.origin
    lift = clip_lift(node, owner)
    if lift is not None:
        origin = tuple(o + lift[0] * z for o, z in zip(origin, lift[1]))
    trsf = None if moves is None else moves.get(rel(node, owner))
    point, n = _moved(origin, frame.n, trsf)
    return Way(point, n)


def clip_lift(node: Built, part):
    """`(mm, z)`: how far a catalogue clip's cable port is lifted to the cable's axis (half the bundle through it, a
    clip the cable rests on: W2 spec §4; 0 for one that holds it in its opening) and its face's normal in `node`'s
    frame; None for any other part."""
    from aicad.kits.wiring.clips import clip_bundle

    if not has(part, "clip"):
        return None
    built = _below(node, part)
    z = gp_Dir(0, 0, 1)
    if built is not None and built.placement is not None:
        z = z.Transformed(built.placement)
    lift = 0.0 if part.spec.axis_fixed is not None else clip_bundle(part) / 2
    return lift, (z.X(), z.Y(), z.Z())


# The lanes in a clip several cables share (sheaths spec §1): each member's place in the bundle's section, a ring at
# (D - d)/2 off its axis, the first lane across the clip (its face's normal x the run), the rest round it evenly; each
# member given the lane facing the way it breaks out (up to this many members by trying every order, then by angle)
LANE_ORDERS = 6


def lanes(node: Built, clip) -> dict:
    """id(cable) -> `(offset, before, after)` for each cable through `clip` (W2: every cable in the model through it),
    as built in `node`'s frame: its lane's offset from the bundle's axis (a 3-vector, mm) and whether it breaks out of
    the bundle on the side of the stop before the clip in its `via` and on the side of the one after (the span there is
    not one another cable runs straight along to that clip too: a sheath's). {} for a clip one cable or none passes.
    Once per node (kept on it: every cable through the clip, at every pose, reads the same lanes)."""
    import itertools

    import numpy as np

    from aicad.kits.wiring.cables import model_cables
    from aicad.kits.wiring.clips import clip_bundle, clip_cables
    from aicad.kits.wiring.sheaths import passes

    store = node.__dict__.setdefault("_lanes", {})
    key = id(clip)
    if key in store:
        return store[key][1]
    cables = clip_cables(clip)
    out = {}
    if len(cables) >= 2:
        D = clip_bundle(clip)
        way = stop_way(node, stop_port(clip))
        p, t = np.asarray(way.point), np.asarray(way.direction, dtype=float)
        z = np.asarray(clip_lift(node, clip)[1], dtype=float)
        y = np.cross(z, t)
        y = y / (np.linalg.norm(y) or 1.0)
        z = np.cross(t, y)
        everyone = model_cables(clip)
        wants, sides = [], []
        for c in cables:
            i = next(j for j, v in enumerate(c.via) if v is clip)
            near = [c.via[i - 1] if i > 0 else c.ends[0], c.via[i + 1] if i + 1 < len(c.via) else c.ends[1]]
            broke = [not (_is_clip(n) and any(o is not c and passes(o, (n, clip)) for o in everyone)) for n in near]
            want = np.zeros(3)
            for n, b in zip(near, broke):
                at = _where(node, n, p) if b else None
                if at is not None:
                    v = np.asarray(at) - p
                    v = v - np.dot(v, t) * t
                    norm = np.linalg.norm(v)
                    if norm > 1e-9:
                        want += v / norm
            wants.append(np.array([np.dot(want, y), np.dot(want, z)]))
            sides.append(broke)
        n = len(cables)
        ds = [c.spec.od.value for c in cables]

        def placed(order):  # the members round the ring in `order`: each one's angle
            angles = ring([ds[i] for i in order], D)[0]
            out_ = [0.0] * n
            for i, a in zip(order, angles):
                out_[i] = a
            return out_

        def score(angles):
            return round(sum(float(np.dot(wants[i], (math.cos(a), math.sin(a)))) for i, a in enumerate(angles)), 9)

        if n <= LANE_ORDERS:
            angles = max((placed(o) for o in itertools.permutations(range(n))), key=score)
        else:
            angles = placed(sorted(range(n), key=lambda i: math.atan2(wants[i][1], wants[i][0]) % (2 * math.pi)))
        for i, c in enumerate(cables):
            rho = lane_radius(D, c.spec.od.value)
            off = rho * (math.cos(angles[i]) * y + math.sin(angles[i]) * z)
            out[id(c)] = (tuple(float(x) for x in off), sides[i][0], sides[i][1])
    store[key] = (clip, out)  # the clip kept, so its id holds while the node does
    return out


def ring(ods, D: float) -> tuple:
    """`(angles, fits)`: members of `ods` (mm, in order round the ring) laid at the wall of a bundle of `D`, each at
    (D - d)/2 off its axis, its angle in the section (rad, 0 across the clip, then out of its face): each touching the
    one before (the angle their two diameters need at those radii), the slack left shared evenly between them (none past
    π); `fits`
    whether they go round in one turn (Glenair's D is a mean: some mixes need more, and then they are spread evenly,
    some overlapping, inside the fan-out `apart` allows)."""
    n = len(ods)
    if n < 2:
        return [0.0] * n, True
    rhos = [lane_radius(D, d) for d in ods]

    def gap(i, j):  # the angle between two neighbours touching (more than π: they can't, even opposite)
        a, b, c = rhos[i], rhos[j], (ods[i] + ods[j]) / 2
        if c > a + b + 1e-9:
            return 2 * math.pi
        if a <= 1e-9 or b <= 1e-9:
            return math.pi
        return math.acos(max(-1.0, min(1.0, (a * a + b * b - c * c) / (2 * a * b))))

    gaps = [gap(i, (i + 1) % n) for i in range(n)]
    if n == 2:
        gaps = [max(gaps[0], math.pi)] * 2
    total = sum(gaps)
    fits = total <= 2 * math.pi + 1e-9 and all(g <= math.pi + 1e-9 for g in gaps)
    if not fits:
        return [2 * math.pi * k / n for k in range(n)], False
    left = 2 * math.pi - total  # the slack, shared evenly by the gaps under π, none taken past π (a gap past π is
    while left > 1e-12:          # the shorter way round the other side: two lanes nearer, not further apart)
        open_ = [i for i, g in enumerate(gaps) if g < math.pi - 1e-12]
        if not open_:
            break
        share = left / len(open_)
        for i in open_:
            add = min(share, math.pi - gaps[i])
            gaps[i] += add
            left -= add
    angles, at = [], 0.0
    for g in gaps:
        angles.append(at)
        at += g
    centres = [(r * math.cos(a), r * math.sin(a)) for r, a in zip(rhos, angles)]
    if any(math.dist(centres[i], centres[j]) < (ods[i] + ods[j]) / 2 - 1e-6  # two that are not neighbours
           for i in range(n) for j in range(i + 1, n)):
        return [2 * math.pi * k / n for k in range(n)], False
    return angles, True


def lane_radius(D: float, d: float) -> float:
    """mm: how far a member of od `d` lies off the axis of a bundle of `D`, at its wall: (D - d)/2."""
    return max(D - d, 0.0) / 2


def _where(node: Built, item, near):
    """Where a via item or an end sits as built: a port's origin, a clip's axis, a chain's bracket nearer `near`; None
    when it is not below `node` (a cable declared above it shares the clip: its lane faces no way)."""
    try:
        if isinstance(item, Port) or _is_clip(item):
            return tuple(port_frame(node, stop_port(item)).origin)
        fixed, moving = (tuple(port_frame(node, b).origin) for b in (item.fixed, item.moving))
    except AicadError:
        return None
    return min((fixed, moving), key=lambda q: math.dist(q, tuple(near)))


def laned(node: Built, clip, cable, entry: Way, leave: Way, moves=None) -> tuple:
    """`(entry, leave)` of `cable`'s straight through `clip`, each moved off the bundle's axis to its lane (`lanes`) on
    a side it breaks out of the bundle on (sheaths spec §1: it leaves its place in the tie, so two members are never
    drawn into one another there); at `moves` the lane turns with the clip."""
    found = lanes(node, clip).get(id(cable))
    if found is None:
        return entry, leave
    off, before, after = found
    trsf = None if moves is None else moves.get(rel(node, clip))
    if trsf is not None:
        from OCP.gp import gp_Vec

        v = gp_Vec(*off).Transformed(trsf)
        off = (v.X(), v.Y(), v.Z())
    # `entry` faces the stop before the clip in its via (`route` keeps the via's order)
    if before:
        entry = Way(tuple(a + b for a, b in zip(entry.point, off)), entry.direction)
    if after:
        leave = Way(tuple(a + b for a, b in zip(leave.point, off)), leave.direction)
    return entry, leave


def label(node: Built, port) -> str:
    """A port as a cable's messages name it: its path below `node` (`x.plate.z_join`)."""
    return f"{rel(node, port.owner)}.{port.name}"


def chain_at(node: Built, chain, moves=None, decl=None) -> tuple:
    """`(q, rigid, built)`: the chain's moving end's place at `moves` (mm from mid-stroke, as its re-solver reads it,
    `aicad.flexible.body(chain).travel`: its slide's roll, `moves.rolls`), the rigid move another motion gives the whole chain (None), its placed
    node. The moving bracket goes with the carriage; `moves.get(chain)` alone is the roll's half travel (R1)."""
    built = _below(node, chain)
    key = rel(node, chain)
    rolled = None if moves is None else getattr(moves, "rolls", {}).get(key)
    if rolled is None:
        return chain.place.value, None if moves is None else moves.get(key), built
    rigid, travel = rolled
    return chain.place.value + flexible.body(chain).travel(built, travel, decl), rigid, built


def clamp_way(node: Built, chain, port, slot: float, moves=None, decl=None) -> Way:
    """A chain's external clamp as the cable passes it (Decision 24): the clamp port's frame (`stop_way`), its origin
    offset `slot` across the chain's width (the cable's place in the layout, as it leaves the bracket)."""
    way = stop_way(node, port, moves)
    _, rigid, built = chain_at(node, chain, moves, decl)
    across = gp_Dir(0, 1, 0)
    if built.placement is not None:
        across = across.Transformed(built.placement)
    if rigid is not None:
        across = across.Transformed(rigid)
    point = tuple(p + slot * c for p, c in zip(way.point, (across.X(), across.Y(), across.Z())))
    return Way(point, way.direction)


@dataclass(frozen=True)
class ChainSection:
    """A cable's section through a chain: `chain`, its `pieces` in the cable's order, its `length` (the chain's
    own), `enter` ("fixed" or "moving": the bracket it enters by), `way_in` and `way_out` (the brackets as the cable
    passes them)."""

    chain: object
    pieces: tuple
    length: float
    enter: str
    way_in: Way
    way_out: Way


def section(node: Built, chain, enter: str, slot: float, moves=None, decl=None) -> ChainSection:
    """The cable's section through `chain` at `moves`, on the neutral line offset `slot` across the width, entering
    by `enter`."""
    q, rigid, built = chain_at(node, chain, moves, decl)
    s = chain.spec

    def move(p):
        out = gp_Pnt(*p)
        if built.placement is not None:
            out = out.Transformed(built.placement)
        if rigid is not None:
            out = out.Transformed(rigid)
        return (out.X(), out.Y(), out.Z())

    pieces = [moved_piece(p, move) for p in chain_line(chain.length.value, s.r.value, s.outer_h.value, q, slot)]
    if enter == "moving":
        pieces = [reversed_piece(p) for p in reversed(pieces)]
    return ChainSection(chain, tuple(pieces), chain.length.value, enter, Way(pieces[0].start, pieces[0].tangent),
                   Way(pieces[-1].end, pieces[-1].end_tangent))


@dataclass(frozen=True)
class ClipHeld:
    """A cable's straight through a catalogue clip (W2 spec §4): `clip`, its `label` and `port`, its `pieces` (one line
    `width` long at the cable's axis), its `length`, `way_in` and `way_out` (the clip's entry and exit as the cable
    passes it)."""

    clip: object
    label: str
    port: object
    pieces: tuple
    length: float
    way_in: Way
    way_out: Way


@dataclass(frozen=True)
class Free:
    """A free span: its `index`, the stops it runs between (`a`, `b` their labels; `stop_a`, `stop_b`: ("port",
    port) or ("fixed" | "moving", chain)), `way_a`, `way_b`, `radius`, `moving` (k_moving: its ends move apart), its
    `span` (None: it can't turn at `radius`) and `pieces` (the chord when it can't, so the failure shows where; humped
    where it lies over another cable, crossings spec §2), `extra` the length its humps add (in `length`)."""

    index: int
    a: str
    b: str
    stop_a: tuple
    stop_b: tuple
    way_a: Way
    way_b: Way
    radius: float
    moving: bool
    span: object
    pieces: tuple
    rho: float | None = None  # W2: its swept radius, the cable's or its bundle's (`cable.CablePlan.rhos`); None: the cable's
    extra: float = 0.0  # crossings spec §2: mm its humps add

    def swept_radius(self, cable) -> float:
        """What a sweep and a clearance read this span at (mm): its bundle's radius where its clips' cables share it,
        else `cable`'s own."""
        return self.rho if self.rho is not None else cable.spec.od.value / 2

    @property
    def length(self) -> float:
        if self.span is None:
            return math.dist(self.way_a.point, self.way_b.point)
        return self.span.length + self.extra


@dataclass(frozen=True)
class SolvedCable:
    """A cable solved at a pose: its `parts`, each a `Free` span or a chain `ChainSection`, in order along it; its
    `crossings` (crossings spec §2: `kernel.crossings.Crossing`, each laid or why not)."""

    cable: object
    parts: tuple
    crossings: tuple = ()

    @property
    def free(self) -> tuple:
        return tuple(p for p in self.parts if isinstance(p, Free))

    @property
    def sections(self) -> tuple:
        return tuple(p for p in self.parts if isinstance(p, ChainSection))

    @property
    def swept_radii(self) -> dict:
        """Each free span's tag (`pieces`') -> the radius it is swept and cleared at (`Free.swept_radius`)."""
        return {f"span{f.index}": f.swept_radius(self.cable) for f in self.free}

    @property
    def free_length(self) -> float:
        return sum(f.length for f in self.free)

    @property
    def chain_length(self) -> float:
        return sum(s.length for s in self.sections)

    @property
    def held(self) -> tuple:
        """W2: its straights through catalogue clips, in order."""
        return tuple(p for p in self.parts if isinstance(p, ClipHeld))

    @property
    def held_length(self) -> float:
        return sum(h.length for h in self.held)

    def lines(self) -> list:
        """The pieces a sweep draws of it (`drawn`, its free spans')."""
        return drawn(self, free_only=True)

    def pieces(self, free_only: bool = False) -> list:
        """`(tag, piece)` in order: `span<i>` for a free span's, `chain<j>` for a chain section's, `clip<k>` for a clip's
        straight (W2: with the chain sections, never swept: inside its clip)."""
        out, j, k = [], 0, 0
        for p in self.parts:
            if isinstance(p, Free):
                out += [(f"span{p.index}", q) for q in p.pieces]
                continue
            if isinstance(p, ClipHeld):
                if not free_only:
                    out += [(f"clip{k}", q) for q in p.pieces]
                k += 1
                continue
            if not free_only:
                out += [(f"chain{j}", q) for q in p.pieces]
            j += 1
        return out


def cable_plan(node: Built, cable):
    """`cable`'s plan (`aicad.kits.wiring.cables.plan_of`) from its stops' and its chains' brackets' frames as built, each
    chain's slot the offset its layout gives the cable (`kernel.cable_checks.chain_layout`: every cable riding it);
    once a run (`CheckRun.plans`: (id(node), id(cable)) -> Plan; every sweep's bands read a cable's plan once a run,
    as built; Measured 11)."""
    from aicad.check_run import memo
    from aicad.kits.wiring.kernel.measured import chain_layout

    store = memo("plans")
    if store is not None and (id(node), id(cable)) in store:
        return store[(id(node), id(cable))]
    brackets, slots = {}, {}
    for c in cable.chains:
        fixed, moving = port_frame(node, c.fixed), port_frame(node, c.moving)
        brackets[id(c)] = (Way(tuple(fixed.origin), tuple(fixed.n)), Way(tuple(moving.origin), tuple(moving.n)))
        lay = chain_layout(c)
        slots[id(c)] = lay.offsets[lay.names.index(cable.path)]
    ways = {id(p): stop_way(node, p) for p in cable.stops}
    for c, _, p in cable.clamps:
        ways[id(p)] = clamp_way(node, c, p, slots[id(c)])
    plan = plan_of(cable, ways, brackets, slots)
    if store is not None:
        store[(id(node), id(cable))] = plan
    return plan


def solve_cable(node: Built, cable, moves=None, plan=None, decl=None) -> SolvedCable:
    """`cable` (below `node`'s part) solved at `moves` (a step's; None: as placed) under `plan` (`cable_plan`, read as
    built; computed when None): each free span between two stops at its radius, each chain section the chain's own
    length on its neutral line."""
    return solve_cables(node, cable, [moves], plan, decl)[0]


def solve_cables(node: Built, cable, poses, plan=None, decl=None) -> list:
    """`solve_cable` at each moves of `poses`, every free span of them all solved at once (`moved_spans`: W1 review
    fixes, a sweep's cell reads a cable at nine poses); each humped where it lies over another (crossings spec §2,
    `kernel.crossings.lay`: as solved when neither it nor a span-sheath mate declares `over=`)."""
    from aicad.kits.wiring.kernel.crossings import lay

    plan = cable_plan(node, cable) if plan is None else plan
    stopped = [_stops(node, cable, moves, plan, decl) for moves in poses]
    found = iter(moved_spans([problem for _, problems in stopped for problem in problems]))
    return lay(node, cable, [SolvedCable(cable, tuple(_parts(node, stops, plan, found))) for stops, _ in stopped], poses,
               decl)


def _stops(node: Built, cable, moves, plan, decl) -> tuple:
    """`(stops, problems)`: the cable's stops at `moves`, each `(label, Way, stop)` for an end or a clip, a `ChainSection`
    for a chain; and each free span's `(way a, way b, radius)` between them, in order."""
    stops = []
    a, b = cable.ends
    stops.append((label(node, a), stop_way(node, a, moves), ("port", a)))
    k = 0
    for item, chain in route(cable, plan.enter):
        if _is_clip(item):  # W2: a catalogue clip, straight across its width at its axis
            port = stop_port(item)
            entry, leave = held_ways(stop_way(node, port, moves), plan.signs[k], item.width)
            entry, leave = laned(node, item, cable, entry, leave, moves)  # sheaths spec §1: a breakout at its lane
            stops.append(ClipHeld(item, label(node, port), port, (PathLine(entry.point, leave.point),), item.width, entry,
                              leave))
            k += 1
            continue
        if isinstance(item, Port):  # a clip, or a chain's external clamp
            w = stop_way(node, item, moves) if chain is None else clamp_way(node, chain, item, plan.slot[id(chain)],
                                                                             moves, decl)
            stops.append((label(node, item), Way(w.point, tuple(plan.signs[k] * c for c in w.direction)),
                          ("port", item)))
            k += 1
        else:
            stops.append(section(node, item, plan.enter[id(item)], plan.slot[id(item)], moves, decl))
    w = stop_way(node, b, moves)
    stops.append((label(node, b), Way(w.point, tuple(plan.arrive * c for c in w.direction)), ("port", b)))
    problems = []
    for i, (here, there) in enumerate(zip(stops, stops[1:])):
        wa = here.way_out if isinstance(here, (ChainSection, ClipHeld)) else here[1]
        wb = there.way_in if isinstance(there, (ChainSection, ClipHeld)) else there[1]
        problems.append((wa, wb, plan.radii[i][0]))
    return stops, problems


def _parts(node: Built, stops, plan, found) -> list:
    """The cable's parts, each free span from `found` (an iterator of its spans, in order) and each chain section."""
    parts, i = [], 0
    for here, there in zip(stops, stops[1:]):
        if isinstance(here, ChainSection):
            out = "moving" if here.enter == "fixed" else "fixed"
            la, wa, sa = f"{rel(node, here.chain)}.{out}", here.way_out, (out, here.chain)
            parts.append(here)
        elif isinstance(here, ClipHeld):  # W2: leaving a clip at its exit
            la, wa, sa = here.label, here.way_out, ("port", here.port)
            parts.append(here)
        else:
            la, wa, sa = here
        if isinstance(there, ChainSection):
            lb, wb, sb = f"{rel(node, there.chain)}.{there.enter}", there.way_in, (there.enter, there.chain)
        elif isinstance(there, ClipHeld):
            lb, wb, sb = there.label, there.way_in, ("port", there.port)
        else:
            lb, wb, sb = there
        radius, moving = plan.radii[i]
        span_ = next(found)
        pieces = span_.pieces if span_ is not None else (PathLine(wa.point, wb.point),)
        rho = plan.rhos[i] if plan.rhos else None
        parts.append(Free(i, la, lb, sa, sb, wa, wb, radius, moving, span_, pieces, rho))
        i += 1
    return parts  # its last stop is always ends[1], never a chain


def _is_clip(item) -> bool:

    return has(item, "clip")


def _edge(piece):
    if isinstance(piece, PathLine):
        return BRepBuilderAPI_MakeEdge(gp_Pnt(*piece.start), gp_Pnt(*piece.end)).Edge()
    arc = GC_MakeArcOfCircle(gp_Pnt(*piece.start), gp_Pnt(*piece.mid), gp_Pnt(*piece.end)).Value()
    return BRepBuilderAPI_MakeEdge(arc).Edge()


def _pipe(piece, r: float):
    """A circle of radius `r` swept along one piece, a line or an arc (one smooth edge: OCCT-049 never applies)."""
    circle = gp_Circ(gp_Ax2(gp_Pnt(*piece.start), gp_Dir(*piece.tangent)), r)
    face = BRepBuilderAPI_MakeFace(BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(circle).Edge()).Wire()).Face()
    maker = BRepOffsetAPI_MakePipe(BRepBuilderAPI_MakeWire(_edge(piece)).Wire(), face)
    maker.Build()
    return maker.Shape()


def drawn(solved: SolvedCable, free_only: bool = False, skip=frozenset()) -> list:
    """`(tag, piece)` for each piece `cable_shape` sweeps, in order: those at least `DRAW_TOL` long (OCCT-051), less
    those tagged in `skip` (a sheath holds them: `kernel.sheaths`)."""
    return [(tag, piece) for tag, piece in solved.pieces(free_only)
            if piece.length >= max(DRAW_TOL, PIECE_TOL) and tag not in skip]


PIPE_MEMO = 4096  # pieces' pipes a sweep keeps (`cable_shape`'s memo), the last drawn


def cable_shape(solved: SolvedCable, free_only: bool = False, memo: dict | None = None, skip=frozenset()) -> tuple:
    """`(shape, tags, pipes)`: a circle of the cable's od swept along each piece of its path on its own (a compound of
    one `MakePipe` per piece: OCCT-049, a pipe along a wire stops silently at a joint that is not tangent, and a
    span that can't turn is drawn as its chord), each piece's volume checked against πr²·its length; each face's tag
    (`span<i>`, `chain<j>`), and each piece's pipe (a sweep measures them one by one, `kernel.measure._Pieces`). A
    piece under `DRAW_TOL` is left out (`drawn`: OCCT-051). `free_only`: its free spans alone (a sweep's: the in-chain
    section is the chain's to sweep). `bad-cable`, naming the cable, when OpenCascade cannot sweep it or sweeps it
    short or long. `memo` (W3 speed pass: a sweep's, `kernel.measure._Bands`): `(piece, radius) -> its pipe`, checked,
    so a piece drawn again where it was (a span on the frame, or on a carriage at a position read before) is not
    swept again: its pipe is a function of the piece and the radius alone. The last `PIPE_MEMO` drawn are kept. `skip`:
    the tags of the pieces a sheath holds (sheaths spec §1: the cable breaks out of it), never drawn."""
    cable = solved.cable
    r = cable.spec.od.value / 2
    # W2 spec §5: a sweep (`free_only`) reads a span its clips' cables share as their bundle, D/2 round
    swept = solved.swept_radii if free_only else {}
    builder, compound = BRep_Builder(), TopoDS_Compound()
    builder.MakeCompound(compound)
    tags, pipes = {}, []
    try:
        for tag, piece in drawn(solved, free_only, skip):
            rho = swept.get(tag, r)
            pipe = None if memo is None else memo.pop((piece, rho), None)
            if pipe is not None:
                memo[(piece, rho)] = pipe  # the newest
            else:
                pipe = _pipe(piece, rho)
                want, got = math.pi * rho * rho * piece.length, volume(pipe)
                if abs(got - want) > VOLUME_TOL * want:
                    raise CableError(f"OpenCascade swept {cable.path}'s {tag} {'short' if got < want else 'long'} "
                                     f"({got / want:.0%} of its volume, OCCT-049): report the layout (aicad build "
                                     f"--debug)", source=cable.source)
                if memo is not None:
                    memo[(piece, rho)] = pipe
                    while len(memo) > PIPE_MEMO:
                        del memo[next(iter(memo))]
            builder.Add(compound, pipe)
            pipes.append(pipe)
            for f in faces_of(pipe):
                tags[FaceKey(f)] = tag
    except OCCT_ERRORS:
        raise CableError(f"OpenCascade could not sweep {cable.path}: report the layout (aicad build --debug)",
                         source=cable.source) from None
    return compound, tags, pipes


def cable_built(cable, shape, tags: dict, key=None) -> Built:
    """`cable`'s evaluated child: its body, each face tagged by its piece (`render --highlight diagnostics` colours
    the span that fails)."""
    table = TagTable({k: frozenset({Tag(cable, t)}) for k, t in tags.items()})
    return Built(cable, TaggedShape(shape, table), key=key)


def gate(built: Built, cable) -> None:
    """Refuse a waypoint reached through a child that does not export it (W1 spec §3, A1's refusal in its own words):
    each end's, clip's and external clamp's part (`port.owner`, so a frame port forwarded level by level passes, as
    A1's ports do) and each chain must be the cable's assembly's own child, or exported up to one. `bad-cable`, at the
    cable's line."""
    from aicad.core.part import export_gap
    from aicad.core.part_class import build_name, export_hint

    top = cable.owner
    for target in (*(p.owner for p in cable.stops), *cable.chains):
        if target is not top and not target.path.startswith(top.path + "."):  # (m6): outside it
            common = target.owner
            while common is not None and not (top.path == common.path or top.path.startswith(common.path + ".")):
                common = common.owner
            where = f"declare the Cable in {build_name(common)}, an assembly" if common is not None else \
                "declare the Cable in an assembly"
            raise CableError(f"{target.path} is not below {top.path}, the assembly that declares {cable.name}: "
                             f"{where} every end, clip and chain of it is below", source=cable.source)
        missing = export_gap(cable.owner, target)
        if missing:
            raise CableError(f"{rel(built, target)} is inside {rel(built, missing[0][0])}, which does not export it: "
                             f"{export_hint(missing)}", source=cable.source)


def cable_step(built: Built, cable) -> None:
    """Give `cable` (a child of `built`'s part) its body, solved from the placed frames (W1 spec §4), once its
    waypoints pass the gate. It keeps the empty part's cache key, as a belt's band does (`kits.mech.kernel.belts.BeltBody.draw`)."""
    gate(built, cable)
    shape, tags, _ = cable_shape(solve_cable(built, cable))
    old = built.children[cable.name]
    built.children[cable.name] = cable_built(cable, shape, tags, key=old.key)


class CableBody(StrungBody):
    """A cable's re-solver (`aicad.flexible`, held, W1): solved at a sweep's pose under its plan, read once as built
    (`cable_plan`): a span that can't turn is drawn as its chord, for cables_ok's turn rule to name; a chain's moving
    end past its stroke is the chain's own failure. Its unit: its free spans, piece by piece (the in-chain section is
    never swept), each pipe drawn again measured as the unit made of it (W3 speed pass)."""

    shared = True  # a solve at its holders' moves alike up to a common translation is that solve moved

    def holders(self, bands, cable) -> tuple:
        """What holds its ends and clips, and each chain it rides; and those of each cable it lies over (crossings
        spec §2: `kernel.crossings.holders`), read once per sweep."""
        from aicad.kits.wiring.kernel.crossings import holders as cable_holders

        if id(cable) not in bands._holders:
            bands._holders[id(cable)] = (cable, cable_holders(cable))
        return bands._holders[id(cable)][1]

    def cleared(self, bands, name: str, part, moves: dict, key) -> frozenset:
        """The indices of the cable `name`'s free spans that cables_ok's clear reads against `part`, a part one of its
        stops sits on (`parts.cable_checks.sits_on`): each span one of whose own two stops sits on it (read less d/2
        at that stop), and each span whose two ends the same motions move as move it (they never move apart: read as
        built, as clear reads a still span against the frame). A sweep leaves those out of the cable's pair with
        `part` (`_pair_units`) and reads the rest (leaving every stop's parts
        out of the whole cable, a carriage holding the cable's junction ran its skirt through the same cable's span
        along the base, and neither turns nor clear read it). So each span and stop's part is read by one check: the
        router's spindle cable lies along the left upright, its clip's part, from the clip on the base on, and clear
        reads that (lying on a face passes) where a sweep would read it touching. Empty for a part no
        stop of the cable sits on (the whole cable is swept against it, as before). Each span's stops are read off
        the cable's solve at `moves` (`key` names the pose): its spans run between the same stops at every pose (its
        plan is read once, as built); the motions as clear reads them (`kernel.cable_checks._stop_motions`), declared
        in the node's part or below: a stop's part lies below the cable's owner, which a motion declared above moves
        whole, so they move it alike whichever assembly runs the check."""
        seats = bands.store.setdefault("seats", {})  # (cable path, id(part)) -> its spans clear reads against that
        # part; cable path -> each span's stops' parts and its ends' motions
        k = (name, id(part))
        if k not in seats:
            from aicad.kits.wiring.kernel.measured import _motions, _stop_motions

            if name not in seats:
                from aicad.kits.wiring.cable_checks import sits_on

                frees, on = bands.solved(name, moves, key).free, {}
                for f in frees:
                    for kind, what in (f.stop_a, f.stop_b):
                        if kind == "port" and id(what) not in on:
                            on[id(what)] = frozenset(id(p) for p in sits_on(what, bands.node.part,
                                                                              lambda p: _motions(bands.node, p)))
                sat = tuple(frozenset().union(*(on[id(w)] for kind, w in (f.stop_a, f.stop_b) if kind == "port"))
                            for f in frees)
                ends = [[_stop_motions(bands.node, s) for s in (f.stop_a, f.stop_b)] for f in frees]
                rigid = tuple(a if a == b else None for a, b in ends)
                seats[name] = (sat, rigid, frozenset().union(*sat))
            sat, rigid, stops = seats[name]
            how = _motions(bands.node, part) if id(part) in stops else None
            seats[k] = frozenset() if how is None else frozenset(
                i for i, ids in enumerate(sat) if id(part) in ids or rigid[i] == how)
        return seats[k]

    def draw_all(self, built, cables) -> None:
        """Its owner's cables, and the sheaths laid on them, at once (`sheath_bodies.wiring_steps`)."""
        from aicad.kits.wiring.kernel.sheath_bodies import wiring_steps

        for cable in cables:
            if built.part.kind != "assembly":
                raise CableError(f"{cable.path} belongs in an Assembly's build(), beside the parts it runs between",
                                 source=cable.source)
        wiring_steps(built, cables)

    def solve_all(self, node, cable, poses: list, decl) -> list:
        return solve_cables(node, cable, poses, cable_plan(node, cable), decl)

    def moved_stops(self, node, cable, poses: list) -> list:
        """Each stop whose way at a pose differs from its way at the first, reaching twice the cable's largest span
        radius: the arc at a moved end turns with it, its centre at most R further out and its points 2R."""
        reach = 2 * max((r for r, _ in cable_plan(node, cable).radii), default=0.0)
        out = []
        for port in cable.stops:
            first, *rest = (stop_way(node, port, moves) for moves in poses)
            if any(math.dist(first.point, w.point) > 1e-9 or math.dist(first.direction, w.direction) > 1e-12
                   for w in rest):
                out.append((port_origin(port).owner, first.point, reach))
        return out

    def contact_fix(self, node, cable, solved, location, other: str) -> str:
        from aicad.kits.wiring.kernel.measured import contact_fix

        if solved is None:  # a still cable, as built
            try:
                solved = solve_cable(node, cable)
            except AicadError:
                solved = None
        return contact_fix(cable.path, solved, location, other)

    def solve(self, bands, name: str, moves: dict, key):
        cable = bands.belts[name]
        if name not in bands._plans:
            bands._plans[name] = cable_plan(bands.node, cable)
        sig = bands._signature(cable, moves)
        entry = None if sig is None else bands._shapes.get((name, sig[0]))
        solved = entry[1] if entry is not None else solve_cable(bands.node, cable, moves, bands._plans[name],
                                                                 bands.decl)
        if sig is not None and entry is None:
            bands._shapes[(name, sig[0])] = [sig[1], solved, None]
        return solved

    def unit(self, bands, name: str, solved):
        from aicad.kernel.measure.distance import _Pieces, _Unit
        belt = bands.belts[name]
        shape, tags, pipes = cable_shape(solved, free_only=True, memo=None if fresh() else bands._pipes)
        pieces = drawn(solved, free_only=True)  # one per pipe, in its order
        radii = solved.swept_radii
        keys = [(p.start, p.end, *((p.mid,) if hasattr(p, "mid") else ()), radii[tag])
                for tag, p in pieces]  # each pipe's own radius, as `cable_shape` draws it
        # W3 speed pass: a pipe drawn again (`cable_shape`'s memo) is measured as the unit made of it
        made = []
        for p in pipes:
            hit = None if fresh() else bands._piece_units.get(id(p))
            if hit is None or hit[0] is not p or hit[1] is not belt:
                hit = (p, belt, _Unit(Built(belt, TaggedShape(p, TagTable({}))), divide=False))
                bands._piece_units[id(p)] = hit
                while len(bands._piece_units) > 2 * PIPE_MEMO:
                    del bands._piece_units[next(iter(bands._piece_units))]
            made.append(hit[2])
        return _Pieces(cable_built(belt, shape, tags), None, keys,
                       [int(tag[len("span"):]) for tag, _ in pieces], units=made)
