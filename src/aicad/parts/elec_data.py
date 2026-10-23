"""The device's side of a connection and the electrical parts' data (W3 spec §1, §4): a `Socket` is what a cable ends
at on a board, a supply or a driver (a screw terminal block, a pluggable block, a crimp header), with the current it is
rated for per contact, the core sections it clamps, and what it takes (ferrules to a size, or the one housing that
mates). Every value is the maker's with its `Source`; where a maker rates the device's port and not its block, the
socket's rating is None and the port's `Power` carries it (Decision 14). The switch, supply and driver rows come in
Task 3.

The numbers come from docs/superpowers/research/reports/Power and wiring ratings.md and its notes (power.md),
retrieved 2026-10-23, each source's URL below.

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass, field
from typing import ClassVar

from aicad.cards._core import Source
from aicad.core.units import value_text
from aicad.errors import caller_source
from aicad.parts import cable_data as cd
from aicad.parts.cable_data import awg_mm2
from aicad.parts.data import PartError, _BoughtIn, _refuse

# --- sources --------------------------------------------------------------------------------------------------------

HQ_KF301 = Source("HQonline, KEFA KF301-5.0-2P (distributor)", "pitch 5.00mm (KF301 often sold as 5.08), 16A, 300V, "
                  "1.5mm², AWG 22 to 14", "public",
                  url="https://www.hqonline.com/product-detail/terminal-blocks-kefa-kf301-5-0-2p-2500233995",
                  note="a distributor's page, not KEFA's; the section 1.5mm² is the block's rating section, AWG 14 "
                       "(2.08mm²) its widest wire; ferrules to 1.5mm² (assumed from the 1.5mm² line)")
BLOCKMASTER = Source("BlockMaster 5.08mm pluggable terminal block (datasheet via ickey)", "15A, 300V, AWG 30 to 12, "
                     "3.5 lb-in", "maker",
                     url="https://www.ickey.cn/static-pf/datasheet/06/ba/3b10/06/623fe928bee2a25826fbf13172c1fd13.pdf",
                     note="ferrules to 2.5mm² (assumed: the largest section its AWG 12 wire range holds ferruled)")
DEGSON = Source("Degson DG381A-3.5 (maker page)", "3.5mm, IEC 10A / 130V (UL 12A / 300V), 0.2 to 1.0mm² (AWG 26 to 16), "
                "strip 6mm, 0.2 N·m", "maker", url="https://de.degson.com/content/details_552_1358196.html",
                note="the IEC figure is kept, the lower")
PHOENIX_PT25 = Source("Phoenix Contact PT 2,5 (3209510), push-in", "24A at 2.5mm² (30A with 4mm² rigid; bridged 19A), "
                      "800V, 0.14 to 4mm², ferrule 0.14 to 2.5mm², 5.2mm wide", "maker",
                      url="https://www.phoenixcontact.com/us/products/3209510/pdf")
PHOENIX_UT25 = Source("Phoenix Contact UT 2,5 (3044076), screw", "24A (32A at 4mm²), 1000V, rated cross section "
                      "2.5mm², 0.14 to 4mm², ferrule 0.14 to 2.5mm², 5.2mm wide, 0.5 to 0.6 N·m", "maker",
                      url="https://www.phoenixcontact.com/us/products/3044076/pdf",
                      note="the page's 'AWG 12' for 2.5mm² is likely wrong (2.5mm² is about AWG 14); the research "
                           "names 'UT 4' in places: the sourced row is UT 2,5")
WAGO_221 = Source("WAGO 221-413 (datasheet mirror, rlocman)", "32A, 450V, 0.2 to 4mm² (fine-stranded 0.14 to 4), "
                  "AWG 24 to 12, strip 11mm, T85", "maker", url="https://www.rlocman.es/datasheet/data.html?di=537183",
                  note="three conductor openings; a lever splice, taken as bare or ferruled")
MW_LRS_BLOCK = Source("Mean Well LRS-350 spec sheet (2025-09-12), terminal strip", "nine positions: L, N, FG, three "
                      "-V and three +V", "maker", url="https://www.meanwell.com/Upload/PDF/LRS-350/LRS-350-SPEC.PDF",
                      note="the sheet gives no pitch, wire range or torque for the strip, and rates the output "
                           "(7.3A on the 48V model) at the supply's port: Decision 14. The strip's pitch and wire "
                           "range are None (not published); W3 Task 2 did not find an installation sheet that gives "
                           "them")
LEADSHINE_BLOCK = Source("Leadshine DM556 manual v1.0 (2009), motor output terminals", "5.6A peak at the output "
                         "(rated at the port, not the block); the screw terminal's pitch and wire range are filled "
                         "from the drawing in Task 3", "maker",
                         url="https://cdn.shopify.com/s/files/1/0250/8347/8109/files/DM556.pdf",
                         note="Task 3 fills the pitch, poles and wire range from the DM556 outline")
JST_PH_HEADER_SRC = Source("JST ePH header (ePH datasheet)", "2.0mm pitch, 2A with AWG 24, 100V", "maker",
                           url="https://www.jst.co.uk/downloads/series/ePH-H_(19-04-02).pdf")
JST_VH_HEADER_SRC = Source("JST eVH header (datasheet via Mouser)", "3.96mm pitch, 10A AC/DC with AWG 16 on the "
                           "standard header (7A with AWG 18 shrouded), 250V", "maker",
                           url="https://www.mouser.lt/datasheet/3/1070/1/eVH.pdf")
MINIFIT_HEADER_SRC = Source("Molex Mini-Fit Jr. 39-01-2180 (2015, Farnell copy)", "4.20mm pitch, 13A per circuit "
                            "with 45750 HCS terminals on AWG 16; the table by circuit count (PS-45750-001) not "
                            "reached: no derating", "maker", url="https://www.farnell.com/datasheets/1881413.pdf")

_SOCKET_TAKES = ("ferrule", "bare", "ring", "mate")


@dataclass(frozen=True, repr=False)
class Socket(_BoughtIn):
    """The device's side of a cable's end, a port's `hardware` on a board, supply or driver: `rating` the amps per
    contact the maker states (None: the maker rates the device's port, not its block: the port's `Power` carries it,
    Decision 14), `volts` its voltage rating, `wire` the core sections it clamps, (low, high) mm² (None: not
    published), `takes` what goes in it (a tuple of "ferrule", "bare", "ring" or "mate": the one housing in `mate`),
    `ferrule_max` the largest ferrule (mm²) it takes (None: no limit stated), `pitch` mm, `poles` how many contacts
    (None: any count), `per_pole` the conductors a pole takes, `at` the section the rating is stated at (mm²), the
    `rating_source` and `source` (your own's text). Checked at your line, each refusal naming the field."""

    kind: ClassVar[str] = "socket"
    aliases: ClassVar[tuple[str, ...]] = ("terminal block", "header", "socket", "pluggable block")

    name: str
    rating: float | None = None
    volts: float | None = None
    wire: tuple | None = None
    takes: tuple = ("ferrule",)
    mate: str | None = None
    pitch: float | None = None
    poles: int | None = None
    per_pole: int = 1
    at: float | None = None
    rating_source: Source | None = None
    ferrule_max: float | None = None
    what: str = ""
    source: str = field(default="", compare=False)

    def __post_init__(self):
        source = caller_source()
        if not isinstance(self.name, str) or not self.name.strip():
            raise PartError(f"a Socket's name is its catalogue name, text (name=\"MY_BLOCK\"), got "
                            f"{value_text(self.name)}", source=source)
        for what, example in (("source", "your text naming where its values come from (source=\"its datasheet\")"),
                              ("what", "a few words on what it is, text (what=\"a 5.08mm screw block\")")):
            if not isinstance(getattr(self, what), str):
                raise PartError(f"Socket {self.name}: {what} is {example}, got {value_text(getattr(self, what))}",
                                source=source)
        for what, example, lo in (("rating", "rating=16.0", 0), ("volts", "volts=300", 0), ("pitch", "pitch=5.08", 0),
                                  ("at", "at=2.5", 0), ("ferrule_max", "ferrule_max=2.5", 0)):
            v = getattr(self, what)
            if v is not None and (isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v)
                                  or v <= lo):
                raise PartError(f"Socket {self.name}: {what} is a number over 0 ({example}), or None: not published; "
                                f"got {value_text(v)}", source=source)
            if v is not None:
                object.__setattr__(self, what, float(v))
        w = self.wire
        if w is not None:
            ok = (isinstance(w, (tuple, list)) and len(w) == 2 and all(
                isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in w)
                and 0 < w[0] <= w[1])
            if not ok:
                raise PartError(f"Socket {self.name}: wire is the core sections it clamps, (low, high) in mm² with "
                                f"0 < low <= high (wire=(0.14, 1.5)), or None: not published; got {value_text(w)}",
                                source=source)
            object.__setattr__(self, "wire", (float(w[0]), float(w[1])))
        t = self.takes
        if not (isinstance(t, (tuple, list)) and t and all(x in _SOCKET_TAKES for x in t)):
            raise PartError(f"Socket {self.name}: takes is what goes in it, a tuple of {', '.join(_SOCKET_TAKES)} "
                            f"(takes=(\"ferrule\",)), got {value_text(t)}", source=source)
        object.__setattr__(self, "takes", tuple(t))
        if ("mate" in self.takes) != (self.mate is not None):
            raise PartError(f"Socket {self.name}: a socket that takes \"mate\" names the housing that mates "
                            f"(takes=(\"mate\",), mate=\"JST_XH\"), and mate= goes with it only; got takes="
                            f"{value_text(self.takes)}, mate={value_text(self.mate)}", source=source)
        if self.mate is not None and not isinstance(self.mate, str):
            raise PartError(f"Socket {self.name}: mate is the mating housing's catalogue name, text "
                            f"(mate=\"JST_XH\"), got {value_text(self.mate)}", source=source)
        for what, example in (("poles", "poles=2"), ("per_pole", "per_pole=1")):
            v = getattr(self, what)
            if v is None and what == "poles":
                continue
            if isinstance(v, bool) or not isinstance(v, int) or v < 1:
                raise PartError(f"Socket {self.name}: {what} is a whole number over 0 ({example})"
                                f"{', or None: any count' if what == 'poles' else ''}; got {value_text(v)}",
                                source=source)
        if self.rating_source is not None and not isinstance(self.rating_source, Source):
            raise PartError(f"Socket {self.name}: rating_source is its rating's Source (aicad.cards.Source), or None: "
                            f"your source= text, got {value_text(self.rating_source)}", source=source)
        if self.rating is not None and self.rating_source is None:
            object.__setattr__(self, "rating_source", Source(
                self.source or "your own socket (no source given)", "given with Socket(...)", "typical",
                note="given with Socket(...)"))

    @property
    def part(self) -> str:
        return f'self.port("terminals", Datum.frame(...), hardware={self.name})'

    def holds(self, terminal, mm2: float | None) -> str | None:
        """None when this socket takes a cable end made with `terminal` (a `Terminal`, or None: a bare core) on a
        core of `mm2`; else a sentence naming the socket, the terminal, the section and the catalogue socket that
        does take it."""
        why = self._why(terminal, mm2)
        if why is None:
            return None
        other = next((s.name for s in sorted(SOCKETS.values(), key=lambda s: (s.pitch is None, s.pitch or 0))
                      if s.name != self.name and s._why(terminal, mm2) is None), None)
        fix = (f"catalogue socket {other} takes it" if other else "no catalogue socket takes it: use a socket of your "
               "own (Socket(...)) or another terminal")
        return f"{self.name} {why}; {fix}"

    def _why(self, terminal, mm2) -> str | None:
        name = "a bare core" if terminal is None else terminal.name
        if "mate" in self.takes:
            if terminal is not None and terminal.name == self.mate:
                return None if self.wire is None or mm2 is None or self.wire[0] - 1e-9 <= mm2 <= self.wire[1] + 1e-9 \
                    else f"clamps {self.wire[0]:.3g} to {self.wire[1]:.3g}mm², not {mm2:g}mm²"
            return f"takes only a {self.mate} housing, not {name} (crimp the cable with {self.mate})"
        ferrule = terminal is not None and terminal.name.startswith("FERRULE")
        if terminal is None:
            if "bare" not in self.takes:
                return f"takes a ferruled or ringed end, not {name}"
        elif ferrule:
            if "ferrule" not in self.takes:
                return f"takes no ferrule, not {name}"
            size = terminal.wire[0] if terminal.wire else None
            if self.ferrule_max is not None and size is not None and size > self.ferrule_max + 1e-9:
                return f"takes ferrules to {self.ferrule_max:g}mm², not {name} ({size:g}mm²)"
        elif "ring" not in self.takes:
            return f"takes {', '.join(self.takes)} ends, not {name}"
        check = mm2 if mm2 is not None else (terminal.wire[0] if terminal is not None and terminal.wire else None)
        if self.wire is not None and check is not None and not (self.wire[0] - 1e-9 <= check <= self.wire[1] + 1e-9):
            return f"clamps {self.wire[0]:.3g} to {self.wire[1]:.3g}mm², not {check:g}mm² ({name})"
        return None

    def extra(self) -> dict:
        out = {"what": self.what} if self.what else {}
        if self.rating is None:
            out["rating"] = "the device port's, not the block's (or unpublished)"
        else:
            at = "" if self.at is None else f" at {self.at:g}mm²"
            out["rating"] = f"{self.rating:g}A per contact{at} ({self.rating_source.title})"
        if self.wire is not None:
            out["wire"] = f"{self.wire[0]:.3g} to {self.wire[1]:.3g}mm²"
        out["takes"] = f"{self.mate} housing" if self.mate else ", ".join(self.takes)
        if self.poles is not None:
            out["poles"] = self.poles
        return out


