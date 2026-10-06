"""The `cells` card: the round cells of IEC 60086 and ANSI C18.1, AA (R6/LR6), AAA (R03/LR03), C (R14/LR14) and D
(R20/LR20), and the bay that holds one between two battery contacts. Two spec constructors:

- `cell(size)`: one cell, its largest and least diameter and length and its terminals; `envelope()` is a `Part`, the
  cell's largest envelope, to place as context (a hand-modelled cell may follow the spec: its rules check it is the
  largest, and round);
- `holder(cell, count, contact)`: a bay for one cell between a spring contact (at the cell's flat negative end) and a
  button (at its positive button), `count` cells to the holder; `contact` a catalog spring contact (Keystone's, its
  mate the button: `KEYSTONE_209` with `KEYSTONE_228` for AA), by default the size's own, or a `(spring, button)` pair
  of `Contact`s of your own.

    from aicad.cards import cells
    spec = cells.holder("AA")
    g = spec.bay_length()                                                  # between the contacts' seats
    self.body = Box(24 * mm, g + 6 * mm, 20 * mm)
    self.axis = Datum.frame(at=(0 * mm, -g / 2, 20 * mm), normal="-y")      # the cut runs along +y
    self.bay = Extrude(Sketch.circle(spec.bay_diameter() / 2).on(self.axis), g, cut=True)
    self.follows(spec, bay=self.bay.side, negative_contact=self.bay.start, positive_contact=self.bay.end)

A contact's seat is the face it mounts on, facing the cell: a snap-on contact's panel's inner face, a plate contact's
wall (the faces Keystone's layout tables measure between); here the bay's two end walls. A contact role takes that
face, or the modelled contact (a part, drawn at rest as `spec.contact_envelope("negative")` draws it). The `bay` is
the bay's round face (`self.bay.side`) or a `Holes` bore. The optional `panel` is the edge a snap-on contact clips
over.

Every value is sourced; where each comes from, and which values the research corrected, is in
`docs/superpowers/research/cards/cells.md`. IEC 60086 itself is sold, not read: the cells' sizes come from the makers'
datasheets (Energizer, Duracell, Panasonic), which give the ANSI and IEC limits; where they differ (the AAA's least
length), the card takes the value most of them give (Decision 4). The contacts are Keystone's (the catalog's `Contact`s,
from its catalog M65), the conventions Energizer's design guides.

How the rules measure: the bay's diameter is its round face's (`Measure.diameter`), so a drafted (tapered) bay, as a
moulded holder has, has no one diameter and fails. The bay's length runs along the contacts' axis: a seat face's
normal, or, with both contacts modelled, the bay's own axis (`Measure.axis`), whichever way runs from the negative
contact to the positive. A seat face's position along it is its plane's (a drafted end wall is not parallel to the
other and fails); a modelled contact's seat is its face as drawn (its end nearest the cell) less its free reach. The
length between the two seats must take the longest cell with the spring pressed no further than the maker's own
layout presses it, and the shortest still pressing it. The rules do not check the bay's direction against the
contacts' axis. A panel's thickness is its edge face's smaller extent. A modelled cell's width is its body's span
across its axis in directions 10deg apart round it, so a square or hexagonal prism fails.

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass
from typing import ClassVar

from aicad.cards import (Card, CardError, Convention, Outcome, Role, Rule, Source, Sourced, Spec, register_card,
                         rule, sourced)
from aicad.cards._core import plain
from aicad.cards._geometry import add, box_middle, dot, mm_text, scale, sub, xyz
from aicad.catalog import (KEYSTONE_204, KEYSTONE_209, KEYSTONE_228, KEYSTONE_238, KEYSTONE_290, KEYSTONE_291,
                           KEYSTONE_5240, KEYSTONE_5241, KEYSTONE_5250, KEYSTONE_5251, Contact)
from aicad.catalog.data import ITEMS
from aicad.core.features import Extrude
from aicad.core.part import Part
from aicad.core.sketch import Sketch
from aicad.core.units import Length, Quantity, inch, mm
from aicad.profile import active_profile

register_card(Card(
    name="cells",
    title="Round cells and their bays (IEC 60086 / ANSI C18.1: AA, AAA, C, D) with Keystone battery contacts",
    summary="AA, AAA, C and D cells' largest and least sizes and terminals; the bay that holds one: at least the "
            "cell's largest diameter plus the allowance, its length between the contacts' seats taking the longest "
            "cell and still pressing the shortest within the spring's travel, a snap-on contact's panel 1.52 to "
            "1.78mm; reversal ribs, polarity marks, venting, a strain-relieved wire exit, series cells alternating.",
    keywords=("AA cell", "AAA cell", "AA battery", "AAA battery", "AA batteries", "AAA batteries", "C cell",
              "D cell", "C battery", "D battery", "battery holder", "battery box", "battery compartment",
              "battery bay", "battery contact", "IEC 60086", "ANSI C18.1", "LR6", "LR03", "LR14", "LR20", "R6",
              "R03", "Keystone", "cell holder"),
    specs=("cell", "holder"),
    module="aicad.cards.cells",
))

# generic words: found by `aicad catalog`, never a `card-available` hint on their own (an R6 screw, a C cell of a
# spreadsheet, a Keystone bracket)
WEAK_KEYWORDS = ("R6", "R03", "Keystone", "C cell", "D cell", "LR14", "LR20")

# --- sources (docs/superpowers/research/cards/cells.md, read 2026-10-06) -------------------------------------------

_DIMENSIONS = "industry standard dimensions"
ENERGIZER_AA = Source("Energizer E91 product datasheet (form E91NA1018)", _DIMENSIONS, "maker",
                      url="https://data.energizer.com/pdfs/e91.pdf")
ENERGIZER_AAA = Source("Energizer E92 product datasheet (form EBC-1103-M)", _DIMENSIONS, "maker",
                       url="https://data.energizer.com/pdfs/e92.pdf")
ENERGIZER_C = Source("Energizer E93 product datasheet (form E93GL1019)", _DIMENSIONS, "maker",
                     url="https://data.energizer.com/pdfs/e93.pdf")
ENERGIZER_D = Source("Energizer E95 product datasheet (form E95GL1019)", _DIMENSIONS, "maker",
                     url="https://data.energizer.com/pdfs/e95.pdf")
PANASONIC_AAA = Source("Panasonic Industrial LR03XWA datasheet (form AAAInd PEC-6.2009)", "industry standard "
                       "dimensions, B min (Duracell's MN2400 the same; Energizer's E92 43.3mm)", "maker",
                       url="https://api.pim.na.industrial.panasonic.com/file_stream/main/fileversion/3682")
_KEYSTONE = "https://keystone-europe.com/wp-content/uploads/catalog-keystone-europe.pdf"
KEYSTONE_SNAP = Source("Keystone Electronics catalog M65", "p. 14, snap-on contacts; p. 36, battery contacts layout "
                       "& mounting details", "maker", url=_KEYSTONE)
KEYSTONE_LAYOUT = Source("Keystone Electronics catalog M65", "pp. 36 and 37, battery contacts layout & mounting "
                         "details ('L' between the contacts' seats)", "maker", url=_KEYSTONE)
HINTS = Source("Energizer, Battery Compartment and Device Design Considerations", "industry standards (p. 7); "
               "battery interconnections (p. 8); battery reversal protection (p. 10); series (pp. 11 to 13)", "maker",
               url="https://data.energizer.com/wp-content/uploads/2021/02/designhints_catalog.pdf")
SAFETY = Source("Energizer, Design and Safety Considerations (Battery Operated Devices), March 2004", "pp. 1 to 3",
                "maker", url="https://data.energizer.com/pdfs/design_and_safety_considerations.pdf")
PRELOAD_SRC = Source("the makers' spring travel", "Keystone's layouts press the shortest standard cell's springs "
                     "1.2mm (AAA 204/238) to 12.7mm (D 5250/5251)", "typical",
                     note="Keystone publishes no spring rate, so no force can be computed: half a millimetre is "
                          "under the least of its own layouts' presses, and a bay a printer's 0.2mm long still "
                          "presses its cell")
E1 = Source("aicad 1e research, the battery box reference", "must-haves cell-bays and wire-exit", "typical",
            note="evals/tasks/fresh/battery_box/reference.md: a bay 0.2 to 0.5mm over the cell's largest; one "
                 "chamfered hole for the leads, a strain relief inside")

# --- values, one per line ----------------------------------------------------------------------------------------

AA_D_MIN = sourced(13.5 * mm, ENERGIZER_AA)     # Duracell MN1500, Panasonic LR6XWA the same
AA_D_MAX = sourced(14.5 * mm, ENERGIZER_AA)
AA_L_MIN = sourced(49.5 * mm, ENERGIZER_AA)     # ANSI's (Duracell, Panasonic US the same); Panasonic Europe's IEC 49.2
AA_L_MAX = sourced(50.5 * mm, ENERGIZER_AA)     # overall, the button's top to the negative end
AA_PIP_D = sourced(5.5 * mm, ENERGIZER_AA)      # the positive button at most this across ...
AA_PIP_H = sourced(1.0 * mm, ENERGIZER_AA)      # ... standing at least this proud of the shoulder
AA_NEG_D = sourced(7.0 * mm, ENERGIZER_AA)      # the flat negative end at least this across
AAA_D_MIN = sourced(9.5 * mm, ENERGIZER_AAA)
AAA_D_MAX = sourced(10.5 * mm, ENERGIZER_AAA)
AAA_L_MIN = sourced(43.5 * mm, PANASONIC_AAA)   # Decision 4: Panasonic and Duracell 43.5, Energizer 43.3
AAA_L_MAX = sourced(44.5 * mm, ENERGIZER_AAA)
AAA_PIP_D = sourced(3.8 * mm, ENERGIZER_AAA)
AAA_PIP_H = sourced(0.8 * mm, ENERGIZER_AAA)
AAA_NEG_D = sourced(4.3 * mm, ENERGIZER_AAA)
C_D_MIN = sourced(24.9 * mm, ENERGIZER_C)       # Duracell MN1400, Panasonic LR14XWA the same
C_D_MAX = sourced(26.2 * mm, ENERGIZER_C)
C_L_MIN = sourced(48.5 * mm, ENERGIZER_C)
C_L_MAX = sourced(50.0 * mm, ENERGIZER_C)
C_PIP_D = sourced(7.5 * mm, ENERGIZER_C)
C_PIP_H = sourced(1.5 * mm, ENERGIZER_C)
C_NEG_D = sourced(13.0 * mm, ENERGIZER_C)
D_D_MIN = sourced(32.3 * mm, ENERGIZER_D)       # Duracell MN1300, Panasonic LR20XWA the same
D_D_MAX = sourced(34.2 * mm, ENERGIZER_D)
D_L_MIN = sourced(59.5 * mm, ENERGIZER_D)
D_L_MAX = sourced(61.5 * mm, ENERGIZER_D)
D_PIP_D = sourced(9.5 * mm, ENERGIZER_D)
D_PIP_H = sourced(1.5 * mm, ENERGIZER_D)
D_NEG_D = sourced(18.0 * mm, ENERGIZER_D)
PANEL_MIN = sourced(0.060 * inch, KEYSTONE_SNAP)  # a snap-on contact clips over a panel 1.52mm ...
PANEL_MAX = sourced(0.070 * inch, KEYSTONE_SNAP)  # ... to 1.78mm thick
AA_PITCH = sourced(0.570 * inch, KEYSTONE_SNAP)   # the AA dual (290, 291): its button and spring 14.5mm apart
PRELOAD = sourced(0.5 * mm, PRELOAD_SRC, typical=True)  # the shortest cell presses the springs at least this
BAY_MARGIN = sourced(0.5 * mm, E1, typical=True)  # a bay may exceed the cell's largest plus the allowance by this
_LBF = 4.4482216152605  # newtons in a pound-force
FORCE_MIN = sourced(Quantity(round(0.5 * _LBF, 2), "force"), SAFETY)  # contact force at least half a pound-force ...
FORCE_MAX = sourced(Quantity(round(2 * _LBF, 2), "force"), SAFETY)  # ... up to two for rough handling, large cells

_TOL = 0.01  # mm: a modelled cell's size this close to the standard's is the standard's
_TURNS = 18  # directions round a modelled cell's axis (10deg apart over a half turn) where diameter spans it
_PARALLEL = 1e-6  # two seats' normals within this (as a cosine) of opposite face each other


def _range(lo: Quantity, hi: Quantity) -> str:
    """`2 to 3mm`: a band, its unit once."""
    return f"{lo.value:g} to {hi}"


def _q(x: float) -> Quantity:
    return Quantity(round(x, 6) + 0.0, "length")


def _allowance() -> Quantity:
    """The build's own clearance allowance (`[fits] clearance`), as `clearance()` adds it."""
    return active_profile().fits["clearance"]


