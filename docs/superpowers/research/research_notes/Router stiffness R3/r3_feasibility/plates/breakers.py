"""R3 feasibility (plates), item 5: what breaks. build123d solids through `plate_se.from_solid` (mid-plane, outline
triangulated by BRepMesh, thickness by chord) and the element, rigid-at-the-screws and RBE3-mean couplings:
  0. a plain 300 x 200 x 10 plate: the B-rep pipeline against the tensor-Gauss rectangle (same element);
  1. the same with a Ø120 hole, and with a 200 x 100 window (large holes);
  2. an L-shaped plate (a 300 x 300 less its 150 x 150 corner);
  3. a Ø50 x 40 boss on a 200 x 150 x 12 plate (the spindle mount's kind), and a 5mm pocket;
  4. an attach node 50mm off the mid-plane (exact rigid offset: against the mid-plane node with the moment F·h);
  5. an L-section angle 50 x 40 x 8 x 40 (the router's foot bracket's kind): what the mid-plane reads.
Each: 4-screw groups (on a 12mm circle) at the support corners, held in translation; a 4-screw group loaded by 100N
along n; the node's w (µm) and its rotation under 10 N·m, by N. 6061: E 69000, ν 0.33.

    uv run python tools/quiet.py "<this folder>/breakers.py" > breakers.out.txt"""
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import plate_se as ps  # noqa: E402

E, NU = 69000.0, 0.33


def group(cx, cy, s=12.0):
    return np.array([(cx + s * np.cos(a), cy + s * np.sin(a)) for a in np.arange(4) * np.pi / 2 + np.pi / 4])


def run(geom, supports, load, how, N, load_z=0.0):
    """w (µm) under 100N along n and θ (µrad) under 10 N·m about e1 at the load node; supports pinned."""
    loc = (lambda x, y: geom.local((x, y, 0.0))[:2]) if hasattr(geom, "local") else (lambda x, y: np.array((x, y)))
    pats = []
    for k, (x, y) in enumerate(supports):
        x, y = loc(x, y)
        pts = group(x, y)
        keep = ps.inside(geom.dom.tris, pts[:, 0], pts[:, 1], 1e-6)
        pats.append(ps.Patch(np.array([x, y, 0.0]), pts[keep], np.ones(keep.sum()), how, node=k))
    x, y = loc(*load)
    pats.append(ps.Patch(np.array([x, y, load_z]), group(x, y), np.ones(4), how, node=len(supports)))
    t0 = time.perf_counter()
    Kq, info = ps.element(geom, pats, E, NU, N)
    n = len(supports)
    free = [6 * k + d for k in range(n) for d in (3, 4, 5)] + list(range(6 * n, 6 * n + 6))
    C = np.linalg.inv(Kq[np.ix_(free, free)])
    iw, it = free.index(6 * n + 2), free.index(6 * n + 3)
    nz, _ = ps.null_count(Kq)
    return C[iw, iw] * 100 * 1000, C[it, it] * 1e4 * 1e6, time.perf_counter() - t0, nz, C, free


class G:  # a domain wrapper with the PlateGeom's interface for rect_domain
    def __init__(self, dom):
        self.dom = dom


def table(label, geom, supports, load, Ns=(16, 20, 24, 28, 32)):
    print(label)
    if False:
        gi = geom.info
        print(f"  mid-plane t {gi['t_nom']:.1f}mm, t over the outline {gi['t_range'][0]:.1f}-{gi['t_range'][1]:.1f}mm, "
              f"area {gi['area']:.0f}mm², {gi['up_tris']} outline triangles, {gi['gauss']} Gauss points, "
              f"geometry {gi['mesh_s']:.2f}s")
    prev = {}
    for N in Ns:
        row = []
        for how in ("rigid", "mean"):
            w, th, dt, nz, _, _ = run(geom, supports, load, how, N)
            p = prev.get(how)
            dw = "" if p is None else f" ({(w / p[0] - 1) * 100:+.1f}%)"
            dth = "" if p is None else f" ({(th / p[1] - 1) * 100:+.1f}%)"
            prev[how] = (w, th)
            row.append(f"{how}: w {w:.3f}µm{dw} θ {th:.2f}µrad{dth} null {nz} [{dt:.2f}s]")
        print(f"  N {N:2d}: " + "   ".join(row))
    if hasattr(geom, "info"):
        gi = geom.info
        print(f"  mid-plane t {gi['t_nom']:.1f}mm, t over the outline {gi['t_range'][0]:.1f}-{gi['t_range'][1]:.1f}mm, "
              f"area {gi['area']:.0f}mm², {gi['up_tris']} outline triangles, {gi['gauss']} Gauss points at the last N, "
              f"geometry {gi['mesh_s']:.2f}s")


