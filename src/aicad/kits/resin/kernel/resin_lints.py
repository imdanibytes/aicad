"""The resin lints, on each `sla` part's body as modelled, turned so its print direction is up
(`aicad.process.print_direction_of`). What each measures is its `LintInfo` (`aicad.kits.resin.resin_process`), the
reading `aicad.kits.resin.kernel.resin_layers`, the limits `resin_settings.for_part`'s: the
part's resin's own, else `[sla]`'s.

A finding of `sla-supports-inside` or `sla-suction-cup` flags the faces it is read off, one finding per feature, its
worst place and the count, so `allow(code, on=self.<feature>, reason=...)` covers it. `sla-first-layers` is one finding
over the whole plate, flagging every face of it, and `sla-hard-to-wash` one over the whole part. A layer's area is no one feature's: `sla-large-layer` is allowed for
the part."""
import math

from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.TopoDS import TopoDS

from aicad.core.units import Bound, Quantity, mm
from aicad.core.vec import dot, face_axes, unit
from aicad.diagnostics import INFO, WARNING
from aicad.kernel.common import edge_faces, findings_lint
from aicad.kernel.faces import FaceKey, area, centroid, edges_of, faces_of, is_planar, plane_normal
from aicad.kernel.lint_common import face_names, face_sources, diag, face_diag, mm_text, tight_bounds, into_axis
from aicad.kernel.cnc_brep import normal_at
from aicad.kits.resin.kernel.resin_layers import FLAT, LayerReading, face_near, read
from aicad.kits.resin.kernel.unwashed import unwashed
from aicad.kits.resin.kernel.way_under import Removal, off_the_plate
from aicad.kits.resin.resin_settings import DRAIN, for_part, long_lit
from aicad.process import print_direction_of

CODES = ("sla-supports-inside", "sla-suction-cup", "sla-large-layer", "sla-first-layers", "sla-way-under",
         "sla-hard-to-wash", "sla-orientation", "sla-build-volume")
COARSE = 128  # cubes along the longest side when the ways up are compared: about 30 readings of one part
BEVEL = math.sin(math.radians(15.0))  # an edge's face leaning out over the plate by less than this is upright
NAMED = 6  # the most features a finding over the whole plate names
FINALISTS = 3  # the ways up read again on the full grid
PLACES = 3  # a direction in a message, to this many decimals


def way_up(node, profile) -> tuple:
    """`(print direction, LayerReading)` of `node`'s body, read once."""
    memo = node.__dict__.get("_resin_reading")
    if memo is None or memo[0] is not profile:
        up = print_direction_of(node.part, profile).value
        memo = node.__dict__["_resin_reading"] = (profile, up, _read(node.local_body.shape, up, for_part(node.part, profile)[0]))
    return memo[1:]


def removal(node, profile) -> Removal | None:
    """How `node`'s body comes off the build plate; None where it stands on supports."""
    memo = node.__dict__.get("_resin_removal")
    if memo is None or memo[0] is not profile:
        up, r = way_up(node, profile)
        shape = node.local_body.shape
        found = off_the_plate(shape, up, sum(area(key.face) for key in plate_faces(shape, up)[0]),
                              for_part(node.part, profile)[0]) if r.on_plate else None
        memo = node.__dict__["_resin_removal"] = (profile, found)
    return memo[1]


def _read(shape, up, sla, **cells) -> LayerReading:
    return read(shape, up, max_overhang=sla.max_overhang.value, max_ledge=sla.max_ledge.value,
                max_bridge=sla.max_bridge.value, **cells)


def over_volume(reading: LayerReading, limit) -> list[str]:
    """How `reading`'s size exceeds the build volume `limit`, in words: its footprint either way round, its height."""
    wide, deep = sorted((q.value for q in limit[:2]), reverse=True)
    length, width, height = reading.size
    out = []
    if length > wide + 1e-6 or width > deep + 1e-6:
        out.append(f"its footprint, {mm_text(length)} x {mm_text(width)}, is over the plate's {mm_text(wide)} x "
                   f"{mm_text(deep)}")
    if height > limit[2].value + 1e-6:
        out.append(f"its height, {mm_text(height)}, is over {mm_text(limit[2].value)}")
    return out


