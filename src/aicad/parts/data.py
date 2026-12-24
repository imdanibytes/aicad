"""Bought-in parts' data (D1 spec §1): what every catalogue builds on (`BoughtIn`, a row's reply, `PartError`, the
maker's holes a row's screw takes), and the tools that reach a screw (DIN 911 hex keys, screwdrivers, the hand that
turns them). Every dimension is a `Sourced` value (the cards' type: a `Quantity` with its `Source`), so each cites its
drawing or standard; a value from a vendor listing or a search summary sits on a `typical` source and says "typical,
check your part". A size the tables lack is `bad-part`, naming the sizes they have. The kits' catalogues build on it
(the mech kit's motion parts, `aicad.kits.mech.catalogue.data`; the cnc kit's frame and boards).

The numbers come from docs/sources/research_notes/Design know-how for printed mechanisms/
bought_in_parts.md (retrieved 2026-10-10), each source's URL below.

Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass, fields
from typing import ClassVar

from aicad.cards._core import Source, sourced
from aicad.catalog import Bolt
from aicad.core.units import Quantity, mm
from aicad.errors import caller_source
from aicad.parts.bought import BoughtIn, PartError, each_sourced, refuse
from aicad import fastener

# --- sources --------------------------------------------------------------------------------------------------------

DIN_911 = Source("DIN 911 hex keys (Böllhoff's data sheet)", "s, e max, l1, l2", "standard",
                 url="https://eshop-cz.boellhoff.com/out/media/pdf/DIN_911_Stahl_10.9___en.pdf")
BOSSARD_911 = Source("Bossard BN 1169, DIN 911 (~ISO 2936, withdrawn) hex keys, type A", "s and its tolerance, L1, L2 "
                     "(its l1 and l2 match Böllhoff's at every shared size)", "maker",
                     url="https://grobotronics.com/images/companies/1/BN1169.pdf", note="read 2026-12-03; no e column")
ISO_2936_FASTEN = Source("fasten.it: DIN ISO 2936 hex keys", "s, e max and min (its e matches Böllhoff's from 10 to "
                         "27mm; its l1 and l2 are ISO 2936:2016's, not DIN 911's, and are not used)", "public",
                         url="https://fasten.it/en/Norms/Norm/DIN%20ISO%202936", note="read 2026-12-03")
DIN_911_E24 = Source("a 24mm key's across corners", "27.33mm max", "typical",
                     url="https://fasten.it/en/Norms/Norm/DIN%20ISO%202936",
                     note="read 2026-12-03; fasten.it prints 27.83 max against 26.97 min, a spread three times every "
                          "other row's: taken as a misprint of 27.33, the 1.139 s every other row's e max is")
ISO_2725 = Source("ISO 2725-1:2017, square drive hand sockets (ISO's sample pages, iTeh)", "Tables 1 to 3 (1/4, 3/8 "
                  "and 1/2in drives): d1 max at the nut end, d2 max at the drive end, l max of a type A (regular) "
                  "socket", "standard",
                  url="https://cdn.standards.iteh.ai/samples/69305/bbec890142bc41238d9571bfd02fb1a7/ISO-2725-1-2017.pdf",
                  note="read 2026-12-03; DIN 3124 is its German adoption; the l column read as type A's l max (type "
                       "B's l min beside it); the 3/8in 21mm row's d2 28.8 is as printed")
WERA_ZYKLOP = Source("Wera 8004 A, B and C Zyklop Metal ratchets (maker pages)", "1/4in 141 long, head Ø22 x 19; "
                     "3/8in 222, Ø29 x 26; 1/2in 281, Ø37 x 34", "typical",
                     url="https://www.wera.de/en/tools/8004-c-zyklop-metal-ratchet-with-switch-lever-and-1-2-drive",
                     note="read 2026-12-03; one maker's ratchets as the typical one (Stahlwille's 1/2in 265.5 "
                          "long, its head 41 wide; Hazet's 916K 199)")
SOCKET_DRIVE = Source("the drive a hex head's socket is taken on", "1/4in to 13mm, 3/8in to 19mm, 1/2in beyond",
                      "typical", note="the sizes the 1/4 and 3/8in sets usually stop at; ISO 2725-1 lists 1/4in to "
                                      "17mm and 3/8in to 25mm: give drive= for another")
WIHA_PH1 = Source("Wiha PicoFinish PH1 (261P series, Voltimum's listing)", "shaft Ø4, blade 60, handle Ø18",
                  "typical", url="https://cdn.automationdirect.com/static/specs/cutsheet/WT26110_cutsheet.pdf",
                  note="AutomationDirect's WT26110 sheet confirms 4.0 x 60mm")
WIHA_PH2 = Source("Wiha SoftFinish PH2", "shaft Ø6, handle Ø36 (search summary); blade 100mm", "typical",
                  url="https://aimsindustrial.com.au/products/wiha-softfinish-phillips-screwdriver")
HAND_TYPICAL = Source("the hand turning a key or a driver", "a Ø20 x 20mm zone beyond its shaft", "typical",
                      note="the D1 spec's Ø20mm; no source on tool-swing room: the reach check is conservative")


# --- the tools that reach the screws ---------------------------------------------------------------------------------

@dataclass(frozen=True, repr=False)
class HexKey(BoughtIn):
    """A DIN 911 hex key: `s` across flats, `e` across corners (max), `l1` the long arm, `l2` the short."""

    kind: ClassVar[str] = "hex_key"
    aliases: ClassVar[tuple[str, ...]] = ("hex key", "allen key", "allen wrench", "key")

    s: Quantity
    e: Quantity
    l1: Quantity
    l2: Quantity

    @property
    def name(self) -> str:
        return f"KEY{self.s.value:g}"

    @property
    def part(self) -> str:
        return f"reach(..., tool=hex_key({self.s.value:g}))"


KEYS = {s: HexKey(*each_sourced((s, e, l1, l2), DIN_911)) for s, e, l1, l2 in (
    (1.5, 1.68, 45, 14), (2, 2.25, 50, 16), (2.5, 2.82, 56, 18), (3, 3.39, 63, 20), (4, 4.53, 70, 25),
    (5, 5.67, 80, 28), (6, 6.81, 90, 32), (8, 9.09, 100, 36),
    # #49: 10mm and up, the same sheet (its l2 a minimum)
    (10, 11.37, 112, 40), (12, 13.65, 125, 45), (14, 15.93, 140, 56), (17, 19.35, 160, 63), (19, 21.63, 180, 70),
    (22, 25.05, 200, 80), (27, 30.75, 250, 100))}
# #49: the 24 and 32, which Böllhoff's sheet lacks: their arms Bossard's, their corners fasten.it's
KEYS[24] = HexKey(sourced(24 * mm, BOSSARD_911), sourced(27.33 * mm, DIN_911_E24), sourced(224 * mm, BOSSARD_911),
                  sourced(90 * mm, BOSSARD_911))
KEYS[32] = HexKey(sourced(32 * mm, BOSSARD_911), sourced(36.45 * mm, ISO_2936_FASTEN), sourced(315 * mm, BOSSARD_911),
                  sourced(125 * mm, BOSSARD_911))
KEYS = dict(sorted(KEYS.items()))
@dataclass(frozen=True, repr=False)
class SetScrew(Bolt):
    """A hex socket set screw (a grub screw, ISO 4026) of a catalog `Bolt`'s thread: `set_screw(M3)`. It is a
    `Bolt` (its thread, its name "M3", its kind "bolt"), but headless: its key is ISO 4026's, smaller than a socket
    head's (`key_for`), and it reads "M3 set screw" (`str`: in reach's messages, the tree), its `source` ISO 4026.
    A coupler's `set_a`/`set_b` ports carry one."""

    def __str__(self) -> str:
        return f"{self.name} set screw"

    def __repr__(self) -> str:
        return f"SetScrew({self.name})"


