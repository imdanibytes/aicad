"""Checker for unsure_items claim 6: the weak router's single-rail roll terms, as direct compliance (the tip's motion
along the force), from the geometry measured on weak_router.py (measure_weak.txt in weak/):
- X: one MGN12 on the 4040's front face, its centre at y 130, z 318.5; two MGN12H 100mm apart; tip (0, 0, 129) at
  Z mid, (0, 0, 89) at Z low.
- Z: one MGN12 at x -56, its centre at y 52 (y 48..56); two MGN12H 85mm apart; the spindle's axis on x 0, y 0.
Roll stiffness 2.7e3 N m/rad a block (spec §11, derived k r^2, r ~ M0X/C0: unverified), two blocks on a rail add.
A force F at a lever e from the rail's axis turns the blocks by F e / k; the tip moves along F by theta e (direct)
and across F by theta e' (the cross term, e' the other lever).

    python3 weak_roll_terms.py
"""
import math

F = 30.0
K2 = 2 * 2.7e3 * 1000.0           # N mm/rad, two MGN12H on one rail


def roll(e, e_other=0.0):
    th = F * e / K2
    return th * e * 1000, th * math.hypot(e, e_other) * 1000   # um: direct, and the whole motion


for label, tip_z in (("Z mid", 129.0), ("Z low", 89.0)):
    dz = 318.5 - tip_z
    dy = 130.0
    d, w = roll(dz, dy)
    dzz, wz = roll(dy, dz)
    print(f"X single rail, {label}: F along y (lever {dz:.1f}mm): {d:.0f}um direct ({w:.0f}um whole); "
          f"F along z (lever {dy:.0f}mm): {dzz:.0f}um direct")
dx, dy = 56.0, 52.0
d1, w1 = roll(dx, dy)
d2, w2 = roll(dy, dx)
print(f"Z single rail: F along y (lever {dx:.0f}mm): {d1:.1f}um direct ({w1:.1f}um whole); F along x (lever {dy:.0f}mm): "
      f"{d2:.1f}um direct ({w2:.1f}um whole)")
print(f"the investigator's reading F*56/k*hypot(56,56): {F * 56 / K2 * math.hypot(56, 56) * 1000:.1f}um")
# the two-rail X it replaced: 4 blocks, rails 92mm apart (rail_y 46), radial 63 N/um: roll as a couple
k_pair = 4 * 63e3 * 46.0 ** 2      # N mm/rad
print(f"two X rails (4 x 63 N/um at +-46mm): roll stiffness {k_pair / 1e6:.0f} kN m/rad, F along y at Z mid: "
      f"{F * 143.5 ** 2 / k_pair * 1000:.1f}um")
# brackets against beam torsion, ratio at the table's central 0.175 kN m/rad
for h, name in ((143.5, "spec geometry"), (199.5, "as built")):
    T = F * h
    beam = [T * 464.7 / (4 * 26000 * c * 88900) * h * 1000 for c in (0.15, 0.10)]
    brk = (T / 2) / 0.175e6 * h * 1000
    print(f"{name}: brackets at 0.175 {brk:.0f}um over beam torsion {beam[0]:.0f}-{beam[1]:.0f}um: "
          f"x{brk / beam[1]:.1f}-{brk / beam[0]:.1f}")
