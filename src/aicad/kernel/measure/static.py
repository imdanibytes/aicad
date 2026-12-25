"""The geometric checks on the parts as placed or modelled (`aicad.kernel.measure`): `StackCheck`, `min_wall`,
`max_overhang`, `no_interference` (its overlap and the faces bounding it), `gap` (to a face, a datum or a frame port),
`smooth` and `fits`."""

import math
from dataclasses import dataclass
from typing import NamedTuple

from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakeVertex
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.collections import IndexedMap_TopoDS_Shape_TopTools_ShapeMapHasher as ShapeMap
from OCP.gp import gp_Pln, gp_Pnt
from OCP.TopAbs import TopAbs_FACE
from OCP.TopExp import TopExp
from OCP.TopLoc import TopLoc_Location

from aicad.kernel.nondestructive import nd_common, nd_cut
from aicad.checks import FAIL, PASS, CheckResult, Fits, Gap, MaxOverhang, MinWall, NoInterference, Smooth, StackCheck
from aicad.core.datums import Datum, DatumRef
from aicad.core.foretold import Foretold
from aicad.core.graph import EncapsulationError, ModelError, Ref
from aicad.core.part import PartPattern, Port
from aicad.core.vec import dot
from aicad.core.units import Bound, Quantity, mm
from aicad.diagnostics import coord_text
from aicad.errors import AicadError
from aicad.kernel.cnc_brep import normal_at
from aicad.kernel.evaluate import Built, port_frame
from aicad.kernel.units import resolve
from aicad.kernel.history import shapes_of
from aicad.kernel.mass import nodes as _walk
from aicad.kernel.faces import FaceKey, centroid, faces_of, is_planar, plane_normal, solids_of, volume_props
from aicad.kernel.print_lints import OVERHANG_MARGIN, overhangs, thin_walls
from aicad.kernel.lint_common import face_sources, _is_bridge_layer, _is_clamp_tooth, _is_clip_face, tight_bounds
from aicad.process import print_direction_of, print_setting, printer_settings
from aicad.profile import Profile
from aicad.refs.tags import face_label, most_specific
from aicad.traits import has
from aicad.kernel.measure.base import (TOUCH_EPS, _in_frame_of, _local_bodies, local_text,
                                       _measured, _mm_text, placed_bodies, check_result, _shape, units_of)
from aicad.kernel.measure.across import FACING, across, closed_sides, vertex_at
from aicad.kernel.common import compound
from aicad.kernel.measure.distance import unit_common, _loose_box, pairs_between, _solutions


def _stack_check(node: Built, decl: StackCheck, placed: Built) -> CheckResult:
    """Each unit of `placed` (a pattern's instances) spans its level along the stack's axis within `tol` (or,
    `within`, lies inside it), its tight bounds read in the checking part's frame; a failure names both ends of the first unit off its level,
    located at the middle of its failing end."""
    i = "xyz".index(decl.stack.axis)
    bottom, top = decl.stack[decl.layer]
    want_lo, want_hi, tol = bottom.value, top.value, decl.tol.value
    level = f"{_mm_text(want_lo)}..{_mm_text(want_hi)}mm"
    spans = []
    for unit in units_of(placed):
        b = tight_bounds(_in_frame_of(node, _shape(unit)))
        lo, hi = b[i], b[i + 3]
        problems = []
        miss_lo, miss_hi = lo - want_lo, hi - want_hi
        if lo < want_lo - tol - TOUCH_EPS:
            problems.append(f"{_mm_text(want_lo - lo)}mm below its bottom")
        elif lo > want_lo + tol + TOUCH_EPS and not decl.within:
            problems.append(f"{_mm_text(lo - want_lo)}mm above its bottom")
        if hi > want_hi + tol + TOUCH_EPS:
            problems.append(f"{_mm_text(hi - want_hi)}mm proud of its top")
        elif hi < want_hi - tol - TOUCH_EPS and not decl.within:
            problems.append(f"{_mm_text(want_hi - hi)}mm short of its top")
        centre = [(b[k] + b[k + 3]) / 2 for k in range(3)]
        if problems:
            centre[i] = hi if problems[-1].endswith("top") else lo
        name = unit.part.path.removeprefix(f"{node.part.path}.")
        fix = ""
        if problems and decl.within:
            thick, room = hi - lo, want_hi - want_lo
            if thick <= room + tol + TOUCH_EPS:  # it fits: move it in
                fix = f"; move {name} by {_mm_text(want_lo - lo if lo < want_lo else want_hi - hi)}mm along " \
                      f"{decl.stack.axis}"
            else:
                fix = (f"; its thickness is {_mm_text(thick)}mm, more than the level's {_mm_text(room)}mm: change "
                       f"the level (levels.with_({decl.layer}={_mm_text(thick)}*mm)) or the part")
        elif problems:
            if abs(miss_lo - miss_hi) <= tol + TOUCH_EPS:  # as thick as its level, only offset: move it
                fix = f"; move {name} by {_mm_text((miss_lo + miss_hi) / -2)}mm along {decl.stack.axis}"
            else:
                thick = _mm_text(hi - lo)
                fix = (f"; its thickness is {thick}mm, the level's {_mm_text(want_hi - want_lo)}mm: change the "
                       f"level (levels.with_({decl.layer}={thick}*mm)) or the part")
        span = f"{name} spans {decl.stack.axis} {_mm_text(lo)}..{_mm_text(hi)}mm"
        spans.append((span, problems, fix, (lo * mm, hi * mm), node.to_world(tuple(centre))))
    failing = next((s for s in spans if s[1]), None)
    span, problems, fix, measured, location = failing if failing is not None else spans[-1]
    if failing is not None:
        must = ", and it must lie within it" if decl.within else ""
        return check_result(node, decl, FAIL, f"{span}, its level is {level}{must}: {' and '.join(problems)}{fix}",
                       measured, (bottom, top), location=location)
    passed = f"within its level {level}" if decl.within else "its level"
    return check_result(node, decl, PASS, f"{span}, {passed}", measured, (bottom, top), location=location)


# --- min_wall / max_overhang ---------------------------------------------------------


