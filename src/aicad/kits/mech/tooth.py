"""Tooth profiles (G1 spec §2.2): `gear_sketch(spec)`, an external gear's
closed outline, and `ring_sketch(spec)`, an internal gear's toothed hole.
Pure Python, drawn with `Sketch.path`.

Each flank is one `spline_through` through `FLANK_POINTS` exact involute
points, evenly spaced in radius, with the involute's exact unit tangents at
both ends; the tip and root are true arcs about the centre and the root
fillet a true arc tangent to the root circle and to the involute itself
(a ring; an external gear whose fillet meets its flank above the base
circle) or to the radial line below it (an external gear with a root below
its base circle). Every flank point is self-tested first: the involute's
normal through it must pass at the base radius from the centre.

A "lobe" is what the involute bounds: an external gear's tooth, a ring's
tooth space. Lobe k is centred at 360k/z deg, lobe 0 on +u. Its flank on
the clockwise side is `side = -1`, on the counterclockwise side `+1`.

Keys per tooth k of `gear_sketch`, counterclockwise: `root_k` (the root arc
before tooth k), `fillet_k_cw`, `radial_k_cw` (only when the root is below
the base circle), `flank_k_cw`, `tip_k`, `flank_k_ccw`, `radial_k_ccw`,
`fillet_k_ccw`. Per space k of `ring_sketch`: `tip_k` (the ring tooth's tip
on the space's clockwise side), `radial_k_cw` (only when the tip is inside
the base circle), `flank_k_cw`, `fillet_k_cw`, `root_k` (the space's floor),
`fillet_k_ccw`, `flank_k_ccw`, `radial_k_ccw`.

Both sketches carry `kit="mech"` (`Sketch.kit`): the tree records it on the
feature that uses them, and a build that draws gears is routed to the
working-to-a-standard skill."""
import dataclasses
import functools
import math

from aicad.core.sketch import Sketch
from aicad.core.units import mm, value_text
from aicad.errors import AicadError, caller_source
from aicad.kits.mech.spec import ROOT_FILLET, GearError, GearSpec

# exact involute points per flank: the built spline is within about 0.002 x module of the involute (2.1um at 15T m2,
# 5.3um at 8T m3, the worst measured; even radius spacing)
FLANK_POINTS = 12
FILLET_FIT = 0.9  # a defaulted root fillet too big for the space is cut to this share of the largest that fits
SELF_TEST_TOL = 1e-6  # mm: how near the base radius every flank point's normal must pass the centre
_RADIAL_MIN = 1e-6  # mm: a radial line shorter than this is not drawn (the flank starts where the fillet ends)
_BISECT = 80  # bisection steps at most: (hi - lo) / 2^80 is far below float resolution; each loop stops sooner,
# when the midpoint is an end (the float interval cannot shrink: what the remaining steps would return)


def involute(rb: float, t: float, centre: float, base_half: float, side: int) -> tuple[float, float]:
    """The flank point at roll angle t (radians) of a lobe (a tooth, or a ring's space) centred at angle `centre`
    whose half-angle at the base circle is `base_half`: side -1 its clockwise flank, +1 its counterclockwise one."""
    r = rb * math.hypot(1.0, t)
    a = centre + side * (base_half - (t - math.atan(t)))
    return (r * math.cos(a), r * math.sin(a))


def _tangent(p: tuple[float, float], t: float, side: int) -> tuple[float, float]:
    """The unit tangent, outward, at flank point p of roll angle t: (e_r - side t e_theta) / sqrt(1 + t^2)."""
    a = math.atan2(p[1], p[0])
    er, et = (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))
    k = math.hypot(1.0, t)
    return ((er[0] - side * t * et[0]) / k, (er[1] - side * t * et[1]) / k)


def _self_test(rb, t, centre, base_half, side, key):
    if t == 0:
        return
    h = 1e-5
    p = involute(rb, t, centre, base_half, side)
    a, b = involute(rb, t + h, centre, base_half, side), involute(rb, t - h, centre, base_half, side)
    d = (a[0] - b[0], a[1] - b[1])
    passes = abs(p[0] * d[0] + p[1] * d[1]) / math.hypot(*d)
    if abs(passes - rb) > SELF_TEST_TOL:
        raise AicadError(f"gear profile self-test: {key}'s normal passes {passes:.7f}mm from the centre, not the base "
                         f"radius {rb:.7f}mm (an aicad bug)", code="error")


