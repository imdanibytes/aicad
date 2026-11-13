"""The framing kit's checks (`aicad.kits.framing`), read from the members as built.

**A nail joint** (`run_nail`). The two members touch (within `TOUCH`). Face nailed, the nails go in square to a face of
`a` (the member nailed through) that the other member lies flat on (`patch` finds the face); the contact patch is the
true common face of the two bodies there (`common_face`, `contact_patch`: OCCT's common of their faces on that plane, a
parallelogram where they cross at an angle), as convex pieces (`framing_rules.convex_parts`), the roomiest read. The
nail's head side is `a`'s thickness along it, its point side the rest of its length, which must reach 8 diameters into
`b` and not run out of `b`'s far side (`framing-nail-through`, a warning: a clenched nail); `a` at least 7d thick
(`framing-nail-split`, a warning: pre-drill). The nails fit the patch when a grid at 10d along `a`'s grain (12d from d
5mm) and 5d across it, inside the patch inset 5d from its edges and 10d from `a`'s end faces (square or cut at an angle;
read as unloaded: a loaded end wants 15d, which the check names), holds as many (`fits`; `framing_rules.EC5_NAILS`).
Into `b`'s end grain it says so: a smooth nail there carries no withdrawal or lateral load (Eurocode 5).

**A skew-nailed joint** (`skew_facts`, `skew_lines`): each nail a line from a side face of `a`, a third of its length
back from the joint's face (`common_face`, the flat contact), at 30deg to its square (`framing_rules.SKEW_START`,
`SKEW_ANGLE`), on alternate faces, each face's row centred on the joint (`skew_room`, `skew_places`); each line
intersected with both bodies (`_stretches`: OCCT's line and face intersections, each stretch classified in or out)
gives its length in `a` (the head side, `t1`) and in `b` (the point side): under 8d, running out of a face of `b`
(`framing-nail-through`) or missing `b` fails. The least of each over its nails is what `nail_capacity` reads.

**A notch, a trim or an end cut** (`run_cut`): the member is one piece, touches what it was cut to (an end cut: no
other member), and the cut removed something (an end cut: what its own tool takes off, `end_cut_removes`); a notch's
depth is its extent across the member's depth (its own x) where it does not run through it, over a third of that
depth warns `framing-notch`.

**A span** (`run_span`, `span_facts`): the member's line, the bearing of each support (the stretch of the line its
vertices project onto, its middle the support's point), its end bays overhanging their outer bearings: the gravity
load square to the member (the dead load over the slope, the imposed on plan or along it, the member's own weight)
and its point loads (`span_of`, each `framing.TimberLoad` read by `load_gq` from the spans it names). The worst bending
stress M/W (each bay's sagging simply supported, `pieces`; an overhang's hogging; a continuous member's hogging over
an interior bearing, `continuous`) against the spec's strength, the shear 1.5V / (k_cr b h) against f_v,d (the worse
of the two readings), each bay's sag by superposition against L/300 and each overhang's tip (`tips`) against twice
its length/300; each support's reaction (G, Q): the member continuous over its bearings by the three-moment equation,
the imposed load patterned (`pattern_reactions`); a two-bearing sloped member's thrust (`thrust`: the vertical loads'
moment about the lower bearing over the rise, that bearing taking the whole vertical load; none with
`ridge="beam"`). The notches at a support (`notch_facts`): the deepest of the member's notches reaching the bearing's
stretch (`notch_box`), the shear on the h_ef left against k_v f_v,d (EN 1995-1-1 6.5.2, `framing_rules.k_v`).

**Nails under a load** (`run_nails_hold`, `nail_capacity`): each nail's Johansen capacity from the joint's facts (its
diameter, the head side's thickness, the point's penetration, each member's density, pre-drilled or not), its
withdrawal, the rows' n_ef, k_mod for each combination's duration (`combos`). **A sheet** (`run_sheet`): its
perimeter nails (`perimeter`) that land in a member. **Racking** (`run_racking`): the wind on the convex outline of
the face parts above the wall's half height (`face_area`) against the wall's full-height sheets by method A, and each
sheathed run's ends held down to the sole against F h / b (their anchors, or their nails' withdrawal).

**A framing anchor** (`run_tie`): the members touch, and each of its legs lies flush on its member and runs into
neither. **Uplift** (`run_uplift`): the wind's net pressure over the member's share of the roof (its length by the
spacing) lifts it; its dead load and own weight, square to it, hold it down; the lift is shared among the supports
it is tied to by tributary length (`framing_rules.tributary`), and each tie's anchors, and each link of `path` on
down, must resist their share (`framing_rules.WIND_UPLIFT`: a safe working load against W - 0.6G, a characteristic
one, reduced by k_mod / gamma_M, against 1.5W - 0.9G); a nailed link with no anchor, its nails' withdrawal
(`nails_withdraw`)."""
import math

from OCP.BRep import BRep_Builder, BRep_Tool
from OCP.BRepClass3d import BRepClass3d_SolidClassifier
from OCP.BRepTools import BRepTools, BRepTools_WireExplorer
from OCP.IntCurvesFace import IntCurvesFace_ShapeIntersector
from OCP.TopAbs import TopAbs_IN
from OCP.TopoDS import TopoDS_Compound
from OCP.gp import gp_Dir, gp_Lin, gp_Pnt

from aicad.kernel.nondestructive import nd_common
from aicad.processes.timber import framing_rules as rules
from aicad.processes.timber.framing_rules import area, clip, hull, inset, row_counts  # re-exported: the patch geometry
from aicad.checks import FAIL, PASS, CheckResult
from aicad.kernel.faces import area as area_of, centroid, faces_of, is_planar, plane_normal, solids_of
from aicad.kernel.faces import volume
from aicad.core.vec import cross as _cross
from aicad.kernel.common import distance as _distance
from aicad.core.vec import dot as _dot
from aicad.core.vec import unit as _unit
from aicad.core.vec import unit as _unit3
from aicad.core.part_fields import optional
from .framing_spans import (  # noqa: F401  (moved; old paths kept)
    CUT, TOUCH, Unread, _axes, _moved, bearings_of, bending, continuous, end_cut_removes, load_gq, merged,
    notch_box, notch_depth, notch_facts, notches_of, overhang_loads, pattern_reactions, pieces, reactions,
    run_cut, run_span, sags, shear, span_facts, span_of, stretch, thrust, tips, vertices,
)
from aicad.processes.timber.framing_rules import fits  # noqa: F401  (old path kept)

PLANE = 0.05  # mm: a vertex this near a face's plane lies on it
AREA = 1.0  # mm2: a contact patch smaller than this is an edge, not a face


# --- convex outlines: `framing_rules`' (pure, so the framing kit reads them too) ------------------------


def spread(nails: int, rows: list) -> list:
    """`nails` laid out over rows that hold `rows` each, as evenly as they go (one to each row in turn): the nails in
    each row along the grain. Rows past what they hold get none; nails over every row's room are left out (the fit
    check fails them)."""
    out, left = [0] * len(rows), nails
    while left > 0 and any(o < r for o, r in zip(out, rows)):
        for i, r in enumerate(rows):
            if left > 0 and out[i] < r:
                out[i] += 1
                left -= 1
    return [n for n in out if n > 0]


def packed(nails: int, rows: list) -> list:
    """`nails` laid out over rows that hold `rows` each the least favourable way for n_ef (EN 1995-1-1 8.3.1.1: each
    row along the grain counts n^k_ef): the roomiest row filled first, then the next, so that as many as fit stand
    in one line. Nails over every row's room are left out (the fit check fails them)."""
    out, left = [], nails
    for r in sorted(rows, reverse=True):
        if left <= 0:
            break
        out.append(min(r, left))
        left -= out[-1]
    return out


# --- a nail joint --------------------------------------------------------------------------------------------

