"""Cables and what they end in (W1 spec §1): chain-rated cables (igus chainflex CF9, CF10, CF130.UL, CF5; LAPP's FD
range), the stepper motors' stock leads, and the terminals at a cable's ends (crimp housings, a circular plug,
ferrules), each value with its source. A `CableSpec` of your own takes your cable's datasheet; a cable with none is
`CableSpec(..., flex_rated=False)` at 10·d (aicad's choice: Kabelschlepp's figure for standard continuous-flex cable).

The numbers come from docs/superpowers/research/reports/Cable runs through drag chains.md and its notes
(cable_data.md, chain_fill_rules.md, harness_length_methods.md), retrieved 2026-10-13.

Pure Python: never imports OCP or `aicad.kernel`."""
import math
import re
from dataclasses import dataclass, field
from typing import ClassVar

from aicad.cards._core import Source, Sourced, sourced
from aicad.core.units import Quantity, mm, mm2, value_text
from aicad.errors import caller_source
from aicad.parts.data import PartError, _BoughtIn, _refuse
from aicad.parts.drive_data import Factor

# --- sources --------------------------------------------------------------------------------------------------------

_IGUS_2012 = "https://static.chipdip.ru/lib/505/DOC027505847.pdf"
IGUS_2012 = Source("igus chainflex catalogue 2012-06 (mirror)", "CF9 and CF10 delivery programmes: maximum outer "
                   "diameter, weight; e-chain bend radius 5 x d", "maker", url=_IGUS_2012,
                   note="igus calls its diameters maxima (not its weights); values drift up to 0.5mm between "
                        "editions: the larger is kept")
IGUS_FIXED = Source("igus chainflex catalogue 2012-06 (mirror)", "fixed-installation bend radius: CF9, CF10 3 x d; "
                    "CF5 4 x d; CF130.UL 5 x d", "maker", url=_IGUS_2012,
                    note="W1 takes 5 x d, the conservative end of igus' 3 to 5 x d, for every igus row")
IGUS_CF130 = Source("igus CF130.UL datasheet (2014, mirror) and catalogue 2012", "4G0,5: 6.5mm, 60g/m (2012); e-chain "
                    "7.5 x d at 5 million double strokes, 8.5 x d at 7.5 million, 9.5 x d at 10 million (+15/+60 °C, "
                    "travel under 10m)", "maker",
                    url="https://static.chipdip.ru/lib/158/DOC011158721.pdf",
                    note="the 2014 datasheet's 6.0mm and 48g/m were not verified: the 2012 values, the larger, are kept")
IGUS_CF5 = Source("igus CF5 datasheet (2015, mirror)", "4G0,75: 7.0mm, 68g/m; e-chain 6.8 x d at 5 million double "
                  "strokes, 7.8 x d at 7.5 million, 8.8 x d at 10 million (+15/+60 °C, travel under 10m)", "maker",
                  url="https://static.chipdip.ru/lib/237/DOC028237898.pdf")
IGUS_LIFE = Source("igus chainflex guarantee", "36 months or 10 million double strokes, whichever comes first; the "
                   "base factor 5 million double strokes at room temperature under 10m of travel", "maker",
                   url="https://www.igus.co.uk/info/chainflex-guarantee")
_ELEC = "Electrical values (conductor resistance & max. current rating), at 30°C"
IGUS_CF5_AMPS = Source("igus CF5 datasheet (2015, mirror)", f"{_ELEC}: 0.5mm² 10A, 0.75mm² 12A, 1.0mm² 15A, "
                       "1.5mm² 18A", "maker", url="https://static.chipdip.ru/lib/237/DOC028237898.pdf",
                       note="the research (2026-10-23). igus: the rating 'depends on factors such as the individual "
                            "environmental conditions and the type of installation'")
IGUS_CF130_AMPS = Source("igus CF130.UL datasheet (2014, mirror)", f"{_ELEC}: 0.5mm² 10A, 0.75mm² 14A, 1.0mm² "
                         "17A, 1.5mm² 21A", "maker", url="https://static.chipdip.ru/lib/158/DOC011158721.pdf",
                         note="the research (2026-10-23)")
IGUS_CF9_AMPS = Source("igus CF9 datasheet (chipdip mirror, DOC028531688)", f"{_ELEC}: 0.14mm² 2.5A, 0.25mm² 5A, "
                       "0.34mm² 7A, 0.5mm² 10A, 0.75mm² 14A, 1.0mm² 17A, 1.5mm² 21A, 2.5mm² 30A", "maker",
                       url="https://static.chipdip.ru/lib/531/DOC028531688.pdf",
                       note="fetched by W3 Task 2 (2026-10-23); the same table as CF10's and CF130.UL's. The "
                            "datasheet is dated 16 Jul 2014 (the W3 Task 2 review's fetch)")
IGUS_CF10_AMPS = Source("igus CF10 datasheet (2014-11-12, chipdip mirror, DOC028531709)", f"{_ELEC}: 0.14mm² 2.5A, "
                        "0.25mm² 5A, 0.34mm² 7A, 0.5mm² 10A, 0.75mm² 14A, 1.0mm² 17A, 1.5mm² 21A, 2.5mm² 30A",
                        "maker", url="https://static.chipdip.ru/lib/531/DOC028531709.pdf",
                        note="fetched by W3 Task 2 (2026-10-23)")
# W5 Task 4: the CF9 and CF10 rows keep numbered cores (no `colors`): their core colours were not reached
IGUS_CORE_COLOURS = Source("igus chainflex CF9 and CF10 product pages (igus.eu/product/CF9, /CF10)", "core "
                           "identification: not shown", "maker", url="https://www.igus.eu/product/CF9",
                           note="tried 2026-10-28 (W5): the pages' text gives the core-count selector only, their "
                                "technical data and downloads collapsed; the chipdip datasheet mirrors and igus' "
                                "hosts were refused by the cloud box's proxy. So the igus rows' cores stay numbered "
                                "1 to n (assumed): a CF9/CF10 cable's cores are matched in core order")

LAPP_FD796 = Source("LAPP e-shop, ÖLFLEX SERVO FD 796 CP 4G1.5 (0027950)", "9.1mm; continuous flexing 7.5 x d, fixed "
                    "4 x d; up to 10 million bending cycles", "maker",
                    url="https://e.lapp.com/apac/p/servo-and-motor-cables/oelflex-servo-fd-796-cp-4g1-5-0027950",
                    note="unchecked: not in the research's fact-check round; no weight published")
LAPP_UNITRONIC = Source("stex24, LAPP UNITRONIC FD CP (TP) plus A 2x2x0.25 (0034806)", "6.6mm; flexing 7.5 x d, fixed "
                        "4 x d; up to 5 million cycles", "public",
                        url="https://stex24.com/11139508-lapp-unitronic-fd-cptpplus-a-2x2x0.25-mmqm-awg24-ad-6.6-mm-"
                            "105633",
                        note="unchecked: a reseller's page, not in the fact-check round; no weight published")
KABELSCHLEPP_10D = Source("Tsubaki Kabelschlepp technical handbook", "p. 2.08: standard continuous-flex cable, 10 x d "
                          "where the maker gives none", "typical",
                          url="https://tsubaki.ca/wp-content/uploads/technical-handbook-and-design-guide-tsubaki-"
                              "canada.pdf",
                          note="aicad's choice for a cable with no datasheet (Kabelschlepp gives no figure for "
                               "non-flex cable and says to avoid it)")
