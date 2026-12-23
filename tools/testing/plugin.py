"""The suite's pytest plugin (loaded by the root `conftest.py`): named test
groups as markers, and `--record-deps`, which records the map that
`tools/affected_tests.py` selects from.

Groups. Every test gets a marker for its area, from its directory:
`kernel`, `occt`, `mech`, `structure`, `parts`, ... for `tests/<area>/`,
`toplevel` for the files directly in `tests/`.
Also `fuzz` (a `test_fuzz_*` file) and `slow` (a test the last recording
timed at `SLOW_SECONDS` or more, or any test of a file it timed at
`SLOW_FILE_SECONDS` or more). They compose with `-m`:

    uv run pytest -m "kernel and not slow"
    uv run pytest -m "not fuzz and not slow" -n auto

Recording. `--record-deps` writes, for each test file it runs, which
repository files its tests (and the subprocesses they start) ran, read and
listed, which functions of `src/` they ran (kept only for a test file that
had its process to itself: `tools/record_map.py`), and how long it took, into `tests/deps.jsonl`
(`tools/testing/deps_recorder.py`). Files the run did not touch keep their
entries; a run narrowed by `-k`, `-m` or a test id adds to the entries of
the files it ran instead of replacing them. Works with `-n` (pytest-xdist).

The map is one JSON line per test file. It is not committed (every recording
rewrites it, so committed it made parallel branches conflict): it is local,
and shared through its own branch by `tools/test_map.py`.

Under `-n`, the BLAS libraries run one thread per process (`BLAS_THREADS`,
unless already set): each xdist worker is already one CPU's worth of work.
"""
import json
import os
import shutil
import tempfile
from collections import defaultdict
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
MAP = Path(os.environ.get("AICAD_TESTDEPS_MAP") or ROOT / "tests" / "deps.jsonl")  # the env var: for tests of this plugin
SITE = Path(__file__).resolve().parent / "site"
SLOW_SECONDS = 10.0       # a test this slow is `slow`
SLOW_FILE_SECONDS = 60.0  # and so is every test of a file this slow: deselecting only its slow test would move
                          # the module fixture's setup (a router build, say) onto the next test
# the tiers a change is tested at, by the most seconds a test file may have been recorded at (None: no limit)
TIERS = {"quick": SLOW_SECONDS, "merge": SLOW_FILE_SECONDS, "full": None}
KINDS = ("run", "read", "list")
BLAS_THREADS = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS")
TEST_ROOTS = {"tests": "toplevel"}
AREAS = sorted(p.name for p in (ROOT / "tests").iterdir() if p.is_dir() and any(p.glob("test_*.py")))
GROUPS = {
    **{area: f"tests/{area}/" for area in AREAS},
    "toplevel": "test files directly in tests/",
    "fuzz": "a test_fuzz_* file (Hypothesis fuzz tests)",
    "slow": f"took {SLOW_SECONDS:g}s or more, or its file {SLOW_FILE_SECONDS:g}s, when tests/deps.jsonl was last recorded",
    # set by the tests themselves, not from the path: a measurement in tests/budgets/ (its comparison's own
    # unit tests are not budgets)
    "budget": "a timing or size budget measured in fresh subprocesses (tests/budgets/, tools/budgets.py); "
              "AICAD_BUDGETS=router adds the router's",
    "golden": "an example's recorded golden (test_unchanged, tests/examples/test_*golden*.py): on CI, the full tier's alone",
}


NO_TESTS = 5  # pytest's exit code when it ran nothing (a `-m` that deselects every test of a shard or a file)


def exit_code(returncode: int) -> int:
    """A pytest process's exit code as a tool that chose its files reports it: nothing left to run is no failure, and a
    process a signal killed (a negative `returncode`: out of memory, a crash) failed, as a shell says it (128 + n)."""
    if returncode == NO_TESTS:
        return 0
    return 128 - returncode if returncode < 0 else returncode


def load_map(path: Path = MAP) -> dict[str, dict]:
    """{test file: {"run"/"read"/"list": [paths], "funcs": {path: "qualified names"}, "seconds": float,
    "slow": [node ids]}}; no map: {}."""
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except FileNotFoundError:
        return {}
    return {(entry := json.loads(line)).pop("test"): entry for line in lines if line.strip()}


