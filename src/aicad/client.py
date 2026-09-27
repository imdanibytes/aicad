"""The client side of the build worker (spec §5.6).

`WorkerClient` runs builds in a `python -m aicad.worker` subprocess (see
`aicad.worker` for the protocol), so a segfault inside OpenCascade, or a
build that hangs, costs one worker process and never the caller:

    with WorkerClient() as client:
        reply = client.build("parts/enclosure.py", overrides={"wall": "3mm"}, root=".")
        reply["result"]   # BuildResult.to_dict()
        reply["text"]     # format_result(result, root=root)
        reply["cache"]    # the worker's cache: dir, entries, memory_bytes

- The worker starts lazily, on the first request, and is reused.
- If it dies mid-request, the reply is a result with one `kernel-crash`
  error naming the last feature (or part) it reported progress on, with that
  feature's source line, and the signal. The next request starts a new
  worker.
- If a request takes longer than `timeout` seconds, the worker is killed
  and the reply is a `kernel-timeout` error, named the same way.

This module is pure Python: it never imports OCP or the kernel, so the
process using it (the MCP server) never loads OpenCascade itself."""
import json
import os
import queue
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

from aicad.diagnostics import ERROR, Diagnostic, format_result
from aicad.errors import AicadError

KERNEL_CRASH = "kernel-crash"
KERNEL_TIMEOUT = "kernel-timeout"


class WorkerError(AicadError):
    """The worker could not serve a request: it failed to start, broke the
    protocol, or hit a bug in aicad (its traceback is in the message). Not a
    modelling error."""

    code = "worker-error"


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
    Thread-safe: requests are serialized."""

    def __init__(self, python: str = sys.executable, timeout: float = 120, *, startup_timeout: float = 300,
                 stderr=None):
        self.python = python
        self.timeout = timeout
        self.startup_timeout = startup_timeout
        self.stderr = stderr
        self._proc: subprocess.Popen | None = None
        self._lines: queue.Queue | None = None
        self._next_id = 0
        self._lock = threading.RLock()

    # --- lifecycle ---------------------------------------------------------------------------------

    @property
    def pid(self) -> int | None:
        """The running worker's pid, or None when none is running."""
        proc = self._proc
        return proc.pid if proc is not None and proc.poll() is None else None

    def _start(self) -> None:
        env = dict(os.environ)
        package_parent = str(Path(__file__).resolve().parents[1])  # the worker imports this same aicad
        env["PYTHONPATH"] = os.pathsep.join(p for p in (package_parent, env.get("PYTHONPATH")) if p)
        env["PYTHONUNBUFFERED"] = "1"
        try:
            proc = subprocess.Popen(
                [self.python, "-m", "aicad.worker"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                stderr=self.stderr, env=env, bufsize=0,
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
                    else f"failed to start ({signal_name(proc.returncode)})")
            raise WorkerError(f"the build worker {what}; see its stderr")

    def _ensure(self) -> None:
        if self._proc is None or self._proc.poll() is not None:
            self._stop(kill=True)
            self._start()

    def _stop(self, kill: bool) -> int | None:
        """Stop the worker (if any): kill it, or close its stdin and wait."""
        proc, self._proc, self._lines = self._proc, None, None
        if proc is None:
            return None
        if kill:
            proc.kill()
        else:
            try:
                proc.stdin.close()
            except OSError:
                pass
            try:
                return proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
        return proc.wait()

    def close(self) -> None:
        """Stop the worker. The client may still be used: the next request
        starts a new one."""
        with self._lock:
            self._stop(kill=False)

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

    def _request(self, message: dict):
        """`(reply, last progress)`, the reply being a dict, `_EOF` or `_TIMEOUT`."""
        self._ensure()
        self._next_id += 1
        request_id = self._next_id
        self._send({"id": request_id, **message})
        deadline = time.monotonic() + self.timeout
        last = None
        while True:
            reply = self._next_message(deadline)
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

    def ping(self) -> dict:
        """`{"pong": True, "pid": <worker pid>}`."""
        with self._lock:
            reply, _ = self._request({"action": "ping"})
            if not isinstance(reply, dict):
                code = self._stop(kill=True)
                raise WorkerError(f"the build worker did not answer a ping ({signal_name(code)})")
            return {k: v for k, v in reply.items() if k != "id"}

    def build(self, target: str, overrides: dict[str, str] | None = None,
              root: str | os.PathLike | None = None, *, debug: bool = False) -> dict:
        """Build `target` in the worker, as `aicad.project.build_file` would
        (a relative `target` is relative to `root`, else to the current
        directory): `{"result": BuildResult.to_dict(), "text": str, "cache":
        dict | None}`. A crash or timeout is a result with a single
        `kernel-crash` / `kernel-timeout` error, and `"cache": None`.
        With `debug`, error diagnostics carry `detail` (see `aicad.build`)."""
        with self._lock:
            request = {
                "action": "build", "target": target, "overrides": dict(overrides or {}),
                "root": os.fspath(root) if root is not None else None, "cwd": os.getcwd(),
            }
            if debug:
                request["debug"] = True
            reply, last = self._request(request)
            if isinstance(reply, dict):
                return {k: v for k, v in reply.items() if k != "id"}
            if reply is _TIMEOUT:
                self._stop(kill=True)
                where = _where(last, target)
                message = (
                    f"the build timed out after {self.timeout:g}s while evaluating {where}; the worker was stopped "
                    "and restarted. Try different dimensions for this feature, or a longer timeout."
                )
                return _synthetic(KERNEL_TIMEOUT, last, target, message, root)
            code = self._stop(kill=False)
            message = (
                f"OpenCascade crashed while evaluating {_where(last, target)} ({signal_name(code)}); "
                "the worker was restarted. Try different dimensions for this feature."
            )
            return _synthetic(KERNEL_CRASH, last, target, message, root)


_EOF = object()
_TIMEOUT = object()


def _read_lines(stream, lines: queue.Queue) -> None:
    """Reader thread: each stdout line (decoded) onto `lines`, then None at EOF."""
    try:
        for raw in stream:
            lines.put(raw.decode("utf-8", errors="replace"))
    except (OSError, ValueError):
        pass
    finally:
        lines.put(None)


def _where(progress: dict | None, target: str) -> str:
    if progress:
        return progress.get("feature") or progress.get("part") or target
    return target


def _synthetic(code: str, progress: dict | None, target: str, message: str, root) -> dict:
    source = progress.get("source") if progress else None
    diagnostic = Diagnostic(ERROR, code, _where(progress, target), message, source=source)
    result = _Result(diagnostic)
    return {
        "result": {"ok": False, "diagnostics": [diagnostic.to_dict()], "checks": []},
        "text": format_result(result, root=root),
        "cache": None,
    }