STEPPERONLINE_LEAD = Source("StepperOnline 17HS19-2004S1 drawing (A0842 rev 0, 2025, via Maritex)", "lead 1000 ± "
                            "15mm, a Harwin 2.54mm 4-pin housing; pins 1 A+ black, 2 A- green, 3 B+ red, 4 B- blue",
                            "maker", url="https://static.maritex.eu/file/display/5sXxpHH1SP-JwnhJEZ0lhfX-xdYKZRi3/"
                                         "17HS19-2004S1_Full_Datasheet.pdf")
OZ_LEAD = Source("Oz Robotics, NEMA 23 23HS22-2804S (a reseller copy of StepperOnline's specs)", "lead wire length "
                 "300mm", "public", url="https://ozrobotics.com/shop/nema-23-bipolar-1-8deg-1-26nm-and-2-8a-with-4-wires/",
                 note="its tolerance is unpublished: none is taken off it. W3 (2026-10-23): the page is gone from the "
                      "live site; the figure is archived (the research read it earlier). Superseded 2026-10-27 by "
                      "the maker's drawing, STEPPERONLINE_23HS22_LEAD: 500mm")
STEPPERONLINE_23HS22_LEAD = Source("StepperOnline 23HS22-2804S drawing (oyostepper.com's copy, its sister store's)",
                                   "four UL 1007 AWG22 leads, 500 ± 10mm; pins A+ black, A- green, B+ red, B- blue",
                                   "maker",
                                   url="https://www.oyostepper.com/images/upload/File/23HS22-2804S.pdf",
                                   note="read 2026-10-27 (fetched on theaiserver: omc-stepperonline.com refused it). "
                                        "Was 300mm, OZ_LEAD's reseller figure. The colours: the STEPPERONLINE "
                                        "23HS22-2804S Instruction Manual, §4.1 Connection Diagram ('Black: A+', "
                                        "'Green: A-', 'Red: B+', 'Blue: B-'; manuals.plus's copy, "
                                        "https://manuals.plus/asin/B00PNEPF5I, read 2026-10-29: omc-stepperonline.com "
                                        "refused the cloud box), oyostepper's 23HE22-2804S page's Connection table "
                                        "agreeing (BLK A+, GRN A-, RED B+, BLU B-); StepperOnline's 4-wire NEMA 23s "
                                        "share the colours, so the 23HS30-2804S's lead takes them too")
LEAD_AWG = Source("a stepper motor's stock lead's rating (its gauge, then VDE 0298-4 group 2)", "23HS22-2804S: "
                  "AWG 22 (0.327mm²), group 2 at 0.25mm² 4.5A; 17HS19-2004S1: assumed AWG 24 (0.205mm²), "
                  "group 2 at 0.14mm² 2A, both at 30°C", "typical",
                  url="https://www.zeuthen.desy.de/~sulanke/Projects/CTA/Dig_trigger/NectarCam/connectors/"
                      "max_current_vs_mm2.pdf",
                  note="the 23HS22's AWG 22 read 2026-10-27 on its drawing (drive_data.STEPPERONLINE_23HS22, 'UL "
                       "1007 AWG22'); the 17HS19's assumed: neither its drawing (via Maritex, W3 Task 2, and "
                       "oyostepper's copy, 2026-10-27) states the lead's AWG; 24 is the usual gauge for a 2A stock "
                       "lead. That lead's `mm2` stays unpublished (None) until a drawing gives it")
LEAD_OD = Source("a stepper motor's stock lead's outside", "4mm: four UL1007 cores side by side", "typical",
                 note="assumed: no maker publishes a stock lead's bundle; it draws the lead and sets its 10 x d turn, "
                      "nothing else")
DIGIKEY_XH = Source("Digi-Key, JST XH series", "2.5mm pitch, 3A AC/DC, 250V, 22 to 30 AWG", "public",
                    url="https://www.digikey.ch/en/product-highlight/j/jst/xh-series-connectors")
JST_PH_SOURCE = Source("JST ePH datasheet", "2.0mm pitch, 2A (AWG 24), 100V; contact SPH-002T-P0.5S takes AWG 30 to "
                       "24", "maker", url="https://www.jst.co.uk/downloads/series/ePH-H_(19-04-02).pdf",
                       note="W1: as summarised in the research's search, not opened; opened by W3 Task 2 (2026-10-23): 2A is stated for AWG 24 only; the AWG 30 to 24 range is "
                            "the SPH-002T-P0.5S contact's")
JST_VH_SOURCE = Source("JST eVH datasheet (via Mouser)", "3.96mm pitch; 10A AC/DC with AWG 16 on the standard header, "
                       "7A with AWG 18 on the shrouded header; 250V; AWG 22 to 16 (SVH-21T-P1.1 AWG 22 to 18, "
                       "SVH-41T-P1.1 AWG 20 to 16), insulation 1.7 to 3.0mm", "maker",
                       url="https://www.mouser.lt/datasheet/3/1070/1/eVH.pdf",
                       note="read by W3 Task 2 (2026-10-23). No circuit-count derating: 'Do not branch in parallel "
                            "current which exceeds the rated current.' The housing is taken at the shrouded 7A with "
                            "AWG 18, the lower")
MOLEX_MICROFIT_CONTACT = Source("Molex Micro-Fit 3.0 43030 crimp contact (via element14)", "AWG 24 to 20, 8.5A maximum "
                                "per contact", "public",
                                url="https://sg.element14.com/molex/43030-0003/contact-socket-24-20awg-crimp/dp/2063722",
                                note="read by W3 Task 2 (2026-10-23): a distributor's page, Molex's own sheet not "
                                     "reached; the housing's 5A (RS_MICROFIT) stays the rating")
MOLEX_MINIFIT = Source("Molex Mini-Fit Jr. 39-01-2180 (2015, Farnell copy)", "4.20mm pitch; 13A max per circuit when "
                       "mated to a receptacle loaded with 45750 terminals crimped to 16 AWG wire; derating in "
                       "PS-45750-001", "maker", url="https://www.farnell.com/datasheets/1881413.pdf",
                       note="read by W3 Task 2 (2026-10-23); PS-45750-001 (the derating by circuit count) was not "
                            "reached: no derating is taken. The wire range, AWG 24 to 16, is Misumi's 5556 listing "
                            "(5556T 18 to 24, 5556T3 16), the research's")
RS_MICROFIT = Source("RS, Molex Micro-Fit 3.0 headers (1671680)", "3.0mm pitch, up to 5A, 250V", "public",
                     url="https://uk.rs-online.com/web/p/pcb-headers/1671680?gb=s",
                     note="the 43031 crimp terminal is rated 8.5A (RS 6701863): the lower, the housing's, is taken")
GX16_TYPICAL = Source("GX16 aviation connectors (sellers' listings)", "4-pin 5A/125V; GX16-2 7A; some 4A", "typical",
                      url="https://www.olimex.com/Products/Components/Connectors/CONNECTOR-GX16-4/",
                      note="no maker standard: sellers give 4 to 7A; 5A taken. W3: Olimex's page now says "
                           "'20A /220V' (the research, 2026-10-23); the 5A stays, the lower of the sellers' spread")
PHOENIX_AI = Source("Phoenix Contact AI insulated ferrules (1200104 and the 1.5mm² size)", "0.5mm²: 11mm strip; "
                    "1.5mm²: 15mm strip", "maker", url="https://www.phoenixcontact.com/us/products/1200104/pdf",
                    note="W1 took it from the research's search snippets (with an RS listing), not opened; now opened by W3 (the "
                         "research, 2026-10-23): it gives no current at all, a fit window only (0.5mm² "
                         "or AWG 20 at most; strip 11, sleeve 14, contact 8mm); 0.5mm²'s 11mm is its maximum strip, "
                         "the long side. AI 0,75-8 (3200519: 0.75mm², strip 11mm, sleeve 14, contact 8) and AI 1-8 "
                         "(3200030: strip up to 11mm, sleeve 8mm; its section is not stated on the copy read) were "
                         "read by W3 Task 2, 2026-10-23: "
                         "https://www.phoenixcontact.com/us/products/3200519/pdf and "
                         "https://media.onlinecomponents.com/productfiles/mf-ph/3200030.pdf")
