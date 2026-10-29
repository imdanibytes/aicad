"""The weld kit's checks and geometry (`aicad.kits.weld`): each joint as built, each cope read analytically, and each
tube's vent.

**A cope, analytically** (`cope_ends`). In the branch tube's own axes (its +z its axis, its +x the template's 0deg
line), each generator of its outside at angle φ, the line (r cos φ, r sin φ, s), meets each run's outside (an
infinite cylinder of the run's radius, kept between the run's ends) over an interval of s. The intervals of the runs
an end is coped onto (each run is the end's whose end point lies nearer the run's axis), merged from that end
inward, give where the material starts: the cope line at that φ. From the cope line:
- the **template**: how far back from the tube's square-cut end the cope runs at each φ, unrolled at the outside
  (x = r·φ), which `welds/` writes to print and wrap;
- the **weld length**: the cope line's length, by the run each stretch lies on;
- the **dihedral angle** ψ at each point: the angle between the branch's outside running back from the weld and the
  run's outside running away from the branch, each square to the weld line: what a fillet weld fills. A square tee
  reads 90deg all round; a branch at θ to its run reads θ at its toe and 180deg − θ at its heel.
Sampled at `SAMPLES` generators; the curve's length within 0.1% of a finer read on the example's joints.

**As built** (`run_joint`): the branch touches each part it is welded to (within `TOUCH`), and its body is one
solid (a cope that leaves a piece past the run is a stub); a slot and a socket cut something. Their weld lengths are
read from the B-rep: a slot's, the slot's edges on the tube's outside; a socket's, its mouth's edges. A plate tab on a
tube's side (`tab_welds`): its fitted edges on its two plate faces (the weld down each side), and the dihedral
between each plate face and the tube's outside along them; a tab is no vent concern.

**Vents** (`run_vents`): a tube is vented when one of its ends is sealed by no joint, it has a `Holes` feature, or a
cope's `vent=True` joins its bore to a vented tube's."""
import math

import numpy as np
from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.collections import (
    IndexedDataMap_TopoDS_Shape_List_TopoDS_Shape_TopTools_ShapeMapHasher as AncestorMap,
)
from OCP.GCPnts import GCPnts_AbscissaPoint
from OCP.gp import gp_Pnt
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE
from OCP.TopExp import TopExp
from OCP.TopoDS import TopoDS

from aicad import tube_rules as rules
from aicad.checks import FAIL, PASS, CheckResult
from aicad.kernel.faces import (
    FaceKey,
    edges_of,
    faces_of,
    solids_of,
    vertices_of,
    volume,
    volume_props,
)
from aicad.kernel.history import shapes_of

SAMPLES = 720  # generators read round a cope
TOUCH = 0.02  # mm: a joint's parts this near touch (the kit's 0.01mm fit-up gap, read loosely)
CUT = 1e-3  # mm³: a slot or socket that removes less cut nothing


# --- the cope, analytically ---------------------------------------------------------------------------------------

def _trsf_point(trsf, p) -> np.ndarray:
    if trsf is None:
        return np.array(p, float)
    q = gp_Pnt(*(float(c) for c in p)).Transformed(trsf)
    return np.array((q.X(), q.Y(), q.Z()))


def _own_legs(part) -> list:
    """A tube's straight legs in its own axes, `(start, end)` each: a straight tube's one, a bent tube's each."""
    from aicad.kits.weld import tube_spine

    if not getattr(part, "centreline", ()):
        return [((0.0, 0.0, 0.0), (0.0, 0.0, float(part.length.value)))]
    return [leg for leg in tube_spine(part).legs() if math.dist(*leg) > 1e-9]


def _in_end(end, q) -> np.ndarray:
    """A point of the branch's own axes in its end's frame (`weld.End`: x, y across, s along)."""
    w = np.array(q, float) - np.array(end.origin)
    return np.array((w @ np.array(end.x), w @ np.array(end.y), w @ np.array(end.z)))


