"""`mech.trips` measured (W3 spec §6; plan Decisions 22 to 28), and `turns`' pressed pairs (Decision 24).

The actuator's contact line is its `actuator` port's frame, placed: through the contact point at its free position,
along its stroke, out of the switch. At each pose of the slide, from the range's far side of the end to 30mm past
it, every 0.25mm, the line is moved by the inverse of the striker's motion (no shape copied: Measured 2) and cut with
each striker's placed solids (`BRepIntCurveSurface_Inter`): a lever's depression is how far behind the tip the
striker's nearest face lies, a sensor's gap how far in front of its face the target lies. Each threshold crossing is
bisected to 0.001mm. The hard stop is the first contact of the slide's moving parts with any still part but the
actuator (the case counts), found by the stroke sweep (`kernel.measure.sweep_samples`) from the end to the latest
trip + d + 10mm. The trip tolerance `t` is the row's op_tol plus the mount's: none when `adjusted`, ISO 2768-m when
the host its screw goes into (the connection graph, `kernel.connections`) is machined, else Omron's +/-0.4.

The four rules, as depressions (Decision 26; `dep` the depression, `t_m` the mount's tolerance, `op_lo` and `op_hi`
the depressions the switch may operate at, `limit` = fp - (op + op_tol) + 0.9 ot):
1. no false trip: `dep + t_m < op_lo` everywhere up to the travel's end;
2. in time: the latest trip (`dep - t_m >= op_hi`) plus `d` is at or before the hard stop;
3. not crushed: `dep + t_m <= limit` up to where the axis stops (min(hard stop, latest trip + d)), and held: past
   its release point (`dep - t_m >= op_hi - md`) from the latest trip to there (a dog's flat long enough);
4. pull-off: `pull_off > md`.
A sensor (Decision 27) operates where the target's gap first falls within `sa x factor(material)`, its `t` 0.1 sn
plus the mount's, its target never touching its face; a slot sensor where its beam (across the slot) first meets
the flag."""
import importlib
import math

from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.BRepIntCurveSurface import BRepIntCurveSurface_Inter
from OCP.gp import gp_Dir, gp_Lin, gp_Pnt, gp_Trsf

from aicad.checks import FAIL, PASS, Input, RigidSweep, Swept, short_name
from aicad.core.graph import ModelError
from aicad.core.units import Quantity

tr = importlib.import_module("aicad.kits.mech.trips")  # the module (`aicad.kits.mech.trips` the function names it)

STEP = 0.5  # mm of slide: the depression's samples (Decision 26)
PAST = 30.0  # mm: how far past the travel's end the depression is read
FINE = 0.001  # mm: each threshold crossing bisected to this
TOUCH = 1e-6  # mm: a gap this small touches
ROOM = 3.0  # mm: the hard stop is searched to the latest trip + d + this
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
    from OCP.gp import gp_Vec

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
                         f"mech.drives(...) on the slide in the same checks(), or seek_only=True with accel= for a "
                         f"switch only the homing seek reaches", code="bad-check-args", source=decl.source)
    return speed, accel, said, told


def _named(decl) -> str:
    """A sibling declaration's label, "drives" when it cannot be named (no motor)."""
    try:
        return decl.label
    except Exception:  # builtin-ok: a name for the record never fails the check
        return "drives"


