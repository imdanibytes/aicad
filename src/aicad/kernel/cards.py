"""Card rules run in the build (M2e spec section 3): `run_follows` measures every `follows()` record's
rules on the evaluated tree and turns each into a `follows-rule` check; `KernelMeasure` is the `Measure` a rule reads
geometry through.

`KernelMeasure` takes each value from the measure engine (`measure_expr._Evaluator`, whose module docstring defines
what each measurement means) on the bound role's path (`str()` of what `follows()` bound), and returns it as
`Quantity`s, in world coordinates as placed. Anything the engine cannot measure, or a role left unbound, is
`CardError("not-measurable")` with the engine's message.

A rule's result is a `CheckResult` named `"<card> <label>: <rule sentence>"`, on the path of the part that called
`follows()`, sourced at that call, with code `follows-rule` whether it passed or failed. A failed rule's message is
`<rule sentence>: measured <m>, expected <e> (<rule source>)`. A rule whose optional role is unbound is skipped. A rule
that raises an `AicadError` (`not-measurable`, say) fails with that error's code and `<rule sentence>: <its message>`,
`(<rule source>)` added when the card's own code raised it (not the measuring) or it is `bad-card`, and the other rules
still run. A role the spec does not have, asked of `KernelMeasure` (a misspelt or non-string role) or named in a rule's
`needs`, is the card's bug: `bad-card`, that rule only. Any other exception raised in the card's rule (a card is
data-like code, and its bug is not the build's) fails that rule with `bad-card`: `<rule sentence>: the card's rule
raised <type>: <text> (<rule source>)`. One raised in measuring (`aicad.kernel`, an aicad bug) goes to `on_error`, as
`run_checks` does."""
import math
import os
from collections.abc import Callable
from contextlib import contextmanager

from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
from OCP.BRepClass3d import BRepClass3d_SolidClassifier
from OCP.GeomAbs import GeomAbs_Cone, GeomAbs_Cylinder, GeomAbs_Line, GeomAbs_Plane
from aicad.kernel.occt_errors import OCCT_ERRORS
from OCP.TopAbs import TopAbs_IN, TopAbs_ON
from OCP.gp import gp_Pnt

from aicad.cards import CardError, Outcome, Spec
from aicad.checks import FAIL, PASS, CheckResult
from aicad.core.datums import Datum, DatumRef
from aicad.core.features import Hole, Holes
from aicad.core.graph import Feature, FeatureInstance, Ref
from aicad.core.part import Part, Port, _stage
from aicad.core.part_class import Follows
from aicad.core.units import _UNIT, Quantity
from aicad.diagnostics import INTERNAL
from aicad.errors import AicadError, _text
from aicad.kernel.evaluate import Built, drilled_frames
from aicad.kernel.frames import Frame
from aicad.kernel.faces import area as face_area, centroid, edges_of, faces_of, is_planar, plane_normal
from aicad.kernel.lint_common import _basis, tight_bounds, _to_local
from aicad.core.vec import cross as _cross
from aicad.kernel.measure import OnError, _KernelFailure, _own_message, _solutions, _walk, aicad_errors_only
from aicad.kernel.measure_expr import (
    AmbiguousMeasure, _dot, _Evaluator, _planes, _surface_text, _surface_type, _vector_text,
)
from aicad.measure_parse import SOFT_PROPERTIES, PathExpr, Prop, parse
from aicad.process import process_of
from aicad.profile import Profile

CODE = "follows-rule"
_KERNEL = os.path.join(os.path.dirname(os.path.realpath(__file__)), "")  # aicad.kernel's directory
ON_FACE = 1e-6  # mm: a point this close to a face set is inside it
_DIM = {unit: dim for dim, unit in _UNIT.items()}


def _bound(path: str):
    """A bound role's path parsed as a path: a bound thing's str() is always one, so a trailing soft property (L1:
    a port or datum named `axis`) is its name, not the property."""
    node = parse(path)
    if isinstance(node, Prop) and node.name in SOFT_PROPERTIES:
        return PathExpr(f"{node.path.text}.{node.name}", node.path.column)
    return node


def not_measurable(message: str) -> CardError:
    return CardError(message, code="not-measurable")


@contextmanager
def _measuring(what: str):
    """Turn what the measure engine raises into `not-measurable`: its own errors (an aicad bug's code re-raised)
    and a kernel failure."""
    try:
        yield
    except CardError:
        raise
    except AicadError as err:
        if err.code in INTERNAL:
            raise
        raise not_measurable(str(err)) from err
    except (_KernelFailure, *OCCT_ERRORS) as err:
        raise not_measurable(f"the kernel failed to measure {what} ({err})") from err


def _quantity(plain: dict) -> Quantity:
    """A `{"value", "unit"}` from the measure engine as a `Quantity`."""
    dim = _DIM.get(plain["unit"])
    if dim is None:  # a compound's unit (`g*mm3/s2`) has no card value
        raise not_measurable(f"the measure came out in {plain['unit']}, a unit no card value has")
    return Quantity(plain["value"], dim)


def _point(values) -> tuple[Quantity, Quantity, Quantity]:
    return tuple(Quantity(round(v, 9) + 0.0, "length") for v in values)


