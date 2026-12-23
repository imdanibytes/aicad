"""`brand.style_ok` measured (the enclosure spec §2): the five rules of a `Brand` read off the evaluated product.

- **Visible parts.** For each of the product's six faces, a grid of sight lines over its box (at most `GRID` a side,
  `MIN_STEP` apart at the least) travels in along the face's normal; each meets the first body in its way
  (`IntCurvesFace_ShapeIntersector`, a body's box first). A line counts only where none of its four neighbours meets a
  body more than `NEAR` steps nearer: a line that slips through a reveal or a slot (its neighbours stop on the door
  and the panel) sees nothing, while one through an opening a few steps wide sees what is behind it, as an eye does.
  Every part a counted line meets is visible. A part inside a closed shell is never met.
- **Fastener heads.** Each screw the connection graph finds (`kernel.connections.Graph` on the flat view), its head
  where its clearance hole puts it (`kernel.fab_screws.head_at`: the head's top and its axis out), and each bolt or
  rivet part (its head below its own z = 0, `aicad.parts.fasteners`). A head is on a show face when its axis is
  within 45deg of that face's normal and a line out along its axis meets no body: it is open to the outside.
- **Reveals.** Two parts: across the door's thinnest axis, its four sides; on each, the door's faces that face that
  way at its outer edge (within `EDGE` of its extreme) and the faces of the frame that face back across the gap,
  beyond the edge: the gap seen from the front, from the door's outline to the nearest such frame face beside the
  side (overlapping it along the side's length), whatever their depths: a bent door's edge is round and its flat
  flange face lies behind the frame's, so their nearest points would read the diagonal. With no frame face beside
  the side, their nearest distance (`BRepExtrema_DistShapeShape`). Two faces: `cold_gap`, `gap()`'s reading.
- **Bends.** Each bend of a visible sheet part's flat pattern (`kits.sheet.kernel.sheet_lints.flat_of`, made once
  per part and shared with the sheet lints), a hem's fold left out.
- **Windows.** The glass seen through the door: the glass's largest planar face square to the door's thinnest axis,
  less each of the door's faces square to that axis moved into its plane (a pane clamped behind its opening shows
  only the opening), over the door's outline across that axis (its tight box).

Directions are the product's own (its placement turns them into the model's axes)."""
import math

import numpy as np
from OCP.Bnd import Bnd_Box
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.GeomAbs import GeomAbs_Plane
from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
from OCP.gp import gp_Ax3, gp_Dir, gp_Lin, gp_Pnt, gp_Trsf, gp_Vec
from OCP.IntCurvesFace import IntCurvesFace_ShapeIntersector

from aicad.checks import FAIL, PASS, CheckResult, Input, short_name
from aicad.colour import colour_of, rgb
from aicad.core.graph import ModelError, Ref
from aicad.core.part import PartPattern, Port
from aicad.kits.sheet.features import Hem
from aicad.kernel.common import compound
from aicad.kernel.connections import Graph
from aicad.kernel.fab_screws import head_at
from aicad.kernel.faces import area, bounds_in, centroid, faces_of, plane_normal
from aicad.kernel.measure.distance import solution_pairs
from aicad.kernel.measure.static import cold_gap
from aicad.kernel.nondestructive import nd_cut
from aicad.kernel.units import units, view
from aicad.kits.brand import BEND_TOL, FACES, StyleOk, end_name, hex_of, in_band
from aicad.parts.fasteners import (
    BlindRivet,
    ChicagoScrew,
    Screw,
    ShoulderBolt,
    SolidRivet,
)
from aicad.process import process_of
from aicad.kits.sheet.kernel.sheet_lints import flat_of
from aicad.kits.sheet.kernel.unfold import NotASheet