def patch(a_built, b_built, a_part) -> dict | None:
    """Where `b` lies flat on a face of `a` (`a`'s own axes): `{"axis": 0 or 1, "sign", "poly": [(z, v), ...]` the
    contact in `a`'s face (z along its grain, v its other axis), `"normal"` (world, from a into b)}, or None when no
    face of `a` along its length has `b` on it. `{"axis": 2}` when the face is `a`'s end."""
    half = (a_part.width.value / 2, a_part.thickness.value / 2)
    pts = [a_built.to_local(p) for p in vertices(b_built.body.shape)]
    _, ex, ey, ez = _axes(a_built)
    for axis in (0, 1):
        for sign in (1, -1):
            face = sign * half[axis]
            side = [sign * (p[axis] - face) for p in pts]
            if min(side) < -TOUCH:
                continue
            on = [(p[2], p[1 - axis]) for p, s in zip(pts, side) if s <= PLANE]
            poly = hull(on)
            if len(poly) < 3:
                continue
            other = half[1 - axis]
            for n, c in (((1.0, 0.0), 0.0), ((-1.0, 0.0), -a_part.length.value), ((0.0, 1.0), -other),
                         ((0.0, -1.0), -other)):
                poly = clip(poly, n, c)
            if area(poly) < AREA:
                continue
            normal = tuple(sign * c for c in (ex, ey)[axis])
            return {"axis": axis, "sign": sign, "poly": poly, "normal": normal}
    for sign in (1, -1):
        face = 0.0 if sign < 0 else a_part.length.value
        side = [sign * (p[2] - face) for p in pts]
        if min(side) >= -TOUCH and sum(1 for s in side if s <= PLANE) >= 3:
            return {"axis": 2}
    return None


def _planes(shape) -> list:
    """`(face, outward normal, offset)` of each planar face of `shape` (its plane n·p = offset)."""
    out = []
    for f in faces_of(shape):
        if is_planar(f):
            n = plane_normal(f)
            out.append((f, n, _dot(n, centroid(f))))
    return out


def _outline(face) -> list:
    """The points of a planar face's outer boundary, in order round it (its edges' vertices)."""
    wire = BRepTools.OuterWire_s(face)
    out, walk = [], BRepTools_WireExplorer(wire, face)
    while walk.More():
        p = BRep_Tool.Pnt_s(walk.CurrentVertex())
        out.append((p.X(), p.Y(), p.Z()))
        walk.Next()
    return out


def _compound(faces):
    out, builder = TopoDS_Compound(), BRep_Builder()
    builder.MakeCompound(out)
    for f in faces:
        builder.Add(out, f)
    return out


def common_face(a_shape, b_shape, normal=None) -> dict | None:
    """Where two bodies that touch lie flat on each other (the contact patch, exact): the common face of `a`'s planar
    faces and `b`'s on one plane, facing each other, the plane with the most of it (or the one whose normal is
    `normal`, a's outward normal there). `{"normal": a's outward normal (from a into b), "offset": the plane's n·p,
    "polys": [[world points], ...] each common face's outline in order, "area": mm2}`; None where no face of one
    lies on a face of the other over more than `AREA`."""
    groups: dict = {}
    pa, pb = _planes(a_shape), _planes(b_shape)
    for fa, na, oa in pa:
        if normal is not None and _dot(na, normal) < 1 - 1e-6:
            continue
        for fb, nb, ob in pb:
            if _dot(na, nb) > -1 + 1e-6 or abs(oa + ob) > PLANE:
                continue
            key = (tuple(round(c, 4) for c in na), round(oa, 2))
            g = groups.setdefault(key, (na, oa, [], []))
            if not any(f.IsSame(fa) for f in g[2]):
                g[2].append(fa)
            if not any(f.IsSame(fb) for f in g[3]):
                g[3].append(fb)
    best = None
    for na, oa, fas, fbs in groups.values():
        common = nd_common(_compound(fas), _compound(fbs))  # the members' faces are shared by like members
        if not common.IsDone():
            continue
        got = [f for f in faces_of(common.Shape()) if area_of(f) >= AREA]
        total = sum(area_of(f) for f in got)
        if got and (best is None or total > best["area"]):
            best = {"normal": na, "offset": oa, "polys": [_outline(f) for f in got], "area": total}
    return best


def _stretches(shape, p0, u, length: float) -> list:
    """`[(t0, t1)]`: the stretches of the line from `p0` along unit `u`, `length` mm, inside the solid `shape`."""
    hits = IntCurvesFace_ShapeIntersector()
    hits.Load(shape, 1e-6)
    hits.Perform(gp_Lin(gp_Pnt(*p0), gp_Dir(*u)), -1e-6, length + 1e-6)
    ts = sorted({0.0, length, *(min(max(hits.WParameter(i), 0.0), length) for i in range(1, hits.NbPnt() + 1))})
    solids = solids_of(shape)
    out = []
    for t0, t1 in zip(ts, ts[1:]):
        if t1 - t0 < 1e-6:
            continue
        m = tuple(p + (t0 + t1) / 2 * c for p, c in zip(p0, u))
        if any(BRepClass3d_SolidClassifier(s, gp_Pnt(*m), 1e-6).State() == TopAbs_IN for s in solids):
            if out and abs(out[-1][1] - t0) < 1e-6:
                out[-1] = (out[-1][0], t1)
            else:
                out.append((t0, t1))
    return out


def _solve(rows: tuple, rhs: tuple) -> tuple:
    """`x` with `rows[i]·x = rhs[i]` (three planes' point; Cramer's rule)."""
    det = _dot(rows[0], _cross(rows[1], rows[2]))
    cols = (_cross(rows[1], rows[2]), _cross(rows[2], rows[0]), _cross(rows[0], rows[1]))
    return tuple(sum(rhs[i] * cols[i][k] for i in range(3)) / det for k in range(3))


def skew_lines(a_built, b_built, a_part, b_part, nails: int, size: str) -> dict:
    """Where `nails` skew (toe) nails of `size` go through `a` into `b`, as built: each a line, started on a side
    face of `a` (alternate faces, the two most square to the joint, its broad ones where both are)
    `framing_rules.SKEW_FROM` of its length back from the joint's face (`common_face`: the flat contact, a birdsmouth's
    seat, a plumb cut's face), driven at `SKEW_DEG` to the square of that face, leaning in toward `a`'s middle; each
    face's nails in a row along the joint's face, centred on the contact, at `skew_room`'s spacing. Each line is
    intersected with both bodies. `{"lines": [{"start", "dir", "side", "in_a", "in_b", "out"}], "room", "contact",
    "normal", "along_grain", "problem"}`: `in_a` and `in_b` its length (mm) in each, `out` how far it runs on past
    `b` once it has entered it (out of one of its faces), `problem` why no line could be placed."""
    d, length = rules.nail(size)
    c = common_face(a_built.body.shape, b_built.body.shape)
    if c is None:
        return {"problem": f"no face of {a_part.name} lies flat on a face of {b_part.name}: a skew nail is driven "
                           f"from a member's side across the face it bears on"}
    n = c["normal"]
    o, ex, ey, ez = _axes(a_built)
    use_x = abs(_dot(n, ex)) < abs(_dot(n, ey)) - 1e-6
    ax, half = (ex, a_part.width.value / 2) if use_x else (ey, a_part.thickness.value / 2)
    e = tuple(x - _dot(ax, n) * y for x, y in zip(ax, n))
    if math.sqrt(_dot(e, e)) < 1e-6:
        return {"problem": f"{b_part.name} lies on {a_part.name}'s side: nail square through it (skew=False)"}
    e = _unit(e)
    w = _cross(n, e)  # along the joint's face, square to the side faces' normal: each face's row
    pts = [p for poly in c["polys"] for p in poly]
    ws = [_dot(p, w) for p in pts]
    lo, hi = min(ws), max(ws)
    along_grain = abs(_dot(w, ez)) > math.sqrt(0.5)
    room = rules.skew_room(hi - lo, d, along_grain)
    h, th = rules.SKEW_FROM * length, math.radians(rules.SKEW_DEG)
    lines = []
    for side, at in rules.skew_places(nails, (lo + hi) / 2, d, along_grain):
        face = tuple(side * x for x in ax)
        start = _solve((n, face, w), (c["offset"] - h, _dot(face, o) + half, at))
        u = _unit(tuple(math.cos(th) * x - math.sin(th) * side * y for x, y in zip(n, e)))
        in_a = _stretches(a_built.body.shape, start, u, length)
        in_b = _stretches(b_built.body.shape, start, u, length)
        out = length - in_b[-1][1] if in_b and in_b[-1][1] < length - 1e-3 else 0.0
        lines.append({"start": start, "dir": u, "side": side, "in_a": sum(t1 - t0 for t0, t1 in in_a),
                      "in_b": sum(t1 - t0 for t0, t1 in in_b), "out": out})
    return {"lines": lines, "room": room, "contact": hi - lo, "normal": n, "along_grain": along_grain,
            "start_at": h, "problem": None}


