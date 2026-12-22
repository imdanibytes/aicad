"""A router's cutting head, bought in (R1 spec §2): spindles and trim routers (`ToolSpec`: the clamp band's diameter,
the body, the nose from the band to the collet nut's face (a parameter where no maker publishes it), mass, input and
shaft power, speed range, runout), ER collets and their nuts (REGO-FIX), and hobby end mills (Carbide 3D). The tip
sits at the nut's face less the cutter's stickout: its overall length less what the collet holds.

The numbers come from docs/sources/research_notes/Router drive parts and tool tip/spindles_and_tools.md
(retrieved 2026-10-12).

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass, field, replace
from typing import ClassVar

from aicad.cards._core import Source, sourced
from aicad.core.units import Quantity, V, W, g, inch, mm, require, rpm, value_text
from aicad.errors import caller_source
from aicad.parts.data import PartError, _BoughtIn, _refuse
from aicad.core.sources import Factor

# --- sources --------------------------------------------------------------------------------------------------------

REGO_FIX = Source("REGO-FIX ER System catalogue (COL1125)", "clamping ranges, Hi-Q/ER and ERM nuts (OD x length, "
                  "thread), concentricity", "maker",
                  url="https://web.archive.org/web/20210916105033/https://www.productivity.com/wp-content/uploads/"
                      "2020/04/Rego-Fix-_ER_System-3-25-20-Interactive.pdf",
                  note="COL1125 01/2015, Productivity Inc.'s copy as archive.org saved it (the live link answered "
                       "'Page not found' to the R1 fact-check)")
KENNAMETAL = Source("Kennametal ER collets (DIN 6499)", "overall length: ER11 18, ER16 27.5, ER20 31.5mm", "typical",
                    url="https://kennametal.com/hu/en/products/p.er-standard-collets-metric.1025778.html",
                    note="a search snippet: the page is rendered by script")
REGO_FIX_INSERT = Source("REGO-FIX ER System catalogue (COL1125)", "p. 3: insert the collet's full length where "
                         "possible, never less than 2/3 of the collet bore length", "maker",
                         url="https://www.productivity.com/wp-content/uploads/2020/04/"
                             "Rego-Fix-_ER_System-3-25-20-Interactive.pdf",
                         note="R2: an ER collet's least insertion, 2/3 of its length (the feasibility study read p. 3)")
ONSRUD = Source("LMT Onsrud 63-620 (Penn Tool listing 74053539)", "1/4in shank and cut, 3/8in cutting length, 2in "
                "overall, one flute, upcut", "typical", url="https://www.penntoolco.com/74053539",
                note="a distributor's listing of the maker's catalogue row")
C3D_COLLET = Source("Carbide 3D ER-11 collet and nut", "an 8mm ER11 collet", "typical",
                    url="https://shop.carbide3d.com/products/er-11-collet-and-nut",
                    note="REGO-FIX's ER11 range ends at 7.0mm: a DIN ER11 refuses an 8mm shank")
C3D_COLLET_LENGTH = Source(KENNAMETAL.title, "ER11 18mm", "typical", url=KENNAMETAL.url,
                           note="assumed: the DIN ER11's 18mm, borrowed: Carbide 3D gives no length for its 8mm ER11 "
                                "collet")
DIN_RUNOUT = Source("REGO-FIX ER System catalogue (COL1125), concentricity", "DIN 6499 / ISO 15488 Form B: 0.015mm "
                    "for 1 to 10mm bores, 0.020mm for 10 to 26mm (REGO-FIX's own ER 0.010, ER-UP 0.005)", "standard",
                    url=REGO_FIX.url,
                    note="the DIN class, the loosest a collet may be: an ER20, whose bores reach 13mm, takes the "
                         "0.020mm class")
BOSCH_INSERT = Source("Bosch GOF 20-12 manual", "'The shank of the router bit must be immersed at least 20 mm into "
                      "the collet'", "maker",
                      url="https://www.bosch-pt.com.ph/manuals/professional/ph/en/online-manual/200638923/en-GB/"
                          "4541528459.html",
                      note="a trim router's collet depth is unpublished: the least insertion a maker allows")
C3D_CUTTERS = Source("Carbide 3D cutters (#102, #201, #205E, #251, #274Z, #278Z, #211)", "shank, cut diameter, "
                     "cutting length, overall length, flutes", "typical",
                     url="https://shop.carbide3d.com/products/201-25-end-mill-cutter",
                     note="a vendor's spec tables, in inches")
MAKITA = Source("Makita RT0701C manual and product page", "10,000 to 30,000/min, 1.8kg, 710W input (RT0700C), 1/4 "
                "and 3/8in collets", "maker",
                url="https://cdn.makitatools.com/apps/cms/doc/prod/RT0/647d7eb3-3b81-48d3-b5c1-3ae0fe4e121d_RT0701C_IM.pdf")
MAKITA_CLAMP = Source("Carbide 3D's 65mm router mount and bushing", "'a 65mm diameter body'", "typical",
                      url="https://shop.carbide3d.com/products/shapeoko-3-router-bushing",
                      note="a vendor's; one forum post reads 66mm")
DEWALT = Source("DeWalt DWP611 manual", "16,000 to 27,000rpm, 7A, a 1/4in collet; insert the bit fully, back it out "
                "1.6mm", "maker",
                url="https://assets.dewalt.com/GLOBALBOM/QU/DWP611/1/Instruction_Manual/EN/N336740_DWP611.pdf")
DEWALT_POWER = Source("DeWalt DWP611 manual", "7A at 120V (the manual gives the current, not the watts)", "typical",
                      url=DEWALT.url, note="derived: 7A x 120V = 840W, the apparent power: the real input power is "
                                           "lower, so this is the upper bound")
DEWALT_TYPICAL = Source("the DWP611's clamp and mass", "69mm nominal (68 to 68.75 measured, 71 in one Sienci FAQ); "
                        "1.86 to 2.09kg (retail listings)", "typical",
                        url="https://forum.onefinitycnc.com/t/router-diameter/22758",
                        note="DeWalt publishes neither: the heavier mass is the value (the Z's load)")
KRESS = Source("DamenCNC drawing 3246, AMB (Kress) 800 FME-Q", "Ø43 -0.02/-0.15 over a 24mm collar; the body above "
               "it 67.1 x 71.4mm in section; the collet nut's face 27.7mm ahead of it (280 - 252.3); 1.4kg; 800W in, "
               "420W out; 10,000 to 29,000rpm", "maker",
               url="https://www.damencnc.com/userdata/file/3246-3_AMB_%28Kress%29_800_FME-Q_%28230VAC%29_2D_Dimensions.pdf")
DC52 = Source("52mm 500W ER11 DC spindles (TwoTrees, VXB listings)", "Ø52, about 200mm with its fan, 1.4kg, runout "
              "0.01 to 0.05mm", "typical",
              url="https://grobotronics.com/twotrees-500w-high-speed-spindle-motor-kit.html",
              note="generic; its 500W is input; speed, torque and shaft power are each winding's own, sourced "
                   "on their fields")
DC52_SPEED = Source("a 500W 52mm DC spindle kit (Tindie listing)", "Speed:3000-12000rpm; Maximum Torque:0.55Nm; "
                    "work Voltage:100V DC", "typical",
                    url="https://tindie.com/products/topdirect2023/cnc-spindle-motor-kit-500w-spindel-power-supply")
DC52_100V_POWER = Source(DC52_SPEED.title, "Maximum Torque:0.55Nm, Speed:3000-12000rpm, Power:500W (the 100V kit)",
                         "typical", url=DC52_SPEED.url,
                         note="derived: shaft power about T·ω0/4 = 0.55N·m x 1257rad/s / 4 = 173W (the stall torque and "
                              "the no-load speed of a brushed DC motor; 500W is the input)")
DC52_BODY = Source("52mm 500W ER11 DC spindle (Walmart listing, through a search summary)", "about 200mm in all, "
                   "its 'collet part' about 45mm, its 'chuck part' about Ø16mm", "typical",
                   url="https://www.walmart.com/ip/12592002249",
                   note="derived: 200 - 45 = 155mm, the housing above the collet part (a snippet: the page itself was "
                        "not read); the Ø16 chuck part matches an ERM11 mini nut")
VFD65 = Source("65mm 1.5kW air-cooled ER11 VFD spindle (VXB listing)", "Ø65 x 195mm, about 3.0kg, 24,000rpm",
               "typical", url="https://vxb.com/products/15kw-er11-air-cooled-spindle-motor-65mm-shaft-110v")
VFD65_SPEED = Source("Carbide 3D 65mm VFD Spindle Kit", "8000 to 24000rpm (8k to 24k)", "typical",
                     url="https://shop.carbide3d.com/products/vfd-spindle-kit")
VFD65_BODY = Source(VFD65.title, "Ø65 x 195mm", "typical", url=VFD65.url,
                    note="assumed: the listing's 195mm taken as the housing's length, as body_l means it (the listing "
                         "does not say whether the collet nut is counted)")
VFD80 = Source("80mm 2.2kW water-cooled ER20 spindle (RatRig; Sienci's ER20-A nut)", "Ø80 x 213mm (the nut not "
               "counted), 5.3kg, 2.2kW, 24,000rpm, runout 0.01mm; ER20-A nut M25x1.5", "typical",
               url="https://ratrig.com/products/spindle-kit-80mm-2-2kw-spindle-with-huanyang-vfd-collet-set-water-cooled",
               note="vendors' data; Sienci's is 5.4kg: the heavier is the value")
VFD80_SPEED = Source("Sienci's 1.5 and 2.2kW spindle specifications", "7500 to 24000rpm", "typical",
                     url="https://resources.sienci.com/?p=22503")
VFD80_BODY = Source(VFD80.title, "Ø80 x 213mm (the nut not counted)", "typical", url=VFD80.url,
                    note="assumed: the listing's 213mm taken as the housing's length, as body_l means it (the nut and "
                         "the cable connector are not counted; 230 to 240mm with the nose and nut)")
ER20A_NUT = Source("the ER20-A collet nut on 80mm spindles", "Ø35mm, M25x1.5 (an ER20 M nut: Ø28, M24x1); Sienci's "
                   "80mm spindles name 'ER20-A, M25x1.50mm'", "typical",
                   url="https://forum.langmuirsystems.com/t/mr1-er20-collet-nut-issue-solved/30457/2",
                   note="a search summary of nut listings (the R1 research): the page it came from was not read")
VFD_POWER_IN = Source("a VFD spindle's input power", "its listed rating (1.5kW, 2.2kW)", "typical",
                      note="assumed: the listings rate the motor's output only; its input (the VFD's and the motor's "
                           "losses on top) is taken as the rating, the lower bound")
MMC_ROD = Source("Mitsubishi Materials: an end mill's deflection", "a round rod of an equivalent diameter 0.7 to 0.8 x "
                 "its cutting diameter: deflection with the cube of the overhang, the fourth power of the diameter",
                 "maker", url="https://www.mmc-carbide.com/permanent/courses/70/cutting-edge-classification.html",
                 note="the R1 research's default 0.8·D (0.7·D its conservative bound; E 600GPa), taken over the "
                      "whole stickout as its figures take it")
EQUIVALENT_D = Factor(0.8, MMC_ROD)  # an end mill's equivalent diameter over its cutting diameter (holds)
NOSE_ASSUMED = Source("a trim router's nose and collet nut", "Ø25 round a 1/4in router's collet nut (Makita, "
                      "DeWalt), Ø20 round the Kress's 8mm one; the nut 20mm long", "typical",
                      note="assumed: no maker gives it; measure yours, Spindle(..., nose_d=)")
ROUTER_POWER = Source("a 1.25hp trim router's power at the cutter", "about 450W", "typical",
                      url="https://shapeokoenthusiasts.gitbook.io/shapeoko-cnc-a-to-z/feeds-and-speeds-basics",
                      note="the Shapeoko handbook's; the makers give input power only")
BODY_ASSUMED = Source("a trim router's motor body above its clamp band", "its clamp's diameter, 150mm long",
                      "typical", note="assumed: the makers give the overall length with a base fitted")


# --- collets --------------------------------------------------------------------------------------------------------


@dataclass(frozen=True, repr=False)
class ColletSpec(_BoughtIn):
    """A collet and its nut: it holds shanks `range_min` to `range_max` (each collet of the set `collapse` down from
    its size), it is `length` long (how far a shank may go in: `None` when unpublished, then `insert_min` the least a
    maker allows; give one of the two, or an `EndMill(insert=)`), its nut `nut_d` x `nut_l`; its runout `runout` (a
    DIN 6499 form B collet's). Its `system`: "ER" (a spindle's, swapped for another of the ER family) or "router" (a
    trim router's own, its maker's)."""

    kind: ClassVar[str] = "collet"
    # (carry-over 20): no size words here, "er20" finds the ER20 by its name, not every collet; its phrases
    # match only whole ("collet nut" finds the collets, "nut" alone the bolts)
    aliases: ClassVar[tuple[str, ...]] = ("collet", "er collet")
    phrases: ClassVar[tuple[str, ...]] = ("collet nut", "collet chuck")

    name: str
    range_min: Quantity
    range_max: Quantity
    nut_d: Quantity
    nut_l: Quantity
    length: Quantity | None = None
    insert_min: Quantity | None = None
    runout: Quantity | None = None
    source: str = field(default="", compare=False)
    system: str = "ER"

    @property
    def part(self) -> str:
        return f'EndMill(..., collet="{self.name}")'

    def holds(self, shank: Quantity) -> bool:
        """Whether a shank of this diameter is inside the collet's clamping range."""
        return self.range_min.value - 1e-9 <= shank.value <= self.range_max.value + 1e-9


