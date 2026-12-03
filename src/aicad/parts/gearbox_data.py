"""Gearbox hardware, bought (hardware spec §5, third bullet): retaining rings (circlips) for shafts DIN 471 and bores
DIN 472 with their grooves, rotary shaft lip seals DIN 3760 form A (ISO 6194-1), shim rings DIN 988, screw plugs with
collar DIN 908 and their sealing rings DIN 7603 form A, and a maker's breather cap (Ganter GN 552.1). Every dimension
is a `Sourced` value; what no page read gave sits on a `typical` source that says what it was drawn from.

Read on 2026-10-28 (WebFetch): Westfield Fasteners' DIN 471 table, fasten.it's DIN 472, DIN 908 and DIN 7603 tables,
an SKF DIN 3760 seal listing with its fitting notes (Hoffmann K43 494), Polymax's oil seal tolerance chart (the housing
H8, the shaft h11 and the seal's outside allowance, as ISO 6194-1 gives them), Westfield's and Böllhoff's DIN 988
sheets (the thickness and diameter tolerances, the inside diameters) with Lemu's and Horst's listings for the pairs,
and Ganter's GN 552.1 page.

The parts that place them are `aicad.parts.gearbox`; `mech.fits_ok` reads a seal's outside against its bore and the
journal it runs on (`aicad.kits.mech.kernel.fits_measured`). Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass, field
from typing import ClassVar

from aicad.cards._core import Source, sourced
from aicad.core.units import Quantity, m, mm, s
from aicad.parts.data import _BoughtIn, _refuse
from aicad.parts.data import _find

_DAY = "read 2026-10-28 (hardware spec §5)"

# --- sources --------------------------------------------------------------------------------------------------------

DIN_471 = Source("DIN 471 retaining rings for shafts, normal type (Westfield Fasteners' table)", "d1; the ring s, "
                 "d3, b; the groove d2, m, t, n", "public", url="https://westfieldfasteners.co.uk/Standards/Clip-CircExt.pdf",
                 note=f"{_DAY}; the page's headers read garbled: the columns mapped by DIN 471's own order and checked "
                      "against its n = 3t rows")
DIN_472 = Source("DIN 472 retaining rings for bores, normal type (fasten.it's table, DIN 472:2011)", "d1; the ring s, "
                 "d3, b; the groove d2, m, n min", "public", url="https://fasten.it/en/Norms/Norm/DIN 472", note=_DAY)
CIRCLIP_LOAD = Source("a retaining ring's thrust capacity", "DIN 471/472's F_N (the groove's) and F_R (the ring's)",
                      "typical", note="not read: neither table page prints the load columns; check the maker's "
                                      "(Seeger, Rotor Clip) for a thrust the ring carries")
SKF_3760 = Source("SKF radial shaft seals to DIN 3760, forms A and AS (Hoffmann Group listing K43 494)", "the sizes d1 "
                  "x d2 x b; the housing bore H8, the shaft h11, Ra 0.2 to 0.8µm, up to 14 m/s", "maker",
                  url="https://static.mercateo.com/78/9a5f0255457b4f298630c80399569d87/pdf/K43_494.pdf",
                  note=f"{_DAY}; NBR, a steel insert and a garter spring, -40 to +100°C")
SKF_3760_50 = Source("SKF radial shaft seals to DIN 3760, for shafts 32 to 50mm (Hoffmann Group listing K43 495)",
                     "d1 x d2 x b, forms A and AS; up to 14 m/s", "maker",
                     url="https://static.mercateo.com/ab/6715628f59964c43b03f9b0253534f7a/pdf/K43_495.pdf",
                     note="read 2026-12-03 (#59.3), the sheet after K43 494; its 100 sizes as listed (no 38x55x8 "
                          "or 38x62x7: 38x55x7 and 38x62x10); shafts over 50mm: no sheet could be found")
ISO_6194 = Source("ISO 6194-1 rotary shaft lip seals: tolerances (Polymax's oil seal tolerance chart)", "the housing "
                  "bore (H8), the shaft (h11), the seal's press-fit allowance on its outside, a rubber-covered case",
                  "public", url="https://www.polymax.co.uk/media/documents/Oil_Seal_Tolerance_Chart_Polymax.pdf",
                  note=f"{_DAY}; the chart's house and shaft rows are ISO 286's H8 and h11 to the micron")
SHAFT_HARDNESS = Source("a lip seal's shaft surface", "45 to 60 HRC, plunge ground with no lead (DIN 3760's and the seal "
                        "makers' usual counsel)", "typical",
                        note="SKF's listing gives the roughness, not the hardness: the hardness and the lead are "
                             "remembered; check your seal maker's page")
DIN_988 = Source("DIN 988 shim rings (Westfield Fasteners' table)", "d1 D12, d2 d12, the thicknesses 0.1 to 2mm (nom = "
                 "max)", "public", url="https://www.westfieldfasteners.co.uk/Standards/Washer-ShimDIN988-M.html",
                 note=f"{_DAY}; Böllhoff's DIN 988 sheet lists the same inside diameters")
DIN_988_PAIRS = Source("DIN 988 shim rings: the d1 x d2 pairs", "25x35, 37x47 and 42x52 read from stockists' listings "
                       "(Lemu, Horst); the others DIN 988's series as remembered", "typical",
                       url="https://www.lemu.dk/en/product/42x52x0-1-din-988-steel-shim-ring-id-2732042010",
                       note="Westfield's and Böllhoff's tables print the pairs side by side unpaired: check your "
                            "stockist's list")
DIN_908 = Source("DIN 908 hexagon socket screw plugs with collar, fine thread (fasten.it's table, 2012 edition)",
                 "d1; the collar d2 and c; the thread length i, overall L, the socket s and its depth t", "public",
                 url="https://www.fasten.it/fr/norms/norm/din_908", note=_DAY)
DIN_7603 = Source("DIN 7603 sealing rings (fasten.it's table)", "d1 x d2 x s", "public",
                  url="https://fasten.it/en/norms/norm/din_7603",
                  note=f"{_DAY}; form A (flat), copper: the table gives the sizes, the form and the material are the "
                       "usual order")
GANTER_552 = Source("Ganter GN 552.1 breather caps with sealing disk, plastic", "d1 31 (the cap), the thread d2 "
                    "M16x1.5, l1 10 (the thread), l2 30 (overall), opening at 10 or 100 mbar, to 100°C", "maker",
                    url="https://ganternorm.com/en/products/quick-finder/GN-552.1-Breather-caps-with-sealing-disk-"
                        "Plastic?q=552",
                    note=f"{_DAY}; the page's combined row maps d3/d4 loosely: the cap's height is read as l2 - l1; "
                         "an NBR seal comes with it")

# --- the specs ------------------------------------------------------------------------------------------------------


def _s(v: float, src: Source):
    return sourced(v * mm, src)


@dataclass(frozen=True, repr=False)
class CirclipSpec(_BoughtIn):
    """A retaining ring: `standard` "DIN 471" (external, on a shaft `d1`) or "DIN 472" (internal, in a bore `d1`),
    `s` thick, `b` its radial width at the lugs' far side; its groove's diameter `d2` (under the shaft's, over the
    bore's), width `m` (H13) and the least margin `n` from the groove to the shaft's or bore's end (the collar the
    thrust shears)."""

    kind: ClassVar[str] = "circlip"
    aliases: ClassVar[tuple[str, ...]] = ("circlip", "circlips", "retaining ring", "snap ring", "seeger ring")
    needs: ClassVar[tuple[str, ...]] = ("circlip", "circlips", "retaining", "snap", "seeger", "471", "472")

    name: str
    standard: str
    d1: Quantity
    s: Quantity
    b: Quantity
    d2: Quantity
    m: Quantity
    n: Quantity
    source: str = field(default="", compare=False)

    @property
    def external(self) -> bool:
        """A shaft's ring (DIN 471): its groove cut into the shaft, under `d1`."""
        return self.standard == "DIN 471"

    @property
    def depth(self) -> float:
        """The groove's depth, mm: `(d1 - d2) / 2` on a shaft, `(d2 - d1) / 2` in a bore."""
        return abs(self.d1.value - self.d2.value) / 2

    @property
    def size(self) -> str:
        return f"{self.d1.value:g}"

    @property
    def part(self) -> str:
        return f'Circlip("{self.name}")'

    @property
    def groove(self) -> str:
        """Its groove, as the catalogue line prints it."""
        return (f"d2 {self.d2.value:g} x m {self.m.value:g}mm (H13), at least n {self.n.value:g}mm from the "
                f"{'shaft' if self.external else 'bore'}'s end")

    def extra(self) -> dict:
        return {"groove": self.groove, "load": f"its thrust capacity is not read ({CIRCLIP_LOAD.note})"}


