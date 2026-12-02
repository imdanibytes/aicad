"""The solid-wood rules the wood lints, the wood kit's checks and the fab pack's cut list read
(`aicad.kits.wood.kernel.wood_lints`, `aicad.kits.wood.kernel.wood_checks`, `aicad.kits.wood.kernel.fab_wood`), each on its source: how much a
board moves across its grain as the air's humidity changes with the seasons, the rough stock a hardwood board is
dressed from, and the proportions of a mortise and tenon.

**Grain.** A `wood` part's class may set `grain`, the axis its grain runs along in its own axes (`"x"`, `"y"`, `"z"`,
a sign is ignored), else it runs along the part's longest own extent (`grain_of`; a board's length); `sawn`, how its
board was sawn from the log (`"flat"`, the default: its face is the growth rings' tangent, so its width moves by the
tangential coefficient and its thickness by the radial one; `"quarter"`: the other way round; `"rift"`: their mean
both ways), or a tuple of these, one per board of a glue-up (`sawn = ("quarter", "flat", "quarter")`, a `Sawings`);
`boards`, the number of boards a wide part is glued up from (1); and `board_widths`, each board's finished width
(mm, or lengths), summing to the part's (else each `width / boards`). A bad value is `bad-profile` at the class line
that set it.

**Movement** (Wood Handbook, chapters 4 and 13): wood takes up and gives off water until it reaches the equilibrium
moisture content (EMC) of the air round it, which the Hailwood-Horrobin sorption model gives from the relative
humidity and temperature (`emc`); between 6% and 14% moisture content a board's size across its grain changes by
`D · C · ΔMC` (`movement`), C the species' tangential or radial dimensional change coefficient (`species`; a glue-up of
mixed sawings moves across its width by the sum of its boards', each by its own C, and through its thickness by its
worst board's), and along its grain by about a fiftieth of that (modelled as none). The project's `[wood]` section
sets the indoor humidity's seasonal range (`rh = ["30%", "65%"]`, a heated home's winter to its humid summer,
typical), the temperature (21°C) and the moisture content the wood is worked at (`made = "8%"`, kiln-dried furniture
stock): a board shrinks from `made` to the driest season's EMC and swells to the dampest's (`seasonal`).

**Stock** (NHLA's rules): hardwood is sold rough by the quarter inch, 4/4 (1in) to 16/4, and dressed by the shop;
`QUARTERS` lists the thickest each dresses to (the standard surfaced-two-sides thickness). A board is sold in random
widths, and boards wider than about 200mm are scarce and cup: a wider part is glued up from narrower boards
(`boards=`). The cut list adds allowances to each part's finished size (`WIDTH_ALLOWANCE`, `LENGTH_ALLOWANCE`),
lays the rough blanks out on the boards a yard sells (`STOCK_WIDTHS` by `STOCK_LENGTHS`, else `[wood] stock`; the
packing is `aicad.kits.wood.wood_layout`'s) with a saw kerf (`KERF`), and adds `DEFECTS` to the boards' board feet for the knots
and checks cut out of them.

**Cup and glue lines** (round two): a flatsawn board cups as its faces move apart over the year (`cup`, a typical
model, `CUPPING`): the more than `CUP_LIMIT` a board cups, the more it wants holding flat or sawing narrower; a glue
line across one part's grain that moves more than `GLUE_MOVE` over the year (a wide tenon in its leg) is warned.

The coefficients are the Wood Handbook's table 13-5 (FPL-GTR-282, 2021; table 12-5 in the 1999 edition) and the
dressed thicknesses NHLA's (the 1999 Handbook's table 5-4). First written from memory, they were read against
reprints of the Handbook's chapters on 2026-10-28: the two oaks were the 1999 table's "commercial" rows, now the 2021
table's species rows; longleaf pine keeps the 1999 row.

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass

from aicad import materials as registry
from aicad.cards._core import Source
from aicad.materials import Value
from aicad.errors import AicadError
from aicad.core.grow_types import GrowRules
from aicad.process import _declared, material_of

INCH = 25.4  # mm

WOOD_HANDBOOK_EMC = Source("USDA Forest Products Laboratory, Wood Handbook (FPL-GTR-282, 2021)", "chapter 4, "
                           "equation 4-5 (Hailwood-Horrobin, after Simpson 1973): the equilibrium moisture content "
                           "from relative humidity and temperature; 9.2% at 21°C (70°F) and 50% RH (table 4-2)",
                           "standard", url="https://www.fpl.fs.usda.gov/documnts/fplgtr/fplgtr282/fpl_gtr282.pdf",
                           note="read 2026-10-28 in a reprint of FPL-GTR-190's chapter 4 (cedengineering.com; "
                                "fs.usda.gov answered with a server error): equation 4-5's W, K, K1 and K2 in °F are "
                                "these, and they reproduce table 4-2 (6.2% at 30% RH, 9.2% at 50%, 12.0% at 65%, "
                                "16.0% at 80%, all at 70°F)")
WOOD_HANDBOOK_SHRINK = Source("USDA Forest Products Laboratory, Wood Handbook (FPL-GTR-282, 2021)", "table 13-5, "
                              "coefficients for dimensional change due to shrinkage or swelling within moisture "
                              "content limits of 6% to 14% (radial and tangential, per 1% of moisture content); "
                              "equation 13-3, ΔD = D·C·(MF − MI)", "standard",
                              url="https://www.fpl.fs.usda.gov/documnts/fplgtr/fplgtr282/fpl_gtr282.pdf",
                              note="read 2026-10-28 in a reprint of FPL-GTR-282's chapter 13 (cedengineering.com, "
                                   "p. 17) against the 1999 edition's table 12-5 (blog.spib.org): the walnut, cherry, "
                                   "maple, ash, beech, birch, poplar, Douglas-fir and white pine rows match. The oaks "
                                   "were the 1999 'commercial' rows (white 0.00180/0.00365, red 0.00158/0.00369), now "
                                   "2021's 'white oak, white' 0.00194/0.00376 and 'red oak, northern red' "
                                   "0.00137/0.00304. Longleaf pine keeps the 1999 row: the 2021 page's text came out "
                                   "with its pine rows a row out of step with their names; its printed page is unread. "
                                   "The cited table and equation were 4-5 and 4-7 (chapter 4's 4-5 is density)")
RH_RANGE = Source("indoor relative humidity over the year", "30% in a heated home's winter to 65% in a humid "
                  "summer without air conditioning (a range of 6% to 12% EMC at 21°C)", "typical",
                  note="aicad's default for [wood] rh; a climate-controlled room holds 35% to 55%; a project "
                       "gives its own")
MADE_MC = Source("the moisture content furniture is made at", "kiln-dried hardwood for furniture, 6% to 8%; "
                 "aicad takes 8%", "typical", note="the default of [wood] made: the wood's moisture content when the "
                                                   "joints are cut and the clearances are set")
NHLA = Source("NHLA, Rules for the Measurement and Inspection of Hardwood and Cypress", "standard thicknesses of "
              "rough lumber, 4/4 to 16/4, and their surfaced-two-sides (S2S) thicknesses: 4/4 13/16in, 5/4 "
              "1-1/16in, 6/4 1-5/16in, 8/4 1-3/4in, 10/4 2-1/4in, 12/4 2-3/4in, 16/4 3-3/4in", "standard",
              url="https://www.nhla.com/rules-book/",
              note="read 2026-10-28: all seven match the Wood Handbook (FPL-GTR-113, 1999) table 5-4, 'Standard "
                   "thickness values for rough and surfaced (S2S) hardwood lumber' (p. 5-6), and AHEC's guide to "
                   "NHLA's rules (3/16in off to 1-1/2in, 1/4in from 1-3/4in); NHLA's book itself is unread. A "
                   "yard's own dressed sizes differ by a millimetre or two")
GLUE_UP = Source("gluing up a wide panel", "rip boards to about 100 to 200mm (4 to 8in) wide and edge-glue them: "
                 "wide boards are scarce and cup", "typical",
                 note="common shop practice; aicad takes 200mm as the widest one board")
ALLOWANCES = Source("rough-to-finished allowances", "about 25mm (1in) over the finished length to trim, 6mm (1/4in) "
                    "over the width to joint and rip; buy 20 to 40% more than the cut list's volume for defects "
                    "and offcuts", "typical", note="common cut-list practice; aicad takes 25mm and 6mm, and lays the "
                                                   "blanks out on boards instead of the flat 20 to 40% (STOCK_SOLD, "
                                                   "DEFECT_ALLOWANCE)")
STOCK_SOLD = Source("the rough hardwood a timber yard sells", "random widths, commonly 100 to 300mm (4 to 12in), in "
                    "lengths of 1.8 to 4.8m (6 to 16ft) by the foot or 300mm; aicad takes 150, 200 and 250mm wide by "
                    "2.4, 3.0 and 3.6m long in every quarter", "typical",
                    note="from memory: hardwood yards' listings, unread; a yard sells what its logs gave, so a "
                         "project names its own in [wood] stock")
DEFECT_ALLOWANCE = Source("defects in rough hardwood", "knots, checks, splits, wane and sapwood cut out of a board: "
                          "about 10% of its board feet beyond the cut list's own offcuts, for a good grade",
                          "typical", note="from memory: common shop practice; NHLA's FAS grade guarantees 83-1/3% of "
                                          "a board's face in clear cuttings, a lower grade less; aicad takes 10%")
SAW_KERF = Source("a table saw's or a bandsaw's kerf in hardwood", "about 3mm (a 2.4 to 3.2mm blade)", "typical",
                  note="from memory: the common blades' widths (aicad.kits.framing.board_rules.KERF_SOURCE)")
TENONS = Source("Popular Woodworking, Tenons rule (and the construction conventions research §4)", "a tenon's "
                "thickness a third of its rail (up to a half when machine-cut); its length 5 times its thickness or "
                "more, and at most the leg's width less 6mm", "public",
                url="https://www.popularwoodworking.com/techniques/tenons-rule-so-here-are-the-rules-on-tenons/",
                note="docs/superpowers/research/2026-10-01-construction-conventions.md §4")
CROSS_GRAIN = Source("wood movement and cross-grain fixings (the construction conventions research §4)", "a "
                     "solid-wood top has no rigid fixing more than 50mm from its fixed line; the other fixings are "
                     "slotted, buttoned or clipped, the slots running across the grain; breadboard ends are pinned "
                     "only at the centre, their outer holes elongated", "public",
                     url="https://workshopcompanion.com/know-how/design/nature-of-wood/wood-movement.html",
                     note="docs/superpowers/research/2026-10-01-construction-conventions.md §4; aicad reads a glue "
                          "line as rigid from its middle, so 100mm across the grain")
BITE = Source("a tabletop button's tongue in its groove", "the tongue keeps at least 3mm in the apron's groove when "
              "the top has shrunk to its driest", "typical", note="aicad's choice: a button whose tongue leaves "
                                                                  "its groove no longer holds the top down")


@dataclass(frozen=True)
class Species:
    """A species' seasonal movement: `title`, and its `radial` and `tangential` dimensional change coefficients
    (per 1% of moisture content, between 6% and 14%; `WOOD_HANDBOOK_SHRINK`). An engineered sheet (plywood, MDF)
    has both 0: its cross-laminated or random fibres hold it to a few hundredths of a percent."""

    title: str
    radial: float
    tangential: float

    @property
    def stable(self) -> bool:
        return self.radial == 0 and self.tangential == 0


SHRINK = "1/%"  # a dimensional change coefficient's unit: per 1% of moisture content
# a sheet the registry has no material of (a project's own [materials.birch_plywood]), as engineered as plywood
UNREGISTERED = {"birch_plywood": Species("birch plywood", 0.0, 0.0)}


def shrink(row: str, radial: float, tangential: float, source=WOOD_HANDBOOK_SHRINK) -> dict:
    """A material's movement as registry values (`aicad.materials.Value`): its `shrinkage_radial` and
    `shrinkage_tangential` (`SHRINK`), each sourced to `row`, the table's row it is read from (`Species.title`)."""
    said = Source(source.title, row, source.kind, url=source.url, note=source.note)
    return {"shrinkage_radial": Value(radial, SHRINK, said), "shrinkage_tangential": Value(tangential, SHRINK, said)}


