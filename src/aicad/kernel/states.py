"""Build and service states for `reach` (R2 spec §7): `reach(..., without=[...], out={...})` reads the parts it leaves
out as taken off in that order (a build step: "fitted after these screws", read backwards; a service: "the bed's
screws, with the spoilboard off") and verifies each, the earlier ones already off:

- **its own fastening screws are reached**: the screws joining its units to what remains, from the connection graph
  of the units below the checking node (`kernel.connections`, read flat: `kernel.units.view`), each with its own
  tool (`access.tool_for`), held straight, at the check's position (each in one of `any_of`'s at least), as
  `reach` reaches any screw (`kernel.access._reach`). Screws reachable in the full assembly need nothing more
  (Whitney's subset rule: removing parts only unblocks a tool), so this is the research's recursive "removable
  itself" rule with the order the agent gives;
- **it sweeps straight out**: along `out=` (in the checking assembly's axes), else along its fastening screws' axes
  (away from what each holds it to), its contact faces' normals and the six axes in turn, the first clear one named.
  It travels its own extent along that direction plus `CLEAR` (5mm, a design choice) clear of what remains
  (`_travel`); a blocker is named as an edge of the directional blocking graph ("lid comes off along +z only past
  shelf");
- **parts held to it only by `joint()`** (jointed to one of its units and touching nothing else that remains: the
  cutter in the spindle's collet) come off with it, named, as do the clips on it. Cables are left out of the sweep
  (fitted last, and flexible).

No straight way out fails `no-straight-escape` ("it may still come out on a bent path: declare out="). The record
states the limits: straight lines only, rigid parts, no flexing covers.

**The sweep** (`_travel`) is exact where nothing touches. A moving body can first enter an obstacle only where one of
its faces whose outward normal has a part along the motion meets one of the obstacle's whose outward normal has a part
against it (`_facing`: a plane by its normal, a cylinder or an extrusion along the motion never), so the distance
between those two sets is how far it moves before anything can meet (conservative advancement,
`BRepExtrema_DistShapeShape`). Where they touch (a part sliding along a face), it steps `STEP` and cuts
(`BRepAlgoAPI_Common`): an overlap growing past `access.BLOCK` blocks. A collision shallower than `STEP` along the
motion between two bodies both thinner than `STEP` there could be missed (the record says so). A body overlapping an
obstacle as placed is judged by the growth of that overlap (an interference is `no_interference`'s to fail).

**Proposals** (`propose`): when `reach` fails, the parts in the tool's way (by unit, taken off as the shallowest part
the agent can name that does not hold a target: a direct child, or a part exported up to one) are taken off, and
whatever then blocks a removal is taken off before it, in onion-skin order to a depth of 3 rounds; the state is
offered only when every check above passes it, so the greedy search stays sound (the research's onion skin).

**Cache.** Everything read is below the checking node (its units, their graph, the desk under its own feet) or in the
declaration, so a `reach` with `without=` is keyed on the node's subtree like any `reach` (`aicad.check_cache`)."""
import math
from dataclasses import dataclass, replace

from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.Bnd import Bnd_Box
from OCP.GeomAbs import GeomAbs_Cylinder, GeomAbs_Plane, GeomAbs_SurfaceOfExtrusion
from OCP.TopLoc import TopLoc_Location
from OCP.gp import gp_Trsf, gp_Vec

from aicad.checks import FAIL
from aicad.core.units import Quantity
from aicad.kernel.access import (BLOCK, DESK, _Head, _bodies, _cables, _desk, _direction_text, _feet, _move, _name,
                                 _reach, _turn, scene, unit_key)
from aicad.kernel.faces import faces_of, plane_normal, volume_props
from aicad.kernel.measure import _BandBroken, _child, _leaf_keys, _result
from aicad.kernel.units import rel, units as _units_of, view

