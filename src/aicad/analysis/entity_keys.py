"""Entity keys (analysis layer spec §2.1): what a facet's value is given per, as strings derived from paths, so they
are hashable, ordered and stable across builds. `PartKey("router.x.driver")` (a pattern instance as
`"router.posts[3]"`), `PortKey("router.x.carriage.tool")`, `CableKey("router.cables.x_motor")`,
`MemberKey("arm:spring")`, `CoordKey("x_pos")`. Two kinds never compare equal, whatever their paths: a cable is
also a part, and its `PartKey` and `CableKey` are two keys.

Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass

from aicad.analysis.facets import AnalysisError


@dataclass(frozen=True, order=True)
class EntityKey:
    """One entity: its `kind` (a `facets.KINDS` name) and `path`."""

    kind: str
    path: str

    def __post_init__(self):
        if not isinstance(self.path, str) or not self.path:
            raise AnalysisError(f"an entity key's path is a non-empty string, got {self.path!r}")

    def __str__(self) -> str:
        return self.path


def PartKey(path: str) -> EntityKey:  # noqa: N802 - read as a key's kind
    """A part's entity key by its path (`PartKey("router.x.driver")`; a pattern instance `"router.posts[3]"`)."""
    return EntityKey("part", path)


def PortKey(path: str) -> EntityKey:  # noqa: N802
    return EntityKey("port", path)


def CableKey(path: str) -> EntityKey:  # noqa: N802
    return EntityKey("cable", path)


def MemberKey(path: str) -> EntityKey:  # noqa: N802
    return EntityKey("member", path)


def CoordKey(path: str) -> EntityKey:  # noqa: N802
    return EntityKey("coordinate", path)
