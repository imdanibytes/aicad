"""The one error base. Every exception aicad raises is an `AicadError`: it
carries a kebab-case `code`, the `path` of the thing at fault, and the
`source` (`file.py:LINE`) in the user's part file that it came from.

Pure Python: never imports OCP or `aicad.kernel`."""
import contextlib
import functools
import inspect
import math
import os
import sys
import sysconfig
from aicad.run_context import kit_record as _kit_record

_PACKAGE = os.path.dirname(os.path.abspath(__file__)) + os.sep

# The end of every refusal that touches the addressing page's rules (`aicad.help.pages`). Here, not on the page: a
# refusal can be a check's cached message, so the cache keys this module's bytes, and not the help pages' (`aicad.cache`).
ADDRESSING = " (aicad help addressing)"


@contextlib.contextmanager
def kit_recording(frame, source: str | None):
    """While a kit's part records from `frame` (its `record()`), `caller_source()` answers `source` for anything
    made there: None ends it (a user's part recording inside a kit's)."""
    token = _kit_record.set(None if frame is None else (frame, source))
    try:
        yield
    finally:
        _kit_record.reset(token)


def in_aicad(filename: str) -> bool:
    """Whether a code object's `filename` is one of aicad's own files."""
    return filename.startswith(_PACKAGE)


@functools.lru_cache(maxsize=1)
def _library_roots() -> tuple[str, ...]:
    paths = sysconfig.get_paths()
    roots = {paths[key] for key in ("stdlib", "platstdlib", "purelib", "platlib") if paths.get(key)}
    return tuple(os.path.join(os.path.realpath(r), "") for r in roots)


@functools.lru_cache(maxsize=512)
def frame_kind(filename: str) -> str | None:
    """"aicad", "user", or None for frames to skip (no real file, standard
    library, installed packages)."""
    if in_aicad(filename):
        return "aicad"
    if filename.startswith("<") or os.path.realpath(filename).startswith(_library_roots()):
        return None
    return "user"


def raised_where(err: BaseException) -> tuple[bool, str | None]:
    """`(is_user, source)` of a raised error: whether the innermost aicad or user frame of its traceback is the
    user's, and the innermost user frame's `file:LINE` (None for none)."""
    kinds = []
    tb = err.__traceback__
    while tb is not None:
        kind = frame_kind(tb.tb_frame.f_code.co_filename)
        if kind is not None:
            kinds.append((kind, f"{tb.tb_frame.f_code.co_filename}:{tb.tb_lineno}"))
        tb = tb.tb_next
    users = [where for kind, where in kinds if kind == "user"]
    return bool(kinds) and kinds[-1][0] == "user", users[-1] if users else None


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
        if not in_aicad(filename) and not filename.startswith("<") and filename not in skip:
            return f"{filename}:{frame.f_lineno}"
        frame = frame.f_back
    return None


_BINDING = ("got an unexpected keyword argument", "required positional argument", "required keyword-only argument",
            "positional argument but", "positional arguments but", "got multiple values for argument")


def call_args_message(err: BaseException, fn, at_call: bool = True) -> str | None:
    """The plain-language message for `err` when it is Python refusing a call's arguments to aicad's `fn` (an
    unknown keyword, a missing or extra argument), naming what `fn` takes; else None. `at_call`: `err` was raised by
    the call itself (its traceback, from the frame that caught it, goes no deeper), not inside `fn`."""
    if not isinstance(err, TypeError) or not any(b in str(err) for b in _BINDING):
        return None
    if at_call and err.__traceback__ is not None and err.__traceback__.tb_next is not None:
        return None
    target = fn.__init__ if isinstance(fn, type) else fn
    name = fn.__name__ if isinstance(fn, type) else fn.__qualname__
    try:
        sig = inspect.signature(target)
    except (TypeError, ValueError):
        sig = None
    if sig is not None:
        params = [p.replace(annotation=inspect.Parameter.empty) for p in sig.parameters.values()]
        if isinstance(fn, type) and params and params[0].name == "self":
            params = params[1:]
        sig = sig.replace(parameters=params, return_annotation=inspect.Signature.empty)
    said = str(err).split("() ", 1)[-1]
    takes = "" if sig is None else f" It takes {name}{sig}" if said.endswith("?") else f"; it takes {name}{sig}"
    return f"{name}() {said}{takes}"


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