ENGINEERED = Source("an engineered sheet's movement", "none in its plane", "typical",
                    note="its cross-laminated or random fibres hold it to a few hundredths of a percent: read as none")


SAWN = ("flat", "quarter", "rift")
RH_DEFAULT = (30.0, 65.0)  # %, `RH_RANGE`
TEMPERATURE_DEFAULT = 21.0  # °C
MADE_DEFAULT = 8.0  # % moisture content, `MADE_MC`
MC_VALID = (6.0, 14.0)  # %: the range table 13-5's coefficients hold over

# NHLA's quarters: (name, rough inches, the thickest it dresses to, mm), `NHLA`
QUARTERS = (("4/4", 1.0, 13 / 16 * INCH), ("5/4", 1.25, 17 / 16 * INCH), ("6/4", 1.5, 21 / 16 * INCH),
            ("8/4", 2.0, 1.75 * INCH), ("10/4", 2.5, 2.25 * INCH), ("12/4", 3.0, 2.75 * INCH),
            ("16/4", 4.0, 3.75 * INCH))
WIDEST_BOARD = 200.0  # mm, `GLUE_UP`
WIDTH_ALLOWANCE = 6.0  # mm, `ALLOWANCES`
LENGTH_ALLOWANCE = 25.0  # mm, `ALLOWANCES`
DEFECTS = 0.10  # of the boards' board feet, `DEFECT_ALLOWANCE`
KERF = 3.0  # mm between blanks on a board, `SAW_KERF`
STOCK_WIDTHS = (150.0, 200.0, 250.0)  # mm, `STOCK_SOLD`
STOCK_LENGTHS = (2400.0, 3000.0, 3600.0)  # mm, `STOCK_SOLD`
TENON_THICKNESS = (0.25, 0.5)  # of the rail's thickness: refused outside (a third typical), `TENONS`
TENON_LENGTH = 5.0  # thicknesses: shorter warns, `TENONS`
CROSS_GRAIN_WIDTH = 100.0  # mm: a glue line across the grain wider than this fails, `CROSS_GRAIN`
BITE_MIN = 3.0  # mm, `BITE`


