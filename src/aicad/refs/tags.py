"""Tags name faces by the feature that made them and their semantic role.

This module is pure Python. Face keys are opaque hashables supplied by the kernel.
"""
from collections.abc import Hashable, Mapping
from dataclasses import dataclass, field
from functools import cached_property
from itertools import permutations


@dataclass(frozen=True)
class Tag:
    """`feature` is any hashable identity: a feature-graph node in the DSL,
    or a plain string in kernel-level tests. `source` records which tag(s) a
    derived face came from, e.g. a shell's inner face or a fillet between two
    faces; it is data, never concatenated into the role.

    `key` names the sketch edge a swept face came from (`side[+u]`: `"+u"`,
    `0`, `"arc"`), and `index` the pattern instance that made it (spec
    §5.2). Both are part of the identity: `Tag(f, "side", key="+u")` is not
    `Tag(f, "side")`. A tag table only ever holds *concrete* tags; a tag
    with `key` and/or `index` left None can also serve as a *query* that
    matches every key and/or instance (`matches`)."""

    feature: Hashable
    role: str
    source: "Tag | tuple[Tag, ...] | None" = None
    key: str | int | None = None
    index: int | None = None

    def matches(self, concrete: "Tag") -> bool:
        """True if this tag, read as a query, names the face tag `concrete`:
        they are equal, or they are equal once the fields this tag leaves
        None (`key`, `index`) are cleared on `concrete` too. So
        `Tag(f, "side")` matches every side and `Tag(f, "top")` every
        instance's `top`. A `source` matches as a query too (M2b Task 5,
        element-wise for a pair): `Tag(s, "below", Tag(f, "side"))` names
        the pieces of every side, while a concrete source matches only
        itself. No source matches only no source: the plain `Tag(s,
        "below")` is its own tag on a piece, never a query over the sourced
        ones."""
        if self == concrete:
            return True
        if not _is_query(self):
            return False
        return (
            self.feature == concrete.feature and self.role == concrete.role
            and _source_matches(self.source, concrete.source)
            and (self.key is None or self.key == concrete.key)
            and (self.index is None or self.index == concrete.index)
        )

    def __post_init__(self):
        role, key = canonical_role(self.feature, self.role, self.key)
        if (role, key) != (self.role, self.key):
            object.__setattr__(self, "role", role)
            object.__setattr__(self, "key", key)

    def _path(self, role: str, key, canonical: bool) -> str:
        feature = f"{self.feature}" if self.index is None else f"{self.feature}[{self.index}]"
        base = f"{feature}.{role}" if key is None else f"{feature}.{role}[{key}]"
        if self.source is None:
            return base
        sources = self.source if isinstance(self.source, tuple) else (self.source,)
        if not canonical:
            return f"{base}[{', '.join(map(str, sources))}]"
        # `between()` orders a pair by `str()`, which shows aliases; the
        # canonical path re-sorts it by the canonical names, so a pair of
        # Box faces reads as the same pair of Extrude faces
        ordered = sorted(sources, key=lambda s: (s.canonical(), _structure(s))) if len(sources) == 2 else sources
        return f"{base}[{', '.join(s.canonical() for s in ordered)}]"

    def __str__(self) -> str:
        """The path by the name the feature's class shows: the alias of a
        `Box`'s or `Cylinder`'s role (`base.top`, not `base.end`; spec
        §3.4), else the canonical role."""
        alias = display_role(self.feature, self.role, self.key)
        if alias is not None:
            return self._path(alias, None, False)
        return self._path(self.role, self.key, False)

    def canonical(self) -> str:
        """The path by canonical role names, sources included
        (`base.side[+u]`, not `base.right`): what fingerprints use (§5.4)."""
        return self._path(self.role, self.key, True)


def _aliases(feature) -> Mapping[str, tuple[str, "str | int | None"]]:
    """`ALIASES` of `feature`'s class (alias -> (role, key)), or none."""
    aliases = getattr(type(feature), "ALIASES", None)
    return aliases if isinstance(aliases, Mapping) else {}


def canonical_role(feature, role: str, key=None) -> tuple[str, "str | int | None"]:
    """`(role, key)` with an alias of `feature`'s class replaced by the
    role and key it names (`top` -> `("end", None)`, `right` ->
    `("side", "+u")`); anything else unchanged."""
    target = _aliases(feature).get(role)
    if target is None or (key is not None and target[1] is not None):
        return role, key
    return target[0], target[1] if target[1] is not None else key


def display_role(feature, role: str, key=None) -> str | None:
    """The alias `feature`'s class shows for the canonical `(role, key)`,
    or None when it has none."""
    for alias, target in _aliases(feature).items():
        if target == (role, key) and (key is None or type(key) is type(target[1])):
            return alias
    return None


def _key_structure(key) -> tuple:
    """`key` as a tuple that sorts against any other key's: None, then
    strings, then integers in numeric order (so `0` and `"0"`, printed
    alike, differ), then anything else (a bool, never read as an int) by
    its type and repr."""
    if key is None:
        return (0, "", 0)
    if isinstance(key, str):
        return (1, key, 0)
    if isinstance(key, int) and not isinstance(key, bool):
        return (2, "", key)
    return (3, f"{type(key).__qualname__}:{key!r}", 0)


