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