def set_screw(bolt: Bolt) -> SetScrew:
    """The set screw of `bolt`'s thread (`set_screw(M3)`: an M3 grub screw, a 1.5mm key): ISO 4026's, as
    `aicad.fastener` makes it, named and threaded as `bolt`."""

    if not isinstance(bolt, Bolt):
        refuse("a set screw of", bolt, "set screws of a catalog Bolt (set_screw(M3))", "a Bolt(...) of your own")
    if isinstance(bolt, SetScrew):
        return bolt
    if bolt.head == "none" and bolt.form is not None:  # already a set screw's thread and form (an ASME #8-32 SSS)
        grub = bolt
    elif bolt.form is not None and bolt.form.unit == "inch":  # an inch thread's: ASME B18.3's cup point
        grub = fastener.screw(f"ASME B18.3 SSS {_size(bolt)}")
    else:
        grub = fastener.screw(f"ISO 4026 {_size(bolt)}")
    return SetScrew(**({f.name: getattr(bolt, f.name) for f in fields(bolt) if f.init}
                       | {"source": grub.source, "form": grub.form}))


def _size(screw: Bolt) -> str:
    """Its size in the fastener tables: its own (`M8`, `1/4`), else the metric size of its d."""
    return screw.form.size if screw.form is not None else f"M{round(screw.d.value, 6):g}"


