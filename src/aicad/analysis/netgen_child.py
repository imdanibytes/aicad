"""Mesh one body with Netgen: `python -P netgen_child.py ASKED.json OUT.npz`. It runs in a process of its own: Netgen
carries its own copy of OpenCascade, which must not meet aicad's in one process, and a mesher that crashes or hangs must
not take the build with it. It imports nothing of aicad.

ASKED: `brep` (a file), `size` (mm, the largest element), `grading`, `curvature`, `per_edge`, `near` (elements
across a gap between edges; 0: not asked), `points` ([x, y, z, size] where it is to be finer), `surface_only`.
OUT: `points`, `tets` and `tris` (netgen's node order put into VTK's), `tri_face` (0-based, in the body's face order)."""
import json
import sys

import numpy as np

TETS = [0, 2, 1, 3, 5, 7, 4, 6, 9, 8]  # netgen's tets wind the other way: corners 1 and 2 changed over
TRIS = [0, 1, 2, 5, 3, 4]


def main(asked: str, out: str) -> int:
    from netgen.meshing import MeshingStep, SetMessageImportance
    from netgen.occ import OCCGeometry
    from pyngcore import SetNumThreads

    SetMessageImportance(0)
    SetNumThreads(1)  # the same mesh every run
    with open(asked) as f:
        a = json.load(f)
    geometry = OCCGeometry(a["brep"])
    options = {"maxh": a["size"], "grading": a["grading"], "curvaturesafety": a["curvature"],
               "segmentsperedge": a["per_edge"]}
    if a["near"]:
        options["closeedgefac"] = a["near"]
    if a["surface_only"]:
        options["perfstepsend"] = MeshingStep.MESHSURFACE
    if a["points"]:
        options["meshsizefilename"] = a["brep"] + ".sizes"
        with open(options["meshsizefilename"], "w") as f:
            f.write(f"{len(a['points'])}\n" + "".join(" ".join(map(repr, p)) + "\n" for p in a["points"]) + "0\n")
    mesh = geometry.GenerateMesh(**options)
    if not a["surface_only"]:
        mesh.SecondOrder()
    tris = mesh.Elements2D().NumPy()
    nodes = tris["nodes"].astype(np.int64) - 1
    found = {"points": np.array(mesh.Coordinates()), "tri_face": tris["index"].astype(np.int64) - 1}
    if a["surface_only"]:
        found["tris"] = nodes[:, :3]
    else:
        found["tris"] = nodes[:, :6][:, TRIS]
        found["tets"] = mesh.Elements3D().NumPy()["nodes"].astype(np.int64)[:, :10][:, TETS] - 1
    np.savez(out, **found)
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
