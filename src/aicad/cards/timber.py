"""The `timber` card: the stock a woodworker buys, at its actual sizes. Four spec constructors, each its own spec:

- `dimensional(size, standard="PS 20")`: US softwood lumber by its nominal size, `"2x4"` (1x2 to 1x12, 2x2 to 2x12,
  3x and 4x stock), dressed dry to PS 20's table 3: a 2x4 is 1-1/2 x 3-1/2in (38 x 89mm); for 2x to 4x stock,
  spruce-pine-fir No.2's allowable bending stress (the NDS supplement's table 4A, times its size factor);
- `metric(thickness, width)`: European structural timber by its EN 336 target size in mm, `metric(38, 89)` (the CLS,
  sawn and regularised sizes UK merchants stock), strength class C16 (EN 338);
- `plywood(thickness)`: a plywood sheet by its nominal thickness: mm for a European sheet (`plywood(18)`), a string of
  inches for a US panel, by its everyday name (`plywood("3/4")`, the 23/32 performance category) or its PS 1
  performance category (`plywood("23/32")`, `plywood("3/4 CAT")`);
- `osb(thickness)`: an OSB/3 sheet (EN 300's load-bearing board for humid conditions: a shed's floor, walls and roof)
  by its thickness in mm, `osb(18)`: an `OSB`, read as a plywood sheet is (its thickness across its largest faces).

    from aicad.cards import timber
    spec = timber.dimensional("2x4")
    self.rail = Extrude(spec.sketch(), 900 * mm)         # the section, width along u, thickness along v
    self.follows(spec, board=self)

`board` is the board itself, a part. Its sizes are measured along its own axes (`Measure.flat_axes`: the normal of its
largest set of flat faces, the next set's, and the line square to both) with `Measure.span`, so a board turned in an
assembly, a leg whose ends are cut at a splay, a knee brace cut at 45deg and an offcut shorter than it is wide all
measure true. The `section`
rule asks that two of those three sizes be the stock's actual thickness and width, within a modelling tolerance (a
block t x w x L is that stock whichever way its grain runs), and says so when a board is drawn at its nominal size
(2 x 4in) instead. A plywood part's thickness is its size along its largest flat faces' normal, whatever its outline
(a disc too).

Every value is sourced; where each comes from, and which values the research corrected, is in
`docs/superpowers/research/cards/timber.md`. Bending is checked two ways, by each family's own code:
`Dimensional.fb` is the NDS allowable stress (table 4A's Fb times the size factor CF): compare it with the stress under
the unfactored load, normal load duration, dry service. `Metric.fm_d` is EN 1995-1-1's design strength for
medium-term loads in service class 1 or 2: compare it with the stress under factored loads. `spec.stock_lengths` lists
the lengths the stock is sold in, for the cut list.

Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass
from fractions import Fraction
from typing import ClassVar

from aicad.cards import (Card, CardError, Convention, Outcome, Role, Rule, Source, Sourced, Spec, register_card,
                         rule, sourced)
from aicad.cards._core import by_text, plain, whole
from aicad.cards._geometry import mm_text
from aicad.core.sketch import Sketch
from aicad.core.units import Quantity, inch, mm

register_card(Card(
    name="timber",
    title="Timber stock: US dimensional lumber (PS 20), European structural sections (EN 336), plywood, OSB",
    summary="The actual sections of the stock a woodworker buys: a 2x4 is 1.5 x 3.5in (38 x 89mm, PS 20), EN 336's "
            "sizes (CLS 38 x 89mm and the sawn and regularised ones), plywood's actual thicknesses (3/4in is 23/32in), "
            "OSB/3's; "
            "SPF No.2's and C16's bending design values; stock lengths for the cut list; a beam bearing on wood, not "
            "on bolts in shear; bracing in both planes; a pinned hardwood dowel for a handle; the tipping force.",
    keywords=("dimensional lumber", "lumber", "2x2", "2x3", "2x4", "2x6", "2x8", "2x10", "2x12", "1x2", "1x3", "1x4",
              "1x6", "1x8", "1x10", "1x12", "4x4", "PS 20", "PS 1", "EN 336", "EN 338", "CLS", "C16", "C24", "SPF",
              "spruce-pine-fir", "timber", "plywood", "stud", "OSB", "OSB/3"),
    specs=("dimensional", "metric", "plywood", "osb"),
    module="aicad.cards.timber",
))

# generic words: found by `aicad catalog`, never a `card-available` hint on their own (most woodwork names plywood or
# timber in passing; a stud is also a fastener; a bare stock size is also a Gridfinity bin's units, a battery holder's
# layout or a brick's studs: "lumber", "dimensional lumber", "PS 20" and "EN 336" carry the card)
_STOCK = ("2x2", "2x3", "2x4", "2x6", "2x8", "2x10", "2x12", "1x2", "1x3", "1x4", "1x6", "1x8", "1x10", "1x12", "4x4")
WEAK_KEYWORDS = ("timber", "plywood", "OSB", "stud", "CLS", "C16", "C24", "SPF", "PS 1", *_STOCK)
# strong compounds for the `card-available` hint alone (too many for the card's keywords): a stock size beside a wood
# word ("2x4 legs", "4x4 post"), or its plural ("2x4s"), which no Gridfinity bin, battery holder or brick uses
_WOOD_WORDS = ("lumber", "timber", "stud", "studs", "board", "boards", "leg", "legs", "post", "posts")
HINT_KEYWORDS = (*(f"{size} {word}" for size in _STOCK for word in _WOOD_WORDS), *(f"{size}s" for size in _STOCK))

# --- sources (docs/superpowers/research/cards/timber.md, read 2026-10-06) ------------------------------------------

PS20 = Source("NIST, Voluntary Product Standard PS 20-25, American Softwood Lumber Standard", "table 3, nominal and "
              "minimum-dressed sizes of boards, dimension and timbers (dry)", "standard",
              url="https://www.nist.gov/system/files/documents/2024/12/11/PS%2020-25%20Final.pdf")
SFPA_LENGTHS = Source("Southern Forest Products Association, Specification Guidelines", "standard lengths", "maker",
                      url="https://www.southernpine.com/resources/specifying-southern-pine-lumber/"
                          "specification-guidelines/",
                      note="PS 20-25 5.3.1 leaves lengths, in 1 or 2ft multiples, to the grading rules")
_NDS_URL = ("https://awc.org/wp-content/uploads/2026/08/AWC_NDS2024-Supplement_20240719_Chapter-4-Reference-Design-"
            "Values_Website-1.pdf")
NDS_4A = Source("AWC, NDS Supplement (2024), Design Values for Wood Construction", "table 4A, Spruce-Pine-Fir, No.1/"
                "No.2: Fb 875psi, E 1,400,000psi", "standard", url=_NDS_URL)
NDS_CF = Source("AWC, NDS Supplement (2024), Design Values for Wood Construction", "table 4A adjustment factors, size "
                "factor CF for Fb (No.1, No.2, No.3)", "standard", url=_NDS_URL)
POLARLOG = Source("Polarlog, C24 timber: strength classes and grading (after EN 338)", "C16: fm,k 16N/mm2, "
                  "E0,mean 8kN/mm2, density 310kg/m3", "maker",
                  url="https://www.polarlog.fi/en-gb/knowledge-base/c24-timber-strength-classes-grading",
                  note="EN 338 is sold, not read; TDUK (formerly TRADA) and Roy Mech give the same values")
EC5 = Source("Roy Mech, Timber (after EN 1995-1-1)", "kmod for solid timber (medium-term, service class 1 and 2: "
             "0.8), gamma_M 1.3, kh = (150/h)^0.2 at most 1.3", "public",
             url="https://roymech.org/Related/Construction/Timber",
             note="EN 1995-1-1 is sold, not read; Structville (citing the UK National Annex) gives the same factors")
STRUCTVILLE = Source("Structville, Design of Timber Beams (to EC5 and the UK National Annexes)", "3, partial safety "
                     "factors: permanent actions 1.35, variable 1.5 (UK NA to BS EN 1990, table NA.A1.2(B)); gamma_M "
                     "1.3 (UK NA to EC5, table NA.3); 5, kmod 0.8 (EC5 table 3.1)", "public",
                     url="https://structville.com/2020/04/structural-design-of-timber-beams.html",
                     note="EN 1990 and EN 1995-1-1 are sold, not read")
TIMBERLINK = Source("Timberlink, strength graded kiln dried carcassing (C24, regularised)", "sizes 47 x 75 to "
                    "47 x 300mm, 75 x 100 to 75 x 225mm; lengths 1.8 to 7.2m in 0.6m steps", "maker",
                    url="https://www.timberlink.co.uk/timber-sheet-materials/sawn-timber/building-carcassing-timber/"
                        "strength-graded-kiln-dried-joists")
JEWSON = Source("Jewson, carcassing timber", "regularised finished sizes 45 x 45 to 45 x 220mm", "maker",
                url="https://www.jewson.co.uk/timber/sawn-carcassing-timber/carcassing-timber")
CLS_MERCHANTS = Source("UK merchants' CLS stud timber (Timberonline; Screwfix and MKM listings)", "CLS 38 x 63, "
                       "38 x 89 and 38 x 140mm", "maker",
                       url="https://www.timberonline.co.uk/collections/stud-wall-timber")
UK_STOCK = Source("UK merchants' structural timber at EN 336 target sizes", "Timberlink's sawn carcassing, Jewson's "
                  "regularised sizes, Timberonline's and Screwfix's CLS", "maker",
                  url="https://www.timberlink.co.uk/timber-sheet-materials/sawn-timber/building-carcassing-timber/"
                      "strength-graded-kiln-dried-joists",
                  note="EN 336 sets the tolerances on a target size, not the sizes: the sizes are what merchants "
                       "stock (Edinburgh Napier's CWST lists the UK's customary ones, and PS 20's table 3 the CLS "
                       "widths)")
PS1 = Source("NIST, Voluntary Product Standard PS 1-22, Structural Plywood", "table 10, plywood thickness "
             "requirements by Performance Category; 5.4, the 1220 x 2440mm (48 x 96in) panel", "standard",
             url="https://www.nist.gov/document/ps-1-22-final-clean-10-02-2023")
APA = Source("APA, How to Read an APA Trademark Stamp", "Performance Category; a 3/4in panel is the 23/32 category, "
             "1/2in 15/32", "maker", url="https://www.apawood.org/guides-tools-training/how-to-read-an-apa-trademark-"
             "stamp/", note="RoyOMartin stamps the same categories for its everyday sizes")
RIGA_PLY = Source("Latvijas Finieris, Riga Ply birch plywood", "thicknesses 4 to 30mm; panel sizes 1220/1250 x "
                  "2440/2500mm", "maker", url="https://www.finieris.com/products/riga-ply/",
                  note="Koskisen's handbook and Metsä list the same thicknesses")
PLY_THICKNESS = Source("PS 1-22 table 10 (a US panel); Riga Ply's nominal thicknesses (a European birch sheet)",
                       "the panel's thickness", "standard",
                       url="https://www.nist.gov/document/ps-1-22-final-clean-10-02-2023",
                       note="and https://www.finieris.com/products/riga-ply/ (maker)")
OSB3 = Source("OSB/3 sheets as UK merchants sell them (EN 300's OSB/3: load-bearing, humid conditions)",
              "thicknesses 6, 8, 9, 11, 12, 15, 18, 22 and 25mm; square-edged sheets 2440 x 1220mm", "typical",
              note="West Fraser's SterlingOSB Zero and Kronospan's OSB/3 ranges as merchants list them (Jewson, "
                   "Travis Perkins), remembered: the cloud environment could not open them. A T&G flooring board "
                   "(2397 x 597mm, 18 and 22mm) is another product: give its size in [board] sheets")
MODEL_TOL = Source("the makers' own tolerances on the stock's size", "EN 336 T2 +/-1mm (planed, up to 100mm); "
                   "EN 315 sanded plywood about +/-0.7mm at 18mm; PS 1-22 table 10, sanded +/-1/64in", "typical",
                   note="half a millimetre: inside every one, so a section drawn at its actual size passes and one "
                        "drawn at its nominal size (a 2x4 at 2 x 4in, 51 x 102mm) fails")
E1_SAWHORSE = Source("aicad 1e research, the sawhorse reference", "must-haves actual-2x4, top-bears, braced, "
                     "load-stated, pair-and-cuts", "typical",
                     note="evals/tasks/fresh/sawhorse/reference.md (Canadian Woodworking, Fine Woodworking, AWC NDS); "
                          "AWC DCA 6 (a beam bears on its post through a notch or a cap, not side-fastened alone, as "
                          "Pittdes' summary gives it); Woodsmith, Making Your Own Cutting Diagrams")
E1_TOTE = Source("aicad 1e research, the tool tote reference", "must-have handle", "typical",
                 note="evals/tasks/fresh/tool_tote/reference.md; 30 Minute Woodshop's tote (a 1in dowel glued and "
                      "pinned with a brad), Crafted Workshop's (a 1in hardwood dowel)")
STATICS = Source("Baker and Haynes, Engineering Statics: Open and Interactive", "9.2, slipping vs. tipping", "public",
                 url="https://engineeringstatics.org/Chapter_09-slipping-vs--tipping.html",
                 note="the tipping force from moments about the tipping edge: no standard or maker states it")

# the values whose only source is a public summary (the meta-test's `PUBLIC_ONLY`): fields, rule and convention ids
# (Metric's `bending` convention rests on EN 1995-1-1 through Roy Mech; Dimensional's on the NDS itself)
PUBLIC_ONLY = frozenset({"fm_d", "kh_depth", "tipping", "bending"})

# --- values, one per line ----------------------------------------------------------------------------------------

_PSI = 0.006894757293168  # MPa in one psi

# PS 20's dry dressed sizes (in), by nominal size: thicknesses 1 to 4, widths 2 to 12
DRESSED = {
    1: sourced(0.75 * inch, PS20),          # a board: 1in nominal is 3/4in
    2: sourced(1.5 * inch, PS20),           # 38mm
    3: sourced(2.5 * inch, PS20),
    4: sourced(3.5 * inch, PS20),           # 89mm
    5: sourced(4.5 * inch, PS20),           # 114mm (a width)
    6: sourced(5.5 * inch, PS20),           # 140mm
    8: sourced(7.25 * inch, PS20),          # 184mm
    10: sourced(9.25 * inch, PS20),         # 235mm
    12: sourced(11.25 * inch, PS20),        # 286mm
}
LUMBER_MIN = sourced(8 * 12 * inch, SFPA_LENGTHS)   # stock lengths from 8ft ...
LUMBER_MAX = sourced(20 * 12 * inch, SFPA_LENGTHS)  # ... to 20ft ...
LUMBER_STEP = sourced(2 * 12 * inch, SFPA_LENGTHS)  # ... in 2ft steps
FB_SPF2 = sourced(Quantity(round(875 * _PSI, 4), "stress"), NDS_4A)  # SPF No.1/No.2, Fb 875psi: 6.03MPa
E_SPF2 = sourced(Quantity(round(1_400_000 * _PSI, 1), "stress"), NDS_4A)  # E 1,400,000psi: 9653MPa
# table 4A's size factor CF on Fb, by nominal thickness (2 and 3in share a column) and width
_CF = {2: {2: 1.5, 3: 1.5, 4: 1.5, 5: 1.4, 6: 1.3, 8: 1.2, 10: 1.1, 12: 1.0},
       4: {4: 1.5, 5: 1.4, 6: 1.3, 8: 1.3, 10: 1.2, 12: 1.1}}
FB_SIZED = {(t, w): sourced(Quantity(round(FB_SPF2.value * cf, 4), "stress"), NDS_CF)
            for t in (2, 3, 4) for w, cf in _CF[4 if t == 4 else 2].items() if w >= t}
FM_K_C16 = sourced(Quantity(16, "stress"), POLARLOG)      # C16's characteristic bending strength (its name)
E_C16 = sourced(Quantity(8000, "stress"), POLARLOG)       # its mean modulus, 8kN/mm2
KMOD = 0.8      # EN 1995-1-1 table 3.1, solid timber, medium-term, service class 1 or 2 (`EC5`)
GAMMA_M = 1.3   # the UK National Annex's partial factor for solid timber (`EC5`)
KH_DEPTH = sourced(150 * mm, EC5)  # kh = (150/h)^0.2 for a depth h under this ...
KH_MAX = 1.3    # ... at most this (`EC5`)
GAMMA_G = 1.35  # the ULS partial factor on permanent actions (UK NA to BS EN 1990 table NA.A1.2(B), `STRUCTVILLE`)
GAMMA_Q = 1.5   # ... on variable (imposed) actions
METRIC_MIN = sourced(1800 * mm, TIMBERLINK)  # stock lengths from 1.8m ...
METRIC_MAX = sourced(7200 * mm, TIMBERLINK)  # ... to 7.2m ...
METRIC_STEP = sourced(600 * mm, TIMBERLINK)  # ... in 0.6m steps
SECTION_TOL = sourced(0.5 * mm, MODEL_TOL, typical=True)  # a section drawn within this of the stock's actual size
# EN 336 target sizes (thickness, width) in mm, and where each family is stocked
METRIC_SIZES = {
    **{(38, w): CLS_MERCHANTS for w in (63, 89, 140)},          # CLS, planed, rounded arrises
    **{(38, w): PS20 for w in (114, 184, 235)},                  # CLS's other widths: PS 20's 2x5, 2x8, 2x10
    **{(47, w): TIMBERLINK for w in (75, 100, 125, 150, 175, 200, 225, 250, 300)},  # sawn carcassing
    **{(75, w): TIMBERLINK for w in (100, 150, 200, 225)},
    **{(45, w): JEWSON for w in (45, 70, 95, 120, 145, 170, 195, 220)},  # regularised (47mm sawn, machined)
}
# US plywood: PS 1-22's Performance Categories (table 10), each panel's nominal thickness, in inches
US_CATEGORIES = ("1/4", "5/16", "11/32", "3/8", "7/16", "15/32", "1/2", "9/16", "19/32", "5/8", "11/16", "23/32", "3/4",
                 "13/16", "7/8", "1", "1-1/8", "1-1/4")
US_PLY = {c: sourced(Quantity(round(float(sum(Fraction(x) for x in c.split("-"))) * 25.4, 6), "length"), PS1)
          for c in US_CATEGORIES}
EVERYDAY = {"1/4": "1/4", "3/8": "11/32", "1/2": "15/32", "5/8": "19/32", "3/4": "23/32"}  # (`APA`)
EU_PLY = {t: sourced(t * mm, RIGA_PLY) for t in (4, 6.5, 9, 12, 15, 18, 21, 24, 27, 30)}  # birch, sanded
US_SHEET_W = sourced(48 * inch, PS1)       # 4 x 8ft
US_SHEET_L = sourced(96 * inch, PS1)
EU_SHEET_W = sourced(1220 * mm, RIGA_PLY)  # 1220 x 2440mm (also 1250 x 2500 and 1525 x 1525 birch)
EU_SHEET_L = sourced(2440 * mm, RIGA_PLY)
OSB_T = {t: sourced(t * mm, OSB3) for t in (6, 8, 9, 11, 12, 15, 18, 22, 25)}  # OSB/3, nominal = actual
OSB_SHEET_W = sourced(1220 * mm, OSB3)
OSB_SHEET_L = sourced(2440 * mm, OSB3)

_NOMINAL_TOL = 1.0  # mm: a size this close to the nominal size (2 x 4in, 3/4in) is drawn at it, and the message says so


def _feet(q: Quantity) -> str:
    return f"{q.value / 304.8:g}ft"


# --- rules ---------------------------------------------------------------------------------------------------------

def _sizes(m) -> list[float] | str:
    """The board's sizes (mm) along its flat axes, the first its largest flat faces' normal; or why it has none."""
    try:
        axes = m.flat_axes("board")
    except CardError as err:
        if err.code != "not-measurable":
            raise
        return f"no size: {err.message}"
    return [m.span("board", a)[1].value - m.span("board", a)[0].value for a in axes]


def _board_section(m, spec) -> Outcome:
    """Two of the board's three sizes along its flat axes are the stock's actual thickness and width, each within
    `tolerance` (the third is its length, whichever way its grain runs); drawn at the nominal size, it says so."""
    w, t, tol = spec.width.value, spec.thickness.value, spec.tolerance.value
    want = f"{by_text(spec.width, spec.thickness)} +/- {spec.tolerance} (the {spec.label}'s actual section)"
    sizes = _sizes(m)
    if isinstance(sizes, str):
        return Outcome(False, sizes, want)
    if len(sizes) < 3:
        return Outcome(False, f"{mm_text(sizes[0])} thick, but one set of flat faces only (a disc or a dowel): no "
                       "width to measure", want)
    shown = " x ".join(mm_text(x) for x in sorted(sizes, reverse=True))
    for i, thin in enumerate(sizes):
        for j, wide in enumerate(sizes):
            if i != j and abs(thin - t) <= tol + 1e-9 and abs(wide - w) <= tol + 1e-9:
                length = sizes[3 - i - j]
                return Outcome(True, f"{mm_text(wide)} x {mm_text(thin)}, {mm_text(length)} long", want)
    measured = shown
    nominal = getattr(spec, "nominal_size", None)
    if nominal is not None and any(abs(a - nominal[0].value) <= _NOMINAL_TOL for a in sizes) and any(
            abs(a - nominal[1].value) <= _NOMINAL_TOL for a in sizes):
        actual = by_text(spec.width, spec.thickness)
        measured += f": the nominal {spec.label}, not its actual size (PS 20 dresses it to {actual})"
    return Outcome(False, measured, want)


_AXES = ("the board's three sizes along its own axes (square to its largest flat faces, square to the next largest "
         "set, and along both)")
_THIRD = "the third is its length, so a board laid flat or on edge, turned, or with angled ends (a brace) passes"


@rule("section", f"{_AXES}: two of them are PS 20's dry dressed thickness and width for its nominal size, within "
      f"{SECTION_TOL}; {_THIRD}", source=PS20, needs=("board",))
def dimensional_section(m, spec):
    return _board_section(m, spec)


@rule("section", f"{_AXES}: two of them are its EN 336 target thickness and width, within {SECTION_TOL}; {_THIRD}",
      source=UK_STOCK, needs=("board",))
def metric_section(m, spec):
    return _board_section(m, spec)


@rule("section", "the panel's thickness, across its largest flat faces, is the sheet's actual thickness, within "
      f"{SECTION_TOL}", source=PLY_THICKNESS, needs=("board",))
def plywood_section(m, spec):
    """The panel's size along its largest flat faces' normal (`Measure.flat_axes`' first): any outline, a disc too.
    A strip narrower than it is thick has its edges as its largest faces, so it reads its width as its thickness."""
    t, tol = spec.thickness.value, spec.tolerance.value
    want = f"{spec.thickness} +/- {spec.tolerance} thick (the {spec.label} sheet's actual thickness)"  # OSB's too
    sizes = _sizes(m)
    if isinstance(sizes, str):
        return Outcome(False, sizes, want)
    thick = sizes[0]
    measured = f"{mm_text(thick)} thick"
    ok = abs(thick - t) <= tol + 1e-9
    if not ok and spec.nominal_size is not None and abs(thick - spec.nominal_size.value) <= _NOMINAL_TOL:
        measured += f": the nominal {spec.nominal}, not the panel's actual {mm_text(t)}"
    return Outcome(ok, measured, want)


@rule("section", "the sheet's thickness, across its largest flat faces, is the OSB's thickness, within "
      f"{SECTION_TOL}", source=OSB3, needs=("board",))
def osb_section(m, spec):
    """As `plywood_section`: the sheet's size along its largest flat faces' normal, any outline."""
    return plywood_section.fn(m, spec)


# --- conventions ---------------------------------------------------------------------------------------------------

CUT_LIST = Convention("cut-list", "The docstring gives a cut list in stock lengths: each piece's length and count, "
                      f"laid out on boards of the lengths sold (spec.stock_lengths: {_feet(LUMBER_MIN)} to "
                      f"{_feet(LUMBER_MAX)} in {_feet(LUMBER_STEP)} steps), with a saw kerf and a little end trim on "
                      "each board, and how many boards to buy.", E1_SAWHORSE)
METRIC_CUT_LIST = Convention("cut-list", "The docstring gives a cut list in stock lengths: each piece's length and "
                             f"count, laid out on lengths sold ({METRIC_MIN.value / 1000:g} to "
                             f"{METRIC_MAX.value / 1000:g}m in {METRIC_STEP.value / 1000:g}m steps, "
                             "spec.stock_lengths), with a saw kerf and end trim on each, and how many to buy.",
                             E1_SAWHORSE)
SHEET_CUT_LIST = Convention("cut-list", "The docstring lays the plywood parts out on whole sheets (spec.sheet: "
                            f"{by_text(US_SHEET_W, US_SHEET_L)} for a US panel, {by_text(EU_SHEET_W, EU_SHEET_L)} "
                            "for a European one), the face grain along each part's length where it shows or bends, "
                            "and says how many sheets to buy.", E1_SAWHORSE)
BEARING = Convention("bearing", "A beam bears on wood: on a post's end, in a notch or housing, on a cleat, ledger or "
                     "the legs' tops, never hung on screws or bolts loaded in shear alone; the docstring traces the "
                     "load from the top to the floor through what bears.", E1_SAWHORSE)
BRACING = Convention("bracing", "A frame on legs is braced in both planes (a gusset or rail across each leg pair, "
                     "a stretcher or the beam tying the ends lengthwise), so it cannot rack either way.", E1_SAWHORSE)
HANDLE = Convention("handle", "A carried handle is a hardwood dowel (or a tenoned board) seated in both ends, glued "
                    "and pinned through each end so it cannot turn or pull out; its bending under the load with a "
                    "margin is worked out against a stated strength.", E1_TOTE)
TIPPING = Convention("tipping", "A free-standing object states the side force that tips it: its weight (with its "
                     "load) times half its base width at the foot it tips about, over the height the push acts at; "
                     "say what pushes it and the margin.", STATICS)
US_BENDING = Convention("bending", "A beam's bending is worked out by allowable stress: the unfactored load (normal "
                        "duration), the span, the section modulus of the board as it stands (on edge: thickness x "
                        "width^2 / 6), and the stress against spec.fb, SPF No.2's "
                        f"{FB_SPF2} times the size factor (a 2x4's {FB_SIZED[(2, 4)]}).", NDS_4A)
METRIC_BENDING = Convention("bending", "A beam's bending is worked out by EN 1995-1-1's limit states: the "
                            f"factored load (the UK National Annex's {GAMMA_G:g} x permanent plus {GAMMA_Q:g} x "
                            "imposed), the span, "
                            "the section modulus of the board as it stands (thickness x width^2 / 6), and the stress "
                            f"against spec.fm_d, C16's {FM_K_C16} with kmod {KMOD:g}, kh and gamma_M {GAMMA_M:g} "
                            "(medium-term, service class 1 or 2); never against the unfactored load.", STRUCTVILLE)


# --- the specs -----------------------------------------------------------------------------------------------------

def _stock(lo: Sourced, hi: Sourced, step: Sourced) -> tuple[Quantity, ...]:
    n = round((hi.value - lo.value) / step.value)
    return tuple(Quantity(round(lo.value + i * step.value, 6), "length") for i in range(n + 1))


@dataclass(frozen=True)
class Dimensional(Spec):
    """US dimensional lumber, `nominal` (`"2x4"`) dressed dry to PS 20 (`standard`): `thickness` x `width` actual,
    drawn within `tolerance`; sold `stock_min` to `stock_max` long in `stock_step` steps. For 2x to 4x stock, `fb` is
    spruce-pine-fir No.2's allowable bending stress at its size (`fb_ref`, table 4A's Fb, times the size factor) and
    `e` its modulus (None for 1x boards, which table 4A does not grade)."""

    card: ClassVar[str] = "timber"
    roles: ClassVar[tuple[Role, ...]] = (
        Role("board", "part", "the board itself (self, or an assembly's child), measured along its own axes: its "
                              "thickness square to its largest flat faces, its width square to the next largest set "
                              "(its edges), its length along both, however it lies or its ends are cut"),)
    rules: ClassVar[tuple[Rule, ...]] = (dimensional_section,)
    conventions: ClassVar[tuple[Convention, ...]] = (CUT_LIST, BEARING, BRACING, US_BENDING, HANDLE, TIPPING)

    nominal: str
    standard: str
    grade: str | None
    thickness: Sourced
    width: Sourced
    tolerance: Sourced
    stock_min: Sourced
    stock_max: Sourced
    stock_step: Sourced
    fb_ref: Sourced | None
    fb: Sourced | None
    e: Sourced | None

    @property
    def nominal_size(self) -> tuple[Quantity, Quantity]:
        """The nominal size, (width, thickness), in whole inches: what the section is not."""
        t, w = (int(n) for n in self.nominal.split("x"))
        return Quantity(w * 25.4, "length"), Quantity(t * 25.4, "length")

    @property
    def stock_lengths(self) -> tuple[Quantity, ...]:
        """The lengths the stock is sold in, shortest first: 8 to 20ft in 2ft steps."""
        return _stock(self.stock_min, self.stock_max, self.stock_step)

    def sketch(self) -> Sketch:
        """The section, `width` along u and `thickness` along v, about the middle: `Extrude(spec.sketch(), length)`."""
        return Sketch.rect(plain(self.width), plain(self.thickness))


@dataclass(frozen=True)
class Metric(Spec):
    """European structural timber at its EN 336 target size, `thickness` x `width` (mm), drawn within `tolerance`,
    strength class `grade` C16: `fm_k` its characteristic bending strength, `fm_d` its design strength for
    medium-term loads in service class 1 or 2 (kmod 0.8, the depth factor kh at its width, gamma_M 1.3), against
    factored loads; `e` its mean modulus; sold `stock_min` to `stock_max` long in `stock_step` steps."""

    card: ClassVar[str] = "timber"
    roles: ClassVar[tuple[Role, ...]] = Dimensional.roles
    rules: ClassVar[tuple[Rule, ...]] = (metric_section,)
    conventions: ClassVar[tuple[Convention, ...]] = (METRIC_CUT_LIST, BEARING, BRACING, METRIC_BENDING, HANDLE,
                                                     TIPPING)

    grade: str
    thickness: Sourced
    width: Sourced
    tolerance: Sourced
    stock_min: Sourced
    stock_max: Sourced
    stock_step: Sourced
    fm_k: Sourced
    kh_depth: Sourced
    fm_d: Sourced
    e: Sourced

    @property
    def stock_lengths(self) -> tuple[Quantity, ...]:
        """The lengths the stock is sold in, shortest first: 1.8 to 7.2m in 0.6m steps."""
        return _stock(self.stock_min, self.stock_max, self.stock_step)

    def sketch(self) -> Sketch:
        """The section, `width` along u and `thickness` along v, about the middle: `Extrude(spec.sketch(), length)`."""
        return Sketch.rect(plain(self.width), plain(self.thickness))


@dataclass(frozen=True)
class Plywood(Spec):
    """A plywood sheet, `nominal` thick by name: `thickness` actual (a US panel's PS 1 Performance Category, a European
    sheet's nominal mm), drawn within `tolerance`; sold as `sheet_w` x `sheet_l` sheets."""

    card: ClassVar[str] = "timber"
    roles: ClassVar[tuple[Role, ...]] = (
        Role("board", "part", "the plywood part itself (self, or an assembly's child): its thickness across its "
                              "largest flat faces"),)
    rules: ClassVar[tuple[Rule, ...]] = (plywood_section,)
    conventions: ClassVar[tuple[Convention, ...]] = (SHEET_CUT_LIST, BEARING, BRACING)

    nominal: str
    thickness: Sourced
    tolerance: Sourced
    sheet_w: Sourced
    sheet_l: Sourced

    @property
    def nominal_size(self) -> Quantity | None:
        """A US panel's everyday thickness (3/4in for the 23/32 category), which it is not; None for a European sheet
        or a panel named by its category."""
        if not self.nominal.endswith("in"):
            return None
        return Quantity(float(Fraction(self.nominal.removesuffix("in"))) * 25.4, "length")

    @property
    def sheet(self) -> tuple[Quantity, Quantity]:
        """The sheet the parts are cut from, (width, length)."""
        return plain(self.sheet_w), plain(self.sheet_l)


@dataclass(frozen=True)
class OSB(Plywood):
    """An OSB/3 sheet (oriented strand board, EN 300's load-bearing board for humid conditions), `nominal` thick (its
    actual thickness, `thickness`), drawn within `tolerance`; sold as `sheet_w` x `sheet_l` sheets. Read as a plywood
    sheet is: its thickness across its largest flat faces."""

    rules: ClassVar[tuple[Rule, ...]] = (osb_section,)
    conventions: ClassVar[tuple[Convention, ...]] = (BEARING, BRACING)


# --- the constructors ----------------------------------------------------------------------------------------------

DIMENSIONAL_SIZES = tuple(f"{t}x{w}" for t in (1, 2, 3, 4) for w in (2, 3, 4, 6, 8, 10, 12) if w >= t)


def dimensional(size: str = "2x4", standard: str = "PS 20") -> Dimensional:
    """US dimensional lumber by its nominal size, `"2x4"`: 1x2 to 1x12 boards, 2x2 to 2x12, 3x and 4x stock (4x4,
    4x6), dressed dry to PS 20 (`standard`, the only one carded). A 2x4 is 1-1/2 x 3-1/2in."""
    if standard != "PS 20":
        raise CardError(f"timber.dimensional({size!r}, standard={standard!r}): the card has PS 20's dry dressed sizes "
                        "(standard=\"PS 20\"); EN 336's metric sections are timber.metric(t, w)", code="unknown-spec")
    if not isinstance(size, str) or size.replace(" ", "").lower() not in DIMENSIONAL_SIZES:
        raise CardError(f"timber.dimensional({size!r}): a nominal size as \"2x4\": thickness 1, 2, 3 or 4 by width "
                        "2, 3, 4, 6, 8, 10 or 12 (in), the width at least the thickness", code="unknown-spec")
    nominal = size.replace(" ", "").lower()
    t, w = (int(n) for n in nominal.split("x"))
    graded = t >= 2
    return Dimensional(nominal, nominal=nominal, standard=standard, grade="SPF No.2" if graded else None,
                       thickness=DRESSED[t], width=DRESSED[w], tolerance=SECTION_TOL, stock_min=LUMBER_MIN,
                       stock_max=LUMBER_MAX, stock_step=LUMBER_STEP, fb_ref=FB_SPF2 if graded else None,
                       fb=FB_SIZED[(t, w)] if graded else None, e=E_SPF2 if graded else None)


def metric(thickness: int = 38, width: int = 89) -> Metric:
    """European structural timber by its EN 336 target size in mm, `metric(38, 89)`: CLS 38 x 63 to 38 x 235, sawn
    47 x 75 to 47 x 300 and 75 x 100 to 75 x 225, regularised 45 x 45 to 45 x 220; strength class C16."""
    t, w = whole(thickness), whole(width)
    if (t, w) not in METRIC_SIZES:
        stocked = ", ".join(f"{a} x {b}" for a, b in sorted(METRIC_SIZES))
        raise CardError(f"timber.metric({thickness!r}, {width!r}): EN 336 target sizes in whole mm, thickness then "
                        f"width, one of {stocked}", code="unknown-spec")
    where = METRIC_SIZES[(t, w)]
    kh = min((KH_DEPTH.value / w) ** 0.2, KH_MAX) if w < KH_DEPTH.value else 1.0
    fm_d = sourced(Quantity(round(KMOD * kh * FM_K_C16.value / GAMMA_M, 4), "stress"), EC5)
    return Metric(f"{t} x {w}mm C16", grade="C16", thickness=sourced(t * mm, where), width=sourced(w * mm, where),
                  tolerance=SECTION_TOL, stock_min=METRIC_MIN, stock_max=METRIC_MAX, stock_step=METRIC_STEP,
                  fm_k=FM_K_C16, kh_depth=KH_DEPTH, fm_d=fm_d, e=E_C16)


def _us_name(thickness: str) -> tuple[str, str] | None:
    """`(the name as labelled, its Performance Category)` for a US panel's name: an everyday one ("3/4", "3/4in": the
    23/32 category) or a PS 1 category ("23/32", "3/4 CAT", "23/32 PERF CAT"); None for neither."""
    name = " ".join(thickness.split()).removesuffix("in").strip()
    for suffix in (" PERF CAT", " CAT", " Category"):
        if name.upper().endswith(suffix.upper()):
            category = name[:-len(suffix)].strip()
            return (f"{category} CAT", category) if category in US_PLY else None
    if name in EVERYDAY:
        return f"{name}in", EVERYDAY[name]
    if name in US_PLY:
        return f"{name} CAT", name
    return None


def plywood(thickness: float | str = 18) -> Plywood:
    """A plywood sheet by its nominal thickness: mm for a European (birch) sheet, 4, 6.5, 9, 12, 15, 18, 21, 24, 27 or
    30; a string for a US panel, its everyday name ("1/4", "3/8", "1/2", "5/8" or "3/4": "3/4" is the 23/32
    category) or its PS 1 Performance Category ("23/32", "3/4 CAT", "1-1/8 PERF CAT")."""
    if isinstance(thickness, str):
        found = _us_name(thickness)
        if found is None:
            raise CardError(f"timber.plywood({thickness!r}): a US panel by its everyday name, one of "
                            f"{', '.join(repr(n) for n in EVERYDAY)}, or its PS 1 Performance Category, one of "
                            f"{', '.join(US_CATEGORIES)} (\"23/32\", \"3/4 CAT\"); a European sheet in mm, plywood(18)",
                            code="unknown-spec")
        label, category = found
        shown = label if label == f"{category} CAT" else f"{label} ({category} CAT)"
        return Plywood(shown, nominal=label, thickness=US_PLY[category], tolerance=SECTION_TOL, sheet_w=US_SHEET_W,
                       sheet_l=US_SHEET_L)
    t = thickness if isinstance(thickness, (int, float)) and not isinstance(thickness, bool) else None
    match = next((k for k in EU_PLY if t is not None and abs(k - t) < 1e-9), None)
    if match is None:
        raise CardError(f"timber.plywood({thickness!r}): a European sheet's nominal thickness in mm, one of "
                        f"{', '.join(f'{k:g}' for k in EU_PLY)}; a US panel by its name, plywood(\"3/4\")",
                        code="unknown-spec")
    return Plywood(f"{match:g}mm", nominal=f"{match:g}mm", thickness=EU_PLY[match], tolerance=SECTION_TOL,
                   sheet_w=EU_SHEET_W, sheet_l=EU_SHEET_L)


def osb(thickness: float = 18) -> OSB:
    """An OSB/3 sheet by its thickness in mm: 6, 8, 9, 11, 12, 15, 18, 22 or 25 (`OSB3`: a merchant's range), sold as
    2440 x 1220mm sheets."""
    t = thickness if isinstance(thickness, (int, float)) and not isinstance(thickness, bool) else None
    match = next((k for k in OSB_T if t is not None and abs(k - t) < 1e-9), None)
    if match is None:
        raise CardError(f"timber.osb({thickness!r}): an OSB/3 sheet's thickness in mm, one of "
                        f"{', '.join(f'{k:g}' for k in OSB_T)}", code="unknown-spec")
    return OSB(f"{match:g}mm OSB/3", nominal=f"{match:g}mm", thickness=OSB_T[match], tolerance=SECTION_TOL,
               sheet_w=OSB_SHEET_W, sheet_l=OSB_SHEET_L)


EXAMPLES = (dimensional("2x4"), dimensional("2x6"), dimensional("1x6"), dimensional("4x4"), metric(38, 89),
            metric(47, 150), plywood(18), plywood("3/4"), osb(18))
