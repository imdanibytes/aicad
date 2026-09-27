"""The build worker (spec §5.6): `python -m aicad.worker`.

OpenCascade can crash the whole process, so a long-lived front end (the MCP
server) never evaluates geometry itself: it runs builds here, through
`aicad.client.WorkerClient`, and restarts the worker when it dies.

Protocol: JSON lines. Requests are read from stdin; replies are written to
stdout, one JSON object per line, each flushed at once. Every reply carries
`"schema": 1` (spec §5.6 has the full schema):

- On start, once aicad is imported: `{"schema": 1, "ready": true, "pid": <pid>}`.
- `{"id": n, "action": "ping"}` -> `{"schema": 1, "id": n, "pong": true, "pid": <pid>}`.
- `{"id": n, "action": "build", "target": str, "overrides": {...} | null,
  "root": str | null, "cwd": str | null, "debug": bool (optional, default
  false)}` -> progress lines `{"schema": 1, "id": n, "progress": {"stage":
  stage, "part": path, "feature": path (evaluate only), "source": src}}`:
  stage `record` once as each part starts its `build()`, `evaluate` before
  each part's body and before each feature, `lint` once (the root),
  `checks` before each part's `checks()`; then
  `{"schema": 1, "id": n, "result": BuildResult.to_dict(), "text":
  format_result(result, root=root), "cache": {"dir", "entries",
  "memory_bytes"}}`. A relative target is relative to `root`, else to `cwd`
  (the client's working directory; the worker changes to it); `debug` is
  passed to `build_file` (error diagnostics carry `detail`); `root`
  defaults to `find_root()` of the target (as in `build_file`), and the
  text shows sources relative to it.
- User code calling `sys.exit()` is a `user-code-error` in the result
  (`build_file` turns it into one; the worker guards against one escaping
  anyway), so user code never ends the worker.
- A request that cannot be served -> `{"schema": 1, "id": n | null,
  "error": {"type", "code": "worker-error", "message", "traceback"}}`: a
  malformed one (not JSON, not an object, an unknown action, a field of the
  wrong type: `overrides` not an object, `root`/`cwd` not a string, `cwd`
  not a directory, `debug` not a bool) has `type` `WorkerError` and
  `traceback` null; a bug in aicad raising out of `build_file` has the
  exception's type and its traceback. Either way the worker carries on.

Stdout carries nothing but protocol lines: at start the real stdout file
descriptor is duplicated for the protocol, and fd 1 (and `sys.stdout`) is
pointed at stderr, so a `print()` in a part's `build()`, or a C library
writing to fd 1, goes to stderr instead. Likewise requests are read from a
private duplicate of stdin, and fd 0 reads /dev/null. `faulthandler` is on, so a crash
dumps the Python stack to stderr.

The worker keeps one `BuildCache` for its lifetime: its memory store
(an LRU bounded by bytes) is shared by every project, since keys include the
project root, and its disk directory is switched to `<root>/.aicad/cache`
for each build whose root holds a `project.toml` (else it is memory only for
that build, and the reply's `cache.dir` is null). It exits at EOF on stdin."""
import faulthandler
import json
import os
import sys
import traceback

from aicad.client import WorkerError
from aicad.diagnostics import SCHEMA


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
        request_id = None
        try:
            try:
                request = json.loads(line)
            except ValueError as err:
                raise WorkerError(f"a request must be JSON ({err})") from None
            if not isinstance(request, dict):
                raise WorkerError("a request must be a JSON object")
            request_id = request.get("id")
            action = request.get("action")
            if action == "ping":
                self.send({"id": request_id, "pong": True, "pid": os.getpid()})
            elif action == "build":
                self.build(request_id, request)
            else:
                raise WorkerError(f"unknown action {action!r} (expected 'build' or 'ping')")
        except WorkerError as err:  # a malformed request: answered plainly
            self.send({"id": request_id, "error": _error(err, None)})
        except Exception as err:  # an aicad bug: answered with its traceback, and the worker carries on
            self.send({"id": request_id, "error": _error(err, traceback.format_exc())})

    def build(self, request_id, request: dict) -> None:
        import aicad.project
        from aicad.diagnostics import format_result
        from aicad.core.part import on_stage
        from aicad.kernel.evaluate import on_feature, on_part
        from aicad.project import PROJECT_FILE, _resolve

        target, overrides, root, cwd, debug = _build_request(request)
        if cwd:
            os.chdir(cwd)
        root = _resolve(target, root)[3]
        # Only a project (a root holding project.toml) gets a disk cache:
        # never an `.aicad/` next to loose files.
        self.cache.dir = root / ".aicad" / "cache" if (root / PROJECT_FILE).is_file() else None

        def progress(stage: str, part, feature=None) -> None:
            message = {"stage": stage, "part": part.path}
            if feature is not None:
                message["feature"] = feature.path
            message["source"] = (feature if feature is not None else part)._source
            self.send({"id": request_id, "progress": message})

        stage_token = on_stage.set(progress)
        part_token = on_part.set(lambda part: progress("evaluate", part))
        feature_token = on_feature.set(lambda feature: progress("evaluate", feature.owner, feature))
        try:
            result = aicad.project.build_file(target, overrides=overrides, root=root, cache=self.cache,
                                              debug=debug)
        except SystemExit as err:  # second guard: user code must never end the worker
            result = _exit_result(err, target)
            result.cache, result.root = {"hits": [], "misses": []}, root
        finally:
            on_feature.reset(feature_token)
            on_part.reset(part_token)
            on_stage.reset(stage_token)
        self.send({
            "id": request_id,
            "result": result.to_dict(),
            "text": format_result(result, root=root),
            "cache": {
                "dir": str(self.cache.dir) if self.cache.dir is not None else None,
                "entries": self.cache.memory_entries,
                "memory_bytes": self.cache.memory_bytes,
            },
        })


def _error(err: Exception, trace: str | None) -> dict:
    """An `error` reply's body: always a `worker-error` (for the client,
    a `WorkerError`); `type` is the exception's class (`WorkerError` for a
    malformed request, e.g. `RuntimeError` for an aicad bug), `traceback`
    None for a malformed request."""
    return {"type": type(err).__name__, "code": WorkerError.code, "message": str(err), "traceback": trace}


def _build_request(request: dict) -> tuple:
    """`(target, overrides, root, cwd, debug)` of a build request, checked:
    a malformed field is a `WorkerError` naming it."""
    target = request.get("target")
    if not isinstance(target, str):
        raise WorkerError("build needs a 'target' string")
    overrides = request.get("overrides")
    if overrides is not None and not isinstance(overrides, dict):
        raise WorkerError("overrides must be an object")
    for field in ("root", "cwd"):
        if request.get(field) is not None and not isinstance(request[field], str):
            raise WorkerError(f"{field} must be a string or null")
    cwd = request.get("cwd")
    if cwd and not os.path.isdir(cwd):
        raise WorkerError(f"cwd {cwd} is not a directory")
    debug = request.get("debug", False)
    if not isinstance(debug, bool):
        raise WorkerError("debug must be true or false")
    return target, overrides or None, request.get("root"), cwd, debug


def _exit_result(err: SystemExit, target: str):
    """A result with one `user-code-error` for a SystemExit that escaped
    `build_file`, at the user's innermost frame."""
    from aicad._build import BuildResult, _classify, exit_text
    from aicad.diagnostics import ERROR, Diagnostic

    _, user_source, part_path = _classify(err)
    return BuildResult(None, [Diagnostic(ERROR, "user-code-error", part_path or target, exit_text(err),
                                         source=user_source)], [])


def main() -> None:
    requests, out = _protocol_streams()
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
