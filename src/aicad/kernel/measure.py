"""Run part tests (spec §4.2): call `checks()` on every part of an evaluated
tree and measure each declaration from `aicad.checks` on the placed solids.

A kernel failure while measuring is reported as a failed `CheckResult`
naming the check, never a raw OCCT exception.

Errors are isolated per part and per declaration. A `checks()` method that
raises becomes one failed result named `checks` for that part, after
whatever it had already yielded; a declaration that fails (e.g. it names a
part that is not a direct child: `EncapsulationError`) becomes a failed
result for that check. Every other result, and every other part, still runs.

Which exceptions count is decided by `on_error(err) -> (message, source) |
(message, source, code) | None`: None means "not handled", and the
exception propagates. The default handles `AicadError`s only. `aicad.build()`
passes one that also handles exceptions raised by the user's own code,
which the kernel cannot tell apart from aicad bugs. A failed result carries
the error's `code`; its message names the error's path only when the
check's own path or the message does not already.

Printed as modelled: `min_wall` and `max_overhang` measure each body as its
part modelled it (`Built.local_body`), before any mate moved it, like the
lints. `no_interference`, `fits` and `gap` measure the placed assembly.

All lengths are in mm, all reported points in world coordinates."""
import math
import re
from collections.abc import Callable

from OCP.BRep import BRep_Builder
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.TopoDS import TopoDS_Compound

from aicad.checks import (FAIL, PASS, Check, CheckResult, Declaration, Fits, Gap, MaxOverhang, MinWall,
                          NoInterference)
from aicad.core.graph import EncapsulationError, ModelError, Ref
from aicad.core.part import Assembly, Part, PartPattern, Port, _stage
from aicad.core.units import Bound, Quantity, mm
from aicad.errors import AicadError, _text
from aicad.kernel.evaluate import Built
from aicad.kernel.faces import FaceKey, centroid, faces_of, is_planar, plane_normal, volume_props
from aicad.kernel.lint import OVERHANG_MARGIN, _face_sources, _tight_bounds, overhangs, thin_walls
from aicad.profile import Profile
from aicad.refs.tags import face_label

_EPS = 1e-6  # mm and mm³: overlaps, gaps and bounding-box excess below this are zero


OnError = Callable[[Exception], "tuple[str, str | None] | tuple[str, str | None, str | None] | None"]


class _KernelFailure(Exception):
    """An OCCT call failed or did not finish; caught and turned into a result."""


def aicad_errors_only(err: Exception) -> tuple[str, str | None, str | None] | None:
    """The default `on_error`: an `AicadError` fails its check with its own
    message, source and code; anything else propagates."""
    return (str(err), err.source, err.code) if isinstance(err, AicadError) else None


def run_checks(built: Built, profile: Profile, on_error: OnError = aicad_errors_only) -> list[CheckResult]:
    """Every part's `checks()`, parent before children, in tree order."""
    results: list[CheckResult] = []
    for node in _walk(built):
        _stage("checks", node.part)
        results += _run_part(node, profile, on_error)
    return results


def _walk(built: Built):
    yield built
    for child in built.children.values():
        yield from _walk(child)


def _handled(on_error: OnError, err: BaseException, check_path: str) -> tuple[str, str | None, str | None]:
    """`(message, source, code)` for a failed result, or re-raise `err` if
    `on_error` does not handle it."""
    handled = on_error(err)
    if handled is None:
        raise err
    message, source, *rest = handled
    code = rest[0] if rest else (err.code if isinstance(err, AicadError) else None)
    if isinstance(err, AicadError):
        message = _own_message(err, check_path)
    return message, source, code


def _run_part(node: Built, profile: Profile, on_error: OnError) -> list[CheckResult]:
    part = node.part
    declared: list[Declaration] = []
    error: tuple[str, str | None, str | None] | None = None
    try:
        declared_by = part.checks()
        if isinstance(declared_by, Declaration):
            declared_by = [declared_by]  # `return min_wall()` instead of `yield`
        elif declared_by is None:
            declared_by = []
        elif not hasattr(declared_by, "__iter__"):
            raise ModelError(
                f"checks() must yield check declarations like min_wall(), got {declared_by!r}", code="not-a-check",
                source=part._source,
            )
        for decl in declared_by:
            if not isinstance(decl, Declaration):
                raise ModelError(
                    f"checks() must yield check declarations like min_wall(), got {decl!r}", code="not-a-check",
                    source=part._source,
                )
            declared.append(decl)
    except (Exception, SystemExit) as err:  # sys.exit() in checks(): for `on_error` to judge
        error = _handled(on_error, err, part.path)
    narrow = [d for d in declared if isinstance(d, MinWall) and d.on is not None]
    results = [_run_declared(node, decl, profile, on_error, narrow) for decl in declared]
    if error is not None:
        message, source, code = error
        results.append(CheckResult("checks", part.path, FAIL, message, source=source or part._source, code=code))
    return results