def emc(rh: float, temperature: float = TEMPERATURE_DEFAULT) -> float:
    """The equilibrium moisture content (%) of wood in air at `rh` percent relative humidity and `temperature` °C
    (`WOOD_HANDBOOK_EMC`: the Hailwood-Horrobin model, the Wood Handbook's equation 4-5 with T in °F)."""
    if not 0 <= rh < 100:
        raise AicadError(f"relative humidity is from 0% to under 100%, got {rh}", code="bad-profile")
    t = temperature * 9 / 5 + 32
    w = 330 + 0.452 * t + 0.00415 * t * t
    k = 0.791 + 4.63e-4 * t - 8.44e-7 * t * t
    k1 = 6.34 + 7.75e-4 * t - 9.35e-5 * t * t
    k2 = 1.09 + 2.84e-2 * t - 9.04e-5 * t * t
    kh = k * rh / 100
    return 1800 / w * (kh / (1 - kh) + (k1 * kh + 2 * k1 * k2 * kh * kh) / (1 + k1 * kh + k1 * k2 * kh * kh))


def species(material: str | None, project: tuple | None = None) -> Species | None:
    """`material`'s species: its movement in the registry (the wood kit's `shrinkage_radial` and
    `shrinkage_tangential`, `aicad.materials`; its title the table's row they are read from), else `UNREGISTERED`'s;
    None for a material that is not a wood aicad knows. `project` the project's materials laid over the registry
    (`aicad.process.project_materials`: its own values, or a wood of its own that `extends` a species), None the
    running build's (`aicad.process.active_project`)."""
    from aicad.process import active_project

    project = active_project() if project is None else project
    name = material or ""
    if not registry.known(name, project):
        return UNREGISTERED.get(name)
    radial, tangential = (registry.value(name, p, project=project) for p in ("shrinkage_radial",
                                                                             "shrinkage_tangential"))
    if radial is None or tangential is None:
        return None
    return Species(radial.source.where, radial.number, tangential.number)


