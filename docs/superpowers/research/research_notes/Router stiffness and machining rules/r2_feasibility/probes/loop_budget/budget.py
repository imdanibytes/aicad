"""Scratch (R2 feasibility, loop_budget): the router's tip-to-work loop as a hand budget, per axis, at R2's 9 default
poses (X and Y at their ends and middle, Z at its lowest), at the stated 30N cut (wood, 0.1mm) and the research's
aluminium point (15N, 0.025mm). Every term is a band (its stiff end, its soft end); the totals are their sums (a
serial loop: C_tip = Σ Bᵀ·C_i·B, Røsjordet & Hovland's lever generalised); shares at the band's middle.

    cd /Users/danibytes/workspace/aicad/.claude/worktrees/r2-feas && uv run python "<this file>" [--poses] [--al]

Geometry: examples/router as built (aicad measure, see loop_budget.md); catalog values read from aicad.parts at run
time (MGN12H rigidity, SFU1204 nut_k and ratings, BK10 rigidity, the slit coupler's stiffness, the #201 in the ERM11).
Plates the beam model can't read (the base, X's plate, Y's table) are priced by the BFS plate FE in plate_fe.py,
held two ways (the band); X's beam's J by section_j.py's Prandtl solve. Units N, mm, MPa; deflections printed in µm.
"""
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from plate_fe import Plate  # noqa: E402

from aicad import mm  # noqa: E402
from aicad.parts import coupler  # noqa: E402
from aicad.parts.data import MGN12H  # noqa: E402
from aicad.parts.screw_data import BK10, SFU1204  # noqa: E402
from aicad.parts.tool_data import C3D_201, ERM11, stickout  # noqa: E402
from aicad.structure.data import material  # noqa: E402

# ---------------------------------------------------------------------------------------------------- inputs
E_AL = material("aluminium_6061").e.value       # 69000 MPa (aicad.materials.core, via structure/data.py)
NU_AL = 0.33                                    # 6061 (typical); G = 26 GPa as the research uses (Hydro, 6063)
G_AL = 26000.0
E_CARB = material("carbide").e.value            # 600000 MPa (aicad CARBIDE; MMC's rule takes E 600GPa)
E_SCREW, G_SCREW = 206000.0, 80000.0            # THK eq. 38's E; steel's G (typical)
K_RAD = MGN12H.stiffness("Z0").value            # 63000 N/mm (HIWIN table 3.77, Z0)
K_RAD_Z1 = MGN12H.stiffness("Z1").value         # 81000
C0, M0X = MGN12H.c0.value, MGN12H.m0x.value * 1000   # 5880 N, 38200 N·mm
L_BODY, L_BLOCK = MGN12H.body.value, MGN12H.length.value   # 32.4, 45.4
R_ROLL = M0X / C0                               # 6.5mm (research: k_roll ≈ k·r², r ≈ M0X/C0)
NUT_K = SFU1204.nut_k.value                     # 255000 N/mm (TBI's K)
CA_LO, CA_HI = SFU1204.ca.value, SFU1204.ca_alt.value   # 5800 N (Phidgets), 8850 N (TBI)
ROOT = SFU1204.root.value                       # 9.7mm (clone root, typical); Hiwin 9.792
LEAD = SFU1204.lead.value                       # 4mm
PLAY_NUT = SFU1204.play.value * 1000            # 50 µm (THK A15-19)
K_BK = BK10.rigidity.value                      # 65000 N/mm (THK)
CPL = coupler(6.35 * mm, 8 * mm, kind="slit")   # the router's: Misumi 25mm slit
K_CPL_T = CPL.stiffness.value * 1000            # 380 N·m/rad -> N·mm/rad
CUT_D = C3D_201.d.value                         # 6.35
STICK = stickout(C3D_201, ERM11).value          # 45.5mm out of the ERM11's nut
K_S = (10000.0, 25000.0)                        # a screw's post-decompression stiffness band, N/mm (spec §2: k 10–25
                                                # kN/mm, "unverified extrapolation" from Macillo's M6 in 6082)
PLAY_BLOCK = 3.0                                # µm, MGN Z0 "0–3 µm" (HIWIN table 3.75)

# ---------------------------------------------------------------------------------------------- geometry (mm)
# measured: aicad measure parts/router.py "bbox(...)" at mid-travel and at -o z_pos=-40mm -o x_pos=150mm
# -o y_pos=-150mm (loop_budget.md lists the commands and the readings)
Z_LOW = -40.0
TIP_Z0 = 129.0             # the tip at z_pos 0; 89 at Z's low end
WORK_Z = 90.0              # the spoilboard's top
ZC0 = 272.5                # Z's plate centre (and the X rails' centre height), z_pos 0
Z_RAIL_X, Z_CS = 56.0, 85.0
Z_RAIL_Y = 52.0            # the Z rails' mid-height (y 48..56): the blocks' springs taken there
Z_SCREW_Y, Z_NUT_DZ, Z_BK_Z = 73.0, -5.0, 355.5
X_RAIL_Z, X_CS = (226.5, 318.5), 100.0
X_RAIL_Y = 130.0           # the X rails' mid-height (y 126..134)
X_SCREW = (151.0, 272.5)   # y, z of X's screw axis
X_NUT_DX, X_BK_X = -5.0, 185.0
Y_RAIL_X, Y_CS, Y_RAIL_Z = 110.0, 150.0, 57.0
Y_SCREW_Z, Y_NUT_DY, Y_BK_Y = 36.0, -5.0, 202.5
SCREW_TIP = 36.5           # the screw's motor tip past the BK10's centre (lib/stage.py): the coupler's end
ZB_FACE_Y = 109.0          # Z's bed floor on X's plate (X's plate front face)
ZB_BOLTS = (24.0, 112.0)   # Z's bed's four M5: ±24 in x, ±112 in z about z 272.5
BEAM_X = (-235.0, 229.7)   # X's beam between the uprights' inner faces
BEAM_L = BEAM_X[1] - BEAM_X[0]
UP_X = (-242.5, 237.2)     # the uprights' mid-planes (15mm plates)
UP_T, UP_W = 15.0, 160.0
BEAM_Z = 272.5
BEAM_BOT = 212.5
XU_BOLTS = (10.0, 46.0)    # each beam end's four M5: y 144/164 (±10 about 154), z ±46 about 272.5
BEAM_I_V, BEAM_I_H = 6780032.0, 971094.0   # section_j.py: X's beam, vertical (about y), horizontal (about z)
BEAM_J = 605500.0          # section_j.py: Prandtl FD, extrapolated (Roark summed two ways: 420,000 and 570,000)
BEAM_J_ROARK = (420000.0, 570000.0)
SC_Y = (180.0, 198.5)      # X's beam's shear centre: the floor's centreline to the thin-wall channel's e = 18.5
YB_BOLTS = [(sx * 60.0, sy * y) for y in (120.0, 215.0) for sx in (-1, 1) for sy in (-1, 1)]
F_WOOD, D_WOOD = 30.0, 100.0
F_AL, D_AL = 15.0, 25.0


def skew(r):
    return np.array([[0.0, -r[2], r[1]], [r[2], 0.0, -r[0]], [-r[1], r[0], 0.0]])


def lever(r):
    """B: a rigid body's (u, θ) at a point to the displacement of a point r away; Bᵀ: a force there to the wrench."""
    return np.hstack([np.eye(3), -skew(np.asarray(r, float))])


def along(C6, r, d):
    """The tip's compliance along unit d from an element's 6x6 compliance C6 at a point r back from the tip."""
    B = lever(r)
    return float(d @ B @ C6 @ B.T @ d)


# ------------------------------------------------------------------------------------------------- the cutter
def cutter(d, F, stick=STICK):
    """A carbide rod, Ø 0.7–0.8·D (Mitsubishi's equivalent diameter), E 600GPa, from the nut's face: 3EI/L³ across,
    EA/L along (µm at F, stiff end, soft end)."""
    out = []
    for k in (0.8, 0.7):
        de = k * CUT_D
        if abs(d[2]) > 0.5:
            out.append(F * stick / (E_CARB * math.pi * de**2 / 4) * 1000)
        else:
            out.append(F * stick**3 / (3 * E_CARB * math.pi * de**4 / 64) * 1000)
    return tuple(out)


