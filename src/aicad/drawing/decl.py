"""The drawing declarations (M9 spec §3, §7): what a part's `drawing()` (M9b) or the command line asks a drawing to
add. Plain data; the kernel (`kernel.drawing`) checks them against the part and refuses with `bad-drawing-args`.

- `Section("A", plane="x", at=80*mm, view="front")`: a section on an axis plane of the part's own axes at an offset
  in its own coordinates (as its model reads), turned into the shop frame for drawing (`kernel.drawing_section.
  to_shop`, which keeps the given plane in `own` for refusals), its cut line drawn on the parent `view` (a shop-frame
  view), the section view labelled `A–A` (spec §3).
- `Detail("B", around=(x, y), radius=8*mm, scale=5, view="top")`: a circle of the parent view (`around` in its 2D
  coordinates, model mm) drawn again at `scale` (ISO 5455's list), labelled `B (5:1)`.

- `Dim.distance(a, b, view=, along=, tol=)`, `Dim.diameter(ref, view=, fit=, tol=, nominal=)`, `Dim.angle(a, b, view=)`:
  a declared dimension (spec §7), its refs (a face ref, feature, datum, hole or a path string, as `measure` takes them)
  kept as given for `kernel.drawing_dims` to turn into a `measure` expression, with the user's line that made it
  (`source`, for its refusals). `along` is an axis of the part's own axes, turned into the shop frame there.
  `Note(text)`: a note on the sheet. `Auto(on)`: whether the automatic dimensions (M9b, spec §8) are drawn
  (`Auto(False)`: only the declared ones).

Lengths may be numbers (mm) or `Quantity`s. `parse_section` and `parse_detail` read the command line's
`A:x=80[:front]` and `B:30,40:8:5[:top]` into the `drawing` action's objects (view names in any case, offsets finite),
and `section_of` and `detail_of` turn those into the declarations. Pure."""
import math
from dataclasses import dataclass, field

from aicad.core.iso286 import Tolerance
from aicad.errors import AicadError, caller_source
from aicad.core.units import as_mm as mm

BAD_ARGS_CODE = "bad-drawing-args"
PLANES = ("x", "y", "z")


def refused(message: str, path: str | None = None, source: str | None = None) -> AicadError:
    """A `bad-drawing-args` refusal."""
    return AicadError(message, path=path, code=BAD_ARGS_CODE, source=source)


@dataclass(frozen=True)
class Section:
    """A section `label` on the plane `plane` (`x`, `y` or `z` of the part's own axes) at `at` (mm, the part's own
    coordinates), its cut line on the parent `view` (a shop-frame view); the side between the viewer and the plane is
    taken away (spec §3). Once turned into the shop frame (`kernel.drawing_section.to_shop`), `plane` and `at` are
    the shop frame's and `own` is `(plane, at, sign, shift)`: the given plane and offset, and how a shop offset reads
    back in the part's coordinates (`own = (shop - shift) * sign`)."""

    label: str
    plane: str = "x"
    at: object = 0.0
    view: str = "front"
    own: tuple | None = field(default=None, repr=False, compare=False)


@dataclass(frozen=True)
class Detail:
    """A detail `label` of the parent `view` (a view name or a section's label): the circle about `around` (the
    view's 2D coordinates, mm) of `radius`, drawn at `scale` (5 for 5:1, 0.5 or `"1:2"`)."""

    label: str
    around: tuple = (0.0, 0.0)
    radius: object = 8.0
    scale: object = 5
    view: str = "top"


AXES = ("x", "y", "z")
DIM_KINDS = ("distance", "diameter", "angle")


