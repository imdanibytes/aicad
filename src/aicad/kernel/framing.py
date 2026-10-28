"""The framing kit's checks (`aicad.kits.framing`), read from the members as built.

**A nail joint** (`run_nail`). The two members touch (within `TOUCH`). Face nailed, the nails go in square to a face of
`a` (the member nailed through) that the other member lies flat on: the contact patch is where the other's vertices
on that plane, as a convex outline, overlap `a`'s face (`patch`). The nail's head side is `a`'s thickness along it,
its point side the rest of its length (skew nailed, two thirds of it: `framing_rules.SKEW_IN`), which must reach 8
diameters into `b` and not run out of `b`'s far side (`framing-nail-through`, a warning: a clenched nail); `a` at
least 7d thick (`framing-nail-split`, a warning: pre-drill). The nails fit the patch when a grid at 10d along `a`'s
grain (12d from d 5mm) and 5d across it, inside the patch inset 5d from its edges and 10d from `a`'s end (read as
unloaded: a loaded end wants 15d, which the check names), holds as many (`fits`; `framing_rules.EC5_NAILS`); a skew nail's place is not read. Into `b`'s end grain it
says so: a smooth nail there carries no withdrawal or lateral load (Eurocode 5).

**A notch or a trim** (`run_cut`): the member is one piece, touches what it was cut to, and the cut removed
something; a notch's depth is its extent across the member's depth (its own x) where it does not run through it,
over a third of that depth warns `framing-notch`.

**A span** (`run_span`): the member's line, the bearing of each support (the stretch of the line its vertices
project onto, its middle the support's point), the longest bay between them as a simply supported beam: the
gravity load square to the member (the dead load over the slope, the imposed on plan or along it, the member's own
weight), the bending stress M/W on the section as it stands against the spec's strength, the sag 5wL^4/384EI against
L/300.

**A framing anchor** (`run_tie`): the members touch, and each of its legs lies flush on its member and runs into
neither. **Uplift** (`run_uplift`): the wind's net pressure over the member's share of the roof (its length by the
spacing) lifts it; its dead load and own weight, square to it, hold it down; the lift is shared among the supports
it is tied to by tributary length (`framing_rules.tributary`), and each tie's anchors, and each link of `path` on
down, must resist their share (`framing_rules.WIND_UPLIFT`: a safe working load against W - 0.6G, a characteristic
one, reduced by k_mod / gamma_M, against 1.5W - 0.9G)."""
import math

from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib
from OCP.BRep import BRep_Tool

from aicad import framing_rules as rules
from aicad.framing_rules import area, clip, fits, hull, inset  # re-exported: the patch geometry
from aicad.checks import FAIL, PASS, CheckResult
from aicad.kernel.faces import solids_of, vertices_of, volume

TOUCH = 0.02  # mm: two members this near touch
PLANE = 0.05  # mm: a vertex this near a face's plane lies on it
CUT = 1e-3  # mm3: a cut that removes less cut nothing
AREA = 1.0  # mm2: a contact patch smaller than this is an edge, not a face


def _distance(a, b) -> float:
    d = BRepExtrema_DistShapeShape(a, b)
    d.Perform()
    return d.Value() if d.IsDone() else math.inf


def vertices(shape) -> list:
    """The points of `shape`'s vertices."""
    return [(p.X(), p.Y(), p.Z()) for p in (BRep_Tool.Pnt_s(v) for v in vertices_of(shape))]


def _axes(built) -> tuple:
    """`(origin, x, y, z)` of a built part's own axes, in the world."""
    o = built.to_world((0.0, 0.0, 0.0))
    return (o, *(tuple(c - p for c, p in zip(built.to_world(e), o)) for e in ((1.0, 0, 0), (0, 1.0, 0), (0, 0, 1.0))))


def _dot(a, b) -> float:
    return sum(x * y for x, y in zip(a, b))


# --- convex outlines: `framing_rules`' (pure, so the framing kit reads them too) ------------------------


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


