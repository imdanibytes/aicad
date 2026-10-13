"""Recompute the lever, carriage-roll and torsion numbers R2's spec pins in §11 (and the §3 twin-beam figure).

Every input is printed with its source. Run:  uv run python "<this file>"   (stdlib only)
"""
import math

print("== 1. Rosjordet & Hovland, MIC 40(1) 2019, Eqs. 4-6 (sensor stiffness carried to the tool centre point)")
# ATI Omega160 stiffness as quoted in the paper (p.18): Ks,x = Ks,y = 7e7 N/m, Ks,z = 1.2e8 N/m,
# Ktheta,x = Ktheta,y = 3.3e5 N.m/rad, Ktheta,z = 5.2e5 N.m/rad. Arms from the paper's Fig. 14: Ly = 267.8 mm, Lz = 241.8 mm.
Ksx = Ksy = 7e7; Ksz = 1.2e8; Ktx = Kty = 3.3e5; Ktz = 5.2e5
Ly, Lz = 0.2678, 0.2418
Kx = 1/(1/Ksx + Lz**2/Ktz + Ly**2/Kty)
Ky = 1/(1/Ksz + Lz**2/Ktx)
Kz = 1/(1/Ksy + Ly**2/Ktx)
print(f"  Fig. 14 arms: Kx = {Kx/1e6:.3f}  Ky = {Ky/1e6:.3f}  Kz = {Kz/1e6:.3f} N/um   (paper: 2.9, 5.4, 4.3)")
# back-solved arms from the paper's rounded results
Lz_b = math.sqrt(Ktx*(1/5.4e6 - 1/Ksz)); Ly_b = math.sqrt(Ktx*(1/4.3e6 - 1/Ksy))
print(f"  arms back-solved from 5.4 and 4.3 N/um: Lz = {Lz_b*1000:.1f} mm, Ly = {Ly_b*1000:.1f} mm (Fig. 14: 241.8, 267.8)")
# the spec's one-arm reading: 70-120 N/um and 3.3e5 N.m/rad at a 0.24 m arm
for Ks in (7e7, 1.2e8):
    k = 1/(1/Ks + 0.24**2/3.3e5)
    print(f"  one arm 0.24 m, Ks = {Ks/1e6:.0f} N/um, Ktheta = 3.3e5: {k/1e6:.2f} N/um")
print(f"  translational-to-tip ratios: {Ksx/Kx:.1f} (x), {Ksz/Ky:.1f} (y), {Ksy/Kz:.1f} (z)")

print("== 2. One MGN12H's roll (geometric estimate) and the tool 100 mm off a single rail's axis")
# Hiwin MG catalogue 2023, Table 3.76: C0 = 5,880 N, M0X = 38.2 N.m (M0Y = M0Z = 36.3); Table 3.77 radial rigidity 63 (Z0) / 81 (Z1) N/um
C0, M0X = 5880.0, 38.2
for name, k in (("Z0", 63e6), ("Z1", 81e6)):
    r = M0X / C0
    k_roll = k * r**2
    F, h = 50.0, 0.100
    print(f"  {name}: r = M0X/C0 = {r*1000:.2f} mm, k_roll = k r^2 = {k_roll:.0f} N.m/rad, "
          f"tip F h^2/k_roll = {F*h**2/k_roll*1e6:.1f} um at 50 N (+ radial F/k = {F/k*1e6:.2f} um)")
print(f"  with the rounded 2.7e3 N.m/rad: {50*0.1**2/2.7e3*1e6:.1f} um")
# carriage pitch, same bullet: 2 x 2 blocks 50 mm apart (rigid plate), tip 145 mm out, radial k only
k = 63e6; d = 0.050; h = 0.145
K_pitch = 4 * k * (d/2)**2      # four blocks at +-d/2 along travel
print(f"  2x2 Z0 blocks {d*1000:.0f} mm apart: K_pitch = {K_pitch:.0f} N.m/rad, tip at {h*1000:.0f} mm: "
      f"{50*h**2/K_pitch*1e6:.2f} um at 50 N")

print("== 3. item Profile 8 40x40 (0.0.026.03) torsion, 400 mm, tool 150 mm below the shear centre, 50 N")
# item24 product page: It = 1.88 cm4, Ix = Iy = 13.96 cm4. item technical data (02/2026): E ~ 70,000, G ~ 25,000 N/mm2;
# 'Load 1' = cantilever theta = Mt l/(G It); 'Load 2' = both ends held, Mt at mid-span theta = Mt l/(4 G It); +-15 %.
It = 1.88e4  # mm4
L, h, F = 400.0, 150.0, 50.0
T = F*h  # N.mm
for G, gsrc in ((26000.0, "research's G (6063)"), (25000.0, "item's G")):
    th2 = T*L/(4*G*It); th1 = T*L/(G*It)
    print(f"  G = {G:.0f} ({gsrc}): both ends held, load at mid-span: {th2*h*1000:.0f} um "
          f"(k_tip {F/(th2*h)/1000:.3f} N/um); cantilever 400 mm: {th1*h*1000:.0f} um")
# load away from mid-span (both ends held): theta = T x (L-x)/(G J L)
for x in (100.0, 50.0):
    th = T*x*(L-x)/(26000*It*L)
    print(f"  carriage {x:.0f} mm from one end (G 26 GPa): {th*h*1000:.0f} um")

print("== 4. Twin item 40x40s 100 mm apart coupled at mid-span by a rigid carriage plate (spec §3, '8-31 um')")
E, G, I, s = 69000.0, 26000.0, 13.96e4, 100.0
for bc, c in (("simply supported", 48.0), ("fixed-fixed", 192.0)):
    k_beam = c*E*I/L**3                      # N/mm per beam at mid-span
    k_bend = k_beam * s**2 / 2               # N.mm/rad, differential bending couple (two beams at +-s/2)
    k_tors = 2 * 4*G*It/L                    # N.mm/rad, both beams' own St Venant torsion, ends held
    tip_b = T/k_bend*h; tip_bt = T/(k_bend + k_tors)*h
    print(f"  {bc:16s}: bending couple only {tip_b*1000:5.1f} um;  with the beams' own torsion in parallel {tip_bt*1000:5.1f} um")
