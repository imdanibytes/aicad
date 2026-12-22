"""The automatic dimensions of the forms no box, hole or turned profile says (`kernel.drawing_auto` gathers them): a
`Sweep` by its path and section, a `Draft` by its angle and neutral plane, a `Split` by its plane. Kernel."""
from dataclasses import replace

import numpy as np

from aicad.drawing import callouts as calls
from aicad.drawing.dimension import TableMark
from aicad.drawing.kernel.drawing_auto import AXES, EDGE_VIEWS, SIZE_VIEWS, feature_faces, size_text


SECTIONS = {"circle": "⌀{d}", "rect": "{du} × {dv}", "ellipse": "ellipse {du} × {dv}", "slot": "slot {width} × {length}"}


def section_text(sketch) -> str | None:
    """A sweep's section as a callout gives it (`⌀32`, `20 × 10`), None for one its few sizes do not say (a polygon, a
    path; one moved off its spine)."""
    if sketch.placement is not None or sketch.kind not in SECTIONS:
        return None
    sizes = {k: size_text(float(v)) for k, v in sketch.dims.items() if isinstance(v, (int, float))}
    return SECTIONS[sketch.kind].format(**sizes, d=size_text(2 * float(sketch.dims.get("r", 0.0))))


def _path_table(a, spine, number: int) -> TableMark:
    """The points of `spine` in the shop frame, a `lines` one's corners with their bend radius, a spline's with its end
    directions where it is given them."""
    rows = [[str(i + 1), *(a.num(float(c)) for c in a.frame.apply(p))] for i, p in enumerate(spine.points)]
    if spine.bend:
        rows = [[*r, a.num(spine.bend) if 0 < i < len(rows) - 1 else ""] for i, r in enumerate(rows)]
    turn = np.array(a.frame.rotation, float)
    rows += [[word, *(size_text(float(c)) for c in turn @ np.array(t))]
             for word, t in (("leaves along", spine.t0), ("arrives along", spine.t1)) if t is not None]
    kind = "" if spine.kind == "lines" else ", closed spline" if spine.closed else ", spline"
    return TableMark((f"Path {number}{kind}", "X", "Y", "Z", *(("R",) if spine.bend else ())), tuple(map(tuple, rows)))


def sweeps(a, node) -> None:
    """Each `Sweep`, added or cut, by its path and its section: the path's points in a table (`_path_table`; sweeps
    along one path share it), the section on a callout naming the path (`4× ⌀38 along paths 1-4`: those alike share
    it), in the view that shows the most of the path. A section that is more than a few sizes, or follows a guide, is
    not sized: the lint names it."""
    from aicad.core.features import Sweep

    paths: dict = {}  # spine -> the sweeps along it
    for f in node.part.features:
        if isinstance(f, Sweep):
            paths.setdefault(f.along, []).append(f)
    if paths and not a.views:
        a.notes.append(f"not placed: the sweeps' {len(paths)} paths: no orthographic view is drawn")
        return
    alike: dict = {}  # (view, section, whether it says it all) -> [(sweep, path number, the leader's point)]
    for number, (spine, along) in enumerate(paths.items(), 1):
        pts = [np.array(a.frame.apply(p), float) for p in spine.points]
        legs = [(p, q) for p, q in zip(pts, pts[1:])]

        def shown(view, legs=legs):
            return sum(np.linalg.norm(np.subtract(a.views[view].flat(q), a.views[view].flat(p))) for p, q in legs)
        view = max((v for v in EDGE_VIEWS if v in a.views), key=lambda v: round(float(shown(v)), 3))
        names = tuple(f.path for f in along)
        a.records.append({"kind": "path", "auto": True, "view": view, "feature": names[0], "text": f"Path {number}",
                          "located": names, "sized": (), "covers": tuple(sorted(f"located {n}" for n in names))})
        a.marks[view].append(replace(_path_table(a, spine, number), ref=("auto", len(a.records) - 1)))
        p, q = max(legs, key=lambda leg: float(np.linalg.norm(leg[1] - leg[0])))
        for f in along:
            parts = [section_text(sk) for _, sk in f.sections]
            known = f.guide is None and None not in parts
            text = parts[0] if known else "section as the model's"
            if known and len(parts) > 1:
                text = ", ".join(f"{t} at {a.num(at)}" for t, (at, _) in zip(parts, f.sections))
            alike.setdefault((view, text + (" cut" if f.cut else ""), known), []).append((f, number, (p + q) / 2))
    for (view, text, known), got in alike.items():
        names, numbers = [f.path for f, _, _ in got], sorted({n for _, n, _ in got})
        run = calls.run_text(numbers)
        a.callout(view, got[0][2], f"{calls.count_text(len(got))}{text} along path{'s' * (len(numbers) > 1)} {run}",
                  got[0][0].profile.reach(), names[0], sized=names if known else (),
                  covers=[f"sized {n}" for n in names if known])


