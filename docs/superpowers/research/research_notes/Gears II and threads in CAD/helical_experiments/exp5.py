import time, math, sys
from build123d import *
exec(open('exp2.py').read().split("def timed")[0])
turns=20; L=turns*P
f=face(r_root,depth)
core=Solid.make_cylinder(r_root+0.05,L)
blk=Solid.make_cylinder(8,L)-Solid.make_cylinder(r_root+0.05,L)
def scan(label, s, ref_core, ref_blk, step=15):
    # reference by exact-ish: use sum rule; detect by consistency
    vs=[];ns=[];errf=0;errn=0
    for ang in range(0,360,step):
        r=s.rotate(Axis.Z,ang)
        try:
            u=core.fuse(r); vs.append((round(u.volume,1),len(u.solids())))
        except Exception: vs.append(None); errf+=1
        try:
            u=blk-r; ns.append((round(u.volume,1),len(u.solids())))
        except Exception: ns.append(None); errn+=1
    from collections import Counter
    print(label,"\n  fuse vols:",Counter(vs).most_common(6),"\n  cut vols:",Counter(ns).most_common(6))
# 1 tool entirely inside z-range (margin 1 pitch each end)
m=1.0*P
hx=Edge.make_helix(P,L-2*m,r_root)
s=Solid.sweep(f,hx,is_frenet=True).translate((0,0,m))
print("thread z-range",s.bounding_box().min.Z,s.bounding_box().max.Z,"L",L)
scan("tool inside range",s,None,None)
# 2 original crossing
s0=Solid.sweep(f,Edge.make_helix(P,L,r_root),is_frenet=True)
scan("tool crossing end faces",s0,None,None)
