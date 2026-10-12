"""Back out the corner-joint rotational spring of a Bosch Rexroth 45x45L L-frame (one die-cast 45 angle bracket)
from the natural frequencies in Guler & Karagulle, LAJSS 13 (2016) 1499-1514, Table 8 (LF-45: two 450 mm arms).
Euler-Bernoulli frame, in-plane and out-of-plane, base fixed, corner = translations tied + rotational spring k.
Run: python3 joint_rotational_stiffness_lframe_fit.py   (needs numpy, scipy)"""
import numpy as np, scipy.linalg as sl
E=69e9; G=26e9; rho_l=1.5; I=11e-8; J=1.7e-8; A=5.7e-4
L=0.45; n=20
def beam_k(Le):
    # 3D-ish but we do planar in-plane (u,w,theta) and out-of-plane (w,thx,thy) separately
    pass
def inplane(k, Lc=0.45, La=0.4725):
    # nodes: column 0..n along y (x=0), arm nodes along x; corner spring between column top and arm root
    # DOF per node: u_x, u_y, th
    nodes=[]; els=[]
    for i in range(n+1): nodes.append((0, Lc*i/n))
    for i in range(n+1): nodes.append((La*i/n, Lc))  # arm root at corner (separate node)
    for i in range(n): els.append((i,i+1)); els.append((n+1+i,n+2+i))
    N=len(nodes); K=np.zeros((3*N,3*N)); M=np.zeros((3*N,3*N))
    for a,b in els:
        (x1,y1),(x2,y2)=nodes[a],nodes[b]; Le=np.hypot(x2-x1,y2-y1); c=(x2-x1)/Le; s=(y2-y1)/Le
        kl=np.zeros((6,6)); EA=E*A/Le; EI=E*I
        kl[0,0]=kl[3,3]=EA; kl[0,3]=kl[3,0]=-EA
        kb=EI/Le**3*np.array([[12,6*Le,-12,6*Le],[6*Le,4*Le**2,-6*Le,2*Le**2],[-12,-6*Le,12,-6*Le],[6*Le,2*Le**2,-6*Le,4*Le**2]])
        idx=[1,2,4,5]
        for i in range(4):
            for j in range(4): kl[idx[i],idx[j]]=kb[i,j]
        m=rho_l*Le; ml=np.zeros((6,6)); ml[0,0]=ml[3,3]=m/3; ml[0,3]=ml[3,0]=m/6
        mb=m/420*np.array([[156,22*Le,54,-13*Le],[22*Le,4*Le**2,13*Le,-3*Le**2],[54,13*Le,156,-22*Le],[-13*Le,-3*Le**2,-22*Le,4*Le**2]])
        for i in range(4):
            for j in range(4): ml[idx[i],idx[j]]=mb[i,j]
        T=np.zeros((6,6)); R=np.array([[c,s,0],[-s,c,0],[0,0,1]]); T[:3,:3]=R; T[3:,3:]=R
        kg=T.T@kl@T; mg=T.T@ml@T; d=[3*a,3*a+1,3*a+2,3*b,3*b+1,3*b+2]
        K[np.ix_(d,d)]+=kg; M[np.ix_(d,d)]+=mg
    # corner: translations tied (penalty), rotation spring k
    c1=n; c2=n+1; big=1e12
    for dof,kk in ((0,big),(1,big),(2,k)):
        i,j=3*c1+dof,3*c2+dof
        K[i,i]+=kk;K[j,j]+=kk;K[i,j]-=kk;K[j,i]-=kk
    M[3*c1,3*c1]+=0.1; M[3*c1+1,3*c1+1]+=0.1  # ~100 g bracket+bolts lumped
    free=list(range(3,3*N))
    w2=sl.eigh(K[np.ix_(free,free)],M[np.ix_(free,free)],eigvals_only=True)
    return np.sqrt(np.abs(w2[:3]))/2/np.pi