def _covered(flags, faces, on) -> bool:
    """Whether the wall between `faces` belongs to `on` (a `min_wall(on=)`
    target): every face's flag (the tag of the feature latest in the
    timeline among its tags, `face_sources`' `flags`; for a face a cut
    made, the cut's too, either covering, `FlagSets`) is `on` or inside
    it. It is the reading `allow("thin-wall", on=)` gives the same wall, so
    the two agree. Both faces must be `on`'s: a lip stood flush on a wall's
    inner face merges with it, and the wall under it (the body's outer face
    to that merged face) stays with the plain `min_wall()`."""
    from aicad.core.part_joints import allow_covers

    found = flags(*faces)
    targets = on if isinstance(on, tuple) else (on,)
    return bool(found) and all(any(allow_covers(x, tag) for x in targets) for tag in found)


_RAY_REACH = 2.0  # a plain min_wall's rays read curved and slanted walls up to this many times its limit


def _min_wall(node: Built, decl: MinWall, profile: Profile, narrow: list | None = None) -> CheckResult:
    """The thinnest wall of every body in the subtree, as modelled (any
    thickness, so a passing check still reports it). No wall found (no
    opposite flat faces) passes with nothing measured; with `on`, it fails
    (nothing was measured on it, final review B-M3). With `on`, only the
    walls both of whose faces are its (`_covered`); without, the walls a
    sibling `min_wall(on=)` covers are left to it."""
    limit = decl.t if decl.t is not None else print_setting(node.part, profile, "min_wall")
    expected = Bound(">=", limit)
    thinnest: tuple[float, Built, tuple] | None = None
    others = [] if decl.on is not None else [d.on for d in narrow or ()]
    # a narrowed check reads its feature's walls at any thickness (a round boss across its diameter); the plain
    # check's rays reach `_RAY_REACH` x its limit, the flat pairs any distance
    reach = math.inf if decl.on is not None else _RAY_REACH * limit.value
    for built, shape in _local_bodies(node):
        source = face_sources(built)
        flags = source.flags
        for thickness, a, b, mid in thin_walls(shape, math.inf, reach=reach):
            if _is_bridge_layer(source, a, b) or _is_clamp_tooth(source, a, b):
                continue  # D1: a nut trap's sacrificial bridge is one layer on purpose; G2b: a belt clamp's ridge
            if decl.on is not None and not _covered(flags, (a, b), decl.on):
                continue
            if any(_covered(flags, (a, b), on) for on in others):
                continue
            if thinnest is None or thickness < thinnest[0]:
                thinnest = (thickness, built, mid)
    if thinnest is None:
        if decl.on is not None:  # a check that measured nothing proves nothing (final review B-M3)
            on = ", ".join(map(str, decl.on)) if isinstance(decl.on, tuple) else decl.on
            return check_result(node, decl, FAIL,
                           f"nothing was measured on {on}: no wall of its own between faces facing away from each other "
                           f"(both faces must be {on}'s; a wall it only stands on is its base's); name the "
                           f"feature that makes the wall", None, expected)
        return check_result(node, decl, PASS, "no wall: no two faces face away from each other across material", None,
                       expected)
    thickness, built, mid = thinnest
    measured, location = thickness * mm, built.to_world(mid)
    edge = ", two faces meeting at a sharp edge" if thickness == 0.0 else ""
    if thickness < limit.value - TOUCH_EPS:
        return check_result(node, decl, FAIL, f"thinnest wall is {measured}{edge} (in {built.part.path}), expected "
                            f"{expected}",
                       measured, expected, location=location)
    return check_result(node, decl, PASS, f"thinnest wall is {measured}", measured, expected, location=location)


def _max_overhang(node: Built, decl: MaxOverhang, profile: Profile) -> CheckResult:
    """The steepest downward face off the plate, over every body in the
    subtree, each as modelled and on its own plate, leaving out a round that
    prints (`max_round_top`): the lint's own `overhangs` reading against the
    check's limit, so the two agree face for face (a teardrop's clip, a
    short bridge, left out by both, M6a). No downward face measures 0deg.
    Each body is read along its own part's print direction (L1:
    `print_direction_of`)."""
    limit = decl.a if decl.a is not None else print_setting(node.part, profile, "max_overhang")
    expected = Bound("<=", limit)
    steepest, where, location = 0.0, None, None
    for built, shape in _local_bodies(node):
        source = face_sources(built)
        direction = print_direction_of(built.part, profile).value
        for found in overhangs(shape, direction, limit.value, printer_settings(profile).max_round_top.value,
                               everything=True, plate=printer_settings(profile).layer_height.value):
            if _is_clip_face(source, found.face):
                continue  # M6a: a teardrop's clip is a short bridge (Decision 13), as the lint reads it
            if found.angle > steepest:
                steepest, where, location = found.angle, built.part.path, built.to_world(found.location)
    measured = Quantity(steepest, "angle")
    if steepest > limit.value + OVERHANG_MARGIN:
        return check_result(node, decl, FAIL, f"a face in {where} overhangs {measured} from vertical, expected {expected} "
                       "(heuristic: ignores bridges/supports)", measured, expected, location=location)
    return check_result(node, decl, PASS, f"steepest overhang is {measured}", measured, expected, location=location)


# --- no_interference / fits ------------------------------------------------------------

_FACES_SHOWN = 4  # an overlap names at most this many faces of each part, then "and N more"


@dataclass(frozen=True)
class Bounding:
    """A face of a unit's placed bodies that bounds an overlap (`_overlap`): its `name` (its tags, else its part's
    path), the `part` it is a face of, and the `features` its tags name (most specific first; none untagged)."""

    name: str
    part: object
    features: tuple


class Overlap(NamedTuple):
    """What `_overlap` reads of two units' overlap: its `volume` (mm³), a world `point` in it (None for none), `where`
    (its box, centre and bounding faces, for a message), `marks` (a world point on each bounding face) and `bounds`
    (each bounding face, a `Bounding`: the first unit's, then the second's)."""

    volume: float
    point: tuple | None
    where: str
    marks: tuple
    bounds: tuple


