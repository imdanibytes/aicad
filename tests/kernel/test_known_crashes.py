"""Inputs that crash OpenCascade itself (a segfault inside OCCT, which no
Python code can catch). Each runs in a subprocess and asserts it exits
cleanly; today they are expected to fail. Crash isolation in milestone 1c
(spec §5.6) runs the kernel in a worker process and turns these into a
`kernel-crash` diagnostic; update these tests to go through that worker
then, drop the xfail, and delete the `..._segfaults_today` pin.

The xfail only accepts a segfault: any other failure (an import error, a
Python exception, a timeout) is a real test failure, so the xfail cannot
pass for the wrong reason.
"""
import signal
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

# Opt-in only (see pyproject.toml): each test crashes a subprocess on purpose.
pytestmark = pytest.mark.crash

REPO_ROOT = Path(__file__).resolve().parents[2]

# Found by fuzzing (random seed 41): fillet on a thin-walled shell with a
# radius about equal to the wall thickness segfaults in
# BRepFilletAPI_MakeFillet::Build.
FILLET_ON_THIN_SHELL = (
    (25.4, 10.000000000000002, 41.229577010335525),
    [
        ("shell", 0.6398828076131597, 0.8, 3.713418323542908, 442),
        ("fillet", 0.6398828076131597, 0.8, 3.713418323542908, 442),
    ],
)


def run_in_subprocess(program) -> subprocess.CompletedProcess:
    code = textwrap.dedent(f"""
        from tests.kernel.test_fuzz_ops import run_program
        run_program({program!r})
    """)
    try:
        return subprocess.run(
            [sys.executable, "-c", code], cwd=REPO_ROOT, capture_output=True, text=True, timeout=120
        )
    except subprocess.TimeoutExpired as err:
        pytest.fail(f"subprocess timed out after {err.timeout}s (expected a segfault or a clean exit)")


@pytest.mark.xfail(
    strict=True, raises=AssertionError,
    reason="OCCT segfault; needs worker-process isolation (spec §5.6, milestone 1c)",
)
def test_fillet_on_thin_shell_does_not_crash_the_process():
    result = run_in_subprocess(FILLET_ON_THIN_SHELL)
    if result.returncode not in (0, -signal.SIGSEGV):
        pytest.fail(f"unexpected exit {result.returncode} (not a segfault): {result.stderr[-500:]}")
    assert result.returncode == 0, f"exit {result.returncode} (SIGSEGV): {result.stderr[-500:]}"


def test_fillet_on_thin_shell_segfaults_today():
    """Pins today's failure mode, so the xfail above is known to be a segfault."""
    result = run_in_subprocess(FILLET_ON_THIN_SHELL)
    assert result.returncode == -signal.SIGSEGV, f"exit {result.returncode}: {result.stderr[-500:]}"
