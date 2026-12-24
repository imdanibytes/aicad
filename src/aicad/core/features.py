"""The v1 feature set. Constructors only record intent and validate units;
geometry happens in `aicad.kernel.evaluate`."""
import dataclasses
from typing import TYPE_CHECKING

from aicad.core.graph import EncapsulationError, Feature, ModelError, PieceRef, Ref, SideRef, WholeRef, _paired
from aicad.core.part import Port, _recording
from aicad.core.placement import Placeable, Placement, SelfPlaced, pattern_targets
from aicad.core.sketch import InvalidSketchError, Sketch
from aicad.core.sketch_path import SketchPath
from aicad.core.spine import Spine, _direction
from aicad.core.units import Bound, Quantity, UnitError, deg, mm, positive, require, to_mm, value_text
from aicad.core.xyz import PATTERN, PartPoint, PointError

if TYPE_CHECKING:
    from aicad.core.hole_base import HoleSpecBase
from aicad.errors import ADDRESSING, UnknownRoleError, caller_source

Offset = tuple[Quantity, Quantity] | PartPoint


def refs_of_face(feature: Feature, value: object) -> list[Ref]:
    """`value.refs()` for a face reference; a clear ModelError for anything
    else, above all a Port. A port of the part being recorded has its face
    at `port.ref`; a child's port cannot be used by a feature at all (its
    `.ref` is internal to the child), so the advice there is `joint()`."""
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
            f"faces: place {value.owner.path} with joint() instead" + ADDRESSING,
            path=feature.path, source=feature._source,
        )
    raise ModelError(
        f"expected a face reference like self.base.top, got {value_text(value)}", path=feature.path, code="bad-feature-args",
        source=feature._source,
    )


def _face_ref(feature: Feature, value: object) -> Ref:
    """`value`, the face a ref derived from `feature` names (`round.between(a, b)`), or `refs_of_face`' refusal at the
    line that asks."""
    try:
        refs_of_face(feature, value)
    except ModelError as err:
        raise type(err)(err.message, path=err.path, code=err.code, source=caller_source()) from None
    return value


def _targets(feature: Feature, placement: Placement | None) -> list:
    """The inputs of a placement: the face ref it is on (with the refs it
    is derived from) or the datum frame (`DatumRef`) it is on, for each
    target of a pattern placement (`.on(pattern)`); none for the owner's
    origin by default (`.at()`, or no placement)."""
    if placement is None:
        return []
    if placement.targets is not None:
        return [r for target in placement.targets for r in _target_refs(feature, target)]
    if placement.ref is None:
        return []
    return _target_refs(feature, placement.ref)


def _target_refs(feature: Feature, target: object) -> list:
    """The inputs of one frame a placement is on. Several frames where one
    is needed is `bad-feature-args`."""
    from aicad.core.datums import frame_refs  # datums imports this module

    # a pattern or a list is expanded into `targets` when recorded, so one target is one frame
    refs = frame_refs(target, "on", feature)
    if len(refs) != 1:
        raise ModelError(f"on() needs one frame; got {len(refs)} frames: use one of them", path=feature.path,
                         code="bad-feature-args", source=feature._source)
    ref = refs[0]
    return refs_of_face(feature, ref) if isinstance(ref, Ref) else [ref]


def _face_on(placement: Placement | None) -> Ref | None:
    """The face ref a placement is on, if it is on a face; for a pattern
    placed on faces of one feature (`.on(standoffs.top)`), its first."""
    if placement is None:
        return None
    if placement.targets is not None:
        faces = [t for t in placement.targets if isinstance(t, Ref)]
        same = faces and len(faces) == len(placement.targets) and all(f.node is faces[0].node for f in faces)
        return faces[0] if same else None
    return placement.ref if isinstance(placement.ref, Ref) else None


def _through_mode(what: str, until, depth, src, deep_all: bool = False) -> str:
    """A through cut's `until=` (2026-10-27): "next" (the default: through the material it starts in, stopping
    where it first comes out) or "all" (through everything on its axis). With `deep_all` (a `Holes`), "all" takes a
    depth too: to that depth, through every wall on the way."""
    if until is None:
        return "next"
    if until not in ("next", "all"):
        raise ModelError(f'{what} until= takes "next" (through the wall it starts in, the default) or "all" '
                         f"(through everything on its axis), got {value_text(until)}", code="bad-feature-args",
                         source=src)
    if depth is not None and not (deep_all and until == "all"):
        also = ' (until="all" with a depth goes to that depth through every wall on the way)' if deep_all else ""
        raise ModelError(f'{what} takes a depth or until="{until}", not both: a depth stops it there{also}',
                         code="bad-feature-args", source=src)
    return until


def hole_offset(item, src) -> tuple[float, float]:
    """One `Holes(at=)` item, `(u, v)` or a `Pose` (from `polar()` or
    `grid()`: its u and v; a round hole has no turn), as (u, v) in mm. An
    `xyz` (L1) is kept as given, resolved on the drilled face's frame at
    evaluation (`aicad.kernel.points.hole_offsets`)."""
    if isinstance(item, PartPoint):
        return item
    from aicad.core.pattern import Pose

    if isinstance(item, Pose):
        if item.n.value != 0:
            raise ModelError(f"a hole's position is (u, v) on its face; this pose has n={item.n.value:g}mm",
                             code="bad-feature-args", source=src)
        return item.u.value, item.v.value
    if not isinstance(item, (tuple, list)) or len(item) != 2:
        raise ModelError(f"Holes at= takes (u, v) offsets or poses (at=polar(4, 42.5*mm), at=grid(2, 2, ...)), "
                         f"got {value_text(item)}", code="bad-feature-args", source=src)
    u, v = item
    return to_mm(u, "hole u", src), to_mm(v, "hole v", src)


class Hole:
    """One hole of a `Holes` drilled at several offsets on one face (not a
    pattern): `flange.bolts[0]`, the hole at `at[0]`, for `measure` (its
    walls and floor: `bbox(flange.bolts[0])`, `flange.bolts[0].center`;
    friction 37)."""

    def __init__(self, feature: "Holes", number: int):
        self.feature, self.number = feature, number

    @property
    def path(self) -> str:
        return f"{self.feature.path}[{self.number}]"

    def __str__(self) -> str:
        return self.path

    __repr__ = __str__

    def __eq__(self, other) -> bool:
        return isinstance(other, Hole) and other.feature is self.feature and other.number == self.number

    def __hash__(self) -> int:
        return hash((id(self.feature), self.number))


