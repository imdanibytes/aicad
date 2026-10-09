import sys, time, math
sys.path.insert(0,'bdw/src')
from build123d import *
from bd_warehouse.thread import IsoThread
import OCP
P=1.5; D=10; L=12
H=math.sqrt(3)/2*P
rmin=(D-2*5/8*H)/2
def bolt(c):
    ext=IsoThread(major_diameter=D,pitch=P,length=L,external=True,end_finishes=("raw","raw"),manufacturing_compensation=c)
    core=Solid.make_cylinder(rmin-c,L)  # core root radius shifts inward with c
    return core.fuse(*ext.solids())
def nut(c):
    it=IsoThread(major_diameter=D,pitch=P,length=L,external=False,end_finishes=("raw","raw"),manufacturing_compensation=c)
    ring=Solid.make_cylinder(8,L)-Solid.make_cylinder(D/2+c,L)
    return ring.fuse(*it.solids())
for c in ():
    t=time.time(); b=bolt(c); n=nut(c); dt=time.time()-t
    # engage: crop both to z 0..L, intersect
    vol=sum(x.volume for x in b.intersect(n)) if b.intersect(n) else 0
    # screwed by 90deg + P/4 axial shift keeps same pose (helical symmetry)
    b2=b.rotate(Axis.Z,90).translate((0,0,P/4))
    i2=b2.intersect(n); v2=sum(x.volume for x in i2) if i2 else 0
    print("c=%.2f"%c,"build %.2fs"%dt,"bolt valid",b.is_valid,"nut valid",n.is_valid,"overlap vol %.3f"%vol,"after helical motion %.3f"%v2)
print("--- phase scan (bolt rotated about axis, no z shift)")
for c in (0.0,0.1,0.2):
    b=bolt(c); n=nut(c); res=[]
    for ang in range(0,360,30):
        i=b.rotate(Axis.Z,ang).intersect(n)
        res.append(round(sum(x.volume for x in i),1) if i else 0)
    print("c=%.1f"%c,res)
