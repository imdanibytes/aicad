"""`belt_ok`'s rules measured (G2b spec §2): each `BeltRule` on the belt solved from its assembly's frames
(`kits.mech.kernel.belts.solve_belt`), its verdict Gates' (an error where a rule protects function, a warning with the reason
where it protects life and quiet running, info for the tension targets), its message naming the rule's source and
the fix, its inputs the record. A closed loop's length and a tensioner's travel re-solve the belt at the tensioner's
two range ends (`tensioner_moves`).

All lengths mm."""
import math

from aicad.checks import FAIL, PASS, Input
from aicad.core.units import Quantity, deg, g, m, mm
from aicad.kits.mech.belt import span_tension
from aicad.kits.mech.kernel.belts import solve_belt
from aicad.kernel.evaluate import Built, placed_direction
from aicad.kernel.units import frame_of, rel
from aicad.kits.mech import drive_data as dd
from aicad.kits.mech.swing import Swing

CLAMP_LINE = dd.CLAMP_LINE.value  # mm: a clamp's line's stray from its span's over its engagement (assumed)


def tensioner_moves(node: Built, belt, position: float) -> dict:
    """The world transforms that put `belt`'s tensioner at `position` (mm along its slide, or deg of its swing: an
    eccentric's roller turned about its hub's bolt), by unit name."""
    from aicad.kernel.measure import _motion_trsf
    t = belt.tensioner
    move = _motion_trsf(node, t.rotate(position) if isinstance(t, Swing) else t.shift(position))
    return {rel(node, p): move for p in t.moving}


SWING_SAMPLES = 12  # a swing tensioner's path is solved at this many intervals of its range (both ends)


def _positions(t) -> tuple:
    """Where a tensioner's path is solved: a slide's two range ends (its path's length convex in its travel), a swing's
    range at `SWING_SAMPLES` intervals (an eccentric's path need not be monotonic in its turn: past the line of action
    it gives back what it took up)."""
    if not isinstance(t, Swing):
        return (t.lo, t.hi)
    return tuple(t.lo + (t.hi - t.lo) * k / SWING_SAMPLES for k in range(SWING_SAMPLES + 1))


def _unit(t) -> str:
    return t.tie_unit


ON = "<the belt>"  # a warning's allow hint's target where the declaring part is not known


def _on(belt, owner) -> str:
    """How the part `owner` declaring a belt rule names `belt` in `allow(on=)`: `self.` and its path below `owner`
    (`self.x.belt` for a belt of its child `x`), else `ON`."""
    if owner is None or not belt.path.startswith(owner.path + "."):
        return ON
    return "self." + belt.path[len(owner.path) + 1:]


def _plain(q: Quantity) -> Quantity:
    """A `Sourced` datasheet value as a plain Quantity: a record's value, stored as the verdict cache stores one."""
    return Quantity(q.value, q.dim)


def _input(name: str, q) -> Input:
    """A `Sourced` value's record: "datasheet" from a maker or a standard, else "typical"; its source's title."""
    return Input(name, _plain(q), "datasheet" if q.source.kind in ("maker", "standard") else "typical",
                 q.source.title)


def _loaded(belt) -> list[int]:
    return [i for i, w in enumerate(belt.wraps) if w.spec.loaded]


NO_PULLEY = (PASS, "no loaded pulley among the wraps: toothed idlers are exempt (Gates LP&P pp. 68, 104)", None, None)


def _teeth(solved, belt, on: str = ON) -> tuple:
    if not _loaded(belt):
        return NO_PULLEY
    worst, lines = None, []
    for i in _loaded(belt):
        n, arc = solved.teeth(i), solved.arc_deg(i)
        lines.append(f"{belt.wraps[i].spec.label} {n} over {arc:.4g}deg")
        if worst is None or n < worst[0]:
            worst = (n, i, arc)
    n, i, arc = worst
    label, teeth = belt.wraps[i].spec.label, belt.wraps[i].spec.teeth
    need = 6 * 360 / teeth
    src = "Gates LP&P pp. 68, 104"
    if n <= 2:
        return FAIL, (f"{label} has {n} teeth in mesh over its {arc:.4g}deg of wrap: Gates says 'Suggest Redesign' "
                      f"at 2 or fewer ({src}): wrap it {need:.4g}deg or more (an idler pressing the belt round it), "
                      f"or a larger pulley"), None, n
    if n < dd.MESH_TEETH:
        return PASS, (f"{label} has {n} teeth in mesh over its {arc:.4g}deg of wrap: Gates derates it x"
                      f"{dd.teeth_factor(n):g} under 6 ({src}); six need {need:.4g}deg on a {teeth}T: wrap it further, "
                      f"or allow('belt-mesh', on={on}, reason=...)"), "belt-mesh", n
    return PASS, f"{'; '.join(lines)}: at least 6 on each loaded pulley ({src})", None, n