def _troubles(r: LayerReading, sla) -> tuple[list[str], float]:
    """What warns in `r`, in words, and how bad it is, to rank ways up with as many: each trouble's size against its
    limit, then the area supports hold and the height."""
    inside = [x for x in r.ledges if x.inside]
    cups = [c for c in r.cups if c.closed or c.area > sla.max_cup_area.value]
    out = []
    if over_volume(r, sla.build_volume):
        out.append("too large for the printer")
    if inside:
        out.append("supports inside")
    if cups:
        out.append("a suction cup")
    if r.largest > sla.max_layer_area.value:
        out.append(f"a {_area(r.largest)} layer")
    held = sum(x.area for x in r.ledges)
    return out, (r.largest / sla.max_layer_area.value + sum(c.area for c in cups) / sla.max_cup_area.value
                 + (held + sum(x.area for x in inside)) / sla.max_layer_area.value
                 + r.size[2] / sla.build_volume[2].value)


def ways_up(tilt: float) -> list[tuple]:
    """The directions `sla-orientation` tries: each axis up, then each tilted `tilt` degrees toward its four
    neighbours."""
    axes = [tuple(float(s * (i == k)) for i in range(3)) for k in (2, 1, 0) for s in (1, -1)]
    if tilt <= 0:
        return axes
    c, s = math.cos(math.radians(tilt)), math.sin(math.radians(tilt))
    return axes + [tuple(round(c * x + s * y, PLACES) + 0.0 for x, y in zip(a, b))
                   for a in axes for b in axes if dot(a, b) == 0]


def _area(mm2: float) -> str:
    return f"{mm2:.3g}mm²" if mm2 < 100 else f"{mm2:.0f}mm²"


def findings(node, profile) -> list:
    """Every resin finding on `node`'s body, made once per node and profile."""
    memo = node.__dict__.get("_resin_findings")
    if memo is None or memo[0] is not profile:
        memo = node.__dict__["_resin_findings"] = (profile, _made(node, profile))
    return memo[1]


