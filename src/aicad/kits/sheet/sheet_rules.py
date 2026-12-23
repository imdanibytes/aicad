"""The sheet-metal rules the sheet lints and the flat pattern read (`aicad.kits.sheet.kernel.sheet_lints`,
`aicad.kits.sheet.kernel.unfold`), each on its source: a part cut flat from one sheet (laser or punch), bent on a press brake
and formed (louvres) with a turret punch's tools. Every number is typical: a shop's own rules replace them, and the
project's `[sheet]` section is where its K-factor, its stock sheet and its brake go.

The figures are the ones the common sheet-metal design guides give. They were first written from memory of those
guides; on 2026-10-27 each was read against Machine Design's "Tips for making sheet-metal parts", Fictiv's sheet
metal specification, Protolabs' sheet-metal toolkit and Protocase's louvre page, and each Source's note says what
matched and where a guide differs. They stay `typical`: the guides differ, and a shop's own rules replace them.

Pure Python: never imports OCP or `aicad.kernel`."""
import math

from aicad import materials as registry
from aicad.cards._core import Source
from aicad.core.grow_types import GrowRules
from aicad.errors import AicadError
from aicad.process import strengths_of

_MACHINE_DESIGN = "https://www.machinedesign.com/mechanical/tips-making-sheet-metal-parts"
_FICTIV = "https://blog.fictiv.com/specifications/sheet-metal"

DIN_6935 = Source("DIN 6935, Cold bending of flat rolled steel", "the correction factor k = 0.65 + 0.5 lg(r/s), for "
                  "r/s up to 5 (k = 1 above): the neutral layer lies k·s/2 from the inside face", "standard",
                  url="https://de.wikipedia.org/wiki/Biegeverk%C3%BCrzung",
                  note="a K-factor (the neutral layer's place as a share of the thickness) of k/2: 0.325 at r = s. "
                       "Read 2026-10-27 (de.wikipedia's Biegeverkürzung, after Tabellenbuch Metall, 44th ed., p. "
                       "319): k = 0.65 + 0.5 log10(r/t) on the scale 0 inside, 1 mid-thickness, 2 outside, the arc "
                       "(r + t k/2) pi alpha/180. It states no r/t range: the formula reaches 1 at r/t 5.0, where "
                       "this holds it, as HiCAD's DIN6935.DAT holds 1.0 from r/t 3.8 on (help.isdgroup.com)")
BEND_RADIUS = Source("the least inside bend radius, in thicknesses", "mild and galvanised steel 1t (0.5t is often "
                     "possible), stainless 1t, aluminium 5052 1t, 6061-T6 2.5t (it cracks tighter)", "typical",
                     url=_FICTIV,
                     note="read 2026-10-27: Machine Design: 'at least equal to the sheet's thickness'; Fictiv: cold "
                          "rolled steel 0.5t to 1t, stainless 304 1t to 2t, 5052 0.5t to 1t; 6061-T6's 2.5t is "
                          "in neither (Fictiv gives aluminium 1t to 2t): unread. A brake's tooling sets its own")
FLANGE_LENGTH = Source("the shortest flange a press brake bends", "4 x the thickness from the outside of the sheet "
                       "it bends from: a V-die opening of 8t, and the flange must reach past half of it", "typical",
                       url=_FICTIV,
                       note="the V-die rule of thumb (an opening of 6t to 12t, 8t for mild steel). Read 2026-10-27: "
                            "Fictiv's 'standard 4x thickness, absolute min 3x'; Protolabs' toolkit asks more, 3.5t + R "
                            "for galvanised sheet 0.024 to 0.050in thick (4.5t at r = t)")
HOLE_TO_BEND = Source("a hole's least distance from a bend", "2.5t + r from the bend's start to the hole's edge: "
                      "nearer, the hole stretches oval as the sheet bends", "typical", url=_MACHINE_DESIGN,
                      note="read 2026-10-27: Machine Design and Fictiv both give 2.5t plus the bend radius")
HOLE_TO_EDGE = Source("a hole's least distance from the sheet's edge, and its least size", "2t from the edge; a "
                      "diameter (a slot's width) of at least t, the least a punch makes", "typical",
                      url=_MACHINE_DESIGN,
                      note="read 2026-10-27: Machine Design and Fictiv both give 2t from an edge and a diameter of at "
                           "least t")
