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
writes the user's cache, and its first solve of each section is cold.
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

os.environ["AICAD_CACHE_DIR"] = _store = tempfile.mkdtemp(prefix="aicad-test-store-")
atexit.register(shutil.rmtree, _store, ignore_errors=True)

settings.register_profile(
    "ci", max_examples=25, deadline=None, derandomize=True,
    suppress_health_check=[HealthCheck.too_slow],
)
settings.register_profile(
    "fuzz", max_examples=1000, deadline=None, derandomize=False,
    suppress_health_check=[HealthCheck.too_slow],
)
settings.load_profile("ci")
