"""Fuzz isolation: run each generated fuzz example in a worker subprocess,
so a native OpenCascade crash is a finding, not the end of the run.

OCCT has native segfaults no Python code can catch (`test_known_crashes.py`
keeps each one found). In the test process one ends the whole pytest run
(it exits quietly with the signal's number, `tests/conftest.py`), and
Hypothesis cannot shrink it. `run(func, *args)` instead calls `func(*args)`
in a long-lived worker (`python -c "...; _serve()"`, a fresh interpreter,
started on first use and after each crash) and:

- returns what `func` returned;
- re-raises here the exception `func` raised there (unpickled, with the
  worker's traceback added as a note), so an invariant failure fails the
  test and Hypothesis shrinks it exactly as in process;
- when the worker dies (a crash), appends the call to `CRASH_LOG`
  (`tests/kernel/fuzz_crashes.jsonl`, gitignored: one JSON object a line,
  with `args` the `repr` of the arguments, e.g. a ready-to-paste fuzz
  program; `AICAD_FUZZ_CRASH_LOG` names another file), and classifies
  the crash by the last op `func` announced with `note(op)` and by where
  the crashing thread's Python stack stood (faulthandler's dump, which the
  worker writes to its stderr):
  - an op in `KNOWN_CRASHES` (OCCT's own faults), crashing at one of that
    op's `KNOWN_SITES` (the OCCT builder call itself), passes, with a
    `KnownCrashWarning` and a Hypothesis `event` (see
    `--hypothesis-show-statistics`), so the run goes on;
  - any other op (or none), or a known op crashing anywhere else (a query
    of ours on its result, a guard), raises `NativeCrash`, failing the
    test: a crash in extrude, revolve, loft, a boolean or an invariant
    check may be ours. Hypothesis shrinks it too (each shrink step that
    crashes restarts the worker, about a second).
- when the call runs longer than `timeout` seconds (`TIMEOUT`, 120 by
  default, `AICAD_FUZZ_TIMEOUT` sets another), a hang: OCCT can spin
  forever in native code. The worker's own watchdog
  (`faulthandler.dump_traceback_later`, which needs no GIL) dumps its
  stack and ends it at `timeout`; should that fail, this side kills the
  worker's whole process group `GRACE` seconds later. Either way the call
  is logged (`"hang": true`) and raises `FuzzHang`, a failure of its own:
  a hang is never a known crash, whatever its op. A worker whose test
  process died mid-call ends itself the same way, instead of spinning on.

`KNOWN_CRASHES` below is THE known-crash list. Add an op to it, or a site
to `KNOWN_SITES`, only with a program in `test_known_crashes.py` showing
OCCT crashing there.

When: always, under every profile; `AICAD_FUZZ_ISOLATE=0` runs in process
instead (for a debugger or a profiler). It is cheap (measured, M2b Task 4):
the four fuzz modules' five property tests under `ci` take 8.8s in process
and 9.4s isolated (one worker start, then about 1ms a call against
0.1-1s an example); the op fuzz under `fuzz`, seed 1, 183s and 181s.

`note(op)` is a no-op in process, so fuzz code can call it freely."""
import atexit
import base64
import faulthandler
import json
import linecache
import os
import pickle
import queue
import re
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import warnings
from importlib import import_module
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CRASH_LOG = Path(os.environ.get("AICAD_FUZZ_CRASH_LOG") or Path(__file__).resolve().parent / "fuzz_crashes.jsonl")
# Seconds one call may run before it is a hang (`run(timeout=)` overrides),
# and how much longer this side waits for the worker's own watchdog.
TIMEOUT = float(os.environ.get("AICAD_FUZZ_TIMEOUT") or 120)
GRACE = 10.0

# Ops in which OCCT itself is known to crash natively, with where. A crash
# whose last noted op is one of these, and whose Python stack stands at one
# of that op's `KNOWN_SITES`, is logged and passes.
KNOWN_CRASHES = {
    "fillet": "BRepFilletAPI_MakeFillet::Build: on thin shells, after fillets and chamfers, on loft-fused faces "
              "(test_known_crashes.py)",
    "shell": "BRepOffsetAPI_MakeThickSolid's MakeThickSolidByJoin: across split chamfers, holes through "
             "chamfers, after tapers (test_known_crashes.py)",
    "draft": "BRepOffsetAPI_DraftAngle::Build (in Draft_Modification::Perform, BRepTools::EvalAndUpdateTol): a "
             "face between chamfers, a face a revolved cone stands on (test_known_crashes.py)",
}

