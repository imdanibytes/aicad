"""What `cables_ok`'s cable rules (`kernel.cable_checks`) and its span rules (`kernel.span_checks`) both read (T8 m10:
one module each imports, so neither imports the other inside its functions): a run's store, the motions that move a
part or a span's stop, the parts a stop sits on, a span's pieces trimmed and swept, the parts a span may meet, and a
span's words and worst length.

All lengths mm."""
import math

import numpy as np

from aicad import flexible
from aicad.check_run import memo as run_memo
from aicad.core.part import port_origin
from aicad.kernel.evaluate import Built
from aicad.traits import has

def _span_text(free) -> str:
    return f"its span {free.index} ({free.a} to {free.b})"


def _worst(free, s) -> float:
    """A free span's worst length: its sample's (the bound in), else its one length."""
    return free.length if s is None or math.isnan(s.worst) else s.worst


def _store(node: Built) -> dict:
    """This run's cache for `node`'s seated and clear readings (in `CheckRun.facts` during a run, else fresh)."""
    store = run_memo("facts")
    if store is None:
        return {}
    return store.setdefault(("seat", id(node)), {})


def _motions(node: Built, part) -> frozenset:
    """The ids of the motions below `node` that move `part` (`parts.cables.motions_of`), cached per run."""
    from aicad.kits.wiring.cables import motions_of

    cache = _store(node).setdefault("motions", {})
    if id(part) not in cache:
        cache[id(part)] = motions_of(part, node.part)
    return cache[id(part)][0]


def _stop_motions(node: Built, stop) -> frozenset:
    """The motions that move a free span's end `stop` (("port", port) or ("fixed" | "moving", chain)): a chain's moving
    bracket goes with its slide's roll too."""
    from aicad.kits.wiring.cables import motions_of

    kind, what = stop
    if kind == "port":
        return _motions(node, port_origin(what).owner)
    moving, rolling = motions_of(what, node.part)
    return moving | rolling if kind == "moving" else moving


def seats(node: Built, port) -> list:
    """`[(part, its placed node), ...]`: what a stop `port` may sit on (seated), those with a body: the parts it sits
    on (`parts.cable_checks.sits_on`, the rule turns leaves them out of the stop's own spans by too,:
    its own part and the parts jointed to it that the same motions move, a board on its tray; Decision 18 puts a
    board's terminals on its tray's ports)."""
    from aicad.kernel.units import node_below
    from aicad.kits.wiring.cable_checks import sits_on

    out = sits_on(port, node.part, lambda p: _motions(node, p))
    return [(p, b) for p in out for b in (node if p is node.part else node_below(node, p),) if b is not None and b.solids()]


def _trimmed(pieces, t0: float, t1: float) -> list:
    """`pieces` (a span's, in order) less their first `t0` and last `t1` mm (a stop's own contact, `_clear`)."""
    from aicad.kits.wiring.path import PathArc, PathLine

    total = sum(p.length for p in pieces)
    lo, hi = t0, total - t1
    out, at = [], 0.0
    for p in pieces:
        a, b = max(lo - at, 0.0), min(hi - at, p.length)
        at += p.length
        if b - a <= 0:
            continue
        if isinstance(p, PathLine):
            t = np.asarray(p.tangent)
            out.append(PathLine(tuple(float(c) for c in np.asarray(p.start) + a * t),
                            tuple(float(c) for c in np.asarray(p.start) + b * t)))
            continue
        side = (np.asarray(p.centre) - np.asarray(p.start)) / p.radius
        t = np.asarray(p.tangent)

        def at_angle(x):
            return np.asarray(p.centre) - p.radius * math.cos(x) * side + p.radius * math.sin(x) * t

        a0, a1 = a / p.radius, b / p.radius
        tangent = math.sin(a0) * side + math.cos(a0) * t
        out.append(PathArc(*(tuple(float(c) for c in at_angle(x)) for x in (a0, (a0 + a1) / 2, a1)), p.centre, a1 - a0,
                       p.radius, tuple(float(c) for c in tangent / np.linalg.norm(tangent))))
    return out


