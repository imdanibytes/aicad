"""Inputs that crash OpenCascade itself (a segfault inside OCCT, which no
Python code can catch). Builds run in a worker process (spec §5.6,
`aicad.client.WorkerClient`), so each of these is a `kernel-crash`
diagnostic instead of a dead process; the client restarts the worker.

The part files live in `tests/fixtures/projects/worker/parts/`; each
translates a fuzz program (kept here, as found) into DSL features that make
the same kernel calls. `tests/test_worker.py` checks the full crash result
(the feature named, its source line, the next request succeeding).
"""
import re
import shutil
from pathlib import Path

import pytest

# Each test crashes a worker subprocess on purpose; the worker exits quietly
# (no macOS crash report), so these run with the suite (see pyproject.toml).
pytestmark = pytest.mark.crash

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "projects" / "worker"

# Found by fuzzing (random seed 41): fillet on a thin-walled shell with a
# radius about equal to the wall thickness segfaults in
# BRepFilletAPI_MakeFillet::Build. As a part: `parts/crash.py` (the box
# shelled open at `right`, then the edges of `front` filleted, both by
# 3.713418323542908 / 2).
FILLET_ON_THIN_SHELL = (
    (25.4, 10.000000000000002, 41.229577010335525),
    [
        ("shell", 0.6398828076131597, 0.8, 3.713418323542908, 442),
        ("fillet", 0.6398828076131597, 0.8, 3.713418323542908, 442),
    ],
)


def test_fillet_on_thin_shell_is_a_kernel_crash(tmp_path):
    from aicad.client import WorkerClient

    root = shutil.copytree(FIXTURE, tmp_path / "worker")
    with WorkerClient() as client:
        reply = client.build("parts/crash.py", root=str(root))
    codes = [d["code"] for d in reply["result"]["diagnostics"]]
    assert codes == ["kernel-crash"], reply["text"]
    # any fatal signal (SIGSEGV on macOS), including one Python has no name for
    assert re.search(r"\((SIG[A-Z0-9]+|signal \d+)\)", reply["result"]["diagnostics"][0]["message"])


# Found by fuzzing (2026-09-28): a fillet on a body that already carries a
# boss, fillets and a chamfer segfaults in BRepFilletAPI_MakeFillet::Build,
# the same place as FILLET_ON_THIN_SHELL.
FILLET_AFTER_FILLET_AND_CHAMFER = (
    (59.30574298810837, 30.82967574728522, 49.318015313442686),
    [
        ("boss", 0.7803218118995543, 0.6752831013044263, 2.698848212458022, 344),
        ("fillet", 0.2, 0.2509483836626573, 3.741562621041206, 46),
        ("chamfer", 0.518416876758033, 0.7887576070536169, 3.743112445314438, 140),
        ("fillet", 0.5, 0.4523747402849816, 3.336276916440881, 196),
        ("fillet", 0.2, 0.2509483836626573, 3.741562621041206, 46),
    ],
)


@pytest.mark.parametrize("program", [FILLET_ON_THIN_SHELL, FILLET_AFTER_FILLET_AND_CHAMFER],
                         ids=["fillet_on_thin_shell", "fillet_after_fillet_and_chamfer"])
def test_the_program_still_crashes_occt(program):
    """Each known crash, run as a fuzz program in its own process. If this
    fails, OCCT no longer crashes on it: move it to the fuzz REGRESSIONS."""
    import signal
    import subprocess
    import sys

    code = ("from aicad.worker import quiet_fatal_signals; quiet_fatal_signals()\n"
            "from tests.kernel.test_fuzz_ops import run_program\n"
            f"run_program({program!r})\n")
    root = Path(__file__).resolve().parents[2]
    proc = subprocess.run([sys.executable, "-c", code], cwd=root, capture_output=True, timeout=120)
    fatal = {int(signal.SIGSEGV), int(signal.SIGBUS), -int(signal.SIGSEGV), -int(signal.SIGBUS)}
    assert proc.returncode in fatal, f"exit {proc.returncode}: {proc.stderr.decode()[-2000:]}"
