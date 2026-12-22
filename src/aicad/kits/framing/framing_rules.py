"""The framing rules the framing kit's checks, the timber lints and the fab pack's `timber.md` read
(`aicad.kits.framing`, `aicad.kits.framing.kernel.framing_measured`, `aicad.kits.framing.kernel.timber_lints`, `aicad.kits.framing.kernel.fab_timber`), each on its
source: the nails a builders' merchant sells, where a nail may go in a member (its penetration, its spacings and
distances), how deep a rafter's birdsmouth may cut, how far a beam may sag, and how a cut list lays pieces out on the
lengths sold. The sections, grades, stock lengths and bending strengths are the `timber` card's
(`aicad.cards.timber`).

EN 1995-1-1 (Eurocode 5) is sold, not read: its nail rules are the ones the design guides summarise, so each is
labelled `typical`, never quoted from the standard. A project's engineer replaces them.

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass

from aicad import materials as registry
from aicad.cards._core import Source
from aicad.core.vec import dot as _dot
from aicad.core.vec import turn as _turn

EC5_NAILS = Source("EN 1995-1-1:2004 (Eurocode 5) 8.3, nailed timber joints", "8.3.1.2 and table 8.2: a smooth "
                   "nail's pointside penetration at least 8d (its withdrawal capacity reduced below 12d); with no "
                   "pre-drilled hole and a characteristic density up to 420kg/m3, spacings along the grain "
                   "(5 + 5|cos a|)d, (5 + 7|cos a|)d for d >= 5mm (10d and 12d along it), across it 5d, from a loaded "
                   "end (10 + 5 cos a)d (15d) and an unloaded one 10d, from an unloaded edge 5d; pre-drilled, "
                   "(4 + |cos a|)d along, (3 + |sin a|)d across, (7 + 5 cos a)d from a loaded end (12d) and 7d from an "
                   "unloaded one, 3d from an unloaded edge; the member nailed through at least 7d thick, or "
                   "(13d - 30)rho_k/400 if more; a smooth nail in end grain carries no lateral load (8.3.1.2(3)) and "
                   "no nail there an axial one (8.3.2(3))", "standard",
                   url="https://www.dnaop.com/html/59580_13.html",
                   note="read 2026-10-28 in a full-text copy of EN 1995-1-1 8.3 (dnaop.com, pages 59580_13 and _14; "
                        "rho_k's term in RoyMech's summary). aicad does not know which way a joint is loaded, so it "
                        "reads each end and edge as unloaded (10d and 5d; 7d and 3d pre-drilled) and its check says "
                        "a loaded end wants 15d (12d); a loaded edge's (5 + 2 sin a)d is not modelled. Was 10d along "
                        "the grain for every nail, and the loaded-end figure unnamed")
NAIL_SIZES = Source("bright round plain-head wire nails a UK merchant sells (EN 10230-1)", "50 x 2.65, 65 x 3.00, "
                    "75 x 3.35, 90 x 3.75, 100 x 4.00, 115 x 4.50, 125 x 5.00 and 150 x 6.00mm", "typical",
                    note="the common sizes of merchants' listings; a nail gun's collated nails (2.8 or 3.1 x 63 to "
                         "90mm, ring shank) are another family")
SKEW = Source("skew nailing", "a skew (toe) nail started about a third of its length from the joint, driven at "
              "about 30deg to the member (to the square of the joint's face), the nails on alternate faces", "typical",
              note="carpentry practice (the AWC's NDS 12.1.6.3 gives the same third and 30deg for toe-nails, from "
                   "memory); aicad places each nail as a line from where it starts on the member's side face and "
                   "reads its length in each member from the bodies as built (`aicad.kits.framing.kernel.framing_measured.skew_lines`). "
                   "Was two thirds of its length counted in the second member, wherever it went")
SKEW_START = Source("where a skew nail starts", "about a third of the nail's length from the joint's face, on the "
                    "side face of the member nailed through", "typical", note="carpentry practice (`SKEW`)")
SKEW_ANGLE = Source("a skew nail's angle", "about 30deg to the member: to the square of the joint's face (along a "
                    "stud standing on its plate), leaning in toward the member's middle", "typical",
                    note="carpentry practice (`SKEW`); 30deg brings a nail started a third of its length up out of a "
                         "47mm member's side to the joint at 17mm in, short of its middle")
BIRDSMOUTH = Source("a rafter's birdsmouth", "its seat cut at most a third of the rafter's depth, so the rafter keeps "
                    "two thirds of its depth over the wall plate", "typical",
                    note="the common carpentry rule (TRADA's and the US span tables' notes give the same third)")
DEFLECTION = Source("EN 1995-1-1 7.2, a beam's deflection", "table 7.2's instantaneous limit l/300 to l/500 for a "
                    "beam on two supports: aicad takes l/300 under the characteristic loads", "typical",
                    note="the standard is sold, not read; a floor that must not bounce wants l/500")
CUT_LIST = Source("aicad's cut list", "pieces laid out first-fit decreasing on the stock lengths sold, a 3mm saw "
                  "kerf between pieces and 5mm trimmed off each length's ends (merchants' ends are often split "
                  "or out of square)", "typical",
                  note="a design choice: the timber card's cut-list convention asks for a kerf and an end trim")

# bright round wire nails (d, length) in mm, by their merchant's name `"3.35x75"` (`NAIL_SIZES`)
NAILS = {f"{d:g}x{length:g}": (d, length) for d, length in
         ((2.65, 50), (3.0, 65), (3.35, 75), (3.75, 90), (4.0, 100), (4.5, 115), (5.0, 125), (6.0, 150))}
STEEL = 7.85  # g/cm3: a nail's mass from its shank (`NAILS`), its head left out

PENETRATION = 8.0  # d: a smooth nail's least pointside penetration (`EC5_NAILS`)
ALONG = 10.0  # d: spacing along the grain of the member nailed through (`EC5_NAILS`, a = 0); `along(d)`
ALONG_THICK = 12.0  # d: the same for a nail of d >= 5mm, (5 + 7|cos a|)d
ACROSS = 5.0  # d: spacing across the grain
EDGE = 5.0  # d: from an unloaded edge (and from the patch's edges: the other member's edges)
END = 10.0  # d: from the end of the member nailed through, read as unloaded
END_LOADED = 15.0  # d: from a loaded end, (10 + 5 cos a)d: named in the check's words, not applied
MIN_T = 7.0  # d: the member nailed through is at least this thick without pre-drilling
# pre-drilled (`EC5_NAILS`, table 8.2's pre-drilled column at a = 0): along (4 + |cos a|)d, across (3 + |sin a|)d, from
# an unloaded end 7d (a loaded one (7 + 5 cos a)d, 12d), from an unloaded edge 3d
ALONG_PRE, ACROSS_PRE, END_PRE, EDGE_PRE = 5.0, 3.0, 7.0, 3.0
END_LOADED_PRE = 12.0
SKEW_FROM = 1.0 / 3.0  # of its length: where a skew nail starts, from the joint's face (`SKEW_START`)
SKEW_DEG = 30.0  # deg: a skew nail to the square of the joint's face (`SKEW_ANGLE`)
RHO_K_DEFAULT = 350.0  # kg/m3: a member of no strength class's characteristic density (`rho_k`), MIN_T's second figure

NOTCH_MAX = 1.0 / 3.0  # of the depth: a birdsmouth's seat cut (`BIRDSMOUTH`)
SAG = 300.0  # span / this: the instantaneous deflection limit (`DEFLECTION`)

KERF = 3.0  # mm between pieces on one length (`CUT_LIST`)
END_TRIM = 5.0  # mm off each end of a length sold


def strength_class(grade) -> str | None:
    """The registered material (`c16`, `c24`) of a strength class as a member's spec spells it (`"C16"`), else
    None."""
    if not isinstance(grade, str) or not grade.startswith("C") or not registry.known(grade.lower()):
        return None
    return grade.lower()


def _value(name: str, prop: str):
    """`name`'s `prop`, the running build's project materials laid over the registry (`aicad.process.active_project`:
    `[materials.c24] fv_k = 4.5`)."""
    from aicad.process import active_project

    return registry.value(name, prop, project=active_project())


def rho_k(grade) -> float:
    """The characteristic density (kg/m3) of a member of strength class `grade` (the framing kit's `rho_k` of its
    material, or the project's), else `RHO_K_DEFAULT`."""
    found = _value(strength_class(grade), "rho_k")
    return RHO_K_DEFAULT if found is None else found.number


def sheet_rho_k(kind: str) -> float:
    """A sheathing sheet's characteristic density (kg/m3): OSB/3's (`kind` "osb") or plywood's (any other), the
    framing kit's `rho_k` of `osb3` or `plywood` (or the project's)."""
    return _value("osb3" if kind == "osb" else "plywood", "rho_k").number


def fv_k(grade) -> float:
    """The characteristic shear strength f_v,k (MPa, `EC5_SHEAR`) of a member of strength class `grade` (the framing
    kit's `fv_k` of its material, or the project's), else C16's."""
    found = _value(strength_class(grade), "fv_k")
    return (found if found is not None else _value("c16", "fv_k")).number


def nail(name: str) -> tuple[float, float] | None:
    """`(d, length)` mm of the listed nail `name` (`"3.35x75"`; spaces and a trailing `mm` ignored), or None."""
    key = name.replace(" ", "").lower().removesuffix("mm") if isinstance(name, str) else None
    if key is None:
        return None
    for k, v in NAILS.items():
        if k == key:
            return v
    return None


def nail_mass(d: float, length: float) -> float:
    """A nail's mass (g): its shank, a steel cylinder."""
    import math

    return math.pi * d * d / 4 * length * STEEL / 1000


def along(d: float) -> float:
    """The spacing along the grain, in d, of an unpredrilled nail of `d` mm (`EC5_NAILS`: 10d, 12d from 5mm)."""
    return ALONG_THICK if d >= 5.0 - 1e-9 else ALONG


def min_through(d: float, rho_k: float) -> float:
    """The least thickness (mm) of a member a nail of `d` goes through without a pre-drilled hole (`EC5_NAILS`)."""
    return max(MIN_T * d, (13 * d - 30) * rho_k / 400)


def lay_out(pieces: list, stock: list, longest: float | None = None) -> list:
    """Lay `pieces` (lengths, mm) out on lengths of `stock` (mm, any order): first-fit decreasing, each piece and a
    `KERF` after it on a length whose ends lose `END_TRIM` each; a length is bought as the shortest that holds what
    it carries. `[(stock length, [pieces])]`; a piece longer than the longest stock is a length of its own, bought as
    None (it needs splicing or a longer section). `longest` (mm, `[timber] longest`) caps the lengths bought: a piece
    no length within it holds is laid out on the lengths sold over it (`over_longest` names them)."""
    capped = [s for s in stock if longest is None or s <= longest + 1e-9] or [min(stock)]
    if len(capped) == len(stock):
        return _first_fit(pieces, stock)
    reach = max(capped) - 2 * END_TRIM + 1e-9
    return _first_fit([p for p in pieces if p <= reach], capped) + \
        _first_fit([p for p in pieces if p > reach], [s for s in stock if s > max(capped)])


def over_longest(laid: list, longest: float | None) -> list:
    """The lengths of `lay_out`'s `laid` bought over `longest` (mm), as `(stock length, [pieces])`."""
    return [x for x in laid if longest is not None and x[0] is not None and x[0] > longest + 1e-9]


def _first_fit(pieces: list, stock: list) -> list:
    if not pieces:
        return []
    longest = max(stock)
    sizes = sorted(stock)
    boards: list = []  # [used, [pieces]]
    out_of: list = []
    for p in sorted(pieces, reverse=True):
        if p + 2 * END_TRIM > longest + 1e-9:
            out_of.append((None, [p]))
            continue
        for b in boards:
            if b[0] + KERF + p <= longest - 2 * END_TRIM + 1e-9:
                b[0] += KERF + p
                b[1].append(p)
                break
        else:
            boards.append([p, [p]])
    out = []
    for used, ps in boards:
        need = used + 2 * END_TRIM
        out.append((next(s for s in sizes if s >= need - 1e-9), ps))
    return out + out_of


# --- convex outlines: a nail joint's contact patch, a sheet's contact strip -----------------------------------------

def hull(points: list) -> list:
    """The convex hull of 2D `points`, counter-clockwise (Andrew's monotone chain)."""
    pts = sorted(set((round(x, 6), round(y, 6)) for x, y in points))
    if len(pts) < 3:
        return pts

    def turn(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lower, upper = [], []
    for p in pts:
        while len(lower) >= 2 and turn(lower[-2], lower[-1], p) <= 1e-12:
            lower.pop()
        lower.append(p)
    for p in reversed(pts):
        while len(upper) >= 2 and turn(upper[-2], upper[-1], p) <= 1e-12:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]


def clip(poly: list, n: tuple, c: float) -> list:
    """The part of convex `poly` where n·p >= c (Sutherland-Hodgman, one half-plane)."""
    out = []
    for i, p in enumerate(poly):
        q = poly[(i + 1) % len(poly)]
        dp, dq = _dot(n, p) - c, _dot(n, q) - c
        if dp >= 0:
            out.append(p)
        if (dp >= 0) != (dq >= 0):
            t = dp / (dp - dq)
            out.append((p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])))
    return out


