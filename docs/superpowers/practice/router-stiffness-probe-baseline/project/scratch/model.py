"""The router's tip-to-workpiece compliance, my own model (aicad has no tip-deflection check at this commit).

Machine axes as aicad builds the router: x right, y back (the table moves +y under a fixed tip), z up, the base's top at
z = 0. The loop closed by the cut: the cutter's tip -> spindle and Z plate (rigid) -> Z carriages -> X plate and Z bed
(rigid) -> X carriages -> the X beam -> two uprights -> foot brackets -> the base plate (a grillage) -> the Y bed bolts
-> the Y bed (rigid) -> Y carriages -> the table (rigid) -> the workpiece at the tip. The cut puts +F on the tip and -F on
the table where the tip is, so the loop is self-equilibrated; the answer is the tip's displacement relative to the
workpiece. Numbers: N, mm. Every stiffness is labelled with where it comes from.
"""
import numpy as np
from fe import FE

E_AL, G_AL = 69e3, 26e3          # 6061: aicad help materials (E 69GPa); G = E / 2(1 + 0.33)
E_ST = 200e3                     # steel (bolts, screw): aicad help materials
E_WC = 600e3                     # carbide: aicad help materials (typical)

DEFAULT = dict(
    t_up=15.0,            # uprights' thickness (x)
    w_up=160.0,           # uprights' width (y)
    t_base=12.0,          # base plate
    br_t=8.0,             # foot bracket plate thickness
    br_w=50.0,
    carriage_k=63e3,      # MGN12H Z0 radial rigidity, N/mm (aicad catalog mgn12h: 63 N/um); lateral taken equal (HIWIN)
    carriage_pts=10.0,    # half the 20 x 20 mounting pattern: the block's own moment stiffness from its pattern
    nut_k=255e3,          # SFU1204 nut (aicad catalog sfu1204: 255 N/um)
    bk_k=65e3,            # BK10 axial rigidity (aicad catalog bk10: 65 N/um)
    screw_d=9.7,          # root diameter (aicad catalog sfu1204)
    stick=45.5, flute_l=19.05, cutter_d=6.35, flute_eq=0.8,   # C3D_201 in the ERM11; flutes as 0.8 D (aicad help cutting)
    joints="bolt",        # "bolt": bolted joints at the bolts' own stiffness; "rigid": clamped faces
    bolt_k=1.4e5,         # an M5 steel screw in an aluminium tap/clamp, E A / L with L about 20mm
    beam_section=None,    # override the X beam's (A, Iy_zdisp, Iz_ydisp, J)
    base_pitch_x=21, base_pitch_y=20,
    base_x=(-295.0, 290.0),   # the as-received base; the R2 design is (-300, 295)
    bk_x=185.0,           # the X BK10's centre along x (R2: 190)
    cutter_E=E_WC,
    spindle_k=None,       # radial stiffness of the spindle's shaft at the nut (N/mm); None: rigid (unpublished)
    z_cant=None,
    ztie=0.0,
)


def rect_J(a, b):
    """St Venant torsion constant of a rectangle a x b (a >= b)."""
    if a < b:
        a, b = b, a
    return a * b ** 3 * (1 / 3 - 0.21 * (b / a) * (1 - b ** 4 / (12 * a ** 4)))


def x_beam_section(rib_h=39.0, floor_t=14.0, rail_y=46.0, rib_w=28.0):
    """The X bed: a floor and two ribs, a U open toward the plate (y 134 is the rails' plane, the floor at 173..187).
    Coordinates (y, z); returns centroid y, A, I about z-axis through the centroid (bending in y), I about y (bending in z), J."""
    y_rail = 134.0
    rects = []   # (y0, y1, z0, z1)
    width = 2 * (rail_y + rib_w / 2)
    rects.append((y_rail + rib_h, y_rail + rib_h + floor_t, -width / 2, width / 2))
    for s in (-1, 1):
        rects.append((y_rail, y_rail + rib_h, s * rail_y - rib_w / 2, s * rail_y + rib_w / 2))
    A = sum((y1 - y0) * (z1 - z0) for y0, y1, z0, z1 in rects)
    yc = sum((y1 - y0) * (z1 - z0) * (y0 + y1) / 2 for y0, y1, z0, z1 in rects) / A
    Iy_bend = 0.0   # bending in y: sum of (b h^3/12 + A d^2) with h along y
    Iz_bend = 0.0   # bending in z
    for y0, y1, z0, z1 in rects:
        h, b = y1 - y0, z1 - z0
        d = (y0 + y1) / 2 - yc
        Iy_bend += b * h ** 3 / 12 + b * h * d * d
        Iz_bend += h * b ** 3 / 12
    J = sum(rect_J(y1 - y0, z1 - z0) for y0, y1, z0, z1 in rects)
    return yc, A, Iy_bend, Iz_bend, J


