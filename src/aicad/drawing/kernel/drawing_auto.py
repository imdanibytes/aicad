"""A made part's automatic dimensions and callouts (M9 spec §8): read from its shop blank, its hole
table's rows (`kernel.fab_holes.hole_rows`) and its feature graph, before the declared ones, unless its `drawing()`
yields `Auto(False)`. Kernel. Each is a plain record (as `kernel.drawing_dims`' are) and the mark its view draws
(`drawing.dimension`), which `drawing.place` places (spec §9); each mark carries its record's `ref`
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
  to its lowest-numbered hole; a fit outside the tables is a gap, in the drawing's notes. Holes its view sees from
  the far side (a `-Z` hole in `top`; `far` True) say so: `..., from -Z (far side)` (`drawing.callouts.far_text`).
  Every hole's table id (`A1`) is printed beside it.
- **Pockets** (`kind` `size`; `cut_items`): each instance of a cutting `Extrude` (a pattern's `pk[0]`, `pk[1]`, ...).
  A blind one: its depth from the face it opens on (the floor's `.normal` reply in `basis`, the floor's point there,
  `depth` along it) in a view that shows it true, one for all those from one face to one floor, and its plan's two
  corners (its walls', which stand clear of a floor with filleted edges) by ordinates in the view that sees it end on,
  which locate it and give its plan sizes (dimensioned once). A through cut (`depth=None`, a cut-out): its walls'
  corners (`bbox(<instance>)`), seen end on along the normal of the face its sketch is on. A round or slotted outline
  is a callout at its centres, a prism's its corners (`kernel.drawing_regions`). In a view with more than
  `place.DENSE` of them a table gives each one's corner and size (`kind` `cut-out` its record). A view missing is a
  `not placed` note.
- **Sweeps, drafts and splits** (`kernel.drawing_forms`): a path's points in a table (`kind` `path`) and its section on
  a callout; a draft's angle and neutral plane on one; a split's plane by an ordinate.
- **Fillets and chamfers** (`kind` `edge`): one callout each (`4× R3`, `C1`), its count the edges it rounds (one
  face each; the edges of an `edges_of` face are one closed loop, `C1`), in the first drawn view of `EDGE_VIEWS`
  that sees one of its edges end on (where its arc or bevel is drawn), its leader to a point of that edge's face.

Every record carries `located` and `sized` (the feature paths, or instances, it locates and sizes: the part's own path
for the overall sizes; `Holes` paths, `<clip> mount`, pocket instances, fillets, chamfers) and `covers`, the keys
spec §10's lint reads (`drawing.lint`: `located A1 x` for an ordinate of hole A1 along x, `sized A1` for its callout,
`corner <instance> x lo` for a pocket's floor corner). `features` lists what the lint asks of and `declared_covers`
gives a declared dimension's keys (the holes and instances it names, along its own direction), which spec §10's lint reads."""
from dataclasses import replace

import numpy as np
from OCP.BRepAdaptor import BRepAdaptor_Surface

from aicad.drawing import callouts as calls
from aicad.core.features import Chamfer, Draft, Extrude, Fillet, Holes, Loft, Revolve, Split, Sweep
from aicad.core import iso286 as tolerance
from aicad.drawing.dimension import CalloutMark, CutOutMark, DimMark, LabelMark, OrdinateMark
from aicad.errors import AicadError
from aicad.drawing.kernel.drawing_dims import ORTHO, _Shop
from aicad.drawing.kernel.drawing_views import VIEWS, to_view, view_axes
from aicad.drawing.place import DENSE
from aicad.kernel.measure_expr import measure
from aicad.kits.mech.fits import declared
from aicad.traits import has
from aicad.drawing.kernel.drawing_dims import _vec

AXES = "xyz"
# the views that see a face end on, best first (spec §8)
FACE_VIEWS = {"+Z": ("top", "bottom"), "-Z": ("top", "bottom"), "-Y": ("front", "back"), "+Y": ("back", "front"),
              "+X": ("right", "left"), "-X": ("left", "right")}
# the views that show a shop axis true for an overall size, best first
SIZE_VIEWS = {0: ("top", "bottom", "front", "back"), 1: ("top", "bottom", "right", "left"),
              2: ("front", "back", "right", "left")}
KEY = 6  # ordinates closer than 1e-6mm share one


COARSE = 0.01  # a size is printed to its process's decimals only while that moves it by under this share of itself


def size_text(x: float, places: int = 3) -> str:
    """The size `x` (mm) as drawn: to `places` decimals (its process's, `places_of`), or to as many more, 3 at most, as
    keep it within `COARSE` of itself: an oak top's 1.5mm inlay reads 1.5, never 2, and its 300.4mm length 300."""
    return next((t for n in range(places, 3) if abs(float(t := tolerance.num(x, n)) - x) <= COARSE * abs(x) + 1e-9),
                tolerance.num(x, 3))


def places_of(part, profile) -> int:
    """The decimals a drawing of `part` prints its sizes to: its process's (`Process.places`: a timber or wood part to
    the millimetre, sheet metal to 0.1mm, a machined part to 0.001mm)."""
    from aicad.process import process_of, processes

    try:
        return processes()[process_of(part, profile).value].places
    except (AicadError, KeyError):
        return 3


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
    def __init__(self, result, node, frame, drawn, places: int = 3):
        self.result, self.node, self.frame, self.places = result, node, frame, places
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

    def num(self, x: float) -> str:
        return size_text(x, self.places)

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
        if None in self.world:  # turned off the world's axes (a pitched rafter): the world box's corners overreach
            b = self.shop_bounds(expr)
            if b is not None:
                return got, np.array(b[:3]), np.array(b[3:])
        lo, hi = _vec(got["value"]["min"]), _vec(got["value"]["max"])
        corners = np.array([self.shop.point((x, y, z)) for x in (lo[0], hi[0]) for y in (lo[1], hi[1])
                            for z in (lo[2], hi[2])])
        return got, corners.min(axis=0), corners.max(axis=0)

    def shop_bounds(self, expr: str):
        """The tight box, in the shop frame, of what `bbox(...)` in `expr` measures (`bbox(<path>)`), or None: the
        same faces (`measure`'s target) moved into the part's own axes and then its shop frame."""
        from aicad.kernel.measure_expr import _Evaluator
        from aicad.measure_parse import parse
        from aicad.profile import Profile

        try:
            tree = parse(expr)
            profile = getattr(self.result, "profile", None) or Profile()
            target = _Evaluator(self.result.built, profile).target(tree.args[0], whole=True)
        except (AicadError, AttributeError, IndexError):
            return None
        return shop_bounds(target.shape, self.node, self.frame)

    def linear(self, view: str, a, b, k: int, value: float, expr: str, basis: dict, located=(), sized=(),
               what: str = "size") -> None:
        """A linear size along shop axis `k` from `a` to `b` (shop points) on `view`."""
        v = self.views[view]
        e = np.eye(3)[k]
        text = self.num(value)
        self.records.append({"kind": "size", "auto": True, "what": what, "expr": expr, "axis": AXES[k],
                             "world_axis": self.world[k], "value": float(value), "view": view, "text": text,
                             "a_pt": _pt(a), "b_pt": _pt(b), "direction": _pt(e), "basis": basis,
                             "located": tuple(located), "sized": tuple(sized),
                             "covers": tuple(sorted(f"sized {x} {AXES[k]}" for x in sized))})
        self.marks[view].append(DimMark("linear", text, v.flat(a), v.flat(b), v.flat_dir(e), expr=expr,
                                        ref=("auto", len(self.records) - 1)))

    def callout(self, view: str, point, text: str, r: float, feature: str, *, covers, sized=(), located=(), cuts=(),
                **more) -> None:
        """The callout `text` of `feature` on `view`, its leader from the circle of radius `r` about `point` (shop);
        `more` its record's own keys."""
        self.records.append({"kind": "callout", "auto": True, "view": view, "feature": feature, "text": text,
                             "gaps": (), "located": tuple(located), "sized": tuple(sized), "far": False,
                             "covers": tuple(sorted(covers)), **more})
        self.marks[view].append(CalloutMark(self.views[view].flat(point), text, r,
                                            ref=("auto", len(self.records) - 1), cuts=tuple(cuts)))

    def ordinate(self, view: str, point, item: dict, clear: float = 0.0, axis: int | None = None) -> None:
        """`point` (shop) located on `view`'s two edges (only the one along shop `axis` when given); `item` says what
        it locates."""
        v = self.views[view]
        p2 = v.flat(point)
        for edge, k, i in (("bottom", v.kx, 0), ("left", v.ky, 1)):
            if axis is not None and k != axis:
                continue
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
            text = self.num(slot["value"])
            holes = tuple(x for x in slot["items"] if "hole" in x)
            located = tuple(sorted({x["feature"] for x in slot["items"]}))
            sized = tuple(sorted({x["feature"] for x in slot["items"] if x.get("sizes")}))
            ax = AXES[slot["axis"]]
            covers = set()
            for x in slot["items"]:  # a hole along this axis; a pocket's floor corner (one end of its extent)
                if "hole" in x:
                    covers.add(f"located {x['hole']} {ax}")
                else:
                    covers |= {f"located {x['feature']} {ax}", f"corner {x['feature']} {ax} {x['end']}"}
            self.records.append({"kind": "ordinate", "auto": True, "view": view, "edge": edge,
                                 "axis": ax, "value": slot["value"], "text": text, "holes": holes,
                                 "origin": key[2] == 0.0, "located": located, "sized": sized,
                                 "covers": tuple(sorted(covers))})
            start = slot["start"]
            self.marks[view].append(OrdinateMark(edge, slot["at"], text, start[0] if start else None,
                                                 start[1] if start else 0.0, tuple(x["hole"] for x in holes),
                                                 key[2] == 0.0 or any(
                                                     "hole" not in x and "cut" not in x for x in slot["items"]),
                                                 AXES[slot["axis"]], ("auto", len(self.records) - 1),
                                                 tuple(dict.fromkeys(x["cut"] for x in slot["items"] if "cut" in x))))


