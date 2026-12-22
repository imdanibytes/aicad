"""The assembly drawing (M9 spec §12): the assembly as built in an isometric view, a balloon on each BOM row with a
part in view, and the BOM table above the title block, continued on further sheets when it is too tall. Kernel.

- **The view:** the placed bodies (`Built.body`, world) of the root or the node at `path`, tools and cables and belts
  left out (`build_order._is_last`, as the exploded views leave them out), seen along `drawing_views.VIEWS["iso"]`
  (from +X -Y +Z, Z up: the part drawings' iso), no hidden lines (ISO 128-30: a pictorial). Each body is copied and
  meshed once (`MESH_OF` of the assembly's diagonal: the build's own shapes keep their triangulations), and all of
  them go through one `HLRBRep_PolyAlgo` run, as one compound: a 200-body assembly's exact HLR is too slow for the
  pack. Its segments are joined into polylines (`_chains`), and the view is labelled `Iso (approximate: polygonal
  HLR)`, with its scale.
- **The anchors:** the same meshes' triangles rasterised along the same projection by `render`'s z-buffer
  (`render._rasterise`, `PIXEL` sheet mm a pixel), each pixel keeping its body; each body's visible pixel deepest
  inside its own outline (`render.deepest_spots`, the placement of `render --labels` and `--steps`), in BOM order.
  A row's balloon points at its first instance in tree order with a spot (`MIN_DEPTH` px inside, `MIN_PIXELS`
  seen), and only that instance keeps the later balloons' spots clear. A row with bodies in view and
  no spot is noted `not visible: P12, B03`. A fastener has no body, so it is in the table only; a body with no BOM
  row (a part the BOM lists under no kind) is drawn, never ballooned.
- **The balloons** (ISO 6433): circles `BALLOON` mm across with the row's id (`P07`, `B12`), their centres on a ring
  `RING` mm outside the view's box (the box grown by a circle: straight sides, round corners; clipped to the view's
  region, or the whole region when that ring has no room for them all, `ring_for`), each first at the
  ring's point nearest its anchor (a ray from the view's centre gave leaders twice as long across a wide view), then
  spread along it to `PITCH` apart in that order round the ring (isotonic regression, `_spread`); two leaders that
  still cross swap balloons (`_uncross`: each swap shortens the leaders, so it ends). A leader is a thin line from a
  dot on the part (`Symbol("dot")`) to its balloon's circle.
- **The BOM table** (ISO 7573) above the title block and as wide: item (the BOM id), designation, qty (with its unit
  unless `each`), material or standard (a fastener's ISO number) and note, each cut to its cell with `…`. Its
  heading is at the bottom, on the title block, and the items go up from it (ISO 7573 §4: a list above the title
  block reads upward). The rows are `bom_build`'s, in its order (spec §12, Principle 1: identity only through the
  BOM API); for a `path`, the rows with a part under it, each `each` row's qty the count of its members under it
  (`_rows_under`; any other row's stays the machine's, said in a note). A table too tall for the sheet goes on in
  the same place on further sheets, each headed `BOM continued`, with no view.
- **The sheet and scale** (`choose`): the first of 1:1, 1:2, 1:5 on A4 then A3 (`STEPS_SMALL`), then A2 at the
  largest ISO 5455 scale, on which the view, its ring and its label fit beside or above the table's first sheet (when
  none holds the ring, the largest scale at which the view alone fits); `sheet=` keeps to that sheet (at the largest
  scale that fits there), `scale=` to that scale (on the first sheet that holds it; refused when none does).
- **The title block:** title `<name> assembly`, number `<root>-ASM` (`<root>-ASM-<path under the root>` for a
  `path`: `router-ASM-x.z`, and two instances of one design get two numbers), the part
  field the drawn node's path and its count of BOM rows, the mass of its bodies (`kernel.mass`), revision and
  `aicad <version>` as a part drawing's (`kernel.drawing.revision`)."""
import math

import numpy as np
from OCP.BRepBuilderAPI import BRepBuilderAPI_Copy
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.HLRBRep import HLRBRep_PolyAlgo, HLRBRep_PolyHLRToShape

