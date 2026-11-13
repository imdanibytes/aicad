"""The bend order on a press brake (spec 2026-10-28 §4): which order makes a sheet part's bends, and which punch each
one needs, read off its flat pattern (`aicad.processes.sheet.kernel.unfold`) against the tools of `aicad.processes.sheet.sheet_rules`.

**The part's states.** The flat is split by its bend zones into panels; panels and bends make a tree from the largest
panel. A state is the set of bends made: each panel is laid out in 3D by folding it about the middle line of each made
bend between it and the root (a sharp fold, which the tools are buffered by the thickness for), up toward the viewer
for an up bend.

**A bend on the brake.** Air bending: the bend's line on the punch's tip, its inside toward the punch, both sides
rising half its angle at the end of the stroke. In its section (s across, h up from the tip, z along the bend from its
line's start) stand the punch (over the bend's own length: sectional tooling), the ram above it, the die and the bed
under it (over the brake's whole length). A panel collides when its share within a tool's z span, mapped into the
section, meets the tool's section, the tools grown by half the thickness (the flat is the sheet's mid-plane, as near
as this model reads it) and each panel next to the bend less a band of r + t + 1mm along it, where it rests on the
tip. Each punch is tried both ways round (the part turned end for end). A hem (over 135deg) is made on a flattening
tool after an acute bend: it takes its place in the order but is not checked against these punches.

**The search.** Depth first over the bends not made, the outermost first (a bend whose far side holds no bend still
to make) and the shorter first, each with the first punch of `tooling` that clears; a state that failed is
remembered. `plan` returns the order found, or the furthest it got and what stopped it. Pure Python (shapely)."""
import math
from dataclasses import dataclass, field

import numpy as np

from aicad.processes.sheet import sheet_rules as rules

HEM_ANGLE = 135.0  # deg: over this a bend is a hem, made on a flattening tool
BAND = 1.0  # mm, past r + t: the strip of each panel next to the bend that rests on the punch's tip
GROW = 0.05  # mm, past half the thickness: the tools' clearance


@dataclass(frozen=True)
class BendStep:
    """One bend in the order: the flat's `Bend`, the `punch` it takes ("straight", "gooseneck", or "hem": a
    flattening tool), whether the part is turned end for end on the punch (`turned`), and its bending `force` (N)."""

    bend: object
    punch: str
    turned: bool
    force: float


@dataclass
class BendPlan:
    """A part's bend order: `steps` in order (None when no order makes every bend), `reason` why not (None when one
    does, or when the flat cannot be read: then `readable` is False), and `blocked` the bend no state reached made,
    with `hits` what it met (`(what of the part, the tool)`)."""

    steps: list | None
    reason: str | None = None
    blocked: object = None
    hits: list = field(default_factory=list)
    readable: bool = True


def _rotation(axis, angle: float) -> np.ndarray:
    k = np.asarray(axis, float)
    k = k / np.linalg.norm(k)
    kx = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3) + math.sin(angle) * kx + (1 - math.cos(angle)) * (kx @ kx)