def _wrap(solved, belt, on: str = ON) -> tuple:
    if not _loaded(belt):
        return NO_PULLEY
    low = [(solved.arc_deg(i), belt.wraps[i].spec.label) for i in _loaded(belt)]
    arc, label = min(low)
    if arc < dd.MIN_WRAP.value:
        return PASS, (f"{label} is wrapped {arc:.4g}deg, under Gates' 60deg on a loaded sprocket (p. 68: belt "
                      f"ratcheting): wrap it further, or "
                      f"allow('belt-mesh', on={on}, reason=...)"), "belt-mesh", arc * deg
    return PASS, f"{label} wrapped {arc:.4g}deg: at least 60deg (Gates LP&P p. 68)", None, arc * deg


def _smallest(solved, belt) -> tuple:
    toothed = [(w.spec.teeth, w.spec.label) for w in belt.wraps if w.spec.teeth]
    n, label = min(toothed)
    spec = belt.spec
    if spec.profile != "GT2":  # the profile's own floor (`BeltSpec.min_grooves`)
        src = spec.min_grooves_source.title if spec.min_grooves_source else spec.profile
        if n < spec.min_grooves:
            return FAIL, (f"{label} has {n} teeth, under the {spec.profile} profile's {spec.min_grooves}-groove "
                          f"minimum ({src}): a larger sprocket"), None, n
        return PASS, (f"the smallest toothed wrap, {label}, has {n} teeth: at least {spec.min_grooves} ({src})"), \
            None, n
    if n < dd.MIN_GROOVES:
        return FAIL, (f"{label} has {n} teeth, under Gates' 12-groove minimum (Table 9): a 16T or 20T pulley or "
                      f"idler"), None, n
    if n < dd.MIN_GROOVES_PREFERRED:
        return PASS, (f"the smallest toothed wrap, {label}, has {n} teeth: at least 12 (Gates Table 9); 16 to 20 are "
                      f"preferred in printers (typical)"), None, n
    return PASS, f"the smallest toothed wrap, {label}, has {n} teeth: at least 12 (Gates Table 9)", None, n


def _idlers(solved, belt, on: str = ON) -> tuple:
    smooth = [(i, w) for i, w in enumerate(belt.wraps) if not w.spec.teeth]
    if not smooth:
        return PASS, "no smooth idler", None, None
    back, inside = belt.spec.idler_ods
    if belt.spec.profile != "GT2":
        for i, w in smooth:
            od, side = w.spec.od, solved.side(i)
            least = inside if side == "teeth" else back
            if od < least.value - 1e-9:
                return PASS, (f"{w.spec.label} runs on the belt's {side}, under {least.value:g}mm for a smooth "
                              f"{belt.spec.profile} idler there ({least.source.title}: noise and belt wear): a "
                              f"larger roller, or "
                              f"allow('belt-idler', on={on}, reason=...)"), "belt-idler", od * mm
        names = ", ".join(f"{w.spec.label} on its {solved.side(i)}" for i, w in smooth)
        return PASS, (f"{names}: each at least the {belt.spec.profile} profile's smooth idler size ({back.value:g}mm "
                      f"on the back, {inside.value:g}mm on the teeth: {back.source.title})"), None, None
    for i, w in smooth:
        od, side = w.spec.od, solved.side(i)
        least = inside if side == "teeth" else back
        if od < least.value - 1e-9:
            if side == "teeth":
                return PASS, (f"{w.spec.label} runs on the belt's teeth, under Gates' {least} for a smooth idler there "
                              f"(Table 9: 'noise and belt wear may occur'): a toothed idler (20T: Idler(20)), a "
                              f"Ø25.4 smooth one, or "
                              f"allow('belt-idler', on={on}, reason=...)"), "belt-idler", od * mm
            return PASS, (f"{w.spec.label} runs on the belt's back, under Gates' {least} for a flat backside idler "
                          f"(Table 9: noise and wear): a stack of F695 (Ø13), or "
                          f"allow('belt-idler', on={on}, reason=...)"), \
                "belt-idler", od * mm
    names = ", ".join(f"{w.spec.label} on its {solved.side(i)}" for i, w in smooth)
    return PASS, f"{names}: each at least Gates' smooth idler size (Table 9)", None, None


