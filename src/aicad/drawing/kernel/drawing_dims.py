"""A part's declared drawing (M9 spec §7, M9b Task 7): its `drawing()` run with the error isolation `checks()` has, and
each `Dim` it yields resolved by `measure` on the build into a plain record in the part's shop frame. Kernel.

- **`run_drawing(node)`**: the declarations (`Dim`, `Section`, `Detail`, `Note`, `Auto`) in order, each `Section`
  turned from the part's own axes into its shop frame (`drawing_section.to_shop`). An exception in the user's
  `drawing()` is an `AicadError` (`user-code-error`, at the user's line, as a check's would be: `_build`'s
  `_classify`); anything yielded that is no declaration is `bad-drawing-args`; an aicad bug propagates. Within
  `declarations_as(path, decls)` the part at `path` yields `decls` instead (the fab pack's drawing without the
  declarations that failed: `drawing_export`).
- **References:** a ref, feature, datum, port or part is its path (`str(x)`, which `aicad.paths.resolve` reads
  back); a string is first a path from under the part's own path (`"cb[0]"`: one hole of a `Holes`, which Python
  cannot index; `"body.top"` is this part's even when the root has a `body` too), then one as `measure` takes it
  (full, or from under the root's name). A path that names nothing, or nothing of this part, is `unknown-path`, with
  the close matches under the part; besides the part's own, a clip screwed to it and a `Cut` of it in its assembly
  (`drawing_auto.guests`: `c_mount.faces`, a clip mount's hole) may be named (fix batch 6). A `Datum.axial` is a plane (it answers `.normal`), so it measures as a plane,
  never as the axis it contains.
- **The expression** (`expr`): `distance(a, b)`, `a.diameter` or `angle(a, b)`, run by `measure_expr.measure`; its
  refusals pass through with their codes (`unknown-path`, `not-measurable`, `ambiguous-measure`). Each ref is also
  asked for its `.normal` (planar faces, a datum) and its `.axis` (a hole, cylinders), which say which of spec §7's
  cases it is; those replies are the record's `basis` with `expr`'s.
- **Measuring direction** (spec §7), from the replies, in the shop frame:
  - two parallel planes: square to them, between the reply's nearest points; the value is their separation along
    the normal, which is the reply's value whenever the nearest points lie square across (faces that overlap seen
    along the normal), and stays the separation when they don't (two steps' tops);
  - a plane and a hole's axis parallel to it: the axis's point to the plane, square to it;
  - two parallel hole axes: axis to axis, square to them, or along the part's own `along` axis turned into the
    shop frame (which must be square to them, with the axes apart along it); refusals name both (`along part x
    (shop y)`);
  - otherwise: the reply's two nearest points, its value.
- **Locations** go world → the part's own axes (`Built.to_local`, the inverse of its world placement) → the shop
  frame (`ShopFrame.apply`).
- **The view:** the given one, refused (`bad-drawing-args`) when it does not show the dimension true: a distance's
  measuring line at a slant or end on, an angle's plane at a slant or edge on, a diameter's axis neither end on nor
  side on; the refusal names the views that show it true (and says to add one with `views=` when none is drawn).
  Else the first drawn view that shows it true (a diameter: the one that sees its circle; one with no axis, a
  sphere's, the first drawn); with none drawn, refused naming the standard views that would, and a distance or
  angle no standard view shows true (a line at a slant to all three axes) is refused, never drawn foreshortened.
  The iso is never one.
- **Refusals** carry the `Dim`'s own line (`Dim.source`) when they have no other.
- **The record** (`Sheet.dims`): `{"expr", "value", "kind", "a_pt", "b_pt", "direction", "view", "tol", "fit",
  "text", "basis", "located", "sized", "nominal", "limits", "source"}`, points and direction in the shop frame (an
  angle's `direction` is the axis its plane turns about; a diameter's its axis, or None), `basis` the `measure`
  replies the value was read from, by expression; `refs` the full paths it names; `located` the features a distance or an angle names (each ref's feature: `cb[0]` is of `cb`), `sized`
  the one a diameter names, which spec §10's lint (`drawing.lint`) reads; `nominal` and `limits` (`(low, high)`
  mm) the drawn size and limits of a toleranced one (`tolerance.bounds`: on the `Dim`'s `nominal=`, else the value
  to 0.001mm; a diameter's text is drawn on the same size), None else,
  which spec §11's `drawing-tolerance` warning reads (`drawing.lint.out_of_tolerance`); `source` the `Dim`'s line.
  `mark(record, axes)` turns it into the `DimMark` its view draws."""