GRID = 96          # sight lines a side, at most
MIN_STEP = 1.0     # mm: the closest the lines are
NEAR = 2.0         # steps: a neighbour that meets a body this much nearer hides a line (a reveal, a slot)
FACING = math.cos(math.radians(45))  # a head whose axis is within 45deg of a face's normal is on that face
EDGE = 1.0         # mm: a door's face this near its extreme along a side is its outer edge
SQUARE = 0.99      # cosine: a face this near square to a direction faces it
LIFT = 0.05        # mm: a head's sight line starts this far out, clear of the faces it bears on
FASTENER_PARTS = (Screw, ShoulderBolt, ChicagoScrew, SolidRivet, BlindRivet)
SHOWN = 12        # faults of one rule a failure spells out; the rest are counted
RULES = ("brand-colour", "brand-fastener", "brand-reveal", "brand-bend", "brand-window")


def _mm(x: float) -> str:
    return f"{round(x, 2) + 0.0:g}mm"


def _pt(p) -> str:
    return "({:.1f}, {:.1f}, {:.1f})".format(*p)


def _tight(shape, axes: np.ndarray) -> np.ndarray:
    """`shape`'s tight box ((2, 3): min, max) along the rows of `axes`, each corner a point's distances along them."""
    x, _, z = axes
    return np.array(bounds_in(shape, gp_Ax3(gp_Pnt(0, 0, 0), gp_Dir(*map(float, z)), gp_Dir(*map(float, x))))
                    ).reshape(2, 3)


class _Item:
    """One leaf body of the product: its `built` node, `key` (its path below the product), `shape` (placed), `box`
    ((2, 3): min, max) and, on first use, its ray intersector."""

    def __init__(self, key, built):
        self.key, self.built, self.part = key, built, built.part
        self.shape = built.body.shape
        box = Bnd_Box()
        BRepBndLib.Add_s(self.shape, box)
        box.Enlarge(1e-3)
        lo, hi = box.CornerMin(), box.CornerMax()
        self.box = np.array([[lo.X(), lo.Y(), lo.Z()], [hi.X(), hi.Y(), hi.Z()]])
        self._hits = None

    def corners(self) -> np.ndarray:
        lo, hi = self.box
        return np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])

    def hit(self, origin, d, far: float) -> float | None:
        """The nearest parameter in (0, far) where the line from `origin` along unit `d` meets the body, else None."""
        if self._hits is None:
            self._hits = IntCurvesFace_ShapeIntersector()
            self._hits.Load(self.shape, 1e-4)
        self._hits.Perform(gp_Lin(gp_Pnt(*map(float, origin)), gp_Dir(*map(float, d))), 0.0, float(far))
        n = self._hits.NbPnt()
        return min(self._hits.WParameter(i) for i in range(1, n + 1)) if n else None


def _items(node) -> list:
    """Every leaf body below `node` as placed (a `Tool` left out: it only cuts), in path order."""
    out = [] if node.body is None else [_Item(node.part.name, node)]
    for key, b in sorted(units(node).items()):
        if b.body is not None and b.part.kind != "tool":
            out.append(_Item(key, b))
    return out


def _turned(node, d) -> np.ndarray:
    """A direction of the product's own frame in the model's axes."""
    o, p = np.array(node.to_world((0.0, 0.0, 0.0))), np.array(node.to_world(tuple(d)))
    v = p - o
    return v / np.linalg.norm(v)


def _leaf(node, builts, name: str, rule: str, faults):
    """A door's bodies read in the product's own axes: `(shapes, axes, box, thin)`, `axes` the product's (rows, in the
    model's), `box` the bodies' along them and `thin` the axis they are thinnest along; None, with a `rule` fault, for
    a door with no body."""
    shapes = _bodies(builts)
    if not shapes:
        faults.append((rule, builts[0].to_world((0.0, 0.0, 0.0)),
                       f"{name} has no body to read: give it one, or leave it out of the style check"))
        return None
    axes = np.array([_turned(node, d) for d in np.eye(3)])
    box = _tight(compound(shapes), axes)
    return shapes, axes, box, int(np.argmin(box[1] - box[0]))