def _faces(solved, belt, on: str = ON) -> tuple:
    """A loaded pulley's face at least the belt + Gates' Table 23 allowance; an idler's at least the belt's width
    (aicad's rule: no table gives one); a note for a long span with an unflanged wrap (Gates pp. 62-63: 12 x the small
    sprocket's diameter)."""
    width = belt.spec.width.value
    for w in belt.wraps:
        if w.spec.loaded:
            extra = dd.FACE_FLANGED if w.spec.flanged else dd.FACE_UNFLANGED
            need = width + extra.value
            rule = (f"the belt + {extra.value:g}mm {'flanged' if w.spec.flanged else 'unflanged'}, {need:g}mm (Gates "
                    f"Table 23)")
        else:  # an idler, toothed or smooth, on either side of the belt (a CoreXY's back stacks)
            need = width
            rule = f"the belt's width, {need:g}mm (an idler: aicad's rule)"
        if w.spec.face < need - 1e-9:
            rubs = "rubs its flanges" if w.spec.flanged else "overhangs its edge"
            return PASS, (f"{w.spec.label}'s face is {w.spec.face:g}mm, under {rule}: the belt {rubs}: a wider face, "
                          f"or allow('belt-face', on={on}, reason=...)"), "belt-face", w.spec.face * mm
    sprockets = [w.spec.pd for w in belt.wraps if w.spec.teeth] or [w.spec.od for w in belt.wraps]
    small = min(sprockets)
    longest = max(sp.length for sp in solved.path.spans)
    unflanged = [w.spec.label for w in belt.wraps if not w.spec.flanged]
    note = ""
    if longest >= dd.LONG_SPAN * small and unflanged:
        note = (f"; a {longest:.4g}mm span, 12 x the small sprocket's Ø{small:.4g} or more, and {unflanged[0]} "
                f"unflanged: Gates flanges long spans on both sides (pp. 62-63)")
    return PASS, f"every face holds the belt (Gates Table 23; an idler its width){note}", None, None


def _clamps(solved, belt) -> tuple:
    if belt.closed:
        return PASS, "a closed loop has no clamps", None, None
    for i, end in enumerate(solved.ends):
        teeth = int(end.engagement / belt.spec.pitch.value + 1e-9)
        if teeth < dd.CLAMP_TEETH_MIN:
            return FAIL, (f"{end.port} holds {teeth} teeth ({end.engagement:g}mm), under the six a belt end needs "
                          f"(Polytech: 'to obtain full belt strength'): a clamp {dd.CLAMP_TEETH} teeth long, "
                          f"mech.belt_clamp(teeth={dd.CLAMP_TEETH})"), None, teeth
        span = solved.path.spans[0] if i == 0 else solved.path.spans[-1]
        if span.length <= 1e-6:
            continue
        tangent = span.end if i == 0 else span.start
        dx, dy = tangent[0] - end.point[0], tangent[1] - end.point[1]
        u = end.direction
        sin = abs(u[0] * dy - u[1] * dx) / span.length  # the belt's turn where it leaves the clamp
        off = end.engagement * sin  # the clamp's far end off the span's line
        if off > CLAMP_LINE + 1e-9 or u[0] * dx + u[1] * dy < 0:
            angle = math.degrees(math.asin(min(1.0, sin)))
            wrap = belt.wraps[0 if i == 0 else -1].spec.label
            return FAIL, (f"{end.port} holds the belt {angle:.3g}deg off its span's tangent: over the clamp's "
                          f"{end.engagement:g}mm its line strays {off:.3g}mm from the span's, more than "
                          f"{CLAMP_LINE:g}mm (assumed), so the belt bends at the clamp's mouth: turn its frame's u "
                          f"along the span toward {wrap}"), None, angle * deg
    held = ", ".join(f"{e.port} {int(e.engagement / belt.spec.pitch.value + 1e-9)} teeth" for e in solved.ends)
    return PASS, (f"{held}: at least the six a belt end needs (Polytech), each in line with its span's tangent, "
                  f"within {CLAMP_LINE:g}mm over the clamp (assumed)"), None, None


REHORST = "Rehorst: a span off its rail changes the loop's length over the stroke, and 'belts ... will not stretch'"


def _angle(a, b) -> float:
    """The angle (deg) between two lines' directions, either way along them."""
    return math.degrees(math.acos(min(1.0, abs(sum(x * y for x, y in zip(a, b))))))


def _snap(x: float) -> float:
    """`x` with float noise (under 1e-9) read as 0: a well-aligned belt's length change is 1e-13mm."""
    return 0.0 if abs(x) < 1e-9 else x