@dataclass(frozen=True, repr=False)
class LipSealSpec(_BoughtIn):
    """A rotary shaft lip seal DIN 3760 form A (rubber-covered outside, one spring-loaded lip): shaft `d1`, outside
    `D`, width `b`; `speed` its most surface speed at the lip (m/s). It is pressed into an H8 bore and runs on an h11
    journal (`HOUSING`, `JOURNAL`), Ra 0.2 to 0.8µm, hardened (`SHAFT_HARDNESS`)."""

    kind: ClassVar[str] = "lip_seal"
    aliases: ClassVar[tuple[str, ...]] = ("lip seal", "oil seal", "shaft seal", "rotary seal", "radial shaft seal",
                                          "simmerring")
    needs: ClassVar[tuple[str, ...]] = ("seal", "seals", "lip", "3760", "6194", "simmerring")
    HOUSING: ClassVar[str] = "H8"
    JOURNAL: ClassVar[str] = "h11"

    name: str
    d1: Quantity
    D: Quantity
    b: Quantity
    speed: Quantity
    source: str = field(default="", compare=False)

    @property
    def size(self) -> str:
        return f"{self.d1.value:g}x{self.D.value:g}x{self.b.value:g}"

    @property
    def part(self) -> str:
        return f'LipSeal("{self.name}")'

    def od_limits(self) -> tuple[float, float]:
        """`(upper, lower)` mm: its outside's deviations, a rubber-covered case's press-fit allowance (ISO 6194-1)."""
        return seal_od(self.D.value)

    def surface_speed(self, rpm: float) -> float:
        """The lip's sliding speed (m/s) on its shaft at `rpm`."""
        return math.pi * self.d1.value / 1000 * rpm / 60

    @property
    def speed_ms(self) -> float:
        """Its most surface speed, m/s."""
        return self.speed.value / 1000

    @property
    def fitting(self) -> str:
        """How it is fitted, as the catalogue line prints it: its bore's and its journal's classes, its outside."""
        upper, lower = self.od_limits()
        return (f"bore {self.HOUSING}, journal {self.JOURNAL} Ra 0.2-0.8µm, {SHAFT_HARDNESS.where}; its outside "
                f"+{upper:g}/+{lower:g}mm")

    def extra(self) -> dict:
        return {"fitting": self.fitting}


