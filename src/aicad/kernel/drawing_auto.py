"""A made part's automatic dimensions and callouts (M9 spec §8, M9b Task 8): read from its shop blank, its hole
table's rows (`kernel.fab_holes.hole_rows`) and its feature graph, before the declared ones, unless its `drawing()`
yields `Auto(False)`. Kernel. Each is a plain record (as `kernel.drawing_dims`' are) and the mark its view draws
(`drawing.dimension`), which `drawing.place` places (spec §9, Task 9); each mark carries its record's `ref`
(`("auto", i)`), and the sheet adds each record's `placed` (`drawn`, `table`, `not placed`).

- **Overall sizes** (`kind` `size`): the blank's X and Y in the plan view (`top`), Z in `front` (else the first drawn
  view that shows the axis true). `expr` is `bbox(<part>)`, its reply kept in `basis`; `world_axis` names the world
  axis the shop axis lies along (None where the part is placed turned off the world's axes), so the value is that
  reply's `size` there.
- **Ordinates** (`kind` `ordinate`, ISO 129-1 §9.3; spec Decision 2): each hole's mouth from the shop origin, in the
  view that sees it end on (`top` for ±Z, `front`/`back` for ∓Y, `right`/`left` for ±X: the first of them drawn),
  along that view's bottom edge (the view's x) and left edge (its y). One ordinate per distinct value per edge
  (holes in line share it); the origin is marked `0` on each edge that has any. `holes` lists each hole located:
  its table id, its `measure` path (`path`, "" where none names it alone), its `feature` and its `mouth`.
- **Hole callouts** (`kind` `callout`): one per `Holes` feature (or mount) and face (`drawing.callouts`), its leader
  to its lowest-numbered hole; a fit outside the tables is a gap, in the drawing's notes. Every hole's table id
  (`A1`) is printed beside it.
- **Pockets** (`kind` `size`, a cutting `Extrude` or `Box` with a depth): the depth from the face it opens on (the
  sketch's plane: the floor's `.normal` reply in `basis`, the floor's point there, `depth` along it) in a view that
  shows it true, and its floor's two plan sizes (`bbox(<pocket>.end)`) in the view that sees it end on, whose
  ordinates also locate the floor's two corners.
- **Fillets and chamfers** (`kind` `edge`): one callout each (`4× R3`, `C1`), its count the faces it made, its
  leader to its faces' box centre in the first drawn view.

Every record carries `located` and `sized`: the feature paths it locates and sizes (the part's own path for the
overall sizes; `Holes` paths, `<clip> mount`, pockets, fillets, chamfers), which spec §10's lint reads."""
import numpy as np

from aicad.drawing import callouts as calls
from aicad.drawing import tolerance
from aicad.drawing.dimension import CalloutMark, DimMark, LabelMark, OrdinateMark
from aicad.kernel.drawing_dims import ORTHO, _Shop
from aicad.kernel.drawing_views import VIEWS, to_view, view_axes
from aicad.kernel.measure_expr import measure

AXES = "xyz"
# the views that see a face end on, best first (spec §8)
FACE_VIEWS = {"+Z": ("top", "bottom"), "-Z": ("top", "bottom"), "-Y": ("front", "back"), "+Y": ("back", "front"),
              "+X": ("right", "left"), "-X": ("left", "right")}
# the views that show a shop axis true for an overall size, best first
SIZE_VIEWS = {0: ("top", "bottom", "front", "back"), 1: ("top", "bottom", "right", "left"),
              2: ("front", "back", "right", "left")}
KEY = 6  # ordinates closer than 1e-6mm share one


def _num(x: float) -> str:
    return tolerance.num(x, 3)


def _vec(q) -> np.ndarray:
    return np.array([float(v["value"]) if isinstance(v, dict) else float(v) for v in q])


def _pt(p) -> tuple:
    return tuple(round(float(c), 9) + 0.0 for c in p)