# ----------------------------------------------------------------------------------------- the ball-screw drive
def kn(Fa, ca):
    """Hiwin M39, a nut with play: Kn = 0.8·K·(Fa/(0.28·Ca))^(1/3) (K the catalogue's nut_k)."""
    return 0.8 * NUT_K * (Fa / (0.28 * ca)) ** (1 / 3)


def drive_k(a, Fa, end):
    """THK/Hiwin series 1/K = 1/Ks + 1/Kn + 1/Kb + 1/Kc (+ the screw's torsion), N/mm, the nut `a` from the BK10.
    Stiff end: Hiwin's root 9.792 and the unbranded nut's Ca 5.8kN (a lower Ca makes Fa/0.28Ca larger: stiffer);
    soft end: the clone root 9.7 and TBI's Ca 8.85kN. The motor's holding stiffness: omitted (no source)."""
    root, ca = (9.792, CA_LO) if end == "stiff" else (ROOT, CA_HI)
    A = math.pi * root**2 / 4
    ks = A * E_SCREW / a
    kc = K_CPL_T * (2 * math.pi / LEAD) ** 2
    jt = math.pi * root**4 / 32
    kt = G_SCREW * jt / (a + SCREW_TIP) * (2 * math.pi / LEAD) ** 2
    parts = dict(screw=ks, nut=kn(Fa, ca), bk10=K_BK, coupler=kc, torsion=kt)
    return 1 / sum(1 / k for k in parts.values()), parts


# ------------------------------------------------------------------------------- a stage: 4 blocks + its drive
def block_set(end, joint_ks=None):
    """A block's springs at a band end: normal k̄ (radial and reverse averaged), lateral, own roll/pitch/yaw.
    Stiff: lateral = reverse = radial (ratio 1.0), pitch on the 45.4 block; soft: ratio 0.5, the 32.4 body.
    `joint_ks`: the plate's four M3 a block at zero preload (spec §2's soft end), in series with the reverse side."""
    ratio, lb = {"stiff": (1.0, L_BLOCK), "soft": (0.5, L_BODY), "research": (0.7, L_BODY)}[end]
    k_rev = ratio * K_RAD
    if joint_ks is not None:
        k_rev = 1 / (1 / k_rev + 1 / (4 * joint_ks))
    kbar = (K_RAD + k_rev) / 2
    k_lat = ratio * K_RAD
    return dict(n=kbar, lat=k_lat, roll=K_RAD * R_ROLL**2, pitch=kbar * lb**2 / 12, yaw=k_lat * lb**2 / 12)


def stage(blocks, t, n, nut, k_drive, at, d, F, ks, k_flange=None):
    """The tip's compliance along d (µm at F) from one stage's plate moving rigidly on its blocks and drive: K = Σ
    Aᵀ·k·A (blocks: normal n, lateral, free along t; own moments), the drive an axial spring along t at the nut
    (`k_flange`: the nut's flange screws in series). Returns {carriages, drive} by strain energy (Clapeyron)."""
    t, n = np.asarray(t, float), np.asarray(n, float)
    l = np.cross(n, t)
    O = np.mean(blocks, axis=0)
    elems = []
    for p in blocks:
        kt = ks["n"] * np.outer(n, n) + ks["lat"] * np.outer(l, l)
        kr = ks["roll"] * np.outer(t, t) + ks["pitch"] * np.outer(l, l) + ks["yaw"] * np.outer(n, n)
        A = np.block([[np.eye(3), -skew(np.subtract(p, O))], [np.zeros((3, 3)), np.eye(3)]])
        elems.append(("carriages", A.T @ np.block([[kt, np.zeros((3, 3))], [np.zeros((3, 3)), kr]]) @ A))
    kd = k_drive if k_flange is None else 1 / (1 / k_drive + 1 / k_flange)
    A = np.block([[np.eye(3), -skew(np.subtract(nut, O))], [np.zeros((3, 3)), np.eye(3)]])
    elems.append(("drive", A.T @ np.block([[kd * np.outer(t, t), np.zeros((3, 3))], [np.zeros((3, 6))[:, :3],
                                                                                         np.zeros((3, 3))]]) @ A))
    K = sum(k for _, k in elems)
    B = lever(np.subtract(at, O))
    q = np.linalg.solve(K, B.T @ (F * np.asarray(d, float)))
    out = {"carriages": 0.0, "drive": 0.0}
    for name, k in elems:
        out[name] += float(q @ k @ q) / F * 1000      # 2·(½qᵀkq)/F, in µm
    # each block's load (N): its normal and lateral spring forces from the plate's motion at the block
    loads = []
    for p in blocks:
        u = q[:3] - skew(np.subtract(p, O)) @ q[3:]
        loads.append((abs(ks["n"] * float(n @ u)), abs(ks["lat"] * float(l @ u))))
    out["_blocks"] = loads
    if k_flange is not None:   # the flange's share of the drive's energy: its compliance's share of the series
        share = (1 / k_flange) / (1 / k_drive + 1 / k_flange)
        out["flange"] = out["drive"] * share
        out["drive"] -= out["flange"]
    return out


# --------------------------------------------------------------------------------- a 2D frame (portal, uprights)
class Frame2D:
    """Euler-Bernoulli beams in a plane (u, w, θ per node), rotational and axial springs between nodes, fixed dofs."""

    def __init__(self):
        self.nodes, self.beams, self.springs = [], [], []

    def node(self, x, z):
        self.nodes.append((float(x), float(z)))
        return len(self.nodes) - 1

    def beam(self, i, j, EA, EI, tag):
        self.beams.append((i, j, EA, EI, tag))

    def spring(self, i, j, k, dof, tag):     # dof 0: along x, 1: along z, 2: rotation
        self.springs.append((i, j, k, dof, tag))

    def solve(self, fixed, loads):
        n = 3 * len(self.nodes)
        K = np.zeros((n, n))
        mats = []
        for i, j, EA, EI, tag in self.beams:
            (x1, z1), (x2, z2) = self.nodes[i], self.nodes[j]
            L = math.hypot(x2 - x1, z2 - z1)
            c, s = (x2 - x1) / L, (z2 - z1) / L
            k = np.zeros((6, 6))
            k[0, 0] = k[3, 3] = EA / L
            k[0, 3] = k[3, 0] = -EA / L
            b = EI / L**3 * np.array([[12, 6 * L, -12, 6 * L], [6 * L, 4 * L * L, -6 * L, 2 * L * L],
                                      [-12, -6 * L, 12, -6 * L], [6 * L, 2 * L * L, -6 * L, 4 * L * L]])
            ix = [1, 2, 4, 5]
            k[np.ix_(ix, ix)] = b
            T = np.zeros((6, 6))
            R = np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]])
            T[:3, :3] = T[3:, 3:] = R
            kg = T.T @ k @ T
            idx = [3 * i, 3 * i + 1, 3 * i + 2, 3 * j, 3 * j + 1, 3 * j + 2]
            K[np.ix_(idx, idx)] += kg
            mats.append((tag, idx, kg))
        for i, j, k, dof, tag in self.springs:
            idx = [3 * i + dof, 3 * j + dof]
            ks = k * np.array([[1.0, -1.0], [-1.0, 1.0]])
            K[np.ix_(idx, idx)] += ks
            mats.append((tag, idx, ks))
        F = np.zeros(n)
        for (node, dof), v in loads.items():
            F[3 * node + dof] += v
        free = [k for k in range(n) if k not in {3 * a + b for a, dofs in fixed.items() for b in dofs}]
        u = np.zeros(n)
        u[free] = np.linalg.solve(K[np.ix_(free, free)], F[free])
        energy = {}
        for tag, idx, km in mats:
            energy[tag] = energy.get(tag, 0.0) + 0.5 * float(u[idx] @ km @ u[idx])
        return u, energy


