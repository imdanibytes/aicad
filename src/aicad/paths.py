"""Dotted paths to the things in a recorded part tree (plan 1d Task 2): the
names the IDE and the AI use to point at a part, feature, face or port.

`resolve(root, path)` reads a path in exactly the form `str()` gives:

- `enclosure.lid` (a part; the first name is the root's own)
- `enclosure.lid.plate` (a feature)
- `enclosure.lid.plate.top` (a face ref: a role of a feature)
- `enclosure.shell.inner[enclosure.base.bottom]`, `enclosure.round.face[enclosure.a.top, enclosure.a.front]`
  (a derived ref, in the bracket syntax of `str(Tag)`; the paths inside the
  brackets are full paths from the root too, and may nest)
- `enclosure.lid.hinge` (a port, forwarded or not)

so `resolve(root, str(x))` gives back `x` (or, for a ref, an equal one).
Anything else is an `unknown-path` error naming close matches. The path is
parsed by a small tokenizer, never evaluated. Like `aicad.tree`, it reads
what recording registered, partial trees included, and never records.

Pure Python: never imports OCP or `aicad.kernel`."""
import difflib
import re

from aicad.core.features import Shell, _EdgeFeature
from aicad.core.graph import Feature, Ref
from aicad.core.part import Part, Port
from aicad.errors import AicadError
from aicad.tree import part_state


class UnknownPathError(AicadError):
    code = "unknown-path"


# The derived roles, by feature type: `role -> number of source refs`
# (`Shell.inner(ref)`, `Fillet.between(a, b)` and `Chamfer.between(a, b)`).
_DERIVED: tuple[tuple[type, dict[str, int]], ...] = ((Shell, {"inner": 1}), (_EdgeFeature, {"face": 2}))

_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


def _derived_roles(feature: Feature) -> dict[str, int]:
    for cls, roles in _DERIVED:
        if isinstance(feature, cls):
            return roles
    return {}


class _Syntax(Exception):
    """A malformed path; turned into `unknown-path` by `resolve`."""


def _parse(text: str, i: int = 0) -> tuple[tuple[list[str], list | None], int]:
    """`((names, sources), end)` for the path starting at `text[i]`:
    `names` its dotted names and `sources` the parsed paths inside a
    trailing `[...]` (None without one). `end` is just past it."""
    names = []
    while True:
        match = _NAME.match(text, i)
        if match is None:
            raise _Syntax(f"expected a name at character {i + 1}")
        names.append(match.group())
        i = match.end()
        if i < len(text) and text[i] == ".":
            i += 1
            continue
        break
    sources = None
    if i < len(text) and text[i] == "[":
        sources = []
        i += 1
        while True:
            while i < len(text) and text[i] == " ":
                i += 1
            source, i = _parse(text, i)
            sources.append(source)
            while i < len(text) and text[i] == " ":
                i += 1
            if i < len(text) and text[i] == ",":
                i += 1
                continue
            if i < len(text) and text[i] == "]":
                i += 1
                break
            raise _Syntax(f"expected ',' or ']' at character {i + 1}")
    return (names, sources), i


def _walk(root: Part, names: list[str]):
    """The part, feature, ref or port `names` (a full dotted path) lead to,
    or None."""
    prefix = root.path.split(".")
    if names[: len(prefix)] != prefix:
        return None
    current: object = root
    for name in names[len(prefix):]:
        if isinstance(current, Part):
            features, children, ports, _ = part_state(current)
            # as attribute access does: features and parts first, then ports
            found = next((f for f in features if f.name == name), None)
            if found is None:
                found = children.get(name)
            if found is None:
                found = ports.get(name)
            if found is None:
                return None
            current = found
        elif isinstance(current, Feature):
            if name not in type(current).ROLES and name not in getattr(type(current), "CANONICAL_ROLES", ()):
                return None  # a Box's or Cylinder's canonical `start`/`end`/`side` names its faces too
            current = Ref(current, name)
        else:  # a ref or a port: nothing below
            return None
    return current


def _resolve(root: Part, parsed) -> object:
    names, sources = parsed
    if sources is None:
        return _walk(root, names)
    feature = _walk(root, names[:-1]) if len(names) > 1 else None
    if not isinstance(feature, Feature) or _derived_roles(feature).get(names[-1]) != len(sources):
        return None
    refs = [_resolve(root, s) for s in sources]
    if not all(isinstance(r, Ref) for r in refs):
        return None
    return Ref(feature, names[-1], refs[0] if len(refs) == 1 else tuple(refs))


def valid_paths(root: Part) -> list[str]:
    """Every plain path under `root`, in tree order: each part, its features
    and their face refs, its ports, then its children. Derived refs are
    left out: they depend on the evaluated body."""
    out = [root.path]

    def walk(part: Part) -> None:
        features, children, ports, _ = part_state(part)
        for feature in features:
            out.append(feature.path)
            out.extend(f"{feature.path}.{role}" for role in type(feature).ROLES)
        out.extend(str(p) for p in ports.values())
        for child in children.values():
            out.append(child.path)
            walk(child)

    walk(root)
    return list(dict.fromkeys(out))


def resolve(root: Part, path: str) -> "Part | Feature | Ref | Port":
    """The part, feature, face ref or port at the full dotted `path` under
    `root` (see the module docstring). Raises `unknown-path`, with close
    matches from `valid_paths(root)`, for anything else."""
    found, why = None, None
    if isinstance(path, str):
        try:
            parsed, end = _parse(path)
            if end != len(path):
                raise _Syntax(f"unexpected {path[end]!r} at character {end + 1}")
            found = _resolve(root, parsed)
        except _Syntax as err:
            why = str(err)
    else:
        why = f"a path is a string, got {type(path).__name__}"
    if found is not None:
        return found
    text = path if isinstance(path, str) else repr(path)
    close = difflib.get_close_matches(text, valid_paths(root), n=3, cutoff=0.6) if isinstance(path, str) else []
    message = f"no part, feature, face or port under {root.path} at this path"
    if why:
        message += f" ({why})"
    message += f"; did you mean {', '.join(close)}?" if close else f"; paths start with '{root.path}'"
    raise UnknownPathError(message, path=text)
