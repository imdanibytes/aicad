"""Dotted paths to the things in a recorded part tree (plan 1d Task 2,
M2a Task 11): the names the IDE and the AI use to point at a part,
feature, face, port or frame.

`resolve(root, path)` reads a path in exactly the form `str()` gives:

- `enclosure.lid` (a part; the first name is the root's own)
- `enclosure.lid.plate` (a feature, a datum included)
- `enclosure.lid.plate.top` (a face ref: a role of a feature; a Box's or
  Cylinder's canonical name too, `enclosure.lid.plate.end`)
- `enclosure.shell.inner[enclosure.base.bottom]`, `enclosure.round.face[enclosure.a.top, enclosure.a.front]`,
  `post.split.below[post.stock.side[+u]]` (a derived ref, in the bracket syntax of `str(Tag)`; the paths inside the
  brackets are full paths from the root too, and may nest)
- `enclosure.lid.hinge` (a port, forwarded or not)
- from M2a (spec §5.2): `bookshelf.posts[2]` (a part-pattern instance),
  `case.standoffs[2]` (a feature-pattern instance, a `FeatureInstance`)
  and its roles `case.standoffs[2].top`, `bookshelf.levels[3]` (a datum
  pattern's instance, a `DatumRef`), `post.stock.side[+u]` (a keyed side),
  `case.standoffs.face(-z)` / `case.standoffs[1].face(+z)` (a scoped
  selector; a general direction reads `face((0, 0.6, 0.8))`),
  `bracket.origin` (an origin) and `bookshelf.posts` (a whole part
  pattern, a `PartPattern`).
- from M2d: `box.fl_meeting` (a meeting: no faces, measurable),
  and a region's faces on a target, `box.front.cut_by[fl_meeting.slabs]`.
- from M2d: `box.c1` (a `Cut`), its faces `box.c1.faces` and one
  tool's `box.c1.cut_by[front]`, and the same faces from the target's side,
  `box.side.cut_by[front]` (the cut of `side`'s assembly whose tool is
  `front`; it reads back as `box.c1.cut_by[front]`).

What a bracket means comes from what precedes it, never from its content:
after a part-pattern, feature-pattern or datum-pattern name it is an
index, after a `side` role a sketch key, after a derived role
(`inner`, `face`, `below`, `above`) its source paths.

So `resolve(root, str(x))` gives back `x` (or, for a ref, an equal one).
Anything else is an `unknown-path` error naming close matches, and why
when the path went wrong at a bracket (`case.standoffs has 4 instances
(0-3)`, `post.stock.side has no key '+w' (keys: +u, -u, +v, -v)`). The
path is parsed by a small tokenizer, never evaluated. Like `aicad.tree`, it
reads what recording registered, partial trees included, and never records.

Pure Python: never imports OCP or `aicad.kernel`."""
import difflib
import re

from aicad.core.boolean import Cut, Meeting
from aicad.core.datums import Datum, DatumPattern
from aicad.core.features import Extrude, Hole, Holes, Loft, Revolve, Shell, Split, Sweep, _EdgeFeature
from aicad.core.freeform import Skin
from aicad.core.graph import Feature, FeatureInstance, Ref, SelectorRef, role_listing
from aicad.core.grow import Grow
from aicad.core.part import Part, PartPattern, Port
from aicad.step_file import StepFile
from aicad.errors import AicadError
from aicad.tree import part_state

__all__ = ["UnknownPathError", "resolve", "resolve_from_root", "role_listing", "valid_paths"]


class UnknownPathError(AicadError):
    code = "unknown-path"

    def __init__(self, message: str, *, why: str | None = None, hint: str = "", **kwargs):
        super().__init__(message, **kwargs)
        self.why = why  # what went wrong at a well-formed path (`standoffs has 4 instances (0-3)`), when known
        # what follows the message's first clause, for a caller that words its own (`render --part`): why in
        # brackets, then the close matches or where paths start (` (why); did you mean a, b?`)
        self.hint = hint


# The derived roles, by feature type: `role -> number of source refs`
# (`Shell.inner(ref)`, `Fillet.between(a, b)` and `Chamfer.between(a, b)`, `Split.below(ref)` and
# `Split.above(ref)`).
_DERIVED: tuple[tuple[type, dict[str, int]], ...] = (
    (Shell, {"inner": 1}), (_EdgeFeature, {"face": 2}), (Split, {"below": 1, "above": 1}))