def portal(xp, zt, F, h_top, base, top, k_axial=None):
    """X's sway: the two uprights (15 x 160, bending about y) to a height h_top, X's beam between them (vertical
    bending), base: rotational spring (None rigid, 0 pinned), top: the beam ends' joint (None rigid), the beam's
    tension side's axial spring k_axial (None rigid). F along x at the tip (xp, zt), hung from the beam at xp.
    Returns the tip's x motion (mm) and the energies."""
    fr = Frame2D()
    EIc, EAc = E_AL * UP_W * UP_T**3 / 12, E_AL * UP_W * UP_T
    EIb, EAb = E_AL * BEAM_I_V, E_AL * 3864.0
    bl, br = fr.node(UP_X[0], 0.0), fr.node(UP_X[1], 0.0)
    gl, gr = fr.node(UP_X[0], 0.0), fr.node(UP_X[1], 0.0)   # grounds for the base springs
    tl, tr = fr.node(UP_X[0], h_top), fr.node(UP_X[1], h_top)
    jl, jr = fr.node(UP_X[0], h_top), fr.node(UP_X[1], h_top)   # the beam's ends (the joint's other side)
    mid = fr.node(xp, h_top)
    tip = fr.node(xp, zt)
    fr.beam(bl, tl, EAc, EIc, "uprights")
    fr.beam(br, tr, EAc, EIc, "uprights")
    fr.beam(jl, mid, EAb, EIb, "beam")
    fr.beam(mid, jr, EAb, EIb, "beam")
    fr.beam(mid, tip, 1e12, 1e15, "rigid")      # Z, X's plate and the rest, hung rigid from the beam
    fixed = {gl: (0, 1, 2), gr: (0, 1, 2)}
    for b, g in ((bl, gl), (br, gr)):
        fr.spring(b, g, 1e15, 0, "rigid")
        fr.spring(b, g, 1e15, 1, "rigid")
        if base is None:
            fr.spring(b, g, 1e15, 2, "rigid")
        elif base > 0:
            fr.spring(b, g, base, 2, "feet")
    for t, j, side in ((tl, jl, 0), (tr, jr, 1)):
        fr.spring(t, j, 1e15, 1, "rigid")
        fr.spring(t, j, (k_axial if (k_axial is not None and side == 0) else 1e15), 0,
                  "joints" if (k_axial is not None and side == 0) else "rigid")
        fr.spring(t, j, 1e15 if top is None else top, 2, "rigid" if top is None else "joints")
    u, energy = fr.solve(fixed, {(tip, 0): F})
    return u[3 * tip], energy


def upright_inplane(zt, F, k_rock):
    """One upright in its own plane (y-z: 160 wide, strong), a cantilever from the base to the beam's axis carrying
    its share P of a y load and the beam end's torque P·(272.5 - zt); the tip hangs from the top. k_rock: the foot's
    rocking spring (None rigid). Returns the tip's y motion per unit share (mm/N)."""
    fr = Frame2D()
    EI = E_AL * UP_T * UP_W**3 / 12
    EA = E_AL * UP_T * UP_W
    b, g = fr.node(0.0, 0.0), fr.node(0.0, 0.0)
    t = fr.node(0.0, BEAM_Z)
    fr.beam(b, t, EA, EI, "uprights")
    if abs(zt - BEAM_Z) < 1e-9:
        tip = t
    else:
        tip = fr.node(0.0, zt)
        fr.beam(t, tip, 1e12, 1e15, "rigid")
    fr.spring(b, g, 1e15, 0, "rigid")
    fr.spring(b, g, 1e15, 1, "rigid")
    fr.spring(b, g, 1e15 if k_rock is None else k_rock, 2, "feet")
    u, e = fr.solve({g: (0, 1, 2)}, {(tip, 0): 1.0})
    return u[3 * tip], e


# ------------------------------------------------------------------------------------------- the plates (FE)
def base_fe(end):
    """The base, 585 x 534 x 12, free; Y's bed holds it (stiff: bonded over its 248 x 500 footprint; soft: only at its
    eight M5); each upright's foot a rigid body (stiff: the upright's 15 x 160 footprint and its brackets' feet;
    soft: the footprint and the brackets' four M5). Returns the 6x6 flexibility of (w0, θx, θy) left, right."""
    p = Plate(-295.0, 290.0, -262.0, 272.0, 12.0, E_AL, NU_AL, 117, 107)
    yb = (-124.0, 124.0, -250.0, 250.2)
    feet = []
    for xc, (xa, xb), (ba, bb), sx in ((UP_X[0], (-250.0, -235.0), (-290.0, -250.0), -276.0),
                                       (UP_X[1], (229.7, 244.7), (244.7, 284.7), 270.7)):
        rects = [(xa, xb, 100.0, 260.0)]
        pts = []
        if end == "stiff":
            rects += [(ba, bb, 100.0, 150.0), (ba, bb, 210.0, 260.0)]
        else:
            pts = [(sx, y) for y in (113.0, 137.0, 223.0, 247.0)]
        feet.append(dict(rects=rects, points=pts, at=(xc, 180.0)))
    if end == "stiff":
        return p.flexibility(patches=[yb], bodies=feet)
    return p.flexibility(points=YB_BOLTS, bodies=feet)


def xplate_fe(end):
    """X's plate, 150 (x) x 245 (z) x 12, in its own (u = x - xp, v = z - 272.5); its four blocks hold it (stiff: each
    block's 27 x 32.4 face; soft: each block's four M3); Z's bed a rigid body on it (stiff: its 140-wide floor over
    the plate's length; soft: its four M5 at ±24, ±112). Returns the 3x3 flexibility of (w0, θu, θv), w along -y."""
    p = Plate(-75.0, 75.0, -122.5, 122.5, 12.0, E_AL, NU_AL, 30, 49)
    blocks = [(sx * 50.0, v - BEAM_Z) for sx in (-1, 1) for v in X_RAIL_Z]
    if end == "stiff":
        # Z's bed's floor (140 wide, over the plate's whole length) bonded to the plate lies over the blocks' faces
        # (u ±50 ± 16): the bed bears on the blocks through the plate's thickness, so the plate's bending is 0
        return np.zeros((3, 3))
    screws = [(u + du, v + dv) for u, v in blocks for du in (-10.0, 10.0) for dv in (-10.0, 10.0)]
    body = dict(points=[(sx * ZB_BOLTS[0], sz * ZB_BOLTS[1]) for sx in (-1, 1) for sz in (-1, 1)], at=(0.0, 0.0))
    return p.flexibility(points=screws, bodies=[body])


def table_fe(end, works):
    """Y's table, 340 x 340 x 12, its four blocks at (±110, ±75) (stiff: each block's face; soft: its four M3), the
    work's load at each of `works` (table coordinates). Returns w per unit load at each (mm/N)."""
    p = Plate(-170.0, 170.0, -170.0, 170.0, 12.0, E_AL, NU_AL, 68, 68)
    blocks = [(sx * Y_RAIL_X, sy * Y_CS / 2) for sx in (-1, 1) for sy in (-1, 1)]
    bodies = [dict(points=[w], at=w, dofs=1) for w in works]
    if end == "stiff":
        pads = [(u - 13.5, u + 13.5, v - 16.2, v + 16.2) for u, v in blocks]
        f = p.flexibility(patches=pads, bodies=bodies)
    else:
        screws = [(u + du, v + dv) for u, v in blocks for du in (-10.0, 10.0) for dv in (-10.0, 10.0)]
        f = p.flexibility(points=screws, bodies=bodies)
    return np.diag(f)


# --------------------------------------------------------------------------------------------- joints (6x6)
def joint_c6(normal, pts, ks, contact=None):
    """A face-to-face screw group's compliance at its centroid, spec §2's soft end (zero preload): the normal held by
    its n screws in tension (k_s each), the two bending rotations Σk_s·z² about the centroid (`contact`: about the
    contact's far edge instead, (half-widths along the plane's two axes)), in-plane rigid. World axes."""
    normal = np.asarray(normal, float)
    a = np.cross(normal, (1.0, 0.0, 0.0) if abs(normal[0]) < 0.9 else (0.0, 1.0, 0.0))
    a /= np.linalg.norm(a)
    b = np.cross(normal, a)
    pts = np.asarray(pts, float)
    pa, pb = pts @ a, pts @ b
    pa, pb = pa - pa.mean(), pb - pb.mean()
    if contact is None:
        ka = ks * np.sum(pb**2)      # rotation about a: the screws' lever along b
        kb = ks * np.sum(pa**2)
    else:
        ha, hb = contact
        ka = min(ks * np.sum((hb + s * pb) ** 2) for s in (1, -1))   # pivot on the far edge, the softer side
        kb = min(ks * np.sum((ha + s * pa) ** 2) for s in (1, -1))
    C = np.zeros((6, 6))
    C[:3, :3] = np.outer(normal, normal) / (ks * len(pts))
    C[3:, 3:] = np.outer(a, a) / ka + np.outer(b, b) / kb
    return C