def _run_axis(branch, run, end, tip) -> tuple:
    """`(point, direction, length)`: the leg of `run` nearest the branch's `tip` (its own axes), as an axis in the
    branch end `end`'s frame."""
    inv = None if branch.placement is None else branch.placement.Inverted()

    def own(p):
        return _trsf_point(inv, _trsf_point(run.placement, p))

    best = None
    for a, b in _own_legs(run.part):
        pa, pb = own(a), own(b)
        d = pb - pa
        n = float(d @ d)
        t = 0.0 if n < 1e-18 else max(0.0, min(1.0, float((np.array(tip) - pa) @ d) / n))
        gap = float(np.linalg.norm(np.array(tip) - (pa + t * d)))
        if best is None or gap < best[0]:
            best = (gap, pa, pb)
    _, pa, pb = best
    p, q = _in_end(end, pa), _in_end(end, pb)
    d = q - p
    return p, d / np.linalg.norm(d), float(np.linalg.norm(q - p))


def tips(part) -> list:
    """The two end points of a tube on its centreline, in its own axes."""
    from aicad.kits.weld import tube_ends

    e0, e1 = tube_ends(part)
    return [e0.own(0.0), e1.own(e1.length)]


def _intervals(g0: np.ndarray, run: tuple, radius: float) -> tuple[np.ndarray, np.ndarray]:
    """`(lo, hi)` per generator (each from its point `g0` at s 0, along +s): where it lies inside the run's finite
    outside (nan: never)."""
    p, d, length = run
    e = np.array((0.0, 0.0, 1.0))
    w = g0 - p
    w_perp = w - np.outer(w @ d, d)
    e_perp = e - (e @ d) * d
    a = float(e_perp @ e_perp)
    if a < 1e-12:  # parallel to the run: no cope
        return np.full(len(g0), np.nan), np.full(len(g0), np.nan)
    b = w_perp @ e_perp
    c = np.einsum("ij,ij->i", w_perp, w_perp) - radius ** 2
    disc = b * b - a * c
    root = np.sqrt(np.where(disc >= 0, disc, np.nan))
    s1, s2 = (-b - root) / a, (-b + root) / a
    # kept between the run's ends: t, the axial place on the run, is linear in s
    t0, dt = w @ d, float(e @ d)
    if abs(dt) > 1e-12:
        ta, tb = (0.0 - t0) / dt, (length - t0) / dt
        lo_t, hi_t = np.minimum(ta, tb), np.maximum(ta, tb)
        s1, s2 = np.maximum(s1, lo_t), np.minimum(s2, hi_t)
    else:
        inside = (t0 >= 0) & (t0 <= length)
        s1, s2 = np.where(inside, s1, np.nan), np.where(inside, s2, np.nan)
    empty = ~(s2 > s1)
    return np.where(empty, np.nan, s1), np.where(empty, np.nan, s2)


def _off_axis(run: tuple, point) -> float:
    p, d, _ = run
    w = np.array(point, float) - p
    return float(np.linalg.norm(w - (w @ d) * d))


def cope_ends(branch, runs: list, samples: int = SAMPLES) -> dict:
    """`{0: end, 1: end}` for the ends of `branch` (a built `Tube`) coped onto `runs` (built tubes, each with its
    `part.od`), an end with no run absent. Each end is read in its own leg's frame (`weld.tube_ends`: a straight
    tube's own axes; a bent tube's first or last leg, its 0deg line carried round the bends), its outside there an
    ellipse of semi-axes `ab` (a circle when round). Each end: `phi` (radians, the 0deg line 0; a generator at
    (a cos φ, b sin φ)), `s` (the cope line along the leg, where the material starts at the start end, ends at the
    other), `on` (the index in `runs` of the run each point lies on, -1 where the end is square), `points` (the cope
    line, in the end's frame), `runs` (the indices of its runs), `axes` (each run's nearest leg in that frame)."""
    from aicad.kits.weld import FIT, tube_ends

    part = branch.part
    ends = tube_ends(part)
    ends_at = tips(part)
    phi = np.linspace(0.0, 2 * math.pi, samples, endpoint=False)
    near = [[_run_axis(branch, r, ends[e], ends_at[e]) for r in runs] for e in (0, 1)]
    tip = [_in_end(ends[0], ends_at[0]), _in_end(ends[1], ends_at[1])]
    which = [0 if _off_axis(near[0][i], tip[0]) <= _off_axis(near[1][i], tip[1]) else 1 for i in range(len(runs))]
    out = {}
    for end in (0, 1):
        mine = [i for i, w in enumerate(which) if w == end]
        if not mine:
            continue
        frame, axes = ends[end], near[end]
        length = frame.length
        g0 = np.stack([frame.a * np.cos(phi), frame.b * np.sin(phi), np.zeros_like(phi)], axis=1)
        spans = [_intervals(g0, axes[i], runs[i].part.od.value / 2 + FIT) for i in mine]  # the cut's envelope
        s = np.full(samples, 0.0 if end == 0 else length)
        on = np.full(samples, -1)
        for k in range(samples):
            pieces = sorted(((lo[k], hi[k], i) if end == 0 else (length - hi[k], length - lo[k], i))
                            for (lo, hi), i in zip(spans, mine) if not math.isnan(lo[k]))
            cur, by = 0.0, -1
            for lo, hi, i in pieces:  # merged from the end inward
                if lo <= cur + 1e-9 and hi > cur:
                    cur, by = hi, i
            s[k] = cur if end == 0 else length - cur
            on[k] = by
        points = np.stack([g0[:, 0], g0[:, 1], s], axis=1)
        out[end] = {"phi": phi, "s": s, "on": on, "points": points, "runs": mine, "axes": axes,
                    "ab": (frame.a, frame.b)}
    return out