def _basis(n: np.ndarray) -> tuple:
    a = np.array([1.0, 0.0, 0.0]) if abs(n[0]) < 0.9 else np.array([0.0, 1.0, 0.0])
    u = np.cross(n, a)
    u /= np.linalg.norm(u)
    return u, np.cross(n, u)


def _seen_along(items: list, n: np.ndarray) -> set:
    """The indices of `items` a grid of sight lines travelling in along -`n` sees (the module's rule)."""
    if not items:
        return set()
    u, v = _basis(n)
    corners = np.array([it.corners() for it in items])  # (N, 8, 3)
    pu, pv, pn = corners @ u, corners @ v, corners @ n
    every = corners.reshape(-1, 3)
    span = every.max(0) - every.min(0)
    step = max(float(span.max()) / GRID, MIN_STEP)
    u0, v0, top = pu.min(), pv.min(), pn.max() + 1.0
    nu = max(1, int(math.ceil((pu.max() - u0) / step)))
    nv = max(1, int(math.ceil((pv.max() - v0) / step)))
    best = np.full((nu, nv), np.inf)
    who = np.full((nu, nv), -1, dtype=np.int64)
    entry = top - pn.max(1)
    for k in np.argsort(entry, kind="stable"):
        i0 = max(0, int(math.ceil((pu[k].min() - u0) / step - 0.5)))
        i1 = min(nu - 1, int(math.floor((pu[k].max() - u0) / step - 0.5)))
        j0 = max(0, int(math.ceil((pv[k].min() - v0) / step - 0.5)))
        j1 = min(nv - 1, int(math.floor((pv[k].max() - v0) / step - 0.5)))
        if i1 < i0 or j1 < j0:
            continue
        for i in range(i0, i1 + 1):
            for j in range(j0, j1 + 1):
                if best[i, j] <= entry[k]:
                    continue
                origin = u * (u0 + (i + 0.5) * step) + v * (v0 + (j + 0.5) * step) + n * top
                t = items[k].hit(origin, -n, min(best[i, j], 1e9))
                if t is not None and t < best[i, j]:
                    best[i, j], who[i, j] = t, k
    pad = np.pad(best, 1, constant_values=np.inf)
    nearest = np.minimum.reduce([pad[:-2, 1:-1], pad[2:, 1:-1], pad[1:-1, :-2], pad[1:-1, 2:]])
    kept = (who >= 0) & ~(nearest < best - NEAR * step)
    return {int(k) for k in np.unique(who[kept])}


def _ray(items: list, origin, d, skip=()) -> bool:
    """Whether the line from `origin` along unit `d` meets any body of `items` (but those of `skip`)."""
    o, d = np.asarray(origin, float), np.asarray(d, float)
    with np.errstate(divide="ignore", invalid="ignore"):
        for idx, it in enumerate(items):
            if idx in skip:
                continue
            t1, t2 = (it.box[0] - o) / d, (it.box[1] - o) / d
            lo = np.where(d == 0, np.where((o >= it.box[0]) & (o <= it.box[1]), -np.inf, np.inf), np.minimum(t1, t2))
            hi = np.where(d == 0, np.where((o >= it.box[0]) & (o <= it.box[1]), np.inf, -np.inf), np.maximum(t1, t2))
            near, far = lo.max(), hi.min()
            if far < max(near, 0.0):
                continue
            if it.hit(o, d, 1e9) is not None:
                return True
    return False


def _under(part, parts) -> bool:
    """Whether `part` is one of `parts` or below one of them."""
    p = part
    while p is not None:
        if any(p is q for q in parts):
            return True
        p = p.owner
    return False


def _flat(parts) -> list:
    out = []
    for p in parts:
        out.extend(p.instances if isinstance(p, PartPattern) else [p])
    return out