CLEAR = 5.0  # mm: a part taken off travels its own extent plus this (R2 spec §7, a design choice)
STEP = 0.5  # mm: where a moving body's faces touch an obstacle's, the sweep steps this far and cuts
TOUCH = 1e-6  # mm: faces this close touch
STEPS = 2000  # the most steps a sweep takes along touching faces before it calls the way unproved
DEPTH = 3  # rounds of a proposal (R2 spec §7)
# the six axes in the order tried (the checking node's axes): lifted off first, set down last (a design choice)
SIX = ((0.0, 0.0, 1.0), (1.0, 0.0, 0.0), (-1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, -1.0, 0.0), (0.0, 0.0, -1.0))
LIMITS = "straight lines only, rigid parts, no flexing covers"


def _dot(a, b) -> float:
    return sum(x * y for x, y in zip(a, b))


def _shift(d, t: float) -> gp_Trsf:
    trsf = gp_Trsf()
    trsf.SetTranslation(gp_Vec(*(c * t for c in d)))
    return trsf


def _box(shape) -> Bnd_Box:
    box = Bnd_Box()
    BRepBndLib.Add_s(shape, box, False)
    return box


@dataclass
class _Body:
    """A unit as a sweep reads it, at the check's position: its `key` (`rel`), the placed unit (`unit`, to name it, or
    `access.DESK`), its `shape` in the world where it stands and its `box`."""

    key: str | None
    unit: object
    shape: object
    box: Bnd_Box

    def __post_init__(self):
        self._faces: dict = {}

    def facing(self, d, sign: int) -> list:
        """`_facing(self.shape, d, sign)`, made once per direction."""
        k = (tuple(round(c, 9) for c in d), sign)
        if k not in self._faces:
            self._faces[k] = _facing(self.shape, d, sign)
        return self._faces[k]


def _facing(shape, d, sign: int) -> list:
    """The faces of `shape` (with their boxes) whose outward normal has a part along `sign`·`d` somewhere: a plane by
    its normal, a cylinder or a surface of extrusion along `d` never (every normal square to it), any other surface
    always (conservative: more faces can only shorten a step)."""
    out = []
    for face in faces_of(shape):
        surface = BRepAdaptor_Surface(face)
        kind = surface.GetType()
        if kind == GeomAbs_Plane:
            if sign * _dot(plane_normal(face), d) <= 1e-9:
                continue
        elif kind == GeomAbs_Cylinder:
            a = surface.Cylinder().Axis().Direction()
            if abs(_dot((a.X(), a.Y(), a.Z()), d)) >= 1 - 1e-9:
                continue
        elif kind == GeomAbs_SurfaceOfExtrusion:
            a = surface.Direction()
            if abs(_dot((a.X(), a.Y(), a.Z()), d)) >= 1 - 1e-9:
                continue
        out.append((face, _box(face)))
    return out


def _compound(shapes):
    from OCP.BRep import BRep_Builder
    from OCP.TopoDS import TopoDS_Compound

    out, builder = TopoDS_Compound(), BRep_Builder()
    builder.MakeCompound(out)
    for s in shapes:
        builder.Add(out, s)
    return out


def _gap(front: list, back: list, d, t: float) -> float:
    """The distance between the faces `front` moved `t` along `d` and the faces `back` (each `(face, box)`), the
    pairs whose boxes are further apart than the nearest boxes' distance plus the largest box left out first."""
    trsf = _shift(d, t)
    moved = [(f, b.Transformed(trsf)) for f, b in front]
    lows = sorted((bx.Distance(by), i, j) for i, (_, bx) in enumerate(moved) for j, (_, by) in enumerate(back))
    if not lows:
        return math.inf
    near = lows[0][0]
    # every pair within the nearest pair's box distance plus a margin: the true nearest pair is among them unless a
    # face is far larger than its neighbours, and the distance below is then measured again without the cut-off
    cut = near + 10.0
    xs = {i for low, i, _ in lows if low <= cut}
    ys = {j for low, _, j in lows if low <= cut}
    loc = TopLoc_Location(trsf)
    a = _compound(front[i][0].Moved(loc) for i in sorted(xs))
    b = _compound(back[j][0] for j in sorted(ys))
    dist = BRepExtrema_DistShapeShape(a, b)
    if not dist.IsDone():
        return 0.0  # unmeasured: step and cut instead
    value = dist.Value()
    if value > cut:  # a pair left out may be nearer: measure them all
        dist = BRepExtrema_DistShapeShape(_compound(f.Moved(loc) for f, _ in front), _compound(f for f, _ in back))
        value = dist.Value() if dist.IsDone() else 0.0
    return value