def dihedrals(end: int, data: dict) -> np.ndarray:
    """ψ (deg) at each point of a cope line (`cope_ends`' end), nan where the end is square or the line turns
    sharply (a cusp: no tangent)."""
    pts, on, axes = data["points"], data["on"], data["axes"]
    n = len(pts)
    out = np.full(n, np.nan)
    inward = np.array((0.0, 0.0, 1.0 if end == 0 else -1.0))
    for k in range(n):
        if on[k] < 0:
            continue
        t = pts[(k + 1) % n] - pts[k - 1]
        if np.linalg.norm(t) < 1e-9:
            continue
        t = t / np.linalg.norm(t)
        p, d, _ = axes[on[k]]
        q = pts[k] - p
        nr = q - (q @ d) * d
        nr = nr / np.linalg.norm(nr)
        a, b = data.get("ab", (1.0, 1.0))
        nb = np.array((math.cos(data["phi"][k]) / a, math.sin(data["phi"][k]) / b, 0.0))
        nb = nb / np.linalg.norm(nb)
        tb = inward - (inward @ t) * t
        tr = np.cross(t, nr)
        if np.linalg.norm(tb) < 1e-9 or np.linalg.norm(tr) < 1e-9:
            continue
        tb, tr = tb / np.linalg.norm(tb), tr / np.linalg.norm(tr)
        if tr @ nb < 0:
            tr = -tr
        out[k] = math.degrees(math.acos(max(-1.0, min(1.0, float(tb @ tr)))))
    return out


def weld_lengths(data: dict) -> dict:
    """The cope line's length on each run (index in the joint's runs -> mm)."""
    pts, on = data["points"], data["on"]
    n = len(pts)
    out: dict = {}
    for k in range(n):
        a, b = on[k], on[(k + 1) % n]
        if a >= 0 and a == b:
            out[int(a)] = out.get(int(a), 0.0) + float(np.linalg.norm(pts[(k + 1) % n] - pts[k]))
    return out


def template(end: int, data: dict) -> tuple[np.ndarray, np.ndarray]:
    """`(x, depth)` of a cope's template: x the arc round the outside from the 0deg line (r·φ; round an ovalised
    end's ellipse), depth how far back from the stock's square end the cope runs (0 at its tip)."""
    s = data["s"]
    depth = s - s.min() if end == 0 else s.max() - s
    a, b = data.get("ab", (float(np.linalg.norm(data["points"][0][:2])),) * 2)
    phi = data["phi"]
    speed = np.hypot(a * np.sin(phi), b * np.cos(phi))
    step = np.diff(phi)
    x = np.concatenate([[0.0], np.cumsum((speed[1:] + speed[:-1]) / 2 * step)])
    return x, depth


# --- as built -----------------------------------------------------------------------------------------------------

def _distance(a, b) -> float:
    d = BRepExtrema_DistShapeShape(a, b)
    d.Perform()
    return d.Value() if d.IsDone() else math.inf


def _gap(a, b) -> float:
    """How far shape `a` lies from shape `b` (mm), read first at `a`'s vertices: a coped branch's cope edges end on
    the run's outside, so one of them shows the joint touches without the whole bodies' extrema (a few seconds on a
    bridge's long chords); the bodies' distance only when no vertex is within `TOUCH`."""
    for v in vertices_of(a):
        gap = _distance(v, b)
        if gap <= TOUCH:
            return gap
    return _distance(a, b)