def area(poly: list) -> float:
    return abs(sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(poly, poly[1:] + poly[:1]))) / 2 if len(poly) > 2 else 0.0


def inset(poly: list, distance_of) -> list:
    """Convex counter-clockwise `poly` with each edge moved in by `distance_of(p, q)` (mm)."""
    out = list(poly)
    for i, p in enumerate(poly):
        q = poly[(i + 1) % len(poly)]
        ex, ey = q[0] - p[0], q[1] - p[1]
        n = math.hypot(ex, ey)
        if n < 1e-9 or not out:
            continue
        inward = (-ey / n, ex / n)  # left of a counter-clockwise edge
        out = clip(out, inward, _dot(inward, p) + distance_of(p, q))
    return out


def fits(poly: list, along: float, across: float) -> int:
    """How many points of a grid `along` apart in x and `across` apart in y fit in convex `poly`, its rows from
    `poly`'s lowest y and each row from its left end."""
    return sum(row_counts(poly, along, across))


def row_counts(poly: list, along: float, across: float) -> list:
    """`fits`'s grid row by row: how many points each row (along x, `across` apart in y) holds."""
    if not poly:
        return []
    ys = [p[1] for p in poly]
    lo, hi = min(ys), max(ys)
    count, j = [], 0
    while lo + j * across <= hi + 1e-9:
        y = lo + j * across
        xs = []
        for i, p in enumerate(poly):
            q = poly[(i + 1) % len(poly)]
            if (p[1] - y) * (q[1] - y) <= 0 and abs(q[1] - p[1]) > 1e-12:
                xs.append(p[0] + (y - p[1]) / (q[1] - p[1]) * (q[0] - p[0]))
            elif abs(p[1] - y) <= 1e-9:
                xs.append(p[0])
        if xs:
            count.append(int(math.floor((max(xs) - min(xs)) / along + 1e-9)) + 1)
        j += 1
    return count


