"""Resolving tags to sets of faces, with explicit cardinality."""
from collections.abc import Hashable, Iterator
from dataclasses import dataclass

from aicad.refs.tags import Tag, TagTable


class ReferenceDiagnostic(Exception):
    """Base class for reference diagnostics. `code` is the diagnostic code."""

    code = "reference"


class UnknownReferenceError(ReferenceDiagnostic):
    code = "unknown-reference"

    def __init__(self, ref: Tag):
        self.ref = ref
        super().__init__(f"{ref}: no feature ever produced this reference")


class ReferenceCardinalityError(ReferenceDiagnostic):
    code = "reference-cardinality"

    def __init__(self, ref: Tag, expected: int, actual: int, cause: Hashable | None):
        self.ref, self.expected, self.actual, self.cause = ref, expected, actual, cause
        noun = "face" if expected == 1 else "faces"
        msg = f"{ref}: expected {expected} {noun}, got {actual}"
        if cause is not None:
            verb = "consumed by" if actual == 0 else "split by" if actual > expected else "changed by"
            msg += f" ({verb} '{cause}')"
        super().__init__(msg)


@dataclass(frozen=True)
class FaceSet:
    ref: Tag
    keys: tuple[Hashable, ...]
    cause: Hashable | None

    def __len__(self) -> int:
        return len(self.keys)

    def __iter__(self) -> Iterator[Hashable]:
        return iter(self.keys)

    def one(self) -> Hashable:
        if len(self.keys) != 1:
            raise ReferenceCardinalityError(self.ref, 1, len(self.keys), self.cause)
        return self.keys[0]


def resolve(table: TagTable, ref: Tag) -> FaceSet:
    if not table.is_known(ref):
        raise UnknownReferenceError(ref)
    return FaceSet(ref, tuple(table.faces_with(ref)), table.last_change.get(ref))
