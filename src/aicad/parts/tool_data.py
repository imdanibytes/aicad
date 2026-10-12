"""A router's cutting head, bought in (R1 spec §2): spindles and trim routers (`ToolSpec`: the clamp band's diameter,
the body, the nose from the band to the collet nut's face (a parameter where no maker publishes it), mass, input and
shaft power, speed range, runout), ER collets and their nuts (REGO-FIX), and hobby end mills (Carbide 3D). The tip
sits at the nut's face less the cutter's stickout: its overall length less what the collet holds.

The numbers come from docs/superpowers/research/research_notes/Router drive parts and tool tip/spindles_and_tools.md
(retrieved 2026-10-12).

Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass, field
from typing import ClassVar

from aicad.cards._core import Source, sourced
from aicad.core.units import Quantity, W, g, inch, mm, rpm
from aicad.parts.data import _BoughtIn, _refuse

# --- sources --------------------------------------------------------------------------------------------------------

REGO_FIX = Source("REGO-FIX ER System catalogue (COL1125)", "clamping ranges, Hi-Q/ER and ERM nuts (OD x length, "
                  "thread), concentricity", "maker",
                  url="https://www.productivity.com/wp-content/uploads/2020/04/Rego-Fix-_ER_System-3-25-20-Interactive.pdf")
KENNAMETAL = Source("Kennametal ER collets (DIN 6499)", "overall length: ER11 18, ER16 27.5, ER20 31.5mm", "typical",
                    url="https://kennametal.com/hu/en/products/p.er-standard-collets-metric.1025778.html",
                    note="a search snippet: the page is rendered by script")
C3D_COLLET = Source("Carbide 3D ER-11 collet and nut", "an 8mm ER11 collet", "typical",
                    url="https://shop.carbide3d.com/products/er-11-collet-and-nut",
                    note="REGO-FIX's ER11 range ends at 7.0mm: a DIN ER11 refuses an 8mm shank")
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
DEWALT_TYPICAL = Source("the DWP611's clamp and mass", "69mm nominal (68 to 68.75 measured, 71 in one Sienci FAQ); "
                        "1.86 to 2.09kg (retail listings)", "typical",
                        url="https://forum.onefinitycnc.com/t/router-diameter/22758",
                        note="DeWalt publishes neither: the heavier mass is the value (the Z's load)")
KRESS = Source("DamenCNC drawing 3246, AMB (Kress) 800 FME-Q", "Ø43 -0.02/-0.15 over a 24mm collar; the collet nut's "
               "face 27.7mm ahead of it (280 - 252.3); 1.4kg; 800W in, 420W out; 10,000 to 29,000rpm", "maker",
               url="https://www.damencnc.com/userdata/file/3246-3_AMB_%28Kress%29_800_FME-Q_%28230VAC%29_2D_Dimensions.pdf")
DC52 = Source("52mm 500W ER11 DC spindles (TwoTrees, VXB listings)", "Ø52, about 200mm with its fan, 1.4kg, 12,000rpm "
              "at 48V, 0.6N·m peak, runout 0.01 to 0.05mm", "typical",
              url="https://grobotronics.com/twotrees-500w-high-speed-spindle-motor-kit.html",
              note="generic; its 500W is input: shaft power about T_stall·ω0/4 = 190W (derived)")
VFD65 = Source("65mm 1.5kW air-cooled ER11 VFD spindle (VXB listing)", "Ø65 x 195mm, about 3.0kg, 24,000rpm",
               "typical", url="https://vxb.com/products/15kw-er11-air-cooled-spindle-motor-65mm-shaft-110v")
VFD80 = Source("80mm 2.2kW water-cooled ER20 spindle (RatRig; Sienci's ER20-A nut)", "Ø80 x 213mm (the nut not "
               "counted), 5.3kg, 2.2kW, 24,000rpm, runout 0.01mm; ER20-A nut M25x1.5", "typical",
               url="https://ratrig.com/products/spindle-kit-80mm-2-2kw-spindle-with-huanyang-vfd-collet-set-water-cooled",
               note="vendors' data; Sienci's is 5.4kg: the heavier is the value")
NOSE_ASSUMED = Source("a trim router's nose", "Ø25 round its collet nut", "typical",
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
    maker allows), its nut `nut_d` x `nut_l`; its runout `runout` (a DIN 6499 form B collet's)."""

    kind: ClassVar[str] = "collet"
    aliases: ClassVar[tuple[str, ...]] = ("collet", "er collet", "er11", "er16", "er20")

    name: str
    range_min: Quantity
    range_max: Quantity
    nut_d: Quantity
    nut_l: Quantity
    length: Quantity | None = None
    insert_min: Quantity | None = None
    runout: Quantity | None = None
    source: str = field(default="", compare=False)

    @property
    def part(self) -> str:
        return f'EndMill(..., collet="{self.name}")'