def _span(values: list, unit: str = "mm") -> str:
    lo, hi = min(values), max(values)
    return f"{lo:.0f}{unit}" if round(lo) == round(hi) else f"{lo:.0f} to {hi:.0f}{unit}"


def skew_facts(a_built, b_built, a_part, b_part, nails: int, size: str) -> dict:
    """A skew-nailed joint's facts as built (`nail_facts` with `skew`), from its lines (`skew_lines`): each nail
    reaches 8d into `b` and stays in it (out of a face of `b`, `framing-nail-through`, or missing it: a failure),
    and each side face's row fits the contact."""
    d, _ = rules.nail(size)
    need = rules.PENETRATION * d
    problems, warns, words = [], [], []
    got = skew_lines(a_built, b_built, a_part, b_part, nails, size)
    if got["problem"]:
        return {"problems": [got["problem"]], "warns": warns, "words": words}
    lines = got["lines"]
    per = {s: sum(1 for x in lines if x["side"] == s) for s in (1, -1)}
    words.append(f"{nails} x {size}mm skew-nailed ({rules.SKEW.title}), {per[1]} and {per[-1]} on {a_part.name}'s "
                 f"two faces, started {got['start_at']:.0f}mm from the joint at {rules.SKEW_DEG:g}deg: "
                 f"{_span([x['in_a'] for x in lines])} in {a_part.name}, {_span([x['in_b'] for x in lines])} in "
                 f"{b_part.name} (8d {need:.1f}mm)")
    spacing = (rules.along(d) if got["along_grain"] else rules.ACROSS)
    words.append(f"each face holds {got['room']} over the {got['contact']:.0f}mm joint, {spacing:g}d apart "
                 f"{'along' if got['along_grain'] else 'across'} {a_part.name}'s grain and {rules.EDGE:g}d from its "
                 f"ends")
    if max(per.values()) > got["room"]:
        problems.append(f"{nails} skew nails don't fit: {a_part.name}'s two faces hold {2 * got['room']} over the "
                        f"{got['contact']:.0f}mm joint; use fewer or thinner nails")
    kinds: dict = {}  # each way a nail fails -> the nails that do
    for i, x in enumerate(lines):
        if x["in_b"] < 1e-3:
            kinds.setdefault("miss", []).append(i)
        elif x["out"] > 0.5:
            kinds.setdefault("out", []).append(i)
        elif x["in_b"] < need - 1e-9:
            kinds.setdefault("short", []).append(i)
        if x["in_a"] < 1e-3:
            kinds.setdefault("outside", []).append(i)

    def which(idx: list) -> str:
        names = ", ".join(str(i + 1) for i in idx[:6]) + (f" and {len(idx) - 6} more" if len(idx) > 6 else "")
        return f"skew nail{'s' if len(idx) > 1 else ''} {names}"

    for kind, idx in kinds.items():
        got_ = [lines[i] for i in idx]
        if kind == "miss":
            problems.append(f"{which(idx)} miss{'' if len(idx) > 1 else 'es'} {b_part.name}: "
                            f"{_span([x['in_a'] for x in got_])} in {a_part.name}, the rest in neither")
        elif kind == "out":
            problems.append(f"{which(idx)} run{'' if len(idx) > 1 else 's'} {_span([x['out'] for x in got_])} out "
                            f"of a face of {b_part.name} after {_span([x['in_b'] for x in got_])} in it "
                            f"(framing-nail-through): use a shorter nail")
        elif kind == "short":
            problems.append(f"{which(idx)} reach{'' if len(idx) > 1 else 'es'} {_span([x['in_b'] for x in got_])} "
                            f"into {b_part.name}, under 8d ({need:.1f}mm, {rules.EC5_NAILS.title.split(',')[0]}): "
                            f"use a longer nail")
        else:
            problems.append(f"{which(idx)} start{'' if len(idx) > 1 else 's'} outside {a_part.name}")
    _, bx, by, bz = _axes(b_built)
    n = got["normal"]
    end_grain = abs(_dot(n, bz)) > max(abs(_dot(n, bx)), abs(_dot(n, by)))
    if end_grain:
        words.append("into end grain: a smooth nail there carries no withdrawal load, and Eurocode 5 counts no "
                     "lateral load on it either (secondary members at a third)")
    t1 = min(x["in_a"] for x in lines)
    pen = min(x["in_b"] for x in lines)
    # in a row across the joint on each face, never a row of more than one along a's grain counted: no n_ef reduction
    return {"problems": problems, "warns": warns, "words": words, "d": d, "t1": t1, "pen": pen, "t2": pen,
            "end_grain": end_grain, "rows": [1] * nails, "along": None, "lines": lines}


def contact_patch(a_built, b_built, got: dict) -> dict | None:
    """The true contact patch of a face-nailed joint on `patch`'s face of `a` (`got`): the common face of the two
    bodies there (`common_face`), in `a`'s face axes (z along its grain, v across), as convex pieces
    (`framing_rules.convex_parts`: one for a rectangle or a parallelogram, more where a notch leaves an inside
    corner), the largest first; `area` (mm2); `angle`, `b`'s grain to `a`'s in the face (deg; None where `b` meets it
    end on). None where OCCT gives no common face."""
    c = common_face(a_built.body.shape, b_built.body.shape, normal=got["normal"])
    if c is None:
        return None
    other = 1 - got["axis"]
    pieces = []
    for poly in c["polys"]:
        local = [a_built.to_local(p) for p in poly]
        pieces += rules.convex_parts([(p[2], p[other]) for p in local])
    if not pieces:
        return None
    pieces.sort(key=area, reverse=True)
    _, _, _, az = _axes(a_built)
    _, _, _, bz = _axes(b_built)
    n = got["normal"]
    lay = tuple(x - _dot(bz, n) * y for x, y in zip(bz, n))
    norm = math.sqrt(_dot(lay, lay))
    angle = None if norm < 0.5 else math.degrees(math.acos(min(1.0, abs(_dot(lay, az)) / norm)))
    return {"pieces": pieces, "area": c["area"], "angle": angle}