class _View:
    """One drawn view's axes: its 2D coordinates of a shop point, and the shop axes along its x and y."""

    def __init__(self, name):
        self.name = name
        self.axes = view_axes(*VIEWS[name])
        self.kx = int(np.argmax(np.abs(self.axes[0])))
        self.ky = int(np.argmax(np.abs(self.axes[1])))

    def flat(self, p) -> tuple:
        return to_view(p, self.axes)

    def flat_dir(self, u) -> tuple:
        return (float(np.dot(u, self.axes[0])), float(np.dot(u, self.axes[1])))

    def shows(self, k: int) -> bool:
        """Whether shop axis `k` lies in this view's plane."""
        return abs(float(self.axes[2][k])) < 1e-9


class _Auto:
    """The records and marks being gathered for one part."""

    def __init__(self, result, node, frame, drawn):
        self.result, self.node, self.frame = result, node, frame
        self.shop = _Shop(node, frame)
        self.views = {n: _View(n) for n in drawn if n in ORTHO}
        self.records, self.notes = [], []
        self.marks = {n: [] for n in drawn}
        self.ordinates: dict = {}  # (view, edge, key) -> {"value", "at", "items": [...]}
        self.world = self._world_axes()

    def _world_axes(self) -> list:
        """For each shop axis, the world axis it lies along (`x`, `y`, `z`), None when turned off them."""
        out = []
        for k in range(3):
            local = np.array(self.frame.rotation, float)[k]
            w = np.array(self.node.to_world(tuple(local))) - np.array(self.node.to_world((0.0, 0.0, 0.0)))
            j = int(np.argmax(np.abs(w)))
            out.append(AXES[j] if abs(abs(w[j]) - 1) < 1e-9 else None)
        return out

    def view_for(self, names) -> str | None:
        return next((n for n in names if n in self.views), None)

    def measured(self, expr: str) -> dict | None:
        got = measure(self.result, expr)
        return None if "error" in got else got

    def box(self, expr: str):
        """`(reply, lo, hi)`: `bbox(...)`'s reply and its box in the shop frame, or None when it is refused."""
        got = self.measured(expr)
        if got is None:
            return None
        lo, hi = _vec(got["value"]["min"]), _vec(got["value"]["max"])
        corners = np.array([self.shop.point((x, y, z)) for x in (lo[0], hi[0]) for y in (lo[1], hi[1])
                            for z in (lo[2], hi[2])])
        return got, corners.min(axis=0), corners.max(axis=0)

    def linear(self, view: str, a, b, k: int, value: float, expr: str, basis: dict, located=(), sized=(),
               what: str = "size") -> None:
        """A linear size along shop axis `k` from `a` to `b` (shop points) on `view`."""
        v = self.views[view]
        e = np.eye(3)[k]
        text = _num(value)
        self.records.append({"kind": "size", "auto": True, "what": what, "expr": expr, "axis": AXES[k],
                             "world_axis": self.world[k], "value": float(value), "view": view, "text": text,
                             "a_pt": _pt(a), "b_pt": _pt(b), "direction": _pt(e), "basis": basis,
                             "located": tuple(located), "sized": tuple(sized)})
        self.marks[view].append(DimMark("linear", text, v.flat(a), v.flat(b), v.flat_dir(e), expr=expr,
                                        ref=("auto", len(self.records) - 1)))

    def ordinate(self, view: str, point, item: dict, clear: float = 0.0) -> None:
        """`point` (shop) located on `view`'s two edges; `item` says what it locates."""
        v = self.views[view]
        p2 = v.flat(point)
        for edge, k, i in (("bottom", v.kx, 0), ("left", v.ky, 1)):
            value = float(point[k])
            key = (view, edge, round(value, KEY) + 0.0)
            slot = self.ordinates.setdefault(key, {"value": value, "at": p2[i], "axis": k, "items": [],
                                                   "start": None})
            slot["items"].append(item)
            start = slot["start"]
            if start is None or p2[1 - i] < start[0][1 - i]:
                slot["start"] = (p2, clear)

    def finish_ordinates(self) -> None:
        """The ordinate records and marks, the origin's `0` on each edge that has any."""
        for view, edge in sorted({(k[0], k[1]) for k in self.ordinates}):
            v = self.views[view]
            key = (view, edge, 0.0)
            if key not in self.ordinates:
                self.ordinates[key] = {"value": 0.0, "at": 0.0, "axis": v.kx if edge == "bottom" else v.ky,
                                       "items": [], "start": None}
        for key in sorted(self.ordinates, key=lambda k: (k[0], k[1], k[2])):
            view, edge, _ = key
            slot = self.ordinates[key]
            text = _num(slot["value"])
            holes = tuple(x for x in slot["items"] if "hole" in x)
            located = tuple(sorted({x["feature"] for x in slot["items"]}))
            self.records.append({"kind": "ordinate", "auto": True, "view": view, "edge": edge,
                                 "axis": AXES[slot["axis"]], "value": slot["value"], "text": text, "holes": holes,
                                 "origin": key[2] == 0.0, "located": located, "sized": ()})
            start = slot["start"]
            self.marks[view].append(OrdinateMark(edge, slot["at"], text, start[0] if start else None,
                                                 start[1] if start else 0.0, tuple(x["hole"] for x in holes),
                                                 len(holes) < len(slot["items"]), AXES[slot["axis"]],
                                                 ("auto", len(self.records) - 1)))


