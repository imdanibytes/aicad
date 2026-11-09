"""The device's side of a connection and the electrical parts' data (W3 spec §1, §4): a `Socket` is what a cable ends
at on a board, a supply or a driver (a screw terminal block, a pluggable block, a crimp header), with the current it is
rated for per contact, the core sections it clamps, and what it takes (ferrules to a size, or the one housing that
mates). Every value is the maker's with its `Source`; where a maker rates the device's port and not its block, the
socket's rating is None and the port's `Power` carries it (Decision 14).

The limit switches (`SwitchSpec`), mains supplies (`SupplySpec`), stepper drivers (`DriverSpec`) and spindle speed
controllers (`ControllerSpec`) follow (W3 Task 3). A row's values are plain numbers in mm, A, V, W, N and %; its
`origin` is the `Source` of the row, and `field_sources` names a different `Source` for a field whose value comes
from elsewhere (a reseller's body height, an IEC bound, a figure inferred from drawing callouts), so
`row.source_of(field)` answers for every number. A value no source gives is None ("not published") or, where it is
filled, its note begins "assumed:" or "inferred from callouts" or "read by eye".

Also from docs/superpowers/research/reports/Limit switches and homing.md and its notes (switches.md).

The numbers come from docs/superpowers/research/reports/Power and wiring ratings.md and its notes (power.md),
retrieved 2026-10-23, each source's URL below.

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass, field, fields
from typing import ClassVar

from aicad.cards._core import Source
from aicad.core.pins import Pin
from aicad.core.units import A, V, value_text
from aicad.errors import caller_source
from aicad.cables import catalogue as cd
from aicad.cables.catalogue import awg_mm2
from aicad.parts.data import PartError, _BoughtIn, _refuse
from aicad.parts.drive_data import pin_source  # W5 (drive_data never imports this module)

# --- sources --------------------------------------------------------------------------------------------------------

_PDF_NOTE = "read from the PDF on the user's server (the cloud box's network policy denies the maker host)"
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
WAGO_221_5 = Source("WAGO 221-415 lever splice (the 221 series: the 221-413's sheet)", "five conductor openings on "
                    "one face; 32A, 450V, 0.14 to 4mm² as the 221-413; about 30 x 19 x 8.5mm", "typical",
                    note="fab gaps 2026-11-07: the series' five-way splice; its ratings taken as the 221-413's (one "
                         "series, one clamp) and its size as the series' 6.2mm opening pitch: not fetched")
MW_LRS_BLOCK = Source("Mean Well LRS-350 spec sheet (2025-09-12), terminal strip", "nine positions: L, N, FG, three "
                      "-V and three +V", "maker", url="https://www.meanwell.com/Upload/PDF/LRS-350/LRS-350-SPEC.PDF",
                      note="the sheet gives no pitch, wire range or torque for the strip, and rates the output "
                           "(7.3A on the 48V model) at the supply's port: Decision 14. The strip's pitch and wire "
                           "range are None (not published); W3 Task 2 did not find an installation sheet that gives "
                           "them")
LEADSHINE_BLOCK = Source("Leadshine DM556 manual v1.0 (2009), connector P2", "P2 has six pins: +Vdc, GND, A+, A-, B+, "
                         "B-; 5.6A peak at the output (rated at the port, not the block)", "maker",
                         url="https://cdn.shopify.com/s/files/1/0250/8347/8109/files/DM556.pdf",
                         note="W3 Task 3 read the manual's text (WebFetch, text only): it names the pins but gives no "
                              "pitch, wire range or torque for the block (the PDF read on the user's server gives "
                              "none either): they stay unpublished")
MW_LRS50_BLOCK = Source("Mean Well LRS-50 spec sheet (2025-04-07), terminal strip", "five positions: 1 AC/L, 2 AC/N, "
                        "3 FG, 4 -V, 5 +V; pitch drawn 9.5 (8 on the lower pins)", "maker",
                        url="https://www.meanwell.com/Upload/PDF/LRS-50/LRS-50-SPEC.PDF",
                        note=_PDF_NOTE + "; no wire range or torque (the installation manual, not fetched); takes "
                                         "ring lugs and ferrules: assumed, as the LRS-350's strip")
MW_SPLIT_BLOCKS = Source("Mean Well RSP-500 (2025-09-26) and SE-600 (2024-09-30) spec sheets, terminal blocks",
                         "RSP-500: TB1 AC in 3 positions, TB2 DC out 6 (1-3 -V, 4-6 +V); SE-600: input 3, output 6 "
                         "(1-3 +V, 4-6 -V)", "maker",
                         url="https://www.meanwell.com/Upload/PDF/RSP-500/RSP-500-SPEC.PDF",
                         note=_PDF_NOTE + "; the SE-600's sheet is https://www.meanwell.com/Upload/PDF/SE-600/"
                                          "SE-600-SPEC.PDF; no wire range or torque; takes ring lugs and ferrules: "
                                          "assumed, as the LRS-350's strip")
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

    @property
    def phrases(self) -> tuple:
        """Whole phrases the catalogue's lookup finds it by (a bare "screw" stays the lead screws): a screw-clamp
        block's (its `what` says "screw"), so "screw terminal" and "screw terminal block" list those, never the crimp
        headers or the lever splice (fix 1's re-review, minor 2)."""
        if "screw" not in self.what.lower():
            return ()
        return ("screw terminal", "screw terminals", "screw terminal block", "screw terminal blocks")

    @property
    def device(self) -> bool:
        """True for a block that is part of a device (a supply's strip, a driver's block): the maker rates the port
        and publishes no wire range, so it is not one a cable's builder can choose instead."""
        return self.rating is None and self.wire is None

    def holds(self, terminal, mm2: float | None) -> str | None:
        """None when this socket takes a cable end made with `terminal` (a `Terminal`, its catalogue name, or None: a
        bare core) on a core of `mm2`; else a sentence naming the socket, the terminal, the section and the
        catalogue socket that does take it (never a device's own block: those are not chosen)."""
        if isinstance(terminal, str):
            terminal = _terminal(terminal)
        elif terminal is not None and not isinstance(terminal, cd.Terminal):
            raise PartError(f"holds: a terminal is a Terminal like TERMINALS[\"FERRULE_15\"], its catalogue name, or "
                            f"None for a bare core, got {value_text(terminal)}")
        if mm2 is not None and (isinstance(mm2, bool) or not isinstance(mm2, (int, float)) or not math.isfinite(mm2)
                                or mm2 <= 0):
            raise PartError(f"holds: mm2 is the core's section, a number over 0 (mm2=1.5), or None: unknown; got "
                            f"{value_text(mm2)}")
        why = self._why(terminal, mm2)
        if why is None:
            return None
        other = next((s.name for s in sorted(SOCKETS.values(), key=lambda s: (s.pitch is None, s.pitch or 0))
                      if s.name != self.name and not s.device and s._why(terminal, mm2) is None), None)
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
        form = None if terminal is None else terminal.form
        if terminal is None:
            if "bare" not in self.takes:
                return f"takes {self._ends()} ends, not {name}"
        elif form == "ferrule":
            if "ferrule" not in self.takes:
                return f"takes no ferrule, not {name}"
            size = terminal.wire[0] if terminal.wire else None
            if self.ferrule_max is not None and size is not None and size > self.ferrule_max + 1e-9:
                return f"takes ferrules to {self.ferrule_max:g}mm², not {name} ({size:g}mm²)"
        elif form == "ring":
            if "ring" not in self.takes:
                return f"takes {self._ends()} ends, not {name} (a ring lug)"
        else:
            return f"takes {self._ends()} ends, not {name} (a housing: {self._instead()})"
        check = mm2 if mm2 is not None else (terminal.wire[0] if terminal is not None and terminal.wire else None)
        if self.wire is not None and check is not None and not (self.wire[0] - 1e-9 <= check <= self.wire[1] + 1e-9):
            return f"clamps {self.wire[0]:.3g} to {self.wire[1]:.3g}mm², not {check:g}mm² ({name})"
        return None

    def _instead(self) -> str:
        """What to put on a core in place of a housing, from what this socket takes (fix 1's re-review, minor 1)."""
        crimp = [w for t, w in (("ferrule", "ferrule"), ("ring", "ring lug")) if t in self.takes]
        bare = "bare" in self.takes
        if crimp:
            return f"crimp a {' or '.join(crimp)} on the core instead" + (", or leave it bare" if bare else "")
        return "strip the core bare instead" if bare else f"crimp the cable with {self.mate}"

    def _ends(self) -> str:
        return ", ".join({"ring": "ring-lug", "mate": "housing"}.get(t, t) for t in self.takes)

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


def _terminal(name: str):
    from aicad.cables.catalogue import terminal

    return terminal(name)


def _socket(name, rating, volts, wire, takes, src, *, mate=None, pitch=None, poles=None, at=None, ferrule_max=None,
            what="") -> Socket:
    return Socket(name, rating, volts, wire, takes, mate, pitch, poles, 1, at, src, ferrule_max, what)


def _awg(high: int, low: int) -> tuple:
    return (awg_mm2(high), awg_mm2(low))


# fab gaps 2026-11-07: a device's own screw terminals, unpublished (a kit governor's, a PWM converter's)
DEVICE_SCREW = Source("a device's screw terminal", "takes a ferrule on each core (a screw clamp's usual practice); its "
                      "type, pitch and rating unpublished", "typical",
                      note="assumed: rated at the port, as the Mean Well strips are")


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
    _socket("WAGO_221_415", 32, 450, (0.14, 4.0), ("bare", "ferrule"), WAGO_221_5, poles=5, ferrule_max=4.0,
            what="a WAGO 221-415 lever splice (five conductors)"),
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
    _socket("DC_JACK_55_21", None, None, cd.TERMINALS["DC_PLUG_55_21"].wire, ("mate",), cd.DC_PLUG_TYPICAL,
            mate="DC_PLUG_55_21", poles=2, what="a 5.5 x 2.1mm DC barrel jack (the DC-007B): rated at the port"),
    _socket("DEVICE_BLOCK", None, None, None, ("ferrule",), DEVICE_SCREW,
            what="a device's screw terminal whose type, pitch and rating its maker does not publish: a ferrule on "
                 "each core, rated at the port"),
    _socket("MW_BARRIER", None, None, None, ("ring", "ferrule"), MW_LRS_BLOCK, poles=9,
            what="a Mean Well LRS-350's nine-position barrier strip (L, N, FG, 3 x -V, 3 x +V): the output is rated "
                 "at the port, the strip's own rating, pitch and wire range are not published"),
    _socket("MW_BARRIER_5", None, None, None, ("ring", "ferrule"), MW_LRS50_BLOCK, poles=5,
            what="a Mean Well LRS-50's five-position barrier strip (L, N, FG, -V, +V): the output is rated at the "
                 "port"),
    _socket("MW_BARRIER_3", None, None, None, ("ring", "ferrule"), MW_SPLIT_BLOCKS, poles=3,
            what="a Mean Well RSP-500's or SE-600's three-position AC input block (L, N, FG)"),
    _socket("MW_BARRIER_6", None, None, None, ("ring", "ferrule"), MW_SPLIT_BLOCKS, poles=6,
            what="a Mean Well RSP-500's or SE-600's six-position DC output block (3 x -V, 3 x +V): the output is rated "
                 "at the port"),
    _socket("BLOCK_508_DEVICE", None, None, None, ("ferrule",), LEADSHINE_BLOCK, pitch=5.08, poles=6, ferrule_max=1.5,
            what="a stepper driver's screw terminal block (the DM556's P2: +Vdc, GND, A+, A-, B+, B-): rated at the "
                 "port; its pitch (5.08, assumed by W3 Task 2) and wire range are not published in the manual's text"),
)}


def socket(name: str = "KF301_508") -> Socket:
    key = name.strip().upper() if isinstance(name, str) else None
    if key not in SOCKETS:
        _refuse("Socket", name, ", ".join(SOCKETS) + " (aicad catalog socket)",
                'Socket(name="MY_BLOCK", rating=10.0, wire=(0.2, 1.5), takes=("ferrule",), pitch=5.08, poles=2, '
                'source="its datasheet") (rating amps per contact, wire the core sections it clamps in mm²)')
    return SOCKETS[key]


# --- the W3 Task 3 rows: switches, supplies, drivers, speed controllers -----------------------------------------------

_DAY = "retrieved 2026-10-23"


