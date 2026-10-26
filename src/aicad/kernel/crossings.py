"""Crossings in the kernel (crossings spec §2, §3): a cable solved as W2 solves it, then lifted over each cable it lies
over (`over=`) where the two cross, its straight humped there (`parts.crossing_path`). Each cable it lies over is
solved first, at the same poses (its own humps in: a cycle is refused), and read as drawn: its pieces at its od/2, or
a sheath's D/2 where one holds it. On a span a span sheath holds, every member lies over every member's `over=`, at
the bundle's D/2, read the same way round (the sheath's first clip to its second), so the members stay one path.

All lengths mm, in the solving node's frame."""
import math
from collections import OrderedDict
from contextvars import ContextVar
from dataclasses import dataclass, field, replace

import numpy as np

from aicad.parts.cables import CableError

# the cables being humped, outermost first (a cable met again lies over itself, through others: a cycle)
_LAYING: ContextVar[tuple] = ContextVar("aicad_crossings_laying", default=())
SAME_N = 1e-9  # two lifts whose unit n differ by less than this, sign and all, are one way
SOLVES_KEPT = 64  # a node keeps the solves of this many (cable lain over, poses) last read (`_solve_over`)
POSES_KEPT = 4096  # and of at most this many poses in all (the newest always kept)


@dataclass(frozen=True)
class Crossing:
    """One crossing of a cable with one it lies over (crossings spec §2): `over` (that cable), `pose_index` (in the
    solve's poses), `span` (the free span's index, or None on a clip's straight or in a chain), `at` (the closest
    point on its axis), `theta` (rad), `h` (the lift, 0: none needed), `c` (the top's half length), `L` (a ramp's
    run), `extra` (the length this hump alone adds), `n` (the lift's direction), `chosen` (aicad signed n), `reason`
    (None: laid; else why not), `radius_a`, `radius_b` (the two pipes' radii read)."""

    over: object
    pose_index: int
    span: int | None
    at: tuple
    theta: float
    h: float
    c: float
    L: float
    extra: float
    n: tuple
    chosen: bool
    reason: str | None
    radius_a: float
    radius_b: float


@dataclass(frozen=True)
class _Spans:
    """What a cable lies over, read once a node: `own` its `over=`; `held` per free span a span sheath holds:
    `(sheath, over, r)`, the members' union and the bundle's D/2; `whose` per (span, id(b)) in `held`, the member
    whose `over=` names b there (the first)."""

    own: tuple
    held: dict
    whose: dict = field(default_factory=dict)

    def named_by(self, cable, b, span=None):
        """The cable whose `over=` puts b in this cable's over-set (on `span`, else anywhere): its own, else a
        span-sheath mate's."""
        if any(x is b for x, _ in self.own):
            return cable
        if span is not None:
            return self.whose.get((span, id(b)), cable)
        return next((m for (_, i), m in self.whose.items() if i == id(b)), cable)


def _read(node, cable, solved):
    """`_Spans` for `cable` (None: neither it nor a span-sheath mate declares `over=`), kept on `node`."""
    if not cable.over and len(cable.clips) < 2:
        return None
    store = node.__dict__.setdefault("_crossing_spans", {})
    hit = store.get(id(cable))
    if hit is not None:
        return hit[1]
    from aicad.kernel.sheaths import span_tag
    from aicad.parts.clip_rules import bundle_d
    from aicad.parts.sheaths import sheaths_of

    held, whose = {}, {}
    for sheath in sheaths_of(cable.owner) if cable.owner is not None else ():
        if not sheath.span or not any(m is cable for m in sheath.members):
            continue
        found = span_tag(solved, *sheath.clips)
        members = sheath.members
        union, by = {}, {}  # id(b) -> (b, side); id(b) -> the member naming it (with a side, where one does)
        for m in members:
            for b, side in m.over:
                if any(b is x for x in members):
                    raise CableError(f"{m.path} lies over {b.path}, but they run together in {sheath.path} there, "
                                     f"not across: take {b.name} out of {m.name}'s over=", source=m.source)
                had = union.get(id(b))
                if had is not None and side is not None and had[1] is not None and side != had[1]:
                    raise CableError(f"{m.path} lies over {b.path} on its side {side}, but {by[id(b)].path} names "
                                     f"{had[1]}: {sheath.path} holds them there, lifted as one: give one side (or "
                                     f"none) in both over=", source=m.source)
                if had is None or (had[1] is None and side is not None):
                    union[id(b)] = (b, side)
                    by.setdefault(id(b), m)
                    if side is not None:
                        by[id(b)] = m
        if found is None or not union:
            continue
        i = int(found[0][len("span"):])
        held[i] = (sheath, tuple(union.values()), bundle_d([m.spec.od.value for m in members]) / 2)
        whose.update({(i, k): m for k, m in by.items()})
    out = _Spans(tuple(cable.over), held, whose) if cable.over or held else None
    store[id(cable)] = (cable, out)  # the cable kept, so its id holds while the node does
    return out


