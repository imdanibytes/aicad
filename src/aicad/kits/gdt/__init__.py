"""The gdt kit, `from aicad.kits import gdt`: datums and geometric tolerances (ISO 1101, ISO 5459) on a part, and what
they add up to across an assembly.

    class Cap(Part):
        def build(self):
            ...
            gdt.datum(self, "A", self.flange.bottom)                       # it sits on this face
            gdt.position(self, self.spigot.top, 0.05 * mm, "A")             # the spigot's end, 0.05 wide from A
            gdt.perpendicular(self, self.spigot, 0.02 * mm, "A")

    class Box(Assembly):
        def build(self):
            ...
            relate(self.cap.flange.bottom, self.housing.face, "rests")      # how each part is held: the core's relations
            relate(self.cap.spigot, self.housing.seat, "slides")

        def checks(self):
            yield gdt.stack_ok(self.bearing.top, self.cap.spigot.top, at_least=0.05 * mm, at_most=0.1 * mm)

A tolerance is said once, on the part, and everything that needs it reads it there: the drawing, the STEP file, a
stack-up, a release. Sizes are the core's (`self.fit(self.seat, "k6")`).

`stack_ok` follows no chain given by hand. It reads the relations that hold the parts and the tolerances of the surfaces
they meet on, and finds the largest and smallest value of the dimension over all of them at once
(`aicad.kits.gdt.zones`), in three dimensions, tilts and loose fits included.

Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass

from aicad.analysis.kits import Code
from aicad.checks import Declaration, Measured, declares
from aicad.core.graph import Feature, FeatureInstance, ModelError, Ref
from aicad.core.part import Port
from aicad.core.part_class import same_target
from aicad.core.noted import Record, note, records_of
from aicad.core.units import Quantity, mm, require, value_text
from aicad.errors import caller_source
from aicad.kit import Kit, register

LOCATES = ("position", "profile", "runout")  # they hold where a surface is, and with it which way it faces
TURNS = ("perpendicular", "parallel", "angular")  # they hold only which way it faces
FORMS = ("flat", "round")  # a surface against its own ideal shape: no datum, and it moves no mate
OF_AXIS = ("position", *TURNS)  # on a round, these hold its axis
WORDS = {"position": "position", "profile": "profile of a surface", "runout": "total run-out",
         "perpendicular": "perpendicularity", "parallel": "parallelism", "angular": "angularity", "flat": "flatness",
         "round": "cylindricity"}


@dataclass(frozen=True)
class DatumMark(Record):
    """A datum feature: its `letter` and the `target`, the feature, instance or face it is."""

    letter: str
    target: object


@dataclass(frozen=True)
class GeoTolerance(Record):
    """One geometric tolerance: its `kind` (`WORDS`), the `target`, its width `t` in mm (a diameter for an axis's
    position, perpendicularity, parallelism or angularity), the datum letters `to` in order, `mmc` (at maximum material)
    and `shift` (mm a profile's zone lies outward of the nominal surface, ISO 1101's UZ)."""

    kind: str
    target: object
    t: float
    to: tuple
    mmc: bool
    shift: float


def _target(part, on, call: str, source):
    if isinstance(on, Port) and on.kind == "face":
        on = on.ref
    part._own_targets(call, "self.bore", (on,), source, code="bad-tolerance")
    return on


def _noted(part, kind: type) -> list:
    """What `part`'s running build() has noted so far (`records_of` would record it again)."""
    return [r for r in part._records if isinstance(r, kind)]


def datum(part, letter: str, on) -> None:
    """`gdt.datum(self, "A", self.base.bottom)`, in `build()`: the feature or face `on` is datum `letter` of this part, a
    capital letter. Its place in a tolerance's list says what it holds: the first all it can, the next only what is left
    free (ISO 5459); `"A-B"` in a tolerance is one datum made of the two (a shaft's seats). `bad-tolerance` for a letter used twice, or for something not of this part."""
    source = caller_source()
    if not (isinstance(letter, str) and len(letter) == 1 and "A" <= letter <= "Z" and letter not in "IOQ"):
        raise ModelError(f"gdt.datum takes one capital letter (not I, O or Q, which read as figures), got "
                         f"{value_text(letter)}", path=part.path, code="bad-tolerance", source=source)
    on = _target(part, on, "gdt.datum", source)
    for old in _noted(part, DatumMark):
        if old.letter == letter:
            raise ModelError(f"datum {letter} is already {old.target} (at {old.source}): one letter, one datum",
                             path=part.path, code="bad-tolerance", source=source)
    note(DatumMark(letter, on, source=source))


