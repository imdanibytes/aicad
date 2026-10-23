"""A router's frame, bought in (R1 spec §2): aluminium T-slot extrusions (Misumi HFS5 and HFS6: their slot, section
properties and mass; the torsion constant item and Bosch publish for their own 40x40s, and a labelled 0.1·I where
Misumi publishes none), the T-nuts that sit in their slots, the corner brackets with Misumi's allowable loads, igus'
series 08 drag chain and a generic 10x15 one (length from the stroke, L = S/2 + K).
Every value is a `Sourced` value or a `Factor` on its `Source`.

The numbers come from docs/superpowers/research/research_notes/Router drive parts and tool tip/
frame_motors_chains.md (retrieved 2026-10-12).

Pure Python: never imports OCP or `aicad.kernel`."""
import json
import math
from dataclasses import dataclass, field
from pathlib import Path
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

# --- traced outlines (R3 spec §2, plan Task 6) --------------------------------------------------------------------

OUTLINES_JSON = Path(__file__).with_name("extrusion_outlines.json")  # R3's research, copied whole (its "format")
TRACED = Source("R3 research: Misumi's profiles traced from their catalogue drawings", "extrusion_outlines.md and "
                ".json (retrieved 2026-10-23): each dimension stated (read from the drawing or its PDF text) or "
                "inferred (fitted to Misumi's A, or the simplest closed void matching it)", "typical",
                url="docs/superpowers/research/research_notes/Router stiffness R3/extrusion_outlines.md",
                note="derived: built exactly (lines and arcs) from the dimensions and read back from the B-rep; "
                     "areas within 1.5% of Misumi's but HFS5-4040's +5.8% (its interior unknown); the joint voids "
                     "of the multi-module profiles are inferred, never read")


@dataclass(frozen=True)
class Outline:
    """A catalogue profile's traced outline: `outer` one closed loop, `holes` its bores and closed voids, each a
    tuple of segments `("line", (x0, y0), (x1, y1))` or `("arc", (cx, cy), r, a0, a1, "ccw" | "cw")` (degrees), mm
    in the profile's own centred axes (x along its `w`, y along its `h`); `dimensions` each `(what, mm, status)`, its
    status "stated ..." or "inferred: ...", as the trace's notes give it; `area` the traced area (mm², the trace's
    check), against `published` Misumi's."""

    name: str
    outer: tuple
    holes: tuple
    dimensions: tuple
    area: float
    published: float
    source: Source = TRACED


def _segment(seg: dict) -> tuple:
    if "line" in seg:
        (x0, y0), (x1, y1) = seg["line"]
        return ("line", (x0, y0), (x1, y1))
    a = seg["arc"]
    return ("arc", tuple(a["c"]), a["r"], a["a0"], a["a1"], a["dir"])


def _outlines() -> dict:
    """The six Misumi profiles' traced outlines (`OUTLINES_JSON`), by name."""
    data = json.loads(OUTLINES_JSON.read_text(encoding="utf-8"))
    out = {}
    for p in data["profiles"]:
        loops = p["outline"]
        out[p["name"]] = Outline(p["name"], tuple(map(_segment, loops["outer"])),
                                 tuple(tuple(map(_segment, h)) for h in loops["holes"]),
                                 tuple((d["dim"], d["value_mm"], d["status"]) for d in p["dimensions"]),
                                 p["checks"]["A_mm2"], p["published"]["A_mm2"])
    return out


OUTLINES = _outlines()

# Each profile's warping solve on its traced outline, run once by tools/solve_extrusions.py (the kernel never solves a
# catalogue section while it builds): J (mm⁴), C_w (mm⁶, about the shear centre) and the mesh's elements. The shear
# centre is the centroid (each profile is symmetric about both its axes: the solve's offsets are under 1µm).
SOLVED_WITH = "aicad-warping-1|sectionproperties 3.10.2|cytriangle 3.0.2|chord 0.01mm|mesh A/2000"
SOLVED = {  # name: (J, C_w, elements)
    "HFS5-2020": (810.79, 8.1137e4, 3208),
    "HFS5-2040": (7892.8, 8.657e5, 3143),
    "HFS5-2080": (22630, 1.1718e7, 3271),
    "HFS5-4040": (38504, 7.6612e5, 3251),
    "HFS6-3030": (3968.2, 8.3371e5, 3131),
    "HFS6-3060": (33182, 7.8942e6, 3297),
}
TORSION_SOLVED = Source("a warping solve on Misumi's traced outline (R3)", "sectionproperties' FE (Prandtl-Saint-"
                        "Venant and the warping function) on the single-module profile's traced outline", "typical",
                        url="tools/solve_extrusions.py",
                        note=f"derived: {SOLVED_WITH}; Misumi publishes no It; banded ±7% in tip_ok, the error of "
                             f"item's two profiles traced and solved the same way against their published It (the "
                             f"kernel's −5.2%, −6.8%)")
