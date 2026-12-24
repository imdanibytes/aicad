"""Clearances before a sweep (W2, #63.3): `aicad measure FILE --clearances MOTION` lists, at the build pose, every pair
the motion's sweep would check, nearest first, so the model's faults (a part tangent to a journal, a post tapped into
a bore) show in one read, not one per sweep.

The pairs are those of the declaration `mech.turns_ok(root, motion)` makes (`Mech.sweep`) (a tied family's whole, through `Mech`'s
closure; a list's mixed lines' union; a spin's): a pair the sweep forgives by design (a part riding on another, a
slide's rails) is never one of them. Each pair is read unit by unit (a pattern's instances one by one), as the sweep
reads it at the build pose: a belt, cable or rolled body as its re-solver solves it there, less what the sweep never
sweeps it against (a cable's spans against the parts its own stops sit on, `Bands.cleared`; a drag chain lifted off
its tray). The distance is the sweep's own exact reading (`Unit.distance`: OCCT's extrema between the faces near
each other, a unit wholly inside the other 0), which is also what `aicad measure "distance(a, b)"` reads between two
parts. Best first, over four tiers of lower bound: every pair's boxes' gap is read first; the pair with the least
bound is read again a tier finer and put back (for a pair of many faces, `triangles.worth`, where OCCT's extrema take a
second: the least gap between a face's box of each, `sweep_bounds.boxed_gap`, the sweep's own bound, which puts two
long tubes crossing far apart, their boxes meeting, far back; then their meshes' distance less what the meshes may be
off by, `triangles.apart`, a hundredth of a millimetre or so under the exact one; else exact), until the pair with the least bound is read
exactly, which is then the nearest pair left. So only the listed pairs, and those whose bounds fall under theirs, are
ever read exactly; the rest are counted with the least bound left (a pair with no body, nothing to meet, is neither).
A pair at or under its own line's `clear` is `touch`, one whose solids, placed as read, share volume `overlap` (a
boolean, run on those alone)."""

import heapq
import math

from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib
from OCP.TopLoc import TopLoc_Location

from aicad.checks import RigidSweep, Swept
from aicad.core.graph import ModelError
from aicad.core.units import mm
from aicad.errors import AicadError
from aicad.kernel.evaluate import Built
from aicad.kernel.measure.base import _shape, unit_of
from aicad.kernel.measure.distance import Pieces, pairs_between, placed_unit
from aicad.kernel.measure.sweep_bands import Bands, _pair_units
from aicad.kernel.nondestructive import shared_volume
from aicad.kernel.units import rel
from aicad.mechanism import Mech, motion_named

from . import triangles
from .sweep_bounds import boxed_gap

LIMIT = 20  # the nearest pairs listed by default
BOXES, FACES, MESH, EXACT = range(4)  # the tiers of a pair's reading, each bound tighter (`clearances`)
BUILT = ("clearances", "built")  # the build pose's key among a sweep's bands' poses
OVERLAP = 1e-6  # mm³: two units sharing more than this volume overlap; at or under the clear and less, they touch
BAD_ARGS = "bad-expression"  # the request named no motion to sweep: the measure request's own error


def declaration(root: Built, names: str):
    """The sweep `mech.turns_ok(root, motion)` declares for the motion ports `names` names (`cycle`, `x.travel`;
    several comma-separated: one sweep of the list, as `turns_ok(self, [a, b])`), resolved as `render --animate`
    resolves them (`mechanism.motion_named`): the mechanism's own (`Mech.sweep`, a tied motion's whole family), which
    `turns_ok` returns once its arguments pass."""
    paths = [p.strip() for p in names.split(",") if p.strip()]
    if not paths:
        raise AicadError("clearances names a motion port (cycle, x.travel), several comma-separated",
                         code=BAD_ARGS)
    motions = {}
    for p in paths:  # one motion named twice is swept once
        m = motion_named(root.part, p, what="clearances", code=BAD_ARGS)
        motions.setdefault(id(m), m)
    return Mech(root.part, tuple(motions.values())).sweep()


def _sweeps(decl) -> list:
    return list(decl.sweeps) if isinstance(decl, Swept) else [decl]


def _clear(decl) -> float:
    return max(s.clear.value for s in _sweeps(decl))


def unit_pairs(root: Built, decl) -> list[tuple[Built, Built, RigidSweep]]:
    """Every unit pair the sweep `decl` reads (a `Swept`'s lines' union), each once, in order, with the sweep (its
    line) that reads it."""
    seen, out = set(), []
    for sweep in _sweeps(decl):
        for a, b in sweep.pairs:
            for x, y in pairs_between(unit_of(root, a, sweep), unit_of(root, b, sweep)):
                key = frozenset((x.part.path, y.part.path))
                if key not in seen:
                    seen.add(key)
                    out.append((x, y, sweep))
    return out


def _box(built: Built, boxes: dict) -> Bnd_Box:
    if id(built) not in boxes:
        box = Bnd_Box()
        BRepBndLib.Add_s(_shape(built), box, True)
        boxes[id(built)] = (built, box)
    return boxes[id(built)][1]