from aicad.drawing import sheet as sheets
from aicad.drawing.decl import refused
from aicad.drawing.place import isotonic
from aicad.fab.bom import none_in_model, none_line
from aicad.drawing.model import (
    Arc,
    PlacedView,
    Poly,
    Seg,
    Sheet,
    Symbol,
    Text,
    View2D,
    box_of,
    canonical,
    moved,
)
from aicad.drawing.sheet import PAD, SMALL, TEXT, TITLE_H, TITLE_W
from aicad.drawing.kernel.drawing_views import (
    APPROXIMATE,
    VIEWS,
    _edges,
    _prim,
    _projector,
    view_axes,
)
from aicad.core.graph import walk as _walk

PIXEL = 0.2  # sheet mm a z-buffer pixel covers
MIN_DEPTH = 4  # px: an anchor lies this far inside its part's outline (0.8 sheet mm), on at least
MIN_PIXELS = 12  # visible pixels of it
MAX_PIXELS = 3000  # the z-buffer's longer side at most (px)
MESH_OF = 4e-4  # the meshes' deflection, of the assembly's bounding diagonal
BALLOON = 8.0  # mm across (ISO 6433: a circle of narrow continuous line)
PITCH = 9.5  # mm between balloon centres along the ring
RING = 12.0  # mm from the view's box to the balloon centres
LABEL_H = TEXT + 3.0  # mm the view's label takes above it
DOT = 1.0  # mm across, a leader's dot on its part
ROW_H, HEAD_H = 5.0, 7.0  # mm: a table row, its heading
# ISO 7573's columns: (caption, width mm), 180mm in all, the title block's width
COLUMNS = (("Item", 14.0), ("Designation", 60.0), ("Qty", 18.0), ("Material / standard", 36.0), ("Note", 52.0))
CONTINUED = "BOM continued"
STEPS_SMALL = ((1, 1), (1, 2), (1, 5))
_ISO_STD = ("ISO", "DIN", "EN")


# --- the bodies ----------------------------------------------------------------------------------------------------


def find_node(result, path: str | None):
    """The evaluated node drawn: the root, or the one at `path` (full or under the root's name), refused when none."""
    root = result.built
    if path is None or path == root.part.path:
        return root
    full = path if path.split(".")[0] == root.part.path else f"{root.part.path}.{path}"
    node = next((n for n in _walk(root) if n.part.path == full), None)
    if node is None:
        raise refused(f"{path} is no part of this model: an assembly drawing is of the root or one of its "
                      f"assemblies", path)
    return node


def view_bodies(node) -> list:
    """`[(node, TaggedShape)]`: every placed body under `node` in tree order, tools and cables and belts (and their
    subtrees) left out."""
    from aicad.kernel.build_order import _is_last

    out = [(node, node.body)] if node.body is not None else []
    for child in node.children.values():
        if child.part.kind != "tool" and not _is_last(child.part):
            out += view_bodies(child)
    return out


def row_for(bom, path: str):
    """The BOM row of the part at `path`, or of its nearest ancestor with one (a bought part's own sub-bodies)."""
    while path:
        row = bom.row_of.get(path)
        if row is not None:
            return row
        path = path.rpartition(".")[0]
    return None


def _meshed(bodies) -> list:
    """Each body's shape copied (its triangulation dropped) and meshed at `MESH_OF` of the bodies' diagonal."""
    from aicad.kernel.render_scene import _union_bounds

    shapes = [body.shape for _, body in bodies]
    box = _union_bounds(shapes)
    deflection = max(float(np.linalg.norm(np.subtract(box[3:], box[:3]))) * MESH_OF, 1e-3)
    out = []
    for s in shapes:
        copy = BRepBuilderAPI_Copy(s, True, False).Shape()
        BRepMesh_IncrementalMesh(copy, deflection, False, 0.35, False)
        out.append(copy)
    return out


# --- the view ------------------------------------------------------------------------------------------------------


def _key(p) -> tuple:
    return (round(p[0], 6), round(p[1], 6))