# Where in our code each known crash class's OCCT call is made: the
# crashing thread's Python stack (faulthandler's, innermost first) must
# begin with one of these chains, each frame `(file suffix, function,
# pattern its source line matches)`. The source line is read back
# (`linecache`), so the sites survive edits that move them. Only the
# builder call itself is known: a crash anywhere else in the op (a history
# query of ours on a bad result, a guard, an explanation) is a finding
# (review of the M2b hardening: the last note alone covered all of
# `faceops.draft` after its build).
KNOWN_SITES = {
    "fillet": [(("aicad/kernel/op_guards.py", "_shape_or_raise", r"\bop\.Build\(\)"),
                ("aicad/kernel/blend_ops.py", "fillet", r"\b_shape_or_raise\(op,"))],
    # `ops.shell` runs the join in `_join_shell` (the mouse: the smooth offset is its fallback)
    "shell": [(("aicad/kernel/blend_ops.py", "_join_shell", r"\bop\.MakeThickSolidByJoin\("),
               ("aicad/kernel/blend_ops.py", "shell", r"\b_join_shell\(")),
              (("aicad/kernel/blend_ops.py", "shell", r"\bop\.MakeThickSolidByJoin\("),)],
    "draft": [(("aicad/kernel/faceops.py", "draft", r"^\s*op\.Build\(\)\s*$"),)],
}


def known_site(op: str | None, stack: list[tuple[str, int, str]]) -> bool:
    """Whether a crash with `stack` (`python_stack`), in noted op `op`,
    stands at one of `op`'s `KNOWN_SITES`. No stack is never known."""
    for chain in KNOWN_SITES.get(op, ()):
        if len(stack) >= len(chain) and all(
                file.replace("\\", "/").endswith(suffix) and func == name
                and re.search(pattern, linecache.getline(file, line))
                for (file, line, func), (suffix, name, pattern) in zip(stack, chain)):
            return True
    return False


def where_text(stack: list[tuple[str, int, str]]) -> str:
    """The innermost frame of a crash stack, as `ops.py:92 in _shape_or_raise`."""
    if not stack:
        return "no Python stack"
    file, line, func = stack[0]
    return f"{file.replace(chr(92), '/').rsplit('/', 1)[-1]}:{line} in {func}"


class NativeCrash(AssertionError):
    """The worker died (a native crash) in an op not in `KNOWN_CRASHES`."""


class FuzzHang(AssertionError):
    """A call ran past its timeout (an OCCT hang, or ours); never known."""


class KnownCrashWarning(UserWarning):
    """A fuzz example crashed OCCT in a known crash class; logged, passed."""


def enabled() -> bool:
    return os.environ.get("AICAD_FUZZ_ISOLATE") != "0"


_emit = None  # set in the worker: sends one protocol line


def note(op: str, step: int | None = None) -> None:
    """Announce the op about to run: in a worker, the crash class if it dies."""
    if _emit is not None:
        _emit({"note": op, "step": step})


# Pickle only crosses the private pipes between the test process and the
# worker it started itself (same user, same code): nothing untrusted.
def _pack(obj) -> str:
    return base64.b64encode(pickle.dumps(obj)).decode("ascii")


def _unpack(text: str):
    return pickle.loads(base64.b64decode(text))


_FRAME = re.compile(r'^\s*File "(?P<file>.+)", line (?P<line>\d+) in (?P<func>\S+)\s*$')


def python_stack(text: str) -> list[tuple[str, int, str]]:
    """The crashing thread's Python stack from faulthandler's dump in
    `text` (a worker's stderr), innermost first: `(file, line, function)`
    per frame. For a watchdog's dump (a hang: `Timeout (…)!`, whose
    threads are all plain `Thread`), the first thread's. Empty when there
    is no dump."""
    lines = text.splitlines()

    def header(i, prefix):
        return lines[i].startswith(prefix) and lines[i].rstrip().endswith("(most recent call first):")

    start = next((i for i in range(len(lines)) if header(i, "Current thread")), None)
    if start is None:
        timeout = next((i for i, line in enumerate(lines) if line.startswith("Timeout (")), None)
        if timeout is not None:
            start = next((i for i in range(timeout + 1, len(lines)) if header(i, "Thread ")), None)
    if start is None:
        return []
    out = []
    for line in lines[start + 1:]:
        match = _FRAME.match(line)
        if match is None:
            break
        out.append((match["file"], int(match["line"]), match["func"]))
    return out