def nail_facts(a_built, b_built, a_part, b_part, nails: int, size: str, skew: bool, predrill: bool = False) -> dict:
    """What a nail joint is as built: `problems` (failures), `warns` (`(code, words)` each), `words` (what it reads)."""
    d, length = rules.nail(size)
    problems, warns, words = [], [], []
    gap = _distance(a_built.body.shape, b_built.body.shape)
    if gap > TOUCH:
        problems.append(f"{a_part.name} is {gap:.3g}mm from {b_part.name}: a nail joins members that touch")
        return {"problems": problems, "warns": warns, "words": words}
    from aicad.kits.framing import Board

    if isinstance(a_part, Board):
        return sheet_nail_facts(a_built, b_built, a_part, b_part, nails, size)
    rho = rules.RHO_K.get(getattr(a_part.spec, "grade", None) or "", rules.RHO_K_DEFAULT)
    need = rules.PENETRATION * d
    if skew:
        t1 = length * (1 - rules.SKEW_IN)
        pen = length - t1
        words.append(f"skew-nailed: about {pen:.0f}mm of each {size}mm nail in {b_part.name} "
                     f"({rules.SKEW.title.split(',')[0]})")
        if pen < need - 1e-9:
            problems.append(f"a skew nail's {pen:.0f}mm in {b_part.name} is under 8d ({need:.1f}mm): use a longer nail")
        # started on a's two broad faces, in a row across its depth: 5d apart and 5d from its edges (`EC5_NAILS`)
        room = 2 * (int(math.floor((a_part.width.value - 2 * rules.EDGE * d) / (rules.ACROSS * d) + 1e-9)) + 1)
        room = max(room, 0) if a_part.width.value >= 2 * rules.EDGE * d else 0
        words.append(f"{a_part.name}'s two faces hold {room} skew nails, {rules.ACROSS:g}d apart across its "
                     f"{a_part.width.value:g}mm depth and {rules.EDGE:g}d from its edges")
        if room < nails:
            problems.append(f"{nails} skew nails don't fit: {a_part.name}'s faces hold {room}; use fewer or thinner "
                            f"nails")
        return {"problems": problems, "warns": warns, "words": words}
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
    a_len = a_part.length.value
    along, across, end_d, edge_d = ((rules.ALONG_PRE, rules.ACROSS_PRE, rules.END_PRE, rules.EDGE_PRE) if predrill
                                    else (rules.along(d), rules.ACROSS, rules.END, rules.EDGE))

    def edge(p, q) -> float:  # from a's end (an edge at z 0 or its length), and from the rest
        at_end = all(abs(c[0]) < PLANE or abs(c[0] - a_len) < PLANE for c in (p, q)) and abs(p[0] - q[0]) < PLANE
        return (end_d if at_end else edge_d) * d

    poly = got["poly"]
    room = fits(inset(poly, edge), along * d, across * d)
    zs, vs = [p[0] for p in poly], [p[1] for p in poly]
    words.append(f"the contact {max(zs) - min(zs):.0f} x {max(vs) - min(vs):.0f}mm holds {room} at {along:g}d along "
                 f"the grain, {across:g}d across, {edge_d:g}d from its edges and {end_d:g}d from {a_part.name}'s end"
                 f"{' (pre-drilled)' if predrill else ''}, read as unloaded (a loaded end wants "
                 f"{rules.END_LOADED_PRE if predrill else rules.END_LOADED:g}d)")
    if room < nails:
        problems.append(f"{nails} nails don't fit the contact: it holds {room} at Eurocode 5's spacings"
                        f"{' for pre-drilled nails' if predrill else ''}; use fewer or thinner nails, a wider contact"
                        f"{'' if predrill else ', or pre-drill (predrill=True)'}")
    if end_grain:
        words.append("into end grain: a smooth nail there carries no withdrawal load, and Eurocode 5 counts no "
                     "lateral load on it either (secondary members at a third)")
    return {"problems": problems, "warns": warns, "words": words}


def sheet_nail_facts(a_built, b_built, a_part, b_part, nails: int, size: str) -> dict:
    """A sheet nailed through its face into a member, as built (`nail_facts` for a `Board`): the member lies flat on
    the sheet's face along a side of it (not its end); each nail reaches 8d into it (and not out of its far side,
    `framing-nail-through`); the row along the contact holds `nails` within the sheathing spacings
    (`board_rules.nail_row`: at most 150mm apart where the sheet's edge lands on the member, 300mm elsewhere, at
    least 0.85 x 10d, each 3d from the sheet's edges and 5d and 10d from the member's sides and ends)."""
    from aicad.board_rules import EC5_SHEATHING, PANEL_EDGE, clip_to, nail_row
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

def _moved(shape, trsf):
    return shape if trsf is None else BRepBuilderAPI_Transform(shape, trsf, True).Shape()


def notch_depth(a_built, b_built, a_part) -> tuple[float, bool] | None:
    """`(depth, through)`: how deep `b`'s section cuts into `a` across its depth (its own x), and whether it runs
    through the whole depth; None when they don't overlap."""
    if a_built.own is None:
        return None
    b_shape = b_built.own.shape if b_built.own is not None else b_built.local_body.shape
    world = _moved(b_shape, b_built.placement)
    local = _moved(world, a_built.placement.Inverted() if a_built.placement is not None else None)
    common = BRepAlgoAPI_Common(a_built.own.shape, local).Shape()
    if volume(common) < CUT:
        return None
    box = Bnd_Box()
    BRepBndLib.Add_s(common, box)
    x0, x1 = box.CornerMin().X(), box.CornerMax().X()
    w = a_part.width.value
    through = x0 <= -w / 2 + 0.01 and x1 >= w / 2 - 0.01
    depth = x1 + w / 2 if x0 <= -w / 2 + 0.01 else w / 2 - x0
    return min(depth, x1 - x0), through


