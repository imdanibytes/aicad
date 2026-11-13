"""`mech.trips_ok` measured (W3 spec §6; plan Decisions 22 to 28), and `turns`' pressed pairs (Decision 24).

The actuator's contact line is its `actuator` port's frame, placed: through the contact point at its free position,
along its stroke, out of the switch. At each pose of the slide, from the range's far side of the end to 30mm past
it, every `STEP` (0.25mm, the plan's: W3 fix batch 9 measured it on a 300mm slide with a 40-hole plate striker at
under 0.8s for the whole check, against the plan's 2s), the line is moved by the inverse of the striker's motion (no
shape copied: Measured 2) and cut with each striker's placed solids (`BRepIntCurveSurface_Inter`): a lever's
depression is how far behind the tip the striker's nearest face lies, a sensor's gap how far in front of its face the
target lies. Each threshold crossing is bisected to 0.001mm. The hard stop is the first contact of the slide's moving
parts with any still part but the actuator (the case counts), found by the stroke sweep
(`kernel.measure.sweep_samples`) from the end to the latest trip + d + `ROOM` (3mm; rules 2 and 3 read only up to the
latest trip + d): a contact that begins in that stroke, not one the slide already carries at the end (`_hard_stop`,
W3 fix batch 13: a pair a `turns` in the same checks() lets touch, its `allow=`, is swept with it), unless the stroke
drives that one deeper (fix batch 15: its overlap grows); a carried contact no `turns` of the slide sweeps fails
("carried contact"), as nothing else judges it over the travel. The trip
tolerance `t` is the row's op_tol plus the mount's: none when `adjusted` and the mount can be set (`_host`), ISO
2768-m when the host its screw goes into (the connection graph, `kernel.connections`) is machined, else Omron's
+/-0.4.

W3 fix batch 14: `adjusted=True` is read, not taken (`_slotted_mount`). A lever's mount can be set when the screws
joining the switch to its host, or (one level out) its host to the next part, pass slots whose long axis runs along
the travel (within 5deg, `AXIS_COS`), each screw free at least the round hole's tolerance each way (the next part's
added one level out), and the switch's locating post, where it has one, sits in a slot too (a post in a round hole
pins the case). Else adjusted=True fails "set at assembly", naming the slot to cut (`slot=`, `along=`) or
`adjusted=False`, and t takes the round tolerance. A sensor's mount is read the same way (W3 fix batch 15): one held
by its own nuts in a bracket (every catalogue sensor: none has screw holes) shows no screw into a host, so
adjusted=True fails on it, naming `adjusted=False`. With `seek_only`, the
record's "seek only" input says what the pass leans on (soft limits, the homing seek), for the fab pack's
commissioning note.

The mount's tolerance `t_m` is taken both ways (fix batch 9, the Task 8 review's I2): along the line (the depression
or the gap, +/-t_m) and across it, along the travel: a lever's hole error along its holes' line (its mounting face's
x), a sensor's across its axis, each measured by moving the line +/-t_m that way (a dog's trip moves along the
travel; head-on, nothing does).

The four rules, as depressions (Decision 26; `dep` the depression, `op_lo` and `op_hi` the depressions the switch
may operate at, `limit` = fp - (op + op_tol) + 0.9 ot), each over the line as built and moved by the mount's error:
1. no false trip: `dep + t_m < op_lo` everywhere up to the travel's end;
2. in time: the latest trip (`dep - t_m >= op_hi`) plus `d` is at or before the hard stop;
3. not crushed: `dep + t_m <= limit` up to where the axis stops (min(hard stop, latest trip + d)), and held: past
   its release point (`dep - t_m >= op_hi - md`) from each latest trip to where the axis stops after it (a dog's
   flat long enough);
4. pull-off: `pull_off > md`.
And struck on its line (fix batch 9, I1): each striker swept against the actuator's envelope (`_envelope`), no
deeper anywhere in it than its line accounts for. `turns` leaves a striker's pairs with the actuator to the `trips`
that so measures them, on a sweep along its slide alone (`sweep_pressed`).
A sensor (Decision 27) operates between where the target's gap falls within `sa x factor(material)` (assured, with
`+ t_m` on the gap: the latest trip) and `1.21 x sn x factor` (the farthest a unit may operate, IEC 60947-5-2's Sr
within 10% of Sn and Su within 10% of Sr; with `- t_m`: the earliest), its target never touching its face (`gap -
t_m > 0`); a slot sensor where its beam (across the slot) first meets the flag."""
import importlib
import math

from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.BRepIntCurveSurface import BRepIntCurveSurface_Inter
from OCP.gp import gp_Dir, gp_Lin, gp_Pnt, gp_Trsf, gp_Vec

from aicad.kernel.nondestructive import nd_common
from aicad.checks import FAIL, PASS, Input, RigidSweep, Swept, short_name
from aicad.core.graph import ModelError
from aicad.core.units import Quantity

tr = importlib.import_module("aicad.kits.mech.trips")  # the module (`aicad.kits.mech.trips` the function names it)

STEP = 0.25  # mm of slide: the depression's samples (Decision 26; fix batch 9 measured the cost: the module)
PAST = 30.0  # mm: how far past the travel's end the depression is read
FINE = 0.001  # mm: each threshold crossing bisected to this
TOUCH = 1e-6  # mm: a gap this small touches
ROOM = 3.0  # mm: the hard stop is searched to the latest trip + d + this
BEFORE = 1.0  # mm: a contact touching at the travel's end and this far inside it is carried, not run into
LINE = 100.0  # mm: "not struck" measures an edge this far each side of the tip along the line
HARD_STEPS = 4  # the hard-stop sweep's samples (both ends: 5); the sweep bisects between them (1.6s on the router's X)
MATERIALS = (("alumin", "aluminium"), ("stainless", "stainless"), ("steel", "steel"), ("brass", "brass"),
             ("copper", "copper"))  # a material name's start -> a sensor row's `factors` key


def _mm(v: float) -> str:
    """A length as a message gives it: 0.01mm, trailing zeros dropped ("1.1mm", "103.4mm")."""
    text = f"{v:.2f}".rstrip("0").rstrip(".")
    return f"{'0' if text in ('-0', '') else text}mm"


def _q(v: float, dim: str = "length") -> Quantity:
    return Quantity(round(v, 6), dim)


# --- the line ------------------------------------------------------------------------------------------------------


class _Shape:
    """A striker's placed shape and its box, which a line misses before it is cut (Bnd_Box.IsOut)."""

    def __init__(self, shape):
        self.shape, self.box = shape, Bnd_Box()
        BRepBndLib.Add_s(shape, self.box, False)
        self.box.Enlarge(1e-3)


def _wrapped(shapes) -> list:
    return [x if isinstance(x, _Shape) else _Shape(x) for x in shapes]


def _hits(item: _Shape, origin, direction) -> list[float]:
    """The parameters along the line through `origin` along `direction` (unit) where it crosses `item`'s shape,
    sorted; none when the line misses its box."""
    line = gp_Lin(origin, direction)
    if item.box.IsOut(line):
        return []
    inter = BRepIntCurveSurface_Inter()
    inter.Init(item.shape, line, 1e-7)
    out = []
    while inter.More():
        out.append(inter.W())
        inter.Next()
    return sorted(out)


def _moved_line(line, trsf: gp_Trsf | None):
    origin, n = gp_Pnt(*line[0]), gp_Dir(*line[1])
    if trsf is None:
        return origin, n
    return origin.Transformed(trsf), n.Transformed(trsf)


def _depth(ws, deepest: float) -> float | None:
    """A depression from a shape's crossings: how far behind the tip the nearest crossing within `deepest` lies (0
    ahead of it), `deepest` when the shape holds the line's point there (through the switch); None: none within."""
    if sum(1 for w in ws if w < -deepest) % 2:
        return deepest
    near = [w for w in ws if w >= -deepest]
    return max(0.0, -near[0]) if near else None


def depression(line, shapes, poses, deepest: float = math.inf) -> list:
    """Each pose's depression of the actuator whose contact line is `line` (`(origin, n)`, world: the tip at its free
    position and its stroke, out of the switch) by `shapes` (world, as placed), each pose the transform that takes
    the line into the shapes' own placement (the inverse of the striker's motion relative to the switch; None: as
    placed): no shape is copied, and a shape whose box the line misses is not cut. A shape's depression is how far
    behind the tip its nearest crossing lies (0 when it lies ahead), read within `deepest` behind it (a part far
    behind the switch on the same line is no striker), `deepest` when the shape holds the line there; a pose is None
    when the line meets no shape."""
    items = _wrapped(shapes)
    out = []
    for trsf in poses:
        origin, n = _moved_line(line, trsf)
        got = [_depth(_hits(item, origin, n), deepest) for item in items]
        got = [g for g in got if g is not None]
        out.append(max(got) if got else None)
    return out


SENSOR_BEHIND = 5.0  # mm: a target overlapping a sensor's face is read this far behind it (a part farther behind,
# past the sensor's own body, is no target)


def _gap(item: _Shape, origin, n) -> float | None:
    """A sensor's gap to `item` along its axis: 0 where it overlaps the face, else its nearest crossing ahead, None
    for none."""
    ws = _hits(item, origin, n)
    if sum(1 for w in ws if -SENSOR_BEHIND <= w < -TOUCH) % 2:
        return 0.0
    ahead = [w for w in ws if w >= -TOUCH]
    return max(0.0, ahead[0]) if ahead else None


def _blocked(item: _Shape, origin, n, half: float) -> bool:
    """Whether `item` meets a slot sensor's beam, the segment `half` each side of its centre along `n`."""
    ws = _hits(item, origin, n)
    return any(abs(w) <= half for w in ws) or sum(1 for w in ws if -half - SENSOR_BEHIND <= w < -half) % 2 == 1


def _off_line(line, shapes, trsfs) -> float:
    """How far off the line the nearest shape lies: an edge `LINE` each side of the tip, against each shape."""
    best = math.inf
    for shape, trsf in zip(shapes, trsfs):
        origin, n = _moved_line(line, trsf)
        a, b = origin.Translated(_vec(n, -LINE)), origin.Translated(_vec(n, LINE))
        edge = BRepBuilderAPI_MakeEdge(a, b).Edge()
        d = BRepExtrema_DistShapeShape(edge, shape.shape if isinstance(shape, _Shape) else shape)
        if d.IsDone():
            best = min(best, d.Value())
    return best


