"""Inputs that crash OpenCascade itself (a segfault inside OCCT, which no
Python code can catch). Each runs in a subprocess and asserts it exits
cleanly; today they are expected to fail. Crash isolation in milestone 1c
(spec §5.6) runs the kernel in a worker process and turns these into a
`kernel-crash` diagnostic; update these tests to go through that worker
then, and drop the xfail.
"""
import subprocess
import sys
import textwrap

import pytest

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
    return subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=120)


@pytest.mark.xfail(strict=True, reason="OCCT segfault; needs worker-process isolation (spec §5.6, milestone 1c)")
def test_fillet_on_thin_shell_does_not_crash_the_process():
    result = run_in_subprocess(FILLET_ON_THIN_SHELL)
    assert result.returncode == 0, f"exit {result.returncode}: {result.stderr[-500:]}"