from contextlib import contextmanager
from contextvars import ContextVar

import numpy as np

from aicad.core import iso286 as tolerance
from aicad.drawing.decl import AXES, DECLARATIONS, Dim, Section, refused
from aicad.drawing.dimension import DimMark
from aicad.errors import AicadError
from aicad.drawing.kernel.drawing_views import VIEWS, to_view, view_axes
from aicad.kernel.measure_expr import measure
from aicad.paths import UnknownPathError, resolve, resolve_from_root

PARALLEL = 1e-6  # |sin| or |cos| under this: parallel, square
ORTHO = tuple(v for v in VIEWS if v != "iso")
_INSTEAD: ContextVar[dict | None] = ContextVar("aicad_drawing_instead", default=None)


# --- drawing() -----------------------------------------------------------------------------------------------------


@contextmanager
def declarations_as(path: str, decls: list):
    """While open, `run_drawing` of the part at `path` gives `decls` (already run) instead of running `drawing()`."""
    token = _INSTEAD.set({**(_INSTEAD.get() or {}), path: list(decls)})
    try:
        yield
    finally:
        _INSTEAD.reset(token)


def run_drawing(node, frame=None) -> list:
    """The declarations `node`'s part's `drawing()` yields, in order (the module docstring); `frame` its shop frame
    where the caller has it."""
    instead = (_INSTEAD.get() or {}).get(node.part.path)
    if instead is not None:
        return list(instead)
    got = _run_drawing(node)
    if any(isinstance(d, Section) for d in got):
        from aicad.drawing.kernel.drawing_section import to_shop
        from aicad.kernel.shop_frame import shop_frame

        frame = frame if frame is not None else shop_frame(node, None)  # the frame reads no profile
        got = [to_shop(d, frame) if isinstance(d, Section) else d for d in got]
    return got


def _run_drawing(node) -> list:
    from aicad._build import USER_CODE_ERROR, _classify, _exception_text, exit_text

    part = node.part
    try:
        got = part.drawing()
        if got is None:
            return []
        if isinstance(got, DECLARATIONS):
            got = [got]  # `return Dim.distance(...)` instead of `yield`
        if not hasattr(got, "__iter__"):
            raise refused(f"drawing() must yield Dim, Section, Detail, Note or Auto declarations, got {got!r}",
                          part.path)
        out = []
        for d in got:
            if not isinstance(d, DECLARATIONS):
                raise refused(f"drawing() must yield Dim, Section, Detail, Note or Auto declarations, got {d!r}",
                              part.path)
            out.append(d)
        return out
    except AicadError as err:
        if err.path is None:
            err.path = part.path
        if err.source is None:
            err.source = _classify(err)[1] or part._source
        raise
    except (Exception, SystemExit) as err:
        is_user, source, _ = _classify(err) if isinstance(err, Exception) else (True, None, None)
        if not is_user:
            raise
        text = exit_text(err, "drawing()") if isinstance(err, SystemExit) else _exception_text(err)
        raise AicadError(f"{part.path}.drawing() failed: {text}", path=part.path, source=source or part._source,
                         code=USER_CODE_ERROR) from err


# --- references and measure ----------------------------------------------------------------------------------------


