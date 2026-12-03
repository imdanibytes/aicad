"""A small appliance set (#31: the espresso machine's bought parts): a vibration pump (`PumpSpec`, with its flow
against pressure), relief valves (`ValveSpec`: an over-pressure valve after the pump, a boiler's safety valve), a
pressurestat (`PressurestatSpec`), thermostats and thermal cut-outs (`ThermostatSpec`), a heating element
(`HeaterSpec`) and a pressure gauge (`GaugeSpec`), with the 6.3mm quick-connect tab their wires end at
(`APPLIANCE_SOCKETS`). Each row's `origin` is its `Source`, `field_sources` names a field's own (`source_of(field)`
answers for every number), as the devices' rows do; a figure no source gives is None, or, where a part's solid needs
it, filled and labelled "assumed:" in its field's `Source` note. Read 2026-12-03 through plain fetches (the cloud
box's proxy refuses the makers' hosts to a download: the makers' sheets were read as text, and some resellers'
pages stand where no maker figure was found, each one "typical").

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass, field
from typing import ClassVar

from aicad.cards._core import Source
from aicad.core.units import value_text
from aicad.errors import caller_source
from aicad.parts.data import PartError, _refuse
from aicad.kits.devices.device_catalogue import _ElecSpec
from aicad.electrics.device_sockets import Socket

_DAY = "read 2026-12-03 (W9)"

# --- sources ----------------------------------------------------------------------------------------------------------

ULKA_E = Source("Ulka E family pump data sheet", "the E5 hydraulic's average flow: 650, 520, 420, 350, 330, 300, 210, "
                "140, 60 and 0cc/min at 0, 2, 4, 6, 7, 8, 10, 12, 14 and 15 bar; the EP outlet G 1/8 (indicative); "
                "body PA66/POM, NBR seal, class II; Fast-On 6.3 x 0.8", "maker",
                url="https://cdn.shopify.com/s/files/1/0632/3673/5225/files/Pump_E_Family_Data_Sheet.pdf",
                note=f"{_DAY}; the curve is labelled E5: the EP5 taken as the E5 hydraulic with the EP outlet, which "
                     f"the sheet describes but does not name together")
GEV_EP5 = Source("GEV data sheet LF1331026, Ulka EP5GW", "230V 50Hz, 48W, 15 bar, water to 20°C, 6.3 x 0.8 tabs, "
                 "1N4007 diode", "typical",
                 url="https://www.gev-online.com/resources/Artikelinfo/TEYxMzMxMDI2X1Byb0Rlc183MDQyN19fQWxsIGxhbmd1YWdl"
                     "cyAtIGl0ZW0gZGVzY3JpcHRpb25fV1NGUkVJ.pdf", note=f"{_DAY}; a distributor's sheet")
GEV_EP5_120 = Source("GEV data sheet LF2102265, Ulka EP5", "120V 60Hz, 41W, 15 bar, water to 25°C", "typical",
                     url="https://www.gev-online.com/resources/Artikelinfo/TEYyMTAyMjY1X1Byb0Rlc183MDQyN19fQWxsIGxhb"
                         "md1YWdlcyAtIGl0ZW0gZGVzY3JpcHRpb25fV1NGUkVJ.pdf", note=f"{_DAY}; a distributor's sheet")
EP5_SIZE = Source("Espresso Parts, 120V Ulka EP5", "overall 122mm long, its feet 91mm apart centre to centre; 1/8in "
                  "BSP female x 7mm barb fittings", "typical",
                  url="https://www.espressoparts.com/parts/home-espresso-machine-parts/various-common-home-espresso-"
                      "machine-parts/120v-ulka-ep5-vibratory-pump", note=f"{_DAY}; a reseller's page")
EP5_BODY = Source("an Ulka EP5's coil body", "Ø50 x 60mm about its axis, its feet's holes Ø4.5", "typical",
                  note="assumed: no source gives the coil's diameter or the feet's holes (photos only); the 122mm "
                       "length and 91mm feet are EP5_SIZE's")
EAX5_DUTY = Source("Pro Coffee Gear, Ulka EAX5", "1 min on, 1.5 min off", "typical",
                   url="https://procoffeegear.com/products/ulka-vibration-pump-eax5-120v-60hz-52w-brass-outlet",
                   note=f"{_DAY}; the EAX5's, a sibling: no EP5 duty cycle was found, so the row's is None")
GAGGIA_UP = Source("Gaggia Classic (2019) service manual", "the safety valve on the pump 9 bar; the hydraulic "
                   "circuit's most 11 +1/-0.5 bar; the pump 15 bar; 230V 50Hz 1250W; the gauge's capillary 9.0 "
                   "±0.6N·m", "maker",
                   url="https://www.wholelattelove.com/cdn/shop/files/Service_Manual_GAGGIA_CLASSIC_UP_REV00_EN.pdf",
                   note=f"{_DAY}; the valve's thread is not given (it screws onto the pump's outlet)")
SILVIA_OPV = Source("Espresso Parts, Rancilio Silvia OPV R_1406", "adjustable to 10 bar; 1/8in and 1/4in female; a "
                    "9mm barb out", "typical",
                    url="https://www.espressoparts.com/products/rancilio-silvia-expansion-over-pressure-valve-opv-"
                        "complete", note=f"{_DAY}; a reseller's page; its least setting not stated")
SAFETY_615623 = Source("Coffee Parts 615623, boiler safety valve", "set 1.8 bar, rated 1.6 bar; G 1/4 male; 42mm "
                       "tall", "typical", url="https://www.coffeeparts.com.au/615623-safety-valve-1-4-inch-bsp",
                       note=f"{_DAY}; a reseller's page (Pavoni, Nuova Simonelli, Victoria Arduino)")
SAFETY_C183 = Source("Espresso Parts C_183, boiler safety valve", "releases at 2.1 bar; 1/4in", "typical",
                     url="https://www.espressoparts.com/products/espresso-machine-1-4-boiler-safety-valve",
                     note=f"{_DAY}; a reseller's page; its thread's form not stated (BSP taken) and no height")
VALVE_BODY = Source("a relief valve's body", "a Ø20 hex body, 30mm tall where no height is given", "typical",
                    note="assumed: no source gives a valve's hex or diameter")
MATER_XP110 = Source("Ma-Ter XP110 data sheet, Rev.5 16/01/18", "ranges 0.2-1.2, 1-2.5, 1.5-4, 2-6, 4-9 bar; fixed "
                     "differentials 0.2±0.1, 0.2±0.1, 0.25±0.15, 0.3±0.15, 0.35±0.15 bar; SPDT 16(4)A 250Vac; 1/8 "
                     "or 1/4 ISO 228; T125; drawing 47.5, 38, 39, 28mm", "maker",
                     url="https://www.cis-spareparts.com/pub/tech/140308.pdf",
                     note=f"{_DAY}; the table came out scrambled: each differential's range is aicad's pairing, in "
                          f"order; the drawing's numbers have no labels (its body taken as Ø47.5 x 39 tall, "
                          f"inferred)")
KSD301 = Source("XC Electronics KSD-301-50-103PAK", "250V 10A; opens 50±3°C, resets 35±5°C, auto reset; cap Ø16; "
                "6.3 x 0.8 tabs; 0 to 150°C plastic, to 180°C high-temperature plastic, to 210°C ceramic", "maker",
                url="https://datasheet.lcsc.com/datasheet/pdf/180661693ef2469983b87d39d46d886e.pdf",
                note=f"{_DAY}; its drawing's 11.8, 24 and 32mm are unlabelled: taken as the body's height, the holes' "
                     f"pitch and the flange's length (inferred)")
GAGGIA_107 = Source("Whole Latte Love, Gaggia brew thermostat 996530054556", "107°C, screw-mounted", "typical",
                    url="https://www.wholelattelove.com/brew-thermostat-for-aluminum-boiler",
                    note=f"{_DAY}; a reseller's page; its 10A 250V from an eBay catalogue page (typical)")
GAGGIA_145 = Source("Whole Latte Love, Gaggia steam thermostat 996530054612", "145°C, screw-mounted", "typical",
                    url="https://www.wholelattelove.com/products/steam-thermostat-for-aluminum-boiler",
                    note=f"{_DAY}; a reseller's page; its 10A 250V from an eBay catalogue page (typical)")
GAGGIA_FUSE = Source("Whole Latte Love, Gaggia thermal fuse 996530054401", "184°C, one-shot", "typical",
                     url="https://www.wholelattelove.com/products/thermal-fuse-184c-limit",
                     note=f"{_DAY}; a reseller's page; its 10A 250V only in a listing's title (not read)")
DISC_BODY = Source("a disc thermostat's body", "the KSD301's: Ø16 cap, 11.8 tall, 32 flange, holes 24 apart",
                   "typical", note="assumed: the Gaggia thermostats are the same KSD301-style disc (photos), no "
                                   "drawing read")
ELEMENT_701810 = Source("Coffee Parts 701810, heating element", "1000W 230V; flange Ø84; immersed 46mm; 2-pole "
                        "Faston", "typical", url="https://www.coffeeparts.com.au/701810-heating-element-1000w-230v",
                        note=f"{_DAY}; a reseller's page (La Pavoni and some Gaggias); its flange's holes and "
                             f"thickness not given")
ELEMENT_FLANGE = Source("an element's flange", "4mm thick", "typical",
                        note="assumed: no source gives the flange's thickness or its bolt circle")
GAUGE_700320 = Source("Coffee Parts 700320, pump manometer", "0 to 16 bar; Ø41 body, Ø44 rim; 1/8in BSP; 'class 10'",
                      "typical", url="https://www.coffeeparts.com.au/spare-parts/parts-by-category/gauges/700320-pump-"
                                     "manometer-gauge-class-10",
                      note=f"{_DAY}; a reseller's page (Rancilio 541.669); 'class 10' unexplained: no accuracy class "
                           f"kept")
GAUGE_701856 = Source("Coffee Parts 701856, boiler manometer", "0 to 2.5 bar; Ø41 body, Ø44 frame; 1/8in male",
                      "typical", url="https://www.coffeeparts.com.au/spare-parts/parts-by-category/gauges/701856-"
                                     "manometer-gauge-dn-40", note=f"{_DAY}; a reseller's page (La Pavoni)")
GAUGE_USE = Source("TC Direct, 40mm standard pressure gauge", "steady use to 3/4 of full scale, fluctuating to 2/3; "
                   "class 2.5", "typical", url="https://tcdirect.net.au/product-2-352-1/40mm-Standard-Pressure-Gauge",
                   note=f"{_DAY}; a reseller's page: the gauge's working limit")
GAUGE_DEPTH = Source("a 40mm gauge's case depth", "25mm", "typical",
                     note="assumed: no source gives a 40mm gauge's case depth")
TAB_63 = Source("a 6.3 x 0.8mm quick-connect tab (IEC 61210)", "the pump's, the thermostats' and the element's", "typical",
                url=ULKA_E.url, note="the rows' sheets name the 6.3 x 0.8 tab; IEC 61210's ratings were not read")

# --- specs ------------------------------------------------------------------------------------------------------------


def _positive(owner: str, name: str, what: str, v, example: str, source) -> None:
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v <= 0:
        raise PartError(f"{owner} {name}: {what} is a number over 0 ({example}), got {value_text(v)}", source=source)


@dataclass(frozen=True, repr=False)
class PumpSpec(_ElecSpec):
    """A vibration pump: `volts` and `hz` its supply, `watts`, `bar_max` its most pressure (no flow), `flow` its curve
    ((bar, cc/min), ...) from 0 bar, `water_max` its hottest water (°C), `duty` (on, off) minutes or None (not
    published), `length` overall along its axis and `feet` its two feet's centres (mm), `thread` its outlet's."""

    kind: ClassVar[str] = "vibration_pump"
    aliases: ClassVar[tuple[str, ...]] = ("vibration pump", "vibratory pump", "pump", "espresso pump", "ulka")

    name: str
    volts: float
    hz: float
    watts: float
    bar_max: float
    flow: tuple
    water_max: float | None = None
    duty: tuple | None = None
    length: float = 122.0
    feet: float = 91.0
    body_d: float = 50.0
    thread: str = "G 1/8"
    what: str = ""
    origin: Source | None = None
    field_sources: dict = field(default_factory=dict, compare=False)
    source: str = field(default="", compare=False)

    def __post_init__(self):
        src = caller_source()
        self._base_checks("PumpSpec", src)
        for name in ("volts", "hz", "watts", "bar_max", "length", "feet", "body_d"):
            _positive("PumpSpec", self.name, name, getattr(self, name), f"{name}=48", src)
        f = self.flow
        if not (isinstance(f, tuple) and len(f) >= 2 and all(isinstance(p, tuple) and len(p) == 2 for p in f)
                and all(a[0] < b[0] and a[1] >= b[1] for a, b in zip(f, f[1:])) and f[0][0] == 0):
            raise PartError(f"PumpSpec {self.name}: flow is its curve ((bar, cc/min), ...) from 0 bar, the pressure "
                            f"rising and the flow falling (flow=((0, 650), (15, 0))), got {value_text(f)}", source=src)

    def flow_at(self, bar: float) -> float:
        """Its flow (cc/min) at `bar` gauge, read off its curve by straight lines; 0 at and over its last point."""
        f = self.flow
        if bar <= f[0][0]:
            return float(f[0][1])
        for (p0, q0), (p1, q1) in zip(f, f[1:]):
            if bar <= p1:
                return q0 + (q1 - q0) * (bar - p0) / (p1 - p0)
        return 0.0 if f[-1][1] == 0 else float(f[-1][1])

    @property
    def amps(self) -> float:
        return self.watts / self.volts

    @property
    def part(self) -> str:
        return f'VibrationPump("{self.name}")'

    def extra(self) -> dict:
        return {"what": self.what, "supply": f"{self.volts:g}V {self.hz:g}Hz, {self.watts:g}W",
                "pressure": f"{self.bar_max:g} bar most", "flow": ", ".join(f"{q:g}cc/min at {p:g}"
                                                                            for p, q in self.flow) + " bar",
                "duty": "not published" if self.duty is None else f"{self.duty[0]:g} min on, {self.duty[1]:g} off"}


_VALVE_USES = ("opv", "safety")


@dataclass(frozen=True, repr=False)
class ValveSpec(_ElecSpec):
    """A relief valve: `use` "opv" (an over-pressure valve after a pump, back to its tank) or "safety" (a boiler's,
    to air), `opens` its set pressure (bar), `adjust` (low, high) its setting's range or None (fixed), `thread` its
    inlet, `height` and `body_d` (mm)."""

    kind: ClassVar[str] = "relief_valve"
    aliases: ClassVar[tuple[str, ...]] = ("relief valve", "safety valve", "opv", "over-pressure valve",
                                          "overpressure valve", "expansion valve", "pressure relief valve")

    name: str
    use: str
    opens: float
    thread: str
    adjust: tuple | None = None
    height: float = 30.0
    body_d: float = 20.0
    what: str = ""
    origin: Source | None = None
    field_sources: dict = field(default_factory=dict, compare=False)
    source: str = field(default="", compare=False)

    def __post_init__(self):
        src = caller_source()
        self._base_checks("ValveSpec", src)
        if self.use not in _VALVE_USES:
            raise PartError(f"ValveSpec {self.name}: use is \"opv\" or \"safety\", got {value_text(self.use)}",
                            source=src)
        for name in ("opens", "height", "body_d"):
            _positive("ValveSpec", self.name, name, getattr(self, name), f"{name}=9", src)
        if self.adjust is not None and not (self.adjust[0] <= self.opens <= self.adjust[1]):
            raise PartError(f"ValveSpec {self.name}: opens {self.opens:g} bar is outside its range "
                            f"{self.adjust[0]:g} to {self.adjust[1]:g}", source=src)

    @property
    def part(self) -> str:
        return f'ReliefValve("{self.name}")'

    def extra(self) -> dict:
        return {"what": self.what, "use": self.use, "opens": f"{self.opens:g} bar", "thread": self.thread,
                **({"adjust": f"{self.adjust[0]:g} to {self.adjust[1]:g} bar"} if self.adjust else {})}


@dataclass(frozen=True, repr=False)
class PressurestatSpec(_ElecSpec):
    """A pressurestat: its contact opens at `cut_out` (bar, set within `range`) and closes again `differential` below
    it; `amps` at `volts` AC its contact, `contact` "SPDT" (its NC side heats), `thread` its port, `body_d` and
    `height` (mm)."""

    kind: ClassVar[str] = "pressurestat"
    aliases: ClassVar[tuple[str, ...]] = ("pressurestat", "pressure switch", "boiler pressure switch")

    name: str
    range: tuple
    cut_out: float
    differential: float
    amps: float
    volts: float
    contact: str = "SPDT"
    thread: str = "G 1/4"
    body_d: float = 47.5
    height: float = 39.0
    what: str = ""
    origin: Source | None = None
    field_sources: dict = field(default_factory=dict, compare=False)
    source: str = field(default="", compare=False)

    def __post_init__(self):
        src = caller_source()
        self._base_checks("PressurestatSpec", src)
        for name in ("cut_out", "differential", "amps", "volts", "body_d", "height"):
            _positive("PressurestatSpec", self.name, name, getattr(self, name), f"{name}=1", src)
        lo, hi = self.range
        if not lo <= self.cut_out <= hi:
            raise PartError(f"PressurestatSpec {self.name}: cut_out {self.cut_out:g} bar is outside its range "
                            f"{lo:g} to {hi:g}", source=src)

    @property
    def cut_in(self) -> float:
        return self.cut_out - self.differential

    @property
    def part(self) -> str:
        return f'Pressurestat("{self.name}")'

    def extra(self) -> dict:
        return {"what": self.what, "range": f"{self.range[0]:g} to {self.range[1]:g} bar",
                "set": f"opens {self.cut_out:g}, closes {self.cut_in:g} bar", "contact": f"{self.contact} "
                f"{self.amps:g}A {self.volts:g}VAC", "thread": self.thread}


_RESETS = ("auto", "manual", "one-shot")


@dataclass(frozen=True, repr=False)
class ThermostatSpec(_ElecSpec):
    """A disc thermostat or thermal cut-out: its contact opens at `opens` (°C) and closes again at `resets` (None: a
    manual reset or a one-shot fuse, by `reset`), `amps` at `volts` AC, `cap_d` its cap, `height`, `flange` and
    `hole_pitch` (mm)."""

    kind: ClassVar[str] = "thermostat"
    aliases: ClassVar[tuple[str, ...]] = ("thermostat", "thermal cut-out", "thermal cutout", "thermal fuse",
                                          "klixon", "ksd301", "bimetal disc")

    name: str
    opens: float
    amps: float
    volts: float
    reset: str = "auto"
    resets: float | None = None
    cap_d: float = 16.0
    height: float = 11.8
    flange: float = 32.0
    hole_pitch: float = 24.0
    what: str = ""
    origin: Source | None = None
    field_sources: dict = field(default_factory=dict, compare=False)
    source: str = field(default="", compare=False)

    def __post_init__(self):
        src = caller_source()
        self._base_checks("ThermostatSpec", src)
        for name in ("opens", "amps", "volts", "cap_d", "height", "flange", "hole_pitch"):
            _positive("ThermostatSpec", self.name, name, getattr(self, name), f"{name}=107", src)
        if self.reset not in _RESETS:
            raise PartError(f"ThermostatSpec {self.name}: reset is one of {', '.join(_RESETS)}, got "
                            f"{value_text(self.reset)}", source=src)
        if self.resets is not None and self.resets >= self.opens:
            raise PartError(f"ThermostatSpec {self.name}: it resets at {self.resets:g}°C, which is not under its "
                            f"opening {self.opens:g}°C", source=src)

    @property
    def part(self) -> str:
        return f'Thermostat("{self.name}")'

    def extra(self) -> dict:
        back = (f"closes {self.resets:g}°C" if self.resets is not None else
                "replace it" if self.reset == "one-shot" else "reset by hand")
        return {"what": self.what, "opens": f"{self.opens:g}°C, {back}", "reset": self.reset,
                "contact": f"{self.amps:g}A {self.volts:g}VAC"}


@dataclass(frozen=True, repr=False)
class HeaterSpec(_ElecSpec):
    """A flanged immersion heating element: `watts` at `volts` AC, its `flange_d` flange (`flange_t` thick) and the
    loop `immersed` that far into the boiler (mm)."""

    kind: ClassVar[str] = "heating_element"
    aliases: ClassVar[tuple[str, ...]] = ("heating element", "heater", "immersion heater", "boiler element")

    name: str
    watts: float
    volts: float
    flange_d: float
    immersed: float
    flange_t: float = 4.0
    what: str = ""
    origin: Source | None = None
    field_sources: dict = field(default_factory=dict, compare=False)
    source: str = field(default="", compare=False)

    def __post_init__(self):
        src = caller_source()
        self._base_checks("HeaterSpec", src)
        for name in ("watts", "volts", "flange_d", "immersed", "flange_t"):
            _positive("HeaterSpec", self.name, name, getattr(self, name), f"{name}=1000", src)

    @property
    def amps(self) -> float:
        return self.watts / self.volts

    @property
    def part(self) -> str:
        return f'HeatingElement("{self.name}")'

    def extra(self) -> dict:
        return {"what": self.what, "rating": f"{self.watts:g}W at {self.volts:g}VAC ({self.amps:.2f}A)",
                "flange": f"Ø{self.flange_d:g}", "immersed": f"{self.immersed:g}mm"}


@dataclass(frozen=True, repr=False)
class GaugeSpec(_ElecSpec):
    """A pressure gauge: full scale `scale` (bar), `body_d` and `rim_d` (mm), `depth` its case, `thread` its back
    entry; `steady` the share of full scale it is read to under steady pressure (3/4 for a plain gauge)."""

    kind: ClassVar[str] = "pressure_gauge"
    aliases: ClassVar[tuple[str, ...]] = ("pressure gauge", "gauge", "manometer")

    name: str
    scale: float
    body_d: float
    rim_d: float
    thread: str = "G 1/8"
    depth: float = 25.0
    steady: float = 0.75
    what: str = ""
    origin: Source | None = None
    field_sources: dict = field(default_factory=dict, compare=False)
    source: str = field(default="", compare=False)

    def __post_init__(self):
        src = caller_source()
        self._base_checks("GaugeSpec", src)
        for name in ("scale", "body_d", "rim_d", "depth", "steady"):
            _positive("GaugeSpec", self.name, name, getattr(self, name), f"{name}=16", src)

    @property
    def reads_to(self) -> float:
        """The most steady pressure (bar) it is read at: `steady` of its scale."""
        return self.scale * self.steady

    @property
    def part(self) -> str:
        return f'PressureGauge("{self.name}")'

    def extra(self) -> dict:
        return {"what": self.what, "scale": f"0 to {self.scale:g} bar (read to {self.reads_to:g})",
                "size": f"Ø{self.body_d:g} body, Ø{self.rim_d:g} rim", "thread": self.thread}


# --- rows -------------------------------------------------------------------------------------------------------------

_E5 = ((0, 650), (2, 520), (4, 420), (6, 350), (7, 330), (8, 300), (10, 210), (12, 140), (14, 60), (15, 0))
_PUMP_FIELDS = {"flow": ULKA_E, "thread": ULKA_E, "length": EP5_SIZE, "feet": EP5_SIZE, "body_d": EP5_BODY,
                "duty": EAX5_DUTY}

PUMPS = {p.name: p for p in (
    PumpSpec("ULKA_EP5", 230.0, 50.0, 48.0, 15.0, _E5, water_max=20.0, what="Ulka EP5GW: vibration pump, 230V 50Hz "
             "48W, 15 bar", origin=GEV_EP5, field_sources=_PUMP_FIELDS),
    PumpSpec("ULKA_EP5_120", 120.0, 60.0, 41.0, 15.0, _E5, water_max=25.0, what="Ulka EP5: vibration pump, 120V "
             "60Hz 41W, 15 bar", origin=GEV_EP5_120, field_sources=_PUMP_FIELDS),
)}
VALVES = {v.name: v for v in (
    ValveSpec("GAGGIA_OPV_9", "opv", 9.0, "G 1/8", what="Gaggia Classic (2019) over-pressure valve, 9 bar, on the "
              "pump's outlet", origin=GAGGIA_UP, field_sources={"thread": ULKA_E, "height": VALVE_BODY,
                                                                "body_d": VALVE_BODY}),
    ValveSpec("SILVIA_OPV", "opv", 10.0, "G 1/8", adjust=(0.0, 10.0), what="Rancilio Silvia over-pressure valve "
              "R_1406, adjustable to 10 bar", origin=SILVIA_OPV, field_sources={"height": VALVE_BODY,
                                                                               "body_d": VALVE_BODY}),
    ValveSpec("SAFETY_1_8", "safety", 1.8, "G 1/4", height=42.0, what="boiler safety valve 615623, set 1.8 bar, "
              "G 1/4 male", origin=SAFETY_615623, field_sources={"body_d": VALVE_BODY}),
    ValveSpec("SAFETY_2_1", "safety", 2.1, "G 1/4", what="boiler safety valve C_183, 2.1 bar, 1/4in",
              origin=SAFETY_C183, field_sources={"height": VALVE_BODY, "body_d": VALVE_BODY}),
)}
_XP110 = ((0.2, 1.2, 0.2), (1.0, 2.5, 0.2), (1.5, 4.0, 0.25), (2.0, 6.0, 0.3), (4.0, 9.0, 0.35))
PRESSURESTATS = {p.name: p for p in (
    PressurestatSpec(f"XP110_{lo:g}_{hi:g}", (lo, hi), hi, dp, 16.0, 250.0,
                     what=f"Ma-Ter XP110 pressurestat, {lo:g} to {hi:g} bar (set at its top: give your own cut_out), "
                          f"SPDT 16(4)A 250Vac", origin=MATER_XP110)
    for lo, hi, dp in _XP110
)}
THERMOSTATS = {t.name: t for t in (
    ThermostatSpec("KSD301_50", 50.0, 10.0, 250.0, resets=35.0, what="KSD-301-50-103PAK: disc thermostat, opens "
                   "50°C, closes 35°C, 10A 250V", origin=KSD301),
    ThermostatSpec("GAGGIA_107", 107.0, 10.0, 250.0, what="Gaggia brew thermostat 996530054556, 107°C",
                   origin=GAGGIA_107, field_sources={k: DISC_BODY for k in ("cap_d", "height", "flange",
                                                                           "hole_pitch")}),
    ThermostatSpec("GAGGIA_145", 145.0, 10.0, 250.0, what="Gaggia steam thermostat 996530054612, 145°C",
                   origin=GAGGIA_145, field_sources={k: DISC_BODY for k in ("cap_d", "height", "flange",
                                                                           "hole_pitch")}),
    ThermostatSpec("GAGGIA_FUSE_184", 184.0, 10.0, 250.0, reset="one-shot", what="Gaggia thermal fuse "
                   "996530054401, 184°C, one-shot", origin=GAGGIA_FUSE,
                   field_sources={k: DISC_BODY for k in ("cap_d", "height", "flange", "hole_pitch")}),
)}
HEATERS = {h.name: h for h in (
    HeaterSpec("ELEMENT_1000W", 1000.0, 230.0, 84.0, 46.0, what="heating element 701810: 1000W 230V, Ø84 flange",
               origin=ELEMENT_701810, field_sources={"flange_t": ELEMENT_FLANGE}),
)}
GAUGES = {g.name: g for g in (
    GaugeSpec("GAUGE_16BAR", 16.0, 41.0, 44.0, what="pump manometer 700320: 0 to 16 bar, Ø41, 1/8in BSP",
              origin=GAUGE_700320, field_sources={"steady": GAUGE_USE, "depth": GAUGE_DEPTH}),
    GaugeSpec("GAUGE_2_5BAR", 2.5, 41.0, 44.0, what="boiler manometer 701856: 0 to 2.5 bar, Ø41, 1/8in male",
              origin=GAUGE_701856, field_sources={"steady": GAUGE_USE, "depth": GAUGE_DEPTH}),
)}
APPLIANCE_SOCKETS = {s.name: s for s in (
    Socket("TAB_63", None, 250.0, None, ("ring",), None, None, None, 1, None, TAB_63, None,
           "a 6.3 x 0.8mm quick-connect tab (its device rates its port)"),
)}


def _get(table: dict, kind: str, name, example: str):
    key = name.strip().upper() if isinstance(name, str) else None
    if key not in table:
        _refuse(kind, name, ", ".join(table) + f" (aicad catalog {kind.lower()})", example)
    return table[key]


def pump(name: str = "ULKA_EP5") -> PumpSpec:
    """A catalogue vibration pump's row by name (`PUMPS`); an unknown name is refused, listing them."""
    return _get(PUMPS, "Pump", name, 'PumpSpec(name="MY_PUMP", volts=230, hz=50, watts=48, bar_max=15, '
                                     'flow=((0, 650), (15, 0)), source="its datasheet")')