def _short(line, shapes, trsfs) -> float | None:
    """How far ahead of the tip the nearest shape on the line lies (a striker in line that stops short), None when
    none crosses the line ahead of it."""
    best = None
    for shape, trsf in zip(shapes, trsfs):
        origin, n = _moved_line(line, trsf)
        ahead = [w for w in _hits(shape if isinstance(shape, _Shape) else _Shape(shape), origin, n) if w >= 0]
        if ahead:
            best = ahead[0] if best is None else min(best, ahead[0])
    return best


def _vec(n, k: float):
    return gp_Vec(n.X() * k, n.Y() * k, n.Z() * k)


# --- the inputs ----------------------------------------------------------------------------------------------------


def speeds(decl, declared) -> tuple:
    """`(speed mm/s, accel mm/s², speed's source, accel's source)` (Decision 23): `speed=`/`accel=`; else, with
    `seek_only`, grbl's 500mm/min seek; else the `drives` declared on the slide in the same checks(); a figure still
    missing is refused (`bad-check-args`), naming `speed=self.x.speed, accel=self.x.accel`."""
    drives = next((d for d in declared if type(d).__name__ == "Drives"
                   and (getattr(d, "slide", None) is decl.slide or getattr(d, "load", None) is decl.slide)), None)
    speed = accel = None
    if decl.speed is not None:
        speed, said = decl.speed.value, "trips(speed=)"
    elif decl.seek_only:
        speed, said = tr.SEEK_SPEED, f"grbl's homing seek, 500mm/min ({tr.GRBL_DEFAULTS.title}: {tr.GRBL_DEFAULTS.url})"
    elif drives is not None and drives.speed is not None:
        speed, said = drives.speed.value, f"{_named(drives)}'s speed"
    if decl.accel is not None:
        accel, told = decl.accel.value, "trips(accel=)"
    elif drives is not None and drives.accel is not None:
        accel, told = drives.accel.value, f"{_named(drives)}'s accel"
    if speed is None or accel is None:
        what = " and ".join(w for w, v in (("speed", speed), ("acceleration", accel)) if v is None)
        raise ModelError(f"{decl.label}: no {what} for the stopping distance d = v²/2a: give the axis's rapid, "
                         f"trips(..., speed=self.x.speed, accel=self.x.accel) (a stage's own figures), declare "
                         f"mech.drives_ok(...) on the slide in the same checks(), or seek_only=True with accel= for a "
                         f"switch only the homing seek reaches", code="bad-check-args", source=decl.source)
    return speed, accel, said, told


def _named(decl) -> str:
    """A sibling declaration's label, "drives" when it cannot be named (no motor)."""
    try:
        return decl.label
    except Exception:  # builtin-ok: a name for the record never fails the check
        return "drives"


AXIS_COS = math.cos(math.radians(5.0))  # a slot runs along the travel within 5deg


def _host(node, decl, profile, motion=None) -> tuple:
    """`(t_mount mm, why, a failure or None, the slots read or "")`: the mount's tolerance (Decision 25) by the host the switch's screw
    goes into. `LimitSwitch(adjusted=True)` takes 0 only where the geometry lets it be set (W3 fix batch 14,
    `_slotted_mount`): a lever's or plunger's mount screws through slots along the travel (`motion`), free at least
    the round hole's tolerance each way; otherwise the round hole's tolerance and the failure naming the fix. A
    sensor's the same way (W3 fix batch 15): its nuts and its bracket's hole are not modelled, so one held so shows
    no screw and fails adjusted=True, naming the fix."""
    from aicad.kernel.connections import graph
    from aicad.kernel.units import rel, view

    sw = decl.switch
    g = name = None
    try:
        g = graph(view(node))
        name = rel(node, sw.case)
    except Exception as err:  # builtin-ok: no graph, no host: the unmachined default, said
        t, why = 0.4, f"+/-0.4: Omron's general tolerance ({tr.OMRON_GENERAL.url}); its host not read ({err})"
    else:
        t, why = _round_host(g, name, profile)
    if not sw.adjusted:
        return t, why, None, ""
    if g is None:
        return t, why, (f"adjusted=True, but its mount could not be read, so nothing shows it can be set: {why}"), ""
    ok, said = _slotted_mount(node, decl, g, name, motion, t, profile)
    if not ok and sw.spec.family not in ("lever", "plunger"):  # W3 fix batch 15 (review M4): read, as a lever's
        said += ("; a sensor held by its own nuts in a bracket is not read (the nuts and the bracket's hole are not "
                 "modelled), so give adjusted=False (its mount's tolerance then counted)")
    if ok:
        return 0.0, (f"0: set at assembly (LimitSwitch(adjusted=True)): {said}; the round hole's would be {why}; the "
                     f"fab pack's build order notes the setting"), None, said
    return t, f"{why}; adjusted=True not taken: {said}", f"adjusted=True, but {said}", ""


def _round_host(g, name: str, profile) -> tuple:
    """`(t_mount mm, why)` of a switch's mount on round holes: by the host the switch's screw goes into."""
    host = None
    screw = next((sc for sc in g.all_screws if name in (sc.a, sc.b)), None)
    if screw is not None:
        other = screw.b if screw.a == name else screw.a
        host = (g.kids[other], screw.point, other)
    if host is None:
        return 0.4, (f"+/-0.4: Omron's general tolerance ({tr.OMRON_GENERAL.title}, {tr.OMRON_GENERAL.where}): no "
                     f"screw of its mount found into a host, taken as unmachined")
    return _tol_at(*host, profile)


def _tol_at(built, point, name: str, profile) -> tuple:
    """`(t mm, why)`: the position tolerance of a hole at `point` (world) in `built` (the part `name`): ISO 2768-m by
    its distance from the part's datum where it is machined, else Omron's +/-0.4."""
    from aicad.process import machined, process_of

    process = process_of(built.part, profile, strict=False).value
    if machined(built.part, profile):
        origin = built.to_world((0.0, 0.0, 0.0))
        dist = math.dist(point, origin)
        tol = tr.iso_2768_m(dist)
        return tol, (f"+/-{tol:g}: ISO 2768-m for its hole {dist:.1f}mm from {name}'s datum (assumed: the hole "
                     f"dimensioned from {name}'s origin; a drawing that dimensions it from a nearer edge reads less) "
                     f"({name} is {process}: "
                     f"{tr.ISO_2768_M.title}, {tr.ISO_2768_M.url}, {tr.ISO_2768_M.note})")
    return 0.4, (f"+/-0.4: Omron's general tolerance for holes on a printed host ({name} is {process}; "
                 f"{tr.OMRON_GENERAL.title}, {tr.OMRON_GENERAL.where}; {tr.OMRON_GENERAL.note})")


def _slot_of(node, sc, travel) -> tuple | None:
    """`(holes, cos to the travel, free each way from the screw (mm), along, its axis's name)` of screw `sc`'s
    slotted hole (its through or into Holes; W3 fix batch 14), None when neither is slotted."""
    from aicad.hole.kernel.hole_checks import _world, hole_axes, in_slot, screw_mouth, slot_world
    from aicad.kernel.units import _below

    for holes in (sc.through, sc.into):
        if getattr(holes.spec, "slot_length", None) is None:
            continue
        unit = _below(node, holes.owner)
        if unit is None:
            continue
        for a in hole_axes(unit, holes):
            if screw_mouth(unit, a, holes, sc.point) is None:
                continue
            mouth, into, _ = _world(unit, a)
            slot = slot_world(unit, a, holes.spec)
            along = in_slot(mouth, into, sc.point, slot)[1]
            cos = abs(sum(x * y for x, y in zip(slot[0], travel)))
            return holes, cos, slot[1] - abs(along), along, _pt(slot[0], 3)
    return None


def _joint(node, screws, travel, need: float) -> tuple:
    """`(ok, words)`: whether every screw of one joint passes a slot along `travel` (within 5deg) free `need` each
    way from where it sits."""
    found, bad = [], None
    for sc in screws:
        got = _slot_of(node, sc, travel)
        if got is None:
            return False, f"its screw from {sc.a} into {sc.b} passes round holes"
        holes, cos, room, along, axis = got
        if cos < AXIS_COS:
            bad = bad or (f"{holes.path}'s slot runs along {axis}, {math.degrees(math.acos(min(1.0, cos))):.0f}deg "
                          f"off the travel {_pt(travel, 3)}: slot it along the travel")
        elif room < need - 1e-9:
            bad = bad or (f"{holes.path}'s slot leaves its screw {_mm(max(room, 0.0))} free one way (at "
                          f"{along:+.2f}mm of +/-{_mm(holes.spec.slot_length.value / 2)}), under the +/-{_mm(need)} "
                          f"its round hole's tolerance asks: lengthen it to at least "
                          f"{_mm(2 * (need + abs(along)))} free, or centre the screw in it")
        found.append((holes.path, room))
    if bad:
        return False, bad
    return True, (f"{', '.join(sorted({p for p, _ in found}))}: each screw {_mm(min(r for _, r in found))} free "
                  f"each way at least, of the +/-{_mm(need)} needed")


def _post_axis(node, decl) -> tuple | None:
    """`(origin, direction, diameter, length)` of the switch's locating post (a D2HW's -C) in world, None for none."""
    from aicad.kernel.evaluate import port_frame
    from aicad.electrics.device_catalogue import case_post

    sw = decl.switch
    post = case_post(sw.spec)
    if "post" not in sw.ports or post is None:
        return None
    frame = port_frame(node, sw.ports["post"])
    return tuple(frame.origin), tuple(frame.n), post[0], post[1]


def _on_post(point, post) -> bool:
    """Whether a joint's point lies on the post's axis (the graph reads a post in its hole as a coaxial pair)."""
    if post is None:
        return False
    o, n, d, _ = post
    v = tuple(p - c for p, c in zip(point, o))
    along = sum(a * b for a, b in zip(v, n))
    return math.dist(v, tuple(along * a for a in n)) < d / 2