@dataclass(frozen=True, repr=False)
class ShimSpec(_BoughtIn):
    """A shim ring DIN 988: inside `d1` (D12), outside `d2` (d12), in the stock `thicknesses` (mm, nominal = max)."""

    kind: ClassVar[str] = "shim"
    aliases: ClassVar[tuple[str, ...]] = ("shim", "shims", "shim ring", "shim washer", "passscheibe")
    needs: ClassVar[tuple[str, ...]] = ("shim", "shims", "988", "passscheibe")

    name: str
    d1: Quantity
    d2: Quantity
    thicknesses: tuple = ()
    source: str = field(default="", compare=False)

    @property
    def size(self) -> str:
        return f"{self.d1.value:g}x{self.d2.value:g}"

    @property
    def part(self) -> str:
        return f'Shim("{self.name}", s={self.thicknesses[0]:g}*mm)'

    def extra(self) -> dict:
        return {"thicknesses": ", ".join(f"{t:g}" for t in self.thicknesses) + "mm (nominal = max; d1 D12, d2 d12)"}


@dataclass(frozen=True, repr=False)
class ScrewPlugSpec(_BoughtIn):
    """A screw plug with collar DIN 908 (a hexagon socket): its fine `thread` (a designation, `M16x1.5`) `d` across,
    `i` long; the collar `dk` x `k`; `length` overall; the socket `s` across flats, `t` deep. Sealed by a DIN 7603
    ring under its collar (`ring`, the ring's name)."""

    kind: ClassVar[str] = "screw_plug"
    aliases: ClassVar[tuple[str, ...]] = ("screw plug", "oil plug", "drain plug", "filler plug", "plug")
    needs: ClassVar[tuple[str, ...]] = ("plug", "plugs", "drain", "908", "910")
    grade: ClassVar[str] = "5.8"

    name: str
    thread: str
    d: Quantity
    pitch: Quantity
    i: Quantity
    dk: Quantity
    k: Quantity
    length: Quantity
    s: Quantity
    t: Quantity
    ring: str = ""
    source: str = field(default="", compare=False)

    @property
    def size(self) -> str:
        return self.thread

    @property
    def part(self) -> str:
        return f'ScrewPlug("{self.name}")'

    def extra(self) -> dict:
        return {"ring": f"sealed by {self.ring} under its collar" if self.ring else "no ring named"}