def to_shop_shape(shape, node, frame, placed: bool = True):
    """`shape` moved into `node`'s shop frame: from the world (`placed`, as `measure` gives it) or from the part's own
    axes."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
    from OCP.TopLoc import TopLoc_Location

    if placed and node.placement is not None:
        shape = shape.Moved(TopLoc_Location(node.placement.Inverted()))
    return BRepBuilderAPI_Transform(shape, frame.trsf(), True).Shape()


def shop_bounds(shape, node, frame, placed: bool = True) -> tuple:
    """The tight box `(xmin, ymin, zmin, xmax, ymax, zmax)` of `shape` in `node`'s shop frame (`to_shop_shape`)."""
    from aicad.kernel.lint_common import tight_bounds

    return tight_bounds(to_shop_shape(shape, node, frame, placed))


def _radius(call) -> float:
    """A hole's widest radius on the drawing (its seats', its slot's half length)."""
    r = max([call.d] + [s[1] for s in call.seats if s[1] is not None]) / 2
    if call.slot is not None:
        r = max(r, (call.slot[0] + call.slot[1]) / 2)
    return r


def _sizes(a: _Auto, path: str, frame) -> dict:
    """The overall sizes; `{shop axis: its record}` for those drawn."""
    got = a.measured(f"bbox({path})")
    basis = {got["expr"]: got} if got is not None else {}
    X, Y, Z = frame.size
    ends = {0: ((0.0, Y, Z), (X, Y, Z)), 1: ((X, 0.0, Z), (X, Y, Z)), 2: ((X, 0.0, 0.0), (X, 0.0, Z))}
    out = {}
    for k in range(3):
        view = a.view_for(SIZE_VIEWS[k])
        if view is None:
            a.notes.append(f"not placed: the overall {AXES[k].upper()} ({a.num(frame.size[k])}): no drawn view shows it")
            continue
        a.linear(view, ends[k][0], ends[k][1], k, frame.size[k], f"bbox({path})", basis, sized=(path,))
        out[k] = a.records[-1]
    return out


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
        far = _far(a.views[view], c.face)
        text = f"{c.text}, {calls.far_text(c.face)}" if far else c.text
        a.records.append({"kind": "callout", "auto": True, "view": view, "feature": c.feature, "face": c.face,
                          "holes": c.holes, "lead": lead.hole, "text": text, "gaps": c.gaps, "located": (),
                          "sized": (c.feature,), "far": far, "covers": tuple(sorted(f"sized {h}" for h in c.holes))})
        a.notes += [f"{c.feature}: {g}" for g in c.gaps]
        a.marks[view].append(CalloutMark(a.views[view].flat((lead.x, lead.y, lead.z)), text, _radius(lead.call),
                                         tuple(c.holes), c.face, ("auto", len(a.records) - 1), far))


def _far(view: _View, face: str) -> bool:
    """Whether `view` sees holes from `face` (`+Z`) from the far side: the face looks away from the viewer."""
    k = "XYZ".index(face[1])
    return float(view.axes[2][k]) * (1.0 if face[0] == "+" else -1.0) < -1e-9


def _face_of(u) -> str:
    k = int(np.argmax(np.abs(u)))
    return ("+" if u[k] > 0 else "-") + "XYZ"[k]


def _sketch_face(f):
    """The face or plane datum a cut's sketch is placed on (W4: a datum frame, `.on(self.rim)`, as well as a face
    ref), or None."""
    from aicad.core.datums import Datum

    if f.on_ref is not None:
        return f.on_ref
    placement = f.sketch.placement
    return placement.ref if placement is not None and isinstance(placement.ref, Datum) else None


def cut_items(result, node, frame, parent=None, skip=()) -> tuple[list, list]:
    """`(items, notes)`: each instance of each cutting `Extrude` of `node`'s part (a pattern's `pk[0]`, `pk[1]`, ...;
    one that is not a pattern is its own path), in feature order, then each region each `Cut` of it in its `parent`
    assembly removed (drawings, round two; no clip's mount cut, and none whose path is in `skip`: a welded tube's
    copes, which their templates give): `{"item", "feature", "source", "k" (its depth axis, the shop axis of its
    sketch's normal), "normal", "depth" (None: a through cut), "floor" (a blind one's `<item>.end.normal` reply),
    "lo", "hi" (its plan extent in the shop frame: a blind one's floor box, a through one's walls')}`. An instance
    `measure` cannot read (a kit's cut placed on the owner's origin with a lift), and each assembly cut, is read from
    the region its tool removed from the blank (`kernel.drawing_regions`), which adds `shape`, `floor_pt`, `verts`
    and `round`; `shape` (and `round`, `slot`, `verts`, `corners`) is what its walls make in plan
    (`drawing_regions.outline`); one neither reads (or whose region's boolean fails) is noted and has `k` None, and one whose tool
    removes nothing inside the blank is `shape` "outside", which needs nothing."""
    from aicad.core.boolean import Cut
    from aicad.drawing.kernel.drawing_regions import RegionError, region_items, wall_outline
    from aicad.cables.clips import MountCut

    a = _Auto(result, node, frame, ())
    out, notes = [], []

    def outside(item, f):
        return {"item": item, "feature": f.path, "source": f._source, "k": None, "normal": None, "depth": None,
                "floor": None, "lo": None, "hi": None, "shape": "outside"}

    def from_region(f, path, item, index, why):
        try:
            got = region_items(node, frame, f, path if index is None else item, f._source, index)
        except RegionError as e:
            got, why = None, f"not placed: {e}"
        if got == []:  # it cut only outside the blank (a member cut to length): its size gives it
            out.append(outside(item, f))
            return
        if not got:
            notes.append(why or f"not placed: the cut {item}: no tool of it was kept to read its region from")
            out.append({"item": item, "feature": path, "source": f._source, "k": None, "normal": None,
                        "depth": None, "floor": None, "lo": None, "hi": None})
            return
        for g in got:
            g["feature"] = path
        out.extend(got)

    for f in node.part.features:
        if not isinstance(f, Extrude) or isinstance(f, Holes) or not getattr(f, "cut", False):
            continue
        n = f.pattern_count
        for i, item in enumerate([f.path] if n is None else [f"{f.path}[{i}]" for i in range(n)]):
            index = None if n is None else i
            rec = {"item": item, "feature": f.path, "source": f._source, "k": None, "normal": None,
                   "depth": None if f.depth is None else float(getattr(f.depth, "value", f.depth)), "floor": None,
                   "lo": None, "hi": None}
            floor = got = None
            on = _sketch_face(f)
            if rec["depth"] is not None:
                for role in ("end", "start"):  # cut outward from inside the part, its floor is where it starts
                    floor, got = a.measured(f"{item}.{role}.normal"), a.box(f"bbox({item}.{role})")
                    if floor is not None and got is not None:
                        break
                if (floor is None or got is None) and on is not None and a.box(f"bbox({item})") is not None:
                    rec["depth"] = None  # W4: its depth the wall's, it broke through: no floor, a cut-out
                elif floor is None or got is None:
                    from_region(f, f.path, item, index, f"not placed: the pocket {item}: measure finds no floor "
                                f"({item}.end) to dimension it by, nor its tool a region of the blank")
                    continue
                else:
                    rec["floor"], normal = floor, floor["value"]
            if rec["depth"] is None:  # a through cut (a cut-out, a window): its walls, square to its sketch's face
                floor = a.measured(f"{on}.normal") if on is not None else None
                got = a.box(f"bbox({item})")
                if floor is None or got is None:
                    from_region(f, f.path, item, index, f"not placed: the cut-out {item}: measure finds no face its "
                                f"sketch is on or no wall of it to dimension it by, nor its tool a region of the blank")
                    continue
                normal = floor["value"]
            out.append(rec)
            u = a.shop.direction(normal)
            rec["normal"], rec["k"] = u, int(np.argmax(np.abs(u)))
            rec["lo"], rec["hi"], rec["taper"] = got[1], got[2], f.taper
            if rec["depth"] is not None:  # no deeper than the blank stands over its floor, however far its tool runs on
                at, up = float(a.shop.point(floor["location"])[rec["k"]]), float(u[rec["k"]])
                rec["depth"] = min(rec["depth"], (frame.size[rec["k"]] - at if up > 0 else at) / abs(up))
                if rec["depth"] <= 1e-6:  # its floor is the blank's own face: all it cut was outside
                    out[-1] = outside(item, f)
                    continue
            rec.update(wall_outline(node, frame, f, index, rec["k"], rec["lo"], rec["hi"]))
    for f in (parent.part.features if parent is not None else ()):
        if isinstance(f, Cut) and not isinstance(f, MountCut) and f.target is node.part and f.path not in skip:
            from_region(f, f.path, f.path, None, None)
    return out, notes


