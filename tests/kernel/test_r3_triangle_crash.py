"""Triangle (cytriangle 3.0.2, `sectionproperties`' mesher) segfaults on a polygon whose hole touches its outline at a
point (R3 Task 5, found by tests/kernel/test_fuzz_r3_warping.py under the fuzz profile).

What: a valid shapely Polygon (shapely's rule allows a hole to touch its shell at one point), a 20 x 10 rectangle with
a vertex at (20, 5) on its right side and a round hole (16 pieces, r 3, centre (17, 5)) through that vertex,
oriented (shapely's `orient`, as aicad's conversion gives it), meshed by
`sectionproperties.pre.geometry.Geometry(geom=poly).create_mesh(mesh_sizes=[A/400])`.
Expected: a mesh, or a Python exception.
Actual: the process dies with SIGSEGV inside `create_mesh` (cytriangle's triangulate), about one run in five (4 of
20; nondeterministic, so undefined behaviour, not a fixed fault). Of twelve such variants (16, 36 or 64 pieces,
either side, the touching piece first or halfway round) five crashed on a single run each; the fuzz's was a round
hole touching a notched outline's corner. A hole 0.05mm clear of the side never crashed (0 of 20). Not OpenCascade's:
the polygon is aicad's conversion of an OCCT face (`aicad.structure.kernel.warping.polygon`), and the crash is the mesher's.

No aicad import. The snippet runs in a subprocess so the crash cannot take pytest down; the test passes while the
mesher still crashes, and names aicad's guard."""
import signal
import subprocess
import sys
from importlib.metadata import version

import pytest

pytestmark = pytest.mark.crash

GUARD = "src/aicad/structure/kernel/warping.py:_apart (rings that touch are refused before the mesh: the class rule's fallback)"

REPRO = """
import math
from shapely.geometry import Polygon
from shapely.geometry.polygon import orient
from sectionproperties.pre.geometry import Geometry

hole = [(17 + 3 * math.cos(2 * math.pi * i / 16), 5 + 3 * math.sin(2 * math.pi * i / 16)) for i in range(16)]
poly = orient(Polygon([(0, 0), (20, 0), (20, 5), (20, 10), (0, 10)], [hole]))
assert poly.is_valid and poly.exterior.intersects(poly.interiors[0])
Geometry(geom=poly).create_mesh(mesh_sizes=[poly.area / 400])
print("meshed")
"""


TRIES = 30  # it crashes about one run in five (4 of 20; a hole 0.05mm clear of the side: 0 of 20)


def test_triangle_segfaults_on_a_hole_touching_its_outline():
    """Not every run crashes (undefined behaviour, not a deterministic fault): the test passes on the first crash in
    `TRIES` runs (all meshing: under 0.2% at one in five)."""
    outs = []
    for _ in range(TRIES):
        run = subprocess.run([sys.executable, "-c", REPRO], capture_output=True, text=True, timeout=120)
        if run.returncode in (-signal.SIGSEGV, signal.SIGSEGV):
            return
        assert run.returncode == 0, run.stderr[-500:]
        outs.append(run.stdout.strip())
    pytest.fail(f"cytriangle {version('cytriangle')} no longer crashes in {TRIES} runs ({set(outs)}): the guard "
                f"{GUARD} may go")
