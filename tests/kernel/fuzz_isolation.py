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
  the crash by the last op `func` announced with `note(op)`:
  - an op in `KNOWN_CRASHES` (OCCT's own faults) passes, with a
    `KnownCrashWarning` and a Hypothesis `event` (see
    `--hypothesis-show-statistics`), so the run goes on;
  - any other op (or none) raises `NativeCrash`, failing the test: a crash
    in extrude, revolve, loft, a boolean or an invariant check may be ours.
    Hypothesis shrinks it too (each shrink step that crashes restarts the
    worker, about a second).

`KNOWN_CRASHES` below is THE known-crash list. Add an op to it only with a
program in `test_known_crashes.py` showing OCCT crashing on it.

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
import os
import pickle
import subprocess
import sys
import tempfile
import time
import traceback
import warnings
from importlib import import_module
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CRASH_LOG = Path(os.environ.get("AICAD_FUZZ_CRASH_LOG") or Path(__file__).resolve().parent / "fuzz_crashes.jsonl")

# Ops in which OCCT itself is known to crash natively, with where. A crash
# whose last noted op is one of these is logged and passes.
KNOWN_CRASHES = {
    "fillet": "BRepFilletAPI_MakeFillet::Build (and StripeStatus of a failed fillet): on thin shells, after "
              "fillets and chamfers, on loft-fused faces (test_known_crashes.py)",
    "shell": "BRepOffsetAPI_MakeThickSolid's MakeThickSolidByJoin: across split chamfers, holes through "
             "chamfers, after tapers (test_known_crashes.py)",
    "draft": "BRepOffsetAPI_DraftAngle::Build (in Draft_Modification::Perform, BRepTools::EvalAndUpdateTol): a "
             "face between chamfers, a face a revolved cone stands on (test_known_crashes.py)",
}


class NativeCrash(AssertionError):
    """The worker died (a native crash) in an op not in `KNOWN_CRASHES`."""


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


class _Worker:
    def __init__(self):
        fd, name = tempfile.mkstemp(prefix="aicad-fuzz-worker-", suffix=".log")
        self.stderr_path = Path(name)
        code = "from tests.kernel.fuzz_isolation import _serve; _serve()"
        self.proc = subprocess.Popen(
            [sys.executable, "-c", code], cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=fd, text=True, encoding="utf-8", bufsize=1)
        os.close(fd)
        ready = self.proc.stdout.readline()
        if not ready:
            raise RuntimeError(f"fuzz worker failed to start: {self.stderr_tail()}")

    def stderr_tail(self, lines=40) -> str:
        try:
            return "\n".join(self.stderr_path.read_text(errors="replace").splitlines()[-lines:])
        except OSError:
            return ""

    def call(self, func, args, kwargs):
        """(`"ok"`, value) | (`"raised"`, exception) | (`"crash"`, info)."""
        self.proc.stdin.write(_pack((func.__module__, func.__qualname__, args, kwargs)) + "\n")
        self.proc.stdin.flush()
        notes = []
        for line in self.proc.stdout:
            message = json.loads(line)
            if "note" in message:
                notes.append(message)
            elif "ok" in message:
                return "ok", _unpack(message["ok"])
            else:
                return "raised", _unpack(message["raised"])
        from aicad.client import signal_name, worker_returncode

        returncode = worker_returncode(self.proc.wait())
        return "crash", {"signal": signal_name(returncode), "notes": notes, "stderr": self.stderr_tail()}

    def close(self):
        if self.proc.poll() is None:
            self.proc.stdin.close()
            try:
                self.proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        self.stderr_path.unlink(missing_ok=True)


_worker: _Worker | None = None


def _close_worker():
    global _worker
    if _worker is not None:
        _worker.close()
        _worker = None


atexit.register(_close_worker)


def run(func, *args, isolate: bool | None = None, **kwargs):
    """`func(*args, **kwargs)`, in the fuzz worker when isolation is on
    (`isolate`, else `enabled()`). `func` must be importable by its module
    and qualified name, and its arguments and result picklable."""
    global _worker
    if not (enabled() if isolate is None else isolate):
        return func(*args, **kwargs)
    if _worker is None or _worker.proc.poll() is not None:
        _close_worker()
        _worker = _Worker()
    try:
        kind, value = _worker.call(func, args, kwargs)
    except BaseException:  # e.g. Ctrl-C mid-call: the worker's next line would answer this call
        _close_worker()
        raise
    if kind == "ok":
        return value
    if kind == "raised":
        raise value
    _close_worker()
    last = value["notes"][-1] if value["notes"] else {"note": None, "step": None}
    op = last["note"]
    known = op in KNOWN_CRASHES
    call = f"{func.__module__}:{func.__qualname__}"
    entry = {
        "time": time.strftime("%Y-%m-%dT%H:%M:%S"), "test": os.environ.get("PYTEST_CURRENT_TEST"),
        "call": call, "op": op, "step": last["step"], "known": known, "signal": value["signal"],
        "args": repr(args) if not kwargs else repr((args, kwargs)),
        "ops": [n["note"] for n in value["notes"]], "stderr": value["stderr"],
    }
    CRASH_LOG.parent.mkdir(parents=True, exist_ok=True)
    with CRASH_LOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")
    where = f"{value['signal']} in op {op!r}" + ("" if last["step"] is None else f" (step {last['step']})")
    if known:
        _event(f"known OCCT crash: {op}")
        warnings.warn(KnownCrashWarning(f"{where}, a known OCCT crash; logged to {CRASH_LOG.name}"), stacklevel=2)
        return None
    raise NativeCrash(f"native crash, {where}: not a known OCCT crash class ({', '.join(KNOWN_CRASHES)}); "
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
    quiet_fatal_signals()
    faulthandler.enable(file=sys.stderr)

    def emit(message):
        out.write(json.dumps(message) + "\n")
        out.flush()

    _emit = emit
    _rewrite_asserts()
    emit({"ready": os.getpid()})
    for line in requests:
        module, qualname, args, kwargs = _unpack(line)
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
