"""A wall-clock limit for the CLI's in-process builds (spec §6, "Timeout").

OpenCascade can spin forever in native code while holding the GIL, so no
Python-level timer can stop it, and Ctrl-C (a Python-level handler) cannot
either. `supervised()` therefore forks: the child runs the command exactly
as an unsupervised CLI would (same stdout, stderr and exit code), and the
parent, which builds nothing, waits for it:

- When the child does not finish within `timeout` seconds, the parent kills
  it (SIGKILL: no crash report) and prints a `kernel-timeout` error, worded
  by the child's last progress line as the MCP server's is ("while
  evaluating lid.round"): the text form of a failed build on stdout, or with
  `--json` the shape the MCP server gives a build its worker never answered.
  The exit code is 1. With `--debug` the child's Python stack is dumped to
  stderr first (`faulthandler`, which needs no GIL).
- The clock starts once the child has imported the kernel (Python start-up
  is not the kernel's time), and `aicad test` restarts it for each part
  file, so the limit bounds each file (its build, and with `--determinism`
  its check), not the whole run.
- Ctrl-C reaches both processes (they share the terminal's process group).
  A child running Python code stops on its own, with today's traceback and
  status; one spinning in native code is killed after `INTERRUPT_GRACE`
  seconds (at once on a second Ctrl-C), with a note on stderr. Either way
  the parent then ends as Ctrl-C ends a process (SIGINT), so a shell loop
  stops too. SIGTERM or SIGHUP to the parent kill the child first.
- The child installs `aicad.worker.quiet_fatal_signals` and `faulthandler`,
  so an OpenCascade crash prints its stack and exits with the signal's
  number, without the macOS crash dialog. As a backstop for a parent killed
  outright (SIGKILL), the child also ends itself `aicad.client.WATCHDOG_GRACE`
  seconds after the parent's deadline (`faulthandler.dump_traceback_later`,
  as the worker does), so it never spins on alone.

Only one process is killed: a process user code started outlives a timeout
here (the worker kills its process group; the CLI's child shares the
terminal's group, so that would kill the user's shell job).

Without `os.fork` (Windows) the command runs in-process under the child's
backstop alone: the stack and exit status 1, without the message.

This module is pure Python: the kernel is loaded in the child only."""
import faulthandler
import json
import math
import os
import select
import signal
import sys
import time
import traceback
from typing import Callable

ENV = "AICAD_TIMEOUT"
DEFAULT_TIMEOUT = 120.0
INTERRUPT_GRACE = 2.0
_TICK = 0.25


class TimeoutSettingError(ValueError):
    """`AICAD_TIMEOUT` (or `--timeout`) is not a number of seconds."""


def parse_timeout(text: str, what: str = "--timeout") -> float:
    """`"120"` -> 120.0, `"0"` -> 0.0 (no limit). Anything but a finite
    number of seconds >= 0 is a `TimeoutSettingError` naming `what`."""
    try:
        value = float(text)
    except (TypeError, ValueError):
        value = math.nan
    if not (math.isfinite(value) and value >= 0):
        raise TimeoutSettingError(f"{what} must be a number of seconds (0 for no limit), got {text!r}")
    return value


def resolve_timeout(flag: float | None) -> float | None:
    """The limit in seconds, or None for none: `--timeout` when given
    (`flag`, parsed), else `AICAD_TIMEOUT`, else `DEFAULT_TIMEOUT`; 0 is
    no limit."""
    if flag is None:
        env = os.environ.get(ENV, "").strip()
        flag = parse_timeout(env, ENV) if env else DEFAULT_TIMEOUT
    return flag or None


def timeout_text(seconds: float) -> str:
    return f"{seconds:g}s"


def supervised(run: Callable[[], int], *, timeout: float | None, command: str, target: str, root,
               json_out: bool, debug: bool) -> int:
    """Run `run()` (a CLI command, returning its exit code) under the
    limit, and return the exit code (see the module docstring). `command`
    names it (`build`), `target` is what it builds (a test's directory),
    `root` the project root for the text form (or None)."""
    if timeout is None:
        return run()
    if not hasattr(os, "fork"):
        _arm_backstop(timeout)
        return run()
    sys.stdout.flush()
    sys.stderr.flush()
    read_fd, write_fd = os.pipe()
    pid = os.fork()
    if pid == 0:  # the child: never returns
        os.close(read_fd)
        _child(run, write_fd, timeout, debug)
    os.close(write_fd)
    return _Parent(pid, read_fd, timeout, command=command, target=target, root=root, json_out=json_out,
                   debug=debug).wait()


# --- the child --------------------------------------------------------------------------------------


def _arm_backstop(timeout: float) -> None:
    from aicad.client import WATCHDOG_GRACE

    faulthandler.dump_traceback_later(timeout + WATCHDOG_GRACE, exit=True, file=sys.stderr)