def main():
    from build123d import Box, Cylinder, Pos, Location

    corners = [(sx * 130, sy * 80) for sx in (-1, 1) for sy in (-1, 1)]
    plain = Box(300, 200, 10)
    g0 = ps.from_solid(plain.wrapped)
    table("0. plain 300 x 200 x 10, corners (±130, ±80), load at (0, 0): B-rep pipeline", g0, corners, (0, 0))
    table("0'. the same on the tensor-Gauss rectangle (no B-rep)", G(ps.rect_domain(300, 200, 10, 48)), corners,
          (0, 0))
    hole = plain - Cylinder(60, 20)
    table("1a. Ø120 central hole; load at (0, 75)", ps.from_solid(hole.wrapped), corners, (0, 75))
    table("1a'. no hole, load at (0, 75) (the hole's effect)", g0, corners, (0, 75), Ns=(20, 28))
    window = plain - Box(200, 100, 20)
    table("1b. 200 x 100 window (a frame 50 wide each side); load at (0, 75)", ps.from_solid(window.wrapped), corners,
          (0, 75))
    L = Box(300, 300, 10) - Pos(75, 75, 0) * Box(150.01, 150.01, 20)
    Lsup = [(-130, -130), (130, -130), (-130, 130)]
    table("2. L-shaped 300 x 300 less 150 x 150 (re-entrant corner at (0, 0)); supports at its three outer corners; "
          "load at (60, -60)", ps.from_solid(L.wrapped), Lsup, (60, -60))
    plate12 = Box(200, 150, 12)
    boss = plate12 + Pos(0, 0, 26) * Cylinder(25, 40)
    bc = [(sx * 85, sy * 60) for sx in (-1, 1) for sy in (-1, 1)]
    table("3a. 200 x 150 x 12 plate, load at (0, 0)", ps.from_solid(plate12.wrapped), bc, (0, 0), Ns=(16, 24, 32))
    table("3b. the same with a Ø50 x 40 boss at (0, 0) (bending about the plate's mid-plane, eccentricity ignored)",
          ps.from_solid(boss.wrapped), bc, (0, 0), Ns=(16, 24, 32))
    pocket = plate12 - Pos(0, 0, 6) * Box(120, 80, 10)  # 5mm deep from the top: floor 7mm
    gp = ps.from_solid(pocket.wrapped)
    table("3c. the same with a 120 x 80 x 5 pocket (floor 7mm)", gp, bc, (0, 0), Ns=(16, 24, 32))

    print("4. a node 50mm off the mid-plane against the mid-plane node (plain plate, N 20, mean): in-plane force 100N "
          "along e1 at h 50 = 100N + 5 N·m at h 0")
    for how in ("rigid", "mean"):
        res = []
        for h in (0.0, 50.0):
            pats = []
            for k, (x, y) in enumerate([g0.local((x, y, 0.0))[:2] for x, y in corners]):
                pats.append(ps.Patch(np.array([x, y, 0.0]), group(x, y), np.ones(4), how, node=k))
            pats.append(ps.Patch(np.array([0.0, 0.0, h]), group(0, 0), np.ones(4), how, node=4))
            Kq, info = ps.element(g0, pats, E, NU, 20)
            fixed = list(range(24))
            free = list(range(24, 30))
            C = np.linalg.inv(Kq[np.ix_(free, free)])
            f = np.zeros(6); f[0] = 100.0
            if h == 0.0:
                f[4] = 100.0 * 50.0  # F along e1 at +50 along n: moment n x? r x F = (0,0,50) x (100,0,0) = (0, 5000, 0)
            res.append(C @ f)
        u0 = res[0][:3] + np.cross(res[0][3:], np.array([0, 0, 50.0]))  # the mid-plane node's motion carried to h 50
        print(f"  {how}: offset node u {np.round(res[1][:3] * 1000, 4)}µm θ {np.round(res[1][3:] * 1e6, 3)}µrad; "
              f"mid-plane node carried {np.round(u0 * 1000, 4)}µm θ {np.round(res[0][3:] * 1e6, 3)}µrad; "
              f"|Δ| {np.linalg.norm(res[1][:3] - u0) / np.linalg.norm(u0):.1e}")

    angle = Box(40, 50, 8) + Pos(0, -21, 20) * Box(40, 8, 40)
    try:
        ga = ps.from_solid(angle.wrapped)
        gi = ga.info
        print(f"5. angle 50 x 40 x 8 x 40 long: mid-plane between faces of {gi['planes'][0]:.0f} and "
              f"{gi['planes'][1]:.0f}mm², t_nom {gi['t_nom']:.1f}mm, t over the outline {gi['t_range'][0]:.1f}-"
              f"{gi['t_range'][1]:.1f}mm, area {gi['area']:.0f}mm², normal {np.round(ga.R[2], 3)}: the other leg "
              f"reads as a {gi['t_range'][1]:.0f}mm-thick strip of the first, bent about the first's mid-plane; "
              f"volume/(area x t_nom) {angle.volume / (gi['area'] * gi['t_nom']):.2f}")
    except Exception as err:  # noqa: BLE001
        print(f"5. angle: from_solid failed: {err!r}")


if __name__ == "__main__":
    main()