PHOENIX_AI_075 = Source("Phoenix Contact AI 0,75-8 GY (3200519)", "0.75mm² (AWG 18) flexible at most; strip 11mm, "
                        "sleeve 14, contact 8; no current stated", "maker",
                        url="https://www.phoenixcontact.com/us/products/3200519/pdf",
                        note="fetched by W3 Task 2, 2026-10-23")
PHOENIX_AI_10 = Source("Phoenix Contact AI 1-8 RD (3200030)", "1.0mm² ferrule; strip up to 11mm; no current stated",
                       "maker", url="https://media.onlinecomponents.com/productfiles/mf-ph/3200030.pdf",
                       note="fetched by W3 Task 2, 2026-10-23: the copy read states the strip (up to 11mm) and no "
                            "current; its section is the size's name (AI 1), not a line the copy gave, and its 8mm "
                            "'sleeve' is the contact length read the other way; 11mm is taken, the long side")
STRIP_TYPICAL = Source("a crimp housing's cable allowance", "10mm per end (SolidWorks' 'Additional Internal Wire' in "
                       "Solid Solutions' worked example)", "typical",
                       url="https://www.solidsolutions.co.uk/how-to-calculate-wire-lengths-in-solidworks-electrical-"
                           "routing/",
                       note="no maker publishes a crimp housing's strip length (JST, Molex, Dupont): the research's "
                            "default")
PLAIN_TYPICAL = Source("an end's cable allowance (no terminal, or a panel connector such as USB_C)", "10mm per end "
                       "(SolidWorks' 'Additional Internal Wire' per connection point in Solid Solutions' worked "
                       "example)", "typical",
                       url="https://www.solidsolutions.co.uk/how-to-calculate-wire-lengths-in-solidworks-electrical-"
                           "routing/",
                       note="W1 spec §1: a port with no terminal, or a Connector, takes a crimp housing's 10mm and no "
                            "rating; no maker publishes one")


_OWN_VALUES = (  # a CableSpec's measured fields: (field, its dimension, its bound, a refusal's words naming a fix)
    ("od", "length", lambda v: 0 < v < 1000, "its outer diameter, a length over 0 (od=6*mm)"),
    ("mm2", "area", lambda v: v > 0, "each core's section, an area over 0 (mm2=0.5*mm2)"),
    ("g_per_m", "linear density", lambda v: v > 0, "its weight per metre, over 0 (g_per_m=40*g/m)"),
    ("stock", "length", lambda v: v > 0, "the length it comes in, a length over 0 (stock=500*mm)"),
    ("tolerance", "length", lambda v: v >= 0,
     "its stock length's ± tolerance, 0mm or more and under its stock (tolerance=15*mm)"),
)