def _radius(call) -> float:
    """A hole's widest radius on the drawing (its seats', its slot's half length)."""
    r = max([call.d] + [s[1] for s in call.seats if s[1] is not None]) / 2
    if call.slot is not None:
        r = max(r, (call.slot[0] + call.slot[1]) / 2)
    return r


def _sizes(a: _Auto, path: str, frame) -> None:
    got = a.measured(f"bbox({path})")
    basis = {got["expr"]: got} if got is not None else {}
    X, Y, Z = frame.size
    ends = {0: ((0.0, Y, Z), (X, Y, Z)), 1: ((X, 0.0, Z), (X, Y, Z)), 2: ((X, 0.0, 0.0), (X, 0.0, Z))}
    for k in range(3):
        view = a.view_for(SIZE_VIEWS[k])
        if view is None:
            a.notes.append(f"not placed: the overall {AXES[k].upper()} ({_num(frame.size[k])}): no drawn view shows it")
            continue
        a.linear(view, ends[k][0], ends[k][1], k, frame.size[k], f"bbox({path})", basis, sized=(path,))


def _holes(a: _Auto, rows) -> None:
    for r in rows:
        view = a.view_for(FACE_VIEWS[r.face])
        if view is None:
            a.notes.append(f"not placed: hole {r.hole} ({r.feature}, from {r.face}): no drawn view sees it end on")
            continue
        mouth = (r.x, r.y, r.z)
        radius = _radius(r.call)
        item = {"hole": r.hole, "path": r.path, "feature": r.call.feature, "mouth": _pt(mouth)}
        a.ordinate(view, mouth, item, radius)
        a.marks[view].append(LabelMark(a.views[view].flat(mouth), r.hole, radius))
    for c in calls.hole_callouts(rows):
        view = a.view_for(FACE_VIEWS[c.face])
        if view is None:
            continue
        lead = c.lead
        a.records.append({"kind": "callout", "auto": True, "view": view, "feature": c.feature, "face": c.face,
                          "holes": c.holes, "lead": lead.hole, "text": c.text, "gaps": c.gaps, "located": (),
                          "sized": (c.feature,)})
        a.notes += [f"{c.feature}: {g}" for g in c.gaps]
        a.marks[view].append(CalloutMark(a.views[view].flat((lead.x, lead.y, lead.z)), c.text, _radius(lead.call),
                                         tuple(c.holes), c.face, ("auto", len(a.records) - 1)))


def _face_of(u) -> str:
    k = int(np.argmax(np.abs(u)))
    return ("+" if u[k] > 0 else "-") + "XYZ"[k]