class Holes(Feature):
    """Holes drilled into a planar face, at `at` offsets (u, v) from the face
    centre in the face frame, along the face's inward normal.

    With `depth=None` they go through the material they start in and stop
    where they first come out (2026-10-27): a hole in a box's rear panel
    leaves the front panel whole. `until="all"` goes on through everything
    on the axis (a pin through a fork's two cheeks, or drill each cheek);
    `until="next"` says the default outright. With a `depth` they are
    blind: each ends `depth` below the face in a flat `bottom`. A blind
    hole whose depth runs out of its wall and into more material is the
    warning `cut-second-wall`, flagging the instance that does (allow it
    `on=` that instance); `Holes(d, depth, until="all")` says it is meant:
    to its depth, through every wall on the way (a cross drilling through
    a gallery to a riser), no warning. A depth that
    reaches the far side of the body (or beyond) drills through there, and
    that hole has no bottom face. `depth` comes second so that
    `Holes(*insert_hole(M3_HEATSET))` is a blind hole for the insert.

    Faces: `wall` (all hole walls) and, for blind holes, `bottom` (all hole
    bottoms). Both are derived faces (`ops.DERIVED_ROLES`): no nominal frame.
    `start` is a hole's ceiling under an overhang (material standing over its
    opening, on the drilled plane, facing -n); elsewhere it is never produced.

    `.through()` of several faces (a list, or a pattern's set role such as
    `standoffs.top`) drills the `at` offsets on each face in order, and is
    itself a pattern with the same indices: `inserts[2].wall` (spec §3.4,
    §3.5). Overlapping holes, of one face or of several, are fused into one
    tool before the cut, so they merge.

    `diameter` may be a `HoleSpec` (`aicad.hole`: `Holes(hole.clearance(M3_FLAT, seat="countersink"),
    at=corners)`): the kernel then cuts the spec at the size the part's process builds (its own `process`, else
    an ancestor's, else the project's: on FDM `[fits] hole` and the bore fits; elsewhere the nominal sizes). Its
    depth defaults to the spec's (an insert's: blind, the insert's length + 1mm; else through the material it
    starts in: it stops where it first comes out, so a panel hole in a box's front wall leaves the back wall
    whole), and an explicit `depth` is the whole hole's, seat included. A seated hole adds the role `seat` (a
    counterbore's floor and wall, a countersink's cone); a nut trap (`hole.nut_trap`, D1) `pocket` (its hex's sides
    and floor) and, slotted, `slot`; a belt clamp (`mech.belt_clamp`, G2b) `clamp` (its walls) and `teeth` (its
    ridges) for `wall`. On FDM, across an axis within 1deg of horizontal, a plain
    round bore is a teardrop, and a D turns its flat toward the print direction, its round part rising in a
    teardrop's sides to the flat; `teardrop=False` keeps them round and a D's flat on +v. A diameter hole is
    unchanged: no allowance, no teardrop (`teardrop=` on one is `bad-hole`). A spec-made hole brings its own checks (`aicad help holes`). `r` is a
    diameter hole's radius (mm) and None for a spec: its size depends on the part's process, so the kernel reads
    it resolved (`kernel.holes.cut_radius`)."""

    ROLES = ("wall", "bottom", "start", "seat", "pocket", "slot", "clamp", "teeth")

    def __init__(self, diameter: "Quantity | HoleSpecBase", depth: Quantity | None = None,
                 at: list[Offset] | None = None, *, teardrop: bool | None = None, until: str | None = None):
        super().__init__()
        src = self._source
        self.until = _through_mode("Holes", until, depth, src, deep_all=True)
        from aicad.core.hole_base import HoleError, HoleSpecBase

        if isinstance(diameter, HoleSpecBase):
            self.spec = diameter
            # no one radius: the kernel cuts the size the part's process resolves (`kernel.holes.cut_radius`)
            self.r = None
            seat = diameter.seat_length.value
            if depth is not None:
                given = positive(depth, "Holes depth", src)
                pocket = sum(s.length.value for s in diameter.segments[:-1])
                if diameter.purpose == "nut_trap" and given <= pocket + 1e-9:  # D1: the pocket (and inset) first
                    raise HoleError(f"Holes depth {depth} is no deeper than {diameter}'s pocket ({pocket:g}mm from the "
                                    f"face): depth= is the whole hole's, pocket included", source=src)
                if given <= seat + 1e-9:
                    raise HoleError(f"Holes depth {depth} is no deeper than {diameter}'s seat "
                                    f"({diameter.seat_length}): depth= is the whole hole's, seat included",
                                    source=src)
                thread = getattr(diameter, "thread_length", None)  # R2: a tapped hole's thread within its depth
                if thread is not None and thread.value > given + 1e-9:
                    raise HoleError(f"{diameter}'s thread ({thread}) is longer than the hole ({depth}): drill it at "
                                    f"least as deep as its thread, deeper by 0.5·D for a blind tap (Hubs)",
                                    source=src)
                self.depth = given
            else:
                self.depth = None if diameter.depth is None else diameter.depth.value
            # the kernel resolves the spec with these (a tapped hole's thread with [fits] thread too, G2a): the
            # part's cache key holds them
            diameter.note_profile_reads()
        else:
            self.spec = None
            self.r = positive(diameter, "Holes diameter", src) / 2
            self.depth = None if depth is None else positive(depth, "Holes depth", src)
        if teardrop is not None and self.spec is None:
            raise HoleError(f"teardrop= applies to a hole spec: Holes({value_text(diameter)}) is cut round, "
                            f"whatever teardrop= says; drop it, or cut a spec (Holes(hole.clearance(M3)) is a "
                            f"teardrop across a horizontal FDM axis)", source=src)
        if teardrop is not None and not isinstance(teardrop, bool):
            raise ModelError(f"Holes teardrop= must be True or False, got {value_text(teardrop)}",
                             code="bad-feature-args", source=src)
        self.teardrop = teardrop is not False  # a spec's teardrop is on unless turned off
        if isinstance(at, PartPoint):
            raise ModelError(f"Holes at= takes a list of positions: at=[{at}]", code="bad-feature-args", source=src)
        if at is not None and not at:  # a generated pattern that came out empty, not a centre hole (#66)
            raise ModelError("Holes at= is an empty list: give at least one position, or leave at= out for one hole at "
                             "the middle of the face", code="bad-feature-args", source=src)
        self.at = [hole_offset(item, src) for item in ([(0 * mm, 0 * mm)] if at is None else at)]
        for i, item in enumerate(self.at):  # two holes in one place are one hole, whatever its part says it has
            if item in self.at[:i]:
                where = item if isinstance(item, PartPoint) else f"({item[0]:g}mm, {item[1]:g}mm)"
                raise ModelError(f"Holes at= gives {where} twice: two holes in one place are one hole; give each its "
                                 f"own position", code="bad-feature-args", source=src)
        self.at_given = at is not None  # without it the hole sits at its face's centroid (an overlap says so)
        # as given to .through() (1d's `face`, renamed so `holes.face(d)` is the selector, spec §3.4)
        self.target: Ref | list | None = None
        self.faces: tuple = ()  # one face ref per instance
        self.pattern = False

    def read_profile(self, profile) -> None:
        if self.spec is not None:
            self.spec.read_profile(self.owner, profile)

    def through(self, face: "Ref | list[Ref]") -> "Holes":
        """Drill into `face`: one planar face, or several (a list, or a
        pattern's set role), which makes this a pattern of that many
        instances in that order. A datum frame (`Datum.frame`, `Datum.offset`,
        one of `Datum.offsets`' frames) drills along its -n from where its
        axis first meets material at or under its plane (D1): for a face a
        later feature split (aicad help addressing). Several datum frames (a
        list of them, or a datum pattern: #60) make a pattern, an instance a
        frame, as several faces do; a list mixing faces and datums is
        refused. A datum made inline is recorded with the holes
        (`<name>_frame`, `<name>_frames`: #60)."""
        from aicad.core.datums import Datum, DatumPattern, DatumRef  # datums imports this module

        if isinstance(face, DatumPattern):
            face = [DatumRef(face, i) for i in range(face.count)]
        if isinstance(face, (list, tuple)) and any(isinstance(item, (Datum, DatumRef)) for item in face):
            if not all(isinstance(item, (Datum, DatumRef)) and not isinstance(item, DatumPattern) for item in face):
                raise ModelError("Holes.through() takes faces or datum frames, not both in one list: a Holes each"
                                 + ADDRESSING, code="bad-feature-args", source=caller_source())
            self._check_mutable()
            self.target, self.faces, self.pattern = list(face), tuple(face), len(face) > 1
            return self
        if isinstance(face, (Datum, DatumRef)):
            self._check_mutable()
            self.target, self.faces, self.pattern = face, (face,), False
            return self
        self._check_mutable()
        targets = pattern_targets(face, caller_source(), "through")
        if targets is not None and any(isinstance(item, PartPoint) for item in self.at):
            point = next(item for item in self.at if isinstance(item, PartPoint))
            raise PointError(PATTERN.format(point=point, ref=face), source=caller_source())
        self.target = face
        self.faces = (face,) if targets is None else targets
        self.pattern = targets is not None
        return self

    def inline_datums(self) -> list:
        """The datums `through()` was given that no part holds yet (made inline, #60), for its part to record."""
        from aicad.core.datums import Datum, DatumRef  # datums imports this module

        out = []
        for face in self.faces:
            datum = face.datum if isinstance(face, DatumRef) else face
            if isinstance(datum, Datum) and datum._owner is None and all(d is not datum for d in out):
                out.append(datum)
        return out

    @property
    def pattern_count(self) -> int | None:
        return len(self.faces) if self.pattern else None

    def absent(self) -> dict[str, str]:
        """`seat` unless a seated spec hole (M6a), `pocket` and `slot` unless a (slotted) nut trap (D1), `clamp` (its
        walls) and `teeth` unless a (toothed) belt clamp, which has no `wall` (G2b)."""
        spec = self.spec
        purpose = None if spec is None else spec.purpose
        trap, clamp = purpose == "nut_trap", purpose == "belt_clamp"
        has = {"seat": spec is not None and any(s.role == "seat" for s in spec.segments), "pocket": trap,
               "slot": trap and spec.slot is not None, "wall": not clamp, "clamp": clamp,
               "teeth": clamp and spec.teeth is not None}
        why = {"seat": "the hole has no seat: hole.clearance(..., seat='counterbore' or 'countersink') makes one",
               "pocket": "only a nut trap (hole.nut_trap) has a pocket", "slot": "only a slotted nut trap has a slot",
               "wall": "a belt clamp's walls are clamp", "clamp": "only a belt clamp has it",
               "teeth": "only a toothed belt clamp has them"}
        return {role: why[role] for role, there in has.items() if not there}

    def inputs(self) -> list[Ref]:
        # `.through()` may come later in build(); check_complete() insists on it. A datum is its frame (D1).
        from aicad.core.datums import Datum, DatumRef  # datums imports this module

        return [r for face in self.faces
                for r in ([DatumRef(face, None)] if isinstance(face, Datum) else [face] if isinstance(face, DatumRef)
                          else refs_of_face(self, face))]

    def check_complete(self) -> None:
        if self.target is None:
            raise ModelError(
                "Holes needs .through(face)", path=self.path, code="bad-feature-args", source=self._source
            )