# --- helpers -----------------------------------------------------------------------------------------------------


def _polar(r: float, a: float) -> tuple[float, float]:
    return (r * math.cos(a), r * math.sin(a))


def _q(p: tuple[float, float]) -> tuple:
    """A point in mm as the path takes it."""
    return (p[0] * mm, p[1] * mm)


_ORIGIN = (0 * mm, 0 * mm)


def _roll(rb: float, r: float) -> float:
    """The roll angle at radius r (at least the base radius; 0 at it)."""
    return math.sqrt(max(0.0, (r / rb) ** 2 - 1.0))


def _flank(rb: float, r0: float, r1: float, centre: float, base_half: float, side: int, key: str,
           t0: float | None = None, t1: float | None = None) -> tuple[list, tuple, tuple]:
    """The `FLANK_POINTS` involute points of a flank from radius r0 out to r1 (the first at roll angle `t0`, the last
    at `t1`, when given), evenly spaced in radius, each self-tested, and the outward unit tangents at both ends."""
    ts = [_roll(rb, r0 + (r1 - r0) * i / (FLANK_POINTS - 1)) for i in range(FLANK_POINTS)]
    if t0 is not None:
        ts[0] = t0
    if t1 is not None:
        ts[-1] = t1
    for t in ts:
        _self_test(rb, t, centre, base_half, side, key)
    pts = [involute(rb, t, centre, base_half, side) for t in ts]
    return pts, _tangent(pts[0], ts[0], side), _tangent(pts[-1], ts[-1], side)


def _check_spec(spec, internal: bool, name: str, other: str, source: str | None) -> None:
    if not isinstance(spec, GearSpec):
        raise GearError(f"{name} takes a GearSpec, like mech.GearSpec(20, 1.5*mm), got {value_text(spec)}",
                        source=source)
    if spec.internal != internal:
        if internal:
            raise GearError(f"{spec.label} is an external gear: draw its outline with mech.{other}(spec); {name} "
                            f"is a ring's toothed hole (GearSpec(..., internal=True))", source=source)
        raise GearError(f"{spec.label} is a ring: cut its toothed hole with mech.{other}(spec); {name} draws an "
                        f"external gear's outline", source=source)
    land = spec.top_land
    if land.value <= 0:
        # Only the project's backlash can point a tooth here: a spec pointed at its given backlash (or at none) is
        # refused when it is made. The land falls linearly with the backlash, by r_a/r per mm (the tooth thins by
        # b at the reference radius r and its tip is at r_a), so b + land·r/r_a is where it reaches 0.
        b = spec.backlash.value
        ref, _, ra, _ = spec.radii()
        most = math.floor((b + land.value * ref / ra) * 1000 - 1e-9) / 1000
        undercut, fix = spec._pointed_fix(auto=spec.shift <= spec.min_shift)
        why = " (less shift would undercut)" if undercut else ""
        raise GearError(f"{spec.label} is pointed after the {spec.backlash} backlash in force ([fits] "
                        f"gear_backlash or the process's default): a backlash of at most {most:g}mm keeps a tip "
                        f"([fits] gear_backlash, or backlash= on the spec); otherwise{why}, {fix}", source=source)


def _bisect_max(fits, hi: float) -> float:
    """The largest x in [0, hi] with fits(x), fits rising to falling once (fits(0) true)."""
    lo = 0.0
    if fits(hi):
        return hi
    for _ in range(_BISECT):
        mid = (lo + hi) / 2
        if mid in (lo, hi):
            break
        if fits(mid):
            lo = mid
        else:
            hi = mid
    return lo


