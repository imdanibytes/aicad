"""Sheet-metal hardware, bought (hardware spec §5): PEM self-clinching nuts (CLS, carbon steel; CLSS, stainless) and
self-clinching standoffs (SO, through-threaded; BSO, blind; TSO, through-threaded for sheets as thin as 0.63mm), each
with the hole it is pressed into, the least sheet it clinches in and the least distance from the hole's centreline to
the sheet's edge (`sheet_findings`, which the `sheet-clinch` lint reads). Every dimension is a `Sourced` value; what
no page read gave sits on a `typical` source that says what it was drawn from.

Read on 2026-10-28 (WebFetch): PennEngineering's product pages (CLS-M3-1, TSO-M3-8), its SO/BSO bulletin (a
distributor's copy, IBS Electronics) and distributors' PEM pages (Swaco: CLS-M3-0, CLS-M3-1, CLS-M4-1; Zygology:
CLS-M3-1, CLS-M3-2, the code 1 sheet).

Pure Python: never imports OCP or `aicad.kernel`."""
import re
from dataclasses import dataclass, field
from typing import ClassVar

from aicad.cards._core import Source, sourced
from aicad.catalog import M3, M4, M5, Bolt
from aicad.core.units import Quantity, mm
from aicad.parts.data import _BoughtIn, _refuse

_DAY = "read 2026-10-28 (hardware spec §5)"

PEM_CLS_M3_1 = Source("PennEngineering, CLS-M3-1 self-clinching nut (product page)", "hole in sheet 4.22 +0.08, A "
                      "0.97 max, C 4.2 max, E 6.35, T 1.5, min. distance hole C/L to edge 4.8mm", "maker",
                      url="https://devaws.pemnet.com/products/product-finder/cls-m3-1/", note=_DAY)
SWACO_CLS = Source("Swaco, PEM CLS self-clinching nuts (CLS-M3-0, CLS-M3-1, CLS-M4-1 pages)", "min. "
                   "sheet thickness, hole size in sheet, A (shank) max, C max, E, T", "public",
                   url="https://www.swaco.com/CLS-M3-1-Nut-for-Sheet-Metal",
                   note=f"{_DAY}; a distributor's restatement of PEM's table (its edge distances not given)")
PEM_CLS_SHEET = Source("PennEngineering, self-clinching nuts bulletin (DirectIndustry's copy)", "types CLS/CLSS: "
                       "steel or aluminium sheets up to HRB 70 or HB 125", "maker",
                       url="https://pdf.directindustry.com/pdf/penn-engineering/self-clinching-nuts/9040-65995.html",
                       note=f"{_DAY}; a stainless sheet is harder: PEM's type SP nuts are for it")
ZYGOLOGY_CLS = Source("Zygology, PEM CLS self-clinching nuts (CLS-M3-1, CLS-M3-2 pages)", "min sheet thickness "
                     "1.0mm (code 1), 1.4mm (code 2); hole size 4.22mm", "public",
                     url="https://zygology.com/self-clinching-fasteners/m3-self-clinching-nut-stainless-steel-cls--m3--1",
                     note=f"{_DAY}; a PEM distributor's restatement of PEM's metric table. Swaco prints 0.97mm for "
                          "code 1's sheet, the same as its shank A max: a copy of A, not PEM's 1.0. M4 and M5's code 1 "
                          "taken as the same 1.0 (PEM's code 1 is its sheet range, whatever the thread)")
CLS_TYPICAL = Source("PEM CLS self-clinching nuts, values not read on the day", "the M4 edge distance, the M5 "
                     "row and the code 2 shanks, as remembered from PEM's CL catalogue", "typical",
                     note=f"{_DAY}: the catalogue's table did not read (its PDF previews held only headers); check "
                          "against PEM's bulletin CL")
PEM_SO = Source("PennEngineering, self-clinching standoffs bulletin SO (IBS Electronics' copy)", "types SO/SOS and "
                "BSO/BSOS metric: min. sheet thickness, hole size in sheet, C, H, min. dist. C/L to edge, lengths",
                "maker", url="https://www.ibselectronics.biz/datasheet/PEM-SO-Data.pdf", note=_DAY)