def species_names() -> tuple:
    """Every material with movement data: the registry's in its order, then `UNREGISTERED`'s."""
    return (*(m for m, kind in registry.given("shrinkage_tangential") if kind is None), *UNREGISTERED)


class Sawings(tuple):
    """A glue-up's sawing board by board, across its width (`("quarter", "flat", "quarter")`), and each board's
    `shares` of its width (fractions summing to 1; equal unless `board_widths` gives them)."""

    def __new__(cls, sawings, shares=None):
        self = super().__new__(cls, sawings)
        self.shares = tuple(shares) if shares is not None else (1 / len(self),) * len(self)
        return self

    def text(self) -> str:
        return "mixed (" + ", ".join(self) + ")"


def sawn_text(sawn) -> str:
    """`quarter`, or `mixed (quarter, flat, quarter)` for a `Sawings`."""
    return sawn if isinstance(sawn, str) else Sawings(sawn).text()


def coefficient(sp: Species, sawn, across: str) -> float:
    """The dimensional change coefficient of a board of species `sp`, sawn `sawn`, across its `"width"` or its
    `"thickness"`: a flatsawn board's width moves tangentially and its thickness radially, a quartersawn board's the
    other way round, a riftsawn board's by their mean both ways. A glue-up of mixed sawings (a `Sawings`, or a tuple:
    equal boards) moves across its width by its boards' coefficients weighted by their shares of it (the sum of their
    movements), and through its thickness by its worst board's."""
    if not isinstance(sawn, str):
        each = [coefficient(sp, s, across) for s in sawn]
        if across != "width":
            return max(each)
        shares = getattr(sawn, "shares", None) or (1 / len(each),) * len(each)
        return sum(c * f for c, f in zip(each, shares))
    if sawn == "rift":
        return (sp.radial + sp.tangential) / 2
    width = sp.tangential if sawn == "flat" else sp.radial
    return width if across == "width" else (sp.radial if sawn == "flat" else sp.tangential)


def movement(size: float, coeff: float, mc_from: float, mc_to: float) -> float:
    """The change (mm) of a size `size` (mm) across the grain going from `mc_from` to `mc_to` % moisture content, by
    the Wood Handbook's equation 13-3 (`WOOD_HANDBOOK_SHRINK`): positive when it swells."""
    return size * coeff * (mc_to - mc_from)


@dataclass(frozen=True)
class Season:
    """The year's moisture contents: `driest` and `dampest` (the EMCs of the `[wood] rh` range) and `made` (the
    wood's when it is worked), %."""

    driest: float
    dampest: float
    made: float

    @property
    def swing(self) -> float:
        return self.dampest - self.driest

    def strains(self, coeff: float) -> tuple[float, float]:
        """`(shrink, swell)`: the fractions a size across the grain, with coefficient `coeff`, shrinks by from
        `made` to the driest season and swells by to the dampest (each 0 or more)."""
        return max(0.0, coeff * (self.made - self.driest)), max(0.0, coeff * (self.dampest - self.made))

    def text(self) -> str:
        return f"{self.driest:.1f}% to {self.dampest:.1f}% MC, made at {self.made:.1f}%"


def season(profile) -> Season:
    """The project's `Season` (`[wood] rh`, `temperature`, `made`); the defaults without a profile."""
    if profile is None:
        rh, temp, made = RH_DEFAULT, TEMPERATURE_DEFAULT, MADE_DEFAULT
    else:
        own = profile.settings("wood")
        rh, temp, made = own.rh, own.temperature, own.made
    return Season(emc(min(rh), temp), emc(max(rh), temp), made)


def quarter_for(thickness: float) -> tuple | None:
    """The thinnest NHLA quarter that dresses to `thickness` mm (`QUARTERS`), `(name, rough inches, dressed mm)`, or
    None when even 16/4 does not (a glued-up or laminated blank)."""
    for q in QUARTERS:
        if q[2] >= thickness - 1e-6:
            return q
    return None


def board_feet(rough_inches: float, width: float, length: float) -> float:
    """Board feet of rough stock: its thickness in inches (by the quarter) times its width and length in inches,
    over 144."""
    return rough_inches * (width / INCH) * (length / INCH) / 144


# --- a part's grain, sawing and glue-up (class attributes, read as `aicad.process` reads print_direction) ------------

_AXES = "xyz"


def _bad(part, where, name: str, message: str) -> AicadError:
    from aicad.process import _setter_source

    return AicadError(message, path=where.path, source=_setter_source(where, name), code="bad-profile")