def _overlap(a, b) -> float:
    op = BRepAlgoAPI_Common(a, b)
    if not op.IsDone():
        return math.inf  # a cut that fails proves nothing clear
    return volume_props(op.Shape()).Mass()


def _travel(mover: _Body, other: _Body, d, length: float) -> float | None:
    """How far along `d` (a world unit vector) `mover` goes before it overlaps `other` by more than `BLOCK` more than
    it did as placed, or None when it travels `length` clear (see the module's docstring)."""
    swept = Bnd_Box()
    swept.Add(mover.box)
    swept.Add(mover.box.Transformed(_shift(d, length)))
    if swept.IsOut(other.box):
        return None
    front, back = mover.facing(d, 1), other.facing(d, -1)
    if not front or not back:
        return None
    start = None  # the overlap as placed, read only where faces touch
    t, steps = 0.0, 0
    while t < length:
        gap = _gap(front, back, d, t)
        if gap > TOUCH:
            t += gap
            continue
        if start is None:
            start = _overlap(mover.shape, other.shape)
        t = min(t + STEP, length)
        steps += 1
        if _overlap(mover.shape.Moved(TopLoc_Location(_shift(d, t))), other.shape) > start + BLOCK or steps > STEPS:
            return t
    return None


@dataclass(frozen=True)
class Off:
    """One part taken off, as verified: its `name` (its path from the checking node), the `screws` holding it
    (`kernel.connections.Screw`), the `companions` that came off with it (their names), the world `direction` it came
    off along and whether it was `declared` (`out=`), its `travel` (mm)."""

    name: str
    screws: tuple
    companions: tuple
    direction: tuple
    declared: bool
    travel: float


@dataclass(frozen=True)
class Verdict:
    """`verify`'s outcome: `offs` the parts taken off, verified, in order; on failure the check's `result`, the
    `index` of the part whose removal failed, and the `blockers`' unit keys; `left` every unit off, companions too."""

    offs: tuple
    result: object = None
    index: int | None = None
    blockers: tuple = ()
    left: frozenset = frozenset()  # the units' keys off once every part is (their companions too)

    @property
    def ok(self) -> bool:
        return self.result is None


def _positions(decl) -> list:
    from aicad.access import AnyOf

    at = decl.at
    return [None] if at is None else list(at.moveds) if isinstance(at, AnyOf) else [at]


def _keys(node, part, decl) -> frozenset:
    """The units' keys `part` (named in `without=`) stands for (`access._left_out`'s, for one part)."""
    unit = _child(node, part, decl)
    if hasattr(part, "instances"):
        return frozenset(unit.children)
    return frozenset(_leaf_keys(node, part, decl))


def _companions(node, g, movers: frozenset, left: frozenset) -> frozenset:
    """The units that come off with `movers`: each jointed to one of them and linked to nothing else that remains
    (`g`, the flat graph), to a fixed point; and the clips on any of them."""
    from aicad.parts.clips import is_clip

    found = set()
    while True:
        gone = movers | found
        remaining = [k for k in g.kids if k not in gone and k not in left]
        more = {c for c in remaining if any(g.joined(c, m) for m in gone)
                and not any(g.link(c, r) for r in remaining if r != c)}
        if not more:
            break
        found |= more
    gone = movers | found
    for key, unit in _units_of(node).items():
        if is_clip(unit.part) and key not in left and rel(node, unit.part.host) in gone:
            found.add(key)
    return frozenset(found)


def _holding(g, movers: frozenset, left: frozenset) -> list:
    """The graph's screws with one end in `movers` and the other in what remains (neither left out)."""
    return [s for s in g.all_screws if (s.a in movers) != (s.b in movers)
            and s.a not in left and s.b not in left]