def _post_free(node, decl, g, host: str, travel, need: float) -> str | None:
    """None where the switch's locating post (a D2HW's -C) can move `need` each way along `travel` in its host
    `host` (its hole slotted, or no post); else why not (W3 fix batch 14)."""
    from OCP.BRepClass3d import BRepClass3d_SolidClassifier
    from OCP.TopAbs import TopAbs_IN

    post = _post_axis(node, decl)
    if post is None:
        return None
    o, n, d, length = post
    shape = g.kids[host].shape
    for share in (0.25, 0.5, 0.75):
        for k in (-1.0, 1.0):
            p = tuple(c + share * length * a + k * (need + d / 2) * t for c, a, t in zip(o, n, travel))
            if BRepClass3d_SolidClassifier(shape, gp_Pnt(*p), 1e-6).State() == TopAbs_IN:
                return (f"its {d:g}mm locating post sits in {host}'s plain hole, which pins it however its screws are "
                        f"slotted: make the post's hole a slot too, at least {_mm(d + 2 * need)} long along the "
                        f"travel {_pt(travel, 3)}")
    return None


def _slotted_mount(node, decl, g, name: str, motion, need: float, profile=None) -> tuple:
    """`(ok, words)` (W3 fix batch 14): whether an adjusted lever's mount can be set along the travel: the screws
    joining its case to its host pass slots along the travel free at least `need` (the round hole's tolerance) each
    way, its locating post's hole slotted with them (`_post_free`); or its host is fixed by screws that all pass such
    slots into the next part (a bracket set on slots), free the round hole's tolerance and that part's holes' own
    (`_tol_at`: the errors the setting takes up) each way. Else the words name the fix."""
    if motion is None:
        return False, "no striker moves along a travel, so no slot can be judged: give striker= the part that moves"
    travel = (motion.X(), motion.Y(), motion.Z())
    base = need
    own = {name, *(n for n in g.kids if n.startswith(name.rpartition(".")[0] + ".") and name.count(".") > 0)}
    post = _post_axis(node, decl)  # the post in its hole is no screw: _post_free judges it
    first = [sc for sc in g.all_screws if name in (sc.a, sc.b) and not _on_post(sc.point, post)]
    if not first:
        return False, ("no screw of its mount is found into a host, so nothing shows it can be set: screw it to a "
                       f"bracket through slots along the travel {_pt(travel, 3)}")
    hosts = {sc.b if sc.a == name else sc.a for sc in first}
    ok, said = _joint(node, first, travel, need)
    host = next(iter(hosts))
    if ok:
        blocked = _post_free(node, decl, g, host, travel, need)
        if blocked is None:
            return True, f"its screws into {host} pass slots along the travel ({said})"
        return False, blocked
    if len(hosts) == 1:
        nxt = [sc for sc in g.all_screws if host in (sc.a, sc.b) and not ({sc.a, sc.b} & own)]
        if nxt:
            far = nxt[0].b if nxt[0].a == host else nxt[0].a
            more, _ = _tol_at(g.kids[far], nxt[0].point, far, profile)
            need = need + more
            ok2, said2 = _joint(node, nxt, travel, need)
            if ok2:
                return True, f"its host {host} is set on slots along the travel ({said2}), the switch on it"
            said = f"{said}, and {host}'s own mount: {said2}"
    return False, (f"nothing in its mount can move: {said}: slot the bracket's holes along the travel "
                   f"{_pt(travel, 3)}, at least {_mm(2 * need)} free (hole.clearance(..., slot=..., along=...)), or "
                   f"drop adjusted (its mount then +/-{_mm(base)})")


def _factor(spec, part, profile) -> tuple:
    """`(factor or None, material name)`: a sensor row's reduction factor for the striker's material."""
    from aicad.process import material_of

    name = str(material_of(part, profile, strict=False).value)
    key = next((k for start, k in MATERIALS if name.lower().startswith(start)), None)
    return (None if key is None else spec.factor(key)), name


# --- the sweep for the hard stop -----------------------------------------------------------------------------------


def _hard_stop(node, decl, actuator, place, u_far: float, allow: tuple = (), declared=()) -> tuple:
    """`(u, a, b, present, deeper, unjudged)`: the first contact of the slide's moving parts with a still part but the
    actuator, from the travel's end to `u_far` past it (`place(u)` the slide's position), its pair's paths, `(None, "",
    "")` for none; `present` the pairs, `(a, b)`, already in contact at the end (W3 fix batch 13); `deeper` whether the
    stop is one of those getting deeper (fix batch 15); `unjudged` the present pairs no `turns` in `declared` sweeps
    along this slide (`_judged`).

    A stop is a contact the axis runs into: one that begins during the stroke, or one already there that the stroke
    drives deeper. So (W3 fix batches 13 and 15):
    - a pair a `turns` in the same checks() lets touch (its `allow=`: a cutter into its spoilboard) is swept as `turns`
      sweeps it, the part moved its allowed depth away (`kernel.measure._allowed`): a stop only where the cutter would
      go deeper than allowed, as a lip on the spoilboard or a clamp would make it;
    - a pair still touching at the end, and `BEFORE` short of it, inside the travel, is a contact the axis already
      carries (named, `present`): no stop while it stays as it is at the end, but swept on (`_deepens`), every
      `PRESENT_STEP` and bisected, and a stop where its overlap (the two solids' common volume) grows past the end's
      by `DEEPER`: a stop block set inside the travel, or a shoulder on the part a skid rides in. A deepening narrower
      than `PRESENT_STEP` between two samples may be missed. It is `turns`' to judge over the travel: one the same
      checks() do not sweep along this slide is named (`unjudged`), and `trips` fails it. A pair that touches only from
      the end on (an end block set at the travel's end) is a stop at the end, and every pair apart at the end is a stop
      wherever it first touches; a contact with the switch itself (a target in a slot sensor's walls) is always a stop.
    The other axes stay where they are built: no machine's homing order (grbl's Z first) is assumed."""
    from aicad.kernel.measure import _Bands, sweep_samples
    from aicad.kits.mech.checks import _deformable, _leaves, _units

    slide = decl.slide
    moving = [m for m in _leaves(slide.moving) if m is not actuator]
    skip = {id(p) for p in (*_leaves(slide.moving), *_leaves(slide.rides), *slide.chains)} | {id(actuator)}
    still = [u for u in _units(node.part) if id(u) not in skip and not _deformable(u)]
    if not moving or u_far <= 0:
        return None, "", "", [], False, []
    pairs = _near(node, decl, moving, still, place, u_far)
    if not pairs:
        return None, "", "", [], False, []
    at_u: dict = {}

    def at(t: float):
        u = t * u_far
        label = f"{slide.label(round(place(u), 6))} [{u:.9f}]"
        at_u[label] = u
        move = slide.shift(place(u))
        return label, tuple((m, move) for m in slide.moving)

    ts = tuple(k / HARD_STEPS for k in range(HARD_STEPS + 1))
    sweep = RigidSweep(steps=tuple(at(t) for t in ts), pairs=pairs, between=at, ts=ts, stroke=u_far,
                       name=f"{decl.label}: hard stop", source=decl.source, allow=allow)
    bands, units = _Bands(node, sweep), {}
    present: list = []
    found: list = []  # (u, a, b, deeper): each candidate stop; the first in the stroke wins

    def own(sample) -> bool:  # the switch's own case: what the check is about, never a carried contact
        return any(p.startswith(decl.switch.path + ".") for p in (sample.a, sample.b))

    seen: set = set()  # the pairs whose first touch is found
    span = u_far / HARD_STEPS
    for s in sweep_samples(node, sweep, prune=True):
        if (s.a, s.b) in present or (s.a, s.b) in seen:
            continue  # carried from before the end (`_deepens` has swept it), or its first touch found
        best = min((f[0] for f in found), default=None)
        if best is not None and at_u.get(s.label, 0.0) > best + span + 1e-9:
            break  # past the step after the earliest found: nothing later can come first
        if s.distance <= sweep.clear.value and not s.slack:
            second = s.recheck() if s.recheck is not None else None
            if second is not None and second > sweep.clear.value:
                continue  # OCCT-045: the kernel's first reading, measured apart whole
            u = at_u.get(s.label, 0.0)
            if u <= 0 and not own(s) and _pair_probe(node, sweep, s.a, s.b, bands, units)(-BEFORE / u_far)[1] \
                    is not None:
                present.append((s.a, s.b))
                deeper = _deepens(node, sweep, s.a, s.b, bands, units, u_far)
                if deeper is not None:
                    found.append((deeper, s.a, s.b, True))
                continue
            # W3 fix batch 15: the samples run in stroke order by step, but two pairs' touches refined between the same
            # two steps come in pair order, so each pair's first is kept and the earliest wins (a bump 0.4mm before
            # the end block was read past)
            seen.add((s.a, s.b))
            found.append((_finer(node, sweep, s, u, u_far, bands, units), s.a, s.b, False))
    unjudged = [p for p in present if not _judged(node, decl, *p, declared)]
    if not found:
        return None, "", "", present, False, unjudged
    u, a, b, deeper = min(found, key=lambda f: f[0])
    return u, a, b, present, deeper, unjudged


PRESENT_STEP = 0.5  # mm: a contact present at the end is swept on at this step (`_deepens`), then bisected
DEEPER = 1e-3  # mm³: its overlap grown this much past the end's is the stroke driving it deeper


def _overlap(node, sweep, a: str, b: str, bands, units: dict):
    """The sweep's pair at paths `a` and `b` as `u -> the volume (mm³) the two solids share` there, each moved as the
    sweep moves it (its `allow=` too); a boolean that does not finish reads infinite (a stop: never a pass on a reading
    that failed)."""
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    from OCP.TopLoc import TopLoc_Location

    from aicad.kernel.measure import _allowed, _by_path, _step_moves, _unit, _unit_of, rel

    x, y = (_unit_of(node, _by_path(node, p), sweep) for p in (a, b))
    ux, uy = _unit(units, x), _unit(units, y)
    kx, ky = rel(node, x.part), rel(node, y.part)

    def volume(u: float) -> float:
        _, motions = sweep.between(u / sweep.stroke)
        moves = _step_moves(node, sweep, motions)
        tx, ty = _allowed(bands, x, y, moves.get(kx), moves.get(ky))
        sx, sy = (unit.shape if t is None else unit.shape.Moved(TopLoc_Location(t)) for unit, t in ((ux, tx), (uy, ty)))
        common = nd_common(sx, sy)
        if not common.IsDone():
            return math.inf
        props = GProp_GProps()
        BRepGProp.VolumeProperties_s(common.Shape(), props)
        return abs(props.Mass())

    return volume


