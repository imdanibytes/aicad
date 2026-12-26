"""What each tool of a route clears, setup by setup, as areas at a height: what FreeCAD is asked to find a path for.

A setup looks down on the part. At a height `z` the tool may be anywhere the finished part has nothing above `z`, so what
is there to clear is the stock's outline (and room past its edge) less the outline of all of the part above `z`. The
heights are those of the flat floors and of the feet of the upright walls the setup is there to make. Each mill takes, in the
route's order, what it fits into and its holder gets down to; the next takes the corners it left. Holes are the drills' and
taps'. The outlines come off the part's own faces (a mesh within `FINE`), not off the lattice the route is read on.

A chamfer is a chamfer mill's, whose cone has its slope (`_chamfers`). A face that slopes any other way (a fillet, a dome) is a ball
mill's (`_curves`), which runs over it both ways once the other mills have cut it in steps. One no tool of the setup is there
for is `unplanned`, with why, and the check fails on it."""
import math
from dataclasses import dataclass, field, replace

import numpy as np
import shapely
from OCP.BRepGProp import BRepGProp_Face
from OCP.gp import gp_Pnt, gp_Vec
from shapely.geometry import LineString, MultiLineString, Point, Polygon

from aicad.core.directions import direction_name
from aicad.errors import AicadError
from aicad.kernel.export import step_bytes
from aicad.kernel.triangulate import face_triangles
from aicad.kits.making.kernel.carried_out import CLEAR, SAME
from aicad.kits.toolpath.cutting_plan import CODE
from aicad.kits.toolpath.freecad_ask import CamProgram, CamTool, Operation

FINE = 0.003  # mm: how far the outlines lie off the part's round faces
SNAP = 1e-5  # mm: corners this near are one
SLIVER = 0.02  # mm: metal no thicker than this over what a roughing pass leaves is none for it
SLIT = 1e-3  # mm²: a hole in an outline no tool or hole of a part is as small as
LEVEL, UPRIGHT = 0.9999, 0.001  # a face whose normals along the spindle are all over, all under this
GRID = 7  # places each way a face's normals are read at
PAST = 0.3  # mm: how far below a wall's foot its cutter goes, where nothing is there
BEYOND = 1.0  # mm: the least a whole cutter clears the stock's edge by as it goes round it
NOT_FLAT = "is neither level nor upright in its setup, which has no ball mill, nor a chamfer mill of its slope: it gets no toolpath"
UNDER = "leans over in its setup, out of reach from above: it gets no toolpath"
NO_ROOM = "is a chamfer its chamfer mill has no room beside: it gets no toolpath"
CLAMPED = "is a curve with a clamp in its ball mill's way: it gets no toolpath"
SAFE = 5.0  # mm: over the highest thing, for moves across
DIPS = (1.0, 0.6, 0.3, 0.15, 0.05)  # mm: how far a chamfer mill's tip may go below the chamfer's foot, the best first
CONE = 0.3  # x a drill's diameter: the height of its 118deg point


@dataclass
class SetupPlan:
    """One setup's G-code to be: its `programs`; `origin`, the file's zero in the setup's axes, and `zero` in words; the
    height `safe` over everything; `stock`, `(polygons, bottom, top)`, both in the file's axes; `unplanned`, the faces it can't
    plan for, each with why; `numbers`, each `ToolCut`'s tool number."""

    stage: object
    origin: np.ndarray
    zero: str
    safe: float
    stock: tuple
    programs: list = field(default_factory=list)
    unplanned: dict = field(default_factory=dict)
    numbers: dict = field(default_factory=dict)


def polygons(area) -> list:
    """The polygons of a shapely area, crumbs left out, and the slits between a mesh's triangles that read as holes in them."""
    return [Polygon(p.exterior, [r for r in p.interiors if Polygon(r).area > SLIT])
            for p in getattr(area, "geoms", [area]) if isinstance(p, Polygon) and p.area > 1e-6]


def faces_finely(piece, deflection: float) -> list:
    """Each face's triangles, in the piece's axes and `piece.faces`' order."""
    out = []
    for body in piece.bodies:
        got = face_triangles(body.faces, deflection=deflection)
        if got is None:
            raise AicadError("the part's faces can't be meshed finely enough to plan toolpaths", code="feature-failed")
        out += [body.moved(t) for t in got]
    return out


