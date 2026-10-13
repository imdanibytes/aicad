"""Q4: is the frame's matrix well conditioned with springs of 1e-1 to 1e3 N/µm (1e2 to 1e6 N/mm) beside aluminium
members? A router-shaped scratch model on the spring sketch (spring_frame.py), its answers checked against the same
reduced system solved in 50-digit arithmetic (mpmath), and the solver's own mechanism test watched.

The model (mm, N, aluminium 6061 E 69000, G 26000): a base beam (500, 60 x 12 plate) fixed at both ends; two uprights
(270, 15 x 160) rigid on it; the gantry beam (465, a 100 x 60 box, 8 wall) on the upright tops through a bracket-like
rotational spring kr about all three axes (translations tied); the X carriage at the beam's middle, a 6x6 spring
(radial and lateral kt, along the rail the drive's ks, roll, pitch, yaw kr); the Z plate (150 down, 160 x 12) on the
carriage node; a second 6x6 carriage spring at its foot; the spindle a rigid arm 60 down; the cutter a carbide rod
(E 600000, Ø4.8, 45.5 out) to the tip. 30N at the tip along x, y and z.

Sweeps: (1) every spring scaled together: kt and ks from 1e2 to 1e6 N/mm, kr from 1e4 to 1e9 N·mm/rad; (2) mixed:
kt 1e6 with ks 1e2, kr 1e4 with kt 1e2, and so on (the widest span inside one matrix); (3) the failed penalty regime
for contrast (springs 1e2 to 1e8 times the stiffest member's diagonal, as E1's planning measured). Per case: the
Jacobi-scaled reduced matrix's eigenvalue range and condition number (what `_equilibrium` decomposes), whether its
SINGULAR test (1e-12) flags a free motion, the tip's deflection against the 50-digit solve, the equilibrium residual
‖Kr x − Fr‖/‖Fr‖, and Clapeyron (Σ element energies / ½F·u − 1).

    cd <worktree> && uv run python <this file>
"""
import os
import sys

import mpmath as mp
import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
import spring_frame as sf  # noqa: E402

from aicad.structure.frame import SINGULAR, Beam, Frame, Tie, Unsolved, _null, _rows  # noqa: E402

E, G = 69000.0, 26000.0
EC, GC = 600000.0, 250000.0  # carbide (Mitsubishi Materials' 600GPa; G assumed 250GPa)


def rect(b, h):
    A = b * h
    a, c = max(b, h), min(b, h)
    J = a * c ** 3 * (1 / 3 - 0.21 * c / a * (1 - c ** 4 / (12 * a ** 4)))
    return dict(A=A, Iy=b * h ** 3 / 12, Iz=h * b ** 3 / 12, J=J)


def box(b, h, t):
    A = b * h - (b - 2 * t) * (h - 2 * t)
    Iy = (b * h ** 3 - (b - 2 * t) * (h - 2 * t) ** 3) / 12
    Iz = (h * b ** 3 - (h - 2 * t) * (b - 2 * t) ** 3) / 12
    J = 2 * t * (b - t) ** 2 * (h - t) ** 2 / (b + h - 2 * t)
    return dict(A=A, Iy=Iy, Iz=Iz, J=J)


def rod(d):
    A = np.pi * d * d / 4
    I = np.pi * d ** 4 / 64
    return dict(A=A, Iy=I, Iz=I, J=2 * I)


def chain(f, p0, p1, n, sec, y, e=E, g=G, first=None):
    pts = [np.asarray(p0, float) + (np.asarray(p1, float) - p0) * k / n for k in range(n + 1)]
    nodes = [first if first is not None else f.node(pts[0])] + [f.node(p) for p in pts[1:]]
    for a, b in zip(nodes, nodes[1:]):
        f.beams.append(Beam(a, b, e, g, sec["A"], sec["Iy"], sec["Iz"], sec["J"], 5 / 6 * sec["A"], 5 / 6 * sec["A"],
                            y))
    return nodes


