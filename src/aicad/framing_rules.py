"""The framing rules the framing kit's checks, the timber lints and the fab pack's `timber.md` read
(`aicad.kits.framing`, `aicad.kernel.framing`, `aicad.kernel.timber_lints`, `aicad.kernel.fab_timber`), each on its
source: the nails a builders' merchant sells, where a nail may go in a member (its penetration, its spacings and
distances), how deep a rafter's birdsmouth may cut, how far a beam may sag, and how a cut list lays pieces out on the
lengths sold. The sections, grades, stock lengths and bending strengths are the `timber` card's
(`aicad.cards.timber`).

EN 1995-1-1 (Eurocode 5) is sold, not read: its nail rules are the ones the design guides summarise, so each is
labelled `typical`, never quoted from the standard. A project's engineer replaces them.

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass

from aicad.cards._core import Source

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
              "about 30deg to the face: about two thirds of it in the second member", "typical",
              note="carpentry practice; aicad reads its pointside penetration as two thirds of its length")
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
SKEW_IN = 2.0 / 3.0  # of its length: a skew nail's pointside penetration (`SKEW`)
# characteristic densities (kg/m3) by strength class (the timber card's C16, Polarlog; C24 350), for MIN_T's second
# figure; a member of no listed class reads 350
RHO_K = {"C16": 310.0, "C24": 350.0}
RHO_K_DEFAULT = 350.0

NOTCH_MAX = 1.0 / 3.0  # of the depth: a birdsmouth's seat cut (`BIRDSMOUTH`)
SAG = 300.0  # span / this: the instantaneous deflection limit (`DEFLECTION`)

KERF = 3.0  # mm between pieces on one length (`CUT_LIST`)
END_TRIM = 5.0  # mm off each end of a length sold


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

def _dot(a, b) -> float:
    return sum(x * y for x, y in zip(a, b))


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
    if not poly:
        return 0
    ys = [p[1] for p in poly]
    lo, hi = min(ys), max(ys)
    count, j = 0, 0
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
            count += int(math.floor((max(xs) - min(xs)) / along + 1e-9)) + 1
        j += 1
    return count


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
                     "k_mod 1.1 / gamma_M 1.3 (EN 1995-1-1 for a connection under an instantaneous load)", "typical",
                     note="give the wind as the characteristic (EN 1991-1-4) net uplift pressure; from ASCE 7's "
                          "strength-level pressure, give 0.6W against an allowable load")

LBF = 4.448222  # N per pound-force
DEAD_RELIEF = 0.6  # of the dead load against uplift (`WIND_UPLIFT`)
GAMMA_W, GAMMA_G_FAV = 1.5, 0.9  # the wind's and the favourable dead load's factors against a characteristic capacity
K_MOD_WIND, GAMMA_M_CONN = 1.1, 1.3  # EN 1995-1-1 table 3.1 (instantaneous, service class 2) and 2.3 (connections)


@dataclass(frozen=True)
class Anchor:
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
    Anchor("H2.5A", "Simpson Strong-Tie H2.5A hurricane tie", ((95.0, 35.0), (55.0, 35.0)), 1.2,
           ("5 x N3.75x30 square twist", "5 x N3.75x30 square twist"), 2300.0, "allowable", H25A_UK, 60.0),
    Anchor("H2.5A-US", "Simpson Strong-Tie H2.5A hurricane tie (US)", ((95.0, 35.0), (55.0, 35.0)), 1.2,
           ("5 x 0.131 x 2-1/2in", "5 x 0.131 x 2-1/2in"), round(540 * LBF), "allowable", H25A_US, 60.0),
    Anchor("SSP", "Simpson Strong-Tie SSP stud plate tie", ((110.0, 35.0), (60.0, 35.0)), 1.2,
           ("4 x 0.148 x 3in", "1 x 0.148 x 3in"), round(400 * LBF), "allowable", SSP_US, 55.0),
    Anchor("SP1", "Simpson Strong-Tie SP1 stud-plate tie", ((80.0, 89.0), (50.0, 89.0)), 0.9,
           ("6 x 0.148 x 3in", "4 x 0.148 x 3in"), round(535 * LBF), "allowable", SP1_US, 90.0),
)}


def anchor(name: str) -> Anchor | None:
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


def anchor_resists(a: Anchor) -> float:
    """What one anchor `a` resists (N) against the load `uplift_load` gives for its basis."""
    return a.uplift if a.basis == "allowable" else K_MOD_WIND * a.uplift / GAMMA_M_CONN


def uplift_load(wind: float, dead: float, basis: str) -> float:
    """The net uplift (N, or N/mm) from `wind` and `dead` (the same units) that an anchor of `basis` is set
    against (`WIND_UPLIFT`)."""
    return wind - DEAD_RELIEF * dead if basis == "allowable" else GAMMA_W * wind - GAMMA_G_FAV * dead
