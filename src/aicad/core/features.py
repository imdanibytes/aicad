"""The v1 feature set. Constructors only record intent and validate units;
geometry happens in `aicad.kernel.evaluate`."""
from aicad.core.graph import EncapsulationError, Feature, ModelError, Ref, SideRef
from aicad.core.part import Port, _recording
from aicad.core.placement import Placeable, Placement
from aicad.core.sketch import Sketch
from aicad.core.units import Quantity, deg, mm, positive, require, to_mm
from aicad.errors import UnknownRoleError, caller_source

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


def _placement_refs(feature: Feature, placement: Placement | None) -> list:
    """The inputs of a placement: the face ref it is on (with the refs it
    is derived from) or the datum frame (`DatumRef`) it is on; none for
    the owner's origin by default (`.at()`, or no placement). A pattern
    or a list, where one frame is needed, is `bad-feature-args`."""
    if placement is None or placement.ref is None:
        return []
    from aicad.core.datums import DatumPattern, frame_refs  # datums imports this module

    refs = frame_refs(placement.ref, "on", feature)
    if len(refs) != 1:
        if isinstance(placement.ref, DatumPattern):
            name = placement.ref.name or "the pattern"
            hint = f"{placement.ref.path} is a pattern of {placement.ref.count} datums: use {name}[i]"
        else:
            hint = f"got {len(refs)} frames: use one of them"
        raise ModelError(f"on() needs one frame; {hint}", path=feature.path, code="bad-feature-args",
                         source=feature._source)
    ref = refs[0]
    return _face_refs(feature, ref) if isinstance(ref, Ref) else [ref]


def _face_on(placement: Placement | None) -> Ref | None:
    """The face ref a placement is on, if it is on a face."""
    return placement.ref if placement is not None and isinstance(placement.ref, Ref) else None


class Holes(Feature):
    """Holes drilled into a planar face, at `at` offsets (u, v) from the face
    centre in the face frame, along the face's inward normal.

    With `depth=None` they go through the body. With a `depth` they are
    blind: each ends `depth` below the face in a flat `bottom`. A depth that
    reaches the far side of the body (or beyond) drills through there, and
    that hole has no bottom face. `depth` comes second so that
    `Holes(*insert_hole(M3_HEATSET))` is a blind hole for the insert.

    Faces: `wall` (all hole walls) and, for blind holes, `bottom` (all hole
    bottoms). Both are derived faces (`ops.DERIVED_ROLES`): no nominal frame.
    `start` is a hole's ceiling under an overhang (material standing over its
    opening, on the drilled plane, facing -n); elsewhere it is never produced."""

    ROLES = ("wall", "bottom", "start")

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


class Extrude(Feature):
    """Sweep a `Sketch` along its placement frame's n (spec §3.4).

    An add (`cut=False`, the default) is a prism `depth` along +n, fused
    to the body. A cut (`cut=True`) pockets the sketch into the body along
    -n, `depth` deep, or through everything with `depth=None`. `taper=`
    arrives in M2b. The sketch's placement is the extrude's.

    Faces: `start` (the sketch's face; a cut's has a face only as the
    ceiling under an overhang), `end` (the far face; a cut's floor, blind
    only), and `side` (every side face), `side[key]` the one swept by the
    sketch edge `key` (`pocket.side["+u"]`; a circle has only `side`)."""

    ROLES = ("start", "end", "side")

    def __init__(self, sketch: Sketch, depth: Quantity | None = None, taper: Quantity = 0 * deg, cut: bool = False):
        super().__init__()
        src = self._source
        if not isinstance(sketch, Sketch):
            raise ModelError(
                f"Extrude needs a Sketch, like Sketch.rect(10*mm, 5*mm), got a {type(sketch).__name__}",
                code="bad-feature-args", source=src,
            )
        if require(taper, "angle", "Extrude taper", src).value != 0:
            raise ModelError("Extrude taper= arrives in M2b; leave it at 0*deg", code="bad-feature-args", source=src)
        if not isinstance(cut, bool):
            raise ModelError(f"Extrude cut= must be True or False, got {cut!r}", code="bad-feature-args", source=src)
        if depth is None and not cut:
            raise ModelError(
                "an add Extrude needs a depth (only a cut, cut=True, goes through with depth=None)",
                code="bad-feature-args", source=src,
            )
        self.sketch = sketch
        self.depth = None if depth is None else positive(depth, "Extrude depth", src)
        self.cut = cut

    @property
    def placement(self) -> Placement | None:
        """The sketch's placement (None: the owner's origin)."""
        return self.sketch.placement

    @property
    def on_ref(self) -> Ref | None:
        """The face the sketch is placed on, if it is placed on a face."""
        return _face_on(self.sketch.placement)

    def __getattr__(self, name: str):
        if name == "side":
            return SideRef(self, "side")
        return super().__getattr__(name)

    def _misplaced(self, method: str):
        raise ModelError(
            f"an Extrude has no .{method}(): place its sketch instead, as in "
            "Extrude(Sketch.rect(...).at(x, y), depth) or Extrude(Sketch.rect(...).on(face), depth)",
            path=self.path, code="bad-feature-args", source=caller_source(),
        )

    def on(self, *args, **kwargs):
        """Not for an Extrude: place its sketch (`Sketch.rect(...).on(face)`)."""
        self._misplaced("on")

    def at(self, *args, **kwargs):
        """Not for an Extrude: place its sketch (`Sketch.rect(...).at(x, y)`)."""
        self._misplaced("at")

    def _side(self, key, index: int | None) -> Ref:
        """`side[key]`: the side swept by the sketch edge `key`, or
        `unknown-role` for a key the sketch does not have."""
        keys = self.sketch.keys
        if not keys:
            raise UnknownRoleError(
                f"{self.path}.side has no key {key!r}: a circle has one side: use side", source=caller_source()
            )
        if not any(type(k) is type(key) and k == key for k in keys):
            raise UnknownRoleError(
                f"{self.path}.side has no key {key!r} (keys: {', '.join(map(str, keys))})", source=caller_source()
            )
        return Ref(self, "side", key=key, index=index)

    def role_names(self) -> list[str]:
        sides = [f"side[{k}]" for k in self.sketch.keys] or ["side"]
        return ["start", "end", *sides]

    def inputs(self) -> list[Ref]:
        return _placement_refs(self, self.sketch.placement)