def grain_axis(part, extents) -> tuple[int, bool]:
    """`(axis, declared)`: the index (0 x, 1 y, 2 z) of the own axis `part`'s grain runs along, its class's `grain`
    (`"x"`, `"+x"`, `"-y"` ... ; inherited) else its longest of `extents` (its own box's sizes), and whether it was
    declared. A bad value is `bad-profile` at the class line that set it."""
    value, where = _declared(part, "grain")
    if where is None:
        return max(range(3), key=lambda i: (extents[i], -i)), False
    text = value.strip().lstrip("+-") if isinstance(value, str) else None
    if text not in ("x", "y", "z"):
        raise _bad(part, where, "grain", f"grain is the own axis the grain runs along, \"x\", \"y\" or \"z\" (a "
                                        f"board's length), got {value!r}")
    return _AXES.index(text), True


def sawn_of(part):
    """`part`'s `sawn` ("flat", "quarter" or "rift"; inherited; "flat" by default), or a `Sawings` for a glue-up of
    mixed sawings (a tuple of these, one per board, as many as its `boards`; one sawing throughout is that sawing)."""
    value, where = _declared(part, "sawn")
    if where is None:
        return "flat"
    if isinstance(value, (tuple, list)):
        boards = boards_of(part)
        if len(value) != boards or any(not isinstance(v, str) or v not in SAWN for v in value):
            raise _bad(part, where, "sawn", f"sawn as a tuple is each board's sawing, one of {', '.join(SAWN)}, as "
                                            f"many as its boards ({boards}), got {value!r}")
        return value[0] if len(set(value)) == 1 else Sawings(value)
    if not isinstance(value, str) or value not in SAWN:
        raise _bad(part, where, "sawn", f"sawn is how the board was sawn from the log, one of {', '.join(SAWN)} (or a "
                                        f"tuple of them, one per board), got {value!r}")
    return value


def boards_of(part) -> int:
    """How many boards `part` is glued up from (`boards`; inherited; 1)."""
    value, where = _declared(part, "boards")
    if where is None:
        return 1
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise _bad(part, where, "boards", f"boards is how many boards a wide part is glued up from, a whole number "
                                          f"of at least 1, got {value!r}")
    return value


def _mm(v) -> float | None:
    from aicad.core.units import Quantity

    if isinstance(v, Quantity):
        return float(v.value) if v.dim == "length" else None
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    return float(v)


def board_widths_of(part) -> tuple | None:
    """Each board's finished width (mm) across `part`, its `board_widths` (lengths or mm, as many as its boards, each
    over 0; inherited), or None when it has none (each `width / boards`)."""
    value, where = _declared(part, "board_widths")
    if where is None or value is None:
        return None
    boards = boards_of(part)
    widths = tuple(_mm(v) for v in value) if isinstance(value, (tuple, list)) else None
    if widths is None or len(widths) != boards or any(w is None or not 0 < w < float("inf") for w in widths):
        raise _bad(part, where, "board_widths", f"board_widths is each glued-up board's finished width, as many as "
                                                f"its boards ({boards}), each over 0, like (180 * mm, 150 * mm), got "
                                                f"{value!r}")
    return widths


WIDTHS_TOLERANCE = 1.0  # mm: board_widths sum to the part's width within this


def board_widths(part, width: float) -> tuple:
    """Each board's finished width (mm) across `part`, `width` wide: its `board_widths`, which must sum to `width`
    (within `WIDTHS_TOLERANCE`; `bad-profile` else), or `width / boards` each."""
    widths = board_widths_of(part)
    if widths is None:
        boards = boards_of(part)
        return (width / boards,) * boards
    if abs(sum(widths) - width) > WIDTHS_TOLERANCE:
        _, where = _declared(part, "board_widths")
        raise _bad(part, where, "board_widths", f"board_widths sum to {sum(widths):.4g}mm but {part.path} is "
                                                f"{width:.4g}mm wide across its grain: give each board's width")
    return widths


def with_shares(sawn, widths: tuple):
    """`sawn` with each board's share of the width from `widths`: a `Sawings` for a mixed one, else `sawn`."""
    if isinstance(sawn, str):
        return sawn
    total = sum(widths)
    return Sawings(sawn, tuple(w / total for w in widths))


def axes_across(grain: int, extents) -> tuple[int, int]:
    """`(width, thickness)`: the two own axes across the grain, the wider first."""
    a, b = [i for i in range(3) if i != grain]
    return (a, b) if (extents[a], -a) >= (extents[b], -b) else (b, a)


def across_coefficient(sp: Species, sawn: str, grain: int, extents, axis: int) -> float:
    """The coefficient of a part along its own `axis`: 0 along its grain, else its width's or its thickness's."""
    if axis == grain:
        return 0.0
    width, _ = axes_across(grain, extents)
    return coefficient(sp, sawn, "width" if axis == width else "thickness")


def mm_text(x: float) -> str:
    return f"{x:.2g}mm" if abs(x) < 1 else f"{x:.3g}mm" if abs(x) < 100 else f"{x:.0f}mm"


def check_part(part, profile=None) -> None:
    """Raise `bad-profile` for a bad `grain`, `sawn`, `boards` or `board_widths` on `part` (`aicad.process.check_parts`,
    the wood process's `part_check`; `profile` unread)."""
    grain_axis(part, (1.0, 1.0, 1.0))
    sawn_of(part)
    boards_of(part)
    board_widths_of(part)


# --- seasonal movement, round two: cup, and a glue line's movement across the grain --------------------------------