def _bounding(ops, unit: Built, result) -> tuple[list[str], list[tuple], list[Bounding]]:
    """The faces of `unit`'s placed bodies that bound `result`, the shape the booleans `ops` made in turn (a
    `BRepAlgoAPI_Common`, then perhaps a cut of it): each one they split into faces of the result (`Modified`, op by
    op) or kept whole, named by its tags; a world point on each of its images (its centroid: every piece of an
    overlap in pieces), for `render --highlight diagnostics`; and each as a `Bounding`, with the features its tags
    name."""
    kept = ShapeMap()
    TopExp.MapShapes_s(result, TopAbs_FACE, kept)
    first_kept = kept
    if len(ops) > 1:
        first_kept = ShapeMap()
        TopExp.MapShapes_s(ops[0].Shape(), TopAbs_FACE, first_kept)
    names, marks, bounds = [], [], []
    for built, body in placed_bodies(unit):
        table = body.table.faces
        for face in faces_of(body.shape):
            images = _images(ops, face, first_kept)
            if not (images or kept.Contains(face)):
                continue
            tags = list(table.get(FaceKey(face), ()))
            name = face_label(tags) or built.part.path
            if name not in names:
                names.append(name)
                best = most_specific(tags)
                features = [t.feature for t in ([best] if best is not None else []) + tags]
                bounds.append(Bounding(name, built.part, tuple(dict.fromkeys(f for f in features if f is not None))))
            marks += [centroid(image) for image in images or [face]]
    return names, marks, bounds


def _images(ops, face, first_kept) -> list:
    """`face`'s images through the booleans `ops` in turn (`Modified`; a face one leaves whole and does not delete is
    its own image in the next; `first_kept` the faces of the first's result): [] where every op leaves it whole."""
    first = shapes_of(ops[0].Modified(face))
    if len(ops) == 1:
        return first
    current = first or ([face] if first_kept.Contains(face) else [])
    changed = bool(first)
    for op in ops[1:]:
        nxt = []
        for s in current:
            moved = shapes_of(op.Modified(s))
            changed = changed or bool(moved)
            nxt += moved if moved else ([] if op.IsDeleted(s) else [s])
        current = nxt
    return current if changed else []


_PIECES_SHOWN = 3  # an overlap in pieces names at most this many, largest first, then "and N more pieces"


def _faces_text(names: list[str]) -> str:
    shown = ", ".join(names[:_FACES_SHOWN])
    return shown + (f" and {len(names) - _FACES_SHOWN} more" if len(names) > _FACES_SHOWN else "")


def _box_text(node: Built, shape) -> str:
    """`x 2..5, y -2..5, z 4..10mm`: `shape`'s tight box in `node`'s frame, to 0.01mm."""
    b = tight_bounds(_in_frame_of(node, shape))
    return ", ".join(f"{axis} {coord_text(b[i])}..{coord_text(b[i + 3])}" for i, axis in enumerate("xyz")) + "mm"


class PlacedPairs:
    """A memo of what a pair of placed shapes measures, keyed by what makes it the same pair: each shape's own
    geometry (its `TShape`, shared within a build by every part of one cache key, M6c Task 3b) and where the second
    sits relative to the first. A rigid placement keeps a volume or a distance, so a pair met again in the same
    relative place (a 1 x 4 brick on another, two studs on: the Lego example's hundreds of them) is read from the
    memo, not measured again. Shapes that are not one shape placed (compounds made per unit) never share a key with
    another pair, so the memo changes no reading."""

    _ROUND = 1e6  # the relative placement's entries to 1e-6 (mm, and unitless for the rotation)

    def __init__(self):
        self._kinds: dict = {}  # hash of the unlocated shape -> [(unlocated shape, kind)]
        self.values: dict = {}

    def _kind(self, shape) -> int:
        bare = shape.Located(TopLoc_Location())
        bucket = self._kinds.setdefault(hash(bare), [])
        for other, kind in bucket:
            if other.IsPartner(bare) and other.Orientation() == bare.Orientation():
                return kind
        kind = sum(len(b) for b in self._kinds.values())
        bucket.append((bare, kind))
        return kind

    def key(self, a, b) -> tuple | None:
        """The pair's key, or None when either placement is not rigid."""
        ta, tb = a.Location().Transformation(), b.Location().Transformation()
        if abs(ta.ScaleFactor() - 1.0) > 1e-12 or abs(tb.ScaleFactor() - 1.0) > 1e-12:
            return None
        rel = ta.Inverted().Multiplied(tb)
        place = tuple(round(rel.Value(r, c) * self._ROUND) for r in (1, 2, 3) for c in (1, 2, 3, 4))
        return (self._kind(a), self._kind(b), place)


def _overlap(node: Built, x: Built, y: Built, sx, sy, less=()) -> Overlap:
    """The overlap of units `x` and `y` (their shapes `sx`, `sy`), less the solids `less` (world: the zones a
    relation explains, `kernel.overlaps`), as an `Overlap`: its `where` its box and centre in `node`'s frame and the
    faces of each that bound it (L1 spec §4), its `bounds` those faces with their features. An overlap in several
    pieces (separate solids) names each piece's volume, box and centre, largest first, and its point is the largest
    piece's centre: one box round them all would span clear space, its centre perhaps in none."""
    ops = [nd_common(sx, sy)]
    if less:
        ops.append(nd_cut(ops[0].Shape(), *less))
    shape = ops[-1].Shape()
    props = volume_props(shape)  # exact on a freeform overlap
    v = max(props.Mass(), 0.0)
    if v <= TOUCH_EPS:
        return Overlap(0.0, None, "", (), ())
    pieces = []
    for solid in solids_of(shape):
        p = volume_props(solid)
        if p.Mass() > TOUCH_EPS:
            c = p.CentreOfMass()
            pieces.append((p.Mass(), (c.X(), c.Y(), c.Z()), solid))
    pieces.sort(key=lambda piece: -piece[0])
    if len(pieces) > 1:
        shown = [f"{overlap_volume(pv)} in {_box_text(node, solid)} (centre {local_text(node, pc)})"
                 for pv, pc, solid in pieces[:_PIECES_SHOWN]]
        rest = len(pieces) - _PIECES_SHOWN
        more = f", and {rest} more piece{'' if rest == 1 else 's'}" if rest > 0 else ""
        point = pieces[0][1]
        box = f"in {len(pieces)} pieces: {', and '.join(shown)}{more}"
    else:
        c = props.CentreOfMass()
        point = (c.X(), c.Y(), c.Z())
        box = f"in {_box_text(node, shape)} (centre {local_text(node, point)})"
    names_x, marks_x, bounds_x = _bounding(ops, x, shape)
    names_y, marks_y, bounds_y = _bounding(ops, y, shape)
    centred = _centred_holes(ops[0], x, shape) + _centred_holes(ops[0], y, shape)
    said = (f" ({', '.join(centred)} has no at=, so it sits at its face's centroid: place it with at=[(u, v)] or "
            f"at=[xyz(...)])" if centred else "")  # the orrery probe: a D-bore mid-slot showed only as an overlap
    sides = [f"{_unit_name(node, u)}: {_faces_text(names)}" for u, names in ((x, names_x), (y, names_y)) if names]
    where = f"{said} {box}, bounded by {'; '.join(sides)}" if sides else f"{said} {box}"  # (a zone's faces only)
    return Overlap(v, point, where, tuple(marks_x + marks_y), tuple(bounds_x + bounds_y))