def _key_of(standard: str, size: str) -> float | None:
    try:
        return fastener.screw(f"{standard} {size}").form.key
    except fastener.FastenerError:
        return None


def hex_key(s: float) -> HexKey:
    """The DIN 911 key of size `s` (mm across flats, a number: `hex_key(2.5)`)."""
    if isinstance(s, Quantity):
        s = s.value
    if s not in KEYS:
        refuse("hex key", s, f"DIN 911's {', '.join(f'{k:g}' for k in KEYS)}mm keys", "reach(..., room=...)")
    return KEYS[s]


def key_for(screw: Bolt) -> HexKey:
    """The key a socket screw of `screw`'s thread takes, its standard's socket across flats (`aicad.fastener`): a
    cap screw ISO 4762's, a flat (countersunk) head ISO 10642's (one smaller from M4: an M6's 4mm), a button head
    ISO 7380's; a `SetScrew` (a grub screw) ISO 4026's, smaller: an M3's 1.5mm."""
    if not isinstance(screw, Bolt):
        refuse("a hex key for", screw, "keys for a catalog Bolt (key_for(M3))",
                "reach(..., tool=hex_key(<its key>))")
    size = _size(screw)
    if isinstance(screw, SetScrew):
        s = _key_of("ISO 4026", size)
        if s is None or round(s, 6) not in KEYS:
            small = (f"ISO 4026 gives it a {s:g}mm key, which DIN 911 does not list: check it with DIN 911's smallest, "
                     f"1.5mm, a conservative stand-in, reach(..., tool=hex_key(1.5))" if s is not None and s < 1.5 else
                     f"give the key it takes, one of DIN 911's {', '.join(f'{k:g}' for k in KEYS)}mm: reach(..., "
                     f"tool=hex_key(4))")
            raise PartError(f"a hex key for the {screw}: aicad.parts has set-screw keys for M3 to M8 (ISO 4026); "
                            f"{small}", source=caller_source())
        return KEYS[round(s, 6)]
    form = screw.form
    if screw.head == "hex":  # #49: a hex head is turned by a socket or a spanner, never a key
        refuse("a hex key for", screw.name, "keys for socket heads; a hex head takes a socket (socket_for)",
                "reach(..., tool=socket_wrench())")
    s = form.key if form is not None and form.key is not None else None
    if s is None and screw.metric:
        s = _key_of("ISO 10642" if screw.head == "flat" else "ISO 4762", size)
    if s is None or round(s, 6) not in KEYS:
        refuse("a hex key for", screw.name, f"DIN 911's {', '.join(f'{k:g}' for k in KEYS)}mm keys",
                "reach(..., tool=hex_key(<its key>))")
    return KEYS[round(s, 6)]