def _edge_length(edge) -> float:
    return GCPnts_AbscissaPoint.Length_s(BRepAdaptor_Curve(edge))


def _cut_faces(built, call: str) -> list:
    """The faces of `built`'s body (as modelled) that a cut of the kit call `call` made."""
    table = built.local_body.table.faces
    out = []
    for f in faces_of(built.local_body.shape):
        tags = table.get(FaceKey(f), ())
        if any(getattr(getattr(t.feature, "_kit", None), "name", None) == call for t in tags):
            out.append(f)
    return out


def _outside_edges(faces, part) -> float:
    """The length of `faces`' edges lying on the tube's outside near an end (every point on that end's leg's
    outside: `axis_r` from its axis, or on its ellipse)."""
    from aicad.kits.weld import tube_ends

    ends = tube_ends(part)
    total, seen = 0.0, []
    for f in faces:
        for e in edges_of(f):
            if any(e.IsSame(s) for s in seen):
                continue
            seen.append(e)
            c = BRepAdaptor_Curve(e)
            ts = np.linspace(c.FirstParameter(), c.LastParameter(), 5)
            pts = [(p.X(), p.Y(), p.Z()) for p in (c.Value(t) for t in ts)]
            for end in ends:
                local = [_in_end(end, q) for q in pts]
                if all(abs(math.hypot(x / end.a, y / end.b) - 1) * min(end.a, end.b) < 1e-3
                       and -1e-6 <= z <= end.length + 1e-6 for x, y, z in local):
                    total += _edge_length(e)
                    break
    return total


def _mouth(block, call: str) -> float:
    """A socket's mouth: the length of the socket faces' edges shared with a face the socket did not make."""
    shape = block.local_body.shape
    mine = {FaceKey(f) for f in _cut_faces(block, call)}
    owners = AncestorMap()
    TopExp.MapShapesAndAncestors_s(shape, TopAbs_EDGE, TopAbs_FACE, owners)
    total = 0.0
    for edge in edges_of(shape):
        keys = {FaceKey(TopoDS.Face(f)) for f in shapes_of(owners.FindFromKey(edge))}
        if keys & mine and keys - mine:
            total += _edge_length(edge)
    return total


def _plate_normal(shape) -> np.ndarray:
    """A plate's normal: its largest planar face's (`kernel.cut_lints`' plate, read without a profile)."""
    from aicad.kernel.faces import area, is_planar, plane_normal

    planes = [f for f in faces_of(shape) if is_planar(f)]
    return np.asarray(plane_normal(max(planes, key=area)), float) if planes else np.array((0.0, 0.0, 1.0))


def _tube_axes(run) -> list:
    """A built tube's straight legs as `(point, unit direction)` in the frame its `placement` puts it in."""
    out = []
    for a, b in _own_legs(run.part):
        pa, pb = _trsf_point(run.placement, a), _trsf_point(run.placement, b)
        d = pb - pa
        out.append((pa, d / np.linalg.norm(d), float(np.linalg.norm(d))))
    return out


def _radial(axes, p) -> np.ndarray:
    """The unit vector from the nearest point of the nearest leg's axis (kept between its ends) out to `p`."""
    best = None
    for o, d, length in axes:
        t = max(0.0, min(length, float((p - o) @ d)))
        w = p - (o + t * d)
        gap = float(np.linalg.norm(w))
        if best is None or gap < best[0]:
            best = (gap, w)
    w = best[1]
    return w / np.linalg.norm(w) if np.linalg.norm(w) > 1e-12 else w