def _er(name, lo, hi, nut_d, nut_l, length, nut_src=REGO_FIX) -> ColletSpec:
    """An ER collet and its nut; its runout DIN 6499's Form B class for its largest bore (0.015mm to 10mm, then
    0.020mm); R2: its least insertion 2/3 of its length (REGO-FIX)."""
    return ColletSpec(name, sourced(lo * mm, REGO_FIX), sourced(hi * mm, REGO_FIX), sourced(nut_d * mm, nut_src),
                      sourced(nut_l * mm, nut_src), sourced(length * mm, KENNAMETAL),
                      insert_min=sourced(round(length * 2 / 3, 6) * mm, REGO_FIX_INSERT),
                      runout=sourced((0.015 if hi <= 10 else 0.020) * mm, DIN_RUNOUT))


ER11 = _er("ER11", 0.5, 7.0, 19, 11.3, 18)
ERM11 = _er("ERM11", 0.5, 7.0, 16, 12.0, 18)  # the mini nut on a 52mm DC spindle
ER16 = _er("ER16", 0.5, 10, 28, 17.5, 27.5)
ER20 = _er("ER20", 0.5, 13, 34, 19.0, 31.5)
C3D_ER11_8 = ColletSpec("C3D_ER11_8", sourced(8 * mm, C3D_COLLET), sourced(8 * mm, C3D_COLLET),
                        sourced(19 * mm, REGO_FIX), sourced(11.3 * mm, REGO_FIX), sourced(18 * mm, C3D_COLLET_LENGTH))