# a name may hold a "-" between its characters (a port of your own, port("mount-a", ...), which port()
# takes); a sign starts no name, so a selector's direction (face(-x)) and a key ([-u]) read as before
_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*(?:-[A-Za-z0-9_]+)*")
_INDEX = re.compile(r"\d+")
_AXIS = re.compile(r"[+-][xyz]")
_NUMBER = re.compile(r"\s*[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?\s*")
_OPEN = {"[": "]", "(": ")"}


def _derived_roles(feature: Feature) -> dict[str, int]:
    for cls, roles in _DERIVED:
        if isinstance(feature, cls):
            return roles
    return {}


class _Syntax(Exception):
    """A malformed path; turned into `unknown-path` by `resolve`."""


class _NotThere(Exception):
    """A well-formed path that names nothing, and why (`standoffs has 4
    instances (0-3)`); turned into `unknown-path` by `resolve`."""


def _closing(text: str, i: int) -> int:
    """The index of the bracket closing the one at `text[i]`, counting
    nested `[...]` and `(...)`."""
    stack = [_OPEN[text[i]]]
    j = i + 1
    while j < len(text):
        c = text[j]
        if c in _OPEN:
            stack.append(_OPEN[c])
        elif c == stack[-1]:
            stack.pop()
            if not stack:
                return j
        elif c in "])":
            raise _Syntax(f"unexpected {c!r} at character {j + 1}")
        j += 1
    raise _Syntax(f"expected {stack[-1]!r} at character {j + 1}")


def _split(raw: str) -> list[str]:
    """`raw` split at its top-level commas, each item stripped."""
    items, depth, start = [], 0, 0
    for j, c in enumerate(raw):
        if c in _OPEN:
            depth += 1
        elif c in "])":
            depth -= 1
        elif c == "," and depth == 0:
            items.append(raw[start:j].strip())
            start = j + 1
    items.append(raw[start:].strip())
    return items


# A parsed segment: `(name, bracket, call)`: `bracket` the raw text inside a
# trailing `[...]`, `call` the raw direction inside `face(...)` (then `name`
# is "face"); each None when absent.
Segment = tuple[str, str | None, str | None]


def _parse(text: str, i: int = 0) -> tuple[list[Segment], int]:
    """`(segments, end)` of the dotted path starting at `text[i]`; `end` is
    just past it. Bracket contents are kept raw: what they mean depends on
    what the segment names (`_walk`)."""
    segments: list[Segment] = []
    while True:
        match = _NAME.match(text, i)
        if match is None:
            raise _Syntax(f"expected a name at character {i + 1}")
        name, i = match.group(), match.end()
        bracket = call = None
        if i < len(text) and text[i] == "(" and name == "face" and segments:
            j = _closing(text, i)
            call, i = text[i + 1:j].strip(), j + 1
        elif i < len(text) and text[i] == "[":
            j = _closing(text, i)
            bracket, i = text[i + 1:j], j + 1
            suffix = _NAME.match(text, i) if i < len(text) and text[i] == "_" else None
            if suffix is not None:  # a node a listed kit call made, `tenons[0]_meeting` (step-by-step spec §2 C)
                name, bracket, i = f"{name}[{bracket}]{suffix.group()}", None, suffix.end()
                if i < len(text) and text[i] == "[":  # and an index after it: `ties[0]_nails[1]`
                    j = _closing(text, i)
                    bracket, i = text[i + 1:j], j + 1
        segments.append((name, bracket, call))
        if i < len(text) and text[i] == ".":
            i += 1
            continue
        return segments, i


def _direction(raw: str):
    """A selector direction as `str(SelectorRef)` writes it: `-z`, or a
    tuple `(0, 0.6, 0.8)`."""
    if _AXIS.fullmatch(raw):
        return raw
    if raw.startswith("(") and raw.endswith(")"):
        parts = raw[1:-1].split(",")
        if len(parts) == 3 and all(_NUMBER.fullmatch(p) for p in parts):
            return tuple(float(p) for p in parts)
    raise _NotThere(f"face({raw}): a direction is +x, -x, +y, -y, +z, -z or (x, y, z)")


