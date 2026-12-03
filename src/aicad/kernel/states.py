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
  shelf"). F1 (spec §5, the guided way out): a part riding a guide still in place (`guides`: a Carriage on its Rail,
  a BallNut on its BallScrew, either way round, or a `Link.slides` pair) is tried along the guide's axis only, both
  ways, the shorter slide first, swept until its box is past the guide's along it plus `CLEAR` (`_slide_length`; a
  bore's far end where its part stands across the line past it, GitHub #68: a bolt in a manifold's clearance hole), the
  guide no obstacle along its own line ("car off ... along +x 128mm, clear of rail") where it is the same all
  along it (a rail, a screw, a rod, or the carriage, nut or bearing on one); a made screw's `Thread` in a coaxial
  tapped hole of its thread (a thread relation, `related.screwed`) is unscrewed along its axis, the nut no obstacle; a part a slide bore joins it to stays
  an obstacle (the bore may be blind). Belts are left out of every sweep, as cables are;
- **parts held to it only by `joint()`** (jointed to one of its units and touching nothing else that remains: the
  cutter in the spindle's collet) come off with it, named, as do the clips on it. Cables are left out of the sweep
  (fitted last, and flexible).

No straight way out fails `no-straight-escape`. Its fix is a state that passes, verified: what is in the part's way
taken off before it (as declared), else its declared way dropped (its own may be clear), else at the bench
(desk=False); or, when none does, that none does and which part to change to open a straight way out (`out=` is a
straight direction, swept like any other, so it is never offered for a bent path: review T9 I3). A blocked fastening
screw's fix is verified the same way. The record states the limits: straight lines only, rigid parts, no flexing
covers, what remains not checked as held. A part a target screw is driven into is never taken off (`bad-check-args`:
the screw would hold nothing), and a target screw is never counted as a part's own fastening screw.

**The sweep** (`_travel`) is exact where nothing touches. A moving body can first enter an obstacle only where one of
its faces whose outward normal has a part along the motion meets one of the obstacle's whose outward normal has a part
against it (`_facing`: a plane by its normal, a cylinder or an extrusion along the motion never), so the distance
between those two sets is how far it moves before anything can meet (conservative advancement,
`BRepExtrema_DistShapeShape`). Where they touch (a part sliding along a face), it steps `STEP` and cuts
(`BRepAlgoAPI_Common`): an overlap growing past `access.BLOCK` blocks. A collision shallower than `STEP` along the
motion between two bodies both thinner than `STEP` there could be missed (the record says so). GitHub #75 (relations
spec §5.4): a body overlapping an obstacle as placed, by more than `BLOCK`, is blocked by it at once (a spring drawn
into its retainer does not leave up through it), unless what the two are to each other explains that overlap
(`_StartOverlap`): a relation's zone holds it (a thread in its tapped hole, a press fit's band: `kernel.overlaps`'
zones, the lint's own), or its kind explains the whole (a seal, a kit's), or the lint leaves the pair to its own
checks (an O-ring in its gland, gears in mesh), or an `allow("parts-overlap", ...)` or a `no_interference(...,
allow=)` accepts it. Only such a pair is judged by the growth of its overlap as placed.
GitHub #69: a pair whose facing faces the mesh tier proves more than `TOUCH` apart over the whole pull
(`_pulled_apart`, `measure.pulled`) is clear without a walk, as the walk would find; and a build order keeps each
pair's walk (`_sweep`'s `walks`), so its later steps, re-plans and verification go on from it.

