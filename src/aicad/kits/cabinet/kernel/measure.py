"""The cabinet kit's checks, measured (`aicad.kits.cabinet.sealed_ok`, `entries_ok`, `vents_ok`): on the placed
shell, in the world, each fault said in the shell's own axes (mm).

- A gasket's gap: lines along the way it is pressed (the door's inside face's normal), from points round its
  centreline on its base, meet the face it bears on (the door frame, the pane); the distance is the gap the model
  leaves it, and 1 - gap / free height its compression. The door is read shut whatever its pose: its points turned
  back about its hinge axis by the shell's `door_angle`.
- A cable's crossing: its path as solved (`aicad.kits.wiring.kernel.solve.solve_cable`), sampled, in the shell's axes;
  where it passes from inside the shell's outside box to outside it, the point on the box's face and the panel;
  the entry whose bore or slot holds that point is the one it passes.
- A seam: the body's corners as the spec closes them; each housing's frame over its cut-out by at least its gasket
  (the row's `seal`), touching the panel; the door frame touching the walls along its flanges."""
import itertools
import math

from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.gp import gp_Ax1, gp_Dir, gp_Lin, gp_Pnt, gp_Trsf, gp_Vec
from OCP.IntCurvesFace import IntCurvesFace_ShapeIntersector

from aicad.kits.wiring.kernel.solve import solve_cable
from aicad.checks import FAIL, PASS, CheckResult
from aicad.kernel.evaluate import Built
from aicad.kernel.measure.base import check_result, unit_of
from aicad.kits.cabinet.rows import (
    GlandRow,
    clamps,
    compression,
    outlets_enough,
    within,
)
from aicad.kits.cabinet.spec import EntrySpec, VentSpec
from aicad.traits import has

SIDE = 6  # points along each side of a gasket's loop
TOUCH = 0.05  # mm: a housing or a frame this near the body bears on it
REACH = 3.0  # a gasket's free heights: how far its line looks for the face it bears on
PANEL_TOL = 0.5  # mm: a crossing this near an entry's bore or slot passes it


def _shell(node: Built, decl) -> Built:
    return unit_of(node, decl.shell, decl)


def _pt(p) -> str:
    return "(" + ", ".join(f"{round(c, 1) + 0.0:g}" for c in p) + ")mm"


def _local(shell: Built):
    """world -> the shell's axes, as a function of a point (the placement's inverse)."""
    if shell.placement is None:
        return lambda p: tuple(p)
    inv = shell.placement.Inverted()

    def f(p):
        q = gp_Pnt(*p).Transformed(inv)
        return (q.X(), q.Y(), q.Z())
    return f


class _Rays:
    """A shape's line intersector, loaded once: the nearest hit along a ray."""

    def __init__(self, shape):
        self.rays = IntCurvesFace_ShapeIntersector()
        self.rays.Load(shape, 1e-6)

    def first(self, point, direction, reach: float) -> float | None:
        self.rays.Perform(gp_Lin(gp_Pnt(*point), gp_Dir(*direction)), 0.0, reach)
        if not self.rays.IsDone() or self.rays.NbPnt() == 0:
            return None
        return min(self.rays.WParameter(k) for k in range(1, self.rays.NbPnt() + 1))


def _loop(g) -> list:
    """Points round a `Gasket`'s centreline on its base, in its own axes."""
    x0, x1, z0, z1, y = (v.value for v in (g.x0, g.x1, g.z0, g.z1, g.plane))
    out = []
    for i in range(SIDE):
        f = (i + 0.5) / SIDE
        out += [(x0 + f * (x1 - x0), y, z0), (x0 + f * (x1 - x0), y, z1), (x0, y, z0 + f * (z1 - z0)),
                (x1, y, z0 + f * (z1 - z0))]
    return out


def _moved(trsf, point, direction):
    p = gp_Pnt(*point).Transformed(trsf)
    d = gp_Vec(*direction).Transformed(trsf)
    return (p.X(), p.Y(), p.Z()), (d.X(), d.Y(), d.Z())


def _gap(gasket: Built, onto: Built, trsf, local) -> tuple:
    """`(rows, missed)`: each loop point's (gap mm, point in the shell's axes) where its line meets `onto`, and the
    points (shell axes) whose line meets nothing within `REACH` free heights."""
    g = gasket.part
    rays = _Rays(onto.body.shape)
    rows, missed = [], []
    for p in _loop(g):
        wp, wd = _moved(trsf, p, (0.0, 1.0, 0.0))
        h = rays.first(wp, wd, REACH * g.row.free)
        if h is None:
            missed.append(local(wp))
        else:
            rows.append((h, local(wp)))
    return rows, missed