def tab_welds(branch, run, call: str) -> dict:
    """A tab welded to a tube's side, as built (`weld.tab`): `length` (mm, the fitted edges on its two plate faces:
    the weld down each side), `psi` (least, most) deg (the dihedral between the plate face and the tube's outside
    along those edges, 180deg less the angle between their outward normals: 90deg for a tab square to the tube's
    surface) or None, and `t` (the plate's thickness, mm)."""
    from aicad.kernel.faces import extent_along, is_planar, plane_normal

    shape = branch.local_body.shape
    n = _plate_normal(shape)
    lo, hi = extent_along(shape, (0.0, 0.0, 0.0), tuple(n))
    mine = {FaceKey(f) for f in _cut_faces(branch, call)}
    owners = AncestorMap()
    TopExp.MapShapesAndAncestors_s(shape, TopAbs_EDGE, TopAbs_FACE, owners)
    axes = _tube_axes(run)
    rot = branch.placement
    total, psi = 0.0, []
    for edge in edges_of(shape):
        faces = [TopoDS.Face(f) for f in shapes_of(owners.FindFromKey(edge))]
        if not any(FaceKey(f) in mine for f in faces):
            continue
        plate = [f for f in faces if FaceKey(f) not in mine and is_planar(f)
                 and abs(abs(float(np.asarray(plane_normal(f)) @ n)) - 1) < 1e-6]
        if not plate:
            continue  # an edge across the thickness, or onto another cut face
        total += _edge_length(edge)
        n1 = np.asarray(plane_normal(plate[0]), float)
        if rot is not None:
            n1 = _trsf_point(rot, n1) - _trsf_point(rot, (0.0, 0.0, 0.0))
        c = BRepAdaptor_Curve(edge)
        for s in np.linspace(c.FirstParameter(), c.LastParameter(), 5):
            q = c.Value(float(s))
            p = _trsf_point(rot, (q.X(), q.Y(), q.Z()))
            er = _radial(axes, p)
            if np.linalg.norm(er) > 0:
                psi.append(180.0 - math.degrees(math.acos(max(-1.0, min(1.0, float(n1 @ er))))))
    return {"length": total, "psi": (min(psi), max(psi)) if psi else None, "t": hi - lo}


def _name(node, part) -> str:
    return part.path[len(node.part.path) + 1:] if part.path.startswith(node.part.path + ".") else part.path


def joint_facts(node, kind: str, branch, onto: list, call: str, bname: str, names: list) -> dict:
    """What one weld joint is as built: `problems` (each a failure), `welds` (one per part it is welded to: `onto`
    its name, `length` mm, `psi` (least, most) deg or None), `least` (the smallest dihedral of a cope, or None),
    `leg` (the fillet's leg: the thinner wall). `branch` and `onto` are built nodes, `names` the onto parts' names."""
    problems, welds = [], []
    for o, oname in zip(onto, names):
        gap = _gap(branch.body.shape, o.body.shape)
        if gap > TOUCH:
            problems.append(f"{bname} is {gap:.3g}mm from {oname}: a weld joins parts that touch; move {bname}'s end "
                            f"onto it")
    pieces = len(solids_of(branch.body.shape))
    if pieces > 1:
        problems.append(f"{bname} is cut into {pieces} pieces: it runs on past {', '.join(names)}, leaving a stub; "
                        f"end it at the run's axis")
    least = None
    if kind == "cope":
        for end, d in cope_ends(branch, onto).items():
            psi, lengths = dihedrals(end, d), weld_lengths(d)
            for i in d["runs"]:
                read = psi[d["on"] == i]
                read = read[~np.isnan(read)]
                if not len(read):
                    problems.append(f"{bname}'s {('start', 'end')[end]} never meets {names[i]}'s outside")
                    continue
                welds.append({"onto": names[i], "length": lengths.get(i, 0.0), "end": end,
                              "psi": (float(read.min()), float(read.max())),
                              "beta": branch.part.od.value / onto[i].part.od.value})
                least = float(read.min()) if least is None else min(least, float(read.min()))
    elif kind == "tab":
        tw = tab_welds(branch, onto[0], call)
        if tw["length"] < 1e-6:
            problems.append(f"the tab's fit cuts nothing from {bname}: it does not reach {names[0]}'s outside; move "
                            f"its edge onto the tube (inside its wall: the fit leaves it on the round)")
        welds.append({"onto": names[0], "length": tw["length"], "end": None, "psi": tw["psi"], "beta": None,
                      "tab": True})
        if tw["psi"] is not None:
            least = tw["psi"][0]
        # the tube's wall where the tab sits (a butted tube's: its butt or its middle), not its butts' everywhere
        at = node.to_local(_centre(branch.body.shape))
        leg = min(tw["t"], *(_wall_there(o.part, at) for o in onto if hasattr(o.part, "wall")))
        return {"problems": problems, "welds": welds, "least": least, "leg": leg}
    else:
        target = branch if kind == "slot" else onto[0]
        removed = volume(target.own.shape) - volume(target.local_body.shape) if target.own is not None else 0.0
        if removed < CUT:
            problems.append(f"the {kind} cuts nothing from {target.part.name}: "
                            + ("the plate does not reach into the tube's end" if kind == "slot" else
                               "the tube's end does not reach into the block"))
        length = (_outside_edges(_cut_faces(branch, call), branch.part) if kind == "slot" else
                  _mouth(target, call))
        welds.append({"onto": names[0], "length": length, "end": _sealed_end(branch, onto[0]), "psi": None,
                      "beta": None})
    legs = _kit_args(node, call).get("legs")
    beads = beads_of(node, call)
    if legs:  # a cope's, per run: `weld.cope` reads each from the walls where it is welded (a butted tube's), or leg=
        leg = min(legs)
    else:  # a slot's or a socket's: the walls at the weld, the branch's at its welded end (a butted tube's butt)
        from aicad.kits.weld import end_walls

        end = _sealed_end(branch, onto[0])
        tip = node.to_local(branch.to_world(tips(branch.part)[end]))
        leg = min([end_walls(branch.part)[end]] + [_wall_there(o.part, tip) for o in onto if hasattr(o.part, "wall")])
    for w in welds:
        i = names.index(w["onto"]) if w["onto"] in names else None
        w["leg"] = legs[i] if legs and i is not None else leg
        w["bead"] = beads.get(onto[i].part.name) if i is not None else None
    return {"problems": problems, "welds": welds, "least": least, "leg": leg, "beads": list(beads.values())}