class _Model:
    """The flat's panels, the bends between them and the tree from the largest panel."""

    def __init__(self, flat):
        import shapely
        from shapely.geometry import LineString, Polygon

        self.flat = flat
        self.t = flat.thickness
        zones = []
        for b in flat.bends:
            (a0, a1), (b0, b1) = b.zone
            zones.append(Polygon([a0, a1, b1, b0]).buffer(0))
        cut = shapely.unary_union([z.buffer(1e-4) for z in zones]) if zones else None
        rest = flat.polygon.difference(cut) if cut is not None else flat.polygon
        pieces = [g for g in (rest.geoms if hasattr(rest, "geoms") else [rest]) if g.area > 1e-3]
        self.panels = pieces
        self.root = max(range(len(pieces)), key=lambda i: pieces[i].area) if pieces else None
        self.ok = self.root is not None
        self.reason = None if self.ok else "the flat has no panel"
        # each bend: the panel on each of its tangent lines
        sides = []
        for i, b in enumerate(flat.bends):
            got = []
            for line in b.zone:
                ls = LineString(line)
                near = [j for j, p in enumerate(pieces) if p.buffer(5e-4).intersection(ls).length > 0.25 * ls.length]
                got.append(near[0] if len(near) == 1 else None)
            if None in got or got[0] == got[1]:
                self.ok, self.reason = False, f"bend {i + 1}'s two sides are not two panels of the flat"
            sides.append(got)
        self.sides = sides
        if not self.ok:
            return
        # the tree: parent bend of each panel
        self.parent = {self.root: None}  # panel -> (bend, parent panel)
        queue = [self.root]
        while queue:
            p = queue.pop(0)
            for i, (s0, s1) in enumerate(sides):
                for here, there in ((s0, s1), (s1, s0)):
                    if here == p and there not in self.parent:
                        self.parent[there] = (i, p)
                        queue.append(there)
        if len(self.parent) != len(pieces):
            self.ok, self.reason = False, "some panels of the flat join the rest through no bend"
            return
        # each bend: its parent side, its child side, the child's direction off the line (2D)
        self.child = {}
        for p, link in self.parent.items():
            if link is not None:
                self.child[link[0]] = p
        self.below = {i: self._subtree(self.child[i]) for i in self.child}

    def _subtree(self, panel) -> set:
        out, stack = {panel}, [panel]
        while stack:
            p = stack.pop()
            for q, link in self.parent.items():
                if link is not None and link[1] == p and q not in out:
                    out.add(q)
                    stack.append(q)
        return out

    def bend_axis(self, i):
        """`(point, direction, child way)` of bend `i`'s middle line in the flat (3D, z = 0), the child way the
        in-plane unit vector from the line toward the child's side."""
        b = self.flat.bends[i]
        a, c = (np.array([*p, 0.0]) for p in b.line)
        d = (c - a) / np.linalg.norm(c - a)
        w = np.array([-d[1], d[0], 0.0])
        child = self.panels[self.child[i]].representative_point()
        if float((np.array([child.x, child.y, 0.0]) - a) @ w) < 0:
            w = -w
        return a, d, w

    def transforms(self, done: set) -> dict:
        """Each panel's `(R, o)` (3D, x' = R x + o) with the bends in `done` made."""
        out = {self.root: (np.eye(3), np.zeros(3))}
        order = [self.root]
        i = 0
        while i < len(order):
            p = order[i]
            i += 1
            for q, link in self.parent.items():
                if link is None or link[1] != p:
                    continue
                r, o = out[p]
                b = link[0]
                if b in done:
                    a, d, w = self.bend_axis(b)
                    bend = self.flat.bends[b]
                    theta = math.radians(bend.angle) * (1 if bend.up else -1)
                    rot = _rotation(np.cross(w, np.array([0.0, 0.0, 1.0])), theta)
                    # about the line through a: x -> rot (x - a) + a, then the parent's
                    r2 = r @ rot
                    o2 = r @ (a - rot @ a) + o
                    out[q] = (r2, o2)
                else:
                    out[q] = (r, o)
                order.append(q)
        return out

    def name(self, panel) -> str:
        link = self.parent.get(panel)
        if link is None:
            return "the part's main panel"
        f = self.flat.bends[link[0]].flange
        return f"the leg of {f}" if f is not None else f"the panel past bend {link[0] + 1}"


def _section_tools(t: float, length: float):
    """`[(name, polygon in (s, h), z span or None for the brake's length)]`: the ram, the die's two shoulders and the
    bed, the punches added per punch."""
    from shapely.geometry import box

    w, h = rules.DIE
    v = rules.die_v(t)
    big = 1e5
    return [("the ram", box(-rules.RAM_WIDTH / 2, rules.PUNCH_HEIGHT + t / 2, rules.RAM_WIDTH / 2, big), None),
            ("the die", box(v / 2, -h - t / 2, w / 2, -t / 2), None),
            ("the die", box(-w / 2, -h - t / 2, -v / 2, -t / 2), None),
            ("the bed", box(-rules.BED_WIDTH / 2, -big, rules.BED_WIDTH / 2, -h - t / 2), None)]


def _punch(name: str, t: float, turned: bool):
    from shapely.geometry import Polygon

    pts = [((-s if turned else s), hh + t / 2) for s, hh in rules.PUNCHES[name]]
    return Polygon(pts).buffer(0)