# --------------------------------------------------------------------------------------------- the budget
DIRS = {"x": np.array([1.0, 0, 0]), "y": np.array([0, 1.0, 0]), "z": np.array([0, 0, 1.0])}
_FE = {}


def fe(name, end, *args):
    key = (name, end, args)
    if key not in _FE:
        _FE[key] = {"base": base_fe, "xplate": xplate_fe}[name](end) if name != "table" else table_fe(end, *args)
    return _FE[key]


def budget(axis, xp, yp, zp, F, stick=STICK, joints="centroid"):
    """{term: (stiff µm, soft µm, model, kind)} for the cut along `axis` at the pose (xp, yp, zp)."""
    d = DIRS[axis]
    zt = TIP_Z0 + zp
    tip = np.array([xp, 0.0, zt])
    work = np.array([xp, 0.0, WORK_Z])
    T = {}
    T["cutter"] = (*cutter(d, F, stick), f"carbide rod {stick:g}mm out of the ERM11 nut, Ø0.8–0.7·D, E 600GPa",
                   "derived (MMC rule)")
    # --- Z: its plate, carriages and drive
    zc = ZC0 + zp
    zblocks = [(xp + sx * Z_RAIL_X, Z_RAIL_Y, zc + sz * Z_CS / 2) for sx in (-1, 1) for sz in (-1, 1)]
    xblocks = [(xp + sx * X_CS / 2, X_RAIL_Y, z) for sx in (-1, 1) for z in X_RAIL_Z]
    yblocks = [(sx * Y_RAIL_X, yp + sy * Y_CS / 2, Y_RAIL_Z) for sx in (-1, 1) for sy in (-1, 1)]
    a_z = Z_BK_Z - (ZC0 + Z_NUT_DZ + zp)
    a_x = X_BK_X - (xp + X_NUT_DX)
    a_y = Y_BK_Y - (yp + Y_NUT_DY)
    res = {}
    for end in ("stiff", "soft"):
        jk = None if end == "stiff" else K_S[0]
        ks = block_set(end, jk)
        fl = None if end == "stiff" else 6 * K_S[0]   # the nut's six M4 at zero preload (the tension side)
        kz, _ = drive_k(a_z, F, end)
        kx, _ = drive_k(a_x, F, end)
        ky, _ = drive_k(a_y, F, end)
        sz = stage(zblocks, (0, 0, 1), (0, 1, 0), (xp, Z_SCREW_Y, ZC0 + Z_NUT_DZ + zp), kz, tip, d, F, ks, fl)
        sx = stage(xblocks, (1, 0, 0), (0, 1, 0), (xp + X_NUT_DX, *X_SCREW), kx, tip, d, F, ks, fl)
        sy = stage(yblocks, (0, 1, 0), (0, 0, 1), (0.0, yp + Y_NUT_DY, Y_SCREW_Z), ky, work, d, F, ks, fl)
        # the carriage joints' share: the same stage with rigid joints, the difference
        if end == "soft":
            ks0 = block_set(end, None)
            for key, blocks, t, n, nut, k, at, s in (
                    ("z", zblocks, (0, 0, 1), (0, 1, 0), (xp, Z_SCREW_Y, ZC0 + Z_NUT_DZ + zp), kz, tip, sz),
                    ("x", xblocks, (1, 0, 0), (0, 1, 0), (xp + X_NUT_DX, *X_SCREW), kx, tip, sx),
                    ("y", yblocks, (0, 1, 0), (0, 0, 1), (0.0, yp + Y_NUT_DY, Y_SCREW_Z), ky, work, sy)):
                s0 = stage(blocks, t, n, nut, k, at, d, F, ks0, fl)
                s["cjoint"] = s["carriages"] - s0["carriages"]
                s["carriages"] = s0["carriages"]
        else:
            for s in (sz, sx, sy):
                s["cjoint"], s["flange"] = 0.0, 0.0
        res[end] = (sz, sx, sy)
    BLOCK_LOADS[(axis, xp, yp, zp, F)] = {who: res["stiff"][i]["_blocks"] for i, who in enumerate("ZXY")}
    for i, (who, name) in enumerate((("Z", "z"), ("X", "x"), ("Y", "y"))):
        lo, hi = res["stiff"][i], res["soft"][i]
        T[f"{who} carriages"] = (lo["carriages"], hi["carriages"], "4 MGN12H Z0 on 2 rails, a rigid plate (63N/µm "
                                 "radial; lateral, reverse 1.0–0.5x; own moments k·L²/12, k·r²)", "sourced + derived")
        a = {"Z": a_z, "X": a_x, "Y": a_y}[who]
        T[f"{who} drive"] = (lo["drive"], hi["drive"], f"SFU1204 nut {a:.0f}mm from its BK10, BK10, slit coupler "
                             "(THK/Hiwin series; motor omitted)", "sourced + derived")
        T[f"{who} carriage joints"] = (0.0, hi["cjoint"], "16 M3 plate to blocks: rigid below decompression; zero "
                                       "preload: 4 x k_s 10kN/mm a block in tension", "unverified (spec §2 soft end)")
        T[f"{who} nut flange"] = (0.0, hi["flange"], "6 M4 nut to boss: rigid / zero preload 6 x k_s", "unverified")
    # --- Z's plate and cradle: the caps 7.5mm inside the block rows, the cradle over both: a beam estimate
    zplate = 0.0
    if axis == "y":
        # caps at ±35 along z about the cradle's centre, blocks at ±42.5: the slab (165 x 12) between them, the
        # couple P = F·lever/70 at 7.5mm from each row: the spindle's tilt from each cap's sag, at the tip
        lev = zc - zt
        P = F * lev / 70.0 + F / 2
        EI = E_AL * 165.0 * 12.0**3 / 12
        a_, b_, L_ = 7.5, 77.5, 85.0
        sag = P * a_**2 * b_**2 / (3 * EI * L_)
        zplate = 2 * sag / 70.0 * lev * 1000
    T["Z plate and cradle"] = (0.3 * zplate, 2.0 * zplate, "slab between the caps (±35) and the block rows (±42.5), "
                               "beam x0.3–x2 (spec §3 band)", "derived (plate band)")
    T["clamp (cradle, caps)"] = (0.0, 0.0, "joint(): rigid, named (spec §1)", "rigid, not priced")
    # --- Z's bed between its blocks and its four M5 on X's plate (Y: its floor pulled off between the screws)
    zbed = 0.0
    if axis == "y":
        EI = E_AL * 1034245.0
        lev = zc - zt
        P = F * lev / Z_CS + F / 2
        zb_lo, zb_hi = BEAM_Z - ZB_BOLTS[1], BEAM_Z + ZB_BOLTS[1]
        w_ = zc + Z_CS / 2 - zb_lo
        L_ = zb_hi - zb_lo
        sag = P * w_**2 * (L_ - w_) ** 2 / (3 * EI * L_)
        zbed = sag / Z_CS * lev * 1000
    if axis == "x":
        # the roll moment F·52 (the Z rails' plane in front of the tip) twists Z's bed between its blocks' centre and
        # its two screw rows (z ±112), J 62.4cm⁴ (section_j.py); the tip 82.5 in front of the bed's axis
        T_ = F * Z_RAIL_Y
        L1, L2 = zc - (BEAM_Z - ZB_BOLTS[1]), (BEAM_Z + ZB_BOLTS[1]) - zc
        zbed = T_ * (L1 * L2 / (L1 + L2)) / (G_AL * 623800.0) * 82.5 * 1000
    T["Z bed"] = (0.0, zbed, "U 140 x 53 between its M5 (z ±112): Y, the pulled block's row a SS beam; X, its "
                  "twist (J 62.4cm⁴); its floor bearing on X's plate: rigid (stiff end)", "derived")
    # --- Z bed to X's plate: four M5 (spec §2)
    p_j = np.array([xp, ZB_FACE_Y, BEAM_Z])
    pts = [(xp + sx * ZB_BOLTS[0], ZB_FACE_Y, BEAM_Z + sz * ZB_BOLTS[1]) for sx in (-1, 1) for sz in (-1, 1)]
    cj = joint_c6((0, 1, 0), pts, K_S[0], (70.0, 125.0) if joints == "edge" else None)
    T["Z bed–X plate joint"] = (0.0, along(cj, tip - p_j, d) * F * 1000, "4 M5 (±24, ±112): rigid below "
                                "decompression; zero preload Σk_s·z², k_s 10kN/mm", "unverified (spec §2 soft end)")
    # --- X's plate (FE): Z's bed a rigid body on it; its blocks hold it
    cx = {}
    for end in ("stiff", "soft"):
        f = fe("xplate", end)
        # plate (u, v, w) = (x, z, -y): w0 along -y, θu about x, θv about z (right-handed: x × z = -y)
        Tm = np.zeros((6, 3))
        Tm[:3, 0] = (0, -1, 0)
        Tm[3:, 1] = (1, 0, 0)
        Tm[3:, 2] = (0, 0, 1)
        C6 = Tm @ f @ Tm.T
        cx[end] = along(C6, tip - np.array([xp, ZB_FACE_Y, BEAM_Z]), d) * F * 1000
    T["X plate"] = (cx["stiff"], cx["soft"], "150 x 245 x 12 on its 4 blocks, Z's bed on it: plate FE (bonded floor "
                    "and pads / its 4 M5 and the blocks' M3)", "derived (FE)")
    # --- X's beam: torsion, bending (y: horizontal; z: vertical), its ends between fixed and pinned
    a_b, b_b = xp - BEAM_X[0], BEAM_X[1] - xp
    tors = [0.0, 0.0]
    if axis in "yz":
        for k, (J, sc) in enumerate(((BEAM_J, SC_Y[0]), (BEAM_J, SC_Y[1]))):
            lev = (BEAM_Z - zt) if axis == "y" else (sc - 0.0)
            tors[k] = F * lev**2 * a_b * b_b / (G_AL * J * BEAM_L) * 1000
    T["X beam torsion"] = (tors[0], tors[1], f"U 120 x 53, J {BEAM_J / 1e4:.1f}cm⁴ (Prandtl FD), ends held against "
                           "twist, no warping credit" + (", shear centre y 180–198.5" if axis == "z" else ""),
                           "derived")
    bend = [0.0, 0.0]
    if axis in "yz":
        I = BEAM_I_H if axis == "y" else BEAM_I_V
        fixed = F * a_b**3 * b_b**3 / (3 * E_AL * I * BEAM_L**3) * 1000
        pinned = F * a_b**2 * b_b**2 / (3 * E_AL * I * BEAM_L) * 1000
        bend = [fixed, pinned]
    if axis == "x":   # the cut's couple about z (F x 165: the beam's centroid behind the tip) turns the beam at xp
        M = F * 165.0
        EI = E_AL * BEAM_I_H
        # pinned ends: θ = M(L² − 3ab)/(3EIL) (Roark); fixed ends: the middle node of two fixed-ended segments
        th_p = M * (BEAM_L**2 - 3 * a_b * b_b) / (3 * EI * BEAM_L)
        Km = EI * np.array([[12 / a_b**3 + 12 / b_b**3, -6 / a_b**2 + 6 / b_b**2],
                            [-6 / a_b**2 + 6 / b_b**2, 4 / a_b + 4 / b_b]])
        th_f = np.linalg.solve(Km, [0.0, M])[1]
        bend = [abs(th_f) * 165.0 * 1000, abs(th_p) * 165.0 * 1000]
    T["X beam bending"] = (bend[0], bend[1], "U 120 x 53 between the uprights, ends fixed to pinned (the beam-end "
                           "joints)", "derived")
    # --- the gantry: uprights, feet, the beam-end joints
    ups, feet, xu = (0.0, 0.0), (0.0, 0.0), (0.0, 0.0)
    if axis == "x":
        k_t = 2 * K_S[0] * ((60 - 46) ** 2 + (60 + 46) ** 2) if joints == "edge" else 4 * K_S[0] * XU_BOLTS[1] ** 2
        s_lo, _ = portal(xp, zt, F, BEAM_BOT, None, None)
        s_hi_r, _ = portal(xp, zt, F, BEAM_Z, None, None)
        s_hi_p, _ = portal(xp, zt, F, BEAM_Z, 0.0, None)
        s_hi, _ = portal(xp, zt, F, BEAM_Z, 0.0, k_t, k_axial=4 * K_S[0])
        ups = (s_lo * 1000, s_hi_r * 1000)
        feet = (0.0, (s_hi_p - s_hi_r) * 1000)
        xu = (0.0, (s_hi - s_hi_p) * 1000)
        # the cut's couple about z (F·165) as a y couple on the uprights (in-plane), with the feet rocking: yaw
        P = F * 165.0 / (UP_X[1] - UP_X[0])
        yaw = []
        for k_rock in (None, ROCK_SOFT):
            dy, _ = upright_inplane(BEAM_Z, 1.0, k_rock)
            yaw.append(2 * P * dy / (UP_X[1] - UP_X[0]) * 165.0 * 1000)
        T["gantry yaw (uprights in plane)"] = (yaw[0], yaw[1], "the cut's couple about z (F x 165) as a y couple on "
                                               "the uprights, the feet rigid / rocking on their angles", "derived")
    elif axis == "y":
        sh = (b_b / BEAM_L, a_b / BEAM_L)
        # each upright carries its share s of the shear and of the beam end's torque: the tip moves Σ s·(s·F·u)
        lo = F * sum(s * s * upright_inplane(zt, 1.0, None)[0] for s in sh)
        hi = F * sum(s * s * upright_inplane(zt, 1.0, ROCK_SOFT)[0] for s in sh)
        ups = (lo * 1000, lo * 1000)
        feet = (0.0, (hi - lo) * 1000)
    elif axis == "z":
        feet = (0.0, F / (4 * K_BRACKET_UP) * 1000)
    T["uprights"] = (*ups, "15 x 160 plates: X's sway about their weak axis (base to the beam's bottom 212.5 / its "
                     "axis 272.5); in their plane for Y", "derived")
    T["feet (foot angles)"] = (*feet, "machined 40 x 45 x 8 angles, 2 M5 a leg: rigid to pinned (X); rocking and "
                               "uplift on the angle's leg (Y, Z: derived, unverified)", "bounded")
    T["beam–upright joints"] = (*xu, "4 M5 each end (y ±10, z ±46): rigid / zero preload Σk_s·z² and the "
                                "tension side's 4k_s", "unverified (spec §2 soft end)")
    # --- the base (FE), Y's bed's joint to it
    base = [0.0, 0.0]
    if axis in "yz":
        sh = np.array([b_b / BEAM_L, a_b / BEAM_L])
        for k, end in enumerate(("stiff", "soft")):
            f = fe("base", end)
            if axis == "y":
                idx = [1, 4]          # θx of each foot
                v = sh * zt           # each foot's Mx per unit F: its share of F·zt
                base[k] = float(v @ f[np.ix_(idx, idx)] @ v) * F * 1000
            else:
                idx = [0, 3]          # w0 of each foot
                base[k] = float(sh @ f[np.ix_(idx, idx)] @ sh) * F * 1000
    T["base"] = (base[0], base[1], "585 x 534 x 12, free: plate FE, Y's bed holding it (bonded footprint / its 8 M5), "
                 "each upright's foot rigid", "derived (FE)")
    p_yb = np.array([0.0, 0.0, 0.0])
    cy = joint_c6((0, 0, 1), [(x, y, 0.0) for x, y in YB_BOLTS], K_S[0],
                  (124.0, 250.0) if joints == "edge" else None)
    T["Y bed–base joint"] = (0.0, along(cy, work - p_yb, d) * F * 1000, "8 M5 (±60, ±120/±215): rigid / zero "
                             "preload Σk_s·z²", "unverified (spec §2 soft end)")
    T["Y bed"] = (0.0, 0.0, "U 248 x 53 lying on the base, bolted at 8 points: rigid (contact)", "rigid, not priced")
    # --- Y's table (FE) under the work's z load
    tb = [0.0, 0.0]
    if axis == "z":
        for k, end in enumerate(("stiff", "soft")):
            w = fe("table", end, ((xp, -yp),))
            tb[k] = float(w[0]) * F * 1000
    T["Y table"] = (tb[0], tb[1], "340 x 340 x 12 on its 4 blocks, the work's load at the tip: plate FE (pads / "
                    "their M3)", "derived (FE)")
    T["spoilboard (MDF)"] = (0.0, 0.0, "12mm MDF on the table, 4 M5: no stiffness data in aicad", "omitted")
    return T


