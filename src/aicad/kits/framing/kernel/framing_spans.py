"""A timber frame's spans: bearings, continuous-beam reactions, bending, shear and sag of each joist or rafter
(EN 1995-1-1), notches and end cuts. Split out of `framing_measured`, which re-exports these names."""
import math

from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib
from OCP.BRep import BRep_Tool

from aicad.kernel.nondestructive import nd_common, shared_volume
from aicad.kits.framing import framing_rules as rules
from aicad.checks import FAIL, PASS, CheckResult
from aicad.kernel.faces import solids_of, vertices_of
from aicad.kernel.faces import volume
from aicad.kernel.common import distance as _distance
from aicad.core.vec import dot as _dot
from aicad.cards.timber import Dimensional, GAMMA_G, GAMMA_M, GAMMA_Q, KMOD, Metric
from aicad.kernel.measure import named_child, check_result
from aicad.kits.framing import joints_of
from aicad.materials import density as density_of


TOUCH = 0.02  # mm: two members this near touch


CUT = 1e-3  # mm3: a cut that removes less cut nothing


def vertices(shape) -> list:
    """The points of `shape`'s vertices."""
    return [(p.X(), p.Y(), p.Z()) for p in (BRep_Tool.Pnt_s(v) for v in vertices_of(shape))]


def _axes(built) -> tuple:
    """`(origin, x, y, z)` of a built part's own axes, in the world."""
    o = built.to_world((0.0, 0.0, 0.0))
    return (o, *(tuple(c - p for c, p in zip(built.to_world(e), o)) for e in ((1.0, 0, 0), (0, 1.0, 0), (0, 0, 1.0))))


def _moved(shape, trsf):
    return shape if trsf is None else BRepBuilderAPI_Transform(shape, trsf, True).Shape()


def notch_box(a_built, b_built) -> tuple | None:
    """`(x0, x1, z0, z1)`: the extent, in `a`'s own axes, of what `b`'s body takes out of `a` as `a` stood before
    its cuts (`own`); None when they don't overlap."""
    if a_built.own is None:
        return None
    b_shape = b_built.own.shape if b_built.own is not None else b_built.local_body.shape
    world = _moved(b_shape, b_built.placement)
    local = _moved(world, a_built.placement.Inverted() if a_built.placement is not None else None)
    common = nd_common(a_built.own.shape, local).Shape()
    if volume(common) < CUT:
        return None
    box = Bnd_Box()
    BRepBndLib.Add_s(common, box)
    return box.CornerMin().X(), box.CornerMax().X(), box.CornerMin().Z(), box.CornerMax().Z()


def end_cut_removes(node, a_built, decl) -> float:
    """The volume (mm3) a `framing.end_cut`'s tool takes off its member as it stood before its cuts (`own`)."""
    if a_built.own is None:
        return 0.0
    tool = named_child(node, getattr(node.part, f"{decl.call}_tool"), decl)
    shape = tool.own.shape if tool.own is not None else tool.local_body.shape
    world = _moved(shape, tool.placement)
    local = _moved(world, a_built.placement.Inverted() if a_built.placement is not None else None)
    return shared_volume(a_built.own.shape, local)


def notch_depth(a_built, b_built, a_part) -> tuple[float, bool] | None:
    """`(depth, through)`: how deep `b`'s section cuts into `a` across its depth (its own x), and whether it runs
    through the whole depth; None when they don't overlap."""
    got = notch_box(a_built, b_built)
    if got is None:
        return None
    x0, x1 = got[0], got[1]
    w = a_part.width.value
    through = x0 <= -w / 2 + 0.01 and x1 >= w / 2 - 0.01
    depth = x1 + w / 2 if x0 <= -w / 2 + 0.01 else w / 2 - x0
    return min(depth, x1 - x0), through