class Placed(Extrude, Placeable):
    """The shared base of `Box` and `Cylinder`: an `Extrude` of a fixed sketch, placed like a feature (spec §3.3,
    §3.4): without a placement it sits on the owner's origin, centred;
    `.on(ref, offset=(u, v), lift=h, turn=a)` builds it in `ref`'s frame
    and `.at(x, y, z, turn)` on the owner's origin, as its sketch would be.
    Its own (+x, +y, +z) land on (u, v, n).

    Its old role names are permanent aliases (`ALIASES`: alias -> (role,
    key)): one tag, two names. `Tag` normalises an alias to the canonical
    role and shows the alias (display follows the feature class), and
    fingerprints use the canonical name."""

    ALIASES: dict[str, tuple[str, str | None]] = {}
    CANONICAL_ROLES = ("start", "end", "side")

    on = Placeable.on
    at = Placeable.at

    def __init__(self, sketch: Sketch | None = None, depth: float | None = None):
        super(Extrude, self).__init__()
        self.sketch, self.depth, self.cut = sketch, depth, False

    @property
    def placement(self) -> Placement | None:
        return self.sketch.placement if self.sketch is not None else None

    @property
    def on_ref(self) -> Ref | None:
        return _face_on(self.placement)

    def inputs(self) -> list[Ref]:
        return _placement_refs(self, self.placement)

    def _set_placement(self, p: Placement) -> "Placed":
        self._check_mutable()
        # a feature is placed once in build(); outside one (a feature its part forgot, `Part._reset`) it may be again
        if self.placement is not None and _recording.get() is not None:
            raise ModelError(
                f"{type(self).__name__} is already placed (at {self.placement.source}); place it once, with one "
                ".on() or .at()",
                path=self.path, code="bad-feature-args", source=p.source,
            )
        self.sketch = self.sketch._set_placement(p)
        return self

    def __getattr__(self, name: str):
        if name in ("start", "end"):
            return Ref(self, name)
        return super().__getattr__(name)

    def aliases(self) -> dict[str, str]:
        return {alias: role if key is None else f"{role}[{key}]" for alias, (role, key) in type(self).ALIASES.items()}


class Box(Placed):
    """`Box(dx, dy, dz)` is `Extrude(Sketch.rect(dx, dy), dz)` (spec §3.4).
    Faces: `top`/`bottom` (`end`/`start`) and `right`, `left`, `back`,
    `front` (`side[+u]`, `side[-u]`, `side[+v]`, `side[-v]`)."""

    ROLES = ("top", "bottom", "front", "back", "left", "right")
    ALIASES = {
        "top": ("end", None), "bottom": ("start", None), "right": ("side", "+u"), "left": ("side", "-u"),
        "back": ("side", "+v"), "front": ("side", "-v"),
    }

    def __init__(self, dx: Quantity, dy: Quantity, dz: Quantity):
        super().__init__()
        src = self._source
        self.size = (positive(dx, "Box dx", src), positive(dy, "Box dy", src), positive(dz, "Box dz", src))
        self.sketch, self.depth = Sketch.rect(self.size[0] * mm, self.size[1] * mm), self.size[2]


class Cylinder(Placed):
    """`Cylinder(r, h)` is `Extrude(Sketch.circle(r), h)` (spec §3.4).
    Faces: `side`, `top`/`bottom` (`end`/`start`)."""

    ROLES = ("side", "top", "bottom")
    ALIASES = {"top": ("end", None), "bottom": ("start", None)}

    def __init__(self, r: Quantity, h: Quantity):
        super().__init__()
        self.r, self.h = positive(r, "Cylinder r", self._source), positive(h, "Cylinder h", self._source)
        self.sketch, self.depth = Sketch.circle(self.r * mm), self.h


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
