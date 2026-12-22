"""A build's cached verdicts: its lint diagnostics and check results.

`aicad._build` stores them in the build cache under a key over the whole
evaluated tree (`BuildCache.verdict_key`: the root part's key, which covers
every part, cut, source file and the aicad source, plus the full profile and
`debug`), so a build whose every part hits does not lint and check again:
on a gearbox that is about 10s before every render, export or measure.

An entry is JSON (never a pickle). A value that cannot be stored exactly
(a check's `measured` that is not plain data, a `Quantity` or a `Bound`)
leaves the build's verdicts unstored: they are computed every time, as
before. A card's `Sourced` value (a drive's torque, a check's input) is
stored as its plain quantity, which it equals and prints as (G2b: before,
it left every drive's verdicts unstored). A diagnostic's `flags` (what `allow(code, on=x)` matches: recorded
ports and tags, compared by identity) is stored as which of the tree's
scoped allows covered it (`aicad.allows.scoped_allows`, in tree order), the same
on every build under one key; it loads as `Covered`. Its `subject` (the names
of what it flags) is stored as it is.

A check (or a card rule, or a `build()` inside one) may read project data
with `read_project_file` after the keys were made, so no key holds it: the
entry lists each such read, `[root, path, sha256]` (the path as given,
before links are followed; None for a file outside the root or that could
not be read), and loads only while every listed path still reads the same
as `read_project_file` would read it; any other is a miss. The paths are
absolute, which is safe because each part key holds its load root: a
project copied with its cache is keyed apart from the original.

The check cache (`aicad.check_cache`) stores each check's result on its own
in the same form (`dump_check`, `load_check`), with the project files that
check read, for a build whose whole verdicts miss.

Pure Python: never imports OCP or the kernel."""
import hashlib
import json
from pathlib import Path

import numpy as np

from aicad.checks import CheckResult, Input
from aicad.core.units import Bound, Quantity
from aicad.diagnostics import Diagnostic
from aicad.run_context import verdict_reads as _reads  # noqa: F401  (kernel.measure.run sets it)

FORMAT = 9  # 2: the project files the checks read; 3: a check's marks and local location (L1); 4: a check's warns;
# 5: a check's trail (plan item 14); 6: a check's level (the form it was measured at)
# and inputs (G2b); 7: a diagnostic's subject (findings and allows round two); 8: a diagnostic flagging nothing
# stored as such (`covered` null), loading with no flags, apart from one whose flags no scoped allow covered;
# 9: a passing sweep's closest pair (W2)


class Covered(frozenset):
    """A loaded diagnostic's `flags`: the indices of the scoped allows
    (`aicad.allows.scoped_allows`) its flags were covered by when it was stored.
    Empty for one whose flags none covered: it still flagged something (a
    diagnostic that flagged nothing loads with plain empty flags), so an allow
    on its part does not cover it by path (`aicad.allows.apply_allows`)."""


class _Unstorable(Exception):
    """A value with no exact JSON form: the verdicts are not stored."""


def _value(v):
    if isinstance(v, np.generic):  # a reading straight from an array: the plain number it is, exactly
        v = v.item()
    kind = type(v)
    if v is None or kind in (bool, int, float, str):
        return v
    if kind in (tuple, list):
        return {"t" if kind is tuple else "l": [_value(x) for x in v]}
    if isinstance(v, Quantity):  # a card's `Sourced` too: it equals, and prints as, its plain quantity
        return {"q": [_value(v.value), v.dim]}
    if kind is Bound:
        return {"b": [v.op, _value(v.value)]}
    raise _Unstorable(kind.__name__)


def _back(v):
    if not isinstance(v, dict):
        return v
    (tag, body), = v.items()
    if tag == "t":
        return tuple(_back(x) for x in body)
    if tag == "l":
        return [_back(x) for x in body]
    if tag == "q":
        return Quantity(_back(body[0]), body[1])
    return Bound(body[0], _back(body[1]))


_DIAGNOSTIC = ("level", "code", "path", "message", "source", "measured", "expected", "location",
               "suppressed_reason", "cause", "detail", "subject")
