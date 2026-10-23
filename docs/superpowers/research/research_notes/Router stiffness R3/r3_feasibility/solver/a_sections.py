"""R3 feasibility, item A (1), (2), (4): sectionproperties' warping solve against aicad's class-based J.

Run: uv run --with sectionproperties python tools/quiet.py "<this dir>/a_sections.py"
Prints: the import time; per shape today's kind and J (`aicad.kernel.sections.region`), the FE J at a converged
mesh, its convergence (mesh area -> J, elements, s), C_w and the shear centre; the Vlasov factor for the open
sections at 200-700mm. Writes a_sections.json beside it."""
import json
import math
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

t0 = time.perf_counter()
import sectionproperties  # noqa: E402,F401
from sectionproperties.analysis import Section  # noqa: E402,F401
from sectionproperties.pre.geometry import Geometry  # noqa: E402,F401
import shapely  # noqa: E402,F401

IMPORT_S = time.perf_counter() - t0

import numpy as np  # noqa: E402
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut  # noqa: E402
from OCP.BRepBuilderAPI import (BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon,  # noqa
                                BRepBuilderAPI_MakeWire)
from OCP.TopAbs import TopAbs_FACE  # noqa: E402
from OCP.TopExp import TopExp_Explorer  # noqa: E402
from OCP.TopoDS import TopoDS  # noqa: E402
from OCP.gp import gp_Ax2, gp_Circ, gp_Dir, gp_Pnt  # noqa: E402

from aicad.kernel.sections import region  # noqa: E402
from occ_poly import converged, polygon, warping  # noqa: E402

Z = np.array([0.0, 0.0, 1.0])
E_AL, G_AL = 69000.0, 26000.0  # MPa: 6061 / Hydro's G (the R2 feasibility study's)


def _poly_face(pts):
    p = BRepBuilderAPI_MakePolygon()
    for x, y in pts:
        p.Add(gp_Pnt(x, y, 0))
    p.Close()
    return BRepBuilderAPI_MakeFace(p.Wire(), True).Face()


def _rect(x0, x1, y0, y1):
    return _poly_face([(x0, y0), (x1, y0), (x1, y1), (x0, y1)])


def _disc_face(r, cx=0.0, cy=0.0):
    e = BRepBuilderAPI_MakeEdge(gp_Circ(gp_Ax2(gp_Pnt(cx, cy, 0), gp_Dir(0, 0, 1)), r)).Edge()
    return BRepBuilderAPI_MakeFace(BRepBuilderAPI_MakeWire(e).Wire(), True).Face()


def _face(shape):
    walk = TopExp_Explorer(shape, TopAbs_FACE)
    return TopoDS.Face(walk.Current())


def _cut(a, *bs):
    s = a
    for b in bs:
        s = BRepAlgoAPI_Cut(s, b).Shape()
    return _face(s)


def t_slot(bore: bool):
    """tests/structure/test_r2_members.py's drawn 40 x 40 (mouth 8, lip 4.5, head 14 x 7), copied."""
    shape = _rect(-20, 20, -20, 20)
    for s in (1, -1):
        for r in ((s * 20 - s * 4.5, s * 20, -4, 4), (s * 8.5, s * 15.5, -7, 7),
                  (-4, 4, s * 20 - s * 4.5, s * 20), (-7, 7, s * 8.5, s * 15.5)):
            x0, x1, y0, y1 = r
            shape = BRepAlgoAPI_Cut(shape, _rect(min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1))).Shape()
    if bore:
        shape = BRepAlgoAPI_Cut(shape, _disc_face(4)).Shape()
    return _face(shape)