def _end(v: float, lo: float, hi: float) -> str:
    return "lo" if abs(v - lo) <= 1e-6 else "hi" if abs(v - hi) <= 1e-6 else "mid"


def _cut_ids(cuts, rows) -> dict:
    """`{item: its table id}`: a letter per feature after the holes' own (`fab_holes.letters`), a number per cut."""
    from aicad.hole.kernel.fab_holes import letters

    first = len({r.hole.rstrip("0123456789") for r in rows})
    by_feature: dict = {}
    for c in cuts:
        by_feature.setdefault(c["feature"], []).append(c["item"])
    return {item: f"{letters(first + i)}{n + 1}" for i, items in enumerate(by_feature.values())
            for n, item in enumerate(items)}


def _in_table(a: _Auto, c, view: str, cut: str) -> CutOutMark:
    """The cut `c` as its view's table gives it: the least corner of its box, or its (first end's) centre, and its size
    from there."""
    plan = (a.views[view].kx, a.views[view].ky)
    lo, hi, shape = c["lo"], c["hi"], c["shape"]

    def points(ps):
        return ", ".join(f"({', '.join(a.num(float(p[j] - at[j])) for j in plan)})" for p in ps)
    at, corners = np.asarray(lo, float), c.get("corners", ())
    if shape == "round":
        at, size = c["round"][0], f"⌀{a.num(c['round'][1])}"
    elif shape == "slot":
        at, end, w = c["slot"]
        size = f"slot {a.num(w)} wide, its ends' centres {points((at, end))}"
    elif shape == "prism":
        size = f"corners {points(c['verts'])}"
    else:
        size = " × ".join(a.num(float(hi[j] - lo[j])) for j in plan)
    size += "".join(f", {calls.edge_text('fillet', r, sum(1 for _, x in corners if abs(x - r) < 1e-6))}"
                    for r in sorted({round(float(r), KEY) for _, r in corners}))
    size += ", its shape not dimensioned" if shape == "other" else ""
    size += " THRU" if c["depth"] is None else f" ↧{a.num(c['depth'])}"
    middle = (np.asarray(lo, float) + np.asarray(hi, float)) / 2
    return CutOutMark(a.views[view].flat(middle), cut, tuple((AXES[j], a.num(float(at[j]))) for j in plan), size)


def _pockets(a: _Auto, cuts, rows=()) -> None:
    """Each pocket's depth (one for all that open on one face with one floor) and each instance's floor
    corners by ordinates (per instance; a through cut's walls' extent). A region read from its tool
    (`kernel.drawing_regions`): a prism's corners by ordinates, each along both axes of its section; a round one's
    centre by ordinates and its diameter (and depth) by a callout; a box's rounded corners by one callout; a slot's
    ends' centres by ordinates and its width and length by a callout; one of any other shape by its box's corners, with
    a note. A view with more than a table's worth (`place.DENSE`) gives them all in a table."""
    depths: dict = {}  # (face, floor, depth) -> [(cut, floor point)]: one dimension, whichever features share it
    rounded: dict = {}  # (feature, view, radius) -> [(view, point, item)]: a feature's corners of one radius
    ids, tabled = _cut_ids(cuts, rows), set()
    for c in cuts:
        if c["k"] is None:
            continue
        item, k, n = c["item"], c["k"], c["normal"]
        shape = c["shape"]
        if c["depth"] is not None and shape not in ("round", "slot"):  # their callout gives their depth
            p = np.array(c["floor_pt"], float) if c.get("floor_pt") is not None else \
                np.array(a.shop.point(c["floor"]["location"]), float)
            depths.setdefault((_face_of(n), round(float(p[k]), KEY), round(c["depth"], KEY)), []).append((c, p))
        end_on = a.view_for(FACE_VIEWS[_face_of(n)])
        what = {"round": "hole", "slot": "slot", "prism": "notch", "other": "cut"}.get(
            shape, "pocket" if c["depth"] is not None else "cut-out")
        if end_on is None:
            a.notes.append(f"not placed: the {what} {item}'s location and plan sizes: no drawn view sees it end on")
            continue
        lo, hi, cut = c["lo"], c["hi"], ids[item]
        a.marks[end_on].append(_in_table(a, c, end_on, cut))
        if shape == "prism":  # its section's corners: a birdsmouth's seat and plumb cut, a trim's line
            for p in c["verts"]:
                for j in range(3):
                    if j != k:
                        a.ordinate(end_on, p, {"feature": item, "cut": cut, "corner": _pt(p), "end": _end(p[j], lo[j], hi[j]),
                                               "sizes": True}, axis=j)
            continue
        if shape == "round":
            centre, d = c["round"]
            for j in range(3):
                if j != k:
                    a.ordinate(end_on, centre, {"feature": item, "cut": cut, "corner": _pt(centre), "end": "centre"}, axis=j)
            text = f"⌀{a.num(d)} " + ("THRU" if c["depth"] is None else f"↧{a.num(c['depth'])}")
            plan = [AXES[j] for j in range(3) if j != k]
            covers = tuple(sorted({f"sized {item} {ax}" for ax in plan} |
                                  ({f"sized {item} {AXES[k]}"} if c["depth"] is not None else set())))
            a.callout(end_on, centre, text, d / 2, item, covers=covers, sized=(item,), cuts=(cut,))
            continue
        if shape == "slot":  # its ends' centres by ordinates, its width and length by a callout
            e0, e1, w = c["slot"]
            for e in (e0, e1):
                for j in range(3):
                    if j != k:
                        a.ordinate(end_on, e, {"feature": item, "cut": cut, "corner": _pt(e), "end": "centre"}, axis=j)
            length = float(np.linalg.norm(np.asarray(e1, float) - np.asarray(e0, float))) + w
            text = f"slot {a.num(w)} × {a.num(length)} " + ("THRU" if c["depth"] is None else f"↧{a.num(c['depth'])}")
            plan = [AXES[j] for j in range(3) if j != k]
            covers = tuple(sorted({f"sized {item} {ax}" for ax in plan} |
                                  ({f"sized {item} {AXES[k]}"} if c["depth"] is not None else set())))
            a.callout(end_on, e1, text, w / 2, item, covers=covers, sized=(item,), cuts=(cut,))
            continue
        if shape == "other":
            bore, edges = c.get("bore"), c.get("rounded")
            a.notes.append(f"{item}: located and sized by its box; " + (
                f"a ⌀{a.num(bore)} drilled at a slant to the shop axes, its angle not dimensioned" if bore else
                f"its edges along {AXES[edges[0]]} rounded R{a.num(edges[1])}" if edges else
                f"its walls lean {size_text(abs(c['taper']))}°, its outline not dimensioned" if c.get("taper") else
                "its shape is not dimensioned"))
            if bore:
                centre = (np.asarray(lo, float) + np.asarray(hi, float)) / 2
                text = f"⌀{a.num(bore)} (slant: see the model)"
                a.callout(end_on, centre, text, bore / 2, item, covers=(), sized=(item,), cuts=(cut,))
        for p, r in c.get("corners", ()):
            rounded.setdefault((c["feature"], end_on, round(r, KEY)), []).append((end_on, p, item))
        # dimensioned once: its floor's two corners' ordinates locate it and give its plan sizes
        for corner, end in ((lo, "lo"), (hi, "hi")):
            a.ordinate(end_on, corner, {"feature": item, "cut": cut, "corner": _pt(corner), "end": end, "sizes": True})
    for (_, _, r), points in rounded.items():
        view, p, _ = points[0]
        items = tuple(dict.fromkeys(i for _, _, i in points))
        a.callout(view, p, calls.edge_text("fillet", r, len(points)), 0.0, items[0], sized=items,
                  covers=[f"rounded {i}" for i in items], cuts=[ids[i] for i in items])
    for view, marks in a.marks.items():  # a view with so many that a table locates them gives their depths there
        dense = {m.text: i for i, m in enumerate(marks) if isinstance(m, CutOutMark)}
        for c in cuts if len(dense) > DENSE else ():
            i = dense.get(ids[c["item"]])
            if i is not None and c["depth"] is not None:
                a.records.append({"kind": "cut-out", "auto": True, "view": view, "feature": c["item"],
                                  "text": marks[i].size, "located": (), "sized": (c["item"],),
                                  "covers": (f"sized {c['item']} {AXES[c['k']]}",)})
                marks[i] = replace(marks[i], ref=("auto", len(a.records) - 1))
                tabled.add(c["item"])
    for group in depths.values():
        group = [(c, p) for c, p in group if c["item"] not in tabled]
        if not group:
            continue
        c, p = group[0]
        k, n = c["k"], c["normal"]
        if c["floor"] is None:  # a region's: its floor from the blank's face it opens on
            expr, basis = f"bbox({c['feature']})", {}
        else:
            expr, basis = c["floor"]["expr"], {c["floor"]["expr"]: c["floor"]}
        mouth = p + c["depth"] * np.sign(n[k]) * np.eye(3)[k]
        side = a.view_for([v for v in ("front", "right", "top", "back", "left", "bottom")
                           if v in a.views and a.views[v].shows(k)])
        items = tuple(x["item"] for x, _ in group)
        if side is None:
            a.notes.append(f"not placed: the depth of {', '.join(items)}: no drawn view shows it true")
            continue
        a.linear(side, p, mouth, k, c["depth"], expr, basis, sized=items, what="depth")