def _structure(tag: Tag) -> tuple:
    """An id-independent key for `tag`: its feature's path and kind, its
    role, its key and index, and its source's keys, recursively. It tells
    apart tags whose strings are equal (a string feature and a node with the
    same path; a source `t` and a source `(t,)`; a key `0` and `"0"`), and
    never depends on object identity."""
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
    index = -1 if tag.index is None else tag.index
    return (str(path), kind, tag.role, _key_structure(tag.key), index, src)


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


def _is_query(tag: Tag) -> bool:
    """Whether `tag` can name more than itself: it leaves `key` or `index`
    None, or its source does (recursively)."""
    if tag.key is None or tag.index is None:
        return True
    sources = tag.source if isinstance(tag.source, tuple) else (tag.source,) if tag.source is not None else ()
    return any(_is_query(s) for s in sources)


def _source_matches(query, concrete) -> bool:
    """A query tag's `source` against a concrete tag's: none only none, a
    tag as a query (`Tag.matches`), a pair (`between`, which has no first or second) either way round."""
    if query is None or concrete is None:
        return query is concrete
    if isinstance(query, tuple):
        return (isinstance(concrete, tuple) and len(query) == len(concrete)
                and any(all(q.matches(c) for q, c in zip(query, order)) for order in permutations(concrete)))
    return isinstance(concrete, Tag) and query.matches(concrete)


def _carries(tags: frozenset[Tag], tag: Tag) -> bool:
    """Whether a face carrying `tags` (concrete) is named by `tag`."""
    return tag in tags or (_is_query(tag) and any(tag.matches(t) for t in tags))


@dataclass(frozen=True)
class TagTable:
    """Which faces carry which tags, plus, for each tag, which features
    changed its face count: `history[tag]` lists them oldest first, and
    `last_change[tag]` is the most recent (`history[tag][-1]`). A table
    built with a `last_change` but no `history` (e.g. in tests) treats that
    one feature as the whole history (`history_of`).

    A table is never changed once made (`advance` and the kernel make new
    ones), so its lookups go through an index built on first use: the faces
    of each (feature, role), and of each key within it, in table order. A
    tag can only name a face carrying a tag of its own feature and role (and
    its key and its instance, when it gives them), so a lookup reads that
    bucket alone, not every face (`advance` on a 311-face ring gear's cut:
    133ms to 1ms; on a 100-instance pattern's, each instance's `end` reads
    its own instance's faces, not all 100: M6c Task 7)."""

    faces: Mapping[Hashable, frozenset[Tag]] = field(default_factory=dict)
    last_change: Mapping[Tag, Hashable] = field(default_factory=dict)
    history: Mapping[Tag, tuple[Hashable, ...]] = field(default_factory=dict)

    @cached_property
    def _index(self) -> dict:
        """`(feature, role) -> (faces, {narrowing: faces})`, each list of
        `(face, tags)` in table order, a narrowing being `(key, None)`,
        `(None, index)` or `(key, index)` of a tag the face carries."""
        out: dict = {}
        for face, tags in self.faces.items():
            for feature, role, key, index in {(t.feature, t.role, t.key, t.index) for t in tags}:
                every, narrowed = out.setdefault((feature, role), ([], {}))
                if not every or every[-1][0] is not face:
                    every.append((face, tags))
                for k in {(key, None), (None, index), (key, index)}:
                    if k != (None, None):
                        bucket = narrowed.setdefault(k, [])
                        if not bucket or bucket[-1][0] is not face:
                            bucket.append((face, tags))
        return out

    @cached_property
    def _changed(self) -> dict:
        """`(feature, role) -> [tag]` of `last_change`."""
        out: dict = {}
        for tag in self.last_change:
            out.setdefault((tag.feature, tag.role), []).append(tag)
        return out

    def _candidates(self, tag: Tag) -> list:
        every, narrowed = self._index.get((tag.feature, tag.role), ((), {}))
        return every if tag.key is None and tag.index is None else narrowed.get((tag.key, tag.index), ())

    def faces_with(self, tag: Tag) -> list[Hashable]:
        """Faces carrying a tag `tag` matches (`Tag.matches`): the faces of
        `tag` itself, or, for a query tag, of every key or instance."""
        return [key for key, tags in self._candidates(tag) if _carries(tags, tag)]

    def count(self, tag: Tag) -> int:
        return len(self.faces_with(tag))

    def all_tags(self) -> set[Tag]:
        return {tag for tags in self.faces.values() for tag in tags}

    def is_known(self, tag: Tag) -> bool:
        """`tag` (or, for a query tag, some tag it matches) is on a face or
        was once (it has a recorded change)."""
        if tag in self.last_change or any(_carries(tags, tag) for _, tags in self._candidates(tag)):
            return True
        return _is_query(tag) and any(tag.matches(t) for t in self._changed.get((tag.feature, tag.role), ()))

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
