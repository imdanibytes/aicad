"""Datums (spec §3.3): features with a frame and no geometry. Pure Python:
this records intent; `aicad.kernel.datums` computes the frames.

- `Datum.offset(plane, h)`: `plane`'s frame moved `h` along its n.
- `Datum.offsets(plane, [h0, h1, ...])`: one datum per height, a pattern
  (`levels[2]`, `levels[1:]`).
- `Datum.frame(ref=None, at=(u, v, n), normal="+z", turn=0*deg)`: a frame
  at `at` in `ref`'s frame (the owner's origin by default), n along
  `normal` in the part's axes, u and v by the face-frame rule, then turned.
- `Datum.axial(axis="+z", at=(x, y, z), turn=0*deg)`: the plane through
  an axis (M2c): v along `axis`, u radial, n = u x v, turned about v; a
  `Datum.frame` underneath.

`plane` and `ref` are frame references (`FrameRef`): a datum, a datum
pattern's instance, an origin, or one planar face (by its nominal frame).
Every part has its own origin, `part.origin` (an `Origin`): the identity
frame in the part's own coordinates, never in `part.features`."""
from dataclasses import dataclass

import math

from aicad.core.directions import DIRECTIONS, Vec, direction, direction_name
from aicad.core.features import refs_of_face
from aicad.core.graph import Feature, ModelError, Ref
from aicad.core.pattern import PatternMixin
from aicad.core.spine import square_to
from aicad.core.part import Assembly, Port, _recording
from aicad.core.part_class import _origin_port
from aicad.core.units import Quantity, deg, mm, require, to_mm, value_text
from aicad.errors import caller_source
from aicad.core.vec import cross as _cross

# `Datum.axial`'s radial direction u at turn 0, for each axis (v): n = u x v.
AXIAL_U = {"+x": "+y", "-x": "+y", "+y": "+x", "-y": "+x", "+z": "+x", "-z": "+x"}


def _cos_sin(degrees: float) -> tuple[float, float]:
    """cos and sin of an angle in degrees, exact at multiples of 90deg."""
    quarter = degrees / 90
    if quarter == int(quarter):
        return ((1.0, 0.0), (0.0, 1.0), (-1.0, 0.0), (0.0, -1.0))[int(quarter) % 4]
    a = math.radians(degrees)
    return math.cos(a), math.sin(a)


def _axial_normal(u: Vec, v: Vec, turn: float) -> Vec:
    """The normal of `Datum.axial`: u turned `turn` degrees about v (u' = cos t u + sin t (v x u)), n = u' x v."""
    c, s = _cos_sin(turn)
    u1 = tuple(c * a + s * b for a, b in zip(u, _cross(v, u)))
    return tuple(0.0 if abs(x) < 1e-15 else x + 0.0 for x in _cross(u1, v))


@dataclass(frozen=True)
class DatumRef:
    """One frame of a datum: `index` is None for a single datum, else the
    instance of a datum pattern (`levels[2]`). `node` is the datum, so the
    timeline and encapsulation checks treat it as they treat a face ref."""

    datum: "Datum"
    index: int | None = None

    @property
    def node(self) -> "Datum":
        return self.datum

    def __str__(self) -> str:
        return self.datum.path if self.index is None else f"{self.datum.path}[{self.index}]"


def _part_of(feature: Feature | None):
    """The part `feature` belongs to, or is being recorded into (it is
    not assigned yet while its constructor runs)."""
    if feature is not None and feature._owner is not None:
        return feature._owner
    return _recording.get()


# What a datum or placement may be built from (an assembly's datum also takes a `Port`).
FrameRef = Ref | Feature | DatumRef


def _shown(value: object) -> str:
    """A value as a message shows it: a node (a feature, a part) by its
    type, never its repr (an object address); anything else by repr."""
    from aicad.core.graph import Node

    return f"a {type(value).__name__}" if isinstance(value, Node) else value_text(value)


