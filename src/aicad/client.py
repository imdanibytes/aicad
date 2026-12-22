"""The client side of the build worker (spec §5.6).

`WorkerClient` runs builds in a `python -m aicad.worker` subprocess (see
`aicad.worker` for the protocol), so a segfault inside OpenCascade, or a
build that hangs, costs one worker process and never the caller:

    with WorkerClient() as client:
        reply = client.build("parts/enclosure.py", overrides={"wall": "3mm"}, root=".")
        reply["schema"]   # 1
        reply["result"]   # BuildResult.to_dict()
        reply["text"]     # format_result(result, root=<the project root>)
        reply["cache"]    # the worker's cache: dir, entries, memory_bytes, up_to_date
        client.call("measure", target="parts/enclosure.py", expr="enclosure.volume")["action"]

- `call(action, **params)` runs any action of `aicad.actions.ACTIONS`;
  `build()`, `inspect()`, `measure()`, `query()`, `render()`, `export()`,
  `catalog()`, `test()` and `ping()` are thin wrappers.
- The worker starts lazily, on the first request, and is reused.
- If it dies mid-request, the reply is a result with one error naming the
  last feature (or part) it reported progress on, with that line's source,
  worded by the stage it was in (running `build()`, evaluating, linting,
  running `checks()`; see `failure_diagnostic`): `kernel-crash` for a
  signal, `worker-exit` for an ordinary exit (`os._exit()` in user code).
  The next request starts a new worker.
- If a request takes longer than `timeout` seconds, the worker is killed
  with everything it started (it runs in its own process group,
  `kill_tree`) and the reply is a `kernel-timeout` error, named the same
  way. OpenCascade can spin forever in native code, so each request also
  tells the worker to end itself `WATCHDOG_GRACE` seconds after that
  (`"timeout"`, `aicad.worker`), so a worker whose client died mid-request
  does not run on for ever. (A client stalled past that, say by Ctrl-Z,
  can wake to the worker's EOF: that is reported as the timeout, not as
  `worker-exit`.)
- `cancel()`, from any thread, kills the worker under the request in
  flight, which returns a `cancelled` error, named the same way.

This module is pure Python: it never imports OCP or the kernel, so the
process using it (the MCP server) never loads OpenCascade itself."""
import io
import json
import os
import queue
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

from aicad import board
from aicad.diagnostics import ERROR, SCHEMA, Diagnostic, format_result
from aicad.errors import AicadError
from aicad.profile import find_root

KERNEL_CRASH = "kernel-crash"
KERNEL_TIMEOUT = "kernel-timeout"
WORKER_EXIT = "worker-exit"
CANCELLED = "cancelled"

# A worker ends itself this long after its client's timeout (the request's
# `"timeout"` field): normally only a worker whose client is gone (or
# stalled past it) gets there.
WATCHDOG_GRACE = 10.0
STARTUP_TIMEOUT = 300.0  # s: the longest aicad and OpenCascade may take to load, which no build's own limit counts


class WorkerError(AicadError):
    """The worker could not serve a request: it failed to start, broke the
    protocol, or hit a bug in aicad (its traceback is in the message). Not a
    modelling error."""

    code = "worker-error"


# The fatal signals the worker turns into a plain exit with the signal's
# number on macOS (`aicad.worker.quiet_fatal_signals`), so a crash leaves no
# crash report and no "report a problem" dialog.
QUIET_SIGNALS = tuple(getattr(signal, name) for name in ("SIGSEGV", "SIGBUS", "SIGILL", "SIGFPE")
                      if hasattr(signal, name))  # Windows has no SIGBUS


def worker_returncode(returncode: int | None) -> int | None:
    """The worker's exit status as a signal when it was one: on macOS an
    exit code equal to a `QUIET_SIGNALS` number is that signal (`11` reads
    as `-11`, SIGSEGV). Every other status is returned as it is. (A part
    calling `os._exit(11)` itself would read as SIGSEGV too.)"""
    if sys.platform == "darwin" and returncode in {int(s) for s in QUIET_SIGNALS}:
        return -returncode
    return returncode


def signal_name(returncode: int | None) -> str:
    """`SIGSEGV` for -11; `exit code 3` for an ordinary exit."""
    if returncode is not None and returncode < 0:
        try:
            return signal.Signals(-returncode).name
        except ValueError:
            return f"signal {-returncode}"
    return f"exit code {returncode}"