ROUTER_1_4 = ColletSpec("ROUTER_1_4", sourced(0.25 * inch, MAKITA), sourced(0.25 * inch, MAKITA),
                        sourced(25 * mm, NOSE_ASSUMED), sourced(20 * mm, NOSE_ASSUMED),
                        insert_min=sourced(20 * mm, BOSCH_INSERT), system="router")
ROUTER_8MM = ColletSpec("ROUTER_8MM", sourced(8 * mm, KRESS), sourced(8 * mm, KRESS), sourced(20 * mm, NOSE_ASSUMED),
                        sourced(20 * mm, NOSE_ASSUMED), insert_min=sourced(20 * mm, BOSCH_INSERT), system="router")
# R3: the Makita's 6mm collet cone, for the 6mm shaft its builder measured with. The catalogue's
# MAKITA_RT0701C keeps its 1/4in collet (a catalogue router seats only its own); a 6mm Makita is
# Spindle(spec=dataclasses.replace(MAKITA_RT0701C, collet="ROUTER_6MM")), a head of your own that seats it
MAKITA_6MM = Source("Makita RT0700C (Makita Hong Kong's product page)", "'Collet capacity 6mm,8mm,1/4\",3/8\"'",
                    "maker", url="https://makita.com.hk/en/products/detail/220",
                    note="the RT0700C is the RT0701C's 230V twin (MAKITA reads its 710W from it); the UK datafile "
                         "reads 'Accepts 6mm & 8mm collets': https://www.sitebox.ltd.uk/docs/makita/"
                         "RT0700CX2-datafile.pdf")
ROUTER_6MM = ColletSpec("ROUTER_6MM", sourced(6 * mm, MAKITA_6MM), sourced(6 * mm, MAKITA_6MM),
                        sourced(25 * mm, NOSE_ASSUMED), sourced(20 * mm, NOSE_ASSUMED),
                        insert_min=sourced(20 * mm, BOSCH_INSERT), system="router")
COLLETS = {c.name: c for c in (ER11, ERM11, ER16, ER20, C3D_ER11_8, ROUTER_1_4, ROUTER_8MM, ROUTER_6MM)}


def collet(name: str = "ER11") -> ColletSpec:
    """A listed collet's spec by name (`COLLETS`: ER11, ERM11, ...); an unlisted name is refused, naming them and
    `ColletSpec(...)` for one of your own."""
    key = name.strip().upper() if isinstance(name, str) else None
    if key not in COLLETS:
        _refuse("collet", name, ", ".join(COLLETS), "ColletSpec(...) from your collet's maker")
    return COLLETS[key]


# --- cutters --------------------------------------------------------------------------------------------------------


