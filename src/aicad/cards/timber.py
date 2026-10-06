"""The `timber` card: the stock a woodworker buys, at its actual sizes. Three spec constructors, each its own spec:

- `dimensional(size, standard="PS 20")`: US softwood lumber by its nominal size, `"2x4"` (1x2 to 1x12, 2x2 to 2x12,
  3x and 4x stock), dressed dry to PS 20's sizes: a 2x4 is 1-1/2 x 3-1/2in (38 x 89mm); for 2x to 4x stock,
  spruce-pine-fir No.2's bending design value (the NDS supplement's, as AWC's free span tables give it);
- `metric(thickness, width)`: European structural timber by its EN 336 target size in mm, `metric(38, 89)` (the CLS,
  sawn and regularised sizes UK merchants stock), strength class C16 (EN 338);
- `plywood(thickness)`: a plywood sheet by its nominal thickness: mm for a European sheet (`plywood(18)`), a string of
  inches for a US panel (`plywood("3/4")`, a 23/32in performance category).

    from aicad.cards import timber
    spec = timber.dimensional("2x4")
    self.rail = Extrude(spec.sketch(), 900 * mm)         # the section, width along u, thickness along v
    self.follows(spec, board=self)

`board` is the board itself, a part. Its section is measured square to its long axis (`Measure.long_axis`, the line
its broad faces and edges run along), as the smallest rectangle round the whole body seen along it
(`Measure.section`): a board turned in an assembly, or a leg whose ends are cut at a splay, still measures its true
section. The `section` rule asks that it be the stock's actual size within a modelling tolerance, and says so when a
board is drawn at its nominal size (2 x 4in) instead. A plywood part's section is its thickness alone (the section's
smaller side): a piece may be cut to any width.

Every value is sourced; where each comes from, and which values the research corrected, is in
`docs/superpowers/research/cards/timber.md`. `spec.fb` is the bending stress to check a beam against: for dimensional
lumber the NDS reference value times its size factor (allowable stress design: compare it with the stress under the
unfactored load, normal load duration, dry service); for C16 EN 1995-1-1's design value for medium-term loads in
service class 1 or 2 (compare it with the stress under factored loads). `spec.stock_lengths` lists the lengths the
stock is sold in, for the cut list.

Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass
from fractions import Fraction
from typing import ClassVar

from aicad.cards import (Card, CardError, Convention, Outcome, Role, Rule, Source, Sourced, Spec, register_card,
                         rule, sourced)
from aicad.cards._core import plain
from aicad.cards._geometry import mm_text
from aicad.core.sketch import Sketch
from aicad.core.units import Quantity, inch, mm

register_card(Card(
    name="timber",
    title="Timber stock: US dimensional lumber (PS 20), European structural sections (EN 336), plywood",
    summary="The actual sections of the stock a woodworker buys: a 2x4 is 1.5 x 3.5in (38 x 89mm, PS 20), EN 336's "
            "sizes (CLS 38 x 89mm and the sawn and regularised ones), plywood's actual thicknesses (3/4in is 23/32in); "
            "SPF No.2's and C16's bending design values; stock lengths for the cut list; a beam bearing on wood, not "
            "on bolts in shear; bracing in both planes; a pinned hardwood dowel for a handle; the tipping force.",
    keywords=("dimensional lumber", "lumber", "2x2", "2x3", "2x4", "2x6", "2x8", "2x10", "2x12", "1x2", "1x3", "1x4",
              "1x6", "1x8", "1x10", "1x12", "4x4", "PS 20", "PS 1", "EN 336", "EN 338", "CLS", "C16", "C24", "SPF",
              "spruce-pine-fir", "timber", "plywood", "stud"),
    specs=("dimensional", "metric", "plywood"),
    module="aicad.cards.timber",
))

# generic words: found by `aicad catalog`, never a `card-available` hint on their own (most woodwork names plywood or
# timber in passing; a stud is also a fastener)
WEAK_KEYWORDS = ("timber", "plywood", "stud", "CLS", "C16", "C24", "SPF", "PS 1")

# --- sources (docs/superpowers/research/cards/timber.md, read 2026-10-06) ------------------------------------------

_PS20_NOTE = ("NIST publishes PS 20 free (PS 20-25, its table 3 the minimum dressed sizes); its PDF's text could not "
              "be read here, so the sizes are taken from SFPA's table of them, which every other source agrees with")
SFPA_SIZES = Source("Southern Forest Products Association, Standard Sizing (after PS 20's table 3)",
                    "boards dressed, S4S, dry; dimension lumber dressed, S4S (dry)", "maker",
                    url="https://www.southernpine.com/resources/specifying-southern-pine-lumber/standard-sizing/",
                    note=_PS20_NOTE)
SFPA_LENGTHS = Source("Southern Forest Products Association, Specification Guidelines", "standard lengths", "maker",
                      url="https://www.southernpine.com/resources/specifying-southern-pine-lumber/"
                          "specification-guidelines/")
NLGA_FB = Source("NLGA Standard Grading Rules, section 16, U.S. lumber design values (the NDS supplement's table 4A)",
                 "paras 900 to 910: Spruce-Pine-Fir No.1/No.2, Fb 875psi, E 1,400,000psi", "maker",
                 url="https://nlga.org/wp-content/uploads/2016/02/NLGA-GR-2017-Section-16-U.S.-Lumber-Design-Values-"
                     "Paras.-900-910-pgs.-261-286.pdf",
                 note="AWC's own table 4A (its free view-only NDS supplement) could not be read here; the NLGA rules, "
                      "STRUCTURE magazine's SPF No.2 specification and CECalc's table give the same 875psi")
SIZE_FACTOR = Source("Hansen Pole Buildings, NDS Size Factor (Cf) for Lumber (NDS supplement, table 4A's adjustment "
                     "factors)", "Cf for Fb, 2in thick: 2x2 to 2x4 1.5, 2x6 1.3, 2x8 1.2, 2x10 1.1, 2x12 1.0",
                     "public", url="https://www.hansenpolebuildings.com/2024/02/nds-size-factor-cf-for-lumber/",
                     note="table 4A's footnote was not read: a public summary of it")
POLARLOG = Source("Polarlog, C24 timber: strength classes and grading (after EN 338)", "C16: fm,k 16N/mm2, "
                  "E0,mean 8kN/mm2, density 310kg/m3", "maker",
                  url="https://www.polarlog.fi/en-gb/knowledge-base/c24-timber-strength-classes-grading",
                  note="EN 338 is sold, not read; TDUK (formerly TRADA) and Roy Mech give the same values")
EC5 = Source("Roy Mech, Timber (after EN 1995-1-1)", "kmod for solid timber (medium-term, service class 1 and 2: "
             "0.8), gamma_M 1.3, kh = (150/h)^0.2 at most 1.3", "public",
             url="https://roymech.org/Related/Construction/Timber",
             note="EN 1995-1-1 is sold, not read; Structville (citing the UK National Annex) gives the same factors")
NAPIER = Source("Edinburgh Napier CWST (D. Ridley-Ellis), EN 336 and UK customary sizes (2016)", "tolerance "
                "classes T1 and T2; customary sizes; CLS and ALS", "public",
                url="https://blogs.napier.ac.uk/cwst/en336-customary-sizes/",
                note="EN 336:2013 and its UK National Annex are sold, not read; no merchant lists the 38 x 184 and "
                     "38 x 235mm CLS sizes")
TIMBERLINK = Source("Timberlink, strength graded kiln dried carcassing (C24, regularised)", "sizes 47 x 75 to "
                    "47 x 300mm, 75 x 100 to 75 x 225mm; lengths 1.8 to 7.2m in 0.6m steps", "maker",
                    url="https://www.timberlink.co.uk/timber-sheet-materials/sawn-timber/building-carcassing-timber/"
                        "strength-graded-kiln-dried-joists")
CLS_MERCHANTS = Source("UK merchants' CLS stud timber (Timberonline; Screwfix and MKM listings)", "CLS 38 x 63, "
                       "38 x 89 and 38 x 140mm", "maker",
                       url="https://www.timberonline.co.uk/collections/stud-wall-timber")
UK_STOCK = Source("UK merchants' structural timber at EN 336 target sizes", "Timberlink's sawn carcassing, Jewson's "
                  "regularised sizes, Timberonline's and Screwfix's CLS", "maker",
                  url="https://www.timberlink.co.uk/timber-sheet-materials/sawn-timber/building-carcassing-timber/"
                      "strength-graded-kiln-dried-joists",
                  note="EN 336 sets the tolerances on a target size, not the sizes: the sizes are what merchants "
                       "stock (Edinburgh Napier's CWST lists the UK's customary ones)")
APA = Source("APA, How to Read an APA Trademark Stamp; Plywood", "Performance Category; the nominal 48 x 96in panel",
             "maker", url="https://www.apawood.org/guides-tools-training/how-to-read-an-apa-trademark-stamp/")
ROYOMARTIN = Source("RoyOMartin, plywood products", "stamped Performance Categories: 1/4, 11/32, 15/32, 19/32 and "
                    "23/32 (sanded); 4 x 8ft panels", "maker", url="https://royomartin.com/rom_product_tags/plywood/")
RIGA_PLY = Source("Latvijas Finieris, Riga Ply birch plywood", "thicknesses 4 to 30mm; panel sizes 1220/1250 x "
                  "2440/2500mm", "maker", url="https://www.finieris.com/products/riga-ply/",
                  note="Koskisen's handbook and Metsä list the same thicknesses")
PLY_THICKNESS = Source("plywood makers' thicknesses", "RoyOMartin's Performance Categories (a US panel); Riga Ply's "
                       "nominal thicknesses (a European birch sheet)", "maker",
                       url="https://royomartin.com/rom_product_tags/plywood/",
                       note="and https://www.finieris.com/products/riga-ply/")
MODEL_TOL = Source("the makers' own tolerances on the stock's size", "EN 336 T2 +/-1mm (planed, up to 100mm); "
                   "EN 315 sanded plywood about +/-0.7mm at 18mm; PS 1 sanded +/-1/64in", "typical",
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
PUBLIC_ONLY = frozenset({"fb", "thickness", "width", "tipping"})

# --- values, one per line ----------------------------------------------------------------------------------------

_PSI = 0.006894757293168  # MPa in one psi

# PS 20's dry dressed sizes (in), by nominal size: thicknesses 1 to 4, widths 2 to 12
DRESSED = {
    1: sourced(0.75 * inch, SFPA_SIZES),          # a board: 1in nominal is 3/4in
    2: sourced(1.5 * inch, SFPA_SIZES),           # 38mm
    3: sourced(2.5 * inch, SFPA_SIZES),
    4: sourced(3.5 * inch, SFPA_SIZES),           # 89mm
    6: sourced(5.5 * inch, SFPA_SIZES),           # 140mm
    8: sourced(7.25 * inch, SFPA_SIZES),          # 184mm
    10: sourced(9.25 * inch, SFPA_SIZES),         # 235mm
    12: sourced(11.25 * inch, SFPA_SIZES),        # 286mm
}
LUMBER_MIN = sourced(8 * 12 * inch, SFPA_LENGTHS)   # stock lengths from 8ft ...
LUMBER_MAX = sourced(20 * 12 * inch, SFPA_LENGTHS)  # ... to 20ft ...
LUMBER_STEP = sourced(2 * 12 * inch, SFPA_LENGTHS)  # ... in 2ft steps
FB_SPF2 = sourced(Quantity(round(875 * _PSI, 4), "stress"), NLGA_FB)  # SPF No.1/No.2, Fb 875psi: 6.03MPa
E_SPF2 = sourced(Quantity(round(1_400_000 * _PSI, 1), "stress"), NLGA_FB)  # E 1,400,000psi: 9653MPa
# the size factor CF on Fb, 2in thick, by nominal width (`SIZE_FACTOR`): the sized Fb of each width
FB_2X = {w: sourced(Quantity(round(FB_SPF2.value * cf, 4), "stress"), SIZE_FACTOR)
         for w, cf in {2: 1.5, 3: 1.5, 4: 1.5, 6: 1.3, 8: 1.2, 10: 1.1, 12: 1.0}.items()}
FM_K_C16 = sourced(Quantity(16, "stress"), POLARLOG)      # C16's characteristic bending strength (its name)
E_C16 = sourced(Quantity(8000, "stress"), POLARLOG)       # its mean modulus, 8kN/mm2
KMOD = 0.8      # EN 1995-1-1 table 3.1, solid timber, medium-term, service class 1 or 2 (`EC5`)
GAMMA_M = 1.3   # the UK National Annex's partial factor for solid timber (`EC5`)
KH_DEPTH = 150  # mm: kh = (150/h)^0.2, at most 1.3, for a depth h under 150mm (`EC5`)
KH_MAX = 1.3
METRIC_MIN = sourced(1800 * mm, TIMBERLINK)  # stock lengths from 1.8m ...
METRIC_MAX = sourced(7200 * mm, TIMBERLINK)  # ... to 7.2m ...
METRIC_STEP = sourced(600 * mm, TIMBERLINK)  # ... in 0.6m steps
SECTION_TOL = sourced(0.5 * mm, MODEL_TOL, typical=True)  # a section drawn within this of the stock's actual size
# EN 336 target sizes (thickness, width) in mm, and where each family is stocked
METRIC_SIZES = {
    **{(38, w): CLS_MERCHANTS for w in (63, 89, 140)},           # CLS, planed, rounded arrises
    **{(38, w): NAPIER for w in (114, 184, 235)},                 # CLS sizes no merchant listing shows
    **{(47, w): TIMBERLINK for w in (75, 100, 125, 150, 175, 200, 225, 250, 300)},  # sawn carcassing
    **{(75, w): TIMBERLINK for w in (100, 150, 200, 225)},
    **{(45, w): Source("Jewson, carcassing timber", "regularised finished sizes 45 x 45 to 45 x 220mm", "maker",
                       url="https://www.jewson.co.uk/timber/sawn-carcassing-timber/carcassing-timber")
       for w in (45, 70, 95, 120, 145, 170, 195, 220)},           # regularised (47mm sawn, machined)
}
# US plywood: the everyday name, its Performance Category (in) and its actual thickness
US_PLY = {
    "1/4": sourced(Quantity(round(0.25 * 25.4, 6), "length"), ROYOMARTIN),       # 1/4 CAT
    "3/8": sourced(Quantity(round(11 / 32 * 25.4, 6), "length"), ROYOMARTIN),    # 11/32 CAT
    "1/2": sourced(Quantity(round(15 / 32 * 25.4, 6), "length"), ROYOMARTIN),    # 15/32 CAT
    "5/8": sourced(Quantity(round(19 / 32 * 25.4, 6), "length"), ROYOMARTIN),    # 19/32 CAT
    "3/4": sourced(Quantity(round(23 / 32 * 25.4, 6), "length"), ROYOMARTIN),    # 23/32 CAT: 18.26mm
}
US_CATEGORY = {"1/4": "1/4", "3/8": "11/32", "1/2": "15/32", "5/8": "19/32", "3/4": "23/32"}
EU_PLY = {t: sourced(t * mm, RIGA_PLY) for t in (4, 6.5, 9, 12, 15, 18, 21, 24, 27, 30)}  # birch, sanded
US_SHEET_W = sourced(48 * inch, APA)       # 4 x 8ft
US_SHEET_L = sourced(96 * inch, APA)
EU_SHEET_W = sourced(1220 * mm, RIGA_PLY)  # 1220 x 2440mm (also 1250 x 2500 and 1525 x 1525 birch)
EU_SHEET_L = sourced(2440 * mm, RIGA_PLY)

_NOMINAL_TOL = 1.0  # mm: a section this close to the nominal size (2 x 4in) is drawn at it, and the message says so


def _by(w: Quantity, h: Quantity) -> str:
    """`89 x 38mm`: a size, its unit once."""
    return f"{w.value:g} x {h}"


def _feet(q: Quantity) -> str:
    return f"{q.value / 304.8:g}ft"


# --- rules ---------------------------------------------------------------------------------------------------------

def _measure_section(m):
    """The board's section `(wider, thinner)` in mm, or why it has none (a string)."""
    try:
        wide, thin = (q.value for q in m.section("board"))
    except CardError as err:
        if err.code != "not-measurable":
            raise
        return f"no section: {err.message}"
    return wide, thin