class KernelMeasure:
    """The `Measure` (`aicad.cards.Measure`) of one `follows()` record on an evaluated tree: `built` is the root's
    `Built`, so a role's full path resolves."""

    def __init__(self, built: Built, profile: Profile, follows: Follows):
        self.built, self.profile, self.follows = built, profile, follows
        self._evaluator = _Evaluator(built, profile)
        self._classifiers = {}  # role -> its body's solid classifier (`in_body`)

    # roles

    def _role(self, role) -> str:
        """`role`, when it is one of the spec's role names; else the card's own bug, `bad-card` (a misspelt role must
        never read as the user's missing binding, nor `bound()` as a silent False)."""
        names = [r.name for r in self.follows.spec.roles]
        if not isinstance(role, str) or role not in names:
            raise CardError(f"{self.follows.spec}: the card's rule asks for role {role!r}, which the spec does "
                            f"not have (roles: {', '.join(names)})", code="bad-card")
        return role

    def bound(self, role: str) -> bool:
        return self._role(role) in self.follows.roles

    def kind(self, role: str) -> str:
        """What `role` was bound to, as `follows()` judged it: `"face"` (a face ref or a face port),
        `"pattern"` (a `Holes` feature, one hole of it, or a hole-pattern port), `"feature"` (any other feature or
        feature instance) or `"part"`."""
        self.path(role)  # unbound: not-measurable
        value = self.follows.roles[role]
        if self._pattern(role) is not None:
            return "pattern"
        if isinstance(value, Part):
            return "part"
        if isinstance(value, (Feature, FeatureInstance)):
            return "feature"
        return "face"  # a face ref or a face port: what follows() lets through

    def path(self, role: str) -> str:
        if not self.bound(role):
            raise not_measurable(f"{self.follows.spec}: role '{role}' is not bound, so it cannot be measured")
        return str(self.follows.roles[role])

    def _value(self, text: str, what: str):
        with _measuring(what):
            value, _ = self._evaluator.expr(parse(text))
        return value

    def _target(self, path: str):
        node = _bound(path)
        if not isinstance(node, PathExpr):  # str() of a bound thing is always a path
            raise not_measurable(f"{path} is not a path")
        return self._evaluator.target(node)

    # measurements

    def extent(self, role: str, seen_from: str | None = None) -> tuple[Quantity, Quantity]:
        """A planar face set's two in-plane extents, larger first: the sides of the smallest-area rectangle in the
        faces' one plane that holds their outline (`_in_plane_extent`), however the face is turned or tilted. Faces
        that are not planar, or not all in one plane, are `not-measurable`.

        With `seen_from`, another role, a planar face set: `role`'s faces of any kind (a feature role:
        the faces it contributes, an opening's walls) seen square to that face's plane, the same rectangle round
        their projection onto it."""
        path = self.path(role)
        if seen_from is not None:
            n = self._plane_of(seen_from)
            with _measuring(path):
                target = self._faces_target(role)
                sizes = _in_plane_extent(target.faces, target.shape, n)
            return tuple(Quantity(round(v, 9) + 0.0, "length") for v in sizes)
        with _measuring(path):
            target = self._target(path)
            if target.part is not None or target.frame is not None or not all(
                    _surface_type(f) == GeomAbs_Plane for f in target.faces):
                raise not_measurable(f"{path} is {_surface_text(target)}, not a planar face set, so it has no "
                                     f"extent in its plane")
            n = _one_plane(target.faces, path)
            sizes = _in_plane_extent(target.faces, target.shape, n)
        return tuple(Quantity(round(v, 9) + 0.0, "length") for v in sizes)

    def extent_axes(self, role: str, seen_from: str | None = None) -> tuple[tuple, tuple]:
        """The directions of `extent`'s two sides: `(long_dir, short_dir)`, unit vectors in world
        coordinates along the larger and the smaller extent of the same smallest rectangle, each up to its sign
        (a square's first is the first side found). `seen_from` as for `extent`."""
        path = self.path(role)
        if seen_from is not None:
            n = self._plane_of(seen_from)
            with _measuring(path):
                target = self._faces_target(role)
                _, axes = _in_plane_rectangle(target.faces, target.shape, n)
        else:
            n = self._plane_of(role)
            with _measuring(path):
                target = self._target(path)
                _, axes = _in_plane_rectangle(target.faces, target.shape, n)
        return tuple(tuple(round(c, 12) + 0.0 for c in d) for d in axes)

    def silhouette(self, role: str) -> tuple[Quantity, Quantity]:
        """The two extents, larger first, of the whole body of the part a planar face set belongs to, seen square
        to the face: the smallest-area rectangle in the face's plane round the body's projection onto
        it. A wall plate's outline is its silhouette seen from its front face, which a bevelled or rounded front
        edge leaves smaller than the plate."""
        path = self.path(role)
        n = self._plane_of(role)
        with _measuring(path):
            body = self._part_of(role).body
            if body is None:
                raise not_measurable(f"{path} belongs to a part with no body, so it has no silhouette")
            sizes = _in_plane_extent(faces_of(body.shape), body.shape, n)
        return tuple(Quantity(round(v, 9) + 0.0, "length") for v in sizes)

    def countersinks(self, role: str) -> list[dict | None]:
        """For each hole of a hole-pattern role, in `points` order: the cone its wall opens into,
        coaxial with the wall and meeting it (a countersink, a `Chamfer` on the hole's edge or a tapered cut alike),
        as `{"angle": its included angle, "diameter": its widest, "mouth": the centre of its widest circle}`; of
        several such cones (a hole countersunk on both sides), the one whose mouth is nearest the face the hole is
        drilled through; None where no cone meets the wall (a plain hole, or a counterbore's flat floor)."""
        path = self.path(role)
        found = self._pattern(role)
        if found is None:
            raise not_measurable(f"{path} is not a hole pattern, so it has no countersinks")
        out = []
        with _measuring(path):
            owner = self.built.owner_of(Ref(found[0], "wall"))
            if owner.body is None:
                raise not_measurable(f"{path} was not drilled")
            cones = [key.face for key in owner.body.table.faces if _surface_type(key.face) == GeomAbs_Cone]
            planes = {}
            for (name, hole), face in zip(self._holes(role), self._hole_faces(role)):
                if id(face) not in planes:  # each instance's face once
                    planes[id(face)] = self._plane(face)
                origin, n = planes[id(face)]
                axis = _axis(hole.faces, name)
                walls = [f for f in hole.faces if _surface_type(f) == GeomAbs_Cylinder]
                seats = [_cone(f) for f in cones if _coaxial(f, axis) and _touches(f, walls)]
                if not seats:
                    out.append(None)
                    continue
                angle, diameter, mouth = min(seats, key=lambda seat: abs(sum(
                    (a - b) * c for a, b, c in zip(seat[2], origin, n))))
                out.append({"angle": Quantity(round(angle, 9) + 0.0, "angle"),
                            "diameter": Quantity(round(diameter, 9) + 0.0, "length"), "mouth": _point(mouth)})
        return out

    def span(self, role: str, axis: tuple) -> tuple[Quantity, Quantity]:
        """The least and the greatest position, along the world direction `axis` (three numbers, made a unit
        vector), of a role's faces (a face role's; a feature role's contribution, as `bbox()` reads it) or of a
        part role's placed body: the tight bounds (`BRepBndLib.AddOptimal`) of the shape in a frame
        whose z is `axis`, so a screw's tip or a bevel's top is found however the part is turned. Exact for planes,
        cylinders and cones; on a freeform surface the bound can be slightly loose. A hole-pattern role (a `Holes`,
        one hole of it, or a port of either) spans its holes' faces.
        `dot(point, axis)` of a point on a plane gives that plane's position on the same line."""
        path = self.path(role)
        n = _direction(axis, "span")
        if self._pattern(role) is not None:  # a hole pattern's walls (a port of one has no faces)
            with _measuring(path):
                frame = _to_local(n, _basis(n)[0])
                bounds = [tight_bounds(f, frame) for _, hole in self._holes(role) for f in hole.faces]
                if not bounds:
                    raise not_measurable(f"{path} has no hole wall left, so it has no span")
            lo, hi = min(b[2] for b in bounds), max(b[5] for b in bounds)
            return Quantity(round(lo, 9) + 0.0, "length"), Quantity(round(hi, 9) + 0.0, "length")
        with _measuring(path):
            target = self._evaluator.target(_bound(path), whole=True)
            if target.shape is None:
                raise not_measurable(f"{path} is {target.what}, not faces or a body: it has no span")
            lo_hi = tight_bounds(target.shape, _to_local(n, _basis(n)[0]))
        return Quantity(round(lo_hi[2], 9) + 0.0, "length"), Quantity(round(lo_hi[5], 9) + 0.0, "length")

    def _body(self, role: str):
        """The placed body shape of a part role, or of the part a face role's face belongs to."""
        path = self.path(role)
        value = self.follows.roles[role]
        if isinstance(value, Part):
            target = self._evaluator.target(_bound(path), whole=True)
            if target.shape is None:
                raise not_measurable(f"{path} has no body")
            return target.shape
        body = self._part_of(role).body
        if body is None:
            raise not_measurable(f"{path} belongs to a part with no body")
        return body.shape

    def body_span(self, role: str, axis: tuple) -> tuple[Quantity, Quantity]:
        """The least and the greatest position along the world direction `axis` (made a unit vector) of the whole
        body of the part a face role belongs to (or of a part role's body), as placed: a bin's height
        is `body_span(footprint, up)`'s two ends apart, however it is turned. Tight bounds, as `span`."""
        path = self.path(role)
        n = _direction(axis, "body_span")
        with _measuring(path):
            lo_hi = tight_bounds(self._body(role), _to_local(n, _basis(n)[0]))
        return Quantity(round(lo_hi[2], 9) + 0.0, "length"), Quantity(round(lo_hi[5], 9) + 0.0, "length")

    def in_body(self, role: str, point: tuple[Quantity, Quantity, Quantity]) -> bool:
        """Whether the world `point` lies in the solid body of the part a face role belongs to (or of a part role),
        as placed, on its surface included (within `ON_FACE`): probing a section where no face is
        bound, a Gridfinity bin's feet or a baseplate's sockets."""
        path = self.path(role)
        if len(point) != 3 or not all(isinstance(q, Quantity) and q.dim == "length" for q in point):
            raise CardError(f"in_body() takes a point of three lengths, got {_text(point)}", code="bad-card")
        with _measuring(path):
            if role not in self._classifiers:  # one classifier per role, reused: a rule probes many points
                self._classifiers[role] = BRepClass3d_SolidClassifier(self._body(role))
            classifier = self._classifiers[role]
            classifier.Perform(gp_Pnt(*(q.value for q in point)), ON_FACE)
            return classifier.State() in (TopAbs_IN, TopAbs_ON)

    def axis(self, role: str) -> tuple:
        """The direction (a world unit vector, up to its sign) of the axis of a role's cylindrical faces, or of a
        hole pattern's holes: the cylinders' own axis, exact however the part is turned. Faces
        with no cylinder, or cylinders whose axes are not parallel (within 1e-9 as a cosine), are `not-measurable`."""
        path = self.path(role)
        with _measuring(path):
            if self._pattern(role) is not None:
                axes = [(name, _axis(hole.faces, name)[1]) for name, hole in self._holes(role)]
            else:
                target = self._faces_target(role)
                axes = [(path, _axis([f], path)[1]) for f in target.faces if _surface_type(f) == GeomAbs_Cylinder]
            if not axes:
                raise not_measurable(f"{path} has no round face (a cylinder), so it has no axis")
            d = axes[0][1]
            for name, other in axes[1:]:
                if abs(abs(sum(a * b for a, b in zip(d, other))) - 1) > 1e-9:
                    raise not_measurable(f"{path} has round faces on different axes ({_vector_text(d)} and "
                                         f"{_vector_text(other)}), so it has no one axis")
        return tuple(round(c, 12) + 0.0 for c in d)

    def flat_axes(self, role: str) -> tuple[tuple, ...]:
        """A part role's body's own axes from its flat faces: the planar faces grouped by direction
        (parallel, either way round, within 1e-9 as a cosine), each group's area summed; `n1` the largest group's
        normal, `n2` the next's made square to `n1`, and `n1 x n2`: a box's three axes, a board's thickness, then (as
        its faces' areas go) its width or length, however it is turned or its ends are cut. A body with one group
        (a disc) gives `(n1,)`; none, `not-measurable`. An oblique second set (a steeply tapered leg's sloping
        edges outweighing its square ones) skews `n2`, and the width read along it."""
        path = self.path(role)
        if not isinstance(self.follows.roles[role], Part):
            raise not_measurable(f"{path} is not a part, so it has no body to take flat axes of")
        with _measuring(path):
            target = self._evaluator.target(_bound(path), whole=True)
            if target.shape is None:
                raise not_measurable(f"{path} has no body, so it has no flat axes")
            groups: list[list] = []  # [normal, summed area]
            for face in faces_of(target.shape):
                if not is_planar(face):
                    continue
                n = plane_normal(face)
                for group in groups:
                    if abs(abs(_dot(group[0], n)) - 1) <= 1e-9:
                        group[1] += face_area(face)
                        break
                else:
                    groups.append([n, face_area(face)])
            if not groups:
                raise not_measurable(f"{path} has no flat face, so it has no flat axes")
            groups.sort(key=lambda g: -g[1])
            n1 = groups[0][0]
            if len(groups) == 1:
                return (_unit(n1),)
            d = groups[1][0]
            n2 = _unit(tuple(c - _dot(d, n1) * a for c, a in zip(d, n1)))
            return _unit(n1), n2, _unit(_cross(n1, n2))

    def _plane_of(self, role: str) -> tuple:
        """The unit normal of a planar face set role all in one plane, else `not-measurable`."""
        path = self.path(role)
        with _measuring(path):
            target = self._target(path)
            if target.part is not None or target.frame is not None or not target.faces or not all(
                    _surface_type(f) == GeomAbs_Plane for f in target.faces):
                raise not_measurable(f"{path} is {_surface_text(target)}, not a planar face set, so nothing can be "
                                     f"seen square to it")
            return _one_plane(target.faces, path)

    def _faces_target(self, role: str):
        """A role's faces: a face set's, or a feature's (or one instance's) contribution, as `bbox()` reads it."""
        path = self.path(role)
        target = self._evaluator.target(_bound(path), whole=True)
        if not target.faces and target.part is None and target.frame is None and target.shape is not None:
            target.faces = faces_of(target.shape)
        if not target.faces:
            raise not_measurable(f"{path} is {target.what}, not faces: it has no extent")
        return target

    def _part_of(self, role: str) -> Built:
        """The evaluated part a face role's face belongs to."""
        value = self.follows.roles[role]
        if isinstance(value, Port):
            value = value.ref
        if not isinstance(value, Ref):
            raise not_measurable(f"{self.path(role)} is not a face of a part")
        return self.built.owner_of(value)

    def bbox(self, role: str) -> dict:
        path = self.path(role)
        box = self._value(f"bbox({path})", path)
        return {key: tuple(_quantity(q) for q in values) for key, values in box.items()}

    def area(self, role: str) -> Quantity:
        path = self.path(role)
        return _quantity(self._value(f"area({path})", path))

    def normal(self, role: str) -> tuple[float, float, float]:
        path = self.path(role)
        return tuple(self._value(f"{path}.normal", path))

    def center(self, role: str) -> tuple[Quantity, Quantity, Quantity]:
        path = self.path(role)
        return tuple(_quantity(q) for q in self._value(f"{path}.center", path))

    def diameter(self, role: str) -> Quantity:
        """A face set's diameter (the measure engine's `.diameter`), or a hole pattern's: its holes' walls, all of
        one diameter (within 1e-6mm), else `not-measurable` naming them."""
        path = self.path(role)
        if self._pattern(role) is None:
            return _quantity(self._value(f"{path}.diameter", path))
        radii = []
        with _measuring(path):
            for name, hole in self._holes(role):
                radii += [(name, r) for r in _radii(hole.faces)]
        if not radii:
            raise not_measurable(f"{path} has no round hole wall left, so it has no diameter")
        if max(r for _, r in radii) - min(r for _, r in radii) > 1e-6:
            shown = ", ".join(sorted({f"{2 * r:g}mm" for _, r in radii}))
            raise not_measurable(f"{path} has holes of different diameters ({shown})")
        return Quantity(round(2 * radii[0][1], 9) + 0.0, "length")

    def process(self, role: str) -> str:
        path = self.path(role)
        value = self.follows.roles[role]
        if isinstance(value, Port):
            value = value.ref
        if isinstance(value, FeatureInstance):
            value = value.feature
        with _measuring(path):
            owner = value if isinstance(value, Part) else value.owner if isinstance(value, Feature) else None
            if owner is None:
                owner = self._part_of(role).part
            return process_of(owner, self.profile).value

    def round_wall(self, role: str) -> tuple[Quantity, tuple[Quantity, Quantity, Quantity]]:
        path = self.path(role)
        with _measuring(path):
            if self._pattern(role) is not None:
                faces = [f for _, hole in self._holes(role) for f in hole.faces]
            else:
                faces = list(self._faces_target(role).faces)
            round_faces = [f for f in faces if _surface_type(f) == GeomAbs_Cylinder]
            if not round_faces:
                raise not_measurable(f"{path} has no round wall, so it has no round part")
            point, d = _axis(round_faces[:1], path)
            radii = _radii(round_faces)
            for f in round_faces[1:]:
                if not _coaxial_line(f, (point, d)):
                    raise not_measurable(f"{path}'s round faces lie on different axes (a slot's ends): not one round "
                                         "part")
            if max(radii) - min(radii) > 1e-6:
                raise not_measurable(f"{path}'s round faces have different radii")
        return Quantity(round(2 * radii[0], 9) + 0.0, "length"), _point(point)

    def distance(self, a: str, b: str) -> Quantity:
        pa, pb = self.path(a), self.path(b)
        return _quantity(self._value(f"distance({pa}, {pb})", f"the distance from {pa} to {pb}"))

    def angle(self, a: str, b: str) -> Quantity:
        pa, pb = self.path(a), self.path(b)
        return _quantity(self._value(f"angle({pa}, {pb})", f"the angle between {pa} and {pb}"))

    def points(self, role: str) -> list[tuple[Quantity, Quantity, Quantity]]:
        """Each hole's centre where its axis pierces the face it is drilled through: the axis of its wall (the
        measure engine's hole target, `flange.bolts[0]`) meeting the plane of that face, as built and placed. A
        whole `Holes` pattern gives every instance's holes, instance by instance, each in `at` order."""
        path = self.path(role)
        if self._pattern(role) is None:
            raise not_measurable(f"{path} is not a hole pattern, so it has no hole centres")
        points = []
        with _measuring(path):
            planes = {}
            for (name, hole), face in zip(self._holes(role), self._hole_faces(role)):
                if id(face) not in planes:  # each instance's face once
                    planes[id(face)] = self._plane(face)
                origin, n = planes[id(face)]
                points.append(_point(_pierce(_axis(hole.faces, name), origin, n, name)))
        return points

    def _pattern(self, role: str) -> tuple[Holes, list] | None:
        """`(the Holes feature, its instance indices)` a role is bound to (a `Holes`, one instance of a pattern
        of them, or a hole-pattern port of either; `[None]` for an unpatterned one), or None when it is no hole
        pattern."""
        value = self.follows.roles[role] if self.bound(role) else None
        if isinstance(value, Port):
            value = value.ref  # a hole-pattern port: its Holes
        if isinstance(value, FeatureInstance) and isinstance(value.feature, Holes):
            return value.feature, [value.index]
        if isinstance(value, Holes):
            return value, list(range(value.pattern_count)) if value.pattern else [None]
        return None

    def _holes(self, role: str):
        """`(name, the measure engine's hole target)` of each hole of a hole-pattern role, instance by instance,
        each in `at` order."""
        feature, indices = self._pattern(role)
        for index in indices:
            for number in range(len(feature.at)):
                name = f"{feature.path}[{number}]" if index is None else f"{feature.path}[{index}] hole {number}"
                yield name, self._evaluator._hole_target(name, Hole(feature, number), None, index=index)

    def _hole_faces(self, role: str):
        """The face each hole of `_holes(role)` is drilled through, in the same order; for a datum (D1:
        `Holes.through(<a datum>)`, no face) the frame it was drilled on, placed."""
        feature, indices = self._pattern(role)
        for index in indices:
            face = feature.faces[0 if index is None else index] if feature.faces else None
            if face is None or isinstance(face, (Datum, DatumRef)):  # None: a drill() on a face no tag names alone
                owner = self.built.owner_of(feature.wall)
                face = drilled_frames(owner, feature)[0 if index is None else index]
                face = face if owner.placement is None else face.transformed(owner.placement)
            for _ in feature.at:
                yield face

    def _plane(self, face: "Ref | Frame") -> tuple[tuple, tuple]:
        """`(a point, the normal)` of the planar face `face` resolves to, placed (a drilled datum's frame: its own)."""
        if isinstance(face, Frame):
            return face.origin, face.n
        faces = [key.face for key in self.built.faces(face)]
        if not faces:
            raise not_measurable(f"{face} has no face to drill through")
        return centroid(faces[0]), _planes(faces, str(face))

    def inside(self, face_role: str, point: tuple[Quantity, Quantity, Quantity]) -> bool:
        """Whether `point` lies on the face set (within `ON_FACE`): in a hole of it, or off its plane, is not."""
        path = self.path(face_role)
        if len(point) != 3 or not all(isinstance(q, Quantity) and q.dim == "length" for q in point):
            raise CardError(f"inside() takes a point of three lengths, got {_text(point)}", code="bad-card")
        with _measuring(path):
            target = self._target(path)
            if not target.faces:
                raise not_measurable(f"{path} is {target.what}, not a face set: a point cannot be inside it")
            vertex = BRepBuilderAPI_MakeVertex(gp_Pnt(*(q.value for q in point))).Vertex()
            distance, _ = _solutions(target.shape, vertex)
        return distance < ON_FACE