def build(xp=0.0, yp=0.0, zp=0.0, force=(1.0, 0.0, 0.0), p=None):
    P = dict(DEFAULT)
    if p:
        P.update(p)
    fe = FE()
    rigid = P["joints"] == "rigid"
    BIG = 1e8
    bolt_k = BIG if rigid else P["bolt_k"]

    # ------------------------------------------------------------------ base plate: a grillage at its mid-plane
    fe.tag = "base"
    x0, x1, y0, y1 = P["base_x"][0], P["base_x"][1], -272.0, 272.0
    nx, ny = P["base_pitch_x"], P["base_pitch_y"]
    xs = np.linspace(x0, x1, nx)
    ys = np.linspace(y0, y1, ny)
    t = P["t_base"]
    zmid = -t / 2
    for i, x in enumerate(xs):
        for j, y in enumerate(ys):
            fe.node(f"b{i}_{j}", (x, y, zmid))
    sx, sy = xs[1] - xs[0], ys[1] - ys[0]
    for i in range(nx):
        for j in range(ny):
            a = fe.n(f"b{i}_{j}")
            if i + 1 < nx:   # along x: strip sy wide
                b = fe.n(f"b{i + 1}_{j}")
                w = sy if 0 < j < ny - 1 else sy / 2
                fe.beam(a, b, E_AL, G_AL, w * t, w * t ** 3 / 12, t * w ** 3 / 12, w * t ** 3 / 6, (0, 0, 1))
            if j + 1 < ny:
                b = fe.n(f"b{i}_{j + 1}")
                w = sx if 0 < i < nx - 1 else sx / 2
                fe.beam(a, b, E_AL, G_AL, w * t, w * t ** 3 / 12, t * w ** 3 / 12, w * t ** 3 / 6, (0, 0, 1))

    def on_base(pt):
        """Bilinear attachment of a point (x, y, z) to the grillage's four nodes."""
        x, y, z = pt
        fx = (x - x0) / sx
        fy = (y - y0) / sy
        i = int(np.clip(np.floor(fx), 0, nx - 2))
        j = int(np.clip(np.floor(fy), 0, ny - 2))
        tx, ty = np.clip(fx - i, 0, 1), np.clip(fy - j, 0, 1)
        out = {}
        for (di, dj, w) in ((0, 0, (1 - tx) * (1 - ty)), (1, 0, tx * (1 - ty)), (0, 1, (1 - tx) * ty), (1, 1, tx * ty)):
            if w == 0:
                continue
            out = fe.add(out, fe.attach(fe.n(f"b{i + di}_{j + dj}"), pt, w))
        return out

    # feet (five Newport M-SA2-FT-70: vertical, the rubber's stiffness unpublished, taken stiff; net load is zero)
    fe.tag = "feet"
    for fx_, fy_ in [(-270, -240), (266, -240), (-270, 250), (0, 250), (266, 250)]:
        fe.ground(on_base((fx_, fy_, zmid)), (0, 0, 1e5))
    for key in ("b0_0", "b20_0", "b0_19"):
        fe.ground(fe.attach(fe.n(key), fe.pos[fe.n(key)]), (1.0, 1.0, 0))

    # ------------------------------------------------------------------ Y: bed (rigid) on the base, table, carriages
    fe.tag = "ybolt"
    YB = fe.node("YB", (0, 0, 33.5))
    for sxn in (-1, 1):
        for yb in (-215, -120, 120, 215):
            pt = (sxn * 60.0, float(yb), 0.0)
            fe.spring(fe.attach(YB, pt), on_base(pt), (BIG, BIG, bolt_k))
    TB = fe.node("TB", (0, yp, 47.0))
    fe.tag = "ycar"
    kc, d = P["carriage_k"], P["carriage_pts"]
    for sxn in (-1, 1):
        for sy_ in (-1, 1):
            c = np.array([sxn * 110.0, yp + sy_ * 75.0, 61.0])
            for da in (-d, d):
                for dl in (-d, d):
                    pt = c + np.array([dl, da, 0.0])
                    fe.spring(fe.attach(TB, pt), fe.attach(YB, pt), (kc / 4, 0, kc / 4))   # x lateral, z radial
    # Y nut -> screw -> BK10 on the bed
    fe.tag = "ynut"
    L = 202.5 - (yp - 5.0) - 20.0
    L = max(L, 25.0)
    ks = E_ST * np.pi / 4 * P["screw_d"] ** 2 / L
    k_ax = 1 / (1 / P["nut_k"] + 1 / ks + 1 / P["bk_k"])
    fe.spring(fe.attach(TB, (0, yp - 5.0, 36.0)), fe.attach(YB, (0, yp - 5.0, 36.0)), (0, k_ax, 0))

    # ------------------------------------------------------------------ uprights (beams along z) and brackets
    zst = [0.0, 24.0, 60.0, 120.0, 180.0, 240.0, 272.5]
    up_nodes = {}
    for name, xu in (("L", -235.0 - P["t_up"] / 2), ("R", 229.7 + P["t_up"] / 2)):
        fe.tag = "upright"
        tu, wu = P["t_up"], P["w_up"]
        A = tu * wu
        I_weak = wu * tu ** 3 / 12          # bending in x
        I_strong = tu * wu ** 3 / 12        # bending in y
        J = rect_J(wu, tu)
        ids = []
        for z in zst:
            ids.append(fe.node(f"U{name}{z}", (xu, 180.0, z)))
        up_nodes[name] = ids
        for a, b in zip(ids[:-1], ids[1:]):
            fe.beam(a, b, E_AL, G_AL, A, I_weak, I_strong, J, (1, 0, 0))   # local z = global x
        # foot: contact springs under the upright and the shear into the base
        fe.tag = "ufoot"
        for yi in np.linspace(105.0, 255.0, 7):
            pt = (xu, float(yi), 0.0)
            # offset arm from the upright's node (xu,180,0)
            fe.spring(fe.attach(ids[0], pt), on_base(pt), (BIG / 7, BIG / 7, 2e6))
        # brackets
        s = -1.0 if name == "L" else 1.0
        for yb in (125.0, 235.0):
            fe.tag = "bracket"
            bt, bw = P["br_t"], P["br_w"]
            xa = xu + s * (tu / 2 + bt / 2)
            A_ = fe.node(f"A{name}{yb}", (xa, yb, 24.0))
            C_ = fe.node(f"K{name}{yb}", (xa, yb, bt / 2))
            D_ = fe.node(f"D{name}{yb}", (xu + s * (tu / 2 + 26.0), yb, bt / 2))
            Iy = bw * bt ** 3 / 12
            Iz = bt * bw ** 3 / 12
            Jb = rect_J(bw, bt)
            fe.beam(A_, C_, E_AL, G_AL, bw * bt, Iy, Iz, Jb, (s, 0, 0))
            fe.beam(C_, D_, E_AL, G_AL, bw * bt, Iy, Iz, Jb, (0, 0, 1))
            # A clamped to the upright's face at z 24 (two M5 and the flat contact)
            un = ids[1]
            fe.spring(fe.attach(A_, (xa, yb, 24.0)), fe.attach(un, (xa, yb, 24.0)), (BIG, BIG, BIG))
            fe.rot_spring(A_, un, (BIG * 1e3, BIG * 1e3, BIG * 1e3))
            # D: the two down M5 into the base's taps (26mm out of the upright's face)
            ptD = (xu + s * (tu / 2 + 26.0), yb, 0.0)
            fe.spring(fe.attach(D_, (ptD[0], yb, bt / 2)), on_base((ptD[0], yb, 0.0)), (BIG, BIG, 2 * bolt_k))

    # ------------------------------------------------------------------ X beam (a U channel, beam along x)
    fe.tag = "xbeam"
    if P["beam_section"] is None:
        yc, A, Iy_b, Iz_b, J = x_beam_section()
    else:
        yc, A, Iy_b, Iz_b, J = P["beam_section"]
    xcs = []
    for sg in (-1, 1):
        for dsg in (-1, 1):
            xcs.append(xp + sg * 50.0 + dsg * d)
    stations = {float(round(v, 3)) for v in np.linspace(-235.0, 229.7, 17)} | {float(P["bk_x"]), float(round(xp - 5.0, 3))} | {float(round(v, 3)) for v in xcs}
    stations = sorted(stations)
    stations = [x for x in stations if -235.0 <= x <= 229.7]
    bn = [fe.node(f"X{i}", (x, yc, 272.5)) for i, x in enumerate(stations)]
    xpos = dict(zip(stations, bn))
    for a, b in zip(bn[:-1], bn[1:]):
        # local z = global z: Iy_param bends in z (I about the y axis = sum h b^3/12 with b along z): Iz_b ; Iz_param bends in y: Iy_b
        fe.beam(a, b, E_AL, G_AL, A, Iz_b, Iy_b, J, (0, 0, 1))
    # end joints to the uprights (4 M5 in a 92 x 20 pattern at the beam end)
    fe.tag = "xjoint"
    kb = bolt_k
    # rotation about x (torsion: the bolts in shear, 1e5 N/mm each), about y (bending in z: the bolts 46mm out of the
    # axis, in tension), about z (bending in y: the two columns 10mm from the pattern's middle)
    Kj = (1e12, 1e12, 1e12) if rigid else (4 * 1e5 * (46 ** 2 + 10 ** 2), 4 * kb * 46 ** 2, 4 * kb * 10 ** 2)
    for name, xend, xu in (("L", -235.0, -235.0 - P["t_up"] / 2), ("R", 229.7, 229.7 + P["t_up"] / 2)):
        bnode = xpos[xend]
        un = up_nodes[name][-1]
        pt = fe.pos[bnode].copy()
        fe.spring(fe.attach(bnode, pt), fe.attach(un, pt), (BIG, BIG, BIG))
        fe.rot_spring(bnode, un, Kj)

    # ------------------------------------------------------------------ X plate + Z bed (rigid), X carriages
    XB = fe.node("XB", (xp, 120.0, 272.5))
    fe.tag = "xcar"

    def beam_pt(x, y, z):
        """The X beam's attachment at (x, y, z), x one of its stations."""
        return fe.attach(xpos[float(round(x, 3))], (x, y, z))

    for sg in (-1, 1):
        for zc in (226.5, 318.5):
            for da in (-d, d):
                for dl in (-d, d):
                    x = xp + sg * 50.0 + da
                    pt = (x, 126.0, zc + dl)
                    # radial y, lateral z; the axial x free
                    fe.spring(fe.attach(XB, pt), beam_pt(round(x, 3), 126.0, zc + dl), (0, kc / 4, kc / 4))
    # X nut -> screw -> BK10 (x 185 on the beam)
    fe.tag = "xnut"
    L = P["bk_x"] - (xp - 5.0) - 20.0
    L = max(L, 25.0)
    ks = E_ST * np.pi / 4 * P["screw_d"] ** 2 / L
    k_ax = 1 / (1 / P["nut_k"] + 1 / ks + 1 / P["bk_k"])
    fe.spring(fe.attach(XB, (xp - 5.0, 151.0, 272.5)), beam_pt(round(xp - 5.0, 3), 151.0, 272.5), (k_ax, 0, 0))

    # ------------------------------------------------------------------ Z plate + spindle (rigid), Z carriages, Z nut
    ZN = (xp, 0.0, 174.5 + zp)
    ZP = fe.node("ZP", ZN)
    fe.tag = "zcar"
    for sg in (-1, 1):
        for zc in (230.0 + zp, 315.0 + zp):
            for da in (-d, d):
                for dl in (-d, d):
                    pt = (xp + sg * 56.0 + dl, 48.0, zc + da)
                    fe.spring(fe.attach(ZP, pt), fe.attach(XB, pt), (kc / 4, kc / 4, 0))
    fe.tag = "znut"
    L = 355.5 - (267.5 + zp) - 20.0
    L = max(L, 25.0)
    ks = E_ST * np.pi / 4 * P["screw_d"] ** 2 / L
    k_ax = 1 / (1 / P["nut_k"] + 1 / ks + 1 / P["bk_k"])
    fe.spring(fe.attach(ZP, (xp, 73.0, 267.5 + zp)), fe.attach(XB, (xp, 73.0, 267.5 + zp)), (0, 0, k_ax))

    # ------------------------------------------------------------------ the cutter (two beams)
    fe.tag = "cutter"
    tipz = 129.0 + zp
    T = fe.node("T", (xp, 0.0, tipz))
    M = fe.node("M", (xp, 0.0, tipz + P["flute_l"]))
    Dd = P["cutter_d"]
    de = P["flute_eq"] * Dd
    def circ(dd):
        return np.pi / 4 * dd ** 2, np.pi / 64 * dd ** 4, np.pi / 32 * dd ** 4
    A1, I1, J1 = circ(de)
    A2, I2, J2 = circ(Dd)
    Gc = P["cutter_E"] / 2.6
    # the stickout is measured from the nut: tip at -stick; the flute length from the tip
    stick = P["stick"]
    top = fe.node("Ctop", (xp, 0.0, tipz + stick))   # == the nut face; tied to ZP below
    fe.beam(T, M, P["cutter_E"], Gc, A1, I1, I1, J1, (1, 0, 0))
    fe.beam(M, top, P["cutter_E"], Gc, A2, I2, I2, J2, (1, 0, 0))
    if P["spindle_k"]:
        # the spindle's shaft and bearings at the nut face: a lateral spring k and its angular stiffness from two
        # bearings 60mm apart (k x 30mm^2): unpublished for the DC52, a labelled assumption
        ks_ = P["spindle_k"]
        fe.tag = "spindle"
        fe.spring(fe.attach(top, fe.pos[top]), fe.attach(ZP, fe.pos[top]), (ks_, ks_, BIG))
        fe.rot_spring(top, ZP, (BIG * 1e3, ks_ * 900.0, ks_ * 900.0))
    else:
        fe.spring(fe.attach(top, fe.pos[top]), fe.attach(ZP, fe.pos[top]), (BIG, BIG, BIG))
        fe.rot_spring(top, ZP, (BIG * 1e3,) * 3)

    # ------------------------------------------------------------------ load: +F on the tip, -F on the workpiece
    F = np.array(force, float)
    fe.force(T, (xp, 0.0, tipz), F)
    fe.force(TB, (xp, 0.0, tipz), -F)
    fe.solve()
    uT = fe.displacement(fe.attach(T, (xp, 0.0, tipz)))
    uW = fe.displacement(fe.attach(TB, (xp, 0.0, tipz)))
    return fe, uT - uW


