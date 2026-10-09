import sys, time, math
sys.path.insert(0,'bdw/src')
from build123d import *
from bd_warehouse.thread import IsoThread
from collections import Counter
P=1.5; D=10; L=30
for fin in (("fade","square"),("fade","fade"),("raw","raw")):
    t=time.time()
    th=IsoThread(major_diameter=D,pitch=P,length=L,external=True,end_finishes=fin)
    dt=time.time()-t
    bb=th.bounding_box()
    core=Solid.make_cylinder(D/2-5/8*(math.sqrt(3)/2*P)+0.0,L)  # root radius core
    vs=[];tt=[]
    for ang in range(0,360,30):
        r=Compound(th.solids()).rotate(Axis.Z,ang)
        t0=time.time()
        try:
            u=core.fuse(*r.solids()); vs.append((round(u.volume,0),len(u.solids())))
        except Exception as e: vs.append(("ERR",))
        tt.append(time.time()-t0)
    print(fin,"build %.2fs"%dt,"z",round(bb.min.Z,2),round(bb.max.Z,2),"valid",th.is_valid,"solids",len(th.solids()),"fuse:",Counter(vs).most_common(4),"avg fuse %.2fs"%(sum(tt)/len(tt)))