def simplified(poly: list, tol: float = 1e-6) -> list:
    """`poly` (2D, closed) counter-clockwise, its repeated and collinear points dropped."""
    pts = []
    for p in poly:
        if not pts or math.hypot(p[0] - pts[-1][0], p[1] - pts[-1][1]) > tol:
            pts.append(tuple(p))
    if len(pts) > 1 and math.hypot(pts[0][0] - pts[-1][0], pts[0][1] - pts[-1][1]) <= tol:
        pts.pop()
    changed = True
    while changed and len(pts) >= 3:
        changed = False
        for i in range(len(pts)):
            o, a, b = pts[i - 1], pts[i], pts[(i + 1) % len(pts)]
            span = math.hypot(b[0] - o[0], b[1] - o[1])
            if abs(_turn(o, a, b)) <= tol * max(span, 1.0):
                pts.pop(i)
                changed = True
                break
    twice = sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(pts, pts[1:] + pts[:1]))
    return pts if twice >= 0 else list(reversed(pts))


def convex(poly: list, tol: float = 1e-9) -> bool:
    """Whether counter-clockwise `poly` turns left (or runs straight) at every corner."""
    return all(_turn(poly[i - 1], poly[i], poly[(i + 1) % len(poly)]) >= -tol for i in range(len(poly)))


