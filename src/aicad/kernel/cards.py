"""Card rules run in the build (M2e Task 3, M2e spec section 3): `run_follows` measures every `follows()` record's
rules on the evaluated tree and turns each into a `follows-rule` check; `KernelMeasure` is the `Measure` a rule reads
geometry through.

`KernelMeasure` takes each value from the measure engine (`measure_expr._Evaluator`, whose module docstring defines
what each measurement means) on the bound role's path (`str()` of what `follows()` bound), and returns it as
`Quantity`s, in world coordinates as placed. Anything the engine cannot measure, or a role left unbound, is
`CardError("not-measurable")` with the engine's message.

A rule's result is a `CheckResult` named `"<card> <label>: <rule sentence>"`, on the path of the part that called
`follows()`, sourced at that call, with code `follows-rule` whether it passed or failed. A failed rule's message is
`<rule sentence>: measured <m>, expected <e> (<rule source>)`. A rule whose optional role is unbound is skipped. A rule
that raises an `AicadError` (`not-measurable`, say) fails with that error's code and message, and the other rules
still run; any other exception goes to `on_error`, as `run_checks` does."""
from contextlib import contextmanager

from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
from OCP.GeomAbs import GeomAbs_Cylinder, GeomAbs_Plane
from OCP.Standard import Standard_Failure
from OCP.gp import gp_Pnt

from aicad.cards import CardError, Outcome, Spec
from aicad.checks import FAIL, PASS, CheckResult
from aicad.core.features import Hole, Holes
from aicad.core.graph import FeatureInstance, Ref
from aicad.core.part import Follows, Port, _stage
from aicad.core.units import _UNIT, Quantity
from aicad.diagnostics import INTERNAL
from aicad.errors import AicadError, _text
from aicad.kernel.evaluate import Built
from aicad.kernel.faces import centroid
from aicad.kernel.measure import OnError, _KernelFailure, _own_message, _solutions, _walk, aicad_errors_only
from aicad.kernel.measure_expr import _Evaluator, _planes, _surface_text, _surface_type
from aicad.measure_parse import PathExpr, parse
from aicad.profile import Profile

CODE = "follows-rule"
ON_FACE = 1e-6  # mm: a point this close to a face set is inside it
_DIM = {unit: dim for dim, unit in _UNIT.items()}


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
    except (_KernelFailure, Standard_Failure) as err:
        raise not_measurable(f"the kernel failed to measure {what} ({err})") from err


def _quantity(plain: dict) -> Quantity:
    """A `{"value", "unit"}` from the measure engine as a `Quantity`."""
    return Quantity(plain["value"], _DIM[plain["unit"]])


def _point(values) -> tuple[Quantity, Quantity, Quantity]:
    return tuple(Quantity(round(v, 9) + 0.0, "length") for v in values)


class KernelMeasure:
    """The `Measure` (`aicad.cards.Measure`) of one `follows()` record on an evaluated tree: `built` is the root's
    `Built`, so a role's full path resolves."""

    def __init__(self, built: Built, profile: Profile, follows: Follows):
        self.built, self.profile, self.follows = built, profile, follows
        self._evaluator = _Evaluator(built, profile)

    # roles

    def bound(self, role: str) -> bool:
        return role in self.follows.roles

    def path(self, role: str) -> str:
        if role not in self.follows.roles:
            raise not_measurable(f"{self.follows.spec}: role '{role}' is not bound, so it cannot be measured")
        return str(self.follows.roles[role])

    def _value(self, text: str, what: str):
        with _measuring(what):
            value, _ = self._evaluator.expr(parse(text))
        return value

    def _target(self, path: str):
        node = parse(path)
        if not isinstance(node, PathExpr):  # str() of a bound thing is always a path
            raise not_measurable(f"{path} is not a path")
        return self._evaluator.target(node)

    # measurements

    def extent(self, role: str) -> tuple[Quantity, Quantity]:
        """A planar face set's two largest box sizes, larger first."""
        path = self.path(role)
        with _measuring(path):
            target = self._target(path)
            if target.part is not None or target.frame is not None or not all(
                    _surface_type(f) == GeomAbs_Plane for f in target.faces):
                raise not_measurable(f"{path} is {_surface_text(target)}, not a planar face set, so it has no "
                                     f"extent in its plane")
        sizes = sorted(self.bbox(role)["size"], key=lambda q: q.value, reverse=True)
        return sizes[0], sizes[1]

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
        path = self.path(role)
        return _quantity(self._value(f"{path}.diameter", path))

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
        value = self.follows.roles[role]
        if isinstance(value, Port):
            value = value.ref  # a hole-pattern port: its Holes
        if isinstance(value, FeatureInstance) and isinstance(value.feature, Holes):
            feature, indices = value.feature, [value.index]
        elif isinstance(value, Holes):
            feature = value
            indices = list(range(value.pattern_count)) if value.pattern else [None]
        else:
            raise not_measurable(f"{path} is not a hole pattern, so it has no hole centres")
        points = []
        with _measuring(path):
            for index in indices:
                face = feature.faces[0 if index is None else index]
                origin, n = self._plane(face)
                for number in range(len(feature.at)):
                    name = f"{feature.path}[{number}]" if index is None else f"{feature.path}[{index}] hole {number}"
                    hole = self._evaluator._hole_target(name, Hole(feature, number), None, index=index)
                    points.append(_point(_pierce(_axis(hole.faces, name), origin, n, name)))
        return points

    def _plane(self, face: Ref) -> tuple[tuple, tuple]:
        """`(a point, the normal)` of the planar face `face` resolves to, placed."""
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


