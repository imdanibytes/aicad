"""The mains side's catalogue (W4): a fused, switched IEC inlet (`InletSpec`), its fuses (`FuseSpec`), panel
pushbuttons, an emergency stop among them (`ButtonSpec`), and contactors (`ContactorSpec`), with the sockets their
terminals are (`MAINS_SOCKETS`). Every value is the maker's with its `Source`, from docs/sources/
reports/Mains side and safety.md and its notes (retrieved 2026-10-26); a value no source gives is None or, where a
part's solid needs it, filled and labelled "assumed:" in its field's `Source` note, or "inferred:" where it was read
from a drawing's unlabelled numbers.

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass, field
from typing import ClassVar

from aicad.cards._core import Source
from aicad.core.pins import Pin
from aicad.core.units import value_text
from aicad.errors import caller_source
from aicad.parts.data import PartError, _refuse
from aicad.parts.data import pin_source
from aicad.kits.devices.device_catalogue import _ElecSpec
from aicad.electrics.device_sockets import Socket

_DAY = "retrieved 2026-10-26 (W4 research)"

SCHURTER_KD = Source("Schurter KD, IEC C14 inlet with fuseholder and switch (maker page)", "10A / 250VAC (IEC and "
                     "UL/CSA); 5x20 fuse, 1- or 2-pole holder; 2-pole rocker; screw-on panel up to 8mm, M3; quick "
                     "connect 4.8 x 0.8mm; class I", "maker", url="https://at.schurter.com/en/datasheet/KD",
                     note=f"{_DAY}; a 2017 Farnell copy gives UL/CSA 125VAC: the current page's 250VAC is kept")
KD_DRAWING = Source("Schurter KD drawing (typ_KD.pdf)", "cut-out 66.5 x 27.5 (+0.2/0), screw centres 75.5, flange about "
                    "83.5 x 30", "typical",
                    url="https://www.schurter.com/bundles/snceschurter/epim/_ProdPool_/newDS/en/typ_KD.pdf",
                    note="inferred: read from the drawing's unlabelled numbers (the cut-out the only toleranced pair)")
KD_DEPTH = Source("Schurter KD's depth behind the panel", "45mm", "typical",
                  note="assumed: not read (W4 research); a fused, switched C14 module's usual 40 to 50mm")
LF_218 = Source("Littelfuse 218 series, 5x20 time-lag (IEC 60127-2/3)", "250V; breaking 10 x In at 250VAC (63A for "
                "6.3A, 80A for 8A, 100A for 10A)", "maker",
                url="https://littelfuse.com/%7E/media/electronics/datasheets/fuses/littelfuse_fuse_218_datasheet.pdf.pdf",
                note=_DAY)
FUSEOLOGY = Source("Littelfuse Fuseology design guide", "'operated at no more than 75% of the nominal current "
                   "rating' at 25°C", "maker", url="https://info.littelfuse.com/hubfs/Fuseology%20Design%20Guide.pdf",
                   note="a fuse's own margin: Power.out(..., margin=0.25)")
XB5AS8444 = Source("Schneider Harmony XB5AS8445 / XB5AS8444 emergency stop, Ø40 turn to release", "AC-15 6A at 120V, "
                   "3A at 240V; Ith 10A; positive opening, IEC 60947-5-1 Annex K; ISO 13850; 22mm hole, panel 1 to "
                   "6mm; depth 82mm", "maker", url="https://www.farnell.com/datasheets/2338567.pdf",
                   note=f"{_DAY}; the XB5AS8444 (two NC) by Farnell's title, its ratings the XB5AS8445's sheet's "
                        f"(the same head and blocks)")
XB5AA31 = Source("Schneider Harmony XB5AA31, green flush pushbutton, 1 NO", "AC-15 6A at 120V, 3A at 240V; Ith 10A; "
                 "22mm hole; depth 52mm; 30mm wide", "maker",
                 url="https://iportal.se.com/Contents/docs/SQD-XB5AA31_DATA%20SHEET.PDF", note=_DAY)
XB5_HEAD = Source("a Harmony XB5 head's height in front of the panel", "an Ø40 mushroom 40mm, a flush button 12mm",
                  "typical", note="assumed: the sheets give the depth behind the panel and the head's diameter only")
XB5_BLOCK = Source("Schneider ZBE102 contact block (reseller copy of Schneider's data)", "up to 2 x 1.5mm² with ferrule",
                   "typical", url="https://www.one-elec.com/en/single-contact-block-silver-alloy-screw-clamp-terminal-"
                                  "1-nc-zbe102.html", note=_DAY)
FINDER_2234 = Source("Finder 22.34.0.230.4720 modular contactor (datasheet mirror)", "3 NO + 1 NC; 25A, 250V "
                     "contacts; coil 230V AC/DC, 2VA; 35 x 84 x 60.8mm; 35mm rail", "maker",
                     url="https://www.radiolocman.com/datasheet/data.html?di=101494",
                     note=f"{_DAY}; read from a mirror of Finder's sheet; its contacts' utilisation category was "
                          f"not read: the 25A is taken as their rating (a supply's input is a capacitive load)")
LC1K = Source("Schneider TeSys K LC1K0610P7 (230V coil)", "AC-3 6A at up to 440V; thermal 20A at 50°C; coil 30VA "
              "inrush, 4.5VA sealed; 1 NO auxiliary; 45 x 58 x 57mm", "maker",
              url="https://www.farnell.com/datasheets/2334824.pdf", note=f"{_DAY}; no AC-1 rating listed")
COIL_LIMITS = Source("IEC 60947-4-1, an AC contactor's coil", "closes at 85 to 110% of its rated volts", "typical",
                     note="assumed: the standard's clause was not read (W4 research); the commonly quoted window")
EN_60715 = Source("EN 60715 top-hat rail", "35 x 7.5mm", "standard", note="TH35-7.5, the rail the contactor clips on")


@dataclass(frozen=True, repr=False)
class InletSpec(_ElecSpec):
    """A fused, switched IEC inlet: `amps` and `volts` its rating, `fuse_size` (mm, the cartridge's), `poles` its fuse
    holder's and its switch's, `cutout` (w, h) mm, `screws` the M3 centres (mm, None: snap-in), `flange` (w, h, t) mm
    in front of the panel, `depth` behind it, `panel` the most panel it takes (mm), `tab` its quick-connect width."""

    kind: ClassVar[str] = "inlet"
    aliases: ClassVar[tuple[str, ...]] = ("inlet", "iec inlet", "power entry", "power inlet", "mains inlet")

    name: str
    amps: float
    volts: float
    fuse_size: tuple = (5, 20)
    poles: int = 2
    cutout: tuple = (66.5, 27.5)
    screws: float | None = 75.5
    flange: tuple = (83.5, 30.0, 4.0)
    depth: float = 45.0
    panel: float = 8.0
    tab: float = 4.8
    what: str = ""
    origin: Source | None = None
    field_sources: dict = field(default_factory=dict, compare=False)
    source: str = field(default="", compare=False)

    def __post_init__(self):
        src = caller_source()
        self._base_checks("InletSpec", src)
        for name in ("amps", "volts", "depth", "panel"):
            v = getattr(self, name)
            if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v <= 0:
                raise PartError(f"InletSpec {self.name}: {name} is a number over 0, got {value_text(v)}", source=src)

    @property
    def part(self) -> str:
        return f'IecInlet("{self.name}", fuse="LF218_T10A")'

    def extra(self) -> dict:
        return {"what": self.what, "amps": f"{self.amps:g}A", "volts": f"{self.volts:g}VAC",
                "fuse_size": f"{self.fuse_size[0]}x{self.fuse_size[1]}mm", "poles": f"{self.poles}-pole"}


@dataclass(frozen=True, repr=False)
class FuseSpec(_ElecSpec):
    """A fuse cartridge: `amps` its rating, `volts`, `breaking` its breaking capacity (A at `volts`), `size` (mm),
    `speed` ("T" time-lag or "F" quick)."""

    kind: ClassVar[str] = "fuse"
    aliases: ClassVar[tuple[str, ...]] = ("fuse", "fuses", "cartridge fuse")

    name: str
    amps: float
    volts: float
    breaking: float
    size: tuple = (5, 20)
    speed: str = "T"
    what: str = ""
    origin: Source | None = None
    field_sources: dict = field(default_factory=dict, compare=False)
    source: str = field(default="", compare=False)

    def __post_init__(self):
        self._base_checks("FuseSpec", caller_source())

    @property
    def part(self) -> str:
        return f'IecInlet("SCHURTER_KD", fuse="{self.name}")'

    def extra(self) -> dict:
        return {"what": self.what, "speed": self.speed, "amps": f"{self.amps:g}A", "volts": f"{self.volts:g}V",
                "breaking": f"{self.breaking:g}A"}


@dataclass(frozen=True, repr=False)
class ButtonSpec(_ElecSpec):
    """A 22mm panel pushbutton: `contacts` "NC" or "NO" each (an emergency stop's NC first), `ratings` its AC-15 rows
    ((amps, volts), ...), `ith` its thermal current, `estop` an emergency stop (latching, red mushroom),
    `positive_opening` (IEC 60947-5-1 Annex K), `momentary`, `hole` (mm), `panel` (low, high) mm, `head` (diameter,
    height in front) mm, `depth` behind the panel, `body` (w, h) behind it."""

    kind: ClassVar[str] = "pushbutton"
    aliases: ClassVar[tuple[str, ...]] = ("pushbutton", "push button", "button", "emergency stop", "e-stop", "estop")

    name: str
    contacts: tuple
    ratings: tuple
    ith: float
    estop: bool = False
    positive_opening: bool = False
    momentary: bool = True
    hole: float = 22.3
    panel: tuple = (1.0, 6.0)
    head: tuple = (30.0, 12.0)
    depth: float = 52.0
    body: tuple = (30.0, 40.0)
    what: str = ""
    origin: Source | None = None
    field_sources: dict = field(default_factory=dict, compare=False)
    source: str = field(default="", compare=False)

    def __post_init__(self):
        src = caller_source()
        self._base_checks("ButtonSpec", src)
        if not self.contacts or any(c not in ("NC", "NO") for c in self.contacts):
            raise PartError(f"ButtonSpec {self.name}: contacts is \"NC\" or \"NO\" for each block, contacts=(\"NC\", "
                            f"\"NC\"), got {value_text(self.contacts)}", source=src)
        if self.estop and (self.momentary or self.contacts[0] != "NC"):
            raise PartError(f"ButtonSpec {self.name}: an emergency stop latches (momentary=False) and opens an NC "
                            f"contact first", source=src)

    @property
    def panel_part(self):
        """Its panel hole as a `PanelPart`, which `hole.panel()` drills and whose `panel` check holds the wall to
        its `panel` range: `Holes(hole.panel(button("XB5AS8444").panel_part)).through(...)`."""
        from aicad.catalog import PanelPart
        from aicad.core.units import mm

        src = self.source_of("hole")
        return PanelPart(name=self.name, thread=None, hole_d=self.hole * mm, panel_min=self.panel[0] * mm,
                         panel_max=self.panel[1] * mm, source=src.title, what=self.what or None)

    def rating_at(self, volts: float) -> float:
        """Its AC-15 amps at a circuit's `volts`: the lowest-volts row at or over them (the least it covers), 0A
        over every row's: it is not rated there."""
        rows = sorted(self.ratings, key=lambda r: r[1])
        covering = [a for a, v in rows if v >= volts - 1e-9]
        return covering[0] if covering else 0.0

    @property
    def part(self) -> str:
        return f'MainsButton("{self.name}")'

    def extra(self) -> dict:
        return {"what": self.what, "contacts": " + ".join(self.contacts),
                "ratings": ", ".join(f"{a:g}A at {v:g}V AC-15" for a, v in self.ratings),
                **({"positive_opening": "IEC 60947-5-1 Annex K"} if self.positive_opening else {})}


@dataclass(frozen=True, repr=False)
class ContactorSpec(_ElecSpec):
    """A contactor: `poles` its main contacts' amps at `volts` (each NO), `aux` its auxiliary contacts ("NO", "NC")
    and their amps `aux_amps`, `coil` its rated volts (AC) and `coil_va` sealed, `size` (w, h, d) mm, `rail` on a
    35mm rail (else screwed)."""

    kind: ClassVar[str] = "contactor"
    aliases: ClassVar[tuple[str, ...]] = ("contactor", "contactors", "relay", "mains relay")

    name: str
    poles: int
    amps: float
    volts: float
    aux: tuple
    aux_amps: float
    coil: float
    coil_va: float
    size: tuple
    rail: bool = True
    what: str = ""
    origin: Source | None = None
    field_sources: dict = field(default_factory=dict, compare=False)
    source: str = field(default="", compare=False)

    def __post_init__(self):
        self._base_checks("ContactorSpec", caller_source())

    @property
    def part(self) -> str:
        return f'Contactor("{self.name}")'

    def extra(self) -> dict:
        return {"what": self.what, "poles": f"{self.poles} NO, {self.amps:g}A at {self.volts:g}V",
                "aux": " + ".join(self.aux) or "none", "coil": f"{self.coil:g}VAC, {self.coil_va:g}VA sealed"}


INLETS = {i.name: i for i in (
    InletSpec("SCHURTER_KD", 10.0, 250.0, what="Schurter KD: C14 inlet, 2-pole 5x20 fuseholder, 2-pole rocker switch",
              origin=SCHURTER_KD, field_sources={"cutout": KD_DRAWING, "screws": KD_DRAWING, "flange": KD_DRAWING,
                                                 "depth": KD_DEPTH}),
)}
FUSES = {f.name: f for f in (
    FuseSpec("LF218_T6A3", 6.3, 250.0, 63.0, what="Littelfuse 0218006.3, 5x20 time-lag", origin=LF_218),
    FuseSpec("LF218_T8A", 8.0, 250.0, 80.0, what="Littelfuse 0218008., 5x20 time-lag", origin=LF_218),
    FuseSpec("LF218_T10A", 10.0, 250.0, 100.0, what="Littelfuse 0218010., 5x20 time-lag", origin=LF_218),
)}
BUTTONS = {b.name: b for b in (
    ButtonSpec("XB5AS8444", ("NC", "NC"), ((6.0, 120.0), (3.0, 240.0)), 10.0, estop=True, positive_opening=True,
               momentary=False, hole=22.3, head=(40.0, 40.0), depth=82.0, body=(30.0, 45.0),
               what="Schneider XB5AS8444: emergency stop, Ø40 red mushroom, turn to release, 2 NC",
               origin=XB5AS8444, field_sources={"head": XB5_HEAD, "body": XB5_HEAD}),
    ButtonSpec("XB5AA31", ("NO",), ((6.0, 120.0), (3.0, 240.0)), 10.0, hole=22.3, head=(30.0, 12.0), depth=52.0,
               body=(30.0, 40.0), what="Schneider XB5AA31: green flush pushbutton, 1 NO (start)", origin=XB5AA31,
               field_sources={"head": XB5_HEAD, "body": XB5_HEAD}),
)}
CONTACTORS = {c.name: c for c in (
    ContactorSpec("FINDER_22_34_230", 3, 25.0, 250.0, ("NC",), 25.0, 230.0, 2.0, (35.0, 84.0, 60.8),
                  what="Finder 22.34.0.230.4720: modular contactor, 3 NO + 1 NC, 25A, 230V coil", origin=FINDER_2234),
    ContactorSpec("LC1K0610P7", 3, 6.0, 440.0, ("NO",), 6.0, 230.0, 4.5, (45.0, 58.0, 57.0),
                  what="Schneider LC1K0610P7: 3 poles AC-3 6A, 1 NO auxiliary, 230V coil", origin=LC1K),
)}
MAINS_SOCKETS = {s.name: s for s in (
    Socket("KD_TAB_48", None, 250.0, None, ("ring",), None, None, None, 1, None, SCHURTER_KD, None,
           "a Schurter KD's 4.8 x 0.8mm quick-connect tab (the inlet rates its port)"),
    Socket("XB5_TERMINAL", 10.0, 600.0, (0.5, 1.5), ("ferrule",), None, None, None, 2, None, XB5_BLOCK, 1.5,
           "a Harmony XB5 contact block's screw clamp: Ith 10A, two ferruled conductors to 1.5mm²"),
    Socket("FINDER_TERMINAL", None, 250.0, None, ("ferrule",), None, None, None, 2, None, FINDER_2234, None,
           "a Finder 22.34's screw terminal (its pole rates the port; its wire range not read)"),
    Socket("EARTH_STUD_M5", None, None, (1.5, 2.5), ("ring",), None, None, None, 4, None, None, None,
           "an M5 earth stud: a ring lug for each conductor, each on its own nut"),
)}


# --- W5: the mains parts' pins (W5 spec §6) ---------------------------------------------------------------------
IEC_MARKING = Source("IEC 60947-1 Annex L, IEC 60947-4-1 and IEC 60947-5-1: terminal marking", "a contactor's main "
                     "poles 1/L1-2/T1, 3/L2-4/T2, 5/L3-6/T3 and its coil A1, A2; a contact's two digits, its place "
                     "first and its function second (1-2 NC, 3-4 NO): a block's first NC 11-12, its first NO 13-14",
                     "typical",
                     note="assumed: the standards' clauses were not read (W5), their marking as widely published; the "
                          "rows' sheets (FINDER_2234, LC1K, XB5AS8444, XB5AA31) were not read for their markings")
KD_TERMINALS = Source(SCHURTER_KD.title, "its three quick-connect tabs: L and N behind its 2-pole fuse and switch, and "
                      "the earth", "typical", url=SCHURTER_KD.url,
                      note="typical: the C14 inlet's L, N and PE; the tabs' printed markings not read (W5)")
STUD_PE = Source("an M5 earth stud", "the frame's bond: PE", "typical", note="its one terminal")


def pole_pins(name: str, what: str) -> tuple:
    """W5: one pole's terminal of a mains switch, fuse or contactor (`L`, one conductor), marked `name`."""
    return (Pin(name, "L", source=pin_source(IEC_MARKING, what)),)


def button_pins(spec: "ButtonSpec") -> tuple:
    """W5: a pushbutton's first contact's two terminals, by IEC 60947-5-1's numbering: NC 11 and 12, NO 13 and 14."""
    return ("11", "12") if spec.contacts[0] == "NC" else ("13", "14")


def _get(table: dict, kind: str, name, example: str):
    key = name.strip().upper() if isinstance(name, str) else None
    if key not in table:
        _refuse(kind, name, ", ".join(table) + f" (aicad catalog {kind.lower()})", example)
    return table[key]


def inlet(name: str = "SCHURTER_KD") -> InletSpec:
    """A catalogue IEC inlet's row by name (`INLETS`); an unknown name is refused, listing them."""
    return _get(INLETS, "Inlet", name, 'InletSpec(name="MY_INLET", amps=10, volts=250, source="its datasheet")')


def fuse(name: str = "LF218_T10A") -> FuseSpec:
    """A catalogue fuse's row by name (`FUSES`); an unknown name is refused, listing them."""
    return _get(FUSES, "Fuse", name, 'FuseSpec(name="MY_FUSE", amps=6.3, volts=250, breaking=63, source="...")')


def button(name: str = "XB5AA31") -> ButtonSpec:
    """A catalogue panel pushbutton's row by name (`BUTTONS`, an emergency stop among them); an unknown name is
    refused, listing them."""
    return _get(BUTTONS, "Button", name, 'ButtonSpec(name="MY_BUTTON", contacts=("NO",), ratings=((3, 240),), '
                                         'ith=10, source="...")')


def contactor(name: str = "FINDER_22_34_230") -> ContactorSpec:
    """A catalogue contactor's row by name (`CONTACTORS`); an unknown name is refused, listing them."""
    return _get(CONTACTORS, "Contactor", name, 'ContactorSpec(name="MY_K", poles=3, amps=25, volts=250, aux=("NO",), '
                                               'aux_amps=6, coil=230, coil_va=2, size=(35, 84, 60), source="...")')


ITEMS = [*INLETS.values(), *FUSES.values(), *BUTTONS.values(), *CONTACTORS.values(), *MAINS_SOCKETS.values()]
__all__ = ["BUTTONS", "CONTACTORS", "FUSES", "INLETS", "MAINS_SOCKETS", "ButtonSpec", "ContactorSpec", "FuseSpec",
           "InletSpec", "button", "contactor", "fuse", "inlet"]