# --- the cells -----------------------------------------------------------------------------------------------------

SIZES = {
    "AA": dict(iec="R6/LR6", d_min=AA_D_MIN, d_max=AA_D_MAX, l_min=AA_L_MIN, l_max=AA_L_MAX, pip_d=AA_PIP_D,
               pip_h=AA_PIP_H, neg_d=AA_NEG_D),
    "AAA": dict(iec="R03/LR03", d_min=AAA_D_MIN, d_max=AAA_D_MAX, l_min=AAA_L_MIN, l_max=AAA_L_MAX, pip_d=AAA_PIP_D,
                pip_h=AAA_PIP_H, neg_d=AAA_NEG_D),
    "C": dict(iec="R14/LR14", d_min=C_D_MIN, d_max=C_D_MAX, l_min=C_L_MIN, l_max=C_L_MAX, pip_d=C_PIP_D,
              pip_h=C_PIP_H, neg_d=C_NEG_D),
    "D": dict(iec="R20/LR20", d_min=D_D_MIN, d_max=D_D_MAX, l_min=D_L_MIN, l_max=D_L_MAX, pip_d=D_PIP_D,
              pip_h=D_PIP_H, neg_d=D_NEG_D),
}
# each size's contacts: (the spring, the button), Keystone's own pairs; the AA's dual links two bays in series
CONTACTS = {"AA": (KEYSTONE_209, KEYSTONE_228), "AAA": (KEYSTONE_204, KEYSTONE_238),
            "C": (KEYSTONE_5241, KEYSTONE_5240), "D": (KEYSTONE_5251, KEYSTONE_5250)}