def _centred_holes(op, unit: Built, result) -> list[str]:
    """The paths of the user's `Holes` placed without `at=` (at their face's centroid) whose faces in `unit`'s placed
    bodies bound the overlap `result` of `op`, once each; a ready-made part's (aicad's own: a T-nut's thread) are
    centred by design."""
    from aicad.core.features import Holes

    def centred(feature) -> bool:
        owner = getattr(feature, "_owner", None)
        return (isinstance(feature, Holes) and not getattr(feature, "at_given", True)
                and not type(owner).__module__.startswith("aicad."))

    kept = ShapeMap()
    TopExp.MapShapes_s(result, TopAbs_FACE, kept)
    out = []
    for _, body in placed_bodies(unit):
        for key, tags in body.table.faces.items():
            holes = [t.feature for t in tags if centred(t.feature)]
            if holes and (kept.Contains(key.face) or shapes_of(op.Modified(key.face))):
                out += [h.path for h in holes if h.path not in out]
    return out


def _unit_name(node: Built, unit: Built) -> str:
    """A unit as an overlap's face lists head it: its path below `node` (`a`, `pegs[2]`), else its full path."""
    path = unit.part.path
    return path.removeprefix(f"{node.part.path}.") if path.startswith(f"{node.part.path}.") else path


def _clearance(shape, faces, mated=()) -> tuple[float, str, tuple] | None:
    """The smallest distance from `shape` to one of `faces` (`(face, name)`
    pairs): `(distance, name, closest point on that face)`, or None when
    every face is a mate face.

    `mated` are the faces `shape` is mated to (the standoff top it rests
    on): they are skipped. So is a face that `shape` touches only within the
    plane of a mated face: the tops of other, coplanar supports (a board on
    four standoffs is mated to one), and their sides, which meet the board
    along their top edges. Any other contact is 0mm, e.g. a wall the board
    also touches above that plane. "Only" is judged from OCCT's
    closest-point solutions."""
    mated = list(mated)
    keys = {FaceKey(f) for f in mated}
    planes = [(centroid(f), plane_normal(f)) for f in mated if is_planar(f)]
    best = None
    for face, name in faces:
        if FaceKey(face) in keys:
            continue
        gap, pairs = _solutions(shape, face)
        if gap <= TOUCH_EPS and planes and all(_in_plane(p, planes) for p, _ in pairs):
            continue
        if best is None or gap < best[0] - TOUCH_EPS:
            best = (gap, name, pairs[0][1])
    return best


def _in_plane(point, planes) -> bool:
    """Whether `point` lies within `TOUCH_EPS` of one of `planes` (`(origin, normal)`)."""
    return any(abs(sum((p - o) * n for p, o, n in zip(point, origin, normal))) <= TOUCH_EPS for origin, normal in planes)


def _jointed_faces(node: Built, x: Built, inside: Built) -> list:
    """The faces of `inside` (placed) that `x` is jointed to: the port face,
    on `inside`'s side, of every joint (or mate) in `node`'s subtree joining
    a part of `x`'s subtree to a part of `inside`'s; for a hole-pattern
    port, every face of its drilled face ref (all the standoff tops), or of
    its `face=`. Empty when no joint joins them; a datum or frame port has
    no face."""
    faces = []
    for built in _walk(node):
        for j in built.part.joints:
            for mine, other in ((j.anchor, j.moving), (j.moving, j.anchor)):
                if not (isinstance(mine, Port) and isinstance(other, Port)):
                    continue  # an assembly datum as the anchor: no face of either part
                mine_refs, other_refs = _port_faces(mine), _port_faces(other)
                if not (mine_refs and other_refs):
                    continue
                if inside._find_owner(mine_refs[0]) is not None and x._find_owner(other_refs[0]) is not None:
                    try:
                        faces += [key.face for ref in mine_refs for key in inside.faces(ref)]
                    except AicadError:
                        continue  # the joint already evaluated, so this does not happen
    return faces


def _port_faces(port: Port) -> list[Ref]:
    """The face refs a port sits on: a face port's face; a hole-pattern
    port's `face=`, else every face its holes are drilled through; none
    for a datum or frame port."""
    if port.kind == "pattern":
        return [port.face] if port.face is not None else list(port.ref.faces)
    return [port.ref] if isinstance(port.ref, Ref) else []


def _named_faces(built: Built, body):
    """`(face, name)` for each face of a placed body: its tags
    (`enc.case.cavity.inner[enc.case.base.left]`), or the part's path."""
    table = body.table.faces
    for face in faces_of(body.shape):
        yield face, face_label(table.get(FaceKey(face), ())) or built.part.path


def overlap_volume(v: float) -> Quantity:
    """An overlap volume in mm³, 0 below `TOUCH_EPS`."""
    return Quantity(0.0 if v <= TOUCH_EPS else float(v), "volume")