@dataclass(frozen=True, eq=False)
class Dim:
    """A declared dimension (spec §7): its `kind` (`DIM_KINDS`), its refs `a` and `b` (`b` None for a diameter), the
    `view` to put it in (None: the view that shows it true), `along` (`x`, `y` or `z` of the part's own axes: two
    hole axes' distance along it), `tol` (± mm, or `(upper, lower)`), `fit` (an ISO 286 class, a diameter's),
    `nominal` (a diameter's intended size, mm, which its text and limits are drawn on; None: the modelled size to
    0.001mm) and `source` (the user's `file.py:LINE` that made it). Made by `Dim.distance`,
    `Dim.diameter` and `Dim.angle`."""

    kind: str
    a: object
    b: object = None
    view: str | None = None
    along: str | None = None
    tol: object = None
    fit: str | None = None
    source: str | None = field(default=None, repr=False, compare=False)
    nominal: float | None = None

    @classmethod
    def distance(cls, a, b, *, view: str | None = None, along: str | None = None, tol=None) -> "Dim":
        """The distance from `a` to `b`: square across two parallel planes, a hole's axis to a plane, axis to axis
        (along the part's own `along` axis where given), else between their nearest points (spec §7)."""
        source = caller_source()
        if along is not None and along not in AXES:
            raise refused(f"Dim.distance(along=) is one of x, y or z (the part's own axes), got {along!r}",
                          source=source)
        return cls("distance", a, b, _view(view, source), along, _tol(tol, source), source=source)

    @classmethod
    def diameter(cls, ref, *, view: str | None = None, fit: str | None = None, tol=None, nominal=None) -> "Dim":
        """The diameter of `ref` (a hole, a cylinder's faces, a disc), `measure`'s `<ref>.diameter`, with an ISO 286
        `fit` (`"H7"`) or a `tol` (not both), drawn on `nominal` (the intended size, `8*mm`) where given, else on the modelled
        size to 0.001mm: a bore modelled at 8.05 with `nominal=8*mm, fit="H7"` reads `⌀8 H7` and is out of its
        limits (`drawing-tolerance`)."""
        source = caller_source()
        if fit is not None and not isinstance(fit, (str, Tolerance)):
            raise refused(f"Dim.diameter(fit=) is an ISO 286 class such as \"H7\", or a Tolerance, got {fit!r}",
                          source=source)
        if fit is not None and tol is not None:
            raise refused(f"Dim.diameter takes fit= or tol=, not both: fit={fit} already gives its limits, so "
                          f"tol={tol!r} would be left out", source=source)
        return cls("diameter", ref, None, _view(view, source), None, _tol(tol, source), fit, source=source,
                   nominal=_nominal(nominal, source))

    @classmethod
    def angle(cls, a, b, *, view: str | None = None) -> "Dim":
        """The angle between `a` and `b` (two planes, or two axes), `measure`'s `angle(a, b)`."""
        source = caller_source()
        return cls("angle", a, b, _view(view, source), source=source)


def _view(view, source=None):
    if view is not None and not isinstance(view, str):
        raise refused(f"a dimension's view= is a view's name (front, top, right, ...), got {view!r}", source=source)
    return view.strip().lower() if view is not None else None


def _tol(tol, source=None):
    """`tol` as ± mm, or `(upper, lower)` mm (a `Tolerance`'s too); None for none. Refused unless finite numbers or
    lengths."""
    if tol is None:
        return None
    if isinstance(tol, Tolerance):
        return tol.upper, tol.lower
    try:
        got = (mm(tol[0]), mm(tol[1])) if isinstance(tol, (tuple, list)) and len(tol) == 2 else mm(tol)
    except (TypeError, ValueError):
        got = None
    if got is None or not all(math.isfinite(v) for v in (got if isinstance(got, tuple) else (got,))):
        raise refused(f"a dimension's tol= is ± mm (0.05) or (upper, lower) mm, got {tol!r}", source=source)
    return got


def _nominal(nominal, source=None):
    """A diameter's `nominal=` as mm; None for none. Refused unless a finite positive number or length."""
    if nominal is None:
        return None
    plain = isinstance(nominal, (int, float)) and not isinstance(nominal, bool)
    got = float(mm(nominal)) if plain or getattr(nominal, "dim", None) == "length" else None
    if got is None or not math.isfinite(got) or got <= 0:
        raise refused(f"Dim.diameter(nominal=) is the intended size, a positive length (8*mm), got {nominal!r}",
                      source=source)
    return got


@dataclass(frozen=True)
class Note:
    """A note printed on the sheet (spec §7): `Note("Break sharp edges 0.2")`."""

    text: str

    def __post_init__(self):
        if not isinstance(self.text, str) or not self.text.strip():
            raise refused(f"Note(text) takes the note's text, got {self.text!r}")


@dataclass(frozen=True)
class Auto:
    """Whether the drawing adds its automatic dimensions and callouts (spec §8); `Auto(False)` leaves only the
    declared ones."""

    on: bool = True

    def __post_init__(self):
        if not isinstance(self.on, bool):
            raise refused(f"Auto(on) takes True or False, got {self.on!r}")