def _spans(solved, belt, slide, node, on: str = ON) -> tuple:
    """The clamps' spans against `slide` (G2b round 2, the coordinator's decision): judged by the loop's length change
    over the whole stroke (`_stroke`), as the tension it adds or takes away, ΔT = EA·|ΔL|/L: an error past
    `drive_data.stroke_limit` (ΔT over Gates' minimum running tension, Table 7: the belt goes slack or overloads
    somewhere in the stroke; `turns` fails the same stroke on the same limit); a warning (`belt-align`) for a span
    more than Gates' 1/4 (read as degrees, assumed) off the slide anywhere in the stroke, which the belt tracks away
    from; else a pass. Returns `(status, message, warns, measured, inputs)`."""
    if belt.closed:
        return PASS, "a closed loop's spans keep their length", None, None, ()
    spec = belt.spec
    limit = dd.MISALIGN.value
    fix = "put the clamp on the line of its pulley's tangent, parallel to the slide"
    if slide is None:
        dirs = _end_dirs(solved)
        angle = _snap(_angle(*dirs)) if len(dirs) == 2 else 0.0
        record = (Input("angle", angle * deg, "measured", f"{belt.path}'s clamps' spans"),)
        if angle > limit + 1e-9:
            return PASS, (f"the clamps' spans are {angle:.3g}deg apart, over Gates' 1/4 (p. 64, read as degrees: "
                          f"assumed): the belt tracks toward lower tension (Gates); give belt_ok(belt, slide=...) to "
                          f"judge the length change over the stroke ({REHORST}), or "
                          f"allow('belt-align', on={on}, reason=...)"), \
                "belt-align", angle * deg, record
        return PASS, (f"the clamps' spans are parallel, within {limit:g}deg (give belt_ok(belt, slide=...) to judge "
                      f"them against the slide)"), None, angle * deg, record
    try:
        dL, angle = _stroke(node, belt, slide, solved)
    except _Unroutable as end:
        return FAIL, (f"at the slide's end {end.position:g}mm, the belt can't be routed: {end.message}: shorten the "
                      f"slide's range ({slide!r}: Slide range=), or {fix}"), None, None, (), "bad-belt"
    from aicad.kits.mech.kernel.belts import open_length

    L, ea, least = open_length(solved), spec.ea.value, spec.t_min.value
    most = dd.stroke_limit(spec, L * mm)
    dL, angle = _snap(dL), _snap(angle)
    dT = _snap(ea * dL / L)
    record = (Input("angle", angle * deg, "measured", f"{belt.path}'s clamps' spans against {slide!r}, the most "
                                                      f"over the stroke"),
              Input("dL", dL * mm, "measured", "the belt's length over the slide's range (its extremes)"),
              Input("L", L * mm, "measured", f"{belt.path}: its path and clamps"),
              Input("EA", _plain(spec.ea), "datasheet", "Gates Table 6"),
              Input("dT", Quantity(dT, "force"), "derived", "EA·|ΔL|/L"),
              Input("T_min", _plain(spec.t_min), "datasheet", "Gates Table 7 (minimum)"))
    change = (f"over the stroke the belt's length changes {dL:.3g}mm, so its tension changes {dT:.3g}N "
              f"(EA·|ΔL|/L, Gates Table 6's EA)")
    if dL > most.value + 1e-12:
        return FAIL, (f"a clamp's span is {angle:.3g}deg off the slide {slide!r}: {change}, more than Gates' minimum "
                      f"running tension {least:.3g}N (Table 7; {most.value:.3g}mm on this belt): the belt goes slack "
                      f"or overloads in the stroke ({REHORST}): {fix}"), None, Quantity(dT, "force"), record
    if angle > limit + 1e-9:
        return PASS, (f"span not parallel to the slide ({angle:.3g}deg): the belt tracks toward lower tension (Gates); "
                      f"over 1/4deg (Gates p. 64, read as degrees: assumed); {change}, under Gates' minimum running "
                      f"tension {least:.3g}N (Table 7): {fix}, or "
                      f"allow('belt-align', on={on}, reason=...)"), "belt-align", \
            angle * deg, record
    return PASS, (f"the clamps' spans run with the slide ({angle:.3g}deg, within 1/4deg: Gates p. 64, read as degrees, "
                  f"assumed): {change}, under Gates' minimum running tension {least:.3g}N (Table 7)"), None, \
        angle * deg, record


def _end_dirs(solved) -> list:
    """The directions (the assembly's frame) of a solved open belt's two clamp spans, each longer than 1e-6mm."""
    plane = solved.plane
    return [plane.dir3(sp.direction) for sp in (solved.path.spans[0], solved.path.spans[-1]) if sp.length > 1e-6]


GOLDEN = (math.sqrt(5) - 1) / 2
SEARCH_TOL = 1e-4  # mm of slide travel: where the golden-section search stops


def _stroke(node: Built, belt, slide, solved) -> tuple[float, float]:
    """`(ΔL, angle)` over `slide`'s whole range (fix round 1 I1): ΔL how much `belt`'s open length (path and clamps)
    changes, the longest less the shortest; `angle` (deg) the most a clamp's span lies off the slide, as built and at
    the range's ends. The length is a sum of terms convex in the slide's position (√(x² + h²) for a span off its
    line), so it is longest at an end and shortest at one point inside, which a golden-section search finds: three
    samples miss it when the slide is built at a range end. `_Unroutable` at an end the belt cannot be routed."""
    from aicad.kits.mech.kernel.belts import open_length
    from aicad.kernel.measure import _motion_trsf

    along = placed_direction(frame_of(node, slide), slide.vector)
    found: dict = {}

    def at(p: float):
        if p not in found:
            move = _motion_trsf(node, slide.shift(p))
            found[p] = _solved_at(node, belt, {rel(node, q): move for q in slide.moving}, p)
        return found[p]

    ends = [at(slide.lo), at(slide.hi)]
    a, b = slide.lo, slide.hi
    c, d = b - GOLDEN * (b - a), a + GOLDEN * (b - a)
    fc, fd = open_length(at(c)), open_length(at(d))
    while b - a > SEARCH_TOL:
        if fc < fd:
            b, d, fd = d, c, fc
            c = b - GOLDEN * (b - a)
            fc = open_length(at(c))
        else:
            a, c, fc = c, d, fd
            d = a + GOLDEN * (b - a)
            fd = open_length(at(d))
    lengths = [open_length(x) for x in (*ends, solved)] + [fc, fd]
    angle = max((_angle(dv, along) for x in (*ends, solved) for dv in _end_dirs(x)), default=0.0)
    return max(lengths) - min(lengths), angle