def _no_interference(node: Built, decl: NoInterference, a: Built, b: Built) -> CheckResult:
    """Every unit of `a` against every unit of `b` (`units_of`: a pattern's
    instances; the pairs of one pattern against itself). The measured
    volume is the total overlap, the location the first overlap's centroid
    (none when nothing overlaps: how near two clear parts come is `gap`'s to
    measure, and took far longer than finding them clear). Each clash names its overlap's box, centre and
    bounding faces (`_overlap`, L1); a failure marks the first's faces. A drag chain and a cable it carries (W1) pass
    unmeasured: the cable's body is idealised on the neutral line, and their fit is `cables_ok`'s slot and width."""
    for chain, cable in ((a.part, b.part), (b.part, a.part)):
        if has(cable, "cable") and any(chain is c for c in cable.chains):
            return check_result(node, decl, PASS, f"{chain.path} carries {cable.path}: their fit is cables_ok's slot and "
                           f"width, not a clearance (the cable is drawn on the chain's neutral line)")
        if has(cable, "cable") and any(chain is c for c in cable.clips):  # W2
            return check_result(node, decl, PASS, f"{chain.path} holds {cable.path}: their fit is cables_ok's fits rule, "
                           f"not a clearance (the cable is drawn on the clip's axis)")
    ua, ub = units_of(a), units_of(b)
    pairs = pairs_between(a, b)
    if a.part is b.part and not isinstance(a.part, PartPattern):
        # an assembly against itself: each pair of the parts in it, at any depth (it was one unit, no pair: a pass
        # that read nothing; the Lego example)
        ua = ub = [_measured(n) for n, _ in a.bodies()]
        pairs = [(x, y) for i, x in enumerate(ua) for y in ua[i + 1:]]
    shapes = {id(u): _shape(u) if u.children or u.body is None else u.body.shape for u in ua + ub}
    boxes = {key: _loose_box(shape) for key, shape in shapes.items()}
    meets = _meeting(a.part is b.part, [boxes[id(u)] for u in ua], [boxes[id(u)] for u in ub])
    clear = PlacedPairs()  # pairs found clear, by shape and relative place: a pattern's like pairs measured once
    total, clashes, where, first_marks = 0.0, [], None, ()
    for x, y in (pairs[k] for k in meets):  # boxes that do not meet: no overlap, no boolean (the slat bed's 173 checks)
        sx, sy = shapes[id(x)], shapes[id(y)]
        key = clear.key(sx, sy)
        if key is not None and key in clear.values:
            continue
        overlap, centre, box, marks, _ = _overlap(node, x, y, sx, sy)
        if overlap <= TOUCH_EPS:
            if key is not None:
                clear.values[key] = overlap
            continue
        total += overlap
        clashes.append(f"{x.part.path} and {y.part.path} overlap by {overlap_volume(overlap)}{box}")
        if where is None:  # the first overlap locates the failure; its faces are the ones marked
            where, first_marks = centre, marks
    measured = overlap_volume(total)
    if decl.allow is not None:  # M6a: a declared overlap
        expected = Bound("<=", decl.allow)
        pair = f"{a.part.path} and {b.part.path}"
        if total > decl.allow.value + TOUCH_EPS:
            message = clashes[0] if len(pairs) == 1 else f"{'; '.join(clashes)} ({measured} in all)"
            return check_result(node, decl, FAIL, f"{message}, over the allowed {decl.allow}", measured, expected,
                           location=where, marks=first_marks)
        message = (f"{pair} overlap by {measured}, within the allowed {decl.allow}" if clashes
                   else f"{pair} do not overlap (allowed {decl.allow})")
        return check_result(node, decl, PASS, message, measured, expected,
                       location=where)
    expected = Quantity(0.0, "volume")
    if clashes:
        message = clashes[0] if len(pairs) == 1 else f"{'; '.join(clashes)} ({measured} in all)"
        return check_result(node, decl, FAIL, message, measured, expected, location=where, marks=first_marks)
    return check_result(node, decl, PASS, f"{a.part.path} and {b.part.path} do not overlap", measured, expected)