def _board_section(m, spec) -> Outcome:
    """The board's section against the stock's actual width and thickness, each within `tolerance`; drawn at the
    nominal size (a dimensional board's whole inches) it says so."""
    w, t, tol = spec.width.value, spec.thickness.value, spec.tolerance.value
    want = f"{_by(spec.width, spec.thickness)} +/- {spec.tolerance} (the {spec.label}'s actual section)"
    got = _measure_section(m)
    if isinstance(got, str):
        return Outcome(False, got, want)
    wide, thin = got
    measured = f"{mm_text(wide)} x {mm_text(thin)}"
    ok = abs(wide - w) <= tol + 1e-9 and abs(thin - t) <= tol + 1e-9
    nominal = getattr(spec, "nominal_size", None)
    if not ok and nominal is not None and all(abs(a - b.value) <= _NOMINAL_TOL for a, b in zip((wide, thin), nominal)):
        actual = _by(spec.width, spec.thickness)
        measured += f": the nominal {spec.label}, not its actual size (PS 20 dresses it to {actual})"
    return Outcome(ok, measured, want)


@rule("section", "the board's section, seen along its length, is PS 20's dry dressed size for its nominal size, "
      f"within {SECTION_TOL}", source=SFPA_SIZES, needs=("board",))
def dimensional_section(m, spec):
    return _board_section(m, spec)