def _selector(target: "Feature | FeatureInstance", raw: str):
    try:
        return target.face(_direction(raw))
    except AicadError as err:
        raise _NotThere(f"{target}.face({raw}): {err.message}") from None


def _index(owner_path: str, raw: str, count: int, noun: str) -> int:
    """`raw` as an instance index of a pattern of `count` (`noun`s)."""
    if not _INDEX.fullmatch(raw.strip()):
        raise _NotThere(f"{owner_path}[{raw}]: an index is a whole number from 0")
    i = int(raw)
    if i >= count:
        noun = noun if count != 1 else noun.removesuffix("s")
        span = f"0-{count - 1}" if count > 1 else "0"
        raise _NotThere(f"{owner_path} has {count} {noun} ({span})")
    return i


def _role_names(feature: Feature) -> set[str]:
    """The plain role names a path may give `feature`: its declared ones
    (a Box's aliases), and a Box's or Cylinder's canonical `start`, `end`,
    `side`."""
    return (set(type(feature).ROLES) | set(getattr(type(feature), "CANONICAL_ROLES", ()))) - _absent(feature)


def _absent(feature: Feature) -> set[str]:
    """Declared roles `feature` does not have: a full (360deg) `Revolve`'s
    `start` and `end`, and a `Sweep`'s along a closed spine (a ring)."""
    if isinstance(feature, Sweep) and feature.along.closed:
        return {"start", "end"}
    if isinstance(feature, Skin):  # a tip's or an open end's cap; inner and rim unless hollow (open)
        return feature.absent()
    return {"start", "end"} if isinstance(feature, Revolve) and feature.full else set()


def _cut_role(cut: Cut, segment: Segment) -> Ref:
    """`faces` (every face the cut made) or `cut_by[key]` (one tool's)."""
    name, bracket, call = segment
    if call is not None:
        raise _NotThere(f"{cut.path} has no .face(): its faces are faces or cut_by[key]")
    if name == "faces" and bracket is None:
        return cut.faces
    if name == "cut_by":
        if bracket is None:
            return cut.faces
        if bracket in cut.keys:
            return cut.cut_by(bracket)
        raise _NotThere(f"{cut.path}.cut_by has no key {bracket!r} (keys: {', '.join(cut.keys)})")
    raise _NotThere(f"{cut.path} has no face {name!r} (faces: faces, cut_by[key])")


def _target_cut_by(part: Part, bracket: str | None) -> Ref:
    """`side.cut_by[front]`: the faces the cut of `part`'s assembly whose
    tool is `front` made on `part` (the first such cut)."""
    owner = part._owner
    cuts = [] if owner is None else [f for f in part_state(owner)[0] if isinstance(f, Cut) and f.target is part]
    if not cuts:
        where = f" of {owner.path}" if owner is not None else ""
        raise _NotThere(f"{part.path} is not cut by any part{where}, so it has no cut_by")
    keys = list(dict.fromkeys(k for c in cuts for k in c.keys))
    if bracket is None:
        if len(cuts) == 1:
            return cuts[0].faces
        raise _NotThere(f"{part.path}.cut_by: name a tool, as in {part.path}.cut_by[{keys[0]}] (keys: {', '.join(keys)})")
    cut = next((c for c in cuts if bracket in c.keys), None)
    if cut is None:
        raise _NotThere(f"{part.path}.cut_by has no key {bracket!r} (keys: {', '.join(keys)})")
    return cut.cut_by(bracket)