# the feet's rocking (Y), uplift (Z): the angle's horizontal leg a cantilever from its screw (22mm to the vertical
# leg's centreline, 50 wide, 8 thick) in series with its two M5 into the base (k_s 10kN/mm each): derived, unverified
K_ANGLE = 3 * E_AL * (50.0 * 8.0**3 / 12) / 22.0**3
K_BRACKET_UP = 1 / (1 / K_ANGLE + 1 / (2 * K_S[0]))
ROCK_SOFT = K_BRACKET_UP * 135.0**2          # one angle working, 135mm from the upright's far edge (it pivots there)

BLOCK_LOADS = {}
POSES = [(xp, yp, Z_LOW) for xp in (-150.0, 0.0, 150.0) for yp in (-150.0, 0.0, 150.0)]


def totals(T):
    lo = sum(v[0] for v in T.values())
    hi = sum(v[1] for v in T.values())
    return lo, hi


def verdict(lo, hi, allow):
    if lo > allow:
        return "fails even at the stiff end"
    if hi <= allow:
        return "passes even at the soft end"
    return "straddles"


def break_even(lo, hi, allow, F):
    """The spindle's nose (an omitted spring) must be this stiff (N/µm) for the verdict to hold: a pass's soft end, or
    a straddle's stiff end; None when even the stiff end fails."""
    if lo >= allow:
        return None, "none: fails without it"
    if hi < allow:
        return F / (allow - hi), "keeps the soft end's pass"
    return F / (allow - lo), "keeps the stiff end's pass"