@dataclass(frozen=True, repr=False)
class SealingRingSpec(_BoughtIn):
    """A sealing ring DIN 7603 form A (flat, copper): `d1` x `d2` x `s`."""

    kind: ClassVar[str] = "sealing_ring"
    aliases: ClassVar[tuple[str, ...]] = ("sealing ring", "sealing washer", "copper washer", "crush washer")
    needs: ClassVar[tuple[str, ...]] = ("sealing", "copper", "crush", "7603")

    name: str
    d1: Quantity
    d2: Quantity
    s: Quantity
    source: str = field(default="", compare=False)

    @property
    def size(self) -> str:
        return f"{self.d1.value:g}x{self.d2.value:g}x{self.s.value:g}"

    @property
    def part(self) -> str:
        return f'SealingRing("{self.name}")'


@dataclass(frozen=True, repr=False)
class BreatherSpec(_BoughtIn):
    """A breather cap (a maker's): its `thread` (a designation) `d` across, `i` long under its seat; the cap `cap_d`
    across, `cap_h` over its seat; it opens at `opening` (mbar). It comes with its own seal."""

    kind: ClassVar[str] = "breather"
    aliases: ClassVar[tuple[str, ...]] = ("breather", "breather cap", "vent plug", "vent", "breather plug")
    needs: ClassVar[tuple[str, ...]] = ("breather", "vent", "552")

    name: str
    thread: str
    d: Quantity
    pitch: Quantity
    i: Quantity
    cap_d: Quantity
    cap_h: Quantity
    opening: float = 100.0
    source: str = field(default="", compare=False)

    @property
    def size(self) -> str:
        return self.thread

    @property
    def part(self) -> str:
        return f'Breather("{self.name}")'

    def extra(self) -> dict:
        return {"opening": f"{self.opening:g} mbar; its NBR seal comes with it"}


# --- the tables -----------------------------------------------------------------------------------------------------

