import sys
from OCP.STEPControl import STEPControl_Reader
from OCP.BRepTools import BRepTools
from OCP.BRep import BRep_Builder
from OCP.TopoDS import TopoDS_Shape, TopoDS
from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib
from OCP.GProp import GProp_GProps
from OCP.BRepGProp import BRepGProp
from OCP.TopExp import TopExp_Explorer
from OCP.TopAbs import TopAbs_FACE, TopAbs_SOLID
def load(p):
    if p.lower().endswith(('.step','.stp')):
        r=STEPControl_Reader(); r.ReadFile(p); r.TransferRoots(); return r.OneShape()
    s=TopoDS_Shape(); BRepTools.Read_s(s,p,BRep_Builder()); return s
for p in sys.argv[1:]:
    s=load(p)
    try: pass
    except: pass
    b=Bnd_Box(); BRepBndLib.Add_s(s,b); x0,y0,z0=b.CornerMin().Coord(); x1,y1,z1=b.CornerMax().Coord()
    g=GProp_GProps(); BRepGProp.VolumeProperties_s(s,g)
    n=0; e=TopExp_Explorer(s,TopAbs_SOLID)
    while e.More(): n+=1; e.Next()
    print(p.split('/')[-1], 'bbox', [round(v,3) for v in (x0,y0,z0,x1,y1,z1)], 'vol', round(g.Mass(),2), 'solids',n)