def _chains(segs, kind: str) -> list:
    """Segments joined end to end into polylines where exactly two meet at a point (the rest stay segments)."""
    ends: dict = {}
    for i, s in enumerate(segs):
        for p in (s.a, s.b):
            ends.setdefault(_key(p), []).append(i)
    used = [False] * len(segs)
    out = []

    def other(i, p):
        s = segs[i]
        return s.b if _key(s.a) == _key(p) else s.a

    def grow(i, p, pts):
        while True:
            nxt = [j for j in ends[_key(p)] if not used[j]]
            if len(ends[_key(p)]) != 2 or not nxt:
                return
            j = nxt[0]
            used[j] = True
            p = other(j, p)
            pts.append(p)

    for i, s in enumerate(segs):
        if used[i]:
            continue
        used[i] = True
        fwd, back = [s.a, s.b], [s.a]
        grow(i, s.b, fwd)
        grow(i, s.a, back)
        pts = back[::-1][:-1] + fwd
        out.append(Seg(pts[0], pts[1], kind) if len(pts) == 2 else Poly(tuple(pts), kind))
    return out


def iso_view(shapes) -> View2D:
    """The meshed `shapes` as one compound through `HLRBRep_PolyAlgo` along the iso: the visible sharp edges and
    silhouettes, joined into polylines, labelled approximate."""
    from OCP.BRep import BRep_Builder
    from OCP.TopoDS import TopoDS_Compound

    comp = TopoDS_Compound()
    builder = BRep_Builder()
    builder.MakeCompound(comp)
    for s in shapes:
        builder.Add(comp, s)
    algo = HLRBRep_PolyAlgo()
    algo.Load(comp)
    algo.Projector(_projector(*VIEWS["iso"]))
    algo.Update()
    h = HLRBRep_PolyHLRToShape()
    h.Update(algo)
    prims = []
    for kind, compound in (("visible", h.VCompound()), ("outline", h.OutLineVCompound())):
        got = [p for p in (_prim(e, kind) for e in _edges(compound)) if p is not None]
        prims += _chains([p for p in got if isinstance(p, Seg)], kind) + [p for p in got if not isinstance(p, Seg)]
    return View2D.of("iso", prims, APPROXIMATE, approximate=True)


def zbuffer(shapes, box, k: float):
    """`(groups, x0, y1, pixel)`: `shapes`' triangles rasterised along the iso over the view's `box` (model mm), a
    pixel `PIXEL / k` model mm, each pixel the index of the shape it shows (-1 none); `(x0, y1)` the box's upper
    left in view coordinates."""
    from aicad.kernel.faces import faces_of
    from aicad.kernel.render import _rasterise
    from aicad.kernel.render_scene import _triangles

    right, up, toward = view_axes(*VIEWS["iso"])
    pixel = max(PIXEL / k, max(box[2] - box[0], box[3] - box[1]) / MAX_PIXELS)
    x0, y1 = box[0] - 2 * pixel, box[3] + 2 * pixel
    w = math.ceil((box[2] - box[0]) / pixel) + 4
    h = math.ceil((box[3] - box[1]) / pixel) + 4
    verts, tris, owner, base = [], [], [], 0
    for i, s in enumerate(shapes):
        for face in faces_of(s):
            mesh = _triangles(face)
            if mesh is None:
                continue
            nodes, idx = mesh
            verts.append(nodes)
            tris.append(idx + base)
            owner.append(np.full(len(idx), i))
            base += len(nodes)
    if not tris:
        return np.full((h, w), -1), x0, y1, pixel
    v, t, owner = np.concatenate(verts), np.concatenate(tris), np.concatenate(owner)
    n = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
    front = np.nonzero(n @ toward > 0)[0]
    px, py, pz = (v @ right - x0) / pixel, (y1 - v @ up) / pixel, -(v @ toward)
    _, tbuf = _rasterise(px, py, pz, t[front], w, h)
    groups = np.where(tbuf >= 0, owner[front][np.maximum(tbuf, 0)], -1)
    return groups.reshape(h, w), x0, y1, pixel