def nail_facts(a_built, b_built, a_part, b_part, nails: int, size: str, skew: bool, predrill: bool = False) -> dict:
    """What a nail joint is as built: `problems` (failures), `warns` (`(code, words)` each), `words` (what it reads)."""
    d, length = rules.nail(size)
    problems, warns, words = [], [], []
    gap = _distance(a_built.body.shape, b_built.body.shape)
    if gap > TOUCH:
        problems.append(f"{a_part.name} is {gap:.3g}mm from {b_part.name}: a nail joins members that touch")
        return {"problems": problems, "warns": warns, "words": words}
    from aicad.kits.framing import SheetPanel

    if isinstance(a_part, SheetPanel):
        return sheet_nail_facts(a_built, b_built, a_part, b_part, nails, size)
    rho = rules.RHO_K.get(getattr(a_part.spec, "grade", None) or "", rules.RHO_K_DEFAULT)
    need = rules.PENETRATION * d
    if skew:
        return skew_facts(a_built, b_built, a_part, b_part, nails, size)
    got = patch(a_built, b_built, a_part)
    if got is None:
        problems.append(f"no face of {a_part.name} lies flat on {b_part.name}: nail square to a face they share, or "
                        f"skew-nail it (skew=True)")
        return {"problems": problems, "warns": warns, "words": words}
    if got["axis"] == 2:
        problems.append(f"{b_part.name} sits on {a_part.name}'s end: a nail can't be driven through a member's length; "
                        f"nail through {b_part.name} into {a_part.name} instead")
        return {"problems": problems, "warns": warns, "words": words}
    t1 = (a_part.width.value, a_part.thickness.value)[got["axis"]]
    pen = length - t1
    n = got["normal"]
    reach = [_dot(n, p) for p in vertices(b_built.body.shape)]
    available = max(reach) - min(reach)
    _, bx, by, bz = _axes(b_built)
    end_grain = abs(_dot(n, bz)) > max(abs(_dot(n, bx)), abs(_dot(n, by)))
    words.append(f"{nails} x {size}mm through {a_part.name} ({t1:g}mm) into {b_part.name}"
                 f"{' (end grain)' if end_grain else ''}: {pen:.0f}mm in it (8d {need:.1f}mm)")
    if pen < need - 1e-9:
        problems.append(f"each nail reaches {pen:.0f}mm into {b_part.name}, under 8d ({need:.1f}mm, "
                        f"{rules.EC5_NAILS.title.split(',')[0]}): use a nail at least {t1 + need:.0f}mm long")
    if pen > available + 0.5:
        warns.append(("framing-nail-through", f"the nails run {pen - available:.0f}mm out of {b_part.name}'s far side "
                                              f"({available:.0f}mm across): clench them, or use a shorter nail"))
    tmin = rules.min_through(d, rho)
    if t1 < tmin - 1e-9 and not predrill:
        warns.append(("framing-nail-split", f"{a_part.name} is {t1:g}mm thick, under {tmin:.1f}mm for a {d:g}mm "
                                            f"nail without a pilot hole: pre-drill, or use a thinner nail"))
    along, across, end_d, edge_d = ((rules.ALONG_PRE, rules.ACROSS_PRE, rules.END_PRE, rules.EDGE_PRE) if predrill
                                    else (rules.along(d), rules.ACROSS, rules.END, rules.EDGE))

    half = (a_part.width.value / 2, a_part.thickness.value / 2)
    axis, sign = got["axis"], got["sign"]

    def lift(p) -> tuple:  # a point (z, v) of the contact in a's own axes
        return (sign * half[0], p[1], p[0]) if axis == 0 else (p[1], sign * half[1], p[0])

    # a's ends, square or cut at an angle (a trim, an end cut): faces of its body as cut that look along its grain
    ends = [(n, off) for _, n, off in _planes(a_built.local_body.shape) if abs(n[2]) > 0.5]

    def edge(p, q) -> float:  # from a's end (an edge on one of its end faces), and from the rest
        at_end = any(all(abs(_dot(n, lift(c)) - off) < PLANE for c in (p, q)) for n, off in ends)
        return (end_d if at_end else edge_d) * d

    true = contact_patch(a_built, b_built, got)
    best = None
    for piece in (true["pieces"] if true is not None else [got["poly"]]):
        got_rows = row_counts(inset(piece, edge), along * d, across * d)
        if best is None or (sum(got_rows), area(piece)) > (sum(best[1]), area(best[0])):
            best = (piece, got_rows)
    poly, rows = best
    room = sum(rows)
    zs, vs = [p[0] for p in poly], [p[1] for p in poly]
    if true is None:  # kept visible: the fit then reads the members' outlines
        shape = " (read from the members' outlines: OCCT gave no common face)"
    else:
        sides = (f"{len(poly)} sides" if len(true["pieces"]) == 1 else
                 f"{len(true['pieces'])} convex parts, the roomiest read")
        angle = (f", {b_part.name}'s grain at {true['angle']:.0f}deg to {a_part.name}'s"
                 if true["angle"] is not None and true["angle"] > 0.5 else "")
        shape = f" (the common face, {true['area']:.0f}mm2, {sides}{angle})"
    words.append(f"the contact {max(zs) - min(zs):.0f} x {max(vs) - min(vs):.0f}mm{shape} holds {room} at "
                 f"{along:g}d along the grain, {across:g}d across, {edge_d:g}d from its edges and {end_d:g}d from "
                 f"{a_part.name}'s end{' (pre-drilled)' if predrill else ''}, read as unloaded (a loaded end wants "
                 f"{rules.END_LOADED_PRE if predrill else rules.END_LOADED:g}d)")
    if room < nails:
        problems.append(f"{nails} nails don't fit the contact: it holds {room} at Eurocode 5's spacings"
                        f"{' for pre-drilled nails' if predrill else ''}; use fewer or thinner nails, a wider contact"
                        f"{'' if predrill else ', or pre-drill (predrill=True)'}")
    if end_grain:
        words.append("into end grain: a smooth nail there carries no withdrawal load, and Eurocode 5 counts no "
                     "lateral load on it either (secondary members at a third)")
    return {"problems": problems, "warns": warns, "words": words, "d": d, "t1": t1, "pen": pen,
            "t2": min(pen, available), "end_grain": end_grain, "rows": packed(nails, rows) or [nails],
            "along": along, "predrill": predrill}


def sheet_nail_facts(a_built, b_built, a_part, b_part, nails: int, size: str) -> dict:
    """A sheet nailed through its face into a member, as built (`nail_facts` for a `SheetPanel`): the member lies flat on
    the sheet's face along a side of it (not its end); each nail reaches 8d into it (and not out of its far side,
    `framing-nail-through`); the row along the contact holds `nails` within the sheathing spacings
    (`board_rules.nail_row`: at most 150mm apart where the sheet's edge lands on the member, 300mm elsewhere, at
    least 0.85 x 10d, each 3d from the sheet's edges and 5d and 10d from the member's sides and ends)."""
    from aicad.processes.board.board_rules import EC5_SHEATHING, PANEL_EDGE, clip_to, nail_row
    from aicad.kits.framing import outline_of

    d, length = rules.nail(size)
    problems, warns, words = [], [], []
    got = patch(a_built, b_built, a_part)
    if got is None or got["axis"] != 1:
        problems.append(f"{b_part.name} doesn't lie flat on {a_part.name}'s face: nail a sheet through its face into "
                        f"a member under it")
        return {"problems": problems, "warns": warns, "words": words}
    _, bx, _, bz = _axes(a_built)
    _, _, _, mz = _axes(b_built)
    n = got["normal"]
    if abs(_dot(n, mz)) > 0.5:
        problems.append(f"{a_part.name} lies on {b_part.name}'s end: a sheet is nailed into a member's side, not its end "
                        f"grain")
        return {"problems": problems, "warns": warns, "words": words}
    outline = outline_of(a_part)
    poly = clip_to(got["poly"], outline)
    along = (_dot(mz, bz), _dot(mz, bx))
    norm = math.hypot(*along)
    if area(poly) < AREA or norm < 1e-9:
        problems.append(f"{b_part.name} lies under {a_part.name} outside its outline: no contact to nail")
        return {"problems": problems, "warns": warns, "words": words}
    row = nail_row(poly, (along[0] / norm, along[1] / norm), outline, d)
    t1 = a_part.thickness.value
    pen = length - t1
    need = rules.PENETRATION * d
    reach = [_dot(n, p) for p in vertices(b_built.body.shape)]
    available = max(reach) - min(reach)
    words.append(f"{nails} x {size}mm through {a_part.name} ({t1:g}mm) into {b_part.name}: {pen:.0f}mm in it "
                 f"(8d {need:.1f}mm)")
    if pen < need - 1e-9:
        problems.append(f"each nail reaches {pen:.0f}mm into {b_part.name}, under 8d ({need:.1f}mm, "
                        f"{EC5_SHEATHING.title.split(',')[0]}): use a nail at least {t1 + need:.0f}mm long")
    if pen > available + 0.5:
        warns.append(("framing-nail-through", f"the nails run {pen - available:.0f}mm out of {b_part.name}'s far side "
                                              f"({available:.0f}mm across): clench them, or use a shorter nail"))
    if not row.fewest:
        problems.append(f"no {d:g}mm nail fits {b_part.name}'s contact with {a_part.name} at its edge distances "
                        f"({PANEL_EDGE:g}d from the sheet's edges, {rules.EDGE:g}d from the member's sides): a thinner "
                        f"nail, or a wider bearing for the sheet's edge")
        return {"problems": problems, "warns": warns, "words": words}
    gap_ = row.usable / (nails - 1) if nails > 1 else 0.0
    where = "the sheet's edge on it" if row.edge else "an intermediate support"
    words.append(f"a row along {row.usable:.0f}mm of the contact, {gap_:.0f}mm apart ({where}: at most {row.most:g}mm, "
                 f"at least {row.least:.0f}mm; {PANEL_EDGE:g}d from the sheet's edges)")
    if nails < row.fewest:
        problems.append(f"{nails} nails along {row.usable:.0f}mm are {gap_:.0f}mm apart, over {row.most:g}mm "
                        f"({where}, {EC5_SHEATHING.title.split(',')[0]}): use {row.fewest}")
    elif nails > row.room:
        problems.append(f"{nails} nails don't fit {row.usable:.0f}mm at {row.least:.0f}mm apart: it holds {row.room}; "
                        f"use fewer or thinner nails")
    return {"problems": problems, "warns": warns, "words": words}


def _name(node, part) -> str:
    return part.path[len(node.part.path) + 1:] if part.path.startswith(node.part.path + ".") else part.path


