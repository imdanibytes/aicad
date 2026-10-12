"""OCCT-037: STEP writer state is process-wide and its product names carry a counter.

What: `STEPControl_Writer` names each product "Open CASCADE STEP translator
8.0 <n>" with a counter that runs across every writer in the process, so the
same shape written twice gives two different files; and the default messenger
prints transfer statistics to stdout.
Input: one 10mm `MakeBox` written by two fresh `STEPControl_Writer`s in one
process.
Expected: identical files (a fixed or empty product name), nothing on stdout.
Actual: product names "... 8.0 1" then "... 8.0 2"; "Statistics on Transfer"
on stdout.

Pure OCP, no aicad import. The writes run in a subprocess so the counter
starts fresh and the messenger's stdout is captured.
"""
import re
import subprocess
import sys
from importlib.metadata import PackageNotFoundError, version


def occt_version() -> str:
    try:
        return f"cadquery-ocp {version('cadquery-ocp')}"
    except PackageNotFoundError:
        return "unknown"


FIXED = ("OCCT-037 appears fixed in this OCCT version ({}): re-check the guard at "
         "src/aicad/kernel/export.py:_step (and _step_settings, _quiet) and the catalog entry")

SNIPPET = """
import os, sys, tempfile
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.STEPControl import STEPControl_AsIs, STEPControl_Writer

box = BRepPrimAPI_MakeBox(10, 10, 10).Shape()
folder = tempfile.mkdtemp()
for i in range(2):
    writer = STEPControl_Writer()
    writer.Transfer(box, STEPControl_AsIs)
    path = os.path.join(folder, f"box{i}.step")
    writer.Write(path)
    with open(path) as f:
        sys.stderr.write("FILE " + " ".join(f.read().split()) + "\\n")
"""


def test_two_writes_of_one_box_name_their_products_by_a_counter():
    proc = subprocess.run([sys.executable, "-c", SNIPPET], capture_output=True, text=True, timeout=60)
    assert proc.returncode == 0, proc.stderr[-2000:]
    files = [line[5:] for line in proc.stderr.splitlines() if line.startswith("FILE ")]
    assert len(files) == 2
    names = [re.findall(r"PRODUCT\('([^']*)'", f) for f in files]
    # measured: [['Open CASCADE STEP translator 8.0 1'], ['Open CASCADE STEP translator 8.0 2']]
    assert names[0] != names[1], FIXED.format(occt_version()) + f" (names {names})"
    assert all(re.fullmatch(r"Open CASCADE STEP translator \S+ \d+", n[0]) for n in names), names
    assert "Statistics on Transfer" in proc.stdout, FIXED.format(occt_version()) + " (stdout now quiet)"
