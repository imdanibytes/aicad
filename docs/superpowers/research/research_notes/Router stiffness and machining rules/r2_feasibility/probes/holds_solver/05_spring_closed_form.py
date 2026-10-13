"""Q3: the spring sketch (spring_frame.py) against closed forms.

  A. a cantilever on a rotational spring at its root, Euler-Bernoulli (Ay = Az = 0): tip w = PL³/3EI + PL²/kθ,
     the spring a Spring about y, its other five dofs a Tie (a spring beside a rigid tie at one node pair);
  B. the same with the spring's rows turned (its kθ about the same world axis, given in a frame turned 90deg about x
     and 30deg about z) and as a full 6x6: invariance;
  C. the same, Timoshenko (Ay = Az = κA): + PL/(κGA);
  D. two translational springs in series to ground, no beam: δ = P(1/k1 + 1/k2), the node's rotations free and
     unloaded (the solver's "free motion the loads do no work on");
  E. strain-energy shares: each element's ½uₑᵀKₑuₑ over ½F·u, against the closed form's split; their sum (Clapeyron);
  F. springs=() reproduces aicad.structure.frame.solve bit for bit on case A's frame with the spring made a tie.

    cd <worktree> && uv run python <this file>
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
from spring_frame import Spring, solve_s  # noqa: E402

from aicad.structure.frame import Beam, Frame, Tie, solve  # noqa: E402

E, G = 69000.0, 26000.0  # 6061, MPa
b, h = 20.0, 40.0  # a 20 x 40 bar, bending in z about y (h along z)
A = b * h
Iy, Iz = b * h ** 3 / 12, h * b ** 3 / 12
J = 0.229 * h * b ** 3  # Roark, h/b = 2 (not exercised: no torsion)
L, P = 200.0, 30.0
KAPPA = 5 / 6


def rot(axis, deg):
    a = np.radians(deg)
    c, s = np.cos(a), np.sin(a)
    if axis == "x":
        return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])
    if axis == "y":
        return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


def cantilever(k_theta, shear=False, frame_rows=None, full=False):
    f = Frame()
    n0, n1, n2 = f.node((0, 0, 0)), f.node((0, 0, 0)), f.node((L, 0, 0))
    ay = KAPPA * A if shear else 0.0
    f.beams.append(Beam(n1, n2, E, G, A, Iy, Iz, J, ay, ay, (0, 1, 0)))
    rows = np.eye(3) if frame_rows is None else np.asarray(frame_rows, float)
    # which of the spring's dofs is "about world y": the row of `rows` along ±y
    d = int(np.argmax(np.abs(rows @ np.array([0.0, 1.0, 0.0]))))
    held = tuple(x for x in range(6) if x != 3 + d)
    f.ties.append(Tie(n0, n1, tuple(map(tuple, rows)), held))
    k = np.zeros(6)
    k[3 + d] = k_theta
    if full:
        k = np.diag(k)
    spring = Spring(n0, n1, k, tuple(map(tuple, rows)), tag="root")
    return f, {n0: range(6)}, {n2: np.array([0, 0, P, 0, 0, 0.0])}, [spring], n2


def closed(k_theta, shear=False):
    bend = P * L ** 3 / (3 * E * Iy)
    sh = P * L / (KAPPA * G * A) if shear else 0.0
    sp = P * L ** 2 / k_theta
    return bend, sh, sp


def report(name, got, want):
    err = abs(got - want) / abs(want)
    print(f"{name:66s} got {got:.9g} want {want:.9g} rel.err {err:.2e}")
    return err


def main():
    worst = 0.0
    print("A/C. cantilever on a rotational spring: w = PL³/3EI (+ PL/κGA) + PL²/kθ")
    for k_theta in (1e5, 1e6, 7e5, 2.7e6, 1e8, 1e10):  # N·mm/rad: a 20-series bracket's 0.7kN·m/rad, MGN12H roll 2.7
        for shear in (False, True):
            f, fixed, loads, springs, tip = cantilever(k_theta, shear)
            sol = solve_s(f, fixed, loads, springs)
            bend, sh, sp = closed(k_theta, shear)
            worst = max(worst, report(f"kθ {k_theta:.1e} N·mm/rad, {'Timoshenko' if shear else 'Euler-Bernoulli'}",
                                      sol.u[tip][2], bend + sh + sp))
            # E: energy shares
            total = 0.5 * P * sol.u[tip][2]
            eb, es = sol.beam_energy.sum(), sol.spring_energy.sum()
            want_s = sp / (bend + sh + sp)
            print(f"{'':6s}shares: beam {eb / total:.6f} spring {es / total:.6f} (closed form spring "
                  f"{want_s:.6f}); Σ/½F·u - 1 = {(eb + es) / total - 1:.1e}; spring moment "
                  f"{sol.spring_forces[0][4]:.6g} N·mm (want ±PL = {P * L:g})")
            worst = max(worst, abs(es / total - want_s), abs((eb + es) / total - 1))
    print("\nB. the spring's rows turned (rows = Rx(90deg)·Ry(30deg): row 2 is +y, rows 0 and 1 turned in x-z)")
    R = rot("x", 90) @ rot("y", 30)
    for full in (False, True):
        f, fixed, loads, springs, tip = cantilever(1e6, False, frame_rows=R, full=full)
        sol = solve_s(f, fixed, loads, springs)
        bend, sh, sp = closed(1e6)
        worst = max(worst, report(f"rows turned, {'full 6x6' if full else 'diagonal'}", sol.u[tip][2], bend + sp))
    # the same physical spring given in world rows: k_world = Rᵀ k_rows R (each 3x3 block)
    kd = np.zeros(3)
    kd[2] = 1e6
    kw = R.T @ np.diag(kd) @ R
    f, fixed, loads, springs, tip = cantilever(1e6, False, frame_rows=R)
    springs = [Spring(springs[0].i, springs[0].j, np.block([[np.zeros((3, 3)), np.zeros((3, 3))],
                                                           [np.zeros((3, 3)), kw]]))]
    sol = solve_s(f, fixed, loads, springs)
    worst = max(worst, report("the same spring as a full 6x6 in world rows", sol.u[tip][2], sum(closed(1e6))))
    print("\nD. two translational springs in series to ground (no beam): δ = P(1/k1 + 1/k2)")
    for k1, k2 in ((63e3, 15e3), (1e2, 1e6), (1e6, 1e2)):  # N/mm: an MGN12H block, a 1204 drive; the band's ends
        f = Frame()
        g, a, c = f.node((0, 0, 0)), f.node((0, 0, 0)), f.node((0, 0, 0))
        springs = [Spring(g, a, [k1, 0, 0, 0, 0, 0]), Spring(a, c, [k2, 0, 0, 0, 0, 0])]
        f.ties += [Tie(g, a, held=(1, 2, 3, 4, 5)), Tie(a, c, held=(1, 2, 3, 4, 5))]
        sol = solve_s(f, {g: range(6)}, {c: np.array([P, 0, 0, 0, 0, 0.0])}, springs)
        worst = max(worst, report(f"k1 {k1:.0e} k2 {k2:.0e} N/mm", sol.u[c][0], P * (1 / k1 + 1 / k2)))
    print("\nF. springs=() against aicad.structure.frame.solve (the copy is faithful)")
    f, fixed, loads, springs, tip = cantilever(1e6)
    f.ties[0] = Tie(f.ties[0].i, f.ties[0].j)  # rigid root
    a = solve(f, fixed, loads)
    b_ = solve_s(f, fixed, loads, ())
    print(f"   max |u_src - u_sketch| = {np.abs(a.u - b_.u).max():.3e} mm; tip w {a.u[tip][2]:.9g} vs "
          f"PL³/3EI {P * L ** 3 / (3 * E * Iy):.9g}")
    worst = max(worst, float(np.abs(a.u - b_.u).max()))
    print(f"\nworst relative error over A-F: {worst:.2e}")


if __name__ == "__main__":
    main()
