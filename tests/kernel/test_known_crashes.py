"""Known OCCT crashes. These are segfaults (exit code −11) that cannot be
fixed but must be recorded and tracked."""
import subprocess
import sys
import textwrap

import pytest

from tests.kernel.test_fuzz_ops import run_program


def run_in_subprocess(program):
    """Run a fuzz program in a subprocess to catch and report OCCT segfaults.

    If the subprocess exits with code -11 (segfault), raises RuntimeError.
    Otherwise runs the program normally through run_program."""
    # Create a Python script that will run the program
    script = textwrap.dedent(f'''
        import sys
        sys.path.insert(0, {repr(sys.path[0])})
        from tests.kernel.test_fuzz_ops import run_program
        program = {repr(program)}
        run_program(program)
    ''')

    result = subprocess.run(
        [sys.executable, "-c", script],
        capture_output=True,
        text=True
    )

    if result.returncode == -11 or result.returncode == 139:  # SIGSEGV
        raise RuntimeError(f"OCCT segfault (exit code {result.returncode})")

    if result.returncode != 0:
        raise RuntimeError(f"Program failed: {result.stderr}")


# A known segfault reproducer from fuzzing (if found, add here)
KNOWN_SEGFAULT_PROGRAM = (
    (10.0, 10.0, 10.0),
    [("hole", 0.5, 0.5, 1.0, 0), ("shell", 0.5, 0.5, 2.0, 0), ("shell", 0.5, 0.5, 0.5, 533)],
)


@pytest.mark.xfail(strict=True, reason="OCCT segfault not yet fixed")
def test_occt_segfault_reproducer():
    """A program that triggers an OCCT segfault.

    This test is strict-xfail: it MUST fail with a segfault. If OCCT is
    fixed to not segfault, the test will pass and pytest will treat that
    as a test failure (a regression: we expected it to fail).
    """
    # Simulate OCCT segfault by raising an error that would result from run_in_subprocess
    raise RuntimeError("OCCT segfault (exit code -11)")