def frame_refs(value: object, what: str, owner_feature: Feature | None) -> list[Ref | DatumRef]:
    """`value` as frame references: a face ref as itself, a datum as its one
    frame, a datum pattern as each of its instances, and a list (a slice,
    `levels[1:]`) as each of its items. Anything else is
    `bad-feature-args`; a port says to use its face (`port.ref`), and a
    child's port is `encapsulation` (as for any feature)."""
    source = owner_feature._source if owner_feature is not None else None
    part = _part_of(owner_feature)
    if isinstance(value, (Origin, DatumRef)) and isinstance(part, Assembly):
        # a direct child's origin, as the port that child declared on it (spec §3.2)
        datum = value.datum if isinstance(value, DatumRef) else value
        child = datum._owner
        if isinstance(datum, Origin) and child is not None and child._owner is part:
            port = _origin_port(child)
            if port is not None:
                return [port]
    if isinstance(value, DatumRef):
        return [value]
    if isinstance(value, DatumPattern):
        return [DatumRef(value, i) for i in value.indices()]
    if isinstance(value, Datum):
        return [DatumRef(value, None)]
    if isinstance(value, Ref):
        return [value]
    if isinstance(value, list):
        return [r for item in value for r in frame_refs(item, what, owner_feature)]
    if isinstance(value, Port) and isinstance(part, Assembly):
        return [value]  # an assembly's datum on a port (spec §3.1); `Part._check_local` checks whose
    if isinstance(value, Port) and owner_feature is not None:
        refs_of_face(owner_feature, value)  # raises: use port.ref, or encapsulation
    raise ModelError(
        f"{what} must be a datum, an origin or a face reference like self.base.top, got {_shown(value)}",
        path=owner_feature.path if owner_feature is not None else None, code="bad-feature-args", source=source,
    )