class _Worker:
    def __init__(self):
        fd, name = tempfile.mkstemp(prefix="aicad-fuzz-worker-", suffix=".log")
        self.stderr_path = Path(name)
        code = "from tests.kernel.fuzz_isolation import _serve; _serve()"
        self.proc = subprocess.Popen(
            [sys.executable, "-c", code], cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=fd, text=True, encoding="utf-8", bufsize=1, start_new_session=True)  # a group: kill_tree
        os.close(fd)
        self.lines: queue.Queue = queue.Queue()
        threading.Thread(target=self._read, daemon=True).start()
        ready = self.lines.get()
        if ready is None:
            raise RuntimeError(f"fuzz worker failed to start: {self.stderr_tail()}")

    def _read(self):
        for line in self.proc.stdout:
            self.lines.put(line)
        self.lines.put(None)

    def stderr_tail(self, lines=40) -> str:
        try:
            return "\n".join(self.stderr_path.read_text(errors="replace").splitlines()[-lines:])
        except OSError:
            return ""

    def call(self, func, args, kwargs, timeout):
        """(`"ok"`, value) | (`"raised"`, exception) | (`"crash"` or
        `"hang"`, info). A hang is the worker's watchdog ending it at
        `timeout` (status 1 after a `Timeout (…)!` dump), or no reply
        `GRACE` seconds after that, when the worker is killed here."""
        from aicad.client import kill_tree, signal_name, worker_returncode

        self.proc.stdin.write(_pack((func.__module__, func.__qualname__, args, kwargs, timeout)) + "\n")
        self.proc.stdin.flush()
        notes = []
        deadline = time.monotonic() + timeout + GRACE
        killed = False
        while True:
            try:
                line = self.lines.get(timeout=max(0.0, deadline - time.monotonic()))
            except queue.Empty:
                kill_tree(self.proc)
                killed = True
                break
            if line is None:
                break
            message = json.loads(line)
            if "note" in message:
                notes.append(message)
            elif "ok" in message:
                return "ok", _unpack(message["ok"])
            else:
                return "raised", _unpack(message["raised"])
        kill_tree(self.proc, after=10)  # it is ending by itself; whatever it started goes with it
        returncode = worker_returncode(self.proc.returncode)
        try:
            text = self.stderr_path.read_text(errors="replace")
        except OSError:
            text = ""
        watchdog = returncode == 1 and any(line.startswith("Timeout (") for line in text.splitlines())
        kind = "hang" if killed or watchdog else "crash"
        how = ("the worker did not answer and was killed" if killed else
               "the worker's watchdog ended it" if watchdog else None)
        return kind, {"signal": "no reply" if killed else signal_name(returncode), "notes": notes,
                      "stderr": self.stderr_tail(), "stack": python_stack(text), "how": how}

    def close(self):
        from aicad.client import kill_tree

        if self.proc.poll() is None:
            self.proc.stdin.close()
            try:
                self.proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                kill_tree(self.proc)
                self.proc.wait()
        self.stderr_path.unlink(missing_ok=True)


_worker: _Worker | None = None


def _close_worker():
    global _worker
    if _worker is not None:
        _worker.close()
        _worker = None


atexit.register(_close_worker)


