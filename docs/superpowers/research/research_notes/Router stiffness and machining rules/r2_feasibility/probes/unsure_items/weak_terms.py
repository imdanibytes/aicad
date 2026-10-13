"""R2 feasibility, unsure item 2: the weak router's leading terms by hand, for the spec's assumed geometry (the 4040's
axis at the old X rails' centre, z 272.5) and for parts/weak_router.py as built (the axis 56mm higher, z 328.5, so the
screw keeps lib/stage.py's place under it). 30N along Y at the tip, the tip at z 129 (Z mid, measured) or 89 (Z low).

Beam torsion, fixed at both brackets, the torque mid-span: theta = T L / (4 G J) (spec §Why's F h^2 L / (4 G J)).
Brackets in the member's torsion (spec §2 table, HBLFSN5 = 20-series M5): 0.25 x in-plane 0.7 kN m/rad (placeholder),
band pinned to 1 x in-plane; the in-plane band's top 1.8 shown as the stiffest reading. Each end carries T/2.
Z's single rail: two MGN12H roll 2 x 2.7e3 N m/rad (spec §11), the tool 56mm out of the Z rails' plane and 56mm
beside the one rail (lib/router_parts BORE_Z - nothing, Z rail_y 56).

    python3 weak_terms.py
"""
import math

F = 30.0
G = 26000.0                     # MPa, Hydro EN AW-6063 (aicad structure/data.py HYDRO)
I = 88900.0                     # mm^4, HFS5-4040 (Misumi p. 2-529, aicad frame_data)
L_SPEC, L_BUILT = 465.0, 464.7  # mm between the uprights (spec; weak_router.py: -235 to 229.7)
for label, axis_z, L in (("spec's geometry", 272.5, L_SPEC), ("weak_router.py as built", 328.5, L_BUILT)):
    for tip_z, where in ((129.0, "Z mid"), (89.0, "Z low")):
        h = axis_z - tip_z
        T = F * h                                  # N mm
        beam = [T * L / (4 * G * c * I) * h * 1000 for c in (0.15, 0.10)]
        brk = {k: (T / 2) / (k * 1e6) * h * 1000 for k in (1.8, 0.7, 0.175)}   # kN m/rad -> N mm/rad
        print(f"{label}, {where}: h {h:.1f}mm, T {T / 1000:.2f} N m; beam torsion {beam[0]:.0f}-{beam[1]:.0f}um "
              f"(J 0.15-0.10 x I); brackets in torsion {brk[1.8]:.0f}um (1.8 kN m/rad), {brk[0.7]:.0f}um (0.7: "
              f"1 x in-plane), {brk[0.175]:.0f}um (0.175: 0.25 x, central), pinned: a mechanism")
k_roll = 2 * 2.7e3 * 1000      # N mm/rad
r = math.hypot(56.0, 56.0)
print(f"Z's single rail roll: {F * 56 / k_roll * r * 1000:.0f}um at 30N (lever 56mm, arm {r:.0f}mm), two MGN12H")
# the spec's fallback (the milled U kept): its J 42-57 cm^4 (spec §Why), h 143.5
for J in (42e4, 57e4):
    print(f"fallback (milled U beam, J {J / 1e4:.0f} cm^4): beam torsion {F * 143.5 ** 2 * L_SPEC / (4 * G * J) * 1000:.1f}um; "
          f"single brackets as above: {(F * 143.5 / 2) / 1.8e6 * 143.5 * 1000:.0f}-{(F * 143.5 / 2) / 0.7e6 * 143.5 * 1000:.0f}um")
