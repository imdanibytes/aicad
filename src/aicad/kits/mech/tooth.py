"""Tooth profiles (G1 spec §2.2): `gear_sketch(spec)`, an external gear's
closed outline, and `ring_sketch(spec)`, an internal gear's toothed hole.
Pure Python, drawn with `Sketch.path`.

Each flank is one `spline_through` through `FLANK_POINTS` exact involute
points, evenly spaced in radius, with the involute's exact unit tangents at
both ends; the tip and root are true arcs about the centre and the root
fillet a true arc tangent to the root circle and to the flank (a ring) or
the radial line below the base circle (an external gear). Every flank point
is self-tested first: the involute's normal through it must pass at the
base radius from the centre.

A "lobe" is what the involute bounds: an external gear's tooth, a ring's
tooth space. Lobe k is centred at 360k/z deg, lobe 0 on +u. Its flank on
the clockwise side is `side = -1`, on the counterclockwise side `+1`.

Keys per tooth k of `gear_sketch`, counterclockwise: `root_k` (the root arc
before tooth k), `fillet_k_cw`, `radial_k_cw` (only when the root is below
the base circle), `flank_k_cw`, `tip_k`, `flank_k_ccw`, `radial_k_ccw`,
`fillet_k_ccw`. Per space k of `ring_sketch`: `tip_k` (the ring tooth's tip
on the space's clockwise side), `radial_k_cw` (only when the tip is inside
the base circle), `flank_k_cw`, `fillet_k_cw`, `root_k` (the space's floor),
`fillet_k_ccw`, `flank_k_ccw`, `radial_k_ccw`."""
import math

from aicad.core.sketch import Sketch
from aicad.core.units import mm, value_text
from aicad.errors import AicadError, caller_source
from aicad.kits.mech.spec import ROOT_FILLET, GearError, GearSpec

FLANK_POINTS = 12  # exact involute points per flank (planning: within 0.002mm of the involute at module 2)
FILLET_FIT = 0.9  # a defaulted root fillet too big for the space is cut to this share of the largest that fits
SELF_TEST_TOL = 1e-6  # mm: how near the base radius every flank point's normal must pass the centre
_RADIAL_MIN = 1e-6  # mm: a radial line shorter than this is not drawn (the flank starts where the fillet ends)
_LAND_FIX = "fewer, larger teeth (a larger module), or less shift"
_BISECT = 80  # bisection steps: (hi - lo) / 2^80 is far below float resolution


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
           t1: float | None = None) -> tuple[list, tuple, tuple]:
    """The `FLANK_POINTS` involute points of a flank from radius r0 out to r1 (the last at roll angle `t1` when
    given), evenly spaced in radius, each self-tested, and the outward unit tangents at both ends."""
    ts = [_roll(rb, r0 + (r1 - r0) * i / (FLANK_POINTS - 1)) for i in range(FLANK_POINTS)]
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
        b = spec.backlash
        whose = "given" if spec.given_backlash is not None else "project's [fits] gear_backlash"
        raise GearError(f"{spec.label} has pointed teeth after the {b} backlash in force (the {whose}): its top "
                        f"land is {land.value:.3g}mm: less backlash (backlash= or [fits] gear_backlash), "
                        f"{_LAND_FIX}", source=source)


def _bisect_max(fits, hi: float) -> float:
    """The largest x in [0, hi] with fits(x), fits rising to falling once (fits(0) true)."""
    lo = 0.0
    if fits(hi):
        return hi
    for _ in range(_BISECT):
        mid = (lo + hi) / 2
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

    def psi(r: float) -> float:
        return base_half - (_roll(rb, r) - math.atan(_roll(rb, r)))

    def geometry(rho: float) -> tuple[float, float, float]:
        rt = math.sqrt((rf + rho) ** 2 - rho ** 2)
        return rt, max(rb, rt), math.asin(rho / (rf + rho))

    def fits(rho: float) -> bool:  # the fillet's centre on its side of the space's centre line
        _, rs, gamma = geometry(rho)
        return math.pi / z - psi(rs) - gamma > 0

    s = math.sin(math.pi / z)
    rho = _root_fillet(spec, _bisect_max(fits, rf * s / (1 - s)), source)
    rt, rs, gamma = geometry(rho)
    radial = rs - rt >= _RADIAL_MIN
    pitch = 2 * math.pi / z
    rc = rf + rho  # the fillet centres' radius

    path = Sketch.path(start=_q(_polar(rf, -pitch + psi(rs) + gamma)))
    for k in range(z):
        phi = k * pitch
        b0, b1 = phi - psi(rs), phi + psi(rs)
        path = path.arc_to(_q(_polar(rf, b0 - gamma)), center=_ORIGIN, key=f"root_{k}")
        if rho > 0:
            path = path.arc_to(_q(_polar(rt, b0)), center=_q(_polar(rc, b0 - gamma)), ccw=False, key=f"fillet_{k}_cw")
        cw, t0, t1 = _flank(rb, rs, ra, phi, base_half, -1, f"flank_{k}_cw")
        if radial:
            path = path.line_to(_q(cw[0]), key=f"radial_{k}_cw")
        path = path.spline_through([_q(p) for p in cw[1:]], start_tangent=t0, end_tangent=t1, key=f"flank_{k}_cw")
        path = path.arc_to(_q(_polar(ra, phi + psi(ra))), center=_ORIGIN, key=f"tip_{k}")
        ccw, t0, t1 = _flank(rb, rs, ra, phi, base_half, +1, f"flank_{k}_ccw")
        path = path.spline_through([_q(p) for p in ccw[-2::-1]], start_tangent=(-t1[0], -t1[1]),
                                   end_tangent=(-t0[0], -t0[1]), key=f"flank_{k}_ccw")
        if radial:
            path = path.line_to(_q(_polar(rt, b1)), key=f"radial_{k}_ccw")
        if rho > 0:
            path = path.arc_to(_q(_polar(rf, b1 + gamma)), center=_q(_polar(rc, b1 + gamma)), ccw=False,
                               key=f"fillet_{k}_ccw")
    return path.close()