def run_nail(node, decl, call) -> CheckResult:
    from aicad.kernel.measure import _child, _result

    a, b = _child(node, decl.a, decl), _child(node, decl.b, decl)
    f = nail_facts(a, b, decl.a, decl.b, decl.nails, decl.size, decl.skew, decl.predrill)
    text = "; ".join(f["words"])
    if f["problems"]:
        return _result(node, decl, FAIL, f"{decl.label}: {'; '.join(f['problems'])}" + (f" ({text})" if text else ""))
    if f["warns"]:
        code = f["warns"][0][0]
        return _result(node, decl, PASS, f"{decl.label}: {text}; {'; '.join(w for _, w in f['warns'])}, or "
                       f"allow('{code}', reason=...)", warns=code)
    return _result(node, decl, PASS, f"{decl.label}: {text}")


# --- a notch or a trim -----------------------------------------------------------------------------------------


# --- a span ----------------------------------------------------------------------------------------------------


def _slope(m_built) -> float:
    """The cosine of a member's slope: gravity's share square to it."""
    _, _, _, ez = _axes(m_built)
    return math.sqrt(max(0.0, 1.0 - ez[2] * ez[2]))


# --- a beam on its bearings (pure: mm, N, N/mm) ------------------------------------------------------------------


def _notched_onto(assembly, member, support) -> bool:
    """Whether a `framing.notch` of `assembly` or a sub-assembly of it notches `member` over `support`."""
    return any(q is support for q in notches_of(assembly, member))


# --- a framing anchor ------------------------------------------------------------------------------------------

def _overlap(a, b) -> float:
    return volume(nd_common(a, b).Shape())


def run_tie(node, decl, call) -> CheckResult:
    """The members touch, and each of the anchor's legs lies flush on its member (within `TOUCH`) and clear of both
    members (no more than `CUT` shared)."""
    from aicad.kernel.measure import _child, _result

    a, b = _child(node, decl.a, decl), _child(node, decl.b, decl)
    legs = ((_child(node, decl.on_a, decl), decl.a, a), (_child(node, decl.on_b, decl), decl.b, b))
    spec = rules.anchor(decl.anchor)
    problems = []
    gap = _distance(a.body.shape, b.body.shape)
    if gap > TOUCH:
        problems.append(f"{decl.a.name} is {gap:.3g}mm from {decl.b.name}: an anchor ties members that touch")
    for leg, part, built in legs:
        off = _distance(leg.body.shape, built.body.shape)
        if off > TOUCH:
            problems.append(f"its leg on {part.name} stands {off:.3g}mm off it: the face there is cut away")
        for other in (a, b):
            shared = _overlap(leg.body.shape, other.body.shape)
            if shared > CUT:
                problems.append(f"its leg on {part.name} runs into {other.part.name} ({shared:.3g}mm3)")
    words = (f"{spec.title}: {spec.nails[0]} nails into {decl.a.name}, {spec.nails[1]} into {decl.b.name}; uplift "
             f"{spec.uplift / 1000:.2f}kN ({'a safe working load' if spec.basis == 'allowable' else 'characteristic'}"
             f", {spec.source.title.split(',')[0]})")
    if problems:
        return _result(node, decl, FAIL, f"{decl.label}: {'; '.join(problems)} ({words})")
    return _result(node, decl, PASS, f"{decl.label}: {words}")


def _ties(assembly, a, b) -> list:
    """The anchors (`framing_rules.AnchorSpec`) of every `framing.tie` between parts `a` and `b`, either way round, made by
    `assembly` or a sub-assembly of it (a wall panel ties its own studs to its plates)."""
    from aicad.kits.framing import joints_of

    out, stack = [], [assembly]
    while stack:
        level = stack.pop()
        out += [rules.anchor(args["anchor"]) for _, kind, p, q, args in joints_of(level)
                if kind == "tie" and {id(p), id(q)} == {id(a), id(b)}]
        stack += [c for c in level.__dict__.get("_children", {}).values() if c.kind == "assembly"]
    return out


def _held(anchors: list, wind: float, dead: float) -> tuple[float, float, str] | None:
    """`(load, resists, words)` of anchors holding down `wind` and `dead` (N): the load for their basis and what they
    resist; None when they are of two bases."""
    bases = {x.basis for x in anchors}
    if len(bases) != 1:
        return None
    basis = bases.pop()
    load = rules.uplift_load(wind, dead, basis)
    resists = sum(rules.anchor_resists(x) for x in anchors)
    names: dict = {}
    for x in anchors:
        names[x.name] = names.get(x.name, 0) + 1
    return load, resists, " + ".join(f"{n} x {k}" for k, n in names.items())


def uplift_facts(m_built, sup_builts: list, part, sup_parts: list, assembly, wind: float, dead: float,
                 spacing: float, path: list, density: float | None, nails_of=None) -> dict:
    """What an uplift check reads (`wind`, `dead` MPa, `spacing` mm, `density` g/cm3): `problems`, `links` (each a
    `(from, to, load N, resists N, anchors words)`), `wind_n` and `dead_n` (N on the tied supports), `worst` (the
    largest load over resistance). `nails_of(upper, lower)`: `(resists N, words)` of the nails' withdrawal where a
    link of `path` is nailed and not tied (None where it is not nailed), against 1.5W - 0.9G."""
    found, problems = bearings_of(m_built, sup_builts, part)
    tied = [(p, b) for p, b in zip(sup_parts, found) if b is not None and _ties(assembly, part, p)]
    if not tied:
        return {"problems": problems + [f"nothing ties {part.name} down to {', '.join(p.name for p in sup_parts)}: "
                                        f"add a framing.tie"]}
    length = part.length.value
    cos = _slope(m_built)
    h, b = part.width.value, part.thickness.value
    own = (h * b * density / 1000 * 9.81e-3) if density else 0.0  # N/mm
    shares = rules.tributary([x for _, x in tied], length)
    links, worst = [], 0.0
    reactions = {}
    for (p, _), share in zip(tied, shares):
        w, g = wind * spacing * share, (dead * spacing + own) * cos * share
        reactions[id(p)] = (w, g)
        got = _held(_ties(assembly, part, p), w, g)
        if got is None:
            problems.append(f"the anchors tying {part.name} to {p.name} are of two kinds of rating: one kind")
            continue
        links.append((part.name, p.name, *got))
    w0, g0 = reactions.get(id(path[0][0]), next(iter(reactions.values()))) if path else (0.0, 0.0)
    for upper, lower in path:
        anchors = _ties(assembly, upper, lower)
        if not anchors:
            nailed = nails_of(upper, lower) if nails_of is not None else None
            if nailed is None:
                problems.append(f"nothing ties {upper.name} down to {lower.name}: add a framing.tie")
                continue
            links.append((upper.name, lower.name, rules.uplift_load(w0, g0, "characteristic"), *nailed))
            continue
        got = _held(anchors, w0, g0)
        if got is None:
            problems.append(f"the anchors tying {upper.name} to {lower.name} are of two kinds of rating: one kind")
            continue
        links.append((upper.name, lower.name, *got))
    for src, dst, load, resists, words in links:
        worst = max(worst, load / resists if resists > 0 else math.inf)
        if load > resists + 1e-9:
            problems.append(f"{words} holding {src} to {dst} resist {resists / 1000:.2f}kN, under the "
                            f"{load / 1000:.2f}kN uplift: more or stronger anchors")
    total_w = sum(w for w, _ in reactions.values())
    total_g = sum(g for _, g in reactions.values())
    return {"problems": problems, "links": links, "wind_n": total_w, "dead_n": total_g, "worst": worst,
            "length": length}


def run_uplift(node, decl, call) -> CheckResult:
    from aicad.kernel.measure import _child, _result
    from aicad.process import MATERIALS

    m = _child(node, decl.member, decl)
    sups = [_child(node, s, decl) for s in decl.supports]
    name = getattr(decl.member, "material", None)
    density = MATERIALS.get(name) if isinstance(name, str) else None
    f = uplift_facts(m, sups, decl.member, list(decl.supports), node.part, decl.wind.value, decl.dead.value,
                     decl.spacing.value, list(decl.path), density,
                     nails_of=lambda upper, lower: nails_withdraw(node, decl, upper, lower))
    if "links" not in f:
        return _result(node, decl, FAIL, f"{decl.label}: {'; '.join(f['problems'])}")
    text = (f"wind {decl.wind.value * 1000:g}kPa over {decl.spacing.value:g}mm x {f['length']:.0f}mm lifts "
            f"{f['wind_n'] / 1000:.2f}kN, {f['dead_n'] / 1000:.2f}kN of dead load and its own weight holding it "
            f"({rules.WIND_UPLIFT.title}); " + "; ".join(
                f"{src} to {dst}: {words} resist {resists / 1000:.2f}kN of {load / 1000:.2f}kN "
                f"({load / resists if resists > 0 else math.inf:.0%})" for src, dst, load, resists, words in
                f["links"]))
    shown, expected = f"{f['worst']:.0%}", "<= 100%"
    if f["problems"]:
        return _result(node, decl, FAIL, f"{decl.label}: {'; '.join(f['problems'])} ({text})", shown, expected)
    return _result(node, decl, PASS, f"{decl.label}: {text}", shown, expected)