#        d1: s, d3 (free), b, d2 (groove), m, t, n (DIN 471, Westfield)
_471 = {8: (0.8, 7.4, 1.5, 7.6, 0.9, 0.2, 0.6), 10: (1.0, 9.3, 1.8, 9.6, 1.1, 0.2, 0.6),
        12: (1.0, 11.0, 1.8, 11.5, 1.1, 0.25, 0.8), 14: (1.0, 12.9, 2.1, 13.4, 1.1, 0.3, 0.9),
        15: (1.0, 13.8, 2.2, 14.3, 1.1, 0.35, 1.1), 16: (1.0, 14.7, 2.2, 15.2, 1.1, 0.4, 1.2),
        17: (1.0, 15.7, 2.3, 16.2, 1.1, 0.4, 1.2), 18: (1.2, 16.5, 2.4, 17.0, 1.3, 0.5, 1.5),
        20: (1.2, 18.5, 2.6, 19.0, 1.3, 0.5, 1.5), 22: (1.2, 20.5, 2.8, 21.0, 1.3, 0.5, 1.5),
        24: (1.2, 22.2, 3.0, 22.9, 1.3, 0.55, 1.7), 25: (1.2, 23.2, 3.0, 23.9, 1.3, 0.55, 1.7),
        28: (1.5, 25.9, 3.2, 26.6, 1.6, 0.7, 2.1), 30: (1.5, 27.9, 3.5, 28.6, 1.6, 0.7, 2.1),
        32: (1.5, 29.6, 3.6, 30.3, 1.6, 0.85, 2.6), 35: (1.5, 32.2, 3.9, 33.0, 1.6, 1.0, 3.0),
        40: (1.75, 36.5, 4.4, 37.5, 1.85, 1.25, 3.8), 45: (1.75, 41.5, 4.7, 42.5, 1.85, 1.25, 3.8),
        50: (2.0, 45.8, 5.1, 47.0, 2.15, 1.5, 4.5)}
#        d1: s, d3 (free), b, d2 (groove), m, n (DIN 472, fasten.it)
_472 = {10: (1.0, 10.8, 1.4, 10.4, 1.1, 0.6), 12: (1.0, 13.0, 1.7, 12.5, 1.1, 0.8), 15: (1.0, 16.2, 2.0, 15.7, 1.1, 1.1),
        20: (1.0, 21.5, 2.3, 21.0, 1.1, 1.5), 22: (1.0, 23.5, 2.5, 23.0, 1.1, 1.5), 25: (1.2, 26.9, 2.7, 26.2, 1.3, 1.8),
        30: (1.2, 32.1, 3.0, 31.4, 1.3, 2.1), 35: (1.5, 37.8, 3.4, 37.0, 1.6, 3.0), 40: (1.75, 43.5, 3.9, 42.5, 1.85, 3.8),
        42: (1.75, 45.5, 4.1, 44.5, 1.85, 3.8), 47: (1.75, 50.5, 4.4, 49.5, 1.85, 3.8), 52: (2.0, 56.2, 4.7, 55.0, 2.15, 4.5),
        62: (2.0, 66.2, 5.5, 65.0, 2.15, 4.5), 72: (2.5, 76.5, 6.4, 75.0, 2.65, 4.5), 80: (2.5, 85.5, 7.0, 83.5, 2.65, 5.3)}


def _471_spec(d1: int) -> CirclipSpec:
    s, _, b, d2, m, _, n = _471[d1]
    return CirclipSpec(f"DIN 471 {d1}", "DIN 471", _s(d1, DIN_471), _s(s, DIN_471), _s(b, DIN_471), _s(d2, DIN_471),
                       _s(m, DIN_471), _s(n, DIN_471))


def _472_spec(d1: int) -> CirclipSpec:
    s, _, b, d2, m, n = _472[d1]
    return CirclipSpec(f"DIN 472 {d1}", "DIN 472", _s(d1, DIN_472), _s(s, DIN_472), _s(b, DIN_472), _s(d2, DIN_472),
                       _s(m, DIN_472), _s(n, DIN_472))


CIRCLIPS = {**{f"DIN 471 {d}": _471_spec(d) for d in _471}, **{f"DIN 472 {d}": _472_spec(d) for d in _472}}