def run_cut(node, decl, call) -> CheckResult:

    a, b = named_child(node, decl.a, decl), named_child(node, decl.b, decl)
    problems, warns, words = [], [], []
    gap = _distance(a.body.shape, b.body.shape) if decl.kind != "end_cut" else 0.0
    if gap > TOUCH:
        problems.append(f"{decl.a.name} is {gap:.3g}mm from {decl.b.name} after the cut: it no longer bears on it")
    pieces = len(solids_of(a.body.shape))
    if pieces > 1:
        problems.append(f"{decl.a.name} is cut into {pieces} pieces: " + (
            "the cut's plane crosses it away from its end" if decl.kind == "end_cut" else
            f"it runs on past {decl.b.name}"))
    if decl.kind == "end_cut":
        removed = end_cut_removes(node, a, decl)
    else:
        removed = volume(a.own.shape) - volume(a.local_body.shape) if a.own is not None else 0.0
    if removed < CUT:
        problems.append(f"the {decl.kind.replace('_', ' ')} cuts nothing from {decl.a.name}")
    if decl.kind == "end_cut":
        _, _, _, ez = _axes(a)
        _, _, _, m = _axes(named_child(node, getattr(node.part, f"{decl.call}_tool"), decl))
        words.append(f"its end {decl.end} cut {decl.cut}, {math.degrees(math.acos(min(1.0, abs(_dot(m, ez))))):.0f}deg "
                     f"off square, {removed / 1000:.1f}cm3 off")
    elif decl.kind == "notch":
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
        return check_result(node, decl, FAIL, f"{decl.label}: {'; '.join(problems)}" + (f" ({text})" if text else ""))
    if warns:
        return check_result(node, decl, PASS, f"{decl.label}: {text}; {'; '.join(warns)}, or allow('framing-notch', "
                       f"reason=...)", warns="framing-notch")
    return check_result(node, decl, PASS, f"{decl.label}: {text}")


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


def merged(bearings: list) -> list:
    """`bearings` (mm along a member) sorted, those within 1um of another as one."""
    out: list = []
    for b in sorted(bearings):
        if not out or b - out[-1] > 1e-3:
            out.append(b)
    return out


def pieces(bs: list, length: float) -> list:
    """A beam on bearings `bs` (sorted, at least two) read as one simply supported piece per bay, hinged over each
    interior bearing, each end bay holding its overhang to the member's end: `[(lo, hi, left bearing, right
    bearing)]`. Statically determinate, and the safe side for a bay's sagging and an end bay's shear (a pattern of
    the imposed load on one bay alone comes near it); a continuous member's reactions are `continuous`'s, its
    interior reactions about a quarter more than these."""
    out, n = [], len(bs)
    for i in range(n - 1):
        lo = min(0.0, bs[0]) if i == 0 else bs[i]
        hi = max(length, bs[-1]) if i == n - 2 else bs[i + 1]
        out.append((lo, hi, bs[i], bs[i + 1]))
    return out


def _loads_on(piece: tuple, points: list, last: bool) -> list:
    lo, hi = piece[0], piece[1]
    return [(p, t) for p, t in points if lo - 1e-9 <= t < hi - 1e-9 or (last and abs(t - hi) <= 1e-9)]


def _piece_reactions(piece: tuple, w: float, pts: list) -> tuple:
    lo, hi, bl, br = piece
    total = w * (hi - lo) + sum(p for p, _ in pts)
    moment = w * ((hi - bl) ** 2 - (lo - bl) ** 2) / 2 + sum(p * (t - bl) for p, t in pts)
    right = moment / (br - bl)
    return total - right, right


def _udl_term(w: float, c: float, d: float, span: float) -> float:
    """The three-moment equation's load term of `w` (N/mm) from `c` to `d` (mm from the bay's far end from the
    support solved for): the integral of w a (L^2 - a^2) / L."""
    return w / span * (span * span * (d * d - c * c) / 2 - (d ** 4 - c ** 4) / 4)


def _bay_loads(segs: list, points: list, lo: float, hi: float, last: bool) -> tuple:
    """`(segs, points)` of a bay from `lo` to `hi` (mm along the member), in its own coordinate from `lo`: each
    `(w, c, d)` part of `segs` inside it, and each point load in it (one at `hi` only in the `last` bay)."""
    s = [(w, max(a, lo) - lo, min(b, hi) - lo) for w, a, b in segs if min(b, hi) > max(a, lo) + 1e-12]
    p = [(q, t - lo) for q, t in points if lo - 1e-9 <= t < hi - 1e-9 or (last and abs(t - hi) <= 1e-9)]
    return s, p


def overhang_loads(bs: list, segs: list, points: list) -> tuple:
    """`((segs, points), (segs, points))`: the loads on the overhangs before the first bearing and past the last, each
    as distances from its bearing outward (`(w, c, d)`, `(P, a)`); a point load at a bearing is the bay's."""
    b0, bn = bs[0], bs[-1]
    left = ([(w, b0 - min(b, b0), b0 - a) for w, a, b in segs if a < b0 - 1e-12],
            [(p, b0 - t) for p, t in points if t < b0 - 1e-9])
    right = ([(w, max(a, bn) - bn, b - bn) for w, a, b in segs if b > bn + 1e-12],
             [(p, t - bn) for p, t in points if t > bn + 1e-9])
    return left, right