def _direction(axis, what: str) -> tuple:
    """`axis` (three numbers) as a unit vector, else `bad-card` naming the method `what`."""
    if len(axis) != 3 or not all(isinstance(c, (int, float)) and not isinstance(c, bool) for c in axis):
        raise CardError(f"{what}() takes a direction of three numbers, got {_text(axis)}", code="bad-card")
    length = math.sqrt(sum(c * c for c in axis))
    if length < 1e-12:
        raise CardError(f"{what}() takes a non-zero direction", code="bad-card")
    return tuple(c / length for c in axis)


def _unit(v) -> tuple:
    length = math.sqrt(sum(c * c for c in v))
    return tuple(round(c / length, 12) + 0.0 for c in v)


def _radii(faces: list) -> list[float]:
    """The radius of each cylinder of a hole's wall."""
    return [BRepAdaptor_Surface(f).Cylinder().Radius() for f in faces if _surface_type(f) == GeomAbs_Cylinder]


def _axis(faces: list, name: str) -> tuple[tuple, tuple]:
    """`(a point, the direction)` of the axis of a hole's wall: its first cylinder."""
    for face in faces:
        if _surface_type(face) == GeomAbs_Cylinder:
            axis = BRepAdaptor_Surface(face).Cylinder().Axis()
            p, d = axis.Location(), axis.Direction()
            return (p.X(), p.Y(), p.Z()), (d.X(), d.Y(), d.Z())
    raise not_measurable(f"{name} has no round wall left, so it has no axis")