class Extrude(SelfPlaced, Feature):
    """Sweep a `Sketch` along its placement frame's n (spec §3.4).

    An add (`cut=False`, the default) is a prism `depth` along +n, fused
    to the body. A cut (`cut=True`) pockets the sketch into the body along
    -n, `depth` deep, or through the wall it starts in with `depth=None`
    (through everything with `until="all"`, below). The sketch's
    placement is the extrude's.

    `taper` (strictly between -90deg and 90deg) tilts every side: a
    positive taper narrows the section toward `end` (an add's far face, a
    cut's floor: a drafted pocket), a negative one widens it. A taper that
    closes the section before `depth` (at `inradius / tan(taper)`, spec
    §5.5) is `feature-failed` naming where it closes.

    Faces: `start` (the sketch's face; a cut's has a face only as the
    ceiling under an overhang), `end` (the far face; a cut's floor, blind
    only), and `side` (every side face), `side[key]` the one swept by the
    sketch edge `key` (`pocket.side["+u"]`; a circle has only `side`).

    `twist` (at most 360deg, no taper) turns the section uniformly about
    the sketch's n through its origin over `depth`, right-handed about n
    for a positive twist: exact helicoid sides (a helical gear's teeth);
    `end`'s frame is turned with it, so a sketch `.on(x.end)` continues
    the section. A twisted cut (the tire example: a tread's slanted
    grooves, a helical flute) turns its section the same way about n as
    it goes down along -n, `depth` deep (a through cut, `depth=None`, to
    1mm past the body, turning at the rate of that length); a pattern's
    instances each turn about their own origin, so poses turned about
    the sketch frame's origin (`Pose(0*mm, 0*mm, turn=a)`) cut grooves
    that wind about that axis. `herringbone=True` (with a twist)
    turns the section by `twist` over the first half of `depth` and back
    over the second, one solid with no middle face: `end`'s frame is
    unturned, and each `side[key]` is two faces, one per half.

    `until=` (in place of `depth`) runs the extrude from its sketch until
    it meets a face (a face ref, a set of faces such as a shell's
    `inner(...)`, or a list of them), moved `offset` out of its material (negative: into it):
    a boss grown to a curved wall's inside (`until=shell.inner(top)`), a
    raised letter standing `offset` proud of a curved face
    (`until=body.side, offset=0.3*mm`), a debossed one sunk into it (a cut,
    `offset=-0.3*mm`). The sketch must lie on the near side of the faces
    and the faces must stop it over its whole section. `end` is then the
    curved face it stops at (no nominal frame). With a `taper`; not with a
    twist (`aicad.kernel.until`). `until="next"` on an add runs it to the
    faces its section meets first (a boss grown from a parting plane to
    the wall above it, none named).

    A through cut (`depth=None`) goes through the material its sketch
    starts in and stops where it first comes out (2026-10-27): a vent
    through a housing's shell leaves the boss behind it whole, a hole in a
    box's rear panel the front panel (where the sketch lies off the body,
    the material each part of it first meets). `until="all"` cuts through
    everything on its axis; `until="next"` says the default outright.
    A blind cut whose depth runs out of its wall and into more material is
    the warning `cut-second-wall`."""

    _place_instead = ('place its sketch instead, as in Extrude(Sketch.rect(...).at_each(poses), depth), '
                      'Extrude(Sketch.rect(...).at(x, y), depth) or Extrude(Sketch.rect(...).on(face), depth)')
    ROLES = ("start", "end", "side")

    def __init__(self, sketch: Sketch, depth: Quantity | None = None, taper: Quantity = 0 * deg, cut: bool = False,
                 twist: Quantity = 0 * deg, herringbone: bool = False, until: "Ref | None" = None,
                 offset: Quantity = 0 * mm):
        super().__init__()
        src = self._source
        if isinstance(sketch, SketchPath):
            raise sketch.not_closed(src)
        if not isinstance(sketch, Sketch):
            raise ModelError(
                f"Extrude needs a Sketch, like Sketch.rect(10*mm, 5*mm), got a {type(sketch).__name__}",
                code="bad-feature-args", source=src,
            )
        angle = float(require(taper, "angle", "Extrude taper", src).value)
        if not -90 < angle < 90:
            raise ModelError(f"Extrude taper must be between -90deg and 90deg, got {angle:g}deg",
                             code="bad-feature-args", source=src)
        if not isinstance(cut, bool):
            raise ModelError(f"Extrude cut= must be True or False, got {value_text(cut)}", code="bad-feature-args", source=src)
        turned = float(require(twist, "angle", "Extrude twist", src).value)
        if not isinstance(herringbone, bool):
            raise ModelError(f"Extrude herringbone= must be True or False, got {value_text(herringbone)}",
                             code="bad-feature-args", source=src)
        if herringbone and not turned:
            raise ModelError("Extrude herringbone=True needs a twist: the section turns by twist over the first half "
                             "and back over the second, as in Extrude(sketch, depth, twist=10*deg, herringbone=True)",
                             code="bad-feature-args", source=src)
        if herringbone and cut:
            raise ModelError("a herringbone cut is not supported: a herringbone is an add Extrude (a gear's teeth)",
                             code="bad-feature-args", source=src)
        if herringbone and angle:
            raise ModelError("Extrude herringbone and taper together are not supported: give one of them",
                             code="bad-feature-args", source=src)
        if abs(turned) > 360:
            raise ModelError(f"Extrude twist must be a twist of at most 360deg over the depth, got {turned:g}deg: a "
                             "helical gear twists a few degrees", code="bad-feature-args", source=src)
        if turned and angle:
            raise ModelError("Extrude twist and taper together are not supported: give one of them",
                             code="bad-feature-args", source=src)
        mode = until if isinstance(until, str) else None
        if mode is not None:
            _through_mode("Extrude", until, depth, src)
            if until == "all" and not cut:
                raise ModelError('Extrude until="all" is a cut\'s, through everything on its axis: an add grows '
                                 'until="next" (to the faces it meets first), or to a depth',
                                 code="bad-feature-args", source=src)
            if to_mm(offset, "Extrude offset", src) and cut:
                raise ModelError(f'Extrude offset= moves the faces an until= names; a cut until="{until}" names none',
                                 code="bad-feature-args", source=src)
        if until is not None and depth is not None:
            raise ModelError("Extrude takes a depth or until=, not both: until= runs it to the face",
                             code="bad-feature-args", source=src)
        if until is not None and turned:
            raise ModelError("Extrude until= and twist together are not supported: give one of them",
                             code="bad-feature-args", source=src)
        shift = to_mm(offset, "Extrude offset", src)
        if shift and until is None:
            raise ModelError("Extrude offset= moves the face given by until=, so it needs one: "
                             "Extrude(sketch, until=wall, offset=0.3*mm)", code="bad-feature-args", source=src)
        if depth is None and not cut and until is None:
            raise ModelError(
                "an add Extrude needs a depth, or until= a face (only a cut, cut=True, goes through with depth=None)",
                code="bad-feature-args", source=src,
            )
        self.sketch = sketch
        self.depth = None if depth is None else positive(depth, "Extrude depth", src)
        self.cut = cut
        self.taper = angle  # degrees; > 0 narrows toward `end` (a cut's floor)
        self.twist = turned  # degrees; > 0 turns the section right-handed about n over depth
        self.herringbone = herringbone  # twist over the first half, back over the second
        self.until = until  # a face ref (or set) the extrude runs to, None: `depth` (or through)
        self.offset = shift  # mm, the `until` faces moved out of their material
        # a cut's "next" is its default, through the wall it starts in; "all" through everything (`through`)
        self.through = "all" if mode == "all" else "next"
        if mode is not None:
            self.until = None if cut else mode  # an add's "next": the faces its section meets first
        elif until is not None:
            self.until = tuple(until) if isinstance(until, (list, tuple)) else until
            for ref in self.until if isinstance(self.until, tuple) else (self.until,):
                refs_of_face(self, ref)  # a face ref, refused early otherwise

    @property
    def placement(self) -> Placement | None:
        """The sketch's placement (None: the owner's origin)."""
        return self.sketch.placement

    @property
    def on_ref(self) -> Ref | None:
        """The face the sketch is placed on, if it is placed on a face."""
        return _face_on(self.sketch.placement)

    @property
    def pattern_count(self) -> int | None:
        """A pattern's instances: one per pose of its sketch's `.at_each()`,
        or per element its sketch is placed `.on()`; None otherwise."""
        placement = self.sketch.placement
        return None if placement is None else placement.count

    def __getattr__(self, name: str):
        if name == "side":
            return SideRef(self, "side")
        return super().__getattr__(name)

    def _side(self, key, index: int | None) -> Ref:
        """`side[key]`: the side swept by the sketch edge `key`, or
        `unknown-role` for a key the sketch does not have."""
        keys = self.sketch.keys
        if not keys:
            raise UnknownRoleError(
                f"{self.path}.side has no key {value_text(key)}: a circle has one side: use side", source=caller_source()
            )
        if not any(type(k) is type(key) and k == key for k in keys):
            raise UnknownRoleError(
                f"{self.path}.side has no key {value_text(key)} (keys: {', '.join(map(str, keys))})", source=caller_source()
            )
        return Ref(self, "side", key=key, index=index)

    def role_names(self) -> list[str]:
        sides = [f"side[{k}]" for k in self.sketch.keys] or ["side"]
        return ["start", "end", *sides]

    def inputs(self) -> list[Ref]:
        until = [] if self.until is None or isinstance(self.until, str) else [r for ref in (self.until if isinstance(self.until, tuple)
                                                           else (self.until,)) for r in refs_of_face(self, ref)]
        return _targets(self, self.sketch.placement) + until


