"""Record the test map (`tests/deps.jsonl`) with each test file in a process of its own:

    uv run python tools/record_map.py                      # every test file, -j the CPU count at a time
    uv run python tools/record_map.py tests/mech -j 4 -- -m "not budget" -q

A test process imports a module once and keeps what it caches (a catalogue
built once, a kit registry loaded once), so a test file that runs after
another in the same process never runs that code itself: its functions,
as `--record-deps` sees them, are only what the earlier files left undone.
The plugin keeps a test file's functions only where the file had its
process to itself (`tools/testing/plugin.py`), and this runs each file so:
one `pytest --record-deps` per file, `-j` at a time, each into a map of its
own, then laid over `tests/deps.jsonl`. It costs a process start per file
(an import of aicad), not a rerun.

Exits non-zero when any file's tests failed, after printing each failed
file's summary.
"""
import argparse
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.affected_tests import test_files  # noqa: E402
from tools.testing.plugin import BLAS_THREADS, MAP, exit_code, load_map, save_map  # noqa: E402

def record(files: list[str], extra: list[str], jobs: int, path: Path = MAP) -> int:
    """Run each test file in its own `pytest --record-deps` process, `jobs` at a time, and lay the entries they
    recorded over the map at `path` (not a killed process's: it is cut short); the worst exit code (`exit_code`: 0
    when every file passed or had nothing to run)."""
    with tempfile.TemporaryDirectory(prefix="aicad-record-") as directory:
        def one(i_file):
            i, file = i_file
            env = {**os.environ, "AICAD_TESTDEPS_MAP": os.path.join(directory, f"{i}.jsonl"),
                   **{name: os.environ.get(name, "1") for name in BLAS_THREADS}}  # `jobs` processes: one CPU each
            run = subprocess.run([sys.executable, "-m", "pytest", "-p", "no:xdist", "--record-deps", file, *extra],
                                 cwd=ROOT, env=env, capture_output=True, text=True)
            return file, run

        failed = 0
        with ThreadPoolExecutor(max_workers=jobs) as pool:
            for file, run in pool.map(one, enumerate(files)):
                code = exit_code(run.returncode)
                if code == 0:
                    print(f"{file}: {_last(run.stdout)}", flush=True)
                    continue
                failed = max(failed, code)
                if run.returncode < 0:
                    Path(directory, f"{files.index(file)}.jsonl").unlink(missing_ok=True)
                print(f"{file}: FAILED (exit {run.returncode})\n{_tail(run.stdout + run.stderr)}", flush=True)
        tests = load_map(path)
        for name in sorted(os.listdir(directory)):
            tests.update(load_map(Path(directory) / name))
    save_map({t: e for t, e in tests.items() if (ROOT / t).is_file()}, path)
    return failed


def _last(text: str) -> str:
    lines = [line for line in text.splitlines() if line.strip()]
    return lines[-1] if lines else ""


def _tail(text: str, lines: int = 60) -> str:
    return "\n".join(text.splitlines()[-lines:])


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    extra: list[str] = []
    if "--" in argv:
        at = argv.index("--")
        argv, extra = argv[:at], argv[at + 1:]
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0], epilog=__doc__.split("\n\n", 1)[1],
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("paths", nargs="*", help="test files or directories (default: every test file)")
    parser.add_argument("-j", "--jobs", type=int, default=os.cpu_count() or 1, help="files run at once")
    args = parser.parse_args(argv)
    files = test_files()
    if args.paths:
        wanted = [Path(p).as_posix().rstrip("/") for p in args.paths]
        files = [f for f in files if any(f == w or f.startswith(w + "/") for w in wanted)]
    return record(files, extra, args.jobs)


if __name__ == "__main__":
    sys.exit(main())