def _builts(node, part) -> list:
    """The evaluated nodes of `part` (a pattern: each instance's) below `node`."""
    want = _flat([part])
    found, stack = [], [node]
    while stack:
        b = stack.pop()
        if any(b.part is w for w in want):
            found.append(b)
            continue
        stack.extend(b.children.values())
    return found


def _bodies(builts) -> list:
    return [s.shape for b in builts for s in b.solids()]


def _planar(shapes) -> list:
    """`(face, outward normal, centroid, area)` of every planar face of `shapes`."""
    out = []
    for shape in shapes:
        for f in faces_of(shape):
            if BRepAdaptor_Surface(f).GetType() != GeomAbs_Plane:
                continue
            out.append((f, np.array(plane_normal(f)), np.array(centroid(f)), area(f)))
    return out


def _side_name(node, d: np.ndarray) -> str:
    for name, n in FACES.items():
        if float(_turned(node, n) @ d) > 1 - 1e-6:
            return name
    return "({:.2g}, {:.2g}, {:.2g})".format(*d)


# --- the rules ------------------------------------------------------------------------------------------------------


def _nearest(brand, h: str) -> tuple:
    """The palette's `(role, colour)` nearest `h` (in RGB)."""
    return min(brand.palette, key=lambda rc: sum((a - b) ** 2 for a, b in zip(rgb(h), rgb(rc[1]))))


def _colours(items, seen, decl, faults):
    brand = decl.brand
    palette = brand.colours()
    safety = brand.safety_hex()
    exterior, exempt, devices = _flat(decl.exterior), _flat(decl.exempt), _flat(decl.safety)
    judged = 0
    for idx, it in enumerate(items):
        if idx not in seen and not _under(it.part, exterior):
            continue
        if _under(it.part, exempt) or isinstance(it.part, FASTENER_PARTS):
            continue
        judged += 1
        given = colour_of(it.part)
        h = hex_of(given)
        if h is None:
            faults.append(("brand-colour", it.box.mean(0),
                           f"{it.key} is visible and has no colour: give it one of the palette's, colour="
                           f"\"{brand.palette[0][1]}\" ({brand.palette[0][0]}), or exempt= it"))
        elif h in safety and h not in palette:
            if not _under(it.part, devices):
                nearest = _nearest(brand, h)
                faults.append(("brand-colour", it.box.mean(0),
                               f"{it.key} is visible in {given}, a safety colour: {brand.name} keeps its safety "
                               f"colours (IEC 60204-1 §10.7, ISO 13850) for safety devices: name it in safety= if "
                               f"it is one (an emergency stop, its legend disc), else paint it the palette's "
                               f"nearest, colour=\"{nearest[1]}\" ({nearest[0]})"))
        elif h not in palette:
            nearest = _nearest(brand, h)
            faults.append(("brand-colour", it.box.mean(0),
                           f"{it.key} is visible in {given}, not one of {brand.name}'s colours: paint it the "
                           f"palette's nearest, colour=\"{nearest[1]}\" ({nearest[0]}), or exempt= it"))
    return judged


def _fasteners(node, items, decl, profile, faults) -> int:
    """The heads open to the outside on no show face (the service face's); each on a show face is a fault."""
    shows = [(name, _turned(node, d)) for name, d in decl.brand.show]
    heads = []  # (what, where, top, out, skip)
    flat = view(node)
    for s in Graph(flat).all_screws:
        got = head_at(flat.children[s.a], s, profile)
        if got is None:
            continue
        top, out = got
        heads.append((f"an {s.screw.name} screw head", s.a, np.array(top), np.array(out), ()))
    for idx, it in enumerate(items):
        if isinstance(it.part, FASTENER_PARTS):
            top = np.array(it.built.to_world((0.0, 0.0, 0.0)))
            out = np.array(it.built.to_world((0.0, 0.0, -1.0))) - top
            heads.append((f"the head of {type(it.part).__name__} {it.key}", it.key, top, out, (idx,)))
    service = 0
    for what, where, top, out, skip in heads:
        out = out / np.linalg.norm(out)
        if _ray(items, top + LIFT * out, out, skip):
            continue  # covered: inside the product, or under another part
        face = next((name for name, n in shows if float(out @ n) >= FACING), None)
        if face is None:
            service += 1
            continue
        faults.append(("brand-fastener", tuple(top),
                       f"{what} on {where} is on the {face} face at {_pt(node.to_local(top))}: "
                       f"{decl.brand.name} keeps fasteners off {', '.join(n for n, _ in shows)}; drive it from inside "
                       f"(into a clinch nut or a tapped boss from behind) or move the joint to the "
                       f"{decl.brand.service[0]} (the service face)"))
    return service