def _pipes(cable, pieces, r: float):
    """A `kernel.measure.Pieces` of `pieces` swept at radius `r` (None when every piece is under the drawing floor)."""
    from aicad.kits.wiring.kernel.solve import DRAW_TOL, _pipe
    from aicad.kernel.common import compound
    from aicad.kernel.measure import Pieces
    from aicad.kernel.tagged import TaggedShape
    from aicad.kits.wiring.path import PIECE_TOL
    from aicad.refs.tags import TagTable

    kept = [p for p in pieces if p.length >= max(DRAW_TOL, PIECE_TOL)]
    if not kept:
        return None
    pipes = [_pipe(p, r) for p in kept]
    keys = [(p.start, p.end, *((p.mid,) if hasattr(p, "mid") else ()), r) for p in kept]
    return Pieces(Built(cable, TaggedShape(compound(pipes), TagTable({}))),
                   [Built(cable, TaggedShape(p, TagTable({}))) for p in pipes], keys)


def _obstacles(node: Built) -> list:
    """`[(unit, the ids of the motions that move it, or None: it bends), ...]`: every part below `node` a still
    span may meet, as a check measures it (a pattern by its instances; a drag chain its closed envelope); no cable
    and no `Tool`. A drag chain a slide rolls, and a belt whose holders move apart, bend: `turns` sweeps them."""
    from aicad.kernel.measure import units_of
    from aicad.kernel.units import units
    from aicad.kits.wiring.cables import motions_of

    store = _store(node)
    if "obstacles" not in store:
        out = []
        for b in units(node).values():
            if has(b.part, "cable") or b.part.kind == "tool":
                continue
            for u in units_of(b):
                part = u.part
                if has(part, "cable-carrier"):
                    moving, rolling = motions_of(part, node.part)
                    moved = None if rolling else moving
                elif has(part, "belt"):
                    held = {_motions(node, p) for p in flexible.holders(part)}
                    moved = next(iter(held)) if len(held) == 1 else None
                else:
                    moved = _motions(node, part)
                if u.solids():
                    out.append((u, moved))
        store["obstacles"] = out
    return store["obstacles"]


def span_meets(node: Built, cable, pieces, r: float, sat, rigid, skip, units: dict) -> tuple:
    """`(met, pairs)`: the first part below `node` that a span's `pieces`, swept at `r` less `cable_rules.CONTACT`,
    reach more than CONTACT into, as `cables_ok`'s clear reads a span as built (one core for it and for the spans a
    proposal makes, `kernel.span_checks`: T8 m4): met `(unit, at)` (None: none), at whether each stop sits on it;
    `pairs` how many were near enough by their boxes to measure. The parts read: those its stops sit on (`sat`: each
    stop's parts' ids), the span less its first and last `r` where a stop sits on that part, and those the same motions
    as the span move (`rigid`: its stops' motions, None when they move apart); never those in `skip` (ids: its chains
    and clips). `units` caches each part's measured unit."""
    from aicad.kernel.measure import TOUCH_EPS, box_gap, placed_unit
    from aicad.kits.wiring import rules as cr

    made, pairs = {}, 0
    for u, how in _obstacles(node):
        if id(u.part) in skip:
            continue
        at = [id(u.part) in s for s in sat]
        if not any(at) and (rigid is None or how != rigid):
            continue  # they move apart: turns sweeps them
        key = tuple(at)
        if key not in made:
            made[key] = _pipes(cable, _trimmed(pieces, r if at[0] else 0.0, r if at[1] else 0.0), r - cr.CONTACT.value)
        swept = made[key]
        if swept is None:
            continue
        other = placed_unit(units, u)
        if box_gap(swept, other, None, None) > 0:
            continue
        pairs += 1
        value, _ = swept.distance(other)
        if value <= TOUCH_EPS:
            return (u, at), pairs
    return None, pairs


def piece_box(piece, rho: float) -> tuple:
    """`(lo, hi)`: a box holding `piece`'s pipe at radius `rho`: its start, middle and end, an arc's sag between them
    (R(1 − cos(θ/4))) and `rho` around."""
    pts = np.asarray([piece.start, getattr(piece, "mid", piece.start), piece.end], dtype=float)
    sag = piece.radius * (1 - math.cos(piece.angle / 4)) if hasattr(piece, "angle") else 0.0
    return pts.min(axis=0) - rho - sag, pts.max(axis=0) + rho + sag