def anchors(rows, bodies, groups, x0, y1, pixel, gap_px: int) -> tuple[dict, list]:
    """`({row id: (x, y) view mm}, [ids not visible])`: each row's first instance with a spot (`deepest_spots`), and
    the rows with bodies in view and none."""
    from aicad.kernel.render import deepest_spots

    by_row: dict = {}
    for i, (row, _) in enumerate(bodies):
        if row is not None:  # a body with no BOM row is drawn, never ballooned
            by_row.setdefault(row.id, []).append(i)
    order = [r for r in rows if r.id in by_row]
    # each row's instances are one entry's alternatives: only the instance its balloon points at keeps its spot
    found = deepest_spots(groups, [tuple(by_row[r.id]) for r in order], gap_px, MIN_PIXELS, MIN_DEPTH)
    got, hidden = {}, []
    for r, spot in zip(order, found):
        if spot is None:
            hidden.append(r.id)
        else:
            got[r.id] = (x0 + (spot[0] + 0.5) * pixel, y1 - (spot[1] + 0.5) * pixel)
    return got, hidden


# --- the balloons --------------------------------------------------------------------------------------------------


class Ring:
    """The balloons' ring: the box `(x0, y0, x1, y1)` grown by `r` (straight sides, quarter-circle corners), walked
    counter-clockwise by arc length from the middle of its right side."""

    def __init__(self, box, r: float):
        self.box, self.r = box, r
        w, h = box[2] - box[0], box[3] - box[1]
        q = math.pi * r / 2
        # (length, kind, data): kind "line" from a point along a unit direction, "arc" about a corner from an angle
        x0, y0, x1, y1 = box
        cy = (y0 + y1) / 2
        self.parts = [
            (h / 2, "line", ((x1 + r, cy), (0, 1))),
            (q, "arc", ((x1, y1), 0.0)),
            (w, "line", ((x1, y1 + r), (-1, 0))),
            (q, "arc", ((x0, y1), 90.0)),
            (h, "line", ((x0 - r, y1), (0, -1))),
            (q, "arc", ((x0, y0), 180.0)),
            (w, "line", ((x0, y0 - r), (1, 0))),
            (q, "arc", ((x1, y0), 270.0)),
            (h / 2, "line", ((x1 + r, y0), (0, 1))),
        ]
        self.length = sum(p[0] for p in self.parts)

    def at(self, t: float) -> tuple:
        t %= self.length
        for n, kind, data in self.parts:
            if t <= n:
                if kind == "line":
                    (px, py), (dx, dy) = data
                    return (px + dx * t, py + dy * t)
                (cx, cy), a0 = data
                a = math.radians(a0) + t / self.r
                return (cx + self.r * math.cos(a), cy + self.r * math.sin(a))
            t -= n
        return self.at(0.0)

    def nearest(self, points, step: float = 0.25) -> list:
        """For each of `points`, the ring's arc length nearest it (sampled every `step` mm)."""
        n = max(int(self.length / step), 8)
        ts = np.arange(n) * (self.length / n)
        q = np.array([self.at(t) for t in ts])
        return [float(ts[int(np.argmin((q[:, 0] - p[0]) ** 2 + (q[:, 1] - p[1]) ** 2))]) for p in points]


