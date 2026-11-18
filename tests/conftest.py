"""Hypothesis profiles. `ci` (loaded by default) is small and derandomized so
the normal suite stays fast and deterministic (spec §5.4); `fuzz` is a long
random hunt, different on every run unless `--hypothesis-seed` is given:

    uv run pytest tests/kernel/test_fuzz_ops.py -k random --hypothesis-profile=fuzz

The op, loft, revolve and taper fuzz run each example in a worker process
(`tests/kernel/fuzz_isolation.py`, which keeps the list of known OCCT crash
classes): a native crash there is logged to `tests/kernel/fuzz_crashes.jsonl`
and passes when known, fails when not. `AICAD_FUZZ_ISOLATE=0` runs them in
process instead.

Do not register a profile named "default": that mutates Hypothesis's built-in
default, which every other profile then inherits (e.g. derandomize=True).

The solve store (`aicad.kernel.solve_store`, R3 plan Decision 2) points at a
fresh temp dir for the session, before any test runs: the suite never reads or
writes the user's cache, and the run's first solve of each section is cold.
Under `-n` the run's xdist workers share the one store their controller made
(a section one worker solved, the others read; the store's writes are atomic):
a worker takes the controller's store when `STORE_OWNER` names its parent, so
a pytest a test starts makes its own.
"""
import atexit
import os
import shutil
import tempfile

from hypothesis import HealthCheck, settings

from aicad.worker import quiet_fatal_signals

# A native crash inside the test process (e.g. a new OCCT segfault found by
# the fuzz profile) still prints its stack (pytest's faulthandler) and stops
# the run with the signal's number as exit code, but on macOS without a
# crash report or the "report a problem" dialog.
quiet_fatal_signals()

STORE, STORE_OWNER = "AICAD_TEST_STORE", "AICAD_TEST_STORE_OWNER"
if os.environ.get(STORE_OWNER) == str(os.getppid()) and os.path.isdir(os.environ.get(STORE, "")):
    _store = os.environ[STORE]  # an xdist worker: its controller's store
else:
    _store = tempfile.mkdtemp(prefix="aicad-test-store-")
    os.environ[STORE], os.environ[STORE_OWNER] = _store, str(os.getpid())
    atexit.register(shutil.rmtree, _store, ignore_errors=True)
os.environ["AICAD_CACHE_DIR"] = _store
# a build's checks run in its own process (`kernel.check_pool`): the suite's parallel-check tests ask for workers
os.environ.setdefault("AICAD_CHECK_WORKERS", "1")

settings.register_profile(
    "ci", max_examples=25, deadline=None, derandomize=True,
    suppress_health_check=[HealthCheck.too_slow],
)
settings.register_profile(
    "fuzz", max_examples=1000, deadline=None, derandomize=False,
    suppress_health_check=[HealthCheck.too_slow],
)
settings.load_profile("ci")

# The isolation guard (tests/isolation.py): a test module that leaves the process changed fails, and is undone.
from tests.isolation import (  # noqa: E402, F401
    pytest_make_collect_report,
    pytest_runtest_makereport,
    pytest_runtest_protocol,
    pytest_runtest_setup,
)
