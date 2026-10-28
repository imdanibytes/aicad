"""Dowel pins, bought (hardware spec §3): parallel pins of hardened steel, ISO 8734 (type A, through hardened, m6),
and of unhardened steel, ISO 2338 (m6 or h8). Every dimension is a `Sourced` value; what no page read gave sits on a
`typical` source that says what it was drawn from.

Read on 2026-10-28 (WebFetch): the standards' own preview pages (iTeh: ISO 8734:1997 and ISO 2338:1997, Table 1: the
diameters, their tolerance class, the end chamfer (c ≈, each standard's own row) and the nominal length series; Table 2: hardness). Neither preview
printed each diameter's range of commercial lengths in a readable form: those ranges are typical (each diameter's
range as the standard's Table 1 and the stockists' lists usually give it, from memory), and a length outside a
diameter's range is refused with what the range is. The holes they go in are `hole.dowel` (the press side reamed H7,
eng-tips' dowel-hole practice; the slip side F7, typical). Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass, field
from typing import ClassVar

from aicad.cards._core import Source, sourced
from aicad.core.units import Quantity, mm
from aicad.parts.data import _BoughtIn, _refuse

_DAY = "read 2026-10-28 (hardware spec §3)"

# --- sources --------------------------------------------------------------------------------------------------------

ISO_8734 = Source("ISO 8734:1997 parallel pins, of hardened steel and martensitic stainless steel (dowel pins)",
                  "Table 1: d m6, c ≈ (the end's chamfer, approx.), the nominal lengths 3 to 100mm (no 18: 16, then "
                  "20); Table 2: type A "
                  "through hardened 550 to 650 HV30", "standard",
                  url="https://cdn.standards.iteh.ai/samples/20002/ba95529de6a64437ac7454e14dbd2ef6/ISO-8734-1997.pdf",
                  note=f"{_DAY}; the standard's preview")
ISO_2338 = Source("ISO 2338:1997 parallel pins, of unhardened steel and austenitic stainless steel", "Table 1: d m6 "
                  "or h8, c (the chamfer, approx.), the nominal lengths 2 to 200mm; Table 2: steel 125 to 245 HV30",
                  "standard",
                  url="https://cdn.standards.iteh.ai/samples/20001/5b26cece48c448b782c0de1eccb5b16c/ISO-2338-1997.pdf",
                  note=f"{_DAY}; the standard's preview")
PIN_RANGES = Source("dowel pins' commercial lengths by diameter", "the shortest and longest length stocked of each "
                    "diameter", "typical", url=ISO_8734.url,
                    note="the previews print one 'range of commercial lengths' row whose per-diameter limits did not "
                         "read; the ranges are those the standards' Table 1 and the stockists usually list, from "
                         "memory: check your stockist")
DOWEL_HOLE = Source("eng-tips, Tolerance for dowel holes (thread 184682)", "dowel holes drilled and reamed H7; an m6 "
                    "pin in an H7 hole is the usual light press (a p6 pin for a sure interference)", "public",
                    url="https://www.eng-tips.com/threads/tolerance-for-dowel-holes.184682/", note=_DAY)
SLIP_HOLE = Source("a dowel's slip-fit hole", "F7: a running locating fit over the pin, so a part locates on the pin "
                   "and lifts off it", "typical",
                   note="from memory (tooling makers' guides give F7 or G7 for the slip side); against an m6 pin F7's "
                        "and m6's bands overlap by at most 0.002mm at sizes to 50mm (ISO 286), against an h8 pin "
                        "(ISO 2338) it always clears")

PRESS_CLASS, SLIP_CLASS = "H7", "F7"  # the holes' ISO 286 classes on a drawing (`hole.dowel`)

# --- the spec -------------------------------------------------------------------------------------------------------


def _s(v: float, src: Source):
    return sourced(v * mm, src)


@dataclass(frozen=True, repr=False)
class DowelPinSpec(_BoughtIn):
    """A parallel (dowel) pin: `standard` ("ISO 8734", hardened, type A; "ISO 2338", unhardened), its diameter `d` to
    ISO 286 class `fit` (m6; ISO 2338's h8 too), each end's chamfer `c`, its stock `lengths` (mm)."""

    kind: ClassVar[str] = "dowel_pin"
    aliases: ClassVar[tuple[str, ...]] = ("dowel pin", "dowel pins", "dowel", "parallel pin", "locating pin")
    # found only by a query naming it (`catalog.lookup`): "pin" alone is a header's or a shaft's
    needs: ClassVar[tuple[str, ...]] = ("dowel", "dowels", "parallel", "locating", "8734", "2338", "6325")

    name: str
    standard: str
    d: Quantity
    fit: str
    c: Quantity
    lengths: tuple = ()
    source: str = field(default="", compare=False)

    @property
    def size(self) -> str:
        return f"{self.d.value:g}"

    @property
    def hardened(self) -> bool:
        return self.standard == "ISO 8734"

    @property
    def hardness(self) -> str:
        """Its hardness (ISO 8734 Table 2, ISO 2338's steel)."""
        return "550 to 650 HV30 (type A)" if self.hardened else "125 to 245 HV30"

    @property
    def part(self) -> str:
        return f'DowelPin("{self.name}", length={self.lengths[0]:g}*mm)'

    def limits(self) -> tuple[float, float]:
        """Its diameter's `(least, largest)` (mm), by its class (ISO 286, `drawing.tolerance.limits`)."""
        from aicad.drawing.tolerance import limits

        hi, lo = limits(self.fit, self.d.value)
        return self.d.value + lo, self.d.value + hi

    def designation(self, length: float) -> str:
        """`ISO 8734 2 m6 x 12, type A, hardened steel` (the standard's own `ISO 8734 - 2 x 12 - A - St`)."""
        steel = "type A, hardened steel" if self.hardened else "steel"
        return f"{self.standard} {self.d.value:g} {self.fit} x {length:g}, {steel}"

    def extra(self) -> dict:
        return {"lengths": ", ".join(f"{v:g}" for v in self.lengths) + "mm", "fit": self.fit,
                "hardness": self.hardness}


# --- the tables -----------------------------------------------------------------------------------------------------

# ISO 8734's own Table 1 (re-read 2026-10-28, the preview's l column, nom./min./max.): 16 (15,5 to 16,5) then 20 (19,5
# to 20,5); there is no 18 in this standard's series, unlike ISO 2338's. Its chamfer row reads "c ≈ 0,2 0,3 0,35 0,4
# 0,5 0,63 0,8 1,2 1,6 2 2,5 3 3,5": the same figures as ISO 2338's c, read from ISO 8734 itself.
_SERIES_8734 = (3, 4, 5, 6, 8, 10, 12, 14, 16, 20, 22, 24, 26, 28, 30, 32, 35, 40, 45, 50, 55, 60, 65, 70, 75, 80,
                85, 90, 95, 100)
_SERIES_2338 = (2, 3, 4, 5, 6, 8, 10, 12, 14, 16, 18, 20, 22, 24, 26, 28, 30, 32, 35, 40, 45, 50, 55, 60, 65, 70, 75,
                80, 85, 90, 95, 100, 120, 140, 160, 180, 200)
#        d: (c approx., shortest, longest); an 8734 range starts on a length of its own series (8mm: 20, not 18)
_8734 = {1: (0.2, 3, 10), 1.5: (0.3, 4, 16), 2: (0.35, 5, 20), 2.5: (0.4, 6, 24), 3: (0.5, 8, 30), 4: (0.63, 10, 40),
         5: (0.8, 12, 50), 6: (1.2, 14, 60), 8: (1.6, 20, 80), 10: (2.0, 22, 100), 12: (2.5, 26, 100),
         16: (3.0, 40, 100), 20: (3.5, 50, 100)}
_2338 = {1: (0.2, 4, 10), 1.5: (0.3, 4, 16), 2: (0.35, 6, 20), 2.5: (0.4, 6, 24), 3: (0.5, 8, 30), 4: (0.63, 8, 40),
         5: (0.8, 10, 50), 6: (1.2, 12, 60), 8: (1.6, 14, 80), 10: (2.0, 18, 95), 12: (2.5, 22, 140),
         16: (3.0, 26, 180), 20: (3.5, 35, 200)}


def _pin(standard: str, d: float, fit: str) -> DowelPinSpec:
    table, series, src = (_8734, _SERIES_8734, ISO_8734) if standard == "ISO 8734" else (_2338, _SERIES_2338, ISO_2338)
    c, lo, hi = table[d]
    name = f"{standard} {d:g}" + ("" if standard == "ISO 8734" else f" {fit}")
    return DowelPinSpec(name, standard, _s(d, src), fit, _s(c, src),
                        tuple(float(v) for v in series if lo <= v <= hi))


DOWEL_PINS = {p.name: p for p in (*(_pin("ISO 8734", d, "m6") for d in _8734),
                                  *(_pin("ISO 2338", d, f) for f in ("m6", "h8") for d in _2338))}


def _key(name) -> str | None:
    return " ".join(name.strip().upper().replace("_", " ").split()) if isinstance(name, str) else None


def dowel_pin(name: str = "ISO 8734 6") -> DowelPinSpec:
    """`dowel_pin("ISO 8734 2")` (hardened, m6), `dowel_pin("ISO 2338 6 h8")` (unhardened, m6 or h8; m6 when the
    class is left out)."""
    key = _key(name)
    found = {_key(k): v for k, v in DOWEL_PINS.items()}
    if key is not None and key not in found and key.startswith("ISO 2338") and len(key.split()) == 3:
        key += " M6"  # "ISO 2338 6": the m6 pin
    if key not in found:
        _refuse("DowelPin", name, "ISO 8734 1 to 20 (hardened, m6), ISO 2338 1 to 20 m6 or h8 (as 'ISO 2338 6 h8')",
                "DowelPin(spec=DowelPinSpec(...))")
    return found[key]


ITEMS = list(DOWEL_PINS.values())

__all__ = ["DOWEL_PINS", "DowelPinSpec", "dowel_pin"]