@dataclass(frozen=True, repr=False)
class EndMillSpec(_BoughtIn):
    """An end mill: `shank` x `oal` overall, cutting `d` over `flute_l`, `flutes`, `end` "flat" or "ball"."""

    kind: ClassVar[str] = "end_mill"
    aliases: ClassVar[tuple[str, ...]] = ("end mill", "endmill", "cutter", "router bit", "bit", "upcut", "downcut",
                                          "o-flute", "single flute")

    name: str
    shank: Quantity
    d: Quantity
    flute_l: Quantity
    oal: Quantity
    flutes: int = 2
    end: str = "flat"
    source: str = field(default="", compare=False)

    @property
    def part(self) -> str:
        """The call that places it: in the first ER collet a catalogue head takes that holds its shank (an 8mm shank
        is no ER11's: the vendor's C3D_ER11_8 in the ER11's nut, or an ER20; no catalogue head takes an ER16)."""
        holder = next((n for n in ("ER11", "C3D_ER11_8", "ER20") if COLLETS[n].holds(self.shank)), None)
        return f'EndMill("{self.name}", collet="{holder}")' if holder else \
            f'EndMill("{self.name}", collet=<a ColletSpec that holds its {self.shank} shank>)'

    def extra(self) -> dict:
        return {"flutes": self.flutes, "end": self.end}

    def fault(self) -> str | None:
        """What is wrong with a spec of your own, naming the field and its fix (fuzz B16: flutes=0 cut 0N, a
        plain 6 for d= crashed), or None: `shank`, `d`, `flute_l` and `oal` finite lengths over 0, `flutes` a whole
        number of 1 or more."""
        for name in ("shank", "d", "flute_l", "oal"):
            v = getattr(self, name)
            if not (isinstance(v, Quantity) and v.dim == "length" and math.isfinite(v.value) and v.value > 0):
                return (f"EndMillSpec {self.name}: {name}= is a length over 0 from the maker's drawing "
                        f"({name}=6*mm), got {value_text(v)}")
        if isinstance(self.flutes, bool) or not isinstance(self.flutes, int) or self.flutes < 1:
            return (f"EndMillSpec {self.name}: flutes= is a whole number of 1 or more (flutes=2), got "
                    f"{value_text(self.flutes)}")
        return None


def _c3d(name, shank, d, flute, oal, flutes, end="flat") -> EndMillSpec:
    return EndMillSpec(name, sourced(shank * inch, C3D_CUTTERS), sourced(d * inch, C3D_CUTTERS),
                       sourced(flute * inch, C3D_CUTTERS), sourced(oal * inch, C3D_CUTTERS), flutes, end)


C3D_102 = _c3d("C3D_102", 0.125, 0.125, 0.5, 1.5, 2)
C3D_274Z = _c3d("C3D_274Z", 0.125, 0.125, 0.5, 1.5, 1)
C3D_201 = _c3d("C3D_201", 0.25, 0.25, 0.75, 2.5, 3)
C3D_205E = _c3d("C3D_205E", 0.25, 0.25, 1.0, 2.5, 2)
C3D_251 = _c3d("C3D_251", 0.25, 0.25, 0.75, 2.5, 2)
C3D_278Z = _c3d("C3D_278Z", 0.25, 0.25, 0.75, 2.5, 1)
C3D_211 = EndMillSpec("C3D_211", *(sourced(v * mm, C3D_CUTTERS) for v in (8, 8, 26, 75)), 2)
# R2: a shorter 1/4in cutter, 32.8mm out of an ER11 (the #201 stands 45.5mm out): one flute, upcut
ONSRUD_63_620 = EndMillSpec("ONSRUD_63_620", *(sourced(v * inch, ONSRUD) for v in (0.25, 0.25, 0.375, 2.0)), 1)
END_MILLS = {e.name: e for e in (C3D_102, C3D_274Z, C3D_201, C3D_205E, C3D_251, C3D_278Z, C3D_211, ONSRUD_63_620)}


def end_mill(name: str = "C3D_201") -> EndMillSpec:
    """A listed end mill's spec by name (`END_MILLS`, Carbide 3D's); an unlisted name is refused, naming them and
    `EndMill(spec=EndMillSpec(...))` for one of your own."""
    key = name.strip().upper() if isinstance(name, str) else None
    if key not in END_MILLS:
        _refuse("EndMill", name, ", ".join(END_MILLS) + " (Carbide 3D)", "EndMill(spec=EndMillSpec(...))")
    return END_MILLS[key]


def _names(names) -> str:
    """`collet="A", "B" or "C"`."""
    quoted = [f'"{n}"' for n in names]
    return "collet=" + (", ".join(quoted[:-1]) + " or " if len(quoted) > 1 else "") + quoted[-1]


def _same_nut(c: ColletSpec, other: ColletSpec) -> bool:
    return abs(c.nut_d.value - other.nut_d.value) < 1e-6 and abs(c.nut_l.value - other.nut_l.value) < 1e-6


def seats(head: "ToolSpec", c: ColletSpec) -> bool:
    """Whether head `head` takes collet `c` (M1: the head's nut decides the collet): a spindle an ER collet
    for its own collet's nut (an ER11 in an ER11 nut; never an ER20, nor the ER11 nut's collet on the DC52's mini
    nut); a trim router its maker's own collet, or a `ColletSpec(..., system="router")` of your own. A head whose
    collet is not in `COLLETS` (a ToolSpec of your own) takes any."""
    own = COLLETS.get(head.collet)
    if own is None:
        return True
    if head.family == "router":
        return c == own or (c.system == "router" and COLLETS.get(c.name) != c)
    return c.system == own.system and _same_nut(c, own)


def _takers(shank: Quantity, fits=None) -> list[tuple[str, list[str]]]:
    """Each catalogue head and the collets of `fits` (default: the catalogue's) it takes that hold `shank`."""
    fits = list(COLLETS.values()) if fits is None else fits
    return [(h.name, [c.name for c in fits if seats(h, c) and c.holds(shank)]) for h in SPINDLES.values()]


