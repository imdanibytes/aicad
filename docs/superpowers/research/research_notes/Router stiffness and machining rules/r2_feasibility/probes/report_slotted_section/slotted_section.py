"""Scratch (R2 feasibility report): does E1's slice classifier (`kernel/sections.py` `region`) tell a drawn T-slot
section from a tube? Spec §3's Unsure ("whether E1's slice classifier tells a slotted section from a tube cheaply").

A 40 x 40 drawn T-slot section, built in OCP as a planar face: four T-slots (mouth 8 wide, lip 4.5 deep; head 14
wide, 7 deep below the lip), so the corners join a 17 x 17 core by ~2.1mm diagonal webs, as a 40-series profile's do.
Variants: with a central Ø8 bore (an inner wire: the spec's hazard), and without one. Each face goes through today's
`region()`; its kind and J are printed beside:
  - item's published It for its 40x40 (1.88 cm^4, item24 0.0.026.03, quoted in plate_coefficients.md);
  - Prandtl FD J of the same drawn outline with the bore FILLED (an upper bound on the true J of the bored section:
    the stress function's admissible set with a hole held constant is a subset of the filled one's).

    cd /Users/danibytes/workspace/aicad/.claude/worktrees/r2-feas && uv run python "<this file>"
"""
import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon, \
    BRepBuilderAPI_MakeWire
from OCP.TopAbs import TopAbs_FACE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS
from OCP.gp import gp_Ax2, gp_Circ, gp_Dir, gp_Pnt

from aicad.kernel.sections import region

W, NECK, LIP, HEAD, HEAD_D, BORE = 40.0, 8.0, 4.5, 14.0, 7.0, 8.0


def rect(x0, x1, y0, y1):
    p = BRepBuilderAPI_MakePolygon()
    for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
        p.Add(gp_Pnt(x, y, 0))
    p.Close()
    return BRepBuilderAPI_MakeFace(p.Wire(), True).Face()


def disc(r):
    e = BRepBuilderAPI_MakeEdge(gp_Circ(gp_Ax2(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1)), r)).Edge()
    return BRepBuilderAPI_MakeFace(BRepBuilderAPI_MakeWire(e).Wire(), True).Face()


def slots():
    """The four T cavities as rectangles (x0, x1, y0, y1)."""
    h = W / 2
    out = []
    for s in (1, -1):
        # +-x side: neck from the face in LIP, head HEAD_D below it
        out.append((s * h - s * LIP, s * h, -NECK / 2, NECK / 2))
        out.append((s * (h - LIP - HEAD_D), s * (h - LIP), -HEAD / 2, HEAD / 2))
        # +-y side
        out.append((-NECK / 2, NECK / 2, s * h - s * LIP, s * h))
        out.append((-HEAD / 2, HEAD / 2, s * (h - LIP - HEAD_D), s * (h - LIP)))
    return [(min(a, b), max(a, b), min(c, d), max(c, d)) for a, b, c, d in out]


def face(bore):
    shape = rect(-W / 2, W / 2, -W / 2, W / 2)
    for r in slots():
        shape = BRepAlgoAPI_Cut(shape, rect(*r)).Shape()
    if bore:
        shape = BRepAlgoAPI_Cut(shape, disc(BORE / 2)).Shape()
    ex = TopExp_Explorer(shape, TopAbs_FACE)
    faces = []
    while ex.More():
        faces.append(TopoDS.Face(ex.Current()))
        ex.Next()
    assert len(faces) == 1, len(faces)
    return faces[0]


def prandtl(h):
    """FD J (cell-centred, φ = 0 outside) of the outline with the bore filled."""
    n = int(round(W / h))
    c = (np.arange(n) + 0.5) * h - W / 2
    X, Y = np.meshgrid(c, c)
    inside = np.ones(X.shape, bool)
    for x0, x1, y0, y1 in slots():
        inside &= ~((X > x0) & (X < x1) & (Y > y0) & (Y < y1))
    idx = -np.ones(inside.shape, int)
    cells = np.argwhere(inside)
    idx[inside] = np.arange(len(cells))
    rows, cols, vals = [], [], []
    for k, (i, j) in enumerate(cells):
        rows.append(k), cols.append(k), vals.append(-4.0)
        for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            a, b = i + di, j + dj
            if 0 <= a < n and 0 <= b < n and inside[a, b]:
                rows.append(k), cols.append(idx[a, b]), vals.append(1.0)
    A = sp.csr_matrix((vals, (rows, cols)), shape=(len(cells), len(cells)))
    phi = spla.spsolve(A.tocsc(), -2.0 * h * h * np.ones(len(cells)))
    return 2.0 * phi.sum() * h * h, inside.sum() * h * h


if __name__ == "__main__":
    print(f"drawn 40x40: mouth {NECK}, lip {LIP}, head {HEAD} x {HEAD_D}, bore Ø{BORE}")
    for bore in (True, False):
        s = region(face(bore), np.array([0.0, 0.0, 1.0]))
        print(f"  bore={bore!s:5}  region(): kind {s.kind:6}  area {s.area:8.1f} mm²  J {s.j:10.0f} mm⁴"
              f"  ({s.j / 1e4:.2f} cm⁴; x{s.j / 18800:.1f} item's 1.88)")
    js = []
    for h in (0.5, 0.25, 0.125):
        j, a = prandtl(h)
        js.append(j)
        print(f"  Prandtl FD, bore filled, h {h}: J {j:10.0f} mm⁴  (area {a:.1f})")
    print(f"  Richardson (first order): {2 * js[-1] - js[-2]:10.0f} mm⁴ = upper bound on the bored section's J")