class _Unroutable(Exception):
    """The belt cannot be routed at a slide's or a tensioner's `position` (mm, or deg of a swing): `message` the
    solver's."""

    def __init__(self, position: float, message: str):
        super().__init__(message)
        self.position, self.message = position, message


def _solved_at(node: Built, belt, moves: dict, position: float):
    """`belt` solved with its parts moved by `moves` (a range end at `position`), else `_Unroutable`."""
    from aicad.kits.mech.belt import BeltError

    try:
        return solve_belt(node, belt, moves)
    except BeltError as err:
        raise _Unroutable(position, err.message) from None


SWING_TOL = 1e-3  # of a swing tensioner's range: where the search for its path's least and greatest stops


def _range_lengths(node, belt) -> tuple[float, float] | None:
    """The path's least and greatest length over the tensioner's range (`_positions`; None without one): their
    difference is the belt it takes up. A swing's samples are refined (`_extreme`): its least and greatest each
    searched for between the samples either side of the sample that holds it, so an eccentric's turning point
    between two samples is read, not the samples' nearest. `_Unroutable` where the belt cannot be routed."""
    t = belt.tensioner
    if t is None:
        return None
    found: dict = {}

    def length(p: float) -> float:
        if p not in found:
            found[p] = _solved_at(node, belt, tensioner_moves(node, belt, p), p).length
        return found[p]

    ps = _positions(t)
    lengths = [length(p) for p in ps]
    if not isinstance(t, Swing):
        return min(lengths), max(lengths)
    tol = SWING_TOL * (t.hi - t.lo)
    return _extreme(length, ps, lengths, tol), -_extreme(lambda p: -length(p), ps, [-x for x in lengths], tol)


def _extreme(f, ps, values, tol: float) -> float:
    """The least of `f` over `ps`' range: its least sample's, refined by a golden-section search between the samples
    either side of it (to `tol`), which finds a turning point there (`f` one-humped between three samples)."""
    k = min(range(len(values)), key=values.__getitem__)
    a, b = ps[max(k - 1, 0)], ps[min(k + 1, len(ps) - 1)]
    best = values[k]
    c, d = b - GOLDEN * (b - a), a + GOLDEN * (b - a)
    fc, fd = f(c), f(d)
    while b - a > tol:
        if fc < fd:
            b, d, fd = d, c, fc
            c = b - GOLDEN * (b - a)
            fc = f(c)
        else:
            a, c, fc = c, d, fd
            d = a + GOLDEN * (b - a)
            fd = f(d)
    return min(best, fc, fd)


def _length(solved, belt, node) -> tuple:
    if not belt.closed:
        return PASS, (f"an open belt: cut {solved.purchase:g}mm (the {solved.length:.4g}mm path and "
                      f"{' + '.join(f'{e.engagement:g}' for e in solved.ends)}mm clamped, to an even mm); open belt is "
                      f"sold in 100mm steps (typical)"), None, solved.purchase * mm
    stock = belt.spec.stock
    tol = 2 * dd.cd_tolerance(solved.length * mm).value
    span = _range_lengths(node, belt)
    lo, hi = (solved.length - tol, solved.length + tol) if span is None else (min(span) - tol, max(span) + tol)
    found = [L for L in stock if lo - 1e-9 <= L <= hi + 1e-9]
    if found:
        best = min(found, key=lambda L: abs(L - solved.length))
        where = (belt.spec.lengths_source.title if belt.spec.lengths and belt.spec.lengths_source else
                 "Gates 2MR" if best in dd.GATES_2MR else "hobby lists (typical)")
        if belt.spec.profile != "GT2":
            where += f": {best / belt.spec.pitch.value:g} teeth"
        how = ("with fixed centres: Gates holds them to 0.05-0.08mm, its Table 11 tolerance is wider: give it a "
               "tensioner" if span is None else f"the tensioner reaches it (the path {min(span):.4g} to "
               f"{max(span):.4g}mm over its range)")
        return PASS, f"a {best}mm stock loop ({where}), the path {solved.length:.4g}mm: {how}", None, best * mm
    near = sorted(stock, key=lambda L: abs(L - solved.length))[:2]
    return FAIL, (f"no stock loop between {lo:.4g} and {hi:.4g}mm (the path {solved.length:.4g}mm"
                  f"{'' if span is None else ' over the tensioner range'}, Gates Table 11's tolerance): the nearest "
                  f"are {' and '.join(f'{L}mm' for L in sorted(near))} ("
                  f"{belt.spec.lengths_source.title if belt.spec.lengths_source else 'Gates 2MR, hobby lists'}): move "
                  f"the shafts, or "
                  f"a tensioner whose range reaches one (tensioner=)"), None, solved.length * mm