def _screw_heads(node, flat, screws):
    """`(moves, left) -> [_Head]`: the head of each of `screws` (`kernel.connections.Screw`), on its clearance hole's
    mouth (`access.head_top`), its axis out of the part it is driven into, where `moves` puts its part."""
    from aicad.access import head_top
    from aicad.kernel.hole_checks import _off_axis, _world, hole_axes

    placed = []
    for s in screws:
        unit = flat.children[s.a]
        for a in hole_axes(unit, s.through):
            mouth, into, _ = _world(unit, a)
            if _dot(into, s.axis) > 0.999 and _off_axis(s.point, s.axis, mouth) < 0.2:
                spec = s.through.spec
                out = tuple(-c for c in into)
                top = head_top(spec, s.screw) if spec.purpose == "clearance" else 0.0
                point = tuple(m + top * o for m, o in zip(mouth, out))
                placed.append((a.name(s.through), s.through.path, point, out, s.screw, unit, s.a))
                break

    def heads(moves, left):
        return [_Head(label, group, _move(point, moves.get(key)), _turn(out, moves.get(key)), screw, unit)
                for label, group, point, out, screw, unit, key in placed]

    return heads, len(placed)


def _scene_bodies(node, decl, at, left: frozenset) -> tuple[dict, list]:
    """`(moves, bodies)` at `at`: every unit's `_Body` but those in `left` and the cables, and the desk."""
    moves, bands = scene(node, decl, at)
    out = []
    for unit, shape, box, trsf in _bodies(node, moves, bands, left | _cables(node, replace(decl, cables=False))):
        placed = shape if trsf is None else shape.Moved(TopLoc_Location(trsf))
        out.append(_Body(unit_key(node, unit), unit, placed, box if trsf is None else box.Transformed(trsf)))
    if decl.desk:
        for unit, shape, box, _ in _desk(node, _feet(node)):
            out.append(_Body(None, unit, shape, box))
    return moves, out


def _candidates(node, g, movers: frozenset, remaining: list, screws: list, declared) -> list:
    """The directions a part is tried along, in turn (world unit vectors, each once): `declared` alone, else away from
    what each fastening screw holds it to, away from each contact's other face, then the six axes of the checking
    node."""
    if declared is not None:
        return [declared]
    found = []

    def add(v):
        n = math.sqrt(_dot(v, v))
        v = tuple(c / n for c in v)
        if not any(_dot(v, w) > 1 - 1e-9 for w in found):
            found.append(v)

    for s in screws:
        add(tuple(-c for c in s.axis) if s.a in movers else s.axis)
    for m in sorted(movers):
        if m not in g.kids:
            continue
        for r in remaining:
            if g.boxes[m].IsOut(g.boxes[r]):
                continue
            for c in g.link(m, r).contacts:
                add(tuple(-x for x in c.normal) if c.a == m else c.normal)
    place = node.placement
    for v in SIX:
        add(_turn(v, place))
    return found


def _sweep(movers: list, others: list, d, length: float):
    """The first obstacle `movers` (`_Body`s) meet going `length` along `d`, `(where, mover, obstacle)`, or None."""
    first = None
    for m in movers:
        for o in others:
            hit = _travel(m, o, d, length)
            if hit is not None and (first is None or hit < first[0]):
                first = (hit, m, o)
    return first


def _extent(movers: list, d) -> float:
    lo, hi = math.inf, -math.inf
    for m in movers:
        a, b = m.box.CornerMin(), m.box.CornerMax()
        for x in (a.X(), b.X()):
            for y in (a.Y(), b.Y()):
                for z in (a.Z(), b.Z()):
                    p = _dot((x, y, z), d)
                    lo, hi = min(lo, p), max(hi, p)
    return hi - lo


def _names(keys) -> str:
    return ", ".join(sorted(keys))


def _local_way(node, d) -> str:
    place = node.placement
    return _direction_text(_turn(d, None if place is None else place.Inverted()))