def ref_path(root, node, ref, guests=()) -> str:
    """The full path of `ref` (the module docstring), refused (`unknown-path`) unless it names something of `node`
    or under one of `guests` (`drawing_auto.guests`: a clip screwed to it, a cut of it in its assembly)."""
    own = node.part.path
    if isinstance(ref, str):
        text, first = ref.strip(), None
        for cand in (f"{own}.{text}", text):  # under the part first: its own `body.top` before the root's
            try:
                full, _ = resolve_from_root(root.part, cand)
                break
            except UnknownPathError as err:
                first = first or err  # the candidate under the part: its close matches are the part's
        else:
            raise first
    else:
        full = str(ref)
        resolve(root.part, full)
    if not any(full == g or full.startswith((g + ".", g + "[")) for g in (own, *guests)):
        raise UnknownPathError(f"{full} is not of {own}: a drawing's dimension measures its own part (a path under "
                               f"{own})", path=full)
    return full


def _measured(result, expr: str) -> dict:
    """`measure`'s reply, its refusal raised with its code."""
    got = measure(result, expr)
    if "error" in got:
        err = got["error"]
        raise AicadError(err["message"], path=expr, code=err["code"])
    return got


def _try(result, expr: str) -> dict | None:
    got = measure(result, expr)
    return None if "error" in got else got


def _vec(q) -> np.ndarray:
    return np.array([float(v["value"]) if isinstance(v, dict) else float(v) for v in q])


def _unit(v):
    n = float(np.linalg.norm(v))
    return None if n < 1e-12 else v / n


class _Shop:
    """World points and directions into `node`'s shop frame."""

    def __init__(self, node, frame):
        self.node, self.frame = node, frame
        self.o = np.array(frame.apply(node.to_local((0.0, 0.0, 0.0))))

    def point(self, p) -> np.ndarray:
        return np.array(self.frame.apply(self.node.to_local(tuple(float(c) for c in p))))

    def direction(self, d) -> np.ndarray:
        return _unit(self.point(d) - self.o)

    def own_axis(self, name: str) -> tuple:
        """`(k, text)`: the part's own axis `name` as a shop-frame unit vector, and `part x (shop -y)`."""
        k = np.array(self.frame.rotation, float)[:, AXES.index(name)]
        i = int(np.argmax(np.abs(k)))
        return k, f"part {name} (shop {'-' if k[i] < 0 else ''}{AXES[i]})"


def _kind_of(result, path: str, shop: _Shop, basis: dict):
    """`("plane", point, normal)`, `("axis", point, direction)` or `(None, None, None)`, in the shop frame."""
    got = _try(result, f"{path}.normal")
    if got is not None and isinstance(got["value"], list) and len(got["value"]) == 3:
        basis[got["expr"]] = got
        return "plane", shop.point(got["location"]), shop.direction(got["value"])
    got = _try(result, f"{path}.axis")
    if got is not None and isinstance(got["value"], dict):
        basis[got["expr"]] = got
        return "axis", shop.point(_vec(got["value"]["point"])), shop.direction(got["value"]["direction"])
    return None, None, None


def _parallel(u, v) -> bool:
    return float(np.linalg.norm(np.cross(u, v))) < PARALLEL


def _square(u, v) -> bool:
    return abs(float(np.dot(u, v))) < PARALLEL


def _text_length(value: float, d: Dim) -> str:
    return tolerance.tol_text(value, d.tol) if d.tol is not None else tolerance.num(value, 3)