def _host(node, decl, profile) -> tuple:
    """`(t_mount mm, why)`: the mount's tolerance (Decision 25) by the host the switch's screw goes into."""
    from aicad.kernel.connections import graph
    from aicad.kernel.units import rel, view
    from aicad.process import machined, process_of

    sw = decl.switch
    if sw.adjusted:
        return 0.0, ("0: set at assembly (LimitSwitch(adjusted=True): a slotted mount set to trip where this record "
                     "says; the fab pack's build order notes it)")
    case = sw.case
    host = None
    try:
        g = graph(view(node))
        name = rel(node, case)
        screw = next((sc for sc in g.all_screws if name in (sc.a, sc.b)), None)
        if screw is not None:
            other = screw.b if screw.a == name else screw.a
            host = (g.kids[other], screw.point, other)
    except Exception as err:  # builtin-ok: no graph, no host: the unmachined default, said
        return 0.4, f"+/-0.4: Omron's general tolerance ({tr.OMRON_GENERAL.url}); its host not read ({err})"
    if host is None:
        return 0.4, (f"+/-0.4: Omron's general tolerance ({tr.OMRON_GENERAL.title}, {tr.OMRON_GENERAL.where}): no "
                     f"screw of its mount found into a host, taken as unmachined")
    built, point, name = host
    process = process_of(built.part, profile, strict=False).value
    if machined(built.part, profile):
        origin = built.to_world((0.0, 0.0, 0.0))
        dist = math.dist(point, origin)
        tol = tr.iso_2768_m(dist)
        return tol, (f"+/-{tol:g}: ISO 2768-m for its hole {dist:.1f}mm from {name}'s datum ({name} is {process}: "
                     f"{tr.ISO_2768_M.title}, {tr.ISO_2768_M.url}, {tr.ISO_2768_M.note})")
    return 0.4, (f"+/-0.4: Omron's general tolerance for holes on a printed host ({name} is {process}; "
                 f"{tr.OMRON_GENERAL.title}, {tr.OMRON_GENERAL.where}; {tr.OMRON_GENERAL.note})")


def _factor(spec, part, profile) -> tuple:
    """`(factor or None, material name)`: a sensor row's reduction factor for the striker's material."""
    from aicad.process import material_of

    name = str(material_of(part, profile, strict=False).value)
    key = next((k for start, k in MATERIALS if name.lower().startswith(start)), None)
    return (None if key is None else spec.factor(key)), name


# --- the sweep for the hard stop -----------------------------------------------------------------------------------


def _hard_stop(node, decl, actuator, place, u_far: float) -> tuple:
    """`(u, a, b)`: the first contact of the slide's moving parts with a still part but the actuator, from the
    travel's end to `u_far` past it (`place(u)` the slide's position), its pair's paths; `(None, "", "")` for none."""
    from aicad.kernel.measure import sweep_samples
    from aicad.kits.mech.checks import _deformable, _leaves, _units

    slide = decl.slide
    moving = [m for m in _leaves(slide.moving) if m is not actuator]
    skip = {id(p) for p in (*_leaves(slide.moving), *_leaves(slide.rides), *slide.chains)} | {id(actuator)}
    still = [u for u in _units(node.part) if id(u) not in skip and not _deformable(u)]
    if not moving or u_far <= 0:
        return None, "", ""
    pairs = _near(node, decl, moving, still, place, u_far)
    if not pairs:
        return None, "", ""
    at_u: dict = {}

    def at(t: float):
        u = t * u_far
        label = f"{slide.label(round(place(u), 6))} [{u:.9f}]"
        at_u[label] = u
        move = slide.shift(place(u))
        return label, tuple((m, move) for m in slide.moving)

    ts = tuple(k / HARD_STEPS for k in range(HARD_STEPS + 1))
    sweep = RigidSweep(steps=tuple(at(t) for t in ts), pairs=pairs, between=at, ts=ts, stroke=u_far,
                       name=f"{decl.label}: hard stop", source=decl.source)
    for s in sweep_samples(node, sweep, prune=True):
        if s.distance <= sweep.clear.value and not s.slack:
            second = s.recheck() if s.recheck is not None else None
            if second is not None and second > sweep.clear.value:
                continue  # OCCT-045: the kernel's first reading, measured apart whole
            return _finer(node, sweep, s, at_u.get(s.label, 0.0), u_far), s.a, s.b
    return None, "", ""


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