def _deepens(node, sweep, a: str, b: str, bands, units: dict, u_far: float) -> float | None:
    """W3 fix batch 15 (the fix batch 13 review's I3): where a pair already in contact at the travel's end first goes
    deeper than it is there (`_overlap` past the end's by `DEEPER`), swept every `PRESENT_STEP` to `u_far` and bisected
    to `FINE` x 10; None where it stays as it is (a skid riding its base, a bushing on its rod)."""
    volume = _overlap(node, sweep, a, b, bands, units)
    base = volume(0.0)
    if not math.isfinite(base):
        return 0.0
    grid = [k * PRESENT_STEP for k in range(1, int(u_far / PRESENT_STEP) + 1)]
    if not grid or grid[-1] < u_far - 1e-9:
        grid.append(u_far)
    lo = 0.0
    for u in grid:
        if volume(u) > base + DEEPER:
            hi = u
            while hi - lo > 10 * FINE:
                mid = (lo + hi) / 2
                if volume(mid) > base + DEEPER:
                    hi = mid
                else:
                    lo = mid
            return hi
        lo = u
    return None


def _judged(node, decl, a: str, b: str, declared) -> bool:
    """Whether a `turns` in `declared` (a `RigidSweep`, or a `Swept`'s sweeps) moves `decl`'s slide (its own, one of
    its members', or a grid's) and sweeps the pair at paths `a` and `b` (its pairs or pressed pairs, a group by its
    path or any part below it): the contact `_hard_stop` leaves to it is then judged over the travel."""
    from aicad.kits.mech.checks import _leaves

    slide = decl.slide

    def within(path: str, part) -> bool:
        return any(path == p.path or path.startswith(p.path + ".") for p in (part, *_leaves((part,))))

    for d in declared:
        sweeps = d.sweeps if isinstance(d, Swept) else (d,) if isinstance(d, RigidSweep) else ()
        for sw in sweeps:
            on = getattr(sw, "slide", None)
            slides = (on,) if on is not None else tuple(getattr(getattr(sw, "grid", None), "slides", ()) or ())
            if not any(x is slide or slide in getattr(x, "members", ()) for x in slides):
                continue
            for ga, gb in (*sw.pairs, *sw.pressed):
                if (within(a, ga) and within(b, gb)) or (within(a, gb) and within(b, ga)):
                    return True
    return False


def _pair_probe(node, sweep, a: str, b: str, bands, units: dict):
    """The sweep's pair at paths `a` and `b` as a probe, `t -> (distance, Sample or None)` (`kernel.measure._probe`),
    with its `allow=` and the drag chains as the sweep measures them."""
    from aicad.kernel.measure import _by_path, _node_axis, _probe, _unit, _unit_of, rel

    x, y = (_unit_of(node, _by_path(node, p), sweep) for p in (a, b))
    return _probe(node, sweep, None if rel(node, x.part) in bands else _unit(units, x),
                  None if rel(node, y.part) in bands else _unit(units, y), x, y, _node_axis(node), bands, units)


def _allowances(declared) -> tuple:
    """Every `(cutter, part, depth)` a `turns` in the same checks() allows (`RigidSweep.allow`, `Swept.allow`)."""
    out: list = []
    for d in declared:
        got = getattr(d, "allow", ())
        if isinstance(got, tuple):
            out += [a for a in got if a not in out]
    return tuple(out)


def _hit(node, a: str, b: str, deeper: bool) -> str:
    """The hard stop's pair as its message names it; one already in contact at the end that the stroke drives deeper
    says so (W3 fix batch 15)."""
    said = f"{short_name(_part(node, a))} against {short_name(_part(node, b))}"
    return f"{said}, driven deeper than it already touches at the travel's end" if deeper else said


def _unjudged_fail(node, decl, unjudged) -> tuple | None:
    """W3 fix batch 15 (the fix batch 13 review's I3): `("carried contact", why)` when a contact present at the
    travel's end, which `trips` leaves to `turns` while it stays as it is there, has no `turns` in the same checks()
    sweeping this slide against it, else None."""
    if not unjudged:
        return None
    said = ", ".join(f"{short_name(_part(node, a))} against {short_name(_part(node, b))}" for a, b in unjudged)
    return ("carried contact", (f"{said} already touches at the travel's end and {_mm(BEFORE)} inside it, and no "
                                "turns in the same checks() sweeps this slide against it, so nothing judges that "
                                "contact over the travel: declare mech.turns_ok(self, <this slide>) beside the trips "
                                "(it fails a clash), or part them"))


def _present_note(node, present) -> str:
    """The hard stop's note on the contacts already present at the travel's end (`_hard_stop`), else ""."""
    if not present:
        return ""
    said = ", ".join(f"{short_name(_part(node, a))} against {short_name(_part(node, b))}" for a, b in present)
    return (f"; already in contact at the travel's end and {_mm(BEFORE)} inside it, so no stop while it stays as it is "
            f"there (swept on: a stop where the stroke drives it deeper): {said} (turns' to judge over the travel)")


CULL = 1.0  # mm: a still unit whose box stays this far from the moving parts' swept box is not swept


def _box(shape, trsf: gp_Trsf | None = None) -> Bnd_Box:
    box = Bnd_Box()
    BRepBndLib.Add_s(shape, box, True)
    return box if trsf is None else box.Transformed(trsf)


def _near(node, decl, moving, still, place, u_far: float) -> tuple:
    """The (moving, still) pairs whose boxes come within `CULL` of each other anywhere from the travel's end to
    `u_far` past it (a straight stroke stays inside the box of its two ends' boxes): on a whole machine, the few
    the sweep need measure."""
    from aicad.kernel.measure import _motion_trsf, _unit_of

    slide = decl.slide
    ends = [_motion_trsf(node, slide.shift(place(u))) for u in (0.0, u_far)]
    boxes = [(x, _box(_unit_of(node, x, decl).shape)) for x in still]
    out = []
    for m in moving:
        box, swept = _box(_unit_of(node, m, decl).shape), Bnd_Box()
        for trsf in ends:
            swept.Add(box.Transformed(trsf))
        swept.Enlarge(CULL)
        out += [(m, x) for x, b in boxes if not swept.IsOut(b)]
    return tuple(out)


def _finer(node, sweep, sample, u: float, u_far: float, bands, units: dict) -> float:
    """The sweep's first touch (found to its 0.1mm, `kernel.measure.REFINE`, on the touching side) bisected on its
    pair to `FINE` x 10 from the apart side below it."""
    from aicad.kernel.measure import REFINE

    if u <= 0:
        return 0.0
    probe = _pair_probe(node, sweep, sample.a, sample.b, bands, units)
    lo, hi = max(0.0, u - 2 * REFINE), u
    if probe(lo / u_far)[1] is not None:
        return lo if lo == 0 else u  # touching below its own bound: keep the sweep's reading
    while hi - lo > 10 * FINE:
        mid = (lo + hi) / 2
        if probe(mid / u_far)[1] is not None:
            hi = mid
        else:
            lo = mid
    return hi


# --- the measurement -----------------------------------------------------------------------------------------------


def _first(us, values, test, f) -> float | None:
    """The first `u` (bisected to `FINE` between two samples) where `test(f(u))` holds, else None."""
    prev = None
    for u, v in zip(us, values):
        if test(v):
            if prev is None:
                return u
            lo, hi = prev, u
            while hi - lo > FINE:
                mid = (lo + hi) / 2
                if test(f(mid)):
                    hi = mid
                else:
                    lo = mid
            return hi
        prev = u
    return None


def _grid(lo: float) -> list[float]:
    """The samples from `lo` (<= 0) to `PAST`, `STEP` apart, 0 among them."""
    below = [-k * STEP for k in range(int(-lo / STEP) + 1)][::-1]
    if below[0] > lo + 1e-9:
        below.insert(0, lo)
    return below + [k * STEP for k in range(1, int(PAST / STEP) + 1)]


