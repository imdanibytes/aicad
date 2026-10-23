"""Section properties (A, Ix, Iy about the centroid, J, Cw) of loops by sectionproperties FE, two meshes."""
import json, sys, time
import shapely
from shapely.geometry import Polygon
from sectionproperties.pre.geometry import Geometry
from sectionproperties.analysis.section import Section

def polygon(loops):
    outer = [l["pts"] for l in loops if l["outer"]]
    holes = [l["pts"] for l in loops if not l["outer"]]
    assert len(outer) == 1, len(outer)
    p = Polygon(outer[0], holes)
    if not p.is_valid: p = p.buffer(0)
    return p

def props(poly, mesh):
    g = Geometry(poly); g.create_mesh(mesh_sizes=[mesh])
    s = Section(g)
    s.calculate_geometric_properties(); s.calculate_warping_properties()
    ixx, iyy, ixy = s.get_ic()
    return dict(A=s.get_area(), Ix=ixx, Iy=iyy, J=s.get_j(), Cw=s.get_gamma(), n=len(s.mesh["vertices"]))

if __name__ == "__main__":
    loops = json.load(open(sys.argv[1]))
    poly = polygon(loops).simplify(0.005)
    print("shapely A", round(poly.area, 3))
    for m in [float(x) for x in sys.argv[2:]] or [0.5, 0.1]:
        t = time.time(); r = props(poly, m)
        print(f"mesh {m}: A {r['A']:.2f} mm2  Ix {r['Ix']:.0f}  Iy {r['Iy']:.0f} mm4  J {r['J']:.0f} mm4  Cw {r['Cw']:.4g} mm6  nodes {r['n']}  {time.time()-t:.1f}s")