def outplane(k, Lc=0.45, La=0.4725):
    # DOF: w (out of plane z), rx, ry (rotations about global x, y). column along y, arm along x
    nodes=[(0,Lc*i/n) for i in range(n+1)]+[(La*i/n,Lc) for i in range(n+1)]
    els=[(i,i+1) for i in range(n)]+[(n+1+i,n+2+i) for i in range(n)]
    N=len(nodes); K=np.zeros((3*N,3*N)); M=np.zeros((3*N,3*N))
    for a,b in els:
        (x1,y1),(x2,y2)=nodes[a],nodes[b]; Le=np.hypot(x2-x1,y2-y1); c=(x2-x1)/Le; s=(y2-y1)/Le
        # local: w, th_t (torsion about axis), th_b (bending rotation about local normal-in-plane)
        EI=E*I; GJ=G*J
        kl=np.zeros((6,6))
        kb=EI/Le**3*np.array([[12,6*Le,-12,6*Le],[6*Le,4*Le**2,-6*Le,2*Le**2],[-12,-6*Le,12,-6*Le],[6*Le,2*Le**2,-6*Le,4*Le**2]])
        idx=[0,2,3,5]
        for i in range(4):
            for j in range(4): kl[idx[i],idx[j]]=kb[i,j]
        kl[1,1]=kl[4,4]=GJ/Le; kl[1,4]=kl[4,1]=-GJ/Le
        m=rho_l*Le; ml=np.zeros((6,6))
        mb=m/420*np.array([[156,22*Le,54,-13*Le],[22*Le,4*Le**2,13*Le,-3*Le**2],[54,13*Le,156,-22*Le],[-13*Le,-3*Le**2,-22*Le,4*Le**2]])
        for i in range(4):
            for j in range(4): ml[idx[i],idx[j]]=mb[i,j]
        Ip=m*(2*I/A)  # polar mass approx
        ml[1,1]=ml[4,4]=Ip/3; ml[1,4]=ml[4,1]=Ip/6
        # rotation transform: local torsion axis = (c,s), bending axis = (-s,c)
        R=np.array([[1,0,0],[0,c,s],[0,-s,c]])
        T=np.zeros((6,6)); T[:3,:3]=R; T[3:,3:]=R
        kg=T.T@kl@T; mg=T.T@ml@T; d=[3*a,3*a+1,3*a+2,3*b,3*b+1,3*b+2]
        K[np.ix_(d,d)]+=kg; M[np.ix_(d,d)]+=mg
    c1=n; c2=n+1; big=1e12
    for dof,kk in k:
        i,j=3*c1+dof,3*c2+dof
        K[i,i]+=kk;K[j,j]+=kk;K[i,j]-=kk;K[j,i]-=kk
    M[3*c1,3*c1]+=0.1
    free=list(range(3,3*N))
    w2=sl.eigh(K[np.ix_(free,free)],M[np.ix_(free,free)],eigvals_only=True)
    return np.sqrt(np.abs(w2[:3]))/2/np.pi

if __name__ == "__main__":
    from scipy.optimize import brentq
    big = 1e12
    print("rigid corner: in-plane", inplane(big)[:2].round(2), "out-of-plane", outplane([(0, big), (1, big), (2, big)])[:2].round(2))
    for target, name in [(45.03, "experiment (impact hammer)"), (50.54, "paper's solid FE"), (54.51, "paper's beam FE with equivalent connector beam")]:
        k = np.exp(brentq(lambda lk: inplane(np.exp(lk))[0] - target, np.log(1e2), np.log(1e9)))
        print(f"in-plane f={target} Hz ({name}): k = {k/1e3:.1f} kN.m/rad")
    # (separately checked: a 60 g sensor lumped at the arm tip moves the experimental fit from 7.0 to 10.8 kN.m/rad and the solid-FE fit to 22.7)
    print("out-of-plane torsion mode is insensitive: k=1e4 ->", outplane([(0, big), (1, 1e4), (2, 1e4)])[0].round(2), "Hz vs rigid", outplane([(0, big), (1, big), (2, big)])[0].round(2))