def _tensioner(solved, belt, node, slack, on: str = ON) -> tuple:
    spec = belt.spec
    if belt.tensioner is None:
        why = ("its clamps adjust in whole teeth, 2mm (Prusa moves the belt 1-2 teeth): add a screw tensioner (an "
               "idler on a slot, a pull screw) and give tensioner=" if not belt.closed else
               "a closed loop needs an adjustable centre (Gates Table 11): add a tensioner and give tensioner=")
        return PASS, (f"no tensioner: {why}, or "
                      f"allow('belt-tensioner', on={on}, reason=...)"), "belt-tensioner", None
    if not belt.lockable:
        return PASS, (f"{belt.tensioner!r} is a free spring on an axis that reverses: Gates says a dynamic "
                      f"spring-loaded idler is 'never recommended for belt drive applications that reverse rotational "
                      f"direction' (p. 68): lock it after tensioning (lockable=True), or "
                      f"allow('belt-tensioner', on={on}, reason=...)"), "belt-tensioner", None
    lo, hi = _range_lengths(node, belt)
    given = abs(hi - lo)
    L = solved.purchase
    stretch = spec.t_general.value * L / spec.ea.value
    tol = 4 * dd.cd_tolerance(L * mm).value if belt.closed else 0.0
    slack_mm = (slack if slack is not None else dd.INSTALL_SLACK).value
    tooth = spec.pitch.value
    need = tooth + stretch + tol + 2 * slack_mm
    inputs = (Input("T", _plain(spec.t_general), "datasheet", "Gates Table 8 (general)"),
              Input("L", L * mm, "measured", belt.path), Input("EA", _plain(spec.ea), "datasheet", "Gates Table 6"),
              Input("slack", slack_mm * mm, "declared" if slack is not None else "typical",
                    "aicad's default (Gates: 'determined experimentally')" if slack is None else ""))
    budget = (f"{tooth:g}mm (a tooth) + {stretch:.3g}mm stretch at Gates' general {spec.t_general.value:.3g}N (T·L/EA) "
              f"{f'+ {tol:.3g}mm length tolerance (Table 11) ' if tol else ''}+ 2 x {slack_mm:g}mm installation slack")
    if given < need - 1e-9:
        return PASS, (f"its range takes up {given:.3g}mm of belt; it needs {need:.3g}mm: {budget}: lengthen its range "
                      f"(Gates pp. 66-67), or "
                      f"allow('belt-tensioner', on={on}, reason=...)"), "belt-tensioner", inputs
    return PASS, f"its range takes up {given:.3g}mm of belt, at least {need:.3g}mm: {budget}", None, inputs


def _tension(solved, belt) -> tuple:
    """Info: Gates' tension targets per span and what they pluck at on the longest span (T = 4·μ·L²·f², a taut
    string), at both belt masses; its record the inputs."""
    spec = belt.spec
    span = max(s.length for s in solved.path.spans) / 1000  # m
    mu, alt = spec.mass_per_m.to(g / m) / 1000, spec.mass_per_m_alt.to(g / m) / 1000  # kg/m

    def hz(t, mass):
        return math.sqrt(t / mass) / (2 * span)

    general, least = spec.t_general.value, spec.t_min.value
    return PASS, (f"Gates per span: minimum {least:.3g}N, general {general:.3g}N (Tables 7, 8); hobby machines run "
                  f"near the minimum (Voron: 110Hz on 150mm, 'roughly 2lb'). Its longest span, {span * 1000:.4g}mm: "
                  f"{general:.3g}N plucks at {hz(general, mu):.3g}Hz and {least:.3g}N at {hz(least, mu):.3g}Hz at "
                  f"{mu * 1000:.3g} g/m ({hz(general, alt):.3g}Hz and {hz(least, alt):.3g}Hz at {alt * 1000:.3g} g/m: "
                  f"the sources disagree)"), None, (
        Input("T_min", _plain(spec.t_min), "datasheet", "Gates Table 7"),
        Input("T_general", _plain(spec.t_general), "datasheet", "Gates Table 8"),
        _input("mass", spec.mass_per_m), _input("mass_alt", spec.mass_per_m_alt),
        Input("span", span * 1000 * mm, "measured", f"{belt.path}'s longest span"))


TINY = 1e-9  # mm: a slack this small is none (numeric tolerance)


def _loop_frame(node, belt, profile, declared, reader) -> tuple:
    """`line_frame` of the parts between `belt`'s wraps, to its tensioner's where it has one."""
    from aicad.structure.kernel.structure_measured import line_frame

    over, tensioner = [w.part for w in belt.wraps], belt.tensioner
    to, moving = (over[-1], ()) if tensioner is None else (tensioner.part, tensioner.moving)
    return line_frame(node, belt, over, to, moving, profile, declared, reader)


