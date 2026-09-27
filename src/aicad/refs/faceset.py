"""Resolving tags to sets of faces, with explicit cardinality."""
from collections.abc import Hashable, Iterator
from dataclasses import dataclass

from aicad.errors import AicadError
from aicad.refs.tags import Tag, TagTable


class ReferenceDiagnostic(AicadError):
    """Base class for reference diagnostics. `code` is the diagnostic code.
    Raised without a `path`; the evaluator re-raises it via `for_consumer()`
    with `path` and `used_by` set to the feature or part that used the ref."""

    code = "reference"
    used_by: Hashable | None = None

    def for_consumer(self, node, source: str | None = None) -> "ReferenceDiagnostic":
        """A copy of this error (same class and attributes) naming `node`,
        the feature or part that used the reference, as its path."""
        err = type(self).__new__(type(self), *self.args)
        err.__dict__.update(self.__dict__)
        err.path, err.used_by = str(node), node
        err.source = source if source is not None else getattr(node, "_source", None)
        return err


class UnknownReferenceError(ReferenceDiagnostic):
    code = "unknown-reference"

    def __init__(self, ref: Tag):
        self.ref = ref
        super().__init__(f"{ref}: no feature ever produced this reference")


class ReferenceCardinalityError(ReferenceDiagnostic):
    """`expected` is an exact count (`1`) or a minimum (`">=1"`). `cause` is
    the feature that last changed the face count; `history` every feature
    that did, oldest first. The message names the cause and, when there
    were others, them too, newest first: `(split by 'b', earlier by 'a')`."""

    code = "reference-cardinality"

    def __init__(self, ref: Tag, expected: int | str, actual: int, cause: Hashable | None,
                 history: tuple[Hashable, ...] = ()):
        self.ref, self.actual, self.cause = ref, actual, cause
        self.history = tuple(history) if history else ((cause,) if cause is not None else ())
        exact = not isinstance(expected, str)
        count = expected if exact else int(expected.removeprefix(">="))
        noun = "face" if count == 1 else "faces"
        msg = f"{ref}: expected {'' if exact else 'at least '}{count} {noun}, got {actual}"
        if cause is not None:
            verb = "consumed by" if actual == 0 else "split by" if exact and actual > count else "changed by"
            msg += f" ({verb} '{cause}'"
            earlier = self.history[:-1] if self.history[-1:] == (cause,) else ()
            if earlier:
                msg += ", earlier by " + ", ".join(f"'{f}'" for f in reversed(earlier))
            msg += ")"
        super().__init__(msg, measured=actual, expected=expected)


@dataclass(frozen=True)
class FaceSet:
    ref: Tag
    keys: tuple[Hashable, ...]
    cause: Hashable | None
    history: tuple[Hashable, ...] = ()  # every feature that changed the count, oldest first

    def __len__(self) -> int:
        return len(self.keys)

    def __iter__(self) -> Iterator[Hashable]:
        return iter(self.keys)

    def one(self) -> Hashable:
        if len(self.keys) != 1:
            raise ReferenceCardinalityError(self.ref, 1, len(self.keys), self.cause, self.history)
        return self.keys[0]


def resolve(table: TagTable, ref: Tag) -> FaceSet:
    if not table.is_known(ref):
        raise UnknownReferenceError(ref)
    return FaceSet(ref, tuple(table.faces_with(ref)), table.last_change.get(ref), table.history_of(ref))