def valve(name: str = "GAGGIA_OPV_9") -> ValveSpec:
    """A catalogue relief valve's row by name (`VALVES`: over-pressure and safety valves)."""
    return _get(VALVES, "Valve", name, 'ValveSpec(name="MY_OPV", use="opv", opens=9, thread="G 1/8", source="...")')


def pressurestat(name: str = "XP110_1_2.5") -> PressurestatSpec:
    """A catalogue pressurestat's row by name (`PRESSURESTATS`); `dataclasses.replace(row, cut_out=1.2)` sets it."""
    return _get(PRESSURESTATS, "Pressurestat", name, 'PressurestatSpec(name="MY_PSTAT", range=(1, 2.5), cut_out=1.2, '
                                                     'differential=0.2, amps=16, volts=250, source="...")')


def thermostat(name: str = "KSD301_50") -> ThermostatSpec:
    """A catalogue thermostat or thermal cut-out's row by name (`THERMOSTATS`)."""
    return _get(THERMOSTATS, "Thermostat", name, 'ThermostatSpec(name="MY_STAT", opens=107, amps=10, volts=250, '
                                                 'source="...")')


def heater(name: str = "ELEMENT_1000W") -> HeaterSpec:
    """A catalogue heating element's row by name (`HEATERS`)."""
    return _get(HEATERS, "Heater", name, 'HeaterSpec(name="MY_ELEMENT", watts=1000, volts=230, flange_d=84, '
                                         'immersed=46, source="...")')


def gauge(name: str = "GAUGE_16BAR") -> GaugeSpec:
    """A catalogue pressure gauge's row by name (`GAUGES`)."""
    return _get(GAUGES, "Gauge", name, 'GaugeSpec(name="MY_GAUGE", scale=16, body_d=41, rim_d=44, source="...")')


ITEMS = [*PUMPS.values(), *VALVES.values(), *PRESSURESTATS.values(), *THERMOSTATS.values(), *HEATERS.values(),
         *GAUGES.values(), *APPLIANCE_SOCKETS.values()]
__all__ = ["APPLIANCE_SOCKETS", "GAUGES", "HEATERS", "PRESSURESTATS", "PUMPS", "THERMOSTATS", "VALVES", "GaugeSpec",
           "HeaterSpec", "PressurestatSpec", "PumpSpec", "ThermostatSpec", "ValveSpec", "gauge", "heater", "pressurestat",
           "pump", "thermostat", "valve"]