def _tolerance(part, kind: str, on, t, to: tuple, mmc: bool = False, shift=None) -> None:
    source, call = caller_source(), f"gdt.{kind}"

    def bad(message: str) -> ModelError:
        return ModelError(f"{call}: {message}", path=part.path, code="bad-tolerance", source=source)

    on = _target(part, on, call, source)
    t = require(t, "length", f"{call} t", source)
    if t.value < 0 or (t.value == 0 and not mmc):
        raise bad(f"a zone is wider than 0mm, got {t} (0mm is for mmc=True, where the hole's size gives it width)")
    marks = {m.letter: m for m in _noted(part, DatumMark)}
    if not all(isinstance(d, str) for d in to):
        raise bad(f"datums are letters (\"A\", \"A-B\"), got {', '.join(map(value_text, to))}")
    letters = [letter for d in to for letter in d.split("-")]
    unknown = [d for d in letters if d not in marks]
    if unknown:
        raise bad(f"{', '.join(map(value_text, unknown))} is no datum of this part (it has "
                  f"{', '.join(marks) or 'none'}): name it first, gdt.datum(self, \"A\", self.base.bottom)")
    if len(set(letters)) != len(letters) or len(to) > 3:
        raise bad(f"takes up to three datums, each once, got {', '.join(to)}")
    if kind in (*TURNS, "runout") and not to:
        raise bad("needs a datum to be measured from")
    if mmc and not any(same_target(f.target, on) for f in part._fits):
        raise bad("mmc=True lets the zone grow as the hole does, so it needs the hole's size limits: "
                  "self.fit(self.bore, \"H7\") before it")
    shift = 0.0 if shift is None else require(shift, "length", f"{call} shift", source).value
    if shift and not to:
        raise bad("shift= moves the zone out from where the datums put the surface: name them")
    for old in _noted(part, GeoTolerance):
        if old.kind == kind and old.to == tuple(to) and same_target(old.target, on):
            raise bad(f"{on} already has a {WORDS[kind]} from the same datums (at {old.source}): say it once")
    note(GeoTolerance(kind, on, t.value, tuple(to), mmc, shift, source=source))


def position(part, on, t: Quantity, *to: str, mmc: bool = False) -> None:
    """`gdt.position(self, self.bore, 0.05 * mm, "A", "B")`, in `build()`: the axis of `on` lies in a cylinder of
    diameter `t` about its place in the model, measured from datums A then B; a flat face lies between two planes `t`
    apart about its place. `mmc=True`: `t` holds for the smallest hole its limits allow (the largest shaft), and grows
    by as much as the hole is bigger (ISO 2692). With no datum it is held to nothing but the other tolerances."""
    _tolerance(part, "position", on, t, to, mmc)


def profile(part, on, t: Quantity, *to: str, shift: Quantity | None = None) -> None:
    """`gdt.profile(self, self.top.end, 0.1 * mm, "A")`, in `build()`: the surface `on` lies in a band `t` wide centred on
    its modelled shape, measured from the datums. `shift=` moves the band out of the material: a bought ring's width of
    0/-0.12 is `profile(..., 0.12 * mm, "A", shift=-0.06 * mm)`."""
    _tolerance(part, "profile", on, t, to, shift=shift)


def runout(part, on, t: Quantity, *to: str) -> None:
    """`gdt.runout(self, self.seat_b, 0.01 * mm, "A")`, in `build()`: turned about datum A's axis, a gauge anywhere on the
    round `on` moves by at most `t` (total run-out)."""
    _tolerance(part, "runout", on, t, to)


def perpendicular(part, on, t: Quantity, *to: str, mmc: bool = False) -> None:
    """`gdt.perpendicular(self, self.shoulder, 0.01 * mm, "A")`, in `build()`: `on` is square to datum A within `t`,
    wherever it lies."""
    _tolerance(part, "perpendicular", on, t, to, mmc)


def parallel(part, on, t: Quantity, *to: str, mmc: bool = False) -> None:
    """`gdt.parallel(self, self.top.end, 0.02 * mm, "A")`, in `build()`: `on` is parallel to datum A within `t`, wherever it
    lies."""
    _tolerance(part, "parallel", on, t, to, mmc)


def angular(part, on, t: Quantity, *to: str) -> None:
    """`gdt.angular(self, self.ramp.end, 0.05 * mm, "A")`, in `build()`: `on` is at its modelled angle to datum A within a
    zone `t` wide."""
    _tolerance(part, "angular", on, t, to)


def flat(part, on, t: Quantity) -> None:
    """`gdt.flat(self, self.base.bottom, 0.02 * mm)`, in `build()`: the face `on` lies between two planes `t` apart. A
    stack-up leaves form out: a part sits on the high points its datum is taken from."""
    _tolerance(part, "flat", on, t, ())


def cylindrical(part, on, t: Quantity) -> None:
    """`gdt.cylindrical(self, self.seat, 0.005 * mm)`, in `build()`: the round `on` lies between two coaxial cylinders `t`
    apart. A stack-up leaves form out."""
    _tolerance(part, "round", on, t, ())


def tolerances(part) -> tuple:
    """`(datums, tolerances)`: `{letter: DatumMark}` and `[GeoTolerance]`, what `part`'s `build()` declared."""
    return {m.letter: m for m in records_of(part, DatumMark)}, records_of(part, GeoTolerance)