def _run_declared(node: Built, decl: Declaration, profile: Profile, on_error: OnError,
                  narrow: list | None = None) -> CheckResult:
    try:
        return _run_one(node, decl, profile, narrow or [])
    except (Exception, SystemExit) as err:
        message, source, code = _handled(on_error, err, node.part.path)
        return CheckResult(decl.label, node.part.path, FAIL, message, source=source or decl.source, code=code)


def _run_one(node: Built, decl: Declaration, profile: Profile, narrow: list | None = None) -> CheckResult:
    if isinstance(decl, Check):
        return _check(node, decl)
    if isinstance(decl, (NoInterference, Fits)):
        parts = (decl.a, decl.b) if isinstance(decl, NoInterference) else (decl.x, decl.inside)
        placed = [_child(node, p, decl) for p in parts]
        if isinstance(decl, Fits) and decl.inside is node.part and isinstance(node.part, Assembly):
            raise ModelError("an Assembly has no body; name the part to fit inside", path=node.part.path,
                             code="needs-body", source=decl.source)
    else:
        placed = []
    try:
        if isinstance(decl, MinWall):
            return _min_wall(node, decl, profile, narrow or [])
        if isinstance(decl, MaxOverhang):
            return _max_overhang(node, decl, profile)
        if isinstance(decl, NoInterference):
            return _no_interference(node, decl, *placed)
        if isinstance(decl, Fits):
            return _fits(node, decl, *placed)
        if isinstance(decl, Gap):
            return _gap(node, decl)
    except AicadError as err:
        return _result(node, decl, FAIL, f"{decl.label}: {_own_message(err, node.part.path)}", code=err.code)
    except Exception as err:
        return _result(node, decl, FAIL, f"{decl.label}: the kernel failed to measure this check ({err})")
    raise ModelError(
        f"unsupported check {type(decl).__name__}", path=node.part.path, code="unsupported-check", source=decl.source
    )


def _names(message: str, path: str) -> bool:
    """Whether `message` names `path` as whole path components: `holder.a`
    is named in "holder.a has no body" and "see holder.a.", not in
    "holder.ab ...", "xholder.a ..." or "holder.a.b ..."."""
    return re.search(rf"(?<![\w.]){re.escape(path)}(?!\w|\.\w)", message) is not None


def _own_message(err: AicadError, check_path: str) -> str:
    """The error's message without its `path: ` prefix when that path is
    the check's own (`check_path`, already a column of the result) or the
    message already names it (`holder.a has no body to measure`), so a check
    result never repeats it; otherwise the full `path: message`."""
    if err.path is None or err.path == check_path or _names(err.message, err.path):
        return err.message
    return str(err)


def _child(node: Built, part: "Part | PartPattern", decl: Declaration) -> Built:
    """The placed, evaluated subtree of `part`, which must be a direct child
    of the checking part, or the checking part itself (its own body only,
    without its children). A part pattern is a group: a `Built` whose
    `part` is the pattern and whose children are its instances (`_units`)."""
    owner = node.part
    if part is owner:
        return Built(owner, node.body, local_body=node.local_body, placement=node.placement)
    if isinstance(part, PartPattern):
        if part.owner is not owner or any(node.children.get(i.name) is None for i in part.instances):
            raise EncapsulationError(
                f"{decl.label} uses {part.path}, which is not a part pattern of {owner.path}; checks can only name "
                f"its own children ({', '.join(node.children) or 'none'}) or self",
                path=owner.path, source=decl.source,
            )
        return Built(part, None, {i.name: node.children[i.name] for i in part.instances})
    if part.owner is not owner or node.children.get(part.name) is None:
        raise EncapsulationError(
            f"{decl.label} uses {part.path}, which is not a direct child of {owner.path}; "
            f"checks can only name its own children ({', '.join(node.children) or 'none'}) or self",
            path=owner.path, source=decl.source,
        )
    return node.children[part.name]


def _units(built: Built) -> list[Built]:
    """What a check measures one by one: a pattern group's instances, else
    `built` itself (a part or an assembly, with all its bodies)."""
    return list(built.children.values()) if isinstance(built.part, PartPattern) else [built]