def run(func, *args, isolate: bool | None = None, timeout: float | None = None, **kwargs):
    """`func(*args, **kwargs)`, in the fuzz worker when isolation is on
    (`isolate`, else `enabled()`), a hang after `timeout` seconds (else
    `TIMEOUT`; in process, none). `func` must be importable by its module
    and qualified name, and its arguments and result picklable."""
    global _worker
    if not (enabled() if isolate is None else isolate):
        return func(*args, **kwargs)
    if _worker is None or _worker.proc.poll() is not None:
        _close_worker()
        _worker = _Worker()
    try:
        kind, value = _worker.call(func, args, kwargs, TIMEOUT if timeout is None else timeout)
    except BaseException:  # e.g. Ctrl-C mid-call: the worker's next line would answer this call
        _close_worker()
        raise
    if kind == "ok":
        return value
    if kind == "raised":
        raise value
    _close_worker()
    last = value["notes"][-1] if value["notes"] else {"note": None, "step": None}
    op, stack = last["note"], value["stack"]
    hang = kind == "hang"
    known = not hang and op in KNOWN_CRASHES and known_site(op, stack)
    call = f"{func.__module__}:{func.__qualname__}"
    entry = {
        "time": time.strftime("%Y-%m-%dT%H:%M:%S"), "test": os.environ.get("PYTEST_CURRENT_TEST"),
        "call": call, "op": op, "step": last["step"], "known": known, "hang": hang, "signal": value["signal"],
        "args": repr(args) if not kwargs else repr((args, kwargs)),
        "ops": [n["note"] for n in value["notes"]], "at": where_text(stack),
        "stack": [f"{file}:{line} in {func}" for file, line, func in stack], "stderr": value["stderr"],
    }
    CRASH_LOG.parent.mkdir(parents=True, exist_ok=True)
    with CRASH_LOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")
    step = "" if last["step"] is None else f" (step {last['step']})"
    if hang:
        limit = TIMEOUT if timeout is None else timeout
        raise FuzzHang(f"hang: no result within {limit:g}s, in op {op!r}{step} at {where_text(stack)}; "
                       f"{value['how']}, and its process group was killed. A hang is never a known crash: OCCT spinning "
                       f"is a finding, as is a loop of ours; call {call}{entry['args']}; logged to {CRASH_LOG}\n"
                       f"{value['stderr']}")
    where = f"{value['signal']} in op {op!r}{step} at {where_text(stack)}"
    if known:
        _event(f"known OCCT crash: {op}")
        warnings.warn(KnownCrashWarning(f"{where}, a known OCCT crash; logged to {CRASH_LOG.name}"), stacklevel=2)
        return None
    why = ("not a known OCCT crash class" if op not in KNOWN_CRASHES else
           f"not at a known OCCT call of {op} (KNOWN_SITES), so it may be ours")
    raise NativeCrash(f"native crash, {where}: {why} ({', '.join(KNOWN_CRASHES)}); "
                      f"call {call}{entry['args']}; logged to {CRASH_LOG}\n{value['stderr']}")


def _event(text):
    try:
        from hypothesis import event

        event(text)
    except Exception:  # outside a Hypothesis test
        pass


def _rewrite_asserts():
    """Import test modules through pytest's assertion rewriting, as pytest
    does, so a bare `assert` in a check fails with its values here too."""
    try:
        from _pytest.assertion.rewrite import AssertionRewritingHook
        from _pytest.config import _prepareconfig

        sys.meta_path.insert(0, AssertionRewritingHook(_prepareconfig(["-p", "no:cacheprovider", str(ROOT / "tests")])))
    except Exception as err:  # noqa: BLE001 - pytest internals moved: plain asserts still work
        print(f"fuzz worker: no assertion rewriting ({err!r})", file=sys.stderr)


def _serve():
    """The worker's loop: a request a line on stdin, replies on stdout (a
    private duplicate; fd 1 then goes to stderr, so OCCT's own printing
    cannot corrupt the protocol)."""
    global _emit
    from aicad.worker import _protocol_streams, quiet_fatal_signals

    requests, out = _protocol_streams()
    # before the signal handlers: loading pytest's config runs tests/conftest.py, whose own
    # quiet_fatal_signals() would replace faulthandler's handler, so a crash left no stack
    _rewrite_asserts()
    quiet_fatal_signals()
    faulthandler.enable(file=sys.stderr)

    def emit(message):
        out.write(json.dumps(message) + "\n")
        out.flush()

    _emit = emit
    emit({"ready": os.getpid()})
    for line in requests:
        module, qualname, args, kwargs, timeout = _unpack(line)
        # A native watchdog: it fires even while OCCT spins holding the GIL,
        # dumps the stack and exits 1, so this worker never outlives a hang
        # (not even when the test process that started it is gone).
        faulthandler.dump_traceback_later(timeout, exit=True, file=sys.stderr)
        try:
            func = import_module(module)
            for part in qualname.split("."):
                func = getattr(func, part)
            emit({"ok": _pack(func(*args, **kwargs))})
        except Exception as err:  # noqa: BLE001 - every failure goes back to the test
            err.add_note("in the fuzz worker:\n" + traceback.format_exc())
            try:
                packed = _pack(err)
                _unpack(packed)
            except Exception:  # noqa: BLE001 - an exception that does not pickle
                packed = _pack(AssertionError(f"{type(err).__name__}: {err}\n{traceback.format_exc()}"))
            emit({"raised": packed})
        faulthandler.cancel_dump_traceback_later()