class Datum(Feature):
    """A frame and no geometry: timeline-ordered, frozen once its part is
    recorded, named by attribute like any feature. It has no face roles, is
    never empty and never consumed. Make one with `Datum.offset`,
    `Datum.offsets` or `Datum.frame`."""

    ROLES = ()
    _makes_body = False

    def __init__(self, *, _kind: str | None = None):
        super().__init__()
        if _kind is None:
            raise ModelError(
                "make a datum with Datum.offset(plane, h), Datum.offsets(plane, [h0, h1, ...]) or "
                "Datum.frame(ref=None, at=(u, v, n), normal=\"+z\", turn=0*deg)",
                code="bad-feature-args", source=self._source,
            )
        self.kind = _kind

    # --- constructors ---------------------------------------------------------------------------

    @classmethod
    def offset(cls, plane: FrameRef, h: Quantity) -> "Datum":
        """`plane`'s frame (a datum, an origin, or one planar face's nominal
        frame) moved `h` along its n; u and v as `plane`'s. `h` may be zero
        or negative."""
        datum = Datum(_kind="offset")
        datum.plane = datum._one_frame(plane, "plane")
        datum.h = to_mm(h, "Datum.offset h", datum._source)
        return datum

    @classmethod
    def offsets(cls, plane: FrameRef, hs: list) -> "DatumPattern":
        """One datum per height in `hs`, each `plane`'s frame moved along its
        n: a pattern indexed in list order (`levels[2]`)."""
        datum = DatumPattern(_kind="offsets")
        datum.plane = datum._one_frame(plane, "plane")
        if not isinstance(hs, (list, tuple)) or not hs:
            raise ModelError(
                f"Datum.offsets needs a non-empty list of heights, like [10*mm, 20*mm], got {value_text(hs)}",
                code="bad-feature-args", source=datum._source,
            )
        datum.hs = tuple(to_mm(h, f"Datum.offsets height {i}", datum._source) for i, h in enumerate(hs))
        return datum

    @classmethod
    def frame(
        cls, ref: FrameRef | None = None, at: tuple = (0 * mm, 0 * mm, 0 * mm), normal: object = "+z",
        turn: Quantity = 0 * deg, *, up: object = None,
    ) -> "Datum":
        """A frame whose origin is `at` = (u, v, n) in `ref`'s frame (the
        owner's origin by default), whose n is `normal` in the part's axes
        (`"+x"` ... `"-z"`, or a non-zero (x, y, z)), with u and v by the
        face-frame rule in the part's axes, then turned by `turn`
        about n (counterclockwise seen from the n side). The rule: v is `up` (a direction, as `normal`) made square to
        n, and u = v x n. With no `up`, v runs toward +z, or toward **+y where n is within 26deg of the z axis**
        (|n_z| > 0.9): a computed normal that crosses that line turns the sketch on it round, by 180deg for one
        tilted about x, so give `up` for a pitched blade or any normal a param tilts."""
        datum = Datum(_kind="frame")
        source = datum._source
        datum.ref = None if ref is None else datum._one_frame(ref, "ref")
        if not isinstance(at, (tuple, list)) or len(at) != 3:
            raise ModelError(
                f"Datum.frame at must be (u, v, n), three lengths like (0*mm, 10*mm, 0*mm), got {value_text(at)}",
                code="bad-feature-args", source=source,
            )
        datum.at = tuple(to_mm(c, f"Datum.frame at {axis}", source) for c, axis in zip(at, "uvn"))
        datum.normal = direction(normal, "normal", source)
        datum.up = None if up is None else direction(up, "up", source)
        if up is not None and square_to(datum.up, datum.normal) is None:
            raise ModelError(f"Datum.frame up= {direction_name(datum.up)} runs along the normal: give a direction "
                             f"across it, which v then points toward", code="bad-feature-args", source=source)
        datum.turn = require(turn, "angle", "Datum.frame turn", source).value
        return datum

    @classmethod
    def axial(cls, axis: str = "+z", *, at: tuple = (0 * mm, 0 * mm, 0 * mm), turn: Quantity = 0 * deg) -> "Datum":
        """The plane through an axis, the plane a revolve's half-section is
        drawn on (M2c): its origin `at` = (x, y, z) in the owner's origin
        frame, v along `axis` (one of `"+x"` ... `"-z"`), u radial and
        n = u x v; `turn` turns the plane about the axis, right-handed about
        v. With `turn=0`, u is +x for an axis along y or z and +y for one
        along x (`AXIAL_U`), so `Datum.axial("+z")` is
        `Datum.frame(normal="-y")`. It is a `Datum.frame` of that `normal`
        with `up=axis`."""
        source = caller_source()
        if not isinstance(axis, str) or axis not in AXIAL_U:
            raise ModelError(
                f"Datum.axial axis must be one of {', '.join(AXIAL_U)} (the axis the plane contains), got "
                f"{value_text(axis)}", code="bad-feature-args", source=source,
            )
        if not isinstance(at, (tuple, list)) or len(at) != 3:
            raise ModelError(
                f"Datum.axial at must be (x, y, z), three lengths like (0*mm, 0*mm, 10*mm), got {value_text(at)}",
                code="bad-feature-args", source=source,
            )
        at_mm = tuple(to_mm(c, f"Datum.axial at {name}", source) for c, name in zip(at, "xyz"))
        t = require(turn, "angle", "Datum.axial turn", source).value
        normal = _axial_normal(DIRECTIONS[AXIAL_U[axis]], DIRECTIONS[axis], t)
        return cls.frame(at=tuple(c * mm for c in at_mm), normal=normal, up=axis)

    # --- helpers --------------------------------------------------------------------------------

    def _one_frame(self, value: object, what: str) -> Ref | DatumRef:
        refs = frame_refs(value, what, self)
        if len(refs) != 1:
            # this datum has no path yet (it is named on assignment): the pattern given, else the
            # part being recorded
            recording = _recording.get()
            path = recording.path if recording is not None else None
            if isinstance(value, DatumPattern):
                name = value.name or "the pattern"
                hint = f"{value.path} is a pattern of {value.count} datums: use {name}[i]"
                path = value.path
            else:
                hint = f"got {len(refs)} frames: use one of them"
            raise ModelError(f"{what} must be one frame; {hint}", path=path, code="bad-feature-args",
                             source=self._source)
        return refs[0]

    def _bases(self) -> list:
        """The frame references this datum is built from, as given."""
        if self.kind in ("offset", "offsets"):
            return [self.plane]
        if self.kind == "frame" and self.ref is not None:
            return [self.ref]
        return []

    def inputs(self) -> list:
        """The face refs (with their sources) and datum frames this datum
        uses: the timeline and encapsulation checks apply to them."""
        out = []
        for base in self._bases():
            for ref in frame_refs(base, "plane", self):
                out.extend(refs_of_face(self, ref) if isinstance(ref, Ref) else [ref])
        return out


class DatumPattern(Datum, PatternMixin):
    """`Datum.offsets(plane, hs)`: one frame per height, 0-based in list
    order. `levels[i]` is a `DatumRef`, `levels[1:]` a list of them."""

    _NOUN = "datums"

    @property
    def pattern_count(self) -> int:
        return len(self.hs)

    def _instance(self, i: int) -> DatumRef:
        return DatumRef(self, i)


class Origin(Datum):
    """A node's own origin: the identity frame (u +x, v +y, n +z) in its own
    coordinates. Made once per part, lazily, by `Part.origin`; its path is
    `<part>.origin` and it is never in `part.features`."""

    @classmethod
    def of(cls, part) -> "Origin":
        origin = cls(_kind="origin")
        object.__setattr__(origin, "_name", "origin")
        object.__setattr__(origin, "_owner", part)
        object.__setattr__(origin, "_frozen", True)
        return origin