def _role(root: Part, feature: Feature, index: int | None, segment: Segment) -> Ref:
    """The ref a segment names under `feature` (instance `index`, or every
    instance): a role, a keyed side, a derived ref or a selector."""
    if isinstance(feature, Cut):
        return _cut_role(feature, segment)
    if isinstance(feature, Meeting):
        raise _NotThere(f"{feature.path} is a meeting: it has no faces; measure it ({feature.path}.volume, .area, "
                        f".center, bbox({feature.path})), or the faces a cut by it made ({feature.a.path}.cut_by[...])")
    name, bracket, call = segment
    owner = feature.path if index is None else f"{feature.path}[{index}]"
    if call is not None:
        return _selector(feature if index is None else feature[index], call)
    derived = _derived_roles(feature).get(name)
    if derived is not None and bracket is not None and index is None:
        sources = [_resolve(root, _parse_all(item)) for item in _split(bracket)]
        if len(sources) != derived or not all(isinstance(r, Ref) for r in sources):
            raise _NotThere(f"{owner}.{name}[...] takes {derived} face path{'s' if derived > 1 else ''}")
        return Ref(feature, name, sources[0] if derived == 1 else tuple(sources))
    if name in _absent(feature) and isinstance(feature, Skin):
        why = ("that end of the Skin is a tip (a point)" if name in ("start", "end") and feature.tips[name == "end"]
               else "the Skin is open there (its rim is rim)" if name == feature.open
               else "only a hollow Skin (wall=) has it" + (", open at an end (open=)" if name == "rim" else ""))
        raise _NotThere(f"{owner} has no face '{name}': {why}")
    if name in _absent(feature) and isinstance(feature, Sweep):
        raise _NotThere(f"{owner} has no face '{name}': a Sweep along a closed spine is a ring, with no start or end")
    if name in _absent(feature):
        raise _NotThere(f"{owner} has no face '{name}': a full (360deg) Revolve has no start or end; name a segment "
                        f"with key= in the profile and use its side, {owner}.side[key]")
    if name not in _role_names(feature):
        raise _NotThere(f"{owner} has no face {name!r} (faces: {role_listing(feature)})")
    if bracket is None:
        return getattr(feature, name) if isinstance(feature, Split) else Ref(feature, name, index=index)
    if isinstance(feature, Grow) and name in ("keep", "side"):
        return _grow_role(feature, name, bracket, index, owner)
    if isinstance(feature, StepFile) and name == "faces":
        if bracket not in feature.points:
            raise _NotThere(f"{owner}.faces has no {bracket!r} (named faces: {', '.join(feature.points) or 'none'})")
        return feature.faces[bracket]
    if name != "side" or not isinstance(feature, (Extrude, Revolve, Loft, Sweep)):
        raise _NotThere(f"{owner}.{name} takes no [...]: a key names one face of an Extrude's, Revolve's, Loft's or "
                        f"Sweep's side (side[+u]), or a Grow's keep[i] or side[k]; {owner}.{name} names all its "
                        "faces")
    if isinstance(feature, (Loft, Sweep)) and not feature.keyed:
        raise _NotThere(f"{owner}.side has no key {bracket!r}: its sections have different keys, so its sides are "
                        "only side")
    keys = feature.keys if isinstance(feature, (Loft, Sweep)) else feature.sketch.keys
    if isinstance(feature, Loft) and not keys:
        raise _NotThere(f"{owner}.side has no key {bracket!r}: its sections are circles, with one side: use side")
    if not keys:
        raise _NotThere(f"{owner}.side has no key {bracket!r}: a circle has one side: use side")
    key = next((k for k in keys if str(k) == bracket), None)
    if key is None:
        raise _NotThere(f"{owner}.side has no key {bracket!r} (keys: {', '.join(map(str, keys))})")
    return Ref(feature, "side", key=key, index=index)


def _grow_role(feature: Grow, name: str, bracket: str, index: int | None, owner: str) -> Ref:
    """A `Grow`'s keyed face: `keep[i]` (the side faces on keep i's outline) or `side[k]` (region segment k's face,
    as its lints and `query` print it)."""
    n = len(feature.keeps)
    if not re.fullmatch(r"\d+", bracket.strip()):
        raise _NotThere(f"{owner}.{name}[...] takes a whole number, as in {owner}.{name}[0], got {bracket!r}")
    k = int(bracket)
    if name == "keep" and k >= n:
        raise _NotThere(f"{owner}.keep has {n} keep{'s' if n != 1 else ''}"
                        + (f": keep[0] to keep[{n - 1}]" if n else " (keep=[])") + f", not keep[{k}]")
    return Ref(feature, name, key=k, index=index)


def _parse_all(text: str) -> list[Segment]:
    segments, end = _parse(text)
    if end != len(text):
        raise _Syntax(f"unexpected {text[end]!r} in {text!r}")
    return segments


def _child_pattern(part: Part, children: dict, name: str, raw: str) -> Part:
    """`name[raw]`, a part-pattern instance of `part`."""
    found = children.get(f"{name}[{raw}]")
    if found is not None:
        return found
    count = sum(1 for key in children if key.startswith(f"{name}[") and key.endswith("]"))
    _index(f"{part.path}.{name}", raw, count, "instances")
    raise _NotThere(f"{part.path}.{name}[{raw}]: no such instance")