def continuous(bs: list, length: float, segs: list, points: list) -> dict:
    """A member `length` long, continuous over bearings `bs` (sorted, at least two) and overhanging the outer ones,
    under uniform loads `segs` (`[(w N/mm, from mm, to mm)]`) and `points` (`[(P N, t mm)]`), by the three-moment
    (Clapeyron) equation, EI the same along it: `{"M": [the bending moment over each bearing, Nmm, sagging +],
    "R": {bearing: reaction N}, "bays": [(lo, hi, V just right of lo N, its segs, its points)]}`. The reactions sum to
    the loads and are linear in them."""
    n = len(bs)
    left, right = overhang_loads(bs, segs, points)
    # the overhangs' hogging over the outer bearings: their loads' moments about them (distances from the bearing)
    m0 = -(sum(w * (d * d - c * c) / 2 for w, c, d in left[0]) + sum(p * a for p, a in left[1]))
    mn = -(sum(w * (d * d - c * c) / 2 for w, c, d in right[0]) + sum(p * a for p, a in right[1]))
    bays = []
    for k in range(n - 1):
        s, p = _bay_loads(segs, points, bs[k], bs[k + 1], k == n - 2)
        bays.append((bs[k + 1] - bs[k], s, p))
    m = [0.0] * n
    m[0], m[-1] = m0, mn
    inner = n - 2
    if inner > 0:  # the tridiagonal system for the interior bearings' moments
        a = [[0.0] * inner for _ in range(inner)]
        rhs = [0.0] * inner
        for i in range(1, n - 1):
            (l1, s1, p1), (l2, s2, p2) = bays[i - 1], bays[i]
            r = sum(_udl_term(w, c, d, l1) for w, c, d in s1) + sum(q * t * (l1 * l1 - t * t) / l1 for q, t in p1)
            r += sum(_udl_term(w, l2 - d, l2 - c, l2) for w, c, d in s2) + sum(
                q * (l2 - t) * (l2 * l2 - (l2 - t) ** 2) / l2 for q, t in p2)
            row = i - 1
            a[row][row] = 2 * (l1 + l2)
            rhs[row] = -r
            if row > 0:
                a[row][row - 1] = l1
            else:
                rhs[row] -= l1 * m0
            if row < inner - 1:
                a[row][row + 1] = l2
            else:
                rhs[row] -= l2 * mn
        for i in range(1, inner):  # Thomas: forward sweep, then back substitution
            f = a[i][i - 1] / a[i - 1][i - 1]
            a[i][i] -= f * a[i - 1][i]
            rhs[i] -= f * rhs[i - 1]
        x = [0.0] * inner
        for i in range(inner - 1, -1, -1):
            x[i] = (rhs[i] - (a[i][i + 1] * x[i + 1] if i < inner - 1 else 0.0)) / a[i][i]
        m[1:-1] = x
    reactions = {b: 0.0 for b in bs}
    reactions[bs[0]] += sum(w * (d - c) for w, c, d in left[0]) + sum(p for p, _ in left[1])
    reactions[bs[-1]] += sum(w * (d - c) for w, c, d in right[0]) + sum(p for p, _ in right[1])
    out_bays = []
    for k, (span, s, p) in enumerate(bays):
        total = sum(w * (d - c) for w, c, d in s) + sum(q for q, _ in p)
        about = sum(w * (d * d - c * c) / 2 for w, c, d in s) + sum(q * t for q, t in p)
        r0 = about / span
        v_left = total - r0 + (m[k + 1] - m[k]) / span
        reactions[bs[k]] += v_left
        reactions[bs[k + 1]] += total - v_left
        out_bays.append((bs[k], bs[k + 1], v_left, s, p))
    return {"M": m, "R": reactions, "bays": out_bays, "overhangs": (left, right)}


def reactions(bs: list, length: float, w: float, points: list) -> dict:
    """`{bearing: reaction}` (N) of a beam `length` long, continuous over bearings `bs` (`continuous`), under a uniform
    `w` (N/mm) over its length and `points` (`[(P N, t mm)]`): the reactions sum to the loads."""
    return continuous(bs, length, [(w, 0.0, length)], points)["R"]


def pattern_reactions(bs: list, length: float, w: float, points: list) -> dict:
    """`{bearing: reaction}` (N) of an imposed load patterned (EN 1990 A1: a variable load where it is unfavourable):
    for each bearing, the sum of the positive reactions of each bay's and each overhang's share of `w`, and each point
    load, on its own (`continuous`). A two-bearing member's are its reactions."""
    if len(bs) < 3:
        return reactions(bs, length, w, points)
    cuts = [min(0.0, bs[0]), *bs, max(length, bs[-1])]
    parts = [([(w, a, b)], []) for a, b in zip(cuts, cuts[1:]) if b > a + 1e-9 and w]
    parts += [([], [pt]) for pt in points]
    out = {b: 0.0 for b in bs}
    for segs, pts in parts:
        for b, r in continuous(bs, length, segs, pts)["R"].items():
            out[b] += max(r, 0.0)
    return out


