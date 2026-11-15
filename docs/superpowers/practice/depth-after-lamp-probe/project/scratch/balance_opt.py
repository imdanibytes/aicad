"""Quick balance study: a spring F = k(L - c) (c = L0 - F0/k) from an anchor at distance a, angle psi from up,
on the arm at b; the residual against G sin(phi) over the range, k fitted by least squares."""
import math, itertools
import numpy as np

def study(rng, a_s, b_s, psi_s, c_s):
    phis = np.radians(np.linspace(*rng, 41))
    best = None
    for a, b, psi, c in itertools.product(a_s, b_s, psi_s, c_s):
        ps = math.radians(psi)
        # anchor P = a(sin ps, cos ps); attach Q = b(sin phi, cos phi)
        Px, Pz = a*math.sin(ps), a*math.cos(ps)
        Qx, Qz = b*np.sin(phis), b*np.cos(phis)
        L = np.hypot(Qx-Px, Qz-Pz)
        if L.min() < c*1.05: continue
        # moment about pivot of force along Q->P: r x F (z-out sign irrelevant, consistent)
        ux, uz = (Px-Qx)/L, (Pz-Qz)/L
        arm = Qx*uz - Qz*ux
        unit = (L - c)*arm          # moment per unit k
        g = np.sin(phis)            # gravity per unit G (clockwise)
        k = -(unit@g)/(unit@unit) if True else 0
        res = np.abs(-k*unit - g).max()/g.max()
        if best is None or res < best[0]:
            best = (res, a, b, psi, c, L.min(), L.max(), k)
    return best

print("upper", study((30,150), [30,35,40,45], [80,100,120,140], [-20,-10,-5,0,5,10,20], [0,10,20,30,40]))
print("upper 40-140", study((40,140), [30,35,40,45], [80,100,120,140], [-20,-10,-5,0,5,10,20], [0,10,20,30,40]))
print("lower", study((0,75), [25,30,40,50], [100,130,160], [-20,-10,-5,0,5,10,20], [0,10,20,30,40,60]))
for c in [0, 20, 30, 40]:
    print("upper c=",c, study((30,150), [30,35,40,45], [80,100,120,140], range(-30,31,2), [c]))
    print("lower c=",c, study((0,75), [25,30,40,50], [100,130,160], range(-30,31,2), [c]))

print("---- c=43, with max force per unit G (N per Nmm)")
def table(rng, a_s, b_s, c):
    phis = np.radians(np.linspace(*rng, 41))
    rows = []
    for a, b, psi in itertools.product(a_s, b_s, range(-20, 21, 2)):
        ps = math.radians(psi)
        Px, Pz = a*math.sin(ps), a*math.cos(ps)
        Qx, Qz = b*np.sin(phis), b*np.cos(phis)
        L = np.hypot(Qx-Px, Qz-Pz)
        if L.min() < 60: continue
        ux, uz = (Px-Qx)/L, (Pz-Qz)/L
        unit = (L - c)*(Qx*uz - Qz*ux)
        g = np.sin(phis)
        k = -(unit@g)/(unit@unit)
        res = np.abs(-k*unit - g).max()/g.max()
        rows.append((round(res, 4), a, b, psi, round(L.min()), round(L.max()), round(k*1e4, 3), round(k*(L.max()-c)*1e3, 2)))
    rows.sort()
    for r in rows[:6]: print(r)
print("lower"); table((0, 75), [25, 30, 35, 40, 50], [80, 100, 120, 140, 160, 180], 43)
print("upper"); table((30, 150), [25, 30, 35, 40], [100, 120, 140, 160], 43)