def _result(node: Built, decl: Declaration, status: str, message: str, measured=None, expected=None, *,
            code: str | None = None, location=None) -> CheckResult:
    ports = tuple(p for p in (decl.a, decl.b) if isinstance(p, Port)) if isinstance(decl, Gap) else ()
    return CheckResult(decl.label, node.part.path, status, message, measured, expected, decl.source,
                       code=code, location=location, ports=ports)


def _placed_bodies(node: Built):
    """`(built, body)` for every body in `node`'s subtree, as placed (a
    `Tool` child left out: it only cuts)."""
    if node.body is not None:
        yield node, node.body
    for child in node.children.values():
        if child.part.kind != "tool":
            yield from _placed_bodies(child)


def _local_bodies(node: Built):
    """`(built, shape)` for every body in `node`'s subtree, as modelled (a
    `Tool` child left out: it only cuts)."""
    if node.local_body is not None:
        yield node, node.local_body.shape
    for child in node.children.values():
        if child.part.kind != "tool":
            yield from _local_bodies(child)


def _shape(built: Built):
    solids = built.solids()
    if not solids:
        raise ModelError(f"{built.part.path} has no body to measure", path=built.part.path, code="needs-body")
    return built.shape


# --- min_wall / max_overhang ---------------------------------------------------------


def _covered(flags, faces, on) -> bool:
    """Whether the wall between `faces` belongs to `on` (a `min_wall(on=)`
    target): every face's flag (the tag of the feature latest in the
    timeline among its tags, `_face_sources`' `flags`) is `on` or inside
    it. It is the reading `allow("thin-wall", on=)` gives the same wall, so
    the two agree. Both faces must be `on`'s: a lip stood flush on a wall's
    inner face merges with it, and the wall under it (the body's outer face
    to that merged face) stays with the plain `min_wall()`."""
    from aicad.core.part import allow_covers

    found = flags(*faces)
    return bool(found) and all(allow_covers(on, tag) for tag in found)


def _min_wall(node: Built, decl: MinWall, profile: Profile, narrow: list | None = None) -> CheckResult:
    """The thinnest wall of every body in the subtree, as modelled (any
    thickness, so a passing check still reports it). No wall found (no
    opposite flat faces) passes with nothing measured; with `on`, it fails
    (nothing was measured on it, final review B-M3). With `on`, only the
    walls both of whose faces are its (`_covered`); without, the walls a
    sibling `min_wall(on=)` covers are left to it (M2d Task 8)."""
    limit = decl.t if decl.t is not None else profile.min_wall
    expected = Bound(">=", limit)
    thinnest: tuple[float, Built, tuple] | None = None
    others = [] if decl.on is not None else [d.on for d in narrow or ()]
    for built, shape in _local_bodies(node):
        flags = _face_sources(built).flags
        for thickness, a, b, mid in thin_walls(shape, math.inf):
            if decl.on is not None and not _covered(flags, (a, b), decl.on):
                continue
            if any(_covered(flags, (a, b), on) for on in others):
                continue
            if thinnest is None or thickness < thinnest[0]:
                thinnest = (thickness, built, mid)
    if thinnest is None:
        if decl.on is not None:  # a check that measured nothing proves nothing (final review B-M3)
            return _result(node, decl, FAIL,
                           f"nothing was measured on {decl.on}: no wall of its own between opposite flat faces "
                           f"(both faces must be {decl.on}'s; a wall it only stands on is its base's); name the "
                           f"feature that makes the wall", None, expected)
        return _result(node, decl, PASS, "no opposite flat faces to measure a wall between", None, expected)
    thickness, built, mid = thinnest
    measured, location = thickness * mm, built.to_world(mid)
    if thickness < limit.value - _EPS:
        return _result(node, decl, FAIL, f"thinnest wall is {measured} (in {built.part.path}), expected {expected}",
                       measured, expected, location=location)
    return _result(node, decl, PASS, f"thinnest wall is {measured}", measured, expected, location=location)


def _max_overhang(node: Built, decl: MaxOverhang, profile: Profile) -> CheckResult:
    """The steepest downward face off the plate, over every body in the
    subtree, each as modelled and on its own plate, leaving out a round that
    prints (`max_round_top`): the lint's own `overhangs` reading against the
    check's limit, so the two agree face for face. No downward face
    measures 0deg."""
    limit = decl.a if decl.a is not None else profile.max_overhang
    expected = Bound("<=", limit)
    steepest, where, location = 0.0, None, None
    for built, shape in _local_bodies(node):
        for found in overhangs(shape, profile.print_direction, limit.value, profile.max_round_top.value,
                               everything=True, plate=profile.layer_height.value):
            if found.angle > steepest:
                steepest, where, location = found.angle, built.part.path, built.to_world(found.location)
    measured = Quantity(steepest, "angle")
    if steepest > limit.value + OVERHANG_MARGIN:
        return _result(node, decl, FAIL, f"a face in {where} overhangs {measured} from vertical, expected {expected} "
                       "(heuristic: ignores bridges/supports)", measured, expected, location=location)
    return _result(node, decl, PASS, f"steepest overhang is {measured}", measured, expected, location=location)