#        d1 x D x b, form A (SKF's DIN 3760 listing)
_SEALS = ((10, 22, 7), (12, 22, 7), (12, 24, 7), (15, 24, 7), (15, 26, 7), (15, 35, 7), (17, 30, 7), (17, 35, 7),
          (17, 40, 7), (18, 30, 7), (20, 30, 7), (20, 32, 7), (20, 35, 7), (20, 40, 7), (20, 47, 7), (22, 32, 7),
          (22, 35, 7), (22, 40, 7), (22, 47, 7), (24, 35, 7), (25, 35, 7), (25, 40, 7), (25, 42, 7), (25, 47, 7),
          (25, 52, 7), (28, 40, 7), (28, 47, 7), (30, 40, 7), (30, 42, 7), (30, 47, 7), (30, 52, 7), (30, 62, 7))
#        #59.3: shafts 32 to 50mm, the next sheet of the same listing (SKF_3760_50)
_SEALS_50 = ((32, 42, 7), (32, 45, 7), (32, 47, 7), (32, 50, 8), (32, 50, 10), (32, 52, 7), (32, 62, 10), (33, 45, 7),
             (34, 62, 10), (35, 45, 7), (35, 47, 7), (35, 50, 7), (35, 50, 8), (35, 50, 10), (35, 52, 7), (35, 52, 8),
             (35, 52, 10), (35, 55, 7), (35, 55, 8), (35, 55, 10), (35, 56, 10), (35, 58, 10), (35, 62, 7),
             (35, 62, 8), (35, 62, 10), (35, 72, 10), (35, 72, 12), (35, 80, 12), (36, 47, 7), (36, 50, 7),
             (36, 52, 7), (38, 50, 7), (38, 52, 7), (38, 52, 8), (38, 55, 7), (38, 62, 10), (38, 72, 10), (40, 52, 7),
             (40, 52, 8), (40, 55, 7), (40, 55, 8), (40, 56, 8), (40, 58, 10), (40, 60, 10), (40, 62, 7), (40, 62, 8),
             (40, 62, 10), (40, 65, 10), (40, 68, 8), (40, 68, 10), (40, 72, 7), (40, 72, 10), (40, 80, 10),
             (42, 55, 7), (42, 55, 8), (42, 60, 7), (42, 62, 7), (42, 62, 8), (42, 62, 10), (42, 65, 10), (42, 72, 8),
             (42, 72, 10), (44, 60, 10), (44, 62, 10), (44, 65, 10), (45, 58, 7), (45, 60, 7), (45, 60, 8),
             (45, 60, 10), (45, 62, 7), (45, 62, 8), (45, 62, 10), (45, 65, 8), (45, 65, 10), (45, 72, 8),
             (45, 72, 10), (45, 75, 8), (45, 75, 10), (45, 80, 10), (45, 85, 10), (46, 65, 10), (48, 62, 8),
             (48, 65, 10), (48, 72, 7), (48, 72, 8), (48, 72, 10), (50, 62, 7), (50, 65, 8), (50, 65, 10), (50, 68, 8),
             (50, 68, 10), (50, 70, 10), (50, 72, 8), (50, 72, 10), (50, 72, 12), (50, 75, 10), (50, 80, 8),
             (50, 80, 10), (50, 85, 10), (50, 90, 10))
LIP_SEALS = {f"DIN 3760 A {d}x{D}x{b}": LipSealSpec(f"DIN 3760 A {d}x{D}x{b}", _s(d, src), _s(D, src), _s(b, src),
                                                    sourced(14 * m / s, src))
             for rows, src in ((_SEALS, SKF_3760), (_SEALS_50, SKF_3760_50)) for d, D, b in rows}

#        up to D: (lower, upper) mm, a rubber-covered outside's press-fit allowance (ISO 6194-1)
SEAL_OD_RUBBER = ((50, 0.15, 0.30), (80, 0.20, 0.35), (120, 0.20, 0.35), (180, 0.25, 0.45), (300, 0.25, 0.45),
                  (500, 0.30, 0.55))