def normals(tris) -> np.ndarray:
    n = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    return n / np.maximum(np.linalg.norm(n, axis=1), 1e-300)[:, None]


def facing(piece) -> list:
    """Each face's outward normals (n, 3) over a grid of its own surface, in the piece's axes and `piece.faces`' order: a mesh's
    triangles lean on a curved wall that doesn't."""
    out = []
    for body in piece.bodies:
        for face in body.faces:
            surface = BRepGProp_Face(face)
            u0, u1, v0, v1 = surface.Bounds()
            got = []
            for u in np.linspace(u0, u1, GRID):
                for v in np.linspace(v0, v1, GRID):
                    p, n = gp_Pnt(), gp_Vec()
                    surface.Normal(u, v, p, n)
                    if n.Magnitude() > 1e-12:
                        got.append((n.X() / n.Magnitude(), n.Y() / n.Magnitude(), n.Z() / n.Magnitude()))
            out.append(np.array(got).reshape(-1, 3) @ body.turn.T)
    return out


def _above(tri, z: float) -> list:
    """The corners of the part of triangle `tri` over height `z`."""
    out = []
    for a, b in zip(tri, np.roll(tri, -1, axis=0)):
        if a[2] >= z:
            out.append(a[:2])
        if (a[2] >= z) != (b[2] >= z):
            out.append((a + (b - a) * (z - a[2]) / (b[2] - a[2]))[:2])
    return out


def outline_above(tris, z: float = -math.inf):
    """The outline, seen from above, of what the closed surface `tris` bounds over height `z`."""
    up = tris[normals(tris)[:, 2] > 1e-6]
    high, low = up[:, :, 2].min(axis=1) >= z, up[:, :, 2].max(axis=1) <= z
    whole = shapely.polygons(up[high][:, :, :2]) if high.any() else np.array([])
    cut = [Polygon(c) for c in (_above(t, z) for t in up[~high & ~low]) if len(c) >= 3]
    return shapely.union_all(polygons(shapely.union_all([*whole, *(p for p in cut if p.area > 1e-9)], grid_size=SNAP)))


def _chords(r: float) -> int:
    """How many to a quarter turn of radius `r`, for them to lie within a micron or so of it."""
    return math.ceil(math.pi / 4 / math.acos(1 - 1e-3 / max(r, 0.01)))


