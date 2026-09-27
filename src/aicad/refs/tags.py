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


def _structure(tag: Tag) -> tuple:
    """An id-independent key for `tag`: its feature's path and kind, its
    role, and its source's keys, recursively. It tells apart tags whose
    strings are equal (a string feature and a node with the same path; a
    source `t` and a source `(t,)`), and never depends on object identity."""
    feature = tag.feature
    path = getattr(feature, "path", feature)
    kind = f"{type(feature).__module__}.{type(feature).__qualname__}"
    source = tag.source
    if source is None:
        src = (0,)
    elif isinstance(source, tuple):
        src = (2, tuple(_structure(s) for s in source))
    else:
        src = (1, _structure(source))
    return (str(path), kind, tag.role, src)


def _order(tag: Tag) -> tuple:
    return (str(tag), _structure(tag))


def between(a: Tag, b: Tag) -> tuple[Tag, Tag]:
    """Canonical (order-independent) source for a face lying between two
    faces: sorted by their strings, then, where the strings are equal, by
    their structure (`_structure`), so the order never depends on which of
    the two came first."""
    return tuple(sorted((a, b), key=_order))


def most_specific(tags) -> Tag | None:
    """The tag that best names a face carrying `tags`: one naming its
    sources (a fillet or shell face between two faces) over a plain role,
    then the longest; ties broken alphabetically. None for no tags."""
    return min(tags, key=lambda t: (t.source is None, -len(str(t)), str(t)), default=None)


def face_label(tags) -> str | None:
    """A face's name in a message: its most specific tag, plus `(+N)` for
    the N others it carries (`case.lip.back (+1)`). None for no tags."""
    tags = list(tags)
    best = most_specific(tags)
    if best is None:
        return None
    return str(best) if len(tags) == 1 else f"{best} (+{len(tags) - 1})"


@dataclass(frozen=True)
class TagTable:
    """Which faces carry which tags, plus, for each tag, which features
    changed its face count: `history[tag]` lists them oldest first, and
    `last_change[tag]` is the most recent (`history[tag][-1]`). A table
    built with a `last_change` but no `history` (e.g. in tests) treats that
    one feature as the whole history (`history_of`)."""

    faces: Mapping[Hashable, frozenset[Tag]] = field(default_factory=dict)
    last_change: Mapping[Tag, Hashable] = field(default_factory=dict)
    history: Mapping[Tag, tuple[Hashable, ...]] = field(default_factory=dict)

    def faces_with(self, tag: Tag) -> list[Hashable]:
        return [key for key, tags in self.faces.items() if tag in tags]

    def count(self, tag: Tag) -> int:
        return len(self.faces_with(tag))

    def all_tags(self) -> set[Tag]:
        return {tag for tags in self.faces.values() for tag in tags}

    def is_known(self, tag: Tag) -> bool:
        return tag in self.all_tags() or tag in self.last_change

    def history_of(self, tag: Tag) -> tuple[Hashable, ...]:
        """Every feature that changed `tag`'s face count, oldest first."""
        if tag in self.history:
            return tuple(self.history[tag])
        return (self.last_change[tag],) if tag in self.last_change else ()

    def union(self, other: "TagTable") -> "TagTable":
        return TagTable(
            {**self.faces, **other.faces},
            {**self.last_change, **other.last_change},
            {**self.history, **other.history},
        )

    def advance(self, new_faces: Mapping[Hashable, frozenset[Tag]], feature: Hashable) -> "TagTable":
        """Return the table after `feature` ran, recording `feature` for every
        already-known tag whose face count changed (split, merge-away,
        consumed, or reappearing after being consumed). A feature that
        changes a count twice in a row (a fuse, then its coplanar merge) is
        recorded once."""
        after = TagTable(dict(new_faces))
        last_change = dict(self.last_change)
        history = dict(self.history)
        for tag in self.all_tags() | set(self.last_change):
            if after.count(tag) != self.count(tag):
                last_change[tag] = feature
                past = self.history_of(tag)
                history[tag] = past if past and past[-1] == feature else past + (feature,)
        return TagTable(after.faces, last_change, history)