def _frame(solved, belt, node, profile, declared, reader, on: str = ON) -> tuple:
    """The frame rule (E1 spec §3): the belt's tension alone on the parts that close its loop (`kernel.structure`),
    both bounds: the belt slackens by Σ F·δ / T as the frame gives; the tensioner must take that up, else it reaches
    only the tension at which its travel takes up the frame's give and the belt's own stretch, given / (slack/T +
    L/EA): a linear estimate (the frame's give scales with the tension; at the tension reached its turn is read
    against small-deflection theory). A failure when even rigid joints slacken it past the take-up; a warning
    (`fixity-decides`) when only pinned ones do. With no tensioner, a warning (`belt-tensioner`) when the rigid
    frame's slack moves the belt's tension by more than Gates' minimum running tension (T_min·L/EA,
    `drive_data.stroke_limit`, the spans rule's limit)."""
    from aicad.kits.mech.kernel.belts import open_length
    from aicad.core.units import mm_record as _mm
    from aicad.core.units import newtons_record as _n
    from aicad.structure import data as sd

    T = span_tension(belt)
    path, readings, why = _loop_frame(node, belt, profile, declared, reader)
    if why:
        return PASS, (f"the frame between its wraps is not checked: {why}: holds_ok(...) on the parts between them "
                      f"checks it"), None, None, ()
    rigid, pinned = readings
    if rigid.sol is None:
        found = f". It found {rigid.found}" if rigid.found else ""
        return FAIL, (f"the frame between its wraps ({', '.join(path)}) is a mechanism under its {_n(T)}: "
                      f"{rigid.free}: it cannot hold the tension{found}"), None, None, ()
    L = open_length(solved)
    ends = _range_lengths(node, belt) if belt.tensioner is not None else (0.0, 0.0)
    given = abs(ends[1] - ends[0])
    slack = {r.bound: r.slack for r in readings if r.sol is not None}
    closes = f"the frame ({', '.join(path)}) closes {_mm(rigid.closing)} (joints rigid)"
    if pinned.sol is not None:
        closes += f" to {_mm(pinned.closing)} (pinned)"
    closes += f" under {_n(T)} a span, slackening the belt {_mm(slack['rigid'])}"
    if "pinned" in slack:
        closes += f" to {_mm(slack['pinned'])}"
    inputs = (Input("T", Quantity(T, "force"), "datasheet",
                    "Gates Table 8 (general)" if belt.tension is None else "declared"),
              Input("slack (rigid)", slack["rigid"] * mm, "derived", "Σ F·δ / T over the frame's give"),
              *((Input("slack (pinned)", slack["pinned"] * mm, "derived", "Σ F·δ / T over the frame's give"),)
                if "pinned" in slack else ()),
              Input("take-up", given * mm, "measured", "the tensioner's range"))
    turn = sd.LARGE_ROTATION.value
    folds = [r.bound for r in readings if r.sol is not None and r.rotation > turn]
    if belt.tensioner is None:
        most = dd.stroke_limit(belt.spec, L * mm).value
        if slack["rigid"] > most + TINY:
            return PASS, (f"{closes}; no tensioner takes it up, and that moves its tension by more than Gates' minimum "
                          f"running tension {_n(belt.spec.t_min.value)} ({_mm(most)} on this belt: T_min·L/EA, "
                          f"Tables 6 and 7): add a tensioner (an idler on a slot, a pull screw; tensioner=), or "
                          f"stiffen the frame between the wraps, or "
                          f"allow('belt-tensioner', on={on}, reason=...)"), \
                "belt-tensioner", slack["rigid"] * mm, inputs
        return PASS, (f"{closes}; no tensioner takes it up, within the {_mm(most)} that moves its tension by Gates' "
                      f"minimum running tension (T_min·L/EA)"), None, slack["rigid"] * mm, inputs
    stretch = L / belt.spec.ea.value  # mm of belt a newton of tension stretches it (T·L/EA)
    inputs += (Input("stretch", T * stretch * mm, "derived", "T·L/EA: the belt's own stretch at T (Gates Table 6)"),)

    def reach(r) -> float:
        """The tension at which the tensioner's travel takes up the frame's give and the belt's stretch."""
        return given / (r.slack / T + stretch) if r.slack / T + stretch > TINY else math.inf

    def short(r) -> bool:  # the take-up covers less than its slack and the belt's own stretch: it reaches under T
        return r.slack + T * stretch > given

    def estimate(r) -> str:
        at = r.rotation * reach(r) / T  # linear: the turn scales with the tension
        where = ("inside small-deflection theory" if at <= turn else
                 f"still past {turn:g} rad, outside small-deflection theory: a rough figure")
        return (f"a linear estimate (the frame's give scaled to the tension, the belt's own stretch T·L/EA counted: "
                f"at it the frame turns {at:.2g} rad, {where})")

    def pinned_text() -> str:
        return (f"{_n(reach(pinned))} with its joints pinned" if pinned.sol is not None else
                "with its joints pinned the frame is a mechanism")

    own = f"the belt's own stretch T·L/EA {_mm(T * stretch)}"
    if short(rigid):
        why_fold = (f" (outside small-deflection theory at that tension: it folds, with its joints "
                    f"{' and '.join(folds)})" if folds else "")
        return FAIL, (f"{closes}{why_fold}: the tensioner's range takes up only {_mm(given)}, so it reaches only "
                      f"{_n(reach(rigid))} a span ({pinned_text()}), not {_n(T)}, by {estimate(rigid)} (its range "
                      f"short of that slack and {own}): stiffen the frame between the wraps (a path at the belt's "
                      f"height: the rods bearing on both towers, ribs), or holds_ok(...) to see where it gives"), None, \
            slack["rigid"] * mm, inputs
    if pinned.sol is None or short(pinned):
        reached = f"{pinned_text()}, by {estimate(pinned)}" if pinned.sol is not None else pinned_text()
        return PASS, (f"{closes}: the tensioner's {_mm(given)} takes it up with its joints rigid, not pinned "
                      f"({reached}): their fixity decides it ({own} counted)"), "fixity-decides", \
            slack["rigid"] * mm, inputs
    return PASS, (f"{closes}, within the tensioner's {_mm(given)} take-up with {own}"), None, slack["rigid"] * mm, \
        inputs


