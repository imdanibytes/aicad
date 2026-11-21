"""Drag chains, bought in (R1 spec §2; the cnc kit's since O5): igus' series 08 drag chain and a generic 10x15 one
(length from the stroke, L = S/2 + K). Every value is a `Sourced` value on its `Source`.

The numbers come from docs/superpowers/research/research_notes/Router drive parts and tool tip/
frame_motors_chains.md (retrieved 2026-10-12).

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass, field
from typing import ClassVar

from aicad.cards._core import Source, sourced
from aicad.core.units import Quantity, mm, require
from aicad.errors import caller_source
from aicad.parts.data import PartError, _BoughtIn, _refuse


IGUS_08 = Source("igus E2 micro series 08", "inner height 15, outer 19.3, pitch 20; inner widths 10 to 50 (outer "
                 "+8.2); R 025, 028, 038, 048 with bend height H 69, 75, 95, 115 and add-on K 120, 130, 160, 195; "
                 "clearance H + 15", "maker", url="https://static.chipdip.ru/lib/417/DOC038417326.pdf",
                 note="igus' length for a fixed end at mid-stroke: L = S/2 + K (e-chain calculation)")
GENERIC_CHAIN = Source("a generic 10 x 15mm drag chain (VXB)", "inner 10 x 15, outer 15 x 23, R18, 'Total Bending "
                       "Height: 51 mm'", "typical",
                       url="https://vxb.com/es/products/10-x-15-mm-inner-height-by-width-drag-chain-cable",
                       note="its pitch is unpublished: a parameter (K = π·R + 2·pitch, the igus rule); assumed: "
                            "its clearance H + 15, igus' rule")


@dataclass(frozen=True, repr=False)
class ChainSpec(_BoughtIn):
    """A cable drag chain: inner `inner_h` x `inner_w`, outer `outer_h` x `outer_w`, `pitch` per link (None:
    unpublished, a parameter), bend radius `r` (to its pitch line), bend height `bend_h` (outer to outer), `k` the
    length's add-on for its bend (None: π·R + 2·pitch); its clearance over the bend `clearance`; W1: `separator` a
    separator's thickness (None: unpublished, as series 08's is: cables_ok's width rule then gives its bound)."""

    kind: ClassVar[str] = "drag_chain"
    aliases: ClassVar[tuple[str, ...]] = ("drag chain", "cable chain", "energy chain", "e-chain", "cable carrier")

    name: str
    inner_h: Quantity
    inner_w: Quantity
    outer_h: Quantity
    outer_w: Quantity
    r: Quantity
    bend_h: Quantity
    clearance: Quantity
    pitch: Quantity | None = None
    k: Quantity | None = None
    separator: Quantity | None = None  # W1: a separator's thickness; None: unpublished (series 08, the generic chain)
    source: str = field(default="", compare=False)

    @property
    def part(self) -> str:
        return f'DragChain("{self.name}", stroke=...' + (")" if self.pitch is not None else ", pitch=...)")

    def length(self, stroke: Quantity, pitch: Quantity | None = None) -> Quantity:
        """igus' length for a fixed end at mid-stroke, L = S/2 + K, rounded up to whole links (`pitch`: a generic
        chain's, unpublished)."""
        source = caller_source()
        s = require(stroke, "length", f"{self.name} length stroke", source).value
        given = pitch if pitch is not None else self.pitch
        if given is None:
            raise PartError(f"ChainSpec {self.name}: its pitch is unpublished: give it, length(stroke, pitch=15*mm)",
                            source=source)
        p = require(given, "length", f"{self.name} length pitch", source).value
        k = self.k.value if self.k is not None else math.pi * self.r.value + 2 * p
        links = (s / 2 + k) / p if s > 0 and p > 0 else math.nan
        if not (math.isfinite(s) and math.isfinite(p) and math.isfinite(links)):  # (fuzz B17): no overflow
            raise PartError(f"ChainSpec {self.name}: its stroke and pitch are finite lengths over 0, its links a "
                            f"finite count, got {stroke} and {given}", source=source)
        return Quantity(math.ceil(links - 1e-9) * p, "length")


def _igus(width, r, h, k) -> ChainSpec:
    v = lambda x: sourced(x * mm, IGUS_08)  # noqa: E731
    return ChainSpec(f"IGUS_08_{width}_R{r}", v(15), v(width), v(19.3), v(width + 8.2), v(r), v(h), v(h + 15),
                     v(20), v(k))


IGUS_08_CHAINS = {c.name: c for w in (10, 13, 16, 20, 30, 40, 50) for c in (
    *((_igus(w, 25, 69, 120),) if w in (10, 20) else ()), _igus(w, 28, 75, 130), _igus(w, 38, 95, 160),
    _igus(w, 48, 115, 195))}
CHAIN_10X15 = ChainSpec("CHAIN_10X15_R18", *(sourced(x * mm, GENERIC_CHAIN) for x in (10, 15, 15, 23, 18, 51, 66)))
CHAINS = {**IGUS_08_CHAINS, CHAIN_10X15.name: CHAIN_10X15}


def drag_chain(name: str = "IGUS_08_20_R38") -> ChainSpec:
    """A catalogue drag chain's row by name (`CHAINS`: igus' series 08, `IGUS_08_<inner width>_R<radius>`, and the
    generic `CHAIN_10X15_R18`); an unknown name is refused, listing them."""
    key = name.strip().upper() if isinstance(name, str) else None
    if key not in CHAINS:
        _refuse("DragChain", name, "igus series 08 (IGUS_08_<inner width>_R<radius>: widths 10, 13, 16, 20, 30, 40, "
                "50; R28, R38, R48, and R25 on 10 and 20) and CHAIN_10X15_R18", "DragChain(spec=ChainSpec(...))")
    return CHAINS[key]


ITEMS = list(CHAINS.values())
globals().update(IGUS_08_CHAINS)  # IGUS_08_20_R38 ... importable by name
__all__ = ["CHAINS", "CHAIN_10X15", "ChainSpec", "IGUS_08_CHAINS", *IGUS_08_CHAINS, "drag_chain"]