def _seal(label: str, row, rows: list, missed: list, chip: str) -> tuple[list, str]:
    """A gasket's faults and its line: its compression's least and most against its range."""
    lo, hi = row.compression
    if not rows:
        return [f"{label}: its gasket bears on nothing (no face within {REACH * row.free:g}mm of it): {chip}"], ""
    faults = []
    if missed:
        faults.append(f"{label}: its gasket bears on nothing at {_pt(missed[0])} ({len(missed)} of "
                      f"{len(rows) + len(missed)} points round it): {chip}")
    tight, loose = min(rows), max(rows)
    c_lo, c_hi = compression(row.free, loose[0]), compression(row.free, tight[0])
    if loose[0] > row.free + 1e-9:
        faults.append(f"{label}: a {loose[0] - row.free:.2f}mm gap over its gasket at {_pt(loose[1])} (the face "
                      f"{loose[0]:.2f}mm off, the gasket {row.free:g}mm free): {chip}")
    elif not within(c_lo, (lo, 2.0)):
        faults.append(f"{label}: its gasket is compressed only {c_lo:.1%} at {_pt(loose[1])}, under {lo:.0%}: it "
                      f"does not seal; the face closer ({row.free * (1 - lo):.2f}mm or less)")
    if not within(c_hi, (-1.0, hi)):
        faults.append(f"{label}: its gasket is compressed {c_hi:.1%} at {_pt(tight[1])}, over {hi:.0%}: it takes a "
                      f"set and stops sealing; the face further ({row.free * (1 - hi):.2f}mm or more)")
    line = (f"{label} on its gasket, compressed {c_lo:.1%} to {c_hi:.1%} ({loose[0]:.2f} to {tight[0]:.2f}mm of its "
            f"{row.free:g}mm; works {lo:.0%} to {hi:.0%}, {row.source.kind})")
    return faults, line


def _shut(door: Built, angle: float, hand: int):
    """The door's own axes to the world, shut: its placement with its turn by `door_angle` taken back."""
    back = gp_Trsf()
    back.SetRotation(gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1)), math.radians(hand * angle))
    return back if door.placement is None else door.placement.Multiplied(back)


def _own(door: Built):
    return door.placement if door.placement is not None else gp_Trsf()


def _distance(a, b) -> float:
    d = BRepExtrema_DistShapeShape(a, b)
    return d.Value() if d.IsDone() else math.inf


# --- crossings ---------------------------------------------------------------------------------------------------


def _cables(node: Built):
    def walk(b: Built):
        if has(b.part, "cable"):
            yield b.part
        for c in b.children.values():
            yield from walk(c)
    seen = set()
    for c in walk(node):
        if id(c) not in seen:
            seen.add(id(c))
            yield c


def _samples(piece) -> list:
    if hasattr(piece, "mid"):  # an arc
        c, r, a = piece.centre, piece.radius, piece.angle
        u = [s - cc for s, cc in zip(piece.start, c)]
        t = list(piece.tangent)
        n = max(2, math.ceil(abs(a) / math.radians(10)))
        return [tuple(cc + r * (math.cos(a * k / n) * uu / r + math.sin(a * k / n) * tt)
                      for cc, uu, tt in zip(c, u, t)) for k in range(n + 1)]
    return [tuple(piece.start), tuple(piece.end)]


def _path(node: Built, cable) -> list:
    solved = solve_cable(node, cable)
    pts = []
    for _, piece in solved.pieces():
        for p in _samples(piece):
            if not pts or math.dist(pts[-1], p) > 1e-9:
                pts.append(p)
    return pts


def _inside(p, size) -> bool:
    W, D, H = size
    return -W / 2 < p[0] < W / 2 and -D / 2 < p[1] < D / 2 and 0 < p[2] < H


def _cross(a, b, size) -> tuple:
    """Where the segment from `a` (inside the box) to `b` (outside) leaves it: (point, panel)."""
    W, D, H = size
    planes = (("left", 0, -W / 2), ("right", 0, W / 2), ("front", 1, -D / 2), ("back", 1, D / 2),
              ("bottom", 2, 0.0), ("top", 2, H))
    best = None
    for panel, axis, value in planes:
        da, db = a[axis] - value, b[axis] - value
        if da * db > 0 or da == db:
            continue
        t = da / (da - db)
        if best is None or t < best[0]:
            best = (t, panel)
    t, panel = best
    return tuple(x + t * (y - x) for x, y in zip(a, b)), panel


def crossings(node: Built, shell: Built) -> list:
    """Each `(cable, point, panel)` where a cable below `node` crosses the shell's outside box (shell axes); the
    shell's own cables left out (its door's bonding strap, which swings out with the door through its opening)."""
    local = _local(shell)
    size = shell.part.spec.size
    own = {id(c) for c in _cables(shell)}
    out = []
    for cable in _cables(node):
        if id(cable) in own:
            continue
        pts = [local(p) for p in _path(node, cable)]
        for a, b in itertools.pairwise(pts):
            ia, ib = _inside(a, size), _inside(b, size)
            if ia == ib:
                continue
            point, panel = _cross(a, b, size) if ia else _cross(b, a, size)
            out.append((cable, point, panel))
    return out