def _distance(result, node, d: Dim, a: str, b: str, shop: _Shop, basis: dict) -> dict:
    expr = f"distance({a}, {b})"
    got = _measured(result, expr)
    basis[expr] = got
    value = float(got["value"]["value"])
    p, q = (shop.point(x) for x in got["location"])
    ka, pa, ua = _kind_of(result, a, shop, basis)
    kb, pb, ub = _kind_of(result, b, shop, basis)
    case = "nearest"
    if d.along is not None and not (ka == kb == "axis" and _parallel(ua, ub)):
        raise refused(f"Dim.distance({a}, {b}, along={d.along!r}): along= is for two parallel hole axes; these are "
                      f"{ka or 'neither a plane nor an axis'} and {kb or 'neither a plane nor an axis'}", node.part.path)
    if ka == kb == "plane" and _parallel(ua, ub):
        case, n = "planes", ua
        s = float(np.dot(q - p, n))
        if abs(s) < 1e-9:
            raise refused(f"Dim.distance({a}, {b}): they lie in one plane, so there is no distance to dimension",
                          node.part.path)
        value, a_pt, b_pt = abs(s), p, q
        direction = n if s >= 0 else -n
    elif {ka, kb} == {"plane", "axis"} and _square(ua if ka == "axis" else ub, ub if ka == "axis" else ua):
        case = "plane-axis"
        n = ua if ka == "plane" else ub
        on_plane = p if ka == "plane" else q
        axis_pt = pb if ka == "plane" else pa
        a_pt, b_pt = (on_plane, axis_pt) if ka == "plane" else (axis_pt, on_plane)
        s = float(np.dot(b_pt - a_pt, n))
        value, direction = abs(s), (n if s >= 0 else -n)
    elif ka == kb == "axis" and _parallel(ua, ub):
        case = "axes"
        w = pb - pa
        perp = w - float(np.dot(w, ua)) * ua
        if d.along is not None:
            k, named = shop.own_axis(d.along)
            if not _square(ua, k):
                raise refused(f"Dim.distance({a}, {b}, along={d.along!r}): the axes run along {_v(ua)} in the shop "
                              f"frame, not square to along {named}, so they have no distance along it",
                              node.part.path)
            s = float(np.dot(perp, k))
            if abs(s) < 1e-9:
                raise refused(f"Dim.distance({a}, {b}, along={d.along!r}): the axes are 0 apart along {named}, so "
                              f"they have no distance along it (they are apart across it: drop along= or give the "
                              f"other axis)", node.part.path)
            value, direction = abs(s), (k if s >= 0 else -k)
            a_pt, b_pt = pa, pa + perp
        else:
            value = float(np.linalg.norm(perp))
            if value < 1e-9:
                raise refused(f"Dim.distance({a}, {b}): the two axes are one line, so there is no distance between "
                              f"them", node.part.path)
            direction, a_pt, b_pt = perp / value, pa, pa + perp
    else:
        if value < 1e-9:
            raise refused(f"Dim.distance({a}, {b}): they touch (distance 0), so there is nothing to dimension",
                          node.part.path)
        a_pt, b_pt, direction = p, q, _unit(q - p)
    return {"expr": expr, "value": value, "kind": "distance", "case": case, "a_pt": a_pt, "b_pt": b_pt,
            "direction": direction, "text": _text_length(value, d)}


def _diameter(result, node, d: Dim, a: str, shop: _Shop, basis: dict) -> dict:
    expr = f"{a}.diameter"
    got = _measured(result, expr)
    basis[expr] = got
    value = float(got["value"]["value"])
    centre = shop.point(got["location"]) if "location" in got else None
    kind, _, axis = _kind_of(result, a, shop, basis)  # a disc's normal is its axis
    if centre is None:
        raise refused(f"Dim.diameter({a}): measure gives no centre for it, so it cannot be drawn", node.part.path)
    size = tolerance.drawn_nominal(value, d.nominal)  # the given nominal, else the modelled size to 0.001mm
    if d.fit is not None:
        text = tolerance.fit_text(size, d.fit, strict=False)
    else:
        text = "⌀" + _text_length(size, d)
    return {"expr": expr, "value": value, "kind": "diameter", "case": kind or "circle", "a_pt": centre,
            "b_pt": None, "direction": axis, "text": text}