def _coaxial_line(face, axis: tuple[tuple, tuple]) -> bool:
    """Whether the cylinder `face` turns about the line `axis` (`(a point, a unit direction)`): parallel to it and
    its location within 1e-6mm of it."""
    (p, d) = axis
    cyl_axis = BRepAdaptor_Surface(face).Cylinder().Axis()
    loc, cd = cyl_axis.Location(), cyl_axis.Direction()
    if abs(abs(cd.X() * d[0] + cd.Y() * d[1] + cd.Z() * d[2]) - 1) > 1e-9:
        return False
    off = (loc.X() - p[0], loc.Y() - p[1], loc.Z() - p[2])
    along = sum(a * b for a, b in zip(off, d))
    return math.dist(off, tuple(along * c for c in d)) <= 1e-6


_SEAT = 1e-4  # mm: a cone this close to a hole's wall meets it (they share an edge)


def _coaxial(face, axis: tuple[tuple, tuple]) -> bool:
    """Whether the cone `face` turns about the line `axis` (`(a point, a unit direction)`)."""
    (p, d) = axis
    cone_axis = BRepAdaptor_Surface(face).Cone().Axis()
    loc, cd = cone_axis.Location(), cone_axis.Direction()
    if abs(abs(cd.X() * d[0] + cd.Y() * d[1] + cd.Z() * d[2]) - 1) > 1e-9:
        return False
    off = (loc.X() - p[0], loc.Y() - p[1], loc.Z() - p[2])
    along = sum(a * b for a, b in zip(off, d))
    return math.dist(off, tuple(along * c for c in d)) <= _SEAT


