"""The sheet-metal rules the sheet lints and the flat pattern read (`aicad.kernel.sheet_lints`,
`aicad.kernel.unfold`), each on its source: a part cut flat from one sheet (laser or punch), bent on a press brake
and formed (louvres) with a turret punch's tools. Every number is typical: a shop's own rules replace them, and the
project's `[sheet]` section is where its K-factor, its stock sheet and its brake go.

The figures are the ones the common sheet-metal design guides give. They were first written from memory of those
guides; on 2026-10-27 each was read against Machine Design's "Tips for making sheet-metal parts", Fictiv's sheet
metal specification, Protolabs' sheet-metal toolkit and Protocase's louvre page, and each Source's note says what
matched and where a guide differs. They stay `typical`: the guides differ, and a shop's own rules replace them.

Pure Python: never imports OCP or `aicad.kernel`."""
import math

from aicad.cards._core import Source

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
    """The K-factor of a bend: `[sheet] k_factor` when set, else DIN 6935's (`din_k_factor`)."""
    given = profile.sheet_k_factor
    return float(given) if given is not None else din_k_factor(r, t)


def developed(angle_deg: float, r: float, t: float, k: float) -> float:
    """A bend's developed length (its bend allowance): the neutral layer's arc, `angle·(r + k·t)`."""
    return math.radians(angle_deg) * (r + k * t)


def min_radius(material: str | None) -> float:
    """The least inside radius of `material`, in thicknesses (`MIN_RADIUS`, else `DEFAULT_RADIUS`)."""
    return MIN_RADIUS.get(material or "", DEFAULT_RADIUS)