def _angle(result, node, d: Dim, a: str, b: str, shop: _Shop, basis: dict) -> dict:
    expr = f"angle({a}, {b})"
    got = _measured(result, expr)
    basis[expr] = got
    value = float(got["value"]["value"])
    ka, pa, ua = _kind_of(result, a, shop, basis)
    kb, pb, ub = _kind_of(result, b, shop, basis)
    if ka is None or kb is None:
        raise refused(f"Dim.angle({a}, {b}): each must be planar faces or a datum, or one axis (a hole, cylinders)",
                      node.part.path)
    turn = _unit(np.cross(ua, ub))
    if turn is None:
        raise refused(f"Dim.angle({a}, {b}): they are parallel ({tolerance.num(value, 2)}°), so no view shows an "
                      f"angle between them", node.part.path)
    arms = [np.cross(turn, u) if k == "plane" else u for k, u in ((ka, ua), (kb, ub))]
    return {"expr": expr, "value": value, "kind": "angle", "case": f"{ka}-{kb}", "a_pt": pa, "b_pt": pb,
            "direction": turn, "arms": arms, "text": f"{tolerance.num(value, 2)}°"}


def _v(u) -> str:
    return "(" + ", ".join(tolerance.num(float(c), 3) for c in u) + ")"


# --- the view ------------------------------------------------------------------------------------------------------


def _looks(name) -> np.ndarray:
    return np.array(VIEWS[name][0], float)


def _view_of(rec: dict, d: Dim, drawn: list, path: str) -> str:
    """The view `rec` is drawn in (the module docstring), refused when the given one cannot show it."""
    kind, u = rec["kind"], rec["direction"]

    def badness(name) -> float:  # 0 shows it true; 1 cannot show it; between: foreshortened
        if u is None:
            return 0.0
        c = abs(float(np.dot(u, _looks(name))))
        if kind == "distance":
            return 0.0 if c < PARALLEL else c
        if kind == "angle":
            return 0.0 if c > 1 - PARALLEL else 1.0 - c
        return 0.0 if c > 1 - PARALLEL else 0.5 if c < PARALLEL else 1.0  # a diameter: end on, side on, else no

    def shows(names) -> list:
        best = min((badness(n) for n in names), default=1.0)
        if kind != "diameter" and best > 0.0:  # a distance or an angle is drawn true or not at all
            return []
        return [n for n in names if badness(n) == best and best < 1 - PARALLEL]

    where = f"the dimension {rec['expr']}"
    slant = (f"no standard view shows it true: its {'measuring line' if kind == 'distance' else 'plane'} is at a "
             f"slant to every one (shop direction {_v(u)}); dimension it between faces or axes one view sees square"
             if u is not None else "")
    if d.view is not None:
        if d.view == "iso":
            raise refused(f"{where} cannot go in the iso: a pictorial view foreshortens every line; give "
                          f"view={(shows(drawn) or shows(ORTHO) or ['front'])[0]!r}", path)
        if d.view not in VIEWS:
            raise refused(f"{where}: no view {d.view!r}: the views are {', '.join(ORTHO)}", path)
        if d.view not in drawn:
            raise refused(f"{where}: view {d.view} is not drawn (drawn: {', '.join(drawn)})", path)
        bad = badness(d.view)
        if bad > 0.0 and (kind != "diameter" or bad >= 1 - PARALLEL):
            what = {"distance": "its measuring line end on" if bad >= 1 - PARALLEL else
                    "its measuring line at a slant (foreshortened)",
                    "angle": "its plane edge on" if bad >= 1 - PARALLEL else "its plane at a slant (foreshortened)",
                    "diameter": "its axis at a slant"}[kind]
            better = shows(ORTHO)
            if not better and kind != "diameter":
                raise refused(f"{where}: view {d.view} sees {what}; {slant}", path)
            raise refused(f"{where}: view {d.view} sees {what}; put it in {' or '.join(better) or 'another view'}, "
                          f"which shows it true{'' if set(better) & set(drawn) else ' (add it with views=)'}", path)
        return d.view
    got = shows(drawn)
    if not got:
        better = shows(ORTHO)
        if not better and kind != "diameter":
            raise refused(f"{where}: {slant}", path)
        raise refused(f"{where}: no drawn view shows it ({', '.join(drawn) or 'none'}); "
                      f"{' or '.join(better) or 'no standard view'} shows it true: add it with views=", path)
    return got[0]


