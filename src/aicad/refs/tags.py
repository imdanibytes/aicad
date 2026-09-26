"""Tags name faces by the feature that made them and their semantic role.

This module is pure Python. Face keys are opaque hashables supplied by the kernel.
"""
from collections.abc import Hashable, Mapping
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Tag:
    """`feature` is any hashable identity: a feature-graph node in the DSL,
    or a plain string in kernel-level tests. `source` records which tag(s) a
    derived face came from, e.g. a shell's inner face or a fillet between two
    faces; it is data, never concatenated into the role."""

    feature: Hashable
    role: str
    source: "Tag | tuple[Tag, ...] | None" = None

    def __str__(self) -> str:
        base = f"{self.feature}.{self.role}"
        if self.source is None:
            return base
        sources = self.source if isinstance(self.source, tuple) else (self.source,)
        return f"{base}[{', '.join(map(str, sources))}]"


def between(a: Tag, b: Tag) -> tuple[Tag, Tag]:
    """Canonical (order-independent) source for a face lying between two faces."""
    return tuple(sorted((a, b), key=str))


@dataclass(frozen=True)
class TagTable:
    """Which faces carry which tags, plus which feature last changed each tag's face count."""

    faces: Mapping[Hashable, frozenset[Tag]] = field(default_factory=dict)
    last_change: Mapping[Tag, Hashable] = field(default_factory=dict)

    def faces_with(self, tag: Tag) -> list[Hashable]:
        return [key for key, tags in self.faces.items() if tag in tags]

    def count(self, tag: Tag) -> int:
        return len(self.faces_with(tag))

    def all_tags(self) -> set[Tag]:
        return {tag for tags in self.faces.values() for tag in tags}

    def is_known(self, tag: Tag) -> bool:
        return tag in self.all_tags() or tag in self.last_change

    def union(self, other: "TagTable") -> "TagTable":
        return TagTable({**self.faces, **other.faces}, {**self.last_change, **other.last_change})

    def advance(self, new_faces: Mapping[Hashable, frozenset[Tag]], feature: Hashable) -> "TagTable":
        """Return the table after `feature` ran, recording `feature` for every
        already-known tag whose face count changed (split, merge-away,
        consumed, or reappearing after being consumed)."""
        after = TagTable(dict(new_faces))
        last_change = dict(self.last_change)
        for tag in self.all_tags() | set(self.last_change):
            if after.count(tag) != self.count(tag):
                last_change[tag] = feature
        return TagTable(after.faces, last_change)
