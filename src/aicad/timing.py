"""Developer timing: where a build, render or export spends its time.

With `AICAD_TIMING` in the environment each `span(name)` adds its wall
time to a per-name total, and at exit the process writes one table: per
name the calls, the total, the self time (the total less the spans opened
inside it) and the longest call, sorted by self time. `AICAD_TIMING=1`
prints it to stderr; any other value is a path the table is appended to as
one JSON line (`{"pid", "argv", "spans": {name: {"calls", "total_s",
"self_s", "max_s"}}}`), which is how the MCP server's build worker, whose
stderr the server keeps, is read. `aicad build` builds in a forked child
(`aicad.supervise`) that ends with `os._exit`, which runs no atexit hook:
the child calls `report()` itself, so either form gets the build's table.

Without it a span is one flag test and a shared no-op context: nothing is
timed, kept or written, and no output changes. `enable()` turns it on in
this process (a profiling script, a test).

For developers only: not in the user README or the skills.

Pure Python: never imports OCP or the kernel."""
import atexit
import json
import os
import sys
import time
from contextlib import contextmanager, nullcontext
from functools import wraps

ENV = "AICAD_TIMING"

_on = bool(os.environ.get(ENV))
_totals: dict[str, list] = {}  # name -> [calls, total, self, max]
_stack: list[list] = []  # open spans: [name, start, time spent in spans opened inside it]
_NULL = nullcontext()


def enabled() -> bool:
    return _on


def enable(on: bool = True) -> None:
    global _on
    _on = on


def reset() -> None:
    _totals.clear()
    _stack.clear()


@contextmanager
def _timed(name: str):
    frame = [name, time.perf_counter(), 0.0]
    _stack.append(frame)
    try:
        yield
    finally:
        _stack.pop()
        spent = time.perf_counter() - frame[1]
        row = _totals.setdefault(name, [0, 0.0, 0.0, 0.0])
        row[0] += 1
        row[1] += spent
        row[2] += spent - frame[2]
        row[3] = max(row[3], spent)
        if _stack:
            _stack[-1][2] += spent


def span(name: str):
    """A context timing its block under `name` (a no-op when timing is off)."""
    return _timed(name) if _on else _NULL


def timed(name: str):
    """A decorator: each call of the function is a `span(name)`."""
    def wrap(fn):
        @wraps(fn)
        def inner(*args, **kwargs):
            if not _on:
                return fn(*args, **kwargs)
            with _timed(name):
                return fn(*args, **kwargs)
        return inner
    return wrap


def snapshot() -> dict[str, dict]:
    """`{name: {"calls", "total_s", "self_s", "max_s"}}` so far."""
    return {name: {"calls": c, "total_s": round(t, 4), "self_s": round(s, 4), "max_s": round(m, 4)}
            for name, (c, t, s, m) in _totals.items()}


def table(spans: dict[str, dict] | None = None) -> str:
    spans = snapshot() if spans is None else spans
    rows = sorted(spans.items(), key=lambda kv: -kv[1]["self_s"])
    width = max((len(name) for name in spans), default=4)
    lines = [f"{'span':<{width}}  {'calls':>6}  {'total s':>8}  {'self s':>8}  {'max s':>8}"]
    lines += [f"{name:<{width}}  {r['calls']:>6}  {r['total_s']:>8.3f}  {r['self_s']:>8.3f}  {r['max_s']:>8.3f}"
              for name, r in rows]
    return "\n".join(lines)


def report() -> None:
    """Write the table as `AICAD_TIMING` says, now, and forget its rows, so a
    later call (the exit hook's) writes only what was timed since. Never
    raises. A process that ends with `os._exit` calls it first."""
    target = os.environ.get(ENV)
    if not _on or not _totals or not target:
        return
    try:
        if target == "1":
            print(f"aicad timing (pid {os.getpid()}):\n{table()}", file=sys.stderr)
        else:
            with open(target, "a", encoding="utf-8") as f:
                f.write(json.dumps({"pid": os.getpid(), "argv": sys.argv, "spans": snapshot()}) + "\n")
    except Exception:  # builtin-ok: timing is never an error of the command
        pass
    _totals.clear()  # not `_stack`: a span still open pops its frame when it ends


atexit.register(report)