@dataclass(frozen=True, repr=False)
class CableSpec(_BoughtIn):
    """A cable: `od` its outer diameter (the maker's maximum), `cores`, `k_moving` and `k_fixed` its least bend
    radius in a moving chain and laid still, as multiples of `od` (`Factor`s; a plain number of your own's is
    labelled given), `mm2` each core's section (None: unpublished), `g_per_m` its weight (None: unpublished, no mass),
    `flex_rated` (rated for a moving chain), `shielded`; a stock lead's `stock` length and `tolerance` (None:
    unpublished), its `colors` and `pins` where sourced; `life` ((k, double strokes), ...) the maker's guaranteed life
    at each bend factor, lowest first, and its `life_source`; `source` your own's text. A cable with no datasheet is
    `flex_rated=False` with no k: 10·d both (Kabelschlepp's standard continuous-flex figure, aicad's choice). Your
    own's plain od, mm2, g_per_m, stock and tolerance are labelled given (Decision 38: a typical Source titled with
    `source=`), as its plain k are, and a life given with no `life_source` takes that Source: every rule reads a
    value's source. Each is checked at your line (`bad-part`, naming the field)."""

    kind: ClassVar[str] = "cable"
    aliases: ClassVar[tuple[str, ...]] = ("cable", "wire", "lead", "chainflex")

    name: str
    od: Quantity
    cores: int
    k_moving: Factor | float | None = None
    k_fixed: Factor | float | None = None
    mm2: Quantity | None = None
    g_per_m: Quantity | None = None
    flex_rated: bool = True
    shielded: bool = False
    stock: Quantity | None = None
    tolerance: Quantity | None = None
    colors: tuple = ()
    pins: tuple = ()
    life: tuple = ()
    life_source: Source | None = None
    source: str = field(default="", compare=False)
    amps: float | None = None  # W3: each conductor's rated amps at `amps_base` °C (the maker's table), None: unpublished
    amps_base: int = 30
    amps_source: Source | None = None
    earth: bool | None = None  # W3: one core is a protective earth (carries no load); None: read from a name like 4G1.5

    def __post_init__(self):
        source = caller_source()
        if not isinstance(self.name, str) or not self.name.strip():
            raise PartError(f"a CableSpec's name is its catalogue name, text (name=\"MY_CABLE\"), got "
                            f"{value_text(self.name)}", source=source)
        if not isinstance(self.source, str):
            raise PartError(f"CableSpec {self.name}: source is your text naming where its values come from "
                            f"(source=\"its datasheet\"), got {value_text(self.source)}", source=source)
        # Decision 38: your own plain values are labelled given (a typical source titled with your text), as the bend
        # factors below are: every rule reads a value's source. Each is checked first, at your line.
        given = Source(self.source or "your own cable (no source given)", "given with CableSpec(...)", "typical",
                       note="given with CableSpec(...)")
        for what, dim, ok, words in _OWN_VALUES:
            value = getattr(self, what)
            if value is None and what != "od":
                continue
            if not (isinstance(value, Quantity) and value.dim == dim and math.isfinite(value.value)
                    and ok(value.value)):
                raise PartError(f"CableSpec {self.name}: {what} is {words}, got {value_text(value)}", source=source)
            if not isinstance(value, Sourced):
                object.__setattr__(self, what, sourced(value, given))
        if self.tolerance is not None:
            if self.stock is None:
                raise PartError(f"CableSpec {self.name}: tolerance is its stock length's ± tolerance: give stock= "
                                f"with it (stock=500*mm, tolerance=15*mm)", source=source)
            if not self.tolerance.value < self.stock.value:
                raise PartError(f"CableSpec {self.name}: tolerance is its stock length's ± tolerance, 0mm or more and "
                                f"under its stock (tolerance=15*mm), got {value_text(self.tolerance)}", source=source)
        for what, example in (("colors", '("BK", "GN", "RD", "BU")'), ("pins", '("A+", "A-", "B+", "B-")')):
            value = getattr(self, what)
            if not (isinstance(value, (tuple, list)) and all(isinstance(v, str) for v in value)):
                words = "each core's colour" if what == "colors" else "each core's pin name"
                raise PartError(f"CableSpec {self.name}: {what} is {words}, a tuple of text ({what}={example}), got "
                                f"{value_text(value)}", source=source)
            object.__setattr__(self, what, tuple(value))
        self._life(given, source)
        self._amps(given, source)
        if self.earth is not None and not isinstance(self.earth, bool):
            raise PartError(f"CableSpec {self.name}: earth is True when one of its cores is a protective earth (it "
                            f"carries no load: earth=True for a 4G1.5), False when none is, or None: read from a name "
                            f"like 4G1.5; got {value_text(self.earth)}", source=source)
        if isinstance(self.cores, bool) or not isinstance(self.cores, int) or self.cores < 1:
            raise PartError(f"CableSpec {self.name}: cores is how many conductors it has, a whole number (cores=4), "
                            f"got {value_text(self.cores)}", source=source)
        # fix batch 4 (final review m11): "no" is truthy (the harness wrote shield: true), and a harness writes the
        # pins and colours against the core count
        for what, words, example in (("flex_rated", "whether it is rated for a moving chain", "flex_rated=False"),
                                     ("shielded", "whether it has a screen", "shielded=True")):
            if not isinstance(getattr(self, what), bool):
                raise PartError(f"CableSpec {self.name}: {what} is {words}, True or False ({example}), got "
                                f"{value_text(getattr(self, what))}", source=source)
        for what, words in (("pins", "each core's pin name"), ("colors", "each core's colour")):
            if getattr(self, what) and len(getattr(self, what)) != self.cores:
                raise PartError(f"CableSpec {self.name}: {what} is {words}, one for each of its {self.cores} cores, "
                                f"got {len(getattr(self, what))}", source=source)
        for what in ("k_moving", "k_fixed"):
            k = getattr(self, what)
            if k is None and not self.flex_rated:
                object.__setattr__(self, what, Factor(10.0, KABELSCHLEPP_10D))
                continue
            if k is None:
                raise PartError(f"CableSpec {self.name}: give {what}= from its datasheet (its least bend radius as a "
                                f"multiple of its od: CF9 5, LAPP FD 7.5), or flex_rated=False for a cable with none "
                                f"(10 x d, aicad's choice)", source=source)
            value = k.value if isinstance(k, Factor) else k
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not (math.isfinite(value) and value > 0):
                raise PartError(f"CableSpec {self.name}: {what} is a multiple of its od, a number over 0 ({what}=7.5), "
                                f"got {value_text(value)}", source=source)
            if not isinstance(k, Factor):  # your own: labelled given, its source your text
                object.__setattr__(self, what, Factor(float(value), Source(
                    self.source or "your own cable (no source given)", f"{what} {value:g} x d", "typical",
                    note="given with CableSpec(...)")))

    def _life(self, given: Source, source) -> None:
        """`life` checked ((k over 0, double strokes over 0), ...), ordered lowest k first; its `life_source` your
        source= text's when you give a life with none."""
        steps = self.life
        ok = isinstance(steps, (tuple, list)) and all(
            isinstance(s, (tuple, list)) and len(s) == 2 and all(
                isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v > 0 for v in s)
            for s in steps)
        if not ok:
            raise PartError(f"CableSpec {self.name}: life is ((k, double strokes), ...), the maker's guaranteed life "
                            f"at each bend factor (life=((7.5, 5_000_000),)), got {value_text(steps)}",
                            source=source)
        object.__setattr__(self, "life", tuple(sorted((float(k), n) for k, n in steps)))
        if self.life_source is not None and not isinstance(self.life_source, Source):
            raise PartError(f"CableSpec {self.name}: life_source is its life's Source (aicad.cards.Source), or None: "
                            f"your source= text, got {value_text(self.life_source)}", source=source)
        if self.life and self.life_source is None:
            object.__setattr__(self, "life_source", given)

    def _amps(self, given: Source, source) -> None:
        """`amps` checked (a number over 0, or None: the rating then comes from VDE 0298-4 group 2 at `mm2`),
        `amps_base` its table's °C (a whole number), `amps_source` its Source (your source= text's when you give
        amps with none)."""
        a = self.amps
        if a is not None:
            if isinstance(a, bool) or not isinstance(a, (int, float)) or not (math.isfinite(a) and a > 0):
                raise PartError(f"CableSpec {self.name}: amps is each conductor's rated current at amps_base °C, a "
                                f"number over 0 (amps=12.0), or None: VDE 0298-4 group 2 at its section; got "
                                f"{value_text(a)}", source=source)
            object.__setattr__(self, "amps", float(a))
        if isinstance(self.amps_base, bool) or not isinstance(self.amps_base, int) or not 30 <= self.amps_base <= 60:
            raise PartError(f"CableSpec {self.name}: amps_base is the °C its amps are tabled at, a whole number from 30 "
                            f"to 60 (amps_base=30): Kollmorgen's factors start at 30°C, so give the 30°C figure; got "
                            f"{value_text(self.amps_base)}", source=source)
        if self.amps is None and self.amps_source is not None:
            raise PartError(f"CableSpec {self.name}: amps_source= names where amps comes from, so give amps= too "
                            f"(amps=12.0), or drop amps_source=", source=source)
        if self.amps_source is not None and not isinstance(self.amps_source, Source):
            raise PartError(f"CableSpec {self.name}: amps_source is its amps' Source (aicad.cards.Source), or None: "
                            f"your source= text, got {value_text(self.amps_source)}", source=source)
        if self.amps is not None and self.amps_source is None:
            object.__setattr__(self, "amps_source", given)

    def loaded_cores(self) -> int:
        """How many cores can carry current: its `cores`, less one for a protective earth (`earth=True`; with
        `earth=None` a name that starts a word with `<n>G<n>`, igus' `4G`, case-insensitive: `CF5_4G075` carries 3
        loaded at most, Decision 7), never under one."""
        earth = self.earth if self.earth is not None else bool(re.search(r"(?<![a-z0-9])\d+g\d", self.name, re.I))
        return max(1, self.cores - 1) if earth else self.cores

    @property
    def part(self) -> str:
        return f'Cable("{self.name}", ends=(..., ...), via=[...])'

    def radius(self, moving: bool) -> float:
        """Its least bend radius (mm): k_moving·od on a span that flexes (in a chain, across motions), else
        k_fixed·od."""
        return (self.k_moving if moving else self.k_fixed).value * self.od.value

    def extra(self) -> dict:
        out = {"cores": self.cores, "k_moving": f"{self.k_moving.value:g} x d ({self.k_moving.source.title})",
               "k_fixed": f"{self.k_fixed.value:g} x d ({self.k_fixed.source.title})",
               "needs": f"R{self.radius(True):g} in a chain", "flex_rated": self.flex_rated,
               "shielded": self.shielded}
        if self.g_per_m is None:
            out["weight"] = "unpublished: no mass"
        if self.mm2 is None:
            out["section"] = "unpublished"
        if self.amps is not None:
            out["amps"] = f"{self.amps:g}A at {self.amps_base}°C ({self.amps_source.title})"
        else:
            out["amps"] = "VDE 0298-4 group 2 at its section" if self.mm2 is not None else "unpublished"
        if self.colors:
            out["colors"] = ", ".join(self.colors)
        if self.pins:
            out["pins"] = ", ".join(self.pins)
        return out


TERMINAL_FORMS = ("housing", "ferrule", "ring", "plug")  # fab gaps 2026-11-07: "plug", soldered, no crimp contact


GAUGE_ROUNDING = 0.02  # a maker's printed mm² for an AWG is its section to two figures: 2% covers the rounding


