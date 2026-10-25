"""The suite's pytest plugin (loaded by the root `conftest.py`): named test
groups as markers, and `--record-deps`, which records the map that
`tools/affected_tests.py` selects from.

Groups. Every test gets a marker for its area, from its directory:
`kernel`, `occt`, `mech`, `structure`, `parts`, ... for `tests/<area>/`,
`toplevel` for the files directly in `tests/`, `evals` for `evals/tests/`.
Also `fuzz` (a `test_fuzz_*` file) and `slow` (a test the last recording
timed at `SLOW_SECONDS` or more, or any test of a file it timed at
`SLOW_FILE_SECONDS` or more). They compose with `-m`:

    uv run pytest -m "kernel and not slow"
    uv run pytest -m "not fuzz and not slow" -n auto

Recording. `--record-deps` writes, for each test file it runs, which
repository files its tests (and the subprocesses they start) ran, read and
listed, and how long it took, into `tests/deps.json.gz`
(`tools/testing/deps_recorder.py`). Files the run did not touch keep their
entries; a run narrowed by `-k`, `-m` or a test id adds to the entries of
the files it ran instead of replacing them. Works with `-n` (pytest-xdist).

Under `-n`, the BLAS libraries run one thread per process (`BLAS_THREADS`,
unless already set): each xdist worker is already one CPU's worth of work.
"""
import gzip
import json
import os
import shutil
import tempfile
from collections import defaultdict
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
MAP = Path(os.environ.get("AICAD_TESTDEPS_MAP") or ROOT / "tests" / "deps.json.gz")  # the env var: for tests of this plugin
SITE = Path(__file__).resolve().parent / "site"
SLOW_SECONDS = 10.0       # a test this slow is `slow`
SLOW_FILE_SECONDS = 60.0  # and so is every test of a file this slow: deselecting only its slow test would move
                          # the module fixture's setup (a router build, say) onto the next test
BLAS_THREADS = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS")
TEST_ROOTS = {"tests": "toplevel", "evals/tests": "evals"}
AREAS = sorted(p.name for p in (ROOT / "tests").iterdir() if p.is_dir() and any(p.glob("test_*.py")))
GROUPS = {
    **{area: f"tests/{area}/" for area in AREAS},
    "toplevel": "test files directly in tests/",
    "evals": "evals/tests/",
    "fuzz": "a test_fuzz_* file (Hypothesis fuzz tests)",
    "slow": f"took {SLOW_SECONDS:g}s or more, or its file {SLOW_FILE_SECONDS:g}s, when tests/deps.json.gz was last recorded",
    # set by the tests themselves, not from the path: a measurement in tests/budgets/ (its comparison's own
    # unit tests are not budgets)
    "budget": "a timing or size budget measured in fresh subprocesses (tests/budgets/, tools/budgets.py); "
              "AICAD_BUDGETS=router adds the router's",
}