def model(kt, ks, kr, kt2=None, ks2=None, kr2=None, n=6):
    """The router-shaped frame: (frame, fixed, tip node, springs)."""
    kt2 = kt if kt2 is None else kt2
    ks2 = ks if ks2 is None else ks2
    kr2 = kr if kr2 is None else kr2
    f = Frame()
    base = chain(f, (-250, 0, 0), (250, 0, 0), n, rect(60, 12), (0, 1, 0))
    left = chain(f, (-232, 0, 0), (-232, 0, 270), n, rect(15, 160), (1, 0, 0))
    right = chain(f, (232, 0, 0), (232, 0, 270), n, rect(15, 160), (1, 0, 0))
    # the uprights' feet rigid on the base (an arm from the base's nearest node)
    for up in (left, right):
        nb = min(base, key=lambda k: abs(f.nodes[k][0] - f.nodes[up[0]][0]))
        f.ties.append(Tie(nb, up[0], arm=True))
    beam = chain(f, (-232, 0, 270), (232, 0, 270), 2 * n, box(100, 60, 8), (0, 1, 0))
    springs = []
    for up, end in ((left, beam[0]), (right, beam[-1])):  # bracket-like: translations tied, rotations sprung
        f.ties.append(Tie(up[-1], end, held=(0, 1, 2)))
        springs.append(sf.Spring(up[-1], end, [0, 0, 0, kr, kr, kr], tag="bracket"))
    mid = beam[len(beam) // 2]
    # the X carriage: rail plane 40 in front of the beam's axis (an arm), the plate's node there
    rail = f.node((0, -40, 270))
    f.ties.append(Tie(mid, rail, arm=True))
    plate = f.node((0, -40, 270))
    # rows: x along the rail (the drive's ks), y radial (kt), z lateral (0.7 kt); roll about x, pitch about y, yaw z
    springs.append(sf.Spring(rail, plate, [ks, kt, 0.7 * kt, kr, kr, kr], tag="x carriage + drive"))
    zp = chain(f, (0, -40, 270), (0, -40, 120), n, rect(160, 12), (1, 0, 0), first=plate)
    zc = f.node((0, -60, 120))  # the Z carriage: 20 in front of the Z plate
    f.ties.append(Tie(zp[-1], zc, arm=True))
    zplate2 = f.node((0, -60, 120))
    springs.append(sf.Spring(zc, zplate2, [kt2, 0.7 * kt2, ks2, kr2, kr2, kr2], tag="z carriage + drive"))
    nose = f.node((0, -100, 60))  # the spindle: rigid, 60 down, its axis 40 further out
    f.ties.append(Tie(zplate2, nose, arm=True))
    cutter = chain(f, (0, -100, 60), (0, -100, 14.5), 4, rod(4.8), (1, 0, 0), e=EC, g=GC, first=nose)
    fixed = {base[0]: range(6), base[-1]: range(6)}
    return f, fixed, cutter[-1], springs


def reduced(f, fixed, springs):
    n = len(f.nodes)
    K, _ = sf.assemble(f, springs)
    rows = [r for t in f.ties for r, _ in _rows(f, t, n)]
    for node, dofs in fixed.items():
        for d in dofs:
            r = np.zeros(6 * n)
            r[6 * node + d] = 1.0
            rows.append(r)
    Z = _null(np.array(rows), 6 * n)
    return K, Z, Z.T @ K @ Z


def mp_solve(Kr, Fr, d):
    """The Jacobi-scaled reduced system in 50 digits (its entries the float64 ones: the rounding the solver adds
    beyond representing them is what is measured)."""
    mp.mp.dps = 50
    Ks = Kr / d[:, None] / d[None, :]
    A = mp.matrix(Ks.tolist())
    b = mp.matrix((Fr / d).tolist())
    x = mp.lu_solve(A, b)
    return np.array([float(v) for v in x]) / d


def case(label, kt, ks, kr, check_mp=True, **kw):
    f, fixed, tip, springs = model(kt, ks, kr, **kw)
    K, Z, Kr = reduced(f, fixed, springs)
    d = np.sqrt(np.abs(np.diag(Kr)))
    Ks = Kr / d[:, None] / d[None, :]
    w = np.linalg.eigvalsh(Ks)
    flagged = int((w <= SINGULAR * w[-1]).sum())
    out = []
    for a in range(3):
        loads = {tip: np.eye(6)[a] * 30.0}
        try:
            sol = sf.solve_s(f, fixed, loads, springs)
        except Unsolved:
            out.append(None)
            continue
        u = sol.u[tip][a]
        Fv = np.zeros(6 * len(f.nodes))
        Fv[6 * tip + a] = 30.0
        Fr = Z.T @ Fv
        x = np.linalg.solve(Kr, Fr)  # plain float64 LU, for the residual
        res = np.linalg.norm(Kr @ x - Fr) / np.linalg.norm(Fr)
        total = 0.5 * 30.0 * u
        clap = (sol.beam_energy.sum() + sol.spring_energy.sum()) / total - 1
        err = np.nan
        if check_mp:
            ref = (Z @ mp_solve(Kr, Fr, d)).reshape(-1, 6)[tip][a]
            err = abs(u - ref) / abs(ref)
        share = sol.spring_energy.sum() / total
        out.append((u, err, res, clap, share))
    print(f"{label:58s} λmin/λmax {w[0] / w[-1]:.1e} cond {w[-1] / w[0]:.1e} flagged {flagged} | "
          + " | ".join(f"{'xyz'[a]} {o[0] * 1000:9.3f}µm err {o[1]:.0e} res {o[2]:.0e} clap {o[3]:+.0e} springs "
                       f"{o[4]:.0%}" if o is not None else f"{'xyz'[a]} UNSOLVED (solve_s: 'a mechanism')"
                       for a, o in enumerate(out)))
    return w, out


def main():
    parts = sys.argv[1] if len(sys.argv) > 1 else "1234"
    f, fixed, tip, springs = model(1e5, 1.5e4, 1e7)
    K, Z, Kr = reduced(f, fixed, springs)
    member_diag = np.abs(np.diag(sf.assemble(f, ())[0])).max()
    print(f"model: {len(f.nodes)} nodes ({6 * len(f.nodes)} dofs), {len(f.beams)} beams, {len(springs)} springs, "
          f"reduced {Kr.shape[0]} dofs; the stiffest member diagonal {member_diag:.2e} (N/mm or N·mm/rad)")
    if "1" in parts:
        sweep1()
    if "2" in parts:
        sweep2()
    if "3" in parts:
        sweep3(member_diag)
    if "4" in parts:
        sweep4()


def sweep1():
    print("\n(1) every spring scaled together (kt = ks, kr = 1e2·kt·mm²... as given)")
    for kt, kr in ((1e2, 1e4), (1e3, 1e5), (1e4, 1e6), (1e5, 1e7), (1e6, 1e8), (1e6, 1e9)):
        case(f"kt=ks {kt:.0e} N/mm ({kt / 1e3:g} N/µm), kr {kr:.0e} N·mm/rad", kt, kt, kr)


def sweep2():
    print("\n(2) mixed: the widest span inside one matrix")
    case("X kt 1e6, ks 1e2; Z the same", 1e6, 1e2, 1e9)
    case("X kt 1e2, ks 1e6, kr 1e4", 1e2, 1e6, 1e4)
    case("X stiff (1e6, 1e6, 1e9), Z soft (1e2, 1e2, 1e4)", 1e6, 1e6, 1e9, kt2=1e2, ks2=1e2, kr2=1e4)
    case("X soft (1e2, 1e2, 1e4), Z stiff (1e6, 1e6, 1e9)", 1e2, 1e2, 1e4, kt2=1e6, ks2=1e6, kr2=1e9)
    case("router nominal: kt 6.3e4, ks 1.5e4, kr 2.7e6 (MGN12H, 1204, roll)", 6.3e4, 1.5e4, 2.7e6)


def sweep3(member_diag):
    print("\n(3) the penalty regime E1 rejected, for contrast: springs this many times the stiffest member diagonal")
    for mult in (1e2, 1e4, 1e6, 1e8):
        k = mult * member_diag
        case(f"all springs {mult:.0e} x {member_diag:.1e}", k, k, k)


def sweep4():
    print("\n(4) a spring soft enough to be nearly a mechanism: kr of the brackets and both carriages' rotations")
    for kr in (1e2, 1e0, 1e-2, 1e-4, 1e-6):
        case(f"kt=ks 1e4, kr {kr:.0e} N·mm/rad", 1e4, 1e4, kr)


if __name__ == "__main__":
    main()
