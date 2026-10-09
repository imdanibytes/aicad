import time, math, sys
from build123d import *
exec(open('exp2.py').read().split("def timed")[0])
turns=20; L=turns*P
f=face(r_root,depth)
s=Solid.sweep(f,Edge.make_helix(P,L,r_root),is_frenet=True)
core=Solid.make_cylinder(r_root+0.05,L)
ref=core.fuse(s).volume
print("ref (phase 0)",round(ref,1))
bad=[];errs=[]
for ang in range(0,360,15):
    try:
        v=core.fuse(s.rotate(Axis.Z,ang)).volume
        if abs(v-ref)>5: bad.append((ang,round(v,1)))
    except Exception as e: errs.append(ang)
print("fuse: bad angles",bad,"errors",errs)
bad=[];errs=[]
for ang in range(0,360,15):
    try:
        v=core.fuse(s.rotate(Axis.Z,ang),tol=1e-4).volume
        if abs(v-ref)>5: bad.append((ang,round(v,1)))
    except Exception as e: errs.append(ang)
print("fuse tol=1e-4: bad",bad,"errors",errs)
# make profile root overlap larger (0.25mm) and see
f2=face(r_root,depth,ext=0.25)
s2=Solid.sweep(f2,Edge.make_helix(P,L,r_root),is_frenet=True)
bad=[];errs=[]
for ang in range(0,360,15):
    try:
        v=core.fuse(s2.rotate(Axis.Z,ang)).volume
        if ang==0: ref2=v
        if abs(v-ref2)>5: bad.append((ang,round(v,1)))
    except Exception as e: errs.append(ang)
print("overlap0.25 : bad",bad,"errors",errs)
# nut cut sweep
blk=Solid.make_cylinder(8,L)-Solid.make_cylinder(r_root+0.05,L)
refn=(blk-s).volume
bad=[];errs=[]
for ang in range(0,360,15):
    try:
        v=(blk-s.rotate(Axis.Z,ang)).volume
        if abs(v-refn)>5: bad.append((ang,round(v,1)))
    except Exception as e: errs.append(ang)
print("nut cut ref",round(refn,1),"bad",bad,"errors",errs)
