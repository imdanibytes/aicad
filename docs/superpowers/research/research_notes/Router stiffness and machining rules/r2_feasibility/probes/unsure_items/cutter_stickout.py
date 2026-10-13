"""R2 feasibility, unsure item 1: the cutter's term at the tip (R2 spec §1 'The tool end': a carbide rod from the nut's
face to the tip, d_eq 0.7-0.8 x D (Mitsubishi Materials), E 600GPa, k = 3EI/L^3) for the stickouts the #201 can take
in the ERM11, and for a shorter catalogue cutter (LMT Onsrud 63-620: 1/4in, 3/8in LOC, 2in OAL). Also the stepped rod
(flutes at d_eq, the exposed shank at its own 6.35mm), which MMC's rule does not exclude. Pure arithmetic.

    python3 cutter_stickout.py
"""
import math

E = 600_000.0          # N/mm^2, carbide (R1: Mitsubishi Materials; 530-700GPa, Machining Doctor)
D = 6.35               # mm, the #201's cutting and shank diameter (Carbide 3D)
FORCES = (30.0, 15.0)  # N: the router's stated cut; the research's aluminium point


def inertia(d):
    return math.pi * d ** 4 / 64


def uniform(L, k_eq):
    """Tip compliance (mm/N) of a uniform rod d_eq = k_eq*D over the whole stickout L."""
    return L ** 3 / (3 * E * inertia(k_eq * D))


def stepped(L, flutes, k_eq, d_shank=D):
    """Tip compliance (mm/N): from the nut's face, exposed shank (d_shank) for L - flutes, then flutes (d_eq)."""
    a = L - flutes                       # exposed shank length
    if a <= 0:
        return uniform(L, k_eq)
    return (L ** 3 - flutes ** 3) / (3 * E * inertia(d_shank)) + flutes ** 3 / (3 * E * inertia(k_eq * D))


def row(name, L, flutes):
    out = [f"{name:<44} L {L:5.2f}mm"]
    for F in FORCES:
        u = [uniform(L, k) * F * 1000 for k in (0.8, 0.7)]   # um, stiff end first
        s = [stepped(L, flutes, k) * F * 1000 for k in (0.8, 0.7)]
        out.append(f"  {F:.0f}N: uniform {u[0]:5.1f}-{u[1]:5.1f}um, stepped {s[0]:5.1f}-{s[1]:5.1f}um")
    ku = [1 / uniform(L, k) / 1000 for k in (0.8, 0.7)]
    out.append(f"  k uniform {ku[1]:.2f}-{ku[0]:.2f} N/um")
    return "".join(out)


OAL, FL = 2.5 * 25.4, 0.75 * 25.4             # #201 (Carbide 3D)
O_OAL, O_FL = 2.0 * 25.4, 0.375 * 25.4        # LMT Onsrud 63-620 (Penn Tool listing)
ER11_L = 18.0                                  # Kennametal (DIN 6499) snippet, R1 catalogue
cases = [
    ("#201, REGO-FIX's least (2/3 x 18 = 12 in)", OAL - 12.0, FL),
    ("#201, full collet (18 in): examples/router", OAL - ER11_L, FL),
    ("#201, 33 in (needs ~15mm of shaft bore)", OAL - 33.0, FL),
    ("#201, flutes at the nut (44.45 in: aicad max)", FL, FL),
    ("Onsrud 63-620, full collet (18 in)", O_OAL - ER11_L, O_FL),
    ("Onsrud 63-620, 2/3 (12 in)", O_OAL - 12.0, O_FL),
    ("Kyocera SGS 31713 (2FL, 1/2in LOC, 2in OAL), 18 in", 2.0 * 25.4 - ER11_L, 0.5 * 25.4),
]
for c in cases:
    print(row(*c))
base = uniform(OAL - ER11_L, 0.8)
for name, L, fl in cases:
    print(f"{name:<44} cutter term x{uniform(L, 0.8) / base:.3f} of the 45.5mm one (L^3 ratio)")


# The spec's hand budget (§Why, 30N) with each cutter option: the other terms' stiff and soft ends (um), and the base
# (base_plate_fe.py: Y 1.89 (footprints) to 11.21 (bolts only), X 0.34 to 3.81) added as a separate line.
OTHERS = {"x": (8 + 3.5 + 2, 33 + 3.5 + 2), "y": (0 + 5 + 3 + 2, 1 + 11 + 3 + 2)}
BASE = {"x": (0.34, 3.81), "y": (1.89, 11.21)}
TARGET = 100.0
print()
print("hand budget at 30N against 0.1mm (um, stiff-soft): cutter uniform / stepped, without and with the base")
for name, L, fl in [cases[1], cases[2], cases[4], cases[6]]:
    for axis in ("x", "y"):
        lo, hi = OTHERS[axis]
        for model, fn in (("uniform", lambda k: uniform(L, k)), ("stepped", lambda k: stepped(L, fl, k))):
            c = [fn(k) * 30 * 1000 for k in (0.8, 0.7)]
            a, b = c[0] + lo, c[1] + hi
            ab, bb = a + BASE[axis][0], b + BASE[axis][1]
            v = lambda a, b: "fails" if a > TARGET else ("passes" if b <= TARGET else "straddles")  # noqa: E731
            print(f"  {name[:34]:<34} {axis} {model}: {a:5.1f}-{b:5.1f} {v(a, b):<9} + base {ab:5.1f}-{bb:5.1f} "
                  f"{v(ab, bb)}")
