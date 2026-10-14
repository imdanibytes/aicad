"""The one error base. Every exception aicad raises is an `AicadError`: it
carries a kebab-case `code`, the `path` of the thing at fault, and the
`source` (`file.py:LINE`) in the user's part file that it came from.

Pure Python: never imports OCP or `aicad.kernel`."""
import contextlib
import math
import os
import sys
from contextvars import ContextVar

_PACKAGE = os.path.dirname(os.path.abspath(__file__)) + os.sep

# The end of every refusal that touches the addressing page's rules (`aicad.help_pages`). Here, not on the page: a
# refusal can be a check's cached message, so the cache keys this module's bytes, and not the help pages' (`aicad.cache`).
ADDRESSING = " (aicad help addressing)"

# `(frame, source)` while a Part class of the aicad package records (a kit's ready-made part, `mech.SpurGear`,
# `wood.ButtHinge`; `core.part.Part.record`): its `record()` frame and the user's line that constructed it. A part
# records after the user's `build()` has returned, so below that frame the stack holds only aicad's caller (the CLI,
# a worker, a test), never the user's file (G1 Task 7, fix round 1).
_kit_record: ContextVar[tuple | None] = ContextVar("_kit_record", default=None)


@contextlib.contextmanager
def kit_recording(frame, source: str | None):
    """While a kit's part records from `frame` (its `record()`), `caller_source()` answers `source` for anything
    made there: None ends it (a user's part recording inside a kit's)."""
    token = _kit_record.set(None if frame is None else (frame, source))
    try:
        yield
    finally:
        _kit_record.reset(token)


def caller_source(skip: frozenset = frozenset()) -> str | None:
    """`file.py:LINE` of the innermost stack frame outside the aicad package
    (the user's part file). Frames without a real file (`<string>`, e.g. a
    dataclass-generated `__init__`) are skipped too, as are frames of the
    files in `skip`. While a kit's ready-made part records (`kit_recording`),
    a user frame above its `record()` (a user's subclass, a callback) still
    wins; reaching that `record()` answers the line that constructed the
    part. Cheap: no `inspect.stack()`."""
    kit = _kit_record.get()
    stop = kit[0] if kit is not None else None
    frame = sys._getframe(1)
    while frame is not None:
        if frame is stop:
            return kit[1]
        filename = frame.f_code.co_filename
        if not filename.startswith(_PACKAGE) and not filename.startswith("<") and filename not in skip:
            return f"{filename}:{frame.f_lineno}"
        frame = frame.f_back
    return None


def _plain(value):
    """A JSON-safe form of a `measured`/`expected` value: `None`, bools,
    numbers and strings pass through, except a NaN or infinite float, which
    becomes `None` (JSON has no such numbers); lists and tuples become lists and
    dicts become dicts with string keys (recursively); a value with a
    `to_plain()` method becomes its structured form (a Quantity `{"value": 2.0,
    "unit": "mm"}`, a Bound `{"op": ">=", "value": ...}`); anything else,
    such as a feature (its path), becomes `_text(value)`."""
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, (list, tuple)):
        return [_plain(v) for v in value]
    if isinstance(value, dict):
        return {k if isinstance(k, str) else _text(k): _plain(v) for k, v in value.items()}
    to_plain = getattr(type(value), "to_plain", None)
    if callable(to_plain):
        return _plain(to_plain(value))
    return _text(value)


def _text(value) -> str:
    """How a value reads in a message and the text form: the same rendering
    as `_plain`, as one string (`(10mm, 20mm)`, `part.body`)."""
    if isinstance(value, str):
        return value
    if isinstance(value, tuple):
        inner = ", ".join(_text(v) for v in value)
        return f"({inner},)" if len(value) == 1 else f"({inner})"
    if isinstance(value, list):
        return "[" + ", ".join(_text(v) for v in value) + "]"
    if isinstance(value, dict):
        return "{" + ", ".join(f"{_text(k)}: {_text(v)}" for k, v in value.items()) + "}"
    return str(value)


class AicadError(Exception):
    """`str(err)` is `"<path>: <message>"`, or just the message without a path."""

    code = "error"

    def __init__(
        self,
        message: str,
        *,
        path: str | None = None,
        code: str | None = None,
        source: str | None = None,
        measured=None,
        expected=None,
    ):
        super().__init__(message)
        self.message, self.path, self.source = message, path, source
        self.measured, self.expected = measured, expected
        if code is not None:
            self.code = code

    def __str__(self) -> str:
        return f"{self.path}: {self.message}" if self.path else self.message

    def to_dict(self) -> dict:
        return {
            "level": "error",
            "code": self.code,
            "path": self.path,
            "source": self.source,
            "message": self.message,
            "measured": _plain(self.measured),
            "expected": _plain(self.expected),
        }


class UnknownRoleError(AicadError, AttributeError):
    """An unknown face role, feature, part or port. Also an `AttributeError`,
    so `hasattr()` and `getattr(obj, name, default)` keep working."""

    code = "unknown-role"