PEM_BSO_THREAD = Source("PEM BSO blind standoffs, the full thread's least depth", "the bulletin's 'F dimension min.' "
                        "row, 3.2, 4, 5, 6.5 and 9.5mm, read as the lengths 6, 8, 10, 12 and 14mm and over",
                        "typical", url=PEM_SO.url,
                        note=f"{_DAY}: the row is printed under the length grid with no column heads; the mapping "
                             "is assumed, check against PEM's drawing")
PEM_TSO = Source("PennEngineering, TSO-M3-800ZI standoff for sheets as thin as 0.63mm (product page)", "hole in sheet "
                 "4.22 +0.08, H 4.8, min. distance hole C/L to edge 5.8mm, through-threaded; lengths 2 to 19mm "
                 "(bulletin SO's TSO table)", "maker",
                 url="https://devaws.pemnet.com/products/product-finder/tso-m3-800zi/", note=_DAY)
SHANK_TYPICAL = Source("a self-clinching standoff's shank length", "the least sheet it is made for (it installs "
                       "flush on the far side)", "typical",
                       note="PEM's bulletins give no shank length for SO, BSO or TSO; drawn as the least sheet")
CLINCH_BEND = Source("a self-clinching fastener near a bend", "its hole's centreline at least its edge distance from "
                     "the bend's zone, as from an edge", "typical",
                     note="aicad's reading: PEM states the edge distance only; the sheet beside a bend is no flatter "
                          "or firmer than at an edge, so the clinch needs the same flat sheet round it")


def _s(v: float, src: Source):
    return sourced(v * mm, src)


@dataclass(frozen=True, repr=False)
class ClinchSpec(_BoughtIn):
    """A PEM self-clinching fastener: `type` ("CLS", "CLSS", "SO", "BSO", "TSO"), the `bolt` its thread takes (a
    catalog `Bolt`), the sheet's `hole` (+0.08/0), the least sheet `min_sheet` it clinches in, the least distance
    `edge` from the hole's centreline to the sheet's edge, its clinching shank `shank_d` (C) across and `shank` (A)
    long, its head or body `head_d` (a nut's E, a standoff's H) and `height` (a nut's T over the sheet, a standoff's
    length L), and a blind standoff's `thread_depth` (None: threaded through)."""

    needs: ClassVar[tuple[str, ...]] = ("pem", "clinch", "clinching", "cls", "clss", "so", "bso", "tso", "standoff",
                                        "standoffs", "self")
    hardness: ClassVar[str] = "HRB 70"  # the sheet's most (PEM_CLS_SHEET)

    name: str
    type: str
    bolt: Bolt
    hole: Quantity
    min_sheet: Quantity
    edge: Quantity
    shank_d: Quantity
    shank: Quantity
    head_d: Quantity
    height: Quantity
    thread_depth: Quantity | None = None
    source: str = field(default="", compare=False)

    @property
    def kind(self) -> str:
        return "standoff" if self.standoff else "clinch_nut"

    @property
    def aliases(self) -> tuple[str, ...]:
        if self.standoff:
            return ("standoff", "standoffs", "clinch standoff", "self-clinching standoff", "pem standoff")
        return ("clinch nut", "self-clinching nut", "pem nut", "pem")

    @property
    def standoff(self) -> bool:
        return self.type in STANDOFF_TYPES

    @property
    def size(self) -> str:
        return self.bolt.name

    @property
    def through(self) -> bool:
        """Threaded right through (a nut, an SO or TSO standoff), not blind (a BSO)."""
        return self.thread_depth is None

    @property
    def thread_length(self) -> float:
        """Its thread's length (mm): a nut's whole length (its shank and head), a standoff's length and shank, a
        blind standoff's thread depth."""
        if self.thread_depth is not None:
            return self.thread_depth.value
        return self.shank.value + self.height.value

    def engagement(self) -> tuple[float, float | None, str]:
        """`(least, most, why)`: how much of a screw's thread engages it (mm). A nut's screw runs through its whole
        thread (PEM rates a nut's pull-out and torque-out with the screw through it), past it if it is longer; a
        standoff's at least 1·d (Nord-Lock's least in steel, as a tapped hole's), at most its thread (a through
        standoff's to its far end, flush with the sheet: past it the screw stands out of the sheet's far face)."""
        if not self.standoff:
            return self.thread_length, None, f"through the {self.name}'s whole thread"
        d = self.bolt.d.value
        least = min(d, self.thread_length)
        return least, self.thread_length, f"1·d into the {self.name}, at most its {self.thread_length:g}mm thread"

    @property
    def designation(self) -> str:
        what = "self-clinching standoff" if self.standoff else "self-clinching nut"
        return f"PEM {self.name} {what}"

    @property
    def part(self) -> str:
        return f'{"Standoff" if self.standoff else "ClinchNut"}("{self.name}")'

    def extra(self) -> dict:
        out = {"hole": f"{self.hole.value:g} +0.08mm in a sheet {self.min_sheet.value:g}mm or thicker, its centreline "
                       f"{self.edge.value:g}mm or more from an edge (hole.clinch({self.name!r}))"}
        if self.standoff:
            out["thread_length"] = f"{self.thread_length:g}mm, " + ("blind" if self.thread_depth is not None else
                                                                     "through")
        return out


