"""A linkage's statics (the folding chair): `stands(linkage, loads=, feet=, stops=)` holds one pose of a
`mech.Linkage` under its loads and says whether it stands: every link a rigid body in the plane, its pins passing
forces between links, its stops (one link bearing on another, which only pushes) and the floor under its feet (which
only pushes up, and grips as far as its friction) holding it. Each link's tubes are then read as beams between the
forces on them, and each pin in shear and in bearing on the tubes it passes through. Pure Python.

    yield from mech.stands(lk, loads=[mech.Push(self.seat, (280, 432), (0 * N, -1300 * N))],
                           feet=[(self.front, (430, 0)), (self.rear, (-40, 0))],
                           stops=[mech.Stop(self.seat, (95, 418), self.front, (0, 1))], name="seat load")

**The solve.** Three equations a link (its forces and its moment in the plane), against two unknowns a pin (the
force it passes), one a stop (how hard it bears, along its `normal`) and two a foot (the floor's push, square to the
floor, and its grip along it). A chair standing on four feet is one unknown over (how the grip is shared between its
feet is not set by statics): the solve takes the least grip that holds it, each foot's grip in proportion to its
push where the feet may share it (both feet then slip together: the least grip ratio that holds it). Loads it cannot hold (no stop or foot against the way they move it) fail "not held", naming the drive's way.

**What it checks.** `stops`: each stop pushes (a stop that would have to pull says the loads fold it the other way);
`feet`: each foot stays on the floor (one the floor would have to hold down tips); `grip`: no foot needs more grip
than `friction` times its push (`friction=None`: the feet blocked against floor stops, as EN 1728's rig blocks a
chair's for its back test: the grip each needs is reported, not checked); `members`: each link's in-plane tubes (`weld.tube`s in its own x and y: one a side,
the sides sharing its forces) as beams, the largest bending and axial stress against the metal's yield over
`safety`; `pins`: each pin (`Pin(d=)`) in shear across the gap between its links (`f_ub`: an 8.8 bolt's 800MPa,
0.6 f_ub / 1.25, EN 1993-1-8 Table 3.4) and bearing on each tube wall it passes (1.5 f_y, its Table 3.10).

**Reading it.** Every force is in the plane and shared between `sides` (2: a chair's left and right) as the loads
are; a load off the middle, the cross rails' bending and the sling's pull between its rails are not modelled, nor a
tube's local crushing at a pin, buckling, or fatigue."""
import math

from aicad.checks import short_name
from aicad.core.part import Part
from aicad.core.units import Quantity, require, value_text
from aicad.errors import caller_source
from aicad.kits.mech.linkage import Linkage, LinkageError, _point, _rot
from aicad.kits.mech.spec import check_of

SAFETY = 1.1  # a member's stress against yield over this
FRICTION = 0.3  # a foot's grip on the floor: rubber on a smooth floor, typical
F_UB = 800.0  # MPa: an 8.8 bolt's ultimate strength (EN ISO 898-1)
GAMMA_M2 = 1.25  # EN 1993-1-8 Table 2.1: bolts in shear and bearing
SECTIONS = 120  # points a member's line is read at, at least
REWEIGH = 3  # passes sharing the grip between the feet by their pushes


def _bad(message: str, source) -> LinkageError:
    return LinkageError(message, source=source)


def _force(value, what: str, source) -> float:
    if isinstance(value, Quantity):
        return require(value, "force", what, source).value
    if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value):
        return float(value)
    raise _bad(f"{what} is a force (N, or N as a number), got {value_text(value)}", source)


class Push:
    """`Push(link, at, force, *, name=None)`: a load on `link` at its point `at` (u, v in its own frame), `force`
    (Fu, Fv) along the plane's own axes (not the link's: gravity stays down as the link turns)."""

    def __init__(self, link, at, force, *, name: str | None = None):
        source = caller_source()
        if not isinstance(link, Part):
            raise _bad(f"Push takes a link (self.seat), got {value_text(link)}", source)
        self.link, self.at = link, _point(at, "Push at", source)
        if not isinstance(force, (tuple, list)) or len(force) != 2:
            raise _bad(f"Push force is (Fu, Fv) along the plane's axes, got {value_text(force)}", source)
        self.force = (_force(force[0], "Push force", source), _force(force[1], "Push force", source))
        self.name = name or f"{short_name(link)} load"