def _spread(ts, length: float, pitch: float) -> list:
    """Positions on a loop of `length` nearest `ts` (least squares, in that cyclic order), each at least `pitch` past
    the one before, the first past the last as well; evenly round it where the loop has no room for that. The loop is
    cut at the widest gap between the wanted positions; `t_i - i * pitch` must then not decrease (isotonic
    regression) nor rise in all by more than the loop's spare length, which holds the last off the first."""
    n = len(ts)
    if n < 2:
        return list(ts)
    pitch = min(pitch, length / n)
    order = sorted(range(n), key=lambda i: ts[i])
    srt = [ts[i] for i in order]
    gaps = [(srt[(j + 1) % n] - srt[j]) % length for j in range(n)]
    cut = max(range(n), key=lambda j: (gaps[j], -j))
    seq = [order[(cut + 1 + j) % n] for j in range(n)]
    base = ts[seq[0]]
    fit = np.array(isotonic([(ts[i] - base) % length + base - j * pitch for j, i in enumerate(seq)]))
    spare = length - n * pitch
    if fit[-1] - fit[0] > spare:  # clipped to the window [low, low + spare] whose pulls on its two ends balance
        lows = np.sort(np.concatenate([fit, fit - spare]))
        pull = [np.maximum(low - fit, 0).sum() - np.maximum(fit - low - spare, 0).sum() for low in lows]
        low = np.interp(0.0, pull, lows)
        fit = np.clip(fit, low, low + spare)
    out = [0.0] * n
    for j, i in enumerate(seq):
        out[i] = float((fit[j] + j * pitch) % length)
    return out


def _cross(a, b, c, d) -> bool:
    """Whether segments ab and cd cross (properly)."""
    def o(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])

    return o(a, b, c) * o(a, b, d) < 0 and o(c, d, a) * o(c, d, b) < 0


def _uncross(starts, ends) -> list:
    """`ends` reordered so no two leaders `starts[i]`-`ends[i]` cross: crossing pairs swap ends, which shortens their
    total length, until none cross (bounded)."""
    ends = list(ends)
    n = len(ends)
    for _ in range(4 * n * n + 1):
        hit = next(((i, j) for i in range(n) for j in range(i + 1, n)
                    if _cross(starts[i], ends[i], starts[j], ends[j])), None)
        if hit is None:
            break
        i, j = hit
        ends[i], ends[j] = ends[j], ends[i]
    return ends


def room_of(region) -> tuple:
    """The rectangle balloon centres may take in the view's `region`: a balloon inside it, the label's line clear at
    the top."""
    m = BALLOON / 2 + 0.5
    return (region[0] + m, region[1] + m, region[2] - m, region[3] - LABEL_H - m)


def _loop(rect, c: float) -> float:
    return 2 * (rect[2] - rect[0] + rect[3] - rect[1]) - 8 * c + 2 * math.pi * c


def ring_for(box, room, n: int) -> "Ring":
    """The balloons' ring round the view's sheet `box`: the box grown by `RING`, clipped to `room`; the whole `room`
    when that has no place for `n` balloons `PITCH` apart."""
    target = (max(box[0] - RING, room[0]), max(box[1] - RING, room[1]), min(box[2] + RING, room[2]),
              min(box[3] + RING, room[3]))

    def corner(t):
        return max(min(RING, (t[2] - t[0]) / 2, (t[3] - t[1]) / 2), 1e-3)

    if _loop(target, corner(target)) < PITCH * (n + 1):
        target = room
    c = corner(target)
    return Ring((target[0] + c, target[1] + c, target[2] - c, target[3] - c), c)


def balloons(points: dict, box, room) -> tuple[list, dict]:
    """`(prims, centres)`: a balloon for each `{id: (x, y)}` anchor (sheet mm) round the view's sheet `box`, their
    centres within `room` (`room_of`)."""
    if not points:
        return [], {}
    ids = sorted(points)
    ring = ring_for(box, room, len(ids))
    want = ring.nearest([points[i] for i in ids])
    at = [ring.at(t) for t in _spread(want, ring.length, PITCH)]
    at = _uncross([points[i] for i in ids], at)
    prims, centres = [], {}
    for i, c in zip(ids, at):
        a = points[i]
        centres[i] = c
        d = math.dist(a, c)
        rad = BALLOON / 2
        if d > rad:
            edge = (c[0] + (a[0] - c[0]) * rad / d, c[1] + (a[1] - c[1]) * rad / d)
            prims.append(Seg(a, edge, "thin"))
        prims.append(Symbol("dot", (a[0] - DOT / 2, a[1] - DOT / 2), DOT))
        prims.append(Arc(c, rad, 0.0, 360.0, "thin"))
        size = SMALL if len(i) > 3 else TEXT * 0.8
        prims.append(Text((c[0], c[1] - size * 0.35), i, size, "middle"))
    return prims, centres