def _touches(face, walls: list) -> bool:
    """Whether `face` meets any of the hole's wall faces."""
    return any(_solutions(face, wall)[0] <= _SEAT for wall in walls)


def _cone(face) -> tuple[float, float, tuple]:
    """`(the included angle in degrees, the widest diameter, the centre of the widest circle)` of a cone face."""
    surface = BRepAdaptor_Surface(face)
    cone = surface.Cone()
    semi, r0 = cone.SemiAngle(), cone.RefRadius()
    loc, d = cone.Axis().Location(), cone.Axis().Direction()
    v = max((surface.FirstVParameter(), surface.LastVParameter()), key=lambda t: abs(r0 + t * math.sin(semi)))
    k = v * math.cos(semi)
    centre = (loc.X() + k * d.X(), loc.Y() + k * d.Y(), loc.Z() + k * d.Z())
    return math.degrees(2 * abs(semi)), 2 * abs(r0 + v * math.sin(semi)), centre


def _pierce(axis: tuple[tuple, tuple], origin: tuple, n: tuple, name: str) -> tuple:
    """Where `axis` meets the plane through `origin` with normal `n`."""
    (p, d) = axis
    along = sum(a * b for a, b in zip(d, n))
    if abs(along) < 1e-9:
        raise not_measurable(f"the axis of {name} lies along the face it is drilled through")
    t = sum((o - q) * c for o, q, c in zip(origin, p, n)) / along
    return tuple(q + t * c for q, c in zip(p, d))