def _meeting(same: bool, xs: list, ys: list) -> list[int]:
    """For `pairs_between`' list over units with boxes `xs` and `ys` (`same`: one pattern against itself, `i < j`): the
    indices into it of the pairs whose boxes meet (`not IsOut`, by `kernel.boxes`' sweep), ascending."""
    from aicad.kernel.boxes import bnd_meeting

    if same:
        n = len(xs)
        return [i * (2 * n - i - 1) // 2 + (j - i - 1) for i, j in bnd_meeting(xs)]
    return [i * len(ys) + j for i, j in bnd_meeting(xs, ys)]


def _gap_faces(node: Built, face: "Port | Ref", decl: Gap) -> list:
    """The placed faces of one end of a gap: a face port of `node`'s part or
    of a direct child (forwarded ports included), or a face ref of `node`'s
    own part. Anything else is `encapsulation`; a face that is gone is
    `not-measurable` with its cause."""
    owner = node.part
    if isinstance(face, Port):
        ok = face.owner is owner or _reachable(node, face.owner, decl)
        ref, what = face.ref, f"port {face}"
    else:
        ok = face.node.owner is owner
        ref, what = face, str(face)
    if not ok:
        raise EncapsulationError(
            f"{decl.label} uses {what}; a check names its own faces or a direct child's ports "
            f"({', '.join(node.children) or 'no children'}), so declare a port on the child for this face",
            path=owner.path, source=decl.source,
        )
    faces = [key.face for key in node.faces(ref)]
    if not faces:
        raise ModelError(node.no_face_message(ref), path=owner.path, code="not-measurable", source=decl.source)
    return faces


def _reachable(node: Built, part, decl) -> bool:
    """Whether a check may name `part`'s ports (A1): True for a direct child with a node, or a part exported up to
    one; False only for a direct child without one. An unexported or unrelated part raises its `encapsulation`
    (`resolve`, naming the port to add) rather than returning False."""
    if part.owner is node.part:
        return node.children.get(part.name) is not None
    resolve(node, part, decl)
    return True


class FramesMeet(Exception):
    """Two frames that are not parallel: their planes meet, so there is no distance between them."""


def _plane_face(frame, shape):
    """`frame`'s plane as a square of it large enough that every point of `shape` projects inside it."""
    b = tight_bounds(shape)
    lo, hi = b[:3], b[3:]
    centre = [(l + h) / 2 for l, h in zip(lo, hi)]
    reach = math.dist(lo, hi) + math.dist(centre, frame.origin) + 1.0
    return BRepBuilderAPI_MakeFace(gp_Pln(frame.ax3()), -reach, reach, -reach, reach).Face()


def plane_distance(frame, shape) -> tuple[float, tuple]:
    """The distance from `frame`'s unbounded plane to `shape` (0 when the shape crosses it), and the two closest
    points (on the plane, on the shape)."""
    value, pairs = _solutions(_plane_face(frame, shape), shape)
    return value, pairs[0]


def frame_separation(a, b) -> tuple[float, tuple]:
    """The distance between two parallel frames' planes, along `a`'s n, and the two closest points: `a`'s origin
    and its projection on `b`'s plane. `FramesMeet` when they are not parallel."""
    n = a.n
    if abs(abs(sum(x * y for x, y in zip(n, b.n))) - 1) > 1e-6:
        raise FramesMeet()
    d = sum((q - p) * c for p, q, c in zip(a.origin, b.origin, n))
    return abs(d), (tuple(a.origin), tuple(p + d * c for p, c in zip(a.origin, n)))


ENCLOSED = 0.5  # `fits`: a side is closed where `inside` stands beyond this share of the part; `gap(at_most=)`: two
# faces face each other over their width where this share of one lies across from the other
_ON_FACE = 1e-6  # mm: a point this close to a face lies on it


def face_at(point, faces, name_of, fallback: str) -> str:
    """Where `point` lies on `faces` (L1): the face holding it (within 1e-6mm), `the edge between A and B`, or
    `the corner of A, B and C`, each face named by `name_of(face)` (two pieces of one face are one name), else
    `fallback`. What a failing gap() and `aicad measure`'s distance() name each nearest point by."""
    vertex = BRepBuilderAPI_MakeVertex(gp_Pnt(*point)).Vertex()
    labels = []
    for face in faces:
        dist = BRepExtrema_DistShapeShape(vertex, face)
        if dist.IsDone() and dist.Value() <= _ON_FACE:
            label = name_of(face) or fallback
            if label not in labels:
                labels.append(label)
    if len(labels) <= 1:
        return labels[0] if labels else fallback
    if len(labels) == 2:
        return f"the edge between {labels[0]} and {labels[1]}"
    return f"the corner of {', '.join(labels[:-1])} and {labels[-1]}"


def _gap_end(node: Built, end, decl: Gap) -> tuple:
    """One end of a gap: `("plane", frame, text)` for a datum or frame port, or a datum of `node`'s part (its
    infinite plane, placed), else `("faces", (faces, name_of), text)`; anything not `node`'s own nor a direct
    child's port is `encapsulation`."""
    owner = node.part
    if isinstance(end, Port) and end.kind in ("datum", "frame"):
        if not (end.owner is owner or _reachable(node, end.owner, decl)):
            raise EncapsulationError(
                f"{decl.label} uses port {end}; a check names its own faces or a direct child's ports "
                f"({', '.join(node.children) or 'no children'})", path=owner.path, source=decl.source)
        return "plane", port_frame(node, end).frame, f"the plane of {end}"
    if isinstance(end, (Datum, DatumRef)):
        datum = end.datum if isinstance(end, DatumRef) else end
        if datum.owner is not owner:
            raise EncapsulationError(f"{decl.label} uses {end}, a datum of {datum.owner.path}; name a port of it "
                                     "instead", path=owner.path, source=decl.source)
        return "plane", node.frame_of(end), f"the plane of {end}"
    faces = _gap_faces(node, end, decl)
    ref = end.ref if isinstance(end, Port) else end
    table = node.owner_of(ref).body.table.faces
    return "faces", (faces, lambda f: face_label(table.get(FaceKey(f), ()))), str(end)


def gap_points(node: Built, decl) -> tuple:
    """`(value, p, q, where_a, where_b)`: the smallest distance (mm) between `decl`'s two ends (`decl.a`, `decl.b`:
    faces, or a plane: L1), its nearest points (world) and the face (or plane) each lies on; `FramesMeet` for two
    planes that meet. What `gap()` and `cold_gap` read."""
    (ka, a, na), (kb, b, nb) = (_gap_end(node, end, decl) for end in (decl.a, decl.b))
    if ka == "plane" and kb == "plane":
        value, (p, q) = frame_separation(a, b)
        where_a, where_b = na, nb
    elif ka == "plane":
        value, (p, q) = plane_distance(a, compound(b[0]))
        where_a, where_b = na, face_at(q, *b, nb)
    elif kb == "plane":
        value, (q, p) = plane_distance(b, compound(a[0]))
        where_a, where_b = face_at(p, *a, na), nb
    else:
        value, pairs = _solutions(compound(a[0]), compound(b[0]))
        p, q = pairs[0]
        where_a, where_b = face_at(p, *a, na), face_at(q, *b, nb)
    return value, p, q, where_a, where_b


def _facing(node: Built, decl: Gap, p, q) -> tuple | None:
    """`(share, value, p, q, where_a, where_b)` of what of either end lies across from the other
    (`across`), of the one more of which does, or lies closer where at least `ENCLOSED` of both does; None where the
    two do not face each other at their nearest points `p` and `q`, with no gap between them that has a width: a
    board's top and the side of its groove, a socket's mouth and the outside it is let into. Two planes are as far
    apart everywhere."""
    (ka, a, na), (kb, b, nb) = (_gap_end(node, end, decl) for end in (decl.a, decl.b))
    if ka == kb == "plane":
        return None

    def normals(kind, end, at):
        if kind == "plane":
            return [end.n, tuple(-c for c in end.n)]
        there = [f for f in end[0] if BRepExtrema_DistShapeShape(vertex_at(at), f).Value() <= _ON_FACE]
        return [n for n in (normal_at(f, at) for f in there) if n is not None]

    if not any(dot(m, n) < -FACING for m in normals(ka, a, p) for n in normals(kb, b, q)):
        return None
    sa, sb = (None if kind == "plane" else compound(end[0]) for kind, end in ((ka, a), (kb, b)))
    read = [] if sa is None else [across(sa, _plane_face(b, sa) if sb is None else sb, sb is None)]
    if sb is not None:
        found = across(sb, _plane_face(a, sb) if sa is None else sa, sa is None)
        read.append(found._replace(p=found.q, q=found.p))
    most = min((r for r in read if r.share >= ENCLOSED), key=lambda r: r.distance, default=None)
    share, value, p, q = most or max(read, key=lambda r: r.share)
    if most is None:
        return share, None, None, None, na, nb
    return (share, value, p, q, na if ka == "plane" else face_at(p, *a, na),
            nb if kb == "plane" else face_at(q, *b, nb))


@dataclass(frozen=True)
class _Ends:
    a: object
    b: object
    label: str
    source: str | None = None


@dataclass(frozen=True)
class ColdGap:
    """A gap as drawn (`cold_gap`): its `value` (mm), nearest points `p` (on `a`) and `q` (on `b`) in the model's
    axes, `normal` (the unit vector from p to q, None where they touch) and the face or plane each lies on."""

    value: float
    p: tuple
    q: tuple
    normal: tuple | None
    where_a: str
    where_b: str


def cold_gap(node: Built, a, b, *, label: str = "cold_gap", source: str | None = None) -> ColdGap:
    """The public query for a gap as drawn (analysis layer §2.8: a kit's check that grows a clearance reads it):
    the nearest points between `a` and `b` (faces, or a datum or frame port: a plane) of `node`'s tree, as `gap()`
    measures them, and the normal between them. `FramesMeet` for two planes that meet; `encapsulation` for an end
    `node` cannot reach (a check names its own faces or a direct child's ports)."""
    value, p, q, where_a, where_b = gap_points(node, _Ends(a, b, label, source))
    p, q = tuple(float(x) for x in p), tuple(float(x) for x in q)
    d = math.dist(p, q)
    normal = None if d <= TOUCH_EPS else tuple((j - i) / d for i, j in zip(p, q))
    return ColdGap(0.0 if value <= TOUCH_EPS else float(value), p, q, normal, where_a, where_b)


def _gap(node: Built, decl: Gap) -> CheckResult:
    """The distance between the two ends (faces, or a plane: L1) at their nearest against `at_least`, and at their
    widest where they face each other (`_facing`; `nearest=`: at their nearest) against `at_most`. Located at the
    midpoint of the pair the verdict is read at; a failure names its two points and the face each lies on."""
    try:
        value, p, q, where_a, where_b = gap_points(node, decl)
    except FramesMeet:
        return check_result(node, decl, FAIL, f"{decl.label}: {decl.a} and {decl.b} are not parallel planes: they meet, "
                       "so there is no gap between them; gap() to a plane needs a parallel plane or a face: measure "
                       "angle(a, b), or gap two faces", code="not-measurable")
    value, reads, also, problems, hint = 0.0 if value <= TOUCH_EPS else value, "nearest", "", [], ""
    if decl.at_most is not None and not decl.nearest and value <= decl.at_most.value + TOUCH_EPS and (
            decl.at_least is None or value >= decl.at_least.value - TOUCH_EPS):
        wide = _facing(node, decl, p, q)
        hint = "; where only the nearest points are meant (a round side, an edge), give nearest=True"
        if wide is not None and wide[1] is None:
            problems.append(f"but at most about {100 * wide[0]:.0f}% of either lies across from the other")
        elif wide is not None and wide[1] > value + TOUCH_EPS:
            also = f" at its widest, {value * mm} at its nearest"
            if decl.at_least is None or wide[1] > decl.at_most.value + TOUCH_EPS:
                (value, p, q, where_a, where_b), reads = wide[1:], "farthest"
            else:
                also = f" at its nearest, {wide[1] * mm} at its widest"
    location = tuple((i + j) / 2 for i, j in zip(p, q))
    measured = value * mm
    if decl.at_least is not None and value < decl.at_least.value - TOUCH_EPS:
        problems.append(f"expected >= {decl.at_least}")
    if decl.at_most is not None and value > decl.at_most.value + TOUCH_EPS:
        problems.append(f"expected <= {decl.at_most}")
    bounds = [Bound(op, v) for op, v in ((">=", decl.at_least), ("<=", decl.at_most)) if v is not None]
    expected = bounds[0] if len(bounds) == 1 else " and ".join(map(str, bounds))
    if problems:
        joint = ", and" if where_a.startswith("the ") and " and " in where_a else " and"  # after an edge's own "and"
        where = f"{reads} points {local_text(node, p)} on {where_a}{joint} {local_text(node, q)} on {where_b}{hint}"
        return check_result(node, decl, FAIL, f"{decl.label} is {measured}{also}, {'; '.join(problems)}; {where}",
                       measured, expected, location=location, said=True)
    ends = [None if v is None else float(v.value) for v in (decl.at_least, decl.at_most)]
    said = f"a feeler gauge or a caliper between {where_a} and {where_b}, where they are {reads}"
    return check_result(node, decl, PASS, f"{decl.label} is {measured}{also}", measured, expected, location=location,
                        foretells=[Foretold(decl.label, said, "mm", "together", float(value), at_least=ends[0],
                                            at_most=ends[1], parts=_end_parts(decl))])


def _end_parts(decl: Gap) -> tuple:
    """The paths of the parts a gap's two ends are faces of (a plane is of none)."""
    owners = [end.owner if isinstance(end, Port) else end.node.owner for end in (decl.a, decl.b)
              if isinstance(end, (Port, Ref))]
    return tuple(dict.fromkeys(p.path for p in owners))


def _smooth(node: Built, decl: Smooth) -> CheckResult:
    """How the two face sets meet along the edges they share (`surfaces.continuity`, the mouse): their
    gap within `surfaces.GAP`, the largest angle between their normals against `angle` and, at G2, the largest curvature jump against `jump`; located at the
    worse reading. Faces that share no edge fail `not-measurable`."""
    from aicad.kernel import surfaces

    a, b = (_gap_faces(node, end, decl) for end in (decl.a, decl.b))
    found = [c for fa in a for fb in b if (c := surfaces.continuity(fa, fb)) is not None]
    if not found:
        return check_result(node, decl, FAIL, f"{decl.label}: {decl.a} and {decl.b} share no edge, so there is no seam to "
                       "read; name two faces that meet (aicad measure continuity(a, b))", code="not-measurable")
    seam = surfaces.joined(found)
    if (unread := seam.unread()) is not None:
        return check_result(node, decl, FAIL, f"{decl.label}: {unread} could not be read along the seam of {decl.a} and "
                       f"{decl.b}", code="not-measurable")
    gap, angle, jump = seam.gap, seam.angle, seam.jump
    limit = float(decl.angle.value)
    problems, where = [], None
    if gap[0] > surfaces.GAP:
        problems.append(f"the faces stand {gap[0]:.3g}mm apart at their shared edge (expected <= {surfaces.GAP:g}mm) "
                        f"near {local_text(node, gap[1])}")
        where = gap[1]
    if not angle[0] <= limit + 1e-9:
        problems.append(f"their normals meet at {angle[0]:.3g}deg (expected <= {limit:g}deg: not tangent) near "
                        f"{local_text(node, angle[1])}")
        where = where or angle[1]
    if decl.level == "G2":
        if jump is None:
            problems.append("its curvature could not be read along the seam")
        elif jump[0] > decl.jump + 1e-12:
            radius = f"; radii {_radii(jump[0])}" if jump[0] > 0 else ""
            problems.append(f"the curvature jumps {jump[0]:.3g}/mm across the seam (expected <= {decl.jump:g}/mm{radius}) "
                            f"near {local_text(node, jump[1])}")
            where = where or jump[1]
    shown = f"{angle[0]:.3g}deg" + (f", jump {jump[0]:.3g}/mm" if decl.level == "G2" and jump is not None else "")
    expected = f"<= {limit:g}deg" + (f", jump <= {decl.jump:g}/mm" if decl.level == "G2" else "")
    if problems:
        return check_result(node, decl, FAIL, f"{decl.label}: not {decl.level}: {'; and '.join(problems)}", shown,
                       expected, location=where, said=True)
    return check_result(node, decl, PASS, f"{decl.label} is {decl.level}: normals within {angle[0]:.3g}deg"
                   + (f", curvature within {jump[0]:.3g}/mm" if decl.level == "G2" and jump is not None else ""),
                   shown, expected, location=angle[1])


def _radii(jump: float) -> str:
    """A curvature jump in words: the radius a fillet of that curvature has against a flat face (1/jump)."""
    return f"as a {1 / jump:.3g}mm round meets a flat face"


def _not_enclosed(decl: Fits, path: str, beyond: dict) -> list[str]:
    """What keeps a part from being inside `path`, from `closed_sides`: it is inside where both sides are closed, or
    declared `open=`, along two axes (a tray's four walls, a tube's bore)."""
    left = [side for side, share in beyond.items() if share < ENCLOSED and side not in decl.open]
    if sum(f"+{axis}" not in left and f"-{axis}" not in left for axis in "xyz") >= 2:
        return []
    return [f"is not inside {path}, which has nothing beyond " + ", ".join(
        f"{100 * (1 - beyond[side]):.0f}% of it toward {side}" for side in left) +
        f" (in {path}'s axes); a part is inside with material on both sides of it along two axes: move it in, or name "
        "the sides meant to be open: open=(" + ", ".join(f'"{side}"' for side in left) + ")"]


def _fits(node: Built, decl: Fits, x: Built, inside: Built) -> CheckResult:
    """The bounding box and the walls round it (both in `inside`'s own axes), interference, then the clearance to
    the faces of `inside` that `x` does not touch (see `aicad.checks.fits`), for each unit of `x` (a pattern's
    instances): the measured clearance is the smallest, and each unit that fails is named."""
    ins = _shape(inside)
    own_ins = _in_frame_of(inside, ins)
    ib = tight_bounds(own_ins)
    faces = [named for built, body in placed_bodies(inside) for named in _named_faces(built, body)]
    expected = Bound(">=", decl.margin)
    clear, location, failures = None, None, []
    for unit in units_of(x):
        xs = _shape(unit)
        own_xs = _in_frame_of(inside, xs)
        xb = tight_bounds(own_xs)
        outside = [axis for i, axis in enumerate("xyz") if xb[i] < ib[i] - TOUCH_EPS or xb[i + 3] > ib[i + 3] + TOUCH_EPS]
        overlap, where = unit_common(xs, ins)
        own = _clearance(xs, faces, _jointed_faces(node, unit, inside))
        problems = []
        if outside:
            problems.append(f"leaves the bounding box of {inside.part.path} along {', '.join(outside)}")
        else:
            problems += _not_enclosed(decl, inside.part.path, closed_sides(own_xs, own_ins))
        if overlap > TOUCH_EPS:
            problems.append(f"interferes with {inside.part.path} by {overlap_volume(overlap)}")
        if own is not None and own[0] < decl.margin.value - TOUCH_EPS:
            problems.append(f"is {own[0] * mm} from {own[1]}, expected {expected}")
        here = where if where is not None else own[2] if own is not None else None
        if problems:
            failures.append(f"{unit.part.path} " + "; ".join(problems))
            if len(failures) == 1:  # a failure is located at the first unit that fails
                location = here
        if own is not None and (clear is None or own[0] < clear[0] - TOUCH_EPS):
            clear = own
            if not failures:  # a pass, at the smallest clearance
                location = here
        elif clear is None and location is None and not failures:
            location = here
    measured = clear[0] * mm if clear is not None else None
    if failures:
        return check_result(node, decl, FAIL, "; ".join(failures), measured, expected, location=location)
    if clear is None:
        return check_result(node, decl, PASS, f"{x.part.path} fits inside {inside.part.path}, jointed to every face of it",
                       None, expected)
    return check_result(node, decl, PASS, f"{x.part.path} fits inside {inside.part.path}, {measured} clear of {clear[1]}",
                   measured, expected, location=location)