def lay(node, cable, solveds: list, poses, decl=None) -> list:
    """`solveds` (one per moves of `poses`) with each free span humped over the cables it lies over (crossings spec
    §2, §3) and the crossings recorded; as given when neither `cable` nor a span-sheath mate declares `over=`."""
    spans = _read(node, cable, solveds[0]) if solveds else None
    if spans is None:
        return solveds
    stack = _LAYING.get()
    if any(c is cable for c in stack):
        loop = [*stack[next(i for i, c in enumerate(stack) if c is cable):], cable]
        words = loop[0].path + "".join(f"{' lies over ' if i == 1 else ', which lies over '}{c.path}"
                                       for i, c in enumerate(loop[1:], start=1))
        raise CableError(f"{words}: a cable can't lie over one that lies over it (a span sheath's members lie over "
                         f"every member's over=): take one out of over=", source=cable.source)
    token = _LAYING.set((*stack, cable))
    try:
        overs = {}
        for b, _ in (*spans.own, *(x for _, u, _ in spans.held.values() for x in u)):
            if id(b) not in overs:
                overs[id(b)] = (b, _solve_over(node, cable, spans.named_by(cable, b), b, poses, decl),
                                _gathers(node, cable, b))
    finally:
        _LAYING.reset(token)
    fans = {}  # (span, id(b)) -> the gathers b shares with any member of the span sheath there (sheaths spec §3)
    for i, (sheath, union, _) in spans.held.items():
        for b, _ in union:
            got = {}
            for m in sheath.members:
                got.update(_gathers(node, m, b))
            fans[(i, id(b))] = got
    return [_humped(cable, s, k, spans, overs, fans) for k, s in enumerate(solveds)]


def holders(cable) -> tuple:
    """What moves `cable`'s drawn body (`Cable.holders`), and what moves each cable its humps are laid over
    (`parts.cable_checks.over_reach`, crossings spec §2): a sweep re-solves the cable when any of them moves, and
    moves a solve rigidly only when all of them move together. Read once a run (`_FACTS`)."""
    from aicad.kernel.cable_common import _FACTS

    if not cable.over and (len(cable.clips) < 2 or cable.owner is None or not any(
            getattr(o, "over", ()) for o in cable.owner.children.values())):
        return cable.holders  # neither it nor a cable beside it (its only span-sheath mates) lies over one
    store = _FACTS.get()
    hit = store.get(("holders", id(cable))) if store is not None else None
    if hit is not None:
        return hit[1]
    from aicad.parts.cable_checks import over_reach

    found = {id(p): p for p in cable.holders}
    for b in over_reach(cable):
        found.update((id(p), p) for p in b.holders)
    out = tuple(found.values())
    if store is not None:
        store[("holders", id(cable))] = (cable, out)
    return out


def _solve_over(node, cable, by, b, poses, decl) -> list:
    """`b` solved at `poses` in `node`'s frame (its own humps first), refused when it is `cable` or not below `by`'s
    assembly (`by`: the cable whose `over=` names it, `cable` or a span-sheath mate). Kept on the node for the last
    `SOLVES_KEPT` (b, poses, decl) read: every cable lying over b at the same poses reads one solve."""
    from aicad.kernel.cables import solve_cables

    if b is cable:
        raise CableError(f"{cable.path} is in its own over=: a cable lies over another cable, never itself",
                         source=cable.source)
    top = by.owner
    for target in (*(p.owner for p in b.stops), *b.chains):
        if target is not top and not target.path.startswith(top.path + "."):
            raise CableError(f"{by.path} lies over {b.path}, which runs to {target.path}, outside {top.path}: "
                             f"declare {by.name} in an assembly both cables are below", source=by.source)
    store = node.__dict__.setdefault("_crossing_solves", OrderedDict())
    key = (id(b), tuple(p.key if hasattr(p, "key") else id(p) for p in poses), id(decl))
    hit = store.get(key)
    if hit is not None:
        store.move_to_end(key)
        return hit[3]
    out = solve_cables(node, b, poses, None, decl)
    store[key] = (b, list(poses), decl, out)  # what it is keyed by kept, so the ids hold while it is
    total = sum(len(v[1]) for v in store.values())
    while len(store) > 1 and (len(store) > SOLVES_KEPT or total > POSES_KEPT):
        _, gone = store.popitem(last=False)
        total -= len(gone[1])
    return out