def _hits(model: _Model, done: set, i: int, punch: str, turned: bool) -> list:
    """What bending `i` (the bends in `done` made) with `punch` meets: `[(what of the part, the tool)]`."""
    from shapely import affinity
    from shapely.geometry import MultiPoint, Polygon

    flat = model.flat
    t = model.t
    bend = flat.bends[i]
    after = model.transforms(done | {i})
    parent = model.parent[model.child[i]][1]
    r_p, o_p = after[parent]
    a, d, w = model.bend_axis(i)
    m3 = r_p @ a + o_p
    d3 = r_p @ d
    n3 = r_p @ np.array([0.0, 0.0, 1.0])
    h_dir = n3 if bend.up else -n3
    s_dir = np.cross(h_dir, d3)
    s_w = 1.0 if float((r_p @ w) @ s_dir) > 0 else -1.0
    alpha = -s_w * math.radians(bend.angle) / 2
    ca, sa = math.cos(alpha), math.sin(alpha)
    z1 = bend.length
    grow = t / 2 + GROW
    tools = [(name, poly.buffer(grow), span) for name, poly, span in _section_tools(t, z1)]
    tools.append((f"the {punch} punch", _punch(punch, t, turned).buffer(grow), (0.0, z1)))
    near = {parent, model.child[i]}
    band = bend.radius + t + BAND
    (za0, za1), (zb0, zb1) = bend.zone
    zone = Polygon([za0, za1, zb1, zb0]).buffer(band)
    out = []
    for p, piece in enumerate(model.panels):
        if p in near:
            piece = piece.difference(zone)
            if piece.is_empty:
                continue
        r, o = after[p]
        # the affine map from the flat (x, y) to (s, h, z): 3D = r (x, y, 0) + o, then into the section and turned
        cols = []
        for e in (np.array([1.0, 0.0, 0.0]), np.array([0.0, 1.0, 0.0])):
            cols.append(r @ e)
        base = o - m3

        def sec(vec):
            s, hh, z = float(vec @ s_dir), float(vec @ h_dir), float(vec @ d3)
            return (ca * s - sa * hh, sa * s + ca * hh, z)

        ex, ey, e0 = sec(cols[0]), sec(cols[1]), sec(base)
        for name, tool, span in tools:
            shape = piece
            if span is not None:
                gz = (ex[2], ey[2])
                if abs(gz[0]) + abs(gz[1]) < 1e-9:
                    if not span[0] - 1e-6 <= e0[2] <= span[1] + 1e-6:
                        continue
                else:
                    shape = _slab(piece, gz, e0[2], span)
                    if shape.is_empty:
                        continue
            matrix = [ex[0], ey[0], ex[1], ey[1], e0[0], e0[1]]
            det = ex[0] * ey[1] - ey[0] * ex[1]
            if abs(det) > 1e-9:
                image = affinity.affine_transform(shape, matrix)
            else:
                pts = []
                for g in (shape.geoms if hasattr(shape, "geoms") else [shape]):
                    pts += list(g.exterior.coords)
                image = affinity.affine_transform(MultiPoint(pts), matrix).convex_hull
            if image.intersects(tool):
                hit = image.intersection(tool)
                if hit.area > 1e-6 or hit.length > 1e-6 or not hit.is_empty:
                    out.append((model.name(p), name))
                    break
    return out


def _slab(piece, gz, z0: float, span):
    """The part of `piece` (flat coordinates) whose z (`gz · (x, y) + z0`) lies in `span`."""
    from shapely.geometry import Polygon

    gx, gy = gz
    norm = math.hypot(gx, gy)
    ux, uy = gx / norm, gy / norm  # z grows along (ux, uy) at `norm` per mm
    px, py = -uy, ux
    minx, miny, maxx, maxy = piece.bounds
    far = 2 * (abs(maxx) + abs(maxy) + abs(minx) + abs(miny)) + 10
    lo = (span[0] - z0) / norm
    hi = (span[1] - z0) / norm
    strip = Polygon([(ux * lo + px * far, uy * lo + py * far), (ux * hi + px * far, uy * hi + py * far),
                     (ux * hi - px * far, uy * hi - py * far), (ux * lo - px * far, uy * lo - py * far)])
    return piece.intersection(strip)


def plan(flat, tooling=rules.PUNCH_NAMES, material: str | None = None) -> BendPlan:
    """The bend order of `flat` with the punches `tooling` (the module's docstring)."""
    if not flat.bends:
        return BendPlan([])
    model = _Model(flat)
    if not model.ok:
        return BendPlan(None, f"the bend order is not read: {model.reason}", readable=False)
    t = flat.thickness
    n = len(flat.bends)
    failed: set = set()
    best = {"done": [], "hits": [], "blocked": None}

    def outermost(i, done) -> bool:
        return not any(j not in done and j != i and model.child.get(j) in model.below[i] for j in range(n))

    def search(done: list):
        key = frozenset(done)
        if len(done) == n:
            return []
        if key in failed:
            return None
        rest = [i for i in range(n) if i not in key]
        rest.sort(key=lambda i: (not outermost(i, key), flat.bends[i].angle > HEM_ANGLE, flat.bends[i].length))
        for i in rest:
            bend = flat.bends[i]
            force = rules.bend_force(bend.length, t, material)
            if bend.angle > HEM_ANGLE:
                tail = search(done + [i])
                if tail is not None:
                    return [BendStep(bend, "hem", False, force)] + tail
                continue
            chosen, hits = None, []
            for punch in tooling:
                for turned in (False, True):
                    got = _hits(model, set(key), i, punch, turned)
                    if not got:
                        chosen = (punch, turned)
                        break
                    hits = got
                if chosen:
                    break
            if chosen is None:
                if best["blocked"] is None or len(done) > len(best["done"]):
                    best.update(done=list(done), hits=hits, blocked=bend)
                continue
            tail = search(done + [i])
            if tail is not None:
                return [BendStep(bend, chosen[0], chosen[1], force)] + tail
        failed.add(key)
        return None

    steps = search([])
    if steps is not None:
        return BendPlan(steps)
    blocked = best["blocked"]
    hits = best["hits"]
    what = "; ".join(f"{a} meets {b}" for a, b in hits[:3]) or "every order runs into the tools"
    name = f"{blocked.flange}'s bend" if blocked is not None and blocked.flange is not None else "a bend"
    return BendPlan(None, f"no order makes every bend with {', '.join(tooling)}: {name} is made in no state "
                      f"({len(best['done'])} of {n} bends before it): {what}", blocked, hits)