**Proposals** (`propose`): when `reach` fails, the parts in the tool's way (by unit, taken off as the shallowest part
the agent can name that does not hold a target: a direct child, or a part exported up to one) are taken off, and
whatever then blocks a removal is taken off before it, in onion-skin order to a depth of 3 rounds; the state is
offered only when every check above passes it and the targets are then reached as `reach` reaches them, the desk
under the feet included (none is offered while the desk alone blocks a target, or no position is measured: review T9
I1), so the greedy search stays sound (the research's onion skin). Every state printed pastes as printed: `...` is
the check's other arguments, and `out=` or `desk=` is printed where the state changes it.

**Cache.** Everything read is below the checking node (its units, their graph, the desk under its own feet) or in the
declaration, so a `reach` with `without=` is keyed on the node's subtree like any `reach` (`aicad.check_cache`)."""
import math
from dataclasses import dataclass, replace

import numpy as np

from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib
from OCP.GeomAbs import GeomAbs_Cylinder, GeomAbs_Plane, GeomAbs_SurfaceOfExtrusion
from OCP.TopLoc import TopLoc_Location
from OCP.gp import gp_Trsf, gp_Vec

from aicad.kernel.nondestructive import nd_common
from aicad.checks import FAIL
from aicad.core.graph import ModelError
from aicad.core.part_fields import optional
from aicad.core.relations import below
from aicad.core.units import Quantity
from aicad.kernel.access import (BLOCK, DESK, _Head, _bodies, _cables, _desk, _direction_text, _feet, _move, _name,
                                 _reach, _turn, scene, unit_key)
from aicad.kernel.boxes import bnd_meeting
from aicad.kernel.envelope import _envelope
from aicad.kernel.related import screwed
from aicad.kernel.settle import settled
from aicad.kernel.connections import PARALLEL as _COAX_COS, TOUCH as _COAX, _round_faces, graph
from aicad.kernel.faces import faces_of, plane_normal, volume_props
from aicad.kernel.measure import _BandBroken, _child, _extrema, _leaf_keys, _result
from aicad.kernel.measure import pulled as _pulled
from aicad.kernel.measure.triangles import SLACK as _SLACK, matrix as _matrix
from aicad.kernel.units import fresh, rel, resolve, units as _units_of, view
from aicad.traits import capable, has
from aicad.kernel.common import bnd_box as _box
from aicad.core.vec import dot as _dot
from aicad.hole.screw_fits import ScrewFits
from aicad.core.units import as_mm as _mm

CLEAR = 5.0  # mm: a part taken off travels its own extent plus this (R2 spec §7, a design choice)
STEP = 0.5  # mm: where a moving body's faces touch an obstacle's, the sweep steps this far and cuts
TOUCH = 1e-6  # mm: faces this close touch
STEPS = 2000  # the most steps a sweep takes along touching faces before it calls the way unproved
DEPTH = 3  # rounds of a proposal (R2 spec §7)
# the six axes in the order tried (the checking node's axes): lifted off first, set down last (a design choice)
SIX = ((0.0, 0.0, 1.0), (1.0, 0.0, 0.0), (-1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, -1.0, 0.0), (0.0, 0.0, -1.0))
# what a verified state does not check (a part left holding nothing is not caught in general; the
# part a target screw is driven into is refused, `_needed`)
LIMITS = "straight lines only, rigid parts, no flexing covers, what remains not checked as held"
UP = math.cos(math.pi / 4)  # F1: a contact's normal with z over this points up into the part standing on it
PARALLEL = 1 - 1e-6  # F1: a guide's axis and a direction this close to it (cos) are one line


def _shift(d, t: float) -> gp_Trsf:
    trsf = gp_Trsf()
    trsf.SetTranslation(gp_Vec(*(c * t for c in d)))
    return trsf


@dataclass
class _Body:
    """A unit as a sweep reads it, at the check's position: its `key` (`rel`), the placed unit (`unit`, to name it, or
    `access.DESK`), its `shape` in the world where it stands and its `box`."""

    key: str | None
    unit: object
    shape: object
    box: Bnd_Box
    base: object = None  # GitHub #69: the shape `shape` is a translation or turn of (`trsf`), as the unit keeps it
    trsf: object = None  # a `gp_Trsf`, None: `shape` is `base` (or `base` is None: `shape` itself)
    start: object = None  # GitHub #75: the scene's `_StartOverlap` (what explains an overlap as it stands), else None

    def __post_init__(self):
        self._faces: dict = {}

    def facing(self, d, sign: int) -> list:
        """`_facing(self.shape, d, sign)`, made once per direction."""
        k = (tuple(round(c, 9) for c in d), sign)
        if k not in self._faces:
            self._faces[k] = _facing(self.shape, d, sign)
        return self._faces[k]

    def facing_tree(self, d, sign: int):
        """GitHub #69: `(flags, (rotation, shift))`: `facing(d, sign)`'s faces as flags on the body's mesh
        (`measure.pulled._Facing`), its tree in `base`'s frame and kept on the unit; None when it has no mesh."""
        k = (tuple(round(c, 9) for c in d), sign, "tree")
        if k not in self._faces:
            base = self.shape if self.base is None else self.base
            owner = self if self.unit is None or isinstance(self.unit, str) else self.unit
            index = tuple(i for i, _ in _facing_index(self.shape, d, sign))
            flags = _pulled.mesh(owner, base).facing(index) if index else None
            self._faces[k] = None if flags is None else (flags, (None, None) if self.base is None or self.trsf is None
                                                         else _matrix(self.trsf))
        return self._faces[k]


def _facing(shape, d, sign: int) -> list:
    """The faces of `shape` (with their boxes) whose outward normal has a part along `sign`·`d` somewhere: a plane by
    its normal, a cylinder or a surface of extrusion along `d` never (every normal square to it), any other surface
    always (conservative: more faces can only shorten a step)."""
    return [(face, _box(face)) for _, face in _facing_index(shape, d, sign)]


def _facing_index(shape, d, sign: int) -> list:
    """`_facing`'s faces as `(index, face)`, each face's index its place in `faces_of(shape)`."""
    out = []
    for i, face in enumerate(faces_of(shape)):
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
        out.append((i, face))
    return out


def _compound(shapes):
    from OCP.BRep import BRep_Builder
    from OCP.TopoDS import TopoDS_Compound

    out, builder = TopoDS_Compound(), BRep_Builder()
    builder.MakeCompound(out)
    for s in shapes:
        builder.Add(out, s)
    return out


def _gap(front: list, back: list, d, t: float, corners: tuple | None = None) -> float:
    """The distance between the faces `front` moved `t` along `d` and the faces `back` (each `(face, box)`), the
    pairs whose boxes are further apart than the nearest boxes' distance plus the largest box left out first.
    `corners` (B3, sweep speed): `(_corners(front), _corners(back))`, made once per sweep, from which the pairs near
    enough to matter are found at once (`_near_pairs`)."""
    trsf = _shift(d, t)
    found = _near_pairs(front, back, trsf, corners)
    if found is None:
        moved = [(f, b.Transformed(trsf)) for f, b in front]
        lows = sorted((bx.Distance(by), i, j) for i, (_, bx) in enumerate(moved) for j, (_, by) in enumerate(back))
        if not lows:
            return math.inf
        near = lows[0][0]
        # every pair within the nearest pair's box distance plus a margin: the true nearest pair is among them unless
        # a face is far larger than its neighbours, and the distance below is then measured again without the cut-off
        cut = near + 10.0
        xs = {i for low, i, _ in lows if low <= cut}
        ys = {j for low, _, j in lows if low <= cut}
    elif found is math.inf:
        return math.inf
    else:
        cut, xs, ys = found
    loc = TopLoc_Location(trsf)
    a = _compound(front[i][0].Moved(loc) for i in sorted(xs))
    b = _compound(back[j][0] for j in sorted(ys))
    dist = _extrema(a, b)  # B2: over OCCT's threads
    if not dist.IsDone():
        return 0.0  # unmeasured: step and cut instead
    value = dist.Value()
    if value > cut:  # a pair left out may be nearer: measure them all
        dist = _extrema(_compound(f.Moved(loc) for f, _ in front), _compound(f for f, _ in back))
        value = dist.Value() if dist.IsDone() else 0.0
    return value


_ULP = 1e-6  # mm: far more than two box distances, worked out two ways from the same corners, ever differ by


def _corners(boxed: list) -> tuple | None:
    """`(lo, hi)`, (n, 3) arrays of the corners of the boxes of `boxed` (`(face, box)` items), None when one is void."""
    if any(b.IsVoid() for _, b in boxed):
        return None
    lo, hi = [b.CornerMin() for _, b in boxed], [b.CornerMax() for _, b in boxed]
    return (np.array([[p.X(), p.Y(), p.Z()] for p in lo]).reshape(-1, 3),
            np.array([[p.X(), p.Y(), p.Z()] for p in hi]).reshape(-1, 3))


def _near_pairs(front: list, back: list, trsf, corners: tuple | None):
    """`_gap`'s `(cut, xs, ys)` without reading every pair's boxes one by one (B3): the boxes' distances worked out at
    once from their corners (`corners`; the front's shifted by `trsf`, a translation), which differ from each box's
    own `Bnd_Box.Distance` by rounding alone; then the pairs within `_ULP` of the nearest, and of the cut-off, read
    as `_gap` reads them (`Bnd_Box.Transformed`, `Distance`), so `cut`, `xs` and `ys` are its own. `math.inf` when
    either side has no faces; None when `corners` is None (or holds a void box): read them one by one."""
    if not front or not back:
        return math.inf
    if corners is None or corners[0] is None or corners[1] is None:
        return None
    (fl, fh), (bl, bh) = corners
    v = trsf.TranslationPart()
    v = np.array([v.X(), v.Y(), v.Z()])
    gap = np.maximum(np.maximum(bl[None, :, :] - (fh + v)[:, None, :], (fl + v)[:, None, :] - bh[None, :, :]), 0.0)
    approx = np.sqrt((gap * gap).sum(axis=2))
    moved: dict = {}

    def exact(i: int, j: int) -> float:
        if i not in moved:
            moved[i] = front[i][1].Transformed(trsf)
        return moved[i].Distance(back[j][1])

    near = min(exact(i, j) for i, j in zip(*np.nonzero(approx <= approx.min() + _ULP)))
    cut = near + 10.0
    xs, ys = set(), set()
    for i, j in zip(*np.nonzero(approx <= cut + _ULP)):
        i, j = int(i), int(j)
        if (i not in xs or j not in ys) and exact(i, j) <= cut:
            xs.add(i)
            ys.add(j)
    return cut, xs, ys


def _behind(corners: tuple, d) -> bool:
    """Whether every box of the obstacle's faces facing back (`corners[1]`) lies wholly behind every box of the
    mover's faces facing ahead (`corners[0]`) along `d`, by more than `TOUCH`: moving along `d` only parts them, so
    the walk (`_Travel.run`) would find each gap over `TOUCH` to the end and go clear. The Lego example: a brick
    lifted beside its neighbour 0.2mm off, whose faces facing down all sit below its top, without a distance read."""
    if corners[0] is None or corners[1] is None:
        return False
    (fl, fh), (bl, bh) = corners
    v = np.asarray(d, dtype=float)
    front = np.minimum(fl * v, fh * v).sum(axis=1).min()  # the least any front box reaches along d
    back = np.maximum(bl * v, bh * v).sum(axis=1).max()  # the most any back box reaches
    return bool(back + TOUCH + _ULP < front)


def _overlap(a, b) -> float:
    op = nd_common(a, b)
    if not op.IsDone():
        return math.inf  # a cut that fails proves nothing clear
    return volume_props(op.Shape()).Mass()


def _travel(mover: _Body, other: _Body, d, length: float) -> float | None:
    """How far along `d` (a world unit vector) `mover` goes before it overlaps `other` by more than `BLOCK` more than
    it did as placed, or None when it travels `length` clear (see the module's docstring)."""
    return _Travel(mover, other, d, length).run()


_PAUSED = object()  # `_Travel.run`'s answer when it stopped past `beyond`, its next step not yet taken


class _Travel:
    """`_travel` as a walk that can stop and go on: `run(beyond)` takes the same steps `_travel` takes, in the same
    order, from where it stopped, and stops (`_PAUSED`) once its next step would start past `beyond`; so whatever
    it meets later is past `beyond`. `run()` goes to the end: `_travel`'s answer."""

    def __init__(self, mover: _Body, other: _Body, d, length: float):
        self.mover, self.other, self.d, self.length = mover, other, d, length
        self.t, self.steps, self.start, self.pending = 0.0, 0, None, False
        self.done, self.result = False, None
        self.clear_to, self.unproved = 0.0, math.inf  # GitHub #69: the stretches proved clear, and not (`proved`)
        swept = Bnd_Box()
        swept.Add(mover.box)
        swept.Add(mover.box.Transformed(_shift(d, length)))
        self.front = self.back = self.corners = None
        if swept.IsOut(other.box):
            self._finish()
            return
        reader = mover.start or other.start
        if reader is not None and reader.blocks(mover, other):  # GitHub #75: overlapping as it stands, unexplained
            self.result = 0.0
            self._finish()
            return
        self.front, self.back = mover.facing(d, 1), other.facing(d, -1)
        if not self.front or not self.back:
            self._finish()
            return
        self.corners = (_corners(self.front), _corners(self.back))  # B3: read once per sweep (`_gap`)
        if _behind(self.corners, d):  # its faces ahead can never reach the other's: the walk would go clear
            self._finish()

    def _finish(self):
        """Done: a kept walk keeps only its answer (#69: a plan keeps thousands, each step's bodies and faces else)."""
        self.done = True
        self.mover = self.other = self.front = self.back = self.corners = None

    def proved(self, reach: float) -> bool:
        """GitHub #69: whether the pair is proved on its meshes to stay more than `TOUCH` apart over [0, `reach`]
        (`_pulled_apart`): no step of the walk up to it can cut, so `_sweep` may leave it unread, as `_apart`; proved
        the whole way, the walk is done, clear. A stretch that fails is not tried again, nor any longer one. Read only
        as `_sweep`'s rounds reach the pair, so a unit far along the pull is not meshed for a part stopped short."""
        if reach <= self.clear_to:
            return True
        if reach >= self.unproved or self.front is None:
            return False
        if _pulled_apart(self.mover, self.other, self.d, 0.0, reach):
            self.clear_to = reach
            if reach >= self.length:  # the whole way: the walk's answer
                self._finish()
            return True
        self.unproved = reach
        return False

    def run(self, beyond: float = math.inf):
        if self.done:
            return self.result
        while True:
            if self.pending:  # a step taken to `t`, its cut not yet made
                if self.t > beyond:
                    return _PAUSED
                self.pending = False
                moved = self.mover.shape.Moved(TopLoc_Location(_shift(self.d, self.t)))
                if _overlap(moved, self.other.shape) > self.start + BLOCK or self.steps > STEPS:
                    self.done, self.result = True, self.t
                    self._finish()
                    return self.t
            if not self.t < self.length:
                self._finish()
                return None
            if self.t > beyond:
                return _PAUSED
            gap = _gap(self.front, self.back, self.d, self.t, self.corners)
            if gap > TOUCH:
                self.t += gap
                continue
            if self.start is None:  # the overlap as placed, read only where faces touch
                self.start = _overlap(self.mover.shape, self.other.shape)
            self.t = min(self.t + STEP, self.length)
            self.steps += 1
            self.pending = True


PULL_NEED = TOUCH + 2 * _SLACK  # mm: two facing sets of triangles this far apart are more than `TOUCH` apart in truth


START_TOUCH = 0.01  # mm: tight boxes overlapping no more than this on some axis only touch (`overlaps.TOUCH`)


class _StartOverlap:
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
    Such a pair is walked as before: its overlap as placed is the baseline it may not grow past by `BLOCK`."""

    def __init__(self, node):
        self.node = node
        self._why: dict = {}  # (id(part a), id(part b)) -> True (explained whole), False, or the zones (world)
        self._cut: dict = {}  # the two bodies as placed -> whether they block

    def blocks(self, mover: _Body, other: _Body) -> bool:
        a, b = getattr(mover.unit, "part", None), getattr(other.unit, "part", None)
        if a is None or b is None or mover.key is None or other.key is None or not _tight_overlap(mover, other):
            return False
        key = (_placed_key(mover), _placed_key(other)) if _kept(mover) and _kept(other) else None
        if key is not None and key in self._cut:
            return self._cut[key]
        found = _overlap(mover.shape, other.shape) > BLOCK and not self._explained(mover, other, a, b)
        if key is not None:
            self._cut[key] = found
        return found

    def _explained(self, mover: _Body, other: _Body, a, b) -> bool:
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
        return _left_past(mover.shape, other.shape, zones) <= BLOCK

    def _read(self, a, b):
        from aicad.kernel.overlaps import accepted, explaining, zones_of
        from aicad.kernel.related import relations

        if accepted(self.node, a, b):
            return True
        mine = [r for r in explaining(relations(self.node))
                if (_on_end(a, r.a) and _on_end(b, r.b)) or (_on_end(a, r.b) and _on_end(b, r.a))]
        if not mine:
            return False
        zones, _ = zones_of(mine, a, b)
        return True if zones is None else zones or False


def _on_end(part, end_part) -> bool:
    """Whether `part` is a relation end's part `end_part` or lies below it."""
    return part is end_part or below(end_part, part)


def _left_past(sa, sb, zones) -> float:
    from aicad.kernel.overlaps import left_past

    return left_past(sa, sb, zones)


def _same_move(mover: _Body, other: _Body):
    """The scene's move both bodies share (a `gp_Trsf`), None where neither is moved, False where they differ."""
    if mover.trsf is None and other.trsf is None:
        return None
    if mover.trsf is None or other.trsf is None:
        return False
    va, vb = (tuple(t.Value(i, j) for i in range(1, 4) for j in range(1, 5)) for t in (mover.trsf, other.trsf))
    return mover.trsf if all(abs(x - y) < 1e-9 for x, y in zip(va, vb)) else False


def _tight_overlap(mover: _Body, other: _Body) -> bool:
    """Whether the two bodies' tight boxes overlap by more than `START_TOUCH` on every axis (else they only touch)."""
    (al, ah), (bl, bh) = _tight_box(mover), _tight_box(other)
    return all(min(ah[i], bh[i]) - max(al[i], bl[i]) > START_TOUCH for i in range(3))


def _tight_box(body: _Body) -> tuple:
    """A body's tight box (its geometry, no tolerance) as `(lo, hi)` corners, made once per body."""
    got = body._faces.get("tight")
    if got is None:
        box = Bnd_Box()
        BRepBndLib.AddOptimal_s(body.shape, box, False, False)
        a, b = box.CornerMin(), box.CornerMax()
        got = body._faces["tight"] = ((a.X(), a.Y(), a.Z()), (b.X(), b.Y(), b.Z()))
    return got


def start_overlap(node) -> _StartOverlap:
    """`node`'s `_StartOverlap`, made once (kept on the node; `kernel.units.fresh()` makes it afresh)."""
    found = vars(node).get("_start_overlap")
    if found is None or fresh():
        found = vars(node)["_start_overlap"] = _StartOverlap(node)
    return found


def _pulled_apart(mover: _Body, other: _Body, d, t0: float, t1: float) -> bool:
    """Whether `mover`'s faces facing along `d` (`_facing`), moved by every t in [t0, t1] along `d`, stay more than
    `TOUCH` from `other`'s facing back, proved on their meshes (`measure.pulled.clear`, GitHub #69). Then every gap
    the walk reads over that stretch is more than `TOUCH`: it steps by them, never cuts, and goes clear. False: not
    proved (no mesh, or too near), and the walk is read."""
    front, back = mover.facing_tree(d, 1), other.facing_tree(d, -1)
    if front is None or back is None:
        return False
    return _pulled.clear(front[0], front[1], back[0], back[1], d, t0, t1, PULL_NEED)


@dataclass(frozen=True)
class Off:
    """One part taken off, as verified: its `name` (its path from the checking node), the `screws` holding it
    (`kernel.connections.ScrewConnection`), the `companions` that came off with it (their names), the world `direction` it came
    off along and whether it was `declared` (`out=`), its `travel` (mm)."""

    name: str
    screws: tuple
    companions: tuple
    direction: tuple | None
    declared: bool
    travel: float
    note: str = ""  # instead of a sweep: "already off (...)" (a companion of an earlier part), "off (no body ...)"
    unplaced: int = 0  # its fastening screws whose clearance hole's axis was not found: not reached, said so
    empty: int = 0  # the screw places joining it to what remains that `empty=` leaves empty: not fastening
    guide: str = ""  # F1: the guide it slid along until clear of (its name), when it rides one
    lift: tuple | None = None  # a compound way out: `(world d1, mm)` it was lifted first, `direction` the second leg
    press: object = None  # GitHub #73: a `press.Press`, a part held pressed into its spring while this one came off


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


def _keys(node, part, decl, named: bool = True) -> frozenset:
    """The units' keys `part` (named in `without=`) stands for (`access._left_out`'s, for one part); a tuple of parts
    (a glue-up, taken off as one: `kernel.build_order`) stands for all of theirs. `named` False: a part at any depth
    below `node`, not only a direct child or an export (a build order that opened a sub-assembly vouches for its
    parts: `kernel.build_order`, `resolve(named=False)`)."""
    if isinstance(part, tuple):
        return frozenset().union(*(_keys(node, p, decl, named) for p in part))
    unit = _child(node, part, decl) if named else resolve(node, part, decl, named=False)
    if hasattr(part, "instances"):
        return frozenset(unit.children)
    return frozenset(_leaf_keys(node, part, decl))


def mover_name(node, part) -> str:
    """How a step names its mover: a child's path below `node`, a pattern's name, a glue-up's (a tuple) joined with
    " + "."""
    if isinstance(part, tuple):
        return " + ".join(mover_name(node, p) for p in part)
    return rel(node, part) if not hasattr(part, "instances") else part.name


def _companions(node, g, movers: frozenset, left: frozenset) -> frozenset:
    """The units that come off with `movers`: each jointed to one of them and linked to nothing else that remains
    (`g`, the flat graph), or a key (a trait declaring `goes-with-shaft`, `aicad.traits`: pressed into its shaft, it
    slides through its hub with it), to a fixed point; the clips on any of them, and what rides on them
    (`Assembly.ride`, `_riding`)."""

    found = set()
    while True:
        gone = movers | found
        remaining = [k for k in g.kids if k not in gone and k not in left]
        more = {c for c in remaining if any(g.joined(c, m) for m in gone)
                and ((c in g.kids and capable(g.kids[c].part, "goes-with-shaft"))  # a key goes with its shaft
                     or not any(g.link(c, r) for r in remaining if r != c))}
        if not more:
            break
        found |= more
    gone = movers | found
    every = _units_of(node)
    for key, unit in every.items():
        if has(unit.part, "clip") and key not in left and rel(node, unit.part.host) in gone:
            found.add(key)
    found |= _riding(every, movers | found, left)
    return frozenset(found)


def _riding(every: dict, gone: frozenset, left: frozenset) -> set:
    """The units' keys (`every`: `units`) that ride on those in `gone` (`Assembly.ride`: an O-ring in its piston's
    groove), not in `left`: each a rider's own unit or one below a rider that is a sub-assembly."""
    from aicad.core.part import riders_on

    riders = riders_on(tuple(every[k].part for k in gone if k in every))
    if not riders:
        return set()
    out = set()
    for key, unit in every.items():
        if key in gone or key in left:
            continue
        if any(unit.part is r or below(r, unit.part) for r in riders):
            out.add(key)
    return out


@dataclass(frozen=True)
class MoverGuide:
    """F1: a mover's guide (spec §5's guided way out): `kind` "rail" (a Carriage on its Rail), "screw" (a BallNut on
    its BallScrew), "thread" (a made screw's `Thread` in its tapped hole: unscrewed along it), "rod" (a graph slide:
    a bearing or bore on its rod) or "mesh" (a gear and its mate, `_meshed`: out of mesh along their axes); `axis`
    the guide's line, in the world."""

    mover: str
    guide: str
    axis: tuple
    kind: str
    through: bool = True  # no obstacle along its line (a catalogue pair, or a rail, screw or rod), else one
    bore: tuple | None = None  # a "rod" slide's bore, `(its middle, its length)`: what a part slid out must clear


def _meshed(a, b) -> tuple | None:
    """The common axis (world) of two gears in mesh (each of a trait declaring `mesh-axis`, `aicad.traits`, about its
    own +z): their axes parallel, at their centre distance within two modules (the pitch radii's sum, or a ring's less
    its mate's), neither a herringbone (its halves lock it in mesh) nor a rack. Else None. A helical pair turns as it
    slides; either gear's mate must be free to turn (on its bearings), which the build order assumes."""
    if not (capable(a.part, "mesh-axis") and capable(b.part, "mesh-axis")):
        return None
    sa, sb = getattr(a.part, "spec", None), getattr(b.part, "spec", None)
    if any(getattr(sp, "pitch_d", None) is None or getattr(sp, "herringbone", False) for sp in (sa, sb)):
        return None
    za, zb = _line(a, "mesh"), _line(b, "mesh")
    if abs(_dot(za, zb)) < PARALLEL:
        return None
    pa, pb = _origin(a), _origin(b)
    w = tuple(q - p for p, q in zip(pa, pb))
    along = _dot(w, za)
    apart = math.sqrt(max(0.0, _dot(w, w) - along * along))
    ra, rb = sa.pitch_d.value / 2, sb.pitch_d.value / 2
    want = abs(ra - rb) if (getattr(sa, "internal", False) or getattr(sb, "internal", False)) else ra + rb
    if abs(apart - want) > 2 * max(sa.module.value, sb.module.value):
        return None
    return za


def _origin(unit) -> tuple:
    """A unit's own origin, in the world."""
    place = unit.placement
    if place is None:
        return (0.0, 0.0, 0.0)
    t = place.TranslationPart()
    return (t.X(), t.Y(), t.Z())


def _guide_kind(a, b) -> str | None:
    """"rail" for a rail's runner and its rail, "screw" for a screw's runner and its screw (a carriage and its rail, a
    ball nut and its ball screw: their traits' capabilities, `aicad.traits`; either way round), else None."""
    for one, two, kind in (("rail-runner", "rail-track", "rail"), ("screw-runner", "screw-track", "screw")):
        if (capable(a, one) and capable(b, two)) or (capable(a, two) and capable(b, one)):
            return kind
    return None


def _line(unit, kind) -> tuple:
    """The world line of a guide pair's member `unit`: a rail's or carriage's own +x, a screw's or nut's own +z."""
    v = _turn((1.0, 0.0, 0.0) if kind == "rail" else (0.0, 0.0, 1.0), unit.placement)
    n = math.sqrt(_dot(v, v))
    return tuple(c / n for c in v)


def guides(node, g, movers: frozenset, left: frozenset) -> list:
    """The guides each of `movers` rides that are still in place (not in `movers` or `left`): a Carriage and the Rail
    it is jointed to or seated on (its channel touching it, as the router's are placed by `at_each`), a BallNut and
    its BallScrew (jointed, or the screw in its bore), each either way round (a rail drawn out of a carriage that
    stays slides along it too), their lines parallel; two gears in mesh (`_meshed`); a `Link.slides` pair (the
    slide's own axis)."""
    out = []
    ms = sorted(k for k in movers if k in g.kids)
    lifts = {m for m in ms if _lifts(g, m)}  # W1: what lifts off by a relation rides no bore it merely sits in
    rs, boxes, arrays = g.sorted_boxes()
    for mi, ri in bnd_meeting([g.boxes[m] for m in ms], boxes, arrays):  # M6c: the pairs not IsOut
        m, r = ms[mi], rs[ri]
        if r in movers or r in left:
            continue
        a, b = g.kids[m], g.kids[r]
        kind = _guide_kind(a.part, b.part)
        if kind is not None:
            link = g.link(m, r)
            if not (g.joined(m, r) or link.contacts or touch_of(g, m, r) is not None or slides_of(g, m, r)):
                continue
            axis = _line(b, kind)
            if abs(_dot(axis, _line(a, kind))) < PARALLEL:  # turned across its guide: it rides nothing
                continue
            out.append(MoverGuide(m, r, axis, kind))
            continue
        axis = _meshed(a, b)
        if axis is not None:  # a gear slides out of mesh along its axis, turning (the reducer)
            out.append(MoverGuide(m, r, axis, "mesh"))
            continue
        thread = screwed(node, a, b)
        if thread is not None:  # a made screw in the tapped hole of its thread (a relation): it unscrews along its axis
            out.append(MoverGuide(m, r, thread[0], "thread"))
            continue
        if m in lifts and not g.related(m, r):
            continue
        for slid in slides_of(g, m, r):
            out.append(MoverGuide(m, r, tuple(slid.axis), "rod", _through(a.part, b.part),
                                  (tuple(slid.point), float(slid.length))))
            break
    return out


ROUND_FREE = ("slide", "turn", "screw")  # the kinds' `free` whose pair's rounds the graph's own reading still reads


def touch_of(g, a: str, b: str):
    """W1 (relations spec §5.4): children `a` and `b`'s rod in a bore (`connections.Touch`), what their relations
    say where they have any: a press relation's longest shared round (`Related.rounds`), else the graph's radius-only
    reading for a pair related as a round that moves (`ROUND_FREE`: turns, slides, a thread), else none (a part that
    rests on another, glued, a kit's join: the radii say nothing of it). A pair with no relation: the graph's reading
    (`Link.touch`)."""
    from aicad.kernel.connections import Touch

    related = g.related(a, b)
    if not related:
        return g.link(a, b).touch
    for r, _ in related:
        if r.kind == "press" and r.rounds:
            c = max(r.rounds, key=lambda c: c.hi - c.lo)
            mid = (c.lo + c.hi) / 2
            return Touch(a, b, tuple(p + mid * d for p, d in zip(c.point, c.axis)), tuple(c.axis))
    return g.link(a, b).touch if _round_kind(related) else None


def slides_of(g, a: str, b: str) -> list:
    """W1: children `a` and `b`'s sliding joints (`connections.Slid`): the graph's reading (`Link.slides`), but none
    for a related pair none of whose relations is a round that moves (`ROUND_FREE`): a collet that rests on its stem,
    a pressed pin, a glued dowel slide on nothing."""
    related = g.related(a, b)
    if related and not _round_kind(related):
        return []
    return g.link(a, b).slides


def _round_kind(related) -> bool:
    from aicad.core.relations import KINDS

    return any(KINDS.get(r.kind) is not None and KINDS[r.kind].free in ROUND_FREE for r, _ in related)


def _lifts(g, m: str) -> bool:
    """Whether child `m` lifts off another by a relation (`free` "lift" with its `along`: a collet resting on its
    stem along the radius)."""
    from aicad.core.relations import KINDS

    return any(KINDS.get(r.kind) is not None and KINDS[r.kind].free == "lift" and r.along is not None
               for o in g.related_to(m) for r, _ in g.related(m, o))


def free_ways(g, movers: frozenset, remaining) -> list:
    """W1 (relations spec §5.4, #76.1): the ways the relations of `movers` (children of `g`'s node) with the children
    `remaining` leave them free, world unit vectors, each once, in order: a part that `rests` on another lifts off
    against the relation's `along` (end a; end b leaves along it); one that `slides` or `turns`, or is pressed, along
    the shared round's axis both ways; a thread along its axis both ways, out of the tapped end first (the threaded
    end unscrewed). A relation with no `along` or round gives none (its pair is read as any other)."""
    from aicad.core.relations import KINDS, end_part

    out: list = []

    def add(v):
        n = math.sqrt(_dot(v, v))
        if n < 1e-12:
            return
        v = tuple(c / n for c in v)
        if not any(_dot(v, w) > 1 - 1e-9 for w in out):
            out.append(v)

    rest = set(remaining)
    for m in sorted(k for k in movers if k in g.kids):
        for o in sorted(g.related_to(m)):
            if o not in rest:
                continue
            for r, flipped in g.related(m, o):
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
                    c = max(r.rounds, key=lambda c: c.hi - c.lo)
                    add(tuple(c.axis))
                    add(tuple(-x for x in c.axis))
    return out


def _through(mover, guide) -> bool:
    """Whether `guide` is the same all along a slide's line where `mover` runs (so no obstacle along it): a `Rod`,
    or a `LinearBearing` on its rod. Any other part a slide joins (a slide bore, a pilot boss's hole) may be blind or
    stand across the line past its bore, so it stays an obstacle (its clearance over `TOUCH`: nothing touches)."""
    return capable(guide, "guide-rod") or (capable(guide, "rod-runner") and capable(mover, "guide-rod"))


def supports(node, g, keys: frozenset) -> frozenset:
    """F1 (spec §5's ties): the units in `keys` another unit in `keys` stands on: a contact between them whose normal,
    in `node`'s axes, points up into the stander (z > cos 45°)."""
    place = node.placement
    back = None if place is None else place.Inverted()
    found = set()
    ks = sorted(k for k in keys if k in g.kids)
    for i, j in bnd_meeting([g.boxes[k] for k in ks]):  # M6c: the pairs not IsOut, in the double loop's order
        a, b = ks[i], ks[j]
        for c in g.link(a, b).contacts:
            z = _turn(c.normal, back)[2]  # out of c.a into c.b
            if z > UP:
                found.add(c.a)
            elif z < -UP:
                found.add(c.b)
    return frozenset(found)


def _span(bodies: list, d) -> tuple[float, float]:
    """The least and greatest of `bodies`' boxes along `d`."""
    lo, hi = math.inf, -math.inf
    for m in bodies:
        a, b = m.box.CornerMin(), m.box.CornerMax()
        for x in (a.X(), b.X()):
            for y in (a.Y(), b.Y()):
                for z in (a.Z(), b.Z()):
                    p = _dot((x, y, z), d)
                    lo, hi = min(lo, p), max(hi, p)
    return lo, hi


def _slide_length(mine: list, others: list, ride: list, d) -> float:
    """How far a part riding the guides `ride` is swept along `d` (GitHub #68 O1): past the far end of each guide
    along `d`, + CLEAR. A guide that stands across the line past its bore (a "rod" slide whose guide is not
    `through`: a bolt in a plain clearance hole of a manifold) is cleared at its bore's far end, not its whole body's
    (the rest of it stays an obstacle, swept); any other guide at its body's (a carriage past its rail's end). Where
    it rides no guide along `d`, its own extent + CLEAR, as an unguided part's."""
    along = [gd for gd in ride if abs(_dot(gd.axis, d)) >= PARALLEL]
    if not along:
        return _extent(mine, d) + CLEAR
    low, ends = _span(mine, d)[0], []
    whole = {gd.guide for gd in along if gd.through or gd.bore is None}
    if whole:
        ends.append(_span([b for b in others if b.key in whole], d)[1] if any(b.key in whole for b in others)
                    else -math.inf)
    for gd in along:
        if gd.guide not in whole:
            point, length = gd.bore
            ends.append(_dot(point, d) + length / 2)
    far = max(ends)
    if far == -math.inf:  # no body to clear
        return _extent(mine, d) + CLEAR
    return far - low + CLEAR


def _belts(node) -> frozenset:
    """F1 (Decision 23): the belts' keys below `node`, left out of every sweep as the cables are (fitted last)."""

    return frozenset(k for k, u in _units_of(node).items() if has(u.part, "belt"))


def _holding(g, movers: frozenset, left: frozenset, skip=frozenset()) -> list:
    """The graph's screws with one end in `movers` and the other in what remains (neither left out), but those whose
    ids are in `skip` (the targets': never a part's own fastening screws)."""
    return [s for s in g.all_screws if (s.a in movers) != (s.b in movers)
            and s.a not in left and s.b not in left and id(s) not in skip]


def _target_screws(g, decl) -> list:
    """The graph's screws that `decl`'s targets drive: through a target's clearance hole, or into a target's hole."""
    ids = {id(t) for t in decl.targets}
    paths = {t.path for t in decl.targets if isinstance(getattr(t, "path", None), str)}
    return [s for s in g.all_screws if id(s.through) in ids or id(s.into) in ids
            or s.through.path in paths or s.into.path in paths]


def _needed(node, decl, g=None) -> dict:
    """The units a state may not take off, by key: the part each target screw is driven into (its `Screw.b`) and the
    plies it clamps between (`Screw.clamped`, final review m9: with one off the part it holds sits over a gap), each
    to the words of why (`bracket.screw is driven into`, `bracket.screw clamps`; review T9 I2: with it off the screw
    holds nothing)."""
    g = graph(view(node)) if g is None else g
    out = {}
    for s in _target_screws(g, decl):
        hit = s.through if s.through.path in {getattr(t, "path", None) for t in decl.targets} else s.into
        out.setdefault(s.b, f"{_short(node, hit.path)} is driven into")
        for ply, _ in s.clamped:
            out.setdefault(ply, f"{_short(node, hit.path)} clamps")
    return out


def _empty(s, decl) -> bool:
    """Whether screw `s`'s holes are ones `decl.empty` leaves empty (stuck point 7: a spoilboard's clamp grid)."""
    paths = {h.path for h in getattr(decl, "empty", ())}
    return s.through.path in paths or s.into.path in paths


def never_screwed(empty, declared) -> tuple:
    """The Holes of `empty` (a `reach(empty=)`'s) that no `screw_fits` among `declared` names, through= or into=: a
    clamp grid, no screw ever in it. A hole a `screw_fits` names takes its screws in the finished machine, though a
    reach left it empty at its own step (the router's mains box, its four M5 not yet in while the panel's screws
    are reached): the BOM counts them (the fab pack's `fab_screws.declarations`)."""
    from aicad.hole.kernel.hole_checks import _group

    named = set()
    for d in declared:
        d = d[1] if isinstance(d, tuple) else d
        if isinstance(d, ScrewFits):
            named.add(getattr(d.through, "path", None))
            named.update(getattr(h, "path", None) for h in _group(d.into))
    return tuple(h for h in empty if h.path not in named)


def _short(node, path: str) -> str:
    """A feature's path from the checking node (`bracket.screw`)."""
    root = node.part.path
    return path[len(root) + 1:] if path.startswith(root + ".") else path


def _screw_heads(node, flat, screws, tools=None, profile=None):
    """`(moves, left) -> [_Head]`: the head of each of `screws` (`kernel.connections.ScrewConnection`), where it bears
    (`fab_screws.head_at`: its clearance hole's mouth, or a hole drilled against it its far end), its axis out of the
    part it is driven into, where `moves` puts its part. `tools`: a clearance Holes' path to the
    `(tool, room)` the model's own `reach` drives its screws with."""
    from aicad.kernel.fab_screws import head_at
    from aicad.hole.kernel.hole_checks import _world, hole_axes, screw_mouth

    placed = []
    for s in screws:
        unit = flat.children[s.a]
        got = head_at(unit, s, profile)
        if got is None:
            continue
        point, out = got
        for a in hole_axes(unit, s.through):  # the hole it is in, by name (W3: along a slot too)
            _, into, _ = _world(unit, a)
            if abs(_dot(into, s.axis)) > 0.999 and screw_mouth(unit, a, s.through, s.point) is not None:
                placed.append((a.name(s.through), s.through.path, point, out, s.screw, unit, s.a))
                break

    def heads(moves, left):
        return [_Head(label, group, _move(point, moves.get(key)), _turn(out, moves.get(key)), screw, unit,
                      tool=(tools or {}).get(group, (None, None))[0], room=(tools or {}).get(group, (None, None))[1])
                for label, group, point, out, screw, unit, key in placed]

    heads.paths = {p[0]: p[1] for p in placed}  # each head's label to its clearance Holes' path
    return heads, len(placed)


def _scene_bodies(node, decl, at, left: frozenset) -> tuple[dict, list]:
    """`(moves, bodies)` at `at`: every unit's `_Body` but those in `left` and the cables, and the desk."""
    moves, bands = scene(node, decl, at)
    moves = settled(node, decl, moves, left)  # GitHub #73: what its motions let settle with `left` off
    out = []
    out_ = left | _cables(node, replace(decl, cables=False)) | _belts(node)
    for unit, shape, box, trsf in _bodies(node, moves, bands, out_):
        shape = _envelope(unit, shape)
        placed = shape if trsf is None else shape.Moved(TopLoc_Location(trsf))
        out.append(_Body(unit_key(node, unit), unit, placed, box if trsf is None else box.Transformed(trsf), shape,
                         trsf, start_overlap(node)))
    if decl.desk:
        for unit, shape, box, _ in _desk(node, _feet(node)):
            out.append(_Body(None, unit, shape, box))
    return moves, out


def _candidates(node, g, movers: frozenset, remaining: list, screws: list, declared, guided=None) -> list:
    """The directions a part is tried along, in turn (world unit vectors, each once): `declared` alone, else away from
    what each fastening screw holds it to, away from each contact's other face, then the six axes of the checking
    node. F1: `guided` (its `MoverGuide`s), each guide's axis both ways only. W1 (#76.1): the ways its relations leave
    it free first (`free_ways`), guided or not."""
    if declared is not None:
        return [declared]
    found = free_ways(g, movers, remaining)
    if guided:
        for gd in guided:
            for v in (gd.axis, tuple(-c for c in gd.axis)):
                if not any(_dot(v, w) > 1 - 1e-9 for w in found):
                    found.append(v)
        return found

    def add(v):
        n = math.sqrt(_dot(v, v))
        v = tuple(c / n for c in v)
        if not any(_dot(v, w) > 1 - 1e-9 for w in found):
            found.append(v)

    for s in screws:
        add(tuple(-c for c in s.axis) if s.a in movers else s.axis)
    ms = [m for m in sorted(movers) if m in g.kids]
    if ms:  # M6c: the pairs not IsOut, in the double loop's order
        rs = list(remaining)
        for mi, ri in bnd_meeting([g.boxes[m] for m in ms], [g.boxes[r] for r in rs]):
            m, r = ms[mi], rs[ri]
            for c in g.link(m, r).contacts:
                add(tuple(-x for x in c.normal) if c.a == m else c.normal)
    place = node.placement
    for v in SIX:
        add(_turn(v, place))
    if ms:  # the bike: a shaft through a bore on a tilted axis (a steerer in its head tube) comes out along it, last
        # so a plan the six axes free stays as it was
        for mi, ri in bnd_meeting([g.boxes[m] for m in ms], [g.boxes[r] for r in rs]):
            for axis in _shared_axes(g, ms[mi], rs[ri]):
                add(axis)
                add(tuple(-c for c in axis))
        for m in ms:  # GitHub #68: a part of revolution along its own axis (a tilted valve spring off its seal), last
            axis = _own_axis(g.kids[m])
            if axis is not None:
                add(axis)
                add(tuple(-c for c in axis))
        for mi, ri in bnd_meeting([g.boxes[m] for m in ms], [g.boxes[r] for r in rs]):
            # GitHub #73: a part on one side of a shaft it is held round (a split collet in a tilted valve's groove),
            # out from the shaft's axis through its own middle (`RADIAL`): no other way read finds that one
            touch = touch_of(g, ms[mi], rs[ri])
            if touch is not None and touch.axis is not None:
                lo, hi = g.boxes[ms[mi]].CornerMin(), g.boxes[ms[mi]].CornerMax()
                v = tuple((a + b) / 2 - p for a, b, p in zip((lo.X(), lo.Y(), lo.Z()), (hi.X(), hi.Y(), hi.Z()),
                                                              touch.point))
                v = tuple(c - _dot(v, touch.axis) * x for c, x in zip(v, touch.axis))
                if _dot(v, v) > RADIAL ** 2:
                    add(v)
    return found


def _among(v, ways) -> bool:
    """Whether direction `v` is one of `ways` (unit vectors)."""
    return any(_dot(v, w) > 1 - 1e-9 for w in ways)


def _own_axis(unit) -> tuple | None:
    """The world axis a unit is a body of revolution about (GitHub #68): its `sweep_tube`'s (its own +z), else the one
    axis every round face of its shape shares (coaxial within `_COAX`), else None. Read once and kept on the unit."""
    if "_own_axis" in unit.__dict__:
        return unit.__dict__["_own_axis"]
    out = None
    if callable(optional(unit.part, "sweep_tube")):
        out = _turn((0.0, 0.0, 1.0), unit.placement)
    else:
        faces = list(_round_faces(unit.shape)) if unit.solids() else []
        if faces:
            o0, d0 = faces[0][0], faces[0][1]
            same = True
            for o, d, *_ in faces[1:]:
                v = o - o0
                if abs(float(d @ d0)) < _COAX_COS or np.linalg.norm(v - (v @ d0) * d0) > _COAX:
                    same = False
                    break
            if same:
                out = tuple(float(c) for c in d0)
    if out is not None:
        n = math.sqrt(_dot(out, out))
        out = tuple(c / n for c in out)
    unit.__dict__["_own_axis"] = out
    return out


def _shared_axes(g, a: str, b: str) -> list:
    """The axes (world unit vectors) on which a cylinder of child `a` and one of child `b` lie, overlapping along it,
    whatever their radii (`connections._overlaps`): each child's cylinders read once per graph."""
    cache = g.__dict__.setdefault("_rounds", {})
    for k in (a, b):
        if k not in cache:
            cache[k] = _round_faces(g.kids[k].shape)
    out = []
    for oa, da, _, (a0, a1) in cache[a]:
        for ob, db, _, (b0, b1) in cache[b]:
            cos = float(da @ db)
            if abs(cos) < _COAX_COS:
                continue
            v = ob - oa
            if np.linalg.norm(v - (v @ da) * da) > _COAX:
                continue
            t = float(v @ da)
            c0, c1 = sorted((t + b0 * cos, t + b1 * cos))
            if min(a1, c1) - max(a0, c0) > _COAX:
                out.append(tuple(float(c) for c in da))
    return out


def _sweep(movers: list, others: list, d, length: float, walks: dict | None = None):
    """The first obstacle `movers` (`_Body`s) meet going `length` along `d`, `(where, mover, obstacle)`, or None: the
    least of each pair's `_travel`, the first pair (movers, then others, in order) on a tie. Every pair is walked
    together, as far as `reach` (1mm, then 4 times as far each round): the first round in which any pair meets its
    obstacle holds the answer, as every other pair has met nothing short of `reach`. So a pair sliding along faces it
    touches (a rail on its bed, stepped and cut) is walked only as far as the nearest obstacle, not to its end.

    `walks` (a build order's, GitHub #69): each pair's walk kept by its two units as placed, `d` and `length`, so a
    later sweep of the same pair the same way (the next step's try, a re-plan's, the order's verification) goes on
    from where this one left it. A walk's steps do not depend on when it is read (`_Travel`), so the answer is the
    same."""
    pairs = [(m, o, _walk(m, o, d, length, walks)) for m in movers for o in others]
    return _first(pairs, d)


def _walk(mover: _Body, other: _Body, d, length: float, walks: dict | None) -> "_Travel":
    """`_Travel(mover, other, d, length)`, or the one `walks` keeps for that pair, that way and length."""
    if walks is None or not (_kept(mover) and _kept(other)):
        return _Travel(mover, other, d, length)
    key = (_placed_key(mover), _placed_key(other), tuple(float(c) for c in d), float(length))
    found = walks.get(key)
    if found is None:
        found = walks[key] = _Travel(mover, other, d, length)
    return found


def _kept(body: _Body) -> bool:
    return body.unit is not None and not isinstance(body.unit, str) and body.base is not None


def _placed_key(body: _Body) -> tuple:
    """A body's unit, its shape as the unit keeps it and where it stands (`trsf`'s values): two bodies with the same
    are the same solid in the same place. The ids stay good while a walk keeping the body is kept."""
    trsf = None if body.trsf is None else tuple(body.trsf.Value(i, j) for i in range(1, 4) for j in range(1, 5))
    return id(body.unit), id(body.base), trsf


def _first(walks: list, d):
    """`_sweep`'s rounds over `walks` (`(mover, other, _Travel)`, in order, along `d`). A kept walk may have gone
    past `reach` in an earlier sweep: what it met there waits for the round that reaches it, as a fresh walk's would."""
    reach = 1.0
    while walks:
        first, going = None, []
        for m, o, w in walks:
            if w.done and w.result is None:  # clear to its end
                continue
            if not w.done and (_apart(m, o, d, reach + STEP) or w.proved(min(reach + STEP, w.length))):
                # GitHub #48: it meets nothing short of `reach`, so its walk waits, unread (the engine's crank: a few
                # of its 400 pairs read); #69: so too where its meshes prove it
                going.append((m, o, w))
                continue
            hit = w.run(reach)
            if hit is _PAUSED or (hit is not None and hit > reach):
                going.append((m, o, w))
            elif hit is not None and (first is None or hit < first[0]):
                first = (hit, m, o)
                if hit <= min(STEP, w.length):  # GitHub #69: no walk meets sooner (its first cut is a step out), and
                    return first  # a tie keeps the first pair: the pairs after it are not read
        if first is not None:
            return first
        walks = going
        reach *= 4.0
    return None


def _apart(mover: _Body, other: _Body, d, reach: float) -> bool:
    """Whether `mover`'s box, swept `reach` along `d`, is clear of `other`'s: no step of their walk up to `reach` can
    overlap (`_sweep` leaves that walk where it stands until `reach` grows; its answer is the same)."""
    swept = Bnd_Box()
    swept.Add(mover.box)
    swept.Add(mover.box.Transformed(_shift(d, reach)))
    return swept.IsOut(other.box)


LIFT_MIN = 1.0  # mm: a first leg shorter than this lifts nothing past what it stands in
LIFT_BACK = 0.1  # mm: a first leg stops this short of its last clear step (a sweep's hit is a `STEP` past it)
ACROSS = 1e-6  # |cos| at most: a second leg square to the first
RADIAL = 0.5  # mm: a part's middle this far off a shaft it is held round is on one side of it (`_candidates`)


def _moved(body: _Body, d, t: float) -> _Body:
    """`body` moved `t` along `d` (a sweep's second leg starts from there)."""
    move = _shift(d, t)
    base = body.shape if body.base is None else body.base
    trsf = move if body.base is None or body.trsf is None else move.Multiplied(body.trsf)
    return _Body(body.key, body.unit, body.shape.Moved(TopLoc_Location(move)), body.box.Transformed(move), base, trsf,
                 body.start)


def _two_legs(mine: list, others: list, tried: list, ways: list):
    """A compound way out where no straight one is clear: `(d1, lift, d2, length)`, the movers `mine` lifted `lift`
    along `d1` (to its straight sweep's last clear step, `tried`'s `(d, (where, mover, obstacle))`, `LIFT_BACK` short)
    then slid clear along `d2` (one of `ways`, square to `d1`), past `others`; else None. A cover lifted off its
    pins, then slid out from under a ledge; a wheel lifted out of its seat, then out sideways."""
    seen = set()
    for d1, (where, _, _) in tried:
        k = tuple(round(c, 6) for c in d1)
        lift = where - STEP - LIFT_BACK
        if k in seen or lift < LIFT_MIN:
            continue
        seen.add(k)
        up = [_moved(b, d1, lift) for b in mine]
        for d2 in ways:
            if abs(_dot(d1, d2)) > ACROSS:
                continue
            length = _extent(up, d2) + CLEAR
            if _sweep(up, others, d2, length) is None:
                return d1, lift, d2, length
    return None


def _extent(movers: list, d) -> float:
    lo, hi = _span(movers, d)
    return hi - lo


def _names(keys) -> str:
    return ", ".join(sorted(keys))


def _local(node, d) -> tuple:
    """World vector `d` in `node`'s own axes (its world placement undone)."""
    place = node.placement
    return _turn(d, None if place is None else place.Inverted())


def _local_way(node, d) -> str:
    return _direction_text(_local(node, d))


def left_of(node, decl) -> frozenset:
    """The units' keys `verify` leaves out once every part of `decl.without` is off, companions too (its `Verdict.left`
    when it passes), without verifying anything: `reach` at fast (check levels) reads the screws with these off, so a
    block it finds is one heavy (the state verified, then the same screws read) finds too."""
    g = graph(view(node))
    left: frozenset = frozenset()
    for part in decl.without:
        movers = _keys(node, part, decl)
        if movers and movers <= left:
            continue
        left = left | movers | _companions(node, g, movers, left)
    return left


def verify(node, decl, profile, order=None, out=None, fixes: bool = True, tools=None, compound: bool = False,
           named: bool = True, walks: dict | None = None) -> Verdict:
    """The state `order` (the parts taken off, in order; None: `decl.without`) verified at `decl.at` (each of
    `any_of`'s positions), `out` the declared directions (`[(part, vector in node's axes)]`; None: `decl.out`). A part
    a target screw is driven into is refused (`bad-check-args`, `_needed`). `fixes`: a failure's fix is searched and
    verified (`_settle`: the parts in the way taken off first, a declared way dropped), else only named (a search's
    own trials). `tools` (build_order's): a Holes' path to the `(tool, room)` its screws are driven with
    (`_screw_heads`). `compound` (build_order's, when its plan needed one): a part with no straight way out may come
    off in two legs (`_two_legs`). `named` False (build_order's, when it opened a sub-assembly): `order` may name
    parts at any depth (`_keys`). `walks` (build_order's): the sweeps' walks its plan kept (`_sweep`)."""
    order = list(decl.without) if order is None else list(order)
    outs = list(decl.out if out is None else out)
    declared = {id(p): v for p, v in outs}
    flat = view(node)
    g = graph(flat)
    positions = _positions(decl)
    needed = _needed(node, decl, g)
    skip = frozenset(id(s) for s in _target_screws(g, decl))
    where = "" if decl.at is None else f" at {decl.at.label}"
    left: frozenset = frozenset()
    offs = []

    def fail(i, message, code, keys=()):
        return Verdict(tuple(offs), _result(node, decl, FAIL, message, Quantity(0.0, "volume"),
                                            Quantity(0.0, "volume"), code=code), i, tuple(keys))

    def search(keys, i, trial_decl=None, trial_outs=None):
        """The whole state that passes with the parts for `keys` taken off before the `i`th (None: as it is), or
        None; only when `fixes`."""
        if not fixes:
            return None
        found = _settle(node, decl if trial_decl is None else trial_decl, profile, order,
                        outs if trial_outs is None else trial_outs, keys, i)
        return None if found is None else _offer_text(node, decl, *found)

    for i, part in enumerate(order):
        name = mover_name(node, part)
        movers = _keys(node, part, decl, named)
        if movers and movers <= left:  # it came off with an earlier part (a companion): nothing more to do
            offs.append(Off(name, (), (), None, False, 0.0, note="already off (it came off with an earlier part)"))
            continue
        comps = _companions(node, g, movers, left)
        gone = movers | comps
        for key in sorted(k for k in gone if k in needed):
            via = "" if key == name else f" (and with it {key})"
            raise ModelError(f"reach without= takes off {name}{via}, which {needed[key]}: the screw "
                             f"would hold nothing; leave {name} in (take off only the parts in the tool's way)",
                             path=node.part.path, code="bad-check-args", source=decl.source)
        screws = _holding(g, gone, left, skip)
        emptied = [s for s in screws if _empty(s, decl)]  # stuck point 7: holes no screw is in at this step
        screws = [s for s in screws if not _empty(s, decl)]
        unplaced = 0
        # its own screws, with the earlier parts off and it in place: each in one position at least
        if screws:
            heads, count = _screw_heads(node, flat, screws, tools, profile)
            unplaced = len(screws) - count
            blocked, broke = None, None
            for at in positions:
                one = _reach(node, replace(decl, at=at, tool=None, room=None), profile, brief=True,
                             left=left | _cables(node, decl), heads=heads)
                if one.blocked is None:  # a belt cannot run there: it measures nothing
                    broke = broke or one.result
                    continue
                blocked = dict(one.keys) if blocked is None else {k: v for k, v in blocked.items() if k in one.keys}
                if not blocked:
                    break
            if blocked is None and broke is not None:  # unmeasured in every position
                return fail(i, f"{name} cannot come off{where}: its own screws could not be measured in any position "
                               f"({broke.message})", broke.code)
            if blocked:
                label, key = next(iter(blocked.items()))
                more = f" ({len(blocked) - 1} more)" if len(blocked) > 1 else ""
                by = "the desk under the feet" if key is None else key
                if key is None:
                    fix = "drive it from above, or at the bench (desk=False)"
                elif key in gone:  # its own unit over it: another position, or the screw driven before that unit
                    fix = (f"{key} comes off with it: check the state where {key} stands clear (at=any_of([...]) of "
                           f"its positions), or drive the screw before {key} goes on")
                    key = None
                else:
                    fix = (f"take {by} off before it (without=[..., {_paste(node, key, decl)}, "
                           f"{_paste_part(node, part)}])")
                    if fixes:
                        found = search([key], i)
                        fix = (f"{fix}; {found}" if found else f"none found: no state taking parts off first clears "
                               f"it (to {DEPTH} rounds); move {by} clear of the screw, or drive the screw before {by} "
                               f"goes on")
                holes = heads.paths.get(label)
                if holes is not None:  # after-probe stuck point 7: a clamp grid's holes are no fastening
                    fix += (f"; or, where no screw is in {_short(node, holes)} at this step (a clamp grid, spare "
                            f"holes), say so: reach(..., empty=[self.{_short(node, holes)}])")
                message = (f"{name} cannot come off{where}: its own screw {label} is blocked by {by}{more}; "
                           f"fix: {fix}; "
                           f"the parts taken off before it: {', '.join(o.name for o in offs) or 'none'}")
                return fail(i, message, "tool-blocked", () if key is None else (key,))
        # its straight way out, at the first position it clears in
        way = declared.get(id(part))
        tried = []
        clear, note, broke, lift, press = None, "", None, None, None
        for at in positions:
            try:
                moves, bodies = _scene_bodies(node, decl, at, left)
            except _BandBroken as err:
                broke = broke or err
                continue
            mine = [b for b in bodies if b.key in gone]
            others = [b for b in bodies if b.key not in gone]
            if not mine:  # nothing of it has a body: nothing to sweep
                clear, note = (None, 0.0, ""), "off (no body to sweep)"
                break
            remaining = [k for k in g.kids if k not in gone and k not in left]
            world = None if way is None else _turn(way, node.placement)
            ride = guides(node, g, gone, left)
            ways = _candidates(node, g, gone, remaining, screws, world, guided=ride)
            frees = free_ways(g, gone, remaining)
            plans = []
            for d in ways:
                # F1: along a guide it rides, until clear of the guide's end, the guide no obstacle along its line
                along = {gd.guide for gd in ride if abs(_dot(gd.axis, d)) >= PARALLEL}
                length = _slide_length(mine, others, ride, d)
                free = {gd.guide for gd in ride if abs(_dot(gd.axis, d)) >= PARALLEL and gd.through}  # a bore stays
                plans.append((d, length, [b for b in others if b.key not in free], _names(along)))
            if ride and world is None:  # the ways its relations leave it free first, then the shorter slide
                plans.sort(key=lambda p: (not _among(p[0], frees), p[1]))
            here = []
            for d, length, past, along in plans:
                hit = _sweep(mine, past, d, length, walks)
                if hit is None:
                    clear = (d, length, along)
                    break
                here.append((d, hit))
            tried += here
            if clear is None and compound and not ride and way is None:
                two = _two_legs(mine, others, here, ways)
                if two is not None:
                    d1, h, d, length = two
                    clear, lift = (d, length, ""), (d1, h)
            if clear is None and compound and not ride and way is None:
                from aicad.kernel.press import pressed

                got = pressed(mine, others, here, plans)
                if got is not None:
                    press, d, length, lift = got
                    clear = (d, length, "")
            if clear is not None:
                break
        if clear is None and not tried and broke is not None:
            return fail(i, f"{name}'s way out could not be measured in any position ({broke.message})", broke.code)
        if clear is None:
            seen, said, keys, past_names, desk = set(), [], [], [], False
            for d, (where_, m, o) in tried:
                text = _local_way(node, d)
                if text in seen:
                    continue
                seen.add(text)
                past = "the desk under the feet" if o.unit is DESK else _name(o.unit)
                said.append(f"{text} past {past} after {where_:.1f}mm")
                desk = desk or o.unit is DESK
                if o.key is not None and o.key not in keys:
                    keys.append(o.key)
                    past_names.append(past)
            told = "the way declared" if way is not None else "no straight way"
            found = search(keys, i)  # what is in its way taken off first, as declared
            if found is None and way is not None:  # its own way may be clear: the declaration dropped
                found = search(None, None, trial_outs=[(p, v) for p, v in outs if p is not part])
            if found is None and desk and decl.desk:
                found = search(keys or None, i, trial_decl=replace(decl, desk=False))
            if found is None:
                change = f" (move or cut {', '.join(past_names)})" if past_names else ""
                found = (f"none found: no state taking parts off first clears it (to {DEPTH} rounds); open a "
                         f"straight way out for {name}{change}")
            limits = "" if found.endswith(f"checked: {LIMITS}") else f"; checked: {LIMITS}"  # an offer says it
            message = f"{name} has {told} out: it comes off " + "; ".join(said) + f"; fix: {found}{limits}"
            return fail(i, message, "no-straight-escape", keys)
        d, length, along = clear
        offs.append(Off(name, tuple(screws), tuple(sorted(comps)), d, way is not None, length, note, unplaced,
                        len(emptied), along, lift, press))
        left = left | gone
    return Verdict(tuple(offs), left=left)


def _paste_part(node, part) -> str:
    """How the checking node's build() names `part` (`self.lid`, `self.x.z`); a glue-up's (a tuple) parts each."""
    from aicad.core.part import one_level

    if isinstance(part, tuple):
        return ", ".join(_paste_part(node, p) for p in part)

    if part.owner is node.part:
        return f"self.{part.name}"
    return one_level(node.part, part) or f"self.{rel(node, part)}"


def _paste(node, key, decl) -> str:
    """How a fix names the part to take off for the unit `key`: the shallowest that holds no target of `decl`
    (`_removable`, as a proposal takes it: review T9 minor)."""
    part = _removable(node, key, decl)
    return f"self.{key}" if part is None else _paste_part(node, part)


def _way_text(v) -> str:
    """A declared direction as `out=` takes it: `"+z"`, or `(x, y, z)`."""
    for k in range(3):
        if abs(abs(v[k]) - 1.0) < 1e-9:
            return f"\"{'+' if v[k] > 0 else '-'}{'xyz'[k]}\""
    return "(" + ", ".join(f"{round(c, 6) + 0.0:g}" for c in v) + ")"


def words(node, offs, brief: bool = False) -> str:
    """A pass's words for its verified state: each part, its screws, its way out and what came with it; `brief`: as a
    proposal names it, `lid (its 2 M3 reached; along +z)` each."""
    from aicad.hole.checks import size_name

    out = []
    for i, o in enumerate(offs):
        first = " first" if i == 0 else ""
        if o.note:
            out.append(f"{o.name} ({o.note})" if brief else f"{o.name} {o.note}")
            continue
        sizes = {}
        for s in o.screws:
            sizes[size_name(s.screw)] = sizes.get(size_name(s.screw), 0) + 1
        held = ", ".join(f"{n} {k}" for k, n in sizes.items())
        screws = f"its {held} reached" if held else "no screw holds it"
        if o.empty:
            screws += f", {o.empty} hole{'s' if o.empty > 1 else ''} left empty (empty=)"
        if o.unplaced:  # a screw not placed as a head was not reached; never counted as one
            screws = (f"its {held}: {len(o.screws) - o.unplaced} reached, {o.unplaced} unchecked (its clearance "
                      f"hole's axis not found)")
        how = "declared" if o.declared else "clear"
        if o.guide:  # F1: slid along its guide until clear of its end
            how = f"declared, clear of {o.guide}" if o.declared else f"clear of {o.guide}"
        came = f", {', '.join(o.companions)} with it (joint() alone)" if o.companions else ""
        if brief:
            out.append(f"{o.name} ({screws}; along {_local_way(node, o.direction)}{came})")
            continue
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
    shallowest that holds no target (`decl`; () none), nor a unit a target screw is driven into (`_needed`), and that
    the node can name (a direct child, or exported up to one); None when there is none."""
    from aicad.core.part import export_gap

    found = _units_of(node).get(key)
    if found is None:
        return None
    needed = [_units_of(node).get(k) for k in _needed(node, decl)] if decl else []
    chain, p = [], found.part
    while p is not None and p is not node.part:
        chain.append(p)
        p = p.owner
    for cand in reversed(chain):
        if decl and _holds_target(cand, decl):
            continue
        if any(u is not None and (u.part is cand or below(cand, u.part)) for u in needed):
            continue
        pattern = getattr(cand, "_pattern", None)
        if cand.owner is node.part or (not export_gap(node.part, cand) and pattern is None):
            return cand
    return None


def blockers(node, decl, profile, left=None) -> list | None:
    """The units' keys in the way of the targets' screws (each blocked in every position it is measured in), `left`
    the units off (None: `without=`'s): [] when every target is reached (as `measure_reach` reaches them), None when
    one cannot be by taking parts off (the desk alone in its way, or no position measured: review T9 I1)."""
    found: dict = {}
    common, measured = None, False
    left = None if left is None else left | _cables(node, decl)
    for at in _positions(decl):
        one = _reach(node, replace(decl, at=at), profile, brief=True, left=left)
        if one.blocked is None:  # a belt cannot run there: it clears nothing
            continue
        measured = True
        common = set(one.keys) if common is None else common & set(one.keys)
        for label, key in one.keys.items():
            found.setdefault(label, []).append(key)
    if not measured:
        return None
    keys = []
    for label in sorted(common):
        named = [k for k in found[label] if k is not None]
        if not named:  # the desk in its way wherever it is blocked: nothing to take off
            return None
        keys.extend(named)
    return list(dict.fromkeys(keys))


def _settle(node, decl, profile, order, outs, keys, at):
    """The state that passes, `(declaration, verdict)`, or None: `order` (the parts off) with the parts for `keys`
    (None: none) taken off before its `at`th (None: last), then whatever blocks a removal taken off before it and
    whatever is still in the targets' way after, `DEPTH` rounds; `outs` the declared ways (each kept while its part
    is off). Offered only once `verify` and the targets pass (`blockers` []), so the greedy search stays sound."""
    order = list(order)

    def take(keys, at) -> bool:
        added = False
        for key in keys:
            part = _removable(node, key, decl)
            if part is None:
                continue
            now = next((j for j, p in enumerate(order) if p is part), None)
            if now is not None:
                if at is None or now < at:
                    continue
                order.pop(now)  # listed after the part it must come off before: moved before it
            if at is None:
                order.append(part)
            else:
                order.insert(at, part)
                at += 1
            added = True
        return added

    if keys is not None and not take(keys, at):
        return None
    for _ in range(DEPTH):
        trial = replace(decl, without=tuple(order), out=tuple((p, v) for p, v in outs if any(p is q for q in order)))
        try:
            verdict = verify(node, trial, profile, fixes=False)
        except ModelError as err:  # a state that takes off what a target screw needs: never offered
            if err.code == "bad-check-args":
                return None
            raise
        if verdict.ok:
            still = blockers(node, trial, profile, verdict.left)
            if still == []:
                return trial, verdict
            if not still or not take(still, None):
                return None
            continue
        if not verdict.blockers or not take(verdict.blockers, verdict.index):
            return None
    return None


def _offer_text(node, decl, trial, verdict) -> str:
    """`reach(..., without=[...]) clears it, verified: ... off first`, pasteable: the `...` is `decl`'s other
    arguments; `out=` and `desk=` printed where `trial` changes them."""
    names = ", ".join(_paste_part(node, p) for p in trial.without)
    extra = ""
    if tuple(trial.out) != tuple(decl.out):
        extra += ", out=" + ("{" + ", ".join(f"{_paste_part(node, p)}: {_way_text(v)}" for p, v in trial.out) + "}"
                             if trial.out else "None")
    if trial.desk != decl.desk:
        extra += f", desk={trial.desk}"
    said = words(node, verdict.offs, brief=True)
    # an offer is a verified state; it says what that does not check, as the verified text does
    return f"reach(..., without=[{names}]{extra}) clears it, verified: {said} off first; checked: {LIMITS}"


def propose(node, decl, profile, left=None) -> str | None:
    """The state to offer for a failing `reach` (see the module's docstring), `left` the units off in its verified
    state (its companions too; None: `without=`'s): `"reach(..., without=[...]) clears it, verified: ..."`, or None
    when none passes within `DEPTH` rounds, or the targets cannot be cleared by taking parts off (the desk)."""
    keys = blockers(node, decl, profile, left)
    if not keys:
        return None
    found = _settle(node, decl, profile, decl.without, decl.out, keys, None)
    return None if found is None else _offer_text(node, decl, *found)