DUALS = {"AA": (KEYSTONE_290, KEYSTONE_291)}


def _sizes_text(field: str, other: str) -> str:
    """Each size's two values, from the constants: `AA 5.5 to 7mm, AAA 3.8 to 4.3mm, ...`."""
    return ", ".join(f"{size} {_range(v[field], v[other])}" for size, v in SIZES.items())


# --- the cell's rules ----------------------------------------------------------------------------------------------

@rule("length", "the modelled cell is the standard's longest, along its axis (the base's normal) from its flat "
      "negative end to the top of its button", source=HINTS, needs=("body", "base"))
def cell_length(m, spec):
    n = m.normal("base")
    lo, hi = (q.value for q in m.span("body", n))
    length = hi - lo
    return Outcome(abs(length - spec.l_max.value) <= _TOL + 1e-9, f"{mm_text(length)} long",
                   f"{spec.l_max} long (the {spec.size}'s longest)")


@rule("diameter", "the modelled cell is round and the standard's widest across its axis: as wide in every direction "
      "round it", source=HINTS, needs=("body", "base"))
def cell_diameter(m, spec):
    """The body's span across its axis (the base's normal), in `_TURNS` directions 10deg apart round it from the base's
    own axes: a round cell is as wide every way, a square or hexagonal prism is wider across its corners."""
    e1, e2 = m.extent_axes("base")
    widths = []
    for k in range(_TURNS):
        t = math.pi * k / _TURNS
        lo, hi = (q.value for q in m.span("body", add(scale(e1, math.cos(t)), scale(e2, math.sin(t)))))
        widths.append(hi - lo)
    least, most = min(widths), max(widths)
    ok = all(abs(w - spec.d_max.value) <= _TOL + 1e-9 for w in widths)
    measured = f"{mm_text(least)} across" if most - least <= _TOL else (
        f"{mm_text(least)} to {mm_text(most)} across, not round")
    return Outcome(ok, measured, f"{spec.d_max} across every way (the {spec.size}'s widest, round)")