def _socket(name, rating, volts, wire, takes, src, *, mate=None, pitch=None, poles=None, at=None, ferrule_max=None,
            what="") -> Socket:
    return Socket(name, rating, volts, wire, takes, mate, pitch, poles, 1, at, src, ferrule_max, what)


def _awg(high: int, low: int) -> tuple:
    return (awg_mm2(high), awg_mm2(low))


SOCKETS = {s.name: s for s in (
    _socket("KF301_508", 16, 300, _awg(22, 14), ("ferrule",), HQ_KF301, pitch=5.0, poles=2, ferrule_max=1.5,
            what="a KEFA KF301 5.0mm PCB screw terminal block (2 poles; 3 also made)"),
    _socket("BLOCKMASTER_508", 15, 300, _awg(30, 12), ("ferrule",), BLOCKMASTER, pitch=5.08, poles=2, ferrule_max=2.5,
            what="a BlockMaster 5.08mm pluggable screw terminal block"),
    _socket("DG381A_35", 10, 130, (0.2, 1.0), ("ferrule",), DEGSON, pitch=3.5, poles=2, ferrule_max=1.0,
            what="a Degson DG381A 3.5mm pluggable screw terminal block"),
    _socket("PT_25", 24, 800, (0.14, 4.0), ("ferrule",), PHOENIX_PT25, pitch=5.2, poles=1, at=2.5, ferrule_max=2.5,
            what="a Phoenix PT 2,5 push-in DIN-rail terminal (one pole)"),
    _socket("UT_25", 24, 1000, (0.14, 4.0), ("ferrule",), PHOENIX_UT25, pitch=5.2, poles=1, at=2.5, ferrule_max=2.5,
            what="a Phoenix UT 2,5 screw DIN-rail terminal (one pole)"),
    _socket("WAGO_221_413", 32, 450, (0.14, 4.0), ("bare", "ferrule"), WAGO_221, poles=3, ferrule_max=4.0,
            what="a WAGO 221-413 lever splice (three conductors)"),
    _socket("JST_XH_HEADER", 3, 250, cd.TERMINALS["JST_XH"].wire, ("mate",), cd.DIGIKEY_XH, mate="JST_XH", pitch=2.5,
            what="a JST XH 2.5mm header (boards' motor sockets)"),
    _socket("JST_VH_HEADER", 10, 250, cd.TERMINALS["JST_VH"].wire, ("mate",), JST_VH_HEADER_SRC, mate="JST_VH",
            pitch=3.96, at=round(awg_mm2(16), 3), what="a JST VH 3.96mm header (10A with AWG 16, standard type)"),
    _socket("JST_PH_HEADER", 2, 100, cd.TERMINALS["JST_PH"].wire, ("mate",), JST_PH_HEADER_SRC, mate="JST_PH",
            pitch=2.0, at=round(awg_mm2(24), 3), what="a JST PH 2.0mm header"),
    _socket("MINIFIT_JR_HEADER", 13, None, cd.TERMINALS["MINIFIT_JR"].wire, ("mate",), MINIFIT_HEADER_SRC,
            mate="MINIFIT_JR", pitch=4.2, at=round(awg_mm2(16), 3),
            what="a Molex Mini-Fit Jr. 4.2mm header (13A per circuit with HCS on AWG 16; no derating by circuit "
                 "count: PS-45750-001 not reached)"),
    _socket("MW_BARRIER", None, None, None, ("ring", "ferrule"), MW_LRS_BLOCK, poles=9,
            what="a Mean Well LRS-350's nine-position barrier strip (L, N, FG, 3 x -V, 3 x +V): the output is rated "
                 "at the port, the strip's own rating, pitch and wire range are not published"),
    _socket("BLOCK_508_DEVICE", None, None, None, ("ferrule",), LEADSHINE_BLOCK, pitch=5.08, ferrule_max=1.5,
            what="a stepper driver's 5.08mm screw terminal block (the DM556's): rated at the port; Task 3 fills the "
                 "poles and wire range from the drawing"),
)}


def socket(name: str = "KF301_508") -> Socket:
    key = name.strip().upper() if isinstance(name, str) else None
    if key not in SOCKETS:
        _refuse("Socket", name, ", ".join(SOCKETS) + " (aicad catalog socket)",
                'Socket(name="MY_BLOCK", rating=10.0, wire=(0.2, 1.5), takes=("ferrule",), pitch=5.08, poles=2, '
                'source="its datasheet") (rating amps per contact, wire the core sections it clamps in mm²)')
    return SOCKETS[key]


ITEMS = [*SOCKETS.values()]  # the catalog's (`all_items`)
globals().update(SOCKETS)
__all__ = ["SOCKETS", "Socket", "socket", *SOCKETS]