def _er(name, lo, hi, nut_d, nut_l, length, nut_src=REGO_FIX) -> ColletSpec:
    return ColletSpec(name, sourced(lo * mm, REGO_FIX), sourced(hi * mm, REGO_FIX), sourced(nut_d * mm, nut_src),
                      sourced(nut_l * mm, nut_src), sourced(length * mm, KENNAMETAL),
                      runout=sourced(0.015 * mm, REGO_FIX))


ER11 = _er("ER11", 0.5, 7.0, 19, 11.3, 18)
ERM11 = _er("ERM11", 0.5, 7.0, 16, 12.0, 18)  # the mini nut on a 52mm DC spindle
ER16 = _er("ER16", 0.5, 10, 28, 17.5, 27.5)
ER20 = _er("ER20", 0.5, 13, 34, 19.0, 31.5)
C3D_ER11_8 = ColletSpec("C3D_ER11_8", sourced(8 * mm, C3D_COLLET), sourced(8 * mm, C3D_COLLET), sourced(19 * mm, REGO_FIX),
                      sourced(11.3 * mm, REGO_FIX), sourced(18 * mm, KENNAMETAL))
ROUTER_1_4 = ColletSpec("ROUTER_1_4", sourced(0.25 * inch, MAKITA), sourced(0.25 * inch, MAKITA),
                        sourced(25 * mm, NOSE_ASSUMED), sourced(20 * mm, NOSE_ASSUMED),
                        insert_min=sourced(20 * mm, BOSCH_INSERT))
ROUTER_8MM = ColletSpec("ROUTER_8MM", sourced(8 * mm, KRESS), sourced(8 * mm, KRESS), sourced(20 * mm, NOSE_ASSUMED),
                        sourced(20 * mm, NOSE_ASSUMED), insert_min=sourced(20 * mm, BOSCH_INSERT))
COLLETS = {c.name: c for c in (ER11, ERM11, ER16, ER20, C3D_ER11_8, ROUTER_1_4, ROUTER_8MM)}


def collet(name: str = "ER11") -> ColletSpec:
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
        return f'EndMill("{self.name}", collet="ER11")'

    def extra(self) -> dict:
        return {"flutes": self.flutes, "end": self.end}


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
END_MILLS = {e.name: e for e in (C3D_102, C3D_274Z, C3D_201, C3D_205E, C3D_251, C3D_278Z, C3D_211)}


def end_mill(name: str = "C3D_201") -> EndMillSpec:
    key = name.strip().upper() if isinstance(name, str) else None
    if key not in END_MILLS:
        _refuse("EndMill", name, ", ".join(END_MILLS) + " (Carbide 3D)", "EndMill(spec=EndMillSpec(...))")
    return END_MILLS[key]


def stickout(cutter: EndMillSpec, holder: ColletSpec, insert: Quantity | None = None) -> Quantity:
    """How far the cutter's tip stands out of the nut's face: its overall length less what the collet holds, the
    least of the collet's length and the shank's (no flutes inside the collet), or `insert` (R1 research: tip =
    nut face - (OAL - insertion))."""
    shank_l = cutter.oal.value - cutter.flute_l.value
    if insert is not None:
        held = insert.value
    elif holder.length is not None:
        held = min(holder.length.value, shank_l)
    else:
        held = min(holder.insert_min.value, shank_l)
    return Quantity(cutter.oal.value - held, "length")


# --- heads ----------------------------------------------------------------------------------------------------------


