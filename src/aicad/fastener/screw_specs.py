"""Screws and bolts of any size a standard lists, as the catalog's `Bolt` (`screw_of(family, size, pitch)`): its
thread, head, drive, the nut it takes, its clearance holes and stock lengths, all read from the tables. What only a
screw's geometry needs (a socket's key and depth, a hex head's across flats, a set screw's point) is its `form`, a
`ScrewForm`. Pure Python."""
import math
from dataclasses import dataclass

from aicad.core.units import Quantity, deg, mm
from aicad.fastener import inch as _inch
from aicad.fastener import metric as _metric
from aicad.fastener import thread_sizes as th
from aicad.fastener.families import Family, of_kind
from aicad.fastener.table import INCH, FastenerError

ROOT3 = math.sqrt(3.0)


@dataclass(frozen=True)
class ScrewForm:
    """What a screw's geometry and grip need beyond the catalog `Bolt`'s fields: `family` its standard, `size` the
    table's ("M8", "1/4"), `unit`, `key` a hex socket's across flats (mm), `recess` a cross recess's or hexalobular
    socket's size ("PH2", "T25"), `depth` the drive's depth, `slot` a slot's width, `af` a hex head's across flats,
    `dw` its bearing face, `collar` a collar's diameter (ISO 7380-2), `oval` an oval head's raised height, `point`
    a set screw's ("flat", "cone", "dog", "cup"), `point_d` its point's diameter, `point_z` a dog point's length,
    `b` its thread length by length band ((up to mm, b mm), ...; None: fully threaded), `grade` its property class."""

    family: str
    size: str
    unit: str
    key: float | None = None
    recess: str | None = None
    depth: float | None = None
    slot: float | None = None
    af: float | None = None
    dw: float | None = None
    collar: float | None = None
    oval: float | None = None
    point: str | None = None
    point_d: float | None = None
    point_z: float | None = None
    b: tuple | None = None
    grade: str = "8.8"

    def thread_length(self, length: float) -> float | None:
        """Its thread's length `b` (mm) for a screw `length` long, as its standard gives it (it may be `length` or
        more: a short screw threaded to its head); None when its standard threads it to its head."""
        if self.b is None:
            return None
        for top, b in self.b:
            if length <= top + 1e-9:
                return b
        return None


def size_name(size: str, pitch: float, coarse: float, *, legacy: bool = False) -> str:
    """`M8`, `M8x1` (a fine pitch), `1/4-20`, `#10-32`; `legacy` spells a metric size's point as aicad's names do (`M2_5`)."""
    if th.is_metric(size):
        base = size.replace(".", "_") if legacy else size
        return base if abs(pitch - coarse) < 1e-9 else f"{base}x{pitch:g}"
    tpi = INCH / pitch
    return f"{size}-{round(tpi):g}"  # a gauge keeps its mark: "#1-64" is not 1in


def _source_text(fam: Family, nut_fam: Family | None, holes: bool, size: str = "") -> str:
    srcs = [fam.table.source, *fam.table.column_sources.values()]
    texts = [f"{fam.standard} {fam.title}: {s}" + (f" ({s.url})" if s.url else "") for s in dict.fromkeys(srcs)]
    pitch_src = _metric.ISO_261.source if fam.unit == "metric" else _inch.UNIFIED.source
    texts.append(f"pitch: {pitch_src}" + (f" ({pitch_src.url})" if pitch_src.url else ""))
    stocked = fam.table.stocked.get(size)
    if stocked is not None:
        texts.append(f"lengths past the range: {stocked[1]}" + (f" ({stocked[1].url})" if stocked[1].url else ""))
    if holes:
        hole_table = _metric.ISO_273 if fam.unit == "metric" else _inch.CLEARANCE
        texts.append(f"clearance holes: {hole_table.standard} {hole_table.title}, {hole_table.source}")
    if nut_fam is not None:
        texts.append(f"nut: {nut_fam.standard}, {nut_fam.table.source}")
    return "; ".join(texts)


def nut_family(size: str) -> Family | None:
    """The plain hex nut a screw of `size` takes: ISO 4032, or ASME B18.2.2 (from 1/4in; a machine screw nut,
    ASME B18.6.3, below it)."""
    unit = "metric" if th.is_metric(size) else "inch"
    for fam in of_kind("nut", unit):
        if fam.style == "hex" and fam.table.has(size):
            return fam
    return None


def _thread_bands(fam: Family, row: dict, d: float) -> tuple | None:
    if fam.threaded == "part":
        if "b3" in row:  # ISO 4014: b by length band
            return tuple((top, row[c]) for top, c in ((125.0, "b1"), (200.0, "b2"), (math.inf, "b3"))
                         if row.get(c) is not None)
        if row.get("b") is not None:
            return ((math.inf, row["b"]),)
        return None
    if fam.threaded == "rule":  # ASME B18.2.1 and B18.3: 2D + 1/4in to 6in long, 2D + 1/2in past (inch, in mm)
        dd = d / INCH
        if fam.style == "socket":
            return ((math.inf, (2 * dd + 0.5) * INCH),)
        return ((6 * INCH, (2 * dd + 0.25) * INCH), (math.inf, (2 * dd + 0.5) * INCH))
    return None