STANDOFF_TYPES = ("SO", "BSO", "TSO")

#         thread, shank code, hole, min sheet, A, C, E, T, edge, sources (sheet, dims, edge)
_NUTS = (
    (M3, "0", 4.22, 0.80, 0.77, 4.2, 6.35, 1.5, 4.8, SWACO_CLS, SWACO_CLS, PEM_CLS_M3_1),
    (M3, "1", 4.22, 1.00, 0.97, 4.2, 6.35, 1.5, 4.8, ZYGOLOGY_CLS, PEM_CLS_M3_1, PEM_CLS_M3_1),
    (M3, "2", 4.22, 1.40, 1.38, 4.2, 6.35, 1.5, 4.8, CLS_TYPICAL, CLS_TYPICAL, PEM_CLS_M3_1),
    (M4, "1", 5.41, 1.00, 0.97, 5.38, 7.87, 2.0, 6.9, ZYGOLOGY_CLS, SWACO_CLS, CLS_TYPICAL),
    (M4, "2", 5.41, 1.40, 1.38, 5.38, 7.87, 2.0, 6.9, CLS_TYPICAL, CLS_TYPICAL, CLS_TYPICAL),
    (M5, "1", 6.35, 1.00, 0.97, 6.33, 8.75, 2.0, 7.1, ZYGOLOGY_CLS, CLS_TYPICAL, CLS_TYPICAL),
)
#         thread, hole, min sheet, C, H, edge, lengths
_SO = (
    (M3, 4.22, 1.02, 4.2, 4.8, 6.0, (3, 4, 6, 8, 10, 12, 14, 16, 18)),
    (M4, 7.14, 1.27, 7.12, 7.9, 8.0, (3, 4, 6, 8, 10, 12, 14, 16, 18, 20, 22, 25)),
    (M5, 7.14, 1.27, 7.12, 7.9, 8.0, (3, 4, 6, 8, 10, 12, 14, 16, 18, 20, 22, 25)),
)
_BSO_LENGTHS = (6, 8, 10, 12, 14, 16, 18, 20, 22, 25)
_BSO_THREAD = {6: 3.2, 8: 4.0, 10: 5.0, 12: 6.5}  # PEM_BSO_THREAD; 14mm and over: 9.5
_TSO = ((M3, 4.22, 0.63, 4.19, 4.8, 5.8, (2, 3, 4, 6, 8, 10, 12, 14, 16, 18, 19)),)


def _size(bolt: Bolt) -> str:
    return bolt.name


def _nuts() -> dict:
    out = {}
    for bolt, code, hole, sheet, a, c, e, t, edge, s_sheet, s_dims, s_edge in _NUTS:
        for kind in ("CLS", "CLSS"):
            name = f"{kind}-{_size(bolt)}-{code}"
            out[name] = ClinchSpec(name, kind, bolt, _s(hole, s_dims), _s(sheet, s_sheet), _s(edge, s_edge),
                                   _s(c, s_dims), _s(a, s_dims), _s(e, s_dims), _s(t, s_dims))
    return out


