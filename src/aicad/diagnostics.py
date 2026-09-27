"""Compiler diagnostics (spec §4.2) in the structured form of spec §4.3.

A `Diagnostic` is data, not an exception: lints return lists of them, and
`to_dict()` gives the JSON-ready form the CLI and MCP output use.

Pure Python: never imports OCP or `aicad.kernel`."""
import os
from dataclasses import dataclass

from aicad.errors import AicadError, _plain

ERROR = "error"
WARNING = "warning"
INFO = "info"
LEVELS = (ERROR, WARNING, INFO)

# Codes `Part.allow()` may suppress: the lints, which report on geometry that
# still built. Every other code (an error raised while recording or
# evaluating, e.g. `invalid-solid`) stops the build and cannot be allowed.
ALLOWABLE = ("thin-wall", "potential-overhang", "exceeds-build-volume", "fragile-reference", "unused-port")
# Known error codes that stop the build (spec §4.2 plus the ones aicad adds),
# named when `allow()` refuses one.
STOPPING = frozenset({
    "invalid-solid", "no-effect", "feature-failed", "encapsulation", "port-mismatch", "reference-cardinality",
    "not-planar", "model-error", "unknown-role", "unknown-param", "duplicate-name", "unit-mismatch",
    "invalid-size", "unknown-hardware", "unknown-reference", "missing-frame", "bad-profile",
    "user-code-error", "allow-needs-reason", "cannot-allow",
})


@dataclass(frozen=True)
class Diagnostic:
    """One finding about a part. `path` is the part at fault (for geometric
    lints, the part that owns the body) and `source` its `file.py:LINE`.
    `measured`/`expected` may be Quantities (rendered with units by
    `to_dict()`) or strings; `location` is a world-space (x, y, z) point in
    mm for highlighting. `suppressed_reason` is set when the author allowed
    this code with a reason."""

    level: str
    code: str
    path: str
    message: str
    source: str | None = None
    measured: object = None
    expected: object = None
    location: tuple[float, float, float] | None = None
    suppressed_reason: str | None = None

    def __post_init__(self):
        if self.level not in LEVELS:
            raise AicadError(
                f"diagnostic level must be one of {', '.join(LEVELS)}, got {self.level!r}",
                path=self.path, code="bad-diagnostic",
            )

    def to_dict(self) -> dict:
        return {
            "level": self.level,
            "code": self.code,
            "path": self.path,
            "source": self.source,
            "message": self.message,
            "measured": _plain(self.measured),
            "expected": _plain(self.expected),
            "location": list(self.location) if self.location is not None else None,
            "suppressed_reason": self.suppressed_reason,
        }


# --- text form (spec §4.3) ----------------------------------------------------------------


def sort_diagnostics(diagnostics) -> list[Diagnostic]:
    """Errors, then warnings, then info; stable (tree order) within a level."""
    return sorted(diagnostics, key=lambda d: LEVELS.index(d.level))


def _display_source(source: str | None) -> str:
    """`file.py:LINE` with the file relative to the working directory when it
    lies under it; otherwise as given. `-` when there is no source."""
    if not source:
        return "-"
    file, sep, line = source.rpartition(":")
    if not sep or not line.isdigit() or not os.path.isabs(file):
        return source
    cwd = os.getcwd()
    for f, base in ((file, cwd), (os.path.realpath(file), os.path.realpath(cwd))):
        if os.path.commonpath([f, base]) == base:
            return f"{os.path.relpath(f, base)}:{line}"
    return source


def _count(n: int, noun: str) -> str:
    return f"{n} {noun}" if n == 1 else f"{n} {noun}s"


def format_result(result) -> str:
    """The compact text form of a `BuildResult`: one line per item, errors,
    then failed checks, then warnings, then info (passed checks are not
    listed), columns separated by two spaces and left-aligned; the last line
    is `ok` or `FAILED — 1 error, 1 failed check, 2 warnings` (allowed
    diagnostics are listed with their reason but not counted)."""
    diags = sort_diagnostics(result.diagnostics)
    failed = [c for c in result.checks if not c.passed]

    def diag_row(d: Diagnostic) -> tuple[str, ...]:
        message = d.message if d.suppressed_reason is None else f"{d.message} [allowed: {d.suppressed_reason}]"
        return (_display_source(d.source), d.path, d.level, d.code, message)

    rows = [diag_row(d) for d in diags if d.level == ERROR]
    rows += [(_display_source(c.source), c.path, "FAIL", c.name, c.message) for c in failed]
    rows += [diag_row(d) for d in diags if d.level != ERROR]

    lines = []
    if rows:
        widths = [max(len(row[i]) for row in rows) for i in range(len(rows[0]) - 1)]
        for row in rows:
            cells = [cell.ljust(width) for cell, width in zip(row, widths)] + [row[-1]]
            lines.append("  ".join(cells).rstrip())

    unsuppressed = [d for d in diags if d.suppressed_reason is None]
    errors = sum(d.level == ERROR for d in unsuppressed)
    warnings = sum(d.level == WARNING for d in unsuppressed)
    if result.ok:
        lines.append("ok")
    else:
        counts = [_count(n, noun) for n, noun in ((errors, "error"), (len(failed), "failed check"),
                                                  (warnings, "warning")) if n]
        lines.append("FAILED — " + ", ".join(counts))
    return "\n".join(lines)
