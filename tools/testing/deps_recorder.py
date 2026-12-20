"""Record which repository files a process runs and reads, attributed to the
test file running at the time: the data behind `tools/affected_tests.py`.

The pytest plugin (`tools/testing/plugin.py`, `--record-deps`) makes one
`Recorder` per test process and switches it to each test file in turn; the
`sitecustomize.py` next to this file makes one in every Python subprocess a
test starts (the build worker, a crash repro), attributed to the test file
named in `AICAD_TESTDEPS_TEST` when it started.

It records, per test file, each repository file whose code runs (one
`sys.monitoring` PY_START event per code object, then disabled until the
next test file), each function of `src/` that runs (`fn`, as
`<path>::<qualified name>`: `<module>` for a module's body, `C` for a class
body, `C.m` for a method, `f.<locals>.g` for a nested function), each
repository file opened, and each repository directory listed. Each fact is
one line, appended at once, so a process that crashes or is killed keeps
what it saw:

    <test file>\\t<run|fn|read|list>\\t<repo-relative path>[::<qualified name>]
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ENV_DIR = "AICAD_TESTDEPS_DIR"    # where every process appends its lines
ENV_TEST = "AICAD_TESTDEPS_TEST"  # the test file a subprocess is attributed to
TOOL_ID = 3                       # a sys.monitoring tool id no debugger, coverage or profiler uses
_AUDITED = {"open": "read", "os.listdir": "list", "os.scandir": "list"}


class Recorder:
    def __init__(self, out_path: str, tool_id: int = TOOL_ID):
        self._fd = os.open(out_path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o644)
        self._prefix = ROOT + os.sep
        self._src = os.path.join(ROOT, "src") + os.sep
        self._skip = tuple(os.path.join(ROOT, d) + os.sep for d in (".venv", ".git", ".hypothesis"))  # not sources
        self.test: str | None = None
        self._seen: set[tuple[str, str]] = set()
        monitoring = sys.monitoring
        monitoring.use_tool_id(tool_id, "aicad-testdeps")
        monitoring.register_callback(tool_id, monitoring.events.PY_START, self._started)
        monitoring.set_events(tool_id, monitoring.events.PY_START)
        sys.addaudithook(self._audit)

    def switch(self, test: str | None):
        """Attribute what runs from now on to `test` (None: to nothing)."""
        self.test = test
        self._seen = set()
        if test is None:
            os.environ.pop(ENV_TEST, None)
        else:
            os.environ[ENV_TEST] = test
            sys.monitoring.restart_events()  # code that ran for the last test file reports again

    def note(self, kind: str, path: str):
        test = self.test
        if test is None or (kind, path) in self._seen:
            return
        self._seen.add((kind, path))
        if path.startswith(self._prefix) and not path.startswith(self._skip) and "__pycache__" not in path:
            os.write(self._fd, f"{test}\t{kind}\t{path[len(self._prefix):]}\n".encode())

    def _started(self, code, offset, _disable=sys.monitoring.DISABLE):  # bound early, as `_audit`'s
        path = code.co_filename
        self.note("run", path)
        if path.startswith(self._src):
            self.note("fn", f"{path}::{code.co_qualname}")
        return _disable

    def _audit(self, event, args, _kinds=_AUDITED):  # bound early: hooks still fire after shutdown clears globals
        kind = _kinds.get(event)
        if kind is None or self.test is None:
            return
        path = args[0] if args else None
        if path is None and kind == "list":
            path = "."
        if isinstance(path, (str, bytes, os.PathLike)):
            try:
                self.note(kind, os.path.abspath(os.fsdecode(path)))
            except (TypeError, ValueError, OSError):
                pass