def _runs(solved) -> list:
    """`(tag, pieces, r)`: `solved`'s drawn pieces in runs of one tag, each at its od/2, or the D/2 of the sheath that
    holds it there (a clip's straight, a span)."""
    from aicad.kernel.cables import drawn
    from aicad.kernel.sheaths import held_tag, span_tag
    from aicad.parts.sheaths import sheaths_of

    cable = solved.cable
    r = cable.spec.od.value / 2
    holding = cable.__dict__.get("_crossing_sheaths")
    if holding is None:  # the sheaths holding it (two members or more) and their D/2, read once: no pose changes them
        holding = []
        for sheath in sheaths_of(cable.owner) if cable.owner is not None else ():
            members = sheath.members
            if len(members) >= 2 and any(m is cable for m in members):
                holding.append((sheath, sheath.bundle / 2))
        if cable.owner is not None:  # sheaths are registered as cables are assigned: fixed once it is
            cable.__dict__["_crossing_sheaths"] = holding
    held = {}
    for sheath, half in holding:
        got = span_tag(solved, *sheath.clips) if sheath.span else held_tag(solved, sheath.clips[0])
        if got is not None:
            held[got[0]] = half
    out = []
    for tag, piece in drawn(solved):
        if out and out[-1][0] == tag:
            out[-1][1].append(piece)
        else:
            out.append((tag, [piece], held.get(tag, r)))
    return out


def _gathers(node, a, b) -> dict:
    """gather key -> D for each gather (sheaths spec §3) `a` and `b` both touch: the fan-out is read there, not a
    crossing. The model's gathers read once a node."""
    from aicad.kernel.sheath_checks import _touching, gathers
    from aicad.parts.cables import model_cables

    store = node.__dict__.setdefault("_crossing_gathers", {})
    if "found" not in store:
        store["found"] = gathers(model_cables(a))
    found = store["found"]
    touching = _touching([a, b])
    return {k: found[k] for k, cs in touching.items() if len(cs) == 2 and k in found}


def _points(solved, shared: dict) -> list:
    """`(point, D)`: where `solved`'s stops at a gather in `shared` lie at this pose."""
    from aicad.kernel.sheath_checks import gather_key

    out = []
    for part in solved.parts:
        if hasattr(part, "stop_a"):
            for (kind, what), way in ((part.stop_a, part.way_a), (part.stop_b, part.way_b)):
                if kind == "port" and gather_key(what) in shared:
                    out.append((way.point, shared[gather_key(what)]))
        elif hasattr(part, "clip"):
            k = gather_key(part.port)
            if k in shared:
                out += [(part.way_in.point, shared[k]), (part.way_out.point, shared[k])]
    return out


def _reversed(free, sheath) -> bool:
    """Whether `free` runs from `sheath`'s second clip to its first (None: no sheath)."""
    return sheath is not None and free.stop_a[0] == "port" and free.stop_a[1] is sheath.clips[1].ports["cable"]


def _flip(pieces) -> list:
    from aicad.parts.cable_path import reversed_piece

    return [reversed_piece(p) for p in reversed(pieces)]


