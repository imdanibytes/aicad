"""OCCT-060: `BRepOffsetAPI_MakeOffset(face, join).Perform` segfaults on any inward offset of a one-edge circle of r ≤ 1.

What: a one-edge circle wire (r ≤ 1, at the origin, either sense) made a face by `BRepBuilderAPI_MakeFace(wire,
True)`, and its inward offset asked: `Perform(-t)` on its own plane (R2 fix H1, the final review's m23), or
`Perform(+t)` on that plane turned over, `BRepBuilderAPI_MakeFace(gp_Pln(loc, -axis), wire, True)`, the same inward
offset (as aicad's `_loop_offset` retried a hole loop OCCT-056 offset the wrong way, before R2 fix C3). The face is
valid under `BRepCheck_Analyzer`, FORWARD, of area πr².
Expected: an offset, done or not done, as for any valid face (r 1.001 is done or "not done").
Actual: the process dies with SIGSEGV inside `Perform` for every r ≤ 1.000 tried (0.2, 0.5, 1), at every inward t
tried (0.01 to 5), with either join, either circle sense, at the origin or (30, -20). The outward offsets are done
(`Perform(+0.3)` on its own plane, `Perform(-0.5)` turned over); r 1.001 does not crash. Found by the R2 fix C2
re-review (`.superpowers/sdd/probes/c2rr/turned2.py`): a printed 20 x 20 x 50 bar with a Ø2 bore drilled from its top
died in `region` (fix-C2-rereview C1); the own-plane case by the final review's C3 deep-dive.

Pure OCP, no aicad import. The snippet runs in a subprocess so the crash cannot take pytest down; the test passes
while OCCT still crashes.
"""
import signal
import subprocess
import sys
from importlib.metadata import PackageNotFoundError, version

import pytest

pytestmark = pytest.mark.crash

ENTRY = "OCCT-060"
GUARD = ("src/aicad/structure/kernel/sections_solved.py:_loop_offset (a one-edge circle is offset exactly, `_disc`, never by "
         "OpenCascade; a loop is never laid turned over)")

# On macOS route fatal signals straight to _exit(signum): the child exits with the signal's number instead of opening
# a crash report dialog.
QUIET = """
import ctypes, sys
if sys.platform == "darwin":
    libc = ctypes.CDLL(None)
    libc.signal.argtypes = [ctypes.c_int, ctypes.c_void_p]
    libc.signal.restype = ctypes.c_void_p
    for sig in (4, 6, 7, 8, 10, 11):
        libc.signal(sig, ctypes.cast(libc._exit, ctypes.c_void_p))
"""

REPRO = """
import sys
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakeWire
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepGProp import BRepGProp
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeOffset
from OCP.GeomAbs import GeomAbs_Arc, GeomAbs_Intersection
from OCP.GProp import GProp_GProps
from OCP.gp import gp_Ax2, gp_Circ, gp_Dir, gp_Pln, gp_Pnt

r, t, sense, turned, join = float(sys.argv[1]), float(sys.argv[2]), float(sys.argv[3]), sys.argv[4], sys.argv[5]
circle = gp_Circ(gp_Ax2(gp_Pnt(0, 0, 0), gp_Dir(0, 0, sense)), r)
wire = BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(circle).Edge()).Wire()
face = BRepBuilderAPI_MakeFace(wire, True).Face()
if turned == "turned":
    plane = BRepAdaptor_Surface(face).Plane()
    face = BRepBuilderAPI_MakeFace(gp_Pln(plane.Location(), plane.Axis().Direction().Reversed()), wire, True).Face()
props = GProp_GProps()
BRepGProp.SurfaceProperties_s(face, props)
print("valid", BRepCheck_Analyzer(face).IsValid(), round(abs(props.Mass()), 4), flush=True)
op = BRepOffsetAPI_MakeOffset(face, GeomAbs_Arc if join == "arc" else GeomAbs_Intersection)
print("calling Perform", flush=True)
op.Perform(t)
print("returned, IsDone", op.IsDone(), flush=True)
"""


