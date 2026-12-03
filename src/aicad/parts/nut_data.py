"""Nuts and washers of any size a standard lists (`nut_of`, `washer_of`): `NutSpec` and `WasherSpec`, bought-in
rows whose every value cites the page its table was read from, made from `aicad.fastener`'s tables (which imports this
module on first use: `fastener.nut(...)`, `fastener.washer(...)`). Pure Python."""
from dataclasses import dataclass, field
from typing import ClassVar

from aicad.catalog import Bolt
from aicad.cards._core import sourced
from aicad.core.units import Quantity, mm
from aicad.fastener import thread_sizes as th
from aicad.fastener.families import FAMILIES, Family
from aicad.fastener.table import FastenerError
from aicad.parts.data import _BoughtIn
from aicad.fastener.screw_specs import screw_of, size_name

NUT_WORDS = {"hex": "hex nut", "thin": "thin nut", "nyloc": "nyloc nut", "flange": "flange nut", "cap": "cap nut",
             "square": "square nut", "square_thin": "thin square nut"}


@dataclass(frozen=True, repr=False)
class NutSpec(_BoughtIn):
    """A nut: `standard`, `thread` (the `Bolt` of its size: d and pitch), `style` ("hex", "thin", "nyloc",
    "flange", "cap", "square", "square_thin"), across flats `s`, its overall `height` (a nyloc's h, a cap nut's
    dome), its thread's least height `m`, its bearing face `dw`, a flange's diameter `dc`."""

    kind: ClassVar[str] = "hex_nut"
    needs: ClassVar[tuple[str, ...]] = ("hex", "nyloc", "lock", "locknut", "4032", "7040", "934", "985", "nut",
                                        "thin", "jam", "flange", "cap", "acorn", "dome", "square")

    name: str
    standard: str
    thread: Bolt
    s: Quantity
    height: Quantity
    m: Quantity
    dw: Quantity
    style: str = "hex"
    dc: Quantity | None = None
    source: str = field(default="", compare=False)

    @property
    def aliases(self) -> tuple[str, ...]:
        """A nyloc's words are its own: "m8 nyloc" is the ISO 7040 nut, not the plain one."""
        return {"nyloc": ("hex nut", "nyloc", "nyloc nut", "lock nut", "locknut", "nylon insert nut"),
                "hex": ("hex nut", "plain nut", "regular nut"), "thin": ("thin nut", "jam nut"),
                "flange": ("flange nut", "flanged nut"), "cap": ("cap nut", "acorn nut", "domed nut"),
                "square": ("square nut",), "square_thin": ("square nut", "thin square nut")}[self.style]

    @property
    def size(self) -> str:
        return self.thread.name

    @property
    def locking(self) -> bool:
        return self.style == "nyloc"

    @property
    def part(self) -> str:
        return f'Nut("{self.name}")'

    @property
    def grade(self) -> str:
        return "8" if self.thread.form is None or self.thread.form.unit == "metric" else "grade 5"

    @property
    def designation(self) -> str:
        grade = self.grade
        return f"{self.name} {NUT_WORDS[self.style]}, {'property class ' if grade[0].isdigit() else ''}{grade}"


@dataclass(frozen=True, repr=False)
class WasherSpec(_BoughtIn):
    """A washer: `standard`, its bore `d1`, outside `d2`, thickness `h`, for the bolt `thread`; `style` ("plain",
    "chamfered", "small", "large", "spring"); a spring washer's free height `free`."""

    kind: ClassVar[str] = "washer"
    needs: ClassVar[tuple[str, ...]] = ("washer", "washers", "7089", "7090", "7092", "7093", "125", "9021", "127",
                                        "spring", "split")
    hardness: ClassVar[str] = "200 HV"

    name: str
    standard: str
    thread: Bolt
    d1: Quantity
    d2: Quantity
    h: Quantity
    style: str = "plain"
    free: Quantity | None = None
    source: str = field(default="", compare=False)

    @property
    def size(self) -> str:
        return self.thread.name

    @property
    def aliases(self) -> tuple[str, ...]:
        """Its kind's words and its bolt's size ("m8 washer" finds the M8 washers)."""
        more = {"large": ("large washer", "penny washer", "fender washer"), "spring": ("spring washer",
                "lock washer", "split washer"), "small": ("small washer",), "chamfered": ("chamfered washer",)}
        own = (f"{self.size.lower()} washer",) if self.size.startswith("M") else ()
        return ("washer", "washers", "plain washer", "flat washer", *more.get(self.style, ()), *own)

    @property
    def part(self) -> str:
        return f'Washer("{self.name}")'

    @property
    def designation(self) -> str:
        what = "spring washer" if self.style == "spring" else "washer"
        return f"{self.name} {what}, {self.hardness if self.style != 'spring' else 'spring steel'}"


def _sz(size: str) -> str:
    """A washer's size in its name: a metric washer by its bolt's d (`ISO 7089 8`, as the standard designates it),
    an inch one by its size (`1/4`)."""
    return f"{th.d_of(size):g}" if th.is_metric(size) else size


