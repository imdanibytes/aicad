import hashlib, json, os, sys
sys.path.insert(0, "/Users/danibytes/workspace/aicad")
from OCP.BRepTools import BRepTools
from OCP.BRep import BRep_Builder, BRep_Tool
from OCP.TopoDS import TopoDS_Shape, TopoDS
from OCP.TopExp import TopExp
from OCP.TopAbs import TopAbs_FACE, TopAbs_EDGE
from OCP.collections import IndexedMap_TopoDS_Shape_TopTools_ShapeMapHasher as ShapeMap, List_TopoDS_Shape
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeThickSolid
from aicad.kernel.faces import volume, is_valid, faces_of, edges_of, bounds
HERE = os.path.dirname(os.path.abspath(__file__))

def face_map(shape):
    m = ShapeMap(); TopExp.MapShapes_s(shape, TopAbs_FACE, m); return m

def save_case(name, shape, opening_faces, thickness):
    m = face_map(shape)
    idx = [m.FindIndex(f) for f in opening_faces]
    os.makedirs(f"{HERE}/cases", exist_ok=True)
    BRepTools.Write_s(shape, f"{HERE}/cases/{name}.brep")
    json.dump({"open": idx, "t": thickness}, open(f"{HERE}/cases/{name}.json", "w"))

def load_case(name):
    s = TopoDS_Shape(); BRepTools.Read_s(s, f"{HERE}/cases/{name}.brep", BRep_Builder())
    meta = json.load(open(f"{HERE}/cases/{name}.json"))
    m = face_map(s)
    return s, [TopoDS.Face(m.FindKey(i)) for i in meta["open"]], meta["t"]

def raw_shell(shape, opens, t, tol=1e-3, **kw):
    try:
        return _raw_shell(shape, opens, t, tol, **kw)
    except Exception as e:
        return ("raised", str(e)[:80])

def _raw_shell(shape, opens, t, tol=1e-3, **kw):
    op = BRepOffsetAPI_MakeThickSolid()
    removed = List_TopoDS_Shape()
    for f in opens: removed.Append(f)
    if kw:
        from OCP.BRepOffset import BRepOffset_Skin
        from OCP.GeomAbs import GeomAbs_Arc
        op.MakeThickSolidByJoin(shape, removed, -t, tol, BRepOffset_Skin, kw.get("inter", False), kw.get("selfinter", False), GeomAbs_Arc, kw.get("rmint", False))
    else:
        op.MakeThickSolidByJoin(shape, removed, -t, tol)
    return op

def sig(op):
    if isinstance(op, tuple): return op
    if not op.IsDone():
        try: err = int(op.MakeOffset().Error())
        except Exception as e: err = repr(e)
        return ("notdone", err)
    s = op.Shape()
    tol = max((BRep_Tool.Tolerance_s(TopoDS.Edge(e)) for e in edges_of(s)), default=0)
    return ("done", round(volume(s), 6), len(faces_of(s)), len(edges_of(s)), round(tol, 6), is_valid(s))