BEND_RELIEF = Source("a bend relief", "where a flange is narrower than its edge, a cut into the sheet at each end of "
                     "the bend, at least t wide and r + t deep, so the sheet beside the bend does not tear", "typical",
                     url=_MACHINE_DESIGN,
                     note="read 2026-10-27: Machine Design: at least t wide and longer than the bend radius; Fictiv: "
                          "t wide, 1.5t deep at least. r + t meets both")
LOUVRE = Source("a louvre's proportions and places", "its hood at most 5t high; its edge at least 3t from the sheet's "
                "edge and 3t + r from a bend", "typical",
                url="https://www.protocase.com/products/services/louvers/",
                note="the common guides' figures, which vary; aicad's choice where they differ. Read 2026-10-27: "
                     "Protocase's 2, 4 and 6in tools stand a louvre about 0.190in + t high and keep it 0.625in "
                     "(15.88mm) from an edge or a bend, far more than 3t: a shop's tool sets its own clearance")
STOCK = Source("stock sheet and press brake", "a 1250 x 2500mm sheet (EN 10131's medium size; 1000 x 2000 and 1500 x "
               "3000 are common too) and a 1250mm brake", "typical",
               note="the defaults of [sheet] sheet_size and brake_length: a shop's own go there")

# the least inside radius by material, in thicknesses (`BEND_RADIUS`); a material not listed takes `DEFAULT_RADIUS`
MIN_RADIUS = {"steel": 1.0, "stainless_316": 1.0, "aluminium_5052": 1.0, "aluminium_6061": 2.5, "brass": 1.0}
DEFAULT_RADIUS = 1.0
FLANGE_MIN = 4.0  # thicknesses: a flange's outside length from its parent sheet's far face, `FLANGE_LENGTH`
HOLE_BEND = 2.5  # thicknesses, plus the bend's radius, `HOLE_TO_BEND`
HOLE_EDGE = 2.0  # thicknesses, `HOLE_TO_EDGE`
HOLE_MIN = 1.0  # thicknesses: a hole's least diameter, `HOLE_TO_EDGE`
RELIEF_WIDTH = 1.0  # thicknesses: a relief's least width, `BEND_RELIEF` (its depth: r + t)
LOUVRE_HEIGHT = 5.0  # thicknesses, `LOUVRE`
LOUVRE_EDGE = 3.0  # thicknesses, `LOUVRE`
LOUVRE_BEND = 3.0  # thicknesses, plus the bend's radius, `LOUVRE`


def din_k_factor(r: float, t: float) -> float:
    """The K-factor DIN 6935 gives a bend of inside radius `r` in a sheet `t` thick: k/2, with k = 0.65 + 0.5·lg(r/t)
    (r/t up to 5, k = 1 beyond; `DIN_6935`), never under 0 (a radius far under the thickness)."""
    ratio = r / t
    k = 1.0 if ratio > 5 else 0.65 + 0.5 * math.log10(ratio) if ratio > 0 else 0.0
    return max(0.0, min(1.0, k)) / 2


def k_factor(r: float, t: float, profile) -> float:
    """The K-factor of a bend: 0 for a fold flattened shut (`HEM`: a crushed fold is no air bend, so the shop's own
    factor is not its), else `[sheet] k_factor` when set, else DIN 6935's (`din_k_factor`)."""
    if r <= HEM_CLOSED * t + 1e-9:
        return 0.0
    given = profile.settings("sheet").k_factor
    return float(given) if given is not None else din_k_factor(r, t)


def developed(angle_deg: float, r: float, t: float, k: float) -> float:
    """A bend's developed length (its bend allowance): the neutral layer's arc, `angle·(r + k·t)`."""
    return math.radians(angle_deg) * (r + k * t)


def min_radius(material: str | None) -> float:
    """The least inside radius of `material`, in thicknesses (`MIN_RADIUS`, else `DEFAULT_RADIUS`)."""
    return MIN_RADIUS.get(material or "", DEFAULT_RADIUS)


# --- round two (spec 2026-10-28) ----------------------------------------------------------------------------------