def _num_ok(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _check(owner: str, name: str, what: str, value, example: str, *, pair: bool = False, zero: bool = False,
           source=None) -> None:
    """A number over 0 (or 0 and up with `zero`), or with `pair` a (low, high) pair of them, or None: not published."""
    if value is None:
        return
    items = value if pair else (value,)
    ok = (not pair or (isinstance(value, (tuple, list)) and len(value) == 2)) and all(
        _num_ok(v) and (v >= 0 if zero else v > 0) for v in items)
    if ok and pair and value[0] > value[1]:
        ok = False
    if not ok:
        raise PartError(f"{owner} {name}: {what} is {'a (low, high) pair of ' if pair else 'a number '}"
                        f"{'at least' if zero else 'over'} 0 ({example}), or None: not published; got "
                        f"{value_text(value)}", source=source)


def _shape(owner: str, name: str, what: str, value, example: str, n: int, *, gaps: bool = False, source=None) -> None:
    """A tuple of `n` numbers over 0 (None for a gap with `gaps`), or None: not published."""
    if value is None:
        return
    ok = isinstance(value, (tuple, list)) and len(value) == n and all(
        (gaps and v is None) or (_num_ok(v) and v > 0) for v in value)
    if not ok:
        raise PartError(f"{owner} {name}: {what} is {n} numbers over 0 ({example})"
                        f"{', None where not published' if gaps else ''}, or None: not published; got "
                        f"{value_text(value)}", source=source)


@dataclass(frozen=True, repr=False)
class _ElecSpec(_BoughtIn):
    """What the four electrical specs share: `origin` (the row's `Source`, None for your own) and `field_sources`
    (a field's own `Source` where it differs); `source_of(field)` answers for any field, your own's from `source=`."""

    def source_of(self, field_name: str) -> Source:
        own = self.field_sources.get(field_name) or self.origin
        if own is not None:
            return own
        return Source(self.source or "your own (no source given)", f"{field_name} given with "
                      f"{type(self).__name__}(...)",
                      "typical", note="given by the author")

    def numbers(self) -> list[str]:
        """The fields holding a number or a pair of them (each one has a `source_of`)."""
        out = []
        for f in fields(self):
            v = getattr(self, f.name)
            if _num_ok(v) or (isinstance(v, tuple) and v and all(_num_ok(x) or x is None for x in v)
                              and any(_num_ok(x) for x in v)):
                out.append(f.name)
            elif isinstance(v, tuple) and v and all(isinstance(x, tuple) for x in v):
                out.append(f.name)
        return out

    def _base_checks(self, owner: str, source) -> None:
        if not isinstance(self.name, str) or not self.name.strip():
            raise PartError(f"a {owner}'s name is its catalogue name, text (name=\"MY_{owner.upper()}\"), got "
                            f"{value_text(self.name)}", source=source)
        if not isinstance(self.source, str):
            raise PartError(f"{owner} {self.name}: source is your text naming where its values come from "
                            f"(source=\"its datasheet\"), got {value_text(self.source)}", source=source)
        if not isinstance(self.field_sources, dict) or not all(
                isinstance(k, str) and isinstance(v, Source) for k, v in self.field_sources.items()):
            raise PartError(f"{owner} {self.name}: field_sources is a dict of a field's name to its Source "
                            f"(aicad.cards.Source), {{\"op\": Source(...)}}; got {value_text(self.field_sources)}",
                            source=source)
        object.__setattr__(self, "field_sources", dict(self.field_sources))  # never the caller's own dict
        if self.origin is not None and not isinstance(self.origin, Source):
            raise PartError(f"{owner} {self.name}: origin is the row's Source (aicad.cards.Source), or None: your "
                            f"source= text; got {value_text(self.origin)}", source=source)


# --- sources ----------------------------------------------------------------------------------------------------------

_PDF = ("read from the PDF on the user's server (the cloud box's network policy denies the maker host)")


def _mw_curve(series, date, where) -> Source:
    """A Mean Well family's derating curve, read from its SPEC sheet's page 3 (page 2 for the SE-600)."""
    return Source(f"Mean Well {series} datasheet ({date})", where, "maker",
                  url=f"https://www.meanwell.com/Upload/PDF/{series}/{series}-SPEC.PDF", note=_PDF)


OMRON_SS = Source("Omron SS subminiature basic switches (en-ss)", "operating characteristics at 0.49N; positions from "
                  "the mounting-hole centre", "maker", url="https://omronfs.omron.com/en_US/ecb/products/pdf/en-ss.pdf",
                  note=f"{_DAY}; text extraction: the body's 19.8 x 6.4 is a drawing callout, unlabelled; general "
                       f"tolerance +/-0.4mm on every dimension")
OMRON_D2F = Source("Omron D2F ultra-subminiature basic switches (en-d2f)", "operating characteristics, A direction",
                   "maker", url="https://omronfs.omron.com/en_US/ecb/products/pdf/en-d2f.pdf", note=_DAY)
TME_D2F = Source("TME, Omron D2F-L (reseller)", "12.8 x 5.8 x 6mm", "typical",
                 url="https://www.tme.eu/lu/en/details/d2f-l/microswitches-snap-action/omron-electronic-components/",
                 note="assumed: the body's height 6mm is a reseller's figure, Omron's text gives none; the same page "
                      "gives 1.47N for the D2F-L's force, against the datasheet's 0.78N (the datasheet is kept)")
OMRON_V = Source("Omron V general-purpose basic switches (en-v)", "operating characteristics, 15A #187 models", "maker",
                 url="https://omronfs.omron.com/en_US/ecb/products/pdf/en-v.pdf",
                 note=f"{_DAY}; the body 27.8 x 10.3 x 15.9 are drawing callouts, unlabelled in the extraction "
                      "(assumed: the familiar V outline); V-153's OP is 15.2 +2.6/-3.2: op_tol takes the larger, 3.2")
OMRON_D2HW = Source("Omron D2HW sealed ultra-subminiature switches (en-d2hw)", "operating characteristics without "
                    "posts; IP67", "maker", url="https://omronfs.omron.com/en_US/ecb/products/pdf/en-d2hw.pdf",
                    note=f"{_DAY}; one table gives the AC rating as 100VAC, another 125VAC (125 kept)")
OMRON_FAQ_STROKE = Source("Omron (Aratas) FAQ E20006", "a lever's stroke is (FP-OP) + OT", "maker",
                          url="https://www.aratas.com/us-en/faq/switches/FAQE20006")  # pretravel = fp - op
OMRON_E2E = Source("Omron E2E-X4MD1 (M8, unshielded)", "Sn 4mm +/-10%, set 0 to 3.2mm, differential 15% max, "
                   "10 to 30VDC, "
                   "2-wire NO, leakage 0.8mA, residual 3V", "maker",
                   url="https://www.fa.omron.co.jp/product/item/E2E-X4MD1_5M/en/pdf/", note=_DAY)
PHIPPS_LJ12 = Source("Phipps Electronics LJ12A3-4 series (reseller)", "M12x1x60, Sn 4mm, set 0 to 3.2mm, 6 to 36VDC, "
                     "300mA, 500Hz, NPN", "typical",
                     url="https://phippselectronics.com/support/lj12a3-4-proximity-sensor-series",
                     note="a reseller: no maker datasheet located; length 60 (Phipps, Iduino) against PiShop's 64; "
                          "hysteresis and repeatability unpublished")
OMRON_E2E_HYST = Source(OMRON_E2E.title, "differential 15% max of the sensing distance", "maker", url=OMRON_E2E.url,
                        note="derived: 15% x Sn 4mm = 0.6mm")
IEC_INDUCTIVE = Source("Pepperl+Fuchs glossary, citing EN/IEC 60947-5-2", "0 < Sa <= 0.81*Sn, hysteresis <= 0.2*Sr, "
                       "repeat accuracy <= 0.1*Sr", "standard", url="https://pepperl-fuchs.com/usa/en/39764.htm",
                       note="the bound where a seller publishes nothing: assumed: the part meets it at its limit")
IFM_FACTORS = Source("ifm K-plus correction factors and Pepperl+Fuchs reduction factors", "aluminium 0.4, copper "
                     "0.3, brass 0.4 (P+F; ifm 0.5), stainless 0.7 (ifm; P+F 0.85), steel 1", "maker",
                     url="https://www.ifm.com/gb/en/shared/technologies/kplus/one-sensing-range-for-all-metals",
                     note="where ifm and P+F differ the lower is kept; neither is the part's own maker")
OMRON_EESX = Source("Omron EE-SX670 to 674 (Farnell copy)", "5mm slot, 5 to 24VDC, NPN 100mA, differential 0.025mm, "
                    "object at least 2 x 0.8mm", "maker", url="https://www.farnell.com/datasheets/1830797.pdf",
                    note=f"{_DAY}; its two 3.2mm holes' pitch is not legible in the extraction")
VISHAY_TCST = Source("Vishay TCST2103", "gap 3.1mm, aperture 1mm, body 24.5 x 6.3 x 10.8, IF 60mA", "maker",
                     url="https://wwwlegacy.vishay.com/docs/81147/tcst2103.pdf", note=_DAY)

MW_LRS350 = Source("Mean Well LRS-350 spec sheet (2025-09-12)", "model table, overload, inrush, input current, outline",
                   "maker", url="https://www.meanwell.com/Upload/PDF/LRS-350/LRS-350-SPEC.PDF",
                   note=f"{_DAY}; the outline 215 x 115 x 30 is the p2 table and the p4 drawing (case 207A, +/-1); the "
                        f"derating curve is MW_LRS350_CURVE's")
MW_LRS350_HOLES = Source("Mean Well LRS-350 datasheet (2025-09-12)", "p4 drawing: bottom 4 x M4, L = 3, at x = 32.5 "
                         "and 182.5 from the terminal end (150 apart), rows 32.5 and 82.5 across the 115 width (50 "
                         "apart); both long sides 4 x M4 in total, L = 5, at x = 32.5 and 182.5, 12.5 up from the base "
                         "(no row field for the sides)", "maker", url=MW_LRS350.url, note=_PDF)
MW_LRS350_CURVE = _mw_curve("LRS-350", "2025-09-12", "p3 derating curve: (-25C, 100%) to (50C, 100%) to (70C, 60%); the "
                            "50C knee is on a labelled tick, 60% at 70C read by eye. Low line (no row field): (90VAC, "
                            "80%) to (100VAC, 100%), 100% to 264VAC, read by eye")
MW_LRS350_MODE = Source(MW_LRS350.title, "protection: hiccup mode, auto-recovery (the family's table)", "maker",
                        url=MW_LRS350.url,
                        note="one fetch of the 48V column read 'shut down and latch off, re-power to recover' (unsure "
                             "whether a real split or a column misread): the family's 'hiccup' is kept")
MW_PEAK = Source(MW_LRS350.title, "note 7: 150% peak load capability for up to 1 second, 12 to 48V", "maker",
                 url=MW_LRS350.url)
MW_LRS600 = Source("Mean Well LRS-600 spec sheet (2025-09-12)", "model table", "maker",
                   url="https://www.meanwell.com/Upload/PDF/LRS-600/LRS-600-SPEC.PDF",
                        note=f"{_DAY}; fan on at RTH3 >= 50C, off at <= 40C; note 9: 4 minutes' cool-down before restart "
                        "after a protection; outline 225 x 124 x 41 (p2, p4, case 292)")
MW_LRS600_HOLES = _mw_curve("LRS-600", "2025-09-12", "p4 drawing: bottom 4 x M4, L = 3, at x = 33.5 and 183.5 (150 "
                            "apart), rows 37.5 and 87.5 from one long edge (50 apart); sides 8 x M4 (4 per side), L = "
                            "6, at x = 26.7 and 186.7 (160 apart), rows 13 and 31 up (no row field for the sides)")
MW_LRS600_CURVE = _mw_curve("LRS-600", "2025-09-12", "p3 derating curve, the 24V and 48V models: (-20C, 100%) to (45C, "
                            "100%) to (65C, 60%), knees and the 60% level on dashed guide lines (the 5V model's knee "
                            "is at 40C). Low line (no row field): (90VAC, 80%) to (100VAC, 100%), read by eye")
MW_LRS600_MODE = Source(MW_LRS600.title, "OVER LOAD: 'Constant current limiting, unit will shutdown after 3 sec. "
                        "re-power "
                        "on to recover'; OVER VOLTAGE and OVER TEMPERATURE: 'Shut down o/p voltage, re-power on to "
                        "recover'", "maker", url=MW_LRS600.url,
                        note=f"{_DAY}, by WebFetch of the sheet's text (its summary, whose assignment of the "
                             "second and "
                             "third recovery lines to over-voltage and over-temperature is by order); note 9: about 4 "
                             "minutes' cool-down before restart. 'shutdown' here means the output latches off")
MW_LRS600_AC = Source(MW_LRS600.title, "AC current (typ.) 12A/115VAC, 7.5A/230VAC", "maker", url=MW_LRS600.url,
                      note="the research flagged a column ambiguity in the extraction (the 24V and 48V columns share "
                           "the figures); both rows carry the same pair")
MW_RSP500_MODE = Source("Mean Well RSP-500 spec sheet (2025-09-26)", "protection: constant current limiting", "maker",
                        url="https://www.meanwell.com/Upload/PDF/RSP-500/RSP-500-SPEC.PDF",
                        note="the sheet's table (the research); FAQ Q9 only recommends this kind for motor loads")
MW_RSP500 = Source("Mean Well RSP-500 spec sheet (2025-09-26)", "model table", "maker",
                   url="https://www.meanwell.com/Upload/PDF/RSP-500/RSP-500-SPEC.PDF",
                   note=f"{_DAY}; outline 230 x 127 x 40.5 (p2, p3, case 226A, +/-1)")
MW_RSP500_HOLES = _mw_curve("RSP-500", "2025-09-26", "p3 drawing: bottom 5 x M4, L = 4: corners at x = 39.3 and 199 "
                            "(159.7 apart), 19 and 108 from one long edge (89 apart); the fifth at x = 88, 69 from "
                            "that edge (no row field for it); sides 4 x M4 per side, L = 5, at x = 40 and 210 (170 "
                            "apart), rows 12.5 and 30.5 up")
MW_RSP500_CURVE = _mw_curve("RSP-500", "2025-09-26", "p3 derating curve: (-30C, 100%) to (50C, 100%) to (70C, 50%); 50% "
                            "at 70C read by eye. Low line (no row field): (85VAC, 80%) to (100VAC, 100%), read by eye")
MW_SE600 = Source("Mean Well SE-600 spec sheet (2024-09-30)", "model table", "maker",
                  url="https://www.meanwell.com/Upload/PDF/SE-600/SE-600-SPEC.PDF",
                  note=f"{_DAY}; outline 247 x 127 x 63.5 (p1, p2, case 926A); the terminal blocks stand 14 proud at "
                       f"the input end and 17 at the output end")
MW_SE600_HOLES = _mw_curve("SE-600", "2024-09-30", "p2 drawing: none in the base; each long side 4 x M3, L = 4, on "
                           "lines 11 and 231 from the input end (220 apart), rows 30 and 50 from one face edge (20 "
                           "apart; the two side views are drawn mirrored); base_thread counts one side's four")
MW_SE600_CURVE = _mw_curve("SE-600", "2024-09-30", "p2 derating curve: (-20C, 100%) to (40C, 100%) to (60C, 60%); 60% "
                           "at 60C read by eye. Low line (no row field, switch-selected 115/230): the others about "
                           "92% at 90 (180)VAC to 100% at 100 (200)VAC; the 5V 80% to 100%, read by eye")
MW_LRS50 = Source("Mean Well LRS-50 spec sheet (2025-04-07)", "model table: 12V 4.2A, 24V 2.2A; 110 to 150% overload, "
                  "99 x 82 x 30mm, 2-M3, -30 to +70C", "maker",
                  url="https://www.meanwell.com/Upload/PDF/LRS-50/LRS-50-SPEC.PDF",
                  note=f"{_DAY}; inrush is 45A at 230VAC cold start; outline 99 x 82 x 30 (p2, p4, case 239A)")
MW_LRS50_HOLES = _mw_curve("LRS-50", "2025-04-07", "p4 drawing: bottom 2 x M3, L = 3.0, at x = 20.5 and 75.5 (55 "
                           "apart), 40.5 from one long edge (one row: no row field for the pair), and a 3.5mm hole "
                           "4.5 from the terminal end near the far edge; side 2 x M3, L = 5, at x = 10 and 84 (74 "
                           "apart), 15 up, and a 3.5mm hole 6.5 from the end")
MW_LRS50_CURVE = _mw_curve("LRS-50", "2025-04-07", "p3 derating curve at 230VAC: (-30C, 100%) to (50C, 100%) to (70C, "
                           "60%), knees read by eye on ticks. At 100VAC only (no row field): (-30C, 75%) to (-25C, "
                           "100%), the 5V model's knee at 40C. Low line: (85VAC, 80%) to (100VAC, 100%), read by eye")
MW_LRS50_MODE = Source(MW_LRS50.title, "OVER LOAD: 'Protection type : Hiccup mode, recovers automatically after fault "
                       "condition is removed'; OVER VOLTAGE: 'Shut down o/p voltage, re-power on to recover'", "maker",
                       url=MW_LRS50.url, note=f"{_DAY}, by WebFetch of the sheet's text")
MW_FAQ_MOTOR = Source("Mean Well FAQ Q9 (motor loads)", "use supplies with constant current limiting protection",
                      "maker", url="https://www.meanwell.com/es/qa.aspx?c=10")

DM556_MANUAL = Source("Leadshine DM556 manual v1.0 (2009)", "supply 20/36/45VDC min/typ/max in the table, '+20 ~ "
                      "+50VDC' in the text; 0.5 to 5.6A peak, 4.0A RMS; about 280g; the supply may be 'typically "
                      "50%-70% of motor current'", "maker",
                      url="https://cdn.shopify.com/s/files/1/0250/8347/8109/files/DM556.pdf",
                      note=f"{_DAY}; the 45V of the table is kept (its text's 50V noted); the outline and holes are "
                           "DM556_OUTLINE's")
DM556_OUTLINE = Source("Leadshine DM556 datasheet (manual V1.0; file date not recorded)", "p3, Figure 1: 118 x 75.5 x "
                       "34 (118 over the side ears); base 4 x 3.5mm, 112 apart lengthwise, rows 25.3 and 47.8 from "
                       "one long edge (22.5 apart); side mounting (recommended): open slots 4.5 wide in the end ears, "
                       "9.25 from the top face, 112 apart (no row field for the slots)", "maker",
                       url="https://cdn.shopify.com/s/files/1/0250/8347/8109/files/DM556.pdf", note=_PDF)
DM556T_OUTLINE = Source("StepperOnline DM556T datasheet (manual; file date not recorded)", "p4, Figure 1 and section "
                        "2.3: the same drawing as the DM556: 118 x 75.5 x 34, base 4 x 3.5mm, 112 apart, rows 25.3 "
                        "and 47.8 (22.5 apart); side slots 4.5 wide, 9.25 from the top face, 112 apart", "maker",
                        url="https://forum.linuxcnc.org/media/kunena/attachments/25467/DM556T.pdf",
                        note=_PDF + "; a LinuxCNC forum mirror of the maker's manual")
DM542T_OUTLINE = Source("StepperOnline DM542T datasheet (manual; file date not recorded)", "p4, Figure 1: 118 x 75.5 "
                        "x 25.5 as drawn; base holes as the DM556 (4 x 3.5mm, 112 apart, rows 25.3 and 47.8); side "
                        "slots 4.5 wide, 14 up from the base face, 112 apart", "maker",
                        url="https://www.stepperonline.co.uk/download/DM542T.pdf",
                        note=_PDF + "; caution: the height 25.5 is lower than the DM556's 34, as drawn: check it "
                                    "against a unit before the bay depends on it")
DM556T_MANUAL = Source("StepperOnline DM556T manual (2017, robu.in copy)", "20 to 50VDC (24 to 48 typical), 1.8 to "
                       "5.6A peak, 4.0A RMS, about 300g, operating 0 to 50C", "maker",
                       url="https://aws.robu.in/wp-content/uploads/2021/12/DM556T.pdf",
                       note=f"{_DAY}; same 50 to 70% supply rule; outline and holes are DM556T_OUTLINE's")
DM542T_LISTING = Source("Ozrobotics listing sidebar (StepperOnline DM542T; the page now 404s)", "DM542T 1.0 to 4.5A "
                        "18 to 50VDC", "typical", url="https://www.ozrobotics.com/",
                        note="a reseller's sidebar seen in the research; assumed: the figures are StepperOnline's "
                             "DM542T, not Leadshine's DM542; the URL is the shop's front "
                             "page (the product page is gone)")
GECKO_SHARE = Source("Geckodrive G201X manual rev 5 (2010-09-13), logosfoundation.org copy", "'maximum supply current "
                     "is 67% of the motor's rated phase current'", "maker",
                     url="https://www.logosfoundation.org/instrum_gwr/bug/datasheets/G201X_Motor_Drive.pdf",
                     note="Leadshine's own rule for unregulated supplies is 50 to 70% of motor current (DM556 manual): "
                          "Gecko's 0.67 is the steady ceiling taken for every driver")
VXB_GOVERNOR = Source("VXB 0-100V DC PWM power supply for a 500W brushed spindle (reseller)", "110 to 240VAC in; "
                      "0 to 100V DC, up to 6A out; manual potentiometer or MACH3 0-10V input; soft-start PWM",
                      "typical", url="https://vxb.com/products/0-to-100v-dc-pwm-power-supply-for-500w-brushed-spi",
                      note="a reseller of an unbranded kit; no size is published")
GOVERNOR_SIZE = Source("Motion Dynamics, 10-50V 60A PWM motor speed controller (reseller)", "cased 145/125 x 91 x "
                       "41mm, PCB 122 x 87 x 32mm, 0.38kg", "typical",
                       url="https://www.motiondynamics.com.au/dc-10-50-v-60-a-pwm-motor-speed-controller.html",
                       note="assumed: no size is published for the kit governor; the cased generic PWM board's "
                            "145 x 91 x 41 (a kit box from listing photos is not a basis)")
GOVERNOR_AC = Source("the kit governor's mains input current", "10.2A at 115V, 5.1A at 230V at its 600W (100V x "
                     "6A)", "typical", url=VXB_GOVERNOR.url,
                     note="assumed (W4): none is published; its 600W rated output over 0.85 efficiency and a 0.6 "
                          "power factor (a capacitor-input rectifier's, uncorrected): 1176VA, the 600W the listing's (url). Measure yours")
PWM_GOTRONIK = Source("Gotronik, PWM motor speed controller 10-50V 60A (reseller)", "10 to 50V, rated 40A, maximum "
                      "(momentary) 60A, 15kHz, 122 x 87 x 32mm", "typical",
                      url="https://www.gotronik.pl/modul-sterownika-pwm-regulator-predkosci-silnika-dc-10-50v-60a-"
                          "3000w-kartapdf-10701.html",
                      note="Motion Dynamics says 'up to 60A continuous': the lower, Gotronik's 40A rated, is kept; "
                           "the control is a potentiometer only (no listing shows an external input); cased "
                           "145 x 91 x 41 is Motion Dynamics'")

_FIELD_PAIRS = {  # a SwitchSpec's numbers: example for a refusal
    "op": "op=8.8", "op_tol": "op_tol=0.8", "ot": "ot=1.0", "md": "md=1.0", "fp": "fp=13.6", "pt": "pt=1.6",
    "of": "of=0.49", "sn": "sn=4.0", "sa": "sa=3.2", "hysteresis": "hysteresis=0.6", "length": "length=60",
    "gap": "gap=5.0", "aperture": "aperture=1.0", "differential": "differential=0.025", "hole_d": "hole_d=2.35",
    "hole_pitch": "hole_pitch=9.5", "residual": "residual=3.0", "max_amps": "max_amps=0.3",
}
_FAMILIES = ("lever", "plunger", "inductive", "slot")
_FAMILY_PHRASES = {"inductive": ("inductive sensor", "inductive sensors", "proximity sensor", "proximity sensors",
                                 "inductive endstop", "inductive endstops"),
                   "slot": ("optical endstop", "optical endstops", "slot sensor", "slot sensors", "optical sensor",
                            "optical sensors")}
_FORMS = ("contact", "npn", "pnp", "two_wire", "logic", "pwm", "analog")


@dataclass(frozen=True, repr=False)
class SwitchSpec(_ElecSpec):
    """A limit switch or homing sensor as a catalogue row (W3 spec §1, Decision 18). `family` is "lever", "plunger",
    "inductive" or "slot". A lever or plunger has the positions Omron gives, in mm from the mounting-hole centre along
    the stroke: `op` the operating position and its `op_tol` (+/-), `ot` the overtravel (min), `md` the movement
    differential (max), `fp` the free position (max; or `pt`, the pretravel, which gives `fp = op + pt`), `of` the
    operating force (N max). An inductive sensor has `sn` and `sa` (assured, 0.81*sn where unpublished), its
    `hysteresis`, the `factors` by target material ((material, factor) pairs), `supply` (low, high volts), `form`
    ("npn", "two_wire"...), `residual` volts and `max_amps`; a slot sensor its `gap`, `aperture` and `differential`.
    `ac` and `dc` are the contact ratings as (volts, amps) pairs (`dc_note` says why there is none). `body` is
    (length, width, height) or None; `hole_d` and `hole_pitch` the mounting holes. Checked at your line."""

    kind: ClassVar[str] = "limit_switch"
    aliases: ClassVar[tuple[str, ...]] = ("limit switch", "limit switches", "endstop", "endstops", "end stop",
                                          "end stops", "microswitch", "microswitches", "micro switch",
                                          "micro switches", "proximity sensor", "inductive sensor", "optical endstop",
                                          "homing sensor", "sensor", "sensors")

    name: str
    family: str
    actuator: str = ""
    op: float | None = None
    op_tol: float | None = None
    ot: float | None = None
    md: float | None = None
    fp: float | None = None
    pt: float | None = None
    of: float | None = None
    ac: tuple = ()
    dc: tuple = ()
    dc_note: str = ""
    ip: str = ""
    body: tuple | None = None
    hole_d: float | None = None
    hole_pitch: float | None = None
    fixing: str = ""
    sn: float | None = None
    sa: float | None = None
    hysteresis: float | None = None
    factors: tuple = ()
    thread: str = ""
    length: float | None = None
    supply: tuple | None = None
    form: str = "contact"
    residual: float | None = None
    max_amps: float | None = None
    gap: float | None = None
    aperture: float | None = None
    differential: float | None = None
    contact: str = ""
    what: str = ""
    origin: Source | None = None
    field_sources: dict = field(default_factory=dict, compare=False)
    source: str = field(default="", compare=False)

    def __post_init__(self):
        src = caller_source()
        self._base_checks("SwitchSpec", src)
        if self.family not in _FAMILIES:
            raise PartError(f"SwitchSpec {self.name}: family is one of {', '.join(_FAMILIES)} (family=\"lever\"), got "
                            f"{value_text(self.family)}", source=src)
        for what, example in _FIELD_PAIRS.items():
            _check("SwitchSpec", self.name, what, getattr(self, what), example, zero=what in ("op_tol", "residual"),
                   source=src)
            if getattr(self, what) is not None:
                object.__setattr__(self, what, float(getattr(self, what)))
        _check("SwitchSpec", self.name, "supply", self.supply, "supply=(6, 36)", pair=True, source=src)
        if self.form not in _FORMS:
            raise PartError(f"SwitchSpec {self.name}: form is how its output behaves, one of {', '.join(_FORMS)} "
                            f"(form=\"contact\"), got {value_text(self.form)}", source=src)
        for what in ("ac", "dc"):
            v = getattr(self, what)
            if not (isinstance(v, tuple) and all(isinstance(r, tuple) and len(r) == 2 and _num_ok(r[0])
                                                 and _num_ok(r[1])
                                                 and r[0] > 0 and r[1] > 0 for r in v)):
                raise PartError(f"SwitchSpec {self.name}: {what} is the contact rating as (volts, amps) pairs, "
                                f"{what}=((125, 5.0), (250, 3.0)), or () when the maker gives none (then say why in "
                                f"dc_note=); got {value_text(v)}", source=src)
        if self.body is not None and not (isinstance(self.body, tuple) and len(self.body) == 3 and all(
                b is None or (_num_ok(b) and b > 0) for b in self.body)):
            raise PartError(f"SwitchSpec {self.name}: body is (length, width, height) in mm, None where not "
                            f"published (body=(19.8, 6.4, None)); got {value_text(self.body)}", source=src)
        if not (isinstance(self.factors, tuple) and all(isinstance(f, tuple) and len(f) == 2 and isinstance(f[0], str)
                                                        and _num_ok(f[1]) and f[1] > 0 for f in self.factors)):
            raise PartError(f"SwitchSpec {self.name}: factors is the target material's reduction factors, "
                            f"factors=((\"aluminium\", 0.4), (\"steel\", 1.0)); got {value_text(self.factors)}",
                            source=src)
        if self.fp is None and self.pt is not None and self.op is not None:
            object.__setattr__(self, "fp", round(self.op + self.pt, 6))
        elif self.fp is not None and self.pt is not None and self.op is not None and abs(
                self.fp - (self.op + self.pt)) > 1e-6:
            raise PartError(f"SwitchSpec {self.name}: fp= {self.fp:g} and pt= {self.pt:g} disagree (fp = op + pt = "
                            f"{self.op + self.pt:g}): give one of them", source=src)
        if self.family in ("lever", "plunger") and self.fp is not None and self.op is not None and self.fp <= self.op:
            raise PartError(f"SwitchSpec {self.name}: fp= {self.fp:g}, the free position, is past op= {self.op:g}, "
                            f"the operating position (the pretravel fp - op is over 0): positions are mm from the "
                            f"mounting-hole centre, fp greater than op", source=src)
        if (self.family in ("lever", "plunger") and None not in (self.fp, self.op, self.op_tol)
                and self.fp - self.op <= self.op_tol + 1e-9):  # fix 2's re-review n2: a window from below zero
            raise PartError(f"SwitchSpec {self.name}: its pretravel fp - op = {self.fp - self.op:g} is within op_tol= "
                            f"{self.op_tol:g}, so it could operate at or before its free position (op_window's low "
                            f"end {self.fp - self.op - self.op_tol:g}): check fp= (or pt=), op= and op_tol= against "
                            f"its drawing", source=src)
        if self.family in ("inductive", "slot") and self.form == "contact":
            raise PartError(f"SwitchSpec {self.name}: a {self.family} sensor's form= is its output, one of "
                            f"{', '.join(f for f in _FORMS if f != 'contact')} (form=\"npn\"), not \"contact\"",
                            source=src)
        if self.sn is not None and self.sa is not None and self.sa > self.sn:
            raise PartError(f"SwitchSpec {self.name}: sa= {self.sa:g}, the assured sensing distance, is at most sn= "
                            f"{self.sn:g} (IEC 60947-5-2: 0.81 x sn); sn=4.0, sa=3.2", source=src)
        need = {"lever": ("op", "op_tol", "ot", "md", "fp"), "plunger": ("op", "op_tol", "ot", "md", "fp"),
                "inductive": ("sn", "supply"), "slot": ("gap",)}[self.family]
        lacking = [n for n in need if getattr(self, n) is None]
        if lacking:
            raise PartError(f"SwitchSpec {self.name}: a {self.family} switch needs {', '.join(need)}; missing "
                            f"{', '.join(lacking)} (e.g. SwitchSpec(name=\"MY_SWITCH\", family=\"lever\", op=8.8, "
                            f"op_tol=0.8, ot=1.0, md=1.0, fp=13.6, source=\"its datasheet\"))", source=src)
        if self.family == "inductive" and self.sa is None and self.sn is not None:
            object.__setattr__(self, "sa", round(0.81 * self.sn, 6))
            self.field_sources.setdefault("sa", IEC_INDUCTIVE)  # a copy (see _base_checks)

    @property
    def part(self) -> str:  # a normally-open-only sensor takes wiring="no": the call as given builds
        return f'LimitSwitch("{self.name}"{", wiring=\"no\"" if self.contact == "NO" else ""})'

    @property
    def pretravel(self) -> float | None:
        """FP less OP (Omron's FAQ E20006), None for a sensor or a row without `fp`."""
        return None if self.fp is None or self.op is None else round(self.fp - self.op, 6)

    def op_window(self) -> tuple:
        """The depressions of the actuator, from its free position, between which the switch may operate:
        (`fp - op - op_tol`, `fp - op + op_tol`) in mm (Decision 26). A row without `fp` refuses, naming it."""
        if self.fp is None or self.op is None or self.op_tol is None:
            raise PartError(f"SwitchSpec {self.name}: op_window needs op, op_tol and fp (the free position): give "
                            f"fp= (or pt=) on SwitchSpec(...)", source=caller_source())
        return (round(self.fp - self.op - self.op_tol, 6), round(self.fp - self.op + self.op_tol, 6))

    @property
    def phrases(self) -> tuple:
        """Found whole by `catalog.lookup`, and ranked first for it: its name as a plan or a shop may spell it, a
        wiring code's slash ("LJ12A3-4-Z/BX": a letter code, a slash, a letter code; never "ss/5gl"), and its family's
        phrases ("inductive sensor" lists the inductive rows before the levers; fix 2's re-review n5, n6)."""
        head, _, tail = self.name.lower().rpartition("-")
        out = [f"{head}/{tail}"] if head and tail.isalpha() and head.rpartition("-")[2].isalpha() else []
        return (*out, *_FAMILY_PHRASES.get(self.family, ()))

    @property
    def case(self) -> str:
        """A lever's or plunger's case: its top over the holes' axis and that height's basis (`case_top`: the
        maker's, or assumed and why); "" for a sensor."""
        if self.family not in ("lever", "plunger") or self.op is None or self.ot is None:
            return ""
        top, _, src = case_top(self)
        basis = src.note if src.note.startswith("assumed") else f"{src.title}: {src.where}"
        return f"its top {top:g}mm over the holes' axis ({basis})"

    @property
    def post(self) -> str:
        """The post its family locates by in place of a second hole (the D2HW's -C), "" for none."""
        post = case_post(self) if self.family in ("lever", "plunger") else None
        if post is None:
            return ""
        return (f"one {self.hole_d:g}mm hole for its screw and a {post[0]:g}mm post {self.hole_pitch:g} from it, "
                f"{post[1]:g} long (a plain {post[0]:g}mm hole takes it; {post[2].note})")

    def factor(self, material: str) -> float | None:
        """The reduction factor for a target material (a name as `factors` lists it), None when it lists none."""
        return next((f for m, f in self.factors if m == material), None)

    def extra(self) -> dict:
        out = {"what": self.what} if self.what else {}
        if self.family in ("lever", "plunger"):
            out.update(op=f"{self.op:g} +/-{self.op_tol:g}mm", ot=f"{self.ot:g}mm", md=f"{self.md:g}mm",
                       fp=f"{self.fp:g}mm")
            out["case"] = self.case  # fix 5 (review M4): the case's height and its basis, in the reply
            if self.post:
                out["post"] = self.post
        elif self.family == "inductive":
            out.update(sn=f"{self.sn:g}mm", sa=f"{self.sa:g}mm")
        elif self.gap is not None:
            out["gap"] = f"{self.gap:g}mm"
        out["dc"] = (", ".join(f"{a:g}A {v:g}V" for v, a in self.dc) if self.dc else self.dc_note or "none")
        return out


def _lever(name, family, actuator, op, tol, ot, md, fp, of, src, *, pt=None, ac=(), dc=(), dc_note="", ip="",
           body=None, hole_d=None, hole_pitch=None, fixing="", what="", sources=None, contact="SPDT"):
    fields_from = dict(sources or {})
    if pt is not None and fp is None:  # Omron gives PT (the pretravel), not FP
        fields_from.setdefault("fp", Source(src.title, f"{src.where.split(';')[0]}: PT {pt:g}", src.kind, url=src.url,
                                            note="derived: FP = OP + PT (Omron gives PT, not FP)"))
    return SwitchSpec(name=name, family=family, actuator=actuator, op=op, op_tol=tol, ot=ot, md=md, fp=fp, pt=pt,
                      of=of, ac=ac, dc=dc, dc_note=dc_note, ip=ip, body=body, hole_d=hole_d, hole_pitch=hole_pitch,
                      fixing=fixing, what=what, contact=contact, origin=src, field_sources=fields_from)


_SS_AC, _SS_NOTE = ((125, 5.0), (250, 3.0)), "none published (SS-5F: 5A 30VDC)"
_SS = dict(ac=_SS_AC, dc_note=_SS_NOTE, body=(19.8, 6.4, None), hole_d=2.35, hole_pitch=9.5,
           fixing="M2.3, 0.23 to 0.26 N·m",
           sources={"body": OMRON_SS})
D2F_MOUNT = Source("Omron D2F datasheet (en-d2f; file date not recorded)", "p3 to p5: 2 x 2mm (+0.12/0) through holes, "
                   "6.5 +/-0.15 apart, M2 screws; 5 from the hole axis to the housing top (p4); body 12.7 x 5.8 "
                   "+/-0.15, overall height about 6.5 read by eye (not dimensioned); default tolerance +/-0.4",
                   "maker", url=OMRON_D2F.url, note=_PDF)
_D2F = dict(ac=((125, 3.0),), dc=((30, 2.0),), body=(12.7, 5.8, 6.5), hole_d=2.0, hole_pitch=6.5,
            fixing="M2, 0.08 to 0.1 N·m", sources={"body": D2F_MOUNT, "hole_d": D2F_MOUNT, "hole_pitch": D2F_MOUNT})
V15_PT = Source(OMRON_V.title, "V-15-1C25 pin plunger: PT 1.2, OT 1.0, MD 0.4, OP 14.7 +/-0.4", "maker",
                url=OMRON_V.url,
                note="from the research notes' read of the V table (switches.md section 1: PT 1.2); the report's table "
                     "printed no PT for it")
_V = dict(ac=((250, 15.0),), dc=((125, 0.6), (250, 0.3)), body=(27.8, 10.3, 15.9), hole_d=3.1, hole_pitch=22.2,
          fixing="M3, 0.39 to 0.59 N·m", dc_note="", sources={"body": OMRON_V})
D2HW_MOUNT = Source("Omron D2HW datasheet (en-d2hw; file date not recorded)", "p6 and p8 (+/-0.2 unless stated): body "
                    "13.3 x 5.3; height 6.5 for the post and M3-screw models (-B, -E, -C), 7 for -A (base mount, no "
                    "holes); -B (long post) and -E (short post): moulded posts 2.6 +/-0.05 diameter, 8 +/-0.1 apart, "
                    "3 below the body top, into 2.4 (+0.1/0) holes, 1.5 min deep (-E) or 5 min (-B); -C adds an ear "
                    "(18.5 overall) with a 3 (0/-0.1) post and an M3 hole 3.3 +/-0.15, 13 +/-0.1 apart (mating: a 3 "
                    "(+0.1/0) hole 1.5 min deep and an M3 tap). hole_d and hole_pitch are the -C's M3 ear", "maker",
                    url=OMRON_D2HW.url, note=_PDF)
_D2HW = dict(ac=((125, 0.1),), dc=((12, 2.0), (24, 1.0), (42, 0.5)), ip="IP67", body=(13.3, 5.3, 6.5), hole_d=3.3,
             hole_pitch=13.0, fixing="M3 tap (-C ear) or 2.4mm posts, 8 apart (-B, -E)",
             sources={"body": D2HW_MOUNT, "hole_d": D2HW_MOUNT, "hole_pitch": D2HW_MOUNT})

SWITCHES = {s.name: s for s in (
    _lever("SS-5GL", "lever", "hinge lever", 8.8, 0.8, 1.0, 1.0, 13.6, 0.49, OMRON_SS, **_SS,
           what="an Omron SS-5GL subminiature hinge-lever switch"),
    _lever("SS-5GL13", "lever", "simulated roller lever", 10.7, 0.8, 1.0, 1.0, 15.5, 0.49, OMRON_SS, **_SS,
           what="an Omron SS-5GL13 simulated-roller lever switch"),
    _lever("SS-5GL2", "lever", "hinge roller lever (roller 4.8 x 3.2)", 14.5, 0.8, 1.0, 1.0, 19.3, 0.49, OMRON_SS,
           **_SS, what="an Omron SS-5GL2 hinge-roller lever switch"),
    _lever("D2F", "plunger", "pin plunger", 5.5, 0.3, 0.25, 0.12, None, 1.47, OMRON_D2F, pt=0.5, **_D2F,
           what="an Omron D2F ultra-subminiature pin-plunger switch"),
    _lever("D2F-L", "lever", "hinge lever", 6.8, 1.5, 0.55, 0.5, 10.0, 0.78, OMRON_D2F, **_D2F,
           what="an Omron D2F-L hinge-lever switch"),
    _lever("D2F-L2", "lever", "hinge roller lever", 13.0, 2.0, 0.55, 0.5, 16.5, 0.78, OMRON_D2F, **_D2F,
           what="an Omron D2F-L2 hinge-roller lever switch"),
    _lever("D2F-L3", "lever", "simulated roller lever", 8.5, 1.2, 0.5, 0.45, 13.0, 0.78, OMRON_D2F, **_D2F,
           what="an Omron D2F-L3 simulated-roller lever switch"),
    _lever("V-15-1C25", "plunger", "pin plunger", 14.7, 0.4, 1.0, 0.4, None, 1.96, OMRON_V, pt=1.2,
           **_V | {"sources": _V["sources"] | {"pt": V15_PT}},
           what="an Omron V-15-1C25 basic switch, pin plunger (no 30VDC rating: 125VDC 0.6A)"),
    _lever("V-155-1C25", "lever", "short hinge roller lever (lever 34 +/-0.8)", 20.7, 0.6, 0.8, 0.6, None, 2.35,
           OMRON_V, pt=1.6, **_V, what="an Omron V-155-1C25 basic switch, short hinge roller lever"),
    _lever("V-156-1C25", "lever", "hinge roller lever", 20.7, 1.2, 1.6, 1.5, None, 1.23, OMRON_V, pt=4.0, **_V,
           what="an Omron V-156-1C25 basic switch, hinge roller lever"),
    _lever("V-153-1C25", "lever", "long hinge lever (lever 59.4 +/-0.8)", 15.2, 3.2, 2.0, 2.8, None, 0.69, OMRON_V,
           pt=9.0, **_V, what="an Omron V-153-1C25 basic switch, long hinge lever (OP +2.6/-3.2: 3.2 kept)"),
    _lever("D2HW_HINGE", "lever", "hinge lever (13 +/-0.3)", 11.5, 0.5, 1.6, 0.5, 12.8, 0.75, OMRON_D2HW, **_D2HW,
           what="an Omron D2HW sealed (IP67) hinge-lever switch, the -C mount (an M3 hole and a 3mm post)"),
    _lever("D2HW_LONG_HINGE", "lever", "long hinge lever (20 +/-0.3)", 13.3, 0.8, 2.5, 0.8, 15.5, 0.5, OMRON_D2HW,
           **_D2HW, what="an Omron D2HW sealed (IP67) long-hinge-lever switch, the -C mount (an M3 hole and a 3mm "
                         "post)"),
    _lever("D2HW_ROLLER", "lever", "simulated roller hinge lever", 15.2, 0.5, 1.9, 0.5, 16.5, 0.65, OMRON_D2HW,
           **_D2HW, what="an Omron D2HW sealed (IP67) simulated-roller lever switch, the -C mount (an M3 hole and a "
                         "3mm post)"),
    SwitchSpec("E2E-X4MD1", "inductive", sn=4.0, sa=3.2, hysteresis=0.6, factors=(("steel", 1.0), ("stainless", 0.7),
               ("aluminium", 0.4), ("brass", 0.4), ("copper", 0.3)), thread="M8", supply=(10, 30), form="two_wire",
               residual=3.0, max_amps=0.1, contact="NO", what="an Omron E2E-X4MD1 M8 unshielded inductive sensor, "
               "2-wire NO", origin=OMRON_E2E, field_sources={"factors": IFM_FACTORS, "hysteresis": OMRON_E2E_HYST}),
    SwitchSpec("LJ12A3-4-Z-BX", "inductive", sn=4.0, sa=3.2, hysteresis=0.8, factors=(("steel", 1.0),
               ("stainless", 0.7), ("aluminium", 0.4), ("brass", 0.4), ("copper", 0.3)), thread="M12", length=60.0,
               supply=(6, 36), form="npn", max_amps=0.3, contact="NO", what="a generic LJ12A3-4-Z/BX M12 inductive "
               "sensor, NPN NO (length 60; PiShop says 64)", origin=PHIPPS_LJ12,
               field_sources={"factors": IFM_FACTORS, "hysteresis": IEC_INDUCTIVE}),
    SwitchSpec("EE-SX670", "slot", gap=5.0, differential=0.025, supply=(5, 24), form="npn", max_amps=0.1,
               residual=0.8, hole_d=3.2, what="an Omron EE-SX670 slot sensor, 5mm slot, NPN", origin=OMRON_EESX,
               field_sources={"residual": Source(OMRON_EESX.title, "NPN output residual voltage 0.8V", "maker",
                                                 url=OMRON_EESX.url, note="switches.md section 3")}),
    SwitchSpec("TCST2103", "slot", gap=3.1, aperture=1.0, body=(24.5, 6.3, 10.8), form="logic",
               what="a Vishay TCST2103 slot sensor (a bare phototransistor behind an LED: no output rating is given; "
               "the LED's forward current IF is 60mA), 3.1mm gap, 1mm aperture", origin=VISHAY_TCST,
               field_sources={"max_amps": Source(VISHAY_TCST.title, "IF 60mA is the LED's forward current", "maker",
                                                 url=VISHAY_TCST.url, note="IF, not an output rating: none entered")}),
)}


# --- a switch's case: its top over the holes' axis, by its row's family (W3 Task 4; fix 5: by the row's origin) -------

def _least_travel(origin: Source) -> float:
    return min(s.op - s.ot for s in SWITCHES.values() if s.origin == origin and s.op is not None)


SS_CASE = Source(OMRON_SS.title, "body 19.8 x 6.4; the text gives no height and no hole-to-top distance", "typical",
                 url=OMRON_SS.url,
                 note=f"assumed: the case's top at the family's least total-travel position (SS-5GL's op - ot = "
                      f"{_least_travel(OMRON_SS):g} over the holes' axis), so no SS actuator enters its case; its "
                      f"bottom one hole diameter (2.35) below the axis. Read the drawing before trusting a case height")
V_CASE = Source(OMRON_V.title, "body 27.8 x 10.3 x 15.9 (drawing callouts); no hole-to-top distance", "typical",
                url=OMRON_V.url,
                note=f"assumed: the case's top at the family's least total-travel position (V-153-1C25's op - ot = "
                     f"{_least_travel(OMRON_V):g} over the holes' axis), its 15.9 height below it")
D2HW_CASE = Source(D2HW_MOUNT.title, "posts 3 below the body top; the -C's ear 18.5 overall with a 3 (0/-0.1) post and "
                   "an M3 hole 3.3, 13 apart (mating: a 3 (+0.1/0) hole 1.5 min deep and an M3 tap)", "maker",
                   url=D2HW_MOUNT.url,
                   note="assumed: the -C's post and ear hole on the holes' axis, 3 below the top, the 18.5 centred on "
                        "them, the M3 hole at +x and the post at -x (which side is not recorded); the post 1.5 long "
                        "(not dimensioned: the -E's post, which mates the same 1.5mm-deep hole, is 1.5)")
OWN_CASE = Source("your SwitchSpec", "no hole-to-top distance", "typical",
                  note="assumed: the case's top at its own total-travel position (op - ot)")
# a family's case by its row's `origin` (a spec of your own, origin None, takes its own: a name is never matched):
# (origin, its top over the holes' axis (mm), its length where the row's body is not the case's, the Source)
CASE_TOPS = ((OMRON_D2HW, 3.0, 18.5, D2HW_CASE), (OMRON_D2F, 5.0, None, D2F_MOUNT),
             (OMRON_SS, _least_travel(OMRON_SS), None, SS_CASE), (OMRON_V, _least_travel(OMRON_V), None, V_CASE))
# a family that locates by a moulded post in place of its second hole: (origin, the post's diameter, its length (mm),
# the Source); the D2HW's -C: one M3 hole and a 3mm post 13 from it (Task 4 review I2)
CASE_POSTS = ((OMRON_D2HW, 3.0, 1.5, D2HW_CASE),)


def case_top(spec: "SwitchSpec") -> tuple:
    """`(top, length or None, Source)`: a lever's or plunger's case top over its holes' axis (mm), by its row's family
    (its `origin`: a row replaced from a catalogue row keeps it), else its own total travel (`OWN_CASE`)."""
    return next(((t, o, s) for origin, t, o, s in CASE_TOPS if spec.origin is not None and spec.origin == origin),
                (spec.op - spec.ot, None, OWN_CASE))


def case_post(spec: "SwitchSpec") -> tuple | None:
    """`(diameter, length, Source)` of the post its family locates by in place of a second hole, else None."""
    return next(((d, h, s) for origin, d, h, s in CASE_POSTS if spec.origin is not None and spec.origin == origin),
                None)


# W3 fix 5 (Task 4 review M4): the boxes' assumed values, named in their catalogue replies ("assumed")
BOX_TERMINALS = Source("a device's terminal positions", "on its terminal face, at mid-height", "typical",
                       note="assumed: no drawing read places a terminal on its face; the strip's positions at its "
                            "drawn pitch, centred across the face")
BOX_MASS = Source("a device with no mass in its row", "pcb_assembly's effective density", "typical",
                  note="assumed: the row publishes no mass; the box weighs as a populated board's envelope does "
                       "(about a third of a Mean Well's real weight: weigh yours)")
DRIVER_EARS = Source("a stepper driver's mounting ears", "Figure 1 draws the base holes 3 from each end, in the ears; "
                     "it gives no ear thickness or length", "typical", url=DM556_OUTLINE.url,
                     note="assumed: each end's ear 6 long (its hole 3 in) and 3 thick, the box's full height between "
                          "them, so a screw through an ear grips 3mm: measure yours")


def _assumed(*pairs) -> str:
    """The catalogue's "assumed" line: each assumed value and its basis."""
    return "; ".join(f"{what} ({src.note.removeprefix('assumed: ')})" for what, src in pairs)


def switch(name: str = "SS-5GL") -> SwitchSpec:
    key = name.strip().upper().replace("/", "-") if isinstance(name, str) else None
    if key not in SWITCHES:
        _refuse("LimitSwitch", name, ", ".join(SWITCHES) + " (aicad catalog limit switch)",
                'SwitchSpec(name="MY_SWITCH", family="lever", op=8.8, op_tol=0.8, ot=1.0, md=1.0, fp=13.6, '
                'source="its datasheet") (mm from the mounting-hole centre; a KW12 hobby microswitch has no maker '
                'datasheet: measure yours)')
    return SWITCHES[key]


_MODES = ("hiccup", "latch", "constant_current", "shutdown")


@dataclass(frozen=True, repr=False)
class SupplySpec(_ElecSpec):
    """A mains supply as a catalogue row: `volts`, `amps`, `watts` (rated), `efficiency` (a fraction, typical),
    `adj` the output trim window (volts), `overload` (low, high) % of rated power, its protection `mode` ("hiccup",
    "latch", "constant_current" or "shutdown"; None: unpublished) with `mode_note`, `peak` (percent, seconds) or
    None, `inrush` (at 115V, at 230V) amps, `ac_amps` (at 115V, at 230V), `size` (length, width, height), the
    `base_thread` (count, thread, depth) of its mounting holes and their `holes` (along, across) spacing, `cooling`,
    `temp` the working range (C) and `curve` its derating as (C, fraction of rated) points, None where not read.
    `derate(ambient)` is the fraction of the rating at an ambient, with its basis. Checked at your line."""

    kind: ClassVar[str] = "power_supply"
    aliases: ClassVar[tuple[str, ...]] = ("power supply", "power supplies", "psu", "psus", "smps",
                                          "mains supply")

    name: str
    volts: float
    amps: float
    watts: float
    efficiency: float | None = None
    adj: tuple | None = None
    overload: tuple | None = None
    mode: str | None = None
    mode_note: str = ""
    peak: tuple | None = None
    inrush: tuple | None = None
    ac_amps: tuple | None = None
    size: tuple | None = None
    base_thread: tuple | None = None
    holes: tuple | None = None
    cooling: str = ""
    temp: tuple | None = None
    curve: tuple | None = None
    what: str = ""
    origin: Source | None = None
    field_sources: dict = field(default_factory=dict, compare=False)
    source: str = field(default="", compare=False)

    def __post_init__(self):
        src = caller_source()
        self._base_checks("SupplySpec", src)
        for what, example in (("volts", "volts=48"), ("amps", "amps=7.3"), ("watts", "watts=350.4")):
            if not (_num_ok(getattr(self, what)) and getattr(self, what) > 0):
                raise PartError(f"SupplySpec {self.name}: {what} is a number over 0 ({example}), got "
                                f"{value_text(getattr(self, what))}", source=src)
        if self.efficiency is not None and not (_num_ok(self.efficiency) and 0 < self.efficiency <= 1):
            raise PartError(f"SupplySpec {self.name}: efficiency is a fraction over 0 and at most 1 "
                            f"(efficiency=0.89), got {value_text(self.efficiency)}", source=src)
        for what, example in (("adj", "adj=(43.2, 52.8)"), ("overload", "overload=(110, 140)"),
                              ("temp", "temp=(-25, 70)")):
            v = getattr(self, what)
            if v is not None and not (isinstance(v, tuple) and len(v) == 2 and all(_num_ok(x) for x in v)
                                      and v[0] <= v[1]):
                raise PartError(f"SupplySpec {self.name}: {what} is a (low, high) pair ({example}), or None: not "
                                f"published; got {value_text(v)}", source=src)
        if abs(self.watts - self.volts * self.amps) > 0.02 * self.watts:
            raise PartError(f"SupplySpec {self.name}: watts= {self.watts:g} is not volts x amps = "
                            f"{self.volts * self.amps:g} (to 2%): the rated power is the product (24V x 10A = 240W)",
                            source=src)
        if self.adj is not None and not self.adj[0] <= self.volts <= self.adj[1]:
            raise PartError(f"SupplySpec {self.name}: adj= {value_text(self.adj)}, the output trim window, holds "
                            f"its volts= {self.volts:g} (adj=(21.6, 28.8) for 24V)", source=src)
        _shape("SupplySpec", self.name, "peak", self.peak, "peak=(150, 1.0): percent, seconds", 2, source=src)
        _shape("SupplySpec", self.name, "inrush", self.inrush, "inrush=(60, 60): amps at 115V, at 230V", 2, gaps=True,
               source=src)
        _shape("SupplySpec", self.name, "ac_amps", self.ac_amps, "ac_amps=(6.8, 3.4): amps at 115V, at 230V", 2,
               gaps=True, source=src)
        _shape("SupplySpec", self.name, "size", self.size, "size=(215, 115, 30): mm", 3, source=src)
        _shape("SupplySpec", self.name, "holes", self.holes, "holes=(150, 50): mm along, across", 2, source=src)
        bt = self.base_thread
        if bt is not None and not (isinstance(bt, (tuple, list)) and len(bt) == 3 and isinstance(bt[0], int)
                                   and not isinstance(bt[0], bool) and bt[0] > 0 and isinstance(bt[1], str)
                                   and (bt[2] is None or (_num_ok(bt[2]) and bt[2] > 0))):
            raise PartError(f"SupplySpec {self.name}: base_thread is (count, thread, depth), base_thread=(4, \"M4\", "
                            f"3), the depth None where not published, or None; got {value_text(bt)}", source=src)
        if self.mode is not None and self.mode not in _MODES:
            raise PartError(f"SupplySpec {self.name}: mode is how it protects itself, one of {', '.join(_MODES)} "
                            f"(mode=\"hiccup\"), or None: not published; got {value_text(self.mode)}", source=src)
        if self.curve is not None:
            ok = (isinstance(self.curve, tuple) and len(self.curve) >= 2 and all(
                isinstance(p, tuple) and len(p) == 2 and all(_num_ok(x) for x in p) and 0 < p[1] <= 1
                for p in self.curve) and all(a[0] < b[0] and a[1] >= b[1] for a, b in zip(self.curve, self.curve[1:])))
            if not ok:
                raise PartError(f"SupplySpec {self.name}: curve is its derating, (celsius, fraction of rated) points "
                                f"with the temperature rising and the fraction not rising (curve=((50, 1.0), (70, "
                                f"0.5))), or None: not read; got {value_text(self.curve)}", source=src)

    @property
    def part(self) -> str:
        return f'PowerSupply("{self.name}")'

    def derate(self, ambient: float) -> tuple:
        """`(fraction, basis)`: the share of the rated current available at an ambient (C), 1.0 up to the curve's
        first point; `(None, basis)` where the supply is not rated (past the curve's last point, or with no curve
        past its working range). With no curve the basis reads "derating not read: rated at 25°C"."""
        if not _num_ok(ambient):
            raise PartError(f"SupplySpec {self.name}: derate takes an ambient temperature in C (derate(40)), got "
                            f"{value_text(ambient)}", source=caller_source())
        if self.temp is not None and ambient < self.temp[0]:
            return None, f"below the maker's working range ({self.temp[0]:g}C)"
        if self.curve is None:
            if self.temp is not None and ambient > self.temp[1]:
                return None, f"past the maker's working range ({self.temp[1]:g}C)"
            return 1.0, "derating not read: rated at 25°C"
        pts = self.curve
        how = "read by eye" if "read by eye" in self.source_of("curve").where else "the maker's curve"
        if ambient <= pts[0][0]:
            return 1.0, f"full rating up to {pts[0][0]:g}C ({how})"
        if ambient > pts[-1][0]:
            return None, f"past the curve's last point ({pts[-1][0]:g}C)"
        for (t0, f0), (t1, f1) in zip(pts, pts[1:]):
            if ambient <= t1:
                return f0 + (f1 - f0) * (ambient - t0) / (t1 - t0), f"derating curve at {ambient:g}C ({how})"
        return pts[-1][1], "derating curve"

    def extra(self) -> dict:
        out = {"what": self.what} if self.what else {}
        out["volts"] = f"{self.volts:g}V"
        out["amps"] = f"{self.amps:g}A ({self.watts:g}W)"
        out["mode"] = (self.mode or "not published") + (f" ({self.mode_note})" if self.mode_note else "")
        out["curve"] = "read" if self.curve else "not read: rated at 25°C"
        out["assumed"] = self.assumed
        return out

    @property
    def assumed(self) -> str:
        """What its `PowerSupply` assumes, each with its basis (review M4): its terminals' places and its mass."""
        return _assumed(("its terminals' places", BOX_TERMINALS), ("its mass", BOX_MASS))


def _supply(name, volts, amps, watts, eff, src, *, adj=None, overload, mode=None, mode_note="", peak=None, inrush=None,
            ac_amps=None, size, base_thread=None, holes=None, cooling="", temp, curve=None, what="", sources=None):
    return SupplySpec(name=name, volts=volts, amps=amps, watts=watts, efficiency=eff, adj=adj, overload=overload,
                      mode=mode, mode_note=mode_note, peak=peak, inrush=inrush, ac_amps=ac_amps, size=size,
                      base_thread=base_thread, holes=holes, cooling=cooling, temp=temp, curve=curve, what=what, origin=src,
                      field_sources=dict(sources or {}))


_LRS350 = dict(overload=(110, 140), mode="hiccup", peak=(150, 1.0), inrush=(60, 60), ac_amps=(6.8, 3.4),
               size=(215, 115, 30), base_thread=(4, "M4", 3), holes=(150, 50), cooling="convection", temp=(-25, 70),
               curve=((-25, 1.0), (50, 1.0), (70, 0.6)),
               sources={"holes": MW_LRS350_HOLES, "base_thread": MW_LRS350_HOLES, "curve": MW_LRS350_CURVE,
                        "mode": MW_LRS350_MODE, "peak": MW_PEAK})
_LRS600 = dict(overload=(105, 150), mode="shutdown", mode_note="constant current limiting, off after 3 seconds, "
               "re-power to recover; 4 minutes' cool-down before restart (note 9)",
               inrush=(35, 60), ac_amps=(12, 7.5), size=(225, 124, 41), base_thread=(4, "M4", 3),
               holes=(150, 50), cooling="fan on at 50C, off at 40C (RTH3)", temp=(-20, 65),
               curve=((-20, 1.0), (45, 1.0), (65, 0.6)),
               sources={"mode": MW_LRS600_MODE, "ac_amps": MW_LRS600_AC, "holes": MW_LRS600_HOLES,
                        "base_thread": MW_LRS600_HOLES, "curve": MW_LRS600_CURVE})
_LRS50 = dict(overload=(110, 150), mode="hiccup", inrush=(None, 45), ac_amps=(0.95, 0.56), size=(99, 82, 30),
              base_thread=(2, "M3", 3.0), temp=(-30, 70), curve=((-30, 1.0), (50, 1.0), (70, 0.6)),
              sources={"mode": MW_LRS50_MODE, "base_thread": MW_LRS50_HOLES, "curve": MW_LRS50_CURVE})

SUPPLIES = {s.name: s for s in (
    _supply("LRS-350-24", 24, 14.6, 350.4, 0.88, MW_LRS350, adj=(21.6, 28.8), **_LRS350,
            what="a Mean Well LRS-350-24, 24V 14.6A enclosed supply"),
    _supply("LRS-350-48", 48, 7.3, 350.4, 0.89, MW_LRS350, adj=(43.2, 52.8), **_LRS350,
            what="a Mean Well LRS-350-48, 48V 7.3A enclosed supply (the stepper drivers' rail)"),
    _supply("LRS-600-24", 24, 25, 600, 0.91, MW_LRS600, **_LRS600, what="a Mean Well LRS-600-24, 24V 25A"),
    _supply("LRS-600-48", 48, 12.5, 600, 0.92, MW_LRS600, adj=(45.6, 52.8), **_LRS600,
            what="a Mean Well LRS-600-48, 48V 12.5A"),
    _supply("RSP-500-48", 48, 10.5, 504, 0.895, MW_RSP500, overload=(105, 130), mode="constant_current",
            mode_note="the kind Mean Well's FAQ Q9 (MW_FAQ_MOTOR) recommends for motor loads", inrush=(20, 40),
            size=(230, 127, 40.5), base_thread=(5, "M4", 4), holes=(159.7, 89), cooling="fan", temp=(-30, 70),
            curve=((-30, 1.0), (50, 1.0), (70, 0.5)),
            sources={"mode": MW_RSP500_MODE, "holes": MW_RSP500_HOLES, "base_thread": MW_RSP500_HOLES,
                     "curve": MW_RSP500_CURVE},
            what="a Mean Well RSP-500-48, 48V 10.5A, constant-current limiting"),
    _supply("SE-600-48", 48, 12.5, 600, 0.88, MW_SE600, overload=(105, 125), mode="latch",
            mode_note="shut down o/p voltage, re-power on to recover", inrush=(30, 60), ac_amps=(12, 7.5),
            size=(247, 127, 63.5), base_thread=(4, "M3", 4), holes=(220, 20), temp=(-20, 60),
            curve=((-20, 1.0), (40, 1.0), (60, 0.6)),
            sources={"holes": MW_SE600_HOLES, "base_thread": MW_SE600_HOLES, "curve": MW_SE600_CURVE},
            what="a Mean Well SE-600-48, 48V 12.5A"),
    _supply("LRS-50-12", 12, 4.2, 50.4, 0.86, MW_LRS50, **_LRS50, what="a Mean Well LRS-50-12, 12V 4.2A"),
    _supply("LRS-50-24", 24, 2.2, 52.8, 0.88, MW_LRS50, **_LRS50,
            what="a Mean Well LRS-50-24, 24V 2.2A (the DLC32's supply)"),
)}


def supply(name: str = "LRS-350-48") -> SupplySpec:
    key = name.strip().upper() if isinstance(name, str) else None
    if key not in SUPPLIES:
        _refuse("PowerSupply", name, ", ".join(SUPPLIES) + " (aicad catalog psu)",
                'SupplySpec(name="MY_PSU", volts=24, amps=10, watts=240, source="its datasheet") (volts, amps and '
                'watts as rated; curve=((50, 1.0), (70, 0.5)) is its derating, (C, fraction), if you have it)')
    return SUPPLIES[key]


@dataclass(frozen=True, repr=False)
class DriverSpec(_ElecSpec):
    """A stepper driver as a catalogue row: `volts` its supply window, `amps` (low, high) the peak phase current it
    sets, `rms` its RMS maximum, `share` the fraction of the motor's phase current it draws from the supply (Gecko's
    0.67 for a chopper driver, Decision 3), `mass` grams, `size` (length, width, height) mm and `holes` (None: not
    read), `socket` the catalogue socket of its motor terminals. Checked at your line."""

    kind: ClassVar[str] = "stepper_driver"
    aliases: ClassVar[tuple[str, ...]] = ("stepper driver", "stepper drivers", "driver", "drivers", "motor driver")

    name: str
    volts: tuple
    amps: tuple
    rms: float | None = None
    share: float = 0.67
    mass: float | None = None
    size: tuple | None = None
    holes: tuple | None = None
    temp: tuple | None = None
    socket: str = "BLOCK_508_DEVICE"
    what: str = ""
    origin: Source | None = None
    field_sources: dict = field(default_factory=dict, compare=False)
    source: str = field(default="", compare=False)

    def __post_init__(self):
        src = caller_source()
        self._base_checks("DriverSpec", src)
        _check("DriverSpec", self.name, "volts", self.volts, "volts=(20, 45)", pair=True, source=src)
        _check("DriverSpec", self.name, "amps", self.amps, "amps=(0.5, 5.6)", pair=True, source=src)
        _check("DriverSpec", self.name, "rms", self.rms, "rms=4.0", source=src)
        _check("DriverSpec", self.name, "mass", self.mass, "mass=280", source=src)
        _shape("DriverSpec", self.name, "size", self.size, "size=(118, 75.5, 34): mm", 3, source=src)
        _shape("DriverSpec", self.name, "holes", self.holes, "holes=(111, 69): mm", 2, source=src)
        if not (isinstance(self.socket, str) and self.socket in SOCKETS):
            raise PartError(f"DriverSpec {self.name}: socket is the catalogue socket of its motor terminals, one of "
                            f"{', '.join(SOCKETS)} (socket=\"BLOCK_508_DEVICE\"); got {value_text(self.socket)}",
                            source=src)
        _check("DriverSpec", self.name, "temp", self.temp, "temp=(0, 50)", pair=True, zero=True, source=src)
        if self.volts is None or self.amps is None:
            raise PartError(f"DriverSpec {self.name}: volts and amps are (low, high) pairs (volts=(20, 45), "
                            f"amps=(0.5, 5.6))", source=src)
        if not (_num_ok(self.share) and 0 < self.share <= 1):
            raise PartError(f"DriverSpec {self.name}: share is the fraction of the motor's phase current the driver "
                            f"draws from its supply, over 0 and at most 1 (share=0.67, Gecko's), got "
                            f"{value_text(self.share)}", source=src)

    @property
    def part(self) -> str:
        return f'StepperDriver("{self.name}")'

    def extra(self) -> dict:
        out = {"what": self.what} if self.what else {}
        out["volts"] = f"{self.volts[0]:g} to {self.volts[1]:g}V"
        out["amps"] = f"{self.amps[0]:g} to {self.amps[1]:g}A peak"
        out["share"] = f"{self.share:g} of the motor's phase current (Gecko)"
        out["assumed"] = self.assumed
        return out

    @property
    def ears(self) -> bool:
        """Whether its `StepperDriver` is drawn with mounting ears (`DRIVER_EARS`): Figure 1's 118 long, its holes 112
        apart (3 from each end, in the ears) and 22.5 across."""
        return (self.holes is not None and tuple(self.holes) == (112, 22.5) and self.size is not None
                and self.size[0] == 118 and self.size[2] > 4)

    @property
    def assumed(self) -> str:
        """What its `StepperDriver` assumes, each with its basis (review M4): its terminals' places, its ears, its
        mass where the row gives none."""
        return _assumed(("its terminals' places", BOX_TERMINALS), *((("its ears", DRIVER_EARS),) if self.ears else ()),
                        *((("its mass", BOX_MASS),) if not self.mass else ()))


# W3 fix batch 17 (the re-review's I-a): Geckodrive's 67% is its own drivers' rule, taken for another maker's driver:
# a public rule of thumb applied, so "typical" on the driver rows (the EiBotBoard's `GECKO_SHARE` stays "assumed"
# by its own Power). Leadshine's own rule is a range (50 to 70%), not a figure, so no Leadshine figure is used.
DRIVER_SHARE = Source(GECKO_SHARE.title, GECKO_SHARE.where, "typical", url=GECKO_SHARE.url,
                      note="Geckodrive's rule for its own drivers, applied to this maker's driver: Leadshine's own "
                           "rule for unregulated supplies is a range, 50 to 70% of motor current (DM556 manual), "
                           "so 0.67 is a typical figure here, not the maker's")
_DRIVER_SHARE = {"share": DRIVER_SHARE}

DRIVERS = {d.name: d for d in (
    DriverSpec(name="DM556", volts=(20, 45), amps=(0.5, 5.6), rms=4.0, share=0.67, mass=280.0,
               size=(118, 75.5, 34), holes=(112, 22.5),
               what="a Leadshine DM556 digital stepper driver (20 to 45V per the table, +50V in its text)",
               origin=DM556_MANUAL,
               field_sources=_DRIVER_SHARE | {"size": DM556_OUTLINE, "holes": DM556_OUTLINE}),
    DriverSpec(name="DM556T", volts=(20, 50), amps=(1.8, 5.6), rms=4.0, share=0.67, mass=300.0, temp=(0, 50),
               size=(118, 75.5, 34), holes=(112, 22.5),
               what="a StepperOnline DM556T driver (20 to 50V, 24 to 48 typical)", origin=DM556T_MANUAL,
               field_sources=_DRIVER_SHARE | {"size": DM556T_OUTLINE, "holes": DM556T_OUTLINE}),
    DriverSpec(name="DM542T", volts=(18, 50), amps=(1.0, 4.5), share=0.67, size=(118, 75.5, 25.5),
               holes=(112, 22.5),
               what="a StepperOnline DM542T driver (a reseller's sidebar figures)", origin=DM542T_LISTING,
               field_sources=_DRIVER_SHARE | {"size": DM542T_OUTLINE, "holes": DM542T_OUTLINE}),
)}


def driver(name: str = "DM556") -> DriverSpec:
    key = name.strip().upper() if isinstance(name, str) else None
    if key not in DRIVERS:
        _refuse("StepperDriver", name, ", ".join(DRIVERS) + " (aicad catalog stepper driver)",
                'DriverSpec(name="MY_DRIVER", volts=(20, 50), amps=(1.0, 4.5), source="its manual") (volts the '
                'supply window, amps the peak phase current range)')
    return DRIVERS[key]


@dataclass(frozen=True, repr=False)
class ControllerSpec(_ElecSpec):
    """A spindle speed controller as a catalogue row: `ac_in` True when it takes mains in (then `volts_in` is the
    mains window), `volts_in` and `volts_out` (low, high) volts, `amps` its output rating and `peak_amps` its
    momentary maximum, `control` how the speed is set ("0-10V input or knob", "knob only") and `control_volts` the
    full scale of its external analog input (10 for 0 to 10V; None: it takes none, and a `SpeedController` then has
    no `control` port), `size` (length, width, height) mm, `mass` grams, `ac_amps` (W4: a mains-in controller's input
    current at its rated output, (at 115V, at 230V) amps; None: not given, and its input draws nothing found).
    Checked at your line."""

    kind: ClassVar[str] = "speed_controller"
    aliases: ClassVar[tuple[str, ...]] = ("speed controller", "speed controllers", "spindle controller",
                                          "pwm controller", "governor", "governors")

    name: str
    volts_in: tuple
    volts_out: tuple
    amps: float
    ac_in: bool = False
    peak_amps: float | None = None
    control: str = ""
    control_volts: float | None = None
    size: tuple | None = None
    mass: float | None = None
    ac_amps: tuple | None = None
    what: str = ""
    origin: Source | None = None
    field_sources: dict = field(default_factory=dict, compare=False)
    source: str = field(default="", compare=False)

    def __post_init__(self):
        src = caller_source()
        self._base_checks("ControllerSpec", src)
        _shape("ControllerSpec", self.name, "ac_amps", self.ac_amps, "ac_amps=(10.2, 5.1): amps at 115V, at 230V", 2,
               source=src)
        if self.ac_amps is not None and not self.ac_in:
            raise PartError(f"ControllerSpec {self.name}: ac_amps is a mains-in controller's input current: give "
                            f"ac_in=True, or leave ac_amps out", source=src)
        if not isinstance(self.control, str):
            raise PartError(f"ControllerSpec {self.name}: control is how its speed is set, text (control=\"0-10V input "
                            f"or knob\"), with control_volts=10 where it takes an external analog input; got "
                            f"{value_text(self.control)}", source=src)
        _check("ControllerSpec", self.name, "control_volts", self.control_volts,
               "control_volts=10: a 0 to 10V input's full scale", source=src)
        _check("ControllerSpec", self.name, "volts_in", self.volts_in, "volts_in=(10, 50)", pair=True, source=src)
        _check("ControllerSpec", self.name, "volts_out", self.volts_out, "volts_out=(0, 100)", pair=True, zero=True,
               source=src)
        _shape("ControllerSpec", self.name, "size", self.size, "size=(145, 91, 41): mm", 3, source=src)
        if not isinstance(self.ac_in, bool):
            raise PartError(f"ControllerSpec {self.name}: ac_in is True when it takes mains in, False for a DC "
                            f"input (ac_in=True); got {value_text(self.ac_in)}", source=src)
        _check("ControllerSpec", self.name, "amps", self.amps, "amps=6.0", source=src)
        _check("ControllerSpec", self.name, "peak_amps", self.peak_amps, "peak_amps=60", source=src)
        if self.volts_in is None or self.volts_out is None or self.amps is None:
            raise PartError(f"ControllerSpec {self.name}: volts_in, volts_out and amps are required "
                            f"(volts_in=(10, 50), volts_out=(0, 50), amps=40)", source=src)

    @property
    def part(self) -> str:
        return f'SpeedController("{self.name}")'

    def extra(self) -> dict:
        out = {"what": self.what} if self.what else {}
        out["volts_out"] = f"{self.volts_out[0]:g} to {self.volts_out[1]:g}V ({self.amps:g}A)"
        out["control"] = self.control or "not published"
        out["assumed"] = self.assumed
        return out

    @property
    def assumed(self) -> str:
        """What its `SpeedController` assumes, each with its basis (review M4): its terminals' places, its mass where
        the row gives none."""
        return _assumed(("its terminals' places", BOX_TERMINALS), *((("its mass", BOX_MASS),) if not self.mass
                                                                    else ()))


PWM_OUT = Source(PWM_GOTRONIK.title, "10 to 50V in; output 0 to the supply", "typical", url=PWM_GOTRONIK.url,
                 note="derived: a PWM board's output swings from 0 to its input, so 0 to 50V from the 10 to 50V window")
CONTROLLERS = {c.name: c for c in (
    ControllerSpec(name="KIT_GOVERNOR_500W", volts_in=(110, 240), volts_out=(0, 100), amps=6.0, ac_in=True,
                   control="0-10V input or knob (MACH3)", control_volts=10.0, size=(145, 91, 41),
                   ac_amps=(10.2, 5.1),
                   what="the 500W spindle kit's supply and governor: mains in, 0 to 100V DC out", origin=VXB_GOVERNOR,
                   field_sources={"size": GOVERNOR_SIZE, "ac_amps": GOVERNOR_AC}),
    ControllerSpec(name="PWM_10_50V_40A", volts_in=(10, 50), volts_out=(0, 50), amps=40.0, peak_amps=60.0,
                   control="knob only (no external input)", size=(145, 91, 41), mass=380.0,
                   what="a generic 10 to 50V PWM motor speed controller, 40A rated (60A momentary)",
                   origin=PWM_GOTRONIK,
                   field_sources={"size": GOVERNOR_SIZE, "mass": GOVERNOR_SIZE, "volts_out": PWM_OUT}),
)}


def controller(name: str = "KIT_GOVERNOR_500W") -> ControllerSpec:
    key = name.strip().upper() if isinstance(name, str) else None
    if key not in CONTROLLERS:
        _refuse("SpeedController", name, ", ".join(CONTROLLERS) + " (aicad catalog governor)",
                'ControllerSpec(name="MY_GOVERNOR", volts_in=(10, 50), volts_out=(0, 50), amps=40, source="its '
                'listing") (volts as a window, amps its output rating)')
    return CONTROLLERS[key]


# --- W5: the catalogue parts' pins (W5 spec §1, §6) --------------------------------------------------------------
# Each pin set names its Source in each Pin's `source` text, its kind first (`drive_data.pin_source`): "maker: ..."
# where the maker prints the terminals, "typical: ..." where the names or roles are common practice or assumed.
_W5 = "retrieved 2026-10-28 (W5 research, research_notes/Electrical parts/w5-pins.md)"
DM556T_PINS = Source("StepperOnline DM556T manual (LinuxCNC forum mirror)", "§3.1 P1: PUL+, PUL-, DIR+, DIR-, ENA+, "
                     "ENA-; §2.1 'Logic signal current 7 10 16 mA' (min, typ, max); PUL+ '4-5V when PUL-HIGH, 0-0.5V "
                     "when PUL-LOW ... Add a resistor for current-limiting at +12V or +24V input logic voltage (1K for "
                     "+12V, 2k for +24V). The same as DIR and ENA signals'; ENA 'By default it is left UNCONNECTED "
                     "(ENABLED)'; §3.2 P2: +V, GND, A+, A-, B+, B-", "maker",
                     url="https://forum.linuxcnc.org/media/kunena/attachments/25467/DM556T.pdf",
                     note=f"{_W5}; the same text at https://www.stepperonline.co.uk/download/DM556T.pdf. Its opto "
                          f"inputs are isolated (§4, Figures 2 and 3: common-anode and common-cathode connections)")
DM556T_TIMING = Source("StepperOnline DM556T manual (LinuxCNC forum mirror)", "§2.1: 'Minimal pulse width 2.5 - - "
                       "μS'; 'Minimal direction setup 5.0 - - μS'", "maker", url=DM556T_PINS.url,
                       note=f"{_W5}; the same text at https://www.stepperonline.co.uk/download/DM556T.pdf")
# W5 fix batch 4: a driver's step timing, its makers' (μs): the least pulse width and direction setup before a step
STEP_TIMING = {"DM556T": (2.5, 5.0, DM556T_TIMING)}
LEADSHINE_LAYOUT = Source("the Leadshine DM-series P1/P2 layout", "P1: PUL+, PUL-, DIR+, DIR-, ENA+, ENA-; P2: +V, "
                          "GND, A+, A-, B+, B-", "typical", url=DM556T_PINS.url,
                          note="typical: the DM556T manual's (DM556T_PINS), taken for a driver of the same Leadshine "
                               "connectors whose own manual's pin text was not read here; its opto level is left "
                               "unpublished (None)")
MW_LRS600_STRIP = Source(MW_LRS600.title, "terminal strip: nine positions as the LRS-350 (L, N, FG, three -V, three "
                         "+V)", "maker", url=MW_LRS600.url, note="datasheets.md's read of the sheet (W3)")
MW_SPLIT_AC = Source(MW_SPLIT_BLOCKS.title, "the AC input block's three positions: L, N, FG", "typical",
                     url=MW_SPLIT_BLOCKS.url,
                     note="typical: the sheets read give its three positions, not their markings; the Mean Well "
                          "family's L, N, FG order (the LRS strips') taken")
OMRON_CONTACTS = Source("Omron basic switches' contact form", "SPDT: COM, NC and NO terminals", "typical",
                        note="typical: the sheets read (switches.md) give the contact form (SPDT, SPST-NC, SPST-NO) "
                             "and terminal types, not each terminal's marking; COM, NC and NO are Omron's printed "
                             "names for an SPDT basic switch's terminals")
SENSOR_WIRES = Source("a DC proximity sensor's lead colours (IEC 60947-5-2's, as commonly published)", "3-wire: "
                      "brown +, blue -, black output; 2-wire: brown and blue", "typical",
                      note="typical: the rows' sheets (OMRON_E2E, PHIPPS_LJ12) were not read for their wiring "
                           "diagrams; a 2-wire sensor's brown taken as the side to the input (no), its blue to 0V "
                           "(com)")
SLOT_TERMINALS = Source("a slot sensor's terminals", "EE-SX670: +, OUT, - (its L terminal, light-ON/dark-ON, not "
                        "modelled); TCST2103: A and K (its LED), C and E (its phototransistor)", "typical",
                        note="typical: the rows' sheets not read for their terminals; the TCST2103's collector taken "
                             "as its output, pulled up by the input, its LED's series resistor yours (assumed)")
DC_PAIR = Source("a DC device's two terminals", "+ and -", "typical",
                 note="typical: its maker prints no terminal names that were read; a DC load's or source's pair")
GOVERNOR_TERMINALS = Source(VXB_GOVERNOR.title, "mains in L, N and its case's PE; spindle out + and -; the 0-10V "
                            "input and its GND", "typical", url=VXB_GOVERNOR.url,
                            note="typical: an unbranded kit's terminals are not published; its 0-10V input "
                                 "(MACH3) taken as a single-ended input on its own GND")
LOW_SIDE = Source("a DC motor speed controller's output stage", "low-side switched: M- is not GND (its M+ the "
                  "supply's +, its M- the switching MOSFET's drain)", "typical",
                  note="typical: the PWM motor boards and the kit governor publish no schematic; a single-quadrant "
                       "PWM motor controller switches the motor's low side (an N-MOSFET to its 0V, a freewheel diode "
                       "across the motor), so its M- is never its 0V or its control's GND")
SERVO_WIRES = Source("a TowerPro micro servo's lead", "brown ground, red +, orange signal", "typical",
                     url="https://www.towerpro.com.tw/product/sg90-7/",
                     note="typical: the hobby servo colours (the TowerPro page not reachable from the cloud box, "
                          "2026-10-28); the orange signal a PWM input (its pulse), a pin of the lead's port beside its "
                          "supply")
NEMA_COILS = Source("a bipolar stepper's four lead ends", "A+, A-, B+, B-", "typical",
                    note="typical: no stock lead, or its row gives no colours, so the ends are named by their phase")


def _strip(name: str, n: int) -> tuple:
    return tuple(f"{name}({i})" for i in range(1, n + 1)) if n > 1 else (name,)


def _supply_set(src: Source, dc: tuple, ac_src: Source | None = None) -> dict:
    """A Mean Well supply's pins per port: `dc` the output block's (name, role) in position order."""
    ac = pin_source(ac_src or src, "its L and N")
    fg = pin_source(ac_src or src, "its FG")
    out = pin_source(src, "its output's terminals")
    return {"ac_in": (Pin("L", "L", source=ac), Pin("N", "N", source=ac)), "fg": (Pin("FG", "PE", source=fg),),
            "dc_out": tuple(Pin(n, r, source=out) for n, r in dc)}


_NINE = tuple((n, "-") for n in _strip("-V", 3)) + tuple((n, "+") for n in _strip("+V", 3))
SUPPLY_PINS = {  # by series (`elec._series`): the LRS strips' and the split blocks' (datasheets.md)
    "LRS-350": (MW_LRS_BLOCK, _NINE, None),
    "LRS-600": (MW_LRS600_STRIP, _NINE, None),
    "LRS-50": (MW_LRS50_BLOCK, (("-V", "-"), ("+V", "+")), None),
    "RSP-500": (MW_SPLIT_BLOCKS, _NINE, MW_SPLIT_AC),
    "SE-600": (MW_SPLIT_BLOCKS, tuple((n, "+") for n in _strip("+V", 3)) + tuple((n, "-") for n in _strip("-V", 3)),
               MW_SPLIT_AC),
}


def supply_pins(spec: "SupplySpec", series: str) -> dict:
    """W5: a catalogue supply's pins per port ({} for a supply of your own: derived from its Powers)."""
    if SUPPLIES.get(spec.name.strip().upper()) is not spec or series not in SUPPLY_PINS:
        return {}
    src, dc, ac_src = SUPPLY_PINS[series]
    return _supply_set(src, dc, ac_src)


def driver_pins(spec: "DriverSpec") -> dict:
    """W5: a catalogue driver's pins per port, P1 (`control`, opto inputs) and P2 (`dc_in`, `motor`): the DM556T's
    from its manual with its opto level (its high window 4 to 5V, 7 to 16mA, typical 10mA); the DM556's P2 names its
    manual's (LEADSHINE_BLOCK: +Vdc, GND), its P1 the Leadshine layout (typical); the DM542T's the layout (typical).
    ENA+ and ENA- are `open_ok` (the driver runs with them unconnected: the DM556T's manual; typical on the layout
    rows). {} for a driver of your own."""
    if DRIVERS.get(spec.name.strip().upper()) is not spec:
        return {}
    if spec.name == "DM556T":
        p1 = p2 = DM556T_PINS
        # its high window '4-5V when PUL-HIGH' and its typical current, 'Logic signal current 7 10 16 mA'
        level, vplus = ((4 * V, 5 * V), (0.007 * A, 0.016 * A), 0.010 * A), "+V"
    elif spec.name == "DM556":
        p1, p2, level, vplus = LEADSHINE_LAYOUT, LEADSHINE_BLOCK, None, "+Vdc"
    else:
        p1 = p2 = LEADSHINE_LAYOUT
        level, vplus = None, "+V"
    said = ("level 4 to 5V high ('4-5V when PUL-HIGH'), 7 to 16mA, typical 10mA (its 'Logic signal current 7 10 16 "
            "mA'; 1k for +12V, 2k for +24V)" if level else "level unpublished")
    c = pin_source(p1, f"P1, opto inputs; {said}")
    # ENA+/ENA- may stay unconnected (open_ok): the DM556T manual's §3.1, "By default it is left UNCONNECTED
    # (ENABLED)"; on the Leadshine-layout rows taken from it (typical, as their P1 names are)
    ena = pin_source(p1, f"P1, opto inputs; {said}; ENA may be left unconnected (enabled): 'By default it is left "
                         f"UNCONNECTED (ENABLED)' (the DM556T manual's §3.1"
                         f"{'' if p1 is DM556T_PINS else ', taken for this driver: typical'})")
    control = []
    for sig, net in (("PUL", "step"), ("DIR", "dir"), ("ENA", "enable")):
        src, ok = (ena, True) if sig == "ENA" else (c, False)
        control += [Pin(f"{sig}+", "in+", net=net, level=level, source=src, open_ok=ok),
                    Pin(f"{sig}-", "in-", net=net, source=src, open_ok=ok)]
    d = pin_source(p2, "P2, its supply")
    m = pin_source(p2, "P2, the motor's phases")
    return {"control": tuple(control),
            "dc_in": (Pin(vplus, "+", source=d), Pin("GND", "-", source=d)),
            "motor": tuple(Pin(n, "coil", net=n, source=m) for n in ("A+", "A-", "B+", "B-"))}


def switch_pins(spec: "SwitchSpec") -> tuple:
    """W5: a catalogue switch's or sensor's `contacts` pins (() for one of your own: derived from its Power and its
    `wiring`): a basic switch's COM, NO, NC by its contact form (Omron's names, typical); a 2-wire sensor's brown and
    blue; a 3-wire sensor's brown +, blue -, black out; a slot sensor's terminals (SLOT_TERMINALS)."""
    if SWITCHES.get(spec.name.strip().upper()) is not spec:
        return ()
    if spec.form == "contact":
        t = pin_source(OMRON_CONTACTS, f"{spec.name}'s {spec.contact or 'SPDT'} contacts ({spec.origin.title})")
        made = {"NO": ("no",), "NC": ("nc",)}.get(spec.contact, ("no", "nc"))
        return (Pin("COM", "com", net="limit", source=t), *(Pin(r.upper(), r, net="limit", source=t) for r in made))
    if spec.form == "two_wire":
        t = pin_source(SENSOR_WIRES, f"{spec.name}, 2-wire {spec.contact or 'NO'}")
        return (Pin("BN", "no", net="limit", source=t), Pin("BU", "com", net="limit", source=t))
    if spec.family == "inductive":
        t = pin_source(SENSOR_WIRES, f"{spec.name}, 3-wire {spec.form.upper()}")
        return (Pin("BN", "+", source=t), Pin("BU", "-", source=t), Pin("BK", "out", net="limit", source=t))
    t = pin_source(SLOT_TERMINALS, spec.name)
    if spec.name == "TCST2103":
        return (Pin("A", "+", source=t), Pin("K", "-", source=t), Pin("C", "out", net="limit", source=t),
                Pin("E", "-", source=t))
    return (Pin("+", "+", source=t), Pin("OUT", "out", net="limit", source=t), Pin("-", "-", source=t))


def controller_pins(spec: "ControllerSpec") -> dict:
    """W5: a catalogue speed controller's pins per port ({} for one of your own): the kit governor's mains L/N, PE,
    spindle +/- and its 0-10V input (`speed`, its window (0, 10V)) on its GND; the PWM board's dc_in and spindle
    +/- (typical: neither publishes its terminals). The spindle's `-` is low-side switched (LOW_SIDE: "M- is not
    GND"), its port `common=False`."""
    if CONTROLLERS.get(spec.name.strip().upper()) is not spec:
        return {}
    t = pin_source(GOVERNOR_TERMINALS if spec.ac_in else DC_PAIR, spec.name)
    # its spindle output low-side switched (the port's common=False): its - the MOSFET's drain, not its 0V
    sw = pin_source(LOW_SIDE, f"{spec.name}'s spindle -")
    out = {"spindle": (Pin("+", "+", source=t), Pin("-", "-", source=sw))}
    if spec.ac_in:
        out |= {"ac_in": (Pin("L", "L", source=t), Pin("N", "N", source=t)), "pe": (Pin("PE", "PE", source=t),)}
    else:
        out["dc_in"] = (Pin("+", "+", source=t), Pin("-", "-", source=t))
    if spec.control_volts is not None:
        out["control"] = (Pin("0-10V", "in", net="speed", level=(0 * V, spec.control_volts * V), source=t),
                          Pin("GND", "-", source=t))
    return out


def dc_pair_pins(what: str) -> tuple:
    """W5: a DC load's + and - where its maker names none (a spindle's motor terminals), typical."""
    t = pin_source(DC_PAIR, what)
    return Pin("+", "+", source=t), Pin("-", "-", source=t)


def servo_pins(name: str) -> tuple:
    """W5: a hobby servo's lead as its power port's pins: brown -, red +, orange its pulse (an `in`, net "pwm"; its
    window unpublished) (typical, SERVO_WIRES)."""
    t = pin_source(SERVO_WIRES, name)
    return Pin("BN", "-", source=t), Pin("RD", "+", source=t), Pin("OR", "in", net="pwm", source=t)


def lead_pins(lead: str) -> tuple:
    """W5: a stepper's lead: its four coil ends, named by the stock lead's colours where its row gives them
    (LEAD_17HS19 and LEAD_23HS22: BK A+, GN A-, RD B+, BU B-, their makers' sheets), else by their phase (NEMA_COILS, typical)."""
    spec = cd.CABLES.get(lead) if lead else None
    if spec is not None and spec.colors and spec.pins:
        t = pin_source(getattr(spec.stock, "source", None) or NEMA_COILS,
                       f"its stock lead {spec.name}'s colours and pins")
        return tuple(Pin(c, "coil", net=n, source=t) for c, n in zip(spec.colors, spec.pins))
    t = pin_source(NEMA_COILS, f"its lead {lead}" if lead else "its lead")
    return tuple(Pin(n, "coil", net=n, source=t) for n in ("A+", "A-", "B+", "B-"))


ITEMS = [*SOCKETS.values(), *SWITCHES.values(), *SUPPLIES.values(), *DRIVERS.values(), *CONTROLLERS.values()]
for _group in (SOCKETS, SWITCHES, SUPPLIES, DRIVERS, CONTROLLERS):  # `LRS_350_48`, `DM556`, `D2F_L`
    globals().update({n.replace("-", "_"): v for n, v in _group.items() if n.replace("-", "_").isidentifier()})
__all__ = ["CONTROLLERS", "ControllerSpec", "DRIVERS", "DriverSpec", "SOCKETS", "SUPPLIES", "SWITCHES", "Socket",
           "SupplySpec", "SwitchSpec", "controller", "driver", "socket", "supply", "switch",
           *[n.replace("-", "_") for g in (SOCKETS, SWITCHES, SUPPLIES, DRIVERS, CONTROLLERS) for n in g
             if n.replace("-", "_").isidentifier()]]