CUPPING = Source("cup in a flatsawn board (after the Wood Handbook, FPL-GTR-282, chapter 13, 'Dimensional changes "
                 "in wood' and its figure of the distortions of flats, squares and rounds as they dry)", "a flatsawn "
                 "board cups away from the pith: its face nearer the bark lies along the growth rings and moves by "
                 "the tangential coefficient, its face nearer the pith crosses them and moves partly by the radial "
                 "one; quartersawn and riftsawn boards cup little", "typical",
                 note="from memory (fs.usda.gov unreachable from the cloud box, 2026-10-28); the Handbook explains "
                      "cup by the tangential to radial difference and gives no formula. aicad's model: the bark face "
                      "moves by C_T, the pith face by the mean of C_T and C_R (PITH_FACE = 0.5 of the way to C_R), "
                      "so over a moisture swing the faces' strains differ by de = PITH_FACE (C_T - C_R) swing; the "
                      "board bends to the curvature de / t, and its cup (the sagitta across its width w) is "
                      "w^2 de / (8 t). Quartersawn and riftsawn: none. A 180mm flatsawn white oak board 25mm thick "
                      "cups about 0.85mm over a 6% to 12% year")
GLUE_MOVEMENT = Source("a glue line across the grain", "a glued joint whose part moves more than about 1mm across "
                       "the glue line over the year (a tenon wider than about 75 to 100mm in hardwood) shears the "
                       "glue or splits the cheek: twin tenons halve it", "typical",
                       note="from memory, shop practice (the construction conventions research §4 gives 100mm as "
                            "the widest cross-grain glue line, `CROSS_GRAIN`); aicad takes 1mm of movement")
CUP_FLAT = Source("how much cup a board may have", "a board that cups more than about 1mm across its width shows on "
                  "a table top and wants planing, holding flat (breadboard ends, buttons, battens) or sawing "
                  "narrower", "typical", note="from memory, shop practice; aicad's CUP_LIMIT")

GLUE_MOVE = 1.0  # mm: a glue line moving more than this across the grain over the year warns, `GLUE_MOVEMENT`
CUP_LIMIT = 1.0  # mm: a board cupping more than this, held flat by nothing, warns, `CUP_FLAT`
PITH_FACE = 0.5  # how far the pith face's coefficient is from C_T toward C_R in a flatsawn board, `CUPPING`


def cup(sp, sawn: str, width: float, thickness: float, swing: float) -> float:
    """The cup (mm: the sagitta across its width) one board of species `sp` (a `Species`, or a material name in
    `species_names()`), sawn `sawn`, `width` x `thickness` mm, takes over a moisture swing of `swing` % (`Season.swing`:
    the year's): `width^2 de / (8 thickness)`, `de` the two faces' strain difference, `PITH_FACE (C_T - C_R) swing`
    for a flatsawn board and none for a quartersawn or riftsawn one (`CUPPING`, a typical model). 0 for an
    engineered sheet. Refused (`bad-profile`) for a size not over 0, an unknown species or sawing."""
    if isinstance(sp, str):
        name, sp = sp, species(sp)
        if sp is None:
            raise AicadError(f"cup: no movement data for {name!r}; one of {', '.join(species_names())}",
                             code="bad-profile")
    if not isinstance(sp, Species):
        raise AicadError(f"cup: a Species or a material name, got {sp!r}", code="bad-profile")
    if sawn not in SAWN:
        raise AicadError(f"cup: sawn is one of {', '.join(SAWN)}, got {sawn!r}", code="bad-profile")
    if not (width > 0 and thickness > 0):
        raise AicadError(f"cup: a board's width and thickness are over 0mm, got {width} x {thickness}",
                         code="bad-profile")
    if sawn != "flat" or sp.stable:
        return 0.0
    de = PITH_FACE * (sp.tangential - sp.radial) * abs(swing)
    return width * width * de / (8 * thickness)


__all__ = ["BITE_MIN", "CROSS_GRAIN_WIDTH", "CUP_LIMIT", "DEFECTS", "GLUE_MOVE", "QUARTERS", "SAWN",
           "Sawings", "Season", "Species", "board_feet", "coefficient", "cup", "emc", "movement", "quarter_for",
           "season", "species", "species_names"]


# --- joinery, round two (`aicad.kits.wood`: dovetails, a mortise's extra depth, drawbores, wedges, tenons that meet) --

DOVETAILS = Source("dovetail proportions (hand-cut box and drawer dovetails)", "tails sloped 1:8 in hardwood and 1:6 "
                   "in softwood (1:5 to 1:9 seen); a tail about 1.5 to 2.5 times a pin's widest, half pins at each "
                   "edge; a pin's narrow end no less than about 3mm (an eighth of an inch: the narrowest a chisel "
                   "cleans out); a half-blind dovetail's lap about a quarter of the drawer front's thickness, and "
                   "never thinner than about 3mm", "typical",
                   note="from memory (common bench practice: Tage Frid, Ian Kirby; unread here); aicad lays the tails "
                        "out twice a pin's widest, at a pitch about twice the joint's depth, and refuses a lap over "
                        "half the pins board")
MORTISE = Source("a glued mortise's depth", "the mortise 1 to 2mm (1/16in) deeper than its tenon, for the glue the "
                 "tenon pushes ahead of it and the chips left at the bottom", "typical",
                 note="from memory (common bench practice; unread here); aicad takes 2mm on a blind tenon")