@dataclass(frozen=True, repr=False)
class ToolSpec(_BoughtIn):
    """A spindle or trim router as a bought part: `family` "spindle" or "router"; its clamp band `clamp_d` (the body
    its mount grips; `band` long where the maker draws one), its body `body_l` above the band's lower edge, its nose
    from there to the collet nut's face (`nose`, None where unpublished: a parameter), the nose's `nose_d` (its nut's);
    `mass`; `power_in` (its rating) and `power_out` (at the cutter, estimated where only input is given); `rpm_min` to
    `rpm_max`; its `collet`; `runout`."""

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

    @property
    def part(self) -> str:
        return f'Spindle("{self.name}", nose=...)' if self.nose is None else f'Spindle("{self.name}")'

    @property
    def material(self) -> str:
        """Its effective material: its mass over its modelled body (`aicad.process.MATERIALS`)."""
        return "spindle_" + self.name.lower()

    def extra(self) -> dict:
        return {"collet": self.collet, "nose": f"{self.nose}" if self.nose is not None else "a parameter: nose="}


def _head(name, family, clamp, body, nose_d, kg, p_in, p_out, lo, hi, collet_name, src, *, nose=None, band=None,
          runout=None, clamp_src=None, body_src=None, nose_d_src=None, mass_src=None, out_src=None):
    """A head's spec, each value on `src` unless its own source is given (a trim router's clamp, body, nose and
    power at the cutter are others': typical)."""
    def s(x, own=None):
        return sourced(x, own or src)

    return ToolSpec(name, family, s(clamp * mm, clamp_src), s(body * mm, body_src), s(nose_d * mm, nose_d_src),
                    s(kg * 1000 * g, mass_src), s(p_in * W), s(p_out * W, out_src), s(lo * rpm), s(hi * rpm),
                    collet_name, None if nose is None else s(nose * mm), None if band is None else s(band * mm),
                    None if runout is None else s(runout * mm))


DC52_500W = _head("DC52_500W", "spindle", 52, 155, 16, 1.4, 500, 190, 3000, 12000, "ERM11", DC52, runout=0.05)
VFD65_1500W = _head("VFD65_1500W", "spindle", 65, 195, 19, 3.0, 1500, 1500, 8000, 24000, "ER11", VFD65)
VFD80_2200W = _head("VFD80_2200W", "spindle", 80, 213, 35, 5.4, 2200, 2200, 7500, 24000, "ER20", VFD80, runout=0.01)
MAKITA_RT0701C = _head("MAKITA_RT0701C", "router", 65, 150, 25, 1.8, 710, 450, 10000, 30000, "ROUTER_1_4", MAKITA,
                       clamp_src=MAKITA_CLAMP, body_src=BODY_ASSUMED, nose_d_src=NOSE_ASSUMED, out_src=ROUTER_POWER)
DEWALT_DWP611 = _head("DEWALT_DWP611", "router", 69, 150, 25, 2.09, 840, 450, 16000, 27000, "ROUTER_1_4", DEWALT,
                      clamp_src=DEWALT_TYPICAL, body_src=BODY_ASSUMED, nose_d_src=NOSE_ASSUMED, mass_src=DEWALT_TYPICAL,
                      out_src=ROUTER_POWER)
KRESS_800 = _head("KRESS_800", "router", 43, 228.3 + 24, 20, 1.4, 800, 420, 10000, 29000, "ROUTER_8MM", KRESS,
                  nose=27.7, band=24, nose_d_src=NOSE_ASSUMED)
SPINDLES = {h.name: h for h in (DC52_500W, VFD65_1500W, VFD80_2200W, MAKITA_RT0701C, DEWALT_DWP611,
                                KRESS_800)}


def spindle(name: str = "DC52_500W") -> ToolSpec:
    key = name.strip().upper() if isinstance(name, str) else None
    if key not in SPINDLES:
        _refuse("Spindle", name, ", ".join(SPINDLES), "Spindle(spec=ToolSpec(...)) from your spindle's drawing")
    return SPINDLES[key]


ITEMS = [*SPINDLES.values(), *COLLETS.values(), *END_MILLS.values()]

__all__ = ["COLLETS", "ColletSpec", "END_MILLS", "EndMillSpec", "SPINDLES", "ToolSpec", *COLLETS, *END_MILLS,
           *SPINDLES, "collet", "end_mill", "spindle", "stickout"]
__all__ = [n for n in dict.fromkeys(__all__) if n.isidentifier() and n in globals()]