def _finer(node, sweep, sample, u: float, u_far: float) -> float:
    """The sweep's first touch (found to its 0.1mm, `kernel.measure.REFINE`, on the touching side) bisected on its
    pair to `FINE` x 10 from the apart side below it."""
    from aicad.kernel.measure import (
        REFINE,
        _by_path,
        _node_axis,
        _probe,
        _unit,
        _unit_of,
    )

    if u <= 0:
        return 0.0
    x, y = (_unit_of(node, _by_path(node, p), sweep) for p in (sample.a, sample.b))
    units: dict = {}
    probe = _probe(node, sweep, _unit(units, x), _unit(units, y), x, y, _node_axis(node))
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
    t_m, mount_why = _host(node, decl, profile)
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
    inputs = [Input("line", f"{_pt(line[0])} along {_pt(line[1], 3)}", "measured",
                    f"{short_name(sw)}'s actuator port; {tr.ROLLER_NOTE}"),
              Input("speed", _q(speed, "speed"), "declared" if "trips" in said else "typical", said),
              Input("accel", _q(accel, "acceleration"), "declared" if "trips" in told else "typical", told),
              Input("d", _q(d), "derived", "v²/2a at that speed and accel")]
    if family in ("lever", "plunger"):
        return _lever(node, decl, line, shapes, poses, us, place, s_end, d, t_m, mount_why, actuator, inputs,
                      _result)
    return _sensor(node, decl, line, shapes, strikers, poses, us, place, s_end, d, t_m, mount_why, inputs, profile,
                   _result)


def _pt(v, digits: int = 2) -> str:
    return "(" + ", ".join(f"{c:.{digits}f}".rstrip("0").rstrip(".") or "0" for c in v) + ")"


def _rules_text(decl, fails, ok_text, seek) -> tuple:
    if fails:
        return FAIL, f"{decl.label} fails " + "; ".join(f"{rule}: {why}" for rule, why in fails) + seek
    return PASS, f"{decl.label}: {ok_text}{seek}"


def _seek(decl) -> str:
    return ("; seek_only: only the homing seek reaches it, so the design depends on soft limits being on (they keep "
            "rapids off the switch)" if decl.seek_only else "")