def _root_fillet(spec: GearSpec, largest: float, source: str | None) -> float:
    """The root fillet in mm: the given one (refused when it does not fit), else 0.38 m cut to `FILLET_FIT` of the
    largest that fits."""
    if spec.root_fillet is None:
        return min(ROOT_FILLET * spec.module.value, FILLET_FIT * largest)
    rho = spec.root_fillet.value
    if rho > 0 and rho >= largest - _RADIAL_MIN:
        what = "ring" if spec.internal else "gear"
        most = math.floor(largest * 100) / 100
        raise GearError(f"root_fillet {spec.root_fillet} does not fit the {spec.teeth}-tooth {what}'s tooth space: "
                        f"at most {most:g}mm (or leave it out: {ROOT_FILLET:g}m, cut to fit)", source=source)
    return rho


def _fillet_centre(rb: float, t: float, centre: float, base_half: float, side: int, rho: float,
                   into: int) -> tuple[tuple[float, float], tuple[float, float]]:
    """The flank point at roll angle t and the centre of the circle of radius rho tangent to the flank there, on the
    lobe's side (`into` +1: a ring's fillet, in its space) or away from it (-1: an external gear's, in the space
    between teeth). The normal into the lobe is -(side e_theta + t e_r)/sqrt(1 + t^2)."""
    p = involute(rb, t, centre, base_half, side)
    a = math.atan2(p[1], p[0])
    er, et = (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))
    k = -into * rho / math.hypot(1.0, t)
    return p, (p[0] + k * (side * et[0] + t * er[0]), p[1] + k * (side * et[1] + t * er[1]))


def _touch(rb: float, lo: float, hi: float, base_half: float, rho: float, reach: float, into: int) -> float | None:
    """The roll angle in [lo, hi] on lobe 0's clockwise flank where the fillet of radius rho (`_fillet_centre`) has
    its centre at `reach` from the centre, so it is tangent to that circle's concentric root: by bisection; None
    when no such point lies in [lo, hi]."""
    def over(t: float) -> float:
        return math.hypot(*_fillet_centre(rb, t, 0.0, base_half, -1, rho, into)[1]) - reach

    if over(lo) >= 0 or over(hi) <= 0:
        return None
    for _ in range(_BISECT):
        mid = (lo + hi) / 2
        if mid in (lo, hi):
            break
        if over(mid) < 0:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


# --- where the involute starts ------------------------------------------------------------------------------------


def _gear_fillet(spec: GearSpec, source: str | None) -> tuple[float, float]:
    """An external gear's root fillet (mm) and the roll angle where its involute starts: above the fillet, or 0 (the
    base circle) when the fillet meets a radial line below the base circle. `bad-gear` for a given fillet too big."""
    z = spec.teeth
    _, rb, ra, rf = spec.radii()
    base_half = spec.tooth_half_angle(rb)
    t_tip = _roll(rb, ra)

    def touch(rho: float) -> float | None:
        """Where tooth 0's clockwise fillet meets its flank (roll angle), when it does above the base circle."""
        rc = rf + rho
        return None if rc * rc - rho * rho <= rb * rb else _touch(rb, 0.0, t_tip, base_half, rho, rc, -1)

    def fits(rho: float) -> bool:  # the fillet's centre on its side of the space's centre line
        rc = rf + rho
        if rc * rc - rho * rho <= rb * rb:  # tangent to the radial line below the base circle
            return base_half + math.asin(rho / rc) < math.pi / z
        t = touch(rho)
        if t is None:
            return False
        c = _fillet_centre(rb, t, 0.0, base_half, -1, rho, -1)[1]
        return math.atan2(c[1], c[0]) > -math.pi / z

    s = math.sin(math.pi / z)
    rho = _root_fillet(spec, _bisect_max(fits, rf * s / (1 - s)), source)
    rc = rf + rho
    if rc * rc - rho * rho <= rb * rb:
        return rho, 0.0
    if rho == 0:
        return rho, _roll(rb, rf)
    t_start = touch(rho)
    if t_start is None:  # cannot happen: the fillet fits
        raise AicadError(f"gear_sketch: no fillet of {rho:.4f}mm touches {spec.label}'s flank (an aicad bug)",
                         code="error")
    return rho, t_start