# --- no_interference / fits ------------------------------------------------------------


def _common(a, b) -> tuple[float, tuple | None]:
    """`(volume, centroid)` of the overlap of `a` and `b`; centroid None
    when there is no overlap."""
    op = BRepAlgoAPI_Common(a, b)
    if not op.IsDone():
        raise _KernelFailure("boolean common did not finish")
    props = volume_props(op.Shape())  # exact on a freeform overlap
    v = max(props.Mass(), 0.0)
    if v <= _EPS:
        return 0.0, None
    c = props.CentreOfMass()
    return v, (c.X(), c.Y(), c.Z())


def _solutions(a, b) -> tuple[float, list[tuple[tuple, tuple]]]:
    """`(distance, [(point on a, point on b), ...])` for every closest pair.
    OCCT sometimes reports an on-edge solution's point as the origin; pairs
    whose points are not `distance` apart are dropped as bogus."""
    dist = BRepExtrema_DistShapeShape(a, b)
    if not dist.IsDone() or dist.NbSolution() < 1:
        raise _KernelFailure("distance computation did not finish")
    value, pairs = dist.Value(), []
    for i in range(1, dist.NbSolution() + 1):
        p, q = dist.PointOnShape1(i), dist.PointOnShape2(i)
        if abs(p.Distance(q) - value) <= _EPS:
            pairs.append(((p.X(), p.Y(), p.Z()), (q.X(), q.Y(), q.Z())))
    if not pairs:
        raise _KernelFailure("distance computation gave no consistent closest points")
    return value, pairs


def _closest(a, b) -> tuple[float, tuple]:
    """`(distance, point on b closest to a)`."""
    value, pairs = _solutions(a, b)
    return value, pairs[0][1]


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
        if gap <= _EPS and planes and all(_in_plane(p, planes) for p, _ in pairs):
            continue
        if best is None or gap < best[0] - _EPS:
            best = (gap, name, pairs[0][1])
    return best


def _in_plane(point, planes) -> bool:
    """Whether `point` lies within `_EPS` of one of `planes` (`(origin, normal)`)."""
    return any(abs(sum((p - o) * n for p, o, n in zip(point, origin, normal))) <= _EPS for origin, normal in planes)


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


def _volume(v: float) -> Quantity:
    """An overlap volume in mm³, 0 below `_EPS`."""
    return Quantity(0.0 if v <= _EPS else float(v), "volume")


def _no_interference(node: Built, decl: NoInterference, a: Built, b: Built) -> CheckResult:
    """Every unit of `a` against every unit of `b` (`_units`: a pattern's
    instances; the pairs of one pattern against itself). The measured
    volume is the total overlap, the location the first overlap's centroid,
    else the closest point."""
    ua, ub = _units(a), _units(b)
    same = a.part is b.part
    pairs = [(x, y) for i, x in enumerate(ua) for j, y in enumerate(ub) if not same or i < j]
    shapes = {id(u): _shape(u) for u in ua + ub}
    total, clashes, where, closest = 0.0, [], None, None
    for x, y in pairs:
        sx, sy = shapes[id(x)], shapes[id(y)]
        overlap, centre = _common(sx, sy)
        if overlap > _EPS:
            total += overlap
            clashes.append(f"{x.part.path} and {y.part.path} overlap by {_volume(overlap)}")
            where = where or centre
        elif not clashes:
            gap = _closest(sx, sy)
            closest = gap if closest is None or gap[0] < closest[0] else closest
    measured, expected = _volume(total), Quantity(0.0, "volume")
    if clashes:
        message = clashes[0] if len(pairs) == 1 else f"{'; '.join(clashes)} ({measured} in all)"
        return _result(node, decl, FAIL, message, measured, expected, location=where)
    return _result(node, decl, PASS, f"{a.part.path} and {b.part.path} do not overlap", measured, expected,
                   location=closest[1] if closest is not None else None)


def _compound(shapes) -> TopoDS_Compound:
    builder, out = BRep_Builder(), TopoDS_Compound()
    builder.MakeCompound(out)
    for shape in shapes:
        builder.Add(out, shape)
    return out