def _straight_edges(sketch: Sketch) -> dict:
    """`{key: (a, b)}`, the ends (u, v) of each straight edge of `sketch`
    in its own frame (an arc is never on a line)."""
    kind, dims = sketch.kind, sketch.dims
    if kind == "rect":
        a, b = dims["du"] / 2, dims["dv"] / 2
        return {"-v": ((-a, -b), (a, -b)), "+u": ((a, -b), (a, b)), "+v": ((a, b), (-a, b)), "-u": ((-a, b), (-a, -b))}
    if kind == "slot":
        r = dims["width"] / 2
        a = dims["length"] / 2 - r
        if dims.get("along") == "v":
            return {"+u": ((r, -a), (r, a)), "-u": ((-r, a), (-r, -a))}
        return {"-v": ((-a, -r), (a, -r)), "+v": ((a, r), (-a, r))}
    if kind in ("polygon", "stroke"):
        pts = dims["points"]
        return {key: (pts[i], pts[(i + 1) % len(pts)]) for i, key in enumerate(dims.get("keys") or range(len(pts)))}
    if kind == "d_shape":
        r = dims["d"] / 2
        flat = dims["across_flat"] - r
        half = (max(r * r - flat * flat, 0.0)) ** 0.5
        return {"flat": ((half, flat), (-half, flat))}
    if kind == "path":
        return {e[0]: e[2] for e in dims["segments"] if e[1] == "line"}
    return {}


# How close (mm) a sketch may come across its revolve axis and still lie on one side (touching allowed).
AXIS_TOUCH = 1e-9


class Revolve(SelfPlaced, Feature):
    """Turn a `Sketch` `angle` (0deg < angle <= 360deg), right-handed, about
    an axis line in its plane (spec §3.4; M2 decision 2026-09-29, an axis
    line Fusion-style): the sketch frame's `axis` direction (`"u"` or
    `"v"`) through the sketch origin shifted `offset` along the other
    in-plane direction (along u for `axis="v"`, along v for `axis="u"`),
    so any sketch can be revolved: `axis="v", offset=-12*mm` turns a rect
    centred 12mm off the line into a ring. The sketch lies entirely on one
    side of the line, touching allowed, else `invalid-sketch`.

    An add (`cut=False`) is fused to the body; a cut (`cut=True`) removes
    the swept solid from it, and its faces are the groove's (derived: no
    nominal frame).

    Faces: `side[key]`, the face the sketch edge `key` sweeps (plain `side`
    for a circle; an edge on the axis sweeps none, so its `side[key]` has
    no face), and, only when `angle < 360deg`, `start` (the sketch face)
    and `end` (where the sweep stops). Each instance of a pattern turns
    about its own axis line, in its own placement frame."""

    _place_instead = ('place its sketch instead, as in Revolve(Sketch.rect(...).on(face), ...) or '
                      'Revolve(Sketch.rect(...).at_each(poses), ...)')
    ROLES = ("start", "end", "side")

    def __init__(self, sketch: Sketch, angle: Quantity = 360 * deg, axis: str = "v", offset: Quantity = 0 * mm,
                 cut: bool = False):
        super().__init__()
        src = self._source
        if isinstance(sketch, SketchPath):
            raise sketch.not_closed(src)
        if not isinstance(sketch, Sketch):
            raise ModelError(
                f"Revolve needs a Sketch, like Sketch.rect(10*mm, 5*mm), got a {type(sketch).__name__}",
                code="bad-feature-args", source=src,
            )
        turned = float(require(angle, "angle", "Revolve angle", src).value)
        if not turned > 0:
            raise UnitError(f"Revolve angle: must be > 0, got {angle}", code="invalid-size", source=src,
                            measured=angle, expected=Bound(">", 0))
        if turned > 360:
            raise ModelError(f"Revolve angle must be at most 360deg, got {turned:g}deg", code="bad-feature-args",
                             source=src)
        if axis not in ("u", "v"):
            raise ModelError(
                f'Revolve axis must be "u" or "v" (a direction of the sketch frame; move the line with offset=), '
                f"got {value_text(axis)}", code="bad-feature-args", source=src,
            )
        shift = to_mm(offset, "Revolve offset", src)
        if not isinstance(cut, bool):
            raise ModelError(f"Revolve cut= must be True or False, got {value_text(cut)}", code="bad-feature-args",
                             source=src)
        self.sketch = sketch
        self.angle = turned  # degrees
        self.axis = axis
        self.offset = shift  # mm, across the axis direction
        self.cut = cut

    @property
    def full(self) -> bool:
        """A whole turn (360deg): no `start` or `end`."""
        return self.angle == 360

    @property
    def placement(self) -> Placement | None:
        """The sketch's placement (None: the owner's origin)."""
        return self.sketch.placement

    @property
    def on_ref(self) -> Ref | None:
        """The face the sketch is placed on, if it is placed on a face."""
        return _face_on(self.sketch.placement)

    @property
    def pattern_count(self) -> int | None:
        """A pattern's instances: one per pose of its sketch's `.at_each()`,
        or per element its sketch is placed `.on()`; None otherwise."""
        placement = self.sketch.placement
        return None if placement is None else placement.count

    def __getattr__(self, name: str):
        if name == "side":
            return SideRef(self, "side")
        if name in ("start", "end") and self.full:
            raise UnknownRoleError(  # probe FINDINGS quick fix 4: the fix in the first 200 characters
                f"{self.path} has no face '{name}': a full (360deg) Revolve has no start or end; name a segment with "
                f"key= in the profile (.line_to((u, v), key=\"top\")) and use its side, {self.path}.side[\"top\"]; "
                f"faces: {self._listing()}", source=caller_source(),
            )
        return super().__getattr__(name)

    def _listing(self) -> str:
        """Its roles as a message lists them: `side, side[0..3]`, or
        `side, side[±u], side[±v]`."""
        keys = list(self.sketch.keys)
        if not keys:
            return "side"
        if all(type(k) is int for k in keys) and keys == list(range(len(keys))) and len(keys) > 2:
            return f"side, side[0..{len(keys) - 1}]"
        return ", ".join(["side", *_paired([f"side[{k}]" for k in keys])])

    def _side(self, key, index: int | None) -> Ref:
        """`side[key]`: the face swept by the sketch edge `key`, or
        `unknown-role` for a key the sketch does not have."""
        return Extrude._side(self, key, index)

    def role_names(self) -> list[str]:
        return [*self.declared_roles()[:-1], *([f"side[{k}]" for k in self.sketch.keys] or ["side"])]

    def absent(self) -> dict[str, str]:
        return dict.fromkeys(("start", "end"), "a full (360deg) Revolve has no start or end; name a segment with key= "
                             f"in the profile and use its side, {self.path}.side[key]") if self.full else {}

    def inputs(self) -> list[Ref]:
        return _targets(self, self.sketch.placement)

    def on_axis(self, key) -> bool:
        """Whether the sketch edge `key` lies on the axis line (so it sweeps
        no face): a straight edge whose ends are both on it."""
        ends = _straight_edges(self.sketch).get(key)
        if ends is None:
            return False
        k = 0 if self.axis == "v" else 1
        return all(abs(p[k] - self.offset) <= AXIS_TOUCH * max(1.0, abs(p[k])) for p in ends)

    def check_complete(self) -> None:
        """The sketch lies on one side of the axis line, touching allowed
        (spec §3.4): `invalid-sketch` at the sketch's line naming how far it
        reaches on each side."""
        lo, hi = self.sketch.span(self.axis)
        lo, hi = lo - self.offset, hi - self.offset
        if lo >= -AXIS_TOUCH or hi <= AXIS_TOUCH:
            return
        across = "u" if self.axis == "v" else "v"
        raise InvalidSketchError(
            f"the sketch crosses its revolve axis (the line along {self.axis} at {across} = {_mm(self.offset)}): "
            f"it spans {across} from {_mm(lo + self.offset)} to {_mm(hi + self.offset)}, {_mm(-lo)} on the "
            f"-{across} side of the axis and {_mm(hi)} on the +{across} side; a revolve sketch lies on one side of "
            "its axis, touching allowed (move the axis with offset=)",
            path=self.path, source=self.sketch.source or self._source,
        )


def _mm(value: float) -> str:
    return f"{round(value, 9) + 0.0:g}mm"


def _same_keys(a: tuple, b: tuple) -> bool:
    """Whether two sketches' edge keys are the same keys, by value and
    type (`0` is not `"0"`), whatever their order."""
    return len(a) == len(b) and {(type(k), k) for k in a} == {(type(k), k) for k in b}