def _walk(root: Part, segments: list[Segment]):
    """The part, feature, instance, datum, ref or port `segments` (a full
    path) lead to. Raises `_NotThere` (with why) or returns None (no match)."""
    prefix = root.path.split(".")
    names = [s[0] for s in segments[: len(prefix)]]
    if names != prefix or any(s[1] is not None or s[2] is not None for s in segments[: len(prefix)]):
        return None
    current: object = root
    for segment in segments[len(prefix):]:
        name, bracket, call = segment
        if isinstance(current, Port) and current.kind == "part" and isinstance(current.ref, Part):
            current = current.ref  # A1: an export stands for the part it exports (`plotter.x.pen.bore`)
        if isinstance(current, Part):
            features, children, ports, _ = part_state(current)
            if call is not None:
                return None
            if name == "cut_by" and name not in children and not any(f.name == name for f in features) \
                    and name not in ports:
                current = _target_cut_by(current, bracket)
                continue
            if bracket is not None:
                if any(key.startswith(f"{name}[") for key in children):
                    current = _child_pattern(current, children, name, bracket)
                    continue
                port = ports.get(name)
                if port is not None and port.kind == "part" and isinstance(port.ref, PartPattern):
                    current = port[_index(str(port), bracket, port.ref.count, "instances")]  # A1: an exported pattern
                    continue
                feature = next((f for f in features if f.name == name), None)
                if feature is None:
                    return None
                drill = feature.__dict__.get("_matched")
                if drill is not None and not feature.at_given:  # matched holes spec §3: placed by the drill
                    raise _NotThere(f"{feature.path} is drilled by {drill.assembly.path}'s drill(), which has not "
                                    f"run: its holes are found when the build gets that far (fix its errors first)")
                if feature.pattern_count is None and isinstance(feature, Holes) and len(feature.at) > 1:
                    current = Hole(feature, _index(feature.path, bracket, len(feature.at), "holes"))
                    continue
                if feature.pattern_count is None:
                    raise _NotThere(f"{feature.path} is not a pattern, so it takes no [{bracket}]")
                noun = "datums" if isinstance(feature, DatumPattern) else "instances"
                current = feature[_index(feature.path, bracket, feature.pattern_count, noun)]
                continue
            # as attribute access does: features and parts first, then ports; `origin` is every part's own
            found = next((f for f in features if f.name == name), None)
            if found is None:
                found = children.get(name)
            if found is None:
                found = ports.get(name)
            if found is None and name == "origin":
                found = current.origin
            if found is None and isinstance(current.__dict__.get(name), PartPattern):
                found = current.__dict__[name]  # a whole part pattern (`bookshelf.posts`): its instances are children
            if found is None:
                return None
            current = found
        elif isinstance(current, FeatureInstance):
            if not isinstance(current.feature, Datum):
                current = _role(root, current.feature, current.index, segment)
                continue
            return None
        elif isinstance(current, Feature) and not isinstance(current, Datum):
            current = _role(root, current, None, segment)
        else:  # a ref, a port, a datum: nothing below
            return None
    return current


def _resolve(root: Part, segments: list[Segment]) -> object:
    found = _walk(root, segments)
    if found is None:
        raise _NotThere("")
    return found


def _listed_roles(feature: Feature) -> list[str]:
    """A feature's role names as `valid_paths` lists them: the declared
    ones (a Box's aliases), then every other name (canonical, keyed)."""
    declared = [name for name in feature.declared_roles() if name not in _absent(feature)]
    return declared + [name for name in feature.role_names() if name not in declared]


def _first_piece(feature: Feature) -> str | None:
    """A split's first piece by source, `post.split.below[post.stock.side[+u]]`
    (its first face ref that is not a selector: what a selector picks is
    known only once evaluated), or None."""
    if not isinstance(feature, Split):
        return None
    ref = next((r for r in feature.faces if not isinstance(r, SelectorRef)), None)
    return None if ref is None else str(Ref(feature, "below", ref))