def seal_od(D) -> tuple[float, float]:
    """`(upper, lower)` mm: a DIN 3760 form A seal's outside deviations at outside diameter `D` (mm), ISO 6194-1's
    rubber-covered case (`ISO_6194`)."""
    from aicad.core.iso286 import ToleranceError

    d = float(getattr(D, "value", D))
    for hi, lower, upper in SEAL_OD_RUBBER:
        if d <= hi + 1e-9:
            return upper, lower
    raise ToleranceError(f"ISO 6194-1's seal outside allowance here covers outside diameters up to "
                         f"{SEAL_OD_RUBBER[-1][0]:g}mm, got ⌀{d:g}", code="fit-not-in-table")


#        d1 x d2 (DIN 988); the thicknesses every pair is stocked in
_SHIM_PAIRS = ((10, 16), (12, 18), (14, 20), (15, 21), (16, 22), (17, 24), (18, 25), (20, 28), (22, 32), (25, 35),
               (28, 40), (30, 42), (32, 45), (35, 45), (37, 47), (40, 50), (42, 52), (45, 55), (50, 62), (55, 68),
               (60, 75))
SHIM_THICKNESSES = (0.1, 0.15, 0.2, 0.3, 0.5, 1.0, 2.0)
_READ_PAIRS = {(25, 35), (37, 47), (42, 52)}
SHIMS = {f"DIN 988 {a}x{b}": ShimSpec(f"DIN 988 {a}x{b}", _s(a, DIN_988 if (a, b) in _READ_PAIRS else DIN_988_PAIRS),
                                      _s(b, DIN_988 if (a, b) in _READ_PAIRS else DIN_988_PAIRS), SHIM_THICKNESSES)
         for a, b in _SHIM_PAIRS}

#        d1 x d2 x s (DIN 7603 form A, copper)
_RINGS = ((10, 14, 1.0), (12, 16, 1.5), (14, 18, 1.5), (16, 20, 1.5), (18, 22, 1.5), (20, 24, 1.5), (22, 27, 1.5),
          (24, 29, 2.0))
SEALING_RINGS = {f"DIN 7603 A {d1}x{d2}x{s:g}": SealingRingSpec(f"DIN 7603 A {d1}x{d2}x{s:g}", _s(d1, DIN_7603),
                                                                 _s(d2, DIN_7603), _s(s, DIN_7603))
                 for d1, d2, s in _RINGS}

#        thread: d, P, dk (d2), c, i, L, s, t (DIN 908); its ring
_PLUGS = {"M10x1": (10, 1.0, 14, 3, 8, 11, 5, 5, "DIN 7603 A 10x14x1"),
          "M12x1.5": (12, 1.5, 17, 3, 12, 15, 6, 7, "DIN 7603 A 12x16x1.5"),
          "M14x1.5": (14, 1.5, 19, 3, 12, 15, 6, 7, "DIN 7603 A 14x18x1.5"),
          "M16x1.5": (16, 1.5, 21, 3, 12, 15, 8, 7.5, "DIN 7603 A 16x20x1.5"),
          "M18x1.5": (18, 1.5, 23, 4, 12, 16, 8, 7.5, "DIN 7603 A 18x22x1.5"),
          "M20x1.5": (20, 1.5, 25, 4, 14, 18, 10, 7.5, "DIN 7603 A 20x24x1.5"),
          "M22x1.5": (22, 1.5, 27, 4, 14, 18, 10, 7.5, "DIN 7603 A 22x27x1.5"),
          "M24x1.5": (24, 1.5, 29, 4, 14, 18, 12, 7.5, "DIN 7603 A 24x29x2")}
SCREW_PLUGS = {f"DIN 908 {t}": ScrewPlugSpec(f"DIN 908 {t}", t, _s(d, DIN_908), _s(p, DIN_908), _s(i, DIN_908),
                                             _s(dk, DIN_908), _s(c, DIN_908), _s(length, DIN_908), _s(s, DIN_908),
                                             _s(t_, DIN_908), ring)
               for t, (d, p, dk, c, i, length, s, t_, ring) in _PLUGS.items()}