def bending(bs: list, length: float, w: float, points: list) -> tuple:
    """`(M Nmm, where)`: the largest bending moment: each bay simply supported under its own loads (its sagging
    moment, as the member's middle of a bay would see with no help from its neighbours: on the safe side), or an
    overhang's hogging moment at its bearing; `where` is the bay's span (mm) or `"overhang"`."""
    best = (0.0, bs[1] - bs[0])
    for bl, br in zip(bs, bs[1:]):
        span = br - bl
        pts = [(p, t - bl) for p, t in points if bl < t < br]
        for x in [span * i / 200 for i in range(201)] + [a for _, a in pts]:
            m = w * x * (span - x) / 2 + sum(p * (x * (span - a) / span if x <= a else a * (span - x) / span)
                                             for p, a in pts)
            if m > best[0] + 1e-9:
                best = (m, span)
    for over, pts in ((bs[0], [(p, bs[0] - t) for p, t in points if t < bs[0]]),
                      (length - bs[-1], [(p, t - bs[-1]) for p, t in points if t > bs[-1]])):
        m = w * max(over, 0.0) ** 2 / 2 + sum(p * a for p, a in pts)
        if m > best[0] + 1e-9:
            best = (m, "overhang")
    if len(bs) > 2:  # a continuous member's hogging over its interior bearings, every bay loaded
        for m in continuous(bs, length, [(w, 0.0, length)], points)["M"][1:-1]:
            if -m > best[0] + 1e-9:
                best = (-m, "support")
    return best


def shear(bs: list, length: float, w: float, points: list) -> float:
    """The largest shear force (N) along the beam: the larger of each bay read on its own (`pieces`'s statics, an end
    bay loaded alone) and the continuous member's (`continuous`, every bay loaded: more beside an interior
    bearing)."""
    top = 0.0
    if len(bs) > 2:
        got = continuous(bs, length, [(w, 0.0, length)], points)
        for lo, hi, v, s, p in got["bays"]:
            load = sum(q * (d - c) for q, c, d in s) + sum(q for q, _ in p)
            top = max(top, abs(v), abs(v - load))
        for segs, pts in got["overhangs"]:
            top = max(top, sum(q * (d - c) for q, c, d in segs) + sum(q for q, _ in pts))
    ps = pieces(bs, length)
    for k, pc in enumerate(ps):
        lo, hi, bl, br = pc
        pts = _loads_on(pc, points, k == len(ps) - 1)
        left, right = _piece_reactions(pc, w, pts)
        for x in {lo, hi, bl, br, *(t for _, t in pts)}:
            for e in (-1e-6, 1e-6):
                xe = min(max(x + e, lo), hi)
                v = (left if xe > bl else 0.0) + (right if xe > br else 0.0) - w * (xe - lo) - sum(
                    p for p, t in pts if t < xe)
                top = max(top, abs(v))
    return top


def sags(bs: list, w: float, points: list, ei: float) -> list:
    """`[(sag mm, span mm)]` of each bay simply supported under its own loads, by superposition: the uniform load's
    w x (L^3 - 2L x^2 + x^3) / 24EI and each point load's P b x (L^2 - b^2 - x^2) / 6LEI, read at 101 places."""
    out = []
    for bl, br in zip(bs, bs[1:]):
        span = br - bl
        pts = [(p, t - bl) for p, t in points if bl < t < br]

        def at(x):
            d = w * x * (span ** 3 - 2 * span * x * x + x ** 3) / (24 * ei)
            for p, a in pts:
                b = span - a
                d += (p * b * x * (span ** 2 - b * b - x * x) if x <= a else
                      p * a * (span - x) * (span ** 2 - a * a - (span - x) ** 2)) / (6 * span * ei)
            return d

        out.append((max(at(span * i / 100) for i in range(101)), span))
    return out


def tips(bs: list, length: float, w: float, points: list, ei: float) -> list:
    """`[(tip mm, 2 x overhang mm)]` of each overhang past an outer bearing: its own bending as a cantilever
    (w a^4 / 8EI and each point load's P c^2 (3a - c) / 6EI) and its bearing's turn as the bay next to it bends
    under the overhang's moment alone, simply supported (M L / 3EI times a: the overhang loaded and its bay not, the
    worst case), so that its limit is the bay's own span/300 rule with a cantilever's span twice its length."""
    out = []
    left, right = overhang_loads(bs, [(w, 0.0, length)], points)
    for (segs, pts), over, bay in ((left, bs[0], bs[1] - bs[0]), (right, length - bs[-1], bs[-1] - bs[-2])):
        if over <= 1e-6:
            continue
        own = sum(q * (d ** 4 - c ** 4) / 8 for q, c, d in segs)  # exact for a full-length load: c = 0, d = a
        own += sum(p * a * a * (3 * over - a) / 6 for p, a in pts)
        m = sum(q * (d * d - c * c) / 2 for q, c, d in segs) + sum(p * a for p, a in pts)
        out.append(((own + m * bay / 3 * over) / ei, 2 * over))
    return out


