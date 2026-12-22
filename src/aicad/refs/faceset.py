"""Resolving tags to sets of faces, with explicit cardinality."""
from collections.abc import Hashable, Iterator
from dataclasses import dataclass

from aicad.errors import AicadError
from aicad.refs.tags import Tag, TagTable, _is_query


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

    def __init__(self, ref: Tag, why: str = ""):
        """`why`: a bracketed reason its feature made no such face (`feature_apply._why_no_face`), when known."""
        self.ref = ref
        super().__init__(f"{ref}: no feature ever produced this reference{why and ' ' + why}")


class ReferenceCardinalityError(ReferenceDiagnostic):
    """`expected` is an exact count (`1`) or a minimum (`">=1"`). `cause` is
    the feature that last changed the face count; `history` every feature
    that did, oldest first. The message names the cause and, when there
    were others, them too, newest first: `(split by 'b', earlier by 'a')`."""

    code = "reference-cardinality"

    def __init__(self, ref: Tag, expected: int | str, actual: int, cause: Hashable | None,
                 history: tuple[Hashable, ...] = (), divided_by: Hashable | None = None):
        self.ref, self.actual, self.cause, self.divided_by = ref, actual, cause, divided_by
        self.history = tuple(history) if history else ((cause,) if cause is not None else ())
        exact = not isinstance(expected, str)
        count = expected if exact else int(expected.removeprefix(">="))
        noun = "face" if count == 1 else "faces"
        msg = f"{ref}: expected {'' if exact else 'at least '}{count} {noun}, got {actual}"
        split = exact and actual > count
        if split and divided_by is not None and divided_by != cause:
            # a split's kept crease divides the faces, not the feature that last changed them
            msg += f" (split by '{divided_by}', whose crease stays through later merges"
            if cause is not None:
                msg += f"; last changed by '{cause}'"
            msg += ")"
        elif cause is not None:
            verb = "consumed by" if actual == 0 else "split by" if split else "changed by"
            msg += f" ({verb} '{cause}'"
            earlier = self.history[:-1] if self.history[-1:] == (cause,) else ()
            if earlier:
                msg += ", earlier by " + ", ".join(f"'{f}'" for f in reversed(earlier))
            msg += ")"
        super().__init__(msg, measured=actual, expected=expected)


class SelectorError(ReferenceDiagnostic):
    """A scoped selector (`post.face("-z")`, spec §3.4) that selects no
    face role, two equally close, or different roles on the instances of a
    pattern. The message starts with the selector's path and lists each
    role with the direction it points. `no_face` is True when it selected
    a role that has no face in the result (merged, consumed): measure and
    query answer that as they answer a plain role with no face."""

    code = "reference-cardinality"
    no_face: bool = False


@dataclass(frozen=True)
class FaceSet:
    ref: Tag
    keys: tuple[Hashable, ...]
    cause: Hashable | None
    history: tuple[Hashable, ...] = ()  # every feature that changed the count, oldest first
    divided_by: Hashable | None = None  # a split whose kept crease divides these faces (`_divided_by`)

    def __len__(self) -> int:
        return len(self.keys)

    def __iter__(self) -> Iterator[Hashable]:
        return iter(self.keys)

    def one(self) -> Hashable:
        if len(self.keys) != 1:
            raise ReferenceCardinalityError(self.ref, 1, len(self.keys), self.cause, self.history, self.divided_by)
        return self.keys[0]


def _merged(histories) -> tuple:
    """Several oldest-first feature sequences as one, in feature order: a
    feature any sequence lists after another comes after it (a topological
    order of the sequences' precedences). Features no sequence orders
    against each other keep their order of first appearance. So the last
    feature is the newest whenever the histories say which one that is."""
    histories = [tuple(h) for h in histories]
    order = list(dict.fromkeys(f for h in histories for f in h))
    after: dict = {f: set() for f in order}
    before_count = dict.fromkeys(order, 0)
    for h in histories:
        for a, b in zip(h, h[1:]):
            if a != b and b not in after[a]:
                after[a].add(b)
                before_count[b] += 1
    out, ready = [], [f for f in order if before_count[f] == 0]
    while ready:
        f = ready.pop(0)
        out.append(f)
        for g in order:
            if g in after[f]:
                before_count[g] -= 1
                if before_count[g] == 0:
                    ready.append(g)
                    ready.sort(key=order.index)
    out += [f for f in order if f not in out]  # a cycle (never from one timeline): first appearance
    return tuple(out)


def resolve(table: TagTable, ref: Tag) -> FaceSet:
    """The faces `ref` names: those of `ref` itself or, for a query tag
    (`side` of a keyed sketch, `top` of a pattern), those of every tag it
    matches (`Tag.matches`). The set's `ref` is `ref` as asked. A query's
    change history is every feature that changed any tag it matches, in
    feature order (`_merged`), and its cause the newest of them."""
    if not table.is_known(ref):
        raise UnknownReferenceError(ref)
    history = table.history_of(ref)
    if not history and _is_query(ref):
        matched = sorted((t for t in table.last_change if ref.matches(t)), key=str)
        history = _merged(table.history_of(t) for t in matched)
    cause = table.last_change.get(ref, history[-1] if history else None)
    keys = tuple(table.faces_with(ref))
    return FaceSet(ref, keys, cause, history, _divided_by(table, keys) if len(keys) > 1 else None)


# The roles of a split's pieces (`Split.ROLES`, `ops.DERIVED_ROLES["split"]`).
_PIECE_ROLES = ("below", "above")


def _divided_by(table: TagTable, keys) -> Hashable | None:
    """The split whose pieces these faces are, on both sides (one face
    carrying its plain `below` tag, another its `above`): the edge between
    them is its crease, which no later merge removes. None when no split
    divides them."""
    sides: dict = {}
    for key in keys:
        for tag in table.faces.get(key, ()):
            if tag.role in _PIECE_ROLES and tag.source is None and tag.key is None:
                sides.setdefault(tag.feature, set()).add(tag.role)
    both = [f for f, seen in sides.items() if len(seen) == 2]
    return sorted(both, key=str)[0] if both else None
