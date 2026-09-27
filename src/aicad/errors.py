"""The one error base. Every exception aicad raises is an `AicadError`: it
carries a kebab-case `code`, the `path` of the thing at fault, and the
`source` (`file.py:LINE`) in the user's part file that it came from.

Pure Python: never imports OCP or `aicad.kernel`."""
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
    """Quantities render as strings (`2mm`); anything else is left as is."""
    from aicad.core.units import Quantity  # pure Python; imported late to avoid a cycle

    return str(value) if isinstance(value, Quantity) else value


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