@dataclass(frozen=True, repr=False)
class HandSocket(BoughtIn):
    """#49: a square drive hand socket (ISO 2725-1, type A): `s` across flats, on a `drive` (inches: 0.25, 0.375,
    0.5), `d1` across its nut end, `d2` across its drive end (each a maximum), `l` long."""

    kind: ClassVar[str] = "hand_socket"
    aliases: ClassVar[tuple[str, ...]] = ("socket wrench", "hand socket", "socket spanner", "ratchet socket")

    s: Quantity
    drive: float
    d1: Quantity
    d2: Quantity
    l: Quantity

    @property
    def name(self) -> str:
        return f"SOCKET{self.s.value:g}_{_DRIVE_NAME[self.drive]}"

    @property
    def part(self) -> str:
        return f"reach(..., tool=socket_wrench({self.s.value:g}, drive={self.drive:g}))"

    def extra(self) -> dict:
        return {"drive": f"{_DRIVE_NAME[self.drive]}in square drive"}


@dataclass(frozen=True, repr=False)
class Ratchet(BoughtIn):
    """#49: a ratchet for a `drive` (inches): `length` overall, its head `head_d` across and `head_t` thick."""

    kind: ClassVar[str] = "ratchet"
    aliases: ClassVar[tuple[str, ...]] = ("ratchet", "ratchet handle", "socket handle")

    drive: float
    length: Quantity
    head_d: Quantity
    head_t: Quantity

    @property
    def name(self) -> str:
        return f"RATCHET_{_DRIVE_NAME[self.drive]}"

    @property
    def part(self) -> str:
        return f"reach(..., tool=socket_wrench(drive={self.drive:g}))"


_DRIVE_NAME = {0.25: "1/4", 0.375: "3/8", 0.5: "1/2"}
#        s: (d1, d2, l) by drive, ISO 2725-1 Tables 1 to 3
_SOCKETS = {
    0.25: {5.5: (8.8, 12.5, 26), 6: (9.4, 12.5, 26), 7: (11, 12.5, 26), 8: (12.2, 12.5, 26), 9: (13.5, 13.5, 26),
           10: (14.7, 14.7, 26), 11: (16, 16, 26), 12: (17.2, 17.2, 26), 13: (18.5, 18.5, 26),
           14: (19.7, 19.7, 26), 15: (21.5, 21.5, 26), 16: (22, 22, 26), 17: (22.5, 22.5, 26)},
    0.375: {6: (10.1, 20, 32), 7: (11, 20, 32), 8: (12.2, 20, 32), 9: (13.5, 20, 32), 10: (14.7, 20, 32),
            11: (16, 20, 32), 12: (17.2, 20, 32), 13: (18.5, 20, 32), 14: (19.7, 24, 32), 15: (21, 24, 32),
            16: (22.2, 24, 35), 17: (23.5, 24, 35), 18: (24.7, 24.7, 35), 19: (26, 26, 35), 20: (27.8, 27.8, 35),
            21: (28.5, 28.8, 38), 22: (29.7, 29.7, 38), 23: (31.3, 31.3, 38), 24: (32.5, 32.5, 38),
            25: (33, 33, 38)},
    0.5: {8: (14, 24, 40), 9: (14.1, 24, 40), 10: (15.5, 24, 40), 11: (16.7, 24, 40), 12: (18, 24, 40),
          13: (19.2, 24, 40), 14: (20.5, 24, 40), 15: (21.7, 24, 40), 16: (23, 25.5, 40), 17: (24.2, 25.5, 40),
          18: (25.5, 25.5, 42), 19: (26.7, 26.7, 42), 20: (28, 28, 42), 21: (29.2, 29.2, 44), 22: (30.5, 30.5, 44),
          23: (31.3, 31.3, 46), 24: (33, 33, 46), 25: (33.4, 33.4, 46), 27: (36.7, 36.7, 48), 30: (40.5, 40.5, 50),
          32: (43, 43, 50), 34: (46.5, 46.5, 52)},
}
HAND_SOCKETS = {(drive, s): HandSocket(sourced(s * mm, ISO_2725), drive, *each_sourced(v, ISO_2725))
           for drive, rows in _SOCKETS.items() for s, v in rows.items()}