def valid_paths(root: Part) -> list[str]:
    """Every plain path under `root`, in tree order: each part, its features
    and their face refs (aliases, then canonical names and keyed sides; for
    a pattern also its first instance and that instance's refs,
    `standoffs[0].top`; for a datum pattern its first datum; for a split
    its first piece by source, `split.below[<first face>]`), its ports,
    then its children (each part-pattern instance). Other derived refs and
    selectors are left out: they depend on the evaluated body."""
    out = [root.path]

    def walk(part: Part) -> None:
        features, children, ports, _ = part_state(part)
        for feature in features:
            if isinstance(feature, Meeting):
                out.append(feature.path)
                continue
            if isinstance(feature, Cut):
                out.append(feature.path)
                out.append(str(feature.faces))
                out.extend(str(feature.cut_by(key)) for key in feature.keys)
                out.extend(f"{feature.target.path}.cut_by[{key}]" for key in feature.keys)
                continue
            roles = _listed_roles(feature)
            out.append(feature.path)
            out.extend(f"{feature.path}.{role}" for role in roles)
            piece = _first_piece(feature)
            if piece is not None:
                out.append(piece)
            if feature.pattern_count is not None:
                out.append(f"{feature.path}[0]")
                out.extend(f"{feature.path}[0].{role}" for role in roles)
        out.extend(str(p) for p in ports.values())
        for child in children.values():
            out.append(child.path)
            walk(child)

    walk(root)
    return list(dict.fromkeys(out))


def resolve(root: Part, path: str) -> "Part | Feature | FeatureInstance | Ref | Port":
    """The part, feature (a datum included), feature or datum instance,
    face ref, selector, origin or port at the full dotted `path` under
    `root` (see the module docstring). Raises `unknown-path`, with close
    matches from `valid_paths(root)` and why when known, for anything else."""
    found, why = _lookup(root, path)
    if found is None:
        raise _unknown(root, path, why)
    return found


def _lookup(root: Part, path) -> tuple[object, str | None]:
    """`(what the full path names, None)`, or `(None, why not)`, why None when only nothing matched."""
    if not isinstance(path, str):
        return None, f"a path is a string, got {type(path).__name__}"
    try:
        parsed, end = _parse(path)
        if end != len(path):
            raise _Syntax(f"unexpected {path[end]!r} at character {end + 1}")
        return _walk(root, parsed), None
    except (_Syntax, _NotThere) as err:
        return None, str(err)


def _unknown(root: Part, path, why: str | None, relative: bool = False) -> UnknownPathError:
    """`unknown-path` for `path` under `root`: why when known, then close matches from `valid_paths(root)`, else
    where paths start. A `relative` path (the root's name left out) is matched against the paths with the root's
    name left out too, so the shared prefix does not make every sibling look close (`nope`, `bookshelf.spare`);
    when that finds nothing, against the full paths (a misspelt root's name, `bookshef.posts[1]`)."""
    text = path if isinstance(path, str) else repr(path)
    close = []
    if isinstance(path, str):
        paths, prefix = valid_paths(root), f"{root.path}."
        if relative:
            under = {p[len(prefix):]: p for p in paths if p.startswith(prefix)}
            close = [under[p] for p in difflib.get_close_matches(text, list(under), n=3, cutoff=0.6)]
        close = close or difflib.get_close_matches(text, paths, n=3, cutoff=0.6)
    hint = f" ({why})" if why else ""
    hint += f"; did you mean {', '.join(close)}?" if close else f"; paths start with '{root.path}'"
    return UnknownPathError(f"no part, feature, face or port under {root.path} at this path{hint}",
                            path=text, why=why, hint=hint)


def resolve_from_root(root: Part, text: str) -> "tuple[str, Part | Feature | FeatureInstance | Ref | Port]":
    """`(full path, what it names)` of `text`: a full path under `root`, else one relative to the root (the root's
    name left out). When both fail, the error is the path as written, with the relative try's reason
    (`bookshelf.posts has 4 instances (0-3)`: the path got as far as a bracket gone wrong) and close matches from
    under the root; a malformed path keeps the full try's reason, whose offsets are in the text as written."""
    found, why = _lookup(root, text)
    if found is not None:
        return text, found
    if not isinstance(text, str) or text == root.path or text.startswith(root.path + "."):
        raise _unknown(root, text, why)
    full = f"{root.path}.{text}"
    found, under = _lookup(root, full)
    if found is not None:
        return full, found
    raise _unknown(root, text, why or under, relative=True)
