"""The determinism check (spec §5.4): `build()` and `checks()` must not use
randomness, the clock, network access, or file reads outside the project.
`check_determinism` builds a part twice, each time as a fresh import (like
`aicad test --determinism`), and compares geometry fingerprints, reporting
`nondeterministic-build` if they differ.

This is orchestration, so unlike `aicad.core` it may import the kernel and
`aicad.project`."""
from aicad.core.part import source_of
from aicad.diagnostics import ERROR, Diagnostic
from aicad.kernel.evaluate import Built
from aicad.kernel.fingerprint import describe, fingerprint
from aicad.project import build_file

CODE = "nondeterministic-build"

_EXPLANATION = "build() must not use randomness, the clock, or files outside the project"


def _sources(built: Built, out: dict[str, str | None] | None = None) -> dict[str, str | None]:
    """`part path -> its _source`, for every solid-bearing part in `built`."""
    out = {} if out is None else out
    if built.body is not None:
        out[built.part.path] = source_of(built.part)
    for child in built.children.values():
        _sources(child, out)
    return out


# Two `describe()` values closer than this (relative to the value, and
# absolute below 1) are the same: `describe()` rounds to 1e-6, so a value
# that moved by far less can still round up in one build and down in the
# other.
_TOLERANCE = 1e-6


def _close(a, b) -> bool:
    """Whether two `describe()` values agree: floats within `_TOLERANCE`
    (`abs(a - b) <= 1e-6 * max(1, |a|)`), lists and dicts element by
    element, anything else by equality."""
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool):
        return abs(a - b) <= _TOLERANCE * max(1.0, abs(a))
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        return len(a) == len(b) and all(_close(x, y) for x, y in zip(a, b))
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(_close(a[k], b[k]) for k in a)
    return a == b


def _first_face_difference(a: dict, b: dict) -> str | None:
    for key in ("surface", "area", "centroid", "normal", "tags"):
        if not _close(a[key], b[key]):
            return f"face {key} differs between two builds ({a[key]} vs {b[key]})"
    return None


def _first_difference(a: list[dict], b: list[dict]) -> tuple[str, str] | None:
    """`(part path, message)` of the first entry the two `describe()` lists
    disagree on beyond the rounding tolerance (`_close`), or None if they
    agree."""
    if len(a) != len(b):
        return "<root>", f"solid count differs between two builds ({len(a)} vs {len(b)})"
    for entry_a, entry_b in zip(a, b):
        path = entry_a["path"]
        if path != entry_b["path"]:
            return path, f"part path differs between two builds ({path!r} vs {entry_b['path']!r})"
        if not _close(entry_a["volume"], entry_b["volume"]):
            return path, f"volume differs between two builds ({entry_a['volume']} vs {entry_b['volume']})"
        if not _close(entry_a["bounds"], entry_b["bounds"]):
            return path, f"bounding box differs between two builds ({entry_a['bounds']} vs {entry_b['bounds']})"
        faces_a, faces_b = entry_a["faces"], entry_b["faces"]
        if len(faces_a) != len(faces_b):
            return path, f"face count differs between two builds ({len(faces_a)} vs {len(faces_b)})"
        for face_a, face_b in zip(faces_a, faces_b):
            message = _first_face_difference(face_a, face_b)
            if message is not None:
                return path, message
    return None


def check_determinism(target: str, *, overrides: dict[str, str] | None = None, root=None) -> list[Diagnostic]:
    """Load `target` (as `aicad.project.build_file` does) and build it
    twice, each a fresh import, without the model's checks: only the
    geometry is compared, and on a machine the checks are most of a build
    (`checks=False`, as `measure` and `render` build). If either build
    fails with an error (it has no `built`: an unsuppressed error stopped
    it), its own diagnostics are returned unchanged. Warnings do not stop
    the comparison: those builds still made geometry. Otherwise, if the two builds'
    fingerprints match, returns `[]`. If they don't, the two `describe()`
    outputs are compared with a tolerance (`_close`), so values that only
    straddle a rounding boundary are not a false alarm: `[]` when they
    agree, else a single error `Diagnostic` (`nondeterministic-build`), at
    the part's source, naming the first differing entry."""
    first = build_file(target, overrides=overrides, root=root, checks=False)
    if first.built is None:
        return first.diagnostics
    second = build_file(target, overrides=overrides, root=root, checks=False)
    if second.built is None:
        return second.diagnostics

    if fingerprint(first.built) == fingerprint(second.built):
        return []

    diff = _first_difference(describe(first.built), describe(second.built))
    if diff is None:
        return []
    path, detail = diff
    source = _sources(first.built).get(path, source_of(first.built.part))
    message = f"{path}: {detail}; {_EXPLANATION}"
    return [Diagnostic(ERROR, CODE, path, message, source=source)]