# --- the BOM table -------------------------------------------------------------------------------------------------


def _standard(designation: str) -> str:
    words = designation.split()
    for j, w in enumerate(words[:-1]):
        if w in _ISO_STD and words[j + 1][:1].isdigit():
            return f"{w} {words[j + 1]}"
    return ""


def cells(row) -> tuple:
    """A BOM row's table cells: item, designation, qty (with its unit unless each), material or standard, note."""
    qty = f"{row.qty:g}" + ("" if row.unit == "each" else f" {row.unit}")
    return (row.id, row.designation, qty, row.material or _standard(row.designation), row.note or "")


def table_prims(rows, right: float, bottom: float, caption: str = "") -> list:
    """The table's primitives (ISO 7573), its lower right at `(right, bottom)`: the heading row there, `rows` going
    up from it, each cell cut to fit (`sheet.fit_text`); `caption` (`BOM continued`) above the top row."""
    x0 = right - TITLE_W
    top = bottom + HEAD_H + ROW_H * len(rows)
    out = [Poly(((x0, bottom), (right, bottom), (right, top), (x0, top), (x0, bottom)), "visible"),
           Seg((x0, bottom + HEAD_H), (right, bottom + HEAD_H), "visible")]
    x = x0
    for j, (cap, w) in enumerate(COLUMNS):
        if j:
            out.append(Seg((x, bottom), (x, top), "thin"))
        out.append(Text((x + 1.0, bottom + (HEAD_H - SMALL) / 2), sheets.fit_text(cap, SMALL, w - 2.0), SMALL))
        x += w
    for i, r in enumerate(rows):
        y = bottom + HEAD_H + ROW_H * i
        if i:
            out.append(Seg((x0, y), (right, y), "thin"))
        x = x0
        for j, ((_, w), text) in enumerate(zip(COLUMNS, cells(r))):
            room = w - 2.0 - (sheets.CENTRING if j == len(COLUMNS) - 1 else 0.0)  # clear of a centring mark
            if text:
                out.append(Text((x + 1.0, y + (ROW_H - SMALL) / 2), sheets.fit_text(text, SMALL, room), SMALL))
            x += w
    if caption:
        out.append(Text((x0, top + 2.0), caption, TEXT))
    return out