def thrust(low: float, high: float, length: float, w: float, points: list, cos: float, sin: float) -> float:
    """The horizontal thrust (N) at the bearings of a member sloped at cosine `cos` (sine `sin`), its lower bearing
    `low` and its upper `high` (mm along it), under vertical loads `w` (N/mm along it) and `points`, read as one of a
    pair leaning on each other at the top (a rafter on a ridge board): the moment of the loads about the lower bearing
    over the rise between the bearings."""
    moment = w * cos * ((length - low) ** 2 - low ** 2) / 2 + sum(p * (t - low) * cos for p, t in points)
    return moment / ((high - low) * sin)


def span_facts(m_built, supports: list, part, dead: float, imposed: float, spacing: float, on_plan: bool,
               density: float | None, points: tuple = (), ridge: str = "board") -> dict:
    """What a span check reads (loads in MPa, `spacing` mm, `density` g/cm3, `points` `[(G N, Q N, t mm)]` the
    characteristic point loads, vertical, along the member): `problems`, `bearings` (mm along the member), `span`
    (the bay bending governs in, "overhang" or "support": an interior bearing's hogging), `w_k` and `w_d` (N/mm
    square to it), `sigma` and `f` (MPa), `tau` and `fv` (MPa: shear), `sag` and `limit` (mm), `sag_where` ("span"
    or "overhang": its tip against twice its length/300), `rule`, `reactions` (each support's `(G, Q)` vertical, N,
    or None: the continuous member's, the imposed load patterned), `beam_reactions` (the same as a beam: what its
    seats bear), `thrust` (`(G, Q)` N), `leans` (each support whether it is the top a rafter pair leans on), `found`
    (each support's bearing or None), `cos`, `h`, `b`, `factors` (G's and Q's). A sloped member on two bearings with
    `ridge="board"` is one of a pair leaning on each other at the top: its thrust is the vertical loads' moment about
    the lower bearing over the rise, and the lower bearing takes the whole vertical load (the top only the thrust);
    with `ridge="beam"` (a structural ridge, or one propped under the pair) both bearings take their share as a
    beam's, and there is no thrust."""
    o, ex, ey, ez = _axes(m_built)
    found, problems = bearings_of(m_built, supports, part)
    bs = merged([b for b in found if b is not None])
    if len(bs) < 2:
        return {"problems": problems + ["a span needs two supports along the member"]}
    length = part.length.value
    g = (0.0, 0.0, -1.0)
    along = _dot(g, ez)
    perp = tuple(c - along * e for c, e in zip(g, ez))
    cos = math.sqrt(_dot(perp, perp))
    sin = abs(along)
    deep = abs(_dot(perp, ex)) >= abs(_dot(perp, ey))
    h, b = (part.width.value, part.thickness.value) if deep else (part.thickness.value, part.width.value)
    own = (h * b * density / 1000 * 9.81e-3) if density else 0.0  # N/mm: g/mm x 9.81e-3 N/g
    w_gv = dead * spacing + own  # vertical, per mm along the member
    w_qv = imposed * spacing * (cos if on_plan else 1.0)
    for _, _, t in points:
        if t < -1e-6 or t > length + 1e-6:
            problems.append(f"a point load {t:.0f}mm along {part.name} lies beyond its ends (0 to {length:.0f}mm)")
    spec = part.spec
    if isinstance(spec, Metric):
        fg, fq, f = GAMMA_G, GAMMA_Q, spec.fm_d.value
        fv, kcr = KMOD * rules.fv_k(spec.grade) / GAMMA_M, rules.K_CR
        rule = f"EN 1995-1-1: 1.35G + 1.5Q against {spec.grade}'s fm,d {f:.2f}MPa"
    elif isinstance(spec, Dimensional) and spec.fb is not None:
        fg, fq, f, fv, kcr = 1.0, 1.0, spec.fb.value, rules.FV_NDS_SPF, 1.0
        rule = f"NDS: G + Q against {spec.grade}'s Fb {f:.2f}MPa"
    else:
        return {"problems": problems + [f"{part.name}'s stock {spec} has no bending design value"]}
    w_g, w_q = w_gv * cos, w_qv * cos
    w_k, w_d = w_g + w_q, fg * w_g + fq * w_q
    p_d = [((fg * pg + fq * pq) * cos, t) for pg, pq, t in points]
    p_k = [((pg + pq) * cos, t) for pg, pq, t in points]
    moment, span = bending(bs, length, w_d, p_d)
    sigma = moment / (b * h * h / 6)
    tau = 1.5 * shear(bs, length, w_d, p_d) / (kcr * b * h)
    e = spec.e.value
    ei = e * b * h ** 3 / 12
    sag, sag_span, sag_where = max([(s, L, "span") for s, L in sags(bs, w_k, p_k, ei)]
                                   + [(s, L, "overhang") for s, L in tips(bs, length, w_k, p_k, ei)],
                                   key=lambda s: s[0] / s[1])
    limit = sag_span / rules.SAG
    if sigma > f + 1e-9:
        problems.append(f"its bending stress {sigma:.2f}MPa is over {f:.2f}MPa: a deeper section, closer spacing or "
                        f"a shorter span")
    if tau > fv + 1e-9:
        problems.append(f"its shear stress {tau:.2f}MPa is over f_v,d {fv:.2f}MPa: a deeper or wider section")
    if sag > limit + 1e-9:
        if sag_where == "overhang":
            problems.append(f"its overhang's tip drops {sag:.1f}mm, over twice its length/{rules.SAG:g} "
                            f"({limit:.1f}mm): a shorter overhang or a deeper section")
        else:
            problems.append(f"it sags {sag:.1f}mm, over span/{rules.SAG:g} ({limit:.1f}mm): a deeper section or a "
                            f"shorter span")
    # the reactions, vertical: the dead load on every bay, the imposed patterned where it is unfavourable
    r_g = reactions(bs, length, w_gv, [(pg, t) for pg, _, t in points])
    r_q = pattern_reactions(bs, length, w_qv, [(pq, t) for _, pq, t in points])
    shared = {}
    for x in found:
        if x is not None:
            k = min(bs, key=lambda y: abs(y - x))
            shared[k] = shared.get(k, 0) + 1

    def each(rg, rq):
        out = []
        for x in found:
            if x is None:
                out.append(None)
                continue
            k = min(bs, key=lambda y: abs(y - x))
            out.append((rg[k] / shared[k], rq[k] / shared[k]))
        return out

    beam_r = each(r_g, r_q)  # square to the member, over cos: what its seats and notches bear
    out_r, push, leans = beam_r, None, None
    if len(bs) == 2 and sin > 0.05:
        z_of = [ez[2] * x for x in bs]
        low, high = (bs[0], bs[1]) if z_of[0] <= z_of[1] else (bs[1], bs[0])
        if ridge == "board":
            # a pair leaning on each other at the top (a ridge board): the top takes only the thrust, the lower
            # bearing the whole vertical load
            push = (thrust(low, high, length, w_gv, [(pg, t) for pg, _, t in points], cos, sin),
                    thrust(low, high, length, w_qv, [(pq, t) for _, pq, t in points], cos, sin))
            total = (w_gv * length + sum(pg for pg, _, _ in points), w_qv * length + sum(pq for _, pq, _ in points))
            lo_k = low
            out_r = []
            for x in found:
                if x is None:
                    out_r.append(None)
                    continue
                k = min(bs, key=lambda y: abs(y - x))
                out_r.append((total[0] / shared[k], total[1] / shared[k]) if k == lo_k else (0.0, 0.0))
            leans = [x is not None and min(bs, key=lambda y: abs(y - x)) == high for x in found]
    return {"problems": problems, "bearings": bs, "span": span, "w_k": w_k, "w_d": w_d, "sigma": sigma, "f": f,
            "tau": tau, "fv": fv, "kcr": kcr, "sag": sag, "limit": limit, "sag_span": sag_span, "sag_where": sag_where,
            "rule": rule, "h": h, "b": b, "deep": deep, "reactions": out_r, "beam_reactions": beam_r, "thrust": push,
            "leans": leans, "ridge": ridge, "found": found, "cos": cos, "factors": (fg, fq), "length": length,
            "metric": isinstance(spec, Metric)}