def _reveal_parts(node, r, faults) -> list:
    """Each side's reading of a reveal between two parts (the module's rule)."""
    door, frame = _builts(node, r.a), _builts(node, r.b)
    if not door or not frame:
        missing = r.a if not door else r.b
        raise ModelError(f"brand.reveal({r.label}): {short_name(missing)} is not below {node.part.path}",
                         path=node.part.path, code="not-a-child", source=r.source)
    frame_shapes = _bodies(frame)
    leaf = _leaf(node, door, short_name(r.a), "brand-reveal", faults)
    if leaf is None:
        return []
    door_shapes, axes, box, thin = leaf
    dfaces, ffaces = _planar(door_shapes), _planar(frame_shapes)
    readings = []
    for axis in range(3):
        if axis == thin:
            continue
        for sign in (1.0, -1.0):
            e = sign * axes[axis]
            edge = sign * box[1 if sign > 0 else 0][axis]
            mine = [f for f, n, c, _ in dfaces if float(n @ e) > SQUARE and float(c @ e) >= edge - EDGE]
            theirs = [(f, c) for f, n, c, _ in ffaces if float(n @ e) < -SQUARE and float(c @ e) >= edge - 1e-6]
            side = _side_name(node, e)
            if not mine or not theirs:
                faults.append(("brand-reveal", tuple(box.mean(0) @ axes),
                               f"reveal {r.label}: no face of {short_name(r.b)} faces {short_name(r.a)}'s {side} edge "
                               f"across a gap; give the reveal's two faces, brand.reveal(door.face, frame.face)"))
                continue
            along = 3 - axis - thin  # the side's length runs along the third axis
            lo, hi = box[0][along], box[1][along]
            beside = [(f, c) for f, c in theirs if _overlaps(_tight(f, axes), along, lo, hi)]
            if beside:
                # the reveal is the gap seen from the front, across the side: from the door's outline to the nearest
                # frame face beside it, whatever their depths (a bent door's edge is round, its flat flange face set
                # behind the frame's: their nearest points read the diagonal, not the gap)
                f, c = min(beside, key=lambda fc: float(fc[1] @ e))
                g = float(c @ e) - edge
                p = c - g / 2 * e
                readings.append((side, g, tuple(float(x) for x in p)))
                continue
            dist = BRepExtrema_DistShapeShape(compound(mine), compound([f for f, _ in theirs]))
            dist.Perform()
            if not dist.IsDone():
                faults.append(("brand-reveal", tuple(box.mean(0) @ axes),
                               f"reveal {r.label}: the gap on the {side} could not be measured; give the reveal's two "
                               f"faces, brand.reveal(door.face, frame.face)"))
                continue
            g = dist.Value()
            found = solution_pairs(dist)  # the same tied pair on every machine
            if found:
                readings.append((side, g, found[0][0]))
            else:
                p = dist.PointOnShape1(1)
                readings.append((side, g, (p.X(), p.Y(), p.Z())))
    return readings


def _overlaps(box: np.ndarray, axis: int, lo: float, hi: float) -> bool:
    """Whether `box` ((2, 3): min, max) overlaps lo..hi along `axis` by more than a reveal's tolerance's worth."""
    return min(box[1][axis], hi) - max(box[0][axis], lo) > 1.0