def _in_plane(spec, panel: str, point) -> tuple:
    o, _, u, v = spec.panel_frame(panel)
    d = [p - q for p, q in zip(point, o)]
    return (sum(a * b for a, b in zip(d, u)), sum(a * b for a, b in zip(d, v)))


def _through(spec, point, panel) -> EntrySpec | None:
    """The entry whose bore or slot holds a crossing at `point` on `panel`."""
    uv = _in_plane(spec, panel, point)
    for o in spec.openings:
        if not isinstance(o, EntrySpec) or o.panel != panel:
            continue
        du, dv = uv[0] - o.at[0], uv[1] - o.at[1]
        if isinstance(o.row, GlandRow):
            if math.hypot(du, dv) <= o.row.hole / 2 + PANEL_TOL:
                return o
        elif abs(du) <= o.row.slot[0] / 2 + PANEL_TOL and abs(dv) <= o.row.slot[1] / 2 + PANEL_TOL:
            return o
    return None


def _where(spec, point, panel) -> str:
    """How a crossing that no entry holds gets out: through the door, a vent, or a bare panel."""
    if panel == "front":
        x0, x1, z0, z1 = spec.aperture()
        if x0 <= point[0] <= x1 and z0 <= point[2] <= z1:
            return "through the door's opening (the door shut on it: the gasket cut, the door held open)"
        return "through the front's lips"
    uv = _in_plane(spec, panel, point)
    for o in spec.openings:
        if isinstance(o, VentSpec) and o.panel == panel and abs(uv[0] - o.at[0]) <= o.row.cut / 2 \
                and abs(uv[1] - o.at[1]) <= o.row.cut / 2:
            return f"through {o.name}'s cut-out (a vent: its filter and fan in the way)"
    return "through the bare panel (a hole with no gland or brush plate)"


def _cable_name(node: Built, cable) -> str:
    path, root = cable.path, node.part.path
    return path[len(root) + 1:] if path.startswith(root + ".") else path


# --- the checks ---------------------------------------------------------------------------------------------------


def measure_sealed(node: Built, decl, call) -> CheckResult:
    shell = _shell(node, decl)
    s = shell.part.spec
    local = _local(shell)
    faults, lines = [], []
    door = shell.children["door"]
    angle, hand = shell.part.door_angle.value, s.door.hand
    shut = _shut(door, angle, hand)
    gap = s.door.design_gap
    chip = f"a chip passes the {s.door.reveal:g}mm reveal and the gap between the door and its frame"
    if s.door.gasket is None:
        faults.append(f"the door: no gasket on its frame: a chip passes the {s.door.reveal:g}mm reveal and the "
                      f"{gap:g}mm between the door and its frame")
    else:
        rows, missed = _gap(door.children["gasket"], shell.children["frame"], shut, local)
        f, line = _seal("the door", s.door.gasket, rows, missed, chip)
        faults += f
        lines.append(line + ", shut")
    w = s.door.window
    if w is not None:
        window = door.children["window"]
        if w.gasket is None:
            faults.append(f"the window: no gasket between its pane and the door: a chip passes the "
                          f"{s.window_gap():g}mm round the pane")
        else:
            rows, missed = _gap(window.children["gasket"], window.children["pane"], _own(door), local)
            f, line = _seal("the window", w.gasket, rows, missed, "a chip passes between the pane and the door")
            faults += f
            lines.append(line)
    through = {}
    if any(isinstance(o, EntrySpec) and isinstance(o.row, GlandRow) and not o.plugged for o in s.openings):
        for cable, point, panel in crossings(node, shell):
            e = _through(s, point, panel)
            if e is not None:
                through.setdefault(e.name, []).append(cable)
    body = shell.children["body"].body.shape
    for o in s.openings:
        if isinstance(o, EntrySpec):
            if isinstance(o.row, GlandRow):
                if o.plugged:
                    lines.append(f"{o.name} plugged")
                elif o.name not in through:
                    faults.append(f"{o.name}: its gland holds no cable: its bore is open to chips; a cable through it "
                                  f"or a blanking plug (cabinet.entry(..., plugged=True))")
                else:
                    lines.append(f"{o.name} on its cable")
                continue
            need, seal = o.row.cut, o.row.seal
            over = min((o.row.frame[0] - need[0]) / 2, (o.row.frame[1] - need[1]) / 2)
        else:
            if not o.filter:
                faults.append(f"{o.name}: no filter mat: chips are {'drawn in' if o.blows == 'in' else 'let in'} "
                              f"through its {o.row.cut:g}mm cut-out's louvres")
            over, seal = (o.row.frame[0] - o.row.cut) / 2, o.row.seal
        housing = shell.children[o.name]
        housing = housing.children.get("brush", housing)
        if over < seal - 1e-9:
            faults.append(f"{o.name}: its frame overlaps its cut-out by {over:g}mm, under its {seal:g}mm gasket: a "
                          f"chip passes round it")
        d = _distance(housing.body.shape, body)
        if d > TOUCH:
            faults.append(f"{o.name}: its frame stands {d:.2f}mm off the {o.panel} panel: a chip passes under it")
    if s.corners == "open":
        faults.append("the body's corners: open, a slit up each of the four (Corner's gap): a chip passes; weld or "
                      "seal them (corners=\"welded\")")
    else:
        lines.append(f"corners {s.corners}")
    d = _distance(shell.children["frame"].body.shape, body)
    if d > TOUCH:
        faults.append(f"the door frame: {d:.2f}mm off the walls: a chip passes round it")
    counts = (f"{len(s.openings)} openings and the door")
    if faults:
        return check_result(node, decl, FAIL, f"{decl.label}: " + "; ".join(faults), code="cabinet-open")
    return check_result(node, decl, PASS, f"{decl.label}: {counts} closed: " + "; ".join(lines), "closed",
                   "every opening closed")