def table(T, F, allow, title, top=None):
    lo, hi = totals(T)
    mid = (lo + hi) / 2
    rows = sorted(T.items(), key=lambda kv: -(kv[1][0] + kv[1][1]))
    print(f"\n{title}")
    print(f"  {'term':32s} {'stiff µm':>9s} {'soft µm':>9s} {'share':>6s}  kind: model")
    zero = []
    for n, (name, (a, b, model, kind)) in enumerate(rows):
        a, b = max(a, 0.0), max(b, 0.0)
        if b < 0.005:
            zero.append(name)
            continue
        share = (a + b) / 2 / mid * 100 if mid else 0
        print(f"  {name:32s} {a:9.2f} {b:9.2f} {share:5.1f}%  {kind}: {model}")
    if zero:
        print(f"  {'(nothing along this cut)':32s} {', '.join(zero)}")
    k_lo, k_hi = F / hi, F / lo
    print(f"  {'total':32s} {lo:9.1f} {hi:9.1f}         {k_lo:.3f}–{k_hi:.3f} N/µm; against {allow:g}µm at {F:g}N "
          f"({F / allow:.2f} N/µm): {verdict(lo, hi, allow)}")
    be, why = break_even(lo, hi, allow, F)
    print(f"  spindle nose break-even: {'%.2f N/µm' % be if be else '—'} ({why})")
    dec = deciding(T, allow)
    if dec:
        print("  deciding (each alone across its band, the rest at their middles): " + "; ".join(
            f"{n} {a:.1f}–{b:.1f}µm moves the total {ta:.1f}–{tb:.1f}" for n, a, b, ta, tb in dec))
    return lo, hi


def deciding(T, allow):
    """The terms whose own band, the others at their middles, carries the total across `allow` (spec §4)."""
    mid = {k: (max(v[0], 0) + max(v[1], 0)) / 2 for k, v in T.items()}
    base = sum(mid.values())
    out = []
    for k, (a, b, _, _) in T.items():
        a, b = max(a, 0.0), max(b, 0.0)
        ta, tb = base - mid[k] + a, base - mid[k] + b
        if ta <= allow < tb:
            out.append((k, a, b, ta, tb))
    return sorted(out, key=lambda r: -(r[2] - r[1]))


def play(axis, xp, zp):
    """The dead bands carried to the tip, apart (µm): each loaded axis's nut (THK ≤ 50µm) and the blocks' Z0 0–3µm
    turned through each stage's lever (h/d), summed as worst cases."""
    zt = TIP_Z0 + zp
    zc = ZC0 + zp
    out = []
    if axis == "x":
        out += [("X nut", PLAY_NUT), ("Z blocks (yaw)", PLAY_BLOCK * (zc - zt) / Z_CS + PLAY_BLOCK),
                ("X blocks (yaw)", PLAY_BLOCK * (BEAM_Z - zt) / X_CS + PLAY_BLOCK), ("Y blocks (across)", PLAY_BLOCK)]
    if axis == "y":
        out += [("Y nut", PLAY_NUT), ("Z blocks (pitch)", PLAY_BLOCK * (zc - zt) / Z_CS + PLAY_BLOCK),
                ("X blocks (roll)", PLAY_BLOCK * (BEAM_Z - zt) / 92.0 + PLAY_BLOCK)]
    if axis == "z":
        out += [("Z nut", PLAY_NUT), ("X blocks (roll)", PLAY_BLOCK * (X_RAIL_Y - 0) / 92.0 + PLAY_BLOCK),
                ("Y blocks", PLAY_BLOCK)]
    return out


def grid(axis, F, allow, zp=Z_LOW, **kw):
    out = []
    for xp, yp, _ in POSES:
        lo, hi = totals(budget(axis, xp, yp, zp, F, **kw))
        out.append((xp, yp, lo, hi))
    return out


def joint_closure(F):
    """Each face-to-face screw group's moment at the worst pose and the preload per screw that keeps it closed by
    the spec's M_dec ≈ ΣF_p·b/6 (b the contact's width across the moment's axis): F_p ≥ 6M/(n·b)."""
    rows = []
    zt = TIP_Z0 + Z_LOW
    for axis in "xyz":
        d = DIRS[axis] * F
        for xp in (-150.0, 0.0, 150.0):
            tip = np.array([xp, 0.0, zt])
            work = np.array([xp, 0.0, WORK_Z])
            # Z's bed on X's plate: contact 140 (x) by 245 (z); moments about x (b 245) and z (b 140)
            m = np.cross(tip - np.array([xp, ZB_FACE_Y, BEAM_Z]), d)
            rows.append(("Z bed–X plate (4 M5)", axis, xp, abs(m[0]), 245.0, 4, "x"))
            rows.append(("Z bed–X plate (4 M5)", axis, xp, abs(m[2]), 140.0, 4, "z"))
            # Y's bed on the base: contact 248 (x) by 500 (y); about x (b 500), about y (b 248)
            m = np.cross(work - np.zeros(3), -d)
            rows.append(("Y bed–base (8 M5)", axis, xp, abs(m[0]), 500.0, 8, "x"))
            rows.append(("Y bed–base (8 M5)", axis, xp, abs(m[1]), 248.0, 8, "y"))
        if axis == "x":   # the beam ends: the portal's column-top moment, rigid feet: F/2·h/2 (h 272.5), b 120
            rows.append(("beam–upright (4 M5 an end)", axis, 0.0, F / 2 * BEAM_Z / 2, 120.0, 4, "y"))
            rows.append(("beam–upright, feet pinned", axis, 0.0, F / 2 * BEAM_Z, 120.0, 4, "y"))
    worst = {}
    for name, axis, xp, M, b, n, about in rows:
        key = (name, about)
        need = 6 * M / (n * b)
        if key not in worst or need > worst[key][0]:
            worst[key] = (need, M, axis, b, n)
    return worst