def measure_trips(node, decl, declared, profile=None):
    """`trips`' result (see the module): the trip on the slide's scale, its tolerance and stopping distance, the
    hard stop, the depression there, the pull-off; each rule that fails named with its fix."""
    from aicad.kernel.evaluate import port_frame
    from aicad.kernel.measure import _child, _exported, _motion_trsf, _result, _unit_of
    from aicad.kits.mech.checks import _leaves
    from aicad.profile import Profile

    profile = profile or Profile()
    _child(node, decl.switch, decl)
    _exported(node, decl.slide, decl)
    sw, slide, spec = decl.switch, decl.slide, decl.switch.spec
    moved = {id(p) for p in _leaves(slide.moving)}
    sw_moves = id(sw.case) in moved
    if decl.striker is None and sw_moves:
        raise ModelError(f"{decl.label}: the switch rides on the slide, so the slide's parts cannot strike it: give "
                         f"striker= the still dog that does (striker=self.dog)", code="bad-check-args",
                         source=decl.source)
    strikers = _leaves(decl.striker) if decl.striker is not None else _leaves(slide.moving)
    for p in decl.striker or ():
        _child(node, p, decl)
    actuator = sw.children.get("travel")
    strikers = [p for p in strikers if p is not actuator and p is not sw.case]
    speed, accel, said, told = speeds(decl, declared)
    d = tr.stopping(speed, accel)
    frame = port_frame(node, sw.ports["actuator"])
    line = (tuple(frame.origin), tuple(frame.n))
    sign = 1.0 if decl.end == "high" else -1.0
    s_end = slide.hi if decl.end == "high" else slide.lo

    def place(u: float) -> float:
        return s_end + sign * u

    shapes = _wrapped(_unit_of(node, p, decl).shape for p in strikers)

    def poses(u: float) -> list:
        move = _motion_trsf(node, slide.shift(place(u)))
        out = []
        for p in strikers:
            striker = move if id(p) in moved else None
            switch = move if sw_moves else None
            if striker is None and switch is None:
                out.append(None)
                continue
            m = gp_Trsf() if striker is None else striker.Inverted()
            out.append(m if switch is None else m.Multiplied(switch))
        return out

    us = _grid(-(slide.hi - slide.lo))
    family = spec.family
    motion = _motion_dir(poses)
    t_m, mount_why, mount_fail, slots = _host(node, decl, profile, motion)
    note = tr.ROLLER_NOTE if family in ("lever", "plunger") else tr.SENSOR_NOTE
    inputs = [Input("line", f"{_pt(line[0])} along {_pt(line[1], 3)}", "measured",
                    f"{short_name(sw)}'s actuator port; {note}"),
              Input("speed", _q(speed, "speed"), "declared" if "trips" in said else "typical", said),
              Input("accel", _q(accel, "acceleration"), "declared" if "trips" in told else "typical", told),
              Input("d", _q(d), "derived", "v²/2a at that speed and accel")]
    if slots:  # W3 fix batch 15 (review M6): the slots the setting is made on, for the build order's note
        inputs.append(Input("slots", slots, "measured", "the slotted mount adjusted=True is read from"))
    if decl.seek_only:  # W3 fix batch 14: what the pass leans on, read by the fab pack's commissioning note
        inputs.append(Input("seek only", "soft limits on", "declared",
                            f"trips(seek_only=True): only the homing seek, at {speed * 60:.4g}mm/min, reaches it, so "
                            f"the design depends on the controller's soft limits keeping rapids off it (grbl: $20=1, "
                            f"homing $22=1, $130 to $132 the travel) and its homing seek ($25) at most that "
                            f"({tr.GRBL_SETTINGS.title}: {tr.GRBL_SETTINGS.url})"))
    if family in ("lever", "plunger"):
        unit = _unit_of(node, actuator, decl)
        holes = gp_Vec(1, 0, 0) if unit.placement is None else gp_Vec(1, 0, 0).Transformed(unit.placement)
        return _lever(node, decl, line, shapes, strikers, poses, us, place, s_end, d, t_m, mount_why, actuator,
                      inputs, _result, holes, motion, unit, _allowances(declared), mount_fail, tuple(declared))
    return _sensor(node, decl, line, shapes, strikers, poses, us, place, s_end, d, t_m, mount_why, inputs, profile,
                   _result, _across(line, motion), _allowances(declared), tuple(declared), mount_fail)


def _motion_dir(poses):
    """The strikers' motion relative to the switch per mm of the slide toward its end (world, unit), from the line's
    transforms (a slide's are translations: a striker moves by the opposite of the line's move); None if none moves."""
    for a, b in zip(poses(0.0), poses(1.0)):
        if a is None or b is None:
            continue
        v = gp_Vec(gp_Pnt(0, 0, 0).Transformed(b), gp_Pnt(0, 0, 0).Transformed(a))
        if v.Magnitude() > 1e-9:
            return v.Normalized()
    return None


def _across(line, motion):
    """The travel's direction across the line (unit, world), None when the travel runs within `HEAD_ON` of the
    line (head-on: a mount error across the line moves no trip)."""
    if motion is None:
        return None
    n = gp_Vec(*line[1])
    v = motion.Subtracted(n.Multiplied(motion.Dot(n)))
    return v.Normalized() if v.Magnitude() > HEAD_ON else None


def _shifted(line, along, t_m: float) -> list:
    """The line as built, then (when `along` is a direction and `t_m` over 0) moved `t_m` each way along it: the
    switch's mount error that moves its trip along the travel (I2 of the Task 8 review)."""
    if along is None or t_m <= 0:
        return [line]
    out = [line]
    for k in (t_m, -t_m):
        out.append((tuple(c + k * a for c, a in zip(line[0], (along.X(), along.Y(), along.Z()))), line[1]))
    return out


def _pt(v, digits: int = 2) -> str:
    return "(" + ", ".join(f"{c:.{digits}f}".rstrip("0").rstrip(".") or "0" for c in v) + ")"


def _rules_text(decl, fails, ok_text, seek) -> tuple:
    if fails:
        return FAIL, f"{decl.label} fails " + "; ".join(f"{rule}: {why}" for rule, why in fails) + seek
    return PASS, f"{decl.label}: {ok_text}{seek}"


def _seek(decl) -> str:
    return ("; seek_only: only the homing seek reaches it, so the design depends on soft limits being on (they keep "
            "rapids off the switch)" if decl.seek_only else "")


def _lever(node, decl, line, shapes, strikers, poses, us, place, s_end, d, t_m, mount_why, actuator, inputs, result,
           holes, motion, unit, allow=(), mount_fail=None, declared=()):
    spec = decl.switch.spec
    deepest = spec.fp
    # the mount's error along its holes' line in its mounting face (the actuator's x) moves the trip along the
    # travel wherever the travel has a part along it (a dog's); along its stroke it moves the depression (Decision
    # 26's +/-t_m). Head-on, its holes' line runs across the travel and moves nothing but the line across the face.
    lines = _shifted(line, holes if motion is not None and abs(holes.Dot(motion)) > 1e-6 else None, t_m)
    memo: dict = {}

    def dep_of(u: float, k: int = 0) -> float:
        key = (k, round(u, 9))
        if key not in memo:
            memo[key] = _dep_all(lines[k], shapes, poses(u), deepest) or 0.0
        return memo[key]

    grids = [[dep_of(u, k) for u in us] for k in range(len(lines))]
    deps = grids[0]
    pt = spec.fp - spec.op
    op_lo, op_hi = spec.op_window()
    limit = spec.fp - (spec.op + spec.op_tol) + 0.9 * spec.ot
    release = op_hi - spec.md
    t = spec.op_tol + t_m
    along = len(lines) > 1
    inputs += [Input("t", _q(t), "derived", "op tolerance + mount tolerance"),
               Input("op tolerance", _q(spec.op_tol), "datasheet", _src(spec)),
               Input("mount tolerance", _q(t_m), "declared" if decl.switch.adjusted else "typical",
                     mount_why + (f"; taken along its stroke (the depression) and along its holes' line, which "
                                  f"moves its trip along the travel (the line moved +/-{_mm(t_m)} and measured)"
                                  if along else "; taken along its stroke (the depression)" if t_m > 0 else "")),
               Input("release band", _q(spec.md), "datasheet", f"md, {_src(spec)}"),
               Input("pull_off", _q(decl.pull_off), "declared", f"trips(pull_off=) (grbl's $27; "
                                                                 f"{tr.GRBL_DEFAULTS.title}: 1.0mm)"),
               Input("crush limit", _q(limit), "derived", f"fp - (op + op_tol) + 0.9 x ot (Omron: "
                                                          f"{tr.OMRON_OT_90.where}, {tr.OMRON_OT_90.url})")]
    fails = [("set at assembly", mount_fail)] if mount_fail else []
    if max(deps) <= 0:
        inputs.append(Input("trip", _q(math.nan), "measured", "never struck"))
        what = ", ".join(short_name(p) for p in _strikers_named(decl))
        short = _short(line, shapes, poses(PAST))
        if short is not None:
            fails.append(("not struck", f"{what} never reaches its actuator from the range's far end to {_mm(PAST)} "
                                        f"past its end: in line, but it stops {_mm(short)} short of the tip there: "
                                        f"move the switch {_mm(short)} toward it, along its actuator's line, "
                                        f"or give striker= the part that presses it"))
        else:
            far = _off_line(line, shapes, poses(PAST))
            fails.append(("not struck", f"its actuator's line never meets {what} from the range's far end to "
                                        f"{_mm(PAST)} past its end: the striker passes {_mm(far)} off it at nearest "
                                        f"({_mm(PAST)} past the end): move the switch {_mm(far)} onto the striker's "
                                        f"path, or give striker= the part that presses it"))
        status, message = _rules_text(decl, fails, "", "")
        return result(node, decl, status, message, inputs=inputs)
    u_nom = _first(us, deps, lambda v: v >= pt, dep_of)
    earlies = [_first(us, g, lambda v: v + t_m >= op_lo, lambda u, k=k: dep_of(u, k)) for k, g in enumerate(grids)]
    lates = [_first(us, g, lambda v: v - t_m >= op_hi, lambda u, k=k: dep_of(u, k)) for k, g in enumerate(grids)]
    u_early = min((u for u in earlies if u is not None), default=None)
    u_late = None if any(u is None for u in lates) else max(lates)
    inputs.insert(0, Input("trip", _q(place(u_nom) if u_nom is not None else math.nan), "measured",
                           f"where its depression reaches fp - op = {_mm(pt)} (its nominal operating point; "
                           f"may operate between {_mm(op_lo)} and {_mm(op_hi)} of depression, +/-{_mm(t_m)} mount"
                           + (f", and +/-{_mm(t_m)} along the travel: the latest at "
                              f"{_mm(place(u_late))}" if along and u_late is not None else "") + ")"))
    if u_nom is not None:  # W3 Task 9 (Decision 25): the build-order note sets an adjusted switch by this
        inputs.insert(1, Input("past the end", _q(u_nom), "measured",
                               f"the trip's distance past the travel's end ({decl.end}, at {_mm(s_end)})"))
    reach = (u_late if u_late is not None else PAST) + d + ROOM
    u_hs, a, b, present, deeper, unjudged = _hard_stop(node, decl, actuator, place, reach, allow, declared)
    hit = _hit(node, a, b, deeper) if u_hs is not None else ""
    room = u_hs is None
    u_stop = reach if room else u_hs
    inputs.append(Input("hard stop", _q(place(u_stop)), "measured",
                        (f"room past the trip: no contact up to {_mm(place(reach))} (the latest trip + d + "
                         f"{_mm(ROOM)})" if room else f"the first contact past the end: {hit} (the stroke sweep)")
                        + _present_note(node, present)))
    carried = _unjudged_fail(node, decl, unjudged)
    if carried is not None:
        fails.append(carried)
    if u_early is not None and u_early <= 0:
        worst = max(v for g in grids for u, v in zip(us, g) if u <= 1e-9)
        need = worst + t_m - op_lo
        fails.append(("no false trip", f"it may operate inside the travel, at {_mm(place(u_early))} "
                                        f"({_mm(-u_early)} before the end at {_mm(s_end)}): pressed {_mm(worst)} there "
                                        f"with t's mount part {_mm(t_m)}, past op's low end {_mm(op_lo)}: move it more "
                                        f"than {_mm(need)} away along its stroke"))
    if u_late is None:
        fails.append(("in time", f"it never surely operates within {_mm(PAST)} past the end (pressed at most "
                                 f"{_mm(max(deps))}, op's high end {_mm(op_hi)} + {_mm(t_m)} mount): move it toward "
                                 f"the striker"))
    elif u_late + d > u_stop + 1e-9:
        fails.append(("in time", f"its latest trip at {_mm(place(u_late))}"
                                 + (f" (with its mount {_mm(t_m)} off along the travel)" if along else "")
                                 + f" plus the stopping distance d {_mm(d)} ({_mm(place(u_late + d))}) runs past the "
                                   f"hard stop at {_mm(place(u_stop))} ({hit}): move the stop "
                                   f"{_mm(u_late + d - u_stop)} farther, the switch toward the striker, or slow the "
                                   f"axis"))
    bound = min(u_stop, (u_late if u_late is not None else PAST) + d)
    pressed = max(max([v for u, v in zip(us, g) if u <= bound + 1e-9] + [dep_of(bound, k)])
                  for k, g in enumerate(grids))
    if u_late is not None:  # W3 fix batch 15 (review M6): the room past the latest trip and d, for the setting note
        inputs.append(Input("room", _q(u_stop - u_late - d), "derived",
                            ("at least: no contact in the search past it" if room else
                             f"the hard stop at {_mm(place(u_stop))}") + f" less the latest trip at "
                            f"{_mm(place(u_late))} and d {_mm(d)}"))
    if u_early is not None:  # controller settings: where the max travel starts (`kernel.fab_controller`)
        inputs.append(Input("earliest past the end", _q(u_early), "measured", "the earliest trip past the travel's "
                            "end over the switch's tolerance and its mount's, along the travel"))
    inputs.append(Input("depression at the stop", _q(pressed + t_m), "measured",
                        f"the most it is pressed up to {_mm(place(bound))} (where the axis stops), with the mount's "
                        f"{_mm(t_m)}"))
    crush, releases = [], False
    if pressed + t_m > limit + 1e-9:
        crush.append(f"pressed {_mm(pressed + t_m)} by {_mm(place(bound))} (with the mount's {_mm(t_m)}), past "
                     f"{_mm(limit)} (90% of its least overtravel {_mm(spec.ot)} past its latest operating point)")
    for k, late in enumerate(lates):  # each mount error's own trip and stop: a dog's flat held from one to the other
        upto = None if late is None else min(u_stop, late + d)
        if upto is None or late > upto:
            continue
        span = [u for u in us if late - 1e-9 <= u <= upto + 1e-9] + [late, upto]
        low = min(span, key=lambda u, k=k: dep_of(u, k))
        if dep_of(low, k) - t_m < release - 1e-9:
            releases = True
            crush.append(f"its depression falls to {_mm(dep_of(low, k))} at {_mm(place(low))}, under its release "
                         f"point ({_mm(release)}, op's high end less md, with the mount's {_mm(t_m)}): it releases "
                         f"before the axis stops at {_mm(place(upto))}; a dog's flat must hold it at least t + d = "
                         f"{_mm(spec.op_tol + t_m + d)} past the trip: lengthen the flat")
            break
    if crush:
        fix = (f"; head-on, it leaves 0.9 ot - 2t = {_mm(0.9 * spec.ot - 2 * (spec.op_tol + t_m))} of overtravel "
               f"to stop in, against d {_mm(d)}: strike a roller lever with a dog with a flat (at least t + d = "
               f"{_mm(spec.op_tol + t_m + d)} past the trip) or use a proximity sensor"
               + ("" if decl.seek_only else ", or trip it at the homing seek only (seek_only=True, soft limits on)")
               if not releases else "")
        fails.append(("not crushed", "; ".join(crush) + fix))
    if not decl.pull_off > spec.md + 1e-9:
        fails.append(("pull-off", f"pull_off {_mm(decl.pull_off)} does not clear its release band (md "
                                  f"{_mm(spec.md)}): set $27 to {spec.md + 0.1:.1f} or more (grbl) or pulloff_mm "
                                  f"(FluidNC), and trips(..., pull_off={spec.md + 0.1:.1f}*mm)"))
    off = _envelope(node, decl, unit, strikers, shapes, poses, us, bound, dep_of, motion)
    if off is not None:
        u, part, allowed, lateral = off
        fails.append(("struck off its line", f"{short_name(part)} strikes its actuator ({short_name(actuator)}, its "
                                             f"envelope) at {_mm(place(u))}"
                                             + (f" ({_mm(-u)} before the travel's end, inside the travel)"
                                                if u <= 1e-9 else "")
                                             + f", {_mm(lateral)} off its contact line, deeper than the "
                                               f"{_mm(allowed)} the line is pressed there: a strike the line does "
                                               f"not see (a false trip, or the lever struck from the side): clear "
                                               f"{short_name(part)} of the actuator, or strike the actuator on its "
                                               f"line"))
    ok = (f"trips at {_mm(place(u_nom))} ({_mm(u_nom)} past the travel's end at {_mm(s_end)}; t +/-{_mm(t)}), "
          f"stops within d {_mm(d)} by {_mm(place(u_late + d))}, "
          + (f"room past it to {_mm(place(u_stop))}" if room else
             f"{_mm(u_stop - u_late - d)} before the hard stop at {_mm(place(u_stop))} ({hit})")
          + f"; pressed {_mm(pressed + t_m)} of its {_mm(limit)} limit; pull-off {_mm(decl.pull_off)} over md "
            f"{_mm(spec.md)}") if not fails else ""
    status, message = _rules_text(decl, fails, ok, _seek(decl))
    return result(node, decl, status, message, _q(place(u_nom)) if u_nom is not None else None, inputs=inputs)