# --- a nail joint's capacity -----------------------------------------------------------------------------------

def _rho(part) -> float:
    return rules.RHO_K.get(getattr(optional(part, "spec"), "grade", None) or "", rules.RHO_K_DEFAULT)


def nail_capacity(f: dict, a_part, b_part, nails: int, service: int = 2, secondary: bool = False) -> dict:
    """A nail joint's characteristic capacities from its facts (`nail_facts`): `fv` (N, one nail's lateral F_v,Rk by
    Johansen, `framing_rules.EC5_LATERAL`, none into end grain or a third in a secondary structure), `mode`, `fax`
    (N, one nail's withdrawal F_ax,Rk, `EC5_WITHDRAWAL`), `n_ef` and `k_ef` (the rows along `a`'s grain; skew nails
    count each), `words`."""
    d, t1, t2, pen = f["d"], f["t1"], f["t2"], f["pen"]
    rho_a, rho_b = _rho(a_part), _rho(b_part)
    my = rules.yield_moment(d)
    fh1, fh2 = rules.embedment(d, rho_a, f.get("predrill", False)), rules.embedment(d, rho_b)
    fax = rules.withdrawal(d, t2, t1, rho_b, rho_a, f["end_grain"])
    fv, mode = rules.johansen(fh1, fh2, t1, t2, d, my, fax)
    words = [f"each nail F_v,Rk {fv:.0f}N (Johansen mode {mode}: f_h {fh1:.1f} and {fh2:.1f}MPa, t {t1:.0f} and "
             f"{t2:.0f}mm, M_y {my:.0f}Nmm)"]
    if f["end_grain"]:
        ok = secondary and nails >= rules.END_GRAIN_NAILS and pen >= rules.END_GRAIN_PEN * d and service != 3
        fv *= rules.END_GRAIN_SECONDARY if ok else 0.0
        words.append(f"into {b_part.name}'s end grain: "
                     + (f"a third of it, a secondary structure ({fv:.0f}N)" if ok else
                        "no lateral load (EN 1995-1-1 8.3.1.2; a secondary structure's third wants secondary=True, "
                        f"{rules.END_GRAIN_NAILS} or more nails {rules.END_GRAIN_PEN:g}d in)"))
    if f["along"] is None:
        k, nef = 1.0, float(nails)
    else:
        k = rules.k_ef(f["along"], f.get("predrill", False))
        nef = rules.n_ef(f["rows"], k)
    words.append(f"n_ef {nef:.2f} of {nails} (rows of {', '.join(str(n) for n in f['rows'])} along "
                 f"{a_part.name}'s grain, k_ef {k:.2f}; each row filled before the next, the least favourable "
                 f"layout)" if f["along"] is not None else
                 f"{nails} skew nails, each counted")
    words.append(f"each F_ax,Rk {fax:.0f}N" + (" (none in end grain)" if f["end_grain"] else
                                               f" ({t2:.0f}mm in, {t2 / d:.1f}d)"))
    return {"fv": fv, "mode": mode, "fax": fax, "n_ef": nef, "k_ef": k, "words": words}


def combos(shear, withdrawal, duration: str, node, decl) -> list:
    """`[(name, duration, V_d N, X_d N)]`: the design load cases of a `framing.nails_hold_ok`. A force is its design
    value as given, under `duration`; a `framing.TimberLoad` (characteristic G and Q, read now) gives 1.35G (permanent,
    where it has a G) and 1.35G + 1.5Q (under `duration`)."""
    from aicad.cards.timber import GAMMA_G, GAMMA_Q

    loads = [(None if x is None else load_gq(node, x, decl)) if not hasattr(x, "dim") else x for x in
             (shear, withdrawal)]
    if not any(isinstance(x, tuple) for x in loads):
        return [("as given", duration, *(0.0 if x is None else x.value for x in loads))]

    def part(x, fg, fq):
        if x is None:
            return 0.0
        return x.value if hasattr(x, "dim") else fg * x[0] + fq * x[1]

    out = []
    if any(isinstance(x, tuple) and x[0] > 0 for x in loads):
        out.append(("1.35G", "permanent", *(part(x, GAMMA_G, 0.0) for x in loads)))
    out.append(("1.35G + 1.5Q", duration, *(part(x, GAMMA_G, GAMMA_Q) for x in loads)))
    return out


def hold_facts(cap: dict, nails: int, cases: list, service: int) -> dict:
    """Each design case of a nail joint against its capacity (`nail_capacity`): `cases` `[(name, duration, V_d,
    X_d, F_v,Rd, F_ax,Rd, k_mod, use)]` and `worst`. EN 1995-1-1 8.3.3: a smooth nail's V/F_v,Rd + X/F_ax,Rd <= 1;
    no permanent or long-term withdrawal."""
    out, worst = [], 0.0
    for name, duration, v, x in cases:
        km = rules.k_mod(duration, service)
        v_rd = km * cap["n_ef"] * cap["fv"] / rules.GAMMA_M_CONN
        x_rd = 0.0 if duration in ("permanent", "long") else km * nails * cap["fax"] / rules.GAMMA_M_CONN
        use = 0.0
        for load, rd in ((v, v_rd), (x, x_rd)):
            if load > 1e-9:
                use += load / rd if rd > 0 else math.inf
        worst = max(worst, use)
        out.append((name, duration, v, x, v_rd, x_rd, km, use))
    return {"cases": out, "worst": worst}


def _nail_joints(assembly, a, b) -> list:
    """`(through, into, args)` of every `framing.nail` between parts `a` and `b`, either way round, made by
    `assembly` or a sub-assembly of it."""
    from aicad.kits.framing import joints_of

    out, stack = [], [assembly]
    while stack:
        level = stack.pop()
        out += [(p, q, args) for _, kind, p, q, args in joints_of(level)
                if kind == "nail" and {id(p), id(q)} == {id(a), id(b)}]
        stack += [c for c in level.__dict__.get("_children", {}).values() if c.kind == "assembly"]
    return out


def nails_withdraw(node, decl, upper, lower) -> tuple | None:
    """`(resists N, words)`: the design withdrawal capacity, under the wind (k_mod instantaneous, gamma_M 1.3), of
    the nails between `upper` and `lower` (an uplift path's link with no anchor); None where they are not nailed."""
    from aicad.kernel.measure import _child

    found = _nail_joints(node.part, upper, lower)
    if not found:
        return None
    total, words = 0.0, []
    for p, q, args in found:
        f = nail_facts(_child(node, p, decl), _child(node, q, decl), p, q, args["nails"], args["size"],
                       args["skew"], args.get("predrill", False))
        if f["problems"] or "d" not in f:
            words.append(f"{args['nails']} x {args['size']} nails that fail as built")
            continue
        cap = nail_capacity(f, p, q, args["nails"])
        total += args["nails"] * cap["fax"] * rules.K_MOD_WIND / rules.GAMMA_M_CONN
        words.append(f"{args['nails']} x {args['size']} {'skew ' if args['skew'] else ''}nails' withdrawal"
                     + (" (end grain: none)" if f["end_grain"] else ""))
    return total, " + ".join(words) + " (EN 1995-1-1 8.3.2, against 1.5W - 0.9G)"