class Loft(SelfPlaced, Feature):
    """A solid through two or more placed sketches, in order (spec §3.4).

    Each section is a `Sketch` placed with `.on()` or `.at()` (unplaced: on
    the owner's origin), in its own frame, turn included. A section is one
    placed sketch: to repeat a loft, pattern a part holding it.

    An add (`cut=False`) is fused to the body; a cut (`cut=True`) removes
    the loft from it, and its faces are the pocket's (derived: no nominal
    frame). `ruled=True` joins each pair of sections with straight
    rulings; a two-section loft is always ruled (the same solid).

    Faces: `start` (the first section), `end` (the last), `side`. When
    every section has the same edge keys (`keyed`: rect → rect, hexagon →
    hexagon, circle → circle), `side[key]` is the face (one per segment of
    a ruled loft) swept by that key's edges; otherwise the sides are only
    `side`, and `side[key]` is `unknown-role` saying why."""

    _place_instead = ('place its sections instead, as in Loft([Sketch.rect(...).on(face), Sketch.rect(...).at(x, y, '
                      'z)])')
    ROLES = ("start", "end", "side")

    def __init__(self, sections: list, ruled: bool = False, cut: bool = False):
        super().__init__()
        src = self._source
        if not isinstance(sections, (list, tuple)):
            raise ModelError(f"Loft sections must be a list of placed Sketches, got a {type(sections).__name__}",
                             code="bad-feature-args", source=src)
        for i, section in enumerate(sections):
            if isinstance(section, SketchPath):
                raise section.not_closed(src)
            if not isinstance(section, Sketch):
                raise ModelError(f"Loft section {i} must be a Sketch, got a {type(section).__name__}",
                                 code="bad-feature-args", source=src)
        if len(sections) < 2:
            raise ModelError(f"a Loft needs at least 2 sections, got {len(sections)}", code="bad-feature-args",
                             source=src)
        for flag, value in (("ruled", ruled), ("cut", cut)):
            if not isinstance(value, bool):
                raise ModelError(f"Loft {flag}= must be True or False, got {value_text(value)}",
                                 code="bad-feature-args", source=src)
        for section in sections:
            _one_placement(section, src)
        self.sections = tuple(sections)
        self.ruled = ruled
        self.cut = cut

    @property
    def keyed(self) -> bool:
        """Whether every section has the same edge keys (by value and type;
        circles' `()` counts), so its sides are named by key."""
        first = self.sections[0].keys
        return all(_same_keys(first, s.keys) for s in self.sections[1:])

    @property
    def keys(self) -> tuple:
        """The sections' shared edge keys when `keyed` (the first section's
        order), else ()."""
        return tuple(self.sections[0].keys) if self.keyed else ()

    def __getattr__(self, name: str):
        if name == "side":
            return SideRef(self, "side")
        return super().__getattr__(name)

    def _side(self, key, index: int | None) -> Ref:
        """`side[key]`: the side swept by the sections' edges `key`, or
        `unknown-role` for a key they do not all have, saying why."""
        if not self.keyed:
            listed = "; ".join(f"section {i} {s.kind}: {', '.join(map(str, s.keys)) or 'none'}"
                               for i, s in enumerate(self.sections))
            raise UnknownRoleError(
                f"{self.path}.side has no key {value_text(key)}: its sections have different keys ({listed}), so "
                "its sides are only side", source=caller_source())
        keys = self.keys
        if not keys:
            raise UnknownRoleError(
                f"{self.path}.side has no key {value_text(key)}: its sections are circles, with one side: use side",
                source=caller_source())
        if not any(type(k) is type(key) and k == key for k in keys):
            raise UnknownRoleError(
                f"{self.path}.side has no key {value_text(key)} (keys: {', '.join(map(str, keys))})",
                source=caller_source())
        return Ref(self, "side", key=key, index=index)

    def role_names(self) -> list[str]:
        sides = [f"side[{k}]" for k in self.keys] or ["side"]
        return ["start", "end", *sides]

    def inputs(self) -> list[Ref]:
        return [r for section in self.sections for r in _targets(self, section.placement)]


def _one_placement(section: Sketch, source: str | None) -> None:
    """A Loft section placed `.at_each()` or `.on(pattern)` is
    `bad-feature-args`: a loft is never a feature pattern."""
    placement = section.placement
    if placement is not None and placement.count is not None:
        raise ModelError(
            "a Loft section is one placed sketch; to repeat a loft, put it in a Part and pattern the part "
            "(Part(...).at_each(poses))", code="bad-feature-args", source=source,
        )


SCALES = ("uniform", "u", "v")


class Sweep(SelfPlaced, Feature):
    """A profile carried along a 3D `Spine` (`aicad.core.spine`): a bent tube, a handle, a rail, a ring.

    `profile` is a closed `Sketch` in the plane square to the spine where it starts: its origin on the spine's first
    point, its n along the spine's first tangent, and its u and v by the face-frame rule (v toward the owner's +z,
    or +y when the spine starts along z), or with `up=(x, y, z)` its v toward that direction. `.at(u, v, turn=)`
    may move it off the spine within that plane. The profile keeps its attitude as it goes: turned through each
    bend by the least rotation (no twist), as a tube bender carries a tube's seam.

    - `sections=[(at, sketch), ...]`: the section changes along the way, each sketch the section `at` that far
      along the spine (a length, increasing, past 0); the profile is the section at 0, and between two the section
      blends from one to the next. Every section needs the same number of edges (a circle to an ellipse, a rect to
      a rect). A chainstay ovalised at the shell is a circle at 0 and 300mm and an ellipse at 340mm and on.
    - `guide=<Spine>`: a rail the profile follows: at each place along the spine the profile is scaled about the
      spine so it reaches the rail, measured in the profile's plane from the spine, against the rail's reach where
      the sweep starts; `scale="uniform"` scales it all, `"u"` or `"v"` only across that axis (a side curve, a top
      curve). The rail must cross every plane square to the spine along its length.
    - a closed spine (`Spine.spline(..., closed=True)`) makes a ring: no start or end, no sections or guide.

    An add (`cut=False`) is fused to the body; a cut removes the sweep from it (its faces are the pocket's,
    derived). Faces: `start` (the profile where the sweep begins), `end`, and `side` (`side[key]` when every
    section has the same keys: the faces that key's edge sweeps, one per spine edge). Refused before building
    (`bad-feature-args`): a profile wider than a bend's radius (the inside of the bend would fold over itself).
    Never a pattern: pattern a part holding it."""

    _place_instead = ("its spine's points are in the owner's axes (and its profile moves .at(u, v) in its plane); to "
                      'repeat a sweep, pattern a part holding it')
    ROLES = ("start", "end", "side")

    def __init__(self, profile: Sketch, along: Spine, *, up=None, sections: list | tuple = (), guide=None,
                 scale: str = "uniform", cut: bool = False):
        super().__init__()
        src = self._source
        self.sections = tuple(self._section(i, s, src) for i, s in enumerate([(0 * mm, profile), *sections]))
        if not isinstance(along, Spine):
            raise ModelError(f"Sweep along= is a Spine (Spine.lines(...), Spine.spline(...)), got "
                             f"{value_text(along)}", code="bad-feature-args", source=src)
        ats = [at for at, _ in self.sections]
        for i, (a, b) in enumerate(zip(ats, ats[1:])):
            if not b > a:
                raise ModelError(f"Sweep sections run along the spine in order, each past the last: section {i + 1} "
                                 f"is at {_mm(b)}, after {_mm(a)}", code="bad-feature-args", source=src)
        if along.kind == "lines" and ats[-1] > along.length + 1e-6:
            raise ModelError(f"Sweep section {len(ats) - 1} is at {_mm(ats[-1])}, past the spine's end "
                             f"({_mm(along.length)} along it)", code="bad-feature-args", source=src)
        if guide is not None and not isinstance(guide, Spine):
            raise ModelError(f"Sweep guide= is a Spine the profile follows, got {value_text(guide)}",
                             code="bad-feature-args", source=src)
        if guide is not None and len(self.sections) > 1:
            raise ModelError("a Sweep takes sections= or guide=, not both: the guide sets the section's size",
                             code="bad-feature-args", source=src)
        if scale not in SCALES:
            raise ModelError(f"Sweep scale= is \"uniform\", \"u\" or \"v\", got {value_text(scale)}",
                             code="bad-feature-args", source=src)
        if along.closed and (guide is not None or len(self.sections) > 1):
            raise ModelError("a Sweep along a closed spine (a ring) takes no sections= or guide=",
                             code="bad-feature-args", source=src)
        if guide is not None and guide.closed:
            raise ModelError("a Sweep's guide is an open spine, from where the sweep starts to where it ends",
                             code="bad-feature-args", source=src)
        if not isinstance(cut, bool):
            raise ModelError(f"Sweep cut= must be True or False, got {value_text(cut)}", code="bad-feature-args",
                             source=src)
        self.along, self.guide, self.scale, self.cut = along, guide, scale, cut
        self.up = _direction(up, "Sweep up", src)
        if along.kind == "lines":
            for b in along.bends():
                reach = max(sk.reach() for _, sk in self.sections)
                if reach >= b.radius - 1e-9:
                    raise ModelError(f"the Sweep's profile reaches {_mm(reach)} from the spine, as far as or past its "
                                     f"bends' radius ({_mm(b.radius)}): the inside of each bend would fold over "
                                     f"itself; a larger bend= or a smaller profile", code="bad-feature-args",
                                     source=src)

    @staticmethod
    def _section(i: int, entry, src) -> tuple:
        what = "profile" if i == 0 else f"section {i}"
        if i > 0 and not (isinstance(entry, (tuple, list)) and len(entry) == 2):
            raise ModelError(f"Sweep sections= is a list of (at, sketch) pairs, at a length along the spine; "
                             f"{what} is {value_text(entry)}", code="bad-feature-args", source=src)
        at, sketch = entry
        if isinstance(sketch, SketchPath):
            raise sketch.not_closed(src)
        if not isinstance(sketch, Sketch) or sketch.kind == "text":
            raise ModelError(f"Sweep {what} must be a closed Sketch, got {value_text(sketch)}",
                             code="bad-feature-args", source=src)
        placed = sketch.placement
        if placed is not None and (placed.ref is not None or placed.poses is not None or placed.targets is not None
                                   or placed.lift or placed.point is not None or placed.axes is not None):
            raise ModelError(f"a Sweep {what} may only move .at(u, v, turn=) within its plane, no lift, axis=, .on() "
                             f"or pattern: it lies square to the spine", code="bad-feature-args", source=src)
        at_mm = to_mm(at, f"Sweep {what} at", src)
        if i > 0 and not at_mm > 0:
            raise ModelError(f"Sweep {what} is at {_mm(at_mm)}: a section is a length past the start along the spine "
                             f"(the profile is the section at 0)", code="bad-feature-args", source=src)
        return at_mm, sketch

    @property
    def profile(self) -> Sketch:
        return self.sections[0][1]

    @property
    def keyed(self) -> bool:
        """Whether every section has the same edge keys, so its sides are named by key."""
        first = self.profile.keys
        return all(_same_keys(first, s.keys) for _, s in self.sections[1:])

    @property
    def keys(self) -> tuple:
        return tuple(self.profile.keys) if self.keyed else ()

    def __getattr__(self, name: str):
        if name == "side":
            return SideRef(self, "side")
        return super().__getattr__(name)

    def _side(self, key, index: int | None) -> Ref:
        if not self.keyed:
            raise UnknownRoleError(f"{self.path}.side has no key {value_text(key)}: its sections have different keys, "
                                   "so its sides are only side", source=caller_source())
        keys = self.keys
        if not keys:
            raise UnknownRoleError(f"{self.path}.side has no key {value_text(key)}: its profile has one edge (a circle "
                                   f"or a closed spline): use side", source=caller_source())
        if not any(type(k) is type(key) and k == key for k in keys):
            raise UnknownRoleError(f"{self.path}.side has no key {value_text(key)} (keys: {', '.join(map(str, keys))})",
                                   source=caller_source())
        return Ref(self, "side", key=key, index=index)

    def role_names(self) -> list[str]:
        return [*self.declared_roles()[:-1], *([f"side[{k}]" for k in self.keys] or ["side"])]

    def absent(self) -> dict[str, str]:
        return dict.fromkeys(("start", "end"), "a Sweep along a closed spine is a ring, with no start or end"
                             ) if self.along.closed else {}

    def inputs(self) -> list[Ref]:
        return []


