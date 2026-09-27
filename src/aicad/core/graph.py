"""Feature-graph nodes and lazy references. Pure Python: nothing here
touches geometry. A reference names *which* faces (feature + role + source);
the kernel resolves it to actual faces during evaluation."""
from dataclasses import dataclass

from aicad.errors import AicadError, UnknownRoleError, caller_source
from aicad.refs.tags import Tag, between


class ModelError(AicadError):
    code = "model-error"


class EncapsulationError(ModelError):
    code = "encapsulation"


class Node:
    """Anything that gets a name by assignment to `self.<name>` in a Part.
    Identity (not name) is what tags point at; the path is for display."""

    _name: str | None = None
    _owner: "Node | None" = None
    _source: str | None = None  # "file.py:LINE" where the user created it

    def __init__(self):
        self._source = caller_source()

    @property
    def owner(self) -> "Node | None":
        """The part this node is assigned to (`self.<name> = ...`), or None."""
        return self._owner

    @property
    def name(self) -> str | None:
        """The attribute name it was assigned under, or None."""
        return self._name

    @property
    def path(self) -> str:
        if self._owner is None:
            return self._name or f"<unassigned {type(self).__name__}>"
        return f"{self._owner.path}.{self._name}"

    def __str__(self) -> str:
        return self.path


@dataclass(frozen=True, eq=False)
class Ref:
    """A lazy reference to faces: `self.base.top`, `self.shell.inner(ref)`."""

    node: Node
    role: str
    source: "Ref | tuple[Ref, Ref] | None" = None

    @property
    def tag(self) -> Tag:
        if self.source is None:
            return Tag(self.node, self.role)
        if isinstance(self.source, tuple):
            return Tag(self.node, self.role, between(self.source[0].tag, self.source[1].tag))
        return Tag(self.node, self.role, self.source.tag)

    def refs(self) -> list["Ref"]:
        """This ref plus every ref it is derived from."""
        sources = self.source if isinstance(self.source, tuple) else (self.source,) if self.source else ()
        return [self, *(r for s in sources for r in s.refs())]

    def __str__(self) -> str:
        return str(self.tag)


class Feature(Node):
    """A step in a part's feature timeline. Subclasses list their face roles
    in ROLES; `feature.<role>` returns a Ref."""

    ROLES: tuple[str, ...] = ()
    # Set once the owning part's `record()` completes: from then on the
    # feature graph is fixed, and `.on()`, `.through()` or any attribute
    # assignment raises `frozen-feature`. `Part._reset()` clears it.
    _frozen: bool = False

    def _check_mutable(self) -> None:
        if self._frozen:
            raise ModelError(
                f"cannot change after {self._owner.path} was recorded; edit build() instead",
                path=self.path, code="frozen-feature", source=caller_source(),
            )

    def __setattr__(self, name: str, value) -> None:
        self._check_mutable()
        object.__setattr__(self, name, value)

    def __getattr__(self, name: str) -> Ref:
        if name in type(self).ROLES:
            return Ref(self, name)
        roles = ", ".join(type(self).ROLES) or "none"
        raise UnknownRoleError(
            f"{type(self).__name__} has no face '{name}' (faces: {roles})", path=self.path, source=caller_source()
        )

    def inputs(self) -> list[Ref]:
        """Refs this feature consumes; they must belong to the same part."""
        return []

    def check_complete(self) -> None:
        """Raise ModelError if a required input was never given (e.g. Holes
        without `.through()`). Called once `build()` is done, so inputs may be
        set after the feature is assigned."""