def run_nails_hold(node, decl, call) -> CheckResult:
    from aicad.kernel.measure import _child, _result

    a, b = _child(node, decl.a, decl), _child(node, decl.b, decl)
    f = nail_facts(a, b, decl.a, decl.b, decl.nails, decl.size, decl.skew, decl.predrill)
    if f["problems"]:
        return _result(node, decl, FAIL, f"{decl.label}: the joint fails as built: {'; '.join(f['problems'])}")
    try:
        cases = combos(decl.shear, decl.withdrawal, decl.duration, node, decl)
    except Unread as e:
        return _result(node, decl, FAIL, f"{decl.label}: its load can't be read: {e}")
    cap = nail_capacity(f, decl.a, decl.b, decl.nails, decl.service, decl.secondary)
    got = hold_facts(cap, decl.nails, cases, decl.service)
    text = "; ".join(cap["words"]) + "; " + "; ".join(
        f"{name} ({duration}, k_mod {km:g}): "
        + ", ".join(w for w in (f"shear {v / 1000:.2f}kN of {v_rd / 1000:.2f}kN" if v > 1e-9 or x <= 1e-9 else "",
                                f"withdrawal {x / 1000:.2f}kN of {x_rd / 1000:.2f}kN" if x > 1e-9 else "") if w)
        + f" ({use:.0%})" for name, duration, v, x, v_rd, x_rd, km, use in got["cases"])
    text += f" (EN 1995-1-1 8.2, 8.3; gamma_M {rules.GAMMA_M_CONN:g})"
    shown, expected = f"{got['worst']:.0%}", "<= 100%"
    if got["worst"] > 1 + 1e-9:
        fix = ("more or thicker nails, or a longer one further into the other member" if cap["fv"] > 0 or cap["fax"] > 0
               else "a nail into side grain, or an anchor (framing.tie)")
        return _result(node, decl, FAIL, f"{decl.label}: the nails are short of the load: {fix} ({text})", shown,
                       expected)
    return _result(node, decl, PASS, f"{decl.label}: {text}", shown, expected)


# --- sheathing and racking -------------------------------------------------------------------------------------

def sheet_nail_rd(kind: str, t: float, size: str, rho_frame: float, duration: str, service: int) -> tuple:
    """`(F_f,Rd N, words)`: a sheet's edge nail's lateral design capacity into the framing (Johansen, the sheet's
    embedment over timber's: OSB's or plywood's, `kind`, `t` mm thick; k_mod sqrt(timber's x the sheet's), gamma_M
    1.3, times 1.2 at the sheet's edge)."""
    d, length = rules.nail(size)
    pen = length - t
    rho_sheet = rules.RHO_K_OSB if kind == "osb" else rules.RHO_K_PLYWOOD
    fh1, fh2 = rules.embedment_panel(d, kind, t, rho_sheet), rules.embedment(d, rho_frame)
    fax = rules.withdrawal(d, pen, t, rho_frame, rho_sheet)
    fv, mode = rules.johansen(fh1, fh2, t, pen, d, rules.yield_moment(d), fax)
    k_t, k_o = rules.k_mod(duration, service), rules.k_mod(duration, service, kind)
    if k_o is None:
        return 0.0, f"OSB/3 has no k_mod in service class {service}"
    km = math.sqrt(k_t * k_o)
    rd = rules.RACKING_EDGE * km * fv / rules.GAMMA_M_CONN
    return rd, (f"each {size} nail F_f,Rk {fv:.0f}N (mode {mode}), F_f,Rd {rd:.0f}N (k_mod {km:.3g}, "
                f"x{rules.RACKING_EDGE:g} at a sheet's edge)")


def face_area(builts: list, u: tuple, above: float) -> float:
    """The area (mm2) the wind blowing along `u` meets on the bodies of `builts`: the convex outline of their
    vertices on the plane square to `u`, above the height `above`."""
    w = _unit3((-u[1], u[0], 0.0))  # horizontal, square to u
    from aicad.kernel.measure.base import _placed_bodies

    pts = []
    for b in builts:
        for _, body in _placed_bodies(b):
            pts += [(_dot(p, w), p[2]) for p in vertices(body.shape)]
    poly = clip(hull(pts), (0.0, 1.0), above) if len(pts) >= 3 else []
    return area(poly) if len(poly) >= 3 else 0.0


HOLD_REACH = 100.0  # mm: a stud this near a sheathed run's end holds it down


def racking_facts(wall_built, face_builts: list, wind: float, shared: int, duration: str, service: int,
                  hold_of=None, sheets=()) -> dict:
    """What a racking check reads (`wind` MPa): the wall's line and height from its members, its sheets as
    EN 1995-1-1 9.2.4.2's method A panels (`framing_rules.EC5_RACKING`), the wind's characteristic and design shear
    on it (the face area above half the wall's height, over `shared` walls, 1.5 on the wind): `problems`, `words`,
    `f_d`, `r_d`, `use`. `sheets`: each sheet nailed to the wall's members, `(built, kind, t, size, spacing, plates)`:
    `kind` "osb" or "plywood" (None: neither, not counted), `t` its thickness, `size` its nails, `spacing` the widest
    spacing of its rows along its edges (mm), `plates` whether it is nailed to the wall's sole and top plate. Each
    sheathed run's ends are held down against F_v h / b (its share of the shear, the wall's height over the run's
    width; the dead load on it not counted): `hold_of(studs, sole, T_k)` gives `(load, resists, words)` of what ties
    the studs within `HOLD_REACH` of the end down to the sole (lowest plate) against the characteristic uplift `T_k`
    N, or None where nothing does."""
    from aicad.kits.framing import Member

    kids = [c for c in wall_built.children.values() if c.body is not None]
    members = [c for c in kids if isinstance(c.part, Member)]
    problems, words = [], []
    if not members:
        return {"problems": [f"{wall_built.part.name} has no framing members"], "words": []}
    flat = []
    for m in members:
        _, _, _, ez = _axes(m)
        if abs(ez[2]) < 0.2:
            flat.append((m.part.length.value, ez))
    if not flat:
        return {"problems": [f"{wall_built.part.name} has no plate (a horizontal member): which way it runs isn't "
                             f"read"], "words": []}
    ez = max(flat, key=lambda x: x[0])[1]
    u = _unit3((ez[0], ez[1], 0.0))
    zs = [p[2] for m in members for p in vertices(m.body.shape)]
    z0, h = min(zs), max(zs) - min(zs)
    rho = _rho(members[0].part)
    studs, posts = [], []
    for m in members:
        _, _, _, mz = _axes(m)
        if abs(mz[2]) > 0.9:
            us = [_dot(p, u) for p in vertices(m.body.shape)]
            studs.append((min(us), max(us)))
            posts.append((min(us), max(us), m))
    sole = min((m for m in members if abs(_axes(m)[3][2]) < 0.2),
               key=lambda m: min(p[2] for p in vertices(m.body.shape)))
    panels, total = [], 0.0
    lo_u = min(_dot(p, u) for m in members for p in vertices(m.body.shape))
    hi_u = max(_dot(p, u) for m in members for p in vertices(m.body.shape))
    for s, kind, t, size, spacing, plates in sheets:
        us = [_dot(p, u) for p in vertices(s.body.shape)]
        szs = [p[2] for p in vertices(s.body.shape)]
        s0, s1 = max(min(us), lo_u), min(max(us), hi_u)  # its width over the wall's framing
        tall = min(max(szs), z0 + h) - max(min(szs), z0)
        b = s1 - s0
        if kind is None:
            words.append(f"{s.part.name} is neither OSB nor plywood (a timber card sheet): not counted")
            continue
        if not plates:
            words.append(f"{s.part.name} is not nailed to both the wall's sole and its top plate: not counted")
            continue
        if tall < 0.95 * h:
            words.append(f"{s.part.name} ({b:.0f} x {tall:.0f}mm over the wall) is short of the wall's {h:.0f}mm "
                         f"height: not counted")
            continue
        if b < rules.NARROW * h:
            words.append(f"{s.part.name} is {b:.0f}mm wide, under h/4 ({rules.NARROW * h:.0f}mm): not counted")
            continue
        under = sorted((max(a, s0), min(c, s1)) for a, c in studs if c > s0 + 1e-6 and a < s1 - 1e-6)
        gaps = [q[0] - p[1] for p, q in zip(under, under[1:])]
        if under:
            gaps += [under[0][0] - s0, s1 - under[-1][1]]
        b_net = max(gaps + [0.0]) if under else b
        if b_net / t > rules.BUCKLE + 1e-9:
            problems.append(f"{s.part.name} spans {b_net:.0f}mm between studs, over {rules.BUCKLE:g} times its "
                            f"{t:g}mm: it may buckle (closer studs or a thicker sheet)")
        rd, nail_words = sheet_nail_rd(kind, t, size, rho, duration, service)
        r = rules.racking_panel(rd, b, h, spacing)
        total += r
        panels.append((s0, s1, r))
        c = 1.0 if b >= h / 2 else b / (h / 2)
        words.append(f"{s.part.name} {b:.0f}mm wide (c {c:.2f}), its edge nails at {spacing:.0f}mm at most: "
                     f"{r / 1000:.2f}kN; {nail_words}")
    above = z0 + h / 2
    a = face_area(face_builts, u, above)
    f_k = wind * a / shared
    f_d = rules.GAMMA_W * f_k
    lead = (f"the wind {wind * 1000:g}kPa on {a / 1e6:.2f}m2 of face above half the wall's {h:.0f}mm height, over "
            f"{shared} wall{'s' * (shared > 1)}: {f_k / 1000:.2f}kN, {f_d / 1000:.2f}kN design (1.5W) along "
            f"{wall_built.part.name}")
    runs = []
    for s0, s1, r in sorted(panels):
        if runs and s0 <= runs[-1][1] + 1.0:
            runs[-1] = (runs[-1][0], max(runs[-1][1], s1), runs[-1][2] + r)
        else:
            runs.append((s0, s1, r))
    holds = [f"{(f_d * r / total) * h / (s1 - s0) / 1000:.2f}kN" for s0, s1, r in runs] if total > 0 else []
    held, hold_use = [], 0.0
    for s0, s1, r in runs if total > 0 and hold_of is not None else []:
        t_k = f_k * r / total * h / (s1 - s0)
        for edge, near in ((s0, lambda a, c: a < s0 + HOLD_REACH and c > s0 - 1.0),
                           (s1, lambda a, c: c > s1 - HOLD_REACH and a < s1 + 1.0)):
            at = [p for a, c, p in posts if near(a, c)]
            names = ", ".join(p.part.name for p in at) or "no stud"
            got = hold_of(at, sole, t_k) if at else None
            if got is None:
                hold_use = math.inf
                problems.append(f"nothing holds the sheathed run's end at {edge:.0f}mm ({names}) down to "
                                f"{sole.part.name} against its {rules.GAMMA_W * t_k / 1000:.2f}kN design uplift (F_v h/b): "
                                f"a framing.tie from the end stud to the sole (an SSP stud plate tie, or a hold-down)")
                continue
            load, resists, what = got
            use = load / resists if resists > 0 else math.inf
            hold_use = max(hold_use, use)
            held.append(f"{names} to {sole.part.name}: {what} resist {resists / 1000:.2f}kN of {load / 1000:.2f}kN "
                        f"({use:.0%})")
            if load > resists + 1e-9:
                problems.append(f"the hold-down at the sheathed run's end at {edge:.0f}mm ({names}): {what} resist "
                                f"{resists / 1000:.2f}kN, under its {load / 1000:.2f}kN uplift: more or stronger "
                                f"anchors")
    if not panels:
        problems.append(f"{wall_built.part.name} has no full-height sheathing: studs nailed between plates carry no "
                        f"racking (a nail's moment capacity counts as none); sheathe it (framing.sheet, nailed to its plates and studs); a diagonal "
                        f"brace is not modelled")
    elif f_d > total + 1e-9:
        problems.append(f"its sheathing resists {total / 1000:.2f}kN, under the {f_d / 1000:.2f}kN racking: nail it "
                        f"closer (nails=), sheathe more of it or both faces")
    words = [lead, f"racking resistance {total / 1000:.2f}kN (EN 1995-1-1 9.2.4.2 method A)"] + words
    if holds:
        words.append("each sheathed run's ends take " + ", ".join(holds) + " design up and down (F_v h/b; the dead "
                     "load on them not counted, the stud's bearing on the sole under the down force not checked)")
    if held:
        words.append("held down: " + "; ".join(held))
    use = f_d / total if total > 0 else math.inf
    return {"problems": problems, "words": words, "f_d": f_d, "r_d": total, "use": max(use, hold_use)}