@dataclass(frozen=True)
class CrimpContact:
    """A crimp housing's contact (hardware-fits-buying spec §6): its maker's `part` number, the core sections it takes
    `wire` (low, high) in mm², `awg` the same as the maker prints it ("28 to 22"), and its `source`."""

    part: str
    wire: tuple
    source: Source
    awg: str = ""

    def __post_init__(self):
        w = self.wire
        if not (isinstance(self.part, str) and self.part.strip()):
            raise PartError(f"a CrimpContact's part is its maker's part number, text (\"SXH-001T-P0.6\"), got "
                            f"{value_text(self.part)}", source=caller_source())
        if not (isinstance(w, (tuple, list)) and len(w) == 2 and all(
                isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in w)
                and 0 < w[0] <= w[1]):
            raise PartError(f"CrimpContact {self.part}: wire is the core sections it takes, (low, high) in mm² with "
                            f"0 < low <= high (wire=(0.08, 0.33)), got {value_text(w)}", source=caller_source())
        object.__setattr__(self, "wire", (float(w[0]), float(w[1])))
        if not isinstance(self.source, Source):
            raise PartError(f"CrimpContact {self.part}: source is the Source (aicad.cards.Source) of its part number "
                            f"and wire range: no part number without a source", source=caller_source())

    def takes(self, mm2: float) -> bool:
        """Whether a core of `mm2` is in its range, within `GAUGE_ROUNDING`: makers print an AWG's section rounded
        (JST's AWG 22 is 0.33mm², the gauge's own 0.326)."""
        return self.wire[0] * (1 - GAUGE_ROUNDING) <= mm2 <= self.wire[1] * (1 + GAUGE_ROUNDING)

    @property
    def range_text(self) -> str:
        sections = f"{self.wire[0]:.3g} to {self.wire[1]:.3g}mm²"
        return f"AWG {self.awg}, {sections}" if self.awg else sections


@dataclass(frozen=True, repr=False)
class Terminal(_BoughtIn):
    """What a cable ends in (W1): a crimp housing, a circular plug, a ferrule. `allowance` the cable length it takes
    (strip and embedded, a `Sourced` length, 0mm or more), `rating` amps per contact (a plain number, None:
    unpublished) and `rating_source` its `Source`, `pins` (None: any count), `per_core` (True: one goes on each
    conductor, as a ferrule does; False: one per cable end, as a housing), `form` its kind ("housing", "ferrule" or "ring":
    a ring or fork lug; left out it is a ferrule if `per_core`, else a housing), `source` your own's text. Your own's plain
    allowance is labelled given (a typical Source titled with `source=`), as a `CableSpec`'s values are, and its
    rating's source is that one unless you give `rating_source`. A port names it as its hardware
    (`hardware=JST_XH`)."""

    kind: ClassVar[str] = "terminal"
    aliases: ClassVar[tuple[str, ...]] = ("terminal", "crimp", "housing", "ferrule", "connector")

    name: str
    allowance: Quantity
    rating: float | None = None
    rating_source: Source | None = None
    pins: int | None = None
    per_core: bool = False  # W1 fixes: a ferrule's count is the cores', a housing's one per end
    what: str = ""
    source: str = field(default="", compare=False)
    contact: str | None = None  # F1: the crimp contact's catalogue part number; None: unpublished (a GAPS line)
    contact_source: Source | None = None  # where `contact` comes from (its `Source`)
    wire: tuple | None = None  # W3: the core sections it holds, (low, high) mm²; None: not published, fit not checked
    wire_source: Source | None = None  # where `wire` comes from (its `Source`)
    # W3: "housing" (a crimp housing), "ferrule" or "ring" (a ring or fork lug); fab gaps 2026-11-07: "plug", soldered
    form: str | None = None
    contacts: tuple = ()  # spec §6: the `CrimpContact`s its maker lists, by wire range (the cut list picks by core)

    def __post_init__(self):
        """Your own's values checked at your line, each refusal naming the field; a plain allowance labelled given (a
        typical Source titled with your source= text), as a CableSpec's are, and a rating with no rating_source given
        that Source (never short: an allowance is 0mm or more)."""
        source = caller_source()
        if not isinstance(self.name, str) or not self.name.strip():
            raise PartError(f"a Terminal's name is its catalogue name, text (name=\"MY_PLUG\"), got "
                            f"{value_text(self.name)}", source=source)
        for what, example in (("source", "your text naming where its values come from (source=\"its datasheet\")"),
                              ("what", "a few words on what it is, text (what=\"a 4-pin crimp housing\")")):
            if not isinstance(getattr(self, what), str):
                raise PartError(f"Terminal {self.name}: {what} is {example}, got {value_text(getattr(self, what))}",
                                source=source)
        given = Source(self.source or "your own terminal (no source given)", "given with Terminal(...)", "typical",
                       note="given with Terminal(...)")
        a = self.allowance
        if not (isinstance(a, Quantity) and a.dim == "length" and math.isfinite(a.value) and a.value >= 0):
            raise PartError(f"Terminal {self.name}: allowance is the cable length it takes (strip and embedded), a "
                            f"length of 0mm or more (allowance=12*mm), got {value_text(a)}", source=source)
        if not isinstance(a, Sourced):
            object.__setattr__(self, "allowance", sourced(a, given))
        r = self.rating
        if r is not None:
            if isinstance(r, bool) or not isinstance(r, (int, float)) or not (math.isfinite(r) and r > 0):
                raise PartError(f"Terminal {self.name}: rating is amps per contact, a number over 0 (rating=4.0), or "
                                f"None: unpublished, not checked; got {value_text(r)}", source=source)
            object.__setattr__(self, "rating", float(r))
        if self.rating_source is not None and not isinstance(self.rating_source, Source):
            raise PartError(f"Terminal {self.name}: rating_source is its rating's Source (aicad.cards.Source), or "
                            f"None: your source= text, got {value_text(self.rating_source)}", source=source)
        if r is not None and self.rating_source is None:
            object.__setattr__(self, "rating_source", given)
        p = self.pins
        if p is not None and (isinstance(p, bool) or not isinstance(p, int) or p < 1):
            raise PartError(f"Terminal {self.name}: pins is how many contacts it takes, a whole number over 0 "
                            f"(pins=4), or None: any count; got {value_text(p)}", source=source)
        if self.contact is not None and not (isinstance(self.contact, str) and self.contact.strip()):
            raise PartError(f"Terminal {self.name}: contact is its crimp contact's catalogue part number, text "
                            f"(contact=\"SXH-001T-P0.6\" with contact_source=Source(...)), or None: unpublished, "
                            f"listed in GAPS; got {value_text(self.contact)}", source=source)
        if self.contact is not None and not isinstance(self.contact_source, Source):
            raise PartError(f"Terminal {self.name}: contact={value_text(self.contact)} needs contact_source=, the "
                            f"Source (aicad.cards.Source) of that part number: no part number without a source",
                            source=source)
        if self.contact is None and self.contact_source is not None:
            raise PartError(f"Terminal {self.name}: contact_source= names where the contact's part number comes "
                            f"from, so give contact= too (or drop contact_source=)", source=source)
        if not (isinstance(self.contacts, (tuple, list)) and all(isinstance(c, CrimpContact) for c in self.contacts)):
            raise PartError(f"Terminal {self.name}: contacts is a tuple of CrimpContact(part, wire=(low, high), "
                            f"source=Source(...)), its maker's crimp contacts by wire range; got "
                            f"{value_text(self.contacts)}", source=source)
        object.__setattr__(self, "contacts", tuple(self.contacts))
        w = self.wire
        if w is not None:
            ok = (isinstance(w, (tuple, list)) and len(w) == 2 and all(
                isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in w)
                and 0 < w[0] <= w[1])
            if not ok:
                raise PartError(f"Terminal {self.name}: wire is the core sections it holds, (low, high) in mm² with "
                                f"0 < low <= high (wire=(0.14, 1.5)), or None: not published, fit not checked; got "
                                f"{value_text(w)}", source=source)
            object.__setattr__(self, "wire", (float(w[0]), float(w[1])))
            if self.wire_source is None:
                object.__setattr__(self, "wire_source", given)
        if self.wire_source is not None and not isinstance(self.wire_source, Source):
            raise PartError(f"Terminal {self.name}: wire_source is its wire range's Source (aicad.cards.Source), or "
                            f"None: your source= text, got {value_text(self.wire_source)}", source=source)
        if self.form is None:  # a terminal that goes on each core is a ferrule, one per end a housing
            object.__setattr__(self, "form", "ferrule" if self.per_core is True else "housing")
        elif self.form not in TERMINAL_FORMS:
            raise PartError(f"Terminal {self.name}: form is what kind of end it is, one of "
                            f"{', '.join(TERMINAL_FORMS)} (form=\"ring\" for a ring or fork lug, form=\"plug\" a "
                            f"soldered plug), or left out: a ferrule if per_core, else a housing; got {value_text(self.form)}",
                            source=source)
        if not isinstance(self.per_core, bool):  # fix batch 2: any truthy value counted a ferrule per core
            raise PartError(f"Terminal {self.name}: per_core is True for a terminal that goes on each core (a "
                            f"ferrule), False for one per end (a housing); got {value_text(self.per_core)}",
                            source=source)
        # fix batch 4 (fix 1's re-review I1): a ferrule or a lug goes on each core, a housing once per end; the count
        # (cables_ok, the fab pack's to-buy rows) reads per_core, so the two never disagree
        if self.form in ("housing", "plug") and self.per_core:
            raise PartError(f"Terminal {self.name}: a housing goes once on each cable end, so per_core=True contradicts "
                            f"form=\"housing\": give form=\"ferrule\" or form=\"ring\" for one on each core, or drop "
                            f"per_core", source=source)
        if self.form in ("ferrule", "ring"):
            object.__setattr__(self, "per_core", True)

    @property
    def part(self) -> str:
        return f'self.port("end", Datum.frame(...), hardware={self.name})'

    def extra(self) -> dict:
        out = {"what": self.what} if self.what else {}
        if self.rating is None:
            out["rating"] = "unpublished: not checked"
        else:
            out["rating"] = f"{self.rating:g}A per contact ({self.rating_source.title}"
            out["rating"] += ", typical)" if self.rating_source.kind == "typical" else ")"
        if self.pins is not None:
            out["pins"] = self.pins
        if self.wire is not None:
            out["wire"] = f"{self.wire[0]:.3g} to {self.wire[1]:.3g}mm² ({self.wire_source.title})"
        out["form"] = self.form  # fix 1's re-review minor 3: what kind of end it is, which a socket's holds_ok() reads
        if self.per_core:
            out["per"] = "one on each conductor"
        if self.contact is not None:
            out["contact"] = f"{self.contact} ({self.contact_source.title})"
        elif self.contacts:
            out["contact"] = "; ".join(f"{c.part} ({c.range_text})" for c in self.contacts)
        return out

    def crimp_contacts(self) -> tuple:
        """The `CrimpContact`s it takes: its `contacts`, else its one `contact` over its own `wire` range (any section
        where that is unpublished), else none (unpublished: a GAPS line)."""
        if self.contacts:
            return self.contacts
        if self.contact is not None:
            return (CrimpContact(self.contact, self.wire or (1e-6, 1e6), self.contact_source),)
        return ()

    def contact_for(self, mm2: float | None) -> tuple:
        """`(chosen, choices)`: the contact for a core of `mm2` (the one taking it whose range is centred nearest it,
        by ratio), None where none takes it or `mm2` is None (unpublished); `choices` all its contacts."""
        choices = self.crimp_contacts()
        if mm2 is None:
            return (choices[0] if len(choices) == 1 else None), choices
        fit = [c for c in choices if c.takes(mm2)]
        if not fit:
            return None, choices
        return min(fit, key=lambda c: abs(math.log(mm2 / math.sqrt(c.wire[0] * c.wire[1])))), choices