CORNER = Source("a closed corner's gap", "0.1mm to the sheet's thickness between a leg's run-on and the other leg: "
                "less and the second leg binds on the first as it is bent, more and the corner is open (a weld "
                "bridges up to about t)", "typical",
                note="the common guides' figure for a closed or overlapped corner (Protolabs' and SendCutSend's "
                     "design pages give 0.010 to 0.030in, 0.25 to 0.76mm); aicad's range, unread")
HEM = Source("a hem's least leg and gap", "the hem's leg at least 4t; an open hem's inside gap at least t (its inside "
             "diameter); a closed hem flattened flat (a crushed fold, its allowance K = 0)", "typical",
             note="the common guides' figures (Protolabs' toolkit: hem length 4t, open hem inside diameter at least "
                  "t), unread here")
EMBOSS = Source("an emboss's least sizes and places", "its height at most 3t; its base at least 3t from the sheet's "
                "edge and 3t + r from a bend", "typical",
                note="the common guides' figures for a stretched form (a die-set emboss draws the sheet thinner); "
                     "unread")
FLANGING = Source("the hole-flanging rule and its limit", "the pre-pierced hole d0 = D - 2(H - 0.43r - 0.72t), D the "
                  "collar's mean diameter, H its height from the far face, r its root radius; d0/D at least 0.65 in "
                  "mild steel from a punched hole, or the collar's rim splits", "typical",
                  note="the stamping handbooks' hole-flanging formula and limiting flanging coefficient (0.5 to 0.7 "
                       "by material and the hole's edge); aicad's 0.65, unread")
PUNCHES_SRC = Source("press-brake punches and dies", "a straight punch (a 60deg nose, 26mm wide, 100mm high: bends "
                     "to 120deg) and a gooseneck (a 60deg nose on a 40mm stem, an 18mm deep throat "
                     "behind its tip from 40 to 90mm up, its back clear of a leg at 45deg); a die block 60 x 60mm with a V of 8t "
                     "(at least 6mm), the ram 60mm wide over the punch, the bed 120mm wide under the die", "typical",
                     note="the shapes of a European-style (Promecam) punch range, sized from memory of the makers' "
                          "catalogues (Wila, Trumpf, Amada), unread: a shop's tooling list replaces them ([sheet] "
                          "tooling names which punches it has)")
BEND_FORCE = Source("air bending force", "F = 1.33 · Rm · L · t² / V, Rm the sheet's tensile strength, L the bend's "
                    "length, V the die's opening", "typical",
                    note="the press-brake makers' air-bending rule of thumb (the constant 1.33 for V = 8t); "
                         "unread here")
# a registered material's tensile strength is its `ultimate_strength` (`aicad.materials`, roadmap 4.0: steel 400,
# stainless_316 515, aluminium_6061 310, brass 330); UTS holds the sheet grades the registry does not name
UTS = {"aluminium_5052": 230.0}
UTS_SRC = Source("sheets' tensile strength", "5052-H32 230 N/mm²; a registered material's own ultimate strength",
                 "typical", note="5052-H32's: a mid-range figure of its EN window; unread")
DEFAULT_UTS = 400.0
CORNER_GAP = (0.1, 1.0)  # mm, and thicknesses: a closed corner's gap, `CORNER`
HEM_LEG = 4.0  # thicknesses, `HEM`
HEM_CLOSED = 0.05  # thicknesses: a closed hem's inside radius as modelled
HEM_GAP = 1.0  # thicknesses: an open hem's least inside gap, `HEM`
EMBOSS_HEIGHT = 3.0  # thicknesses, `EMBOSS`
EMBOSS_EDGE = 3.0  # thicknesses, `EMBOSS`
EMBOSS_BEND = 3.0  # thicknesses, plus the bend's radius, `EMBOSS`
FLANGING_MIN = 0.65  # d0 / D, `FLANGING`
NEST_GAP = 5.0  # mm: nested parts apart and from the sheet's edge (`[sheet] nest_gap`'s default)


def pre_pierce(big_d: float, big_h: float, t: float, r: float) -> float:
    """The pre-pierced hole of a collar of mean diameter `big_d`, `big_h` from the far face, of root radius `r` in a
    sheet `t` thick: `D - 2(H - 0.43r - 0.72t)` (`FLANGING`)."""
    return big_d - 2 * (big_h - 0.43 * r - 0.72 * t)


