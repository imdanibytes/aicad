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
  is not the kernel's time; it has `client.STARTUP_TIMEOUT` of its own), and `aicad test` restarts it for each part
  file, so the limit bounds each file (its build, and with `--determinism`
  its check), not the whole run.
- Ctrl-C reaches both processes (they share the terminal's process group),
  and the parent forwards a SIGINT sent to it alone. A child running Python
  code stops on its own, with today's traceback and status; one spinning in
  native code is killed after `INTERRUPT_GRACE` seconds (at once on a
  second Ctrl-C), with a note on stderr. Either way the parent then ends as
  Ctrl-C ends a process (SIGINT), so a shell loop stops too. SIGTERM or
  SIGHUP to the parent kill the child first.
- The child installs `aicad.worker.quiet_fatal_signals` and `faulthandler`,
  so an OpenCascade crash prints its stack and exits with the signal's
  number, without the macOS crash dialog; the parent then prints a
  `kernel-crash` error, as the MCP server reports its worker's crash, and
  keeps the child's exit code. As a backstop for a parent killed outright
  (SIGKILL), the child also ends itself `aicad.client.WATCHDOG_GRACE`
  seconds after the parent's deadline (`faulthandler.dump_traceback_later`,
  as the worker does), so it never spins on alone.

Only one process is killed: a process user code started outlives a timeout
here (the worker kills its process group; the CLI's child shares the
terminal's group, so that would kill the user's shell job).

The fork is checked, not assumed, safe (`fork_hazard`: one thread, and no
kernel, VTK or Objective-C module or OCCT/VTK library loaded). Where it is
not, and without `os.fork` (Windows), the command runs in-process under the
backstop alone, at the limit itself and re-armed for each file `aicad test`
starts: the stack and exit status 1, without the message (with a note on
stderr when a hazard was the reason).