def _built_of(node, part):
    """The built node of `part` under `node` (itself, or any depth down), or None."""
    stack = [node]
    while stack:
        b = stack.pop()
        if b.part is part:
            return b
        stack += list(b.children.values())
    return None


def wall_sheets(node, wall) -> list:
    """Every sheet (`framing.sheet`) nailed to a member of the wall panel `wall` (built) by `node`'s assembly or one
    below it, for `racking_facts`: `(built, kind, t, size, spacing, plates)`, its nails' widest spacing along its
    edges read from each joint's row (`board_rules.nail_row`, where the kit placed both: the row's usable length over
    its nails' gaps)."""
    from aicad.processes.board.board_rules import nail_row
    from aicad.cards.timber import OSB, Plywood
    from aicad.kits.framing import SheetPanel, Member, contact, joints_of, outline_of

    members = [c.part for c in wall.children.values() if isinstance(c.part, Member)]
    ids = {id(m) for m in members}
    flat = [c for c in wall.children.values() if isinstance(c.part, Member) and abs(_axes(c)[3][2]) < 0.2]
    low = min(flat, key=lambda m: min(p[2] for p in vertices(m.body.shape)), default=None)
    high = max(flat, key=lambda m: max(p[2] for p in vertices(m.body.shape)), default=None)
    found: dict = {}
    stack = [node.part]
    while stack:
        level = stack.pop()
        for _, kind, p, q, args in joints_of(level):
            if kind == "nail" and isinstance(p, SheetPanel) and id(q) in ids:
                found.setdefault(id(p), (p, []))[1].append((level, q, args))
        stack += [c for c in level.__dict__.get("_children", {}).values() if c.kind == "assembly"]
    out = []
    for board, joints in found.values():
        built = _built_of(node, board)
        if built is None or built.body is None:
            continue
        spec = board.spec
        kind = "osb" if isinstance(spec, OSB) else "plywood" if isinstance(spec, Plywood) else None
        size, widest = joints[0][2]["size"], 0.0
        into = {id(q) for _, q, _ in joints}
        for level, q, args in joints:
            got = contact(level, board, q)
            if got is None:
                continue
            row = nail_row(got[0], got[1], outline_of(board), rules.nail(args["size"])[0])
            if row.edge:
                n = args["nails"]
                widest = max(widest, row.usable / (n - 1) if n > 1 else row.usable)
        plates = low is not None and id(low.part) in into and id(high.part) in into
        out.append((built, kind, board.thickness.value, size, widest or math.inf, plates))
    return out


def run_racking(node, decl, call) -> CheckResult:
    from aicad.kernel.measure import _child, _result

    wall = _child(node, decl.wall, decl)
    faces = [_child(node, p, decl) for p in decl.face]
    def hold_of(studs, sole, t_k):
        """What ties `studs` (built) down to `sole`: their anchors, or else their nails' withdrawal."""
        anchors = [a for st in studs for a in _ties(node.part, st.part, sole.part)]
        if anchors:
            return _held(anchors, t_k, 0.0)
        total, words = 0.0, []
        for st in studs:
            builts = {id(st.part): st, id(sole.part): sole}
            for p, q, args in _nail_joints(node.part, st.part, sole.part):
                f = nail_facts(builts[id(p)], builts[id(q)], p, q, args["nails"], args["size"], args["skew"],
                               args.get("predrill", False))
                if f["problems"] or "d" not in f:
                    continue
                total += args["nails"] * nail_capacity(f, p, q, args["nails"])["fax"] * rules.K_MOD_WIND / \
                    rules.GAMMA_M_CONN
                words.append(f"{args['nails']} x {args['size']} nails' withdrawal"
                             + (" (end grain: none)" if f["end_grain"] else ""))
        if total <= 0:
            return None
        return rules.uplift_load(t_k, 0.0, "characteristic"), total, " + ".join(words)

    f = racking_facts(wall, faces, decl.wind.value, decl.shared, decl.duration, decl.service, hold_of,
                      wall_sheets(node, wall))
    text = "; ".join(f["words"])
    if "f_d" not in f:
        return _result(node, decl, FAIL, f"{decl.label}: {'; '.join(f['problems'])}")
    shown, expected = (f"{f['use']:.0%}" if math.isfinite(f["use"]) else "no resistance"), "<= 100%"
    if f["problems"]:
        return _result(node, decl, FAIL, f"{decl.label}: {'; '.join(f['problems'])} ({text})", shown, expected)
    return _result(node, decl, PASS, f"{decl.label}: {text}", shown, expected)