def verify(node, decl, profile, order=None, out=None) -> Verdict:
    """The state `order` (the parts taken off, in order; None: `decl.without`) verified at `decl.at` (each of
    `any_of`'s positions), `out` the declared directions (`[(part, vector in node's axes)]`; None: `decl.out`)."""
    from aicad.kernel.connections import graph

    order = list(decl.without) if order is None else list(order)
    declared = {id(p): v for p, v in (decl.out if out is None else out)}
    flat = view(node)
    g = graph(flat)
    positions = _positions(decl)
    left: frozenset = frozenset()
    offs = []
    for i, part in enumerate(order):
        name = rel(node, part) if not hasattr(part, "instances") else part.name
        movers = _keys(node, part, decl)
        comps = _companions(node, g, movers, left)
        gone = movers | comps
        screws = _holding(g, gone, left)
        # its own screws, with the earlier parts off and it in place: each in one position at least
        if screws:
            heads, count = _screw_heads(node, flat, screws)
            blocked = None
            for at in positions:
                one = _reach(node, replace(decl, at=at, tool=None, room=None), profile, brief=True,
                             left=left | _cables(node, decl), heads=heads)
                if one.blocked is None:
                    continue
                blocked = dict(one.keys) if blocked is None else {k: v for k, v in blocked.items() if k in one.keys}
                if not blocked:
                    break
            if blocked:
                label, key = next(iter(blocked.items()))
                more = f" ({len(blocked) - 1} more)" if len(blocked) > 1 else ""
                where = "" if decl.at is None else f" at {decl.at.label}"
                by = "the desk under the feet" if key is None else key
                if key is None:
                    fix = "drive it from above, or at the bench (desk=False)"
                elif key in gone:  # its own unit over it: another position, or the screw driven before that unit
                    fix = (f"{key} comes off with it: check the state where {key} stands clear (at=any_of([...]) of "
                           f"its positions), or drive the screw before {key} goes on")
                    key = None
                else:
                    fix = f"take {by} off before it (without=[..., {_paste(node, key)}, {_paste_part(node, part)}])"
                message = (f"{name} cannot come off{where}: its own screw {label} is blocked by {by}{more}; "
                           f"fix: {fix}; "
                           f"the parts taken off before it: {', '.join(o.name for o in offs) or 'none'}")
                return Verdict(tuple(offs), _result(node, decl, FAIL, message, Quantity(0.0, "volume"),
                                                   Quantity(0.0, "volume"), code="tool-blocked"), i,
                               () if key is None else (key,))
        # its straight way out, at the first position it clears in
        way = declared.get(id(part))
        tried = []
        clear = None
        for at in positions:
            try:
                moves, bodies = _scene_bodies(node, decl, at, left)
            except _BandBroken:
                continue
            mine = [b for b in bodies if b.key in gone]
            others = [b for b in bodies if b.key not in gone]
            if not mine:
                clear = ((0.0, 0.0, 1.0), 0.0)
                break
            remaining = [k for k in g.kids if k not in gone and k not in left]
            world = None if way is None else _turn(way, node.placement)
            for d in _candidates(node, g, gone, remaining, screws, world):
                length = _extent(mine, d) + CLEAR
                hit = _sweep(mine, others, d, length)
                if hit is None:
                    clear = (d, length)
                    break
                tried.append((d, hit))
            if clear is not None:
                break
        if clear is None:
            seen, words, keys = set(), [], []
            for d, (where, m, o) in tried:
                text = _local_way(node, d)
                if text in seen:
                    continue
                seen.add(text)
                past = "the desk under the feet" if o.unit is DESK else _name(o.unit)
                words.append(f"{text} past {past} after {where:.1f}mm")
                if o.key is not None and o.key not in keys:
                    keys.append(o.key)
            told = "the way declared" if way is not None else "no straight way"
            message = (f"{name} has {told} out: it comes off " + "; ".join(words) + f"; it may still come out on a "
                       f"bent path: declare out={{{_paste_part(node, part)}: \"+z\"}} (a direction in "
                       f"{node.part.name}'s axes), or take what is in the way off first; checked: {LIMITS}")
            return Verdict(tuple(offs), _result(node, decl, FAIL, message, Quantity(0.0, "volume"),
                                               Quantity(0.0, "volume"), code="no-straight-escape"), i, tuple(keys))
        d, length = clear
        offs.append(Off(name, tuple(screws), tuple(sorted(comps)), d, way is not None, length))
        left = left | gone
    return Verdict(tuple(offs), left=left)


def _paste_part(node, part) -> str:
    """How the checking node's build() names `part` (`self.lid`, `self.x.z`)."""
    from aicad.core.part import one_level

    if part.owner is node.part:
        return f"self.{part.name}"
    return one_level(node.part, part) or f"self.{rel(node, part)}"