def _plane_at(a, ref):
    """`(shop axis, its position)` of the plane `ref` (a face, a datum) square to a shop axis; None for another."""
    got = a.measured(f"{ref}.normal")
    if got is None:
        return None
    u = a.shop.direction(got["value"])
    k = int(np.argmax(np.abs(u)))
    return (k, float(a.shop.point(got["location"])[k])) if abs(abs(float(u[k])) - 1) < 1e-9 else None


def _leans(a, node, f) -> list:
    """`[(point, normal)]` in the shop frame at the middle of each face `f` made."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.gp import gp_Pnt, gp_Vec

    out = []
    for face in feature_faces(node, f):
        srf, p, du, dv = BRepAdaptor_Surface(face), gp_Pnt(), gp_Vec(), gp_Vec()
        srf.D1((srf.FirstUParameter() + srf.LastUParameter()) / 2, (srf.FirstVParameter() + srf.LastVParameter()) / 2,
               p, du, dv)
        n = du.Crossed(dv)
        n = np.array(a.frame.rotation, float) @ np.array([n.X(), n.Y(), n.Z()])
        out.append((np.array(a.frame.apply((p.X(), p.Y(), p.Z())), float), n / (float(np.linalg.norm(n)) or 1.0)))
    return sorted(out, key=lambda x: tuple(np.round(x[0], 6)))


def drafts(a, node) -> None:
    """Each `Draft` by its angle and its neutral plane (`2× draft 1.5°, narrowing from Z 12`; a negative one widens), on
    a leader to one of its faces, in a view across its lean."""
    from aicad.core.features import Draft

    for f in node.part.features:
        if not isinstance(f, Draft):
            continue
        at, faces = _plane_at(a, f.neutral), _leans(a, node, f)
        if at is None or not faces:
            a.notes.append(f"not placed: the draft {f.path}: " + (
                "its neutral plane is not square to a shop axis" if faces else "the body keeps none of its faces"))
            continue
        k, z = at
        across = [(round(abs(float(a.views[v].axes[2] @ n)), 6), i, v, p) for i, v in enumerate(EDGE_VIEWS)
                  if v in a.views and a.views[v].shows(k) for p, n in faces]
        if not across:
            a.notes.append(f"not placed: the draft {f.path}: no drawn view shows its lean")
            continue
        _, _, view, p = min(across, key=lambda x: x[:2])
        a.callout(view, p, f"{calls.count_text(len(faces))}draft {size_text(abs(f.angle))}°, "
                  f"{'narrowing' if f.angle > 0 else 'widening'} from {AXES[k].upper()} {a.num(z)}", 0.0, f.path,
                  located=(f.path,), sized=(f.path,), covers=(f"located {f.path}", f"sized {f.path}"))


def splits(a, node) -> None:
    """Each `Split`'s plane, by its ordinate."""
    from aicad.core.features import Split

    for f in node.part.features:
        if not isinstance(f, Split):
            continue
        at, faces = _plane_at(a, f.at), _leans(a, node, f)
        view = a.view_for(SIZE_VIEWS[at[0]]) if at is not None else None
        if view is None or not faces:
            a.notes.append(f"not placed: the split {f.path}: no drawn view shows its plane square to a shop axis")
            continue
        p = np.array(faces[0][0], float)
        p[at[0]] = at[1]
        a.ordinate(view, p, {"feature": f.path, "corner": tuple(map(float, p)), "end": "mid"}, axis=at[0])