TORSION_SOLVED_CELLS = Source("a warping solve on Misumi's traced outline (R3), joint cells closed",
                              "sectionproperties' FE on the multi-module profile's traced outline, its joint voids "
                              "inferred from "
                              "Misumi's area (closed cells: 0.43 to 0.88·I)", "typical",
                              url="tools/solve_extrusions.py",
                              note=f"derived: {SOLVED_WITH}; no fixture has a closed joint cell (item's look-alike "
                                   f"40x20 publishes an It 27% under the traced 2040's), so tip_ok bands it from the "
                                   f"solve at its stiff end to the typical 0.1·I at its soft end")
# holds' J (R3 final review): a strength check takes the torsion band's conservative end, the least J (τ = T·t/J reads
# high, never low); tip_ok keeps the whole band
TORSION_STRENGTH = Source("a warping solve on Misumi's traced outline (R3), less the fixtures' 7%", "holds' J for a "
                          "single-module profile: the solve x (1 − 0.07), the conservative end of tip_ok's ±7% band",
                          "typical", url="tools/solve_extrusions.py",
                          note=f"derived: {SOLVED_WITH}; item's two profiles traced and solved the same way read "
                               f"−5.2% and −6.8% against their published It; the least J they allow, so its torsional "
                               f"stress reads high, never low")
TORSION_STRENGTH_CELLS = Source("a typical 0.1·I for Misumi's multi-module profile (R3)", "holds' J: the soft end of "
                                "tip_ok's band, 0.1 of its smaller I (its traced solve, 4 to 9x over it, is only that "
                                "band's stiff end: its closed joint cells no fixture tests)", "typical",
                                url="https://www.item24.com/en-gb/directlink/pro/2603",
                                note="assumed: Misumi publishes no It; item's 20x20 has It/I 0.097, item's and Bosch's "
                                     "40x40s 0.13 to 0.15; the least J the band allows, so its torsional stress reads "
                                     "high, never low")


@dataclass(frozen=True, repr=False)
class ExtrusionSpec(_BoughtIn):
    """An aluminium T-slot extrusion: `w` (along its own x) x `h` (along y) on a `grid` (Misumi's module), a slot
    `slot` wide centred on each module of each side, `slot_depth` deep (modelled a straight channel); its section's
    `area`, `ix` (about its own x: its height bends about it, a 2040's strong axis) and `iy`, its torsion constant `j`
    (`holds` names its source: Misumi publishes none, so R3 gives each Misumi profile the warping solve on its traced
    outline, `SOLVED`, a single-module one's `TORSION_SOLVED` and a multi-module one's `TORSION_SOLVED_CELLS`, which
    tip_ok bands; a profile of your own gives its maker's It, item's or Bosch's, with its Source), `mass_per_m`; each
    module's bore tapped `tap` at each end (`taps()`: the bore its drill, END_TAP's assumption). Found in the catalog
    by its name or its size ("2040"), whole. R3: a catalogue profile's `outline` (`OUTLINES`) and `cw`, None for one
    of your own."""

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
    def outline(self) -> "Outline | None":
        """R3: its traced outline (`OUTLINES`), a catalogue profile's; None for a spec of your own."""
        return OUTLINES.get(self.name) if EXTRUSIONS.get(self.name) == self else None

    @property
    def cw(self) -> float | None:
        """R3: its warping constant (mm⁶), the solve on its traced outline (`SOLVED`); None for a spec of your own."""
        return SOLVED[self.name][1] if self.outline is not None else None

    def strength_j(self) -> Quantity | None:
        """R3: the J `holds` takes, a catalogue profile's (None for a spec of your own: its own J): its torsion band's
        conservative end, the least J it allows, so `holds`' τ = T·t/J reads high, never low. A single-module
        profile's solve less the fixtures' error (`member_bands.IT_FIXTURE`), a multi-module one's typical 0.1·I
        (`TORSION_STRENGTH`, `TORSION_STRENGTH_CELLS`). Only for a J that is the catalogue's solve: a J you give (a
        catalogue spec `dataclasses.replace`d with your own) is taken as given."""
        if self.outline is None or getattr(self.j, "source", None) not in (TORSION_SOLVED, TORSION_SOLVED_CELLS):
            return None
        from aicad.structure.member_bands import IT_FIXTURE

        if self.modules == 1:
            return sourced(Quantity(self.j.value * (1 - IT_FIXTURE), "L4 M0 T0 A0"), TORSION_STRENGTH)
        return sourced(Quantity(0.1 * min(self.ix.value, self.iy.value), "L4 M0 T0 A0"), TORSION_STRENGTH_CELLS)

    @property
    def modules(self) -> int:
        """Its modules (a 2020 one, a 2040 two, a 4040 four): over one, its joint cells are closed."""
        g = self.grid.value
        return max(1, round(self.w.value / g)) * max(1, round(self.h.value / g))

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
                "j": f"{self.j} ({source.kind if source is not None else 'your own'})"}


