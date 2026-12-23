"""What a build order's sweeps read of the relations between parts (W1, relations spec §5.4), beside
`kernel.states`:

- **Relations of a graph's children** (`related`, `related_to`, `joins`): `kernel.related.relations` by the
  children holding their ends, read once per graph.
- **Rounds** (`touch_of`, `slides_of`): a related pair's rod in a bore and sliding joints are what its
  relations say, not the graph's radius-only reading (`kernel.connections`), unless a relation is a round that moves.
- **Free ways** (`free_ways`, #76.1): the ways a mover's relations leave it free, tried first.
- **Start overlaps** (`StartOverlap`, #75): whether two bodies that overlap as they stand block a sweep at once.

The bodies are `kernel.states._Body`s (read by their fields: `key`, `unit`, `shape`, `base`, `trsf`, and the per-body
store `_faces`)."""
import math

from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib
from OCP.TopLoc import TopLoc_Location
from OCP.gp import gp_Trsf, gp_Vec

from aicad.core.relations import KINDS, below, end_part
from aicad.core.vec import dot as _dot
from aicad.kernel.access import BLOCK
from aicad.kernel.connections import Touch
from aicad.kernel.nondestructive import BooleanFailed, nd_common
from aicad.kernel.overlaps import accepted, explaining, left_past, zones_of
from aicad.kernel.related import relations
from aicad.kernel.units import fresh, unit_of


def related(g, a: str, b: str) -> list:
    """The relations of the tree between children `a` and `b` of graph `g` (`kernel.connections.Graph`;
    `kernel.related.relations` of its node as evaluated, each end's part one child or below it), each
    `(Related, flipped)`, `flipped` True where `a` holds the relation's end b; read once per graph (kept on it)."""
    found = vars(g).get("_related")
    if found is None:
        found = vars(g)["_related"] = {}
        for r in relations(g.node.whole or g.node):
            ka, kb = unit_of(g.node, r.a), unit_of(g.node, r.b)
            if ka is None or kb is None or ka == kb or ka not in g.kids or kb not in g.kids:
                continue
            key = tuple(sorted((ka, kb)))
            found.setdefault(key, []).append((r, ka != key[0]))
    key = tuple(sorted((a, b)))
    got = found.get(key, ())
    return list(got) if a == key[0] else [(r, not flipped) for r, flipped in got]


def related_to(g, a: str) -> list:
    """The children of graph `g` related to child `a` (`related`), sorted."""
    related(g, a, a)
    return sorted({k[1] if k[0] == a else k[0] for k in vars(g)["_related"] if a in k})


def joins(g, a: str, b: str) -> list:
    """The relations between children `a` and `b` of graph `g` (`related`) of a joined kind
    (`RelationKind.joined`: pressed, screwed, glued, a kit's): a build order's join, its step's verb from the kind."""
    return [(r, f) for r, f in related(g, a, b) if KINDS.get(r.kind) is not None and KINDS[r.kind].joined]


ROUND_FREE = ("slide", "turn", "screw")  # the kinds' `free` whose pair's rounds the graph's own reading still reads


def touch_of(g, a: str, b: str):
    """W1 (relations spec §5.4): children `a` and `b`'s rod in a bore (`connections.Touch`), what their relations
    say where they have any: a press relation's longest shared round (`Related.rounds`), else the graph's radius-only
    reading for a pair related as a round that moves (`ROUND_FREE`: turns, slides, a thread), else none (a part that
    rests on another, glued, a kit's join: the radii say nothing of it). A pair with no relation: the graph's reading
    (`Link.touch`)."""
    rel = related(g, a, b)
    if not rel:
        return g.link(a, b).touch
    for r, _ in rel:
        if r.kind == "press" and r.rounds:
            c = longest(r.rounds)
            mid = (c.lo + c.hi) / 2
            return Touch(a, b, tuple(p + mid * d for p, d in zip(c.point, c.axis)), tuple(c.axis))
    return g.link(a, b).touch if round_kind(rel) else None


def slides_of(g, a: str, b: str) -> list:
    """W1: children `a` and `b`'s sliding joints (`connections.Slid`): the graph's reading (`Link.slides`), but none
    for a related pair none of whose relations is a round that moves (`ROUND_FREE`): a collet that rests on its stem,
    a pressed pin, a glued dowel slide on nothing."""
    rel = related(g, a, b)
    if rel and not round_kind(rel):
        return []
    return g.link(a, b).slides


def round_kind(rel) -> bool:
    """Whether one of the relations `rel` (`related`'s) is a round that moves (`ROUND_FREE`)."""
    return any(KINDS.get(r.kind) is not None and KINDS[r.kind].free in ROUND_FREE for r, _ in rel)


def lifts(g, m: str) -> bool:
    """Whether child `m` lifts off another by a relation (`free` "lift" with its `along`: a collet resting on its
    stem along the radius)."""
    return any(KINDS.get(r.kind) is not None and KINDS[r.kind].free == "lift" and r.along is not None
               for o in related_to(g, m) for r, _ in related(g, m, o))


