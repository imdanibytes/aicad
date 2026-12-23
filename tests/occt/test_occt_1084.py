"""OCCT-1084: `TDF_Label.FindAttribute` of an attribute the label does not have segfaults.

What: a new label with no name, asked for its `TDataStd_Name`.
Expected: False, as `IsAttribute` says.
Actual: a segfault.

Pure OCP, no aicad import; it crashes, so it runs in a subprocess.
"""
import signal
import subprocess
import sys

import pytest

ENTRY = "OCCT-1084"
GUARD = "kernel/xcaf.py `_label_name` asks `IsAttribute` first"
SCRIPT = """
from OCP.TDataStd import TDataStd_Name
from OCP.TDF import TDF_Data, TDF_TagSource
data = TDF_Data()
label = TDF_TagSource.NewChild_s(data.Root())
print("has it:", label.IsAttribute(TDataStd_Name.GetID_s()), flush=True)
print("found:", label.FindAttribute(TDataStd_Name.GetID_s(), TDataStd_Name()), flush=True)
"""


@pytest.mark.crash
def test_a_label_without_the_attribute_crashes():
    run = subprocess.run([sys.executable, "-c", SCRIPT], capture_output=True, text=True, timeout=120)
    assert "has it: False" in run.stdout, run.stderr
    assert run.returncode in (-signal.SIGSEGV, -signal.SIGBUS, signal.SIGSEGV) and "found" not in run.stdout, f"{ENTRY} appears fixed: remove the guard ({GUARD})"