DECLARATIONS = (Dim, Section, Detail, Note, Auto)


# --- the command line's and the action's forms ---------------------------------------------------------------------

SECTION_FORM = ("LABEL:PLANE=AT[:VIEW], e.g. A:x=80 or A:y=40mm:top (PLANE and AT in the part's own axes and "
                "coordinates; VIEW default front)")
DETAIL_FORM = "LABEL:X,Y:RADIUS:SCALE[:VIEW], e.g. B:30,40:8:5 or B:30,40:8:5:front (VIEW default top)"


def _number(text: str) -> float | None:
    text = text.strip().removesuffix("mm").strip()
    try:
        got = float(text)
    except ValueError:
        return None
    return got if math.isfinite(got) else None


def parse_section(text: str) -> dict | None:
    """`"A:x=80"`, `"A:x=80mm:top"` as the action's `{"label", "plane", "at", "view"?}`, None when malformed."""
    parts = text.split(":")
    if len(parts) not in (2, 3) or not parts[0].strip():
        return None
    plane, sep, at = parts[1].partition("=")
    value = _number(at) if sep else None
    if plane.strip().lower() not in PLANES or value is None:
        return None
    out = {"label": parts[0].strip(), "plane": plane.strip().lower(), "at": value}
    if len(parts) == 3:
        if not parts[2].strip():
            return None
        out["view"] = parts[2].strip().lower()
    return out


def parse_detail(text: str) -> dict | None:
    """`"B:30,40:8:5"`, `"B:30,40:8:5:front"` as the action's `{"label", "around", "radius", "scale", "view"?}`,
    None when malformed."""
    parts = text.split(":")
    if len(parts) not in (4, 5) or not parts[0].strip():
        return None
    xy = [_number(v) for v in parts[1].split(",")]
    radius, scale = _number(parts[2]), _number(parts[3])
    if len(xy) != 2 or None in xy or radius is None or scale is None:
        return None
    out = {"label": parts[0].strip(), "around": xy, "radius": radius, "scale": scale}
    if len(parts) == 5:
        if not parts[4].strip():
            return None
        out["view"] = parts[4].strip().lower()
    return out


def section_of(given) -> Section:
    """A `Section` from the action's object (`parse_section`'s form), refused (`bad-drawing-args`) when malformed."""
    if not isinstance(given, dict) or set(given) - {"label", "plane", "at", "view"} or \
            not isinstance(given.get("label"), str) or given.get("plane") not in PLANES or \
            isinstance(given.get("at"), bool) or not isinstance(given.get("at"), (int, float)) or \
            not math.isfinite(given["at"]) or not isinstance(given.get("view", "front"), str):
        raise refused(f"a section is {{\"label\", \"plane\" (x, y or z), \"at\" (mm), \"view\"?}} ({SECTION_FORM}), "
                      f"got {given!r}")
    return Section(given["label"], given["plane"], float(given["at"]), given.get("view", "front").strip().lower())


def detail_of(given) -> Detail:
    """A `Detail` from the action's object (`parse_detail`'s form), refused (`bad-drawing-args`) when malformed."""
    def num(v) -> bool:
        return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)

    around = given.get("around") if isinstance(given, dict) else None
    if not isinstance(given, dict) or set(given) - {"label", "around", "radius", "scale", "view"} or \
            not isinstance(given.get("label"), str) or not isinstance(around, (list, tuple)) or len(around) != 2 or \
            not all(num(v) for v in around) or not num(given.get("radius")) or \
            not (num(given.get("scale")) or isinstance(given.get("scale"), str)) or \
            not isinstance(given.get("view", "top"), str):
        raise refused(f"a detail is {{\"label\", \"around\" [x, y], \"radius\", \"scale\", \"view\"?}} ({DETAIL_FORM}), "
                      f"got {given!r}")
    return Detail(given["label"], (float(around[0]), float(around[1])), float(given["radius"]),
                  scale_arg(given["scale"]), given.get("view", "top").strip().lower())


def scale_arg(x):
    """A scale as given: a decimal string (`"0.5"`, `"5"`) as its number, as the action's and MCP's number form;
    anything else (`"1:2"`, a number) as it is, for `sheet.parse_scale`."""
    if isinstance(x, str) and ":" not in x:
        got = _number(x)
        return x if got is None else got
    return x