# W4: mains cords and panel wire (docs/superpowers/research/reports/Mains side and safety.md, §7)
MULTICOMP_H05VVF = Source("Multicomp Pro 318-Y H05VV-F datasheet", "0.75mm² 6A, 1.0mm² 10A, 1.5mm² 16A (IEE 17th "
                          "ed. Table 4F3B); 300/500V", "maker", url="https://cdn3.components.ru/pdf/902384.pdf",
                          note="W4 research, 2026-10-26; ambient factors 0.91 at 35°C to 0.41 at 55°C are the "
                               "maker's, not applied here: aicad's VDE 0298-4 table rates a core at the ambient")
H05VVF_OD = Source("an H05VV-F cord's outside diameter", "3G0.75 about 6.2mm, 3G1.0 6.6mm, 3G1.5 7.6mm (the "
                   "common maximum)", "typical", note="assumed: no maker's od was read (W4 research §7 lists none)")
CORD_BEND = Source("a flexible PVC cord laid still", "4 x its od", "typical",
                   note="assumed: no maker's bend radius was read; HD 516's fixed-installation figure for flexible "
                        "cords as commonly quoted")
H07VK_OD = Source("an H07V-K single core's outside diameter", "1.0mm² about 2.9mm, 2.5mm² 3.9mm", "typical",
                  note="assumed: H07V-K was not read (W4 research §7)")
FASTON_48 = Source("an insulated 4.8 x 0.8mm receptacle", "takes 0.5 to 2.5mm² (blue, 1.5 to 2.5; red, 0.5 to "
                   "1.5)", "typical", note="assumed: the 4.8mm receptacle's datasheet was not read; the Schurter KD "
                                            "inlet's tabs are 4.8 x 0.8 (maker), and TE's 6.3 miniature FASTON is "
                                            "rated 7A (maker), a different size: no rating is claimed here")
RING_M5 = Source("an insulated M5 ring lug", "1.5 to 2.5mm² (blue)", "typical",
                 note="assumed: no maker's sheet read; the earth stud takes each conductor on its own lug")


def _cable(name, od, cores, mm2_, g_m, k, src, *, od_src=None, k_src=None, k_fixed=None, fixed_src=IGUS_FIXED,
           flex=True, shielded=False, life=(), life_src=None, stock=None, tolerance=None, stock_src=None, colors=(),
           pins=(), amps=None, amps_src=None, mm2_src=None, earth=None) -> CableSpec:
    return CableSpec(name, sourced(od * mm, od_src or src), cores, Factor(k, k_src or src),
                     Factor(5.0 if k_fixed is None else k_fixed, fixed_src),
                     None if mm2_ is None else sourced(mm2_ * mm2, mm2_src or src),
                     None if g_m is None else sourced(Quantity(g_m, "linear density"), src), flex, shielded,
                     None if stock is None else sourced(stock * mm, stock_src),
                     None if tolerance is None else sourced(tolerance * mm, stock_src), colors, pins, life, life_src,
                     amps=amps, amps_source=amps_src, earth=earth)


def awg_mm2(awg: int) -> float:
    """A conductor's section (mm²) from its AWG: the standard's diameter 0.127mm x 92^((36 - n)/39). Matches the
    research's table (AWG 16 1.31, 18 0.823, 20 0.519, 22 0.327, 24 0.205, 26 0.128, 30 0.0509; PowerStream,
    https://www.powerstream.com/Wire_Size.htm) to its digits."""
    return math.pi / 4 * (0.127 * 92 ** ((36 - awg) / 39)) ** 2


