"""A router's frame, bought in (R1 spec §2): aluminium T-slot extrusions (Misumi HFS5 and HFS6: their slot, section
properties and mass; the torsion constant item and Bosch publish for their own 40x40s, and a labelled 0.1·I where
Misumi publishes none), the T-nuts that sit in their slots, the corner brackets with Misumi's allowable loads, igus'
series 08 drag chain and a generic 10x15 one (length from the stroke, L = S/2 + K).
Every value is a `Sourced` value or a `Factor` on its `Source`.

The numbers come from docs/superpowers/research/research_notes/Router drive parts and tool tip/
frame_motors_chains.md (retrieved 2026-10-12).

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass, field
from typing import ClassVar

from aicad.cards._core import Source, sourced
from aicad.catalog import M3, M4, M5, M6, M8, Bolt
from aicad.core.units import Quantity, g, m, mm, require
from aicad.errors import caller_source
from aicad.parts.data import PartError, _BoughtIn, _refuse
from aicad.structure.data import ALUMINIUM_6063, HYDRO  # noqa: F401 (EN AW-6063, the profiles' metal: its data's)

# --- sources --------------------------------------------------------------------------------------------------------

MISUMI_5 = Source("Misumi aluminium extrusions, 5 series (slot 6)", "p. 2-529 (2020, 2040, 4040): mass, A, Ix, Iy; "
                  "the drawing's Ø4.2 bores and slot callout", "maker",
                  url="https://stg0-my.misumi-ec.com/pdf/fa/2014/p2_529.pdf",
                  note="HFS5 is A6N01SS-T5 or 6005A-T5 (US page), EN AC-51400-T5 (German page): both T5")
MISUMI_5_DE = Source("Misumi aluminium extrusions, 5 series (slot 6), German catalogue", "p. 2-531/532 (2080): mass, "
                     "A, Ix, Iy", "maker", url="https://de.misumi-ec.com/pdf/fa/2014/P2_0531-0532_F40_DE.pdf",
                     note=MISUMI_5.note)
MISUMI_6 = Source("Misumi aluminium extrusions, 6 series (slot 8)", "p. 2-571 (3030): mass, A, Ix, Iy; the drawing's "
                  "Ø6.8 bore", "maker", url="https://stg0-my.misumi-ec.com/pdf/fa/2014/p2_571.pdf")
MISUMI_6_3060 = Source("Misumi aluminium extrusions, 6 series (slot 8)", "p. 2-573 (3060): mass, A, Ix, Iy", "maker",
                       url="https://stg0-my.misumi-ec.com/pdf/fa/2014/p2_573.pdf")
TORSION_TYPICAL = Source("an open T-slot profile's torsion constant", "It about 0.1 of its smaller I", "typical",
                         url="https://www.item24.com/en-gb/directlink/pro/2603",
                         note="assumed: Misumi publishes no It (R1 research); item's 20x20 has It/I 0.097, item's "
                              "and Bosch's 40x40s 0.13 to 0.15 (item Profile 8 40x40: It 1.88cm⁴ of Ix 13.96; Bosch "
                              "40x40L: 1.3 of 9.1). Never slice the profile: its centre bore reads as a closed cell")
SLOT_TYPICAL = Source("a T-slot's depth", "HFS5 6mm (the 2mm lip and the 4mm cavity of Misumi's slot callout), HFS6 "
                      "7mm (its callout)", "typical",
                      note="assumed: the slot is modelled as a straight channel its opening wide, so a T-nut's core "
                           "sits in it; the real cavity is wider under the lip")
END_TAP = Source("an extrusion's end taps", "15mm of thread in each module's bore (one on a 2020 or 3030, two on a "
                 "2040 or 3060, four on a 2080 or 4040)", "typical",
                 note="assumed: Misumi's drawings give the bores (Ø4.2 on the 5 series, '4-Ø4.2' on the 4040; Ø6.8 on "
                      "the 6 series), not their thread nor its depth: M5 is Ø4.2's tap drill's thread and M8 Ø6.8's")


@dataclass(frozen=True, repr=False)
class ExtrusionSpec(_BoughtIn):
    """An aluminium T-slot extrusion: `w` (along its own x) x `h` (along y) on a `grid` (Misumi's module), a slot
    `slot` wide centred on each module of each side, `slot_depth` deep (modelled a straight channel); its section's
    `area`, `ix` (about its own x: its height bends about it, a 2040's strong axis) and `iy`, its torsion constant `j`
    (`holds` names its source: Misumi's is a labelled typical 0.1 of the smaller I, as Misumi publishes none; a
    profile of your own gives its maker's It, item's or Bosch's, with its Source), `mass_per_m`; each module's bore
    tapped `tap` at each end (`taps()`: the bore its drill, END_TAP's assumption). Found in the catalog by its name or
    its size ("2040"), whole."""

    kind: ClassVar[str] = "extrusion"
    aliases: ClassVar[tuple[str, ...]] = ("extrusion", "t-slot", "tslot", "aluminium extrusion", "aluminum extrusion",
                                          "profile")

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
    def words(self) -> tuple[str, ...]:
        """Its size ("2040"), a catalog query word matched whole: "2040" is this profile, "40" none."""
        size = self.name.rsplit("-", 1)[-1].lower()
        return (size,) if size.isdigit() else ()

    @property
    def material(self) -> str:
        """Its effective material: its mass per metre over its modelled section. The six catalogue profiles' are in
        `aicad.process.MATERIALS` (`extrusion_<name>`); a spec of your own is `extrusion_custom_<name>`, whose density
        its `Extrusion` carries (`Extrusion.own_density`: nothing global is written). One with no mass or no section
        reads the project's default material: `Extrusion` refuses it when it builds."""
        key = self.name.lower().replace("-", "_")
        if EXTRUSIONS.get(self.name) == self:
            return "extrusion_" + key
        try:
            self.effective_density()
        except PartError:
            return "default"
        return "extrusion_custom_" + key

    def effective_density(self) -> float:
        """Its mass per metre over its modelled section (g/cm³: g/m over mm²): the density at which its body weighs
        `mass_per_m`."""
        area = self.body_area()
        if not (area > 0 and self.mass_per_m.value > 0):
            raise PartError(f"ExtrusionSpec {self.name} has no mass or no section: give mass_per_m= above zero and an "
                            f"outline (w=, h=) larger than its slots (slot= x slot_depth= on each module of grid=)",
                            source=caller_source())
        return self.mass_per_m.value / area

    def slots(self) -> tuple:
        """Each slot's centre on its side, `((side, offset), ...)`: side "+x", "-x", "+y", "-y", offset along it."""
        out = []
        for side, length in (("+y", self.w.value), ("-y", self.w.value), ("+x", self.h.value), ("-x", self.h.value)):
            k = round(length / self.grid.value)
            out += [(side, (i - (k - 1) / 2) * self.grid.value) for i in range(k)]
        return tuple(out)

    def taps(self) -> tuple:
        """Each end tap's centre in the section, `((x, y), ...)` (mm): one per module, at its bore (Misumi drills one
        per module: the 2020's centre, a 2040's two, a 4040's four corners)."""
        g = self.grid.value
        kx, ky = max(1, round(self.w.value / g)), max(1, round(self.h.value / g))
        return tuple(((i - (kx - 1) / 2) * g, (j - (ky - 1) / 2) * g) for i in range(kx) for j in range(ky))

    def body_area(self) -> float:
        """The modelled section's area (mm²): its outline less its slots' channels."""
        return self.w.value * self.h.value - len(self.slots()) * self.slot.value * self.slot_depth.value

    def extra(self) -> dict:
        source = getattr(self.j, "source", None)
        return {"slot": f"{self.slot}", "tap": self.tap.name,
                "J": f"{self.j} ({source.kind if source is not None else 'your own'})"}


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
HFS5_2080 = _profile("HFS5-2080", 20, 80, 20, 6, 6.0, 1.64, 605, 2.56, 36.0, M5, MISUMI_5_DE)
HFS5_4040 = _profile("HFS5-4040", 40, 40, 20, 6, 6.0, 1.28, 472, 8.89, 8.89, M5, MISUMI_5)
HFS6_3030 = _profile("HFS6-3030", 30, 30, 30, 8, 7.0, 0.9, 333, 2.83, 2.83, M8, MISUMI_6)
HFS6_3060 = _profile("HFS6-3060", 30, 60, 30, 8, 7.0, 1.6, 592, 5.33, 20.56, M8, MISUMI_6_3060)
EXTRUSIONS = {e.name: e for e in (HFS5_2020, HFS5_2040, HFS5_2080, HFS5_4040, HFS6_3030, HFS6_3060)}
TAP_DEPTH = sourced(15 * mm, END_TAP)  # an end tap's thread depth


def extrusion(name: str = "HFS5-2020") -> ExtrusionSpec:
    """A Misumi T-slot extrusion by name: "HFS5-2020" (or "2020"), 2040, 2080, 4040 (slot 6), "HFS6-3030", 3060 (slot
    8)."""
    key = name.strip().upper() if isinstance(name, str) else None
    if key is not None and key.isdigit():  # a size, whole: "2040" is HFS5-2040, "40" none
        key = next((k for k in EXTRUSIONS if k.endswith("-" + key)), key)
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
                         "bracket; Ø5.3 for M5, Ø6.4 for M6; each leg's hole over its profile's slot centre, half "
                         "the leg (the series) from the corner's outside face: 10mm on the 5 series, 15 on the 6",
                         "typical",
                         note="assumed: Misumi's drawings were not tabulated (R1 research); the 5-series L bracket is "
                              "20 x 20 with Ø5.2 to 5.3 holes; a bracket screws into its profiles' slots, whose "
                              "centres lie half the series from a profile's edge (R1 batch 9: the leg's middle, 12mm "
                              "from the corner, put an HBLFSN5's screws 2mm off a 20-series slot)")


@dataclass(frozen=True, repr=False)
class TNutSpec(_BoughtIn):
    """A T-nut for a T-slot: its `slot` (the opening it fits), its `screw` (the thread it is tapped for), its core
    `width` (across the slot), `length` (along it) and `height` (into it, under the mouth)."""

    kind: ClassVar[str] = "t-nut"
    aliases: ClassVar[tuple[str, ...]] = ("t-nut", "tnut", "t nut", "tee nut", "slot nut", "hntt")
    # what its `slot` port (the port carrying this spec) joins, for a port-mismatch (`core.part._joins_text`)
    joins: ClassVar[tuple[str, str]] = ("an extrusion's slot", "joint(self.beam.slot_y0, self.{port})")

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

    def extra(self) -> dict:
        return {"screw": self.screw.name}  # batch 8 (carry-over 3): the catalog line names the thread it takes


MISUMI_NUTS_ANALOGY = Source(MISUMI_NUTS.title, MISUMI_NUTS.where, "maker", url=MISUMI_NUTS.url,
                             note="assumed: HNTT6-5 (an M5 nut for slot 8) is named by analogy with HNTT5-5; the "
                                  "research lists only HNTT6-6 for the 6 series: check the part number")


NUT_FREE = sourced(0.2 * mm, NUT_TYPICAL)  # the slot's free depth under a T-nut's core: its thread ends at the floor


def _tnut(name, slot, screw, length, depth, src=MISUMI_NUTS) -> TNutSpec:
    return TNutSpec(name, sourced(slot * mm, src), screw, sourced((slot - 0.4) * mm, NUT_TYPICAL),
                    sourced(length * mm, NUT_TYPICAL), sourced(depth * mm - NUT_FREE, NUT_TYPICAL))


HNTT5_3, HNTT5_4, HNTT5_5 = (_tnut(f"HNTT5-{s.name[1:]}", 6, s, 10, 6.0) for s in (M3, M4, M5))
HNTT6_5 = _tnut("HNTT6-5", 8, M5, 12, 7.0, MISUMI_NUTS_ANALOGY)
HNTT6_6 = _tnut("HNTT6-6", 8, M6, 12, 7.0)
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
    # what its `face_a` port (the port carrying this spec) joins, for a port-mismatch (`core.part._joins_text`)
    joins: ClassVar[tuple[str, str]] = ("an extrusion's slot", "joint(self.beam.slot_y0, self.{port})")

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

    @property
    def hole_at(self) -> Quantity:
        """Where each leg's hole is, from the corner's outside face (the other leg's back): over its profile's slot
        centre, half the leg (a leg as long as its profile is wide, BRACKET_TYPICAL), derived (R1 batch 9)."""
        source = getattr(self.leg, "source", None)
        half = Quantity(self.leg.value / 2, "length")
        return sourced(half, source) if source is not None else half

    def extra(self) -> dict:
        page = getattr(self.allowable, "source", None) or MISUMI_BRACKETS  # batch 8: its own page (6 series p. 2-585)
        return {"allowable": f"{self.allowable} per bracket ({page.where.split(';')[0]})",
                "screw": self.screw.name}


# batch 8 (carry-over 3): the 6 series' brackets cite their own page, p. 2-585, not the 5 series' p. 2-537
MISUMI_BRACKETS_6_PAGE = Source(MISUMI_BRACKETS.title, "p. 2-585 on (6 series: die-cast 2 x CBM6 1176N, light HBLSP6 "
                                "980N); 'the load applied when all mounting holes of the brackets are fixed with "
                                "screws and the brackets can hold the position without break or sliding' (p. 2-535)",
                                "maker", url="https://stg0-my.misumi-ec.com/pdf/fa/2014/p2_585.pdf",
                                note=MISUMI_BRACKETS.note)
MISUMI_BRACKETS_6 = Source(MISUMI_BRACKETS.title, MISUMI_BRACKETS_6_PAGE.where, "maker",
                           url="https://stg0-my.misumi-ec.com/pdf/fa/2014/p2_585.pdf",
                           note="assumed: HBLFSN6 is named by analogy with HBLFSN5; the research lists the 6 "
                                "series' die-cast brackets as HBLFSL6, HBLFSNK6, HBLFSR6 and HBLFSH6, each 1176N with "
                                "2 x CBM6: check the part number")


def _bracket(name, slot, screw, leg, width, t, hole_d, holes, allowable, src=MISUMI_BRACKETS) -> BracketSpec:
    v = lambda x: sourced(x * mm, BRACKET_TYPICAL)  # noqa: E731
    return BracketSpec(name, sourced(slot * mm, src), screw, v(leg), v(width), v(t), v(hole_d), holes,
                       sourced(Quantity(allowable, "force"), src))


HBLFSN5 = _bracket("HBLFSN5", 6, M5, 20, 20, 4, 5.3, 1, 1176)
HBLFSSW5 = _bracket("HBLFSSW5", 6, M5, 20, 40, 4, 5.3, 2, 1470)
HBLTH5 = _bracket("HBLTH5", 6, M5, 20, 20, 4, 5.3, 1, 833)
HBLFSN6 = _bracket("HBLFSN6", 8, M6, 30, 30, 5, 6.4, 1, 1176, MISUMI_BRACKETS_6)
HBLSP6 = _bracket("HBLSP6", 8, M6, 30, 30, 5, 6.4, 1, 980, MISUMI_BRACKETS_6_PAGE)
BRACKETS = {b.name: b for b in (HBLFSN5, HBLFSSW5, HBLTH5, HBLFSN6, HBLSP6)}


def bracket(name: str = "HBLFSN5") -> BracketSpec:
    key = name.strip().upper() if isinstance(name, str) else None
    if key not in BRACKETS:
        _refuse("Bracket", name, ", ".join(BRACKETS) + " (Misumi: 5 series for slot 6, 6 series for slot 8)",
                "Bracket(spec=BracketSpec(...))")
    return BRACKETS[key]


# --- drag chains ------------------------------------------------------------------------------------------------------

IGUS_08 = Source("igus E2 micro series 08", "inner height 15, outer 19.3, pitch 20; inner widths 10 to 50 (outer "
                 "+8.2); R 025, 028, 038, 048 with bend height H 69, 75, 95, 115 and add-on K 120, 130, 160, 195; "
                 "clearance H + 15", "maker", url="https://static.chipdip.ru/lib/417/DOC038417326.pdf",
                 note="igus' length for a fixed end at mid-stroke: L = S/2 + K (e-chain calculation)")
GENERIC_CHAIN = Source("a generic 10 x 15mm drag chain (VXB)", "inner 10 x 15, outer 15 x 23, R18, 'Total Bending "
                       "Height: 51 mm'", "typical",
                       url="https://vxb.com/es/products/10-x-15-mm-inner-height-by-width-drag-chain-cable",
                       note="its pitch is unpublished: a parameter (K = π·R + 2·pitch, the igus rule); assumed: "
                            "its clearance H + 15, igus' rule")


@dataclass(frozen=True, repr=False)
class ChainSpec(_BoughtIn):
    """A cable drag chain: inner `inner_h` x `inner_w`, outer `outer_h` x `outer_w`, `pitch` per link (None:
    unpublished, a parameter), bend radius `r` (to its pitch line), bend height `bend_h` (outer to outer), `k` the
    length's add-on for its bend (None: π·R + 2·pitch); its clearance over the bend `clearance`; W1: `separator` a
    separator's thickness (None: unpublished, as series 08's is: cables_ok's width rule then gives its bound)."""

    kind: ClassVar[str] = "drag_chain"
    aliases: ClassVar[tuple[str, ...]] = ("drag chain", "cable chain", "energy chain", "e-chain", "cable carrier")

    name: str
    inner_h: Quantity
    inner_w: Quantity
    outer_h: Quantity
    outer_w: Quantity
    r: Quantity
    bend_h: Quantity
    clearance: Quantity
    pitch: Quantity | None = None
    k: Quantity | None = None
    separator: Quantity | None = None  # W1: a separator's thickness; None: unpublished (series 08, the generic chain)
    source: str = field(default="", compare=False)

    @property
    def part(self) -> str:
        return f'DragChain("{self.name}", stroke=...' + (")" if self.pitch is not None else ", pitch=...)")

    def length(self, stroke: Quantity, pitch: Quantity | None = None) -> Quantity:
        """igus' length for a fixed end at mid-stroke, L = S/2 + K, rounded up to whole links (`pitch`: a generic
        chain's, unpublished)."""
        source = caller_source()
        s = require(stroke, "length", f"{self.name} length stroke", source).value
        given = pitch if pitch is not None else self.pitch
        if given is None:
            raise PartError(f"ChainSpec {self.name}: its pitch is unpublished: give it, length(stroke, pitch=15*mm)",
                            source=source)
        p = require(given, "length", f"{self.name} length pitch", source).value
        k = self.k.value if self.k is not None else math.pi * self.r.value + 2 * p
        links = (s / 2 + k) / p if s > 0 and p > 0 else math.nan
        if not (math.isfinite(s) and math.isfinite(p) and math.isfinite(links)):  # batch 10 (fuzz B17): no overflow
            raise PartError(f"ChainSpec {self.name}: its stroke and pitch are finite lengths over 0, its links a "
                            f"finite count, got {stroke} and {given}", source=source)
        return Quantity(math.ceil(links - 1e-9) * p, "length")


def _igus(width, r, h, k) -> ChainSpec:
    v = lambda x: sourced(x * mm, IGUS_08)  # noqa: E731
    return ChainSpec(f"IGUS_08_{width}_R{r}", v(15), v(width), v(19.3), v(width + 8.2), v(r), v(h), v(h + 15),
                     v(20), v(k))


IGUS_08_CHAINS = {c.name: c for w in (10, 13, 16, 20, 30, 40, 50) for c in (
    *((_igus(w, 25, 69, 120),) if w in (10, 20) else ()), _igus(w, 28, 75, 130), _igus(w, 38, 95, 160),
    _igus(w, 48, 115, 195))}
CHAIN_10X15 = ChainSpec("CHAIN_10X15_R18", *(sourced(x * mm, GENERIC_CHAIN) for x in (10, 15, 15, 23, 18, 51, 66)))
CHAINS = {**IGUS_08_CHAINS, CHAIN_10X15.name: CHAIN_10X15}


def drag_chain(name: str = "IGUS_08_20_R38") -> ChainSpec:
    key = name.strip().upper() if isinstance(name, str) else None
    if key not in CHAINS:
        _refuse("DragChain", name, "igus series 08 (IGUS_08_<inner width>_R<radius>: widths 10, 13, 16, 20, 30, 40, "
                "50; R28, R38, R48, and R25 on 10 and 20) and CHAIN_10X15_R18", "DragChain(spec=ChainSpec(...))")
    return CHAINS[key]


ITEMS = [*EXTRUSIONS.values(), *TNUTS.values(), *BRACKETS.values(), *CHAINS.values()]
globals().update(IGUS_08_CHAINS)  # IGUS_08_20_R38 ... importable by name
__all__ = ["ALUMINIUM_6063", "BRACKETS", "BracketSpec", "CHAINS", "CHAIN_10X15", "ChainSpec", "EXTRUSIONS",
           "ExtrusionSpec", "IGUS_08_CHAINS", "TNUTS", "TNutSpec", "HFS5_2020", "HFS5_2040", "HFS5_2080", "HFS5_4040",
           "HFS6_3030", "HFS6_3060", "HNTT5_3", "HNTT5_4", "HNTT5_5", "HNTT6_5", "HNTT6_6", *BRACKETS,
           *IGUS_08_CHAINS, "bracket", "drag_chain", "extrusion", "t_nut"]