def run_cut(node, decl, call) -> CheckResult:
    from aicad.kernel.measure import _child, _result

    a, b = _child(node, decl.a, decl), _child(node, decl.b, decl)
    problems, warns, words = [], [], []
    gap = _distance(a.body.shape, b.body.shape)
    if gap > TOUCH:
        problems.append(f"{decl.a.name} is {gap:.3g}mm from {decl.b.name} after the cut: it no longer bears on it")
    pieces = len(solids_of(a.body.shape))
    if pieces > 1:
        problems.append(f"{decl.a.name} is cut into {pieces} pieces: it runs on past {decl.b.name}")
    removed = volume(a.own.shape) - volume(a.local_body.shape) if a.own is not None else 0.0
    if removed < CUT:
        problems.append(f"the {decl.kind} cuts nothing from {decl.a.name}")
    if decl.kind == "notch":
        got = notch_depth(a, b, decl.a)
        if got is not None:
            depth, through = got
            w = decl.a.width.value
            if through:
                words.append(f"cut through its {w:g}mm depth (an end cut)")
            else:
                words.append(f"notched {depth:.1f}mm into its {w:g}mm depth ({depth / w:.0%})")
                if depth > rules.NOTCH_MAX * w + 1e-6:
                    warns.append(f"over a third of its depth ({rules.NOTCH_MAX * w:.1f}mm, "
                                 f"{rules.BIRDSMOUTH.title}): a deeper section, or a shallower seat")
    else:
        words.append(f"its end cut flush to {decl.b.name}")
    text = "; ".join(words)
    if problems:
        return _result(node, decl, FAIL, f"{decl.label}: {'; '.join(problems)}" + (f" ({text})" if text else ""))
    if warns:
        return _result(node, decl, PASS, f"{decl.label}: {text}; {'; '.join(warns)}, or allow('framing-notch', "
                       f"reason=...)", warns="framing-notch")
    return _result(node, decl, PASS, f"{decl.label}: {text}")


# --- a span ----------------------------------------------------------------------------------------------------

def bearings_of(m_built, supports: list, part) -> tuple[list, list]:
    """`(bearings, problems)`: where each support bears along the member (mm from its start: the middle of the
    stretch its vertices project onto, None for one beyond the member's ends) and what is wrong."""
    o, _, _, ez = _axes(m_built)
    length = part.length.value
    out, problems = [], []
    for s in supports:
        ts = [_dot(tuple(c - q for c, q in zip(p, o)), ez) for p in vertices(s.body.shape)]
        lo, hi = max(min(ts), 0.0), min(max(ts), length)
        if hi < lo:
            problems.append(f"{s.part.name} lies beyond {part.name}'s ends")
            out.append(None)
            continue
        out.append((lo + hi) / 2)
    return out, problems


def _slope(m_built) -> float:
    """The cosine of a member's slope: gravity's share square to it."""
    _, _, _, ez = _axes(m_built)
    return math.sqrt(max(0.0, 1.0 - ez[2] * ez[2]))


def span_facts(m_built, supports: list, part, dead: float, imposed: float, spacing: float, on_plan: bool,
               density: float | None) -> dict:
    """What a span check reads (loads in MPa, `spacing` mm, `density` g/cm3): `problems`, `bearings` (mm along the
    member), `span`, `w_k` and `w_d` (N/mm square to it), `sigma` and `f` (MPa), `sag` and `limit` (mm), `rule`."""
    from aicad.cards.timber import Dimensional, Metric

    o, ex, ey, ez = _axes(m_built)
    found, problems = bearings_of(m_built, supports, part)
    bearings = sorted(b for b in found if b is not None)
    if len(bearings) < 2:
        return {"problems": problems + ["a span needs two supports along the member"]}
    span = max(q - p for p, q in zip(bearings, bearings[1:]))
    g = (0.0, 0.0, -1.0)
    along = _dot(g, ez)
    perp = tuple(c - along * e for c, e in zip(g, ez))
    cos = math.sqrt(_dot(perp, perp))
    deep = abs(_dot(perp, ex)) >= abs(_dot(perp, ey))
    h, b = (part.width.value, part.thickness.value) if deep else (part.thickness.value, part.width.value)
    own = (h * b * density / 1000 * 9.81e-3) if density else 0.0  # N/mm: g/mm x 9.81e-3 N/g
    w_g = dead * spacing * cos + own * cos
    w_q = imposed * spacing * (cos * cos if on_plan else cos)
    spec = part.spec
    if isinstance(spec, Metric):
        w_d, f, rule = 1.35 * w_g + 1.5 * w_q, spec.fm_d.value, (f"EN 1995-1-1: 1.35G + 1.5Q against {spec.grade}'s "
                                                                f"fm,d {spec.fm_d.value:.2f}MPa")
    elif isinstance(spec, Dimensional) and spec.fb is not None:
        w_d, f, rule = w_g + w_q, spec.fb.value, f"NDS: G + Q against {spec.grade}'s Fb {spec.fb.value:.2f}MPa"
    else:
        return {"problems": problems + [f"{part.name}'s stock {spec} has no bending design value"]}
    w_k = w_g + w_q
    sigma = (w_d * span * span / 8) / (b * h * h / 6)
    e = spec.e.value
    sag = 5 * w_k * span ** 4 / (384 * e * b * h ** 3 / 12)
    limit = span / rules.SAG
    if sigma > f + 1e-9:
        problems.append(f"its bending stress {sigma:.2f}MPa is over {f:.2f}MPa: a deeper section, closer spacing or "
                        f"a shorter span")
    if sag > limit + 1e-9:
        problems.append(f"it sags {sag:.1f}mm, over span/{rules.SAG:g} ({limit:.1f}mm): a deeper section or a "
                        f"shorter span")
    return {"problems": problems, "bearings": bearings, "span": span, "w_k": w_k, "w_d": w_d, "sigma": sigma,
            "f": f, "sag": sag, "limit": limit, "rule": rule, "h": h, "b": b}