# --- the check -----------------------------------------------------------------------------------------------------

@dataclass(frozen=True, eq=False)
class StackOk(Declaration):
    """`gdt.stack_ok(a, b, ...)`."""

    measured_by = Measured("aicad.kits.gdt.kernel.stack_measured:run")
    levels = ("medium",)
    reads_world = False

    a: object = None
    b: object = None
    at_least: Quantity | None = None
    at_most: Quantity | None = None
    how: str = "worst"
    filled: tuple = ()

    def default_name(self) -> str:
        return f"gdt.stack_ok({_end_name(self.a)}, {_end_name(self.b)})"


def _end_name(end) -> str:
    path = str(end)
    return path.split(".", 1)[-1] if "." in path else path


@declares
def stack_ok(a, b, *, at_least: Quantity | None = None, at_most: Quantity | None = None, how: str = "worst",
             filled: tuple = (), name: str | None = None, runs_at: str | None = None) -> StackOk:
    """`yield gdt.stack_ok(self.bearing.top, self.shim.bottom, at_least=0.05 * mm, at_most=0.1 * mm)`: the distance
    between `a` and `b` stays in its limits for every set of parts within their tolerances. `a` and `b` are features,
    faces or face ports of the parts below this assembly: two flat faces (the gap between them), two parallel axes (their
    centre distance), or two rounds on one axis (how far off centre one can be: give `at_most`).

    `how="worst"`: every tolerance at its worst end together. `how="likely"`: their root-sum-square, 99.73% of
    assemblies if each tolerance is three standard deviations of a centred process; loose fits are still taken at their
    worst, as a hand or gravity takes them up, not chance.

    `filled=` the thicknesses of a shim that is chosen at assembly, once the parts are measured (`shim.spec.thicknesses`):
    the limits are then what is left beside it, and the check asks whether every room the parts can leave has a pack of
    at most three of them (or none) that leaves that. The way to a tight fit from loose parts.

    It reads the assembly's relations (`relate()`, a joint's `kind=`) in the order they are made, as a part's datums are
    read: the first holds its parts in every way it can, a later one only in the ways still free. `rests` presses two faces together, `press` and
    `bonded` hold two rounds or faces together, `slides` and `turns` leave a shaft loose in its hole by their sizes. A
    failure lists what takes up the range, largest first. `stack-loose`: a surface on the way is held by no tolerance or
    no relation. `stack-jammed`: two mates hold one part in the same way, and it cannot meet both."""
    source = caller_source()
    for end, what in ((a, "a"), (b, "b")):
        if not isinstance(end, (Feature, FeatureInstance, Ref)) and not (isinstance(end, Port) and end.kind == "face"):
            raise ModelError(f"gdt.stack_ok({what}) takes a feature, a face or a face port (self.cap.spigot.top), got "
                             f"{value_text(end)}", code="bad-check-args", source=source)
    if at_least is None and at_most is None:
        raise ModelError("gdt.stack_ok needs a limit: at_least=0.05 * mm, at_most=0.1 * mm, or both",
                         code="bad-check-args", source=source)
    limits = [None if x is None else require(x, "length", f"gdt.stack_ok {w}", source)
              for x, w in ((at_least, "at_least"), (at_most, "at_most"))]
    if how not in ("worst", "likely"):
        raise ModelError(f"gdt.stack_ok how= is \"worst\" or \"likely\", got {value_text(how)}", code="bad-check-args",
                         source=source)
    filled = tuple(require(mm * t if isinstance(t, float) else t, "length", "gdt.stack_ok filled", source).value
                   for t in filled)
    if filled and None in limits:
        raise ModelError("gdt.stack_ok filled= needs both limits, what a shim leaves: at_least=0.05 * mm, at_most=0.1 * mm",
                         code="bad-check-args", source=source)
    return StackOk(a, b, *limits, how, filled, name=name, source=source)


KIT = register(Kit(
    name="gdt", module=__name__,
    drawing_marks=("aicad.kits.gdt.kernel.tolerance_frames:marks",),
    step_marks=("aicad.kits.gdt.kernel.step_marks:marks",),
    step_lines=("aicad.kits.gdt.kernel.step_marks:lines",),
    summary="datums and geometric tolerances on parts, and what they add up to across an assembly",
    codes=(Code("stack-up", "gdt.stack_ok: a dimension leaves its limits within the parts' tolerances",
                analysis_only=False),
           Code("stack-loose", "gdt.stack_ok: a surface no tolerance or no relation holds", analysis_only=False),
           Code("stack-jammed", "gdt.stack_ok: mates that cannot all be met at once", analysis_only=False)),
))

__all__ = ["KIT", "DatumMark", "GeoTolerance", "StackOk", "angular", "cylindrical", "datum", "flat", "parallel",
           "perpendicular", "position", "profile", "runout", "stack_ok", "tolerances"]