HANDS = ("right", "left")


class SinglePlacement(Placeable):
    """The placement of a feature placed once and never a pattern (`HelicalSweep`, G2a's `Thread`): `.on(face)` or
    `.at(x, y, z, turn=)`, once; a pattern (`.at_each()`, a set of faces) is `bad-feature-args`. The subclass sets
    `self._placement = None` in its `__init__`."""

    _placement: Placement | None = None

    @property
    def placement(self) -> Placement | None:
        return self._placement

    @property
    def on_ref(self) -> Ref | None:
        return _face_on(self._placement)

    @property
    def pattern_count(self) -> int | None:
        return None

    def _set_placement(self, p: Placement, again: bool = False):
        self._check_mutable()
        name = type(self).__name__
        if again or p.poses is not None or p.targets is not None:
            what = "sweep" if name == "HelicalSweep" else name
            raise ModelError(f"a {name} is never a pattern: one {what} per feature (repeat it in a Part pattern)",
                             path=self.path, code="bad-feature-args", source=p.source)
        if self._placement is not None and _recording.get() is not None:
            raise ModelError(f"{name} is already placed (at {self._placement.source}); place it once",
                             path=self.path, code="bad-feature-args", source=p.source)
        self._placement = p
        return self

    def inputs(self) -> list[Ref]:
        return _targets(self, self._placement)


class HelicalSweep(Feature, SinglePlacement):
    """A profile swept along a true helix (G2a spec §1.2): the primitive of threads and worms.

    `profile` is a closed `Sketch` drawn in the axial half-plane: u the radius from the axis (every point at u >
    0), v along the axis; `.at(u, v)` may move it within that plane. Placed `.on(face)` or `.at(x, y, z,
    turn=)` like any feature, the axis is the frame's n through its origin and the profile's half-plane holds
    the frame's +u. The solid is the profile turned about the axis while it rises `pitch` per turn (right-
    handed for `hand="right"`), `starts` copies a turn apart over 360deg/starts; it runs `length` along +n
    (`cut=True`: along -n, into the body, and cuts).

    Robust by construction (OCCT-043): the kernel sweeps the tool one turn at a time, sewn into one solid, clips
    it 0.01mm inside the body's material along the axis, and checks the boolean against the profile's Pappus
    volume and a fresh reading of the material it must add or remove; a failure is `feature-failed` naming the
    guard and both readings.

    Faces (derived: no nominal frame): `flank`, every helical face; `ends`, the profile's faces where the sweep
    starts and stops."""

    ROLES = ("flank", "ends")

    def __init__(self, profile: Sketch, pitch: Quantity, length: Quantity, hand: str = "right", cut: bool = False,
                 starts: int = 1):
        super().__init__()
        src = self._source
        if isinstance(profile, SketchPath):
            raise profile.not_closed(src)
        if not isinstance(profile, Sketch):
            raise ModelError(f"HelicalSweep needs a Sketch, its profile in the axial half-plane (u the radius, v "
                             f"along the axis), got {value_text(profile)}", code="bad-feature-args", source=src)
        placed = profile.placement
        if placed is not None and (placed.ref is not None or placed.poses is not None or placed.targets is not None
                                   or placed.lift or placed.turn or placed.point is not None
                                   or placed.axes is not None):
            raise ModelError("a HelicalSweep profile may only move .at(u, v) within its half-plane, no turn, lift, "
                             "axis=, .on() or pattern: place the HelicalSweep itself, HelicalSweep(...).on(face)",
                             code="bad-feature-args", source=src)
        self.pitch = positive(pitch, "HelicalSweep pitch", src)
        self.length = positive(length, "HelicalSweep length", src)
        if hand not in HANDS:
            raise ModelError(f'HelicalSweep hand is "right" or "left", got {value_text(hand)}',
                             code="bad-feature-args", source=src)
        if isinstance(starts, bool) or not isinstance(starts, int) or starts < 1:
            raise ModelError(f"HelicalSweep starts is a whole number, at least 1, got {value_text(starts)}",
                             code="bad-feature-args", source=src)
        if not isinstance(cut, bool):
            raise ModelError(f"HelicalSweep cut= must be True or False, got {value_text(cut)}",
                             code="bad-feature-args", source=src)
        du, dv = placed.offset if placed is not None else (0.0, 0.0)
        u0, u1 = (x + du for x in profile.span("v"))  # span("v"): the u coordinates (across a line along v)
        v0, v1 = (x + dv for x in profile.span("u"))  # span("u"): the v coordinates
        if u0 <= 0:
            raise ModelError(f"the HelicalSweep profile reaches the axis: it spans u {_mm(u0)} to {_mm(u1)}; draw it "
                             f"at u > 0 (u is the radius from the axis)", code="bad-feature-args", source=src)
        if v1 - v0 >= self.pitch / starts:
            raise ModelError(f"the HelicalSweep profile is {_mm(v1 - v0)} along the axis, at least the pitch per "
                             f"start ({_mm(self.pitch / starts)}): its turns would overlap; a smaller profile or a "
                             f"larger pitch", code="bad-feature-args", source=src)
        self.profile, self.hand, self.cut, self.starts = profile, hand, cut, starts
        self.span_u, self.span_v = (u0, u1), (v0, v1)  # mm, the profile as placed in its half-plane
        self._placement: Placement | None = None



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
    at_each = Placeable.at_each

    def __init__(self, sketch: Sketch | None = None, depth: float = 1.0):
        # through Extrude.__init__, so every field an Extrude has reaches Box and
        # Cylinder; the bare base (no sketch) is a 1mm square, for introspection
        super().__init__(sketch if sketch is not None else Sketch.rect(1 * mm, 1 * mm), depth * mm)

    def _set_placement(self, p: Placement, again: bool = False) -> "Placed":
        self._check_mutable()
        # a feature is placed once in build(); outside one (a feature its part forgot, `Part._reset`) it may be again;
        # `.at_each()` (`again`) adds its poses to the placement it has
        if not again and self.placement is not None and _recording.get() is not None:
            raise ModelError(
                f"{type(self).__name__} is already placed (at {self.placement.source}); place it once, with one "
                ".on() or .at()",
                path=self.path, code="bad-feature-args", source=p.source,
            )
        self.sketch = dataclasses.replace(self.sketch, placement=p)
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
        src = caller_source()
        size = (positive(dx, "Box dx", src), positive(dy, "Box dy", src), positive(dz, "Box dz", src))
        super().__init__(Sketch.rect(size[0] * mm, size[1] * mm), size[2])
        self.size = size