ACCOUNT = 0.05  # mm: a striker this much deeper in the actuator's envelope than its line reads is still the line's
PROFILE = 1.0  # mm: a travel across the stroke: the depth the line accounts for, sampled this far apart along it
REFINE_MAX = 12  # points a contact across the travel may add to the profile before it is taken as unaccounted
SWEEP = 1.0  # mm of slide between the envelope's poses (bisected at a contact): its unaccounted region spans at
# least the actuator's stroke (head-on) or its length (across) along the travel, several of these
HEAD_ON = 0.1  # the travel's part across the stroke under which a strike is head-on (no profile, no mount shift)
AXIS = 0.995  # a travel across the stroke within about 6deg of the envelope's length or width is profiled along it


def _envelope(node, decl, unit, strikers, shapes, poses, us, bound: float, dep_of, motion):
    """The first contact of a striker with the actuator's envelope (`SwitchActuator`) that its contact line does not
    account for (the Task 8 review's I1), at the line's poses from the range's far end to `bound` (where the axis
    stops), bisected to 0.01mm: `(u, striker, the depth the line accounts for there, its distance off the line)`, or
    None. The line accounts for a striker's depth in the envelope (along the stroke, from the free position) up to
    its own depression at that pose (+ `ACCOUNT`): a striker deeper there than the line reads (a bolt head beside the
    contact line, proud of the carriage's face) presses the lever where the line never looks.

    Head-on, that depth is one figure across the envelope. A travel across the stroke (a dog's) moves material along
    the envelope onto the line sooner or later: the depth accounted for at a distance `a` along the travel from the
    line is the line's depression at the pose where that material crosses it, `dep(u - a/p) - r·a/p` (`p` and `r` the
    travel's parts across and along the stroke), sampled every `PROFILE` along the envelope, each interval held to the
    more of its two ends, and refined where a contact falls (`contact`: a feature on the line shorter than a sample
    interval is read where it is, and passes as the line's own):
    assumed, the envelope's length along the travel is the lever the striker meets at its tip, on the line (Decision
    19's box), so only material off the line across the travel is unaccounted. A travel more than about 6deg off the
    envelope's length and width is held head-on (assumed: stricter). The region deeper than accounted for is one
    solid (a box, or the profile extruded across the envelope), cut with each striker by `BRepExtrema_DistShapeShape`
    after a box cull, every `SWEEP` of slide: a striker feature passes through the region over at least the
    actuator's stroke (head-on) or its length (across the travel), several samples."""
    from OCP.BRep import BRep_Builder
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakePrism
    from OCP.TopLoc import TopLoc_Location
    from OCP.TopoDS import TopoDS_Compound

    from aicad.electrics.devices import switch_geometry

    if motion is None:
        return None
    g = switch_geometry(decl.switch.spec)
    x0, x1, y0, y1, z0, z1 = g.travel
    tx, ty, _ = g.tip
    placed = unit.placement if unit.placement is not None else gp_Trsf()
    m = motion.Transformed(placed.Inverted())
    p, r = math.hypot(m.X(), m.Y()), m.Z()
    cut = None  # (along x?, its sign along the travel, the samples along it)
    if p >= HEAD_ON and max(abs(m.X()), abs(m.Y())) / p >= AXIS:
        along_x = abs(m.X()) / p >= AXIS
        lo, hi = (x0, x1) if along_x else (y0, y1)
        n = max(1, math.ceil((hi - lo) / PROFILE))
        cut = (along_x, math.copysign(1.0, m.X() if along_x else m.Y()), [lo + (hi - lo) * k / n for k in range(n + 1)])
    whole = Bnd_Box()
    whole.Update(x0, y0, z0, x1, y1, z1)

    def accounted(u: float, c: float | None) -> float:
        """The depth the line accounts for at `u`, at `c` along the profiled axis (None: head-on)."""
        if c is None:
            return dep_of(u) + ACCOUNT
        a = (c - (tx if cut[0] else ty)) * cut[1]
        return dep_of(u - a / p) - r * a / p + ACCOUNT

    def region(u: float, cs: list):
        """The envelope deeper than the line accounts for at `u`, profiled at `cs` along the travel (head-on: one
        figure), in its own axes; None when none is left."""
        if cut is None:
            top = z1 - accounted(u, None)
            return None if top <= z0 + 1e-9 else BRepPrimAPI_MakeBox(gp_Pnt(x0, y0, z0), gp_Pnt(x1, y1, top)).Shape()
        along_x = cut[0]
        acc = [accounted(u, c) for c in cs]
        # each interval held to the more its two ends account for (a staircase: a dog's square back, whose depth
        # drops to 0 between two samples, is never read as deeper than accounted for)
        tops = [z1 - max(acc[k], acc[k + 1]) for k in range(len(cs) - 1)]
        runs, run = [], []
        for k, top in enumerate(tops):
            if top > z0 + 1e-9:
                if run and abs(run[-1][1] - top) < 1e-6:  # a flat run is one face
                    run[-1] = (cs[k + 1], top)
                else:
                    run += [(cs[k], top), (cs[k + 1], top)]
            elif run:
                runs.append(run)
                run = []
        if run:
            runs.append(run)
        out = TopoDS_Compound()
        builder = BRep_Builder()
        builder.MakeCompound(out)
        made = 0
        for run in runs:
            if run[-1][0] - run[0][0] < 1e-6:
                continue
            ring = run + [(run[-1][0], z0), (run[0][0], z0)]
            ring = [pt for i, pt in enumerate(ring) if math.dist(pt, ring[i - 1]) > 1e-9]
            if len(ring) < 3:
                continue
            poly = BRepBuilderAPI_MakePolygon()
            for c, z in ring:
                poly.Add(gp_Pnt(c, y0, z) if along_x else gp_Pnt(x0, c, z))
            poly.Close()
            face = BRepBuilderAPI_MakeFace(poly.Wire()).Face()
            builder.Add(out, BRepPrimAPI_MakePrism(face, gp_Vec(0, y1 - y0, 0) if along_x else
                                                   gp_Vec(x1 - x0, 0, 0)).Shape())
            made += 1
        return out if made else None

    def contact(u: float):
        """`(striker index, extrema, its transform)` of a contact at `u` deeper than accounted for, else None. Across
        the travel, a contact is first rechecked against the line's exact reading where it falls (fix batch 10, the
        re-review's I1): its point along the travel is added to the profile and the region rebuilt, until the contact
        goes (a feature on the line shorter than `PROFILE`, a crest between two samples: the line's own) or lands on
        a sample (then it is deeper than the line reads there: unaccounted). `REFINE_MAX` points at most."""
        trsfs = poses(u)
        live = []
        for i, trsf in enumerate(trsfs):
            total = placed if trsf is None else trsf.Multiplied(placed)
            if not whole.Transformed(total).IsOut(shapes[i].box):
                live.append((i, total))
        if not live:
            return None
        cs = None if cut is None else list(cut[2])
        for _ in range(REFINE_MAX + 1):
            solid = region(u, cs)
            if solid is None:
                return None
            hit = None
            for i, total in live:
                dist = BRepExtrema_DistShapeShape(solid.Moved(TopLoc_Location(total)), shapes[i].shape)
                if dist.IsDone() and dist.Value() <= TOUCH:
                    hit = i, dist, total
                    break
            if hit is None or cut is None:
                return hit
            point = hit[1].PointOnShape2(1).Transformed(hit[2].Inverted())
            c = point.X() if cut[0] else point.Y()
            if any(abs(c - x) < FINE for x in cs):
                return hit
            cs = sorted(cs + [c])
        return hit

    prev = None
    for u in [u for u in us if u <= bound + 1e-9 and abs(u / SWEEP - round(u / SWEEP)) < 1e-9] + [bound]:
        got = contact(u)
        if got is None:
            prev = u
            continue
        if prev is not None and u > prev:
            lo, hi = prev, u
            while hi - lo > 10 * FINE:
                mid = (lo + hi) / 2
                if contact(mid) is None:
                    lo = mid
                else:
                    hi = mid
            u = hi
            got = contact(u) or got
        i, dist, total = got
        # the striker's points of contact, in the envelope's axes; off the line: head-on, a point's distance from
        # the tip in the envelope's plane; across the travel, only its offset across it (along the travel, material
        # reaches the line sooner or later: re-review m1); the nearest of them named
        points = [dist.PointOnShape2(k).Transformed(total.Inverted()) for k in range(1, dist.NbSolution() + 1)]

        def off(pt) -> float:
            return (math.hypot(pt.X() - tx, pt.Y() - ty) if cut is None else
                    abs(pt.Y() - ty) if cut[0] else abs(pt.X() - tx))

        point = min(points, key=off)
        c = None if cut is None else (point.X() if cut[0] else point.Y())
        return u, strikers[i], max(0.0, accounted(u, c) - ACCOUNT), off(point)
    return None