def convex_parts(poly: list) -> list:
    """A simple polygon (2D, either way round, no holes) as convex counter-clockwise pieces that tile it: its
    triangles by ear clipping, merged across a shared edge while the merge stays convex (Hertel and Mehlhorn's
    greedy merge, at most four times the fewest pieces). A convex `poly` is one piece."""
    pts = simplified(poly)
    if len(pts) < 3:
        return []
    if convex(pts):
        return [pts]
    tris, left = [], list(pts)
    while len(left) > 3:
        for i in range(len(left)):
            o, a, b = left[i - 1], left[i], left[(i + 1) % len(left)]
            if _turn(o, a, b) <= 1e-12:
                continue  # a reflex (or flat) corner is no ear
            if any(_inside_tri(p, o, a, b) for p in left if p not in (o, a, b)):
                continue
            tris.append([o, a, b])
            left.pop(i)
            break
        else:  # no ear (a degenerate outline): what is left is one piece
            break
    pieces = tris + [left]
    merged = True
    while merged:
        merged = False
        for i in range(len(pieces)):
            for j in range(i + 1, len(pieces)):
                got = _merge(pieces[i], pieces[j])
                if got is not None:
                    pieces[i] = got
                    pieces.pop(j)
                    merged = True
                    break
            if merged:
                break
    return [simplified(p) for p in pieces if len(p) >= 3]


def _inside_tri(p, o, a, b) -> bool:
    return _turn(o, a, p) >= -1e-12 and _turn(a, b, p) >= -1e-12 and _turn(b, o, p) >= -1e-12


def _merge(p: list, q: list) -> list | None:
    """Two counter-clockwise pieces sharing an edge (`p`'s s -> t, `q`'s t -> s) as one, if it is convex."""
    for i in range(len(p)):
        s, t = p[i], p[(i + 1) % len(p)]
        for j in range(len(q)):
            if q[j] == t and q[(j + 1) % len(q)] == s:
                a = p[i + 1:] + p[:i + 1]  # t ... s
                b = q[j + 1:] + q[:j + 1]  # s ... t
                out = a + b[1:-1]
                return out if convex(simplified(out)) else None
    return None


def skew_room(contact: float, d: float, along_grain: bool) -> int:
    """How many skew nails of `d` mm one side face of a member holds in a row over a contact `contact` mm long (the
    joint's face, along the row): 10d apart (12d from 5mm) where the row runs along the member's grain, 5d across
    it, each 5d from the contact's ends (`EC5_NAILS`, unloaded)."""
    gap = (along(d) if along_grain else ACROSS) * d
    if contact < 2 * EDGE * d - 1e-9:
        return 0
    return int(math.floor((contact - 2 * EDGE * d) / gap + 1e-9)) + 1