def seat_refusal(head: "ToolSpec", cutter: EndMillSpec, holder: ColletSpec, insert=None, bore=None) -> str | None:
    """Why `cutter` in `holder` does not fit `head` (`joint(spindle.nut, cutter.nut)`), naming the fix; None when it
    fits. The fix: the collets the head takes that hold this shank; else the cutters its collet holds, the heads
    whose nut takes a collet that holds it, and a collet of your own. R2: a cutter set deeper than its collet
    (`insert`) goes on into the spindle's bore, which must be stated (`bore`, `Spindle(..., bore=)`) and deep enough:
    no maker draws one."""
    if seats(head, holder):
        if insert is not None and holder.length is not None and insert.value > holder.length.value + 1e-9:
            past = insert.value - holder.length.value
            if bore is None or bore.value + 1e-9 < past:
                had = f"its stated bore={bore}" if bore is not None else "no bore= stated: no maker draws it"
                return (f"the {cutter.name} set {insert} deep goes {Quantity(past, 'length')} past the {holder.name}'s "
                        f"{holder.length}, into the {head.name}'s bore ({had}): measure the bore and give it, "
                        f"Spindle(\"{head.name}\", ..., bore=<its depth>), or insert= up to {holder.length}")
        return None
    own = COLLETS[head.collet]
    took = [c for c in COLLETS.values() if seats(head, c)]
    if head.family == "router":
        why = f"a trim router takes its maker's collet, the {own.name}"
    elif holder.system != own.system:
        why = f"the {holder.name} is a trim router's collet; its nut is the {own.name}'s"
    else:
        why = f"its nut is the {own.name}'s ({own.nut_d} x {own.nut_l}), not the {holder.name}'s"
    said = f"the {cutter.name} in the {holder.name} does not fit the {head.name}: {why}"
    held = [c.name for c in took if c.holds(cutter.shank)]
    if held:
        return f'{said}: use EndMill("{cutter.name}", {_names(held)})'
    cutters = [n for n, e in END_MILLS.items() if any(c.holds(e.shank) for c in took)]
    fixes = [f"a cutter the {head.name}'s {own.name} holds ({', '.join(cutters)})"] if cutters else []
    heads = ", ".join(f"the {h} takes {' or '.join(names)}" for h, names in _takers(cutter.shank) if names)
    if heads:
        fixes.append(f"this cutter in another head ({heads})")
    fixes.append('a ColletSpec(..., system="router") of your own for this shank, from your router\'s maker'
                 if head.family == "router" else f"a ColletSpec(...) of your own for this shank in the {own.name}'s "
                                                 f"nut (nut_d={own.nut_d}, nut_l={own.nut_l})")
    return (f"{said}; no collet it takes holds its {cutter.shank} shank: use " + ", ".join(fixes[:-1])
            + (", or " if len(fixes) > 1 else "") + fixes[-1])


def holder_fix(cutter: EndMillSpec, holder: ColletSpec) -> str:
    """What to do about a shank outside `holder`'s range: for an ER collet, the ER collets that hold it and that a
    catalogue head takes (never an ER16, which none does), those for this nut first (an ER20 does not fit an
    ER11's nut: another head's); the cutters `holder` holds; a `ColletSpec(...)` of your own. A router's collet is its
    maker's: no other collet is named for it (another router's does not fit), and the ColletSpec it is told to write
    is marked `system="router"`."""
    fits = [] if holder.system == "router" else [
        c for c in COLLETS.values() if c.system == holder.system and c is not holder and c.holds(cutter.shank)
        and any(seats(h, c) for h in SPINDLES.values())]
    here = [c.name for c in fits if _same_nut(c, holder)]
    there = [c.name for c in fits if not _same_nut(c, holder)]
    cutters = [n for n, e in END_MILLS.items() if holder.holds(e.shank)]
    fixes = []
    if here:
        fixes.append(f"a collet that holds it in this nut ({_names(here)})")
    if there:
        # a head by its own collet's nut, so the C3D_ER11_8 names the ER11 heads (not by its collet's name)
        heads = _takers(cutter.shank, [c for c in fits if c.name in there])
        said = ", ".join(f"the {head} takes {' or '.join(names)}" for head, names in heads if names)
        fixes.append(f"{'one' if here else 'a collet that holds it'} in a head with another nut ({_names(there)}"
                     + (f": {said})" if said else ")"))
    if cutters:
        fixes.append(f"a cutter the {holder.name} holds ({', '.join(cutters)})")
    fixes.append('a ColletSpec(..., system="router") of your own for this shank, from your router\'s maker'
                 if holder.system == "router" else "a ColletSpec(...) of your own for this shank, from your collet's "
                                                   "maker")
    return ", ".join(fixes[:-1]) + (", or " if len(fixes) > 1 else "") + fixes[-1]


def stickout(cutter: EndMillSpec, holder: ColletSpec, insert: Quantity | None = None) -> Quantity:
    """How far the cutter's tip stands out of the nut's face: its overall length less what the collet holds, the
    least of the collet's length and the shank's (no flutes inside the collet), or `insert` (R1 research: tip =
    nut face - (OAL - insertion)), which is at most the shank's length: a deeper one buries the flutes."""
    shank_l = cutter.oal.value - cutter.flute_l.value
    if insert is not None:
        insert = require(insert, "length", f"EndMill(\"{cutter.name}\") insert= (how deep its shank sits in the "
                         f"collet, insert=18*mm)", caller_source())
        if insert.value < 0:
            raise PartError(f"EndMill(\"{cutter.name}\", insert={insert}): insert= is negative: it is how deep the "
                            f"shank sits in the collet; leave it off for the {holder.name}'s own depth",
                            source=caller_source())
        if insert.value > shank_l + 1e-9:
            raise PartError(f"EndMill(\"{cutter.name}\", insert={insert}): insert= is more than its "
                            f"{Quantity(shank_l, 'length')} of shank (its {cutter.oal} overall less {cutter.flute_l} "
                            f"of flutes): the flutes would sit inside the collet or the spindle's bore; give insert= "
                            f"up to that, or leave it off", source=caller_source())
        least = holder.insert_min
        if least is not None and insert.value < least.value - 1e-9:
            fix = (f"give insert= at least that (insert={least.value:g}*mm), or leave it off for that least"
                   if least.value <= shank_l + 1e-9 else
                   f"its {Quantity(shank_l, 'length')} of shank is under it: a cutter with a longer shank")
            whose = getattr(getattr(least, "source", None), "title", None)
            raise PartError(f"EndMill(\"{cutter.name}\", insert={insert}): insert= is under the {holder.name}'s least "
                            f"insertion, {least}{f' ({whose})' if whose else ''}: {fix}", source=caller_source())
        held = insert.value
    elif holder.length is not None:
        held = min(holder.length.value, shank_l)
    elif holder.insert_min is not None:
        held = min(holder.insert_min.value, shank_l)
    else:
        raise PartError(f"EndMill(\"{cutter.name}\") in the {holder.name}: the collet gives neither length= (how far "
                        f"a shank goes into it) nor insert_min= (the least a maker allows): give one on "
                        f"ColletSpec(..., length=18*mm), or say how deep this cutter sits, EndMill(..., insert=18*mm)",
                        source=caller_source())
    return Quantity(cutter.oal.value - held, "length")