def measure_belt_rule(node: Built, decl, profile=None, declared=(), reader=None, owner=None):
    """`decl` (a `BeltRule`) on `node`'s belt; `owner`, the part declaring it, names the belt in a warning's allow
    hint (`_on`). A rule that finds the belt unroutable at one of its tensioner's positions fails as `bad-belt`."""
    from aicad.kernel.measure import _result

    try:
        status, message, warns, measured, inputs, code = _belt_rule(node, decl, profile, declared, reader, owner)
    except _Unroutable as end:
        t = decl.belt.tensioner
        where = "end " if end.position in (t.lo, t.hi) else ""
        message = (f"at the tensioner's {where}{end.position:g}{_unit(t)}, the belt can't be routed: {end.message}: "
                   f"shorten its range ({t!r}: {type(t).__name__} range=) so the belt runs round its idler there")
        return _result(node, decl, FAIL, message, code="bad-belt")
    return _result(node, decl, status, message, measured, None, code=code, warns=warns, inputs=inputs)


def _belt_rule(node: Built, decl, profile, declared, reader, owner) -> tuple:
    """`(status, message, warns, measured, inputs, code)` of `decl`'s rule on the belt as it is routed."""
    belt = decl.belt
    on = _on(belt, owner)
    solved = solve_belt(node, belt)
    rule = decl.rule
    inputs, code = (), None
    if rule == "frame":
        status, message, warns, measured, inputs = _frame(solved, belt, node, profile, declared, reader, on)
    elif rule == "teeth":
        status, message, warns, measured = _teeth(solved, belt, on)
    elif rule == "wrap":
        status, message, warns, measured = _wrap(solved, belt, on)
    elif rule == "smallest":
        status, message, warns, measured = _smallest(solved, belt)
    elif rule == "idlers":
        status, message, warns, measured = _idlers(solved, belt, on)
    elif rule == "faces":
        status, message, warns, measured = _faces(solved, belt, on)
    elif rule == "clamps":
        status, message, warns, measured = _clamps(solved, belt)
    elif rule == "spans":
        out = _spans(solved, belt, decl.slide, node, on)
        status, message, warns, measured, inputs = out[:5]
        code = out[5] if len(out) > 5 else None  # a slide's end the belt cannot be routed at: bad-belt
    elif rule == "length":
        status, message, warns, measured = _length(solved, belt, node)
    elif rule == "tensioner":
        status, message, warns, inputs = _tensioner(solved, belt, node, decl.slack, on)
        measured, inputs = None, inputs or ()
    else:
        status, message, warns, inputs = _tension(solved, belt)
        measured = None
    return status, message, warns, measured, inputs, code


def run_belt_rule(node, decl, call):
    """`belt_ok`'s rules' measurer (`aicad.checks.Measured`): the slide exported (A1); the frame rule's loop may
    close through the checking part (a holds of it, its base), so it is solved on the checking node's flat view, the
    belt named; the others where the belt lives (`kernel.measure._home`)."""
    from aicad.kernel.mass import run_reader
    from aicad.kernel.measure import _child, _exported, _home, _reported
    from aicad.kernel.units import view

    _exported(node, decl.slide, decl)
    if decl.rule == "frame":
        _child(node, decl.belt, decl)
        home = view(node)
    else:
        home = _home(node, decl.belt, decl)
    return _reported(node, measure_belt_rule(home, decl, call.profile, call.declared,
                                             run_reader(node, call.profile), owner=node.part))