def skew_places(nails: int, middle: float, d: float, along_grain: bool) -> list:
    """`[(side, at)]` of `nails` skew nails: on alternate side faces (+1 first), each face's row centred on
    `middle` (mm along the row) at `skew_room`'s spacing."""
    gap = (along(d) if along_grain else ACROSS) * d
    counts = {1: (nails + 1) // 2, -1: nails // 2}
    out, seen = [], {1: 0, -1: 0}
    for i in range(nails):
        side = 1 if i % 2 == 0 else -1
        k = counts[side]
        out.append((side, middle + (seen[side] - (k - 1) / 2) * gap))
        seen[side] += 1
    return out


# --- framing anchors: hurricane ties and stud-plate ties ----------------------------------------------------------

H25A_UK = Source("Simpson Strong-Tie H2.5A hurricane tie, its UK technical data sheet (TC Fixings)",
                 "pre-galvanised mild steel 1.2mm thick, 35mm wide, 150mm long (its plate flange 55mm); 5 holes of "
                 "4.1mm each side for N3.75x30 square twist nails; short-term safe working load R2 (uplift) 2.3kN for "
                 "one", "maker", url="https://www.tcfixings.co.uk/pdf/Simpson_H2-5A_Technical_Data_Sheet.pdf",
                 note="a safe working load, permissible-stress practice: set against the characteristic wind")
H25A_US = Source("Simpson Strong-Tie H2.5A hurricane tie, the US catalog's seismic and hurricane ties table",
                 "18 ga; (5) 0.131 x 2-1/2in nails to the rafter and (5) to the plates; allowable uplift (160) about "
                 "540lb in SPF/HF, the least of the table's uplift figures as read", "maker",
                 url="https://www.fastenersplus.com/cdn/shop/files/H-TSP_Seismic_and_Hurricane_Ties.pdf",
                 note="the table's columns were read from extracted text: check the printed catalog")
SSP_US = Source("Simpson Strong-Tie SSP single stud plate tie, the US catalog's stud-plate ties table",
                "18 ga, 1-3/8 x 6-11/16in; (4) 0.148 x 3in nails to the stud, (1) to a single plate: allowable uplift "
                "(160) 400lb in SPF/HF", "maker", url="https://www.fastenersplus.com/cdn/shop/files/"
                "SP-Stud-Plate-Guide.pdf", note="the table's rows were matched by position: check the printed catalog")
SP1_US = Source("Simpson Strong-Tie SP1 stud-plate tie, the US catalog's stud-plate ties table",
                "20 ga, 3-1/2 x 5-1/16in, for a 2x4's 3-1/2in face; (6) 0.148 x 3in nails to the stud, (4) to the "
                "plate: allowable uplift (160) 535lb in SPF/HF", "maker",
                url="https://www.fastenersplus.com/cdn/shop/files/SP-Stud-Plate-Guide.pdf")
WIND_UPLIFT = Source("the net uplift a framing anchor carries", "the wind's net pressure on the roof (outside less "
                     "inside) over the member's share of the roof, less 0.6 of the dead load and the member's own "
                     "weight (ASCE 7's 0.6D + 0.6W, EN 1990's favourable dead load); a safe working load against the "
                     "wind as given, a characteristic capacity (an ETA's R_k) against 1.5W - 0.9G with "
                     "k_mod / gamma_M 1.3 (EN 1995-1-1 for a connection: k_mod 1.1 under an instantaneous load in "
                     "service class 1 or 2, 0.9 in 3)", "typical",
                     note="give the wind as the characteristic (EN 1991-1-4) net uplift pressure; from ASCE 7's "
                          "strength-level pressure, give 0.6W against an allowable load")

LBF = 4.448222  # N per pound-force
DEAD_RELIEF = 0.6  # of the dead load against uplift (`WIND_UPLIFT`)
GAMMA_W, GAMMA_G_FAV = 1.5, 0.9  # the wind's and the favourable dead load's factors against a characteristic capacity
GAMMA_M_CONN = 1.3  # EN 1995-1-1 table 2.3 (connections)


@dataclass(frozen=True)
class AnchorSpec:
    """A framing anchor as its maker lists it: `legs` the (length, width) mm of the leg on the member tied
    (`a`, the rafter or stud) and on the one it is tied to (`b`, the plate), `t` its steel (mm), `nails` the
    nails in each leg as words, `uplift` its capacity (N), `basis` `"allowable"` (a safe working load, ASD) or
    `"characteristic"` (an ETA's R_k), `mass` g."""

    name: str
    title: str
    legs: tuple
    t: float
    nails: tuple
    uplift: float
    basis: str
    source: Source
    mass: float


ANCHORS = {a.name: a for a in (
    AnchorSpec("H2.5A", "Simpson Strong-Tie H2.5A hurricane tie", ((95.0, 35.0), (55.0, 35.0)), 1.2,
           ("5 x N3.75x30 square twist", "5 x N3.75x30 square twist"), 2300.0, "allowable", H25A_UK, 60.0),
    AnchorSpec("H2.5A-US", "Simpson Strong-Tie H2.5A hurricane tie (US)", ((95.0, 35.0), (55.0, 35.0)), 1.2,
           ("5 x 0.131 x 2-1/2in", "5 x 0.131 x 2-1/2in"), round(540 * LBF), "allowable", H25A_US, 60.0),
    AnchorSpec("SSP", "Simpson Strong-Tie SSP stud plate tie", ((110.0, 35.0), (60.0, 35.0)), 1.2,
           ("4 x 0.148 x 3in", "1 x 0.148 x 3in"), round(400 * LBF), "allowable", SSP_US, 55.0),
    AnchorSpec("SP1", "Simpson Strong-Tie SP1 stud-plate tie", ((80.0, 89.0), (50.0, 89.0)), 0.9,
           ("6 x 0.148 x 3in", "4 x 0.148 x 3in"), round(535 * LBF), "allowable", SP1_US, 90.0),
)}


def anchor(name: str) -> AnchorSpec | None:
    """The listed anchor `name` (`"H2.5A"`), or None."""
    return ANCHORS.get(name) if isinstance(name, str) else None


def tributary(bearings: list, length: float) -> list:
    """Each bearing's share (mm) of a member `length` long, its bearings at `bearings` (mm along it, any order): the
    stretch nearer it than any other, each end's overhang to the bearing nearest it. The shares sum to `length`."""
    order = sorted(range(len(bearings)), key=lambda i: bearings[i])
    out = [0.0] * len(bearings)
    for k, i in enumerate(order):
        lo = 0.0 if k == 0 else (bearings[order[k - 1]] + bearings[i]) / 2
        hi = length if k == len(order) - 1 else (bearings[i] + bearings[order[k + 1]]) / 2
        out[i] = max(0.0, min(hi, length) - max(lo, 0.0))
    return out


def anchor_resists(a: AnchorSpec, duration: str, service: int) -> float:
    """What one anchor `a` resists (N) against the load `uplift_load` gives for its basis: a safe working load as
    listed, a characteristic capacity times k_mod for the load's `duration` in `service` class over gamma_M."""
    return a.uplift if a.basis == "allowable" else k_mod(duration, service) * a.uplift / GAMMA_M_CONN


def uplift_load(wind: float, dead: float, basis: str) -> float:
    """The net uplift (N, or N/mm) from `wind` and `dead` (the same units) that an anchor of `basis` is set
    against (`WIND_UPLIFT`)."""
    return wind - DEAD_RELIEF * dead if basis == "allowable" else GAMMA_W * wind - GAMMA_G_FAV * dead


# --- nail capacity: Eurocode 5's Johansen equations and withdrawal ------------------------------------------------

_UNREAD = ("from memory, unread: EN 1995-1-1 is sold, and the full-text copy the nail spacings were read from "
           "(dnaop.com) could not be reached on 2026-10-28; a project's engineer checks it against the standard")
EC5_LATERAL = Source("EN 1995-1-1:2004+A1:2008 (Eurocode 5) 8.2.2 and 8.3.1, a nail's lateral capacity",
                     "eq. 8.6, a nail in single shear between two timber or panel members: the least of modes (a) "
                     "f_h,1 t1 d, (b) f_h,2 t2 d, (c) the two members' embedment with the nail rotating, (d) and (e) "
                     "one plastic hinge, (f) two, modes (c) to (f) plus the rope effect F_ax,Rk/4, which 8.2.2(2) caps "
                     "at 15% of the Johansen part for a round nail; 8.3.1.1: M_y,Rk = 0.3 f_u d^2.6 for a round nail "
                     "(f_u 600MPa), f_h,k = 0.082 rho_k d^-0.3 without a pre-drilled hole and 0.082 (1 - 0.01d) rho_k "
                     "with one; 8.3.1.3: in a panel, f_h,k = 0.11 rho_k d^-0.3 (plywood) and 65 d^-0.7 t^0.1 (OSB); "
                     "8.3.1.1(8): n nails in a row along the grain count n^k_ef (table 8.1: k_ef 1.0 at 14d spacing, "
                     "0.85 at 10d, 0.7 at 7d, 0.5 at 4d pre-drilled, between them by straight lines); 8.3.1.2(3)-(4): "
                     "a smooth nail in end grain carries no lateral load, or in a secondary structure a third of it "
                     "(at least 3 nails, 10d in, not service class 3)", "standard", note=_UNREAD)
EC5_WITHDRAWAL = Source("EN 1995-1-1:2004+A1:2008 (Eurocode 5) 8.3.2 and 8.3.3, a nail's withdrawal",
                        "a smooth nail's f_ax,k = 20e-6 rho_k^2 and f_head,k = 70e-6 rho_k^2 (N/mm2, rho_k kg/m3); "
                        "F_ax,Rk = min(f_ax,k d t_pen, f_ax,k d t + f_head,k d_h^2) (eq. 8.24); pointside "
                        "penetration under 8d carries none, from 8d to 12d f_ax,k times (t_pen/4d - 2) (eq. 8.26); "
                        "a nail in end grain carries no axial load (8.3.2(3)); a smooth nail resists no permanent or "
                        "long-term axial load; combined with a lateral load, F_ax,Ed/F_ax,Rd + F_v,Ed/F_v,Rd <= 1 "
                        "for a smooth nail (eq. 8.27)", "standard", note=_UNREAD + "; the head d_h taken as 2d, "
                        "the least head the panel rules assume (a round plain-head nail's is about 2 to 2.5d)")
EC5_KMOD = Source("EN 1995-1-1:2004 (Eurocode 5) 2.3.2.1, 2.4.1 and table 3.1, k_mod and gamma_M",
                  "solid timber in service class 1 or 2: k_mod 0.6 permanent, 0.7 long-term, 0.8 medium-term, 0.9 "
                  "short-term, 1.1 instantaneous; service class 3: 0.5, 0.55, 0.65, 0.7, 0.9; plywood (EN 636-2, -3) as "
                  "solid timber; OSB/3 in service class "
                  "1: 0.4, 0.5, 0.7, 0.9, 1.1, class 2: 0.3, 0.4, 0.55, 0.7, 0.9; a connection between two materials "
                  "takes sqrt(k_mod,1 k_mod,2); gamma_M 1.3 for connections (and solid timber)", "standard",
                  note=_UNREAD + "; the timber card's own k_mod 0.8 and gamma_M 1.3 are Roy Mech's (read)")
EC5_SHEAR = Source("EN 1995-1-1:2004+A1:2008 6.1.7 and EN 338:2016, shear in a beam", "tau = 1.5 V / (b_ef h) "
                   "with b_ef = k_cr b, k_cr 0.67 for solid timber; f_v,k 3.2MPa for C16, 4.0 for C24; f_v,d = "
                   "k_mod f_v,k / gamma_M", "standard", note=_UNREAD)
NDS_FV = Source("AWC, NDS Supplement (2024), table 4A", "Spruce-Pine-Fir No.1/No.2: Fv 135psi; f_v = 1.5V/(bd)",
                "standard", note="from memory, unread (the timber card read the same table's Fb and E)")
EC5_NOTCH = Source("EN 1995-1-1:2004 (Eurocode 5) 6.5.2, a beam notched at its support", "on the side of the "
                   "support: tau_d = 1.5 V / (b h_ef) <= k_v f_v,d, k_v = min(1, k_n (1 + 1.1 i^1.5 / sqrt(h)) / "
                   "(sqrt(h) (sqrt(alpha (1 - alpha)) + 0.8 (x/h) sqrt(1/alpha - alpha^2)))), k_n 5 for solid "
                   "timber, alpha = h_ef/h, x the distance from the reaction's line to the notch's corner, i its "
                   "taper (0 for a square notch), h in mm; a notch on the side away from the support takes k_v 1",
                   "standard", note=_UNREAD + "; aicad takes i = 0 (a square notch: the conservative end for a "
                                              "birdsmouth's sloping seat) and b_ef = k_cr b as in 6.1.7")
EC5_RACKING = Source("EN 1995-1-1:2004+A1:2008 (Eurocode 5) 9.2.4.2, a wall diaphragm's racking (method A)",
                     "F_v,Rd = sum F_i,v,Rd, each sheathed panel F_f,Rd b_i c_i / s, c_i = 1 for b_i >= b_0 = h/2, "
                     "else b_i/b_0; a fastener along a sheet's edge 1.2 times its lateral design capacity "
                     "(9.2.4.2(5)); a panel with a door or window opening, or narrower than h/4, is not counted; the "
                     "sheathing's buckling may be disregarded while b_net/t <= 100 (the clear distance between "
                     "studs over the sheet's thickness); each panel's ends take F_i,t,Ed = F_i,c,Ed = F_i,v,Ed h / "
                     "b_i, held down or carried to the next panel", "standard",
                     note=_UNREAD + "; the panel nails' timber edge distance at a sheet joint, and the hold-downs, "
                                    "are not checked")
K_MOD_TIMBER = {1: {"permanent": 0.6, "long": 0.7, "medium": 0.8, "short": 0.9, "instantaneous": 1.1},
                2: {"permanent": 0.6, "long": 0.7, "medium": 0.8, "short": 0.9, "instantaneous": 1.1},
                3: {"permanent": 0.5, "long": 0.55, "medium": 0.65, "short": 0.7, "instantaneous": 0.9}}
K_MOD_OSB3 = {1: {"permanent": 0.4, "long": 0.5, "medium": 0.7, "short": 0.9, "instantaneous": 1.1},
              2: {"permanent": 0.3, "long": 0.4, "medium": 0.55, "short": 0.7, "instantaneous": 0.9}}
DURATIONS = ("permanent", "long", "medium", "short", "instantaneous")
F_U = 600.0  # MPa: a round wire nail's tensile strength (`EC5_LATERAL`)
ROPE_CAP = 0.15  # of the Johansen part: a round nail's rope effect (`EC5_LATERAL`)
HEAD = 2.0  # d: a round nail's head diameter, for its pull-through (`EC5_WITHDRAWAL`)
END_GRAIN_SECONDARY = 1.0 / 3.0  # of the lateral capacity: a smooth nail in end grain, secondary structures only
END_GRAIN_PEN = 10.0  # d: ... at least this far in, and at least `END_GRAIN_NAILS` nails
END_GRAIN_NAILS = 3
K_N_SOLID = 5.0  # 6.5.2's k_n for solid timber (`EC5_NOTCH`)
K_CR = 0.67  # 6.1.7's crack factor for solid timber (`EC5_SHEAR`)
FV_NDS_SPF = 135 * 0.006894757293168  # MPa: NDS Fv, SPF No.1/No.2 (`NDS_FV`)
RACKING_EDGE = 1.2  # a sheet's edge fastener's lateral design capacity, times (`EC5_RACKING`)
BUCKLE = 100.0  # b_net / t: the sheathing's buckling disregarded up to this (`EC5_RACKING`)
NARROW = 0.25  # of the wall's height: a narrower sheathed panel is not counted (`EC5_RACKING`)


def k_mod(duration: str, service: int = 2, kind: str = "timber") -> float | None:
    """EN 1995-1-1's k_mod for solid timber (`kind` "timber"), plywood (`"plywood"`, EN 636-2 and -3: table 3.1
    gives it solid timber's) or OSB/3 (`"osb"`) under a load of `duration` in `service` class 1, 2 or 3
    (`EC5_KMOD`); None for a combination it has no figure for (OSB/3 in class 3)."""
    table = K_MOD_OSB3 if kind == "osb" else K_MOD_TIMBER
    return table.get(service, {}).get(duration)


def embedment(d: float, rho_k: float, predrill: bool = False) -> float:
    """A nail's characteristic embedment strength (MPa) in timber of density `rho_k` (kg/m3) (`EC5_LATERAL`)."""
    return 0.082 * (1 - 0.01 * d) * rho_k if predrill else 0.082 * rho_k * d ** -0.3


def embedment_panel(d: float, kind: str, t: float, rho_k: float | None = None) -> float:
    """A nail's characteristic embedment strength (MPa) in a sheet `t` mm thick: OSB's 65 d^-0.7 t^0.1, plywood's
    0.11 rho_k d^-0.3 (`EC5_LATERAL`)."""
    return 65 * d ** -0.7 * t ** 0.1 if kind == "osb" else 0.11 * (rho_k or 0.0) * d ** -0.3


def yield_moment(d: float) -> float:
    """A round wire nail's characteristic yield moment (Nmm): 0.3 f_u d^2.6 (`EC5_LATERAL`)."""
    return 0.3 * F_U * d ** 2.6


def johansen(fh1: float, fh2: float, t1: float, t2: float, d: float, my: float, f_ax: float = 0.0) -> tuple:
    """`(F_v,Rk N, mode)`: a nail's characteristic lateral capacity in single shear (EN 1995-1-1 eq. 8.6), its
    headside member `t1` thick with embedment strength `fh1`, its point `t2` into the other (`fh2`), the yield moment
    `my` (Nmm) and the withdrawal capacity `f_ax` (N) for the rope effect, capped at `ROPE_CAP` of each mode's
    Johansen part; the mode (a to f) that governs."""
    b = fh2 / fh1
    r = t2 / t1
    rope = f_ax / 4
    a1 = fh1 * t1 * d
    modes = {
        "a": a1,
        "b": fh2 * t2 * d,
        "c": a1 / (1 + b) * (math.sqrt(b + 2 * b * b * (1 + r + r * r) + b ** 3 * r * r) - b * (1 + r)),
        "d": 1.05 * a1 / (2 + b) * (math.sqrt(2 * b * (1 + b) + 4 * b * (2 + b) * my / (fh1 * d * t1 * t1)) - b),
        "e": 1.05 * fh1 * t2 * d / (1 + 2 * b) * (math.sqrt(2 * b * b * (1 + b) + 4 * b * (1 + 2 * b) * my
                                                            / (fh1 * d * t2 * t2)) - b),
        "f": 1.15 * math.sqrt(2 * b / (1 + b)) * math.sqrt(2 * my * fh1 * d),
    }
    out = {k: v + (min(rope, ROPE_CAP * v) if k in "cdef" else 0.0) for k, v in modes.items()}
    mode = min(out, key=out.get)
    return out[mode], mode


def withdrawal(d: float, t_pen: float, t_head: float, rho_point: float, rho_head: float | None = None,
               end_grain: bool = False) -> float:
    """A smooth nail's characteristic withdrawal capacity F_ax,Rk (N): its point `t_pen` into a member of density
    `rho_point`, its head through `t_head` of one of `rho_head` (kg/m3) (`EC5_WITHDRAWAL`); none in end grain or
    under 8d in."""
    if end_grain or t_pen < PENETRATION * d - 1e-9:
        return 0.0
    rho_head = rho_point if rho_head is None else rho_head
    f_ax = 20e-6 * rho_point ** 2 * min(1.0, t_pen / (4 * d) - 2)
    f_ax_head = 20e-6 * rho_head ** 2
    f_head = 70e-6 * rho_head ** 2
    return min(f_ax * d * t_pen, f_ax_head * d * t_head + f_head * (HEAD * d) ** 2)


def k_ef(spacing: float, predrill: bool) -> float:
    """Table 8.1's k_ef for nails `spacing` d apart along the grain, between its rows by straight lines
    (`EC5_LATERAL`): 1.0 from 14d, 0.85 at 10d, 0.7 at 7d, 0.5 at 4d (pre-drilled only; an unbored row closer than
    7d is outside the table: read as 0.7)."""
    pts = [(4.0, 0.5), (7.0, 0.7), (10.0, 0.85), (14.0, 1.0)]
    if spacing >= 14.0:
        return 1.0
    if spacing <= (4.0 if predrill else 7.0):
        return 0.5 if predrill else 0.7
    for (s0, k0), (s1, k1) in zip(pts, pts[1:]):
        if s0 <= spacing <= s1:
            return k0 + (k1 - k0) * (spacing - s0) / (s1 - s0)
    return 1.0


def n_ef(rows: list, k: float) -> float:
    """The effective number of nails in rows of `rows` nails each along the grain (`EC5_LATERAL`): sum n_i^k_ef."""
    return sum(n ** k for n in rows if n > 0)


def k_v(h: float, h_ef: float, x: float, i: float = 0.0, k_n: float = K_N_SOLID) -> float:
    """EN 1995-1-1 6.5.2's k_v (eq. 6.62) for a beam `h` mm deep notched to `h_ef` at its support, the notch's corner
    `x` mm from the reaction's line, its taper `i` (`EC5_NOTCH`): in (0, 1]."""
    a = h_ef / h
    if a >= 1.0 - 1e-12:
        return 1.0
    den = math.sqrt(h) * (math.sqrt(a * (1 - a)) + 0.8 * (x / h) * math.sqrt(1 / a - a * a))
    return min(1.0, k_n * (1 + 1.1 * i ** 1.5 / math.sqrt(h)) / den)


def racking_panel(f_f_rd: float, b: float, h: float, s: float) -> float:
    """One sheathed panel's racking design capacity F_i,v,Rd (N) (`EC5_RACKING` method A): its fasteners' lateral
    design capacity `f_f_rd` (N, the edge's 1.2 already applied) at spacing `s` along its edges, `b` wide and `h`
    high: F_f,Rd b c / s, c = 1 from b = h/2, else b / (h/2)."""
    b0 = h / 2
    c = 1.0 if b >= b0 else b / b0
    return f_f_rd * b * c / s