def _reveals(node, decl, faults) -> list:
    shown = []
    b_nom, b_tol = decl.brand.reveal
    for r in decl.reveals:
        nominal = b_nom if r.nominal is None else r.nominal
        tol = b_tol if r.tol is None else r.tol
        if isinstance(r.a, (Port, Ref)):
            g = cold_gap(node, r.a, r.b, label=f"brand.reveal({r.label})", source=r.source)
            readings = [("gap", g.value, tuple((i + j) / 2 for i, j in zip(g.p, g.q)))]
        else:
            readings = _reveal_parts(node, r, faults)
        for side, g, where in readings:
            if not in_band(g, nominal, tol):
                fix = "close it" if g > nominal + tol else "open it"
                faults.append(("brand-reveal", where,
                               f"reveal {r.label} is {_mm(g)} on the {side}, outside {nominal:g} ± {tol:g}mm: "
                               f"{fix} to {nominal:g}mm (size or place {end_name(r.a)} so the gap is even all "
                               f"round)"))
        if readings:
            lo, hi = min(g for _, g, _ in readings), max(g for _, g, _ in readings)
            shown.append(f"reveal {r.label} {_mm(lo)}" + ("" if hi - lo < 0.005 else f" to {_mm(hi)}"))
    return shown


def _bends(items, seen, decl, profile, faults) -> int:
    brand, read = decl.brand, 0
    for idx, it in enumerate(items):
        if idx not in seen and not _under(it.part, _flat(decl.exterior)):
            continue
        if process_of(it.part, profile, strict=False).value != "sheet":
            continue
        flat = flat_of(it.built, profile)
        if isinstance(flat, NotASheet):
            faults.append(("brand-bend", it.box.mean(0),
                           f"{it.key} is a sheet part that does not unfold ({flat.message}): its bends cannot be held "
                           f"to {brand.bend_radius:g}t; fix the part (aicad lint shows sheet-unfold)"))
            continue
        t = flat.thickness
        want = brand.bend_radius * t
        for bend in flat.bends:
            if isinstance(bend.flange, Hem):
                continue
            read += 1
            if abs(bend.radius - want) > BEND_TOL:
                what = f"{bend.flange}" if bend.flange is not None else f"a bend at {_pt(bend.where)}"
                faults.append(("brand-bend", tuple(bend.where),
                               f"{it.key}: {what} bends at an inside radius of {_mm(bend.radius)} in {_mm(t)} sheet; "
                               f"{brand.name} bends every outer edge at {brand.bend_radius:g}t = {_mm(want)}: give it "
                               f"radius={want:g}*mm (or [sheet] radius = {want:g} in project.toml)"))
    return read


def _seen_through(glass, door_shapes, e: np.ndarray) -> float:
    """The area (mm²) of the glass's face `glass` (face, centroid, area) that the door does not cover along `e` (its
    thinnest axis): the face less each of the door's faces square to `e`, moved into its plane. A pane larger than its
    opening, its margin clamped behind the door's leaf, shows only the opening."""
    face, c, whole = glass
    tools = []
    for f, n, fc, _ in _planar(door_shapes):
        if abs(float(n @ e)) <= SQUARE:
            continue
        shift = float((c - fc) @ e) * e
        t = gp_Trsf()
        t.SetTranslation(gp_Vec(*map(float, shift)))
        tools.append(BRepBuilderAPI_Transform(f, t, True).Shape())
    if not tools:
        return whole
    return sum(area(f) for f in faces_of(nd_cut(face, *tools).Shape()))


