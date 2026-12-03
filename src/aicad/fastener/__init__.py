"""Fasteners (spec `2026-11-22-aicad-fasteners-design.md`): any standard screw, bolt, nut and washer, made from the
standards' tables (every value cites the page it was read from).

    from aicad import fastener
    fastener.screw("ISO 4762 M8")            # a socket head cap screw: the catalog `Bolt` (M8 is this one)
    fastener.screw("M8", head="button")      # ISO 7380-1; "M8x1" a fine pitch; "DIN 912 M8" ISO 4762's
    fastener.screw("1/4-20 BHCS")            # ASME B18.3
    fastener.nut("ISO 7040 M20"), fastener.nut("M8", style="flange"), fastener.nut("3/8-16 nyloc")
    fastener.washer("ISO 7093 M8"), fastener.washer("M8", style="spring"), fastener.washer("1/4 W")
    fastener.stud("DIN 835 M8")              # a stud: its metal end 2d; parse_stud("DIN 835 M8x40") with its length
    spec, length = fastener.parse("ISO 4762 M8x30")   # with its length, mm
    fastener.families(), fastener.sizes("ISO 7380-1")

The parts are `aicad.parts.Screw`, `Nut`, `Washer` and `Stud`; `aicad help fasteners` is the reference. Pure Python: never
imports OCP or `aicad.kernel`. `NutSpec`, `WasherSpec` and `StudSpec` load on first use (they build on `aicad.parts.data`)."""
from aicad.fastener import thread_sizes
from aicad.fastener.designation import Read, read
from aicad.fastener.families import (DRIVES, FAMILIES, HEADS, KINDS, NUT_STYLES, POINTS, WASHER_STYLES, Family,
                                     family, of_kind)
from aicad.fastener.screw_specs import ScrewForm, designation, inch_text, screw_of
from aicad.fastener.table import INCH, FastenerError, StandardTable
from aicad.fastener.stud import STUDS, StudTable, parse_stud, stud
from aicad.core.units import mm

_DEFAULT_STYLE = {"screw": "socket", "nut": "hex", "washer": "plain"}


def _choose(kind: str, r: Read, style: str | None, drive: str | None = None, point: str | None = None) -> Family:
    """The family `r` names: its standard; else the family of `kind` (in its size's unit) whose words it names most,
    matching `style`, `drive` and `point` where given; else its kind's default. The first such that lists its size."""
    unit = "metric" if thread_sizes.is_metric(r.size) else "inch"
    if r.family is not None:
        fam = r.family
        if fam.kind != kind:
            raise FastenerError(f"{fam.standard} makes {fam.kind}s ({fam.title}), not {kind}s: "
                                f"fastener.{fam.kind}(...)")
        if fam.unit != unit:
            raise FastenerError(f"{fam.standard} is an {fam.unit} standard: {r.size} is not one of its sizes "
                                f"({', '.join(fam.sizes)})")
        return fam
    valid = {"screw": HEADS, "nut": NUT_STYLES, "washer": WASHER_STYLES}[kind]
    if style is not None and style not in valid:
        raise FastenerError(f"a {kind}'s {'head' if kind == 'screw' else 'style'} is one of {', '.join(valid)}, got "
                            f"{style!r}")
    if drive is not None and drive not in DRIVES:
        raise FastenerError(f"a drive is one of {', '.join(DRIVES)}, got {drive!r}")
    if point is not None and point not in POINTS:
        raise FastenerError(f"a set screw's point is one of {', '.join(POINTS)}, got {point!r}")
    text = " " + " ".join(r.words) + " "
    cands = [f for f in of_kind(kind, unit) if (style is None or f.style == style)
             and (drive is None or f.drive == drive) and (point is None or f.point == point)]

    def score(f: Family) -> int:
        return sum(len(w.split()) for w in f.words if f" {w} " in text)

    scored = sorted(cands, key=lambda f: (-score(f), not f.default))
    if scored and score(scored[0]) == 0 and style is None and drive is None and point is None:
        scored = [f for f in scored if f.style == _DEFAULT_STYLE[kind]] + \
                 [f for f in scored if f.style != _DEFAULT_STYLE[kind]]
    for f in scored:
        if f.table.has(r.size):
            return f
    if not scored:
        raise FastenerError(f"no {unit} {kind} in aicad is {' '.join(x for x in (style, drive, point) if x)}: "
                            f"aicad help fasteners lists them")
    have = sorted({s for f in scored[:3] for s in f.sizes}, key=threads_sort)
    raise FastenerError(f"no {scored[0].title} of {r.size} in {scored[0].standard}: it lists "
                        f"{', '.join(scored[0].sizes)}" + ("" if have == list(scored[0].sizes) else ""))


