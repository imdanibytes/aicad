"""Read each machined STEP and list its holes (coaxial stacks of concave cylinders). Written by the probe, not aicad."""
import sys, json, math, collections
from OCP.STEPControl import STEPControl_Reader
from OCP.TopExp import TopExp_Explorer
from OCP.TopAbs import TopAbs_FACE, TopAbs_REVERSED
from OCP.TopoDS import TopoDS
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.GeomAbs import GeomAbs_Cylinder, GeomAbs_Cone
from OCP.BRepTools import BRepTools
from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib

def holes(path):
    r = STEPControl_Reader(); r.ReadFile(path); r.TransferRoots()
    shp = r.OneShape()
    bb = Bnd_Box(); BRepBndLib.Add_s(shp, bb)
    x0,y0,z0=bb.CornerMin().X(),bb.CornerMin().Y(),bb.CornerMin().Z(); x1,y1,z1=bb.CornerMax().X(),bb.CornerMax().Y(),bb.CornerMax().Z()
    segs = []
    ex = TopExp_Explorer(shp, TopAbs_FACE)
    while ex.More():
        f = TopoDS.Face(ex.Current()); ex.Next()
        s = BRepAdaptor_Surface(f)
        if s.GetType() == GeomAbs_Cone:
            c = s.Cone(); ax = c.Axis(); loc = ax.Location(); d = ax.Direction()
            if f.Orientation() != TopAbs_REVERSED: continue
            u0,u1,v0,v1 = BRepTools.UVBounds_s(f)
            da = (d.X(), d.Y(), d.Z()); sgn = 1
            for cc in da:
                if abs(cc) > 1e-9:
                    sgn = 1 if cc > 0 else -1; break
            da = tuple(sgn*cc for cc in da)
            L = (loc.X(), loc.Y(), loc.Z()); t0 = sum(L[i]*da[i] for i in range(3))
            P = tuple(L[i]-t0*da[i] for i in range(3))
            # v is along the slant; axial = v*cos(semi_angle); radius = ref_r + v*sin
            ca = math.cos(c.SemiAngle()); sa = math.sin(c.SemiAngle()); r0 = c.RefRadius()
            ax0 = t0 + sgn*v0*ca; ax1 = t0 + sgn*v1*ca
            ra, rb = r0 + v0*sa, r0 + v1*sa
            va, vb = sorted((ax0, ax1))
            segs.append((tuple(round(cc,3) for cc in da), tuple(round(cc,2) for cc in P), ("cone", round(max(ra,rb),3), round(min(ra,rb),3)), round(va,3), round(vb,3)))
            continue
        if s.GetType() != GeomAbs_Cylinder: continue
        cyl = s.Cylinder(); ax = cyl.Axis(); loc = ax.Location(); d = ax.Direction()
        rad = cyl.Radius()
        u0,u1,v0,v1 = BRepTools.UVBounds_s(f)
        # concave? the Cylinder in the STEP is oriented outward; a face REVERSED relative to surface => hole
        inward = (f.Orientation() == TopAbs_REVERSED)
        if not inward: continue
        # axial extent
        da = (d.X(), d.Y(), d.Z())
        # normalise direction sign so first non-zero comp is positive
        sgn = 1
        for c in da:
            if abs(c) > 1e-9:
                sgn = 1 if c > 0 else -1; break
        da = tuple(sgn*c for c in da)
        # axis point nearest origin
        L = (loc.X(), loc.Y(), loc.Z())
        t0 = sum(L[i]*da[i] for i in range(3))
        P = tuple(L[i]-t0*da[i] for i in range(3))
        a0 = t0 + sgn*(v0 if sgn>0 else v0)  # placeholder
        # v is along the surface axis d (not normalised sign); axial coord of the face = t0 + v*(d.da)
        k = sgn  # d = sgn*da
        va, vb = sorted((t0 + k*v0, t0 + k*v1))
        segs.append((tuple(round(c,3) for c in da), tuple(round(c,2) for c in P), round(rad,3), round(va,3), round(vb,3)))
    return (x0,y0,z0,x1,y1,z1), segs

def group(segs):
    g = collections.defaultdict(list)
    for da,P,rad,va,vb in segs:
        g[(da,P)].append((rad,va,vb))
    out = []
    for (da,P),lst in g.items():
        # merge same radius contiguous
        lst.sort(key=lambda t:(t[1],str(t[0])))
        merged = []
        for rad,va,vb in lst:
            for m in merged:
                if m[0]==rad and va <= m[2]+1e-3 and vb >= m[1]-1e-3:
                    m[1]=min(m[1],va); m[2]=max(m[2],vb); break
            else:
                merged.append([rad,va,vb])
        # split into separate holes where there is an axial gap
        merged.sort(key=lambda t:t[1])
        clusters = []
        for m in merged:
            if clusters and m[1] <= max(c[2] for c in clusters[-1]) + 1e-3:
                clusters[-1].append(m)
            else:
                clusters.append([m])
        for cl in clusters: out.append((da,P,cl))
    return out

if __name__ == "__main__":
    for p in sys.argv[1:]:
        bb, segs = holes(p)
        print("##", p.split('/')[-1], "bbox", [round(c,1) for c in bb])
        for da,P,m in sorted(group(segs), key=lambda t:(t[0],t[1])):
            print(da, P, [(round(2*r,2) if not isinstance(r,tuple) else r, round(a,2), round(b,2)) for r,a,b in sorted(m,key=lambda t:t[1])])