_BASE = ((5.0, 5_000_000),)  # igus' base factor: 5 million double strokes at 5·d (IGUS_LIFE)
CABLES = {c.name: c for c in (
    _cable("CF9_3X014", 4.0, 3, 0.14, 15, 5.0, IGUS_2012, life=_BASE, life_src=IGUS_LIFE, amps=2.5,
           amps_src=IGUS_CF9_AMPS),
    _cable("CF9_INI_4X034", 5.0, 4, 0.34, 31, 5.0, IGUS_2012, life=_BASE, life_src=IGUS_LIFE, amps=7,
           amps_src=IGUS_CF9_AMPS),
    _cable("CF9_4X05", 5.5, 4, 0.5, 36, 5.0, IGUS_2012, life=_BASE, life_src=IGUS_LIFE, amps=10,
           amps_src=IGUS_CF9_AMPS),
    _cable("CF10_4X025C", 6.5, 4, 0.25, 52, 5.0, IGUS_2012, shielded=True, life=_BASE, life_src=IGUS_LIFE,
           amps=5, amps_src=IGUS_CF10_AMPS),
    _cable("CF10_4X05C", 7.0, 4, 0.5, 68, 5.0, IGUS_2012, shielded=True, life=_BASE, life_src=IGUS_LIFE,
           amps=10, amps_src=IGUS_CF10_AMPS),
    _cable("CF130UL_4G05", 6.5, 4, 0.5, 60, 7.5, IGUS_CF130,
           life=((7.5, 5_000_000), (8.5, 7_500_000), (9.5, 10_000_000)), life_src=IGUS_CF130, amps=10,
           amps_src=IGUS_CF130_AMPS, earth=True),
    _cable("CF5_4G075", 7.0, 4, 0.75, 68, 6.8, IGUS_CF5,
           life=((6.8, 5_000_000), (7.8, 7_500_000), (8.8, 10_000_000)), life_src=IGUS_CF5, amps=12,
           amps_src=IGUS_CF5_AMPS, earth=True),
    _cable("CF10_4G15C", 9.0, 4, 1.5, 144, 5.0, IGUS_2012, shielded=True, life=_BASE, life_src=IGUS_LIFE,
           amps=21, amps_src=IGUS_CF10_AMPS, earth=True),
    _cable("LAPP_SERVO_FD796CP_4G15", 9.1, 4, 1.5, None, 7.5, LAPP_FD796, k_fixed=4.0, fixed_src=LAPP_FD796,
           shielded=True, life=((7.5, 10_000_000),), life_src=LAPP_FD796, earth=True),
    _cable("LAPP_UNITRONIC_FDCP_2X2X025", 6.6, 4, 0.25, None, 7.5, LAPP_UNITRONIC, k_fixed=4.0,
           fixed_src=LAPP_UNITRONIC, shielded=True, life=((7.5, 5_000_000),), life_src=LAPP_UNITRONIC),
    # W4: mains cords (H05VV-F, 300/500V, a green-yellow core) and panel wire (H07V-K single cores), laid still
    _cable("H05VV_F_3G075", 6.2, 3, 0.75, None, 4.0, MULTICOMP_H05VVF, od_src=H05VVF_OD, k_src=CORD_BEND,
           k_fixed=4.0, fixed_src=CORD_BEND, flex=False, amps=6, amps_src=MULTICOMP_H05VVF, earth=True),
    _cable("H05VV_F_3G1", 6.6, 3, 1.0, None, 4.0, MULTICOMP_H05VVF, od_src=H05VVF_OD, k_src=CORD_BEND, k_fixed=4.0,
           fixed_src=CORD_BEND, flex=False, amps=10, amps_src=MULTICOMP_H05VVF, earth=True),
    _cable("H05VV_F_3G15", 7.6, 3, 1.5, None, 4.0, MULTICOMP_H05VVF, od_src=H05VVF_OD, k_src=CORD_BEND, k_fixed=4.0,
           fixed_src=CORD_BEND, flex=False, amps=16, amps_src=MULTICOMP_H05VVF, earth=True),
    _cable("H07V_K_1", 2.9, 1, 1.0, None, 4.0, H07VK_OD, k_src=CORD_BEND, k_fixed=4.0, fixed_src=CORD_BEND,
           flex=False),
    _cable("H07V_K_25_GNYE", 3.9, 1, 2.5, None, 4.0, H07VK_OD, k_src=CORD_BEND, k_fixed=4.0, fixed_src=CORD_BEND,
           flex=False, earth=True),
    _cable("LEAD_17HS19", 4.0, 4, None, None, 10.0, STEPPERONLINE_LEAD, od_src=LEAD_OD, k_src=KABELSCHLEPP_10D,
           k_fixed=10.0, fixed_src=KABELSCHLEPP_10D, flex=False, stock=1000, tolerance=15,
           stock_src=STEPPERONLINE_LEAD, colors=("BK", "GN", "RD", "BU"), pins=("A+", "A-", "B+", "B-"),
           amps=2.0, amps_src=LEAD_AWG),
    _cable("LEAD_23HS22", 4.0, 4, awg_mm2(22), None, 10.0, STEPPERONLINE_23HS22_LEAD, od_src=LEAD_OD,
           k_src=KABELSCHLEPP_10D, k_fixed=10.0, fixed_src=KABELSCHLEPP_10D, flex=False, stock=500, tolerance=10,
           stock_src=STEPPERONLINE_23HS22_LEAD, colors=("BK", "GN", "RD", "BU"), pins=("A+", "A-", "B+", "B-"),
           amps=4.5, amps_src=LEAD_AWG),
)}


def _terminal(name, allowance, src, rating=None, rating_src=None, pins=None, what="", per_core=False, wire=None,
              wire_src=None, form=None, contacts=()) -> Terminal:
    return Terminal(name, sourced(allowance * mm, src), rating, rating_src, pins, per_core=per_core, what=what,
                    wire=wire, wire_source=wire_src, form=form, contacts=contacts)


# spec §6 (hardware, fits and buying): each crimp housing's contacts by their makers' tables, read 2026-10-28
JST_XH_CONTACTS = Source("JST XH connector (JST's catalogue pages, Mantech's copy)", "p. 62, Contact: SXH-001T-P0.6 "
                         "0.08 to 0.33mm² (AWG 28 to 22), insulation 1.2 to 1.9mm; SXH-002T-P0.6 0.05 to 0.13mm² "
                         "(AWG 30 to 26), insulation 0.9 to 1.3mm", "maker",
                         url="https://mantech.co.za/datasheets/products/XH-JST.pdf",
                         note="Farnell lists the same two contacts as 28-22 and 30-26 AWG")
JST_VH_CONTACTS = Source("JST eVH datasheet (via Mouser)", "p. 2, Contact: SVH-21T-P1.1 AWG 22 to 18 (0.33 to "
                         "0.83mm²), SVH-41T-P1.1 AWG 20 to 16 (0.5 to 1.25mm²), insulation 1.7 to 3.0mm (1.7 to 2.2 "
                         "in the retainer housing)", "maker", url="https://www.mouser.lt/datasheet/3/1070/1/eVH.pdf")
JST_PH_CONTACTS = Source("JST ePH datasheet", "Contact: SPH-002T-P0.5S 0.05 to 0.22mm² (AWG 30 to 24), insulation 0.9 "
                         "to 1.5mm", "maker", url="https://www.jst.co.uk/downloads/series/ePH-H_(19-04-02).pdf")
XH_CONTACTS = (CrimpContact("SXH-001T-P0.6", (0.08, 0.33), JST_XH_CONTACTS, "28 to 22"),
               CrimpContact("SXH-002T-P0.6", (0.05, 0.13), JST_XH_CONTACTS, "30 to 26"))