class _Result:
    """Just enough of a `BuildResult` for `format_result`."""

    target = overrides = None  # no build: no target built (the line under a build names no task)

    def __init__(self, diagnostic: Diagnostic):
        self.diagnostics = [diagnostic]
        self.checks = []
        self.ok = False


class WorkerClient:
    """Builds in a worker subprocess run by `python` (default: this
    interpreter). `timeout` (seconds) bounds each request; the worker's
    start-up (importing aicad and OpenCascade) is bounded separately by
    `startup_timeout`. The worker's stderr (user prints, crash dumps) goes
    to `stderr` (default: inherited; any `subprocess.Popen` value). If you
    pass `subprocess.PIPE`, you must drain `client._proc.stderr` yourself
    (e.g. from a thread): once the pipe buffer fills, the worker blocks on
    its next write and the request ends as a `kernel-timeout`.
    Thread-safe: requests are serialized, and `cancel()` may be called from
    any thread while one runs."""

    def __init__(self, python: str = sys.executable, timeout: float = 120, *, startup_timeout: float = STARTUP_TIMEOUT,
                 stderr=None):
        self.python = python
        self.timeout = timeout
        self.startup_timeout = startup_timeout
        self.stderr = stderr
        self._proc: subprocess.Popen | None = None
        self._lines: queue.Queue | None = None
        self._next_id = 0
        self._lock = threading.RLock()
        # `cancel()` runs on another thread while a request holds `_lock`:
        # it only takes this one, to read the in-flight request and mark it.
        self._cancel_lock = threading.Lock()
        self._inflight: int | None = None
        self._cancelled: int | None = None
        self._killed: subprocess.Popen | None = None  # the worker `cancel()` last killed

    # --- lifecycle ---------------------------------------------------------------------------------

    @property
    def pid(self) -> int | None:
        """The running worker's pid, or None when none is running."""
        proc = self._proc
        return proc.pid if proc is not None and not _ended(proc) else None

    def _start(self) -> None:
        env = dict(os.environ)
        package_parent = str(Path(__file__).resolve().parents[1])  # the worker imports this same aicad
        env["PYTHONPATH"] = os.pathsep.join(p for p in (package_parent, env.get("PYTHONPATH")) if p)
        env["PYTHONUNBUFFERED"] = "1"
        try:
            proc = subprocess.Popen(
                [self.python, "-m", "aicad.worker"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                stderr=self.stderr, env=env, bufsize=0, start_new_session=True,  # its own group: `kill_tree`
            )
        except OSError as err:
            raise WorkerError(f"cannot start the build worker ({self.python}): {err}") from err
        lines: queue.Queue = queue.Queue()
        threading.Thread(target=_read_lines, args=(proc.stdout, lines), daemon=True).start()
        self._proc, self._lines = proc, lines
        message = self._next_message(time.monotonic() + self.startup_timeout)
        if not isinstance(message, dict) or message.get("ready") is not True:
            self._stop(kill=True)
            what = ("did not start in time" if message is _TIMEOUT
                    else f"failed to start ({signal_name(worker_returncode(proc.returncode))})")
            raise WorkerError(f"the build worker {what}; see its stderr")

    def _ensure(self) -> None:
        # A worker `cancel()` killed is never reused, even before `_ended`
        # sees it die.
        if self._proc is None or self._proc is self._killed or _ended(self._proc):
            self._stop(kill=True)
            self._start()

    def _stop(self, kill: bool) -> int | None:
        """Stop the worker (if any), and return its exit status: killed, or first given 10s to end by itself (its
        stdin closed). Either way what it started goes with it (`kill_tree`). Only the thread serving a request
        stops, so only it reaps the worker."""
        with self._cancel_lock:  # `cancel()` signals a worker that is still ours, or none
            proc, self._proc, self._lines = self._proc, None, None
            self._killed = None  # whatever `cancel()` killed is gone now
        if proc is None:
            return None
        if not kill:
            _close(proc.stdin)
        kill_tree(proc, after=0 if kill else 10)
        return worker_returncode(proc.returncode)

    def close(self) -> None:
        """Stop the worker. The client may still be used: the next request
        starts a new one."""
        with self._lock:
            self._stop(kill=False)

    def cancel(self) -> bool:
        """Stop the request in flight, from any thread: the worker is
        killed, and that request returns a result with one `cancelled`
        error ("the request was cancelled; the worker was restarted"),
        named like a crash by the last progress line. The next request
        starts a new worker. Returns whether a request was cancelled: with
        none in flight (or while the worker is still starting) it does
        nothing."""
        with self._cancel_lock:
            proc = self._proc
            if self._inflight is None or proc is None:
                return False
            self._cancelled = self._inflight  # first, so the EOF the kill causes reads as cancelled
            self._killed = proc
            _signal_tree(proc)  # the request's own thread reads the EOF, then reaps it (`_stop`)
            return True

    def __enter__(self) -> "WorkerClient":
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    # --- requests ----------------------------------------------------------------------------------

    def _next_message(self, deadline: float):
        """The next protocol message, `_EOF` or `_TIMEOUT`."""
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return _TIMEOUT
        try:
            line = self._lines.get(timeout=remaining)
        except queue.Empty:
            return _TIMEOUT
        if line is None:
            return _EOF
        try:
            return json.loads(line)
        except ValueError:
            self._stop(kill=True)
            raise WorkerError(f"the build worker broke the protocol: {line[:200]!r}") from None

    def _send(self, message: dict) -> None:
        try:
            self._proc.stdin.write((json.dumps(message) + "\n").encode("utf-8"))
            self._proc.stdin.flush()
        except OSError:
            pass  # it died; reading will see EOF

    def _request(self, message: dict, timeout: float | None = None):
        """`(reply, last progress)`, the reply being a dict, `_EOF`,
        `_TIMEOUT` or `_CANCELLED` (`cancel()` killed the worker).
        `timeout` (seconds) replaces the client's for this request."""
        timeout = self.timeout if timeout is None else timeout
        self._ensure()
        self._next_id += 1
        request_id = self._next_id
        with self._cancel_lock:
            self._inflight, self._cancelled = request_id, None
        try:
            self._send({"id": request_id, **message, "timeout": timeout + WATCHDOG_GRACE})
            deadline = time.monotonic() + timeout
            last = None
            while True:
                reply = self._next_message(deadline)
                if reply is _EOF and time.monotonic() >= deadline:
                    # The worker's own watchdog ended it after our deadline
                    # (the client was stalled): an OCCT hang, not user code.
                    reply = _TIMEOUT
                final = not isinstance(reply, dict) or (reply.get("id") == request_id and "progress" not in reply)
                if final:
                    # The request ends here: from now on `cancel()` sees
                    # nothing in flight. One that landed before (even just
                    # as this reply arrived) has killed the worker, so the
                    # request is cancelled whatever was read.
                    with self._cancel_lock:
                        self._inflight = None
                        cancelled = self._cancelled == request_id
                    if cancelled:
                        return _CANCELLED, last
                if not isinstance(reply, dict):
                    return reply, last
                if reply.get("id") != request_id:
                    continue
                if "progress" in reply:
                    last = reply["progress"]
                    continue
                if "error" in reply:
                    error = reply["error"] or {}
                    raise WorkerError(
                        f"the build worker failed: {error.get('type')}: {error.get('message')}\n"
                        f"{error.get('traceback') or ''}".rstrip()
                    )
                return reply, last
        finally:
            with self._cancel_lock:
                self._inflight = None

    def ping(self) -> dict:
        """`{"schema": 1, "pong": True, "pid": <worker pid>}`; if `cancel()`
        stopped it, a result with one `cancelled` error and `"action":
        None` (as `call()` gives). A worker that died raises `WorkerError`."""
        with self._lock:
            reply, _ = self._request({"action": "ping"})
            if reply is _CANCELLED:  # `cancel()` from another thread
                self._stop(kill=True)
                out = synthetic_reply(failure_diagnostic(progress=None, target="ping", cancelled=True), None)
                out["action"] = None
                return out
            if not isinstance(reply, dict):
                code = self._stop(kill=True)
                raise WorkerError(f"the build worker did not answer a ping ({signal_name(code)})")
            return {k: v for k, v in reply.items() if k != "id"}

    def call(self, action: str, /, *, timeout_scale: float = 1.0, **params) -> dict:
        """Run `action` in the worker with `params` (spec §6; the actions
        and their params are in `aicad.actions`), and return its reply
        without the `id`: for an action that builds, `{"schema": 1,
        "result": BuildResult.to_dict(), "text", "cache", "action": <its
        output>}` (`build` has no `action`); for the others `{"schema": 1,
        "action": <its output>}`. `cwd` defaults to this process's working
        directory, so relative paths read as they do here.

        A request the worker never answered (a crash, exit, timeout, or
        `cancel()`) is a result with a single `kernel-crash` /
        `worker-exit` / `kernel-timeout` / `cancelled` error
        (`failure_diagnostic`), `"cache": None` and, unless the action is
        `build`, `"action": None`. If `cancel()` returned True for this
        request, it returns `cancelled`, even when the worker had just
        answered. A malformed request (or an `id` or `action` in `params`),
        or a bug in aicad, raises `WorkerError`. `timeout_scale` multiplies
        the client's timeout for this one request (`compare`
        builds and renders each option in one request)."""
        for key in ("id", "action", "timeout"):
            if key in params:
                raise WorkerError(f"{key!r} is not a param: the client sets the request's {key}")
        timeout = self.timeout * timeout_scale
        with self._lock:
            params.setdefault("cwd", os.getcwd())
            reply, last = self._request({"action": action, **params}, timeout)
            if isinstance(reply, dict):
                return {k: v for k, v in reply.items() if k != "id"}
            target = params.get("target") or params.get("dir") or action
            if reply is _TIMEOUT:
                self._stop(kill=True)
                diagnostic = failure_diagnostic(progress=last, target=target, timeout=timeout)
            elif reply is _CANCELLED:
                self._stop(kill=True)
                diagnostic = failure_diagnostic(progress=last, target=target, cancelled=True)
            else:
                code = self._stop(kill=False)
                diagnostic = failure_diagnostic(progress=last, target=target, returncode=code)
            out = synthetic_reply(diagnostic, params.get("root"), target)
            if action != "build":
                out["action"] = None
            return out

    def build(self, target: str, overrides: dict[str, str] | None = None,
              root: str | os.PathLike | None = None, *, debug: bool = False) -> dict:
        """Build `target` in the worker, as `aicad.project.build_file` would
        (a relative `target` is relative to `root`, else to the current
        directory): `{"schema": 1, "result": BuildResult.to_dict(), "text":
        str, "cache": dict | None}`, the text relative to the project root.
        A crash, exit, timeout or cancel is a result with a single
        `kernel-crash` / `worker-exit` / `kernel-timeout` / `cancelled`
        error (`failure_diagnostic`), and `"cache": None`.
        With `debug`, error diagnostics carry `detail` (see `aicad.build`)."""
        return self.call("build", **self._build_params(target, overrides, root, debug))

    @staticmethod
    def _build_params(target, overrides, root, debug) -> dict:
        params = {"target": target, "overrides": dict(overrides or {}),
                  "root": os.fspath(root) if root is not None else None}
        if debug:
            params["debug"] = True
        return params

    def inspect(self, target: str, path: str | None = None, *, overrides=None, root=None, debug=False) -> dict:
        """The part tree, or what `path` names (`call("inspect", ...)`)."""
        return self.call("inspect", path=path, **self._build_params(target, overrides, root, debug))

    def measure(self, target: str, expr: str, *, overrides=None, root=None, debug=False) -> dict:
        """Evaluate a measure expression on a fresh build."""
        return self.call("measure", expr=expr, **self._build_params(target, overrides, root, debug))

    def query(self, target: str, selector: str, *, render: bool = False, view: str = "iso", size=(800, 600),
              overrides=None, root=None, debug=False) -> dict:
        """The faces `selector` picks; with `render`, a base64 PNG too."""
        return self.call("query", selector=selector, render=render, view=view, size=list(size),
                         **self._build_params(target, overrides, root, debug))

    def render(self, target: str, *, part=None, views=("iso", "front", "top"), size=(800, 600), highlight=None,
               labels: bool = False, section=None, overrides=None, root=None, debug=False) -> dict:
        """Base64 PNGs of a fresh build, one per view."""
        return self.call("render", part=part, views=[views] if isinstance(views, str) else list(views),
                         size=list(size), highlight=highlight, labels=labels, section=section,
                         **self._build_params(target, overrides, root, debug))

    def export(self, target: str, format: str, *, part=None, out_dir=None, overrides=None, root=None,
               debug=False) -> dict:
        """Write a fresh build as `format` (stl, 3mf, step); the reply has the paths."""
        return self.call("export", format=format, part=part,
                         out_dir=os.fspath(out_dir) if out_dir is not None else None,
                         **self._build_params(target, overrides, root, debug))

    def catalog(self, query: str, *, root=None) -> dict:
        """Catalog items matching `query`, with hole sizes under the project's profile."""
        return self.call("catalog", query=query, root=os.fspath(root) if root is not None else None)

    def test(self, directory, *, debug: bool = False, determinism: bool = False) -> dict:
        """Build every part file of a project (`aicad.actions.run_tests`)."""
        return self.call("test", dir=os.fspath(directory), debug=debug, determinism=determinism)


_EOF = object()
_TIMEOUT = object()
_CANCELLED = object()


def _ended(proc: subprocess.Popen) -> bool:
    """Whether `proc` has ended, without reaping it where the system allows (so its group may still be signalled)."""
    if proc.returncode is None and hasattr(os, "waitid"):
        try:
            return os.waitid(os.P_PID, proc.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT) is not None
        except ChildProcessError:  # reaped elsewhere: `poll` says so
            pass
    return proc.poll() is not None


def _close(pipe) -> None:
    if pipe is not None:
        try:
            pipe.close()
        except OSError:  # unwritten bytes for a reader that is gone
            pass


def _signal_tree(proc: subprocess.Popen) -> None:
    """SIGKILL `proc`'s process group, which it leads (`start_new_session=True`). Nothing once `proc` is reaped: its
    pid, and so its group's id, may be another's by now. A group already gone, or one we may not signal, is fine."""
    if proc.returncode is not None:
        return
    if sys.platform != "win32":
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
    try:
        proc.kill()
    except OSError:
        pass


def kill_tree(proc: subprocess.Popen, after: float = 0) -> None:
    """Kill `proc` and every process it started (`_signal_tree`), then reap it and close its stdin; `proc` first has
    `after` seconds to end by itself, and keeps its own exit status if it does. The group is signalled **before** the reap: while `proc` is unreaped its pid cannot have been reused. The reap waits at most
    10s: a child stuck in uninterruptible sleep is left to the OS rather than hanging the caller."""
    give_up = time.monotonic() + after
    while time.monotonic() < give_up and not _ended(proc):
        time.sleep(0.005)
    _signal_tree(proc)
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        pass
    _close(proc.stdin)


def _read_lines(stream, lines: queue.Queue) -> None:
    """Reader thread: each stdout line (decoded) onto `lines`, then None at EOF.
    Read through a buffer: the pipe is opened unbuffered (`bufsize=0`), and a
    raw pipe's lines are read a byte per system call (0.5s for a 1MB reply);
    a buffered read still returns whatever the pipe holds, so a progress line
    arrives as soon as it is written."""
    try:
        for raw in io.BufferedReader(stream, 1 << 16) if isinstance(stream, io.RawIOBase) else stream:
            lines.put(raw.decode("utf-8", errors="replace"))
    except (OSError, ValueError):
        pass
    finally:
        lines.put(None)
        stream.close()


def _where(progress: dict | None, target: str) -> str:
    if progress:
        return progress.get("feature") or progress.get("part") or target
    return target


def _activity(progress: dict | None, target: str) -> tuple[str, str]:
    """`(stage, what the worker was doing)` from its last progress line:
    `("evaluate", "evaluating box.round")`, `("checks", "running checks() of
    box")` as they are declared, then `"measuring box: min_wall"`, or with checks in parallel each one running now and
    for how long (`aicad.board`); `("cards", "running the card rules of box")` (its `follows()`
    rules, M2e); `("load", "loading <target>")` before any progress. Progress
    without a stage (older workers) reads as evaluating."""
    if not progress:
        return "load", f"loading {target}"
    stage = progress.get("stage") or "evaluate"
    part = progress.get("part") or target
    if stage == "record":
        return stage, f"running build() of {part}"
    if stage == "lint":
        return stage, f"linting {part}"
    if stage == "checks":
        now = board.words(progress["board"]) if progress.get("board") else progress.get("check")
        return stage, f"measuring {now}" if now else f"running checks() of {part}"
    if stage == "cards":
        return stage, f"running the card rules of {part}"
    if stage == "act":
        return stage, f"running {progress.get('action')} on {part}"
    if stage == "drawing":  # M9: `kernel.drawing_export` names each part it draws
        return stage, f"drawing {part}"
    if stage.startswith("export:"):  # #67: the fab pack's steps (`kernel.fab_export`)
        return "export", f"writing the fab pack's {stage[len('export:'):]}"
    return "evaluate", f"evaluating {_where(progress, target)}"


def failure_diagnostic(*, progress: dict | None, target: str, returncode: int | None = None,
                       timeout: float | None = None, cancelled: bool = False) -> Diagnostic:
    """The error for a build the worker never answered, worded by the
    stage its last `progress` line named (spec §5.6):

    - `cancelled`: `cancelled` (`WorkerClient.cancel()`).
    - `timeout` given: `kernel-timeout`; only while evaluating does it
      suggest other dimensions.
    - the worker exited (`returncode >= 0`): `worker-exit`, which points at
      `os._exit()` or a native abort in user code, not at OpenCascade.
    - a signal (`returncode < 0`, or unknown): `kernel-crash`, blaming
      OpenCascade only while evaluating.

    Its path is the last feature (or part) reported, else `target`, and its
    source that line's."""
    stage, activity = _activity(progress, target)
    if cancelled:
        code = CANCELLED
        message = "the request was cancelled; the worker was restarted"
    elif timeout is not None:
        from aicad.supervise import DEFAULT_TIMEOUT, ENV  # supervise imports this module

        code = KERNEL_TIMEOUT
        advice = ("Try different dimensions for this feature, or a longer timeout" if stage == "evaluate"
                  else "Look for a loop or a slow call there, or use a longer timeout")
        # name how, as the CLI's names --timeout: the MCP server reads AICAD_TIMEOUT
        longer = f"{max(2 * timeout, DEFAULT_TIMEOUT):g}"
        message = (f"the build timed out after {timeout:g}s while {activity}; the worker was stopped and "
                   f"restarted. {advice}: {ENV}={longer} in the MCP server's environment, then restart it "
                   f"(seconds; 0 for no limit; the CLI takes --timeout {longer}).")
    elif returncode is not None and returncode >= 0:
        code = WORKER_EXIT
        message = (f"the build worker exited ({signal_name(returncode)}) while {activity}; this usually means "
                   "os._exit() or a native library abort in user code")
    else:
        code = KERNEL_CRASH
        if stage == "evaluate":
            message = (f"OpenCascade crashed while {activity} ({signal_name(returncode)}); the worker was "
                       "restarted. Try different dimensions for this feature.")
        else:
            message = (f"the build worker crashed while {activity} ({signal_name(returncode)}); the worker was "
                       "restarted. Look for native code this stage calls (OpenCascade measuring the geometry, "
                       "or a native library the part uses).")
    source = progress.get("source") if progress else None
    return Diagnostic(ERROR, code, _where(progress, target), message, source=source)


def project_root(root, target: str | None) -> Path | None:
    """The project root of a request, as the worker would find it (the
    root its text form is relative to):
    `root` if given, else the project root above `target` (relative to the
    working directory), else None (the working directory)."""
    if root is not None:
        return Path(root).resolve()
    if target is None:
        return None
    file, sep, name = target.rpartition(":")
    path = Path(file if sep and name.isidentifier() else target)
    return find_root(path if path.is_absolute() else Path.cwd() / path)


def synthetic_reply(diagnostic: Diagnostic, root, target: str | None = None) -> dict:
    """The reply for a build the worker never answered: the shape of a
    worker `result` reply (`BuildResult.to_dict()` with the one error, no
    cache), its text relative to the project root."""
    return {
        "schema": SCHEMA,
        "result": {"schema": SCHEMA, "ok": False, "diagnostics": [diagnostic.to_dict()], "checks": [],
                   "cache": None, "tree": None, "profile": None, "skills": [], "cards": []},
        "text": format_result(_Result(diagnostic), root=project_root(root, target)),
        "cache": None,
    }