def _wall_there(part, p) -> float:
    """`part`'s wall (mm) where its centreline passes nearest `p` (its assembly's axes): a butted tube's there
    (`weld._wall_near`), else its one wall."""
    from aicad.kits.weld import Tube, _wall_near

    return _wall_near(part, tuple(p)) if isinstance(part, Tube) else part.wall.value


def _centre(shape) -> tuple:
    """`shape`'s centre of mass (its volume's)."""
    c = volume_props(shape).CentreOfMass()
    return (c.X(), c.Y(), c.Z())


def _kit_args(node, call: str) -> dict:
    """The arguments the weld kit recorded for its call `call` in `node`'s assembly (`KitCall.args`)."""
    return next((c.args for c in node.part.__dict__.get("_kit_calls", ()) if c.name == call), {})


def beads_of(node, call: str) -> dict:
    """`{run name: (bead's built node, volume mm³)}` of each bead the cope `call` made in `node`'s assembly
    (`weld.Bead`), as built."""
    out = {}
    for role in _kit_args(node, call).get("beads", ()):
        b = node.children.get(f"{call}_{role}")
        if b is not None and b.local_body is not None:
            out[role.removeprefix("bead_")] = (b, volume(b.local_body.shape))
    return out


def weld_text(w: dict) -> str:
    """One weld in words: `onto head: weld 96.3mm round, dihedral 73.0 to 139.7deg, beta 0.75`."""
    if w.get("tab"):
        angles = "" if w["psi"] is None else f", dihedral {w['psi'][0]:.1f} to {w['psi'][1]:.1f}deg"
        return f"onto {w['onto']}: weld {w['length']:.1f}mm down both sides{angles}"
    if w["psi"] is None:
        return f"onto {w['onto']}: weld {w['length']:.1f}mm along its edges"
    return (f"onto {w['onto']}: weld {w['length']:.1f}mm round, dihedral {w['psi'][0]:.1f} to {w['psi'][1]:.1f}deg, "
            f"beta {w['beta']:.2f}")