STANDARD = Convention("standard", "The bay and the contacts are sized from the standard's limits, not from a cell "
                      "measured on the bench: the bay takes the largest cell (envelope()), the springs still press "
                      "the shortest.", SAFETY)


@dataclass(frozen=True)
class Cell(Spec):
    """One round cell of IEC 60086 / ANSI C18.1 (`size` AA, AAA, C or D; `iec` its designations): `d_min` to
    `d_max` across, `l_min` to `l_max` long overall, its positive button at most `pip_d` across and at least
    `pip_h` proud, its flat negative end at least `neg_d` across. `envelope()` is the largest cell as a `Part`."""

    card: ClassVar[str] = "cells"
    roles: ClassVar[tuple[Role, ...]] = (
        Role("body", "part", "a cell modelled by hand (spec.envelope() is the largest, and follows nothing)"),
        Role("base", "face", "the modelled cell's flat negative end: its normal is the cell's axis"),
    )
    rules: ClassVar[tuple[Rule, ...]] = (cell_length, cell_diameter)
    conventions: ClassVar[tuple[Convention, ...]] = (STANDARD,)

    size: str
    iec: str
    d_min: Sourced
    d_max: Sourced
    l_min: Sourced
    l_max: Sourced
    pip_d: Sourced
    pip_h: Sourced
    neg_d: Sourced

    def envelope(self) -> Part:
        """The cell's largest envelope, a `Part` to place as context (`process = "none"`): a can `d_max` across
        and a button `pip_d` across and `pip_h` tall on it, `l_max` long overall, its negative end at z=0 and its
        axis +z; ports `negative` (that end), `positive` (the button's top) and `side` (the can's round side).
        Context only: it follows nothing. Place it in its bay (`self.cell = spec.envelope().at(...)`) and check
        `no_interference` with the holder."""
        return ENVELOPES[self.size]()


class CellEnvelope(Part):
    """A round cell's largest envelope (`cells.cell(size).envelope()`): the can, its button on top, its negative end
    at z=0, its axis +z. Bought in: `process = "none"`; context only, it follows no spec."""

    process = "none"
    size = "AA"

    def build(self):
        spec = cell(self.size)
        self.can = Extrude(Sketch.circle(plain(spec.d_max) / 2), plain(spec.l_max) - plain(spec.pip_h))
        self.button = Extrude(Sketch.circle(plain(spec.pip_d) / 2).on(self.can.end), plain(spec.pip_h))
        self.port("negative", self.can.start)
        self.port("positive", self.button.end)
        self.port("side", self.can.side)


class AACell(CellEnvelope):
    """An AA cell's largest envelope: 14.5 x 50.5mm."""

    size = "AA"


