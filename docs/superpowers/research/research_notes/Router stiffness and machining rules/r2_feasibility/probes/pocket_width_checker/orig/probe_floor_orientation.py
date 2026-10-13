"""OCCT-048 on aicad's own floors depends on the face's orientation: F08's annulus floor (a Ø40 pocket round a Ø20
island, FORWARD, +z circle axes) and F21's counterbore floor (Ø10 round the Ø5.5 clearance hole, REVERSED, -z axes),
each offset inward by 0.5 as built and Reversed(), Arc joins.
Run: cd <worktree> && uv run --with shapely python "<probes>/pocket_width/probe_floor_orientation.py"
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import numpy as np  # noqa: E402
from OCP.GeomAbs import GeomAbs_Arc  # noqa: E402
from OCP.TopoDS import TopoDS  # noqa: E402

import lib_pw as L  # noqa: E402
from repro_makeoffset_refusals import result  # noqa: E402

for name in ("F08_annulus", "F21_counterbore"):
    b = L.load_fixtures([name])[0]
    for f, h in L.floor_faces(b, np.array((0, 0, 1.0)), skip_holes=False):
        fr = TopoDS.Face(f.Reversed())
        print(f"{name} floor at {h}: {str(f.Orientation()).split('_')[-1]}; -0.5 as built: {result(f, GeomAbs_Arc, 0.5)}; "
              f"reversed: {result(fr, GeomAbs_Arc, 0.5)}")