def load_map(path: Path = MAP) -> dict:
    try:
        with gzip.open(path, "rt", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {"version": 1, "files": [], "tests": {}}


def save_map(data: dict, path: Path = MAP):
    text = json.dumps(data, sort_keys=True, separators=(",", ":"))
    with open(path, "wb") as raw, gzip.GzipFile(fileobj=raw, mode="wb", mtime=0, filename="") as f:
        f.write(text.encode())


def unpack(data: dict) -> dict[str, dict]:
    """`data["tests"]` with each dependency's index replaced by its path."""
    files = data.get("files", [])
    return {test: {**entry, **{kind: [files[i] for i in entry.get(kind, ())] for kind in ("run", "read", "list")}}
            for test, entry in data.get("tests", {}).items()}


def pack(tests: dict[str, dict]) -> dict:
    files = sorted({p for e in tests.values() for kind in ("run", "read", "list") for p in e.get(kind, ())})
    index = {p: i for i, p in enumerate(files)}
    return {"version": 1, "files": files, "tests": {
        test: {**{k: v for k, v in e.items() if k not in ("run", "read", "list")},
               **{kind: sorted(index[p] for p in e.get(kind, ())) for kind in ("run", "read", "list") if e.get(kind)}}
        for test, e in sorted(tests.items())}}


def _rel(path) -> str:
    path = Path(path).resolve()
    return path.relative_to(ROOT).as_posix() if path.is_relative_to(ROOT) else str(path)


def _groups_of(rel: str) -> list[str]:
    parts = rel.split("/")
    if rel.startswith("evals/tests/"):
        groups = ["evals"]
    elif parts[0] == "tests" and len(parts) == 2:
        groups = ["toplevel"]
    elif parts[0] == "tests" and parts[1] in AREAS:
        groups = [parts[1]]
    else:
        groups = []
    if parts[-1].startswith("test_fuzz"):
        groups.append("fuzz")
    return groups


def pytest_addoption(parser):
    parser.getgroup("aicad").addoption(
        "--record-deps", action="store_true",
        help="record which repo files each test file runs and reads into tests/deps.json.gz "
             "(for tools/affected_tests.py)")


def pytest_configure(config):
    for name, what in GROUPS.items():
        config.addinivalue_line("markers", f"{name}: {what}")
    recorded = load_map().get("tests", {})
    config._aicad_slow = {test for e in recorded.values() for test in e.get("slow", ())}
    config._aicad_slow_files = {f for f, e in recorded.items() if e.get("seconds", 0) >= SLOW_FILE_SECONDS}
    if not hasattr(config, "workerinput") and getattr(config.option, "numprocesses", None):
        # under -n every xdist worker is one CPU's worth of work: a threaded BLAS in each (and in each build
        # worker they start) oversubscribes the machine. Set before the workers start, so before they load numpy.
        for name in BLAS_THREADS:
            os.environ.setdefault(name, "1")
    if not config.getoption("record_deps"):
        return
    from tools.testing.deps_recorder import ENV_DIR, Recorder

    if not hasattr(config, "workerinput"):  # the run's main process (xdist's controller, or the only one)
        os.environ[ENV_DIR] = tempfile.mkdtemp(prefix="aicad-testdeps-")
        os.environ["PYTHONPATH"] = os.pathsep.join(p for p in (str(SITE), os.environ.get("PYTHONPATH")) if p)
    config._aicad_recorder = Recorder(os.path.join(os.environ[ENV_DIR], f"main-{os.getpid()}.jsonl"))


def pytest_collection_modifyitems(config, items):
    for item in items:
        rel = _rel(item.path)
        for group in _groups_of(rel):
            item.add_marker(group)
        if item.nodeid in config._aicad_slow or rel in config._aicad_slow_files:
            item.add_marker("slow")


@pytest.hookimpl(wrapper=True)
def pytest_make_collect_report(collector):
    recorder = getattr(collector.config, "_aicad_recorder", None)
    if recorder is None or not isinstance(collector, pytest.Module):
        return (yield)
    recorder.switch(_rel(collector.path))  # the module's import runs for its own file
    try:
        return (yield)
    finally:
        recorder.switch(None)


@pytest.hookimpl(wrapper=True)
def pytest_runtest_protocol(item, nextitem):
    recorder = getattr(item.config, "_aicad_recorder", None)
    if recorder is not None:
        rel = _rel(item.path)
        if recorder.test != rel:
            recorder.switch(rel)
    return (yield)


_times: dict[str, float] = defaultdict(float)


def pytest_runtest_logreport(report):
    # under xdist the controller gets every worker's reports too: it keeps the times
    _times[report.nodeid] += report.duration


def pytest_sessionfinish(session):
    config = session.config
    recorder = getattr(config, "_aicad_recorder", None)
    if recorder is None:
        return
    recorder.switch(None)
    if hasattr(config, "workerinput"):
        return
    directory = os.environ.pop("AICAD_TESTDEPS_DIR")
    seen: dict[str, dict[str, set]] = defaultdict(lambda: defaultdict(set))
    for name in os.listdir(directory):
        with open(os.path.join(directory, name), encoding="utf-8", errors="replace") as f:
            for line in f:
                test, _, rest = line.rstrip("\n").partition("\t")
                kind, _, path = rest.partition("\t")
                if path:
                    seen[test][kind].add(path)
    shutil.rmtree(directory, ignore_errors=True)
    narrowed = bool(config.option.keyword or config.option.markexpr
                    or any("::" in str(a) for a in config.args))
    tests = unpack(load_map())
    file_times: dict[str, float] = defaultdict(float)
    slow: dict[str, list[str]] = defaultdict(list)
    for nodeid, seconds in _times.items():
        test = nodeid.split("::")[0]
        file_times[test] += seconds
        if seconds >= SLOW_SECONDS:
            slow[test].append(nodeid)
    for test, kinds in seen.items():
        if not (ROOT / test).is_file():
            continue
        old = tests.get(test, {}) if narrowed else {}
        entry = {kind: sorted(set(old.get(kind, ())) | {p for p in kinds.get(kind, ()) if p != test}) for kind in ("run", "read", "list")}
        entry["seconds"] = round(file_times.get(test, old.get("seconds", 0.0)), 2)
        entry["slow"] = sorted(set(old.get("slow", ())) | set(slow.get(test, ()))) if narrowed else sorted(slow.get(test, ()))
        tests[test] = {k: v for k, v in entry.items() if v or k == "seconds"}
    exists = {p for e in tests.values() for kind in ("run", "read", "list") for p in e.get(kind, ())}
    exists = {p for p in exists if (ROOT / p).exists()}
    tests = {t: {k: [p for p in v if p in exists] if k in ("run", "read", "list") else v for k, v in e.items()}
             for t, e in tests.items() if (ROOT / t).is_file()}
    save_map(pack(tests))
    config.get_terminal_writer().line(f"recorded the dependencies of {len(seen)} test files in {_rel(MAP)}")