class AAACell(CellEnvelope):
    """An AAA cell's largest envelope: 10.5 x 44.5mm."""

    size = "AAA"


class CCell(CellEnvelope):
    """A C cell's largest envelope: 26.2 x 50mm."""

    size = "C"


class DCell(CellEnvelope):
    """A D cell's largest envelope: 34.2 x 61.5mm."""

    size = "D"


ENVELOPES = {"AA": AACell, "AAA": AAACell, "C": CCell, "D": DCell}


class ContactEnvelope(Part):
    """A battery contact at rest, as a box (`Holder.contact_envelope()`): `width` x `height` on its seat, `reach`
    deep, its seat at z=0 (port `seat`, facing -z) and its contact face at z=`reach` (port `face`). Bought in:
    `process = "none"`."""

    process = "none"
    width: Length = 7.9 * mm
    height: Length = 12 * mm
    reach: Length = 6.5 * mm

    def build(self):
        self.body = Extrude(Sketch.rect(self.width, self.height), self.reach)
        self.port("seat", self.body.start)
        self.port("face", self.body.end)


# --- the holder's rules --------------------------------------------------------------------------------------------

@rule("bay-diameter", "the bay's round face is at least the cell's largest diameter plus the project's clearance "
      f"allowance, at most that and {BAY_MARGIN}", source=SAFETY, needs=("bay",))
def bay_diameter(m, spec):
    a = _allowance()
    lo = plain(spec.d_max) + a
    hi = lo + plain(spec.bay_margin)
    want = (f"{lo} to {hi} (the {spec.size}'s largest, {spec.d_max}, plus the {a} allowance, up to "
            f"{spec.bay_margin} more)")
    try:
        d = m.diameter("bay")
    except CardError as err:
        if err.code != "not-measurable":
            raise
        return Outcome(False, f"no one diameter: {err.message} (bind the bay's round face: a bore's wall, a curved "
                       "floor)", want)
    return Outcome(lo.value - 1e-9 <= d.value <= hi.value + 1e-9, d, want)


def _seat(m, role: str, axis, reach: float, near: int) -> float:
    """A contact's seat along `axis`: a face's plane, or a modelled contact's face as drawn (its end `near` the cell:
    the span's 1 for the negative end, 0 for the positive) less its free `reach` toward its seat."""
    if m.kind(role) == "part":
        end = m.span(role, axis)[near].value
        return end - reach if near == 1 else end + reach
    return dot(xyz(m.center(role)), axis)


def _axis(m):
    """The bay's axis, a unit vector from the negative contact toward the positive, or why there is none: a seat
    face's normal (the negative's, else the positive's reversed), or, with both contacts modelled, the bay's own axis
    (its round faces'), turned to run from the negative contact toward the positive: the line between the two
    contacts would lean with a contact set off the axis."""
    kn, kp = m.kind("negative_contact"), m.kind("positive_contact")
    if kn != "part" and kp != "part":
        a, b = m.normal("negative_contact"), m.normal("positive_contact")
        if dot(a, b) > -1 + _PARALLEL:
            return "the two seats do not face each other: their faces are not parallel and opposite"
        return a
    if kn != "part":
        return m.normal("negative_contact")
    if kp != "part":
        return scale(m.normal("positive_contact"), -1.0)
    try:
        a = m.axis("bay")
    except CardError as err:
        if err.code != "not-measurable":
            raise
        return f"both contacts are modelled parts, so the axis is the bay's, and it has none: {err.message}"
    line = sub(box_middle(m.bbox("positive_contact")), box_middle(m.bbox("negative_contact")))
    along = dot(line, a)
    if abs(along) < 1e-9:
        return "the two modelled contacts lie side by side across the bay's axis, not at its ends"
    return a if along > 0 else scale(a, -1.0)


@rule("bay-length", "between the contacts' seats, the bay takes the cell's longest with the spring pressed no further "
      "than the maker's own layout presses it, and the cell's shortest still presses the spring at least "
      f"{PRELOAD}", source=KEYSTONE_LAYOUT, needs=("bay", "negative_contact", "positive_contact"))