def _humped(cable, solved, k: int, spans: _Spans, overs: dict, fans: dict):
    """`solved` (pose `k`) humped over the cables in `overs` (id -> (cable, its solveds, the gathers they share)); on a
    span a span sheath holds, the fan-out read at its two clips where b shares a gather with any member (`fans`), so
    every member leaves out the same."""
    from aicad.kernel.cables import Free, Held
    from aicad.kernel.sheath_checks import gather_key
    from aicad.parts import crossing_path as cp
    from aicad.parts.cable_path import Arc, Line

    r_own = cable.spec.od.value / 2
    records, wants = [], {}  # wants: (span, piece index) -> [(record, x, lift)]
    clip_r = {tag: r for tag, _, r in _runs(solved) if tag.startswith("clip")}
    fan = {}
    runs_b = {}  # id(b) -> b's runs at this pose: read once, not once a part
    j = h_k = 0
    for part in solved.parts:
        if isinstance(part, Free):
            span = part.index
            sheath, over, r_a = spans.held.get(span, (None, spans.own, r_own))
            pieces = list(part.pieces)
            flipped = _reversed(part, sheath)
            if flipped:  # read from the sheath's first clip, as every member reads it
                pieces = _flip(pieces)
            what = ("span", span, pieces, flipped)
        elif isinstance(part, Held):
            over, r_a = spans.own, clip_r.get(f"clip{h_k}", r_own)
            what = ("clip", h_k, list(part.pieces), False)
            h_k += 1
        else:
            over, r_a = spans.own, r_own
            what = ("chain", j, list(part.pieces), False)
            j += 1
        if isinstance(part, Free) and part.span is None:
            continue  # drawn as its chord: the turn line's
        for b, side in over:
            _, solveds_b, shared = overs[id(b)]
            solved_b = solveds_b[k]
            if what[0] == "span" and (what[1], id(b)) in fans:  # its two clips, as every member reads them
                got = fans[(what[1], id(b))]
                near = [(way.point, got[key]) for stop, way in ((part.stop_a, part.way_a), (part.stop_b, part.way_b))
                        if stop[0] == "port" and (key := gather_key(stop[1])) in got]
            else:
                if id(b) not in fan:
                    fan[id(b)] = _points(solved, shared) if shared else []
                near = fan[id(b)]
            if id(b) not in runs_b:
                runs_b[id(b)] = _runs(solved_b)
            for tag_b, run, r_b in runs_b[id(b)]:
                for ap in cp.approaches(what[2], run, r_a + r_b):
                    if any(math.dist(ap.p_a, q) < d for q, d in near):
                        continue  # the fan-out at a gather they share (sheaths spec §3)
                    rec = dict(over=b, pose_index=k, span=what[1] if what[0] == "span" else None, at=ap.p_a,
                               radius_a=r_a, radius_b=r_b)
                    piece = what[2][ap.index]
                    if what[0] != "span" or not tag_b.startswith("span"):
                        records.append(_failed(rec, "lies over a clip/chain: route it round"))
                        continue
                    if isinstance(piece, Arc):
                        records.append(_failed(rec, "crosses on its bend: move a stop so it crosses on the straight"))
                        continue
                    try:
                        lift = cp.lift_of(ap, r_a, r_b, side)
                    except ValueError:
                        by = spans.named_by(cable, b, what[1] if what[0] == "span" else None)
                        whose = "its" if by is cable else f"{by.name}'s"
                        records.append(_failed(rec, f"{whose} side= {side} is square to the lift (along "
                                                    f"±({_square(ap)})): name a side the lift can take"))
                        continue
                    rec.update(theta=lift.theta, n=lift.n, chosen=lift.chosen)
                    if lift.theta < cp.CROSS_MIN.value:
                        records.append(_failed(rec, f"runs along it, not across (at {math.degrees(lift.theta):.1f}deg, "
                                                    f"under {math.degrees(cp.CROSS_MIN.value):g}deg): share a clip so "
                                                    f"a sheath holds them"))
                        continue
                    rec["c"] = lift.c
                    if lift.h <= 0:  # already apart along n
                        records.append(Crossing(**rec, h=0.0, L=0.0, extra=0.0, reason=None))
                        continue
                    wants.setdefault((what[1], ap.index), []).append((rec, ap.x, lift))
    if not wants:
        return replace(solved, crossings=tuple(records)) if records else solved
    parts = []
    for part in solved.parts:
        if not isinstance(part, Free) or not any(key[0] == part.index for key in wants):
            parts.append(part)
            continue
        sheath = spans.held.get(part.index, (None,))[0]
        pieces = list(part.pieces)
        flipped = _reversed(part, sheath)
        if flipped:
            pieces = _flip(pieces)
        R, out, extra = part.radius, [], 0.0
        for i, piece in enumerate(pieces):
            found = wants.get((part.index, i))
            if not found or not isinstance(piece, Line):
                out.append(piece)
                continue
            laid, n0 = [], None
            for rec, x, lift in found:
                one = cp.hump(piece, x, lift.c, lift.h, lift.n, R)
                if one.reason is not None:
                    records.append(_failed(rec, one.reason, h=lift.h))
                    continue
                if n0 is None:
                    n0 = lift.n
                elif not np.allclose(lift.n, n0, rtol=0.0, atol=SAME_N):
                    records.append(_failed(rec, "two crossings on one straight lift different ways: move a stop "
                                                "so only one crosses it", h=lift.h))
                    continue
                trial = cp.hump_many(piece, [(xx, ll.c, ll.h) for _, xx, ll in laid] + [(x, lift.c, lift.h)], n0, R)
                if trial.reason is not None:
                    records.append(_failed(rec, trial.reason, h=lift.h))
                    continue
                laid.append((rec, x, lift))
                records.append(Crossing(**rec, h=lift.h, L=cp.ramp_run(lift.h, R), extra=one.extra, reason=None))
            if not laid:
                out.append(piece)
                continue
            got = cp.hump_many(piece, [(x, ll.c, ll.h) for _, x, ll in laid], n0, R)
            out += list(got.pieces)
            extra += got.extra
        if flipped:
            out = _flip(out)
        parts.append(replace(part, pieces=tuple(out), extra=part.extra + extra))
    return replace(solved, parts=tuple(parts), crossings=tuple(records))


def _square(ap) -> str:
    n = np.cross(ap.t_a, ap.t_b)
    n = n / (np.linalg.norm(n) or 1.0)
    return ", ".join(f"{c + 0.0:.3f}" for c in n)


def _failed(rec: dict, reason: str, h: float = 0.0) -> Crossing:
    """A crossing that is not laid, with what is known of it."""
    base = dict(theta=0.0, c=0.0, n=(0.0, 0.0, 0.0), chosen=False)
    base.update(rec)
    return Crossing(**base, h=h, L=0.0, extra=0.0, reason=reason)


def declared(node, cable, solved) -> tuple:
    """The cables `cable` lies over (crossings spec §1, §3): its own `over=` and, on a span a span sheath holds, every
    member's, once each, in order; () when neither it nor a span-sheath mate declares one."""
    spans = _read(node, cable, solved)
    if spans is None:
        return ()
    out, seen = [], set()
    for b, _ in (*spans.own, *(x for _, u, _ in spans.held.values() for x in u)):
        if id(b) not in seen:
            seen.add(id(b))
            out.append(b)
    return tuple(out)