class Unread(Exception):
    """A load another check's span gives that can't be read (its span fails to read, a reaction at a support
    beyond the member): the check that asked fails, saying so."""


def _point_at(node, at, m_built, part, decl) -> float:
    """Where `at` (mm along the member, or a part bearing on it: the middle of its stretch along the member) is."""
    if isinstance(at, (int, float)):
        return float(at)
    (t,), problems = bearings_of(m_built, [named_child(node, at, decl)], part)
    if t is None:
        raise Unread(f"{at.name} lies beyond {part.name}'s ends: it puts no point load on it")
    return t


def span_of(node, span, decl, depth: int = 0) -> dict:
    """`span_facts` of `span` (a `framing.Span` declaration), read at `node` for `decl`: its point loads resolved."""
    if depth > 12:
        raise Unread("the loads read each other in a loop")
    m = named_child(node, span.member, decl)
    sups = [named_child(node, s, decl) for s in span.supports]
    name = getattr(span.member, "material", None)  # framing.member sets its strength class
    density = density_of(name)
    points = []
    for load, at in span.point:
        pg, pq = load_gq(node, load, decl, depth + 1)
        points.append((pg, pq, _point_at(node, at, m, span.member, decl)))
    f = span_facts(m, sups, span.member, span.dead.value, span.imposed.value, span.spacing.value, span.on_plan,
                   density, tuple(points), getattr(span, "ridge", "board"))
    f["built"], f["sups"], f["points"] = m, sups, points
    return f