def compliance(xp=0.0, yp=0.0, zp=0.0, p=None):
    """3 x 3 compliance (um per N) of the tip against the workpiece; and the energy shares of the x, y, z loads."""
    C = np.zeros((3, 3))
    shares = {}
    for k in range(3):
        f = np.zeros(3)
        f[k] = 1.0
        fe, d = build(xp, yp, zp, f, p)
        C[:, k] = d * 1000.0
        en = fe.energy_by_tag()
        tot = sum(en.values())
        shares[k] = {t: v / tot for t, v in en.items()}
    return C, shares


if __name__ == "__main__":
    import sys
    yc, A, Iy_b, Iz_b, J = x_beam_section()
    print(f"X beam section: centroid y {yc:.1f}, A {A:.0f}, I(bend in y) {Iy_b:.3e}, I(bend in z) {Iz_b:.3e}, J {J:.3e}")
    C, sh = compliance(0, 0, -40)
    np.set_printoptions(precision=3, suppress=True)
    print("compliance um/N at the centre, Z lowest\n", C)
    for k, nm in enumerate("xyz"):
        print(nm, {t: round(v, 3) for t, v in sorted(sh[k].items(), key=lambda kv: -kv[1]) if v > 0.005})


# the machine as R2 leaves it (parts/router.py): the 2in stub, 20mm uprights, a 16mm base, the X BK10 5mm out
R2 = dict(stick=32.8, flute_l=12.7, t_up=20.0, t_base=16.0, base_x=(-300.0, 295.0), bk_x=190.0)