# --- at the sampled poses (crossings spec §5) -------------------------------------------------------------------------

@dataclass(frozen=True)
class Reads:
    """A cable's spans that move relative to a cable they lie over, read at poses over the motions that move them
    (`read_cable`, `cable_checks.pose_grid`, the grid `clear` reads): `keys` (the motions, by index), `poses` (each
    a position per key), `whole` (its whole grid), `spans` (the free spans read: those whose box over the poses can
    reach a cable they lie over), `pruned` (those that move but never can), `found` (per pose, the crossings there
    on those spans and on its clips' straights and chain sections), `extras` and `turns` (per pose, span -> the length
    its humps add, nan where it can't turn; its arcs' turn, rad)."""

    keys: tuple
    poses: tuple
    whole: bool
    spans: tuple
    pruned: tuple
    found: tuple
    extras: tuple
    turns: tuple

    def most(self, span: int, built: float, field_: str = "extras") -> float:
        """The largest of `span`'s readings at the poses read and `built`."""
        got = [x.get(span, math.nan) for x in getattr(self, field_)]
        return max([built, *(x for x in got if not math.isnan(x))])

    def least(self, span: int, built: float) -> float:
        got = [x.get(span, math.nan) for x in self.extras]
        return min([built, *(x for x in got if not math.isnan(x))])


class _Mover:
    """Where `motions` at a pose put `cables`' stops and chains: each owner's moves (`stop_moves`) read once, then
    `at(pose)` the moves (`kernel.measure._Moves`, as a sweep's step gives them): each stop's part by its stop's
    motions (turns first, then shifts, as `cable_path._place` moves a waypoint), each chain rolled by the slides that
    carry its moving end (its moving end's travel) and moved by those that carry it. Each `_Moves` carries `key`, the
    same for the same cables, motions and pose (`_solve_over`'s cache)."""

    def __init__(self, node, cables, motions, keys, ats):
        from aicad.core.part import port_origin
        from aicad.kernel.cable_checks import stop_moves
        from aicad.kernel.units import rel

        self.keys, self.ats = tuple(keys), list(ats)
        self.parts, self.chains = {}, {}
        for c in cables:
            for p in c.stops:
                key = rel(node, port_origin(p).owner)
                if key not in self.parts:
                    self.parts[key] = stop_moves(node, ("port", p), motions)
            for chain in c.chains:
                key = rel(node, chain)
                if key not in self.chains:
                    self.chains[key] = (stop_moves(node, ("fixed", chain), motions),
                                        stop_moves(node, ("moving", chain), motions))
        self.tag = (tuple(sorted(id(c) for c in cables)), tuple(id(motions[k]) for k in self.keys))

    def at(self, pose):
        from aicad.kernel.cable_checks import _moved_trsf
        from aicad.kernel.measure import _Moves

        keys, ats = self.keys, self.ats
        out = _Moves()
        out.rolls = {}
        out.key = (self.tag, tuple(float(x) for x in pose))
        for key, moves in self.parts.items():
            trsf = _moved_trsf(moves, keys, ats, pose)
            if trsf is not None:
                out[key] = trsf
        for key, (fixed, moving) in self.chains.items():
            rigid = _moved_trsf(fixed, keys, ats, pose)
            travel = np.zeros(3)
            for j, k in enumerate(keys):
                move = moving.get(k)
                if k not in fixed and move is not None and move[0] == "shift":
                    travel += (pose[j] - ats[j]) * np.asarray(move[1], dtype=float)
            if any(k not in fixed for k in moving if k in keys):
                out.rolls[key] = (rigid, tuple(float(t) for t in travel))
            elif rigid is not None:
                out[key] = rigid
        return out


def pose_moves(node, cables, motions, keys, ats, pose):
    """The moves that put `cables`' stops and chains where `motions` at `pose` put them (`_Mover`)."""
    return _Mover(node, cables, motions, keys, ats).at(pose)


def _involved(cable) -> tuple:
    """`cable`, its span-sheath mates and every cable any of them is humped over, in turn: the cables a solve of it
    reads (the same set for each member of a span sheath)."""
    from aicad.parts.cable_checks import over_reach, span_mates

    found = {id(cable): cable}
    todo = [cable]
    while todo:
        c = todo.pop()
        for o in (*span_mates(c), *over_reach(c)):
            if id(o) not in found:
                found[id(o)] = o
                todo.append(o)
    return tuple(found.values())


