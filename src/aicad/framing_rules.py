"""The framing rules the framing kit's checks, the timber lints and the fab pack's `timber.md` read
(`aicad.kits.framing`, `aicad.kernel.framing`, `aicad.kernel.timber_lints`, `aicad.kernel.fab_timber`), each on its
source: the nails a builders' merchant sells, where a nail may go in a member (its penetration, its spacings and
distances), how deep a rafter's birdsmouth may cut, how far a beam may sag, and how a cut list lays pieces out on the
lengths sold. The sections, grades, stock lengths and bending strengths are the `timber` card's
(`aicad.cards.timber`).

EN 1995-1-1 (Eurocode 5) is sold, not read: its nail rules are the ones the design guides summarise, so each is
labelled `typical`, never quoted from the standard. A project's engineer replaces them.

Pure Python: never imports OCP or `aicad.kernel`."""
from aicad.cards._core import Source

EC5_NAILS = Source("EN 1995-1-1 (Eurocode 5) on nailed timber joints, as the design guides summarise it",
                   "8.3.1.2 and table 8.2: a smooth nail's pointside penetration at least 8d; with no pre-drilled hole "
                   "and a characteristic density up to 420kg/m3, spacings along the grain (5 + 5|cos a|)d (10d along "
                   "it), across it 5d, from a loaded end (10 + 5 cos a)d and an unloaded one 10d, from an unloaded "
                   "edge 5d; pre-drilled, (4 + |cos a|)d along, (3 + |sin a|)d across, 7d from an unloaded end and "
                   "3d from an unloaded edge; the member nailed through at least 7d thick, or (13d - 30)rho_k/400 if more; a smooth "
                   "nail in end grain carries no withdrawal load", "typical",
                   note="the standard is sold, not read: TRADA's and Structville's summaries give these figures")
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
ALONG = 10.0  # d: spacing along the grain of the member nailed through (`EC5_NAILS`, a = 0)
ACROSS = 5.0  # d: spacing across the grain
EDGE = 5.0  # d: from an unloaded edge (and from the patch's edges: the other member's edges)
END = 10.0  # d: from the end of the member nailed through
MIN_T = 7.0  # d: the member nailed through is at least this thick without pre-drilling
# pre-drilled (`EC5_NAILS`, table 8.2's pre-drilled column at a = 0): along (4 + |cos a|)d, across (3 + |sin a|)d, from
# an unloaded end 7d, from an unloaded edge 3d
ALONG_PRE, ACROSS_PRE, END_PRE, EDGE_PRE = 5.0, 3.0, 7.0, 3.0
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


def min_through(d: float, rho_k: float) -> float:
    """The least thickness (mm) of a member a nail of `d` goes through without a pre-drilled hole (`EC5_NAILS`)."""
    return max(MIN_T * d, (13 * d - 30) * rho_k / 400)


def lay_out(pieces: list, stock: list) -> list:
    """Lay `pieces` (lengths, mm) out on lengths of `stock` (mm, any order): first-fit decreasing, each piece and a
    `KERF` after it on a length whose ends lose `END_TRIM` each; a length is bought as the shortest that holds what
    it carries. `[(stock length, [pieces])]`; a piece longer than the longest stock is a length of its own, bought as
    None (it needs splicing or a longer section)."""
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