BREATHERS = {"GN 552.1-31-M16x1.5-100": BreatherSpec("GN 552.1-31-M16x1.5-100", "M16x1.5", _s(16, GANTER_552),
                                                     _s(1.5, GANTER_552), _s(10, GANTER_552), _s(31, GANTER_552),
                                                     _s(20, GANTER_552), 100.0)}

# --- lookups --------------------------------------------------------------------------------------------------------


def circlip(name: str = "DIN 471 25") -> CirclipSpec:
    """`circlip("DIN 471 25")`: a retaining ring by its standard and the shaft's (471) or bore's (472) diameter."""
    return _find(CIRCLIPS, "Circlip", name, "Circlip(spec=CirclipSpec(...))")


def lip_seal(name: str = "DIN 3760 A 25x40x7") -> LipSealSpec:
    """`lip_seal("DIN 3760 A 25x40x7")`, or `lip_seal("25x40x7")`: a lip seal by d1 x D x b."""
    if isinstance(name, str) and not name.strip().upper().startswith("DIN"):
        name = f"DIN 3760 A {name.strip()}"
    return _find(LIP_SEALS, "LipSeal", name, "LipSeal(spec=LipSealSpec(...))")


def shim(name: str = "DIN 988 42x52") -> ShimSpec:
    """`shim("DIN 988 42x52")`: a shim ring by d1 x d2 (its thickness is the part's `s`)."""
    return _find(SHIMS, "Shim", name, "Shim(spec=ShimSpec(...))")


def shim_for(d2, d1_over) -> ShimSpec:
    """The catalogue's shim of outside `d2` (mm: a bearing's outside, the bore it shims in) whose inside clears
    `d1_over` (mm: what passes through it), the largest such inside; refused when none."""
    d2 = float(getattr(d2, "value", d2))
    d1_over = float(getattr(d1_over, "value", d1_over))
    found = [s for s in SHIMS.values() if abs(s.d2.value - d2) < 1e-6 and s.d1.value > d1_over + 1e-9]
    if not found:
        _refuse("Shim", f"{d2:g} outside over {d1_over:g}", ", ".join(SHIMS), "Shim(spec=ShimSpec(...))")
    return max(found, key=lambda s: s.d1.value)


def screw_plug(name: str = "DIN 908 M16x1.5") -> ScrewPlugSpec:
    """`screw_plug("DIN 908 M16x1.5")`: a screw plug with collar by its thread."""
    return _find(SCREW_PLUGS, "ScrewPlug", name, "ScrewPlug(spec=ScrewPlugSpec(...))")


def sealing_ring(name: str = "DIN 7603 A 16x20x1.5") -> SealingRingSpec:
    """`sealing_ring("DIN 7603 A 16x20x1.5")`: a flat copper sealing ring by d1 x d2 x s."""
    return _find(SEALING_RINGS, "SealingRing", name, "SealingRing(spec=SealingRingSpec(...))")


def breather(name: str = "GN 552.1-31-M16x1.5-100") -> BreatherSpec:
    """`breather("GN 552.1-31-M16x1.5-100")`: a breather cap by the maker's designation."""
    return _find(BREATHERS, "Breather", name, "Breather(spec=BreatherSpec(...))")


ITEMS = [*CIRCLIPS.values(), *LIP_SEALS.values(), *SHIMS.values(), *SCREW_PLUGS.values(), *SEALING_RINGS.values(),
         *BREATHERS.values()]

__all__ = ["BREATHERS", "BreatherSpec", "CIRCLIPS", "CirclipSpec", "LIP_SEALS", "LipSealSpec", "SCREW_PLUGS",
           "SEALING_RINGS", "SHIMS", "SHIM_THICKNESSES", "ScrewPlugSpec", "SealingRingSpec", "ShimSpec", "breather",
           "circlip", "lip_seal", "screw_plug", "seal_od", "sealing_ring", "shim", "shim_for"]