RATCHETS = {drive: Ratchet(drive, *each_sourced(v, WERA_ZYKLOP)) for drive, v in (
    (0.25, (141, 22, 19)), (0.375, (222, 29, 26)), (0.5, (281, 37, 34)))}
DRIVE_UP_TO = ((0.25, 13.0), (0.375, 19.0), (0.5, 34.0))  # mm across flats: SOCKET_DRIVE


def hand_socket(s: float, drive: float | None = None) -> HandSocket:
    """#49: ISO 2725-1's socket of `s` mm across flats (the next size up for one it lacks: an inch hex's 7/16in,
    11.11mm, takes the 12mm's envelope, conservatively), on `drive` inches (None: `SOCKET_DRIVE`'s by size)."""
    if isinstance(s, Quantity):
        s = s.value
    drives = [drive] if drive is not None else [d for d, top in DRIVE_UP_TO if s <= top + 1e-9][:1]
    if drive is not None and drive not in _SOCKETS:
        refuse("socket drive", drive, "1/4, 3/8 and 1/2in drives (0.25, 0.375, 0.5)", "reach(..., room=...)")
    for d in drives:
        found = [k for k in _SOCKETS[d] if k >= s - 1e-9]
        if found:
            return HAND_SOCKETS[(d, min(found))]
    refuse("a hand socket of", f"{s:g}mm", "ISO 2725-1's 5.5 to 17mm (1/4in), 6 to 25mm (3/8in) and 8 to 34mm "
            "(1/2in)", "reach(..., room=...)")


def socket_for(screw: Bolt) -> HandSocket:
    """#49: the socket a hex head bolt takes: its head's across flats (`form.af`, its standard's s)."""
    if not isinstance(screw, Bolt) or screw.head != "hex" or screw.form is None or screw.form.af is None:
        refuse("a hand socket for", screw, "sockets for a hex head bolt (fastener.screw(\"ISO 4017 M10\"))",
                "reach(..., tool=socket_wrench(<its across flats>))")
    return hand_socket(screw.form.af)


@dataclass(frozen=True, repr=False)
class Screwdriver(BoughtIn):
    """A Phillips screwdriver: `shaft_d` x `blade` (its shaft's length), then a `handle_d` handle."""

    kind: ClassVar[str] = "screwdriver"
    aliases: ClassVar[tuple[str, ...]] = ("screwdriver", "driver", "phillips")

    tip: str
    shaft_d: Quantity
    blade: Quantity
    handle_d: Quantity

    @property
    def name(self) -> str:
        return self.tip

    @property
    def part(self) -> str:
        return f'reach(..., tool=screwdriver("{self.tip}"))'


PH1 = Screwdriver("PH1", *each_sourced((4, 60, 18), WIHA_PH1))
PH2 = Screwdriver("PH2", *each_sourced((6, 100, 36), WIHA_PH2))
SCREWDRIVERS = {"PH1": PH1, "PH2": PH2}


def screwdriver(tip: str) -> Screwdriver:
    if tip not in SCREWDRIVERS:
        refuse("screwdriver", tip, "PH1 and PH2", "reach(..., room=...)")
    return SCREWDRIVERS[tip]


HAND_D, HAND_L = (sourced(20 * mm, HAND_TYPICAL),) * 2
FINGERS = sourced(20 * mm, HAND_TYPICAL)  # a thumb screw's finger zone: its knob + this across


ITEMS = [*KEYS.values(), *HAND_SOCKETS.values(), *RATCHETS.values(), PH1, PH2]

__all__ = [
    "FINGERS", "HAND_D", "HAND_L", "ITEMS", "KEYS", "PH1", "PH2", "HexKey", "Screwdriver",
    "hex_key", "key_for", "SetScrew", "set_screw", "screwdriver", "HandSocket", "Ratchet", "HAND_SOCKETS", "RATCHETS",
    "hand_socket", "socket_for",
]