class Stop:
    """`Stop(a, at, b, normal, *, name=None)`: link `a` bears on link `b` at `a`'s point `at` (u, v in its own frame),
    pushing `b` along `normal` (a direction in `a`'s own frame); it only pushes."""

    def __init__(self, a, at, b, normal, *, name: str | None = None):
        source = caller_source()
        for what, link in (("a", a), ("b", b)):
            if not isinstance(link, Part):
                raise _bad(f"Stop {what} is a link, got {value_text(link)}", source)
        self.a, self.b, self.at = a, b, _point(at, "Stop at", source)
        if not isinstance(normal, (tuple, list)) or len(normal) != 2 or not math.hypot(*normal) > 0:
            raise _bad(f"Stop normal is a direction (du, dv) in a's own frame, got {value_text(normal)}", source)
        n = math.hypot(*normal)
        self.normal = (normal[0] / n, normal[1] / n)
        self.name = name or f"{short_name(a)} on {short_name(b)}"


class Member:
    """One beam of a link's: its line (u, v points in the link's own frame), its tube's `od` and `wall` (mm: a butted
    tube's thinnest, its middle's) and how many `sides` share it. `stands` reads them from the link's `weld.tube`s
    that lie in its own x and y."""

    def __init__(self, link, points, od: float, wall: float, sides: int, name: str):
        self.link, self.points, self.od, self.wall, self.sides, self.name = link, points, od, wall, sides, name

    @property
    def area(self) -> float:
        return math.pi * (self.od ** 2 - (self.od - 2 * self.wall) ** 2) / 4

    @property
    def modulus(self) -> float:
        d = self.od - 2 * self.wall
        return math.pi * (self.od ** 4 - d ** 4) / (32 * self.od)


def members_of(link) -> list:
    """`Member`s of `link` (a sub-assembly of `weld.tube`s, or one): its tubes whose legs lie in its own x and y,
    alike ones (their legs the same in x and y: a left and a right) as one with `sides` = how many."""
    from aicad.kits.weld import Tube, butt_stations

    def thinnest(t) -> float:
        # a butted tube's thinnest wall (its middle's) for the whole member, conservative: the section's area and
        # modulus where it is least, which is where its stress is read against the yield, and the pin's bearing too
        return min(w for _, w in butt_stations(t)) if getattr(t, "butt", ()) else t.wall.value

    tubes = [link] if isinstance(link, Tube) else [c for c in getattr(link, "children", {}).values()
                                                   if isinstance(c, Tube)]
    groups: dict = {}
    for t in tubes:
        legs = getattr(t, "_weld_legs", None)
        if not legs:
            continue
        if any(abs(a[2] - b[2]) > 1e-6 * max(1.0, math.dist(a, b)) for a, b in legs):
            continue  # it crosses the plane (a cross rail): not one of the link's beams in the plane
        pts = [legs[0][0][:2]] + [b[:2] for _, b in legs]
        key = tuple((round(p[0], 3), round(p[1], 3)) for p in pts) + (round(t.od.value, 4), round(thinnest(t), 4))
        groups.setdefault(key, []).append((t, pts))
    out = []
    for key, items in groups.items():
        t, pts = items[0]
        out.append(Member(link, [tuple(p) for p in pts], t.od.value, thinnest(t), len(items),
                          f"{short_name(t)}" + (f" (x{len(items)})" if len(items) > 1 else "")))
    return out


def _gauss_jordan(rows: list, rhs: list) -> tuple:
    """`(x0, null)`: a solution of rows·x = rhs (its free unknowns 0; the rows it cannot meet left unmet, so the
    caller's residual reads them) and a basis of the unknowns' moves that change no row, by Gauss-Jordan elimination
    with partial pivoting."""
    m, n = len(rows), len(rows[0]) if rows else 0
    a = [list(row) + [r] for row, r in zip(rows, rhs)]
    tol = 1e-12 * max([1.0] + [abs(v) for row in rows for v in row])
    pivots, r = [], 0
    for c in range(n):
        if r == m:
            break
        p = max(range(r, m), key=lambda i: abs(a[i][c]))
        if abs(a[p][c]) <= tol:
            continue
        a[r], a[p] = a[p], a[r]
        f = a[r][c]
        a[r] = [v / f for v in a[r]]
        for i in range(m):
            if i != r and a[i][c]:
                g = a[i][c]
                a[i] = [v - g * w for v, w in zip(a[i], a[r])]
        pivots.append(c)
        r += 1
    x0 = [0.0] * n
    for i, c in enumerate(pivots):
        x0[c] = a[i][n]
    null = []
    for f in (c for c in range(n) if c not in pivots):
        v = [0.0] * n
        v[f] = 1.0
        for i, c in enumerate(pivots):
            v[c] = -a[i][f]
        null.append(v)
    return x0, null