def _pockets(a: _Auto, node) -> None:
    from aicad.core.features import Extrude, Holes

    for f in node.part.features:
        if not isinstance(f, Extrude) or isinstance(f, Holes) or not getattr(f, "cut", False) or f.depth is None:
            continue
        path = f.path
        floor = a.measured(f"{path}.end.normal")
        got = a.box(f"bbox({path}.end)")
        if floor is None or got is None:
            a.notes.append(f"not placed: the pocket {path}: measure finds no floor ({path}.end) to dimension it by")
            continue
        n = a.shop.direction(floor["value"])
        k = int(np.argmax(np.abs(n)))
        reply, lo, hi = got
        depth = float(getattr(f.depth, "value", f.depth))
        p = a.shop.point(floor["location"])
        mouth = p + depth * np.sign(n[k]) * np.eye(3)[k]
        side = a.view_for([v for v in ("front", "right", "top", "back", "left", "bottom")
                           if v in a.views and a.views[v].shows(k)])
        if side is not None:
            a.linear(side, p, mouth, k, depth, f"{path}.end.normal", {floor["expr"]: floor}, sized=(path,),
                     what="depth")
        end_on = a.view_for(FACE_VIEWS[_face_of(n)])
        if end_on is None:
            a.notes.append(f"not placed: the pocket {path}'s plan sizes: no drawn view sees it end on")
            continue
        for j in range(3):
            if j == k:
                continue
            b = lo.copy()
            b[j] = hi[j]
            a.linear(end_on, lo, b, j, float(hi[j] - lo[j]), reply["expr"], {reply["expr"]: reply}, sized=(path,))
        for corner in (lo, hi):
            a.ordinate(end_on, corner, {"feature": path, "corner": _pt(corner)})


def _edges(a: _Auto, node) -> None:
    from aicad.core.features import Chamfer, Fillet

    for f in node.part.features:
        if not isinstance(f, (Fillet, Chamfer)):
            continue
        path = f.path
        got = a.box(f"bbox({path})")
        view = next(iter(a.views), None)
        if got is None or view is None:
            a.notes.append(f"not placed: the {type(f).__name__.lower()} {path}: "
                           f"{'measure finds none of its faces' if got is None else 'no orthographic view is drawn'}")
            continue
        reply, lo, hi = got
        count = sum(1 for tags in node.local_body.table.faces.values() if any(t.feature is f for t in tags))
        kind = "fillet" if isinstance(f, Fillet) else "chamfer"
        size = float(f.r if kind == "fillet" else f.d)
        text = calls.edge_text(kind, size, count)
        centre = (lo + hi) / 2
        a.records.append({"kind": "edge", "auto": True, "view": view, "feature": path, "edge": kind, "value": size,
                          "count": count, "text": text, "expr": reply["expr"], "basis": {reply["expr"]: reply},
                          "located": (path,), "sized": (path,)})
        a.marks[view].append(CalloutMark(a.views[view].flat(centre), text, ref=("auto", len(a.records) - 1)))


def features(node, rows) -> list[tuple[str, tuple, str | None]]:
    """The manufacturing features spec §10's lint (`drawing.lint`) asks of: `(path, holes, source)` for each `Holes`
    feature and each clip mount of `rows` (the part's hole table, its holes' ids), each cutting `Extrude` or `Box`,
    each fillet and chamfer, in feature order, the mounts last (at the part's line)."""
    from aicad.core.features import Box, Chamfer, Extrude, Fillet, Holes

    ids: dict = {}
    for r in rows:
        ids.setdefault(r.call.feature, []).append(r.hole)
    out = []
    for f in node.part.features:
        if isinstance(f, Holes):
            out.append((f.path, tuple(ids.pop(f.path, ())), f._source))
        elif isinstance(f, (Extrude, Box)) and getattr(f, "cut", False) or isinstance(f, (Fillet, Chamfer)):
            out.append((f.path, (), f._source))
    return out + [(k, tuple(v), node.part._source) for k, v in ids.items()]


def auto_dims(result, node, parent, frame, profile, drawn, rows=None) -> tuple[list, dict, list]:
    """`(records, marks, notes)`: the automatic dimensions of the made part `node` (its `parent` the `Built` holding
    its clips) in its shop `frame`, on the `drawn` views (the module docstring); `marks` maps a view to its marks,
    `notes` says what was not placed and the callouts' gaps. `rows`: its hole table (`hole_rows`) where the caller
    has it."""
    from aicad.kernel.fab_holes import hole_rows

    a = _Auto(result, node, frame, drawn)
    _sizes(a, node.part.path, frame)
    if rows is None:
        rows, _ = hole_rows(node, frame, profile, {}, assembly=parent)
    _holes(a, rows)
    _pockets(a, node)
    _edges(a, node)
    a.finish_ordinates()
    return a.records, a.marks, a.notes