def _profile(name, w, h, grid, slot, depth, kg, area, i_a, i_b, tap, source) -> ExtrusionSpec:
    """Misumi's (Ix, Iy) as `i_a`, `i_b` (cm⁴): the larger about the part's own x (its height h, the longer side,
    along y); its J the warping solve on its traced outline (`SOLVED`, R3), a multi-module one's labelled so."""
    ix, iy = max(i_a, i_b), min(i_a, i_b)
    v = lambda x: sourced(x * mm, source)  # noqa: E731
    cells = round(w / grid) * round(h / grid) > 1
    return ExtrusionSpec(name, v(w), v(h), v(grid), v(slot), sourced(depth * mm, SLOT_TYPICAL),
                         sourced(Quantity(area, "area"), source), sourced(Quantity(ix * 1e4, "L4 M0 T0 A0"), source),
                         sourced(Quantity(iy * 1e4, "L4 M0 T0 A0"), source),
                         sourced(Quantity(SOLVED[name][0], "L4 M0 T0 A0"),
                                 TORSION_SOLVED_CELLS if cells else TORSION_SOLVED),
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


# --- R3 (HTMCNC, Task 9): the hobby "2028" bracket -------------------------------------------------------------------
# HTMCNC's "Corner Bracket 28x20x28mm": legs 28, 20 wide, one hole a leg. Its listings publish no thickness, hole or
# rating: those are labelled assumptions. Its leg is longer than its profile is wide, so its hole is not at half the
# leg (BracketSpec.hole_at's rule, which BRACKETS holds to): it is a spec of its own, `Bracket(spec=BRACKET_2028)`,
# kept out of BRACKETS.
LISTINGS_2028 = Source("28 x 28 x 20mm die-cast corner brackets for 20-series profiles (vendor listings)",
                       "'Dimensions (mm): 28x28x20', die-cast aluminium, for 20 x 20 profiles; two holes, 'one in "
                       "each corner' (one a leg); 'Slightly taller than the standard 2020 Corner Bracket'", "typical",
                       url="https://oe2.open-electronics.org/?p=43851",
                       note="also https://handsontec.com/index.php/product/30x20mm-right-angle-bracket/ (the holes) and "
                            "https://www.makerstore.com.au/?p=128197 (the 2028 name); HTMCNC's BOM: 'Corner Bracket "
                            "28x20x28mm (with suitable T-slot nuts and M5 Bolts)'")
BRACKET_2028_TYPICAL = Source("a 2028 bracket's leg and hole", "4mm thick (BRACKET_TYPICAL's 5 series); Ø5.5, ISO "
                              "273's medium clearance for the M5 its BOM names, 10mm from the corner's outside face "
                              "(a 20-series slot's centre)", "typical",
                              note="assumed: no listing gives the leg's thickness or the hole's place; one reads its "
                                   "hole as an oval about 6 x 8mm (https://superbtech.in/product/black-corner-bracket-"
                                   "2028/), drawn round at its M5's medium clearance over its profile's slot centre, "
                                   "where its screw sits")
BRACKET_2028_RATING = Source(MISUMI_BRACKETS.title, "HBLFSN5's 1176N (die-cast, 5 series, one M5 a leg), by analogy",
                             "typical", url=MISUMI_BRACKETS.url,
                             note="assumed: the 2028's listings publish no load; a die-cast 20-series bracket with "
                                  "one M5 a leg is rated as Misumi's own")


@dataclass(frozen=True, repr=False)
class LongLegBracketSpec(BracketSpec):
    """A corner bracket whose legs are longer than its profile is wide (a hobby 2028 on a 20-series profile): its
    holes at `hole_from` from the corner's outside face, its profile's slot centre, not at half its leg; its `series`
    the profile's (20), whose bracket row tip_ok reads, not the row nearest its leg (30)."""

    hole_from: Quantity | None = None
    series: int | None = None  # the profile series whose bracket row it reads (`joint_springs.series_of`), not its leg

    @property
    def part(self) -> str:
        return f"Bracket(spec=frame_data.{self.name})"

    @property
    def hole_at(self) -> Quantity:
        return self.hole_from


BRACKET_2028 = LongLegBracketSpec("BRACKET_2028", sourced(6 * mm, LISTINGS_2028), M5, sourced(28 * mm, LISTINGS_2028),
                                  sourced(20 * mm, LISTINGS_2028), sourced(4 * mm, BRACKET_2028_TYPICAL),
                                  sourced(5.5 * mm, BRACKET_2028_TYPICAL), 1,
                                  sourced(Quantity(1176, "force"), BRACKET_2028_RATING),
                                  hole_from=sourced(10 * mm, BRACKET_2028_TYPICAL), series=20)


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
           "ExtrusionSpec", "IGUS_08_CHAINS", "OUTLINES", "Outline", "TNUTS", "TNutSpec", "HFS5_2020", "HFS5_2040",
           "HFS5_2080", "HFS5_4040", "HFS6_3030", "HFS6_3060", "HNTT5_3", "HNTT5_4", "HNTT5_5", "HNTT6_5", "HNTT6_6",
           *BRACKETS, *IGUS_08_CHAINS, "bracket", "drag_chain", "extrusion", "t_nut"]
__all__ += ["BRACKET_2028", "LongLegBracketSpec"]  # R3 Task 9: a spec of its own, outside BRACKETS