def _least(x0: list, null: list, weights: list) -> list:
    """`x0` moved along `null` to the least sum(w_i x_i^2) (a tiny ridge on the moves, so ones no weight sees stay
    0)."""
    k = len(null)
    if not k:
        return list(x0)
    ata = [[sum(w * u[i] * v[i] for i, w in enumerate(weights)) for v in null] for u in null]
    atb = [-sum(w * u[i] * x0[i] for i, w in enumerate(weights)) for u in null]
    ridge = 1e-12 * max([1e-300] + [ata[i][i] for i in range(k)])
    m = [row[:] + [atb[i]] for i, row in enumerate(ata)]
    for i in range(k):
        m[i][i] += ridge
    for c in range(k):
        p = max(range(c, k), key=lambda r: abs(m[r][c]))
        m[c], m[p] = m[p], m[c]
        for r in range(c + 1, k):
            f = m[r][c] / m[c][c]
            for j in range(c, k + 1):
                m[r][j] -= f * m[c][j]
    z = [0.0] * k
    for c in range(k - 1, -1, -1):
        z[c] = (m[c][k] - sum(m[c][j] * z[j] for j in range(c + 1, k))) / m[c][c]
    return [x + sum(zj * v[i] for zj, v in zip(z, null)) for i, x in enumerate(x0)]


class _Pose:
    """One pose's statics: each unknown's column, each link's three rows."""

    def __init__(self, lk: Linkage, angle: float, loads, feet, stops, up, source):
        self.lk, self.angle, self.loads, self.feet, self.stops, self.up = lk, angle, loads, feet, stops, up
        self.poses = lk.solve(angle)
        self.links = list(lk.links)
        self.cols: list = []  # (kind, item, component)
        for pin in lk.pins:
            self.cols += [("pin", pin, 0), ("pin", pin, 1)]
        for stop in stops:
            self.cols.append(("stop", stop, 0))
        for foot in feet:
            self.cols += [("foot", foot, "n"), ("foot", foot, "t")]
        self.source = source

    def world(self, link, p) -> tuple:
        x, y, f = self.poses[id(link)]
        q = _rot(f, p)
        return (x + q[0], y + q[1])

    def turned(self, link, d) -> tuple:
        return _rot(self.poses[id(link)][2], d)

    def system(self):
        """Rows (three a link: Fu, Fv, moment about the plane's origin) and their right-hand sides (minus the
        loads)."""
        index = {id(k): i for i, k in enumerate(self.links)}
        rows = [[0.0] * len(self.cols) for _ in range(3 * len(self.links))]
        rhs = [0.0] * len(rows)

        def add(link, j, point, f):
            r = 3 * index[id(link)]
            rows[r][j] += f[0]
            rows[r + 1][j] += f[1]
            rows[r + 2][j] += point[0] * f[1] - point[1] * f[0]

        tangent = (self.up[1], -self.up[0])
        for j, (kind, item, c) in enumerate(self.cols):
            if kind == "pin":  # the force on b; a feels it back
                p = self.world(item.a, item.pa)
                unit = (1.0, 0.0) if c == 0 else (0.0, 1.0)
                add(item.b, j, p, unit)
                add(item.a, j, p, (-unit[0], -unit[1]))
            elif kind == "stop":
                p = self.world(item.a, item.at)
                n = self.turned(item.a, item.normal)
                add(item.b, j, p, n)
                add(item.a, j, p, (-n[0], -n[1]))
            else:
                link, at = item
                p = self.world(link, at)
                add(link, j, p, self.up if c == "n" else tangent)
        for load in self.loads:
            p = self.world(load.link, load.at)
            r = 3 * index[id(load.link)]
            rhs[r] -= load.force[0]
            rhs[r + 1] -= load.force[1]
            rhs[r + 2] -= p[0] * load.force[1] - p[1] * load.force[0]
        return rows, rhs

    def solve(self):
        """`(x, miss)`: the least grip that holds it, each foot's grip weighed by its push (so where the feet may
        share it, each takes it in proportion to how hard it presses: the least grip ratio, `REWEIGH` passes, since a
        foot's push can move with the share)."""
        rows, rhs = self.system()
        x0, null = _gauss_jordan(rows, rhs)
        grip = [kind == "foot" and c == "t" for kind, _, c in self.cols]
        x = _least(x0, null, [1.0 if g else 0.0 for g in grip])
        for _ in range(REWEIGH):
            push = {id(item): v for (kind, item, c), v in zip(self.cols, x) if kind == "foot" and c == "n"}
            scale = max([1.0] + [abs(v) for v in push.values()])
            # sum(f^2 / n) is least where every f / n is the same: each foot's grip in proportion to its push
            x = _least(x0, null, [1.0 / max(push[id(item)], 1e-3 * scale) if g else 0.0
                                  for g, (_, item, _c) in zip(grip, self.cols)])
        miss = max(abs(sum(a * b for a, b in zip(row, x)) - r) for row, r in zip(rows, rhs))
        return x, miss


