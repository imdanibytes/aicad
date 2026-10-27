"""`covers(tip, area, by=[slides])` (R1 spec §4): a tip reaches every point of a rectangle (a face, or two corners)
over its slides' ranges, the shortfall named on each side. A router's working area and a plotter's sheet are both
this check. Measured by `aicad.kernel.covers`.

    yield mech.covers(self.x.cutter.tip, self.y.spoilboard.top, by=[self.x.travel, self.y.travel, self.z.travel])
    yield mech.covers(self.pen.tip, (xyz(x=-74*mm, y=-105*mm, z=0*mm), xyz(x=74*mm, y=105*mm, z=0*mm)),
                      by=[x, y], on=self.bed)

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass

from aicad.checks import Declaration, Measured, check_part, short_name
from aicad.core.graph import ModelError
from aicad.core.part import Port, export_target
from aicad.core.units import value_text
from aicad.core.xyz import PartPoint
from aicad.errors import caller_source
from aicad.checks import declares


ONCE = "give each axis once; for a dual-drive gantry, the one slide that carries it"  # batch 7 (I9)


def _bad(message: str, source) -> ModelError:
    return ModelError(message, code="bad-check-args", source=source)


@dataclass(frozen=True, eq=False)
class Covers(Declaration):
    """`covers(...)`'s declaration: `tip` a frame port (a cutter's or a pen's tip), `area` a face port or two
    `xyz` corners in the checking assembly's axes, `slides` the motions it reaches over, `on` the part a corner
    area moves with (None: fixed)."""

    measured_by = Measured("aicad.kernel.covers:run_covers")

    tip: object = None
    area: object = None
    slides: tuple = ()
    on: object = None

    def default_name(self) -> str:
        what = (f"{short_name(self.area.owner)}.{self.area.name}" if isinstance(self.area, Port) else
                f"{self.area[0]} to {self.area[1]}")
        return f"covers({short_name(self.tip.owner)}.{self.tip.name}, {what})"


@declares
def covers(tip, area, *, by, on=None, name: str | None = None) -> Covers:
    """The `tip` (a frame or datum port of a child: an `EndMill`'s `tip`) reaches all of `area` (a face port of a
    child, its face's extent in its plane; or two `xyz` corners of a rectangle in the checking assembly's axes, on
    one plane, moving with the part `on` when given) over the ranges of the `by` slides (`mech.Slide`s, or a
    sub-assembly's exported travel): each slide moves the tip when it moves the tip's part and the area the other way
    when it moves the area's. A failure names the shortfall on each side and the slide to lengthen; a tip that never
    gets to the area's plane fails too (final review M11), naming the range along the normal that takes it there, or,
    with no slide of `by` moving it toward the plane, the slide to add (a router's Z: by=[x, y, z]). The slides are
    taken square to each other and to the area, as turns' lines are, each axis once: a slide given twice, or two
    parallel slides that move the same part with neither carrying the other (a dual-drive gantry's two screws), is
    refused (batch 7: each slide's range is added to the reach); a fine stage on a coarse one's carriage adds its
    range. `turns` takes a dual-drive gantry's two slides as one axis (final review M7); covers wants the one slide
    that carries the part, whose range is the reach."""
    from aicad.kits.mech.checks import motion_of
    from aicad.kits.mech.slide import Slide

    source = caller_source()
    if not (isinstance(tip, Port) and tip.kind in ("frame", "datum")):
        raise _bad(f"covers tip is a child's frame port, its tip (self.cutter.tip), got {value_text(tip)}", source)
    if isinstance(area, Port):
        if area.kind != "face":
            raise _bad(f"covers area is a face port (self.spoilboard.top) or two corners (xyz(...), xyz(...)), got "
                       f"the {area.kind} port {area}", source)
    elif not (isinstance(area, (tuple, list)) and len(area) == 2 and all(isinstance(p, PartPoint) for p in area)
              and all(c is not None for p in area for c in p.coords)):
        raise _bad(f"covers area is a face port (self.spoilboard.top) or two corners with x, y and z each "
                   f"((xyz(x=-150*mm, y=-150*mm, z=0*mm), xyz(x=150*mm, y=150*mm, z=0*mm))), got "
                   f"{value_text(area)}", source)
    else:
        area = tuple(area)
        odd = next((p for p in area if not all(math.isfinite(c) for c in p.coords)), None)
        if odd is not None:  # R1 batch 10 B19: a NaN corner passed, an infinite one failed uncoded in the kernel
            raise _bad(f"covers: the corner {odd} is not a point: give each corner finite x, y and z "
                       f"(xyz(x=150*mm, y=150*mm, z=0*mm))", source)
        same = sum(abs(p - q) < 1e-6 for p, q in zip(area[0].coords, area[1].coords))
        if same != 1:  # batch 5 (T9 minor): named here, at the user's line, and in the right words
            shape = {0: "span a box", 2: "span a line", 3: "are one point"}[same]
            raise _bad(f"covers: the corners {area[0]} and {area[1]} {shape}, not a rectangle: give them one "
                       f"coordinate the same (the plane's height) and the other two different", source)
    slides = tuple(motion_of(s, "covers by", source) for s in (by if isinstance(by, (list, tuple)) else [by]))
    if not slides or not all(isinstance(s, Slide) for s in slides):
        raise _bad(f"covers by is the slides the tip reaches over, [self.x.travel, self.y.travel], got "
                   f"{value_text(by)}", source)
    twice = next((s for i, s in enumerate(slides) if any(s is t for t in slides[:i])), None)
    if twice is not None:  # batch 7 (I9): each slide's range is added to the reach, so a repeated one counts twice
        raise _bad(f"covers by: {short_name(twice.part)} is given twice: {ONCE}", source)
    if on is not None:
        if isinstance(area, Port):
            raise _bad("covers on= is for a corner area: a face port moves with its own part", source)
        on = check_part(export_target(on), "covers on", source)
    return Covers(tip, area, slides, on, name=name, source=source)