SOLID_TOL = 1e-6  # mm: a solid's face this near the blank's is given by the overall size


def _round_r(f) -> float | None:
    """The radius of a straight round solid (a `Cylinder`, a plain extrude of a circle: a tube's outside), else None."""
    sketch = getattr(f, "sketch", None)
    if getattr(f, "r", None) is not None and type(f).__name__ == "Cylinder":
        return float(f.r)
    if sketch is None or sketch.kind != "circle" or getattr(f, "until", None) is not None:
        return None
    if any(getattr(getattr(f, k, None), "value", getattr(f, k, None)) for k in ("taper", "twist")):
        return None
    return float(sketch.dims["r"])


def solid_items(result, node, frame) -> tuple[list, list]:
    """`(items, notes)`: each instance of each feature of `node`'s part that adds material (a non-cutting `Extrude`,
    `Box`, `Cylinder`, `Revolve` or `Loft`; a pattern's `f[0]`, `f[1]`, ...), in feature order: `{"item",
    "feature", "lo", "hi" (its box in the shop frame: the faces of it the body keeps, `bbox(<item>)`), "round"
    (a whole straight round's, `_round_r`: `(k, d)`, its axis' shop axis and its diameter; else None)}`. One `measure` finds no face of is
    noted and left out (the body lint then names it)."""
    a = _Auto(result, node, frame, ())
    out, notes = [], []
    for f in node.part.features:
        if not isinstance(f, (Extrude, Revolve, Loft)) or isinstance(f, Holes) or getattr(f, "cut", False):
            continue
        n = f.pattern_count
        for item in ([f.path] if n is None else [f"{f.path}[{i}]" for i in range(n)]):
            got = a.box(f"bbox({item})")
            if got is None:
                notes.append(f"not placed: the solid {item}: measure finds no face of it to dimension it by")
                continue
            rnd = None
            r = _round_r(f)
            axis = a.measured(f"{item}.side.axis") if r is not None else None
            if axis is not None:
                u = a.shop.direction(_vec(axis["value"]["direction"]))
                k = int(np.argmax(np.abs(u)))
                d = 2 * r
                if abs(abs(float(u[k])) - 1) < 1e-9 and all(abs(got[2][j] - got[1][j] - d) <= 1e-3
                                                             for j in range(3) if j != k):
                    rnd = (k, d)  # a whole round (one a cut or a join has trimmed is dimensioned by its box)
            out.append({"item": item, "feature": f.path, "lo": got[1], "hi": got[2], "round": rnd,
                        "expr": got[0]["expr"], "basis": {got[0]["expr"]: got[0]}})
    return out, notes


def body_needs(items, node) -> dict:
    """`{feature path: needs}`: what the `undimensioned-body` lint asks of each solid (`drawing.lint`): each instance
    of it located and sized along each shop axis, by its two faces' ordinates (`corner <i> x lo`, `... hi`) or by its
    size and location (`sized <i> x` with `located <i> x`: a cylinder's diameter and its axis); a `Sweep` by its path
    and its section."""
    out: dict = {f.path: (_any(f.path, "located"), _any(f.path, "sized")) for f in node.part.features
                 if isinstance(f, Sweep) and not f.cut}
    for it in items:
        i = it["item"]
        needs = tuple(((f"corner {i} {ax} lo", f"corner {i} {ax} hi"), (f"sized {i} {ax}", f"located {i} {ax}"))
                      for ax in AXES)
        out[it["feature"]] = out.get(it["feature"], ()) + needs
    return out


