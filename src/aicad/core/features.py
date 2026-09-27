"""The v1 feature set. Constructors only record intent and validate units;
geometry happens in `aicad.kernel.evaluate`."""
from aicad.core.graph import EncapsulationError, Feature, ModelError, Ref
from aicad.core.part import Port, _recording
from aicad.core.units import Quantity, mm, positive, to_mm

Offset = tuple[Quantity, Quantity]


def _face_refs(feature: Feature, value: object) -> list[Ref]:
    """`value.refs()` for a face reference; a clear ModelError for anything
    else, above all a Port. A port of the part being recorded has its face
    at `port.ref`; a child's port cannot be used by a feature at all (its
    `.ref` is internal to the child), so the advice there is `mate()`."""
    if isinstance(value, Ref):
        return value.refs()
    if isinstance(value, Port):
        part = feature._owner if feature._owner is not None else _recording.get()
        if part is None or value.owner is part:
            raise ModelError(
                f"{value} is a port; use {value}.ref for its face", path=feature.path, code="bad-feature-args",
                source=feature._source,
            )
        raise EncapsulationError(
            f"{value} is a port of the child part {value.owner.path}; a feature can only use {part.path}'s own "
            f"faces: place {value.owner.path} with mate() instead",
            path=feature.path, source=feature._source,
        )
    raise ModelError(
        f"expected a face reference like self.base.top, got {value!r}", path=feature.path, code="bad-feature-args",
        source=feature._source,
    )


class Placed(Feature):
    """A primitive that is added to the part's body. Without `.on()` it sits
    on the world XY plane, centred on the origin; `.on(face, offset=(u, v))`
    stands it on a planar face, centred at the face centre plus `offset` along
    the face frame (see `kernel.frames.face_frame`)."""

    def __init__(self):
        super().__init__()
        self.on_ref: Ref | None = None
        self.offset: tuple[float, float] = (0.0, 0.0)

    def on(self, face: Ref, offset: Offset = (0 * mm, 0 * mm)) -> "Placed":
        self._check_mutable()
        self.on_ref = face
        self.offset = (to_mm(offset[0], "offset u", self._source), to_mm(offset[1], "offset v", self._source))
        return self

    def inputs(self) -> list[Ref]:
        return _face_refs(self, self.on_ref) if self.on_ref is not None else []


class Box(Placed):
    ROLES = ("top", "bottom", "front", "back", "left", "right")

    def __init__(self, dx: Quantity, dy: Quantity, dz: Quantity):
        super().__init__()
        src = self._source
        self.size = (positive(dx, "Box dx", src), positive(dy, "Box dy", src), positive(dz, "Box dz", src))


class Cylinder(Placed):
    ROLES = ("side", "top", "bottom")

    def __init__(self, r: Quantity, h: Quantity):
        super().__init__()
        self.r, self.h = positive(r, "Cylinder r", self._source), positive(h, "Cylinder h", self._source)


class Holes(Feature):
    """Holes drilled into a planar face, at `at` offsets (u, v) from the face
    centre in the face frame, along the face's inward normal.

    With `depth=None` they go through the body. With a `depth` they are
    blind: each ends `depth` below the face in a flat `bottom`. A depth that
    reaches the far side of the body (or beyond) drills through there, and
    that hole has no bottom face. `depth` comes second so that
    `Holes(*insert_hole(M3_HEATSET))` is a blind hole for the insert.

    Faces: `wall` (all hole walls) and, for blind holes, `bottom` (all hole
    bottoms). Both are derived faces (`ops.DERIVED_ROLES`): no nominal frame."""

    ROLES = ("wall", "bottom")

    def __init__(self, diameter: Quantity, depth: Quantity | None = None, at: list[Offset] | None = None):
        super().__init__()
        src = self._source
        self.r = positive(diameter, "Holes diameter", src) / 2
        self.depth = None if depth is None else positive(depth, "Holes depth", src)
        self.at = [(to_mm(u, "hole u", src), to_mm(v, "hole v", src)) for u, v in (at or [(0 * mm, 0 * mm)])]
        self.face: Ref | None = None

    def through(self, face: Ref) -> "Holes":
        self._check_mutable()
        self.face = face
        return self

    def inputs(self) -> list[Ref]:
        # `.through()` may come later in build(); check_complete() insists on it.
        return _face_refs(self, self.face) if self.face is not None else []

    def check_complete(self) -> None:
        if self.face is None:
            raise ModelError(
                "Holes needs .through(face)", path=self.path, code="bad-feature-args", source=self._source
            )


class _EdgeFeature(Feature):
    """A feature on edges picked by faces: every edge of `edges_of`, or the
    edges shared by the two face refs in `edges_between`. Faces: `faces` (all
    new faces); `between(a, b)` is the new face that replaced the a|b edge."""

    ROLES = ("faces",)

    def __init__(self, edges_of: Ref | None, edges_between: tuple[Ref, Ref] | None):
        super().__init__()
        if type(self) is _EdgeFeature:
            raise ModelError("_EdgeFeature is a base class; use Fillet or Chamfer", code="bad-feature-args",
                             source=self._source)
        if (edges_of is None) == (edges_between is None):
            raise ModelError(
                f"{type(self).__name__} needs exactly one of edges_of= or edges_between=", code="bad-feature-args",
                source=self._source,
            )
        self.edges_of, self.edges_between = edges_of, edges_between

    def between(self, a: Ref, b: Ref) -> Ref:
        return Ref(self, "face", (a, b))

    def inputs(self) -> list[Ref]:
        refs = [self.edges_of] if self.edges_of is not None else list(self.edges_between)
        return [r for ref in refs for r in _face_refs(self, ref)]


class Fillet(_EdgeFeature):
    """Round edges: every edge of `edges_of`, or the edges shared by the two
    face refs in `edges_between`. Faces: `faces` (all new faces);
    `between(a, b)` is the rounded face that replaced the a|b edge."""

    def __init__(self, r: Quantity, edges_of: Ref | None = None, edges_between: tuple[Ref, Ref] | None = None):
        super().__init__(edges_of, edges_between)
        self.r = positive(r, "Fillet r", self._source)


class Chamfer(_EdgeFeature):
    """Bevel edges by `d` on both sides (an equal-distance chamfer): every
    edge of `edges_of`, or the edges shared by the two face refs in
    `edges_between`. Faces: `faces` (all new faces); `between(a, b)` is the
    bevel that replaced the a|b edge. A countersink is a chamfer between a
    plate's face and a hole's wall: `Chamfer(d, edges_between=(plate.top,
    holes.wall))`. `wall` is every hole of that `Holes` feature, so this
    countersinks all of them: use one `Holes` per group of holes that should
    be treated alike."""

    def __init__(self, d: Quantity, edges_of: Ref | None = None, edges_between: tuple[Ref, Ref] | None = None):
        super().__init__(edges_of, edges_between)
        self.d = positive(d, "Chamfer d", self._source)


class Shell(Feature):
    """Hollow the body inward by `thickness`, open at `openings`.
    Faces: `rim`; `inner(ref)` is the inner wall offset from `ref`."""

    ROLES = ("rim",)

    def __init__(self, openings: Ref, thickness: Quantity):
        super().__init__()
        self.openings = openings
        self.thickness = positive(thickness, "Shell thickness", self._source)

    def inner(self, ref: Ref) -> Ref:
        return Ref(self, "inner", ref)

    def inputs(self) -> list[Ref]:
        return _face_refs(self, self.openings)