def map_line(test: str, entry: dict) -> str:
    return json.dumps({"test": test, **{k: entry[k] for k in sorted(entry)}}, separators=(",", ":"))


def save_map(tests: dict[str, dict], path: Path = MAP):
    path.write_text("".join(map_line(t, tests[t]) + "\n" for t in sorted(tests)), encoding="utf-8")


def _funcs(facts, old: dict) -> dict[str, str]:
    """`fn` facts (`<path>::<qualified name>`), over a narrowed run's `old` ones, as the map keeps them: {path: the
    qualified names that ran there, space-separated and sorted}."""
    out: dict[str, set] = defaultdict(set)
    for path, names in old.items():
        out[path] |= set(names.split())
    for fact in facts:
        path, _, name = fact.partition("::")
        out[path].add(name)
    return {path: " ".join(sorted(out[path])) for path in sorted(out)}


def _rel(path) -> str:
    path = Path(path).resolve()
    return path.relative_to(ROOT).as_posix() if path.is_relative_to(ROOT) else str(path)


def _groups_of(rel: str) -> list[str]:
    parts = rel.split("/")
    if parts[0] == "tests" and len(parts) == 2:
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
        help="record which repo files each test file runs and reads into tests/deps.jsonl "
             "(for tools/affected_tests.py)")


def pytest_configure(config):
    for name, what in GROUPS.items():
        config.addinivalue_line("markers", f"{name}: {what}")
    recorded = load_map()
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
        if _is_golden(rel, item.name):
            item.add_marker("golden")
        if item.nodeid in config._aicad_slow or rel in config._aicad_slow_files:
            item.add_marker("slow")


def _is_golden(rel: str, name: str) -> bool:
    """An example's recorded golden: its `test_unchanged` (`tests/examples/golden.py`) or a whole-example golden
    oracle (`tests/examples/test_*golden*.py`)."""
    return rel.startswith("tests/examples/") and ("golden" in rel.rsplit("/", 1)[-1] or name.startswith("test_unchanged"))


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
    firsts, later = set(), set()
    for name in os.listdir(directory):
        order: dict[str, None] = {}
        with open(os.path.join(directory, name), encoding="utf-8", errors="replace") as f:
            for line in f:
                test, _, rest = line.rstrip("\n").partition("\t")
                kind, _, path = rest.partition("\t")
                if path:
                    seen[test][kind].add(path)
                    order.setdefault(test)
        if name.startswith("main-") and order:  # a test process: the test files it collected and ran, in order
            first, *rest = order
            firsts.add(first)
            later.update(rest)
    # a test file's functions are its own only where its process started with it: after another file, what that
    # file imported or cached (a catalogue built once, a kit registry loaded once) never runs again for it
    alone = firsts - later
    shutil.rmtree(directory, ignore_errors=True)
    narrowed = bool(config.option.keyword or config.option.markexpr
                    or any("::" in str(a) for a in config.args))
    tests = load_map()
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
        entry = {kind: sorted(set(old.get(kind, ())) | {p for p in kinds.get(kind, ()) if p != test}) for kind in KINDS}
        entry["funcs"] = _funcs(kinds.get("fn", ()), old.get("funcs", {})) if test in alone else {}
        entry["seconds"] = round(file_times.get(test, old.get("seconds", 0.0)), 2)
        entry["slow"] = sorted(set(old.get("slow", ())) | set(slow.get(test, ()))) if narrowed else sorted(slow.get(test, ()))
        tests[test] = {k: v for k, v in entry.items() if v or k == "seconds"}
    exists = {p for e in tests.values() for kind in KINDS for p in e.get(kind, ())}
    exists = {p for p in exists if (ROOT / p).exists()}
    tests = {t: {k: [p for p in v if p in exists] if k in KINDS
                 else {p: q for p, q in v.items() if p in exists} if k == "funcs" else v for k, v in e.items()}
             for t, e in tests.items() if (ROOT / t).is_file()}
    save_map(tests)
    config.get_terminal_writer().line(f"recorded the dependencies of {len(seen)} test files in {_rel(MAP)}")
