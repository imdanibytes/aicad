"""Scratch (R2 feasibility, loop_budget): St Venant J of a section by Prandtl's stress function, finite differences
(∇²φ = −2 inside, φ = 0 on the boundary, J = 2∫φ dA), on a regular grid: the router's milled U beds (X's beam, Z's
and Y's beds: a 14mm floor and two 28 x 39 ribs), against Roark's rectangles summed two ways (the spec's 42 and
57 cm⁴), and the shear centre of the channel by the thin-wall formula e = b²h²t_f/(4I).

    cd <worktree> && uv run python section_j.py

Checks: a 40 x 40 square (Roark 0.1406a⁴ = 359,936 mm⁴) and a 120 x 14 strip (Roark ab³/3 − 0.21b⁴ + ...)."""
import math

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla


def prandtl_j(inside, h):
    """`inside` a boolean grid (cell centres at spacing h); φ = 0 outside. J = 2 Σ φ h²."""
    ny, nx = inside.shape
    idx = -np.ones(inside.shape, dtype=int)
    cells = np.argwhere(inside)
    idx[inside] = np.arange(len(cells))
    rows, cols, vals = [], [], []
    for k, (i, j) in enumerate(cells):
        rows.append(k), cols.append(k), vals.append(-4.0)
        for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            a, b = i + di, j + dj
            if 0 <= a < ny and 0 <= b < nx and inside[a, b]:
                rows.append(k), cols.append(idx[a, b]), vals.append(1.0)
    A = sp.csr_matrix((vals, (rows, cols)), shape=(len(cells), len(cells)))
    phi = spla.spsolve(A.tocsc(), -2.0 * h * h * np.ones(len(cells)))
    return 2.0 * phi.sum() * h * h


def grid(width, depth, h, pieces):
    """A width (u) x depth (v) box of cells at spacing h, filled where any piece (u0, u1, v0, v1) covers the centre."""
    us = (np.arange(int(round(width / h))) + 0.5) * h
    vs = (np.arange(int(round(depth / h))) + 0.5) * h
    U, V = np.meshgrid(us, vs)
    inside = np.zeros(U.shape, dtype=bool)
    for u0, u1, v0, v1 in pieces:
        inside |= (U >= u0) & (U <= u1) & (V >= v0) & (V <= v1)
    return inside


def roark(a, b):
    a, b = max(a, b), min(a, b)
    return a * b**3 / 3 - 0.21 * b**4 + 0.0175 * b**8 / a**4


def bed(width, floor=14.0, rib=28.0, rib_h=39.0):
    """A bed's section: a `width` floor `floor` thick and two `rib` x `rib_h` ribs at its edges (u across, v depth:
    the floor at v 0..floor, the ribs on it to floor + rib_h)."""
    return [(0, width, 0, floor), (0, rib, floor, floor + rib_h), (width - rib, width, floor, floor + rib_h)]


def j_converged(width, depth, pieces, hs=(1.0, 0.5, 0.25)):
    """J on refining grids and a Richardson extrapolation: the cell-centred staircase puts the boundary half a cell
    out, so the error is first order in h (the differences halve with h: measured on the checks below), and the
    limit is J(h) - (J(2h) - J(h))."""
    js = [prandtl_j(grid(width, depth, h, pieces), h) for h in hs]
    ext = js[-1] - (js[-2] - js[-1])
    return js, ext


def main():
    print("checks:")
    js, ext = j_converged(40, 40, [(0, 40, 0, 40)])
    print(f"  40x40 square: FD {', '.join(f'{j:,.0f}' for j in js)} -> {ext:,.0f} mm4; Roark 0.1406a^4 = "
          f"{0.1406 * 40**4:,.0f}")
    js, ext = j_converged(120, 14, [(0, 120, 0, 14)])
    print(f"  120x14 strip: FD {', '.join(f'{j:,.0f}' for j in js)} -> {ext:,.0f} mm4; Roark {roark(120, 14):,.0f}")
    print()
    for name, width in (("X's beam (X bed)", 120.0), ("Z's bed", 140.0), ("Y's bed", 248.0)):
        pieces = bed(width)
        js, ext = j_converged(width, 53, pieces)
        a = roark(width, 14) + 2 * roark(39, 28)          # floor full width, ribs above it
        b = roark(width - 56, 14) + 2 * roark(53, 28)     # ribs full depth, floor between them
        print(f"{name}: {width:g} x 53, floor 14, ribs 28 x 39")
        print(f"  Prandtl FD J: {', '.join(f'{j / 1e4:.2f}' for j in js)} cm4 (h 1, 0.5, 0.25mm) -> {ext / 1e4:.2f} cm4")
        print(f"  Roark summed: floor + ribs {a / 1e4:.1f} cm4; ribs full depth + floor between {b / 1e4:.1f} cm4")
    # X's beam: second moments and the channel's shear centre (thin-wall), its centroid
    w, fl, rib, rh = 120.0, 14.0, 28.0, 39.0
    A_f, A_r = w * fl, rib * rh
    A = A_f + 2 * A_r
    # v measured from the floor's back face (y 187 in the router) toward the rails' face (y 134): v = 187 - y
    vc = (A_f * fl / 2 + 2 * A_r * (fl + rh / 2)) / A
    I_strong = fl * w**3 / 12 + 2 * (rh * rib**3 / 12 + A_r * (w / 2 - rib / 2) ** 2)   # bending in z (about y)
    I_weak = w * fl**3 / 12 + A_f * (fl / 2 - vc) ** 2 + 2 * (rib * rh**3 / 12 + A_r * (fl + rh / 2 - vc) ** 2)
    h = w - rib                         # between the ribs' (flanges') centrelines: 92
    b = rh + fl / 2                     # a flange's length from the web's (floor's) centreline: 46
    e = b**2 * h**2 * rib / (4 * I_strong)
    print(f"\nX's beam: A {A:.0f} mm2, centroid y {187 - vc:.1f} (v {vc:.1f} from the back face), I (vertical "
          f"bending, about y) {I_strong:,.0f} mm4, I (horizontal bending, about z) {I_weak:,.0f} mm4")
    print(f"  shear centre (thin-wall channel, e = b2 h2 tf / 4I): {e:.1f} mm behind the floor's centreline "
          f"(y {187 - fl / 2 + e:.1f}); the floor's centreline at y {187 - fl / 2:.1f}")


if __name__ == "__main__":
    main()