def occt_version() -> str:
    try:
        return f"cadquery-ocp {version('cadquery-ocp')}"
    except PackageNotFoundError:
        return "unknown"


def crash_signals() -> set[int]:
    """Exit codes of a child killed by SIGSEGV or SIGBUS: the signal's number on macOS (QUIET's _exit), minus it
    elsewhere."""
    sigs = {int(signal.SIGSEGV), int(getattr(signal, "SIGBUS", signal.SIGSEGV))}
    return sigs | {-s for s in sigs}


def _run(r: float, t: float, sense: float = 1.0, turned: str = "turned", join: str = "intersection"):
    proc = subprocess.run([sys.executable, "-c", QUIET + REPRO, repr(r), repr(t), repr(sense), turned, join],
                          capture_output=True, text=True, timeout=60)
    return proc, proc.stdout.strip().splitlines()


def test_a_small_circle_on_its_plane_turned_over_segfaults_in_its_outward_offset():
    """The turned plane's +t (an inward offset there); `test_a_small_circles_inward_offset_on_its_own_plane_segfaults`
    the own plane's -t."""
    for args, done in (((1.0, 1.2, 1.0, "own"), "True"), ((1.0, -0.5), "True"), ((1.001, 1.2), "False")):  # controls
        proc, out = _run(*args)
        assert proc.returncode == 0 and out[-1] == f"returned, IsDone {done}", (args, proc.returncode, out,
                                                                                proc.stderr[-500:])
    for r, t, sense, join in ((1.0, 1.2, 1.0, "intersection"), (1.0, 1.2, -1.0, "intersection"),
                              (0.5, 0.2, 1.0, "arc")):
        proc, out = _run(r, t, sense, "turned", join)
        fixed = (f"{ENTRY} appears fixed in this OCCT version ({occt_version()}): re-check the guard at {GUARD} and "
                 f"the catalog entry (r {r}, t {t}, sense {sense}, {join}: exit {proc.returncode}; stdout {out[-2:]}; "
                 f"stderr {proc.stderr[-1500:]})")
        assert out and out[0] == f"valid True {round(3.14159265 * r * r, 4)}", fixed
        assert proc.returncode in crash_signals(), fixed
        assert out[-1] == "calling Perform", fixed  # it died in the call itself


def test_a_small_circles_inward_offset_on_its_own_plane_segfaults():
    """R2 fix H1 (the final review's m23): not the turned plane: any inward offset of a one-edge circle of r ≤ 1
    segfaults, `Perform(-t)` on its own plane; outward (+0.3) and r 1.001 are done."""
    for args in ((1.0, 0.3, 1.0, "own"), (1.001, -0.3, 1.0, "own")):  # controls
        proc, out = _run(*args)
        assert proc.returncode == 0 and out[-1] == "returned, IsDone True", (args, proc.returncode, out,
                                                                             proc.stderr[-500:])
    for r, t, sense, join in ((0.5, -0.1, 1.0, "intersection"), (1.0, -0.01, 1.0, "intersection"),
                              (1.0, -0.3, -1.0, "intersection"), (0.5, -0.3, 1.0, "arc")):
        proc, out = _run(r, t, sense, "own", join)
        fixed = (f"{ENTRY} appears fixed on the own plane in this OCCT version ({occt_version()}): re-check the guard "
                 f"at {GUARD} and the catalog entry (r {r}, t {t}, sense {sense}, {join}: exit {proc.returncode}; "
                 f"stdout {out[-2:]}; stderr {proc.stderr[-1500:]})")
        assert out and out[0] == f"valid True {round(3.14159265 * r * r, 4)}", fixed
        assert proc.returncode in crash_signals(), fixed
        assert out[-1] == "calling Perform", fixed
