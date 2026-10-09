import time, math
from build123d import *
D=10; P=1.5; H=math.sqrt(3)/2*P
depth=5/8*H; r_root=D/2-depth
c=P/8; rt=c+2*depth*math.tan(math.radians(30))
def face(r_root,depth,ext=0.05):
    pts=[(r_root-ext, -rt/2-ext*math.tan(math.radians(30))),(r_root+depth,-c/2),(r_root+depth,c/2),(r_root-ext, rt/2+ext*math.tan(math.radians(30)))]
    return Face(Wire.make_polygon([Vector(x,0,z) for x,z in pts], close=True))
def timed(f):
    t=time.time()
    try: r=f()
    except Exception as e: return ("ERR "+repr(e)[:120], time.time()-t)
    return r,time.time()-t
def report(tag,r,t):
    if isinstance(r,str): print(tag,r,"%.2fs"%t); return
    print(tag,"%.2fs"%t,"valid",r.is_valid,"vol %.2f"%r.volume,"solids",len(r.solids()))
for turns in (5,20,60):
    L=turns*P
    f=face(r_root,depth)
    helix=Edge.make_helix(P,L,r_root)
    axis=Edge.make_line((0,0,0),(0,0,L))
    sf,t1=timed(lambda: Solid.sweep(f,helix,is_frenet=True)); 
    sa,t2=timed(lambda: Solid.sweep(f,helix,mode=axis))
    print("== turns",turns,"frenet sweep %.3fs"%t1,"aux sweep %.3fs"%t2, "vol frenet %.3f aux %.3f"%(sf.volume,sa.volume) )
    print("   sweep valid", sf.is_valid, sa.is_valid)
    # bolt: core fuse
    for nm,s in (("frenet",sf),("aux",sa)):
        core=Solid.make_cylinder(r_root+0.05,L)
        r,t=timed(lambda: core.fuse(s)); report("   bolt fuse "+nm,r,t)
        # nut groove cut: block with bore at root D(minor) ; thread tool = swept profile growing outward
        blk=Solid.make_cylinder(8,L)
        bore=Solid.make_cylinder(r_root+0.05,L)
        nut,t0=timed(lambda: blk-bore)
        r,t=timed(lambda: nut.fuse(s) if False else nut - s); report("   nut cut(thread groove) "+nm,r,t)
        # rotated by 37deg off seam
        rs=s.rotate(Axis.Z,37)
        r,t=timed(lambda: core.fuse(rs)); report("   bolt fuse rot37 "+nm,r,t)