def _up(lk: Linkage, source) -> tuple:
    """The floor's up in the plane: the assembly's +z on the plane's (u, v)."""
    up = (lk.u[2], lk.v[2])
    n = math.hypot(*up)
    if n < 1e-6:
        raise _bad(f"stands: linkage {lk.name}'s plane is level (its normal is up): a floor under it pushes square "
                   f"to the plane, which a planar statics does not take", source)
    return (up[0] / n, up[1] / n)


def _polyline_forces(member: Member, forces: list):
    """The largest |M|/Z + |N|/A along a member and where (arc length mm, its point), `forces` `(point, (Fu, Fv))`
    in the link's own frame, each acting at its point and placed along the line at its nearest point."""
    pts = member.points
    segs = [(a, b, math.dist(a, b)) for a, b in zip(pts, pts[1:]) if math.dist(a, b) > 1e-9]
    total = sum(s[2] for s in segs)

    def project(p):
        best, at, acc = None, 0.0, 0.0
        for a, b, length in segs:
            t = max(0.0, min(1.0, ((p[0] - a[0]) * (b[0] - a[0]) + (p[1] - a[1]) * (b[1] - a[1])) / length ** 2))
            q = (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))
            d = math.dist(p, q)
            if best is None or d < best:
                best, at = d, acc + t * length
            acc += length
        return at

    placed = sorted(((project(p), p, f) for p, f in forces), key=lambda x: x[0])
    marks = sorted({s for s, _, _ in placed} | {total * k / SECTIONS for k in range(SECTIONS + 1)})
    worst = (0.0, 0.0, pts[0], 0.0, 0.0)
    acc, seg = 0.0, 0
    for s in marks:
        while seg < len(segs) - 1 and s > acc + segs[seg][2]:
            acc += segs[seg][2]
            seg += 1
        a, b, length = segs[seg]
        t = min(1.0, max(0.0, (s - acc) / length))
        q = (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))
        tan = ((b[0] - a[0]) / length, (b[1] - a[1]) / length)
        m = n = 0.0
        for at, p, f in placed:
            if at < s - 1e-9:
                m += (p[0] - q[0]) * f[1] - (p[1] - q[1]) * f[0]
                n += f[0] * tan[0] + f[1] * tan[1]
        stress = abs(m) / (member.sides * member.modulus) + abs(n) / (member.sides * member.area)
        if stress > worst[0]:
            worst = (stress, s, q, m, n)
    return worst


def _kn(newtons: float) -> str:
    return f"{newtons / 1000:.3g}kN" if abs(newtons) >= 1000 else f"{newtons:.3g}N"