def _made(node, profile) -> list:
    part, shape = node.part, node.local_body.shape
    sla, said = for_part(part, profile)
    names, source = face_names(node), face_sources(node)
    up, r = way_up(node, profile)
    out = []

    def by_feature(code: str, places: list, words) -> None:
        """One finding per feature of `places`, `(size, face, point, what)`, worst first; `words(what, more)`."""
        groups: dict = {}
        for place in sorted(places, key=lambda p: -p[0]):
            face = place[1]
            key = frozenset(str(t.feature) for t in source.table.get(FaceKey(face), ())) if face is not None else None
            groups.setdefault(key, []).append(place)
        for (size, face, point, what), *more in groups.values():
            faces = [f for f in (face, *(m[1] for m in more)) if f is not None]
            where = f" at {names(face)}" if face is not None else ""
            count = f" ({len(more) + 1} places, this the worst)" if more else ""
            text, fields = words(what, where, count)
            out.append(face_diag("warning", code, part, text, source, faces, location=point, **fields))

    def ledge(x, where, count) -> tuple:
        bridge = not math.isinf(x.span)
        key, size = ("max_bridge", x.span) if bridge else ("max_ledge", x.reach)
        limit = getattr(sla, key)
        reach = (f"spans {mm_text(size)} between what holds it" if bridge else "starts in mid-air" if math.isinf(size)
                 else f"reaches {mm_text(size)} past what holds it")
        return (f"a ceiling or ledge{where} {reach}, so it prints on supports standing inside the part{count}; fix: "
                f"print the part another way up, give it a pointed or 45deg top, or shorten it to {limit} "
                f"(limit: {said[key]})",
                dict(measured=None if math.isinf(size) else size * mm, expected=Bound("<=", limit)))

    def cup(c, where, count) -> tuple:
        if c.closed:
            return (f"a hollow{where}, {_area(c.area)} across, is closed all round{count}: it keeps liquid resin in "
                    f"and pulls a vacuum as it prints; fix: drain it through a hole of {DRAIN} or more", {})
        return (f"a hollow{where} is sealed {mm_text(c.depth)} deep while {_area(c.area)} of it lies open on the "
                f"film{count}: each lift pulls a vacuum in it; fix: vent it where it starts, through a slot or hole of "
                f"{DRAIN} or more, or print the part another way up (limit: {said['max_cup_area']})",
                dict(measured=Quantity(c.area, "area"), expected=Bound("<=", sla.max_cup_area)))

    by_feature("sla-supports-inside", [(x.area, face_near(shape, x.point), x.point, x) for x in r.ledges if x.inside],
               ledge)
    by_feature("sla-suction-cup", [(c.area, face_near(shape, c.point), c.point, c) for c in r.cups
                                   if c.closed or c.area > sla.max_cup_area.value], cup)
    if r.largest > sla.max_layer_area.value:
        out.append(diag(WARNING, "sla-large-layer", part,
                        f"the layer {mm_text(r.largest_at)} up cures {_area(r.largest)} at once: each lift peels that off "
                        f"the film; fix: tilt the part (print_direction), break the area up with slots, or lift slowly "
                        f"and allow it (limit: {said['max_layer_area']})",
                        measured=Quantity(r.largest, "area"), expected=Bound("<=", sla.max_layer_area)))
    bare = _unbevelled(shape, up, sla) if r.on_plate else []
    if bare:
        out.append(face_diag("warning", "sla-first-layers", part,
                             f"{len(bare)} faces rise from the build plate with no bevel past the first layers ({_made_by(source, [f for f, _ in bare])}"
                             f"): the first {mm_text(long_lit(sla))} gets extra exposure ({sla.bottom_layers} bottom layers and "
                             f"{sla.transition_layers} that fade), which swells edges outward and holes inward, so a fit jams "
                             f"there; fix: bevel those that must fit by {mm_text(math.ceil(10 * _bevel(sla) - 1e-6) / 10)} or more "
                             f"(limit: {said['first_layer_bevel']})", source, [f for f, _ in bare],
                             location=bare[0][1], expected=Bound(">=", _bevel(sla) * mm)))
    off = removal(node, profile)
    if off is not None and off.places < off.needed:
        wide, deep, high = sla.pry_gap
        tall = math.ceil(off.stuck * off.lever / sla.max_hand_hold.value)
        taller = f", or make it {tall}mm tall, to lever off by hand" if tall <= sla.build_volume[2].value else ""
        out.append(diag(WARNING, "sla-way-under", part,
                        f"it will be hard to get off the build plate: {_area(off.stuck)} of it lies flat there, it is too low "
                        f"to lever off by hand, and a flat screwdriver gets under it in {off.places} of the "
                        f"{off.needed} places it wants (a notch with {wide} x {deep} x {high} high left open: its roof fills in as the "
                        f"layers over it are lit, by up to {sla.roof_fill}); fix: resin.PryNotch(<the face on the "
                        f"plate>, <a flat side>), put less of it on the plate{taller} (limits: "
                        f"{said['max_hand_hold']}; {said['max_stuck_area']}; {said['roof_fill']})",
                        measured=Quantity(off.hold, "area"), expected=Bound("<=", sla.max_hand_hold)))
    shut = unwashed(shape, sla.brush_gap.value)
    if shut:
        least = shut[0]
        walls = [f for p in shut for f in (*p.walls, *([p.floor] if p.floor else []))]
        many = f"{len(shut)} narrow places" if len(shut) > 1 else "a narrow place"
        out.append(face_diag("warning", "sla-hard-to-wash", part,
                             f"a brush can't get into {many} walled in at the sides ({_made_by(source, walls)}), the "
                             f"narrowest {mm_text(least.wide)} across and {mm_text(least.deep)} deep: resin can stay there through the wash and "
                             f"cure; fix: make them {sla.brush_gap} or more across, curves included, or shallower, or open one side "
                             f"(limit: {said['brush_gap']})", source, walls, location=least.point,
                             measured=Quantity(least.wide, "length"), expected=Bound(">=", sla.brush_gap)))
    over = over_volume(r, sla.build_volume)
    if over:
        out.append(diag(WARNING, "sla-build-volume", part, f"printed this way up, {' and '.join(over)} ([sla] "
                        f"build_volume); fix: split the part, turn it, or print it on a larger printer"))
    if any(d.code not in ("sla-first-layers", "sla-way-under", "sla-hard-to-wash") for d in out):
        out += _orientation(part, shape, r, sla)
    return out