def capacity(name: str, portrait: bool = False, caption: bool = False) -> int:
    """How many rows the table holds on a sheet, from the title block to the frame's top (less a caption's line)."""
    _, fy0, _, fy1 = sheets.frame_box(name, portrait)
    room = fy1 - sheets.CENTRING - 1.0 - (fy0 + TITLE_H) - HEAD_H - (ROW_H + 2.0 if caption else 0.0)
    return max(int(room // ROW_H), 1)


# --- the sheet -----------------------------------------------------------------------------------------------------


def regions(name: str, table_rows: int) -> list:
    """The rectangles the view may take on the first sheet: left of the table's column, and above the table."""
    ax0, ay0, ax1, ay1 = sheets.drawing_area(name)
    _, fy0, fx1, _ = sheets.frame_box(name)
    left = (ax0, ay0, fx1 - TITLE_W - PAD, ay1)
    top = fy0 + TITLE_H + HEAD_H + ROW_H * table_rows
    out = [left]
    if top + PAD < ay1:
        out.append((ax0, top + PAD, ax1, ay1))
    return [r for r in out if r[2] > r[0] and r[3] > r[1]]


def _fits(box, k, name, table_rows, n):
    """The first region on `name` where the view at `k` fits with a ring `RING` out and room for `n` balloons."""
    m = 2 * (RING + BALLOON / 2 + 0.5)
    w, h = (box[2] - box[0]) * k + m, (box[3] - box[1]) * k + m + LABEL_H
    for r in regions(name, table_rows):
        room = room_of(r)
        if w <= r[2] - r[0] and h <= r[3] - r[1] and _loop(room, RING) >= PITCH * (n + 1):
            return r
    return None


def choose(box, n_rows: int, n_balloons: int, sheet=None, scale=None) -> tuple:
    """`(sheet name, scale (a, b), region)`: the module docstring's rule, for a table of `n_rows` and at most
    `n_balloons` balloons."""
    names = [sheet] if sheet else list(sheets.ORDER)
    down = [s for s in sheets.SCALES if s[0] <= s[1]]
    if scale is not None:
        steps = [(scale, n) for n in names]
    elif sheet:
        steps = [(s, sheet) for s in down]
    else:
        steps = [(s, n) for s in STEPS_SMALL for n in ("A4", "A3")] + [(s, "A2") for s in down]
    for s, n in steps:
        region = _fits(box, sheets.scale_value(s), n, min(n_rows, capacity(n)), n_balloons)
        if region is not None:
            return n, s, region
    if scale is not None:
        raise refused(f"the assembly's view does not fit {' or '.join(names)} at {sheets.scale_text(scale)} with its "
                      f"balloons and BOM table: give a smaller scale or a larger sheet")
    n = names[-1]  # nothing holds the ring: the largest scale at which the view itself fits, balloons as they fall
    for s in down:
        for r in regions(n, min(n_rows, capacity(n))):
            k = sheets.scale_value(s)
            if (box[2] - box[0]) * k <= r[2] - r[0] and (box[3] - box[1]) * k <= r[3] - r[1]:
                return n, s, r
    return n, down[-1], regions(n, min(n_rows, capacity(n)))[0]


def _under(path: str, under: str) -> bool:
    return path == under or path.startswith((under + ".", under + "["))


def _rows_under(bom, under: str) -> tuple[list, list]:
    """`(rows, whole)`: the BOM rows with a part under `under`, in the BOM's order, each counted there (`each` rows
    with members: the members under it), and the ids of those whose qty stays the whole machine's."""
    from dataclasses import replace

    mine = {r.id for p, r in bom.row_of.items() if _under(p, under)}
    rows, whole = [], []
    for r in bom.rows:
        if r.id not in mine:
            continue
        members = bom.members.get(r.id) or [p for p, x in bom.row_of.items() if x.id == r.id]
        if r.unit == "each" and members and r.qty == len(members):
            r = replace(r, qty=sum(1 for p in members if _under(p, under)))
        else:
            whole.append(r.id)
        rows.append(r)
    return rows, whole


def identity(result, node) -> tuple[str, str]:
    """`(title, number)` of `node`'s assembly drawing: its own name, and the root's with its full path under the root
    (two nodes of one name, or two instances of one design, are two drawings)."""
    root, path = result.built.part.path, node.part.path
    return (f"{path.rpartition('.')[2]} assembly",
            f"{root}-ASM" if node is result.built else f"{root}-ASM-{path[len(root) + 1:]}")


def _fields(result, node, profile, rows) -> dict:
    from aicad.drawing.kernel.drawing import mass_text, revision
    from aicad.kernel.fab_export import _version
    from aicad.kernel.mass import mass_and_centre

    title, number = identity(result, node)
    return {
        "title": title,
        "number": number,
        "part": f"{node.part.path} ({len(rows)} BOM rows)",
        "mass": mass_text(mass_and_centre([node], profile)[0]),
        "revision": revision(getattr(result, "root", None)),
        "version": f"aicad {_version()}",
    }


def _frame(name, fields, number, of, scale_text, table, projection="first") -> tuple:
    _, fy0, fx1, _ = sheets.frame_box(name)
    filled = {**fields, "scale": scale_text, "size": name, "sheet": f"{number}/{of}", "units": "mm",
              "projection": projection}
    return tuple(canonical(sheets.frame(name) + sheets.title_block(filled, fx1, fy0) + table))


def assembly_drawing(result, profile, *, path=None, bom=None, sheet=None, scale=None,
                     projection: str = "first") -> tuple[list, list]:
    """`(sheets, notes)`: the assembly drawing of the root or the node at `path` (the module docstring), on `sheet`
    (A4, A3, A2; else chosen) at `scale` (ISO 5455; else chosen), its title block's symbol that of `projection`
    (first or third angle: the profile's `[drawing] projection`). `bom`: `bom_build(result, profile)` where the
    caller has it."""
    from aicad.kernel.fab_bom import bom_build

    if sheet is not None and sheet not in sheets.SHEETS:
        raise refused(f"a sheet is one of {', '.join(sheets.SHEETS)}, got {sheet!r}")
    forced = sheets.parse_scale(scale) if scale is not None else None
    bom = bom if bom is not None else bom_build(result, profile)
    node = find_node(result, path)
    under = node.part.path
    notes = []
    if node is result.built:
        rows = [r for r in bom.rows if not none_in_model(r)]  # a zero "none in the model" row is no part to balloon
        if none := none_line(bom.rows):
            notes.append(none)
    else:
        rows, whole = _rows_under(bom, under)
        notes.append(f"the BOM table lists the rows with a part under {under}, each qty the count under it; "
                     f"fasteners and cables are in the root's")
        if whole:
            notes.append(f"qty in the whole machine: {', '.join(whole)}")
    bodies = [(row_for(bom, n.part.path), b) for n, b in view_bodies(node)]
    if not bodies:
        raise refused(f"{under} has no body to draw: an assembly drawing needs placed parts", under)
    shapes = _meshed(bodies)
    view = iso_view(shapes)
    box = view.box or (0.0, 0.0, 1.0, 1.0)
    ids = {r.id for r in rows}
    name, s, region = choose(box, len(rows), len({r.id for r, _ in bodies if r is not None and r.id in ids}), sheet,
                             forced)
    k = sheets.scale_value(s)
    groups, x0, y1, pixel = zbuffer(shapes, box, k)
    gap_px = max(math.ceil(2 * DOT / k / pixel), 1)
    points, hidden = anchors(rows, bodies, groups, x0, y1, pixel, gap_px)
    if hidden:
        notes.append(f"not visible: {', '.join(hidden)}")
    # the view in its region, centred with its ring and label
    rx0, ry0, rx1, ry1 = region
    ox = rx0 + (rx1 - rx0) / 2 - (box[0] + box[2]) / 2 * k
    oy = ry0 + (ry1 - LABEL_H - ry0) / 2 - (box[1] + box[3]) / 2 * k
    sheet_box = (box[0] * k + ox, box[1] * k + oy, box[2] * k + ox, box[3] * k + oy)
    prims = [moved(p, ox, oy, k) for p in view.prims]
    marks, centres = balloons({i: (p[0] * k + ox, p[1] * k + oy) for i, p in points.items()}, sheet_box,
                              room_of(region))
    prims += marks
    label = f"Iso {APPROXIMATE} ({sheets.scale_text(s)})"
    top = min(max([sheet_box[3]] + [c[1] + BALLOON / 2 for c in centres.values()]) + 3.0, ry1 - TEXT)
    prims.append(Text(((sheet_box[0] + sheet_box[2]) / 2, top), label, TEXT, "middle"))
    prims = canonical(prims)
    placed = PlacedView("iso", label, (float(ox), float(oy)), float(k), prims, box_of(prims))
    # the table: as many rows as the first sheet holds, the rest on further sheets
    first = capacity(name)
    more = capacity(name, caption=True)
    chunks = [rows[:first]] + [rows[i:i + more] for i in range(first, len(rows), more)]
    fields = _fields(result, node, profile, rows)
    _, fy0, fx1, _ = sheets.frame_box(name)
    bottom = fy0 + TITLE_H
    written, left = sheets.note_prims(notes, name)
    notes += [f"note not drawn (no room left of the title block): {t}" for t in left]
    w, h = sheets.size_of(name)
    out = []
    for i, chunk in enumerate(chunks):
        table = table_prims(chunk, fx1, bottom, CONTINUED if i else "")
        frame = _frame(name, fields, i + 1, len(chunks), sheets.scale_text(s), table + (written if not i else []),
                       projection)
        out.append(Sheet(name, w, h, sheets.scale_text(s), (placed,) if not i else (), frame, i + 1, len(chunks),
                         tuple(notes)))
    return out, notes