def load_gq(node, load, decl, depth: int = 0) -> tuple:
    """`(G, Q)` (N, characteristic) of a `framing.TimberLoad`: its forces, and each span's reaction or thrust it names,
    read now from the model."""
    g = q = 0.0
    for kind, a, b, k in load.terms:
        if kind == "force":
            g, q = g + k * a, q + k * b
            continue
        f = span_of(node, a, decl, depth)
        if "span" not in f:
            raise Unread(f"{a.label} can't be read: {'; '.join(f['problems'])}")
        if kind == "reaction":
            i = next(i for i, s in enumerate(a.supports) if s is b)
            got = f["reactions"][i]
            if got is None:
                raise Unread(f"{b.name} lies beyond {a.member.name}'s ends: it takes no reaction")
            if f["leans"] and f["leans"][i]:
                raise Unread(f"{a.member.name} leans on its pair at {b.name} (a ridge board, the span's ridge="
                             f"\"board\"): {b.name} takes only its thrust, no vertical load; give its span "
                             f"ridge=\"beam\" where {b.name} is a beam that carries the rafters")
        else:
            got = f["thrust"]
            if got is None:
                if f.get("ridge") == "beam" and f["leans"] is None and len(f["bearings"]) == 2:
                    raise Unread(f"{a.member.name}'s span has ridge=\"beam\": its top is carried as a beam's, so it "
                                 f"has no thrust")
                raise Unread(f"{a.member.name} is not a sloped member on two supports: it has no thrust")
        g, q = g + k * got[0], q + k * got[1]
    return g, q


def notches_of(assembly, member) -> list:
    """What each `framing.notch` of `assembly` or a sub-assembly of it notches `member` over."""
    out, stack = [], [assembly]
    while stack:
        level = stack.pop()
        out += [q for _, kind, p, q, _ in joints_of(level) if kind == "notch" and p is member]
        stack += [c for c in level.__dict__.get("_children", {}).values() if c.kind == "assembly"]
    return out


def stretch(m_built, s_built, part) -> tuple:
    """`(lo, hi)`: the stretch of a member's line (mm from its start) a part's vertices project onto."""
    o, _, _, ez = _axes(m_built)
    ts = [_dot(tuple(c - q for c, q in zip(p, o)), ez) for p in vertices(s_built.body.shape)]
    return max(min(ts), 0.0), min(max(ts), part.length.value)