def nut_of(fam: Family, size: str, pitch: float | None = None) -> NutSpec:
    """The nut of `fam` at `size` (its pitch the thread's coarse one, or `pitch` mm)."""
    if not fam.table.has(size):
        raise FastenerError(f"{fam.standard} ({fam.title}) lists {', '.join(fam.sizes)}, not {size}")
    row = fam.table.row(size)
    src = fam.table.source_of
    metric = fam.unit == "metric"
    bolt = thread_bolt(size, pitch)

    def v(col):
        return None if row.get(col) is None else sourced(row[col] * mm, src(col))

    s = v("s") if metric else v("F")
    if fam.style == "nyloc":
        height, m = (v("h"), v("m")) if metric else (v("H"), v("H"))
    elif fam.style == "cap":
        height, m = v("h"), v("m")
    else:
        height = v("m") if metric else v("H")
        m = height
    if m is None:
        m = height
    dw = v("dw")
    if dw is None:  # a nut without its own bearing face: its hex nut's (the same grade's), else 0.9 s
        hex_fam = next((f for f in FAMILIES.values() if f.kind == "nut" and f.style == "hex" and f.unit == fam.unit
                        and f.table.has(size) and f.table.row(size).get("dw") is not None), None)
        dw = (sourced(hex_fam.table.row(size)["dw"] * mm, hex_fam.table.source_of("dw")) if hex_fam is not None
              else sourced(0.9 * s.value * mm, s.source))

    name = f"{fam.standard} {size_name(size, bolt.pitch.value, th.coarse_pitch(size))}"
    return NutSpec(name, fam.standard, bolt, s, height, m, dw, fam.style, v("dc"),
                   source=str(fam.table.source))


def washer_of(fam: Family, size: str) -> WasherSpec:
    """The washer of `fam` for a bolt of `size`."""
    if not fam.table.has(size):
        raise FastenerError(f"{fam.standard} ({fam.title}) lists {', '.join(fam.sizes)}, not {size}")
    row = fam.table.row(size)
    src = fam.table.source_of
    metric = fam.unit == "metric"
    bolt = thread_bolt(size)

    def v(col):
        return None if row.get(col) is None else sourced(row[col] * mm, src(col))

    if metric:
        d1, d2, h = v("d1"), v("d2"), v("s") if fam.style == "spring" else v("h")
    else:
        d1, d2, h = v("ID"), v("OD"), v("t")
    free = v("h") if fam.style == "spring" else None
    return WasherSpec(f"{fam.standard} {_sz(size)}", fam.standard, bolt, d1, d2, h, fam.style, free,
                      source=str(fam.table.source))


def thread_bolt(size: str, pitch: float | None = None) -> Bolt:
    """The screw a nut or washer of `size` is for (its `thread`): the socket head cap screw of that size, else the hex
    head screw (ISO 4017 runs to M64, ASME B18.2.1 to 1-1/2in), else any screw of that size."""

    unit = "metric" if th.is_metric(size) else "inch"
    first = ("ISO 4762", "ISO 4017") if unit == "metric" else ("ASME B18.3 SHCS", "ASME B18.2.1")
    rest = [f.standard for f in FAMILIES.values() if f.kind == "screw" and f.unit == unit and f.standard not in first]
    for std in (*first, *rest):  # a #12 nut's: the pan head machine screw's, as no cap screw table lists #12
        if FAMILIES[std].table.has(size):
            return screw_of(FAMILIES[std], size, pitch)
    raise FastenerError(f"no screw of {size} in aicad's tables: a nut or washer of your own is NutSpec(...) or "
                        f"WasherSpec(...)")


@dataclass(frozen=True, repr=False)
class StudSpec(_BoughtIn):
    """A stud of `size` ("M8") at `pitch`: its `d`, `metal_end` (e, the end screwed into the tapped hole), its
    `lengths` (the nut end's l, from the metal end's shoulder to the tip), `standard`; `b(l)` the nut end's thread for
    a stud `l` long (all of it where DIN's b is longer); `nut` the plain hex nut (ISO 4032) it takes. A stud is not a
    `Bolt`: `screw_fits` reads screws through clearance holes, so a stud's checks are the part's own (#64.2)."""

    standard: str
    size: str
    d: Quantity
    pitch: Quantity
    metal_end: Quantity
    lengths: tuple
    bands: tuple  # ((up to l mm, b mm), ...)
    source: str = field(default="", compare=False)

    kind: ClassVar[str] = "stud"
    aliases: ClassVar[tuple[str, ...]] = ("stud", "studs", "stud bolt", "double end stud")

    @property
    def part(self) -> str:
        return f'Stud("{self.designation()}", length=...)'

    def extra(self) -> dict:
        return {"standard": self.standard, "lengths": ", ".join(f"{v:g}" for v in self.lengths) + "mm",
                "b": ", ".join(f"l <= {t:g}: {b:g}" if t != float("inf") else f"longer: {b:g}"
                               for t, b in self.bands if b is not None) + "mm"}

    @property
    def name(self) -> str:
        coarse = th.coarse_pitch(self.size)
        return self.size if abs(self.pitch.value - coarse) < 1e-9 else f"{self.size}x{self.pitch.value:g}"

    def b(self, length: float) -> float:
        """The nut end's thread (mm) of a stud `length` mm long: DIN's b for its band, at most `length`."""
        for top, b in self.bands:
            if length <= top + 1e-9 and b is not None:
                return min(b, length)
        return length

    @property
    def nut(self):
        """The ISO 4032 hex nut of its thread (`fastener.nut`): its height `m` the nut end's least engagement."""
        from aicad import fastener

        return fastener.nut(f"ISO 4032 {self.name}")

    def designation(self, length: float | None = None) -> str:
        return f"{self.standard} {self.name}" + ("" if length is None else f"x{length:g}")

    def __str__(self) -> str:
        return self.designation()

    def __repr__(self) -> str:
        return f"StudSpec({self.designation()})"