DRAWBORE = Source("a drawbored mortise and tenon", "the peg hole through the tenon offset 1 to 3mm (1/32 to 1/8in) "
                  "toward its shoulder from the hole through the mortise's cheeks, so the driven peg pulls the "
                  "shoulder tight; a peg a quarter to a third of the tenon's width at most; each hole at least a "
                  "peg's diameter from the tenon's end and the leg's face", "typical",
                  note="from memory (Peter Follansbee, Chris Schwarz on drawboring; unread here); aicad takes a "
                       "1.5mm offset and places the peg a third of the tenon's length from the leg's face, at least "
                       "1.5 peg diameters")
WEDGES = Source("a wedged through tenon", "two saw kerfs across the tenon's end, about a quarter of its width in "
                "from each edge and two thirds of its length deep; the mortise's ends flared on the far face about "
                "1:8 over a third of its depth, toward the leg's end grain (spreading along the leg's grain), so "
                "the wedges spread the tenon into a dovetail it cannot pull out of", "typical",
                note="from memory (common bench practice; unread here); aicad takes a 2mm kerf")
TENONS_MEET = Source("two tenons meeting in one leg", "mitre their ends, or shorten one, leaving about 1mm between "
                     "them; tenons closer than about 0.5mm, or overlapping, cannot both seat", "typical",
                     note="aicad's choice (from memory of common practice)")

SOFTWOODS = frozenset({"douglas_fir", "pine", "white_pine"})  # the softwoods of `species_names()`
DOVETAIL_SLOPE = {"hardwood": 8.0, "softwood": 6.0}  # run per unit rise: 1:8, 1:6, `DOVETAILS`
DOVETAIL_SLOPES = (5.0, 9.0)  # 1:5 to 1:9, `DOVETAILS`
DOVETAIL_PIN_MIN = 3.0  # mm at a pin's narrow end, `DOVETAILS`
DOVETAIL_RATIO = 2.0  # a tail's widest over a pin's widest (1.5 to 2.5 typical), `DOVETAILS`
DOVETAIL_PITCH = 2.0  # the default pitch, in the joint's depth (the pins board's thickness), `DOVETAILS`
DOVETAIL_LAP = 0.25  # of the pins board's thickness, a half-blind dovetail's default lap, `DOVETAILS`
DOVETAIL_LAP_MIN = 3.0  # mm, `DOVETAILS`
DOVETAIL_LAP_MAX = 0.5  # of the pins board's thickness, `DOVETAILS`
MORTISE_EXTRA = 2.0  # mm deeper than a blind tenon, `MORTISE`
DRAWBORE_OFFSET = 1.5  # mm, `DRAWBORE`
DRAWBORE_OFFSETS = (0.5, 3.0)  # mm, `DRAWBORE`
DRAWBORE_PEG_MAX = 1 / 3  # of the tenon's width, `DRAWBORE`
DRAWBORE_EDGE = 1.0  # peg diameters of wood between a hole and the tenon's end or the leg's face, `DRAWBORE`
DRAWBORE_AT = 1 / 3  # the peg's place from the leg's face, of the tenon's length, `DRAWBORE`
WEDGE_FLARE = (8.0, 1 / 3)  # the flare's slope (1:8) and its depth (of the mortise's), `WEDGES`
WEDGE_KERF = 2.0  # mm, a saw kerf, `WEDGES`
WEDGE_KERF_AT = 0.25  # each kerf in from its edge, of the tenon's width, `WEDGES`
WEDGE_KERF_DEPTH = 2 / 3  # of the tenon's length, `WEDGES`
TENON_GAP = 0.5  # mm: two tenons in one leg closer than this fail, `TENONS_MEET`
TENONS_MEET_GAP = 1.0  # mm: `wood.tenons_meet`'s default gap, `TENONS_MEET`


def dovetail_slope(material: str | None) -> float:
    """The default slope of dovetails in `material` (run per unit rise, `DOVETAIL_SLOPE`): 1:6 in a softwood, 1:8
    otherwise (a hardwood, or a material aicad has no species for)."""
    return DOVETAIL_SLOPE["softwood" if material in SOFTWOODS else "hardwood"]


# --- a grown wooden part's rules (grown bodies spec §5a: `Process.grow`) ---------------------------------------------

EN_338 = Source("EN 338:2016, structural timber, strength classes (tables 1 and 2)", "characteristic values: C16 "
                "f_t,0 8.5, f_t,90 0.4, f_c,0 17, f_c,90 2.2MPa, E0,mean 8.0, E90,mean 0.27GPa; C24 f_t,0 14.5, f_t,90 "
                "0.4, f_c,0 21, f_c,90 2.5MPa, E0,mean 11.0, E90,mean 0.37GPa; D30 f_t,0 18, f_t,90 0.6, f_c,0 24, "
                "f_c,90 5.3MPa, E0,mean 11.0, E90,mean 0.73GPa", "standard",
                note="from memory, unread: the standard is sold. A species of the wood kit is read as a strength "
                     "class it typically grades to (a softwood C24, a hardwood D30), an assumption: graded stock is "
                     "the framing kit's; a project's own figures replace them")
AICAD_ROUTER = Source("aicad's tool for a grown wooden part's outline", "a 1/4in (6.35mm) router bit or a narrow "
                      "bandsaw blade: openings no narrower than it, inside corners at its radius, members no thinner",
                      "typical", note="a design choice: the commonest small bit a woodshop's router takes; no source "
                                      "gives a least member for solid wood")