class Cylinder(Placed):
    """`Cylinder(r, h)` is `Extrude(Sketch.circle(r), h)` (spec §3.4).
    Faces: `side`, `top`/`bottom` (`end`/`start`)."""

    ROLES = ("side", "top", "bottom")
    ALIASES = {"top": ("end", None), "bottom": ("start", None)}

    def __init__(self, r: Quantity, h: Quantity):
        src = caller_source()
        r_mm, h_mm = positive(r, "Cylinder r", src), positive(h, "Cylinder h", src)
        super().__init__(Sketch.circle(r_mm * mm), h_mm)
        self.r, self.h = r_mm, h_mm


class _EdgeFeature(Feature):
    """A feature on edges picked by faces: every edge of `edges_of` (a face
    ref, a feature for all its faces, or a list of them, worked in one
    operation), or the edges shared by the two face refs in `edges_between`,
    either of which may be a tuple of faces: ((a, b), c) is where a or b
    meets c. Faces: `faces` (all new faces); `between(a, b)` is the new face
    that replaced the a|b edge."""

    ROLES = ("faces",)

    def __init__(self, edges_of: "Ref | Feature | list | None", edges_between: tuple[Ref, Ref] | None):
        super().__init__()
        if type(self) is _EdgeFeature:
            raise ModelError("_EdgeFeature is a base class; use Fillet or Chamfer", code="bad-feature-args",
                             source=self._source)
        if (edges_of is None) == (edges_between is None):
            raise ModelError(
                f"{type(self).__name__} needs exactly one of edges_of= or edges_between=", code="bad-feature-args",
                source=self._source,
            )
        if edges_between is not None and (not isinstance(edges_between, (tuple, list)) or len(edges_between) != 2):
            raise ModelError(f"{type(self).__name__} edges_between= is the two faces that share the edges, like "
                             f"(self.base.top, self.base.right), got {value_text(edges_between)}",
                             code="bad-feature-args", source=self._source)
        self.edges_of = None if edges_of is None else _face_list(self, edges_of, f"{type(self).__name__} edges_of=")
        self.edges_between = edges_between
        # each side of `edges_between`, as the faces it is
        self.sides = tuple(tuple(side) if isinstance(side, (tuple, list)) else (side,) for side in edges_between or ())
        if not all(self.sides):
            raise ModelError(f"{type(self).__name__} edges_between= has a side with no faces", code="bad-feature-args",
                             source=self._source)

    def between(self, a: Ref, b: Ref) -> Ref:
        return Ref(self, "face", (_face_ref(self, a), _face_ref(self, b)))

    def inputs(self) -> list[Ref]:
        refs = self.edges_of if self.edges_of is not None else [f for side in self.sides for f in side]
        return [r for ref in refs for r in refs_of_face(self, ref)]


class Fillet(_EdgeFeature):
    """Round edges: every edge of `edges_of` (a face, a feature for all its
    faces, or a list of them: rounded together, so their corners blend), or
    the edges shared by the two face refs in `edges_between`. Faces: `faces` (all new faces);
    `between(a, b)` is the rounded face that replaced the a|b edge.

    `continuity="G1"` (the default) is a rolling ball of radius `r`: a
    circular section, tangent to both faces, its curvature jumping from
    1/r to theirs (a highlight break on a glossy face). `continuity="G2"`
    keeps the rolling ball's spring lines but makes each section a curve
    whose curvature matches both faces where it meets them
    (curvature-continuous, `aicad.kernel.blends`): fuller in the middle,
    no jump. A G2 fillet goes round closed loops of edges (a cap's rim),
    ends on a flat third face (the face is rebuilt round its new end
    section), and meets other G2 rounds at a corner (the corner patch is
    tangent to each, not G2: OCCT-470; the `blend-corner` note gives its
    curvature jump, `aicad.kernel.blends`).

    A variable radius: `r=(r0, r1)` runs from `r0` at the start of each
    chain of edges to `r1` at its end, linearly; `r=[(0, r0), (0.5, r1),
    (1, r2)]` sets it at fractions along the chain (a smooth law through
    them). Which end of a chain is its start is OCCT's (`aicad inspect`
    shows the rounded faces): name one edge chain per Fillet when it
    matters. `r` reads as the smallest radius (callouts, retries).

    `heal=True` (the default; W4): where OCCT cannot round every edge of a
    G1 fillet of one radius, the edges it can round are rounded, each inside
    edge it cannot is rolled by aicad (the ball rolled over the faces beside
    it as extended, trimmed where they end: a sliver or a step under the
    radius is blended over), and an edge neither rounds is left sharp; the
    note `fillet-rolled` (info) names the rolled edges, the warning
    `fillet-sharp` the sharp ones. Only a fillet that rounds no edge fails.
    `heal=False` fails on any edge OCCT cannot round, naming it."""

    def __init__(self, r: "Quantity | tuple | list", edges_of: "Ref | Feature | list | None" = None,
                 edges_between: tuple[Ref, Ref] | None = None, continuity: str = "G1", heal: bool = True):
        super().__init__(edges_of, edges_between)
        if not isinstance(heal, bool):
            raise ModelError(f"Fillet heal is True or False, got {value_text(heal)}", code="bad-feature-args",
                             source=self._source)
        self.heal = heal
        law = _radius_law(r, self._source)  # ((t, r_mm), ...) from t 0 to 1, else None
        self.r = min(x for _, x in law) if law else positive(r, "Fillet r", self._source)
        self.radii = law if law and len({x for _, x in law}) > 1 else None  # None: one radius all along
        if continuity not in ("G1", "G2"):
            raise ModelError(f"Fillet continuity must be \"G1\" (a rolling ball) or \"G2\" (curvature-continuous), "
                             f"got {value_text(continuity)}", code="bad-feature-args", source=self._source)
        self.continuity = continuity


def _radius_law(r: object, source: str | None) -> tuple | None:
    """A `Fillet`'s variable radius as ((t, r_mm), ...), t from 0 to 1 along the chain: `(r0, r1)` is
    ((0, r0), (1, r1)); `[(t, r), ...]` as given (t rising from 0 to 1, at least two). None for one radius."""
    if isinstance(r, Quantity) or not isinstance(r, (tuple, list)):
        return None
    if len(r) == 2 and all(isinstance(x, Quantity) for x in r):
        points = [(0.0, r[0]), (1.0, r[1])]
    elif len(r) >= 2 and all(isinstance(p, (tuple, list)) and len(p) == 2 for p in r):
        points = list(r)
    else:
        raise ModelError(f"Fillet r is a radius, (r0, r1) (from the chain's start to its end), or [(t, r), ...] (t "
                         f"from 0 to 1 along the chain), got {value_text(r)}", code="bad-feature-args", source=source)
    law = []
    for t, x in points:
        if isinstance(t, bool) or not isinstance(t, (int, float)) or not 0 <= t <= 1:
            raise ModelError(f"Fillet r: each t is a plain number from 0 to 1 along the chain, got {value_text(t)}",
                             code="bad-feature-args", source=source)
        law.append((float(t), positive(x, "Fillet r", source)))
    ts = [t for t, _ in law]
    if ts[0] != 0 or ts[-1] != 1 or any(b <= a for a, b in zip(ts, ts[1:])):
        raise ModelError(f"Fillet r: the t of [(t, r), ...] rise from 0 to 1, got {[f'{t:g}' for t in ts]}",
                         code="bad-feature-args", source=source)
    return tuple(law)


class Chamfer(_EdgeFeature):
    """Bevel edges by `d` on both sides (an equal-distance chamfer): every
    edge of `edges_of` (a face, a feature, or a list of them), or the edges shared by the two face refs in
    `edges_between`. Faces: `faces` (all new faces); `between(a, b)` is the
    bevel that replaced the a|b edge. A countersink is a chamfer between a
    plate's face and a hole's wall: `Chamfer(d, edges_between=(plate.top,
    holes.wall))`. `wall` is every hole of that `Holes` feature, so this
    countersinks all of them: use one `Holes` per group of holes that should
    be treated alike."""

    def __init__(self, d: Quantity, edges_of: "Ref | Feature | list | None" = None,
                 edges_between: tuple[Ref, Ref] | None = None):
        super().__init__(edges_of, edges_between)
        self.d = positive(d, "Chamfer d", self._source)