def _ring_fillet(spec: GearSpec, source: str | None) -> tuple[float, float]:
    """A ring's root fillet (mm) and the roll angle where its involute ends at the fillet (or the root, with none).
    `bad-gear` for a given fillet too big."""
    _, rb, ri, ro = spec.radii()
    base_half = spec.space_half_angle(rb)
    rs = max(rb, ri)

    def fits(rho: float) -> bool:  # the fillet's centre on its side of the space's centre line
        if rho == 0:
            return True
        t = _touch(rb, _roll(rb, rs), _roll(rb, ro), base_half, rho, ro - rho, +1)
        if t is None:
            return False
        c = _fillet_centre(rb, t, 0.0, base_half, -1, rho, +1)[1]
        return math.atan2(c[1], c[0]) < 0

    rho = _root_fillet(spec, _bisect_max(fits, ro - rs), source)
    t_top = _touch(rb, _roll(rb, rs), _roll(rb, ro), base_half, rho, ro - rho, +1) if rho > 0 else _roll(rb, ro)
    if t_top is None:  # cannot happen: the fillet fits
        raise AicadError(f"ring_sketch: no fillet of {rho:.4f}mm touches {spec.label}'s flank (an aicad bug)",
                         code="error")
    return rho, t_top


def flank_start(spec: GearSpec):
    """Where the involute begins above the root fillet, as a radius (a Quantity, mm): an external gear's lowest
    involute point (its base radius when the fillet meets a radial line below the base circle), a ring's outermost
    (where its fillet, or its root, takes over). A mate's contact must stay on the involute: at or above this radius
    on an external gear, at or below it on a ring (`Mesh.pair_checks`). `bad-gear` for a given fillet too big."""
    source = caller_source()
    if not isinstance(spec, GearSpec):
        raise GearError(f"flank_start takes a GearSpec, like mech.GearSpec(20, 1.5*mm), got {value_text(spec)}",
                        source=source)
    rb = spec.radii()[1]
    try:
        _, t = _fillet(spec, spec.backlash.value)
    except GearError as exc:  # a given fillet too big, refused at this caller's line
        raise GearError(exc.message, source=source) from None
    return rb * math.hypot(1.0, t) * mm


@functools.lru_cache(maxsize=1024)
def _fillet(spec: GearSpec, backlash: float) -> tuple[float, float]:
    """`_gear_fillet` or `_ring_fillet`, kept per spec and the backlash in force (the tooth's width, and so the
    fillet, follows it): `Planetary.options()` checks the same suns and planets in many sets, and the external
    fillet's nested bisection costs milliseconds. A refusal is not kept."""
    return (_ring_fillet if spec.internal else _gear_fillet)(spec, None)


def ring_root_section(spec: GearSpec, slope: float) -> tuple[float, float, float]:
    """(x, y, rho) in mm of a ring tooth's root where its drawn fillet's tangent leans `slope` (radians) from the tooth's
    centre line: half the tooth's thickness there, the distance from the ring's centre along that line, and the fillet's
    radius. `bad-gear` for a ring with no fillet: a sharp corner has no such section."""
    _, rb, _, _ = spec.radii()
    rho, t = _fillet(spec, spec.backlash.value)
    if rho <= 0:
        raise GearError(f"{spec.label} has no root fillet (root_fillet 0mm), so no root stress can be worked out: give "
                        f"it one, or leave root_fillet out for {ROOT_FILLET:g} x module", source=caller_source())
    _, c = _fillet_centre(rb, t, 0.0, spec.space_half_angle(rb), -1, rho, +1)
    turn = math.atan2(c[1], c[0]) + math.pi / spec.teeth  # from the middle of the tooth beside space 0
    r = math.hypot(*c)
    return r * math.sin(turn) - rho * math.cos(slope), r * math.cos(turn) + rho * math.sin(slope), rho