VH_CONTACTS = (CrimpContact("SVH-21T-P1.1", (0.33, 0.83), JST_VH_CONTACTS, "22 to 18"),
               CrimpContact("SVH-41T-P1.1", (0.5, 1.25), JST_VH_CONTACTS, "20 to 16"))
PH_CONTACTS = (CrimpContact("SPH-002T-P0.5S", (0.05, 0.22), JST_PH_CONTACTS, "30 to 24"),)
MICROFIT_CONTACTS = (CrimpContact("43030-0003", (awg_mm2(24), awg_mm2(20)), MOLEX_MICROFIT_CONTACT, "24 to 20"),)


def _awg(high: int, low: int) -> tuple:
    """The sections of AWG `high` (thinner) to `low` (thicker) as a (low, high) mm² pair."""
    return (awg_mm2(high), awg_mm2(low))


MINIFIT_JR_RATING = Source("Molex Mini-Fit Jr. 39-01-2180", "13A max per circuit with 45750 HCS terminals on 16 AWG",
                           "maker", url="https://www.farnell.com/datasheets/1881413.pdf",
                           note="see MOLEX_MINIFIT: no derating by circuit count was reached")
# fab gaps 2026-11-07: a board's barrel jack's plug (the MKS DLC32's DC-007B), its makers' pages refused the cloud box
DC_PLUG_TYPICAL = Source("a 5.5 x 2.1mm DC barrel plug, solder cups", "5.5mm sleeve, 2.1mm pin; 5A, makers' usual "
                         "rating (CUI PP3-002A and its like); cups to 0.75mm² (AWG 18)", "typical",
                         note="assumed: no maker's sheet was read (their sites refuse the cloud box)")
TERMINALS = {t.name: t for t in (
    _terminal("JST_XH", 10, STRIP_TYPICAL, 3.0, DIGIKEY_XH, what="a 2.5mm crimp housing (boards' motor sockets)",
              wire=_awg(30, 22), wire_src=DIGIKEY_XH, contacts=XH_CONTACTS),
    _terminal("JST_PH", 10, STRIP_TYPICAL, 2.0, JST_PH_SOURCE, what="a 2.0mm crimp housing", wire=_awg(30, 24),
              wire_src=JST_PH_SOURCE, contacts=PH_CONTACTS),
    _terminal("JST_VH", 10, STRIP_TYPICAL, 7.0, JST_VH_SOURCE, what="a 3.96mm crimp housing (7A shrouded with AWG 18; "
              "10A with AWG 16 on the standard header)", wire=_awg(22, 16), wire_src=JST_VH_SOURCE,
              contacts=VH_CONTACTS),
    _terminal("MICROFIT_3", 10, STRIP_TYPICAL, 5.0, RS_MICROFIT, what="a Molex Micro-Fit 3.0 crimp housing",
              wire=_awg(24, 20), wire_src=MOLEX_MICROFIT_CONTACT, contacts=MICROFIT_CONTACTS),
    _terminal("MINIFIT_JR", 10, STRIP_TYPICAL, 13.0, MINIFIT_JR_RATING, what="a Molex Mini-Fit Jr. 4.2mm crimp housing "
              "(13A per circuit with HCS terminals on AWG 16)", wire=_awg(24, 16), wire_src=MOLEX_MINIFIT),
    _terminal("HARWIN_254", 10, STRIP_TYPICAL, pins=4,
              what="the 17HS19's lead's 2.54mm 4-pin housing (StepperOnline drawing); no rating published"),
    _terminal("GX16", 10, STRIP_TYPICAL, 5.0, GX16_TYPICAL, what="a GX16 aviation plug"),
    _terminal("DC_PLUG_55_21", 10, DC_PLUG_TYPICAL, 5.0, DC_PLUG_TYPICAL, pins=2,
              what="a 5.5 x 2.1mm DC barrel plug, soldered (a board's barrel jack)", wire=(0.2, 0.75),
              wire_src=DC_PLUG_TYPICAL, form="plug"),
    _terminal("FASTON_48_F", 8, FASTON_48, what="an insulated 4.8 x 0.8mm receptacle (an IEC inlet's tabs)",
              per_core=True, wire=(0.5, 2.5), wire_src=FASTON_48, form="ring"),
    _terminal("RING_M5", 8, RING_M5, what="an insulated M5 ring lug (an earth stud)", per_core=True, wire=(1.5, 2.5),
              wire_src=RING_M5, form="ring"),
    _terminal("FERRULE_05", 11, PHOENIX_AI, what="a Phoenix AI ferrule for 0.5mm², into a screw terminal",
              per_core=True, wire=(0.5, 0.5), wire_src=PHOENIX_AI),
    _terminal("FERRULE_075", 11, PHOENIX_AI_075, what="a Phoenix AI ferrule for 0.75mm², into a screw terminal",
              per_core=True, wire=(0.75, 0.75), wire_src=PHOENIX_AI_075),
    _terminal("FERRULE_10", 11, PHOENIX_AI_10, what="a Phoenix AI ferrule for 1.0mm², into a screw terminal",
              per_core=True, wire=(1.0, 1.0), wire_src=PHOENIX_AI_10),
    _terminal("FERRULE_15", 15, PHOENIX_AI, what="a Phoenix AI ferrule for 1.5mm², into a screw terminal",
              per_core=True, wire=(1.5, 1.5), wire_src=PHOENIX_AI),
)}
PLAIN_END = sourced(10 * mm, PLAIN_TYPICAL)  # a port with no terminal, or a panel Connector (USB_C): its allowance

# W5 fix batch 4: twin ferrules, two conductors of one section in one ferrule (a pin wiring_ok's landed rule says holds
# two), by that section (mm²): the BOM's wiring rows buy one a pin
PHOENIX_AI_TWIN_05 = Source("Phoenix Contact AI-TWIN 2X 0,5 - 8 WH (3200933)", "a twin ferrule for two 0.5mm² "
                            "conductors; contact 8mm, sleeve 15mm; white (RAL 9010)", "maker",
                            url="https://www.phoenixcontact.com/en-ch/products/ferrule-ai-twin-2x-05-8-wh-3200933",
                            note="read 2026-10-29 (the product page; its PDF refused the cloud box)")
TWIN_FERRULES = {0.5: ("AI-TWIN 2X 0,5 - 8 WH", "Phoenix Contact 3200933", PHOENIX_AI_TWIN_05)}


def cable(name: str = "CF10_4X05C") -> CableSpec:
    key = name.strip().upper() if isinstance(name, str) else None
    if key not in CABLES:
        _refuse("Cable", name, ", ".join(CABLES) + " (aicad catalog cable)",
                'CableSpec(name="MY_CABLE", od=6*mm, cores=4, k_moving=7.5, k_fixed=4, source="its datasheet") '
                "(flex_rated=False at 10 x d for a cable with no datasheet)")
    return CABLES[key]


def terminal(name: str = "JST_XH") -> Terminal:
    key = name.strip().upper() if isinstance(name, str) else None
    if key not in TERMINALS:
        _refuse("Terminal", name, ", ".join(TERMINALS) + " (aicad catalog terminal)",
                'Terminal(name="MY_PLUG", allowance=12*mm, rating=4.0, pins=4, source="its datasheet") (allowance the '
                'cable length it takes, rating amps per contact)')
    return TERMINALS[key]


ITEMS = [*CABLES.values(), *TERMINALS.values()]  # the catalog's (`all_items`); not exported: aicad.parts' is data's
globals().update(CABLES)
globals().update(TERMINALS)
__all__ = ["CABLES", "CableSpec", "PLAIN_END", "TERMINALS", "Terminal", "awg_mm2", "cable", "terminal", *CABLES,
           *TERMINALS]
