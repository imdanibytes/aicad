"""No test asserts on wall-clock time, outside the few that time a subprocess's timeout or cancellation.

A speed claim timed with `time.perf_counter()` or `time.monotonic()` measures how loaded the machine is as much as the
code: in the full parallel run (every CPU busy, OCCT-heavy neighbours) eight such tests failed every time and passed
alone. A test that bounds the work done times it with `time.process_time()` (this process's CPU, all its threads),
which waiting for a CPU does not count; a test that bounds how far a search goes counts its steps. Only a test of a
real timeout, a signal or a cancelled call, whose subject is wall time, may read a wall clock, and then with a bound
far from both the time it takes and the time it guards against (30s against a 60s sleep)."""
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
WALL = re.compile(r"\btime\.(perf_counter|monotonic)\(\)|\b(perf_counter|monotonic)\(\)"
                  r"|\bassert\b.*\.seconds\b.*<")  # or a result's own `seconds` (its wall time) under a bound
# file -> why it may read a wall clock
ALLOWED = {
    "tests/test_cli_timeout.py": "the CLI's --timeout and its SIGINT handling, in a subprocess",
    "tests/test_mcp.py": "a cancelled MCP call is not stuck behind the 60s sleep it cancelled",
    "tests/test_worker.py": "waiting (with a deadline) for a worker subprocess to exit",
    "tests/kernel/fuzz_isolation.py": "the fuzz worker subprocess's per-example timeout",
    "tests/kernel/test_fuzz_isolation.py": "waiting (with a deadline) for the fuzz worker subprocess to exit",
    "tests/architecture/test_test_clocks.py": "this file names the clocks",
}


def test_no_test_reads_a_wall_clock_outside_a_timeout_test():
    found = []
    for path in sorted((REPO / "tests").rglob("*.py")):
        rel = path.relative_to(REPO).as_posix()
        if rel in ALLOWED or rel.startswith("tests/budgets/"):  # budgets run alone, on purpose, against a host baseline
            continue
        for i, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if WALL.search(line) and not line.lstrip().startswith("#"):
                found.append(f"{rel}:{i}: {line.strip()}")
    assert not found, ("a wall clock in a test (time it with time.process_time(), or count steps):\n"
                       + "\n".join(found))


def test_every_allowed_file_still_reads_one():
    stale = [rel for rel in ALLOWED if not WALL.search((REPO / rel).read_text(encoding="utf-8"))]
    assert not stale, f"no wall clock left in {stale}: drop it from ALLOWED"