@rule("section", f"the board's section, seen along its length, is its EN 336 target size, within {SECTION_TOL}",
      source=UK_STOCK, needs=("board",))
def metric_section(m, spec):
    return _board_section(m, spec)


@rule("section", f"the panel's thickness (its section's thinner side) is the sheet's actual thickness, within "
      f"{SECTION_TOL}", source=PLY_THICKNESS, needs=("board",))
def plywood_section(m, spec):
    t, tol = spec.thickness.value, spec.tolerance.value
    want = f"{spec.thickness} +/- {spec.tolerance} thick (the {spec.label} sheet's actual thickness)"
    got = _measure_section(m)
    if isinstance(got, str):
        return Outcome(False, got, want)
    thin = got[1]
    measured = f"{mm_text(thin)} thick"
    ok = abs(thin - t) <= tol + 1e-9
    if not ok and spec.nominal_size is not None and abs(thin - spec.nominal_size.value) <= 1e-3:
        measured += f": the nominal {spec.nominal}, not the panel's actual {mm_text(t)}"
    return Outcome(ok, measured, want)


# --- conventions ---------------------------------------------------------------------------------------------------

CUT_LIST = Convention("cut-list", "The docstring gives a cut list in stock lengths: each piece's length and count, "
                      f"laid out on boards of the lengths sold (spec.stock_lengths: {_feet(LUMBER_MIN)} to "
                      f"{_feet(LUMBER_MAX)} in {_feet(LUMBER_STEP)} steps), with a saw kerf and a little end trim on "
                      "each board, and how many boards to buy.", E1_SAWHORSE)