def _corners(pieces, ways=()) -> list:
    """The 8 corners of a box holding `pieces` (their sag in) and the points of `ways`, as `Way`s."""
    from aicad.kernel.cable_checks import _piece_box
    from aicad.parts.cable_path import Way

    pts = [np.asarray(w.point, dtype=float) for w in ways]
    for piece in pieces:
        pts += list(_piece_box(piece, 0.0))
    lo, hi = np.min(pts, axis=0), np.max(pts, axis=0)
    return [Way(tuple(float(c) for c in (x, y, z)), (1.0, 0.0, 0.0)) for x in (lo[0], hi[0]) for y in (lo[1], hi[1])
            for z in (lo[2], hi[2])]


def _swept(points, keys, ats, grid, pad: float) -> tuple:
    """`(lo, hi)`: a box holding each of `points` (`(way, its stop's moves)`) at every pose of `grid`, `pad` round."""
    from aicad.parts.cable_path import _place

    pts = []
    for way, moves in points:
        if any(k in moves for k in keys):
            pts.append(_place(way, moves, keys, ats, grid)[0])
        else:
            pts.append(np.asarray(way.point, dtype=float).reshape(1, 3))
    allp = np.vstack(pts)
    return allp.min(axis=0) - pad, allp.max(axis=0) + pad


def _meet(x, y) -> bool:
    return bool(np.all(x[0] <= y[1]) and np.all(y[0] <= x[1]))


def _boxes(node, cable, solved, motions, keys, ats, grid, moves=None) -> list:
    """`[(span index or None, (lo, hi)), ...]`: a box each part of `solved` (as built) stays within at every pose of
    `grid`, its pipe round (its sheaths' D/2 in): a span whose ends move together, and a clip's straight, are moved
    whole (its box's corners); a span whose ends move apart lies within 4R of them (two arcs and a straight, or three
    arcs); a chain section within its brackets, its bend and height round."""
    from aicad.kernel.cable_checks import stop_moves
    from aicad.kernel.cables import Free, Held

    r = max([cable.spec.od.value / 2, *(x for _, _, x in _runs(solved))])
    out = []
    for part in solved.parts:
        if isinstance(part, Free):
            ma, mb = moves[part.index] if moves is not None else (stop_moves(node, part.stop_a, motions),
                                                                   stop_moves(node, part.stop_b, motions))
            if ma == mb:
                pts, pad = [(w, ma) for w in _corners(part.pieces)], r
            else:
                pts = [(w, m) for w in _corners(part.pieces) for m in (ma, mb)]
                pts += [(part.way_a, ma), (part.way_b, mb)]
                pad = 4 * part.radius + r
            out.append((part.index, _swept(pts, keys, ats, grid, pad)))
        elif isinstance(part, Held):
            m = stop_moves(node, ("port", part.port), motions)
            out.append((None, _swept([(w, m) for w in _corners(part.pieces)], keys, ats, grid, r)))
        else:
            ch = part.chain
            ms = [stop_moves(node, (kind, ch), motions) for kind in ("fixed", "moving")]
            pts = [(w, m) for w in _corners(part.pieces) for m in ms]
            out.append((None, _swept(pts, keys, ats, grid, 2 * ch.spec.r.value + ch.spec.outer_h.value + r)))
    return out


