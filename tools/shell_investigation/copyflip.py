from common import *
import collections
from OCP.BRepBuilderAPI import BRepBuilderAPI_Copy
r = [json.loads(l) for l in open(f"{HERE}/cap1/log.jsonl") if '"20180_18"' in l][0]
s = TopoDS_Shape(); BRepTools.Read_s(s, f"{HERE}/cap1/20180_18.brep", BRep_Builder())
c = collections.Counter(); keep = []
for _ in range(30):
    x = BRepBuilderAPI_Copy(s).Shape(); keep.append(x)
    m = face_map(x)
    c[sig(raw_shell(x, [TopoDS.Face(m.FindKey(i)) for i in r["open"]], r["t"]))] += 1
print(c)
