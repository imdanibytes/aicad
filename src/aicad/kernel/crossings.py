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
    moves a solve rigidly only when all of them move together."""
    if not cable.over and len(cable.clips) < 2:
        return cable.holders
    from aicad.parts.cable_checks import over_reach

    found = {id(p): p for p in cable.holders}
    for b in over_reach(cable):
        found.update((id(p), p) for p in b.holders)
    return tuple(found.values())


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
    key = (id(b), tuple(id(p) for p in poses), id(decl))
    hit = store.get(key)
    if hit is not None:
        store.move_to_end(key)
        return hit[3]
    out = solve_cables(node, b, poses, None, decl)
    store[key] = (b, list(poses), decl, out)  # what it is keyed by kept, so the ids hold while it is
    while len(store) > SOLVES_KEPT:
        store.popitem(last=False)
    return out


def _runs(solved) -> list:
    """`(tag, pieces, r)`: `solved`'s drawn pieces in runs of one tag, each at its od/2, or the D/2 of the sheath that
    holds it there (a clip's straight, a span)."""
    from aicad.kernel.cables import drawn
    from aicad.kernel.sheaths import held_tag, span_tag
    from aicad.parts.sheaths import sheaths_of

    cable = solved.cable
    r = cable.spec.od.value / 2
    held = {}
    for sheath in sheaths_of(cable.owner) if cable.owner is not None else ():
        members = sheath.members
        if len(members) < 2 or not any(m is cable for m in members):
            continue
        got = span_tag(solved, *sheath.clips) if sheath.span else held_tag(solved, sheath.clips[0])
        if got is not None:
            held[got[0]] = sheath.bundle / 2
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
            for tag_b, run, r_b in _runs(solved_b):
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
