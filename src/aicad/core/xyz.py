"""Part-frame points (L1 spec §3): `xyz(x=, y=, z=)` is a point in the part's own coordinates, given wherever a
face offset (u, v) is taken (`.on(face, offset=xyz(...))`, `Holes(at=[xyz(...)])`). It is projected onto the face
along the face's normal when the part is evaluated (`aicad.kernel.points.uv_of`): a coordinate may be left out only
when it lies along the face's normal; a point more than 0.01mm off the face's plane is refused (`bad-point`).

Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass, field

from aicad.core.units import number_text, to_mm
from aicad.errors import AicadError, caller_source
from aicad.help_pages import ADDRESSING  # pure, imports nothing at load


class PointError(AicadError):
    """An `xyz` that cannot be placed on its face (`bad-point`): an in-plane coordinate left out, a point off the
    plane, or a pattern of faces (each has its own (u, v))."""

    code = "bad-point"


@dataclass(frozen=True)
class PartPoint:
    """A point in the part's own axes, in mm; None for a coordinate left out (along the face's normal)."""

    x: float | None
    y: float | None
    z: float | None
    source: str | None = field(default=None, compare=False)

    @property
    def coords(self) -> tuple[float | None, float | None, float | None]:
        return (self.x, self.y, self.z)

    def __str__(self) -> str:
        given = ", ".join(f"{a}={number_text(v)}mm" for a, v in zip("xyz", self.coords) if v is not None)
        return f"xyz({given})"


def xyz(x=None, y=None, z=None) -> PartPoint:
    """A point in the part's own coordinates (lengths; leave out the one along the face's normal)."""
    source = caller_source()
    if x is None and y is None and z is None:
        raise PointError("xyz() needs at least one coordinate, as xyz(x=6.2*mm, y=-11.55*mm)", source=source)
    return PartPoint(*(None if v is None else to_mm(v, f"xyz {a}", source) for v, a in zip((x, y, z), "xyz")),
                     source=source)


PATTERN = ("{point} on {ref}: each face of a pattern has its own (u, v), so a point in the part's axes fits "
           "one of them only; give (u, v) offsets, or place on one face" + ADDRESSING)