def _child(run: Callable[[], int], fd: int, timeout: float, debug: bool):
    """Run the command and `_exit` with its code, as the interpreter
    would have ended (a SystemExit's code, an exception's traceback and 1,
    Ctrl-C's traceback and SIGINT)."""
    code = 1
    try:
        from aicad.worker import quiet_fatal_signals

        quiet_fatal_signals()
        faulthandler.enable(file=sys.stderr)
        if debug:
            faulthandler.register(signal.SIGUSR1, file=sys.stderr, all_threads=True)
        _install_hooks(fd, timeout)
        code = run()
    except SystemExit as err:
        code = _exit_code(err)
    except KeyboardInterrupt:
        traceback.print_exc()
        _flush()
        signal.signal(signal.SIGINT, signal.SIG_DFL)
        os.kill(os.getpid(), signal.SIGINT)
    except BaseException:  # noqa: BLE001 - as the interpreter would report it
        traceback.print_exc()
        code = 1
    _flush()
    os._exit(code if isinstance(code, int) else 1)


def _exit_code(err: SystemExit) -> int:
    if err.code is None:
        return 0
    if isinstance(err.code, int):
        return err.code
    print(err.code, file=sys.stderr)
    return 1


def _flush() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.flush()
        except (OSError, ValueError):
            pass


def _install_hooks(fd: int, timeout: float) -> None:
    """Report progress to the parent: `{"ready"}` once the kernel is
    loaded, `{"file"}` as `aicad test` starts each file (both restart the
    clock, and the backstop's), then the build's stages as the worker sends
    them."""
    from aicad.actions import on_test_file
    from aicad.core.part import on_stage
    from aicad.kernel.evaluate import on_feature, on_part

    def send(message: dict) -> None:
        try:
            os.write(fd, (json.dumps(message) + "\n").encode())
        except OSError:  # the parent is gone; the backstop still holds
            pass

    def progress(stage: str, part, feature=None) -> None:
        message = {"stage": stage, "part": part.path}
        if feature is not None:
            message["feature"] = feature.path
        message["source"] = (feature if feature is not None else part)._source
        send(message)

    def restart(message: dict) -> None:
        _arm_backstop(timeout)
        send(message)

    on_stage.set(progress)
    on_part.set(lambda part: progress("evaluate", part))
    on_feature.set(lambda feature: progress("evaluate", feature.owner, feature))
    on_test_file.set(lambda target: restart({"file": target}))
    restart({"ready": True})


# --- the parent -------------------------------------------------------------------------------------


