"""The build worker (spec §5.6): `python -m aicad.worker`.

OpenCascade can crash the whole process, so a long-lived front end (the MCP
server) never evaluates geometry itself: it runs builds here, through
`aicad.client.WorkerClient`, and restarts the worker when it dies.

Protocol: JSON lines. Requests are read from stdin; replies are written to
stdout, one JSON object per line, each flushed at once. Every reply carries
`"schema": 1` (spec §5.6 has the full schema):

- On start, once aicad is imported: `{"schema": 1, "ready": true, "pid": <pid>}`.
- A request is `{"id": n, "action": name, "cwd": str | null, ...params}`:
  `name` is a key of `aicad.actions.ACTIONS` (build, test, inspect,
  measure, query, render, export, catalog, compare, ping), whose params schema
  `aicad.actions.validate` checks; `cwd` (any action; the client's working
  directory) is where the worker changes to first, so relative paths read
  as they do in the client. `timeout` (any action; seconds, or null) is
  how long the worker lets the request run before it ends itself:
  OpenCascade can spin forever in native code, holding the GIL, so
  `faulthandler`'s own watchdog thread dumps every thread's stack to
  stderr and exits with status 1 (`_watchdog`). The client kills the
  worker at its own timeout first, and sends that plus
  `aicad.client.WATCHDOG_GRACE`, so normally only a worker whose client
  is gone (killed mid-request, or stalled past that) ends this way, instead
  of spinning on.
- `ping` -> `{"schema": 1, "id": n, "pong": true, "pid": <pid>}`.
- An action that builds (`needs_build`: build, inspect, measure, query,
  render, export; params `target`, `overrides`, `root`, `debug` and its
  own) runs `build_file` (normally a cache hit) and then acts on that
  result in the same request. Progress lines `{"schema": 1, "id": n,
  "progress": {"stage": stage, "part": path, "feature": path (evaluate
  only), "source": src}}` come first: stage `record` once as each part
  starts its `build()`, `evaluate` before each part's body and before each
  feature, `lint` once (the root), `checks` before each part's `checks()` (twice in
  a partial build: as it declares, then as its kept checks run), and again as each check is
  measured (`"check": label`, and with checks in parallel `"board": directory`, `aicad.board`),
  `cards` before each part's `follows()` card rules (M2e); then, for an
  action other than `build`, `{"stage": "act", "action": name, "part":
  <root path>, "source": null}`. The reply is `{"schema": 1,
  "id": n, "result": BuildResult.to_dict(), "text": format_result(result,
  root=root), "cache": {"dir", "entries", "memory_bytes", "up_to_date"},
  "action": <output>}`, with no `action` for `build` (`up_to_date`:
  `aicad.tasks.up_to_date`, the build measured nothing: `aicad run`). A relative target is relative
  to `root`, else to `cwd` (above or below the root alike;
  `aicad.project.resolve_target`); `debug` is passed to `build_file` (error
  diagnostics carry `detail`); `root` defaults to `find_root()` of the
  target (as in `build_file`), and the text shows sources relative to it.
- Any other action (`test`, `catalog`, `compare`) -> `{"schema": 1, "id": n,
  "action": <output>}` (`test` and `compare` send progress lines while they
  build). `compare` builds two or more options one after
  another through the worker's cache, each in its own project's disk
  cache, renders each one's iso view and writes the comparison sheet
  (`aicad.actions._compare`).
- An action's output carries `"schema": 1`. A user's mistake is an output
  `{"schema": 1, ..., "error": {"code", "message"}}`, never an error reply
  (`aicad.actions.run`).
- User code calling `sys.exit()` is a `user-code-error` in the result
  (`build_file` turns it into one; the worker guards against one escaping
  anyway), so user code never ends the worker.
- A request that cannot be served -> `{"schema": 1, "id": n | null,
  "error": {"type", "code": "worker-error", "message", "traceback"}}`: a
  malformed one (not JSON, not an object, an unknown action, a missing
  param, a param of the wrong type, one the action does not take, `cwd`
  not a directory) has `type` `WorkerError`, a message naming the field
  and `traceback` null; a bug in aicad raising out of an action has the
  exception's type and its traceback. Either way the worker carries on.

Stdout carries nothing but protocol lines: at start the real stdout file
descriptor is duplicated for the protocol, and fd 1 (and `sys.stdout`) is
pointed at stderr, so a `print()` in a part's `build()`, or a C library
writing to fd 1, goes to stderr instead. Likewise requests are read from a
private duplicate of stdin, and fd 0 reads /dev/null. `faulthandler` is on, so a crash
dumps the Python stack to stderr. On macOS a fatal signal then ends the
worker with a plain exit whose code is the signal's number
(`quiet_fatal_signals`): a process killed by the signal would get a crash
report and the "report a problem" dialog. The client reads that code as the
signal (`aicad.client.worker_returncode`).

The worker keeps one `BuildCache` for its lifetime: its memory store
(an LRU bounded by bytes) is shared by every project, since keys include the
project root, and its disk directory is switched to `<root>/.aicad/cache`
for each request whose root (for `test`, its `dir`) holds a `project.toml` (else it is memory only for
that build, and the reply's `cache.dir` is null). It exits at EOF on stdin."""
import faulthandler
import json
import os
import sys
import traceback
from contextlib import contextmanager, nullcontext
from pathlib import Path