def measure_entries(node: Built, decl, call) -> CheckResult:
    shell = _shell(node, decl)
    s = shell.part.spec
    faults, by_entry = [], {}
    found = crossings(node, shell)
    for cable, point, panel in found:
        e = _through(s, point, panel)
        name = _cable_name(node, cable)
        if e is None:
            faults.append(f"{name} crosses the {panel} at {_pt(point)} {_where(s, point, panel)}")
            continue
        if e.plugged:
            faults.append(f"{name} crosses {e.name}, which is plugged")
            continue
        by_entry.setdefault(e.name, (e, []))[1].append((name, float(cable.spec.od.value)))
    lines = []
    for name, (e, cables) in by_entry.items():
        ods = [d for _, d in cables]
        ok, why = clamps(e.row, ods, e.sleeve)
        who = ", ".join(n for n, _ in cables)
        if ok:
            lines.append(f"{name} holds {who}: {why}")
        else:
            faults.append(f"{name} ({e.row}) with {who}: {why}")
    if faults:
        return check_result(node, decl, FAIL, f"{decl.label}: " + "; ".join(faults), code="cabinet-entry")
    if not found:
        return check_result(node, decl, PASS, f"{decl.label}: no cable crosses the shell", "0 crossings", "each in an entry")
    return check_result(node, decl, PASS, f"{decl.label}: {len(found)} crossing(s), each in an entry that holds it: "
                   + "; ".join(lines), f"{len(found)} crossings", "each in an entry")


def _area(x: float) -> str:
    return f"{x / 100:g}cm²"


def measure_vents(node: Built, decl, call) -> CheckResult:
    shell = _shell(node, decl)
    s = shell.part.spec
    vents = [o for o in s.openings if isinstance(o, VentSpec)]
    faults = [f"{v.name}: no filter mat" for v in vents if not v.filter]
    lines = []
    for way, other in (("in", "out"), ("out", "in")):
        fans = [v for v in vents if v.row.is_fan and v.blows == way]
        if not fans:
            continue
        ways = [v for v in vents if v.blows == other]
        need, have = [v.row.free_area for v in fans], [v.row.free_area for v in ways]
        names = ", ".join(v.name for v in fans)
        word = "outlet" if way == "in" else "inlet"
        if not ways:
            faults.append(f"{names} blow{'s' if len(fans) == 1 else ''} {way} with no {word}: the air has no way "
                          f"{other} (a {word} grille of at least {_area(sum(need))})")
        elif not outlets_enough(need, have):
            faults.append(f"{names} blow {way} {_area(sum(need))} through {word}s of {_area(sum(have))} "
                          f"({', '.join(v.name for v in ways)}): an {word} of at least {_area(sum(need))}")
        else:
            lines.append(f"{names} ({_area(sum(need))}) {way} through {', '.join(v.name for v in ways)} "
                         f"({_area(sum(have))})")
    if faults:
        return check_result(node, decl, FAIL, f"{decl.label}: " + "; ".join(faults), code="cabinet-vent")
    if not lines:
        return check_result(node, decl, PASS, f"{decl.label}: no fan; {len(vents)} vent(s), each filtered", "no fan",
                       "an outlet per fan")
    return check_result(node, decl, PASS, f"{decl.label}: " + "; ".join(lines) + f"; {len(vents)} vents, each filtered",
                   "outlets enough", "an outlet per fan")


__all__ = ["crossings", "measure_entries", "measure_sealed", "measure_vents"]