# --- the ring ----------------------------------------------------------------------------------------------------


def _normal_into_space(p: tuple[float, float], t: float, side: int) -> tuple[float, float]:
    """The unit normal at flank point p (roll angle t) pointing into the lobe: -(side e_theta + t e_r)/sqrt(1+t^2)."""
    a = math.atan2(p[1], p[0])
    er, et = (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))
    k = math.hypot(1.0, t)
    return (-(side * et[0] + t * er[0]) / k, -(side * et[1] + t * er[1]) / k)


def _fillet_centre(rb: float, t: float, centre: float, base_half: float, side: int, rho: float):
    p = involute(rb, t, centre, base_half, side)
    n = _normal_into_space(p, t, side)
    return p, (p[0] + rho * n[0], p[1] + rho * n[1])


def _ring_tangent(rb: float, rs: float, ro: float, base_half: float, rho: float) -> float | None:
    """The roll angle on space 0's clockwise flank where a fillet of radius rho, inside the space, touches it while
    touching the root circle ro from inside (its centre at ro - rho): by bisection; None when none does."""
    lo, hi = _roll(rb, rs), _roll(rb, ro)

    def reach(t: float) -> float:
        return math.hypot(*_fillet_centre(rb, t, 0.0, base_half, -1, rho)[1]) - (ro - rho)

    if reach(lo) >= 0 or reach(hi) <= 0:
        return None
    for _ in range(_BISECT):
        mid = (lo + hi) / 2
        if reach(mid) < 0:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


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

    def eta(r: float) -> float:
        return base_half - (_roll(rb, r) - math.atan(_roll(rb, r)))

    def fits(rho: float) -> bool:  # the fillet's centre on its side of the space's centre line
        if rho == 0:
            return True
        t = _ring_tangent(rb, rs, ro, base_half, rho)
        if t is None:
            return False
        c = _fillet_centre(rb, t, 0.0, base_half, -1, rho)[1]
        return math.atan2(c[1], c[0]) < 0

    rho = _root_fillet(spec, _bisect_max(fits, ro - rs), source)
    t_top = _ring_tangent(rb, rs, ro, base_half, rho) if rho > 0 else _roll(rb, ro)
    if t_top is None:  # cannot happen: the fillet fits
        raise AicadError(f"ring_sketch: no fillet of {rho:.4f}mm touches {spec.label}'s flank (an aicad bug)",
                         code="error")
    r_top = rb * math.hypot(1.0, t_top)
    pitch = 2 * math.pi / z

    path = Sketch.path(start=_q(_polar(ri, -pitch + eta(rs))))
    for k in range(z):
        phi = k * pitch
        path = path.arc_to(_q(_polar(ri, phi - eta(rs))), center=_ORIGIN, key=f"tip_{k}")
        cw, t0, t1 = _flank(rb, rs, r_top, phi, base_half, -1, f"flank_{k}_cw", t1=t_top)
        if radial:
            path = path.line_to(_q(cw[0]), key=f"radial_{k}_cw")
        path = path.spline_through([_q(p) for p in cw[1:]], start_tangent=t0, end_tangent=t1, key=f"flank_{k}_cw")
        ccw, u0, u1 = _flank(rb, rs, r_top, phi, base_half, +1, f"flank_{k}_ccw", t1=t_top)
        if rho > 0:
            c_cw = _fillet_centre(rb, t_top, phi, base_half, -1, rho)[1]
            c_ccw = _fillet_centre(rb, t_top, phi, base_half, +1, rho)[1]
            scale = ro / math.hypot(*c_cw)
            path = path.arc_to(_q((c_cw[0] * scale, c_cw[1] * scale)), center=_q(c_cw), key=f"fillet_{k}_cw")
            path = path.arc_to(_q((c_ccw[0] * scale, c_ccw[1] * scale)), center=_ORIGIN, key=f"root_{k}")
            path = path.arc_to(_q(ccw[-1]), center=_q(c_ccw), key=f"fillet_{k}_ccw")
        else:
            path = path.arc_to(_q(ccw[-1]), center=_ORIGIN, key=f"root_{k}")
        path = path.spline_through([_q(p) for p in ccw[-2::-1]], start_tangent=(-u1[0], -u1[1]),
                                   end_tangent=(-u0[0], -u0[1]), key=f"flank_{k}_ccw")
        if radial:
            path = path.line_to(_q(_polar(ri, phi + eta(rs))), key=f"radial_{k}_ccw")
    return path.close()