METRIC_CUT_LIST = Convention("cut-list", "The docstring gives a cut list in stock lengths: each piece's length and "
                             f"count, laid out on lengths sold ({METRIC_MIN.value / 1000:g} to "
                             f"{METRIC_MAX.value / 1000:g}m "
                             f"in {METRIC_STEP.value / 1000:g}m steps, spec.stock_lengths), with a saw kerf and end "
                             "trim on each, and how many to buy.", E1_SAWHORSE)
SHEET_CUT_LIST = Convention("cut-list", "The docstring lays the plywood parts out on whole sheets (spec.sheet: "
                            f"{_by(US_SHEET_W, US_SHEET_L)} for a US panel, {_by(EU_SHEET_W, EU_SHEET_L)} for a "
                            "European one), the face grain along each part's length where it shows or bends, and says "
                            "how many sheets to buy.", E1_SAWHORSE)
BEARING = Convention("bearing", "A beam bears on wood: on a post's end, in a notch or housing, on a cleat, ledger or "
                     "the legs' tops, never hung on screws or bolts loaded in shear alone; the docstring traces the "
                     "load from the top to the floor through what bears.", E1_SAWHORSE)
BRACING = Convention("bracing", "A frame on legs is braced in both planes (a gusset or rail across each leg pair, "
                     "a stretcher or the beam tying the ends lengthwise), so it cannot rack either way.", E1_SAWHORSE)
