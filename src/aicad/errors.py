"""The one error base. Every exception aicad raises is an `AicadError`: it
carries a kebab-case `code`, the `path` of the thing at fault, and the
`source` (`file.py:LINE`) in the user's part file that it came from.

Pure Python: never imports OCP or `aicad.kernel`."""
import math
import os
import sys

_PACKAGE = os.path.dirname(os.path.abspath(__file__)) + os.sep


def caller_source() -> str | None:
    """`file.py:LINE` of the innermost stack frame outside the aicad package
    (the user's part file). Frames without a real file (`<string>`, e.g. a
    dataclass-generated `__init__`) are skipped too. Cheap: no `inspect.stack()`."""
    frame = sys._getframe(1)
    while frame is not None:
        filename = frame.f_code.co_filename
        if not filename.startswith(_PACKAGE) and not filename.startswith("<"):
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