def _standoffs() -> dict:
    out = {}
    for kind, rows, src in (("SO", _SO, PEM_SO), ("BSO", _SO, PEM_SO), ("TSO", _TSO, PEM_TSO)):
        for bolt, hole, sheet, c, h, edge, lengths in rows:
            for length in (_BSO_LENGTHS if kind == "BSO" else lengths):
                name = f"{kind}-{_size(bolt)}-{length:g}"
                depth = None if kind != "BSO" else _s(_BSO_THREAD.get(length, 9.5), PEM_BSO_THREAD)
                out[name] = ClinchSpec(name, kind, bolt, _s(hole, src), _s(sheet, src), _s(edge, src), _s(c, src),
                                       _s(sheet, SHANK_TYPICAL), _s(h, src), _s(length, src), depth)
    return out


CLINCH_NUTS = _nuts()
STANDOFFS = _standoffs()
CLINCH = {**CLINCH_NUTS, **STANDOFFS}


def _key(name) -> str | None:
    if not isinstance(name, str):
        return None
    return re.sub(r"[\s_]+", "-", name.strip().upper())


def clinch(name) -> ClinchSpec:
    """`clinch("CLS-M3-1")`: a PEM self-clinching nut by its type, thread and shank code, or a standoff by its type,
    thread and length (`"SO-M3-8"`, `"BSO-M3-10"`, `"TSO-M3-8"`); a `ClinchSpec` is returned as it is."""
    if isinstance(name, ClinchSpec):
        return name
    key = _key(name)
    found = {_key(k): v for k, v in CLINCH.items()}
    if key not in found:
        _refuse("PEM clinch hardware", name, f"the nuts {', '.join(CLINCH_NUTS)} and the standoffs SO-M3-<L>, "
                "BSO-M3-<L>, TSO-M3-<L> (and M4, M5) at PEM's lengths", "ClinchNut(spec=ClinchSpec(...))")
    return found[key]


# --- the sheet's rules (the `sheet-clinch` lint reads them) ----------------------------------------------------------

HARD_SHEETS = ("stainless",)  # material name prefixes harder than PEM_CLS_SHEET's HRB 70


@dataclass(frozen=True)
class SheetFinding:
    """One broken rule of a clinch hole: `rule` ("sheet", "edge", "bend", "hard"), the `measured` and `least` (mm, or
    None for "hard") and the `message` (its source named)."""

    rule: str
    measured: float | None
    least: float | None
    message: str


def sheet_findings(spec: ClinchSpec, thickness: float, edge: float | None = None, bend: float | None = None,
                   material: str | None = None) -> list[SheetFinding]:
    """What is wrong with `spec` pressed into a sheet `thickness` thick (mm), its hole's centreline `edge` from the
    sheet's nearest edge and `bend` from the nearest bend's zone (mm; None: none), in `material`: a sheet thinner
    than its `min_sheet`, a centreline nearer an edge or a bend than its `edge` (`CLINCH_BEND`), a sheet too hard
    for it (a stainless sheet: `PEM_CLS_SHEET`). Empty when it clinches."""
    out = []
    least = spec.min_sheet.value
    if thickness < least - 1e-9:
        out.append(SheetFinding("sheet", thickness, least, f"{spec.name} clinches in a sheet {least:g}mm or thicker "
                                f"({spec.min_sheet.source.title}): this one is {thickness:.3g}mm, so its shank "
                                f"stands out of the far face and the clinch is weak"))
    need = spec.edge.value
    if edge is not None and edge < need - 1e-9:
        out.append(SheetFinding("edge", edge, need, f"{spec.name}'s hole is {edge:.3g}mm from the sheet's edge: "
                                f"under its {need:g}mm ({spec.edge.source.title}); the clinch bulges the edge"))
    if bend is not None and bend < need - 1e-9:
        out.append(SheetFinding("bend", bend, need, f"{spec.name}'s hole is {bend:.3g}mm from a bend: under its "
                                f"{need:g}mm edge distance ({CLINCH_BEND.title}); the bend's sheet is not flat "
                                f"enough round it to clinch"))
    if material and material.startswith(HARD_SHEETS):
        out.append(SheetFinding("hard", None, None, f"{spec.name} is for steel or aluminium sheets up to "
                                f"{spec.hardness} ({PEM_CLS_SHEET.title}): a {material} sheet is harder, so it "
                                f"does not clinch; PEM's type SP nuts are for stainless sheets"))
    return out


ITEMS = [*CLINCH.values()]

__all__ = ["CLINCH", "CLINCH_NUTS", "ClinchSpec", "STANDOFFS", "SheetFinding", "clinch", "sheet_findings"]