# --- heads ----------------------------------------------------------------------------------------------------------


@dataclass(frozen=True, repr=False)
class ToolSpec(_BoughtIn):
    """A spindle or trim router as a bought part: `family` "spindle" or "router"; its clamp band `clamp_d` (the body
    its mount grips; `band` long where the maker draws one, the body above it `section_w` x `section_h` where that is
    not round), its body `body_l`: the clamped housing's length, from the band's lower edge up to its back end,
    without the collet nut and the nose (a listing's overall length less its collet part, where it counts them); its
    nose from the band's lower edge to the collet nut's face (`nose`, None where unpublished: a parameter), the nose's
    `nose_d` (its nut's); `mass`; `volts` (the supply voltage it is wound for, W3; None: not published); `power_in` (its rating) and
    `power_out` (at the cutter, estimated where only input
    is given); `rpm_min` to `rpm_max`; its `collet`; `runout`. Each `body_l` says on its Source how it was got."""

    kind: ClassVar[str] = "spindle"
    aliases: ClassVar[tuple[str, ...]] = ("spindle", "router", "trim router", "dc spindle", "vfd spindle",
                                          "milling motor")

    name: str
    family: str
    clamp_d: Quantity
    body_l: Quantity
    nose_d: Quantity
    mass: Quantity
    power_in: Quantity
    power_out: Quantity
    rpm_min: Quantity
    rpm_max: Quantity
    collet: str = "ER11"
    nose: Quantity | None = None
    band: Quantity | None = None
    runout: Quantity | None = None
    source: str = field(default="", compare=False)
    section_w: Quantity | None = None
    section_h: Quantity | None = None
    volts: Quantity | None = None  # W3: the winding's rated volts (None: not published), a `V` quantity
    shaft: "SpindleShaft | None" = None  # fab gaps 2026-11-08: its shaft and bearings, for its nose's stiffness

    # of a fan-cooled spindle's losses, what stays in its body and its clamp (assumed: its own fan blows the rest out)
    BODY_SHARE: ClassVar[float] = 0.05

    def loss_in_body(self, volts: float, amps: float) -> tuple | None:
        """`(watts, words)`: the heat it leaves in its body at `volts` and `amps` (the electrics kit's heat, heat round
        two): `BODY_SHARE` of its losses at that draw, (1 - out/in)·V·I, by its catalogue power in and out."""
        if not self.power_in.value > 0:
            return None
        lost = max(0.0, 1.0 - float(self.power_out.value) / float(self.power_in.value))
        words = (f"{self.BODY_SHARE:g} of its losses in its body: {self.BODY_SHARE:g} x (1 - "
                 f"{float(self.power_out.value):g}/{float(self.power_in.value):g}) x {volts:g}V x {amps:.3g}A (its "
                 f"catalogue power in and out; the share assumed: its own fan blows the rest out)")
        return self.BODY_SHARE * lost * volts * amps, words

    def __post_init__(self):
        if self.volts is not None and not (isinstance(self.volts, Quantity) and self.volts.dim == "voltage"
                                           and self.volts.value > 0):
            raise PartError(f"ToolSpec {self.name}: volts is the winding's supply voltage, a positive voltage "
                            f"(volts=48*V), or None: not published; got {value_text(self.volts)}",
                            source=caller_source())
        if not 0 <= self.rpm_min.value <= self.rpm_max.value or not 0 < self.rpm_max.value < math.inf:
            raise PartError(f"ToolSpec {self.name}: it runs from rpm_min to rpm_max, a top speed over 0 at least the "
                            f"lowest (rpm_min=3000*rpm, rpm_max=12000*rpm); got {self.rpm_min} to {self.rpm_max}",
                            source=caller_source())

    @property
    def part(self) -> str:
        return f'Spindle("{self.name}", nose=...)' if self.nose is None else f'Spindle("{self.name}")'

    def body_volume(self) -> float:
        """The modelled body's volume (mm³; the nose, a parameter, is left out): the clamp's cylinder `body_l` long, or
        with a `band` its collar and the `section_w` x `section_h` box above it."""
        r, body = self.clamp_d.value / 2, self.body_l.value
        if self.band is None:
            return math.pi * r * r * body
        if self.band.value > body + 1e-9:
            raise PartError(f"ToolSpec {self.name}: its band= {self.band} is longer than its body_l= {self.body_l}: "
                            f"body_l is the whole housing from the band's lower edge, the band and the body above "
                            f"it; give body_l= at least the band, or a shorter band=", source=caller_source())
        if self.section_w is None or self.section_h is None:
            raise PartError(f"ToolSpec {self.name} has a band= but no body section: give section_w= and section_h= "
                            f"(the body above the band, across), or drop band=", source=caller_source())
        return math.pi * r * r * self.band.value + self.section_w.value * self.section_h.value * (
            body - self.band.value)

    def effective_density(self) -> float:
        """Its mass over its modelled body (g/cm³): the density at which the body weighs the catalogue's mass."""
        volume = self.body_volume()
        if not (volume > 0 and self.mass.value > 0):
            raise PartError(f"ToolSpec {self.name} has no mass or no body: give mass= and body_l= (and clamp_d=) "
                            f"above zero", source=caller_source())
        return self.mass.value / (volume / 1000)

    @property
    def material(self) -> str:
        """Its effective material: its mass over its modelled body. The six catalogue heads' are registered
        (`aicad.kits.cnc.cnc_materials`: `spindle_<name>`); a spec of your own is `spindle_custom_<name>`, whose density its
        `Spindle` carries (`Spindle.own_density`, from `effective_density()`: nothing global is written, and a
        catalogue head's name with other numbers is yours, not the catalogue's). A spec with no mass or no body reads
        the project's default material: `Spindle` refuses it when it builds."""
        if SPINDLES.get(self.name) == self:
            return "spindle_" + self.name.lower()
        try:
            self.effective_density()
        except PartError:  # the build refuses such a spec, naming the field; the tree still reads a material
            return "default"
        return "spindle_custom_" + self.name.lower()

    def extra(self) -> dict:
        out = {"collet": self.collet, "nose": f"{self.nose}" if self.nose is not None else "a parameter: nose="}
        if self.volts is not None:
            out["volts"] = f"{self.volts.value:g}V"
        return out


