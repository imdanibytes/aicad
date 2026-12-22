"""The cabinet kit's catalogue rows and its plain maths (`aicad.kits.cabinet`): door and window gaskets, a brush
strip, a cable gland's clamping range, a cable sleeve that gathers a bundle for one, a filter fan and its outlet
grille, each a frozen row with its `Source`; and the sums the checks make of them (a gasket's compression, a bundle's diameter, a free area against another).

Every figure here is a catalogue row's: the cabinet makers' and seal makers' usual values, labelled `typical` where
no one maker's sheet was read (the cloud box cannot open most of their sites), `maker` where one was (the M16 gland,
read for `aicad.kits.devices.GLAND_M16`). Lengths are plain mm floats, areas mm², flows m³/h.

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass
from typing import ClassVar

from aicad.core.sources import Source
from aicad.kits.devices import GLAND_M16 as _PANEL_M16

# --- the rows ------------------------------------------------------------------------------------------------------

SPONGE_EPDM = Source(
    "EPDM sponge door seals: the seal makers' working range for a closed-cell D or bulb profile",
    "compressed 25 to 50% of its free height in use", "typical",
    note="the range the makers of closed-cell EPDM sponge profiles give for a door or lid seal (less does not seal "
         "against dust and splashes, more sets the cells and the seal takes a permanent set); no one maker's sheet "
         "was read on the day")
SOLID_EPDM = Source(
    "solid EPDM glazing strip: the elastomer flat seal's range",
    "compressed 15 to 35% of its thickness", "typical",
    note="the gasket makers' usual range for a solid rubber strip clamped flat (the fluid kit's flat seals use the "
         "same: ASME VIII-1 Appendix 2 and the makers' range); no one maker's sheet was read on the day")
BRUSH_STRIP = Source(
    "a cable entry brush plate (a nylon brush strip in a steel frame), the cabinet makers' usual",
    "a slot the bristles close from both long sides; it holds a bundle up to the slot's width and keeps chips "
    "and coarse dust out, not water (no IP rating above IP2x)", "typical",
    note="the common brush entry plates of control cabinets (a 100 x 30mm slot in a frame screwed over a cut-out); "
         "no one maker's sheet was read on the day")
FILTER_FAN = Source(
    "a 120mm 24V DC filter fan for a cabinet wall (the size class of Rittal's SK 3238 and Pfannenberg's PF 11000, "
    "and their like)",
    "frame 150 x 150mm over a 125 x 125mm cut-out, 75mm deep inside; about 55m³/h free-blowing; its louvred grille's "
    "free area about 85cm²; a G3 filter mat behind the grille", "typical",
    note="figures of the class, not of one model: no maker's sheet was read on the day. A fan's matching outlet "
         "grille has the same frame and cut-out")
OUTLET_GRILLE = Source(
    "a 120mm cabinet outlet filter (the louvred grille and filter mat that pairs with a 120mm filter fan)",
    "frame 150 x 150mm over a 125 x 125mm cut-out, about 20mm deep inside; free area about 85cm²", "typical",
    note="the outlet filter a cabinet maker sells with its 120mm filter fan, of the same size; no maker's sheet "
         "was read on the day")
GLAND_RANGE = Source(_PANEL_M16.source, "cable 4 to 10mm (its clamping range)", "maker")
BRAIDED_SLEEVE = Source(
    "expandable braided PET cable sleeving, 10mm nominal (the class of HellermannTyton's HEGP and Techflex's "
    "Flexo PET, and their like)",
    "closes on a bundle of about 6 to 10mm; its braid about 0.5mm thick", "typical",
    note="figures of the class, not of one maker's sheet (none read on the day): an expandable sleeve's range "
         "runs from its relaxed diameter to about half as much again; the braid is a few tenths of a millimetre")


@dataclass(frozen=True, repr=False)
class GasketRow:
    """A sealing strip: `name`, its `profile` (words), its `width` and `free` height (mm), the `compression` range it
    works in (shares of its free height, low to high), its `material` and `colour`, and its `source`."""

    kind: ClassVar[str] = "gasket"  # a Part param type, as catalogue items are

    name: str
    profile: str
    width: float
    free: float
    compression: tuple
    material: str
    colour: str
    source: Source

    def __str__(self) -> str:
        return self.name

    __repr__ = __str__

    def height_at(self, share: float) -> float:
        """Its height (mm) compressed by `share` of its free height."""
        return self.free * (1.0 - share)

    @property
    def middle(self) -> float:
        """The middle of its working range: the compression a frame is designed to."""
        lo, hi = self.compression
        return (lo + hi) / 2


@dataclass(frozen=True, repr=False)
class BrushRow:
    """A brush entry plate: its `slot` (length, width) the cables pass, its `frame` (length, width, thickness) over
    the panel's cut-out, the `cut` it fits (length, width), the largest `bundle` (mm across) it closes on, and its
    `source`. The bristles meet down the slot's middle."""

    kind: ClassVar[str] = "brush"

    name: str
    slot: tuple
    frame: tuple
    cut: tuple
    bundle: float
    seal: float  # the frame's foam gasket's width round the cut-out (mm): the overlap it needs
    source: Source

    def __str__(self) -> str:
        return self.name

    __repr__ = __str__