def bay_length(m, spec):
    """The length between the two seats along the bay's axis, against `bay_range()`: on a failure, the cause, the
    spring's reach with the longest cell (too short) or with the shortest (too long)."""
    lo, hi = (q.value for q in spec.bay_range())
    want = (f"{mm_text(lo)} to {mm_text(hi)} between the seats (the {spec.size}'s {_range(spec.l_min, spec.l_max)}, "
            f"{spec.spring} {mm_text(spec.spring_free.value)} free and pressed to {mm_text(spec.spring_working.value)} "
            f"at most, {spec.button} {mm_text(spec.button_reach.value)})")
    axis = _axis(m)
    if isinstance(axis, str):
        return Outcome(False, axis, want)
    gap = (_seat(m, "positive_contact", axis, spec.button_reach.value, 0)
           - _seat(m, "negative_contact", axis, spec.spring_free.value, 1))
    measured = f"{mm_text(gap)} between the seats"
    if gap <= 0:
        return Outcome(False, f"{measured}: the positive contact's seat is not in front of the negative's (a seat "
                       "bound to a face that faces away from the bay?)", want)
    if gap < lo - 1e-9:
        reach = gap - spec.l_max.value - spec.button_reach.value
        return Outcome(False, f"{measured}: the longest cell presses the spring to {mm_text(reach)}, past the "
                       f"{mm_text(spec.spring_working.value)} the maker's layout presses it to", want)
    if gap > hi + 1e-9:
        press = spec.spring_free.value + spec.button_reach.value - (gap - spec.l_min.value)
        return Outcome(False, f"{measured}: the shortest cell presses the spring {mm_text(max(press, 0.0))}"
                       + (", not at all: it rattles" if press <= 0 else f", under {spec.preload}"), want)
    return Outcome(True, measured, want)


@rule("panel", f"the panel edge a snap-on contact clips over is {_range(PANEL_MIN, PANEL_MAX)} thick (Keystone's "
      "snap-on contacts) and at least as long as the contact is wide", source=KEYSTONE_SNAP, needs=("panel",))
def panel(m, spec):
    if spec.panel_min is None:
        return Outcome(False, f"{spec.spring} and {spec.button} are plate contacts, mounted on a wall: they clip "
                       "over no panel (bind no panel)", "no panel")
    width = max(spec.spring_width.value, spec.button_width.value)
    want = (f"{_range(spec.panel_min, spec.panel_max)} thick, at least {mm_text(width)} long (the {spec.spring} "
            f"and {spec.button})")
    try:
        long, short = (q.value for q in m.extent("panel"))
    except CardError as err:
        if err.code != "not-measurable":
            raise
        return Outcome(False, f"not one flat edge: {err.message}", want)
    ok = (spec.panel_min.value - 1e-9 <= short <= spec.panel_max.value + 1e-9 and long >= width - 1e-9)
    return Outcome(ok, f"{mm_text(short)} thick, {mm_text(long)} long", want)


# --- the holder's conventions --------------------------------------------------------------------------------------

REVERSAL = Convention("reversal-ribs", "Ribs round each positive contact leave an opening wider than the cell's "
                      "button and narrower than its flat negative end (" + _sizes_text("pip_d", "neg_d") + "), and "
                      "stand no further in front of the contact than the button stands proud of the cell "
                      f"({AA_PIP_H} on an AA): a reversed cell cannot touch its contact. In a string of three or more "
                      "a reversed cell is charged by the others and vents (spec.rib_opening()).", HINTS)
POLARITY = Convention("polarity", "A + and a - mark at each bay's ends, molded in (embossed or debossed), and the "
                      "cell type named on the holder; no sharp edge in the bay that could cut a cell's label and "
                      "short its can.", SAFETY)
VENT = Convention("vent", "The holder is not sealed: alkaline cells give off a little hydrogen and must breathe, "
                  "so a sealed box needs a vent (the wire exit or a gap is enough); say so.", SAFETY)
WIRE_EXIT = Convention("wire-exit", "The two leads leave from the string's end contacts' solder ears through one "
                       "hole sized from the wire, its edges chamfered or rounded so the insulation does not chafe, "
                       "with a strain relief inside (a post or zig-zag the leads wrap round, a tie anchor) so a pull "
                       "never reaches the solder joints.", E1)
SERIES = Convention("series", "Cells in series alternate end for end, each bay with its spring at the cell's flat "
                    "negative end and its button at the positive; the string's two end contacts carry the leads. Say "
                    "the voltage, the count times a cell's nominal voltage (less with NiMH cells).", HINTS)
LINKS = Convention("links", f"Keystone's AA dual (290 or 291) links neighbouring bays, its button and spring "
                   f"{AA_PITCH} apart: the bays lie at its pitch, or the docstring says why not (and other sizes are "
                   "linked by wire between their contacts' solder ears).", KEYSTONE_SNAP)
FORCE = Convention("force", f"Each contact presses its cell with {FORCE_MIN.value:g} to {FORCE_MAX} (half a "
                   "pound-force for small cells and light handling, two for large cells or rough handling): the "
                   "spring's press in bay-length gives it; say so as the reason a cell does not rattle along its "
                   "length.", SAFETY)