This module is pure Python: the kernel is loaded in the child only."""
import faulthandler
import json
import math
import os
import select
import signal
import sys
import threading
import time
import traceback
from typing import Callable

from aicad import timing
from aicad.errors import AicadError

ENV = "AICAD_TIMEOUT"
# a router-class machine builds in 75s quiet and up to 5 minutes on a shared machine (the after-probes)
DEFAULT_TIMEOUT = 600.0
# #66: a target whose checks last took longer than a fifth of that gets three times their time (the engine: 285s of
# build and a 916s sweep)
SCALE = 3.0
MAX_TIMEOUT = 1e7  # seconds (about 116 days): a larger limit is no limit
INTERRUPT_GRACE = 2.0
QUIET = 10.0  # #67: seconds a run is silent before it prints its progress on stderr
HEARTBEAT = 30.0  # and how often it repeats one stage's line
KILL_WAIT = 10.0  # the longest a kill waits to reap the child, as `aicad.client.kill_tree`
_TICK = 0.25
_DUPLICATE = 0.5  # seconds: the child drops a second SIGINT this soon after one
# (Windows has no SIGHUP: there the command runs unforked, `_unforked`, and these are never blocked)
_PARENT_SIGNALS = tuple(getattr(signal, name) for name in ("SIGINT", "SIGTERM", "SIGHUP") if hasattr(signal, name))

# Loaded before the fork, these make it unsafe (the kernel's or VTK's
# native state, or the Objective-C runtime's, which a forked child must not
# touch): a module whose name is one of these or under one, ...
_UNSAFE_MODULES = ("OCP", "OCC", "aicad.kernel", "vtkmodules", "vtk", "objc", "AppKit", "Foundation", "Cocoa",
                   "PyObjCTools")
# ... or a native library whose file name starts with one of these, however
# it was loaded (ctypes included): OCCT's `libTK*`, VTK's `libvtk*`.
_UNSAFE_LIBRARIES = ("libTK", "libvtk")


class TimeoutSettingError(AicadError, ValueError):
    """`AICAD_TIMEOUT` (or `--timeout`) is not a number of seconds."""

    code = "bad-request"


_TIME_UNITS = {"s": 1.0, "min": 60.0, "h": 3600.0}


def parse_timeout(text, what: str = "--timeout") -> float:
    """`"120"` -> 120.0, `"90s"` -> 90.0, `"20min"` -> 1200.0, `"2h"` -> 7200.0, `"0"` -> 0.0 (no limit); a number
    (`90`, `1.5`; a bool is not one) is seconds as it is. Anything but a finite time >= 0 is a
    `TimeoutSettingError` naming `what`. (A value above `MAX_TIMEOUT` parses; `resolve_timeout` reads it as no
    limit.)"""
    value = math.nan
    if isinstance(text, (int, float)) and not isinstance(text, bool):
        value = float(text)
    elif isinstance(text, str):
        number, scale = text.strip(), 1.0
        for unit, seconds in _TIME_UNITS.items():
            if number.endswith(unit) and number[:-len(unit)].strip()[-1:].isdigit():
                number, scale = number[:-len(unit)].strip(), seconds
                break
        try:
            value = float(number) * scale
        except ValueError:
            pass
    if not (math.isfinite(value) and value >= 0):
        raise TimeoutSettingError(f"{what} must be a number of seconds or a time like 90s, 20min or 2h (0 for no "
                                  f"limit), got {text!r}")
    return value


def resolve_timeout(flag: float | None, last: float = 0.0) -> float | None:
    """The limit in seconds, or None for none: `--timeout` when given
    (`flag`, parsed), else `AICAD_TIMEOUT`, else `DEFAULT_TIMEOUT`, or
    `SCALE` times `last` (#66: the seconds the target's checks last took,
    `aicad.check_index.checks_seconds`) when that is longer; 0, or
    more than `MAX_TIMEOUT`, is no limit (faulthandler's timer, the
    backstop, overflows near 1e13 seconds)."""
    if flag is None:
        env = os.environ.get(ENV, "").strip()
        flag = parse_timeout(env, ENV) if env else max(DEFAULT_TIMEOUT, SCALE * last)
    return flag if 0 < flag <= MAX_TIMEOUT else None


def timeout_text(seconds: float) -> str:
    return f"{seconds:g}s"


def supervised(run: Callable[[], int], *, timeout: float | None, command: str, target: str, root,
               json_out: bool, debug: bool, trace=None) -> int:
    """Run `run()` (a CLI command, returning its exit code) under the
    limit, and return the exit code (see the module docstring). `command`
    names it (`build`), `target` is what it builds (a test's directory),
    `root` the project root for the text form (or None). `trace` is the
    command's `aicad.trace.TracedCall` (or None): a build the parent stopped or saw
    crash is recorded through it, as the child never wrote its own record."""
    if timeout is None:
        return run()
    if not hasattr(os, "fork"):
        return _unforked(run, timeout)
    hazard = fork_hazard()
    if hazard is not None:
        print(f"aicad {command}: note: not forking ({hazard}); the time limit is only the in-process "
              "backstop (the stack and exit 1)", file=sys.stderr)
        return _unforked(run, timeout)
    sys.stdout.flush()
    sys.stderr.flush()
    read_fd, write_fd = os.pipe()
    old_mask = old_chld = None
    try:
        # Between the fork and the parent's handlers (and in the child until
        # it restores them), a signal waits: it cannot escape into the wrong code.
        # every signal with a Python handler too, so none can raise in the parent before `pid` is kept
        handled = {sig for sig in signal.valid_signals() if callable(signal.getsignal(sig))}
        old_mask = signal.pthread_sigmask(signal.SIG_BLOCK, set(_PARENT_SIGNALS) | handled)
        # SIGCHLD ignored (inherited) would auto-reap the child, and `waitpid`
        # could not report its status.
        old_chld = signal.signal(signal.SIGCHLD, signal.SIG_DFL)
        pid = os.fork()
    except BaseException:
        if old_mask is not None:
            _restore(old_mask, old_chld)
        os.close(read_fd)
        os.close(write_fd)
        raise
    if pid == 0:  # the child: never returns
        _child(run, read_fd, write_fd, timeout, debug, old_mask, old_chld)
    parent = _Parent(pid, read_fd, timeout, command=command, target=target, root=root, json_out=json_out,
                     debug=debug, trace=trace)
    return parent.wait(write_fd, old_mask, old_chld)


def fork_hazard() -> str | None:
    """Why forking here is unsafe, or None: another thread is running (it
    would be missing in the child, holding whatever lock it held), or the
    kernel, VTK or an Objective-C framework is loaded (their native state
    does not survive a fork on macOS). The CLI forks before loading any of
    them (`tests/test_cli_timeout.py` checks this)."""
    threads = threading.active_count()
    if threads != 1:
        return f"{threads} threads are running"
    for name in list(sys.modules):
        if any(name == unsafe or name.startswith(unsafe + ".") for unsafe in _UNSAFE_MODULES):
            return f"{name} is loaded"
    library = _unsafe_library()
    return f"{library} is loaded" if library else None


def _loaded_libraries() -> list[str]:
    """The file names of the native libraries this process has loaded
    (macOS: dyld's images; Linux: /proc/self/maps), or [] when unknown."""
    try:
        if sys.platform == "darwin":
            import ctypes

            libc = ctypes.CDLL(None)
            libc._dyld_image_count.restype = ctypes.c_uint32
            libc._dyld_get_image_name.argtypes = [ctypes.c_uint32]
            libc._dyld_get_image_name.restype = ctypes.c_char_p
            names = (libc._dyld_get_image_name(i) for i in range(libc._dyld_image_count()))
            return [os.path.basename(n.decode(errors="replace")) for n in names if n]
        if sys.platform.startswith("linux"):
            with open("/proc/self/maps") as maps:
                return [os.path.basename(line.split()[-1]) for line in maps if "/" in line]
    except (OSError, AttributeError, ValueError, ImportError):
        pass
    return []


def _unsafe_library() -> str | None:
    return next((name for name in _loaded_libraries() if name.startswith(_UNSAFE_LIBRARIES)), None)


def _restore(old_mask, old_chld) -> None:
    if old_chld is not None:
        signal.signal(signal.SIGCHLD, old_chld)
    signal.pthread_sigmask(signal.SIG_SETMASK, old_mask)


# --- without the fork -------------------------------------------------------------------------------


def _unforked(run: Callable[[], int], timeout: float) -> int:
    """The command in this process, under the backstop alone, at the limit
    itself (no parent enforces it): the stack and exit 1, without the
    message. `aicad test` re-arms it for each part file."""
    from aicad.actions import on_test_file

    token = on_test_file.set(lambda target: _arm_backstop(timeout, grace=0))
    _arm_backstop(timeout, grace=0)
    try:
        return run()
    finally:
        faulthandler.cancel_dump_traceback_later()
        on_test_file.reset(token)


# --- the child --------------------------------------------------------------------------------------


def _arm_backstop(timeout: float, grace: float | None = None) -> None:
    if grace is None:
        from aicad.client import WATCHDOG_GRACE as grace
    faulthandler.dump_traceback_later(timeout + grace, exit=True, file=sys.stderr)


def _child(run: Callable[[], int], read_fd: int, fd: int, timeout: float, debug: bool, old_mask, old_chld):
    """Run the command and `_exit` with its code, as the interpreter
    would have ended (a SystemExit's code, an exception's traceback and 1,
    Ctrl-C's traceback and SIGINT). Whatever happens, it never returns into
    the parent's code."""
    code, interrupted = 1, False
    try:
        try:
            os.close(read_fd)
            if signal.getsignal(signal.SIGINT) is signal.default_int_handler:
                signal.signal(signal.SIGINT, _interrupt_once)
            _restore(old_mask, old_chld)
            from aicad.worker import quiet_fatal_signals

            quiet_fatal_signals()
            faulthandler.enable(file=sys.stderr)
            if debug:
                faulthandler.register(signal.SIGUSR1, file=sys.stderr, all_threads=True)
            _install_hooks(fd, timeout)
            code = run()
        except SystemExit as err:
            code = _exit_code(err)
        except KeyboardInterrupt as err:
            code, interrupted = 130, True
            signal.signal(signal.SIGINT, signal.SIG_IGN)  # the traceback is printed whole
            traceback.print_exception(_without_handler_frame(err))
        except BaseException:  # noqa: BLE001 - as the interpreter would report it
            traceback.print_exc()
            code = 1
    finally:
        try:
            timing.report()  # `os._exit` runs no atexit hook, `aicad.timing`'s included
            _flush()
            if interrupted:
                signal.signal(signal.SIGINT, signal.SIG_DFL)
                os.kill(os.getpid(), signal.SIGINT)
        finally:
            os._exit(code if isinstance(code, int) else 1)

_last_interrupt = -math.inf


def _interrupt_once(signum, frame) -> None:
    """The child's SIGINT handler: Python's (`KeyboardInterrupt`), except
    that a SIGINT within `_DUPLICATE` seconds of the last is dropped. Ctrl-C
    at a terminal reaches the child twice, once from the terminal and once
    forwarded by the parent, and Python coalesces the two only when both
    arrive before its handler runs; the second must not interrupt the first's
    clean-up or traceback. (A real second Ctrl-C makes the parent kill the
    child at once anyway.)"""
    global _last_interrupt
    now = time.monotonic()
    if now - _last_interrupt < _DUPLICATE:
        return
    _last_interrupt = now
    raise KeyboardInterrupt


def _without_handler_frame(err: BaseException) -> BaseException:
    """`err` without `_interrupt_once`'s own frame at the end of its
    traceback, so it prints as Python's own Ctrl-C does."""
    tb = err.__traceback__
    while tb is not None and tb.tb_next is not None:
        if tb.tb_next.tb_next is None and tb.tb_next.tb_frame.f_code is _interrupt_once.__code__:
            tb.tb_next = None
            break
        tb = tb.tb_next
    return err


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
    from aicad.core.part import on_stage, source_of
    from aicad.kernel.evaluate import on_feature, on_part

    def send(message: dict) -> None:
        try:
            os.write(fd, (json.dumps(message) + "\n").encode())
        except OSError:  # the parent is gone; the backstop still holds
            pass

    def progress(stage: str, part, feature=None, check=None, board=None) -> None:
        message = {"stage": stage, "part": part.path}
        message.update({k: v for k, v in (("check", check), ("board", board)) if v is not None})
        if feature is not None:
            message["feature"] = feature.path
        message["source"] = feature._source if feature is not None else source_of(part)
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


class _Terminated(BaseException):
    """SIGTERM or SIGHUP reached the parent (raised by its handler, so the
    child is killed and reaped by the main code, never from the handler)."""

    def __init__(self, signum: int):
        super().__init__(signum)
        self.signum = signum


class _Parent:
    def __init__(self, pid: int, fd: int, timeout: float, *, command: str, target: str, root, json_out: bool,
                 debug: bool, trace=None):
        self.pid, self.fd, self.timeout = pid, fd, timeout
        self.command, self.target, self.root = command, target, root
        self.json_out, self.debug, self.trace = json_out, debug, trace
        self.progress: dict | None = None
        self.started = time.monotonic()
        self.shown: tuple | None = None  # (stage, when) of the last progress line printed (#67)
        self.buffer = b""
        self.status: int | None = None
        self.terminating = False

    def wait(self, write_fd: int, old_mask, old_chld) -> int:
        """Wait for the child (its signals still blocked, as `supervised`
        left them: they are let through once the handlers are in place)."""
        previous = {}
        try:
            os.close(write_fd)
            for sig in (signal.SIGTERM, signal.SIGHUP):
                previous[sig] = signal.signal(sig, self._terminate)
            return self._wait(old_mask)
        except _Terminated as stop:
            self._kill()
            _die_by(stop.signum)
            raise  # not reached
        except BaseException:
            self._kill()
            raise
        finally:
            for sig, handler in previous.items():
                if handler is not None:
                    signal.signal(sig, handler)
            _restore(old_mask, old_chld)
            if self.fd >= 0:
                os.close(self.fd)
                self.fd = -1

    def _wait(self, old_mask) -> int:
        from aicad.client import STARTUP_TIMEOUT

        limit = max(STARTUP_TIMEOUT, self.timeout)  # till the child has loaded the kernel, which starts the clock
        deadline = time.monotonic() + limit
        interrupted = None  # when Ctrl-C came
        unblocked = False
        while self.status is None:
            try:
                if not unblocked:  # a signal that came since the fork is raised here, in this try
                    unblocked = True
                    signal.pthread_sigmask(signal.SIG_SETMASK, old_mask)
                now = time.monotonic()
                if interrupted is not None and now >= interrupted + INTERRUPT_GRACE:
                    return self._interrupt()
                if interrupted is None and now >= deadline:
                    return self._time_out(limit)
                end = deadline if interrupted is None else interrupted + INTERRUPT_GRACE
                if self._read(min(end - now, _TICK)):
                    limit = self.timeout
                    deadline = time.monotonic() + limit
                self._show()
                self._reap(os.WNOHANG)
            except KeyboardInterrupt:
                if interrupted is not None:
                    return self._interrupt()
                interrupted = time.monotonic()
                # Ctrl-C at a terminal reaches the child too (one process group), and a second SIGINT
                # pending there is the same one; a SIGINT sent to this process alone reaches it only so.
                self._signal(signal.SIGINT)
        if interrupted is None:
            self._report_crash()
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

    def _show(self) -> None:
        """#67: a long run says what it is doing on stderr: once it has run `QUIET` seconds, a line as its stage
        changes (building, evaluating, checking, drawing, each step of a fab pack) and every `HEARTBEAT` seconds
        while one stage lasts, with the time so far. A run shorter than `QUIET` prints nothing."""
        from aicad.client import _activity

        now = time.monotonic()
        if now - self.started < QUIET:
            return
        stage, activity = _activity(self.progress, self.target)
        if self.shown is not None and self.shown[0] == stage and now - self.shown[1] < HEARTBEAT:
            return
        self.shown = (stage, now)
        elapsed = int(now - self.started)
        print(f"aicad {self.command}: {elapsed // 60}:{elapsed % 60:02d} {activity}", file=sys.stderr, flush=True)

    def _reap(self, flags: int) -> None:
        if self.status is not None:
            return
        try:
            pid, status = os.waitpid(self.pid, flags)
        except ChildProcessError:  # reaped elsewhere: its status is unknown, so not a success
            self.status = 1
            return
        if pid:
            self.status = os.waitstatus_to_exitcode(status)

    def _signal(self, signum: int) -> None:
        """Signal the child, unless it was reaped (its pid could then be another process's)."""
        if self.status is None:
            try:
                os.kill(self.pid, signum)
            except ProcessLookupError:
                pass

    def _kill(self) -> None:
        """SIGKILL the child and reap it, waiting at most `KILL_WAIT`
        seconds (a child stuck in the kernel's uninterruptible sleep is
        left to the OS rather than hanging the command)."""
        self._signal(signal.SIGKILL)
        give_up = time.monotonic() + KILL_WAIT
        while self.status is None:
            self._reap(os.WNOHANG)
            if self.status is None:
                if time.monotonic() >= give_up:
                    return
                time.sleep(0.01)

    def _terminate(self, signum, frame) -> None:
        """SIGTERM or SIGHUP: `wait` kills the child, then ends as the signal ends a process."""
        if self.terminating:
            return
        self.terminating = True
        raise _Terminated(signum)

    def _exit_code(self, interrupted: bool) -> int:
        """The child's status as this process's: an exit code as it is; a
        Ctrl-C (SIGINT) re-raised here, so the shell sees an interrupted
        command; another signal as 128 + its number (re-raising a crash
        signal here would bring up the crash dialog)."""
        status = self.status
        if interrupted:  # a Ctrl-C here ends this run as interrupted, whatever the child's status
            _die_by_sigint()
        if status is not None and status < 0:
            if -status == signal.SIGINT:
                _die_by_sigint()
            return 128 - status
        return status or 0

    def _report_crash(self) -> None:
        """A child that died by a signal other than Ctrl-C's (or, on
        macOS, exited with a quiet crash signal's number) is reported as
        the MCP server reports its worker's crash: `kernel-crash`, worded
        by the last progress line. The exit code stays the child's."""
        from aicad.client import worker_returncode

        returncode = worker_returncode(self.status)
        if returncode is None or returncode >= 0 or returncode == -signal.SIGINT:
            return
        self._drain()
        diagnostic = crash_diagnostic(self.progress, self.target, returncode, self.command)
        _report(diagnostic, command=self.command, target=self.target, root=self.root, json_out=self.json_out,
                trace=self.trace, exit_code=self.status if self.status >= 0 else 128 - self.status)

    def _interrupt(self) -> int:
        self._kill()
        print(f"aicad {self.command}: interrupted; the kernel did not stop (it was busy in native code), "
              "so the build was killed", file=sys.stderr)
        sys.stderr.flush()
        _die_by_sigint()
        return 130  # not reached

    def _time_out(self, limit: float) -> int:
        if self.debug and self.status is None:  # the child's stack, from faulthandler's C handler
            self._signal(signal.SIGUSR1)
            time.sleep(0.5)
        self._kill()
        self._drain()
        diagnostic = timeout_diagnostic(self.progress, self.target, limit, self.command)
        _report(diagnostic, command=self.command, target=self.target, root=self.root, json_out=self.json_out,
                trace=self.trace, exit_code=1)
        return 1

    def _drain(self) -> None:
        """The child's last progress lines, sent before it ended."""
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
    _die_by(signal.SIGINT)


def _die_by(signum: int) -> None:
    """End this process as `signum` ends one (the shell sees it)."""
    _flush()
    signal.signal(signum, signal.SIG_DFL)
    signal.pthread_sigmask(signal.SIG_UNBLOCK, {signum})
    os.kill(os.getpid(), signum)
    time.sleep(1)  # the signal is delivered at once; this is never reached in practice
    os._exit(128 + signum)


def timeout_diagnostic(progress: dict | None, target: str, timeout: float, command: str):
    """The `kernel-timeout` error for a CLI build stopped at its limit,
    named and worded by the last progress line, as the client words the
    worker's (`aicad.client.failure_diagnostic`)."""
    from aicad.client import KERNEL_TIMEOUT, _activity, _where
    from aicad.diagnostics import ERROR, Diagnostic

    stage, activity = _activity(progress, target)
    # name a longer limit to rerun with (twice this one, at least the default)
    longer = timeout_text(max(2 * timeout, DEFAULT_TIMEOUT))[:-1]
    advice = ("Try different dimensions for this feature" if stage == "evaluate"
              else "Look for a loop or a slow call there")
    message = (f"the kernel did not finish within {timeout_text(timeout)} while {activity}; aicad {command} was "
               f"stopped. {advice}, or give it longer: rerun with --timeout {longer} (--timeout SECONDS, or {ENV}; "
               f"0 for no limit).")
    source = progress.get("source") if progress else None
    return Diagnostic(ERROR, KERNEL_TIMEOUT, _where(progress, target), message, source=source)


def crash_diagnostic(progress: dict | None, target: str, returncode: int, command: str):
    """The `kernel-crash` error for a CLI child that died by a signal
    (`returncode` < 0, as `aicad.client.worker_returncode` reads it),
    worded as the client words the worker's crash: OpenCascade is blamed
    only while evaluating."""
    from aicad.client import KERNEL_CRASH, _activity, _where, signal_name
    from aicad.diagnostics import ERROR, Diagnostic

    stage, activity = _activity(progress, target)
    if stage == "evaluate":
        message = (f"OpenCascade crashed while {activity} ({signal_name(returncode)}); aicad {command} was "
                   "stopped. Try different dimensions for this feature.")
    else:
        message = (f"aicad {command} crashed while {activity} ({signal_name(returncode)}). Look for native "
                   "code this stage calls (OpenCascade measuring the geometry, or a native library the part "
                   "uses).")
    source = progress.get("source") if progress else None
    return Diagnostic(ERROR, KERNEL_CRASH, _where(progress, target), message, source=source)


def _report(diagnostic, *, command: str, target: str, root, json_out: bool, trace=None,
            exit_code: int = 1) -> None:
    """Print a build the child never finished as a build the worker never
    answered is shown: the text form of a failed build (relative to the
    project root; for `test`, the root it tests), or with `--json`
    `BuildResult`'s shape (`build`), `{"schema", "error", "build"}` (the
    actions that build) or `{"schema", "error"}` (`test`: the files it
    finished are not reported). With a `trace` (the command's
    `aicad.trace.TracedCall`) it then records the call, with `exit_code`."""
    from aicad.client import _Result, project_root, synthetic_reply
    from aicad.diagnostics import SCHEMA, format_result
    from aicad.replies import build_summary, test_dir

    root = test_dir(root) if command == "test" else project_root(root, target)
    if json_out or trace is not None:
        result = synthetic_reply(diagnostic, root, target)["result"]
        error = {"code": diagnostic.code, "message": f"{diagnostic.path}: {diagnostic.message}"}
    if not json_out:
        print(format_result(_Result(diagnostic), root=root))
    else:
        if command == "build":
            out = result
        elif command == "test":
            out = {"schema": SCHEMA, "error": error}
        else:
            out = {"schema": SCHEMA, "error": error, "build": build_summary(result)}
        print(json.dumps(out, ensure_ascii=False))
    sys.stdout.flush()
    if trace is not None:
        try:
            out = None if command == "build" else (
                {"schema": SCHEMA, "error": error} if command == "test" else
                {"schema": SCHEMA, "error": error, "build": build_summary(result)})
            trace.attach(result=None if command == "test" else result, out=out, root=root)
        except Exception:  # builtin-ok: the trace is never an error of the command (1e spec §2)
            pass
        trace.finish(exit_code)