def _lever(node, decl, line, shapes, poses, us, place, s_end, d, t_m, mount_why, actuator, inputs, result):
    spec = decl.switch.spec
    deepest = spec.fp

    def dep_of(u: float) -> float:
        return _dep_all(line, shapes, poses(u), deepest) or 0.0

    deps = [dep_of(u) for u in us]
    pt = spec.fp - spec.op
    op_lo, op_hi = spec.op_window()
    limit = spec.fp - (spec.op + spec.op_tol) + 0.9 * spec.ot
    release = op_hi - spec.md
    t = spec.op_tol + t_m
    inputs += [Input("t", _q(t), "derived", "op tolerance + mount tolerance"),
               Input("op tolerance", _q(spec.op_tol), "datasheet", _src(spec)),
               Input("mount tolerance", _q(t_m), "declared" if decl.switch.adjusted else "typical", mount_why),
               Input("release band", _q(spec.md), "datasheet", f"md, {_src(spec)}"),
               Input("pull_off", _q(decl.pull_off), "declared", f"trips(pull_off=) (grbl's $27; "
                                                                 f"{tr.GRBL_DEFAULTS.title}: 1.0mm)"),
               Input("crush limit", _q(limit), "derived", f"fp - (op + op_tol) + 0.9 x ot (Omron: "
                                                          f"{tr.OMRON_OT_90.where}, {tr.OMRON_OT_90.url})")]
    fails = []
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
    u_early = _first(us, deps, lambda v: v + t_m >= op_lo, dep_of)
    u_late = _first(us, deps, lambda v: v - t_m >= op_hi, dep_of)
    inputs.insert(0, Input("trip", _q(place(u_nom) if u_nom is not None else math.nan), "measured",
                           f"where its depression reaches fp - op = {_mm(pt)} (its nominal operating point; "
                           f"may operate between {_mm(op_lo)} and {_mm(op_hi)} of depression, +/-{_mm(t_m)} mount)"))
    reach = (u_late if u_late is not None else PAST) + d + ROOM
    u_hs, a, b = _hard_stop(node, decl, actuator, place, reach)
    hit = f"{short_name(_part(node, a))} against {short_name(_part(node, b))}" if u_hs is not None else ""
    room = u_hs is None
    u_stop = reach if room else u_hs
    inputs.append(Input("hard stop", _q(place(u_stop)), "measured",
                        f"room past the trip: no contact up to {_mm(place(reach))} (the latest trip + d + "
                        f"{_mm(ROOM)})" if room else f"the first contact past the end: {hit} (the stroke sweep)"))
    if u_early is not None and u_early <= 0:
        worst = max(v for u, v in zip(us, deps) if u <= 1e-9)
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
        fails.append(("in time", f"its latest trip at {_mm(place(u_late))} plus the stopping distance d "
                                 f"{_mm(d)} ({_mm(place(u_late + d))}) runs past the hard stop at "
                                 f"{_mm(place(u_stop))} ({hit}): move the stop {_mm(u_late + d - u_stop)} farther, "
                                 f"the switch toward the striker, or slow the axis"))
    bound = min(u_stop, (u_late if u_late is not None else PAST) + d)
    upto = [v for u, v in zip(us, deps) if u <= bound + 1e-9] + [dep_of(bound)]
    pressed = max(upto)
    inputs.append(Input("depression at the stop", _q(pressed + t_m), "measured",
                        f"the most it is pressed up to {_mm(place(bound))} (where the axis stops), with the mount's "
                        f"{_mm(t_m)}"))
    crush = []
    if pressed + t_m > limit + 1e-9:
        crush.append(f"pressed {_mm(pressed + t_m)} by {_mm(place(bound))} (with the mount's {_mm(t_m)}), past "
                     f"{_mm(limit)} (90% of its least overtravel {_mm(spec.ot)} past its latest operating point)")
    if u_late is not None and u_late <= bound:
        span = [u for u in us if u_late - 1e-9 <= u <= bound + 1e-9] + [u_late, bound]
        low = min(span, key=dep_of)
        if dep_of(low) - t_m < release - 1e-9:
            crush.append(f"its depression falls to {_mm(dep_of(low))} at {_mm(place(low))}, under its release point "
                         f"({_mm(release)}, op's high end less md, with the mount's {_mm(t_m)}): it releases before "
                         f"the axis stops at {_mm(place(bound))}; a dog's flat must hold it at least t + d = "
                         f"{_mm(spec.op_tol + t_m + d)} past the trip: lengthen the flat")
    if crush:
        fix = (f"; head-on, it leaves 0.9 ot - 2t = {_mm(0.9 * spec.ot - 2 * (spec.op_tol + t_m))} of overtravel "
               f"to stop in, against d {_mm(d)}: strike a roller lever with a dog with a flat (at least t + d = "
               f"{_mm(spec.op_tol + t_m + d)} past the trip) or use a proximity sensor"
               + ("" if decl.seek_only else ", or trip it at the homing seek only (seek_only=True, soft limits on)")
               if not any("releases" in c for c in crush) else "")
        fails.append(("not crushed", "; ".join(crush) + fix))
    if not decl.pull_off > spec.md + 1e-9:
        fails.append(("pull-off", f"pull_off {_mm(decl.pull_off)} does not clear its release band (md "
                                  f"{_mm(spec.md)}): set $27 to {spec.md + 0.1:.1f} or more (grbl) or pulloff_mm "
                                  f"(FluidNC), and trips(..., pull_off={spec.md + 0.1:.1f}*mm)"))
    ok = (f"trips at {_mm(place(u_nom))} ({_mm(u_nom)} past the travel's end at {_mm(s_end)}; t +/-{_mm(t)}), "
          f"stops within d {_mm(d)} by {_mm(place(u_late + d))}, "
          + (f"room past it to {_mm(place(u_stop))}" if room else
             f"{_mm(u_stop - u_late - d)} before the hard stop at {_mm(place(u_stop))} ({hit})")
          + f"; pressed {_mm(pressed + t_m)} of its {_mm(limit)} limit; pull-off {_mm(decl.pull_off)} over md "
            f"{_mm(spec.md)}") if not fails else ""
    status, message = _rules_text(decl, fails, ok, _seek(decl))
    return result(node, decl, status, message, _q(place(u_nom)) if u_nom is not None else None, inputs=inputs)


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