class Planner:
    """The areas of one setup (`stage` of making's `run`), in its own axes."""

    def __init__(self, run, k: int, fine: list, way: list, cuts: dict, control, zero: str):
        self.run, self.k, self.stage, self.cuts, self.control = run, k, run.stages[k], cuts, control
        turn = self.stage.turn
        self.name = self.stage.setup.name
        self.faces, self.facing = [t @ turn.T for t in fine], way
        self.part = np.concatenate(self.faces)
        raw = run.piece.blank(run.route.blank, run.stock)[0] @ turn.T
        self.stock = outline_above(raw)
        self.top = float(raw[:, :, 2].max())
        start = self.stage.start
        self.top = min(self.top, float(start[np.isfinite(start)].max(initial=-math.inf)))
        stands = [(turn @ np.asarray(c.point))[2] for c in self.stage.contacts if np.asarray(c.n) @ turn[2] > 0.99]
        self.floor = float(min(stands)) if stands else float(raw[:, :, 2].min())
        self.done: list = []  # (area cleared, the height it is cleared to)
        self.bores = [b for b in run.bores if self.name in (b.drilled, b.tapped)]
        drilled = set()
        for b in run.bores:
            if b.drilled is not None:
                drilled |= {i for i in b.faces if self._in_bore(fine[i], b)}
        self.mine = sorted(self.stage.mine & run.needed - drilled)
        self.levels, self.unplanned = self._levels()
        self._steps()
        self._outlines, self._keep = {}, {}  # by height
        self.origin, self.zero = self._zero(zero)
        fixed = self.stage.fixed
        self.safe = max(self.top, float(fixed[np.isfinite(fixed)].max(initial=-math.inf))) + SAFE

    @staticmethod
    def _in_bore(tris, b) -> bool:
        rel = tris.reshape(-1, 3) - b.at
        return bool(np.linalg.norm(rel - (rel @ b.way)[:, None] * b.way, axis=1).max() <= b.d / 2 + SAME)

    def _zero(self, zero: str) -> tuple:
        lo, hi = self.part.reshape(-1, 3).min(axis=0), self.part.reshape(-1, 3).max(axis=0)
        at = lo if zero == "corner" else (lo + hi) / 2
        words = "the finished part's corner at the front left of the machine" if zero == "corner" else "the middle of the finished part"
        if self.k == 0 and zero == "corner":
            x, y = self.stock.bounds[:2]
            words += f", {lo[0] - x:.2f}mm in from the stock's left side and {lo[1] - y:.2f}mm from its front"
        x, y = (direction_name(tuple(self.stage.turn[a])) for a in (0, 1))
        return (np.array([at[0], at[1], self.floor]),
                f"X0 Y0 is {words}, X the way of the part's own {x} and Y of its {y}; Z0 is what it stands on")

    # --- the heights ------------------------------------------------------------------------------------------------

    def _levels(self) -> tuple:
        """`({height: (the floors there, the walls whose foot it is)}, faces neither)`."""
        out, other = {}, {}

        def at(z: float) -> tuple:
            key = next((h for h in out if abs(h - z) < 2e-3), z)
            return out.setdefault(key, ([], []))

        for i in self.mine:
            t = self.faces[i]
            n = self.facing[i] @ self.stage.turn[2]
            z = t[:, :, 2]
            if (n > LEVEL).all():
                at(float(z.max()))[0].append(shapely.union_all(shapely.polygons(t[:, :, :2]), grid_size=SNAP))
            elif (np.abs(n) < UPRIGHT).all():
                at(float(z.min()))[1].append(MultiLineString([LineString(e) for c in t for e in
                                                              ((c[0, :2], c[1, :2]), (c[1, :2], c[2, :2]), (c[2, :2], c[0, :2]))]))
            elif not (n < -LEVEL).all():
                other[i] = NOT_FLAT
        return dict(sorted(out.items(), reverse=True)), other

    def _steps(self) -> None:
        """Adds the heights a curve is cut in steps at before a ball mill runs over it."""
        mills = [t.tool for t in self.stage.setup.tools if t.tool.kind == "mill"]
        balls = [self.cuts[id(t)].down for t in self.stage.setup.tools if t.tool.ball]
        self.curves = [i for i in self.unplanned if balls and not any(self._sloped(i, t) for t in mills if t.point)]
        for i in list(self.curves):
            if ((self.facing[i] @ self.stage.turn[2]) < -UPRIGHT).any():
                self.unplanned[i] = UNDER
                self.curves.remove(i)
        for i in self.curves:
            foot, top = float(self.faces[i][:, :, 2].min()), float(self.faces[i][:, :, 2].max())
            seen = self._seen([i])
            for z in np.append(np.arange(foot, top - 0.1, min(balls)), top).tolist():
                key = next((h for h in self.levels if abs(h - z) < 2e-3), z)
                self.levels.setdefault(key, ([], []))[0].append(seen)
        self.levels = dict(sorted(self.levels.items(), reverse=True))

    def _seen(self, faces: list):
        """The outline of `faces` from above."""
        return shapely.union_all([p for i in faces for p in shapely.polygons(self.faces[i][:, :, :2]) if p.area > 1e-9], grid_size=SNAP)

    def _over(self, z: float):
        """The outline of the part above `z`."""
        if z not in self._outlines:
            self._outlines[z] = outline_above(self.part, z)
        return self._outlines[z]

    def _taken(self, z: float):
        """What no cutter may go into at height `z`: the part above it, and the stock other setups are to take off."""
        if z in self._keep:
            return self._keep[z]
        areas = [self._over(z + 1e-3).simplify(FINE / 2)]
        for i in self.run.needed - set(self.mine):
            if any(i in b.faces for b in self.run.bores):
                continue
            t = self.faces[i]
            if t[:, :, 2].max() <= z + 1e-3 or (normals(t)[:, 2] < -UPRIGHT).all():
                continue
            seen = shapely.union_all([LineString(np.vstack([c[:, :2], c[:1, :2]])) for c in t])
            areas.append(seen.buffer(self.run.skin))
        self._keep[z] = shapely.union_all(areas)
        return self._keep[z]

    def _clamps(self, z: float):
        """Where a clamp or the table stands into the height `z`, and `CLEAR` round it."""
        g = self.stage.grid
        high = self.stage.fixed > z - CLEAR
        boxes = []
        for j in np.flatnonzero(high.any(axis=1)):
            edge = np.flatnonzero(np.diff(np.concatenate([[0], high[j].astype(np.int8), [0]])))
            y = g.y0 + j * g.h
            boxes += [shapely.box(g.x0 + (a - 0.5) * g.h, y - g.h / 2, g.x0 + (b - 0.5) * g.h, y + g.h / 2)
                      for a, b in zip(edge[::2], edge[1::2])]
        return shapely.union_all(boxes).buffer(CLEAR, quad_segs=4) if boxes else Polygon()

    def _start(self, area) -> float:
        """The top of the stock over `area`, as this setup's cuts have left it."""
        inside = area.intersection(self.stock)
        for z in sorted({z for _, z in self.done}):
            gone = shapely.union_all([a for a, zz in self.done if zz <= z + 1e-9])
            if inside.difference(gone.buffer(0.02)).area < 1e-4:
                return z
        return self.top

    # --- the operations ---------------------------------------------------------------------------------------------

    def operations(self) -> list:
        """`[(ToolCut, Operation)]` in the setup's order, in the file's axes."""
        out, left = [], {}
        for t, reach in self._tools():
            c = self.cuts[id(t)]
            if t.tool.kind != "mill":
                out += [(c, op) for op in self._holes(c)]
                continue
            if t.tool.point:
                out += [(c, op) for op in self._chamfers(c)]
                continue
            if t.tool.ball:
                out += [(c, op) for op in self._curves(c)]
                continue
            for z, (floors, walls) in self.levels.items():
                out += [(c, op) for op in self._cleared(c, reach, z, floors, walls, left)]
        return out

    def _tools(self) -> list:
        """The setup's tools in order, each mill with what the route's own reading found of its reach."""
        reach = {id(t): cut for t, cut, _ in self.stage.cuts}
        return [(t, reach.get(id(t))) for t in self.stage.setup.tools]

    def _cleared(self, c, reach, z: float, floors, walls, left: dict) -> list:
        r = c.tool.tool.d / 2
        room = self.stock.buffer(2 * r + BEYOND, quad_segs=8).difference(self._taken(z)).difference(self._clamps(z))
        why = shapely.GeometryCollection([*floors, *walls])
        areas = [p for p in polygons(room) if p.dwithin(why, 0.02)]
        cut: dict = {}  # (its top, its bottom): the areas
        rest = left.get(z)
        for area in areas:
            work = area if rest is None else area.intersection(rest.buffer(2 * r, quad_segs=16))
            for p in polygons(work):
                if rest is not None and p.intersection(rest).buffer(-0.01).is_empty:
                    continue
                p = p.simplify(FINE)  # a thousand tiny edges make shapely's growing and shrinking slow, and now and then wrong
                middle = p.buffer(-r, quad_segs=_chords(r))
                if middle.is_empty or middle.area < 1e-3 and p.area > 4 * math.pi * r * r or self._holder_stops(reach, middle, z):
                    continue
                low = z if floors or not self._empty_under(p, z) else z - PAST
                # what the tool fits into and no more: FreeCAD goes round each ring by itself, through whatever is nearer to it
                # than the tool is wide
                fits = middle.buffer(r, quad_segs=_chords(r)).intersection(p).simplify(FINE / 2)
                cut.setdefault((self._start(p), low), []).extend(polygons(fits))
                self.done.append((fits.buffer(1e-3), z))
        whole = shapely.union_all(areas).intersection(self.stock) if areas else Polygon()
        gone = shapely.union_all([a for a, zz in self.done if zz <= z + 1e-9]) if self.done else Polygon()
        left[z] = whole.difference(gone.buffer(0.01))
        near = self.stock.buffer(6 * r, quad_segs=4)
        beside = shapely.union_all([self._clamps(z), self._taken(z)]).intersection(near)
        beside = tuple(map(self._rings, polygons(beside.difference(self.stock.buffer(0.01)).buffer(0.02))))
        return [op for (top, low), found in cut.items() for op in self._cut(c, found, z, top, low, beside)]

    def _holder_stops(self, reach, middle, z: float) -> bool:
        """Whether the route's reading has the tool's holder stop it above `z` somewhere its middle must go."""
        g = self.stage.grid
        x0, y0, x1, y1 = middle.bounds
        i0, i1 = max(int((x0 - g.x0) / g.h), 0), min(int((x1 - g.x0) / g.h) + 2, g.nx)
        j0, j1 = max(int((y0 - g.y0) / g.h), 0), min(int((y1 - g.y0) / g.h) + 2, g.ny)
        tip, free = reach.tip[j0:j1, i0:i1], reach.free[j0:j1, i0:i1]
        held = (tip > z + 2 * g.h) & (tip > free + 0.01)
        if not held.any():
            return False
        j, i = np.nonzero(held)
        inner = middle.buffer(-g.h)
        return bool(shapely.contains_xy(inner, g.x0 + (i + i0) * g.h, g.y0 + (j + j0) * g.h).any())

    def _cut(self, c, areas: list, z: float, top: float, low: float, beside: tuple) -> list:
        """The areas cleared from `top` to `low`, then gone round where they end at the part or at stock that stays."""
        name = f"{c.tool.name} to Z{low - self.origin[2]:.2f}"
        near = self._taken(z).buffer(0.02)
        walled = [a for a in areas if a.boundary.intersection(near).length > 0.05]
        passes: dict = {}  # how wide: the areas
        for a in areas:
            # FreeCAD finds no way into metal much thinner than the pass it is told to take
            wide = min(c.over, self._thick(a) - (c.leave if a in walled else 0.0))
            if wide > SLIVER:  # else the finishing pass takes it all
                passes.setdefault(round(max(wide, c.tool.tool.d / 100), 2), []).append(a)
        out = [self._op("rough", name, c, top, low, area=tuple(map(self._rings, found)), beside=beside, over=wide)
               for wide, found in passes.items()]
        if walled:
            out.append(self._op("finish", f"{name}, walls", c, top, low, area=tuple(map(self._rings, walled))))
        return out

    def _thick(self, area) -> float:
        """How wide the stock in `area` is where it is widest."""
        metal = [shapely.maximum_inscribed_circle(p, tolerance=0.01).length for p in polygons(area.intersection(self.stock))]
        return 2 * max(metal, default=0.0)

    # --- chamfers ---------------------------------------------------------------------------------------------------

    def _chamfers(self, c) -> list:
        """The sloped edges the chamfer mill of `c` has the slope of, those of one height one operation."""
        t = c.tool.tool
        spread = _spread(t)
        metal: dict = {}  # foot: what of the part is over it
        found: dict = {}  # (foot, top, dip): faces
        for i in list(self.unplanned):
            if not self._sloped(i, t):
                continue
            z = self.faces[i][:, :, 2]
            foot, top = (round(float(v), 3) for v in (z.min(), z.max()))
            if foot not in metal:
                metal[foot] = polygons(self._over(foot + 1e-3).simplify(FINE / 2))
            dip = self._dip(metal[foot], i, foot, top, t, spread)
            if dip is None:
                self.unplanned[i] = NO_ROOM
            else:
                del self.unplanned[i]
                found.setdefault((foot, top, dip), []).append(i)
        out = []
        for (foot, top, dip), faces in sorted(found.items(), key=lambda f: -f[0][1]):
            sharp = [self._feet(p, faces) for p in metal[foot]]
            area = [(self._rings(p, 0.0), tuple(on.tolist() for on in rings)) for p, rings in zip(metal[foot], sharp)
                    if any(on.any() for on in rings)]
            out.append(self._op("chamfer", f"{t.name}, chamfers to Z{foot - self.origin[2]:.2f}", c, top, foot - dip,
                                area=tuple(a for a, _ in area), sharp=tuple(s for _, s in area), width=(top - foot) * spread))
        return out

    def _sloped(self, i: int, t) -> bool:
        """Whether the face `i` is a chamfer of the slope of the chamfer mill `t`, and no higher than its cone."""
        n = self.facing[i] @ self.stage.turn[2]
        return bool(np.abs(n - math.sin(math.atan(_spread(t)))).max() <= 1e-3 and np.ptp(self.faces[i][:, :, 2]) <= t.point + 1e-3)

    def _feet(self, p, faces: list) -> list:
        """Which edges of each ring of the polygon `p` are the feet of the slopes `faces`."""
        slope = self._seen(faces)
        rings = [np.asarray(ring.coords) for ring in (p.exterior, *p.interiors)]
        return [shapely.dwithin(shapely.points((at[:-1] + at[1:]) / 2), slope, 0.01) for at in rings]

    def _dip(self, metal: list, i: int, foot: float, top: float, t, spread: float) -> float | None:
        """How far below its foot the cone's tip goes to cut the chamfer `i`; None where the cone meets the part or a clamp."""
        feet = [LineString(s) for p in metal for ring, on in zip((p.exterior, *p.interiors), self._feet(p, [i]))
                for s in np.stack([np.asarray(ring.coords)[:-1], np.asarray(ring.coords)[1:]], axis=1)[on]]
        if not feet:
            return None
        whole, foots = shapely.union_all(metal), shapely.line_merge(shapely.union_all(feet))
        for dip in (d for d in DIPS if d + top - foot <= t.point + 1e-6):
            out = t.tip / 2 + dip * spread
            way = whole.buffer(out, quad_segs=32).boundary.intersection(
                foots.buffer(out + 0.01, quad_segs=32, cap_style="flat"))  # it stops square to an open edge's ends
            if self._cone_clears(way, foot - dip, top, t, spread):
                return dip
        return None

    def _cone_clears(self, way, tip: float, top: float, t, spread: float) -> bool:
        """Whether the cone clears the part and the clamps all along `way`, its tip at the height `tip`."""
        if way.is_empty:
            return False
        for z in np.linspace(tip, top, 9):
            r = t.tip / 2 + (z - tip) * spread
            if way.distance(self._over(z + 1e-3)) < r - 0.01 or way.distance(self._clamps(z)) < r:
                return False
        return True

    # --- curves -----------------------------------------------------------------------------------------------------

    def _curves(self, c) -> list:
        """The curved faces the ball mill of `c` runs over, along X and then along Y: ridges stay between passes up a steep side, and
        what is steep one way is not the other."""
        t = c.tool.tool
        r = t.d / 2
        found: dict = {}  # (how far past their edges, how deep the tip goes): faces
        for i in (i for i in self.curves if i in self.unplanned):
            tris, seen = self.faces[i], self._seen([i])
            middles = tris.mean(axis=1)[:, :2] + r * normals(tris)[:, :2]  # the ball's, where it touches each triangle
            past = r if shapely.distance(shapely.points(middles), seen).max() > 0.01 else 0.0
            low = max(float(tris[:, :, 2].min()) - past, self.floor)
            if seen.dwithin(self._clamps(low), past + r):
                self.unplanned[i] = CLAMPED
                continue
            del self.unplanned[i]
            found.setdefault((past, round(low, 3)), []).append(i)
        out = []
        for (past, low), faces in found.items():
            spots = tuple(tuple((self._spot(i) - self.origin).tolist()) for i in faces)
            out += [self._op("curve", f"{t.name}, curves down to Z{low - self.origin[2]:.2f} along {way}", c, self.top, low, spots=spots,
                             past=past, turned=turned) for way, turned in (("X", 0.0), ("Y", 90.0))]
        return out

    def _spot(self, i: int) -> np.ndarray:
        """The middle of the face's biggest triangle."""
        tris = self.faces[i]
        return tris[np.linalg.norm(np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0]), axis=1).argmax()].mean(axis=0)

    def solids(self) -> tuple:
        """The finished part's bodies as `CamProgram` takes them."""
        turn, out = self.stage.turn, []
        for n, body in enumerate(self.run.piece.bodies):
            rows = np.column_stack([turn @ body.turn, turn @ body.shift - self.origin])
            out.append((step_bytes([(body.node.local_body.shape, f"body{n}")], f"body{n}").decode(), rows.tolist()))
        return tuple(out)

    def _empty_under(self, area, z: float) -> bool:
        low = z - PAST
        return low - CLEAR > self._table(area) and area.intersection(self._over(low)).area \
            - area.intersection(self._over(z + 1e-3)).area < 1e-3

    def _table(self, area) -> float:
        g = self.stage.grid
        j, i = np.nonzero(np.isfinite(self.stage.fixed))
        inside = shapely.contains_xy(area, g.x0 + i * g.h, g.y0 + j * g.h)
        return float(self.stage.fixed[j[inside], i[inside]].max(initial=-math.inf))

    def _rings(self, polygon, within: float = FINE) -> tuple:
        o = self.origin[:2]
        polygon = polygon.simplify(within) if within else polygon
        rings = [np.asarray(ring.coords)[:-1] - o for ring in (polygon.exterior, *polygon.interiors)]
        return rings[0].tolist(), [ring.tolist() for ring in rings[1:]]

    def _op(self, kind: str, name: str, c, top: float, bottom: float, **where) -> Operation:
        o = self.origin[2]
        return Operation(kind, name, 0, top - o, bottom - o, **where)

    def _holes(self, c) -> list:
        t, turn = c.tool.tool, self.stage.turn
        out: dict = {}
        for b in self.bores:
            size, by = (b.d, b.drilled) if t.kind == "drill" else (b.thread, b.tapped)
            if by != self.name or size is None or abs(t.d - size) > SAME:
                continue
            ends = np.array([b.at, b.at + b.depth * b.way]) @ turn.T
            mouth, end = ends if ends[0, 2] > ends[1, 2] else ends[::-1]
            top = self._start(Point(mouth[:2]).buffer(b.d / 2 - 0.05))
            if t.kind == "drill":
                low = end[2] - CONE * t.d - (PAST if b.through else 0.0)  # its full width reaches the end
            else:
                low = end[2] - 2 * c.pitch if b.through else mouth[2] - min(b.thread_depth, b.depth)
            out.setdefault((round(top, 4), round(low, 4)), []).append((mouth[:2] - self.origin[:2]).tolist())
        said = "threads" if t.kind == "tap" else "holes"
        return [self._op(t.kind, f"{t.name}, {len(at)} {said} to Z{low - self.origin[2]:.2f}", c, top, low, at=tuple(map(tuple, at)))
                for (top, low), at in out.items()]


