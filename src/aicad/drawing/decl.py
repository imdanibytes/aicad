"""The drawing declarations (M9 spec §3, §7): what a part's `drawing()` (M9b) or the command line asks a drawing to
add. Plain data; the kernel (`kernel.drawing`) checks them against the part and refuses with `bad-drawing-args`.

- `Section("A", plane="x", at=80*mm, view="front")`: a section on a shop-frame axis plane at an offset, its cut line
  drawn on the parent `view`, the section view labelled `A–A` (spec §3).
- `Detail("B", around=(x, y), radius=8*mm, scale=5, view="top")`: a circle of the parent view (`around` in its 2D
  coordinates, model mm) drawn again at `scale` (ISO 5455's list), labelled `B (5:1)`.

Lengths may be numbers (mm) or `Quantity`s. `parse_section` and `parse_detail` read the command line's
`A:x=80[:front]` and `B:30,40:8:5[:top]` into the `drawing` action's objects, and `section_of` and `detail_of` turn
those into the declarations. Pure."""
from dataclasses import dataclass

from aicad.errors import AicadError

BAD_ARGS_CODE = "bad-drawing-args"
PLANES = ("x", "y", "z")


def mm(x) -> float:
    """A length as mm: a `Quantity`'s value or a plain number."""
    return float(getattr(x, "value", x))


def refused(message: str, path: str | None = None) -> AicadError:
    """A `bad-drawing-args` refusal."""
    return AicadError(message, path=path, code=BAD_ARGS_CODE)


@dataclass(frozen=True)
class Section:
    """A section `label` on the shop-frame plane `plane` (`x`, `y` or `z`) at `at` (mm from the shop origin), its cut
    line on the parent `view`; the side between the viewer and the plane is taken away (spec §3)."""

    label: str
    plane: str = "x"
    at: object = 0.0
    view: str = "front"


@dataclass(frozen=True)
class Detail:
    """A detail `label` of the parent `view` (a view name or a section's label): the circle about `around` (the
    view's 2D coordinates, mm) of `radius`, drawn at `scale` (5 for 5:1, 0.5 or `"1:2"`)."""

    label: str
    around: tuple = (0.0, 0.0)
    radius: object = 8.0
    scale: object = 5
    view: str = "top"


# --- the command line's and the action's forms ---------------------------------------------------------------------

SECTION_FORM = "LABEL:PLANE=AT[:VIEW], e.g. A:x=80 or A:y=40mm:top (VIEW default front)"
DETAIL_FORM = "LABEL:X,Y:RADIUS:SCALE[:VIEW], e.g. B:30,40:8:5 or B:30,40:8:5:front (VIEW default top)"


def _number(text: str) -> float | None:
    text = text.strip().removesuffix("mm").strip()
    try:
        return float(text)
    except ValueError:
        return None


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
        out["view"] = parts[2].strip()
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
        out["view"] = parts[4].strip()
    return out


def section_of(given) -> Section:
    """A `Section` from the action's object (`parse_section`'s form), refused (`bad-drawing-args`) when malformed."""
    if not isinstance(given, dict) or set(given) - {"label", "plane", "at", "view"} or \
            not isinstance(given.get("label"), str) or given.get("plane") not in PLANES or \
            isinstance(given.get("at"), bool) or not isinstance(given.get("at"), (int, float)) or \
            not isinstance(given.get("view", "front"), str):
        raise refused(f"a section is {{\"label\", \"plane\" (x, y or z), \"at\" (mm), \"view\"?}} ({SECTION_FORM}), "
                      f"got {given!r}")
    return Section(given["label"], given["plane"], float(given["at"]), given.get("view", "front"))


def detail_of(given) -> Detail:
    """A `Detail` from the action's object (`parse_detail`'s form), refused (`bad-drawing-args`) when malformed."""
    def num(v) -> bool:
        return isinstance(v, (int, float)) and not isinstance(v, bool)

    around = given.get("around") if isinstance(given, dict) else None
    if not isinstance(given, dict) or set(given) - {"label", "around", "radius", "scale", "view"} or \
            not isinstance(given.get("label"), str) or not isinstance(around, (list, tuple)) or len(around) != 2 or \
            not all(num(v) for v in around) or not num(given.get("radius")) or \
            not (num(given.get("scale")) or isinstance(given.get("scale"), str)) or \
            not isinstance(given.get("view", "top"), str):
        raise refused(f"a detail is {{\"label\", \"around\" [x, y], \"radius\", \"scale\", \"view\"?}} ({DETAIL_FORM}), "
                      f"got {given!r}")
    return Detail(given["label"], (float(around[0]), float(around[1])), float(given["radius"]), given["scale"],
                  given.get("view", "top"))