def _sensor(node, decl, line, shapes, strikers, poses, us, place, s_end, d, t_m, mount_why, inputs, profile, result):
    spec = decl.switch.spec
    slot = spec.family == "slot"
    if slot:
        half = spec.gap / 2
        threshold = [None] * len(strikers)
        t_own, band, band_src = 0.0, spec.differential or 0.0, f"differential, {_src(spec)}"
    else:
        factors = [_factor(spec, p, profile) for p in strikers]
        threshold = [None if f is None else spec.sa * f for f, _ in factors]
        t_own = 0.1 * spec.sn
        band = spec.hysteresis if spec.hysteresis is not None else 0.2 * spec.sn
        band_src = f"hysteresis, {_src(spec)}"
    t = t_own + t_m

    def gaps(u: float) -> list:
        out = []
        for shape, trsf in zip(shapes, poses(u)):
            origin, n = _moved_line(line, trsf)
            out.append(_blocked(shape, origin, n, half) if slot else _gap(shape, origin, n))
        return out

    def sensed_of(g) -> bool:
        if slot:
            return any(g)
        return any(x is not None and lim is not None and x <= lim + 1e-9 for x, lim in zip(g, threshold))

    readings = [gaps(u) for u in us]
    sensed = [sensed_of(g) for g in readings]
    inputs += [Input("t", _q(t), "derived", "the sensor's repeat + mount tolerance"),
               Input("op tolerance", _q(t_own), "standard" if not slot else "typical",
                     f"0.1 x sn ({tr.IEC_REPEAT.title}: {tr.IEC_REPEAT.where}, {tr.IEC_REPEAT.url})" if not slot else
                     "a slot sensor's beam: no repeat figure (its row has none)"),
               Input("mount tolerance", _q(t_m), "declared" if decl.switch.adjusted else "typical", mount_why),
               Input("release band", _q(band), "datasheet", band_src),
               Input("pull_off", _q(decl.pull_off), "declared", f"trips(pull_off=) (grbl's $27; "
                                                                 f"{tr.GRBL_DEFAULTS.title}: 1.0mm)"),
               Input("crush limit", _q(0.0), "derived", "a sensor has no overtravel: its target never touches it")]
    fails = []
    if not slot:
        nearest = min((x for g in readings for x in g if x is not None), default=None)
        named = [(p, f, m) for p, (f, m) in zip(strikers, factors)]
        unmapped = [(p, m) for (p, f, m), x in zip(named, zip(*readings)) if f is None
                    and any(v is not None and v <= spec.sa for v in x)]
        lims = [lim for lim in threshold if lim is not None]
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
            far = _off_line(line, shapes, poses(PAST))
            fails.append(("not struck", f"the target never crosses its {'beam' if slot else 'axis'}: it passes "
                                        f"{_mm(far)} off it at nearest: move the sensor onto the target's path"))
        elif not fails:
            lim = max(lims) if lims else spec.sa
            fails.append(("not sensed", f"the target passes {_mm(nearest)} from its face at nearest, over its "
                                        f"assured gap {lim:.3g}mm (sa x the target's factor): bring it within "
                                        f"{lim:.3g}mm, or make the target steel"))
        status, message = _rules_text(decl, fails, "", "")
        return result(node, decl, status, message, inputs=inputs)
    u_op = _first(us, sensed, bool, lambda u: sensed_of(gaps(u)))
    inputs.insert(0, Input("trip", _q(place(u_op)), "measured", "where the target first comes within its assured "
                                                                "gap" if not slot else "where the flag first meets "
                                                                                       "its beam"))
    reach = u_op + t + d + ROOM
    u_hs, a, b = _hard_stop(node, decl, None, place, reach)
    room = u_hs is None
    u_stop = reach if room else u_hs
    hit = f"{short_name(_part(node, a))} against {short_name(_part(node, b))}" if not room else ""
    inputs.append(Input("hard stop", _q(place(u_stop)), "measured",
                        f"room past the trip: no contact up to {_mm(place(reach))}" if room else
                        f"the first contact past the end: {hit} (the stroke sweep)"))
    if u_op - t <= 0:
        fails.append(("no false trip", f"it may operate inside the travel: at {_mm(place(u_op))} less t "
                                        f"{_mm(t)}, at or before the end at {_mm(s_end)}: move it more than "
                                        f"{_mm(t - u_op)} farther along the travel"))
    if u_op + t + d > u_stop + 1e-9:
        fails.append(("in time", f"its latest trip at {_mm(place(u_op + t))} plus the stopping distance d {_mm(d)} "
                                 f"runs past the hard stop at {_mm(place(u_stop))} ({hit})"))
    bound = min(u_stop, u_op + t + d)
    touched = [u for u, g in zip(us, readings) if u <= bound + 1e-9 and not slot
               and any(x is not None and x <= TOUCH for x in g)]
    own = not room and any(p.startswith(decl.switch.path + ".") for p in (a, b))
    inputs.append(Input("depression at the stop", _q(0.0), "measured", "a sensor is never pressed"))
    if touched or own:
        where = place(touched[0]) if touched else place(u_stop)
        fails.append(("not touched", f"the target touches the sensor at {_mm(where)}: keep a gap over 0 within its "
                                     f"assured gap"))
    span = [u for u in us if u_op - 1e-9 <= u <= bound + 1e-9] + [bound]
    gone = next((u for u in span if not sensed_of(gaps(u))), None)
    if gone is not None:
        fails.append(("not crushed", f"the target leaves it at {_mm(place(gone))}, before the axis stops at "
                                     f"{_mm(place(bound))}: it releases; the target must hold it at least t + d = "
                                     f"{_mm(t + d)} past the trip: lengthen the target"))
    if not decl.pull_off > band + 1e-9:
        fails.append(("pull-off", f"pull_off {_mm(decl.pull_off)} does not clear its release band ({_mm(band)}): "
                                  f"set $27 to {band + 0.1:.1f} or more (grbl) or pulloff_mm (FluidNC)"))
    ok = (f"trips at {_mm(place(u_op))} ({_mm(u_op)} past the travel's end at {_mm(s_end)}; t +/-{_mm(t)}), stops "
          f"within d {_mm(d)}, " + (f"room past it to {_mm(place(u_stop))}" if room else
                                    f"{_mm(u_stop - u_op - t - d)} before the hard stop at {_mm(place(u_stop))} "
                                    f"({hit})") + f"; pull-off {_mm(decl.pull_off)} over its release band "
                                                  f"{_mm(band)}") if not fails else ""
    status, message = _rules_text(decl, fails, ok, _seek(decl))
    return result(node, decl, status, message, _q(place(u_op)), inputs=inputs)