def run_span(node, decl, call) -> CheckResult:
    from aicad.kernel.measure import _child, _result
    from aicad.process import MATERIALS

    m = _child(node, decl.member, decl)
    sups = [_child(node, s, decl) for s in decl.supports]
    name = getattr(decl.member, "material", None)  # framing.member sets its strength class
    density = MATERIALS.get(name) if isinstance(name, str) else None
    f = span_facts(m, sups, decl.member, decl.dead.value, decl.imposed.value, decl.spacing.value, decl.on_plan,
                   density)
    if "span" not in f:
        return _result(node, decl, FAIL, f"{decl.label}: {'; '.join(f['problems'])}")
    text = (f"span {f['span']:.0f}mm on a {f['h']:g}mm deep section; {f['w_d']:.3g}N/mm design load square to it: "
            f"bending {f['sigma']:.2f}MPa of {f['f']:.2f} ({f['sigma'] / f['f']:.0%}, {f['rule']}); sag "
            f"{f['sag']:.1f}mm of span/{rules.SAG:g} {f['limit']:.1f}mm under {f['w_k']:.3g}N/mm")
    shown, expected = f"{f['sigma']:.2f}MPa", f"<= {f['f']:.2f}MPa"
    if f["problems"]:
        return _result(node, decl, FAIL, f"{decl.label}: {'; '.join(f['problems'])} ({text})", shown, expected)
    return _result(node, decl, PASS, f"{decl.label}: {text}", shown, expected)


# --- a framing anchor ------------------------------------------------------------------------------------------

def _overlap(a, b) -> float:
    return volume(BRepAlgoAPI_Common(a, b).Shape())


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
    """The anchors (`framing_rules.Anchor`) of every `framing.tie` between parts `a` and `b`, either way round, made by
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
                 spacing: float, path: list, density: float | None) -> dict:
    """What an uplift check reads (`wind`, `dead` MPa, `spacing` mm, `density` g/cm3): `problems`, `links` (each a
    `(from, to, load N, resists N, anchors words)`), `wind_n` and `dead_n` (N on the tied supports), `worst` (the
    largest load over resistance)."""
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
            problems.append(f"nothing ties {upper.name} down to {lower.name}: add a framing.tie")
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
                     decl.spacing.value, list(decl.path), density)
    if "links" not in f:
        return _result(node, decl, FAIL, f"{decl.label}: {'; '.join(f['problems'])}")
    text = (f"wind {decl.wind.value * 1000:g}kPa over {decl.spacing.value:g}mm x {f['length']:.0f}mm lifts "
            f"{f['wind_n'] / 1000:.2f}kN, {f['dead_n'] / 1000:.2f}kN of dead load and its own weight holding it "
            f"({rules.WIND_UPLIFT.title}); " + "; ".join(
                f"{src} to {dst}: {words} resist {resists / 1000:.2f}kN of {load / 1000:.2f}kN "
                f"({load / resists:.0%})" for src, dst, load, resists, words in f["links"]))
    shown, expected = f"{f['worst']:.0%}", "<= 100%"
    if f["problems"]:
        return _result(node, decl, FAIL, f"{decl.label}: {'; '.join(f['problems'])} ({text})", shown, expected)
    return _result(node, decl, PASS, f"{decl.label}: {text}", shown, expected)