def main():
    show_poses = "--poses" in sys.argv
    print("inputs (read from aicad.parts at run time):")
    print(f"  MGN12H radial Z0 {K_RAD / 1000:g} N/µm (Z1 {K_RAD_Z1 / 1000:g}), C0 {C0:g}N, M0X {M0X / 1000:g}N·m, "
          f"body {L_BODY:g} / block {L_BLOCK:g}mm -> k_roll {K_RAD * R_ROLL**2 / 1e6:.2f} kN·m/rad, k_pitch "
          f"{K_RAD * L_BODY**2 / 12 / 1e6:.1f}–{K_RAD * L_BLOCK**2 / 12 / 1e6:.1f} kN·m/rad")
    print(f"  SFU1204 nut_k {NUT_K / 1000:g} N/µm (TBI K), Ca {CA_LO:g} / {CA_HI:g}N, root {ROOT:g}mm, lead "
          f"{LEAD:g}mm, play {PLAY_NUT:g}µm; BK10 {K_BK / 1000:g} N/µm; {CPL.name} {K_CPL_T / 1000:g} N·m/rad -> "
          f"{K_CPL_T * (2 * math.pi / LEAD) ** 2 / 1000:.0f} N/µm along the screw")
    print(f"  #201 Ø{CUT_D:g}mm, {STICK:g}mm out of the ERM11 (its shank {C3D_201.oal.value - C3D_201.flute_l.value:.2f}"
          f"mm: at most {C3D_201.flute_l.value:.2f}mm out with insert= the whole shank)")
    for Fa in (15.0, 30.0, 50.0, 500.0):
        print(f"  nut (Hiwin M39) at Fa {Fa:g}N: {kn(Fa, CA_LO) / 1000:.1f} (Ca 5.8kN) – {kn(Fa, CA_HI) / 1000:.1f} "
              f"(Ca 8.85kN) N/µm; TBI's K x0.8 (THK's bracket derating) {0.8 * NUT_K / 1000:.0f}")
    for a in (40.0, 128.0, 190.0, 340.0, 357.5):
        k, parts = drive_k(a, 30.0, "soft")
        ks, _ = drive_k(a, 30.0, "stiff")
        print(f"  drive at a {a:g}mm, 30N: {ks / 1000:.1f}–{k / 1000:.1f} N/µm (soft end: "
              + ", ".join(f"{n} {v / 1000:.0f}" for n, v in parts.items()) + ")")
    print(f"  feet: an angle's leg {K_ANGLE / 1000:.0f} N/µm, with its 2 M5 {K_BRACKET_UP / 1000:.1f} N/µm; a foot's "
          f"rocking {ROCK_SOFT / 1e6:.0f} kN·m/rad (derived, unverified)")
    fb = fe("base", "stiff")
    fs = fe("base", "soft")
    print(f"  base (FE): a foot's tilt about y {1 / fb[2, 2] / 1e6:.0f} (bonded) – {1 / fs[2, 2] / 1e6:.0f} (8 M5) "
          f"kN·m/rad, about x {1 / fb[1, 1] / 1e6:.0f} – {1 / fs[1, 1] / 1e6:.0f}; an upright's EI/h (weak axis) "
          f"{E_AL * UP_W * UP_T**3 / 12 / BEAM_Z / 1e6:.1f} kN·m/rad")
    # unit checks against the research's derived numbers (R2 spec §11.1)
    blocks = [(sx * 30.0, 0.0, sz * 25.0) for sx in (-1, 1) for sz in (-1, 1)]
    r = stage(blocks, (0, 0, 1), (0, 1, 0), (0.0, 20.0, 0.0), 1e12, (0.0, 0.0, -145.0), np.array([0, 1.0, 0]), 50.0,
              block_set("research"))
    print(f"  check: 2 x 2 MGN12H Z0 50mm apart, the tip 145mm out, 50N: {r['carriages']:.1f}µm (research: pitch "
          f"6.7µm, plus 50/(4·53.6) = 0.2 in translation)")
    k400, _ = drive_k(400.0, 50.0, "soft")
    print(f"  check: SFU1204 400mm from its BK10 at 50N: {k400 / 1000:.1f} N/µm (research: about 17 with the nut at "
          f"70, 15 with the motor)")
    for ks_, kt_ in ((70.0, 3.3e5), (120.0, 3.3e5)):
        C6 = np.diag([1 / (ks_ * 1000)] * 3 + [1 / (kt_ * 1000)] * 3)    # N/mm, N·mm/rad
        c = along(C6, np.array([0.0, 0.0, 240.0]), np.array([0, 1.0, 0]))
        print(f"  check: the lever (Røsjordet & Hovland), {ks_:g} N/µm and {kt_:.1e} N·m/rad 240mm from the tip: "
              f"{1 / c / 1000:.1f} N/µm (research 2.9–5.4 over its two arms)")
    print(f"  check: item 40x40 (It 1.88cm⁴) 400mm, tool 150mm below, 50N: "
          f"{50 * 150**2 * 400 / (4 * G_AL * 18800) * 1000:.0f}µm (research 230)")
    # the foot angles, derived (no test anchors a machined angle: spec §2 keeps them bounded): each angle's two legs
    # bending at the heel (the base leg 22mm from its screws, the upright's 20mm), in series; two angles a foot; the
    # base plate's tilt under the foot (FE) in series; the portal with that spring at each foot
    k_angle = 1 / (1 / (E_AL * (50 * 8.0**3 / 12) / 22.0) + 1 / (E_AL * (50 * 8.0**3 / 12) / 20.0))
    for label, fbase in (("bonded", fb), ("its 8 M5", fs)):
        kb = 1 / (1 / (2 * k_angle) + fbase[2, 2])
        rho = kb * BEAM_Z / (E_AL * UP_W * UP_T**3 / 12)
        sw, _ = portal(0.0, 89.0, 30.0, BEAM_Z, kb, None)
        print(f"  feet, derived (unverified): two angles {2 * k_angle / 1e6:.1f} kN·m/rad, with the base's tilt "
              f"({label}) {kb / 1e6:.1f} kN·m/rad: S·L/EI {rho:.2f} (EC3: pinned under 0.5); X's sway at x 0 "
              f"{sw * 1000:.1f}µm at 30N (rigid feet {portal(0.0, 89.0, 30.0, BEAM_Z, None, None)[0] * 1000:.1f}, "
              f"pinned {portal(0.0, 89.0, 30.0, BEAM_Z, 0.0, None)[0] * 1000:.1f})")

    for case, F, allow in (("wood", F_WOOD, D_WOOD), ("aluminium", F_AL, D_AL)):
        print(f"\n================ {case}: {F:g}N, {allow:g}µm ({F / allow:.2f} N/µm) ================")
        for axis in "xyz":
            g = grid(axis, F, allow)
            print(f"\n  along {axis}, the 9 poses (Z low): " + "; ".join(
                f"x{xp:+.0f} y{yp:+.0f} {lo:.0f}–{hi:.0f}" for xp, yp, lo, hi in g))
            vs = sorted({verdict(lo, hi, allow) for _, _, lo, hi in g})
            bes = [break_even(lo, hi, allow, F)[0] for _, _, lo, hi in g]
            bes = [b for b in bes if b]
            print(f"    verdicts: {', '.join(vs)}; spindle break-even over the poses: "
                  f"{(f'{min(bes):.2f}–{max(bes):.2f} N/µm') if bes else '—'}")
            xp, yp, lo, hi = max(g, key=lambda r: r[3])
            T = budget(axis, xp, yp, Z_LOW, F)
            table(T, F, allow, f"  budget along {axis} at its worst pose x {xp:+.0f}, y {yp:+.0f}, z {Z_LOW:+.0f} "
                               f"({case}, {F:g}N)")
            pl = play(axis, xp, Z_LOW)
            print("  play, apart: " + ", ".join(f"{n} {v:.1f}" for n, v in pl) + f" µm (sum {sum(v for _, v in pl):.0f})")
            # variants at the same pose
            for label, kw in (("joints closed (a torque stated: rigid below decompression)", dict(joints="closed")),
                              ("joints' soft end about the contact's far edge, not the centroid", dict(joints="edge"))):
                Tv = budget(axis, xp, yp, Z_LOW, F, **kw)
                if kw.get("joints") == "closed":
                    Tv = {k: ((0.0, 0.0, *v[2:]) if "joint" in k or "flange" in k else v) for k, v in Tv.items()}
                a, b = totals(Tv)
                print(f"    variant, {label}: {a:.1f}–{b:.1f}µm, {verdict(a, b, allow)}")
            Tm = budget(axis, xp, yp, 0.0, F)
            a, b = totals(Tm)
            be, why = break_even(a, b, allow, F)
            print(f"    variant, Z mid (z 0, the tip at 129): {a:.1f}–{b:.1f}µm, {verdict(a, b, allow)}; spindle "
                  f"break-even {'%.2f' % be if be else '—'} ({why})")
            if axis in "xy":
                for st in (30.0, C3D_201.flute_l.value):
                    Ts = budget(axis, xp, yp, Z_LOW, F, stick=st)
                    a, b = totals(Ts)
                    Tc = {k: ((0.0, 0.0, *v[2:]) if "joint" in k or "flange" in k else v) for k, v in Ts.items()}
                    ac, bc = totals(Tc)
                    print(f"    variant, the #201 {st:g}mm out: {a:.1f}–{b:.1f}µm, {verdict(a, b, allow)}; with the "
                          f"joints closed {ac:.1f}–{bc:.1f}µm, {verdict(ac, bc, allow)}; deciding: "
                          + ", ".join(n for n, *_ in deciding(Tc, allow)))
            if show_poses:
                for xp_, yp_, lo_, hi_ in g:
                    print(f"    {axis} at x {xp_:+.0f} y {yp_:+.0f}: {lo_:6.1f}–{hi_:6.1f}µm ({verdict(lo_, hi_, allow)})")

    print("\n================ face-to-face joints: the preload that keeps each closed (wood, 30N) ================")
    for (name, about), (need, M, axis, b, n) in joint_closure(F_WOOD).items():
        print(f"  {name:30s} about {about}: {M / 1000:.2f} N·m (cut along {axis}) over b {b:g}mm: closed with "
              f"F_p ≥ {need:.0f}N a screw (M_dec ≈ ΣF_p·b/6)")

    print("\n================ joints' soft ends, two readings of z in Σk·z² (X, worst pose, wood) ================")
    for j in ("centroid", "edge"):
        T = budget("x", -150.0, -150.0, Z_LOW, F_WOOD, joints=j)
        names = ("Z bed–X plate joint", "beam–upright joints", "Y bed–base joint")
        print(f"  about the {'group centroid' if j == 'centroid' else 'contact far edge'}: "
              + ", ".join(f"{n} {float(T[n][1]):.2f}" for n in names) + f"; the three {sum(T[n][1] for n in names):.2f}µm")
    print("  X beam torsion along y at Z low: " + ", ".join(
        f"x {xp:+.0f} {budget('y', xp, 0.0, Z_LOW, F_WOOD)['X beam torsion'][0]:.2f}µm" for xp in (-150.0, 0.0, 150.0)))
    print("\n================ plates: FE against spec §3's band (x0.3–x2 a beam) ================")
    # X's plate: the overhang from the block row (z ±46) to Z's bed's screws (±112) as a 150-wide cantilever, the
    # couple's screw pair force P = F·183.5/224 + F/2 at each end; the bed's tilt = 2·sag/224, at the tip ·183.5
    P = F_WOOD * (BEAM_Z - 89.0) / 224.0 + F_WOOD / 2
    I = 150.0 * 12.0**3 / 12
    sag = P * 66.0**3 / (3 * E_AL * I)
    beam = 2 * sag / 224.0 * 183.5 * 1000
    T = budget("y", 0.0, 0.0, Z_LOW, F_WOOD)
    print(f"  X's plate (Y cut, x 0): beam (66mm overhangs, 150 wide) {beam:.2f}µm -> band {0.3 * beam:.2f}–"
          f"{2 * beam:.2f}; FE {T['X plate'][0]:.2f} (floor bonded) – {T['X plate'][1]:.2f} (its 4 M5 only)")
    print("  the base: no beam reading (today's slicer: 'not a beam (L/d 1.1, under 2)': holds_solver's spec run);"
          " FE above")

    print("\n================ the spec's hand table, re-priced (wood, 30N, Z low, worst poses) ================")
    rows = {"x": ("cutter", "uprights", "feet (foot angles)", "X carriages", "Z carriages", "X drive"),
            "y": ("cutter", "uprights", "X beam torsion", "X carriages", "Z carriages", "Y drive")}
    for axis, names in rows.items():
        g = grid(axis, F_WOOD, D_WOOD)
        xp, yp, lo, hi = max(g, key=lambda r: r[3])
        T = budget(axis, xp, yp, Z_LOW, F_WOOD)
        a = sum(max(T[n][0], 0) for n in names)
        b = sum(max(T[n][1], 0) for n in names)
        rest = sorted(((k, v[1]) for k, v in T.items() if k not in names and v[1] > 0.05), key=lambda kv: -kv[1])
        be, why = break_even(a, b, D_WOOD, F_WOOD)
        print(f"  {axis}: the spec's rows ({', '.join(names)}) {a:.1f}–{b:.1f}µm, {verdict(a, b, D_WOOD)}; spindle "
              f"break-even {'%.1f N/µm' % be if be else '—'} ({why}); the rows it left out add up to "
              f"{sum(v for _, v in rest):.1f}µm at the soft end: " + ", ".join(f"{k} {v:.2f}" for k, v in rest))
    print("\n================ carriage blocks' loads (wood, 30N, Z low, stiff end), against THK's 2.8·P0 ================")
    p0 = 0.02 * MGN12H.c.value
    worst = {}
    for axis in "xyz":
        for xp, yp, zp in POSES:
            budget(axis, xp, yp, zp, F_WOOD)
            for who, loads in BLOCK_LOADS[(axis, xp, yp, zp, F_WOOD)].items():
                m = max(max(a, b) for a, b in loads)
                if m > worst.get(who, (0,))[0]:
                    worst[who] = (m, axis, xp, yp)
    for who, (m, axis, xp, yp) in worst.items():
        print(f"  {who}'s blocks: at most {m:.0f}N on one block (cut along {axis}, x {xp:+.0f}, y {yp:+.0f}); Z1's P0 "
              f"0.02·C = {p0:.0f}N, 2.8·P0 = {2.8 * p0:.0f}N (THK); Z0 is 'reduced play to very light preload' (HIWIN)")
    print("\n================ after the stickout fix: the #201 30mm out, joints closed (wood, 30N) ================")
    for axis in "xyz":
        g = []
        for xp, yp, zp in POSES:
            T = budget(axis, xp, yp, zp, F_WOOD, stick=30.0)
            T = {k: ((0.0, 0.0, *v[2:]) if "joint" in k or "flange" in k else v) for k, v in T.items()}
            g.append((*totals(T), xp, yp))
        lo = max(r[0] for r in g)
        hi = max(r[1] for r in g)
        be = min(b for b in (break_even(r[0], r[1], D_WOOD, F_WOOD)[0] for r in g) if b) if any(
            break_even(r[0], r[1], D_WOOD, F_WOOD)[0] for r in g) else None
        bes = [break_even(r[0], r[1], D_WOOD, F_WOOD)[0] for r in g]
        print(f"  along {axis}: worst {lo:.1f}–{hi:.1f}µm over the 9 poses, "
              f"{', '.join(sorted({verdict(r[0], r[1], D_WOOD) for r in g}))}; spindle break-even up to "
              f"{max(b for b in bes if b):.2f} N/µm")
    print("\n================ spec §9's expectations (wood, 30N, 0.1mm, 9 poses, Z low) ================")
    for axis, want in (("x", "straddles on the cutter and the feet"),
                       ("y", "passes conditionally on the spindle's break-even")):
        g = grid(axis, F_WOOD, D_WOOD)
        xp, yp, lo, hi = max(g, key=lambda r: r[3])
        T = budget(axis, xp, yp, Z_LOW, F_WOOD)
        print(f"  {axis}: spec expects '{want}'; measured: {verdict(lo, hi, D_WOOD)} at its worst pose "
              f"(x {xp:+.0f}, y {yp:+.0f}: {lo:.1f}–{hi:.1f}µm); deciding: "
              + ", ".join(n for n, *_ in deciding(T, D_WOOD)))


if __name__ == "__main__":
    main()