def _inner(a: _Auto, it, X) -> None:
    """The steps inside one solid (round two: an L-profile extrude's inner corner, the step-dims carry-over): each
    planar face of its own square to a shop axis that lies inside its box (not on its two faces there, nor the
    blank's), by its ordinate along that axis in the view that shows the axis true. A `Revolve`'s are its turned
    profile's (`_turned`)."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
    from OCP.GeomAbs import GeomAbs_Plane

    from aicad.kernel.lint_common import tight_bounds

    f = next((x for x in a.node.part.features if x.path == it["feature"]), None)
    if f is None or isinstance(f, Revolve) or a.node.local_body is None:
        return
    index = int(it["item"][len(f.path) + 1:-1]) if it["item"] != f.path else None
    rot, trsf = np.array(a.frame.rotation, float), a.frame.trsf()
    lo, hi = it["lo"], it["hi"]
    for key, tags in a.node.local_body.table.faces.items():
        if not any(t.feature is f and (index is None or t.index == index) for t in tags):
            continue
        face = key.face
        srf = BRepAdaptor_Surface(face)
        if srf.GetType() != GeomAbs_Plane:
            continue
        d = srf.Plane().Axis().Direction()
        u = rot @ np.array([d.X(), d.Y(), d.Z()])
        k = int(np.argmax(np.abs(u)))
        if abs(abs(float(u[k])) - 1) > 1e-9:
            continue
        b = tight_bounds(BRepBuilderAPI_Transform(face, trsf, True).Shape())
        z = (b[k] + b[k + 3]) / 2
        if min(abs(z - lo[k]), abs(z - hi[k]), abs(z), abs(z - X[k])) <= SOLID_TOL:
            continue
        view = a.view_for(SIZE_VIEWS[k])
        if view is None:
            continue
        p = np.array([(b[i] + b[i + 3]) / 2 for i in range(3)])
        a.ordinate(view, p, {"feature": it["item"], "corner": _pt(p), "end": "mid"}, axis=k)


def _steps(a: _Auto, items, size_rec) -> None:
    """Each solid's walls and steps (the M9 carry-over): its faces square to each shop axis by ordinates from the
    shop origin, in the view that shows the axis true (`SIZE_VIEWS`: `top` for X and Y, `front` for Z); a face on
    the blank's own is given by the overall size, which then covers it. A cylinder (a boss, a turned step): its
    diameter in a view showing it true, and its axis by ordinates; on a turned part (a cylinder as wide as the blank
    about its axis, whose overall size then reads as its diameter) one on that axis is placed by its centre line."""
    X = np.array(a.frame.size, float)

    def blank(k, end, item):
        rec = size_rec.get(k)
        if rec is not None:
            rec["covers"] = tuple(sorted(set(rec["covers"]) | {f"corner {item} {AXES[k]} {end}"}))
            return True
        return False

    def spans(it):  # a round as wide as the blank about the blank's axis: the part is turned about it
        return it["round"] is not None and all(abs(X[j] - it["round"][1]) <= 1e-3 and abs(
            it["lo"][j] + it["hi"][j] - X[j]) <= 2 * SOLID_TOL for j in range(3) if j != it["round"][0])
    turned = {it["round"][0] for it in items if spans(it)}
    for it in items:
        item, lo, hi, rnd = it["item"], it["lo"], it["hi"], it["round"]
        plan = () if rnd is None else tuple(j for j in range(3) if j != rnd[0])
        for k in range(3):
            view = a.view_for(SIZE_VIEWS[k])
            if k in plan:
                continue
            for end, val in (("lo", lo[k]), ("hi", hi[k])):
                if (abs(val) <= SOLID_TOL or abs(val - X[k]) <= SOLID_TOL) and blank(k, end, item):
                    continue
                if view is None:
                    a.notes.append(f"not placed: the {AXES[k].upper()} faces of the solid {item}: no drawn view "
                                   f"shows them true")
                    break
                p = np.array(lo, float)
                p[k] = val
                a.ordinate(view, p, {"feature": item, "corner": _pt(p), "end": end, "sizes": True}, axis=k)
        _inner(a, it, X)
        if rnd is None:
            continue
        k, d = rnd
        centre = (np.array(lo, float) + np.array(hi, float)) / 2
        for j in plan:  # its axis: by the centre line when on a turned part's, else by ordinates
            if k in turned and abs(centre[j] - X[j] / 2) <= SOLID_TOL:
                it.setdefault("on_axis", []).append(AXES[j])
                continue
            view = a.view_for(SIZE_VIEWS[j])
            if view is not None:
                p = np.array(lo, float)
                p[j] = centre[j]
                a.ordinate(view, p, {"feature": item, "corner": _pt(p), "end": "centre"}, axis=j)
        keys = {f"sized {item} {AXES[x]}" for x in plan} | {f"located {item} {ax}" for ax in it.get("on_axis", ())}
        whole = next((size_rec[x] for x in plan if x in size_rec), None) if spans(it) else None
        made = declared(a.node.part, it["feature"], shaft=True)
        fit = None if made is None else made.cls
        text = (f"⌀{a.num(d)}" if made is None  # hardware-fits §1; a graded fit adds its grades (tolerance values)
                else tolerance.fit_text(d, fit, strict=False, grades=made.grades))
        if whole is not None:  # the blank's own diameter (a turned part's largest): its overall size reads ⌀
            whole["text"], whole["what"] = text, "diameter"
            if fit is not None:
                whole["fit"] = tolerance.fit_name(fit)
            whole["covers"] = tuple(sorted(set(whole["covers"]) | keys))
            i = a.records.index(whole)
            for v, ms in a.marks.items():
                a.marks[v] = [replace(m, text=whole["text"]) if getattr(m, "ref", ()) == ("auto", i) else m
                              for m in ms]
            continue
        j = plan[0]
        view = a.view_for([v for v in ("front", "right", "top", "back", "left", "bottom")
                           if v in a.views and a.views[v].shows(j) and a.views[v].shows(k)])
        if view is None:
            a.notes.append(f"not placed: the diameter of the solid {item}: no drawn view shows it true")
            continue
        p, q = np.array(lo, float), np.array(lo, float)
        p[k] = q[k] = hi[k]
        q[j] = hi[j]
        before = len(a.records)
        a.linear(view, p, q, j, d, it["expr"], it["basis"], sized=(item,), what="diameter")
        rec = a.records[before]
        rec["text"], rec["covers"] = text, tuple(sorted(keys))
        if fit is not None:
            rec["fit"] = tolerance.fit_name(fit)
        a.marks[view][-1] = replace(a.marks[view][-1], text=rec["text"])


def feature_faces(node, f) -> list:
    """The faces of `node`'s own body that `f` made (any role), in the part's own axes."""
    body = node.local_body
    if body is None:
        return []
    return [key.face for key, tags in body.table.faces.items() if any(t.feature is f for t in tags)]


def turned_faces(node, frame, f):
    """`(k, centre, cylinders, planes, ends)` of the faces `f` made, in the shop frame, when they are all about one
    line along shop axis `k` (each cylinder, cone, sphere or torus on it, each plane square to it): `centre` a point of
    that line, `cylinders` `[(diameter, z0, z1)]` (their extent along `k`), `planes` the positions along `k` of the
    planes, `ends` `(lo, hi, tip_lo, tip_hi)` the box of all its faces (its widest diameter) and of its cones',
    spheres' and tori's (a dome's or a cone's deepest point; infinite where it has none); else None."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
    from OCP.GeomAbs import GeomAbs_Cone, GeomAbs_Cylinder, GeomAbs_Plane, GeomAbs_Sphere, GeomAbs_Torus

    from aicad.kernel.lint_common import tight_bounds

    rot = np.array(frame.rotation, float)
    trsf = frame.trsf()
    cylinders, planes, spheres, line = [], [], [], None
    box = [np.full(3, np.inf), np.full(3, -np.inf)]
    tips = [np.full(3, np.inf), np.full(3, -np.inf)]
    turned = {GeomAbs_Cylinder: "Cylinder", GeomAbs_Cone: "Cone", GeomAbs_Torus: "Torus"}
    for face in feature_faces(node, f):
        srf = BRepAdaptor_Surface(face)
        t = srf.GetType()
        if t not in (*turned, GeomAbs_Plane, GeomAbs_Sphere):
            continue
        b = tight_bounds(BRepBuilderAPI_Transform(face, trsf, True).Shape())
        lo, hi = np.array(b[:3]), np.array(b[3:])
        box = [np.minimum(box[0], lo), np.maximum(box[1], hi)]
        if t not in (GeomAbs_Plane, GeomAbs_Cylinder):  # a cone's, a dome's or a torus's own extent: its tips
            tips = [np.minimum(tips[0], lo), np.maximum(tips[1], hi)]
        if t == GeomAbs_Plane:
            n = srf.Plane().Axis().Direction()
            planes.append((rot @ np.array([n.X(), n.Y(), n.Z()]), lo, hi))
            continue
        if t == GeomAbs_Sphere:  # a sphere has no axis of its own: its centre is on the line (checked below)
            p = srf.Sphere().Location()
            spheres.append(np.array(frame.apply((p.X(), p.Y(), p.Z()))))
            continue
        ax = getattr(srf, turned[t])().Axis()
        d, p = ax.Direction(), ax.Location()
        u = rot @ np.array([d.X(), d.Y(), d.Z()])
        k = int(np.argmax(np.abs(u)))
        if abs(abs(float(u[k])) - 1) > 1e-9:
            return None
        c = np.array(frame.apply((p.X(), p.Y(), p.Z())))
        if line is None:
            line = (k, c)
        elif line[0] != k or any(abs(c[j] - line[1][j]) > 1e-6 for j in range(3) if j != k):
            return None
        if t == GeomAbs_Cylinder:
            cylinders.append((2 * float(srf.Cylinder().Radius()), float(lo[k]), float(hi[k])))
    if line is None and spheres:  # a dome alone: its axis is the one along which its faces lie off its centre
        off = np.abs((box[0] + box[1]) / 2 - spheres[0])
        k = int(np.argmax(off))
        if off[k] <= 1e-6 or any(off[j] > 1e-6 for j in range(3) if j != k):
            return None
        line = (k, spheres[0])
    if line is None:
        return None
    k, centre = line
    if any(abs(c[j] - centre[j]) > 1e-6 for c in spheres for j in range(3) if j != k):
        return None
    at = []
    for n, lo, hi in planes:
        if abs(abs(float(n[k])) - 1) > 1e-9:
            return None
        at.append(float(lo[k]))
    return k, centre, cylinders, sorted(set(round(z, 9) + 0.0 for z in at)), (box[0], box[1], tips[0], tips[1])