def _dep_all(line, shapes, trsfs, deepest) -> float | None:
    best = None
    for shape, trsf in zip(shapes, trsfs):
        got = depression(line, [shape], [trsf], deepest)[0]
        if got is not None:
            best = got if best is None else max(best, got)
    return best


def _strikers_named(decl):
    return decl.striker if decl.striker is not None else (decl.slide.part,)


def _part(node, path: str):
    from aicad.kernel.measure import _by_path

    return _by_path(node, path)


def _src(spec) -> str:
    o = spec.origin
    return f"{o.title}, {o.where} ({o.url})" if o is not None else (spec.source or "your SwitchSpec")


FAR = 1.21  # x sn: the farthest an inductive sensor may operate (Su <= 1.1 Sr, Sr <= 1.1 Sn: `tr.IEC_SPREAD`)


def _sensor(node, decl, line, shapes, strikers, poses, us, place, s_end, d, t_m, mount_why, inputs, profile, result,
            across, allow=(), declared=(), mount_fail=None):
    spec = decl.switch.spec
    slot = spec.family == "slot"
    # the mount's error: across the line it moves the trip along the travel (the line moved +/-t_m along the
    # travel's part across it, and measured: a side-sensed target, a slot's flag); along it, it moves the gap (+/-t_m
    # on the gap: a head-on target's trip, and every sensor's assured window)
    lines = _shifted(line, across, t_m)
    if slot:
        half = spec.gap / 2
        sure = far = [None] * len(strikers)
        band, band_src = spec.differential or 0.0, f"differential, {_src(spec)}"
        named = []
    else:
        factors = [_factor(spec, p, profile) for p in strikers]
        sure = [None if f is None else spec.sa * f for f, _ in factors]
        far = [None if f is None else FAR * spec.sn * f for f, _ in factors]
        band = spec.hysteresis if spec.hysteresis is not None else 0.2 * spec.sn
        band_src = f"hysteresis, {_src(spec)}"
        named = [(p, f, m) for p, (f, m) in zip(strikers, factors)]
    memo: dict = {}

    def gaps(u: float, k: int = 0) -> list:
        key = (k, round(u, 9))
        if key not in memo:
            out = []
            for shape, trsf in zip(shapes, poses(u)):
                origin, n = _moved_line(lines[k], trsf)
                out.append(_blocked(shape, origin, n, half) if slot else _gap(shape, origin, n))
            memo[key] = out
        return memo[key]

    def within(g, lims, by: float) -> bool:
        if slot:
            return any(g)
        return any(x is not None and lim is not None and x + by <= lim + 1e-9 for x, lim in zip(g, lims))

    readings = [gaps(u) for u in us]
    sensed = [within(g, sure, 0.0) for g in readings]
    inputs += [Input("t", _q(t_m), "derived", "the mount's tolerance, on the gap and along the travel (its spread "
                                              "between units is the operating window: op tolerance)"),
               Input("op tolerance", _q(0.0 if slot else (FAR * spec.sn - spec.sa) * max(
                         (f for f, _ in factors if f is not None), default=1.0)),
                     "standard" if not slot else "typical",
                     f"it operates with the target between sa x k (assured: {tr.IEC_REPEAT.title}: "
                     f"{tr.IEC_REPEAT.where}, {tr.IEC_REPEAT.url}) and {FAR:g} x sn x k from its face (the farthest: "
                     f"{tr.IEC_SPREAD.where}; {tr.IEC_SPREAD.note})" if not slot else
                     "a slot sensor's beam: no spread figure (its row has none)"),
               Input("mount tolerance", _q(t_m), "declared" if decl.switch.adjusted else "typical",
                     mount_why + ("; taken on the gap (along its axis) and along the travel (the line moved "
                                  f"+/-{_mm(t_m)} across it and measured)" if across is not None and t_m > 0 else
                                  "; taken on the gap (along its axis)" if t_m > 0 and not slot else "")),
               Input("release band", _q(band), "datasheet", band_src),
               Input("pull_off", _q(decl.pull_off), "declared", f"trips(pull_off=) (grbl's $27; "
                                                                 f"{tr.GRBL_DEFAULTS.title}: 1.0mm)"),
               Input("crush limit", _q(0.0), "derived", "a sensor has no overtravel: its target never touches it")]
    fails = [("set at assembly", mount_fail)] if mount_fail else []  # W3 fix batch 15: read as a lever's
    lims = [lim for lim in sure if lim is not None]
    if not slot:
        nearest = min((x for g in readings for x in g if x is not None), default=None)
        unmapped = [(p, m) for (p, f, m), x in zip(named, zip(*readings)) if f is None
                    and any(v is not None and v <= spec.sa for v in x)]
        inputs.append(Input("assured gap", _q(max(lims) if lims else spec.sa), "derived",
                            "; ".join(f"sa {spec.sa:g} x {f:g} for {m} ({short_name(p)})" for p, f, m in named
                                      if f is not None) or f"sa {spec.sa:g}: no target material mapped"))
        if unmapped:
            p, m = unmapped[0]
            fails.append(("sensed", f"{short_name(p)}'s material {m} has no reduction factor in {spec.name}'s row "
                                    f"(factors: {', '.join(k for k, _ in spec.factors)}): make the target a listed "
                                    f"metal, or give the row factors=((\"{m}\", 0.4), ...)"))
    if not any(sensed):
        inputs.insert(0, Input("trip", _q(math.nan), "measured", "never sensed"))
        if slot or nearest is None:
            far_off = _off_line(line, shapes, poses(PAST))
            fails.append(("not struck", f"the target never crosses its {'beam' if slot else 'axis'}: it passes "
                                        f"{_mm(far_off)} off it at nearest: move the sensor onto the target's path"))
        elif not fails:
            lim = max(lims) if lims else spec.sa
            fails.append(("not sensed", f"the target passes {_mm(nearest)} from its face at nearest, over its "
                                        f"assured gap {lim:.3g}mm (sa x the target's factor): bring it within "
                                        f"{lim:.3g}mm, or make the target steel"))
        status, message = _rules_text(decl, fails, "", "")
        return result(node, decl, status, message, inputs=inputs)
    u_op = _first(us, sensed, bool, lambda u: within(gaps(u), sure, 0.0))
    inputs.insert(0, Input("trip", _q(place(u_op)), "measured",
                           ("where the flag first meets its beam" if slot else "where the target first comes within "
                            "its assured gap") + "; assumed: where the target's edge crosses its "
                           + ("beam" if slot else "axis line")))
    if u_op is not None:  # W3 Task 9 (Decision 25): the build-order note sets an adjusted sensor by this
        inputs.insert(1, Input("past the end", _q(u_op), "measured",
                               f"the trip's distance past the travel's end ({decl.end}, at {_mm(s_end)})"))
    k_all = range(len(lines))
    lates = [_first(us, [within(gaps(u, k), sure, t_m) for u in us], bool,
                    lambda u, k=k: within(gaps(u, k), sure, t_m)) for k in k_all]
    earlies = [_first(us, [within(gaps(u, k), far, -t_m) for u in us], bool,
                      lambda u, k=k: within(gaps(u, k), far, -t_m)) for k in k_all]
    u_early = min((u for u in earlies if u is not None), default=u_op)
    if any(u is None for u in lates) and slot:
        fails.append(("not sensed", f"its flag misses its beam with the mount's +/-{_mm(t_m)} along the travel: "
                                    f"widen the flag"))
    elif any(u is None for u in lates):
        lim = max(lims) if lims else spec.sa
        fails.append(("not sensed", f"the target passes {_mm(nearest)} from its face at nearest: with the mount's "
                                    f"+/-{_mm(t_m)} on the gap it may pass {_mm(nearest + t_m)} away, over its assured "
                                    f"gap {lim:.3g}mm (sa x the target's factor): bring it within "
                                    f"{_mm(lim - t_m)}, or make the target steel"))
    u_late = max((u for u in lates if u is not None), default=u_op)
    reach = u_late + d + ROOM
    u_hs, a, b, present, deeper, unjudged = _hard_stop(node, decl, None, place, reach, allow, declared)
    room = u_hs is None
    u_stop = reach if room else u_hs
    hit = _hit(node, a, b, deeper) if not room else ""
    inputs.append(Input("hard stop", _q(place(u_stop)), "measured",
                        (f"room past the trip: no contact up to {_mm(place(reach))}" if room else
                         f"the first contact past the end: {hit} (the stroke sweep)") + _present_note(node, present)))
    carried = _unjudged_fail(node, decl, unjudged)
    if carried is not None:
        fails.append(carried)
    if u_early <= 0:
        fails.append(("no false trip", f"it may operate inside the travel: at {_mm(place(u_early))}, at or before the "
                                        f"end at {_mm(s_end)}" + ("" if slot else
                                                                  f" (where the gap first comes within {FAR:g} x sn x "
                                                                  f"k, the farthest a unit may operate, less the "
                                                                  f"mount's {_mm(t_m)})")
                                        + f": move it more than {_mm(-u_early)} farther along the travel"))
    if u_late + d > u_stop + 1e-9:
        fails.append(("in time", f"its latest trip at {_mm(place(u_late))} plus the stopping distance d {_mm(d)} "
                                 f"runs past the hard stop at {_mm(place(u_stop))} ({hit})"))
    bound = min(u_stop, u_late + d)
    touched = [u for u, g in zip(us, readings) if u <= bound + 1e-9 and not slot
               and any(x is not None and x - t_m <= TOUCH for x in g)]
    own = not room and any(p.startswith(decl.switch.path + ".") for p in (a, b))
    inputs.append(Input("room", _q(u_stop - u_late - d), "derived",  # W3 fix batch 15 (review M6)
                        ("at least: no contact in the search past it" if room else
                         f"the hard stop at {_mm(place(u_stop))}") + f" less the latest trip at {_mm(place(u_late))} "
                        f"and d {_mm(d)}"))
    if u_early is not None:  # controller settings: where the max travel starts (`kernel.fab_controller`)
        inputs.append(Input("earliest past the end", _q(u_early), "measured", "the earliest trip past the travel's "
                            "end over the switch's tolerance and its mount's, along the travel"))
    inputs.append(Input("depression at the stop", _q(0.0), "measured", "a sensor is never pressed"))
    if touched or own:
        where = place(touched[0]) if touched else place(u_stop)
        fails.append(("not touched", f"the target touches the sensor at {_mm(where)}"
                                     + (f" (with the mount's {_mm(t_m)} on the gap)" if touched and t_m > 0 else "")
                                     + ": keep a gap over 0 within its assured gap"))
    for k, late in enumerate(lates):  # each mount error's own trip and stop: the target held from one to the other
        if late is None:
            continue
        upto = min(u_stop, late + d)
        span = [u for u in us if late - 1e-9 <= u <= upto + 1e-9] + [upto]
        gone = next((u for u in span if not within(gaps(u, k), sure, t_m)), None)
        if gone is not None:
            fails.append(("not crushed", f"the target leaves it at {_mm(place(gone))}, before the axis stops at "
                                         f"{_mm(place(upto))}: it releases; the target must hold it at least t + d = "
                                         f"{_mm(t_m + d)} past the trip: lengthen the target"))
            break
    if not decl.pull_off > band + 1e-9:
        fails.append(("pull-off", f"pull_off {_mm(decl.pull_off)} does not clear its release band ({_mm(band)}): "
                                  f"set $27 to {band + 0.1:.1f} or more (grbl) or pulloff_mm (FluidNC)"))
    ok = (f"trips at {_mm(place(u_op))} ({_mm(u_op)} past the travel's end at {_mm(s_end)}; from "
          f"{_mm(place(u_early))} to {_mm(place(u_late))}), stops within d {_mm(d)}, "
          + (f"room past it to {_mm(place(u_stop))}" if room else
             f"{_mm(u_stop - u_late - d)} before the hard stop at {_mm(place(u_stop))} ({hit})")
          + f"; pull-off {_mm(decl.pull_off)} over its release band {_mm(band)}") if not fails else ""
    status, message = _rules_text(decl, fails, ok, _seek(decl))
    return result(node, decl, status, message, _q(place(u_op)), inputs=inputs)