def stands(linkage, *, loads, feet, stops=(), at=None, friction: float | None = FRICTION, material: str = "steel",
           safety: float = SAFETY, sides: int = 2, name: str | None = None) -> list:
    """The module docstring's checks of `linkage` at drive `at` (default: where it is built) under `loads` (`Push`es),
    on `feet` (`(link, (u, v))`: where it stands on the floor) and `stops` (`Stop`s). `material` the tubes' metal
    (`aicad.structure.data`), `sides` how many share each force (2: a chair's left and right)."""
    from aicad.structure.data import material as metal_of

    source = caller_source()
    if friction is not None and (isinstance(friction, bool) or not isinstance(friction, (int, float))
                                 or not math.isfinite(friction) or friction < 0):
        raise _bad(f"stands friction is the floor's grip on a foot, a number 0 or more (0.3), or None for feet blocked "
                   f"against floor stops, got {value_text(friction)}", source)
    if not isinstance(linkage, Linkage):
        raise _bad(f"stands takes a mech.Linkage, got {value_text(linkage)}", source)
    loads = list(loads) if isinstance(loads, (list, tuple)) else [loads]
    if not loads or not all(isinstance(x, Push) for x in loads):
        raise _bad("stands loads is a list of mech.Push(link, at, force)", source)
    stops = list(stops)
    if not all(isinstance(x, Stop) for x in stops):
        raise _bad("stands stops is a list of mech.Stop(a, at, b, normal)", source)
    feet = [(link, _point(p, "stands foot", source)) for link, p in feet]
    for link in [x.link for x in loads] + [s.a for s in stops] + [s.b for s in stops] + [f[0] for f in feet]:
        if linkage.link_of(link) is not link:
            raise _bad(f"stands: {short_name(link)} is no link of {linkage.name}", source)
    metal = metal_of(material)
    if metal is None or not hasattr(metal, "yield_"):
        raise _bad(f"stands material {material!r} has no metal's yield in aicad.structure.data", source)
    yield_ = float(metal.yield_.value)  # MPa
    angle = linkage.at if at is None else require(at, "angle", "stands at", source).value
    label = name or f"stands({linkage.name} at {angle:g}deg)"
    up = _up(linkage, source)
    pose = _Pose(linkage, angle, loads, feet, stops, up, source)
    x, miss = pose.solve()
    scale = max(1.0, max(math.hypot(*load.force) for load in loads))
    if x is None or miss > 1e-6 * scale:
        return [check_of(f"{label}: held", False, None, None,
                         fix=f"the loads move it ({linkage.name} turns): no stop or foot holds that way; add a stop "
                             f"(mech.Stop) where its links meet at this pose",
                         note=None)]
    out = [check_of(f"{label}: held", True, note=f"held at {linkage.name} {angle:g}deg under "
                                                 f"{_kn(sum(math.hypot(*l.force) for l in loads))}")]
    got = {}
    for (kind, item, c), v in zip(pose.cols, x):
        got.setdefault((kind, id(item)), {})[c] = v
    # stops
    for stop in stops:
        lam = got[("stop", id(stop))][0]
        out.append(check_of(f"{label}: stop {stop.name}", lam >= -1e-6 * scale, _kn(lam), ">= 0 (it only pushes)",
                            fix=f"the stop would have to pull {_kn(-lam)}: the loads turn {linkage.name} away from it; "
                                f"stop it the other way, or move the pins so the loads close it",
                            note=f"bears {_kn(lam)}"))
    # feet
    worst_n, worst_foot, grips = math.inf, None, []
    for foot in feet:
        f = got[("foot", id(foot))]
        if f["n"] < worst_n:
            worst_n, worst_foot = f["n"], foot
        grips.append((abs(f["t"]) / f["n"] if f["n"] > 1e-9 else (0.0 if abs(f["t"]) < 1e-9 else math.inf), foot, f))
    where = lambda foot: f"{short_name(foot[0])} at ({foot[1][0]:g}, {foot[1][1]:g})"
    out.append(check_of(f"{label}: on its feet", worst_n >= -1e-6 * scale, _kn(worst_n), ">= 0 on every foot",
                        fix=f"the foot of {where(worst_foot)} lifts ({_kn(worst_n)}): it tips; widen its feet past "
                            f"the load, or move the load in",
                        note=f"the lightest foot, {where(worst_foot)}, takes {_kn(worst_n)}"))
    need, foot, f = max(grips, key=lambda g: g[0])
    if friction is None:  # the feet blocked against floor stops (a test rig's): they take the push along the floor
        out.append(check_of(f"{label}: grip", True, note=f"the feet blocked (friction=None): the most a foot is "
                                                         f"pushed along the floor, {where(foot)}: {_kn(abs(f['t']))}, "
                                                         f"{need:.3g} of its push"))
    else:
        out.append(check_of(f"{label}: grip", need <= friction + 1e-9, f"{need:.3g}", f"<= {friction:g} (friction)",
                            fix=f"the foot of {where(foot)} needs a grip of {need:.3g} times its push "
                                f"({_kn(f['t'])} along the floor on {_kn(f['n'])}): it slides; tie the feet, or lower "
                                f"the load's push along the floor",
                            note=f"the most grip a foot needs, {where(foot)}: {need:.3g} of its push (friction "
                                 f"{friction:g})"))
    # members: each link's forces in its own frame
    forces: dict = {id(k): [] for k in linkage.links}
    for (kind, item, c), v in zip(pose.cols, x):
        if kind == "pin":
            f = (v, 0.0) if c == 0 else (0.0, v)
            forces[id(item.b)].append((item.pb, f, "pin"))
            forces[id(item.a)].append((item.pa, (-f[0], -f[1]), "pin"))
        elif kind == "stop":
            n = pose.turned(item.a, item.normal)
            forces[id(item.a)].append((item.at, (-n[0] * v, -n[1] * v), "stop"))
            pb = _inverse(pose, item.b, pose.world(item.a, item.at))
            forces[id(item.b)].append((pb, (n[0] * v, n[1] * v), "stop"))
        else:
            link, p = item
            d = up if c == "n" else (up[1], -up[0])
            forces[id(link)].append((p, (d[0] * v, d[1] * v), "foot"))
    for load in loads:
        forces[id(load.link)].append((load.at, load.force, "load"))
    worst = None
    unread = []
    for link in linkage.links:
        members = members_of(link)
        if not members:
            unread.append(short_name(link))
            continue
        f = pose.poses[id(link)][2]
        local = [(p, _rot(-f, F)) for p, F, _ in forces[id(link)]]
        for m in members:
            stress, s, q, mm_, nn = _polyline_forces(m, local)
            ratio = stress / (yield_ / safety)
            if worst is None or ratio > worst[0]:
                worst = (ratio, stress, m, s, q, mm_, nn)
    if worst is not None:
        ratio, stress, m, s, q, mm_, nn = worst
        allow = yield_ / safety
        text = (f"{m.name} of {short_name(m.link)}, {s:.0f}mm along it at ({q[0]:.0f}, {q[1]:.0f}): "
                f"{stress:.3g}MPa ({abs(mm_) / 1000 / m.sides:.3g}N·m and {_kn(abs(nn) / m.sides)} a side, a "
                f"{m.od:g} x {m.wall:g}mm tube) against {allow:.3g}MPa (yield {yield_:g}MPa / {safety:g})")
        if unread:
            text += f"; not read as beams: {', '.join(unread)} (no tube in its own x and y)"
        out.append(check_of(f"{label}: members", ratio <= 1.0, f"{stress:.3g}MPa", f"<= {allow:.3g}MPa",
                            fix=f"{text}: a larger or thicker tube, or a brace", note=f"most stressed: {text}"))
    # pins
    worst_pin = None
    for pin in linkage.pins:
        if pin.d is None:
            continue
        g = got[("pin", id(pin))]
        r = math.hypot(g[0], g[1]) / sides
        shear = r / (math.pi * pin.d ** 2 / 4)
        allow_shear = 0.6 * F_UB / GAMMA_M2
        walls = [m.wall for link in (pin.a, pin.b) for m in members_of(link)
                 if _near(m, pin.pa if link is pin.a else pin.pb, m.od)]
        wall = min(walls) if walls else None
        bearing = None if wall is None else r / (2 * wall * pin.d)
        ratio = max(shear / allow_shear, 0.0 if bearing is None else bearing / (1.5 * yield_))
        if worst_pin is None or ratio > worst_pin[0]:
            worst_pin = (ratio, pin, r, shear, bearing, wall)
    if worst_pin is not None:
        ratio, pin, r, shear, bearing, wall = worst_pin
        text = (f"pin {pin.name} ({short_name(pin.a)} on {short_name(pin.b)}), {_kn(r)} a side on a Ø{pin.d:g}mm "
                f"pin: shear {shear:.3g}MPa against {0.6 * F_UB / GAMMA_M2:.3g}MPa")
        if bearing is not None:
            text += f", bearing {bearing:.3g}MPa on a {wall:g}mm wall against {1.5 * yield_:.3g}MPa"
        out.append(check_of(f"{label}: pins", ratio <= 1.0, f"{ratio:.3g}", "<= 1",
                            fix=f"{text}: a larger pin, or a sleeve in the tube", note=f"most loaded: {text}"))
    return out


def _near(member: Member, p, od: float) -> bool:
    """Whether point `p` lies on `member`'s tube (within its radius and a little)."""
    best = math.inf
    for a, b in zip(member.points, member.points[1:]):
        length = math.dist(a, b)
        if length < 1e-9:
            continue
        t = max(0.0, min(1.0, ((p[0] - a[0]) * (b[0] - a[0]) + (p[1] - a[1]) * (b[1] - a[1])) / length ** 2))
        best = min(best, math.dist(p, (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))))
    return best <= od / 2 + 1.0


def _inverse(pose: _Pose, link, p) -> tuple:
    """The plane point `p` in `link`'s own frame at the pose."""
    x, y, f = pose.poses[id(link)]
    return _rot(-f, (p[0] - x, p[1] - y))


__all__ = ["Member", "Push", "Stop", "members_of", "stands"]