@dataclass(frozen=True, repr=False)
class GlandRow:
    """A cable gland: its `hole` (mm) in the panel, the cable diameters it clamps (`clamp`, low to high), one cable
    each, and its `source`."""

    kind: ClassVar[str] = "gland"

    name: str
    hole: float
    clamp: tuple
    source: Source

    def __str__(self) -> str:
        return self.name

    __repr__ = __str__


@dataclass(frozen=True, repr=False)
class SleeveRow:
    """A cable sleeve that gathers a bundle into one round cable for a gland: the bundle diameters it closes on
    (`fits`, low to high, mm), its `wall` (mm: the sleeve's outside is the bundle's diameter plus twice it), and its
    `source`."""

    kind: ClassVar[str] = "sleeve"

    name: str
    fits: tuple
    wall: float
    source: Source

    def __str__(self) -> str:
        return self.name

    __repr__ = __str__

    def over(self, bundle_d: float) -> float:
        """The sleeve's outside diameter (mm) on a bundle `bundle_d` across: at least its relaxed diameter."""
        return max(bundle_d, self.fits[0]) + 2 * self.wall


@dataclass(frozen=True, repr=False)
class FanRow:
    """A wall vent: a filter fan (`flow` m³/h over 0) or a passive grille (`flow` 0). `frame` (side, thickness) its
    louvred frame outside, `cut` its square cut-out, `depth` its body inside the wall, `free_area` (mm²) the
    louvres' free cross-section, `seal` the frame's gasket width round the cut-out (the overlap it needs), and its
    `source`."""

    kind: ClassVar[str] = "vent"

    name: str
    frame: tuple
    cut: float
    depth: float
    free_area: float
    flow: float
    seal: float
    source: Source

    def __str__(self) -> str:
        return self.name

    __repr__ = __str__

    @property
    def is_fan(self) -> bool:
        return self.flow > 0


DOOR_GASKET = GasketRow("EPDM sponge D-profile 12 x 10mm, self-adhesive", "a closed-cell D profile", 12.0, 10.0,
                        (0.25, 0.50), "rubber", "#111111", SPONGE_EPDM)
WINDOW_GASKET = GasketRow("solid EPDM strip 8 x 3mm, self-adhesive", "a flat strip", 8.0, 3.0, (0.15, 0.35),
                          "rubber", "#111111", SOLID_EPDM)
BRUSH_100 = BrushRow("brush entry plate, 100 x 30mm slot", (100.0, 30.0), (140.0, 70.0, 2.0), (104.0, 34.0), 30.0,
                     8.0, BRUSH_STRIP)
GLAND_M16 = GlandRow("M16 cable gland (LAPP SKINTOP ST-M M16x1.5)", float(_PANEL_M16.hole_d.value), (4.0, 10.0),
                     GLAND_RANGE)
FAN_120 = FanRow("120mm 24V DC filter fan", (150.0, 16.0), 125.0, 75.0, 8500.0, 55.0, 8.0, FILTER_FAN)
GRILLE_120 = FanRow("120mm outlet filter", (150.0, 16.0), 125.0, 20.0, 8500.0, 0.0, 8.0, OUTLET_GRILLE)