def _turned(a: _Auto, node) -> None:
    """Each `Revolve`'s profile on a turned part (round two: a bore's steps, a groove; the solid's own steps inside
    one sketch): each diameter it makes (but the blank's, the overall size) in a view showing its axis true, and each
    shoulder (a plane square to the axis, but the blank's ends) by its ordinate along the axis. An O-ring groove
    (`kits.fluid.Gland.section`, its sketch's `kit` "fluid") gets its floor's ISO 3601-2 fit (h9 in a piston, H9 in a
    bore) and its width's +0.25/0. A profile whose axis is off the blank's (a turned bore in a plate) has its centre
    located by ordinates in a view seeing it end on."""
    from aicad.core import iso286 as tol
    from aicad.kits.fluid.seals import GROOVE_FIT, GROOVE_WIDTH_TOL

    X = np.array(a.frame.size, float)
    drawn = a.__dict__.setdefault("diameters", {})  # (view, d): the record drawing it, which another's covers join
    for f in node.part.features:
        if not isinstance(f, Revolve):
            continue
        got = turned_faces(node, a.frame, f)
        if got is None:
            continue
        k, centre, cylinders, planes, ends = got
        plan = [j for j in range(3) if j != k]
        view = a.view_for([v for v in ("front", "top", "right", "back", "bottom", "left")
                           if v in a.views and a.views[v].shows(k)])
        if view is None:
            a.notes.append(f"not placed: the turned profile of {f.path}: no drawn view shows its axis true")
            continue
        j = next(i for i in plan if a.views[view].shows(i))
        v = a.views[view]
        i = 0 if v.kx != k else 1  # the view's coordinate across the axis: the ordinate's leader runs along it

        def at(c):
            q = np.array(centre, float)
            q[j] = c
            return v.flat(q)[i]
        near = min((0.0, float(X[j])), key=at)
        if any(abs(centre[i] - X[i] / 2) > 1e-3 for i in plan):  # off the blank's axis (its box's centre, to a µm)
            end_on = a.view_for([w for w in ("top", "front", "right", "back", "bottom", "left")
                                 if w in a.views and not a.views[w].shows(k)])
            if end_on is None:
                a.notes.append(f"not placed: the axis of {f.path}: no drawn view sees it end on")
            else:
                for i2 in plan:
                    a.ordinate(end_on, centre, {"feature": f.path, "corner": _pt(centre), "end": "centre"},
                               axis=i2)
        groove = getattr(f.sketch, "kit", None) == "fluid" and getattr(f, "cut", False)
        rs = [float(p[0].value if hasattr(p[0], "value") else p[0]) for p in f.sketch.dims.get("points", ())]
        for z in planes:
            if abs(z) <= SOLID_TOL or abs(z - X[k]) <= SOLID_TOL:
                continue
            p = np.array(centre, float)
            p[k] = z
            p[j] = near  # on the blank's outline nearer the ordinate's edge, where its leader starts
            a.ordinate(view, p, {"feature": f.path, "corner": _pt(p), "end": "mid"}, axis=k)
        for d, z0, z1 in sorted(cylinders):
            whole = all(abs(X[i] - d) <= 1e-3 for i in plan)
            keys = {f"sized {f.path}"} | {f"sized {f.path} {AXES[i]}" for i in plan}
            if whole:
                continue
            if (view, round(d, 6)) in drawn:  # another revolve's diameter, drawn once, sizes this one too
                rec = drawn[(view, round(d, 6))]
                rec["covers"] = tuple(sorted(set(rec["covers"]) | keys))
                continue
            zm = (z0 + z1) / 2
            p, q = np.array(centre, float), np.array(centre, float)
            p[k] = q[k] = zm
            p[j], q[j] = centre[j] - d / 2, centre[j] + d / 2
            a.linear(view, p, q, j, d, f"bbox({f.path})", {}, sized=(f.path,), what="diameter")
            rec = a.records[-1]
            drawn[(view, round(d, 6))] = rec
            text = f"⌀{a.num(d)}"
            if groove and rs and abs(d / 2 - min(rs)) <= 1e-6:
                text = tol.fit_text(d, GROOVE_FIT["piston"], strict=False)
            elif groove and rs and abs(d / 2 - max(rs)) <= 1e-6:
                text = tol.fit_text(d, GROOVE_FIT["rod"], strict=False)
            rec["text"], rec["covers"] = text, tuple(sorted(keys))
            a.marks[view][-1] = replace(a.marks[view][-1], text=text)
        lo, hi, tip_lo, tip_hi = ends
        tips = {round(float(z), 9) + 0.0 for z in (tip_lo[k], tip_hi[k]) if np.isfinite(z)}
        for z in sorted(tips):
            # a dome's or a cone's deepest point, which no plane of its own marks: an ordinate along the axis
            if abs(z) <= SOLID_TOL or abs(z - X[k]) <= SOLID_TOL or any(abs(z - w) <= SOLID_TOL for w in planes):
                continue
            p = np.array(centre, float)
            p[k] = z
            p[j] = near
            a.ordinate(view, p, {"feature": f.path, "corner": _pt(p), "end": "mid"}, axis=k)
        wide = max(float(hi[i] - lo[i]) for i in plan)
        if not any(abs(d - wide) <= 1e-6 for d, _, _ in cylinders) and all(X[i] - wide > 1e-3 for i in plan):
            # its widest diameter is no cylinder's (a cone's or a dome's mouth): drawn where it is widest
            z = float(lo[k]) if abs(float(lo[k])) <= SOLID_TOL or abs(float(lo[k]) - X[k]) <= SOLID_TOL \
                else float(hi[k])
            p, q = np.array(centre, float), np.array(centre, float)
            p[k] = q[k] = z
            p[j], q[j] = centre[j] - wide / 2, centre[j] + wide / 2
            a.linear(view, p, q, j, wide, f"bbox({f.path})", {}, sized=(f.path,), what="diameter")
            rec = a.records[-1]
            rec["text"] = f"⌀{a.num(wide)}"
            rec["covers"] = tuple(sorted({f"sized {f.path}"} | {f"sized {f.path} {AXES[i]}" for i in plan}))
            a.marks[view][-1] = replace(a.marks[view][-1], text=rec["text"])
        if groove and len(planes) == 2:  # its width, toleranced
            z0, z1 = planes
            p, q = np.array(centre, float), np.array(centre, float)
            p[k], q[k] = z0, z1
            p[j] = q[j] = float(X[j]) if near == 0.0 else 0.0  # on the far side, clear of the ordinates
            a.linear(view, p, q, k, z1 - z0, f"bbox({f.path})", {}, sized=(f.path,), what="groove width")
            text = tol.tol_text(z1 - z0, GROOVE_WIDTH_TOL)
            a.records[-1]["text"] = text
            a.marks[view][-1] = replace(a.marks[view][-1], text=text)


# the views a fillet's or chamfer's callout goes in, best first, among those that see its edges end on
EDGE_VIEWS = ("front", "top", "right", "back", "bottom", "left")


def _edge_faces(a: _Auto, node, f) -> list:
    """`[(shop point, long axis)]`: each face `f` made, a point on it (its parameters' middle, which a view seeing
    its edge end on draws on the arc or bevel) and the shop axis it runs along (its box's longest side)."""
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib

    out = []
    for key, tags in node.local_body.table.faces.items():
        if not any(t.feature is f for t in tags):
            continue
        face = key.face
        srf = BRepAdaptor_Surface(face)
        p = srf.Value((srf.FirstUParameter() + srf.LastUParameter()) / 2,
                      (srf.FirstVParameter() + srf.LastVParameter()) / 2)
        box = Bnd_Box()
        BRepBndLib.Add_s(face, box)
        lo, hi = box.CornerMin(), box.CornerMax()
        corners = np.array([a.frame.apply((x, y, z)) for x in (lo.X(), hi.X()) for y in (lo.Y(), hi.Y())
                            for z in (lo.Z(), hi.Z())])
        size = corners.max(axis=0) - corners.min(axis=0)
        out.append((np.array(a.frame.apply((p.X(), p.Y(), p.Z()))), int(np.argmax(size))))
    return sorted(out, key=lambda q: tuple(np.round(q[0], 6)))


def _edges(a: _Auto, node) -> None:

    for f in node.part.features:
        if not isinstance(f, (Fillet, Chamfer)):
            continue
        path = f.path
        got = a.box(f"bbox({path})")
        faces = _edge_faces(a, node, f) if got is not None else []
        # the view that sees an edge end on, where the arc or bevel is drawn, its leader to that face
        pick = next(((v, q) for v in EDGE_VIEWS if v in a.views for q, k in faces
                     if abs(float(a.views[v].axes[2][k])) > 1 - 1e-9), None)
        if pick is None and faces and a.views:
            pick = (next(iter(a.views)), faces[0][0])
        if got is None or pick is None:
            a.notes.append(f"not placed: the {type(f).__name__.lower()} {path}: "
                           f"{'measure finds none of its faces' if got is None else 'no orthographic view is drawn'}")
            continue
        view, point = pick
        reply, _, _ = got
        # its count the edges it rounds: one face each, but the edges of a face (`edges_of`) are one closed loop
        count = 1 if f.edges_of is not None else len(faces)
        kind = "fillet" if isinstance(f, Fillet) else "chamfer"
        size = float(f.r if kind == "fillet" else f.d)
        text = calls.edge_text(kind, size, count)
        a.records.append({"kind": "edge", "auto": True, "view": view, "feature": path, "edge": kind, "value": size,
                          "count": count, "text": text, "expr": reply["expr"], "basis": {reply["expr"]: reply},
                          "located": (path,), "sized": (path,), "covers": (f"located {path}", f"sized {path}")})
        a.marks[view].append(CalloutMark(a.views[view].flat(point), text, ref=("auto", len(a.records) - 1)))


def thread_designation(spec, tolerance: str | None) -> str:
    """An external thread's designation on a drawing (ISO 965-1, ISO 2904, ISO 6410-1), as its spec writes it and
    with its class: `M10×1.5-6g`, `Tr16×4-7e`, `Tr16×4LH-7e`, `G3/4A` (ISO 228-1); a printed thread (no class) its bare designation.
    A sealing pipe thread has no class: `R3/4`, `R3/4 LH` (ISO 7-1), `3/4-14 NPT`, `3/4-14 NPT-LH` (ASME B1.20.1);
    the hose thread its class after a hyphen, `3/4-11.5 NH-2A` (ASME B1.20.7: `-LH` last), a unified one `1/4-20 UNC-2A` (ASME B1.1)."""
    if spec.family in ("iso7", "npt", "nh", "unified"):
        left = ("" if spec.hand != "left" else " LH" if spec.family == "iso7" else "-LH")
        return spec.designation + (f"-{tolerance}" if tolerance else "") + left
    text = calls.thread_text(spec.designation) + ("LH" if spec.hand == "left" else "")
    if spec.family == "pipe":  # ISO 228-1 writes the class after the size: G3/4A
        return f"{text}{tolerance or ''}"
    return f"{text}-{tolerance}" if tolerance else text


def _thread_span(length: float, start, end, site):
    """`(p, q, u)`: where a thread `length` long starts and ends on its axis in the body, and its unit direction, from
    its `start` face's point, its `end` face's `(point, direction)` and its core (`site`), each None where the body has
    none; None with neither an end face nor a core. A face it lost is its `length` from the other where the core still
    reaches there (its lead-in takes up to `max(UNDER)` off the core), else where the core stops."""
    from aicad.thread.kernel.threads import UNDER

    if end is None and site is None:
        return None
    foot = max(UNDER)
    q, u = end if end is not None else (None, np.array(site.axis, float))
    core = None if site is None else (np.array(site.start, float), site.end())
    if start is None and end is None:
        p, q = core
        return p, (p + length * u if abs(site.length - length) <= 3 * foot else q), u

    def lost(whole, at):
        return whole if core is None or abs(float(np.dot(whole - at, u))) <= 2 * foot else at
    p = start if start is not None else lost(q - length * u, core and core[0])
    q = q if q is not None else lost(p + length * u, core[1])
    return p, q, u