# --- the declared dimensions ---------------------------------------------------------------------------------------


def _feature_of(node, path: str | None) -> str | None:
    """The path of `node`'s feature that `path` names or lies under (`cb[0]`, `cb.top` are of `cb`), None for none."""
    if path is None:
        return None
    for f in node.part.features:
        fp = getattr(f, "path", None)
        if fp and (path == fp or path.startswith((fp + ".", fp + "["))):
            return fp
    return None


def resolve_dims(result, node, frame, dims, drawn=ORTHO, guests=()) -> list[dict]:
    """Each `Dim` of `dims` as its record (the module docstring), in order, its view one of `drawn`; a ref may also
    name something under `guests` (`ref_path`)."""
    root = result.built
    shop = _Shop(node, frame)
    drawn = [n for n in drawn if n in ORTHO]
    out = []
    for d in dims:
        basis: dict = {}
        b = None
        try:
            a = ref_path(root, node, d.a, guests)
            if d.kind == "diameter":
                rec = _diameter(result, node, d, a, shop, basis)
            else:
                b = ref_path(root, node, d.b, guests)
                rec = (_distance if d.kind == "distance" else _angle)(result, node, d, a, b, shop, basis)
            rec["view"] = _view_of(rec, d, drawn, node.part.path)
        except AicadError as err:
            if err.source is None:
                err.source = d.source
            raise
        rec.update(tol=d.tol, fit=d.fit, along=d.along, basis=basis, source=d.source,
                   refs=(a,) if b is None else (a, b))
        got = tolerance.bounds(rec["value"], d.tol, d.fit, d.nominal) if d.kind != "angle" else None
        rec["nominal"], rec["limits"] = (got[0], got[1:]) if got is not None else (None, None)
        named = tuple(dict.fromkeys(f for f in (_feature_of(node, a), _feature_of(node, b)) if f is not None))
        rec["located"], rec["sized"] = ((), named) if d.kind == "diameter" else (named, ())
        for k in ("a_pt", "b_pt", "direction"):
            rec[k] = None if rec[k] is None else tuple(round(float(c), 9) + 0.0 for c in rec[k])
        if "arms" in rec:
            rec["arms"] = tuple(tuple(round(float(c), 9) + 0.0 for c in arm) for arm in rec["arms"])
        out.append(rec)
    return out


def declared(result, node, frame, drawn=ORTHO) -> list[dict]:
    """`node`'s `drawing()` run (`run_drawing`) and its `Dim`s resolved (`resolve_dims`)."""
    return resolve_dims(result, node, frame, [d for d in run_drawing(node) if isinstance(d, Dim)], drawn)


def mark(rec: dict) -> DimMark:
    """The `DimMark` `rec` is drawn as on its view."""
    axes = view_axes(*VIEWS[rec["view"]])

    def flat(p):
        return to_view(p, axes)

    def flat_dir(u):
        return (float(np.dot(u, axes[0])), float(np.dot(u, axes[1])))

    if rec["kind"] == "distance":
        return DimMark("linear", rec["text"], flat(rec["a_pt"]), flat(rec["b_pt"]), flat_dir(rec["direction"]))
    if rec["kind"] == "diameter":
        u = rec["direction"]
        if u is not None and abs(float(np.dot(u, axes[2]))) < PARALLEL:  # side on: across the two silhouettes
            w = np.cross(u, axes[2])
            c, r = np.array(rec["a_pt"]), rec["value"] / 2
            return DimMark("linear", rec["text"], flat(c - r * w), flat(c + r * w), flat_dir(w))
        return DimMark("diameter", rec["text"], flat(rec["a_pt"]), r=rec["value"] / 2)
    return DimMark("angle", rec["text"], flat(rec["a_pt"]), flat(rec["b_pt"]), arm_a=flat_dir(rec["arms"][0]),
                   arm_b=flat_dir(rec["arms"][1]), sweep=rec["value"])