def read_cable(node, cable, motions, solved, sampled, moves, plan, decl=None):
    """Crossings spec §5: `cable` (lying over another, `declared`) read where its spans move relative to a cable they
    lie over: each free span whose ends move apart (`sampled`), or whose ends move together but apart from what holds
    a cable it lies over. One grid for them all over the motions that move either (`cable_checks.pose_grid`: each
    sampled motion at its sampler's step, the rest at 1mm or 1deg, thinned as `clear` thins it, the sampled worst and
    shortest poses in); a span whose box over those poses can't reach that of any cable it lies over is not read;
    the whole cable, and every cable it lies over, solved at once at those poses (`solve_cables`). None when no span
    moves so."""
    from aicad.kernel.cable_checks import pose_grid, stop_moves
    from aicad.kernel.cables import solve_cables
    from aicad.kernel.sheath_checks import _solved
    from aicad.kits.mech.swing import Swing
    from aicad.parts.cable_path import STEP

    overs = declared(node, cable, solved)
    if not overs:
        return None
    b_moves = {}  # id(b) -> each stop's and chain's motions
    for b in overs:
        dicts = [stop_moves(node, ("port", p), motions) for p in b.stops]
        dicts += [stop_moves(node, (kind, ch), motions) for ch in b.chains for kind in ("fixed", "moving")]
        b_moves[id(b)] = dicts
    moving, keys, steps, extra = [], set(), {}, []
    for fr, s, (ma, mb) in zip(solved.free, sampled, moves):
        if fr.span is None:
            continue
        apart = ma != mb
        if not apart and not any(d != ma for ds in b_moves.values() for d in ds):
            continue  # rigid with everything it lies over: as built is every pose
        moving.append(fr)
        keys |= set(ma) | set(mb)
        if s is not None:
            for k, h in zip(s.motions, s.steps):
                steps[k] = min(h, steps.get(k, h))
            extra += [(s.motions, q) for q in (s.worst_at, s.shortest_at) if q]
    if not moving:
        return None
    for ds in b_moves.values():
        for d in ds:
            keys |= set(d)
    keys = tuple(sorted(keys))
    for k in keys:
        steps.setdefault(k, 1.0 if isinstance(motions[k], Swing) else STEP.value)
    ats = [motions[k].at for k in keys]
    grid, whole = pose_grid(motions, keys, [steps[k] for k in keys], [
        tuple(dict(zip(ks, q)).get(k, motions[k].at) for k in keys) for ks, q in extra])
    boxes = [box for b in overs for _, box in _boxes(node, b, _solved(node, b), motions, keys, ats, grid)]
    near, far, reach_rest = [], [], False
    moving_ids = {fr.index for fr in moving}
    for i, box in _boxes(node, cable, solved, motions, keys, ats, grid, moves):
        hit = any(_meet(box, b) for b in boxes)
        if i is None:
            reach_rest |= hit  # a clip's straight or a chain section: read too (reported, never laid)
        elif i in moving_ids:
            (near if hit else far).append(i)
    if not near and not reach_rest:
        return Reads(keys, tuple(tuple(float(x) for x in p) for p in grid), whole, (), tuple(far), (), (), ())
    mover = _Mover(node, _involved(cable), motions, keys, ats)
    got = solve_cables(node, cable, [mover.at(p) for p in grid], plan, decl)
    found, extras, turns = [], [], []
    for one in got:
        found.append(tuple(c for c in one.crossings if c.span is None or c.span in near))
        frees = {f.index: f for f in one.free}
        extras.append({i: (frees[i].extra if frees[i].span is not None else math.nan) for i in near})
        turns.append({i: (sum(p.angle for p in frees[i].pieces if hasattr(p, "angle"))
                          if frees[i].span is not None else math.nan) for i in near})
    return Reads(keys, tuple(tuple(float(x) for x in p) for p in grid), whole, tuple(near), tuple(far),
                 tuple(found), tuple(extras), tuple(turns))


# --- the `crossing` rule (crossings spec §4) --------------------------------------------------------------------------

def _mm(x: float) -> str:
    return f"{round(x, 1) + 0.0:g}mm"


def _at(point) -> str:
    return "(" + ", ".join(f"{round(c, 1) + 0.0:g}" for c in point) + ")"


def _where(c: Crossing) -> str:
    """Which run the crossing is on, and near where."""
    if c.span is None:
        return f"its straight through a clip or its section in a chain near {_at(c.at)}"
    return f"its span {c.span} near {_at(c.at)}"


def _way(n) -> str:
    """A lift's direction: "+z" along an axis, else its unit vector."""
    v = [round(float(x), 9) + 0.0 for x in n]
    for k, name in enumerate("xyz"):
        if abs(abs(v[k]) - 1.0) < 1e-9:
            return f"{'+' if v[k] > 0 else '-'}{name}"
    return "(" + ", ".join(f"{x:.3f}" for x in v) + ")"


def _fix(reason: str, a, b) -> str:
    """A failed crossing's reason with its fix (each reason of `_humped` carries one but the hump's own two), and the
    fix every kind takes."""
    from aicad.kernel.sheath_checks import _via_name

    away = f"or take {_via_name(a, b)} out of {a.name}'s over= and route one round the other with a clip of its own"
    if reason.startswith("no room"):
        return f"{reason}: move a stop so it crosses further from the bend, {away}"
    if reason.startswith("h > 2R"):
        return f"{reason}: cross where the two lie nearer each other along the lift, {away}"
    return f"{reason}; {away}"


def _laid_text(node, cable, spans: _Spans, c: Crossing) -> str:
    """A laid crossing in words: what it lies over (whose `over=` names it, on a span a span sheath holds, when not
    `cable`'s own), where, the angle, the lift, the hump's length (2(c + L)), the length it adds and the lift's
    direction (aicad's choice said so)."""
    from aicad.kernel.units import rel

    whose = ""
    named = spans.named_by(cable, c.over, c.span)
    if named is not cable and c.span in spans.held:
        whose = f" ({rel(node, named)}'s over=: {rel(node, spans.held[c.span][0])} holds them there, lifted as one)"
    head = f"over {rel(node, c.over)}{whose} on {_where(c)} at {math.degrees(c.theta):.0f}deg"
    if c.h <= 0:
        return f"{head}: already apart along {_way(c.n)}, no hump"
    side = next((s for b, s in named.over if b is c.over), None)
    if c.chosen:
        chosen = (" (aicad's choice: the axes meet, so it took the way nearest +z, then +y, then +x; "
                  "over=[(cable, side)] names one)")
    else:  # signed by the side its axis already lies on, which can be underneath (crossings spec §2)
        z = c.n[2]
        word = f": it passes under {rel(node, c.over)}" if z < -0.5 else (
            f": it passes over {rel(node, c.over)}" if z > 0.5 else "")
        chosen = f" (the side its axis already lies on{word})"
        k = "xyz".index(side[1]) if side is not None else None
        if k is not None and (c.n[k] > 0) != (side[0] == "+"):
            chosen += (f"; its side= {side} is read only where the two axes meet, and here they lie apart: "
                       f"move a stop to cross it the other way")
    return (f"{head}: lifted {_mm(c.h)} along {_way(c.n)}{chosen}, its hump {_mm(2 * (c.c + c.L))} long "
            f"(2(c + L): its top {_mm(2 * c.c)}, each ramp {_mm(c.L)}), adding {c.extra:.2f}mm")