def _threads(a: _Auto, node, profile) -> None:
    """Each external `Thread` (the vise's finding: a turned screw's thread had no callout): its designation and
    class (`thread_designation`) on a leader to its side, in the first drawn view that shows its axis true, and its
    length along the axis, in that view; the class is what the part's process gets (`ThreadSpec.form`). Its length is
    what the body keeps of it, from its start face to its end face; a face the body lost (fused into the collar it
    stands on, or cut off by a later feature) is where its core ends (`drawing_views.thread_sites`)."""
    from aicad.drawing.kernel.drawing_views import thread_sites
    from aicad.process import process_of
    from aicad.thread.feature import Thread

    sites = {s.feature: s for s in thread_sites(node, a.frame)}
    for f in node.part.features:
        if not isinstance(f, Thread):
            continue
        path = f.path
        start, end = a.measured(f"{path}.start.normal"), a.measured(f"{path}.end.normal")
        basis = {x["expr"]: x for x in (start, end) if x is not None}
        span = _thread_span(
            float(f.length), None if start is None else np.array(a.shop.point(start["location"]), float),
            None if end is None else (np.array(a.shop.point(end["location"]), float),
                                      np.array(a.shop.direction(end["value"]), float)), sites.get(path))
        if span is None:
            a.notes.append(f"not placed: the thread {path}: measure finds no end face of it, nor its core an "
                           f"axis along the shop's")
            continue
        p, q, u = span
        k = int(np.argmax(np.abs(u)))
        view = a.view_for([v for v in ("front", "top", "right", "back", "bottom", "left")
                           if v in a.views and a.views[v].shows(k)])
        if view is None or abs(abs(float(u[k])) - 1) > 1e-9:
            a.notes.append(f"not placed: the thread {path}: no drawn view shows its axis true")
            continue
        try:
            form = f.spec.form(external=True, process=process_of(node.part, profile).value, profile=profile)
            tol = form.tolerance
        except AicadError:  # the build formed it; a drawing never refuses over its class
            tol = None
        text = thread_designation(f.spec, tol)
        a.linear(view, p, q, k, abs(float(np.dot(q - p, u))), f"{path}.end.normal" if end is not None else f"bbox({path})", basis,
                 located=(path,), sized=(path,), what="thread length")
        a.records[-1]["covers"] = (f"located {path} {AXES[k]}", f"sized {path} {AXES[k]}")
        r = float(f.spec.major_d.value) / 2
        mid = (np.array(p) + np.array(q)) / 2
        a.callout(view, mid, text, r, path, covers=(f"sized {path}",), sized=(path,),
                  **{"thread": f.spec.label, "class": tol})


def _flats(a: _Auto, node) -> None:
    """Each `WrenchFlats` (the valve's finding 14): its size, `AF 36 hex` or `AF 41 (2 flats)`, on a leader to the
    flats, and their length from where they start along the axis, in the first drawn view that shows the axis true
    (its frame as the kernel cut it, `Built.drilled`)."""
    from aicad.core.flats import WrenchFlats

    drilled = getattr(node, "drilled", None) or {}
    for f in node.part.features:
        if not isinstance(f, WrenchFlats):
            continue
        path, frame = f.path, drilled.get((f, None))
        got = a.measured(f"bbox({path}.flat)")
        if frame is None or got is None:
            a.notes.append(f"not placed: the wrench flats {path}: measure finds none of their faces")
            continue
        o, n = np.array(frame.origin, float), np.array(frame.n, float)
        p, q = np.array(a.frame.apply(tuple(o))), np.array(a.frame.apply(tuple(o + f.length * n)))
        u = q - p
        k = int(np.argmax(np.abs(u)))
        view = a.view_for([v for v in ("front", "top", "right", "back", "bottom", "left")
                           if v in a.views and a.views[v].shows(k)])
        if view is None or abs(abs(float(u[k])) - f.length) > 1e-6:
            a.notes.append(f"not placed: the wrench flats {path}: no drawn view shows their axis true")
            continue
        a.linear(view, p, q, k, float(f.length), got["expr"], {got["expr"]: got}, located=(path,), sized=(path,),
                 what="flats length")
        a.records[-1]["covers"] = (f"located {path} {AXES[k]}", f"sized {path} {AXES[k]}")
        a.callout(view, (p + q) / 2, f.text, f.af / 2, path, covers=(f"sized {path}",), sized=(path,), af=f.af,
                  flats=f.flats)


def _keyseats(a: _Auto, node) -> None:
    """Each `mech.keyseat` (hardware-fits spec §1): its width with its class (P9 or N9) and its depth from the far
    side of the diameter, `d - t1` with DIN 6885-1's tolerance, on a leader to its floor in the first drawn view that
    sees the floor end on (its plan and depth are the pocket's own records)."""
    from aicad.kits.mech.fits import keyseats_of

    for ks in keyseats_of(node.part):
        path = f"{node.part.path}.{ks.name}"
        floor = a.measured(f"{path}.end.normal")
        if floor is None:
            a.notes.append(f"not placed: the keyseat {path}'s width and depth: measure finds no floor of it")
            continue
        u = a.shop.direction(floor["value"])
        k = int(np.argmax(np.abs(u)))
        face = ("+" if u[k] > 0 else "-") + AXES[k].upper()
        view = a.view_for(FACE_VIEWS[face]) or a.view_for(list(a.views))
        if view is None:
            a.notes.append(f"not placed: the keyseat {path}'s width and depth: no orthographic view is drawn")
            continue
        try:
            text = f"keyseat {ks.width_text()}, {ks.depth_text()} (⌀{a.num(ks.d)} - t1)"
        except tolerance.ToleranceError as err:
            text = f"keyseat {a.num(ks.key.b.value)} {ks.width_fit}, {ks.depth_text()} (⌀{a.num(ks.d)} - t1)"
            a.notes.append(err.message)
        a.callout(view, a.shop.point(floor["location"]), text, 0.0, path, covers=(f"sized {path}",), sized=(path,),
                  keyseat=ks.key.name, fit=ks.width_fit, depth=ks.depth)


OTHER_CUTS = {"Revolve": "revolve cut", "Loft": "loft cut", "HelicalSweep": "helical sweep cut", "Skin": "skin cut"}
OTHER = {"Shell": "shell"}


def _any(item: str, half: str) -> tuple:
    """A need met by `half` (`located`, `sized`) of `item` along any axis, an angle, or with none."""
    return tuple((f"{half} {item}{s}",) for s in ("", " x", " y", " z", " angle"))


def _cut_feature(path: str, source, recs):
    """The lint's `Feature` of a cut from its instances or regions (`cut_items`): each located along its plan axes
    and sized along them (a dimension between its faces, or both its corners) and along its depth."""
    from aicad.drawing.lint import LintFeature

    located, sized = [], []
    for c in recs:
        i = c["item"]
        if c.get("shape") == "outside":  # cut away outside the blank: the overall sizes give it
            continue
        if c["k"] is None:
            located.append(_any(i, "located"))
            sized.append(_any(i, "sized"))
            continue
        plan = [ax for j, ax in enumerate(AXES) if j != c["k"]]
        located += [((f"located {i} {ax}",),) for ax in plan]
        sized += [((f"sized {i} {ax}",), (f"corner {i} {ax} lo", f"corner {i} {ax} hi")) for ax in plan]
        if c["depth"] is not None:
            sized.append(((f"sized {i} {AXES[c['k']]}",),))
    return LintFeature(path, (), source, tuple(located), tuple(sized), items=tuple(c["item"] for c in recs))