def threads_sort(size: str) -> float:
    return thread_sizes.d_of(size)


def screw(designation_text: str, *, head: str | None = None, drive: str | None = None, point: str | None = None):
    """A screw or bolt (the catalog `Bolt`) by its designation: `screw("ISO 4762 M8")`, `screw("M8", head="hex")`,
    `screw("M8x1")` (a fine pitch), `screw("#10-32 BHCS")`. A length in it is read and dropped (`parse` keeps it)."""
    r = read(designation_text, "screw")
    return screw_of(_choose("screw", r, head, drive, point), r.size, r.pitch)


def nut(designation_text: str, *, style: str | None = None):
    """A nut (`NutSpec`) by its designation: `nut("ISO 7040 M8")`, `nut("M8", style="flange")`, `nut("M8 nyloc")`,
    `nut("1/4-20")` (ASME B18.2.2; a machine screw nut below 1/4in)."""
    nut_of = _nuts().nut_of
    r = read(designation_text, "nut")
    return nut_of(_choose("nut", r, style), r.size, r.pitch)


def washer(designation_text: str, *, style: str | None = None):
    """A washer (`WasherSpec`) for a bolt by its designation: `washer("ISO 7089 8")` (by the bolt's d, as the
    standard designates it), `washer("M8")`, `washer("M8", style="large")`, `washer("1/4 W")`."""
    washer_of = _nuts().washer_of
    r = read(designation_text, "washer")
    return washer_of(_choose("washer", r, style), r.size)


def parse(designation_text: str, kind: str | None = None):
    """`(spec, length)`: a designation's spec and its length in mm (None when it gives none). `kind` is read from it
    ("nyloc" a nut, "washer" a washer, a screw otherwise) unless given."""

    r = read(designation_text, kind)
    k = r.kind or "screw"
    spec = {"screw": lambda: screw_of(_choose("screw", r, None), r.size, r.pitch),
            "nut": lambda: nut(designation_text), "washer": lambda: washer(designation_text)}[k]()
    if r.length is not None and k == "screw":
        check_length(spec, r.length)
    return spec, (None if r.length is None else r.length * mm)


def check_length(bolt, length: float) -> None:
    """Refuse a length (mm) that is neither one of `bolt`'s stock lengths nor a longer one on its standard's series
    (`thread_sizes.longer_lengths`), naming them."""
    lengths = bolt.lengths
    if not lengths or any(abs(length - v) < 1e-6 for v in lengths):
        return
    longer = thread_sizes.longer_lengths(family(bolt.form.family).table, bolt.form.size) \
        if bolt.form is not None else ()
    if any(abs(length - v) < 1e-6 for v in longer):
        return
    unit = bolt.form.unit if bolt.form is not None else "metric"

    def shown(values):
        return ", ".join(inch_text(v / INCH) for v in values) + "in" if unit == "inch" else \
            ", ".join(f"{v:g}" for v in values) + "mm"

    more = f" (longer to order: {shown(longer[:4])}{' ...' if len(longer) > 4 else ''})" if longer else ""
    raise FastenerError(f"{designation(bolt)} comes in {shown(lengths)}{more}, not {length:g}mm")


def families(kind: str | None = None) -> list[Family]:
    """Every family (of `kind`: "screw", "nut", "washer"), metric then inch."""
    return [f for f in FAMILIES.values() if kind is None or f.kind == kind]


def sizes(standard: str) -> tuple:
    """The sizes `standard` lists ("ISO 7380-1": M3 to M16)."""
    return family(standard).sizes


def _nuts():
    """`aicad.parts.nut_data`, where nuts and washers are made (bought-in rows, on `aicad.parts.data`): imported on
    first use, as `aicad.parts` builds on this package."""
    from aicad.parts import nut_data

    return nut_data


def __getattr__(name):
    if name in ("NutSpec", "WasherSpec", "StudSpec", "nut_of", "washer_of", "thread_bolt"):
        return getattr(_nuts(), name)
    raise AttributeError(f"module 'aicad.fastener' has no attribute {name!r}")  # builtin-ok: a module __getattr__


__all__ = ["DRIVES", "FAMILIES", "FastenerError", "Family", "HEADS", "INCH", "KINDS", "NUT_STYLES", "NutSpec", "POINTS",
           "Read", "ScrewForm", "StandardTable", "WASHER_STYLES", "WasherSpec", "check_length", "designation", "families",
           "family", "nut", "nut_of", "parse", "read", "screw", "screw_of", "sizes", "thread_bolt", "washer",
           "washer_of"]
