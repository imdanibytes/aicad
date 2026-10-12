"""A router's frame, bought in (R1 spec §2): aluminium T-slot extrusions (Misumi HFS5 and HFS6: their slot, section
properties and mass; the torsion constant item and Bosch publish for their own 40x40s, and a labelled 0.1·I where
Misumi publishes none), the T-nuts that sit in their slots and the corner brackets with Misumi's allowable loads.
Every value is a `Sourced` value or a `Factor` on its `Source`.

The numbers come from docs/superpowers/research/research_notes/Router drive parts and tool tip/
frame_motors_chains.md (retrieved 2026-10-12).

Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass, field
from typing import ClassVar

from aicad.cards._core import Source, sourced
from aicad.catalog import M3, M4, M5, M6, M8, Bolt
from aicad.core.units import Quantity, g, m, mm
from aicad.parts.data import _BoughtIn, _refuse

# --- sources --------------------------------------------------------------------------------------------------------

MISUMI_5 = Source("Misumi aluminium extrusions, 5 series (slot 6)", "p. 2-529 and 2-531/532: mass, A, Ix, Iy; the "
                  "drawing's Ø4.2 bore (M5) and slot callout", "maker",
                  url="https://stg0-my.misumi-ec.com/pdf/fa/2014/p2_529.pdf",
                  note="HFS5 is A6N01SS-T5 or 6005A-T5 (US page), EN AC-51400-T5 (German page): both T5")
MISUMI_6 = Source("Misumi aluminium extrusions, 6 series (slot 8)", "p. 2-571 (3030), 2-573 (3060): mass, A, Ix, Iy; "
                  "the drawing's Ø6.8 bore (M8)", "maker", url="https://stg0-my.misumi-ec.com/pdf/fa/2014/p2_571.pdf")
TORSION_TYPICAL = Source("an open T-slot profile's torsion constant", "It about 0.1 of its smaller I", "typical",
                         url="https://www.item24.com/en-gb/directlink/pro/2603",
                         note="assumed (R1 research): Misumi publishes no It; item's 20x20 has It/I 0.097, item's "
                              "and Bosch's 40x40s 0.13 to 0.15 (item Profile 8 40x40: It 1.88cm⁴ of Ix 13.96; Bosch "
                              "40x40L: 1.3 of 9.1). Never slice the profile: its centre bore reads as a closed cell")
SLOT_TYPICAL = Source("a T-slot's depth", "HFS5 6mm (the 2mm lip and the 4mm cavity of Misumi's slot callout), HFS6 "
                      "7mm (its callout)", "typical",
                      note="assumed: the slot is modelled as a straight channel its opening wide, so a T-nut's core "
                           "sits in it; the real cavity is wider under the lip")
END_TAP = Source("an extrusion's end tap", "15mm of thread in its centre bore", "typical",
                 note="assumed: Misumi names the tap (M5 in Ø4.2, M8 in Ø6.8), not its depth")
HYDRO = Source("Hydro EN AW-6063 data sheet", "E 69GPa, G 26GPa; EN 755-2 T5 (t ≤ 10mm) Rp0.2 130MPa", "maker",
               url="https://hydro.com/globalassets/08-about-hydro/hydro-worldwide/austria/nenzing/alloy-data-sheets/"
                   "hydro-en-aw-6063.pdf",
               note="the conservative T5 alloy of the T-slot families; Misumi's HFS alloys are stronger")


@dataclass(frozen=True, repr=False)
class ExtrusionSpec(_BoughtIn):
    """An aluminium T-slot extrusion: `w` (along its own x) x `h` (along y) on a `grid` (Misumi's module), a slot
    `slot` wide centred on each module of each side, `slot_depth` deep (modelled a straight channel); its section's
    `area`, `ix` (about its own x: its height bends about it, a 2040's strong axis) and `iy`, its torsion constant `j`
    (labelled: no maker publishes Misumi's), `mass_per_m`; each end tapped `tap` (the centre bore its drill)."""

    kind: ClassVar[str] = "extrusion"
    aliases: ClassVar[tuple[str, ...]] = ("extrusion", "t-slot", "tslot", "aluminium extrusion", "aluminum extrusion",
                                          "profile", "2020", "2040", "2080", "4040", "3030", "3060", "hfs5", "hfs6")

    name: str
    w: Quantity
    h: Quantity
    grid: Quantity  # not `module`: the catalog's reply keeps that key for the import's module
    slot: Quantity
    slot_depth: Quantity
    area: Quantity
    ix: Quantity
    iy: Quantity
    j: Quantity
    mass_per_m: Quantity
    tap: Bolt = M5
    source: str = field(default="", compare=False)

    @property
    def part(self) -> str:
        return f'Extrusion("{self.name}", length=...)'

    @property
    def material(self) -> str:
        """Its effective material (`aicad.process.MATERIALS`): its mass per metre over its modelled section."""
        return "extrusion_" + self.name.lower().replace("-", "_")

    def slots(self) -> tuple:
        """Each slot's centre on its side, `((side, offset), ...)`: side "+x", "-x", "+y", "-y", offset along it."""
        out = []
        for side, length in (("+y", self.w.value), ("-y", self.w.value), ("+x", self.h.value), ("-x", self.h.value)):
            k = round(length / self.grid.value)
            out += [(side, (i - (k - 1) / 2) * self.grid.value) for i in range(k)]
        return tuple(out)

    def body_area(self) -> float:
        """The modelled section's area (mm²): its outline less its slots' channels."""
        return self.w.value * self.h.value - len(self.slots()) * self.slot.value * self.slot_depth.value

    def extra(self) -> dict:
        return {"slot": f"{self.slot}", "tap": self.tap.name, "J": f"{self.j} ({self.j.source.kind})"}


def _profile(name, w, h, grid, slot, depth, kg, area, i_a, i_b, tap, source) -> ExtrusionSpec:
    """Misumi's (Ix, Iy) as `i_a`, `i_b` (cm⁴): the larger about the part's own x (its height h, the longer side,
    along y)."""
    ix, iy = max(i_a, i_b), min(i_a, i_b)
    v = lambda x: sourced(x * mm, source)  # noqa: E731
    return ExtrusionSpec(name, v(w), v(h), v(grid), v(slot), sourced(depth * mm, SLOT_TYPICAL),
                         sourced(Quantity(area, "area"), source), sourced(Quantity(ix * 1e4, "L4 M0 T0 A0"), source),
                         sourced(Quantity(iy * 1e4, "L4 M0 T0 A0"), source),
                         sourced(Quantity(0.1 * iy * 1e4, "L4 M0 T0 A0"), TORSION_TYPICAL),
                         sourced(kg * 1000 * g / m, source), tap)


#                           name         w   h   mod slot depth kg/m  A    Ix     Iy    tap
HFS5_2020 = _profile("HFS5-2020", 20, 20, 20, 6, 6.0, 0.50, 183, 0.742, 0.742, M5, MISUMI_5)
HFS5_2040 = _profile("HFS5-2040", 20, 40, 20, 6, 6.0, 0.88, 324, 1.358, 5.13, M5, MISUMI_5)
HFS5_2080 = _profile("HFS5-2080", 20, 80, 20, 6, 6.0, 1.64, 605, 2.56, 36.0, M5, MISUMI_5)
HFS5_4040 = _profile("HFS5-4040", 40, 40, 20, 6, 6.0, 1.28, 472, 8.89, 8.89, M5, MISUMI_5)
HFS6_3030 = _profile("HFS6-3030", 30, 30, 30, 8, 7.0, 0.9, 333, 2.83, 2.83, M8, MISUMI_6)
HFS6_3060 = _profile("HFS6-3060", 30, 60, 30, 8, 7.0, 1.6, 592, 5.33, 20.56, M8, MISUMI_6)
EXTRUSIONS = {e.name: e for e in (HFS5_2020, HFS5_2040, HFS5_2080, HFS5_4040, HFS6_3030, HFS6_3060)}
TAP_DEPTH = sourced(15 * mm, END_TAP)  # an end tap's thread depth
ALUMINIUM_6063 = (sourced(Quantity(69000, "stress"), HYDRO), sourced(Quantity(130, "stress"), HYDRO),
                  sourced(Quantity(26000, "stress"), HYDRO))  # E, yield (T5), G


def extrusion(name: str = "HFS5-2020") -> ExtrusionSpec:
    """A Misumi T-slot extrusion by name: "HFS5-2020" (or "2020"), 2040, 2080, 4040 (slot 6), "HFS6-3030", 3060 (slot
    8)."""
    key = name.strip().upper() if isinstance(name, str) else None
    if key is not None and key.isdigit():
        key = next((k for k in EXTRUSIONS if k.endswith(key)), key)
    if key not in EXTRUSIONS:
        _refuse("Extrusion", name, ", ".join(EXTRUSIONS) + " (Misumi; 40-series slot-8 and slot-10 profiles are other "
                "makers')", "Extrusion(spec=ExtrusionSpec(...)) from your profile's drawing")
    return EXTRUSIONS[key]


# --- T-nuts and corner brackets ---------------------------------------------------------------------------------------

MISUMI_NUTS = Source("Misumi nuts for aluminium extrusions", "p. 2-557: pre-assembly HNTT5 (M3, M4, M5), its body "
                     "about 10 x 10 with a 5.8mm callout; the 6 series' brackets use HNTT6-6 (M6)", "maker",
                     url="https://stg0-my.misumi-ec.com/pdf/fa/2014/p2_557.pdf")
NUT_TYPICAL = Source("a T-nut's core in its slot", "its slot's width less 0.4, 10mm long (12 on slot 8), its slot's "
                     "depth less 0.2 tall", "typical",
                     note="assumed: the nut drawn as the core that sits in the modelled channel; its wings under the "
                          "lip are not modelled (nor is the cavity they sit in)")
MISUMI_BRACKETS = Source("Misumi brackets for aluminium extrusions, allowable load per bracket", "p. 2-537 to 2-549 "
                         "(5 series: die-cast 2 x CBM5 1176N, double-width 4 screws 1470N, extruded 2 x M5 833N); "
                         "p. 2-585 on (6 series: die-cast 2 x CBM6 1176N, light HBLSP6 980N); 'the load applied when "
                         "all mounting holes of the brackets are fixed with screws and the brackets can hold the "
                         "position without break or sliding' (p. 2-535)", "maker",
                         url="https://stg0-my.misumi-ec.com/pdf/fa/2014/p2_537.pdf",
                         note="a strength and slip rating: no maker publishes a bracket's rotational stiffness, so a "
                              "bracketed corner is near-pinned for racking (brace it)")
BRACKET_TYPICAL = Source("a die-cast corner bracket's envelope", "an L of two legs the profile's width wide, as long, "
                         "4mm thick (5 on slot 8); one hole per leg each screw pair side by side on a double-width "
                         "bracket; Ø5.3 for M5, Ø6.4 for M6", "typical",
                         note="assumed: Misumi's drawings were not tabulated (R1 research); the 5-series L bracket is "
                              "20 x 20 with Ø5.2 to 5.3 holes")


@dataclass(frozen=True, repr=False)
class TNutSpec(_BoughtIn):
    """A T-nut for a T-slot: its `slot` (the opening it fits), its `screw` (the thread it is tapped for), its core
    `width` (across the slot), `length` (along it) and `height` (into it, under the mouth)."""

    kind: ClassVar[str] = "t-nut"
    aliases: ClassVar[tuple[str, ...]] = ("t-nut", "tnut", "t nut", "tee nut", "slot nut", "hntt")

    name: str
    slot: Quantity
    screw: Bolt
    width: Quantity
    length: Quantity
    height: Quantity
    source: str = field(default="", compare=False)

    @property
    def part(self) -> str:
        return f'TNut("{self.name}")'


def _tnut(name, slot, screw, length, depth) -> TNutSpec:
    return TNutSpec(name, sourced(slot * mm, MISUMI_NUTS), screw, sourced((slot - 0.4) * mm, NUT_TYPICAL),
                    sourced(length * mm, NUT_TYPICAL), sourced((depth - 0.2) * mm, NUT_TYPICAL))


HNTT5_3, HNTT5_4, HNTT5_5 = (_tnut(f"HNTT5-{s.name[1:]}", 6, s, 10, 6.0) for s in (M3, M4, M5))
HNTT6_5, HNTT6_6 = (_tnut(f"HNTT6-{s.name[1:]}", 8, s, 12, 7.0) for s in (M5, M6))
TNUTS = {t.name: t for t in (HNTT5_3, HNTT5_4, HNTT5_5, HNTT6_5, HNTT6_6)}


def t_nut(name: str = "HNTT5-5") -> TNutSpec:
    key = name.strip().upper().replace("_", "-") if isinstance(name, str) else None
    if key not in TNUTS:
        _refuse("TNut", name, ", ".join(TNUTS) + " (Misumi pre-assembly nuts: HNTT5 for slot 6, HNTT6 for slot 8)",
                "TNut(spec=TNutSpec(...))")
    return TNUTS[key]


@dataclass(frozen=True, repr=False)
class BracketSpec(_BoughtIn):
    """A corner bracket for T-slot profiles: an L of two legs `leg` long and `width` wide, `thickness` thick, for
    `slot`; `holes` per leg for its `screw` (`hole_d`, side by side across the width), and Misumi's `allowable`
    load per bracket (holding its place without breaking or sliding, every hole screwed)."""

    kind: ClassVar[str] = "bracket"
    aliases: ClassVar[tuple[str, ...]] = ("bracket", "corner bracket", "angle bracket", "l bracket", "hblfs")

    name: str
    slot: Quantity
    screw: Bolt
    leg: Quantity
    width: Quantity
    thickness: Quantity
    hole_d: Quantity
    holes: int
    allowable: Quantity
    source: str = field(default="", compare=False)

    @property
    def part(self) -> str:
        return f'Bracket("{self.name}")'

    def extra(self) -> dict:
        return {"allowable": f"{self.allowable} per bracket ({MISUMI_BRACKETS.where.split(';')[0]})",
                "screw": self.screw.name}


def _bracket(name, slot, screw, leg, width, t, hole_d, holes, allowable) -> BracketSpec:
    v = lambda x: sourced(x * mm, BRACKET_TYPICAL)  # noqa: E731
    return BracketSpec(name, sourced(slot * mm, MISUMI_BRACKETS), screw, v(leg), v(width), v(t), v(hole_d), holes,
                       sourced(Quantity(allowable, "force"), MISUMI_BRACKETS))


HBLFSN5 = _bracket("HBLFSN5", 6, M5, 20, 20, 4, 5.3, 1, 1176)
HBLFSSW5 = _bracket("HBLFSSW5", 6, M5, 20, 40, 4, 5.3, 2, 1470)
HBLTH5 = _bracket("HBLTH5", 6, M5, 20, 20, 4, 5.3, 1, 833)
HBLFSN6 = _bracket("HBLFSN6", 8, M6, 30, 30, 5, 6.4, 1, 1176)
HBLSP6 = _bracket("HBLSP6", 8, M6, 30, 30, 5, 6.4, 1, 980)
BRACKETS = {b.name: b for b in (HBLFSN5, HBLFSSW5, HBLTH5, HBLFSN6, HBLSP6)}


def bracket(name: str = "HBLFSN5") -> BracketSpec:
    key = name.strip().upper() if isinstance(name, str) else None
    if key not in BRACKETS:
        _refuse("Bracket", name, ", ".join(BRACKETS) + " (Misumi: 5 series for slot 6, 6 series for slot 8)",
                "Bracket(spec=BracketSpec(...))")
    return BRACKETS[key]


ITEMS = [*EXTRUSIONS.values(), *TNUTS.values(), *BRACKETS.values()]
__all__ = ["ALUMINIUM_6063", "BRACKETS", "BracketSpec", "EXTRUSIONS", "ExtrusionSpec", "TNUTS", "TNutSpec", "HFS5_2020",
           "HFS5_2040", "HFS5_2080", "HFS5_4040", "HFS6_3030", "HFS6_3060", "HNTT5_3", "HNTT5_4", "HNTT5_5", "HNTT6_5",
           "HNTT6_6", *BRACKETS, "bracket", "extrusion", "t_nut"]
