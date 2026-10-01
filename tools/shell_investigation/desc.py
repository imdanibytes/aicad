from common import *
from aicad.kernel.faces import area, centroid, is_planar, plane_normal
from OCP.BRepAdaptor import BRepAdaptor_Surface
cap, rid = sys.argv[1], sys.argv[2]
r = [json.loads(l) for l in open(f"{cap}/log.jsonl") if f'"{rid}"' in l][0]
s = TopoDS_Shape(); BRepTools.Read_s(s, f"{cap}/{rid}.brep", BRep_Builder())
m = face_map(s)
print(r)
for i in range(1, m.Extent()+1):
    f = TopoDS.Face(m.FindKey(i))
    print(i, "OPEN" if i in r["open"] else "    ", str(BRepAdaptor_Surface(f).GetType()).split('_')[-1], [round(x,2) for x in centroid(f)], plane_normal(f) if is_planar(f) else "", round(area(f),2))