def _head(name, family, clamp, body, nose_d, kg, p_in, p_out, lo, hi, collet_name, src, *, nose=None, band=None,
          runout=None, section=None, clamp_src=None, body_src=None, nose_d_src=None, mass_src=None, in_src=None,
          out_src=None, lo_src=None, hi_src=None):
    """A head's spec, each value on `src` unless its own source is given (a trim router's clamp, body, nose and
    power at the cutter are others': typical; a derived or assumed number its own, which says so). `section` the
    body's width and depth above its band."""
    def s(x, own=None):
        return sourced(x, own or src)

    w, h = (None, None) if section is None else (s(section[0] * mm), s(section[1] * mm))
    return ToolSpec(name, family, s(clamp * mm, clamp_src), s(body * mm, body_src), s(nose_d * mm, nose_d_src),
                    s(kg * 1000 * g, mass_src), s(p_in * W, in_src), s(p_out * W, out_src), s(lo * rpm, lo_src),
                    s(hi * rpm, hi_src), collet_name, None if nose is None else s(nose * mm),
                    None if band is None else s(band * mm), None if runout is None else s(runout * mm), section_w=w,
                    section_h=h)


@dataclass(frozen=True)
class BearingBalls:
    """A deep-groove ball bearing's balls (spindle nose, fab gaps 2026-11-08): `balls` how many, `ball_d` their
    diameter (mm), each read from its maker's sheet (`source`)."""

    name: str
    balls: int
    ball_d: float
    source: Source = field(compare=False, default=None)


GMN_608 = Source("GMN deep groove ball bearing 608 data sheet", "Number of Balls Z 7, Ball Diameter Dw 3.969", "maker",
                 url="https://www.gmnbt.com/assets/pdf/Radial/608.pdf?r=false")
GMN_6001 = Source("GMN deep groove ball bearing 6001 data sheet", "Number of Balls Z 8, Ball Diameter Dw 4.762",
                  "maker", url="https://www.gmnbt.com/assets/pdf/Radial/6001.pdf?r=false")
BALL_BEARINGS = {b.name: b for b in (BearingBalls("608", 7, 3.969, GMN_608), BearingBalls("6001", 8, 4.762, GMN_6001))}


@dataclass(frozen=True)
class SpindleShaft:
    """A spindle's shaft on its two ball bearings (fab gaps 2026-11-08): `front` and `rear` their designations
    (`BALL_BEARINGS`), `shaft_d` its diameter (mm), `span` the bearings' centres apart and `overhang` the front
    bearing's centre to the collet nut's face, each `(least, most)` mm where the spindle's own drawing is not
    published; `source` what each is read from; `chuck_d` and `chuck_l` the collet chuck on its end (its body's
    diameter, its length back from the nut's face: that much of the overhang is the chuck's, not the shaft's). `structure.springs.nose_from_shaft` reads its nose's stiffness."""

    front: str
    rear: str
    shaft_d: float
    span: tuple
    overhang: tuple
    source: Source = field(compare=False, default=None)
    chuck_d: float | None = None  # mm: the collet chuck pressed on its end (an ER11A's body), stiffer than the shaft
    chuck_l: float = 0.0  # mm: that chuck's length back from the nut's face

    def __post_init__(self):
        for name in (self.front, self.rear):
            if name not in BALL_BEARINGS:
                raise PartError(f"SpindleShaft: bearing {name!r} is not in aicad's catalogue "
                                f"({', '.join(BALL_BEARINGS)}): add its balls and their diameter from its sheet")
        for what, (lo, hi) in (("span", self.span), ("overhang", self.overhang)):
            if not (0 < lo <= hi and math.isfinite(hi)):
                raise PartError(f"SpindleShaft: {what} is (least, most) mm, over 0, least first; got {(lo, hi)}")
        if not (self.shaft_d > 0 and math.isfinite(self.shaft_d)):
            raise PartError(f"SpindleShaft: shaft_d is its diameter in mm, over 0; got {self.shaft_d}")
        if self.chuck_d is not None and not (self.chuck_d >= self.shaft_d and 0 <= self.chuck_l <= self.overhang[0]):
            raise PartError(f"SpindleShaft: the chuck is over the shaft (chuck_d >= shaft_d) and within the least "
                            f"overhang (0 <= chuck_l <= {self.overhang[0]:g}mm); got Ø{self.chuck_d} x {self.chuck_l}")


DC52_SHAFT = Source("cheap 52mm ER11 spindles: kits' ER11-8mm chuck; teardowns", "an 8mm shaft at its chuck (the kits' "
                    "'ER11-8mm chuck', https://www.ebay.de/itm/405208597588), so 8mm-bore bearings; a cheap ER11 "
                    "spindle's '~80mm chuck overhang, the 120mm bearing spacing'", "typical",
                    url="https://misterg.org.uk/making-a-stiffer-er11-spindle/",
                    note="assumed: a 608 at each end (8mm bore; one teardown's rear bearing was swapped for a "
                         "printer kit's spare, https://forum.v1e.com/t/i-took-apart-my-cheap-spindle-to-see-if-i-"
                         "could-improve-it/11750; no listing names them), the span 80 to 120mm and the front "
                         "bearing 55 to 80mm from the nut face (the listing's 45mm chuck part plus the bearing's "
                         "seat, up to MisterG's ~80mm): none read from this spindle's drawing; measure yours. Its "
                         "chuck an ER11A-8mm's: 16mm body, 40mm high (https://fluxelectronix.com/shop/er11-chuck-"
                         "for-8mm-spindle-motor-shaft/)")