# --- turns' pressed pairs (Decision 24) ----------------------------------------------------------------------------


def _switch_of(pair):
    from aicad.kits.mech.checks import _is_actuator

    actuator = next(x for x in pair if _is_actuator(x))
    return actuator.__dict__.get("_owner")


def _resolved(sweep, owned: dict) -> tuple:
    """`(sweep with its pressed pairs resolved or None when nothing is left, the trips that own some)`: a pair whose
    switch a `Trips` names is left out (pressed by design), any other swept as a pair."""
    import dataclasses

    mine = [p for p in sweep.pressed if id(_switch_of(p)) in owned]
    rest = tuple(p for p in sweep.pressed if id(_switch_of(p)) not in owned)
    names = list(dict.fromkeys(owned[id(_switch_of(p))].label for p in mine))
    pairs = tuple(sweep.pairs) + rest
    if not pairs and not sweep.belts:
        return None, names
    return dataclasses.replace(sweep, pairs=pairs, pressed=()), names


def sweep_pressed(node, decl, declared, measure):
    """`turns` with its pressed pairs (Decision 24): each pair of a switch's actuator and a unit moving relative to it
    is pressed by design when a `mech.trips` in the same checks() names that switch, and left to it; else it is swept
    as any pair. `measure(sweep)` measures what is left; a pass names the pressed switches."""
    import dataclasses

    from aicad.kernel.measure import _result

    owned = {id(d.switch): d for d in declared if type(d).__name__ == "Trips"}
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