def free_ways(g, movers: frozenset, remaining) -> list:
    """W1 (relations spec §5.4, #76.1): the ways the relations of `movers` (children of `g`'s node) with the children
    `remaining` leave them free, world unit vectors, each once, in order: a part that `rests` on another lifts off
    against the relation's `along` (end a; end b leaves along it); one that `slides` or `turns`, or is pressed, along
    the shared round's axis both ways; a thread along its axis both ways, out of the tapped end first (the threaded
    end unscrewed). A relation with no `along` or round gives none (its pair is read as any other)."""
    out: list = []

    def add(v):
        add_way(out, v)

    rest = set(remaining)
    for m in sorted(k for k in movers if k in g.kids):
        for o in sorted(related_to(g, m)):
            if o not in rest:
                continue
            for r, flipped in related(g, m, o):
                kind = KINDS.get(r.kind)
                if kind is None:
                    continue
                if kind.free == "lift":
                    if r.along is not None:
                        add(r.along if flipped else tuple(-c for c in r.along))
                elif kind.free == "screw" and r.thread is not None:
                    e = r.thread
                    threaded = end_part(e.threaded)
                    mine = threaded is (r.b if flipped else r.a)
                    first = tuple(-c for c in e.axis) if mine else tuple(e.axis)
                    add(first)
                    add(tuple(-c for c in first))
                elif (kind.free in ("slide", "turn") or r.kind == "press") and r.rounds:
                    c = longest(r.rounds)
                    add(tuple(c.axis))
                    add(tuple(-x for x in c.axis))
    return out


def longest(rounds):
    """The longest of a relation's shared rounds (`Related.rounds`) along its axis."""
    return max(rounds, key=lambda c: c.hi - c.lo)


def among(v, ways) -> bool:
    """Whether unit direction `v` is one of `ways` (unit vectors)."""
    return any(_dot(v, w) > 1 - 1e-9 for w in ways)


def add_way(ways: list, v) -> None:
    """`v` made a unit vector and added to `ways` unless it is one already (or is nil)."""
    n = math.sqrt(_dot(v, v))
    if n < 1e-12:
        return
    v = tuple(c / n for c in v)
    if not among(v, ways):
        ways.append(v)


START_TOUCH = 0.01  # mm: tight boxes overlapping no more than this on some axis only touch (`overlaps.TOUCH`)


class StartOverlap:
    """GitHub #75 (relations spec §5.4): whether a pair of a scene's bodies that overlap as they stand, before a sweep
    moves either, blocks it. A pair whose tight boxes overlap by more than `START_TOUCH` on every axis is cut once
    (kept by the two bodies as placed); an overlap over `BLOCK` blocks at once (the sweep meets it at 0mm: a spring
    drawn into its retainer does not leave up through it), unless what the parts are to each other explains it:
    - a relation of a kind that explains an overlap (`kernel.related`, `kernel.overlaps.explaining`) whose zone
      (`overlaps.zones_of`, the lint's own) holds all of it but `BLOCK`, or whose kind explains the whole (a seal, a
      kit's peg or collet);
    - a pair the `parts-overlap` lint leaves to its own checks (an O-ring squeezed in its gland, gears in mesh), an
      `allow("parts-overlap", ...)` covering the pair, or a `no_interference(..., allow=)` holding it
      (`overlaps.accepted`).
    Such a pair is walked as before: its overlap as placed is the baseline it may not grow past by `BLOCK`. So is a pair
    the sweep's own way draws apart (`_withdraws`): moved along it by the overlap's own depth that way, nothing past
    `BLOCK` is left (a cutter 1mm into the spoilboard lifts out of it; the spring through its retainer, or the sleeve
    in its ring, still overlaps there and blocks)."""

    def __init__(self, node):
        self.node = node
        self._why: dict = {}  # (id(part a), id(part b)) -> True (explained whole), False, or the zones (world)
        self._shared: dict = {}  # the two bodies as placed -> the volume they share (mm³)
        self._cut: dict = {}  # the two bodies as placed -> the box of the overlap that blocks them, None: none does
        self._out: dict = {}  # the two bodies as placed and a way -> whether the way draws them apart

    def blocks(self, mover, other, d=None) -> bool:
        """Whether `mover`, swept along unit vector `d` (None: any way), is blocked by `other` as they stand."""
        if mover.key is None or other.key is None:  # the desk: as it stands
            return False
        pair = _pair(mover, other)
        box = _made(self._cut, pair and frozenset(pair), lambda: self._blocking(mover, other))
        if box is None or d is None:
            return box is not None
        way = None if pair is None else (*pair, tuple(round(c, 9) for c in d))
        return not _made(self._out, way, lambda: _withdraws(mover.shape, other.shape, d, box))

    def shared(self, mover, other) -> float:
        """The volume (mm³) the two share as they stand, read once whichever is swept and whatever the way."""
        pair = _pair(mover, other)
        return _made(self._shared, pair and frozenset(pair), lambda: left_past(mover.shape, other.shape, ()))

    def _blocking(self, mover, other) -> Bnd_Box | None:
        """The tight box of what the two share as they stand, where it is over `BLOCK` and nothing explains it."""
        if not _tight_overlap(mover, other) or self.shared(mover, other) <= BLOCK or \
                self._explained(mover, other, mover.unit.part, other.unit.part):
            return None
        box = Bnd_Box()
        try:
            BRepBndLib.AddOptimal_s(nd_common(mover.shape, other.shape).Shape(), box, False, False)
        except BooleanFailed:  # no way is known to draw them apart
            box.SetWhole()
        return box

    def _explained(self, mover, other, a, b) -> bool:
        k = (id(a), id(b)) if id(a) < id(b) else (id(b), id(a))
        if k not in self._why:
            self._why[k] = self._read(a, b)
        why = self._why[k]
        if isinstance(why, bool):
            return why
        move = _same_move(mover, other)
        if move is False:  # the two moved apart from where they were related: nothing explains it
            return False
        zones = why if move is None else [z.Moved(TopLoc_Location(move)) for z in why]
        return left_past(mover.shape, other.shape, zones) <= BLOCK

    def _read(self, a, b):
        if accepted(self.node, a, b):
            return True
        mine = [r for r in explaining(relations(self.node))
                if (_on_end(a, r.a) and _on_end(b, r.b)) or (_on_end(a, r.b) and _on_end(b, r.a))]
        if not mine:
            return False
        zones, _ = zones_of(mine, a, b)
        return True if zones is None else zones or False


