"""The v1 feature set. Constructors only record intent and validate units;
geometry happens in `aicad.kernel.evaluate`."""
from aicad.core.graph import Feature, Ref
from aicad.core.units import Quantity, mm, positive, require, to_mm

Offset = tuple[Quantity, Quantity]


class Placed(Feature):
    """A primitive that is added to the part's body. Without `.on()` it sits
    on the world XY plane, centred on the origin; `.on(face, offset=(u, v))`
    stands it on a planar face, centred at the face centre plus `offset` along
    the face frame (see `kernel.frames.face_frame`)."""

    def __init__(self):
        self.on_ref: Ref | None = None
        self.offset: tuple[float, float] = (0.0, 0.0)

    def on(self, face: Ref, offset: Offset = (0 * mm, 0 * mm)) -> "Placed":
        self.on_ref = face
        self.offset = (to_mm(offset[0], "offset u"), to_mm(offset[1], "offset v"))
        return self

    def inputs(self) -> list[Ref]:
        return self.on_ref.refs() if self.on_ref else []


class Box(Placed):
    ROLES = ("top", "bottom", "front", "back", "left", "right")

    def __init__(self, dx: Quantity, dy: Quantity, dz: Quantity):
        super().__init__()
        self.size = (positive(dx, "Box dx"), positive(dy, "Box dy"), positive(dz, "Box dz"))


class Cylinder(Placed):
    ROLES = ("side", "top", "bottom")

    def __init__(self, r: Quantity, h: Quantity):
        super().__init__()
        self.r, self.h = positive(r, "Cylinder r"), positive(h, "Cylinder h")


class Holes(Feature):
    """Through-holes drilled into a planar face, at `at` offsets (u, v) from
    the face centre in the face frame. Faces: `wall` (all hole walls)."""

    ROLES = ("wall",)

    def __init__(self, diameter: Quantity, at: list[Offset] | None = None):
        self.r = positive(diameter, "Holes diameter") / 2
        self.at = [(to_mm(u, "hole u"), to_mm(v, "hole v")) for u, v in (at or [(0 * mm, 0 * mm)])]
        self.face: Ref | None = None

    def through(self, face: Ref) -> "Holes":
        self.face = face
        return self

    def inputs(self) -> list[Ref]:
        if self.face is None:
            raise ValueError(f"Holes '{self}' needs .through(face)")
        return self.face.refs()


class Fillet(Feature):
    """Round edges: every edge of `edges_of`, or the edges shared by the two
    face refs in `edges_between`. Faces: `faces` (all new faces);
    `between(a, b)` is the rounded face that replaced the a|b edge."""

    ROLES = ("faces",)

    def __init__(self, r: Quantity, edges_of: Ref | None = None, edges_between: tuple[Ref, Ref] | None = None):
        if (edges_of is None) == (edges_between is None):
            raise ValueError("Fillet needs exactly one of edges_of= or edges_between=")
        self.r = positive(r, "Fillet r")
        self.edges_of, self.edges_between = edges_of, edges_between

    def between(self, a: Ref, b: Ref) -> Ref:
        return Ref(self, "face", (a, b))

    def inputs(self) -> list[Ref]:
        refs = [self.edges_of] if self.edges_of else list(self.edges_between)
        return [r for ref in refs for r in ref.refs()]


class Shell(Feature):
    """Hollow the body inward by `thickness`, open at `openings`.
    Faces: `rim`; `inner(ref)` is the inner wall offset from `ref`."""

    ROLES = ("rim",)

    def __init__(self, openings: Ref, thickness: Quantity):
        self.openings = openings
        self.thickness = positive(thickness, "Shell thickness")

    def inner(self, ref: Ref) -> Ref:
        return Ref(self, "inner", ref)

    def inputs(self) -> list[Ref]:
        return self.openings.refs()
