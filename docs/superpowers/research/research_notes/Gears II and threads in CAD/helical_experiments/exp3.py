import time, math
from build123d import *
exec(open('exp2.py').read().split("def timed")[0])
turns=20; L=turns*P
f=face(r_root,depth)
helix=Edge.make_helix(P,L,r_root)
s=Solid.sweep(f,helix,is_frenet=True)
core=Solid.make_cylinder(r_root+0.05,L)
exp=core.volume+s.volume
print("core",core.volume,"thread",s.volume,"sum(upper bound)",exp)
for ang in (0,10,37,90,180,270):
    rs=s.rotate(Axis.Z,ang)
    t=time.time(); u=core.fuse(rs); dt=time.time()-t
    print("rot",ang,"fuse vol %.1f"%u.volume,"valid",u.is_valid,"%.2fs"%dt, "solids",len(u.solids()), "bad" if u.volume<0.9*core.volume else "ok")
# rotate the core instead
for ang in (37,):
    rc=core.rotate(Axis.Z,ang); u=rc.fuse(s); print("rotate core",ang,"vol %.1f"%u.volume,u.is_valid)
# rebuild instead of rotate: helix with a different start via Plane rotation
pl=Plane.XY.rotated((0,0,37))
s2=pl*Solid.sweep(f,helix,is_frenet=True)
u=core.fuse(s2); print("Plane-located sweep",u.volume,u.is_valid)
# shift in z instead (phase)
for dz in (0.3,0.75):
    u=core.fuse(s.translate((0,0,dz))); print("dz",dz,u.volume,u.is_valid)
# nut cut for same
blk=Solid.make_cylinder(8,L)-Solid.make_cylinder(r_root+0.05,L)
for ang in (0,37,90):
    r=blk-s.rotate(Axis.Z,ang); print("nut cut rot",ang,"vol %.1f"%r.volume,r.is_valid, "expected~%.1f"%(blk.volume-s.volume*0.97))
# with clean / fuse glue
u=core.fuse(s.rotate(Axis.Z,37),glue=False); print("fuse again",u.volume)
u=Solid.fuse(core,s.rotate(Axis.Z,37)); print(u.volume)