def _pair(mover, other) -> tuple | None:
    """The two bodies as placed (`placed_key`), None where either is no unit's own (nothing of them is kept)."""
    return (placed_key(mover), placed_key(other)) if kept(mover) and kept(other) else None


def _made(kept_: dict, key, make):
    """`kept_[key]`, made by `make()` where it isn't there yet; `key` None: made each time."""
    if key is None:
        return make()
    if key not in kept_:
        kept_[key] = make()
    return kept_[key]


def _withdraws(sa, sb, d, box: Bnd_Box) -> bool:
    """Whether shape `sa` (world), moved along unit vector `d` by the depth along `d` of what it shares with `sb` (its
    tight `box`'s, plus `START_TOUCH`), shares no more than `BLOCK` with `sb`: the move draws it out of the overlap."""
    if box.IsVoid() or box.IsWhole():
        return False
    lo, hi = box.CornerMin(), box.CornerMax()
    ends = [_dot(d, (x, y, z)) for x in (lo.X(), hi.X()) for y in (lo.Y(), hi.Y()) for z in (lo.Z(), hi.Z())]
    depth = max(ends) - min(ends) + START_TOUCH
    trsf = gp_Trsf()
    trsf.SetTranslation(gp_Vec(*(c * depth for c in d)))
    return left_past(sa.Moved(TopLoc_Location(trsf)), sb, ()) <= BLOCK


def _on_end(part, end_part) -> bool:
    """Whether a scene body's part `part` is a relation end's part `end_part`, or one of the parts under it (an end
    that is an assembly covers each part below it)."""
    return part is end_part or below(end_part, part)


def _same_move(mover, other):
    """The scene's move both bodies share (a `gp_Trsf`), None where neither is moved, False where they differ."""
    if mover.trsf is None and other.trsf is None:
        return None
    if mover.trsf is None or other.trsf is None:
        return False
    va, vb = (tuple(t.Value(i, j) for i in range(1, 4) for j in range(1, 5)) for t in (mover.trsf, other.trsf))
    return mover.trsf if all(abs(x - y) < 1e-9 for x, y in zip(va, vb)) else False


def _tight_overlap(mover, other) -> bool:
    """Whether the two bodies' tight boxes overlap by more than `START_TOUCH` on every axis (else they only touch)."""
    (al, ah), (bl, bh) = _tight_box(mover), _tight_box(other)
    return all(min(ah[i], bh[i]) - max(al[i], bl[i]) > START_TOUCH for i in range(3))


def _tight_box(body) -> tuple:
    """A body's tight box (its geometry, no tolerance) as `(lo, hi)` corners, made once per body."""
    got = body._faces.get("tight")
    if got is None:
        box = Bnd_Box()
        BRepBndLib.AddOptimal_s(body.shape, box, False, False)
        a, b = box.CornerMin(), box.CornerMax()
        got = body._faces["tight"] = ((a.X(), a.Y(), a.Z()), (b.X(), b.Y(), b.Z()))
    return got


def start_overlap(node) -> StartOverlap:
    """`node`'s `StartOverlap`, made once (kept on the node; `kernel.units.fresh()` makes it afresh)."""
    found = vars(node).get("_start_overlap")
    if found is None or fresh():
        found = vars(node)["_start_overlap"] = StartOverlap(node)
    return found


def kept(body) -> bool:
    return body.unit is not None and not isinstance(body.unit, str) and body.base is not None


def placed_key(body) -> tuple:
    """A body's unit, its shape as the unit keeps it and where it stands (`trsf`'s values): two bodies with the same
    are the same solid in the same place. The ids stay good while a walk keeping the body is kept."""
    trsf = None if body.trsf is None else tuple(body.trsf.Value(i, j) for i in range(1, 4) for j in range(1, 5))
    return id(body.unit), id(body.base), trsf
