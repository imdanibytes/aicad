"""Checker: the investigator's arithmetic redone from the sources' own numbers, plus the refinements the checker
raises (stdlib only). Every input names where it was read.

Run:  cd /Users/danibytes/workspace/aicad/.claude/worktrees/r2-feas && uv run python "<this file>"
"""
nu = 0.3

print("== band ratios (coefficients from superposition_plate.out.txt and the investigator's FE)")
strip_u, strip_p = 5/384, 1/48                      # D-strip, uniform / centre point
for name, c, ref in (("corners uniform", 0.0255065, strip_u), ("corners point", 0.0391419, strip_p),
                     ("inset 0.8a uniform", 0.008596, strip_u), ("SSFF uniform", 0.01309368, strip_u),
                     ("SSSS point", 0.01160084, strip_p), ("SSSS uniform", 0.00406235, strip_u)):
    print(f"  {name:20s} /D-strip {c/ref:.3f}   /E*I beam {c*(1-nu**2)/ref:.3f}")

print("== Rosjordet & Hovland Eqs. 4-6 (MIC 40(1) 2019 p. 18 text, p. 19 Fig. 14: Ly 267.8, Lz 241.8 mm)")
Ksx = Ksy = 7e7; Ksz = 1.2e8; Ktx = Kty = 3.3e5; Ktz = 5.2e5; Ly, Lz = 0.2678, 0.2418
print(f"  Kx {1/(1/Ksx + Lz**2/Ktz + Ly**2/Kty)/1e6:.3f}  Ky {1/(1/Ksz + Lz**2/Ktx)/1e6:.3f}  "
      f"Kz {1/(1/Ksy + Ly**2/Ktx)/1e6:.3f} N/um")

print("== MGN12H (Hiwin MG 2023: Table 3.76 C0 5880 N, M0X 38.2 N.m; Table 3.77 Z0 63, Z1 81 N/um; L 45.4, L1 32.4 mm)")
r = 38.2/5880
for k in (63e6, 81e6):
    kr = k*r**2
    print(f"  k {k/1e6:.0f}: k_roll {kr:.0f} N.m/rad, 50 N at 100 mm: {50*0.1**2/kr*1e6:.1f} um")
k, d, h = 63e6, 0.025, 0.145
K0 = 4*k*d**2
print(f"  2x2 pitch, point springs: {K0:.0f} N.m/rad -> {50*h**2/K0*1e6:.2f} um")
# reverse-radial 0.7 k on the two rear blocks, the plate free to heave (pure moment): K = sum k x^2 - (sum k x)^2/sum k
ks = [k, k, 0.7*k, 0.7*k]; xs = [d, d, -d, -d]
S0 = sum(ks); S1 = sum(a*x for a, x in zip(ks, xs)); S2 = sum(a*x*x for a, x in zip(ks, xs))
Kh = S2 - S1**2/S0
print(f"  ... rear pair at 0.7k (spec §1 lateral/reverse), heave free: {Kh:.0f} -> {50*h**2/Kh*1e6:.2f} um; "
      f"about the midpoint (k-bar 0.85k): {50*h**2/S2*1e6:.2f} um")
for Lb in (0.0324, 0.0454):
    kp = k*Lb**2/12                                    # spec §1: one block's k_pitch = k L_b^2/12
    K = K0 + 4*kp
    print(f"  ... plus each block's own k_pitch (L_b {Lb*1000:.1f} mm, {kp:.0f} N.m/rad each): {K:.0f} -> "
          f"{50*h**2/K*1e6:.2f} um")

print("== item 40x40 (item24 0.0.026.03: It 1.88 cm4; item tech data 02/2026: Load 2 theta = Mt l/(4 G It))")
T, L, It = 7.5e3, 400.0, 1.88e4
for G in (26000.0, 25000.0, 69000/(2*1.3)):
    th = T*L/(4*G*It)
    print(f"  G {G:.0f}: {th*150*1000:.1f} um")

print("== spec §9 weak router: HFS5-4040 (frame_data.py:154, I 8.89 cm4), J 0.10-0.15 I, 465 mm span, 30 N, G 26 GPa")
for hh in (143.5, 183.0):
    vals = [30*hh**2*465/(4*26000*j*8.89e4)*1000 for j in (0.15, 0.10)]
    print(f"  tip {hh} mm below: {vals[0]:.0f}-{vals[1]:.0f} um")