class Shell(Feature):
    """Hollow the body inward by `thickness`, open at `openings`, a face or
    a list of them (a duct's two ends).
    Faces: `rim`; `inner(ref)` is the inner wall offset from `ref`."""

    ROLES = ("rim",)

    def __init__(self, openings: "Ref | list[Ref]", thickness: Quantity):
        super().__init__()
        self.openings = _face_list(self, openings, "Shell openings")
        self.thickness = positive(thickness, "Shell thickness", self._source)

    def inner(self, ref: Ref) -> Ref:
        return Ref(self, "inner", _face_ref(self, ref))

    def inputs(self) -> list[Ref]:
        return [r for ref in self.openings for r in refs_of_face(self, ref)]


class Split(Feature):
    """Split faces along a plane (spec §3.4, Fusion's Split Face): each
    face in `faces` (a face ref, a set ref such as `stock.side` splitting
    every face it names, a pattern's set role, or a list of them) is cut
    along the plane of `at` (a datum, a datum pattern's instance, an
    origin, or one planar face's nominal frame). The body's geometry is
    unchanged; only faces are added. Every face must be crossed by the
    plane, else `no-effect` naming each face it misses.

    Faces, named relative to the plane's n: `above` (the n side) and
    `below`, each every piece on that side; `above(ref)` and `below(ref)`
    the pieces of `ref`, which a non-convex or curved face can make
    several of. Each source tag keeps resolving, to all its pieces."""

    ROLES = ("below", "above")

    def __init__(self, faces: "Ref | list[Ref]", at: object):
        super().__init__()
        self.faces = _face_list(self, faces, "Split faces")
        self.at = _one_plane(self, at, "Split at")

    def __getattr__(self, name: str) -> Ref:
        if name in type(self).ROLES:
            return PieceRef(self, name)
        return super().__getattr__(name)

    def inputs(self) -> list:
        """The faces' refs (with the refs they are derived from) and the
        plane's: the timeline and encapsulation checks apply to them."""

        return _plane_inputs(self, self.faces, self.at, "Split at")


def _face_list(feature: Feature, faces: object, what: str) -> tuple:
    """`faces` (a face ref, a feature for every face it has, or a list of
    them) as a tuple of refs; anything else is `bad-feature-args`, `what`
    naming the argument (a port when the feature is named: `refs_of_face`)."""
    items = [WholeRef(f) if isinstance(f, Feature) and f._makes_body else f
             for f in (faces if isinstance(faces, list) else [faces])]
    if not items or not all(isinstance(f, (Ref, Port)) for f in items):
        raise ModelError(
            f"{what} must be a face reference like self.base.side[\"+u\"], or a list of them, got "
            f"{value_text(faces)}", path=feature.path, code="bad-feature-args", source=feature._source,
        )
    return tuple(items)


def _one_plane(feature: Feature, value: object, what: str):
    """The one frame ref `value` names (a datum, a datum pattern's instance,
    an origin, a face ref): a datum pattern or a list is `bad-feature-args`,
    `<what>= needs one plane; got 5 frames: use levels[i]`."""
    from aicad.core.datums import DatumPattern, frame_refs  # datums imports this module

    refs = frame_refs(value, what, feature)
    if len(refs) != 1:
        recording = _recording.get()
        path = recording.path if recording is not None else None
        if isinstance(value, DatumPattern):
            hint, path = f"use {value.name or 'the pattern'}[i]", value.path
        else:
            hint = "use one of them"
        raise ModelError(f"{what}= needs one plane; got {len(refs)} frames: {hint}", path=path,
                         code="bad-feature-args", source=feature._source)
    return refs[0]


def _plane_inputs(feature: Feature, faces: tuple, plane: object, what: str) -> list:
    """The inputs of a face tool: its faces' refs (with the refs they are
    derived from) and its plane's."""
    from aicad.core.datums import frame_refs  # datums imports this module

    out = [r for ref in faces for r in refs_of_face(feature, ref)]
    for ref in frame_refs(plane, what, feature):  # one frame, unless reassigned after recording
        out.extend(refs_of_face(feature, ref) if isinstance(ref, Ref) else [ref])
    return out


class Draft(Feature):
    """Tilt planar faces about a neutral plane (spec §3.4, Fusion's Draft):
    each face in `faces` (a face ref, a set ref, a pattern's set role, a
    split's pieces, or a list of them) turns about the line where its
    plane meets the plane of `neutral` (a datum, a datum pattern's
    instance, an origin, or one planar face), so that it stands `angle`
    from the neutral plane's normal (the pull direction). A positive angle
    moves the face into the material, more with distance from the neutral
    plane, on whichever side of it the face lies: the part narrows away
    from it. The face stands `angle` from the pull direction, leaning away
    from the neutral plane: the angle is set, not added to a lean it
    already has (M2 decision, 2026-09-29), so on a face already drafted or
    tapered a smaller angle moves it outward (it builds, with the warning
    `draft-reduces`), and its own angle is `no-effect`. Strictly between
    -90deg and 90deg; a pocket's walls need a negative angle for mould
    release. A face the neutral plane crosses and one parallel to it cannot
    be drafted. A curved face ruled along the pull (a spline outline's or
    an arc's extruded side) that OCCT cannot tilt is drafted as a ruled face
    between its rims' offsets (`aicad.kernel.ruled_draft`): the faces drafted
    together must run round a smooth loop, and a face it meets at a rim off
    the neutral plane must be a plane square to the pull.

    Faces: `faces`, every drafted face (each keeps its own tags too)."""

    ROLES = ("faces",)

    def __init__(self, faces: "Ref | list[Ref]", angle: Quantity, neutral: object):
        super().__init__()
        src = self._source
        self.face_refs = _face_list(self, faces, "Draft faces")
        tilt = float(require(angle, "angle", "Draft angle", src).value)
        if not -90 < tilt < 90:
            raise ModelError(f"Draft angle must be between -90deg and 90deg, got {tilt:g}deg",
                             code="bad-feature-args", source=src)
        self.angle = tilt  # degrees, from the pull direction; > 0 into the material
        self.neutral = _one_plane(self, neutral, "Draft neutral")

    def inputs(self) -> list:
        """The faces' refs (with the refs they are derived from) and the
        neutral plane's: the timeline and encapsulation checks apply to them."""
        return _plane_inputs(self, self.face_refs, self.neutral, "Draft neutral")


class Wrap(Feature):
    """Lay a flat sketch on a curved face and raise it `depth` off the face, or sink it (`cut=True`): text on a
    tire's sidewall, sipes across a tread block, a grip's pattern on a handle (freeform round two, 2026-10-28;
    `aicad.kernel.wrap`). The sketch's (x, y) are lengths along the face from the anchor `at` (lengths along it from
    the face's middle, (0, 0) by default): x along the face's u, y along its v, each by arc length. On a cylinder or a
    cone's band that is the face unrolled; on a doubly curved face lengths away from the anchor stretch, and the build
    says by how much (the `wrap-stretch` note). The sketch is drawn unplaced (on its own XY); a `Sketch.text` is laid
    glyph by glyph. `taper` leans the sides in by that angle from the face's normal (a mould's draft): the far
    outline is the sketch's inset by depth·tan(taper), as a drafted letter's is (`lettering.inset_wire`). `turn` turns
    the sketch about its origin first (counterclockwise seen from outside the face): text whose up should run against
    the face's v reads the right way up turned 180deg.

    Faces: `top` (a raised pattern's top, a sunk one's floor) and `side`. Refused: `onto` naming other than one face,
    a sketch or anchor off the face (`off-face`), a placed sketch."""

    ROLES = ("top", "side")

    def __init__(self, sketch: Sketch, onto: Ref, depth: Quantity, *, cut: bool = False,
                 at: tuple[Quantity, Quantity] = (0 * mm, 0 * mm), taper: Quantity = 0 * deg, turn: Quantity = 0 * deg):
        super().__init__()
        src = self._source
        if not isinstance(sketch, Sketch):
            raise ModelError(f"Wrap needs a Sketch, got {value_text(sketch)}", code="bad-feature-args", source=src)
        if sketch.placement is not None:
            raise ModelError("Wrap lays its sketch by lengths along the face from `at`: draw it unplaced (no .at() or "
                             ".on())", code="bad-feature-args", source=src)
        self.sketch = sketch
        self.onto = onto
        self.depth = positive(depth, "Wrap depth", src)
        self.cut = bool(cut)
        if not isinstance(at, tuple) or len(at) != 2:
            raise ModelError(f"Wrap at must be (x, y) lengths, got {value_text(at)}", code="bad-feature-args",
                             source=src)
        self.at = tuple(to_mm(a, "Wrap at", src) for a in at)
        self.taper = float(require(taper, "angle", "Wrap taper", src).value)
        self.turn = float(require(turn, "angle", "Wrap turn", src).value)
        if not 0 <= self.taper < 45:
            raise ModelError(f"Wrap taper must be from 0deg up to 45deg, got {self.taper:g}deg",
                             code="bad-feature-args", source=src)

    def inputs(self) -> list[Ref]:
        return refs_of_face(self, self.onto)