def fillet_for_start(spec: GearSpec, r: float) -> float:
    """The root fillet (mm) whose involute starts at radius r mm (above the base circle, inside the root): the
    circle tangent to the flank at r and to the root circle. An external gear's centre lies on the flank's normal
    away from the tooth at r_f + rho from the centre, so rho = (|p|^2 - r_f^2) / (2 (r_f - p.n)); a ring's, into
    its space at r_root - rho, so rho = (r_root^2 - |p|^2) / (2 (r_root + p.n)). A larger fillet starts the involute
    further from the root."""
    _, rb, _, root = spec.radii()
    if spec.internal:
        base_half, into = spec.space_half_angle(rb), +1
    else:
        base_half, into = spec.tooth_half_angle(rb), -1
    p, c = _fillet_centre(rb, _roll(rb, r), 0.0, base_half, -1, 1.0, into)
    n = (c[0] - p[0], c[1] - p[1])  # the unit normal toward the fillet's centre
    pn, pp = p[0] * n[0] + p[1] * n[1], p[0] ** 2 + p[1] ** 2
    if spec.internal:
        return (root * root - pp) / (2 * (root + pn))
    return (pp - root * root) / (2 * (root - pn))


# --- the external gear -------------------------------------------------------------------------------------------


def gear_sketch(spec: GearSpec) -> Sketch:
    """An external gear's closed outline (a `Sketch`), centred on the origin, tooth k centred at 360k/z deg (tooth
    0 on +u): involute flanks (`flank_k_cw`, `flank_k_ccw`, splines), the tip arc `tip_k`, the root arc `root_k`
    before tooth k, tangent root fillets `fillet_k_cw`/`fillet_k_ccw` and, when the root is below the base circle,
    the radial lines `radial_k_cw`/`radial_k_ccw` between them and the flanks. The tooth is thinned by the backlash
    in force (`spec.backlash`). `bad-gear` for a ring's spec (use `ring_sketch`), a tooth pointed after the backlash,
    or a given `root_fillet` too big for the space."""
    source = caller_source()
    _check_spec(spec, False, "gear_sketch", "ring_sketch", source)
    z = spec.teeth
    _, rb, ra, rf = spec.radii()
    base_half = spec.tooth_half_angle(rb)
    t_tip = _roll(rb, ra)
    rho, t_start = _gear_fillet(spec, source)
    rc = rf + rho
    rt = math.sqrt(rc * rc - rho * rho)  # where a fillet tangent to a radial line meets it
    below = rt <= rb  # the fillet (or the root, rho = 0) meets a radial line below the base circle
    radial = below and rb - rt >= _RADIAL_MIN
    r_start = rb * math.hypot(1.0, t_start)
    gamma = math.asin(rho / rc)

    def corner(phi: float, side: int):
        """(the root's end, the fillet's centre or None, the fillet's end) on tooth `phi`'s `side`."""
        if below:
            a = phi + side * base_half
            return (_polar(rf, a + side * gamma), _polar(rc, a + side * gamma) if rho > 0 else None, _polar(rt, a))
        p, c = _fillet_centre(rb, t_start, phi, base_half, side, rho, -1)
        if rho == 0:
            return p, None, p
        return _polar(rf, math.atan2(c[1], c[0])), c, p

    pitch = 2 * math.pi / z
    path = Sketch.path(start=_q(corner(-pitch, +1)[0]))
    for k in range(z):
        phi = k * pitch
        foot, centre, end = corner(phi, -1)
        path = path.arc_to(_q(foot), center=_ORIGIN, key=f"root_{k}")
        if centre is not None:
            path = path.arc_to(_q(end), center=_q(centre), ccw=False, key=f"fillet_{k}_cw")
        cw, t0, t1 = _flank(rb, r_start, ra, phi, base_half, -1, f"flank_{k}_cw", t0=t_start, t1=t_tip)
        if radial:
            path = path.line_to(_q(cw[0]), key=f"radial_{k}_cw")
        path = path.spline_through([_q(p) for p in cw[1:]], start_tangent=t0, end_tangent=t1, key=f"flank_{k}_cw")
        ccw, t0, t1 = _flank(rb, r_start, ra, phi, base_half, +1, f"flank_{k}_ccw", t0=t_start, t1=t_tip)
        path = path.arc_to(_q(ccw[-1]), center=_ORIGIN, key=f"tip_{k}")
        path = path.spline_through([_q(p) for p in ccw[-2::-1]], start_tangent=(-t1[0], -t1[1]),
                                   end_tangent=(-t0[0], -t0[1]), key=f"flank_{k}_ccw")
        foot, centre, end = corner(phi, +1)
        if radial:
            path = path.line_to(_q(end), key=f"radial_{k}_ccw")
        if centre is not None:
            path = path.arc_to(_q(foot), center=_q(centre), ccw=False, key=f"fillet_{k}_ccw")
    return dataclasses.replace(path.close(), kit="mech")  # the tree records it, skill matching reads it