def notch_facts(f: dict, part, sup_part, sup_built, i: int, others: list = ()) -> dict | None:
    """The notches at a support, checked as EN 1995-1-1 6.5.2 does (`framing_rules.EC5_NOTCH`; NDS 3.4.3.2's
    (d/d_n)^2 for US stock): the notch over the support and each of `others` (`[(part, built)]`: the member's other
    notches) that reaches the support's stretch along the member, the deepest leaving h_ef, its corner the farthest
    toward the bay: `{"h_ef", "x", "k_v", "tau", "limit", "words", "problem"}`, or None where none is in the plane
    the member bends in (or each cuts through its depth)."""
    if not f["deep"]:
        return None
    w = part.width.value
    lo, hi = stretch(f["built"], sup_built, part)
    found = []
    for q, q_built in [(sup_part, sup_built), *others]:
        got = notch_box(f["built"], q_built)
        if got is None:
            continue
        x0, x1, z0, z1 = got
        if x0 <= -w / 2 + 0.01 and x1 >= w / 2 - 0.01:
            continue
        if q is not sup_part and (z1 < lo - 1.0 or z0 > hi + 1.0):
            continue
        found.append((min(x1 + w / 2 if x0 <= -w / 2 + 0.01 else w / 2 - x0, x1 - x0), z0, z1, q))
    if not found:
        return None
    depth = max(d for d, _, _, _ in found)
    t_b = f["found"][i]
    h, b = f["h"], f["b"]
    h_ef = h - depth
    later = [x for x in f["bearings"] if x > t_b + 1e-3]
    sooner = [x for x in f["bearings"] if x < t_b - 1e-3]
    x = max([z1 - t_b for _, _, z1, _ in found] * bool(later) + [t_b - z0 for _, z0, _, _ in found] * bool(sooner)
            + [0.0])
    over = " and ".join(q.name for _, _, _, q in found)
    fg, fq = f["factors"]
    rg, rq = f["beam_reactions"][i]
    v = abs(fg * rg + fq * rq) * f["cos"]  # a reaction that holds the member down shears it as one that props it does
    if f["metric"]:
        kv = rules.k_v(h, h_ef, x)
        tau = 1.5 * v / (f["kcr"] * b * h_ef)
        limit = kv * f["fv"]
        words = (f"notched {depth:.1f}mm over {over} (h_ef {h_ef:.1f} of {h:g}mm, its corner {x:.0f}mm from "
                 f"the reaction): {v / 1000:.2f}kN shear {tau:.2f}MPa of k_v {kv:.2f} x f_v,d {f['fv']:.2f}MPa "
                 f"({tau / limit:.0%}, EN 1995-1-1 6.5.2)")
    else:
        kv = None
        tau = 1.5 * v / (b * h_ef) * (h / h_ef) ** 2
        limit = f["fv"]
        words = (f"notched {depth:.1f}mm over {over}: {v / 1000:.2f}kN shear (3V/2bd_n)(d/d_n)^2 "
                 f"{tau:.2f}MPa of Fv {limit:.2f}MPa ({tau / limit:.0%}, NDS 3.4.3.2)")
    problem = (f"the notch over {over} leaves {h_ef:.1f}mm: its shear {tau:.2f}MPa is over "
               f"{limit:.2f}MPa; a shallower notch or a deeper section" if tau > limit + 1e-9 else None)
    return {"h_ef": h_ef, "x": x, "k_v": kv, "tau": tau, "limit": limit, "words": words, "problem": problem}


def run_span(node, decl, call) -> CheckResult:

    try:
        f = span_of(node, decl, decl)
    except Unread as e:
        return check_result(node, decl, FAIL, f"{decl.label}: its point loads can't be read: {e}")
    if "span" not in f:
        return check_result(node, decl, FAIL, f"{decl.label}: {'; '.join(f['problems'])}")
    problems = list(f["problems"])

    where = {"overhang": "its overhang", "support": "over an interior bearing"}.get(
        f["span"], f"span {f['span']:.0f}mm" if not isinstance(f["span"], str) else "")
    bs = f["bearings"]
    text = (f"{where} on a {f['h']:g}mm deep section; {f['w_d']:.3g}N/mm design load square to it"
            + "".join(f" and {(fg_p * f['factors'][0] + fq_p * f['factors'][1]) / 1000:.2f}kN at {t:.0f}mm"
                      + (" (on its overhang)" if t < bs[0] - 1e-6 or t > bs[-1] + 1e-6 else "")
                      for fg_p, fq_p, t in f["points"])
            + f": bending {f['sigma']:.2f}MPa of {f['f']:.2f} ({f['sigma'] / f['f']:.0%}, {f['rule']}); shear "
              f"{f['tau']:.2f}MPa of {f['fv']:.2f} ({f['tau'] / f['fv']:.0%}); "
            + (f"sag {f['sag']:.1f}mm of span/{rules.SAG:g} {f['limit']:.1f}mm" if f["sag_where"] == "span" else
               f"its overhang's tip {f['sag']:.1f}mm of 2 x its length/{rules.SAG:g} {f['limit']:.1f}mm")
            + f" under {f['w_k']:.3g}N/mm")
    notched = notches_of(node.part, decl.member)
    for i, (s, s_built, t_b) in enumerate(zip(decl.supports, f["sups"], f["found"])):
        if t_b is None or not any(q is s for q in notched):
            continue
        others = [(q, named_child(node, q, decl)) for q in notched if not any(q is x for x in decl.supports)]
        got = notch_facts(f, decl.member, s, s_built, i, others)
        if got is None:
            continue
        text += f"; {got['words']}"
        if got["problem"]:
            problems.append(got["problem"])
    shown, expected = f"{f['sigma']:.2f}MPa", f"<= {f['f']:.2f}MPa"
    if problems:
        return check_result(node, decl, FAIL, f"{decl.label}: {'; '.join(problems)} ({text})", shown, expected)
    return check_result(node, decl, PASS, f"{decl.label}: {text}", shown, expected)