@dataclass(frozen=True)
class Holder(Spec):
    """A bay for one `size` cell (of `count` in the holder) between `spring` (at its flat negative end) and
    `button` (at its positive button): the bay `d_max` across plus the allowance (up to `bay_margin` more), its
    length between the contacts' seats from `bay_range()`: the longest cell (`l_max`) with the spring pressed to
    `spring_working` at most, the shortest (`l_min`) still pressing it `preload`. A snap-on contact's panel is
    `panel_min` to `panel_max` thick (None: plate contacts); `link` names the dual that joins two bays, `pitch`
    apart."""

    card: ClassVar[str] = "cells"
    roles: ClassVar[tuple[Role, ...]] = (
        Role("bay", "face or pattern", "the bay's round face (a bore's wall, a curved floor, self.bay.side): its "
                                       "diameter is the bay's; or a Holes bore"),
        Role("negative_contact", "face or part", "the spring contact's seat, the face it mounts on facing the cell "
                                                 "(a snap-on contact's panel's inner face, a plate contact's wall); "
                                                 "or the modelled contact, at rest (spec.contact_envelope())"),
        Role("positive_contact", "face or part", "the button contact's seat, as negative_contact's; or the "
                                                 "modelled button"),
        Role("panel", "face", "the edge face of the panel a snap-on contact clips over", optional=True),
    )
    rules: ClassVar[tuple[Rule, ...]] = (bay_diameter, bay_length, panel)
    conventions: ClassVar[tuple[Convention, ...]] = (REVERSAL, POLARITY, VENT, WIRE_EXIT, SERIES, LINKS, FORCE)

    size: str
    count: int
    spring: str
    button: str
    link: str | None
    d_max: Sourced
    l_min: Sourced
    l_max: Sourced
    pip_d: Sourced
    pip_h: Sourced
    neg_d: Sourced
    spring_free: Sourced
    spring_working: Sourced
    spring_width: Sourced
    spring_height: Sourced
    button_reach: Sourced
    button_width: Sourced
    button_height: Sourced
    panel_min: Sourced | None
    panel_max: Sourced | None
    pitch: Sourced | None
    layout: Sourced | None
    bay_margin: Sourced
    preload: Sourced
    force_min: Sourced
    force_max: Sourced

    def bay_range(self) -> tuple[Quantity, Quantity]:
        """The least and the most length between the contacts' seats: the longest cell plus the spring pressed to
        `spring_working` and the button's reach, and the shortest cell plus the spring's free reach and the button's,
        less `preload`."""
        lo = self.l_max.value + self.spring_working.value + self.button_reach.value
        hi = self.l_min.value + self.spring_free.value + self.button_reach.value - self.preload.value
        return _q(lo), _q(hi)

    def bay_length(self) -> Quantity:
        """The length to draw between the contacts' seats: the middle of `bay_range()`."""
        lo, hi = self.bay_range()
        return _q((lo.value + hi.value) / 2)

    def bay_diameter(self, allowance: Quantity | None = None) -> Quantity:
        """The bay's diameter: the cell's largest plus `allowance` (default: the build's `[fits] clearance`, as
        `clearance()` adds it). The `bay-diameter` rule allows up to `bay_margin` more."""
        a = _allowance() if allowance is None else allowance
        return plain(self.d_max) + a

    def rib_opening(self) -> tuple[Quantity, Quantity]:
        """The reversal ribs' opening round the positive contact: over the button's largest (`pip_d`), under the
        flat negative end's least (`neg_d`). Its middle is a good opening to draw."""
        return plain(self.pip_d), plain(self.neg_d)

    def contact_envelope(self, end: str = "negative") -> Part:
        """The `end` contact ("negative": the spring, "positive": the button) at rest, as a box: its outline on its
        seat, its free reach deep, its seat at z=0 and its face at +z. Place it on its seat, facing the cell, and
        bind it as that end's contact role."""
        if end not in ("negative", "positive"):
            raise CardError(f"contact_envelope({end!r}): the end is \"negative\" (the spring) or \"positive\" (the "
                            "button)", code="unknown-spec")
        if end == "negative":
            return ContactEnvelope(width=plain(self.spring_width), height=plain(self.spring_height),
                                   reach=plain(self.spring_free))
        return ContactEnvelope(width=plain(self.button_width), height=plain(self.button_height),
                               reach=plain(self.button_reach))


# --- the constructors ----------------------------------------------------------------------------------------------

def _size(size) -> str:
    if not isinstance(size, str) or size not in SIZES:
        raise CardError(f"cells: no cell {size!r}: the cells are \"AA\" (R6/LR6), \"AAA\" (R03/LR03), \"C\" "
                        "(R14/LR14) and \"D\" (R20/LR20)", code="unknown-spec")
    return size


def _count(n) -> int | None:
    """A count as `holder()` takes it: a positive int, or an integral float (`2.0`, as 2), else None."""
    if isinstance(n, bool):
        return None
    if isinstance(n, float) and n.is_integer():
        n = int(n)
    return n if isinstance(n, int) and n >= 1 else None


def cell(size: str = "AA") -> Cell:
    """A round cell: `size` "AA", "AAA", "C" or "D"; its largest and least sizes and terminals, and `envelope()`."""
    size = _size(size)
    return Cell(size, size=size, **SIZES[size])