SLEEVE_PET_10 = SleeveRow("expandable braided PET sleeve, 10mm (6 to 10mm bundles)", (6.0, 10.0), 0.5, BRAIDED_SLEEVE)

GASKETS = {g.name: g for g in (DOOR_GASKET, WINDOW_GASKET)}

# --- the maths ------------------------------------------------------------------------------------------------------

FILL = 0.7  # a round bundle of cables fills about 70% of its circle (typical: a loose bundle's packing)


def compression(free: float, height: float) -> float:
    """The share a strip `free` mm high is compressed to `height` mm: 1 - height / free (below 0: it does not touch
    by that share of its height)."""
    return 1.0 - height / free


def within(share: float, band: tuple) -> bool:
    """`share` inside `band` (low, high), at a billionth's slack."""
    lo, hi = band
    return lo - 1e-9 <= share <= hi + 1e-9


def bundle(ods) -> float:
    """The diameter (mm) of a round bundle of cables of outside diameters `ods`, at `FILL` of its circle: one cable
    is its own diameter."""
    ods = [float(d) for d in ods]
    if len(ods) <= 1:
        return ods[0] if ods else 0.0
    return math.sqrt(sum(d * d for d in ods) / FILL)


def clamps(row, ods, sleeve=None) -> tuple[bool, str]:
    """Whether an entry `row` holds cables of outside diameters `ods`, and why not: a gland one cable within its
    clamping range, or (`sleeve`, a `SleeveRow`) a bundle gathered in a sleeve that closes on it, the sleeve's
    outside within the clamping range; a brush plate a bundle no wider than its slot."""
    if isinstance(row, GlandRow) and sleeve is not None:
        d = bundle(ods)
        lo, hi = row.clamp
        s0, s1 = sleeve.fits
        if d < s0 - 1e-9:
            return False, f"the bundle is Ø{d:.1f}mm, under its sleeve's {s0:g}mm: loose in it, so nothing holds it"
        if d > s1 + 1e-9:
            return False, f"the bundle is Ø{d:.1f}mm (at {FILL:.0%} fill), over its sleeve's {s1:g}mm"
        od = sleeve.over(d)
        if od < lo - 1e-9:
            return False, f"the sleeved bundle is Ø{od:.1f}mm, under its {lo:g}mm: it does not grip or seal"
        if od > hi + 1e-9:
            return False, f"the sleeved bundle is Ø{od:.1f}mm, over its {hi:g}mm: it does not go in"
        return True, (f"the bundle Ø{d:.1f}mm (at {FILL:.0%} fill) in its sleeve ({s0:g} to {s1:g}mm), Ø{od:.1f}mm "
                      f"sleeved, within {lo:g} to {hi:g}mm")
    if isinstance(row, GlandRow):
        lo, hi = row.clamp
        if len(ods) != 1:
            return False, f"a gland clamps one cable, {len(ods)} pass it"
        d = ods[0]
        if d < lo - 1e-9:
            return False, f"Ø{d:g}mm is under its {lo:g}mm: it does not grip or seal"
        if d > hi + 1e-9:
            return False, f"Ø{d:g}mm is over its {hi:g}mm: it does not go in"
        return True, f"Ø{d:g}mm within {lo:g} to {hi:g}mm"
    d = bundle(ods)
    if d > row.bundle + 1e-9:
        return False, f"the bundle is Ø{d:.1f}mm (at {FILL:.0%} fill), over its {row.bundle:g}mm slot"
    return True, f"the bundle Ø{d:.1f}mm (at {FILL:.0%} fill) within its {row.bundle:g}mm slot"


def outlets_enough(fans: list, outlets: list) -> bool:
    """Free areas (mm²): the outlets' together at least the fans'."""
    return sum(outlets) >= sum(fans) - 1e-9


__all__ = [
    "BRUSH_100",
    "DOOR_GASKET",
    "FAN_120",
    "GASKETS",
    "GLAND_M16",
    "GRILLE_120",
    "SLEEVE_PET_10",
    "WINDOW_GASKET",
    "BrushRow",
    "FanRow",
    "GasketRow",
    "GlandRow",
    "SleeveRow",
    "bundle",
    "clamps",
    "compression",
    "outlets_enough",
    "within",
]