def screw_of(fam: Family, size: str, pitch: float | None = None):
    """The `Bolt` of `fam` at `size` and `pitch` (mm; None: coarse). Refuses a size its table lacks, or a pitch its
    thread standard does not list for that size."""
    from aicad.catalog import Bolt

    if not fam.table.has(size):
        raise FastenerError(f"{fam.standard} ({fam.title}) lists {', '.join(fam.sizes)}, not {size}")
    coarse = th.coarse_pitch(size)
    if pitch is None:
        pitch = coarse
    elif abs(pitch - coarse) > 1e-9:
        _, fines = th.pitches(size)
        listed = [f if th.is_metric(size) else INCH / f for f in fines]
        if not any(abs(pitch - p) < 1e-6 for p in listed):
            names = ", ".join(f"{p:g}mm" if th.is_metric(size) else f"{INCH / p:g} tpi" for p in [coarse, *listed])
            raise FastenerError(f"{size}'s pitches ({'ISO 261' if th.is_metric(size) else 'ASME B1.1'}) are {names}")
        pitch = next(p for p in listed if abs(pitch - p) < 1e-6)
    d = th.d_of(size)
    row = fam.table.row(size)
    head = fam.style
    form = dict(family=fam.standard, size=size, unit=fam.unit, b=_thread_bands(fam, row, d),
                grade="12.9" if fam.drive == "hex" and head != "none" and fam.unit == "metric" else
                "45H" if head == "none" else "8.8" if fam.unit == "metric" else "grade 5")
    if fam.drive == "hex":
        form.update(key=row.get("s") if fam.unit == "metric" else row.get("J"),
                    depth=row.get("t") if fam.unit == "metric" else row.get("T"))
    elif fam.drive in ("cross", "hexalobular"):
        form["recess"] = _recess(fam, row)
    elif fam.drive == "slot":
        form.update(slot=row.get("n"), depth=row.get("t"))
    angle = None if fam.angle is None else fam.angle * deg
    if head == "hex":
        af = row["s"] if fam.unit == "metric" else row["F"]
        k = row["k"] if fam.unit == "metric" else row["H"]
        head_d, head_h = 2 * af / ROOT3, k  # the head's envelope: across its corners (sharp)
        form.update(af=af, dw=row.get("dw") or 0.95 * af)
    elif head == "none":
        head_d, head_h = d, 0.0
        form.update(point=fam.point, point_d=row.get("dz") if fam.point == "cup" else row.get("dp"),
                    point_z=row.get("z"))
        if fam.unit == "inch":
            form["point_d"] = row.get("C")
    elif fam.unit == "metric":
        head_d, head_h = row["dk"], row["k"]
        form["collar"] = row.get("dc")
    else:
        head_d, head_h = row["A"], row["H"]
        form["oval"] = row.get("O")
    nut_fam = nut_family(size)
    nut_af = nut_h = None
    if nut_fam is not None:
        nrow = nut_fam.table.row(size)
        nut_af, nut_h = (nrow["s"], nrow["m"]) if nut_fam.unit == "metric" else (nrow["F"], nrow["H"])
    legacy = fam.standard in ("ISO 4762", "ISO 10642")
    name = size_name(size, pitch, coarse, legacy=legacy)
    if fam.standard == "ISO 10642":
        name += "_FLAT"
    elif not (legacy or fam.standard == "ASME B18.3 SHCS"):
        name = f"{fam.standard} {name}"
    holes = th.clearances(size)
    return Bolt(name=name, d=d * mm, head_d=head_d * mm, head_h=head_h * mm,
                nut_af=None if nut_af is None else nut_af * mm, nut_h=None if nut_h is None else nut_h * mm,
                clearances=None if holes is None else {k: v * mm for k, v in holes.items()},
                head=head, head_angle=angle, pitch=pitch * mm, source=_source_text(fam, nut_fam, holes is not None, size),
                standard=fam.standard, drive=fam.drive, lengths=th.stock_lengths(fam.table, size),
                form=ScrewForm(**form))


def _recess(fam: Family, row: dict) -> str | None:
    if fam.drive == "hexalobular":
        t = row.get("T")
        return None if t is None else f"T{t:g}"
    r = row.get("recess")
    return None if r is None else f"PH{r:g}"


def designation(bolt, length: float | None = None) -> str:
    """`ISO 4762 M8 x 30`, `ASME B18.3 SHCS 1/4-20 x 3/4`: a screw's standard, size and length."""
    form = bolt.form
    if form is None:
        return bolt.name if length is None else f"{bolt.name} x {length:g}"
    size = size_name(form.size, bolt.pitch.value, th.coarse_pitch(form.size))
    text = f"{form.family} {size}"
    if length is None:
        return text
    if form.unit == "inch":
        return f"{text} x {inch_text(length / INCH)}"
    return f"{text} x {length:g}"


def inch_text(x: float) -> str:
    """`0.75` as `3/4`, `1.25` as `1-1/4`: the nearest 64th."""
    whole, frac = int(x + 1e-9), x - int(x + 1e-9)
    n = round(frac * 64)
    if n == 64:
        whole, n = whole + 1, 0
    if n == 0:
        return f"{whole}"
    den = 64
    while n % 2 == 0:
        n, den = n // 2, den // 2
    return f"{whole}-{n}/{den}" if whole else f"{n}/{den}"


def quantity(v: float | None) -> Quantity | None:
    return None if v is None else v * mm
