import sys, itertools; sys.path.insert(0,'scratch')
import numpy as np
from model import compliance, R2
grid=(-150,0,150); zs=(-40,0,40)
FT=30.0; feed, across, axial = 0.39*FT, 0.785*FT, 0.3*FT   # aicad's slot ratios applied to the 30N design Ft
def run(label, p):
    rows=[]
    for xp,yp,zp in itertools.product(grid,grid,zs):
        C,_=compliance(xp,yp,zp,p); rows.append(((xp,yp,zp),C))
    d=np.array([np.diag(C) for _,C in rows])
    print(f"=== {label}")
    for k,nm in enumerate("xyz"):
        i=int(d[:,k].argmax()); j=int(d[:,k].argmin())
        print(f"  C{nm}{nm}: {d[:,k].min():.3f} .. {d[:,k].max():.3f} um/N (max at x,y,z_pos={rows[i][0]}, min at {rows[j][0]})")
    mx=np.abs(np.array([C for _,C in rows])).max(axis=0)   # worst |C| entries over the area
    for F,lab in ((30,'30N wood, whole force on one axis'),(10,'10N aluminium finishing, whole force on one axis')):
        print(f"  {lab}: dx {F*d[:,0].max():.1f}  dy {F*d[:,1].max():.1f}  dz {F*d[:,2].max():.1f} um (worst over area)")
    # a real slot: feed along x: forces (feed, across, axial) = (F_x, F_y, F_z); error across the feed is the y deflection
    def err(fv):
        return max(np.abs(C@np.array(fv)) for _,C in rows[:0]) if False else max(np.abs(np.abs(C)@np.array(fv)) .max() for _,C in rows)
    ex = max((np.abs(C)@np.array([feed,across,axial]))[1] for _,C in rows)   # slot along x: y error across the cut
    ey = max((np.abs(C)@np.array([across,feed,axial]))[0] for _,C in rows)   # slot along y: x error across the cut
    ez = max((np.abs(C)@np.array([across,feed,axial]))[2] for _,C in rows)   # depth error from the axial component
    print(f"  wood slot (Ft 30N: {feed:.1f} feed / {across:.1f} across / {axial:.1f} axial): error across the cut: along X {ex:.1f}, along Y {ey:.1f} um; depth (Z) {ez:.1f} um")
    return rows
if __name__=="__main__":
    run("as received (C3D_201 45.5 stick, uprights 15, base 12), bolted joints", {})
    run("as received, rigid joints", dict(joints="rigid"))
    run("R2 design, bolted joints", R2)
    run("R2 design, rigid joints", dict(R2, joints="rigid"))
    run("R2 design, bolted, spindle shaft 20 N/um at the nut", dict(R2, spindle_k=20e3))
    run("R2 design, bolted, 87 N/um carriages (MGN15H-class) ", dict(R2, carriage_k=87e3))