def uts(material: str | None) -> float:
    """`material`'s tensile strength in N/mm²: its `ultimate_strength` (`aicad.materials`), else `UTS`'s, else
    `DEFAULT_UTS`."""
    found = registry.value(material, "ultimate_strength")
    if found is not None and found.number is not None:
        return float(found.number)
    return UTS.get(material or "", DEFAULT_UTS)


def die_v(t: float) -> float:
    """The die's V opening for sheet `t` thick: 8t, at least 6mm (`PUNCHES_SRC`)."""
    return max(8 * t, 6.0)


def bend_force(length: float, t: float, material: str | None) -> float:
    """The air-bending force in N of a bend `length` long in sheet `t` thick (`BEND_FORCE`)."""
    return 1.33 * uts(material) * length * t * t / die_v(t)


# the punches' sections, (s across, h up from the tip) in mm, the tip at (0, 0); `PUNCHES_SRC`
PUNCHES = {
    "straight": ((0.0, 0.0), (13.0, 22.52), (13.0, 100.0), (-13.0, 100.0), (-13.0, 22.52)),
    "gooseneck": ((0.0, 0.0), (5.77, 10.0), (5.77, 40.0), (-18.0, 40.0), (-18.0, 90.0), (13.0, 90.0), (13.0, 100.0),
                  (-40.0, 100.0), (-40.0, 69.28)),
}
PUNCH_NAMES = tuple(PUNCHES)
PUNCH_HEIGHT = 100.0  # mm, the punches' (the ram's face over the tip)
RAM_WIDTH = 60.0
DIE = (60.0, 60.0)  # mm: the die block's width and height
BED_WIDTH = 120.0


# --- a grown sheet part's rules (grown bodies spec §5a: `Process.grow`) ----------------------------------------------


def grow_rules(part, profile, plane):
    """The sheet process's `Process.grow`: a grown sheet part's `GrowRules`, its outline cut flat (the bends come
    later). The plane is the sheet's and the body's thickness the sheet's (needed: `bad-feature-args` without it).
    Members no narrower than `HOLE_EDGE` thicknesses (a cut-out's least distance from an edge, `HOLE_TO_EDGE`: the web
    between two cut-outs, or a cut-out and the edge); openings no narrower than `HOLE_MIN` (a hole's least size); sharp
    corners (a laser's or punch's corner is the kerf's, under a tenth of a millimetre); no taper; closed openings free.
    Allowables from the material (`aicad.process.strengths_of`)."""
    t = plane.thickness
    if not t or t <= 0:
        raise AicadError(f"{part.path} is a sheet part grown with no thickness: its rules are in thicknesses (a web "
                         f"{HOLE_EDGE:g}t, an opening {HOLE_MIN:g}t)", code="bad-feature-args", path=part.path)
    tension, compression, modulus = strengths_of(part, profile)
    return GrowRules(min_member=HOLE_EDGE * t, min_gap=HOLE_MIN * t, inside_r=0.0, outside_r=0.0, taper_deg=0.0,
                     hollows="free", tension=tension, compression=compression, modulus=modulus)


def grow_text() -> str:
    """`aicad help grow_sheet` (MCP aicad://reference/grow_sheet): what the sheet process does to a grown body."""
    return "\n".join([
        "A grown sheet part (process = \"sheet\"): its outline cut flat, in the sheet's plane (aicad help grow)",
        "",
        "  thickness              the sheet's, and needed: the rules are in thicknesses (bad-feature-args without)",
        f"  least member           {HOLE_EDGE:g} thicknesses (a cut-out's least distance from an edge: the web between",
        "                         two cut-outs, or a cut-out and the edge)",
        f"  least gap              {HOLE_MIN:g} thickness (a hole's least size)",
        "  corners                sharp (a laser's or a punch's corner is the kerf's)",
        "  taper                  none",
        "  hollows                free",
        "  allowables             the material's (aicad.process.strengths_of)",
        "  section                flat",
        "",
        "The bends come later: a grown sheet part is its flat outline.",
    ])