def shapes():
    out = {}
    out["rect 40x10 (Roark)"] = _rect(-20, 20, -5, 5)
    out["square 20x20 (Roark)"] = _rect(-10, 10, -10, 10)
    out["round tube 20/16"] = _cut(_disc_face(10), _disc_face(8))
    out["square 20 round an 18 bore"] = _cut(_rect(-10, 10, -10, 10), _disc_face(9))
    out["square tube 20x20x1.5"] = _cut(_rect(-10, 10, -10, 10), _rect(-8.5, 8.5, -8.5, 8.5))
    out["angle 40x40x3"] = _poly_face([(0, 0), (40, 0), (40, 3), (3, 3), (3, 40), (0, 40)])
    out["channel 50x25x3"] = _poly_face([(0, 0), (25, 0), (25, 3), (3, 3), (3, 47), (25, 47), (25, 50), (0, 50)])
    out["tee 40x40x4"] = _poly_face([(-2, 0), (2, 0), (2, 36), (20, 36), (20, 40), (-20, 40), (-20, 36), (-2, 36)])
    out["slit tube 20/16, 1mm slit"] = _cut(_disc_face(10), _disc_face(8), _rect(-0.5, 0.5, 7, 11))
    # the router's X bed, its plain station: floor 14 under two 28-wide ribs, 120 wide, 53 deep (lib/stage.py)
    out["router X bed U 120x53 (plain station)"] = _poly_face(
        [(-60, -53), (60, -53), (60, 0), (32, 0), (32, -39), (-32, -39), (-32, 0), (-60, 0)])
    out["drawn T-slot 40x40, no bore"] = t_slot(False)
    out["drawn T-slot 40x40, Ø8 bore"] = t_slot(True)
    return out


def vlasov(j, cw, length, g=G_AL, e=E_AL):
    """Both ends' warping restrained (fixed-fixed, uniform torque): the twist over St Venant's 1 - tanh(kL/4)/(kL/4)
    (the prompt's form, k = sqrt(GJ/(E·C_w)))."""
    if cw <= 0:
        return 1.0, math.inf
    k = math.sqrt(g * j / (e * cw))
    x = k * length / 4
    return 1 - math.tanh(x) / x, k * length


def main():
    print(f"sectionproperties import: {IMPORT_S:.2f}s")
    rows = []
    for name, face in shapes().items():
        today = region(face, Z)
        poly = polygon(face, Z)
        conv, first = converged(poly, rel=0.01)
        fine = conv[-1]
        rel = today.j / fine["j"]
        print(f"\n{name}: area {poly.area:.2f}mm² (OCCT {today.area:.2f}); today {today.kind} J {today.j:.4g}mm⁴; "
              f"FE J {fine['j']:.4g} (today/FE {rel:.3f}); C_w {fine['cw']:.4g}mm⁶; shear centre off the centroid "
              f"({fine['sc'][0]:.3g}, {fine['sc'][1]:.3g})mm")
        for r in conv:
            print(f"   mesh {r['mesh']:9.4g}mm²  {r['elements']:6d} el  J {r['j']:.6g}  ({r['j'] / fine['j'] - 1:+.4%})"
                  f"  {r['time']:.3f}s (mesh {r['mesh_time']:.3f}s)")
        print(f"   within 1% of the finest at mesh {first['mesh']:.4g}mm² ({first['elements']} el, {first['time']:.3f}s)")
        vl = {L: vlasov(fine["j"], fine["cw"], L) for L in (200, 300, 500, 700)}
        if fine["cw"] > 1e-6 * fine["j"] * poly.area:
            print("   Vlasov factor (both ends warping-restrained) at L 200/300/500/700mm: " +
                  ", ".join(f"{vl[L][0]:.3f} (kL {vl[L][1]:.3g})" for L in vl))
        rows.append(dict(name=name, kind=today.kind, j_today=today.j, j_fe=fine["j"], ratio=rel, cw=fine["cw"],
                         sc=fine["sc"], conv=conv, first=first, vlasov={L: v[0] for L, v in vl.items()}))
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "a_sections.json"), "w") as fh:
        json.dump(dict(import_s=IMPORT_S, rows=rows), fh, indent=1, default=float)


if __name__ == "__main__":
    main()
