"""Pivot and joint hardware, bought (hardware spec §2): hex bolts (ISO 4014, part threaded; ISO 4017, fully threaded),
hex nuts (ISO 4032) and nylon-insert lock nuts (ISO 7040), plain washers (ISO 7089 normal, ISO 7093-1 large), shoulder
bolts (ISO 7379), Chicago screws (a barrel and its screw, a maker's), solid round-head rivets (DIN 660), open-end blind
rivets (ISO 15977) and spacer sleeves (a precision steel tube, EN 10305-1, cut to length), M3 to M10 where the
standard has them, and the M12 nuts and M12 to M16 washers ISO 7379's 13 and 16 shoulders take. Every dimension is a `Sourced` value; what no page read gave sits on a `typical` source that says
what it was drawn from.

Read on 2026-10-28 (WebFetch): the standards' own preview pages (iTeh: ISO 7040:2012, ISO 7093-1:2000), a
distributor's restatements (Westfield Fasteners: ISO 4014/4017, ISO 7089; Torqbolt: ISO 4032; fasten.it: ISO 7379,
DIN 660, ISO 15977; EngineersEdge: ISO 4014/4017 lengths) and makers' pages (Ganter: ISO 7379 shoulder lengths;
Accu: a Chicago screw's barrel; Pet Hardware: a Chicago screw's grip rule).

The grip rules that read these are `aicad.parts.grip_rules`. Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass, field
from typing import ClassVar

from aicad.cards._core import Source, sourced
from aicad.catalog import M3, M4, M5, M6, M8, M10, M12, Bolt
from aicad.core.units import Quantity, mm
from aicad.parts.data import PartError, _BoughtIn, _refuse

_DAY = "read 2026-10-28 (hardware spec §2)"

# --- sources --------------------------------------------------------------------------------------------------------

ISO_4014 = Source("ISO 4014 hexagon head bolts, part threaded (Westfield Fasteners' table)", "Table 1: P, b ref., s, "
                  "k; dw grade A from its ISO 4017 page", "public",
                  url="https://www.westfieldfasteners.co.uk/Standards/ScrewBolt-HexHd4014-M-THRpart.html",
                  note=f"{_DAY}; b is the thread length for l <= 125mm (fasten.it's DIN EN ISO 4014 page the same)")
ISO_4017 = Source("ISO 4017 hexagon head screws, fully threaded (Westfield Fasteners' table)", "Table 1: P, s, k, "
                  "dw min grade A", "public",
                  url="https://westfieldfasteners.co.uk/Standards/ScrewBolt-HexHd4017-M-THRfull.pdf", note=_DAY)
WESTFIELD_M8 = Source("Westfield Fasteners, M8 hex head bolts, part threaded, 8.8 zinc plated (stock list)", "the "
                      "lengths 30 to 210mm; thread 22mm min for l <= 125, 28mm for 125 < l <= 200", "public",
                      url="https://westfieldfasteners.co.uk/BZP-8.8-ScrewBolt-HexHd-M8-THRpart.html",
                      note=f"{_DAY}; ISO 4014's b = 2d + 6 (l <= 125), 2d + 12 (to 200), 2d + 25 (past 200), as its "
                           "M8 rows read; the lengths from 40mm, ISO 4014's least for M8")
HEX_LENGTHS = Source("ISO 4014 and ISO 4017 nominal lengths (EngineersEdge's table)", "l min to l max by size, in the "
                     "standard's steps", "public", url="https://engineersedge.com/iso_hex_head_screw.htm",
                     note=f"{_DAY}; the steps expanded from the table's 'to ... by' ranges (ISO 4014's own preview "
                          "did not read cleanly): check a length outside 5mm steps with your stockist")
ISO_4032 = Source("ISO 4032 hexagon regular nuts (Torqbolt's table)", "s max, m max", "public",
                  url="https://torqbolt.com/iso-4032-hexagon-nuts-dimensions-standards-specifications",
                  note=f"{_DAY}; fasten.it's DIN EN ISO 4032 page the same for M8 (m 6.80, s 13); dw from ISO 7040's "
                       "table (the same grade A bearing face)")
ISO_7040 = Source("ISO 7040:2012 prevailing torque hexagon nuts with non-metallic insert", "Table 1: P, s max, h max, "
                  "m min, dw min", "standard",
                  url="https://cdn.standards.iteh.ai/samples/61363/a60b58fa5c3b449e81910d0a4b47c7e4/ISO-7040-2012.pdf",
                  note=f"{_DAY}; the standard's preview")
ISO_7089 = Source("ISO 7089 plain washers, normal series (Westfield Fasteners' table)", "d1 nom, d2 nom, h nom",
                  "public", url="https://westfieldfasteners.co.uk/Standards/Washer_ISO7089_M.html",
                  note=f"{_DAY}; fasten.it's DIN EN ISO 7089 page the same")
ISO_7093 = Source("ISO 7093-1:2000 plain washers, large series", "Table 1: d1 nom, d2 nom, h nom", "standard",
                  url="https://cdn.standards.iteh.ai/samples/13677/a0dc4c7265a048bcb627747f4d7cadf2/ISO-7093-1-2000.pdf",
                  note=f"{_DAY}; the standard's preview")
ISO_7379 = Source("ISO 7379 hexagon socket head shoulder screws (fasten.it's table)", "ds, d3 thread, b max, dk max, k "
                  "max", "public", url="https://fasten.it/en/norms/norm/iso_7379",
                  note=f"{_DAY}; the shoulder f9, its length +0.25/0 (Ganter's ISO 7379 page)")
GANTER_7379 = Source("Ganter ISO 7379 shoulder screws (maker's page)", "d1 f9, the shoulder lengths l1 (+0.25), d3, "
                     "l2, l3; the 4 (M3) and 5 (M4) shoulders, which ISO 7379 lacks", "maker",
                     url="https://ganternorm.com/en/products/3.2-Mounting-positioning-levelling-with-screws-clamping-"
                         "and-supporting-elements/Swing-bolts-Shoulder-screws-Thrust-bolts/ISO-7379-Shoulder-screws",
                     note=f"{_DAY}; Ganter's M5 and M10 shoulders are 6 and 12, ISO 7379's 6.5 and 13: the shoulder "
                          "lengths are read for both")
ACCU_BARREL = Source("Accu socket button head barrel nut M4 x 20 (APC Z1604M, maker's page)", "barrel Ø6, head Ø10.5 "
                     "x 4, barrel thread 9.5; the range M4 to M8, 12 to 50mm long", "maker",
                     url="https://www.accu.co.uk/socket-button-head-barrel-nuts/766021-Z1604M", note=_DAY)
CHICAGO_TYPICAL = Source("Chicago screws (barrel and screw) M5 and M6", "barrels Ø6.5 and Ø9, heads Ø12 and Ø15, 2 "
                         "and 3mm high (Fastenright's sex-bolt table); post lengths in 5mm steps", "typical",
                         url="https://www.fastenright.com/general-fixings/socket-button-sex-bolts/sb02",
                         note=f"{_DAY}; the table read garbled (its columns unlabelled): check your part")
CHICAGO_LENGTHS = Source("Chicago screw post lengths", "12 to 50mm (Accu's range), in 4 to 5mm steps", "typical",
                         url=ACCU_BARREL.url, note="the steps assumed: a maker lists its own")
CHICAGO_GRIP = Source("Pet Hardware's Chicago screw sizing", "the post 2mm shorter than the stack it clamps", "maker",
                      url="https://www.pethardware.com/en/screw-posts/steel-screw-post-5-6-mm-brushed-gun-metal-6216/"
                          "index.md",
                      note=f"{_DAY}; a clamp in soft goods (leather); a pivot's post is longer than its stack by its "
                           "play instead, as a shoulder bolt's shoulder")
CHICAGO_ENGAGE = Source("a Chicago screw's barrel thread", "9.5mm, Accu's M4 barrel's (ACCU_BARREL) taken for M5 and "
                        "M6; the screw engaged at least one d", "typical", url=ACCU_BARREL.url,
                        note="Accu sells M4 to M8 barrels; only the M4 page was read: check your part's tapped depth")
DIN_660 = Source("DIN 660 round head rivets (fasten.it's table, 2012 edition)", "d1, dk nom, k", "public",
                 url="https://fasten.it/en/norms/norm/din_660", note=_DAY)
RIVET_LENGTHS = Source("DIN 660 rivet lengths", "the usual series from d to 40mm", "typical",
                       url=DIN_660.url, note="the page's mass table runs from d to 40mm; the steps assumed")
RIVET_ALLOWANCE = Source("Bharat Skills' fitter notes, riveting", "a round (snap) closing head: L = T + 1.3 to 1.6 d",
                         "public",
                         url="https://blendedlearning.bharatskills.gov.in/pluginfile.php/22749/mod_resource/content/1/"
                             "Fitter%20Week%2016.pdf",
                         note=f"{_DAY}; the same notes give L = T + 1.5D for a snap head and T + 0.6D countersunk")
ISO_15977 = Source("ISO 15977:2002 open end blind rivets, break pull mandrel, protruding head, AlA/St", "Table 1: d, "
                   "dk max, k max, dm max; the clearance holes dh1", "standard",
                   url="https://cdn.standards.iteh.ai/samples/29619/49f14fd35d504f5eb7f34d3fa5cff250/ISO-15977-2002.pdf",
                   note=f"{_DAY}; the standard's preview")
ISO_15977_GRIP = Source("DIN EN ISO 15977 grip ranges (fasten.it's table)", "the grip range of each nominal length",
                        "public", url="https://fasten.it/en/norms/norm/din_en_iso_15977",
                        note=f"{_DAY}; the standard's preview read its length rows but not their columns")
TUBE_RANGE = Source("precision steel tube, EN 10305-1 (Zelpo's standard range)", "OD 4 to 125mm, wall 0.5 to 12mm",
                    "typical", url="https://archiv.steeltube.sk/standard",
                    note=f"{_DAY}; the range, not each size: the sizes here are within it, chosen to clear ISO 273's "
                         "medium hole of each bolt; check your stockist's list")
TUBE_STOCK = Source("E. Horst, seamless precision tube EN 10305-1 30 x 1.5 E235 (stockist's page)", "sold by the 6m "
                    "length, mill lengths ('HL') 5 to 7m", "public",
                    url="https://www.ehorst.de/en/Seamless-Precision-Tube-EN-10305-1-30-0-x-1-5-mm-E235-HL-5-7-mtr-"
                        "1282911.html",
                    note=f"{_DAY}; one size's page: the smaller tubes here are taken as sold the same way")

# --- the specs ------------------------------------------------------------------------------------------------------


def _s(v: float, src: Source):
    return sourced(v * mm, src)


def _lengths_text(lengths) -> str:
    return ", ".join(f"{v:g}" for v in lengths) + "mm"


@dataclass(frozen=True, repr=False)
class HexBoltSpec(_BoughtIn):
    """A hex head bolt: `standard` ("ISO 4014", part threaded: its thread `thread_length` long from the end, b for l
    <= 125mm; "ISO 4017", fully threaded: `thread_length` None), `thread` (the catalog's `Bolt` of its size: its d and
    pitch), across flats `s`, head height `k`, bearing face `dw`, its stock `lengths` (mm)."""

    kind: ClassVar[str] = "hex_bolt"
    aliases: ClassVar[tuple[str, ...]] = ("hex bolt", "hex head bolt", "hexagon head bolt", "hex screw", "hex head screw",
                                          "set screw")
    # found only by a query naming its head or standard (`catalog.lookup`): "m8" stays the socket head cap screw
    needs: ClassVar[tuple[str, ...]] = ("hex", "hexagon", "4014", "4017", "931", "933")
    grade: ClassVar[str] = "8.8"

    name: str
    standard: str
    thread: Bolt
    pitch: Quantity
    s: Quantity
    k: Quantity
    dw: Quantity
    thread_length: Quantity | None
    lengths: tuple = ()
    source: str = field(default="", compare=False)

    @property
    def size(self) -> str:
        return self.thread.name

    @property
    def part(self) -> str:
        return f'HexBolt("{self.name}", length={self.lengths[0]:g}*mm)'

    def b(self, length: float) -> float | None:
        """Its thread's length on a bolt `length` long (mm): ISO 4014's b, 2d + 6 to 125mm, 2d + 12 to 200, 2d + 25
        past it (`WESTFIELD_M8`); None when it is threaded to its head (ISO 4017)."""
        if self.thread_length is None:
            return None
        base = self.thread_length.value
        return base if length <= 125 + 1e-9 else base + 6 if length <= 200 + 1e-9 else base + 19

    def extra(self) -> dict:
        return {"lengths": _lengths_text(self.lengths), "grade": self.grade,
                "thread_length": "fully threaded" if self.thread_length is None else
                f"b {self.thread_length.value:g}mm (l <= 125), {self.thread_length.value + 6:g} (to 200)"}


@dataclass(frozen=True, repr=False)
class NutSpec(_BoughtIn):
    """A hex nut: `standard` ("ISO 4032" regular; "ISO 7040" with a nylon insert), `thread` (the catalog `Bolt`),
    across flats `s`, its overall `height` (a nyloc's h), its thread's least height `m`, bearing face `dw`."""

    kind: ClassVar[str] = "hex_nut"
    needs: ClassVar[tuple[str, ...]] = ("hex", "nyloc", "lock", "locknut", "4032", "7040", "934", "985")
    grade: ClassVar[str] = "8"

    @property
    def aliases(self) -> tuple[str, ...]:
        """A nyloc's words are its own: "m8 nyloc" is the ISO 7040 nut, not the plain one."""
        if self.standard == "ISO 7040":
            return ("hex nut", "nyloc", "nyloc nut", "lock nut", "locknut", "nylon insert nut")
        return ("hex nut", "plain nut", "regular nut")

    name: str
    standard: str
    thread: Bolt
    s: Quantity
    height: Quantity
    m: Quantity
    dw: Quantity
    source: str = field(default="", compare=False)

    @property
    def size(self) -> str:
        return self.thread.name

    @property
    def locking(self) -> bool:
        return self.standard == "ISO 7040"

    @property
    def part(self) -> str:
        return f'HexNut("{self.name}")'


@dataclass(frozen=True, repr=False)
class WasherSpec(_BoughtIn):
    """A plain washer: `standard` ("ISO 7089" normal series, "ISO 7093" large), its bore `d1`, outside `d2`, thickness
    `h`, for the bolt `thread`."""

    kind: ClassVar[str] = "washer"
    needs: ClassVar[tuple[str, ...]] = ("washer", "washers", "7089", "7093", "125", "9021")
    hardness: ClassVar[str] = "200 HV"

    name: str
    standard: str
    thread: Bolt
    d1: Quantity
    d2: Quantity
    h: Quantity
    source: str = field(default="", compare=False)

    @property
    def size(self) -> str:
        return self.thread.name

    @property
    def aliases(self) -> tuple[str, ...]:
        """Its kind's words and its bolt's size ("m8 washer" finds the M8 washers)."""
        large = ("large washer", "penny washer") if self.standard == "ISO 7093" else ()
        return ("washer", "washers", "plain washer", "flat washer", *large, f"{self.size.lower()} washer")

    @property
    def part(self) -> str:
        return f'Washer("{self.name}")'


@dataclass(frozen=True, repr=False)
class ShoulderBoltSpec(_BoughtIn):
    """A shoulder bolt (ISO 7379): its shoulder `shoulder` across (f9), then the `thread` (a catalog `Bolt`)
    `thread_length` long; a socket head `dk` across, `k` high; its stock shoulder `lengths` (mm, +0.25/0)."""

    kind: ClassVar[str] = "shoulder_bolt"
    aliases: ClassVar[tuple[str, ...]] = ("shoulder bolt", "shoulder screw", "stripper bolt")
    needs: ClassVar[tuple[str, ...]] = ("shoulder", "stripper", "7379")
    length_tol: ClassVar[float] = 0.25  # mm, the shoulder's length +0.25/0 (Ganter)

    name: str
    shoulder: Quantity
    thread: Bolt
    thread_length: Quantity
    dk: Quantity
    k: Quantity
    lengths: tuple = ()
    source: str = field(default="", compare=False)

    @property
    def size(self) -> str:
        return self.thread.name

    @property
    def pitch(self) -> Quantity:
        return self.thread.pitch

    @property
    def part(self) -> str:
        return f'ShoulderBolt("{self.name}", length={self.lengths[0]:g}*mm)'

    def extra(self) -> dict:
        return {"lengths": _lengths_text(self.lengths) + " (the shoulder's, +0.25/0; the shoulder f9)"}


@dataclass(frozen=True, repr=False)
class ChicagoScrewSpec(_BoughtIn):
    """A Chicago screw (a binding post, a sex bolt): a barrel `barrel` across with a head `head_d` x `head_h`, tapped
    for its `thread`, and the screw with the same head; its stock post `lengths` (mm); `clamp` how much shorter than
    the stack a clamping post is (the maker's rule; a pivot's post is longer by its play); `engage` the barrel's
    thread length, which the screw fills when the post meets the screw's head: a post short of its stack by more
    than that, less a thread engagement of one d (`CHICAGO_ENGAGE`), leaves the screw too little thread."""

    kind: ClassVar[str] = "chicago_screw"
    aliases: ClassVar[tuple[str, ...]] = ("chicago screw", "chicago bolt", "binding post", "binding screw", "sex bolt",
                                          "screw post")
    needs: ClassVar[tuple[str, ...]] = ("chicago", "binding", "sex", "post")

    name: str
    thread: Bolt
    barrel: Quantity
    head_d: Quantity
    head_h: Quantity
    clamp: Quantity
    lengths: tuple = ()
    source: str = field(default="", compare=False)
    engage: Quantity | None = None  # the barrel's thread, which its screw fills when the post meets its head

    @property
    def size(self) -> str:
        return self.thread.name

    @property
    def part(self) -> str:
        return f'ChicagoScrew("{self.name}", length={self.lengths[0]:g}*mm)'

    def extra(self) -> dict:
        return {"lengths": _lengths_text(self.lengths) + " (the post's)"}


@dataclass(frozen=True, repr=False)
class RivetSpec(_BoughtIn):
    """A solid round head rivet (DIN 660): shank `d`, head `dk` x `k`; `allowance` (lo, hi) its closing head's length
    past the grip as multiples of d (`RIVET_ALLOWANCE`'s 1.3 to 1.6); its stock `lengths` (mm)."""

    kind: ClassVar[str] = "rivet"
    aliases: ClassVar[tuple[str, ...]] = ("rivet", "rivets", "solid rivet", "round head rivet", "snap head rivet")
    needs: ClassVar[tuple[str, ...]] = ("rivet", "rivets", "660")

    name: str
    d: Quantity
    dk: Quantity
    k: Quantity
    allowance: tuple = (1.3, 1.6)  # the closing head's length past the grip, x d (RIVET_ALLOWANCE)
    lengths: tuple = ()
    source: str = field(default="", compare=False)

    @property
    def size(self) -> str:
        return f"{self.d.value:g}"

    @property
    def part(self) -> str:
        return f'SolidRivet("{self.name}", length={self.lengths[0]:g}*mm)'

    def extra(self) -> dict:
        return {"lengths": _lengths_text(self.lengths),
                "allowance": f"the closing head: L = grip + {self.allowance[0]:g} to {self.allowance[1]:g} x d ({RIVET_ALLOWANCE})"}


@dataclass(frozen=True, repr=False)
class BlindRivetSpec(_BoughtIn):
    """An open end blind rivet (ISO 15977, aluminium body, steel mandrel): body `d`, head `dk` x `k`, its hole `hole`,
    and the grip range (min, max) of each stock length, `grips` ((length, min, max), ...) mm."""

    kind: ClassVar[str] = "blind_rivet"
    aliases: ClassVar[tuple[str, ...]] = ("blind rivet", "pop rivet", "pull rivet")
    needs: ClassVar[tuple[str, ...]] = ("blind", "pop", "pull", "15977")

    name: str
    d: Quantity
    dk: Quantity
    k: Quantity
    hole: Quantity
    grips: tuple = ()
    source: str = field(default="", compare=False)

    @property
    def lengths(self) -> tuple:
        return tuple(g[0] for g in self.grips)

    @property
    def size(self) -> str:
        return f"{self.d.value:g}"

    @property
    def part(self) -> str:
        return f'BlindRivet("{self.name}", length={self.lengths[0]:g}*mm)'

    def extra(self) -> dict:
        return {"grips": ", ".join(f"{l:g}: {a:g}-{b:g}" for l, a, b in self.grips) + "mm"}


@dataclass(frozen=True, repr=False)
class SleeveSpec(_BoughtIn):
    """A spacer sleeve: a precision steel tube `od` x `wall` (its bore `od - 2 wall`), cut to the length a stack
    needs, for bolts up to `thread`."""

    kind: ClassVar[str] = "spacer_sleeve"
    aliases: ClassVar[tuple[str, ...]] = ("spacer sleeve", "spacer", "spacers", "sleeve", "spacer tube", "bush")
    needs: ClassVar[tuple[str, ...]] = ("spacer", "spacers", "sleeve", "10305", "bush")

    name: str
    od: Quantity
    wall: Quantity
    thread: Bolt
    source: str = field(default="", compare=False)

    @property
    def bore(self) -> float:
        return self.od.value - 2 * self.wall.value

    @property
    def stock(self) -> str:
        """The piece a sleeve is cut from, as the cut list orders it."""
        return (f"cut from steel tube {self.od.value:g} x {self.wall.value:g} (EN 10305-1), sold by the 6m length "
                f"(mill lengths 5 to 7m; {TUBE_STOCK.title.split(',')[0]})")

    @property
    def part(self) -> str:
        return f'Sleeve("{self.name}", length=10*mm)'


# --- the tables -----------------------------------------------------------------------------------------------------

#        bolt, P, b (ISO 4014), s, k, dw (grade A)
_HEX = {M3: (0.5, 12, 5.5, 2.0, 4.57), M4: (0.7, 14, 7.0, 2.8, 5.88), M5: (0.8, 16, 8.0, 3.5, 6.88),
        M6: (1.0, 18, 10.0, 4.0, 8.88), M8: (1.25, 22, 13.0, 5.3, 11.63), M10: (1.5, 26, 16.0, 6.4, 14.63)}
_STEPS = (6, 8, 10, 12, 16, 20, 25, 30, 35, 40, 45, 50, 55, 60, 65, 70, 80, 90, 100)
_RANGE_4014 = {M3: (20, 30), M4: (25, 40), M5: (25, 50), M6: (30, 60), M8: (40, 80), M10: (45, 100)}
# ISO 4014 M8: Westfield's stock lengths from ISO 4014's 40mm (WESTFIELD_M8); the other sizes ISO 4014's own range
_M8_4014 = tuple(float(v) for v in (40, 45, 50, 55, 60, 65, 70, 75, 80, 85, 90, 95, 100, 110, 115, 120, 125, 130,
                                    135, 140, 145, 150, 160, 170, 180, 190, 200))
_RANGE_4017 = {M3: (6, 30), M4: (8, 40), M5: (10, 50), M6: (12, 60), M8: (16, 80), M10: (20, 100)}


def _hex(bolt: Bolt, standard: str) -> HexBoltSpec:
    p, b, s, k, dw = _HEX[bolt]
    lo, hi = (_RANGE_4014 if standard == "ISO 4014" else _RANGE_4017)[bolt]
    src = ISO_4014 if standard == "ISO 4014" else ISO_4017
    lengths = _M8_4014 if (bolt, standard) == (M8, "ISO 4014") else tuple(float(v) for v in _STEPS if lo <= v <= hi)
    return HexBoltSpec(f"{standard} {bolt.name}", standard, bolt, _s(p, src), _s(s, src), _s(k, src),
                       _s(dw, ISO_4017), _s(b, ISO_4014) if standard == "ISO 4014" else None, lengths)


HEX_BOLTS = {spec.name: spec for spec in (_hex(b, std) for std in ("ISO 4014", "ISO 4017") for b in _HEX)}

#        s, m max (ISO 4032), h max, m min (ISO 7040), dw
_NUTS = {M3: (5.5, 2.4, 4.5, 2.15, 4.57), M4: (7.0, 3.2, 6.0, 2.9, 5.88), M5: (8.0, 4.7, 6.8, 4.4, 6.88),
         M6: (10.0, 5.2, 8.0, 4.9, 8.88), M8: (13.0, 6.8, 9.5, 6.44, 11.63), M10: (16.0, 8.4, 11.9, 8.04, 14.63),
         M12: (18.0, 10.8, 14.9, 10.37, 16.63)}  # M12: the nut of ISO 7379's 16 M12 shoulder bolt


def _nut(bolt: Bolt, standard: str) -> NutSpec:
    s, m, h, m_min, dw = _NUTS[bolt]
    if standard == "ISO 4032":
        return NutSpec(f"ISO 4032 {bolt.name}", standard, bolt, _s(s, ISO_4032), _s(m, ISO_4032), _s(m, ISO_4032),
                       _s(dw, ISO_7040))
    return NutSpec(f"ISO 7040 {bolt.name}", standard, bolt, _s(s, ISO_7040), _s(h, ISO_7040), _s(m_min, ISO_7040),
                   _s(dw, ISO_7040))


NUTS = {spec.name: spec for spec in (_nut(b, std) for std in ("ISO 4032", "ISO 7040") for b in _NUTS)}

# M14 and M16, the sizes of the washers that clear ISO 7379's 13 and 16 shoulders (not catalog bolts): ISO 4762 heads
# 21 x 14 and 24 x 16mm, ISO 4032 nuts 21mm across flats, 12.8mm high and 24mm, 14.8mm (Torqbolt's table, `ISO_4032`),
# ISO 261 coarse pitch 2mm
_M14 = Bolt(name="M14", d=14 * mm, head_d=21.0 * mm, head_h=14.0 * mm, nut_af=21.0 * mm, nut_h=12.8 * mm,
            pitch=2.0 * mm)
_M16 = Bolt(name="M16", d=16 * mm, head_d=24.0 * mm, head_h=16.0 * mm, nut_af=24.0 * mm, nut_h=14.8 * mm,
            pitch=2.0 * mm)

#        d1, d2, h: ISO 7089 normal, ISO 7093 large. 12 to 16 are the washers over a 13 and a 16 shoulder; 14 is each
#        standard's non-preferred size (ISO 7093-1's Table 2). ISO 7093-1 M5 is 1.0 thick (Table 1; DIN 9021's is 1.2)
_WASHERS = {"ISO 7089": {M3: (3.2, 7, 0.5), M4: (4.3, 9, 0.8), M5: (5.3, 10, 1.0), M6: (6.4, 12, 1.6),
                         M8: (8.4, 16, 1.6), M10: (10.5, 20, 2.0), M12: (13.0, 24, 2.5), _M14: (15.0, 28, 2.5),
                         _M16: (17.0, 30, 3.0)},
            "ISO 7093": {M3: (3.2, 9, 0.8), M4: (4.3, 12, 1.0), M5: (5.3, 15, 1.0), M6: (6.4, 18, 1.6),
                         M8: (8.4, 24, 2.0), M10: (10.5, 30, 2.5), M12: (13.0, 37, 3.0), _M14: (15.0, 44, 3.0),
                         _M16: (17.0, 50, 3.0)}}


def _washer(bolt: Bolt, standard: str) -> WasherSpec:
    d1, d2, h = _WASHERS[standard][bolt]
    src = ISO_7089 if standard == "ISO 7089" else ISO_7093
    return WasherSpec(f"{standard} {bolt.d.value:g}", standard, bolt, _s(d1, src), _s(d2, src), _s(h, src))


WASHERS = {spec.name: spec for spec in (_washer(b, std) for std in _WASHERS for b in _WASHERS[std])}

#        shoulder, thread, b, dk, k, lengths (Ganter's for the shoulder of that thread), source
_SHOULDERS = (
    (4.0, M3, 7.0, 7.0, 3.0, (4, 5, 6, 8, 10, 12, 16, 20, 25, 30), GANTER_7379),
    (5.0, M4, 8.0, 9.0, 4.0, (5, 6, 8, 10, 12, 16, 20, 25, 30, 40), GANTER_7379),
    (6.5, M5, 9.75, 10.0, 4.5, (10, 12, 16, 20, 25, 30, 35, 40, 45, 50, 55, 60, 65, 70, 80), ISO_7379),
    (8.0, M6, 11.25, 13.0, 5.5, (16, 20, 25, 30, 35, 40, 45, 50, 55, 60, 65, 70, 80, 90, 100), ISO_7379),
    (10.0, M8, 13.25, 16.0, 7.0, (16, 20, 25, 30, 35, 40, 45, 50, 55, 60, 65, 70, 80, 90, 100), ISO_7379),
    (13.0, M10, 16.4, 18.0, 9.0, (16, 20, 25, 30, 35, 40, 45, 50, 55, 60, 65, 70, 80, 90, 100), ISO_7379),
    (16.0, M12, 18.4, 24.0, 11.0, (25, 30, 35, 40, 45, 50, 55, 60, 65, 70, 80, 90, 100), ISO_7379),
)
SHOULDER_BOLTS = {f"ISO 7379 {d:g} {t.name}": ShoulderBoltSpec(
    f"ISO 7379 {d:g} {t.name}", _s(d, src), t, _s(b, src), _s(dk, src), _s(k, src), tuple(float(v) for v in ls))
    for d, t, b, dk, k, ls, src in _SHOULDERS}

_CHICAGO_STEPS = (12, 16, 20, 25, 30, 35, 40, 45, 50)
CHICAGO_SCREWS = {
    "CHICAGO M4": ChicagoScrewSpec("CHICAGO M4", M4, _s(6.0, ACCU_BARREL), _s(10.5, ACCU_BARREL), _s(4.0, ACCU_BARREL),
                                   _s(2.0, CHICAGO_GRIP), tuple(float(v) for v in _CHICAGO_STEPS),
                                   engage=_s(9.5, ACCU_BARREL)),
    "CHICAGO M5": ChicagoScrewSpec("CHICAGO M5", M5, _s(6.5, CHICAGO_TYPICAL), _s(12.0, CHICAGO_TYPICAL),
                                   _s(2.0, CHICAGO_TYPICAL), _s(2.0, CHICAGO_GRIP),
                                   tuple(float(v) for v in _CHICAGO_STEPS), engage=_s(9.5, CHICAGO_ENGAGE)),
    "CHICAGO M6": ChicagoScrewSpec("CHICAGO M6", M6, _s(9.0, CHICAGO_TYPICAL), _s(15.0, CHICAGO_TYPICAL),
                                   _s(3.0, CHICAGO_TYPICAL), _s(2.0, CHICAGO_GRIP),
                                   tuple(float(v) for v in _CHICAGO_STEPS), engage=_s(9.5, CHICAGO_ENGAGE)),
}

#        d, dk, k (DIN 660)
_RIVETS = ((3.0, 5.2, 1.8), (4.0, 7.0, 2.4), (5.0, 8.8, 3.0), (6.0, 10.5, 3.6), (8.0, 14.0, 4.8))
_RIVET_STEPS = (4, 5, 6, 8, 10, 12, 14, 16, 18, 20, 22, 25, 28, 30, 35, 40)
RIVETS = {f"DIN 660 {d:g}": RivetSpec(f"DIN 660 {d:g}", _s(d, DIN_660), _s(dk, DIN_660), _s(k, DIN_660),
                                      (1.3, 1.6), tuple(float(v) for v in _RIVET_STEPS if v >= d))
          for d, dk, k in _RIVETS}

#        d, dk max, k max, hole (dh1 min), grips {length: (min, max)} (fasten.it)
_BLIND = (
    (3.2, 6.7, 1.3, 3.3, ((6, 1, 3), (8, 3, 5), (10, 5, 6.5), (12, 6.5, 8.5), (16, 8.5, 12.5), (20, 12.5, 16.5),
                          (25, 16.5, 21))),
    (4.0, 8.4, 1.7, 4.1, ((6, 1.5, 2.5), (8, 2.5, 4), (10, 4, 6), (12, 6, 8), (16, 8, 12), (20, 12, 15), (25, 15, 20),
                          (30, 20, 25))),
    (4.8, 10.1, 2.0, 4.9, ((6, 1.5, 2.5), (8, 2.5, 4), (10, 4, 6), (12, 6, 8), (16, 8, 12), (20, 12, 15),
                           (25, 15, 20), (30, 20, 25))),
    (5.0, 10.5, 2.1, 5.1, ((6, 1.5, 2.5), (8, 2.5, 4), (10, 4, 6), (12, 6, 8), (16, 8, 12), (20, 12, 15),
                           (25, 15, 20), (30, 20, 25))),
    (6.4, 13.4, 2.7, 6.5, ((12, 3, 6), (16, 6, 10), (20, 10, 14), (25, 14, 18), (30, 18, 23))),
)
BLIND_RIVETS = {f"ISO 15977 {d:g}": BlindRivetSpec(
    f"ISO 15977 {d:g}", _s(d, ISO_15977), _s(dk, ISO_15977), _s(k, ISO_15977), _s(hole, ISO_15977),
    tuple((float(l), float(a), float(b)) for l, a, b in grips)) for d, dk, k, hole, grips in _BLIND}
BLIND_GRIP_SOURCE = ISO_15977_GRIP

#        od x wall, the largest bolt it clears at ISO 273's medium hole
#        (18 x 2 and 20 x 1.5: bores 14 and 17, over ISO 7379's 13 and 16 shoulders)
_TUBES = ((6, 1.0, M3), (8, 1.5, M4), (8, 1.0, M5), (10, 1.5, M6), (12, 1.5, M8), (16, 2.5, M10), (18, 2.0, M12),
          (20, 1.5, _M14))
SLEEVES = {f"TUBE {od:g}x{w:g}": SleeveSpec(f"TUBE {od:g}x{w:g}", _s(od, TUBE_RANGE), _s(w, TUBE_RANGE), b)
           for od, w, b in _TUBES}

# --- lookups --------------------------------------------------------------------------------------------------------


def _key(name) -> str | None:
    return " ".join(name.strip().upper().replace("_", " ").split()) if isinstance(name, str) else None


def _find(table: dict, what: str, name, own: str):
    key = _key(name)
    found = {_key(k): v for k, v in table.items()}
    if key not in found:
        _refuse(what, name, ", ".join(table), own)
    return found[key]


def hex_bolt(name: str = "ISO 4017 M8") -> HexBoltSpec:
    """`hex_bolt("ISO 4014 M8")`: a hex bolt by its standard and size."""
    return _find(HEX_BOLTS, "HexBolt", name, "HexBolt(spec=HexBoltSpec(...))")


def nut(name: str = "ISO 7040 M8") -> NutSpec:
    """`nut("ISO 7040 M8")`: a hex nut (ISO 4032) or a nyloc (ISO 7040) by its standard and size."""
    return _find(NUTS, "HexNut", name, "HexNut(spec=NutSpec(...))")


def washer(name: str = "ISO 7089 8") -> WasherSpec:
    """`washer("ISO 7089 8")`: a plain washer by its standard and size (the bolt's d)."""
    key = _key(name)
    if isinstance(key, str) and key.split()[-1].startswith("M"):  # "ISO 7089 M8" reads as "ISO 7089 8"
        key = key.rsplit(" ", 1)[0] + " " + key.split()[-1][1:]
    return _find(WASHERS, "Washer", key if key in {_key(k) for k in WASHERS} else name,
                 "Washer(spec=WasherSpec(...))")


def shoulder_bolt(name: str = "ISO 7379 10 M8") -> ShoulderBoltSpec:
    """`shoulder_bolt("ISO 7379 10 M8")`: by its shoulder and thread."""
    return _find(SHOULDER_BOLTS, "ShoulderBolt", name, "ShoulderBolt(spec=ShoulderBoltSpec(...))")


def chicago_screw(name: str = "CHICAGO M5") -> ChicagoScrewSpec:
    return _find(CHICAGO_SCREWS, "ChicagoScrew", name, "ChicagoScrew(spec=ChicagoScrewSpec(...))")


def rivet(name: str = "DIN 660 5") -> RivetSpec:
    return _find(RIVETS, "SolidRivet", name, "SolidRivet(spec=RivetSpec(...))")


def blind_rivet(name: str = "ISO 15977 4.8") -> BlindRivetSpec:
    return _find(BLIND_RIVETS, "BlindRivet", name, "BlindRivet(spec=BlindRivetSpec(...))")


def sleeve(name: str = "TUBE 12x1.5") -> SleeveSpec:
    return _find(SLEEVES, "Sleeve", name, "Sleeve(spec=SleeveSpec(...))")


def sleeve_for(thread: Bolt) -> SleeveSpec:
    """The catalogue's sleeve for a bolt of `thread`: the smallest that clears it."""
    for spec in SLEEVES.values():
        if spec.thread.d.value >= thread.d.value - 1e-9:
            return spec
    raise PartError(f"no spacer sleeve in aicad.parts clears an {thread.name} bolt: it has "
                    f"{', '.join(SLEEVES)}; a sleeve of your own is Sleeve(spec=SleeveSpec(...))")


def any_spec(name: str):
    """A fastener spec by its name, whatever its kind (`Pivot(fastener=...)`)."""
    key = _key(name)
    for table in (HEX_BOLTS, SHOULDER_BOLTS, CHICAGO_SCREWS, RIVETS, BLIND_RIVETS):
        found = {_key(k): v for k, v in table.items()}
        if key in found:
            return found[key]
    _refuse("Pivot fastener", name, "the hex bolts (ISO 4014 M8), shoulder bolts (ISO 7379 10 M8), Chicago screws "
            "(CHICAGO M5) and rivets (DIN 660 5, ISO 15977 4.8)", "a spec of your own: Pivot(fastener=HexBoltSpec(...))")


ITEMS = [*HEX_BOLTS.values(), *NUTS.values(), *WASHERS.values(), *SHOULDER_BOLTS.values(), *CHICAGO_SCREWS.values(),
         *RIVETS.values(), *BLIND_RIVETS.values(), *SLEEVES.values()]

__all__ = ["BLIND_RIVETS", "BlindRivetSpec", "CHICAGO_SCREWS", "ChicagoScrewSpec", "HEX_BOLTS", "HexBoltSpec", "NUTS",
           "NutSpec", "RIVETS", "RivetSpec", "SHOULDER_BOLTS", "SLEEVES", "ShoulderBoltSpec", "SleeveSpec", "WASHERS",
           "WasherSpec", "any_spec", "blind_rivet", "chicago_screw", "hex_bolt", "nut", "rivet", "shoulder_bolt",
           "sleeve", "sleeve_for", "washer"]