from aicad.client import QUIET_SIGNALS, WorkerError
from aicad.diagnostics import SCHEMA
from aicad.tasks import up_to_date


def _protocol_streams():
    """Private text streams on the real stdin and stdout. From now on fd 1
    and `sys.stdout` go to stderr, and fd 0 and `sys.stdin` read /dev/null,
    so user code can neither write into nor read from the protocol."""
    sys.stdout.flush()
    out_fd, in_fd = os.dup(1), os.dup(0)
    os.dup2(2, 1)
    null = os.open(os.devnull, os.O_RDONLY)
    os.dup2(null, 0)
    os.close(null)
    sys.stdout = sys.stderr
    sys.stdin = open(os.devnull, encoding="utf-8")  # noqa: SIM115 - lives as long as the process
    return os.fdopen(in_fd, "r", encoding="utf-8"), os.fdopen(out_fd, "w", encoding="utf-8", buffering=1)


class Worker:
    def __init__(self, out):
        from aicad.cache import BuildCache

        self.out = out
        self.cache = BuildCache(None)

    def send(self, message: dict) -> None:
        """Write one protocol line: `message` with `"schema"` first."""
        self.out.write(json.dumps({"schema": SCHEMA, **message}, separators=(",", ":"), allow_nan=False) + "\n")
        self.out.flush()

    def handle(self, line: str) -> None:
        from aicad.actions import ACTIONS, run, validate

        request_id = None
        try:
            try:
                request = json.loads(line)
            except ValueError as err:
                raise WorkerError(f"a request must be JSON ({err})") from None
            if not isinstance(request, dict):
                raise WorkerError("a request must be a JSON object")
            request_id = request.get("id")
            name = request.get("action")
            action = ACTIONS.get(name) if isinstance(name, str) else None
            if action is None:
                raise WorkerError(f"unknown action {name!r} (expected one of: {', '.join(ACTIONS)})")
            cwd = _cwd(request)
            limit = _timeout(request)
            params = validate(name, action, request)
            if cwd:
                os.chdir(cwd)
            with _watchdog(limit):
                if action.needs_build:
                    self.build_then_act(request_id, name, action, params)
                elif action.flat:
                    self.send({"id": request_id, **run(action, params, self.cache)})
                else:
                    if name == "test":
                        self._use_cache_of(Path(params["dir"]).resolve())
                    with self._progress(request_id):
                        out = run(action, params, self.cache)
                    self.send({"id": request_id, "action": out})
        except WorkerError as err:  # a malformed request: answered plainly
            self.send({"id": request_id, "error": _error(err, None)})
        except (Exception, SystemExit) as err:  # an aicad bug, or user code ending the process: answered, and carry on
            self.send({"id": request_id, "error": _error(err, traceback.format_exc())})

    def _use_cache_of(self, root: Path) -> None:
        """Only a project (a root holding project.toml) gets a disk cache:
        never an `.aicad/` next to loose files (`compare` switches it for
        each option's root itself)."""
        from aicad.actions import use_cache_of

        use_cache_of(self.cache, root)

    @contextmanager
    def _progress(self, request_id):
        """Progress lines for request `request_id` while the block runs."""
        from aicad.core.part import on_stage, source_of
        from aicad.kernel.evaluate import on_feature, on_part

        def progress(stage: str, part, feature=None, check=None, board=None) -> None:
            message = {"stage": stage, "part": part.path}
            message.update({k: v for k, v in (("check", check), ("board", board)) if v is not None})
            if feature is not None:
                message["feature"] = feature.path
            message["source"] = feature._source if feature is not None else source_of(part)
            self.send({"id": request_id, "progress": message})

        stage_token = on_stage.set(progress)
        part_token = on_part.set(lambda part: progress("evaluate", part))
        feature_token = on_feature.set(lambda feature: progress("evaluate", feature.owner, feature))
        try:
            yield
        finally:
            on_feature.reset(feature_token)
            on_part.reset(part_token)
            on_stage.reset(stage_token)

    def build(self, request_id, request: dict) -> None:
        """Serve a `build` request (its fields, unchecked)."""
        from aicad.actions import ACTIONS, validate

        action = ACTIONS["build"]
        self.build_then_act(request_id, "build", action, validate("build", action, request))

    def build_then_act(self, request_id, name: str, action, params: dict) -> None:
        """Build `params["target"]` (normally a cache hit), then run the
        action on that result: the reply is the build's (`result`, `text`,
        `cache`) plus the action's output as `action` (none for `build`)."""
        import aicad.project
        from aicad.actions import ACTION_CACHE, run, run_level, runs_checks
        from aicad.diagnostics import format_result
        from aicad.project import resolve_target

        # relative to `root`, else to the request's cwd (already changed to)
        target, root = resolve_target(params["target"], params["root"])
        self._use_cache_of(root)
        with self._progress(request_id):
            try:
                result = aicad.project.build_file(target, overrides=params["overrides"] or None, root=root,
                                                  cache=self.cache, debug=params["debug"],
                                                  checks=runs_checks(name, params), only=params.get("only"),
                                                  skip=params.get("skip"), level=run_level(name, params),
                                                  on=params.get("on"), fail_fast=params.get("fail_fast", False))
            except SystemExit as err:  # second guard: user code must never end the worker
                result = _exit_result(err, target)
                result.cache, result.root = {"hits": [], "misses": []}, root
        reply = {
            "id": request_id,
            "result": result.to_dict(),
            # build's `checks` lists the passing checks; measure's and render's only run them
            "text": format_result(result, root=root, passed=name == "build" and params["checks"]),
            "cache": {
                "dir": str(self.cache.dir) if self.cache.dir is not None else None,
                "entries": self.cache.memory_entries,
                "memory_bytes": self.cache.memory_bytes,
                "up_to_date": up_to_date(result),  # build tasks: nothing measured (the MCP `run` tool's)
            },
        }
        if name != "build":
            part = result.tree["path"] if result.tree else target
            self.send({"id": request_id, "progress": {"stage": "act", "action": name, "part": part, "source": None}})
            token = ACTION_CACHE.set(self.cache)  # X1: an exploded render's build orders replay from it
            try:
                # X1: a render may run the build orders (heavy): their `checks` progress lines, as a build's
                # M9: a drawing names each part it draws (stage `drawing`), so a time limit says which
                with self._progress(request_id) if name in ("render", "drawing") else nullcontext():
                    reply["action"] = run(action, result, params)
            finally:
                ACTION_CACHE.reset(token)
        self.send(reply)