def _windows(node, decl, faults) -> list:
    shown = []
    for w in decl.windows:
        door, glass = _builts(node, w.door), _builts(node, w.glass)
        if not door or not glass:
            missing = w.door if not door else w.glass
            raise ModelError(f"brand.window: {short_name(missing)} is not below {node.part.path}",
                             path=node.part.path, code="not-a-child", source=w.source)
        leaf = _leaf(node, door, short_name(w.door), "brand-window", faults)
        if leaf is None:
            continue
        door_shapes, axes, box, thin = leaf
        door_area = float(np.prod(np.delete(box[1] - box[0], thin)))
        e = axes[thin]
        faces = [(f, c, a) for f, n, c, a in _planar(_bodies(glass)) if abs(float(n @ e)) > SQUARE]
        glass_area = _seen_through(max(faces, key=lambda fca: fca[2]), door_shapes, e) if faces else 0.0
        share = glass_area / door_area if door_area > 0 else 0.0
        want = decl.brand.window_share if w.share is None else w.share
        if share < want - 1e-9:
            faults.append(("brand-window", tuple(box.mean(0) @ axes),
                           f"{short_name(w.glass)} is {share:.0%} of {short_name(w.door)}'s face "
                           f"({glass_area / 100:.0f} of {door_area / 100:.0f}cm², the glass seen through it), under {want:.0%}: enlarge the "
                           f"window to at least {want * door_area / 100:.0f}cm² (the cut is watched, not guessed)"))
        shown.append(f"window {short_name(w.glass)} {share:.0%} of {short_name(w.door)}")
    return shown


def measure_style(node, decl: StyleOk, call) -> CheckResult:
    if decl.product is not node.part:
        raise ModelError(f"brand.style_ok({short_name(decl.product)}) holds the product it is yielded in: yield "
                         f"brand.style_ok(self, ...) in that product's checks()", path=node.part.path,
                         code="bad-check-args", source=decl.source)
    brand, profile = decl.brand, call.profile
    items = _items(node)
    seen = set()
    for d in FACES.values():
        seen |= _seen_along(items, _turned(node, d))
    faults: list = []
    judged = _colours(items, seen, decl, faults)
    service = _fasteners(node, items, decl, profile, faults)
    shown = _reveals(node, decl, faults)
    bends = _bends(items, seen, decl, profile, faults)
    shown += _windows(node, decl, faults)
    nominal, tol = brand.reveal
    inputs = (Input("palette", brand.palette_text(), "declared", brand.source or ""),
              Input("safety colours", ", ".join(brand.safety), "typical", "IEC 60204-1 §10.7, ISO 13850"),
              Input("bend radius", f"{brand.bend_radius:g}t", "declared", brand.source or ""),
              Input("reveal", f"{nominal:g} ± {tol:g}mm", "declared", brand.source or ""),
              Input("show faces", ", ".join(n for n, _ in brand.show), "declared", brand.source or ""),
              Input("window share", brand.window_share, "declared", brand.source or ""))
    if faults:
        faults.sort(key=lambda f: (RULES.index(f[0]), f[2]))  # by rule, then by its words: whatever the parts' order
        location = tuple(float(c) for c in faults[0][1])
        said = []
        for rule in RULES:
            mine = [m for code, _, m in faults if code == rule]
            said += mine[:SHOWN]
            if len(mine) > SHOWN:
                said.append(f"and {len(mine) - SHOWN} more {rule} faults like these")
        text = "; ".join(said)
        return CheckResult(decl.label, node.part.path, FAIL,
                           f"{decl.label}: {len(faults)} fault{'s' if len(faults) != 1 else ''}: {text}",
                           source=decl.source, code=faults[0][0], location=location,
                           local_location=node.to_local(location), inputs=inputs)
    parts = [f"{judged} visible part{'s' if judged != 1 else ''} in its palette",
             f"no fastener head on {', '.join(n for n, _ in brand.show)}"
             + (f" ({service} on the service side)" if service else ""),
             *shown, f"{bends} bend{'s' if bends != 1 else ''} at {brand.bend_radius:g}t"]
    return CheckResult(decl.label, node.part.path, PASS, f"{decl.label}: " + "; ".join(parts), source=decl.source,
                       inputs=inputs)