class _Parent:
    def __init__(self, pid: int, fd: int, timeout: float, *, command: str, target: str, root, json_out: bool,
                 debug: bool):
        self.pid, self.fd, self.timeout = pid, fd, timeout
        self.command, self.target, self.root = command, target, root
        self.json_out, self.debug = json_out, debug
        self.progress: dict | None = None
        self.buffer = b""
        self.status: int | None = None

    def wait(self) -> int:
        previous = {sig: signal.signal(sig, self._terminate) for sig in (signal.SIGTERM, signal.SIGHUP)}
        try:
            return self._wait()
        finally:
            for sig, handler in previous.items():
                signal.signal(sig, handler)
            if self.fd >= 0:
                os.close(self.fd)

    def _wait(self) -> int:
        deadline = time.monotonic() + self.timeout
        interrupted = None  # when Ctrl-C came
        while self.status is None:
            try:
                now = time.monotonic()
                if interrupted is not None and now >= interrupted + INTERRUPT_GRACE:
                    return self._interrupt()
                if interrupted is None and now >= deadline:
                    return self._time_out()
                end = deadline if interrupted is None else interrupted + INTERRUPT_GRACE
                if self._read(min(end - now, _TICK)):
                    deadline = time.monotonic() + self.timeout
                self._reap(os.WNOHANG)
            except KeyboardInterrupt:
                if interrupted is not None:
                    return self._interrupt()
                interrupted = time.monotonic()
        return self._exit_code(interrupted is not None)

    def _read(self, wait: float) -> bool:
        """Read what the child sent within `wait` seconds: True when it
        restarts the clock."""
        if self.fd < 0:  # the child closed its end: it is exiting
            time.sleep(min(max(wait, 0), 0.005))
            return False
        if not select.select([self.fd], [], [], max(wait, 0))[0]:
            return False
        data = os.read(self.fd, 65536)
        if not data:
            os.close(self.fd)
            self.fd = -1
            return False
        self.buffer += data
        *lines, self.buffer = self.buffer.split(b"\n")
        restart = False
        for line in lines:
            try:
                message = json.loads(line)
            except ValueError:
                continue
            if "ready" in message or "file" in message:
                restart = True
                self.progress = None
                if "file" in message:
                    self.target = message["file"]
            else:
                self.progress = message
        return restart

    def _reap(self, flags: int) -> None:
        if self.status is not None:
            return
        try:
            pid, status = os.waitpid(self.pid, flags)
        except ChildProcessError:
            self.status = 0
            return
        if pid:
            self.status = os.waitstatus_to_exitcode(status)

    def _kill(self) -> None:
        if self.status is None:
            try:
                os.kill(self.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            self._reap(0)

    def _terminate(self, signum, frame) -> None:
        """SIGTERM or SIGHUP: kill the child, then end as the signal ends a process."""
        self._kill()
        signal.signal(signum, signal.SIG_DFL)
        os.kill(os.getpid(), signum)

    def _exit_code(self, interrupted: bool) -> int:
        """The child's status as this process's: an exit code as it is; a
        Ctrl-C (SIGINT) re-raised here, so the shell sees an interrupted
        command; another signal as 128 + its number (re-raising a crash
        signal here would bring up the crash dialog)."""
        status = self.status
        if status is not None and status < 0:
            if -status == signal.SIGINT or interrupted:
                _die_by_sigint()
            return 128 - status
        return status or 0

    def _interrupt(self) -> int:
        self._kill()
        print(f"aicad {self.command}: interrupted; the kernel did not stop (it was busy in native code), "
              "so the build was killed", file=sys.stderr)
        sys.stderr.flush()
        _die_by_sigint()
        return 130  # not reached

    def _time_out(self) -> int:
        if self.debug and self.status is None:  # the child's stack, from faulthandler's C handler
            try:
                os.kill(self.pid, signal.SIGUSR1)
            except ProcessLookupError:
                pass
            time.sleep(0.5)
        self._kill()
        self._drain()
        diagnostic = timeout_diagnostic(self.progress, self.target, self.timeout, self.command)
        _report(diagnostic, command=self.command, target=self.target, root=self.root, json_out=self.json_out)
        return 1

    def _drain(self) -> None:
        """The child's last progress lines, sent before it was killed."""
        while self.fd >= 0 and select.select([self.fd], [], [], 0)[0]:
            data = os.read(self.fd, 65536)
            if not data:
                break
            self.buffer += data
            *lines, self.buffer = self.buffer.split(b"\n")
            for line in lines:
                try:
                    message = json.loads(line)
                except ValueError:
                    continue
                if "stage" in message:
                    self.progress = message


def _die_by_sigint() -> None:
    sys.stdout.flush()
    sys.stderr.flush()
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    os.kill(os.getpid(), signal.SIGINT)
    time.sleep(1)  # the signal is delivered at once; this is never reached in practice
    os._exit(130)


def timeout_diagnostic(progress: dict | None, target: str, timeout: float, command: str):
    """The `kernel-timeout` error for a CLI build stopped at its limit,
    named and worded by the last progress line, as the client words the
    worker's (`aicad.client.failure_diagnostic`)."""
    from aicad.client import KERNEL_TIMEOUT, _activity, _where
    from aicad.diagnostics import ERROR, Diagnostic

    stage, activity = _activity(progress, target)
    advice = ("Try different dimensions for this feature, or a longer timeout" if stage == "evaluate"
              else "Look for a loop or a slow call there, or use a longer timeout")
    message = (f"the kernel did not finish within {timeout_text(timeout)} while {activity}; the {command} was "
               f"stopped. {advice} (--timeout SECONDS, or {ENV}; 0 for no limit).")
    source = progress.get("source") if progress else None
    return Diagnostic(ERROR, KERNEL_TIMEOUT, _where(progress, target), message, source=source)


def _report(diagnostic, *, command: str, target: str, root, json_out: bool) -> None:
    """Print the timeout as a build the worker never answered is shown:
    the text form of a failed build, or with `--json` `BuildResult`'s shape
    (`build`), `{"schema", "error", "build"}` (the actions that build) or
    `{"schema", "error"}` (`test`)."""
    from aicad.client import _Result, project_root, synthetic_reply
    from aicad.diagnostics import SCHEMA, format_result
    from aicad.replies import build_summary

    root = project_root(root, None if command == "test" else target)
    if not json_out:
        print(format_result(_Result(diagnostic), root=root))
    else:
        result = synthetic_reply(diagnostic, root, target)["result"]
        error = {"code": diagnostic.code, "message": f"{diagnostic.path}: {diagnostic.message}"}
        if command == "build":
            out = result
        elif command == "test":
            out = {"schema": SCHEMA, "error": error}
        else:
            out = {"schema": SCHEMA, "error": error, "build": build_summary(result)}
        print(json.dumps(out, ensure_ascii=False))
    sys.stdout.flush()