def _axis(faces: list, name: str) -> tuple[tuple, tuple]:
    """`(a point, the direction)` of the axis of a hole's wall: its first cylinder."""
    for face in faces:
        if _surface_type(face) == GeomAbs_Cylinder:
            axis = BRepAdaptor_Surface(face).Cylinder().Axis()
            p, d = axis.Location(), axis.Direction()
            return (p.X(), p.Y(), p.Z()), (d.X(), d.Y(), d.Z())
    raise not_measurable(f"{name} has no round wall left, so it has no axis")


def _pierce(axis: tuple[tuple, tuple], origin: tuple, n: tuple, name: str) -> tuple:
    """Where `axis` meets the plane through `origin` with normal `n`."""
    (p, d) = axis
    along = sum(a * b for a, b in zip(d, n))
    if abs(along) < 1e-9:
        raise not_measurable(f"the axis of {name} lies along the face it is drilled through")
    t = sum((o - q) * c for o, q, c in zip(origin, p, n)) / along
    return tuple(q + t * c for q, c in zip(p, d))


# --- running the rules -------------------------------------------------------------------------------------------


def run_follows(built: Built, profile: Profile, on_error: OnError = aicad_errors_only) -> list[CheckResult]:
    """Every part's `follows()` records' rules, parent before children, in tree order, each record's rules in the
    card's order."""
    results: list[CheckResult] = []
    for node in _walk(built):
        records = node.part.follows_records
        if records:
            _stage("checks", node.part)
        for record in records:
            measure = KernelMeasure(built, profile, record)
            for rule in record.spec.rules:
                if any(name not in record.roles for name in rule.needs):
                    continue  # an optional role left unbound: the rule does not apply
                results.append(_run_rule(node.part.path, record, rule, measure, on_error))
    return results


def _run_rule(path: str, record: Follows, rule, measure: KernelMeasure, on_error: OnError) -> CheckResult:
    spec: Spec = record.spec
    name = f"{spec}: {rule.text}"
    try:
        outcome = rule.fn(measure, spec)
        if not isinstance(outcome, Outcome):
            raise CardError(f"rule {rule.id!r} of {spec.card} returned {_text(outcome)}, not an Outcome",
                            code="bad-card")
    except AicadError as err:
        return CheckResult(name, path, FAIL, _own_message(err, path), source=record.source, code=err.code)
    except (Exception, SystemExit) as err:  # a card's own bug, or a user's spec: for `on_error` to judge
        handled = on_error(err)
        if handled is None:
            raise
        message, _, *code = handled
        return CheckResult(name, path, FAIL, message, source=record.source, code=code[0] if code else None)
    if outcome.ok:
        return CheckResult(name, path, PASS, rule.text, outcome.measured, outcome.expected, record.source, CODE)
    message = f"{rule.text}: measured {_text(outcome.measured)}, expected {_text(outcome.expected)} ({rule.source})"
    return CheckResult(name, path, FAIL, message, outcome.measured, outcome.expected, record.source, CODE)