# --- a planar face set's extent in its own plane -------------------------------------------------------------------

_ARC_SAMPLES = 64  # points along each curved edge, for choosing the rectangle's direction only


def _one_plane(faces: list, path: str) -> tuple:
    """The normal of the one plane every face of `faces` (all planar) lies in: one outward normal (`_planes`), and
    each face's offset along it agreeing within `ON_FACE`. Otherwise `not-measurable`."""
    try:
        n = _planes(faces, path)
    except AmbiguousMeasure as err:
        raise not_measurable(f"{err}, so it is not one plane and has no extent in its plane") from err
    offsets = [_dot(_plane_point(f), n) for f in faces]
    if max(offsets) - min(offsets) > ON_FACE:
        shown = ", ".join(f"{o:g}mm" for o in sorted({round(o, 6) for o in offsets}))
        raise not_measurable(f"{path} has parallel faces in different planes ({shown} along {_vector_text(n)}), "
                             f"so it has no extent in one plane")
    return n


def _plane_point(face) -> tuple:
    p = BRepAdaptor_Surface(face).Plane().Location()
    return p.X(), p.Y(), p.Z()


def _outline(faces: list) -> list[tuple]:
    """Points on every edge of `faces`: a straight edge's two ends, a curved edge's `_ARC_SAMPLES + 1` points."""
    points = []
    for face in faces:
        for edge in edges_of(face):
            curve = BRepAdaptor_Curve(edge)
            t0, t1 = curve.FirstParameter(), curve.LastParameter()
            count = 1 if curve.GetType() == GeomAbs_Line else _ARC_SAMPLES
            for i in range(count + 1):
                p = curve.Value(t0 + (t1 - t0) * i / count)
                points.append((p.X(), p.Y(), p.Z()))
    return points