def features(node, parent, rows, cuts) -> list:
    """The manufacturing features spec §10's lint (`drawing.lint`) asks of, as `lint.Feature`s, in feature order:
    each `Holes` (each hole located along the two shop axes square to its axis, and sized), each cutting `Extrude`
    instance of `cuts` (`cut_items`), each fillet, chamfer and `Draft`, each `Split`, each cutting `Sweep`
    (`drawing_forms`), each cutting `Revolve` (its profile, `_turned`) and external `Thread`, then each `Cut` of
    the part in its `parent` assembly that is no clip's mount (dimensioned from
    the region it removes, `drawing_regions`, when `cuts` holds it), each cut the drawing dimensions nothing of by
    itself (a `Loft`, a `HelicalSweep`, a `Shell`: `auto` False), and the clip mounts of `rows`
    last (at the part's line)."""
    from aicad.core.boolean import Cut
    from aicad.drawing.lint import LintFeature
    from aicad.cables.clips import MountCut
    from aicad.core.flats import WrenchFlats
    from aicad.thread.feature import Thread

    per: dict = {}
    for r in rows:
        per.setdefault(r.call.feature, []).append(r)

    def holes(path, source):
        got = per.pop(path, [])
        located = tuple(((f"located {r.hole} {ax}",),) for r in got for ax in _plan(r.face))
        return LintFeature(path, tuple(r.hole for r in got), source, located,
                       tuple(((f"sized {r.hole}",),) for r in got))

    by_feature: dict = {}
    for c in cuts:
        by_feature.setdefault(c["feature"], []).append(c)
    out, others = [], []
    for f in node.part.features:
        if isinstance(f, Holes):
            out.append(holes(f.path, f._source))
        elif f.path in by_feature:
            out.append(_cut_feature(f.path, f._source, by_feature[f.path]))
        elif isinstance(f, (Fillet, Chamfer, Draft)) or isinstance(f, Sweep) and f.cut:
            out.append(LintFeature(f.path, (), f._source, (_any(f.path, "located"),), (_any(f.path, "sized"),),
                               items=(f.path,)))
        elif isinstance(f, Split):  # its plane is all there is of it
            out.append(LintFeature(f.path, (), f._source, (_any(f.path, "located"),), (), items=(f.path,)))
        elif isinstance(f, Revolve) and getattr(f, "cut", False):  # its profile (`_turned`): shoulders, diameters
            out.append(LintFeature(f.path, (), f._source, (_any(f.path, "located"),), (((f"sized {f.path}",),),),
                               items=(f.path,)))
        elif isinstance(f, (Thread, WrenchFlats)):  # its callout sizes it (a designation, AF), its length locates it
            out.append(LintFeature(f.path, (), f._source, (_any(f.path, "located"),), (((f"sized {f.path}",),),),
                               items=(f.path,)))
        else:
            kind = OTHER_CUTS.get(type(f).__name__) if getattr(f, "cut", False) else OTHER.get(type(f).__name__)
            if kind is not None:
                others.append(LintFeature(f.path, (), f._source, (_any(f.path, "located"),), (_any(f.path, "sized"),),
                                      auto=False, kind=kind, items=(f.path,)))
    for f in (parent.part.features if parent is not None else ()):
        if isinstance(f, Cut) and f.path in by_feature:  # read from the region it removed (drawing_regions)
            others.append(_cut_feature(f.path, f._source, by_feature[f.path]))
        elif isinstance(f, Cut) and not isinstance(f, MountCut) and f.target is node.part:
            others.append(LintFeature(f.path, (), f._source, (_any(f.path, "located"),), (_any(f.path, "sized"),),
                                  auto=False, kind="assembly cut", items=(f.path,)))
    out += others
    return out + [holes(k, node.part._source) for k in list(per)]


def guests(node, parent) -> tuple[dict, tuple]:
    """`(mounts, paths)`: what of `parent` (the assembly holding `node`) a drawing of `node`'s part may name besides
    the part itself: each clip screwed to it and each `Cut` of it (`paths`); `mounts` maps a clip's
    path and its mount cut's to its mount's feature (`<clip> mount`, the hole table's)."""
    from aicad.core.boolean import Cut
    from aicad.cables.clips import MountCut

    if parent is None:
        return {}, ()
    own = node.part
    mounts, paths = {}, []
    for child in parent.children.values():
        if has(child.part, "clip") and getattr(child.part.host, "path", None) == own.path:
            mounts[child.part.path] = f"{child.part.path} mount"
            paths.append(child.part.path)
    for f in parent.part.features:
        if isinstance(f, Cut) and f.target is own:
            paths.append(f.path)
            if isinstance(f, MountCut):
                mounts[f.path] = f"{f.tools[0].path} mount"
    return mounts, tuple(paths)


def _plan(face: str) -> tuple:
    """The two shop axes square to a hole drilled from `face` (`+Z`): those its ordinates locate it along."""
    return tuple(ax for ax in AXES if ax != face[1].lower())


def _under(ref: str, path: str) -> bool:
    return bool(path) and (ref == path or ref.startswith((path + ".", path + "[")))


def _whole(ref: str, path: str) -> bool:
    """Whether `ref` names the feature at `path` as a whole (itself or a role of it), not one instance."""
    return bool(path) and (ref == path or ref.startswith(path + "."))


def _on_axis(p, r) -> bool:
    k = "XYZ".index(r.face[1])
    return p is not None and all(abs(float(p[j]) - (r.x, r.y, r.z)[j]) < 1e-6 for j in range(3) if j != k)


def _in_box(p, c) -> bool:
    return p is not None and c["lo"] is not None and all(
        c["lo"][j] - 1e-6 <= float(p[j]) <= c["hi"][j] + 1e-6 for j in range(3))


def declared_covers(rec: dict, rows, cuts, mounts: dict, others=()) -> tuple:
    """The coverage keys (`drawing.lint`) of the declared dimension `rec` (`kernel.drawing_dims`, its `refs`; fix
    it covers only the holes and cut instances it names, and a distance only along its own direction, a
    shop axis (one at a slant covers none). A ref names a hole by its `measure` path, or by its feature's (for a
    clip's mount: the clip or its mount cut, which `mounts` maps to the mount's feature) when the dimension's point
    on that ref lies on the hole's axis; a cut instance of `cuts` by its path, or by its feature's when the point
    lies in its extent; a fillet, chamfer or other cut (`others`, their paths) by its path. A diameter of a whole
    `Holes` sizes each of its holes. A distance between two refs of one thing sizes it along its direction; one
    naming it with something else locates it there, and sizes a pocket's depth when the direction is its depth axis.
    An angle sizes a cut it names."""
    refs = rec.get("refs") or ()
    kind = rec["kind"]
    pts = (rec.get("a_pt"), rec.get("b_pt")) if kind == "distance" else (None, None)
    u = rec.get("direction")
    ax = None
    if kind == "distance" and u is not None:
        k = int(np.argmax(np.abs(u)))
        ax = AXES[k] if abs(float(u[k])) > 1 - 1e-6 else None
    named = []  # per ref: [(key stem, depth axis or None, is a hole)]
    for ref, p in zip(refs, pts):
        got = []
        exact = any(_under(ref, r.path) for r in rows)
        for r in rows:
            f = r.call.feature
            whole = _whole(ref, f) or any(_under(ref, g) and m == f for g, m in mounts.items())
            part = not exact and _under(ref, f)  # an instance no row names alone: its holes on the point's axis
            if _under(ref, r.path) or (whole and (kind != "distance" or _on_axis(p, r))) or (part and _on_axis(
                    p if kind == "distance" else rec.get("a_pt"), r)):
                got.append((r.hole, None, True))
        for c in cuts:
            if _under(ref, c["item"]) or (_whole(ref, c["feature"]) and (kind != "distance" or _in_box(p, c))):
                got.append((c["item"], None if c["k"] is None or c["depth"] is None else AXES[c["k"]], False))
        got += [(path, None, False) for path in others if _under(ref, path)]
        named.append(got)
    out = set()
    if kind == "diameter":
        out |= {f"sized {x}" for x, _, _ in named[0]}
    elif kind == "angle":
        out |= {f"sized {x} angle" for got in named for x, _, hole in got if not hole}
    elif ax is not None:
        both = {x for x, _, _ in named[0]} & {x for x, _, _ in named[1]} if len(named) == 2 else set()
        for got in named:
            for x, depth, hole in got:
                if hole:
                    out.add(f"located {x} {ax}")
                elif x in both:
                    out.add(f"sized {x} {ax}")
                else:
                    out.add(f"located {x} {ax}")
                    if depth == ax:
                        out.add(f"sized {x} {ax}")
    return tuple(sorted(out))


def auto_dims(result, node, parent, frame, profile, drawn, rows=None, cuts=None,
              solids=None) -> tuple[list, dict, list]:
    """`(records, marks, notes)`: the automatic dimensions of the made part `node` (its `parent` the `Built` holding
    its clips) in its shop `frame`, on the `drawn` views (the module docstring); `marks` maps a view to its marks,
    `notes` says what was not placed and the callouts' gaps. `rows`: its hole table (`hole_rows`) and `cuts` its
    cutting extrudes (`cut_items`, with their notes) and `solids` its solids (`solid_items`) where the caller has them."""
    from aicad.drawing.kernel.drawing_forms import drafts, splits, sweeps
    from aicad.hole.kernel.fab_holes import hole_rows

    a = _Auto(result, node, frame, drawn, places_of(node.part, profile))
    size_recs = _sizes(a, node.part.path, frame)
    if rows is None:
        rows, _ = hole_rows(node, frame, profile, {}, assembly=parent)
    _holes(a, rows)
    if cuts is None:
        cuts = cut_items(result, node, frame)
    items, notes = cuts
    a.notes += notes
    _pockets(a, items, rows)
    _edges(a, node)
    _threads(a, node, profile)
    _flats(a, node)
    _keyseats(a, node)
    _turned(a, node)
    sweeps(a, node)
    drafts(a, node)
    splits(a, node)
    got, notes = solid_items(result, node, frame) if solids is None else solids
    a.notes += notes
    _steps(a, got, size_recs)
    a.finish_ordinates()
    return a.records, a.marks, a.notes
