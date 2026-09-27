"""Compiler diagnostics (spec §4.2) in the structured form of spec §4.3.

A `Diagnostic` is data, not an exception: lints return lists of them, and
`to_dict()` gives the JSON-ready form the CLI and MCP output use.

Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass

from aicad.errors import AicadError, _plain

ERROR = "error"
WARNING = "warning"
INFO = "info"
LEVELS = (ERROR, WARNING, INFO)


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