def plate_faces(shape, up) -> tuple:
    """`(the faces lying on the build plate, up as a unit, the frame it is an axis of, the plate's height in it)`."""
    d = unit(up)
    frame = into_axis(d, face_axes(d)[0])
    floor = tight_bounds(shape, frame)[2]
    return ({FaceKey(f) for f in faces_of(shape) if is_planar(f) and dot(plane_normal(f), d) < FLAT - 1
             and dot(centroid(f), d) < floor + 1e-4}, d, frame, floor)


def _made_by(source, faces) -> str:
    """The features that made `faces`, `NAMED` of them by name."""
    named = sorted({min(made) for f in faces if (made := {str(t.feature) for t in source.table.get(FaceKey(f), ())})})
    return ", ".join(named[:NAMED]) + (f" and {len(named) - NAMED} more features" if len(named) > NAMED else "")


def _bevel(sla) -> float:
    """How high (mm) the bevel of an edge on the plate must be: past every layer that swells."""
    return max(sla.first_layer_bevel.value, long_lit(sla))


def _unbevelled(shape, up, sla) -> list:
    """`(face, point)` of each face that leaves the build plate upright (or leaning in) at an edge of a face
    lying on it, or whose bevel is lower than `_bevel`."""
    if sla.first_layer_bevel.value <= 0:
        return []
    plate, d, frame, floor = plate_faces(shape, up)
    least = _bevel(sla)
    beside, out, seen = edge_faces(shape), [], set()
    for edge in (e for key in plate for e in edges_of(key.face)):
        for face in map(TopoDS.Face, beside.FindFromKey(edge)):
            key = FaceKey(face)
            if key in plate or key in seen:
                continue
            seen.add(key)
            curve = BRepAdaptor_Curve(edge)
            p = curve.Value((curve.FirstParameter() + curve.LastParameter()) / 2)
            point = (p.X(), p.Y(), p.Z())
            normal = normal_at(face, point)
            height = tight_bounds(face, frame)[5] - floor
            if normal is None or (-dot(normal, d) > BEVEL and height >= least - 1e-6):
                continue
            out.append((face, point))
    return out


def _orientation(part, shape, r: LayerReading, sla) -> list:
    """`sla-orientation`: the way up with the fewest troubles, where that is fewer than `r`, the present one's reading,
    has: the ways are ranked on a coarse grid, and the best `FINALISTS` read again as finely as `r`."""

    def ranked(ways, **cells) -> list:
        read_ = [(way, _read(shape, way, sla, **cells)) for way in ways]
        rows = [(*_troubles(got, sla), way, got) for way, got in read_]
        return sorted(rows, key=lambda row: (len(row[0]), row[1]))

    first = [row[2] for row in ranked(ways_up(sla.tilt.value), cells=COARSE)[:FINALISTS]]
    left, _, way, best = ranked(first)[0]
    now, _ = _troubles(r, sla)
    if len(left) >= len(now):
        return []
    held = sum(x.area for x in best.ledges)
    stands = "flat on the plate" if best.on_plate else "on supports"
    supports = f", with supports under {_area(held)} more" if held else ""
    return [diag(INFO, "sla-orientation", part,
                 f"print_direction = ({', '.join(f'{c:g}' for c in way)}) prints it {stands} with "
                 f"{' and '.join(left) or 'none of these warnings'}, where this way up has {' and '.join(now)}: its "
                 f"largest layer {_area(best.largest)}, {mm_text(best.size[2])} tall{supports}")]


def lint(code: str):
    """The body lint of `code` (`aicad.kernel.lint.body_lints`)."""
    return findings_lint(findings, code)