HANDLE = Convention("handle", "A carried handle is a hardwood dowel (or a tenoned board) seated in both ends, glued "
                    "and pinned through each end so it cannot turn or pull out; its bending under the load with a "
                    "margin is worked out against a stated strength (spec.fb for the stock's own).", E1_TOTE)
TIPPING = Convention("tipping", "A free-standing object states the side force that tips it: its weight (with its "
                     "load) times half its base width at the foot it tips about, over the height the push acts at; "
                     "say what pushes it and the margin.", STATICS)
BENDING = Convention("bending", "A beam's bending is worked out: the load, the span, the section modulus of the "
                     "board as it stands (on edge: thickness x width^2 / 6) and the stress against spec.fb "
                     f"({FB_SPF2} for SPF No.2, times its size factor; C16's from {FM_K_C16}).", NLGA_FB)


# --- the specs -----------------------------------------------------------------------------------------------------

def _stock(lo: Sourced, hi: Sourced, step: Sourced) -> tuple[Quantity, ...]:
    n = round((hi.value - lo.value) / step.value)
    return tuple(Quantity(round(lo.value + i * step.value, 6), "length") for i in range(n + 1))


@dataclass(frozen=True)
class Dimensional(Spec):
    """US dimensional lumber, `nominal` (`"2x4"`) dressed dry to PS 20 (`standard`): `thickness` x `width` actual,
    drawn within `tolerance`; sold `stock_min` to `stock_max` long in `stock_step` steps. For 2x stock, `fb` is
    spruce-pine-fir No.2's bending design value at its size (`fb_ref` times the size factor) and `e` its modulus
    (None for boards and 3x, 4x stock)."""

    card: ClassVar[str] = "timber"
    roles: ClassVar[tuple[Role, ...]] = (
        Role("board", "part", "the board itself (self, or an assembly's child): its section square to its length"),)
    rules: ClassVar[tuple[Rule, ...]] = (dimensional_section,)
    conventions: ClassVar[tuple[Convention, ...]] = (CUT_LIST, BEARING, BRACING, BENDING, HANDLE, TIPPING)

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
    strength class `grade` C16: `fm_k` its characteristic bending strength, `fb` its design value for medium-term
    loads in service class 1 or 2 (kmod 0.8, gamma_M 1.3, the depth factor kh at its width), `e` its mean modulus;
    sold `stock_min` to `stock_max` long in `stock_step` steps."""

    card: ClassVar[str] = "timber"
    roles: ClassVar[tuple[Role, ...]] = Dimensional.roles
    rules: ClassVar[tuple[Rule, ...]] = (metric_section,)
    conventions: ClassVar[tuple[Convention, ...]] = (METRIC_CUT_LIST, BEARING, BRACING, BENDING, HANDLE, TIPPING)

    grade: str
    thickness: Sourced
    width: Sourced
    tolerance: Sourced
    stock_min: Sourced
    stock_max: Sourced
    stock_step: Sourced
    fm_k: Sourced
    fb: Sourced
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
    """A plywood sheet, `nominal` thick by name: `thickness` actual (a US panel's Performance Category, a European
    sheet's nominal mm), drawn within `tolerance`; sold as `sheet_w` x `sheet_l` sheets."""

    card: ClassVar[str] = "timber"
    roles: ClassVar[tuple[Role, ...]] = (
        Role("board", "part", "the plywood part itself (self, or an assembly's child): its thickness is its section's "
                              "thinner side"),)
    rules: ClassVar[tuple[Rule, ...]] = (plywood_section,)
    conventions: ClassVar[tuple[Convention, ...]] = (SHEET_CUT_LIST, BEARING, BRACING)

    nominal: str
    thickness: Sourced
    tolerance: Sourced
    sheet_w: Sourced
    sheet_l: Sourced

    @property
    def nominal_size(self) -> Quantity | None:
        """A US panel's nominal thickness (3/4in), which it is not; None for a European sheet."""
        if self.nominal.endswith("mm"):
            return None
        return Quantity(float(Fraction(self.nominal.removesuffix("in"))) * 25.4, "length")

    @property
    def sheet(self) -> tuple[Quantity, Quantity]:
        """The sheet the parts are cut from, (width, length)."""
        return plain(self.sheet_w), plain(self.sheet_l)


# --- the constructors ----------------------------------------------------------------------------------------------

def _whole(n) -> int | None:
    """An int, or a float with an integral value (`38.0` as 38); anything else None."""
    if isinstance(n, bool):
        return None
    if isinstance(n, int):
        return n
    if isinstance(n, float) and n.is_integer():
        return int(n)
    return None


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
    two = t == 2
    return Dimensional(nominal, nominal=nominal, standard=standard, grade="SPF No.2" if two else None,
                       thickness=DRESSED[t], width=DRESSED[w], tolerance=SECTION_TOL, stock_min=LUMBER_MIN,
                       stock_max=LUMBER_MAX, stock_step=LUMBER_STEP, fb_ref=FB_SPF2 if two else None,
                       fb=FB_2X[w] if two else None, e=E_SPF2 if two else None)


def metric(thickness: int = 38, width: int = 89) -> Metric:
    """European structural timber by its EN 336 target size in mm, `metric(38, 89)`: CLS 38 x 63 to 38 x 235, sawn
    47 x 75 to 47 x 300 and 75 x 100 to 75 x 225, regularised 45 x 45 to 45 x 220; strength class C16."""
    t, w = _whole(thickness), _whole(width)
    if (t, w) not in METRIC_SIZES:
        stocked = ", ".join(f"{a} x {b}" for a, b in sorted(METRIC_SIZES))
        raise CardError(f"timber.metric({thickness!r}, {width!r}): EN 336 target sizes in whole mm, thickness then "
                        f"width, one of {stocked}", code="unknown-spec")
    where = METRIC_SIZES[(t, w)]
    kh = min((KH_DEPTH / w) ** 0.2, KH_MAX) if w < KH_DEPTH else 1.0
    fb = sourced(Quantity(round(KMOD * kh * FM_K_C16.value / GAMMA_M, 4), "stress"), EC5)
    return Metric(f"{t} x {w}mm C16", grade="C16", thickness=sourced(t * mm, where), width=sourced(w * mm, where),
                  tolerance=SECTION_TOL, stock_min=METRIC_MIN, stock_max=METRIC_MAX, stock_step=METRIC_STEP,
                  fm_k=FM_K_C16, fb=fb, e=E_C16)


def plywood(thickness: float | str = 18) -> Plywood:
    """A plywood sheet by its nominal thickness: mm for a European (birch) sheet, 4, 6.5, 9, 12, 15, 18, 21, 24, 27 or
    30; a string of inches for a US panel, "1/4", "3/8", "1/2", "5/8" or "3/4" (its Performance Category: 3/4 is
    23/32in)."""
    if isinstance(thickness, str):
        name = thickness.strip().removesuffix("in").strip()
        if name not in US_PLY:
            raise CardError(f"timber.plywood({thickness!r}): a US panel by its everyday name, one of "
                            f"{', '.join(repr(n) for n in US_PLY)} (inches); a European sheet in mm, plywood(18)",
                            code="unknown-spec")
        return Plywood(f"{name}in ({US_CATEGORY[name]} CAT)", nominal=f"{name}in", thickness=US_PLY[name],
                       tolerance=SECTION_TOL, sheet_w=US_SHEET_W, sheet_l=US_SHEET_L)
    t = thickness if isinstance(thickness, (int, float)) and not isinstance(thickness, bool) else None
    match = next((k for k in EU_PLY if t is not None and abs(k - t) < 1e-9), None)
    if match is None:
        raise CardError(f"timber.plywood({thickness!r}): a European sheet's nominal thickness in mm, one of "
                        f"{', '.join(f'{k:g}' for k in EU_PLY)}; a US panel by its name, plywood(\"3/4\")",
                        code="unknown-spec")
    return Plywood(f"{match:g}mm", nominal=f"{match:g}mm", thickness=EU_PLY[match], tolerance=SECTION_TOL,
                   sheet_w=EU_SHEET_W, sheet_l=EU_SHEET_L)


EXAMPLES = (dimensional("2x4"), dimensional("2x6"), dimensional("1x6"), dimensional("4x4"), metric(38, 89),
            metric(47, 150), plywood(18), plywood("3/4"))