# --- the ring ----------------------------------------------------------------------------------------------------


def ring_sketch(spec: GearSpec) -> Sketch:
    """An internal gear's toothed hole (a `Sketch`, the region to cut from a disc), centred on the origin, tooth
    space k centred at 360k/z deg (space 0 on +u): the ring tooth's tip arc `tip_k` on the space's clockwise side,
    the involute flanks `flank_k_cw`/`flank_k_ccw` (splines), fillets `fillet_k_cw`/`fillet_k_ccw` tangent to the
    flank and the root circle, the space's floor `root_k`, and `radial_k_cw`/`radial_k_ccw` when the tip is inside
    the base circle. The space is widened by the backlash in force (`spec.backlash`). `bad-gear` for an external
    gear's spec (use `gear_sketch`), a ring tooth pointed after the backlash, or a given `root_fillet` too big."""
    source = caller_source()
    _check_spec(spec, True, "ring_sketch", "gear_sketch", source)
    z = spec.teeth
    _, rb, ri, ro = spec.radii()
    base_half = spec.space_half_angle(rb)
    rs = max(rb, ri)
    radial = rb - ri >= _RADIAL_MIN
    eta = spec.space_half_angle(rs)  # the space's half-angle where its flank starts
    rho, t_top = _ring_fillet(spec, source)
    r_top = rb * math.hypot(1.0, t_top)
    pitch = 2 * math.pi / z

    path = Sketch.path(start=_q(_polar(ri, -pitch + eta)))
    for k in range(z):
        phi = k * pitch
        path = path.arc_to(_q(_polar(ri, phi - eta)), center=_ORIGIN, key=f"tip_{k}")
        cw, t0, t1 = _flank(rb, rs, r_top, phi, base_half, -1, f"flank_{k}_cw", t1=t_top)
        if radial:
            path = path.line_to(_q(cw[0]), key=f"radial_{k}_cw")
        path = path.spline_through([_q(p) for p in cw[1:]], start_tangent=t0, end_tangent=t1, key=f"flank_{k}_cw")
        ccw, u0, u1 = _flank(rb, rs, r_top, phi, base_half, +1, f"flank_{k}_ccw", t1=t_top)
        if rho > 0:
            c_cw = _fillet_centre(rb, t_top, phi, base_half, -1, rho, +1)[1]
            c_ccw = _fillet_centre(rb, t_top, phi, base_half, +1, rho, +1)[1]
            scale = ro / math.hypot(*c_cw)
            path = path.arc_to(_q((c_cw[0] * scale, c_cw[1] * scale)), center=_q(c_cw), key=f"fillet_{k}_cw")
            path = path.arc_to(_q((c_ccw[0] * scale, c_ccw[1] * scale)), center=_ORIGIN, key=f"root_{k}")
            path = path.arc_to(_q(ccw[-1]), center=_q(c_ccw), key=f"fillet_{k}_ccw")
        else:
            path = path.arc_to(_q(ccw[-1]), center=_ORIGIN, key=f"root_{k}")
        path = path.spline_through([_q(p) for p in ccw[-2::-1]], start_tangent=(-u1[0], -u1[1]),
                                   end_tangent=(-u0[0], -u0[1]), key=f"flank_{k}_ccw")
        if radial:
            path = path.line_to(_q(_polar(ri, phi + eta)), key=f"radial_{k}_ccw")
    return dataclasses.replace(path.close(), kit="mech")  # the tree records it, skill matching reads it
