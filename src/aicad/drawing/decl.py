"""The drawing declarations (M9 spec §3, §7): what a part's `drawing()` (M9b) or the command line asks a drawing to
add. Plain data; the kernel (`kernel.drawing`) checks them against the part and refuses with `bad-drawing-args`.

- `Section("A", plane="x", at=80*mm, view="front")`: a section on a shop-frame axis plane at an offset, its cut line
  drawn on the parent `view`, the section view labelled `A–A` (spec §3).
- `Detail("B", around=(x, y), radius=8*mm, scale=5, view="top")`: a circle of the parent view (`around` in its 2D
  coordinates, model mm) drawn again at `scale` (ISO 5455's list), labelled `B (5:1)`.

Lengths may be numbers (mm) or `Quantity`s. Pure."""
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