def run_joint(node, decl, call) -> CheckResult:
    from aicad.kernel.measure import _child, _result

    branch = _child(node, decl.branch, decl)
    onto = [_child(node, p, decl) for p in decl.onto]
    f = joint_facts(node, decl.kind, branch, onto, decl.call, _name(node, decl.branch),
                    [_name(node, p) for p in decl.onto])
    problems, least = list(f["problems"]), f["least"]
    if decl.kind == "cope":
        beads = "".join(f", its bead {v:.0f}mm³" for _, v in f["beads"])
        leg = f"fillet, leg {f['leg']:.3g}mm (the thinner wall where it is welded, or leg=){beads}"
    else:
        leg = f"fillet, leg about the thinner wall ({f['leg']:.3g}mm)"
    text = "; ".join([*(weld_text(w) for w in f["welds"]), leg])
    if least is not None and least < rules.ACUTE_FAIL:
        problems.append(f"its smallest dihedral {least:.1f}deg is under {rules.ACUTE_FAIL:g}deg: a torch can't reach "
                        f"the weld's root ({rules.DOWSWELL.title.split(',')[0]}); meet the run more squarely, or join "
                        f"it another way")
    expected = f">= {rules.ACUTE_WARN:g}deg" if decl.kind in ("cope", "tab") else None
    shown = None if least is None else f"{least:.1f}deg"
    if problems:
        return _result(node, decl, FAIL, f"{decl.label}: {'; '.join(problems)} ({text})", shown, expected)
    if least is not None and least < rules.ACUTE_WARN:
        return _result(node, decl, PASS, f"{decl.label}: {text}; its smallest dihedral {least:.1f}deg is under "
                       f"{rules.ACUTE_WARN:g}deg ({rules.DOWSWELL.title.split(',')[0]}: AWS D1.1 asks such joints "
                       f"to be qualified): weld the toe with a gas lens and a small cup, or allow('weld-acute', "
                       f"reason=...)", shown, expected, warns="weld-acute")
    return _result(node, decl, PASS, f"{decl.label}: {text}", shown, expected)


def _sealed_end(built, other) -> int:
    """The end of tube `built` (0 its start, 1 its end) nearer `other`'s body: the one the joint seals."""
    best = []
    for tip in tips(built.part):
        v = BRepBuilderAPI_MakeVertex(gp_Pnt(*built.to_world(tip))).Vertex()
        best.append(_distance(v, other.body.shape))
    return 0 if best[0] <= best[1] else 1


def run_vents(node, decl, call) -> CheckResult:
    from aicad.core.features import Holes
    from aicad.kernel.measure import _child, _result
    from aicad.kits.weld import Tube

    tubes: dict = {}  # part -> {"sealed": {end: by}, "how": [ways out]}
    links: dict = {}

    def entry(p):
        return tubes.setdefault(p, {"sealed": {}, "how": []})

    for kind, branch, onto, vent in decl.joints:
        if kind == "tab":  # a plate on a tube's side seals nothing: no vent concern
            continue
        b = _child(node, branch, decl)
        e = entry(branch)
        end = _sealed_end(b, _child(node, onto[0], decl))
        e["sealed"][end] = onto[0]
        if vent and isinstance(onto[0], Tube):
            links.setdefault(branch, set()).add(onto[0])
            links.setdefault(onto[0], set()).add(branch)
        for o in onto:
            if isinstance(o, Tube):
                entry(o)
    for p, e in tubes.items():
        open_ends = [("start", "end")[i] for i in (0, 1) if i not in e["sealed"]]
        if open_ends:
            e["how"].append(f"its {' and '.join(open_ends)} open")
        holes = [f.name for f in p.features if isinstance(f, Holes)]
        if holes:
            e["how"].append(f"its holes ({', '.join(holes)})")
    vented = {p for p, e in tubes.items() if e["how"]}
    reached = set(vented)
    todo = list(vented)
    while todo:  # a vent joins two bores: one way out serves both
        p = todo.pop()
        for q in links.get(p, ()):
            if q not in reached:
                reached.add(q)
                tubes[q]["how"].append(f"a vent into {_name(node, p)}")
                todo.append(q)
    sealed = [p for p in tubes if p not in reached]
    said = "; ".join(f"{_name(node, p)}: {', '.join(tubes[p]['how'])}" for p in tubes if p in reached)
    if sealed:
        names = ", ".join(f"{_name(node, p)} (sealed by "
                          f"{', '.join(_name(node, o) for o in tubes[p]['sealed'].values())})"
                          for p in sealed)
        return _result(node, decl, PASS, f"{decl.label}: {names}: both ends welded shut and no hole into it: the air "
                       f"sealed in blows through the closing weld ({rules.AICAD_VENT.title}); drill a {rules.VENT:g}mm "
                       f"vent (a Holes feature in the tube's class), or weld.cope(..., vent=True); or allow("
                       f"'weld-vent', reason=...)" + (f". Vented: {said}" if said else ""),
                       f"{len(sealed)} sealed", "0 sealed", warns="weld-vent")
    if not tubes:  # only tabs: a plate on a tube's side seals no end
        return _result(node, decl, PASS, f"{decl.label}: no weld seals a tube's end (its tabs seal none)", "0 sealed",
                       "0 sealed")
    return _result(node, decl, PASS, f"{decl.label}: every tube has a way out: {said}", "0 sealed", "0 sealed")