def crossing_rule(node, decl, f):
    """`crossing` (crossings spec §4): each crossing with a cable `decl.cable` lies over laid, as built and, on a span
    that moves relative to a cable it lies over, at the poses `read_cable` reads (`Facts.crossings`); none declared
    passes; a crossing that can't be laid fails, naming both cables, where (and at which pose), why and the fix; a
    cable in its `over=` crossed at no pose read warns `cable-over-unused`."""
    from aicad.checks import FAIL, PASS
    from aicad.kernel.cable_checks import CLEAR_POSES, pose_text
    from aicad.kernel.units import rel

    cable = decl.cable
    spans = _read(node, cable, f.solved)
    if spans is None:
        return PASS, ("it lies over no cable: none is declared (its over= is empty, and so is that of every cable it "
                      "shares a span sheath with)"), None, ()
    r = f.crossings
    built = list(f.solved.crossings)
    failed = [(c, None) for c in built if c.reason is not None]
    if r is not None:
        for pose, found in zip(r.poses, r.found):
            failed += [(c, pose) for c in found if c.reason is not None]
    if failed:
        c, pose = failed[0]
        when = f" at {pose_text(decl.motions, r.keys, pose)} (it moves relative to it: read at the poses its motions " \
            f"give)" if pose is not None else " as built"
        others = {(id(x.over), x.span) for x, _ in failed[1:]} - {(id(c.over), c.span)}
        more = f" (and {len(others)} more such crossing{'s' if len(others) > 1 else ''})" if others else ""
        return FAIL, (f"{rel(node, cable)} crosses {rel(node, c.over)}, which it lies over, on {_where(c)}{when}, "
                      f"but can't be laid over it there: {_fix(c.reason, cable, c.over)}{more}"), None, (), c.at
    crossed = {id(c.over) for c in built}
    if r is not None:
        crossed |= {id(c.over) for cs in r.found for c in cs}
    lines = [_laid_text(node, cable, spans, c) for c in built]
    for i in r.spans if r is not None else ():
        fr = f.solved.free[i]
        hit = [k for k, cs in enumerate(r.found) if any(c.span == i for c in cs)]
        apart = f.sampled[i] is not None
        if not hit and not fr.extra:
            continue
        got = [x.get(i, math.nan) for x in r.extras]
        worst = max(range(len(got)), key=lambda k: -1.0 if math.isnan(got[k]) else got[k])
        most = r.most(i, fr.extra)
        at = f" (at {pose_text(decl.motions, r.keys, r.poses[worst])})" if most > fr.extra else " (as built)"
        how = "whose ends move apart" if apart else "which moves relative to a cable it lies over"
        lines.append(f"span {i}, {how}, also at {len(r.poses)} poses of its motions"
                     f"{'' if r.whole else f' (the grid thinned to about {CLEAR_POSES:,})'}, crossed at {len(hit)} of "
                     f"them: its length adds the most its humps add at a pose read, {most:.2f}mm{at}, as built "
                     f"{fr.extra:.2f}mm (W1's sampler solves bare spans); a crossing found only between those poses "
                     f"is not read")
    if r is not None and r.pruned:
        lines.append(f"span{'s' if len(r.pruned) > 1 else ''} {', '.join(map(str, r.pruned))} move"
                     f"{'' if len(r.pruned) > 1 else 's'} too, but never within reach of a cable it lies over (their "
                     f"boxes over the poses apart): not read")
    text = ("each crossing with a cable it lies over is laid: " + "; ".join(lines)) if built or crossed else \
        "it crosses none of the cables it lies over" + (f": {'; '.join(lines)}" if lines else "")
    unused = [b for b, _ in cable.over if id(b) not in crossed]
    if unused:
        names = ", ".join(rel(node, b) for b in unused)
        poses = len(r.poses) if r is not None and (r.spans or r.found) else 0
        seen = "as built" + (f" or at the {poses} poses read" if poses else "")
        return PASS, (f"{text}; but its over= lists {names}, which it never crosses {seen}: take "
                      f"{'it' if len(unused) == 1 else 'them'} out of over=, or "
                      f"allow('cable-over-unused', reason=...)"), "cable-over-unused", ()
    return PASS, text, None, ()