_CHECK = ("name", "path", "status", "message", "measured", "expected", "source", "code", "location", "marks",
          "local_location", "warns", "trail", "level", "closest")


def _check_entry(c: CheckResult) -> dict:
    if c.broke:
        raise _Unstorable(f"{c.name} was not measured")
    return {**{f: _value(getattr(c, f)) for f in _CHECK}, "ports": [str(p) for p in c.ports],
            "inputs": [[i.name, _value(i.value), i.provenance, i.source] for i in c.inputs]}


def _check_back(c: dict) -> CheckResult:
    return CheckResult(**{f: _back(c[f]) for f in _CHECK}, ports=tuple(c["ports"]),
                       inputs=tuple(Input(n, _back(v), p, s) for n, v, p, s in c["inputs"]))


def dump(diagnostics: list[Diagnostic], checks: list[CheckResult], linted: bool,
         covered: list[list[int] | None], reads: list[list[str | None]]) -> bytes | None:
    """The entry for these verdicts; `covered[i]` the indices of the scoped
    allows covering `diagnostics[i]`'s flags (None for one flagging nothing); `reads` the project files read
    while they were computed (`_reads`). None when a value
    cannot be stored exactly."""
    try:
        return json.dumps({
            "format": FORMAT,
            "linted": linted,
            "reads": [list(r) for r in dict.fromkeys(tuple(r) for r in reads)],
            "diagnostics": [{**{f: _value(getattr(d, f)) for f in _DIAGNOSTIC}, "covered": c}
                            for d, c in zip(diagnostics, covered, strict=True)],
            "checks": [_check_entry(c) for c in checks],
        }, separators=(",", ":")).encode("utf-8")
    except _Unstorable:
        return None


def _unchanged(reads: list[list[str | None]]) -> bool:
    """Whether every listed project file reads as it did, resolved now as
    `read_project_file` resolves it (outside the root or unreadable: None)."""
    for root, path, digest in reads:
        full = Path(path).resolve()
        try:
            full.relative_to(root)
            now = hashlib.sha256(full.read_bytes()).hexdigest()
        except (ValueError, OSError):
            now = None
        if now != digest:
            return False
    return True


def load(data: bytes) -> tuple[list[Diagnostic], list[CheckResult], bool, list] | None:
    """`(diagnostics, checks, linted, reads)` of an entry; None for one that
    does not read (another format, or corrupt) or whose checks read a
    project file that has changed since."""
    try:
        entry = json.loads(data)
        if entry["format"] != FORMAT or not _unchanged(entry["reads"]):
            return None
        diagnostics = [Diagnostic(**{f: _back(d[f]) for f in _DIAGNOSTIC}, flags=frozenset() if d["covered"] is None else Covered(d["covered"]))
                       for d in entry["diagnostics"]]
        checks = [_check_back(c) for c in entry["checks"]]
        return diagnostics, checks, bool(entry["linted"]), entry["reads"]
    except Exception:  # builtin-ok: an entry that does not read is a miss
        return None


# --- one check's result (`aicad.check_cache`) ------------------------------------------------------------------------

CHECK_FORMAT = 4  # 2: a check's trail; 3: its level; 4: a passing sweep's closest pair (W2)


def dump_check(check: CheckResult, reads: list[list[str | None]]) -> bytes | None:
    """The check cache's entry for one result (`aicad.check_cache`), with the project files the check read
    (`_reads`); None when a value cannot be stored exactly."""
    try:
        return json.dumps({
            "check_format": CHECK_FORMAT,
            "reads": [list(r) for r in dict.fromkeys(tuple(r) for r in reads)],
            "check": _check_entry(check),
        }, separators=(",", ":")).encode("utf-8")
    except _Unstorable:
        return None


def load_check(data: bytes) -> tuple[CheckResult, list] | None:
    """`(result, reads)` of a check cache entry; None for one that does not read (another format, corrupt, not a
    check's) or whose check read a project file that has changed since."""
    try:
        entry = json.loads(data)
        if entry["check_format"] != CHECK_FORMAT or not _unchanged(entry["reads"]):
            return None
        return _check_back(entry["check"]), entry["reads"]
    except Exception:  # builtin-ok: an entry that does not read is a miss
        return None
