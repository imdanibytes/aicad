"""A kernel shape together with its tag table."""
from dataclasses import dataclass

from OCP.TopoDS import TopoDS_Shape

from aicad.refs.faceset import FaceSet, resolve
from aicad.refs.tags import Tag, TagTable


class KernelOpError(Exception):
    def __init__(self, feature: str, message: str):
        self.feature = feature
        super().__init__(f"{feature}: {message}")


@dataclass(frozen=True)
class TaggedShape:
    shape: TopoDS_Shape
    table: TagTable

    def ref(self, feature: str, role: str) -> FaceSet:
        return resolve(self.table, Tag(feature, role))