# strength class -> (f_t,0, f_c,0, E0,mean, f_t,90, f_c,90, E90,mean), MPa (`EN_338`)
STRENGTH_CLASSES = {
    "C16": (8.5, 17.0, 8000.0, 0.4, 2.2, 270.0),
    "C24": (14.5, 21.0, 11000.0, 0.4, 2.5, 370.0),
    "D30": (18.0, 24.0, 11000.0, 0.6, 5.3, 730.0),
}
SOFTWOODS = ("pine", "douglas_fir", "white_pine", "spf")  # read as C24; every other wood kit species as D30
ROUTER = 6.35  # mm, `AICAD_ROUTER`


def strength_class(material: str | None) -> str | None:
    """The EN 338 class a grown part of `material` is read as (`EN_338`): the framing kit's c16 and c24 their own, a
    softwood C24, another of the wood kit's species D30; None for a material that is no wood."""
    if not isinstance(material, str):
        return None
    if material.upper() in STRENGTH_CLASSES:
        return material.upper()
    if material in SOFTWOODS:
        return "C24"
    return "D30" if registry.material(material) is not None and registry.material(material).family == "wood" else None


def _hankinson(p: float, q: float, angle: float) -> float:
    if angle == 0.0:
        return p
    s, c = math.sin(math.radians(angle)) ** 2, math.cos(math.radians(angle)) ** 2
    return p * q / (p * s + q * c)


def grow_rules(part, profile, plane):
    """The wood process's `Process.grow`: a grown wooden part's `GrowRules`, its outline sawn or routed from a board.
    The grain is the part's declared `grain` (needed: an undeclared grain runs along the body's longest extent, which
    a body not yet grown does not have, so it is `grow-process`). Along the grain the strength class's tension,
    compression and modulus, across it theirs at right angles (`STRENGTH_CLASSES`: about 35 times weaker in tension),
    a member between them read by Hankinson's formula (`GrowRules.at`); a grain along the plane's normal (end grain)
    puts every member across it; a grain oblique to the plane holds along its projection with Hankinson's figures at
    its tilt. Members, openings and inside corners by the router's bit (`AICAD_ROUTER`); outside corners sharp; no
    taper; closed openings free; any direction (the allowables, not a rule, steer members along the grain)."""
    name = material_of(part, profile).value
    klass = strength_class(name)
    if klass is None:
        raise AicadError(f"{part.path} is a wood part grown in {name!r}, which is no wood the wood kit reads strength "
                         f"for (a species of its own, c16 or c24)", code="grow-process", path=part.path)
    axis, declared = grain_axis(part, (1.0, 1.0, 1.0))
    if not declared:
        raise AicadError(f"{part.path} is a wood part grown with no grain declared: give its class grain = \"x\" (the "
                         f"own axis the grain runs along) so the rules know which members run with it",
                         code="grow-process", path=part.path)
    t0, c0, e0, t90, c90, e90 = STRENGTH_CLASSES[klass]
    grain = tuple(1.0 if i == axis else 0.0 for i in range(3))
    if plane.along_normal(grain):
        return GrowRules(min_member=ROUTER, min_gap=ROUTER, inside_r=ROUTER / 2, outside_r=0.0, taper_deg=0.0,
                         hollows="free", tension=t90, compression=c90, modulus=e90)
    tilt = math.degrees(math.asin(min(1.0, abs(sum(a * b for a, b in zip(grain, plane.n))))))
    projected = tuple(a - grain[axis] * plane.n[axis] * b for a, b in zip(grain, plane.n))
    along = plane.angle(projected)
    t, c, e = (_hankinson(p, q, tilt) for p, q in ((t0, t90), (c0, c90), (e0, e90)))
    return GrowRules(min_member=ROUTER, min_gap=ROUTER, inside_r=ROUTER / 2, outside_r=0.0, taper_deg=0.0,
                     hollows="free", tension=t, compression=c, modulus=e, along=along, across=(t90, c90, e90))


def grow_text() -> str:
    """`aicad help grow_wood` (MCP aicad://reference/grow_wood): what the wood process does to a grown body."""
    rows = [f"    {k}: along {t0:g}/{c0:g}MPa, E {e0:g}MPa; across {t90:g}/{c90:g}MPa, E {e90:g}MPa"
            for k, (t0, c0, e0, t90, c90, e90) in STRENGTH_CLASSES.items()]
    return "\n".join([
        "A grown wooden part (process = \"wood\"): its outline sawn or routed from a board (aicad help grow)",
        "",
        "  grain                  the part's declared grain (grain = \"x\": the own axis it runs along), needed:",
        "                         with none, or a wood the kit reads no strength for, grow-process",
        "  allowables             the strength class's (EN 338), tension/compression along the grain and across it,",
        "                         a member between read by Hankinson's formula at its own angle; a grain along the",
        "                         plane's normal (end grain) puts every member across it",
        *rows,
        f"  least member and gap   a {ROUTER:g}mm (1/4in) bit or a narrow bandsaw blade",
        f"  corners                inside at the bit's radius ({ROUTER / 2:g}mm), outside sharp",
        "  taper                  none",
        "  hollows                free",
        "  directions             any: the allowables, not a rule, steer members along the grain where they pull",
        "  section                flat",
    ])