def _gap_faces(node: Built, face: "Port | Ref", decl: Gap) -> list:
    """The placed faces of one end of a gap: a face port of `node`'s part or
    of a direct child (forwarded ports included), or a face ref of `node`'s
    own part. Anything else is `encapsulation`; a face that is gone is
    `not-measurable` with its cause."""
    owner = node.part
    if isinstance(face, Port):
        ok = face.owner is owner or (face.owner.owner is owner and node.children.get(face.owner.name) is not None)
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


def _gap(node: Built, decl: Gap) -> CheckResult:
    """The smallest distance between the two ends' placed faces, against
    the bounds; located at the midpoint of the closest pair."""
    a, b = (_compound(_gap_faces(node, face, decl)) for face in (decl.a, decl.b))
    value, pairs = _solutions(a, b)
    value = 0.0 if value <= _EPS else value
    p, q = pairs[0]
    location = tuple((i + j) / 2 for i, j in zip(p, q))
    measured = value * mm
    problems = []
    if decl.at_least is not None and value < decl.at_least.value - _EPS:
        problems.append(f"expected >= {decl.at_least}")
    if decl.at_most is not None and value > decl.at_most.value + _EPS:
        problems.append(f"expected <= {decl.at_most}")
    bounds = [Bound(op, v) for op, v in ((">=", decl.at_least), ("<=", decl.at_most)) if v is not None]
    expected = bounds[0] if len(bounds) == 1 else " and ".join(map(str, bounds))
    if problems:
        return _result(node, decl, FAIL, f"{decl.label} is {measured}, {'; '.join(problems)}", measured, expected,
                       location=location)
    return _result(node, decl, PASS, f"{decl.label} is {measured}", measured, expected, location=location)


def _fits(node: Built, decl: Fits, x: Built, inside: Built) -> CheckResult:
    """Bounding box, interference, then the clearance to the faces of
    `inside` that `x` does not touch (see `aicad.checks.fits`), for each
    unit of `x` (a pattern's instances): the measured clearance is the
    smallest, and each unit that fails is named."""
    ins = _shape(inside)
    ib = _tight_bounds(ins)
    faces = [named for built, body in _placed_bodies(inside) for named in _named_faces(built, body)]
    expected = Bound(">=", decl.margin)
    clear, location, failures = None, None, []
    for unit in _units(x):
        xs = _shape(unit)
        xb = _tight_bounds(xs)
        outside = [axis for i, axis in enumerate("xyz") if xb[i] < ib[i] - _EPS or xb[i + 3] > ib[i + 3] + _EPS]
        overlap, where = _common(xs, ins)
        own = _clearance(xs, faces, _jointed_faces(node, unit, inside))
        problems = []
        if outside:
            problems.append(f"leaves the bounding box of {inside.part.path} along {', '.join(outside)}")
        if overlap > _EPS:
            problems.append(f"interferes with {inside.part.path} by {_volume(overlap)}")
        if own is not None and own[0] < decl.margin.value - _EPS:
            problems.append(f"is {own[0] * mm} from {own[1]}, expected {expected}")
        here = where if where is not None else own[2] if own is not None else None
        if problems:
            failures.append(f"{unit.part.path} " + "; ".join(problems))
            if len(failures) == 1:  # a failure is located at the first unit that fails
                location = here
        if own is not None and (clear is None or own[0] < clear[0] - _EPS):
            clear = own
            if not failures:  # a pass, at the smallest clearance
                location = here
        elif clear is None and location is None and not failures:
            location = here
    measured = clear[0] * mm if clear is not None else None
    if failures:
        return _result(node, decl, FAIL, "; ".join(failures), measured, expected, location=location)
    if clear is None:
        return _result(node, decl, PASS, f"{x.part.path} fits inside {inside.part.path}, jointed to every face of it",
                       None, expected)
    return _result(node, decl, PASS, f"{x.part.path} fits inside {inside.part.path}, {measured} clear of {clear[1]}",
                   measured, expected, location=location)


# --- check ----------------------------------------------------------------------------------


def _check(node: Built, decl: Check) -> CheckResult:
    if decl.ok:
        return _result(node, decl, PASS, decl.note or "passed", decl.measured, decl.expected)
    parts = []
    if decl.measured is not None:
        parts.append(f"measured {_text(decl.measured)}")
    if decl.expected is not None:
        parts.append(f"expected {_text(decl.expected)}")
    message = ", ".join(parts) or "failed"
    return _result(node, decl, FAIL, f"{message}: {decl.fix}" if decl.fix else message, decl.measured,
                   decl.expected)
