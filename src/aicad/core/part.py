"""`Part`: the one modelling concept (like torch's nn.Module). Parameters are
annotated class attributes; features and child parts are registered by
assigning them to `self.<name>` inside `build()`, in timeline order."""
import inspect
import re
from contextvars import ContextVar
from dataclasses import dataclass

from aicad.core.graph import EncapsulationError, Feature, ModelError, Node, Ref
from aicad.core.units import Angle, Length, UnitError, require


class ParamError(ModelError):
    code = "unknown-param"


class DuplicateNameError(ModelError):
    code = "duplicate-name"


_recording: ContextVar["Part | None"] = ContextVar("recording", default=None)


@dataclass(frozen=True, eq=False)
class Port:
    """A named interface a part exposes to its parent: a face ref."""

    owner: "Part"
    name: str
    ref: Ref

    def __str__(self) -> str:
        return f"{self.owner.path}.{self.name}"


@dataclass(frozen=True)
class Mate:
    """Place `moving.owner` so its port face sits on `anchor`'s port face."""

    anchor: Port
    moving: Port


def _snake(name: str) -> str:
    return re.sub(r"(?<!^)(?=[A-Z])", "_", name).lower()


_MARKERS = {"Length": Length, "Angle": Angle}


def _annotations(cls) -> dict[str, object]:
    """`cls`'s own annotations, evaluated: under `from __future__ import
    annotations` they are strings. If any fails to evaluate (e.g. a name only
    imported under TYPE_CHECKING), fall back to matching the marker names."""
    try:
        return inspect.get_annotations(cls, eval_str=True)  # lazy-annotation safe (3.14)
    except Exception:
        raw = inspect.get_annotations(cls)
        return {n: _MARKERS.get(a.rsplit(".", 1)[-1], a) if isinstance(a, str) else a for n, a in raw.items()}


class Part(Node):
    _param_specs: dict[str, tuple[str, object]] = {}

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        specs = dict(cls._param_specs)
        for name, annotation in _annotations(cls).items():
            if annotation in (Length, Angle):
                specs[name] = (annotation.dim, cls.__dict__.get(name))
        cls._param_specs = specs

    def __init__(self, **overrides):
        unknown = set(overrides) - set(self._param_specs)
        if unknown:
            valid = ", ".join(sorted(self._param_specs)) or "none"
            raise ParamError(f"{type(self).__name__}: unknown parameter(s) {sorted(unknown)} (parameters: {valid})")
        object.__setattr__(self, "_features", [])
        object.__setattr__(self, "_children", {})
        object.__setattr__(self, "_ports", {})
        object.__setattr__(self, "_mates", [])
        object.__setattr__(self, "_recorded", False)
        for name, (dim, default) in self._param_specs.items():
            value = overrides.get(name, default)
            object.__setattr__(self, name, require(value, dim, f"{type(self).__name__}.{name}"))

    @property
    def path(self) -> str:
        if self._owner is None:
            return self._name or _snake(type(self).__name__)
        return f"{self._owner.path}.{self._name}"

    def build(self) -> None:
        raise NotImplementedError(f"{type(self).__name__} must define build()")

    def record(self) -> "Part":
        """Run `build()` once, recording the feature graph (no geometry). If
        it fails, nothing is kept, so the next access runs it (and fails) again."""
        if not self._recorded:
            object.__setattr__(self, "_recorded", True)
            token = _recording.set(self)
            try:
                self.build()
                self._check_timeline()
            except BaseException:
                self._reset()
                raise
            finally:
                _recording.reset(token)
        return self

    def _reset(self) -> None:
        for name in [f._name for f in self._features] + list(self._children):
            self.__dict__.pop(name, None)
        object.__setattr__(self, "_features", [])
        object.__setattr__(self, "_children", {})
        object.__setattr__(self, "_ports", {})
        object.__setattr__(self, "_mates", [])
        object.__setattr__(self, "_recorded", False)

    def _check_timeline(self) -> None:
        """Re-check every feature's inputs once `build()` is done: `.on()` or
        `.through()` may have been called after assignment, bypassing the
        check in `__setattr__`. Inputs must also come earlier in the timeline."""
        position = {id(f): i for i, f in enumerate(self._features)}
        for i, feature in enumerate(self._features):
            for ref in feature.inputs():
                self._check_local(ref, f"{feature.path} uses")
                if position.get(id(ref.node), i) >= i:
                    raise ModelError(f"{feature.path} uses {ref}, which is not earlier in the timeline")

    def __setattr__(self, name: str, value) -> None:
        if isinstance(value, (Feature, Part)) and not name.startswith("_"):
            if name in self.__dict__:
                raise DuplicateNameError(f"{self.path}: '{name}' is already defined")
            if value._owner is not None:
                raise DuplicateNameError(f"{self.path}.{name}: already assigned as '{value.path}'")
            object.__setattr__(value, "_name", name)
            object.__setattr__(value, "_owner", self)
            if isinstance(value, Feature):
                for ref in value.inputs():
                    self._check_local(ref, f"{value.path} uses")
                self._features.append(value)
            else:
                self._children[name] = value
        object.__setattr__(self, name, value)

    def __getattr__(self, name: str):
        # Only reached for missing attributes: features/ports not yet recorded.
        if name.startswith("_"):
            raise AttributeError(name)
        self.record()
        if name in self.__dict__:
            return self.__dict__[name]
        if name in self._ports:
            return self._ports[name]
        ports = ", ".join(self._ports) or "none"
        raise AttributeError(f"{self.path} has no feature, part, or port '{name}' (ports: {ports})")

    def _check_local(self, ref: Ref, what: str) -> None:
        owner = ref.node._owner
        if owner is None:
            raise ModelError(f"{what} {ref}: assign that feature to self.<name> first")
        if owner is not self:
            ports = ", ".join(owner._ports)
            raise EncapsulationError(
                f"{what} {ref}, which is internal to {owner.path}; use one of its ports ({ports or 'none'})"
            )

    def port(self, name: str, ref: Ref) -> Port:
        self._check_local(ref, f"port {self.path}.{name} uses")
        if name in self._ports:
            raise DuplicateNameError(f"{self.path}: port '{name}' is already defined")
        self._ports[name] = Port(self, name, ref)
        return self._ports[name]

    def params(self) -> dict[str, object]:
        return {name: getattr(self, name) for name in self._param_specs}

    @property
    def features(self) -> list[Feature]:
        return list(self.record()._features)

    @property
    def children(self) -> dict[str, "Part"]:
        return dict(self.record()._children)

    @property
    def ports(self) -> dict[str, Port]:
        return dict(self.record()._ports)

    @property
    def mates(self) -> list[Mate]:
        return list(self.record()._mates)


def mate(anchor: Port, moving: Port) -> None:
    """Inside `build()`: move `moving`'s part so its port face sits flush on
    `anchor`'s port face (normals opposed, face centres coincident). Both must
    be ports of direct children; each child can be moved by at most one mate."""
    part = _recording.get()
    if part is None:
        raise ModelError("mate() can only be called inside build()")
    for p in (anchor, moving):
        if not isinstance(p, Port):
            raise EncapsulationError(f"{part.path}: mate() takes ports, got {p}")
        if p.owner._owner is not part:
            raise EncapsulationError(f"{part.path}: mate() needs ports of its own children, got {p}")
    if anchor.owner is moving.owner:
        raise ModelError(f"{part.path}: cannot mate {moving.owner.path} to itself")
    if any(m.moving.owner is moving.owner for m in part._mates):
        raise ModelError(f"{part.path}: {moving.owner.path} is already placed by another mate")
    part._mates.append(Mate(anchor, moving))