def _source(contact: Contact) -> Source:
    """Where a contact's values come from: its maker's drawing for a catalog contact, the author's own otherwise."""
    if contact in ITEMS:
        return Source(contact.source, f"{contact.maker} {contact.name.rpartition('_')[2]}", "maker", url=contact.url)
    return Source(contact.source, f"{contact.maker}, {contact.name}", "typical",
                  note=f"{contact.name} is a Contact of the author's own: its values are as given, not the catalog's")


def _pair(size: str, contact) -> tuple[Contact, Contact]:
    """`(the spring, the button)` for a bay: the size's own; `contact` (a spring, or a button) and its mate; or a
    `(spring, button)` pair given as such (contacts of your own)."""
    if contact is None:
        return CONTACTS[size]
    if isinstance(contact, tuple):
        if len(contact) != 2 or not all(isinstance(c, Contact) for c in contact):
            raise CardError(f"cells.holder: a pair of contacts is (spring, button), two Contacts, got {contact!r}",
                            code="unknown-spec")
        spring, button = contact
        if spring.style != "spring" or button.style != "button":
            raise CardError(f"cells.holder: the pair is (spring, button): {spring} is a {spring.style} contact and "
                            f"{button} a {button.style}", code="unknown-spec")
        for c in contact:
            if c.cell != size:
                raise CardError(f"cells.holder({size!r}): {c} is for {c.cell} cells", code="unknown-spec")
        return spring, button
    if not isinstance(contact, Contact):
        raise CardError(f"cells.holder: contact is a catalog Contact (aicad catalog contact: KEYSTONE_209 and the "
                        f"rest), or a (spring, button) pair of your own, got {contact!r}", code="unknown-spec")
    if contact.cell != size:
        raise CardError(f"cells.holder({size!r}): {contact} is for {contact.cell} cells", code="unknown-spec")
    if contact.style == "dual":
        raise CardError(f"cells.holder: {contact} is a dual, which links two bays; name the bay's end spring "
                        f"({CONTACTS[size][0]})", code="unknown-spec")
    mate = next((c for c in ITEMS if isinstance(c, Contact) and c.name == contact.mate), None)
    if mate is None or mate.style == contact.style:
        other = "button" if contact.style == "spring" else "spring"
        raise CardError(f"cells.holder: {contact} names no mate in the catalog (its {other}); give the pair: "
                        f"cells.holder({size!r}, 1, (spring, button))", code="unknown-spec")
    return (contact, mate) if contact.style == "spring" else (mate, contact)


def holder(cell: str = "AA", count: int = 1, contact: Contact | tuple[Contact, Contact] | None = None) -> Holder:
    """A bay for one cell between a spring and a button contact, in a holder of `count` cells.

    `cell` is "AA", "AAA", "C" or "D"; `contact` a catalog spring (or button) contact, its mate the other, by default
    the size's own Keystone pair (AA 209 and 228, AAA 204 and 238, C 5241 and 5240, D 5251 and 5250); or a
    `(spring, button)` pair of `Contact`s of your own."""
    size, n = _size(cell), _count(count)
    if n is None:
        raise CardError(f"cells.holder({cell!r}, {count!r}): count is how many cells, a whole number from 1",
                        code="unknown-spec")
    spring, button = _pair(size, contact)
    s, b = _source(spring), _source(button)
    values = SIZES[size]
    dual = DUALS.get(size) if n > 1 else None
    snap = spring.panel_min is not None and button.panel_min is not None
    return Holder(f"{n} x {size} ({spring}, {button})", size=size, count=n, spring=spring.name, button=button.name,
                  link=" or ".join(str(c) for c in dual) if dual else None,
                  d_max=values["d_max"], l_min=values["l_min"], l_max=values["l_max"], pip_d=values["pip_d"],
                  pip_h=values["pip_h"], neg_d=values["neg_d"],
                  spring_free=sourced(spring.spring_free, s), spring_working=sourced(spring.spring_working, s),
                  spring_width=sourced(spring.width, s), spring_height=sourced(spring.height, s),
                  button_reach=sourced(button.button_reach, b), button_width=sourced(button.width, b),
                  button_height=sourced(button.height, b),
                  panel_min=sourced(spring.panel_min, s) if snap else None,
                  panel_max=sourced(spring.panel_max, s) if snap else None,
                  pitch=AA_PITCH if dual else None,
                  layout=sourced(spring.layout, s) if spring.layout is not None else None,
                  bay_margin=BAY_MARGIN, preload=PRELOAD, force_min=FORCE_MIN, force_max=FORCE_MAX)


EXAMPLES = (cell("AA"), cell("AAA"), cell("C"), cell("D"), holder("AA", 4), holder("AAA", 2), holder("C", 2),
            holder("D", 1))