def _hull(points: list[tuple]) -> list[tuple]:
    """The convex hull of 2D `points`, counter-clockwise (Andrew's monotone chain)."""
    points = sorted(set(points))
    if len(points) < 3:
        return points

    def turn(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lower, upper = [], []
    for p in points:
        while len(lower) >= 2 and turn(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    for p in reversed(points):
        while len(upper) >= 2 and turn(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]


def _in_plane_extent(faces: list, shape, n: tuple) -> tuple[float, float]:
    """The two sides (mm), larger first, of the smallest-area rectangle in the plane with normal `n` that holds
    `faces` (`_in_plane_rectangle`)."""
    return _in_plane_rectangle(faces, shape, n)[0]


def _in_plane_rectangle(faces: list, shape, n: tuple) -> tuple[tuple[float, float], tuple[tuple, tuple]]:
    """`((long, short), (long_dir, short_dir))`: the two sides (mm), larger first, of the smallest-area rectangle in
    the plane with normal `n` that holds `faces`, and the unit world directions of those sides (each up to its sign;
    a square's first is its first side found). The direction comes from the outline's convex hull in the plane's
    (u, v): the smallest rectangle has a side along a hull edge (rotating calipers), and the first smallest wins a
    tie, so it is deterministic. The sides are then the exact tight bounds of `shape` in that rectangle's frame, so
    a sampled arc never shortens them."""
    u, v = _basis(n)
    hull = _hull([(_dot(p, u), _dot(p, v)) for p in _outline(faces)])
    best, direction = None, (1.0, 0.0)
    for a, b in zip(hull, hull[1:] + hull[:1]):
        length = math.hypot(b[0] - a[0], b[1] - a[1])
        if length < ON_FACE:
            continue
        ex = ((b[0] - a[0]) / length, (b[1] - a[1]) / length)
        s = [p[0] * ex[0] + p[1] * ex[1] for p in hull]
        t = [p[1] * ex[0] - p[0] * ex[1] for p in hull]
        area = (max(s) - min(s)) * (max(t) - min(t))
        if best is None or area < best - 1e-9 * max(1.0, best):
            best, direction = area, ex
    x = tuple(direction[0] * cu + direction[1] * cv for cu, cv in zip(u, v))
    y = _cross(n, x)  # `_to_local`'s second axis
    lo_hi = tight_bounds(shape, _to_local(n, x))
    along_x, along_y = lo_hi[3] - lo_hi[0], lo_hi[4] - lo_hi[1]
    if along_y > along_x:
        return (along_y, along_x), (y, x)
    return (along_x, along_y), (x, y)


# --- running the rules -------------------------------------------------------------------------------------------


def run_follows(built: Built, profile: Profile, on_error: OnError = aicad_errors_only,
                wants: Callable[..., bool] | None = None) -> list[CheckResult]:
    """Every part's `follows()` records' rules, parent before children, in tree order, each record's rules in the
    card's order; with `wants` (a build's `--only`/`--skip`/`--on`), only the rules it keeps by name (`rule_names`),
    no function, and the following part's path (`rule_paths`)."""
    results: list[CheckResult] = []
    for node in _walk(built):
        records = node.part.follows_records
        if records:
            _stage("cards", node.part)
        for record in records:
            measure = KernelMeasure(built, profile, record)
            names = [r.name for r in record.spec.roles]
            for rule, unknown in _applying(record):
                if wants is not None and not wants(f"{record.spec}: {rule.text}", None, node.part.path):
                    continue
                if unknown:  # the card's bug: a typo in `needs` must not skip the rule for ever
                    message = (f"{rule.text}: the rule needs role {unknown[0]!r}, which the spec does not have "
                               f"(roles: {', '.join(names)}) ({rule.source})")
                    results.append(CheckResult(f"{record.spec}: {rule.text}", node.part.path, FAIL, message,
                                               source=record.source, code="bad-card"))
                    continue
                results.append(_run_rule(node.part.path, record, rule, measure, on_error))
    return results


def rule_names(built: Built) -> list[str]:
    """The names of the results `run_follows` gives (`"<spec>: <rule>"`), in its order, without measuring."""
    return [f"{record.spec}: {rule.text}" for node in _walk(built) for record in node.part.follows_records
            for rule, _ in _applying(record)]


def rule_paths(built: Built) -> list[str]:
    """The path of the part that follows each of `rule_names`' rules, in its order."""
    return [node.part.path for node in _walk(built) for record in node.part.follows_records
            for _ in _applying(record)]


def _applying(record: Follows):
    """`(rule, unknown)` for each rule of `record`'s spec that gives a result: `unknown` the roles it needs that the
    spec does not have (a card's bug, a failed result), else empty and every role it needs bound (a rule needing an
    optional role left unbound does not apply)."""
    names = [r.name for r in record.spec.roles]
    for rule in record.spec.rules:
        unknown = [name for name in rule.needs if name not in names]
        if unknown or all(name in record.roles for name in rule.needs):
            yield rule, unknown


def _from_the_kernel(err: Exception) -> bool:
    """Whether `err` passed through `aicad.kernel` below `_run_rule` (it was raised while measuring, an aicad bug)
    rather than only through the card's rule and what the rule itself called."""
    tb = err.__traceback__.tb_next if err.__traceback__ is not None else None  # past `_run_rule`'s own frame
    while tb is not None:
        if os.path.realpath(tb.tb_frame.f_code.co_filename).startswith(_KERNEL):
            return True
        tb = tb.tb_next
    return False


def _run_rule(path: str, record: Follows, rule, measure: KernelMeasure, on_error: OnError) -> CheckResult:
    spec: Spec = record.spec
    name = f"{spec}: {rule.text}"
    try:
        outcome = rule.fn(measure, spec)
        if not isinstance(outcome, Outcome):
            raise CardError(f"rule {rule.id!r} of {spec.card} returned {_text(outcome)}, not an Outcome",
                            code="bad-card")
    except AicadError as err:
        # the rule's sentence first; its source too when the card's own code raised it (a unit mismatch in the rule)
        # or the card is at fault (`bad-card`), not when measuring refused (`not-measurable` from the kernel)
        message = f"{rule.text}: {_own_message(err, path)}"
        if err.code == "bad-card" or not _from_the_kernel(err):
            message += f" ({rule.source})"
        return CheckResult(name, path, FAIL, message, source=record.source, code=err.code)
    except Exception as err:
        if not _from_the_kernel(err):  # the card's own bug: this rule fails, the others still run
            message = f"{rule.text}: the card's rule raised {type(err).__name__}: {err} ({rule.source})"
            return CheckResult(name, path, FAIL, message, source=record.source, code="bad-card")
        handled = on_error(err)  # a bug in measuring (aicad's own): for `on_error` to judge
        if handled is None:
            raise
        message, _, *code = handled
        return CheckResult(name, path, FAIL, message, source=record.source, code=code[0] if code else None)
    except SystemExit as err:
        handled = on_error(err)
        if handled is None:
            raise
        message, _, *code = handled
        return CheckResult(name, path, FAIL, message, source=record.source, code=code[0] if code else None)
    if outcome.ok:
        return CheckResult(name, path, PASS, rule.text, outcome.measured, outcome.expected, record.source, CODE)
    message = f"{rule.text}: measured {_text(outcome.measured)}, expected {_text(outcome.expected)} ({rule.source})"
    return CheckResult(name, path, FAIL, message, outcome.measured, outcome.expected, record.source, CODE)