def _paste(node, key) -> str:
    part = _removable(node, key, ())
    return f"self.{key}" if part is None else _paste_part(node, part)


def words(node, offs, brief: bool = False) -> str:
    """A pass's words for its verified state: each part, its screws, its way out and what came with it; `brief`: as a
    proposal names it, `lid (its 2 M3 reached; along +z)` each."""
    from aicad.hole.checks import size_name

    out = []
    for i, o in enumerate(offs):
        sizes = {}
        for s in o.screws:
            sizes[size_name(s.screw)] = sizes.get(size_name(s.screw), 0) + 1
        held = ", ".join(f"{n} {k}" for k, n in sizes.items())
        screws = f"its {held} reached" if held else "no screw holds it"
        how = "declared" if o.declared else "clear"
        came = f", {', '.join(o.companions)} with it (joint() alone)" if o.companions else ""
        if brief:
            out.append(f"{o.name} ({screws}; along {_local_way(node, o.direction)}{came})")
            continue
        first = " first" if i == 0 else ""
        out.append(f"{o.name} off{first} ({screws}; along {_local_way(node, o.direction)} {o.travel:.0f}mm, {how}"
                   f"{came})")
    if brief:
        return ", then ".join(out)
    return "; verified: " + "; then ".join(out) + f" ({LIMITS})"


def _holds_target(part, decl) -> bool:
    from aicad.core.part import Port, port_origin

    for t in decl.targets:
        owner = port_origin(t).owner if isinstance(t, Port) else getattr(t, "owner", None)
        p = owner
        while p is not None:
            if p is part:
                return True
            p = p.owner
    return False


def _removable(node, key, decl) -> object | None:
    """The part a proposal takes off for the unit `key` in the way: of it and its owners below the checking node, the
    shallowest that holds no target (`decl`; () none) and that the node can name (a direct child, or exported up to
    one); None when there is none."""
    from aicad.core.part import export_gap

    found = _units_of(node).get(key)
    if found is None:
        return None
    chain, p = [], found.part
    while p is not None and p is not node.part:
        chain.append(p)
        p = p.owner
    for cand in reversed(chain):
        if decl and _holds_target(cand, decl):
            continue
        pattern = getattr(cand, "_pattern", None)
        if cand.owner is node.part or (not export_gap(node.part, cand) and pattern is None):
            return cand
    return None


def blockers(node, decl, profile, left=None) -> list:
    """The units' keys in the way of the targets' screws (each blocked in every position), the desk left out; `left`
    the units off (None: `without=`'s)."""
    keys: dict = {}
    common = None
    left = None if left is None else left | _cables(node, decl)
    for at in _positions(decl):
        one = _reach(node, replace(decl, at=at), profile, brief=True, left=left)
        if one.blocked is None:
            continue
        common = set(one.keys) if common is None else common & set(one.keys)
        for label, key in one.keys.items():
            keys.setdefault(label, key)
    return list(dict.fromkeys(keys[label] for label in (common or ()) if keys[label] is not None))


def propose(node, decl, profile) -> str | None:
    """The state to offer for a failing `reach` (see the module's docstring): `"reachable with ... off first (...):
    reach(..., without=[...])"`, or None when none passes within `DEPTH` rounds."""
    order = list(decl.without)
    seen = {id(p) for p in order}

    def take(keys, at: int | None) -> bool:
        added = False
        for key in keys:
            part = _removable(node, key, decl)
            if part is None or id(part) in seen:
                continue
            seen.add(id(part))
            if at is None:
                order.append(part)
            else:
                order.insert(at, part)
            added = True
        return added

    if not take(blockers(node, decl, profile), None):
        return None
    for _ in range(DEPTH):
        trial = replace(decl, without=tuple(order))
        verdict = verify(node, trial, profile)
        if verdict.ok:
            still = blockers(node, trial, profile, verdict.left)
            if still:
                if not take(still, None):
                    return None
                continue
            names = ", ".join(_paste_part(node, p) for p in order)
            said = words(node, verdict.offs, brief=True)
            return f"reach(..., without=[{names}]) clears it, verified: {said} off first"
        if not take(verdict.blockers, verdict.index):
            return None
    return None
