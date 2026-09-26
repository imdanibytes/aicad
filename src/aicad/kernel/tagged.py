"""A kernel shape together with its tag table."""
from collections.abc import Hashable
from dataclasses import dataclass

from OCP.TopoDS import TopoDS_Shape

from aicad.refs.faceset import FaceSet, resolve
from aicad.refs.tags import Tag, TagTable


class KernelOpError(Exception):
    """A kernel op failed or had no effect. `code` is the diagnostic code:
    "feature-failed" (the kernel could not do it), "no-effect" (it ran but
    changed nothing, e.g. a hole cut into empty space), or "not-planar" (a
    placement, hole or mate reference resolved to a curved face)."""

    def __init__(self, feature: Hashable, message: str, code: str = "feature-failed"):
        self.feature, self.code = feature, code
        super().__init__(f"{feature}: {message}")


@dataclass(frozen=True)
class TaggedShape:
    shape: TopoDS_Shape
    table: TagTable

    def ref(self, feature: Hashable, role: str, source: "Tag | tuple[Tag, ...] | None" = None) -> FaceSet:
        return resolve(self.table, Tag(feature, role, source))