def _spread(t) -> float:
    """How much wider the cone of the chamfer mill `t` gets with height."""
    return (t.d - t.tip) / 2 / t.point


def plan_setup(run, k: int, fine: list, way: list, cuts: dict, control, zero: str) -> SetupPlan:
    """The files of setup `k`: one, or one for each tool in turn where the control changes none."""
    p = Planner(run, k, fine, way, cuts, control, zero)
    numbers: dict = {}
    for t in (t for s in run.route.setups for t in s.tools):  # a tool keeps its number from file to file
        numbers.setdefault(id(t), len(numbers) + 1)
    steps = [(c, replace(op, tool=numbers[id(c.tool)])) for c, op in p.operations()]
    o = p.origin
    stock = ([(((np.asarray(q.exterior.coords)[:-1] - o[:2]).tolist()), []) for q in polygons(p.stock)],
             min(p.floor, p.top - 1e-3) - o[2], p.top - o[2])
    plan = SetupPlan(p.stage, o, p.zero, p.safe - o[2], stock, unplanned=p.unplanned,
                     numbers={numbers[id(c.tool)]: c for c, _ in steps})
    groups: list = []
    for c, op in steps:
        if not groups or (not control.changes and groups[-1][0] is not c):
            groups.append((c, []))
        groups[-1][1].append(op)
    for n, (c, ops) in enumerate(groups, 1):
        name = p.name if control.changes else f"{p.name}-{n}-{c.tool.name}"
        plan.programs.append(CamProgram("".join(ch if ch.isalnum() else "-" for ch in name).lower(), tuple(ops), (p.zero,),
                                        p.solids() if any(op.kind == "curve" for op in ops) else ()))
    return plan


def cam_tool(number: int, c) -> CamTool:
    t = c.tool.tool
    slopes = t.kind == "mill" and t.point > 0
    angle = math.degrees(2 * math.atan((t.d - t.tip) / 2 / t.point)) if slopes else 0.0
    return CamTool(number, t.name, "chamfer" if slopes else "ball" if t.ball else t.kind, t.d, t.flute, t.out,
                   c.rpm, c.feed, c.plunge, c.down, c.over, c.leave, c.finish, c.peck, c.pitch, angle, t.tip)


__all__ = ["CONE", "CODE", "SetupPlan", "cam_tool", "faces_finely", "facing", "normals", "plan_setup", "polygons"]