def clearances(root: Built, names: str, *, every: bool = False, limit: int = LIMIT) -> dict:
    """The reply of `--clearances names` (see the module docstring): `{"motion", "check", "clear", "pairs": [{"a",
    "b", "distance", "flag"?}], "of", "more"?: {"count", "at_least"}}`, the pairs nearest first, `limit` of them (all
    with `every`)."""
    decl = declaration(root, names)
    clear = _clear(decl)
    pairs = unit_pairs(root, decl)
    if not pairs:
        raise AicadError(f"{decl.label} has no pairs to check: nothing moves past anything", path=root.part.path,
                         code="not-measurable")
    boxes: dict = {}
    units: dict = {}
    bands: dict = {}  # id(sweep) -> (sweep, its `Bands`): its belts, cables and rolled bodies as built

    def held(x: Built, y: Built, sweep) -> "Bands | None":
        """The sweep's bands when either of the pair is one of its re-solved bodies, else None (and None for a sweep
        that re-solves nothing: a kit's own, such as a spin's envelope, `mech.Spin`)."""
        if not isinstance(sweep, RigidSweep):
            return None
        if id(sweep) not in bands:
            bands[id(sweep)] = (sweep, Bands(root, sweep))
        got = bands[id(sweep)][1]
        return got if rel(root, x.part) in got or rel(root, y.part) in got else None

    def placed(i: int) -> tuple:
        """`(ux, uy, tx, ty)` of pair i as the sweep reads it at the build pose (`_pair_units`: a cable less the spans
        it is never swept against, a drag chain lifted off its tray), else each unit as placed."""
        x, y, sweep = pairs[i]
        got = held(x, y, sweep)
        if got is not None:
            return _pair_units(units, got, x, y, {}, BUILT)
        return placed_unit(units, x), placed_unit(units, y), None, None

    heap = []  # (lower bound, tier, i): the boxes' gap, their faces' boxes', their meshes', exact
    for i, (x, y, sweep) in enumerate(pairs):
        if any(_shape_or_none(b) is None for b in (x, y)):  # nothing to meet: not one of the pairs listed or counted
            continue
        sides = [[_box(x, boxes)], [_box(y, boxes)]]
        if held(x, y, sweep) is not None:  # a re-solved body's boxes are its solve's (as built they say nothing)
            ux, uy, tx, ty = placed(i)
            sides = [side if u is placed_unit(units, b) and t is None else
                     [v.box_at(t) for v in (u.parts if isinstance(u, Pieces) else [u])]
                     for side, b, u, t in zip(sides, (x, y), (ux, uy), (tx, ty))]
        heap.append((min((p.Distance(q) for p in sides[0] for q in sides[1]), default=math.inf), BOXES, i))
    heapq.heapify(heap)
    want = len(heap) if every else max(limit, 1)
    read = []  # (distance, i), exact, nearest first: each popped exact is no farther than any bound left
    while heap and len(read) < want:
        bound, tier, i = heapq.heappop(heap)
        if tier == EXACT:
            read.append((bound, i))
            continue
        ux, uy, tx, ty = placed(i)
        # a pair OCCT is slow on, of many faces or with a belt: the sweep's own bounds, a tier finer (a cable is read
        # piece by piece, each a pipe, the nearest box's first)
        if tier < MESH and not isinstance(ux, Pieces) and not isinstance(uy, Pieces) and (
                triangles.worth(ux, uy) or held(*pairs[i]) is not None):
            finer = (boxed_gap(ux, uy, tx, ty) if tier == BOXES else
                     triangles.apart(ux, uy, tx, ty, 0.0, whole=True))
            if finer is not None or tier == BOXES:
                heapq.heappush(heap, (max(finer or 0.0, bound), tier + 1, i))
                continue
        d, _ = ux.distance(uy, tx, ty)
        heapq.heappush(heap, (max(d, 0.0), EXACT, i))
    listed = read[:want]
    out = []
    for d, i in listed:
        x, y, sweep = pairs[i]
        row = {"a": x.part.path, "b": y.part.path, "distance": d * mm}
        if d <= sweep.clear.value:  # each pair against its own line's clear (a mixed sweep's lines may differ)
            row["flag"] = "overlap" if _overlap(*placed(i)) else "touch"
        out.append(row)
    reply = {"motion": names, "check": decl.label, "clear": clear * mm, "pairs": out, "of": len(read) + len(heap)}
    if heap:  # the pairs with something to meet not listed: each bound a lower bound on its distance
        reply["more"] = {"count": len(heap), "at_least": min(b for b, *_ in heap) * mm}
    return reply


def _shape_or_none(built: Built):
    try:
        return _shape(built)
    except ModelError:  # no body (an empty assembly): nothing to meet
        return None


def _overlap(ux, uy, tx, ty) -> bool:
    """Whether the two units share volume as the pair was read (`placed`: a held body where its pose puts it, a
    cable less its cleared spans, a rolled body lifted off its tray), each moved by its transform."""
    return shared_volume(*(u.shape if t is None else u.shape.Moved(TopLoc_Location(t))
                           for u, t in ((ux, tx), (uy, ty)))) > OVERLAP