# --- turns' pressed pairs (Decision 24) ----------------------------------------------------------------------------


def _switch_of(pair):
    from aicad.kits.mech.checks import _is_actuator

    actuator = next(x for x in pair if _is_actuator(x))
    return actuator.__dict__.get("_owner")


def _striker_ids(decl) -> set:
    """The ids of a `Trips`' strikers: `striker=`'s leaves, else its slide's moving parts'."""
    from aicad.kits.mech.checks import _leaves

    return {id(p) for p in _leaves(decl.striker if decl.striker is not None else decl.slide.moving)}


def _owner(sweep, pair, owned: dict):
    """The `Trips` that owns a pressed pair on `sweep` (W3 fix batch 9, the Task 8 review's I1), else None: one that
    names the pair's switch, on a sweep along its own slide alone (`RigidSweep.slide`: a grid of several slides, or a
    motion that is no slide's, is swept), whose other unit is one of its strikers. `trips` sweeps each striker against
    the actuator's envelope (`_envelope`), so a pair it owns is one it measures; any other (a carriage when
    striker=self.dog, a drag chain, the Y and Z motions against the X switch) is swept as any pair."""
    from aicad.kits.mech.checks import _is_actuator

    slide = getattr(sweep, "slide", None)
    if slide is None:
        return None
    other = next((x for x in pair if not _is_actuator(x)), None)
    for decl in owned.get(id(_switch_of(pair)), ()):
        if (decl.slide is slide or decl.slide in getattr(slide, "members", ())) and id(other) in _striker_ids(decl):
            return decl
    return None


def _resolved(sweep, owned: dict) -> tuple:
    """`(sweep with its pressed pairs resolved or None when nothing is left, the trips that own some)`: a pair a
    `Trips` owns (`_owner`) is left out (pressed by design, measured by that trips), any other swept as a pair."""
    import dataclasses

    owners = [_owner(sweep, p, owned) for p in sweep.pressed]
    rest = tuple(p for p, o in zip(sweep.pressed, owners) if o is None)
    names = list(dict.fromkeys(o.label for o in owners if o is not None))
    pairs = tuple(sweep.pairs) + rest
    if not pairs and not sweep.belts:
        return None, names
    return dataclasses.replace(sweep, pairs=pairs, pressed=()), names


def sweep_pressed(node, decl, declared, measure):
    """`turns` with its pressed pairs (Decision 24): each pair of a switch's actuator and a unit moving relative to it
    is pressed by design when a `mech.trips_ok` in the same checks() owns it (`_owner`: that switch, its slide alone, one
    of its strikers), and left to it; else it is swept as any pair. `measure(sweep)` measures what is left; a pass
    names the pressed switches."""
    import dataclasses

    from aicad.kernel.measure import _result

    owned: dict = {}
    for d in declared:
        if type(d).__name__ == "Trips":
            owned.setdefault(id(d.switch), []).append(d)
    if isinstance(decl, Swept):
        kept, what, names = [], [], []
        for sweep, words in zip(decl.sweeps, decl.what):
            got, said = _resolved(sweep, owned)
            names += said
            if got is not None:
                kept.append(got)
                what.append(words)
        resolved = dataclasses.replace(decl, sweeps=tuple(kept), what=tuple(what)) if kept else None
    else:
        resolved, names = _resolved(decl, owned)
    names = list(dict.fromkeys(names))
    note = "; " + ", ".join(f"{n.removeprefix('trips(').removesuffix(')')}'s actuator pressed by design ({n})"
                            for n in names) if names else ""
    if resolved is None:
        return _result(node, decl, PASS, f"clear: nothing but switch actuators to sweep{note}", None, None)
    result = measure(resolved)
    if note and result.status == PASS:
        return dataclasses.replace(result, message=result.message + note)
    return result


def run_trips(node, decl, call):
    """`mech.trips_ok`' measurer (`aicad.checks.Measured`)."""
    return measure_trips(node, decl, call.declared, call.profile)