DC52_500W = _head("DC52_500W", "spindle", 52, 155, 16, 1.4, 500, 173, 3000, 12000, "ERM11", DC52, runout=0.05,
                  body_src=DC52_BODY, nose_d_src=DC52_BODY, lo_src=DC52_SPEED, hi_src=DC52_SPEED,
                  out_src=DC52_100V_POWER)
VFD65_1500W = _head("VFD65_1500W", "spindle", 65, 195, 19, 3.0, 1500, 1500, 8000, 24000, "ER11", VFD65,
                    body_src=VFD65_BODY, lo_src=VFD65_SPEED, nose_d_src=REGO_FIX, in_src=VFD_POWER_IN)
VFD80_2200W = _head("VFD80_2200W", "spindle", 80, 213, 35, 5.4, 2200, 2200, 7500, 24000, "ER20", VFD80, runout=0.01,
                    body_src=VFD80_BODY, lo_src=VFD80_SPEED, nose_d_src=ER20A_NUT, in_src=VFD_POWER_IN)
MAKITA_RT0701C = _head("MAKITA_RT0701C", "router", 65, 150, 25, 1.8, 710, 450, 10000, 30000, "ROUTER_1_4", MAKITA,
                       clamp_src=MAKITA_CLAMP, body_src=BODY_ASSUMED, nose_d_src=NOSE_ASSUMED, out_src=ROUTER_POWER)
DEWALT_DWP611 = _head("DEWALT_DWP611", "router", 69, 150, 25, 2.09, 840, 450, 16000, 27000, "ROUTER_1_4", DEWALT,
                      clamp_src=DEWALT_TYPICAL, body_src=BODY_ASSUMED, nose_d_src=NOSE_ASSUMED, mass_src=DEWALT_TYPICAL,
                      in_src=DEWALT_POWER, out_src=ROUTER_POWER)
KRESS_800 = _head("KRESS_800", "router", 43, 228.3 + 24, 20, 1.4, 800, 420, 10000, 29000, "ROUTER_8MM", KRESS,
                  nose=27.7, band=24, section=(67.1, 71.4), nose_d_src=NOSE_ASSUMED)
DC52_KIT_VOLTS = Source("Tindie topdirect2023 500W spindle kit; VXB 0-100V governor (resellers)", "'work Voltage:100V "
                        "DC', 3000-12000rpm; the kit's governor outputs 0 to 100V DC, up to 6A", "typical",
                        url="https://tindie.com/products/topdirect2023/cnc-spindle-motor-kit-500w-spindel-power-supply",
                        note="Maker Forums (2017): a Banggood 500W kit rated 5500-12000rpm, run on a 48V supply and a "
                             "PWM board, could not exceed about 5000rpm, as a 100V-wound brushed motor at 48V does "
                             "(12000 x 48/100 = 5800rpm, derived); 12,000rpm and 0.6N·m are the 48V "
                             "listing's, which is DC52_500W_48V. https://forum.makerforums.info/t/help-needed-chinese-"
                             "500w-spindle-rpm-does-not-reach-high-end-limit-i-have/5110")
DC52_48V_LISTING = Source("52mm spindle, ER11, '500W, DC48V, 12000RPM, 600mN.m' (Walmart 12592002249, ManoMano)",
                          "listing titles: DC48V, 12000RPM, 600mN.m (0.6N·m)", "typical",
                          url="https://www.walmart.com/ip/12592002249",
                          note="snippet titles only (the Walmart page failed to load): the winding voltage, the speed and the "
                               "0.6N·m torque are from the title; the 190W at the shaft is derived (T·ω0/4 = 0.6 x "
                               "1257 / 4); the body is the 100V kit's (same 52mm clamp)")
DC52_48V_LOW = Source(DC52_48V_LISTING.title, "no low speed in the 48V listing's title", "typical",
                      url=DC52_48V_LISTING.url,
                      note="assumed: 3000rpm, as the 100V kit's low end (its governor's floor); the 48V listing "
                           "gives none (fix 2's re-review n1)")
DC52_500W = replace(DC52_500W, volts=sourced(100 * V, DC52_KIT_VOLTS),
                    shaft=SpindleShaft("608", "608", 8.0, (80.0, 120.0), (55.0, 80.0), DC52_SHAFT, chuck_d=16.0,
                                       chuck_l=40.0))
DC52_500W_48V = replace(DC52_500W, name="DC52_500W_48V", volts=sourced(48 * V, DC52_48V_LISTING),
                        rpm_max=sourced(12000 * rpm, DC52_48V_LISTING), power_out=sourced(190 * W, DC52_48V_LISTING),
                        rpm_min=sourced(3000 * rpm, DC52_48V_LOW))
SPINDLES = {h.name: h for h in (DC52_500W, DC52_500W_48V, VFD65_1500W, VFD80_2200W, MAKITA_RT0701C, DEWALT_DWP611,
                                KRESS_800)}


def spindle(name: str = "DC52_500W") -> ToolSpec:
    """A listed spindle's or trim router's spec by name (`SPINDLES`); an unlisted name is refused, naming them and
    `Spindle(spec=ToolSpec(...))` from your spindle's drawing."""
    key = name.strip().upper() if isinstance(name, str) else None
    if key not in SPINDLES:
        _refuse("Spindle", name, ", ".join(SPINDLES), "Spindle(spec=ToolSpec(...)) from your spindle's drawing")
    return SPINDLES[key]


ITEMS = [*SPINDLES.values(), *COLLETS.values(), *END_MILLS.values()]

__all__ = ["BALL_BEARINGS", "BearingBalls", "SpindleShaft", "COLLETS", "ColletSpec", "END_MILLS", "EndMillSpec", "SPINDLES", "ToolSpec", *COLLETS, *END_MILLS,
           *SPINDLES, "collet", "end_mill", "spindle", "stickout"]
__all__ = [n for n in dict.fromkeys(__all__) if n.isidentifier() and n in globals()]