def _error(err: BaseException, trace: str | None) -> dict:
    """An `error` reply's body: always a `worker-error` (for the client,
    a `WorkerError`); `type` is the exception's class (`WorkerError` for a
    malformed request, e.g. `RuntimeError` for an aicad bug), `traceback`
    None for a malformed request."""
    message = str(err)
    if isinstance(err, SystemExit):
        from aicad._build import exit_text

        message = exit_text(err, "user code")
    return {"type": type(err).__name__, "code": WorkerError.code, "message": message, "traceback": trace}


def _cwd(request: dict) -> str | None:
    """The request's `cwd` (any action may carry one: the client's working
    directory), checked."""
    cwd = request.get("cwd")
    if cwd is not None and not isinstance(cwd, str):
        raise WorkerError("cwd must be a string or null")
    if cwd and not os.path.isdir(cwd):
        raise WorkerError(f"cwd {cwd} is not a directory")
    return cwd


def _timeout(request: dict) -> float | None:
    """The request's `timeout` (any action may carry one: seconds before
    the worker ends itself), checked."""
    limit = request.get("timeout")
    if limit is not None and (isinstance(limit, bool) or not isinstance(limit, (int, float)) or not limit > 0):
        raise WorkerError("timeout must be a positive number of seconds or null")
    return limit


@contextmanager
def _watchdog(limit: float | None):
    """While the block runs, end the process `limit` seconds in: a native
    watchdog (`faulthandler.dump_traceback_later`) that needs no GIL, so it
    fires even while OpenCascade spins in C++. It dumps every thread's
    Python stack to stderr, then `_exit(1)`."""
    if limit is None:
        yield
        return
    faulthandler.dump_traceback_later(limit, exit=True, file=sys.stderr)
    try:
        yield
    finally:
        faulthandler.cancel_dump_traceback_later()


def _exit_result(err: SystemExit, target: str):
    """A result with one `user-code-error` for a SystemExit that escaped
    `build_file`, at the user's innermost frame."""
    from aicad._build import BuildResult, _classify, exit_text
    from aicad.diagnostics import ERROR, Diagnostic

    _, user_source, part_path = _classify(err)
    return BuildResult(None, [Diagnostic(ERROR, "user-code-error", part_path or target, exit_text(err),
                                         source=user_source)], [])


def quiet_fatal_signals() -> None:
    """On macOS, route each of `QUIET_SIGNALS` straight to libc `_exit`, so
    the process exits with the signal's number instead of dying from it (no
    crash report, no dialog). `_exit` is async-signal-safe and takes the
    signal number as its status. Call it before `faulthandler.enable()`,
    which dumps the Python stack and then hands the signal on to this."""
    if sys.platform != "darwin":
        return
    import ctypes

    libc = ctypes.CDLL(None)
    libc.signal.argtypes = [ctypes.c_int, ctypes.c_void_p]
    libc.signal.restype = ctypes.c_void_p
    _exit = ctypes.cast(libc._exit, ctypes.c_void_p)
    for sig in QUIET_SIGNALS:
        libc.signal(int(sig), _exit)


def main() -> None:
    requests, out = _protocol_streams()
    quiet_fatal_signals()
    faulthandler.enable(file=sys.stderr)
    import aicad._build  # noqa: F401 - load the kernel before announcing readiness
    import aicad.project  # noqa: F401

    worker = Worker(out)
    worker.send({"ready": True, "pid": os.getpid()})
    for line in requests:
        if line.strip():
            worker.handle(line)


if __name__ == "__main__":
    main()
