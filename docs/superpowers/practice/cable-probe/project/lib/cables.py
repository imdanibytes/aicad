"""The router's cables, as data and arithmetic: pure Python (no aicad import), because aicad has no cable model.

Everything here is mine, not aicad's: aicad gives the machine's geometry (read with `aicad measure`: the places below
that say "measured" were read off the built router, mid-travel, x_pos = y_pos = z_pos = 0) and the drag chains'
catalogue data; the cable types, the bend rules, the fill rule, the allowances, and the route lengths are computed here.

World frame = the router's frame (the base's top at z = 0, the spindle's axis at x = y = 0, +y to the back, the board
at the front left). A route is a list of 3D points; the cable is rounded at each corner by its static bend radius.

Run `python3 lib/cables.py` for the cut list and the checks.
"""
import math
from dataclasses import dataclass

# ---------------------------------------------------------------------------------------------------------------
# cable types. ALL sizes are ASSUMED typical values for the class (igus chainflex / Lapp OELFLEX FD style flex-rated
# PUR cables, from memory): replace each with the datasheet of the cable actually bought.
# ---------------------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class CableType:
    name: str
    conductors: int
    section: float          # mm2 per conductor
    awg: str
    shielded: bool
    flex: bool              # rated for continuous flexing in a chain
    d: float                # outer diameter, mm (ASSUMED typical)
    r_moving_x_d: float = 7.5    # min bend radius in a chain, x d (ASSUMED: PUR flex-rated class)
    r_static_x_d: float = 5.0    # min bend radius fixed, x d (ASSUMED)

    @property
    def r_moving(self):
        return self.r_moving_x_d * self.d

    @property
    def r_static(self):
        return self.r_static_x_d * self.d


MOTOR = CableType("4 x 0.34 mm2 shielded PUR flex", 4, 0.34, "AWG22", True, True, 5.6)
SPINDLE = CableType("2 x 1.0 mm2 shielded PUR flex", 2, 1.0, "AWG17", True, True, 6.3)
LIMIT = CableType("2 x 0.25 mm2 shielded PUR flex", 2, 0.25, "AWG24", True, True, 3.8)

# ---------------------------------------------------------------------------------------------------------------
# the chains (aicad catalog: aicad catalog IGUS_08_20_R48; whole links, L = S/2 + K, rounded up to the pitch)
# ---------------------------------------------------------------------------------------------------------------
PITCH = 20.0


def chain_length(stroke, k):
    return math.ceil((stroke / 2 + k) / PITCH - 1e-9) * PITCH


X_CHAIN = dict(name="IGUS_08_20_R48", r=48.0, inner_w=20.0, inner_h=15.0, k=195.0, stroke=300.0)
X_CHAIN["length"] = chain_length(X_CHAIN["stroke"], X_CHAIN["k"])          # 360 mm (aicad's drawn chain agrees)
Z_CHAIN = dict(name="IGUS_08_10_R48", r=48.0, inner_w=10.0, inner_h=15.0, k=195.0, stroke=80.0)
Z_CHAIN["length"] = chain_length(Z_CHAIN["stroke"], Z_CHAIN["k"])          # 240 mm

# ---------------------------------------------------------------------------------------------------------------
# allowances (ASSUMED)
# ---------------------------------------------------------------------------------------------------------------
END_ALLOWANCE = 20.0       # mm per end: 10 stripped + 10 of service slack at a plug or ferrule end
STATIC_SLACK = 0.05        # a fraction of the fixed route: clips, bundle, hand routing
MOVING_SLACK = 0.03        # on the fixed and moving tails (the chain's length itself is exact)
ROUND_TO = 10.0            # cut lengths are rounded up to 10 mm


def v(a, b):
    return tuple(y - x for x, y in zip(a, b))


def norm(a):
    return math.sqrt(sum(c * c for c in a))


def route_length(points, r):
    """Length of the polyline `points` with each corner rounded by an arc of radius r (tangent to both legs).
    Returns (length, problems): a problem is a corner whose trim does not fit on its legs."""
    legs = [norm(v(a, b)) for a, b in zip(points, points[1:])]
    total = sum(legs)
    trims = [0.0] * len(points)
    problems = []
    for i in range(1, len(points) - 1):
        u1, u2 = v(points[i - 1], points[i]), v(points[i], points[i + 1])
        c = sum(a * b for a, b in zip(u1, u2)) / (norm(u1) * norm(u2))
        theta = math.acos(max(-1.0, min(1.0, c)))              # the turning angle
        if theta < 1e-6:
            continue
        t = r * math.tan(theta / 2)
        trims[i] = t
        total += r * theta - 2 * t
    for k, leg in enumerate(legs):
        need = trims[k] + trims[k + 1]
        if need > leg + 1e-6:
            problems.append(f"leg {k}->{k+1} is {leg:.0f} mm, its corners need {need:.0f} mm at r={r:.0f}")
    return total, problems


def straight_length(points):
    return sum(norm(v(a, b)) for a, b in zip(points, points[1:]))


# ---------------------------------------------------------------------------------------------------------------
# places (world, mm, mid-travel). "measured" = aicad measure parts/router.py ...; "chosen" = my placement (not in aicad
# until parts/router.py places it); "assumed" = a guess about a part aicad does not know (a connector's place).
# ---------------------------------------------------------------------------------------------------------------
Y_MOTOR_CONN = (32.81, 312.70, 36.0)      # measured: router.y.motor.connector.center
X_MOTOR_CONN = (295.20, 151.0, 239.69)    # measured: router.x.motor.connector.center
Z_MOTOR_CONN = (32.81, 73.0, 465.70)      # measured at x_pos = 0 (moves with X: + x_pos)
CHAIN_F = (0.0, 160.5, 342.15)            # measured: router.x.chain.fixed.center (lower run's centre line)
CHAIN_M_Z = 438.15                        # measured: router.x.chain.moving.center z = 342.15 + 2R (R48); x = x_pos
BOARD_REAR_Y = -45.0                      # measured: router.board.bbox y -145..-45 (x -275..-200, z 12..33.6)
PLUG_Z = 19.0                             # chosen: a pluggable header on the board's top (13.6) + 5.4
PLUG_END_Y = -31.0                        # chosen: the plug's back end, 14 mm past the board's rear edge
ZB = 4.0                                  # chosen: a cable on the base, its centre line

# the board's connectors, along its rear edge (ASSUMED: aicad's CTRL_100x75 board has no connectors; x positions mine)
PLUG_X = {"LIM_X": -268.0, "LIM_Y": -261.0, "LIM_Z": -254.0, "Y_MOT": -240.0, "X_MOT": -225.0, "Z_MOT": -210.0}

# the speed controller (a box I placed: parts/router.py's `SpeedController`), its terminals on its +x face
SC_BOX = ((-282.0, -255.0, 0.0), (-230.0, -165.0, 40.0))     # chosen: x, y, z min and max; in front of the board
SC_TERM = (-230.0, -210.0, 20.0)

# the three limit switches (chosen): X at the left upright, Y at the table's rear-left, Z under Z's mount plate
SW_X = (-230.6, 114.0, 330.0)             # near the left upright's inner face: the lever's tip 0.9mm into the plate's edge at x_pos = -150
SW_Y = (-183.0, 262.0, 36.0)              # on the base, beside the table's left face (x = -170), dog at y_pos = +150
SW_Z_REL = (-50.0, 37.0, 398.0)           # relative to the plate's centre x (p): under Z's mount plate's front strip


def fan(xp, lane_x, ZB_=ZB):
    """From the lane (x = lane_x, running south along y on the base) to a plug on the board's rear edge: a gentle fan
    in plan, then a rise to the plug's height, then the plug's straight exit (so no corner is tighter than the cable's
    static bend radius: the leg checks in route_length say so)."""
    return [(lane_x, 80.0, ZB_), (xp, 40.0, ZB_), (xp, 2.0, PLUG_Z), (xp, PLUG_END_Y, PLUG_Z)]


def fixed_tail(lane_x, plug, drop_y=232.0):
    """From the chain's fixed end over the beam, down behind it, along the base to a plug on the board."""
    return [CHAIN_F, (lane_x, CHAIN_F[1], CHAIN_F[2]), (lane_x, drop_y, CHAIN_F[2]), (lane_x, drop_y, ZB)] + \
        fan(PLUG_X[plug], lane_x)


# the lanes the cables lie in on the base (x), west to east. The east-most is the spindle's: -182.5 keeps it 1.3 mm
# clear of the Y dog (x -178..-170) and 1.9 mm of the controller's tray (x -187.5). Cables may cross: it is a loom.
LANE = {"LIM_X": -231.0, "LIM_Y": -214.0, "Y_MOT": -206.0, "X_MOT": -200.0, "Z_MOT": -194.0, "LIM_Z": -188.0, "SPINDLE": -182.5}


def routes(p=0.0, q=0.0):
    """Every cable's route as a list of parts: ('poly', points) or ('chain', name, length).
    p = x_pos, q = z_pos (the plate's and the spindle's places); the polylines that ride on the plate move with them."""
    zc = (Z_MOTOR_CONN[0] + p, Z_MOTOR_CONN[1], Z_MOTOR_CONN[2])
    m = (p, CHAIN_F[1], CHAIN_M_Z)
    sw_z = (p + SW_Z_REL[0], SW_Z_REL[1], SW_Z_REL[2])
    spindle_top = (p, 0.0, 374.5 + q)
    cables = {}

    yc = Y_MOTOR_CONN
    cables["C1 Y motor"] = (MOTOR, "Y_MOT", [("poly", [
        yc, (yc[0], 345.0, 36.0), (LANE["Y_MOT"], 345.0, 36.0), (LANE["Y_MOT"], 262.0, ZB)] + fan(PLUG_X["Y_MOT"], LANE["Y_MOT"]) [:0] +
        [(LANE["Y_MOT"], 80.0, ZB), (PLUG_X["Y_MOT"], 40.0, ZB), (PLUG_X["Y_MOT"], 2.0, PLUG_Z),
         (PLUG_X["Y_MOT"], PLUG_END_Y, PLUG_Z)], "fixed")])

    xc = X_MOTOR_CONN
    cables["C2 X motor"] = (MOTOR, "X_MOT", [("poly", [
        xc, (xc[0], 151.0, 208.0), (xc[0], 268.0, 208.0), (225.0, 268.0, 208.0), (225.0, 194.0, 208.0),
        (LANE["X_MOT"], 194.0, 208.0), (LANE["X_MOT"], 194.0, ZB)] + fan(PLUG_X["X_MOT"], LANE["X_MOT"]), "fixed")])

    cables["C3 Z motor"] = (MOTOR, "Z_MOT", [
        ("poly", fixed_tail(LANE["Z_MOT"], "Z_MOT")[::-1], "fixed"),           # plug -> chain's fixed end
        ("chain", "X", X_CHAIN["length"]),
        ("poly", [m, (p - 36.0, m[1], m[2]), (p - 36.0, m[1], 506.0), (zc[0] + 0.0, 73.0, 506.0), (zc[0], 73.0, zc[2] + 10.5)], "x")])

    # spindle: speed controller <- X chain <- Z chain (its length only: not placed in aicad) <- spindle
    sp_tail = [CHAIN_F, (LANE["SPINDLE"], CHAIN_F[1], CHAIN_F[2]), (LANE["SPINDLE"], 232.0, CHAIN_F[2]),
               (LANE["SPINDLE"], 232.0, ZB), (LANE["SPINDLE"], -150.0, ZB), (SC_TERM[0] + 40.0, SC_TERM[1], SC_TERM[2]),
               (SC_TERM[0] + 6.0, SC_TERM[1], SC_TERM[2])]
    cables["C4 spindle"] = (SPINDLE, "SC", [
        ("poly", sp_tail[::-1], "fixed"),
        ("chain", "X", X_CHAIN["length"]),
        ("poly", [m, (p - 36.0, m[1], m[2]), (p - 110.0, m[1], m[2]), (p - 110.0, 40.0, m[2]), (p - 110.0, 40.0, 395.0)], "x"),
        ("chain", "Z", Z_CHAIN["length"]),
        ("poly", [(p - 92.0, 45.0, 395.0 + q), (p - 92.0, 45.0, 432.0 + q), (p - 60.0, 25.0, 432.0 + q), (p, 0.0, 432.0 + q),
                  spindle_top], "z")])

    sx = SW_X
    cables["C5 X limit"] = (LIMIT, "LIM_X", [("poly", [
        sx, (sx[0], 95.0, sx[2]), (sx[0], 95.0, ZB), (PLUG_X["LIM_X"], 40.0, ZB), (PLUG_X["LIM_X"], 2.0, PLUG_Z),
        (PLUG_X["LIM_X"], PLUG_END_Y, PLUG_Z)], "fixed")])

    sy = SW_Y
    cables["C6 Y limit"] = (LIMIT, "LIM_Y", [("poly", [
        sy, (sy[0], sy[1], ZB), (LANE["LIM_Y"], 250.0, ZB)] + fan(PLUG_X["LIM_Y"], LANE["LIM_Y"]), "fixed")])

    cables["C7 Z limit"] = (LIMIT, "LIM_Z", [
        ("poly", fixed_tail(LANE["LIM_Z"], "LIM_Z")[::-1], "fixed"),
        ("chain", "X", X_CHAIN["length"]),
        ("poly", [m, (p - 90.0, m[1], m[2]), (p - 90.0, 37.0, m[2]), (p - 90.0, 37.0, sw_z[2]), (sw_z[0] - 8.0, sw_z[1], sw_z[2])], "x")])
    return cables


def polys(cable_name, tag, p=0.0, q=0.0):
    """The polylines of one cable that belong to `tag` ('fixed', 'x', 'z') at the pose (p, q)."""
    return [part[1] for part in routes(p, q)[cable_name][2] if part[0] == "poly" and part[2] == tag]


def cable_length(cable, p=0.0, q=0.0):
    """(taut route length with rounded corners, problems) for the cable at pose (p, q)."""
    ctype, _plug, parts = cable
    total, problems = 0.0, []
    for part in parts:
        if part[0] == "poly":
            r = ctype.r_static
            length, pr = route_length(part[1], r)
            total += length
            problems += pr
        else:
            total += part[2]
    return total, problems


def cut_length(ctype, route_len, chain_len):
    fixed_moving = route_len - chain_len
    slack = (STATIC_SLACK if chain_len == 0 else MOVING_SLACK) * fixed_moving
    raw = route_len + slack + 2 * END_ALLOWANCE
    return math.ceil(raw / ROUND_TO) * ROUND_TO, slack


# ---------------------------------------------------------------------------------------------------------------
# connectors (ASSUMED / from memory of the makers' catalogues: confirm each against the part actually bought)
# ---------------------------------------------------------------------------------------------------------------
CONNECTORS = {
    "C1 Y motor": ("motor: Molex Mini-Fit Jr 5557-04R 4-way housing + 5556 crimps on AWG22 (mates the motor's pigtail)",
                   "board: Phoenix Contact MC 1,5/4-STF-3,81 plug (4-way, 3.81 mm), 0.34 mm2 ferrules"),
    "C2 X motor": ("motor: Molex Mini-Fit Jr 5557-04R + 5556 crimps",
                   "board: Phoenix Contact MC 1,5/4-STF-3,81 plug, 0.34 mm2 ferrules"),
    "C3 Z motor": ("motor: Molex Mini-Fit Jr 5557-04R + 5556 crimps",
                   "board: Phoenix Contact MC 1,5/4-STF-3,81 plug, 0.34 mm2 ferrules"),
    "C4 spindle": ("spindle: XT60 (male, 30 A) on the spindle's flying leads' mate",
                   "speed controller: 2-way screw terminal, 1.0 mm2 ferrules (8 mm)"),
    "C5 X limit": ("switch: 2.8 x 0.5 mm female push-on receptacles (Omron SS-5GL class tabs)",
                   "board: Phoenix Contact MC 1,5/2-STF-3,81 plug, 0.25 mm2 ferrules"),
    "C6 Y limit": ("switch: 2.8 x 0.5 mm female push-on receptacles",
                   "board: Phoenix Contact MC 1,5/2-STF-3,81 plug, 0.25 mm2 ferrules"),
    "C7 Z limit": ("switch: 2.8 x 0.5 mm female push-on receptacles",
                   "board: Phoenix Contact MC 1,5/2-STF-3,81 plug, 0.25 mm2 ferrules"),
}
# a rough current check: rated current from the catalog/the build, against an ASSUMED capacity (flexible-cord rule of
# thumb, 10 A/mm2 up to 1.0 mm2, from BS 6500's 3 A at 0.5 and 10 A at 1.0 mm2; x 0.8 in a chain bundle)
CURRENT = {"C1 Y motor": 2.8, "C2 X motor": 2.8, "C3 Z motor": 2.8, "C4 spindle": 10.4}   # A: catalog 2.8 A; 500 W / 48 V


def capacity(section, in_chain):
    base = 10.0 * section if section <= 1.0 else 10.0 + 10.0 * (section - 1.0)
    return base * (0.8 if in_chain else 1.0)


def write_csv(path):
    import csv
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["cable", "type", "conductors x mm2", "shield", "flex", "od_mm_assumed", "cut_length_mm", "end_a", "end_b"])
        for name in routes():
            c0 = routes(0, 0)[name]
            chain_len = sum(part[2] for part in c0[2] if part[0] == "chain")
            worst = max(cable_length(routes(p, q)[name], p, q)[0] for p in (-150.0, 0.0, 150.0) for q in (-40.0, 0.0, 40.0))
            cut, _ = cut_length(c0[0], worst, chain_len)
            t = c0[0]
            w.writerow([name, t.name, f"{t.conductors} x {t.section}", "yes" if t.shielded else "no",
                        "yes" if t.flex else "no", t.d, int(cut), *CONNECTORS[name]])


def main():
    poses = [(p, q) for p in (-150.0, 0.0, 150.0) for q in (-40.0, 0.0, 40.0)]
    print("CUT LIST (worst pose over x_pos in -150..150, z_pos in -40..40, 9 poses; y_pos moves no cable)")
    print(f"{'cable':12s} {'type':32s} {'taut route':>10s} {'chain':>6s} {'slack':>6s} {'ends':>5s} {'CUT':>6s}  worst pose, notes")
    for name in routes():
        worst = None
        for p, q in poses:
            c = routes(p, q)[name]
            length, problems = cable_length(c, p, q)
            if worst is None or length > worst[0]:
                worst = (length, (p, q), problems)
        c0 = routes(0, 0)[name]
        chain_len = sum(part[2] for part in c0[2] if part[0] == "chain")
        cut, slack = cut_length(c0[0], worst[0], chain_len)
        spread = max(cable_length(routes(p, q)[name], p, q)[0] for p, q in poses) - \
            min(cable_length(routes(p, q)[name], p, q)[0] for p, q in poses)
        print(f"{name:12s} {c0[0].name:32s} {worst[0]:10.0f} {chain_len:6.0f} {slack:6.0f} {2*END_ALLOWANCE:5.0f} {cut:6.0f}"
              f"  worst at x_pos,z_pos={worst[1]}, pose spread {spread:.1f} mm")
        for pr in worst[2]:
            print("    CORNER:", pr)

    print()
    print("NOT TOO SHORT: the cut length less the end allowances against the farthest the two ends get apart (straight line)")
    for name in routes():
        far = 0.0
        for p, q in poses:
            parts = routes(p, q)[name][2]
            a, b = parts[0][1][0], parts[-1][1][-1]
            far = max(far, norm(v(a, b)))
        c0 = routes(0, 0)[name]
        chain_len = sum(part[2] for part in c0[2] if part[0] == "chain")
        worst = max(cable_length(routes(p, q)[name], p, q)[0] for p, q in poses)
        cut, _ = cut_length(c0[0], worst, chain_len)
        usable = cut - 2 * END_ALLOWANCE
        print(f"  {name:11s} ends at most {far:6.0f} mm apart, usable cable {usable:6.0f} mm  {'ok' if usable >= far else 'TOO SHORT'}")
    # the chain itself: the two ends of the chain's run apart at the stroke ends, against the chain's length
    print(f"  X chain: fixed end to moving end at most {norm((150.0, 0.0, CHAIN_M_Z - CHAIN_F[2])):.0f} mm apart; chain length {X_CHAIN['length']:.0f} mm "
          f"(L = S/2 + K = {X_CHAIN['stroke']/2 + X_CHAIN['k']:.0f}, whole links)")

    print()
    print("BEND RADIUS (moving cables in a chain: r_min = 7.5 x d, ASSUMED)")
    for ch, members in ((X_CHAIN, [MOTOR, SPINDLE, LIMIT]), (Z_CHAIN, [SPINDLE])):
        for t in members:
            ok = t.r_moving <= ch["r"]
            print(f"  {ch['name']:15s} R{ch['r']:.0f}  {t.name:32s} d={t.d} r_min={t.r_moving:.1f}  {'ok' if ok else 'FAIL'}  margin {ch['r'] - t.r_moving:+.1f} mm")
    print("  sensitivity at 10 x d: " + ", ".join(f"{t.name.split(' shielded')[0]} {10*t.d:.0f}" for t in (MOTOR, SPINDLE, LIMIT)))

    print()
    print("CURRENT (capacity ASSUMED: 10 A/mm2 to 1 mm2, x0.8 in a chain; a rule of thumb, not a datasheet)")
    for name, amps in CURRENT.items():
        t = routes()[name][0]
        in_chain = any(part[0] == "chain" for part in routes()[name][2])
        cap = capacity(t.section, in_chain)
        print(f"  {name:11s} {amps:5.1f} A on {t.section} mm2: capacity {cap:4.1f} A  {'ok' if cap >= amps else 'SHORT by ' + format(amps - cap, '.1f') + ' A'}")

    print()
    print("CHAIN FILL (rule ASSUMED: sum(1.1 d) <= inner width, 1.1 d <= inner height, area <= 60%)")
    for ch, members in ((X_CHAIN, [MOTOR, SPINDLE, LIMIT]), (Z_CHAIN, [SPINDLE])):
        w = sum(1.1 * t.d for t in members)
        a = sum(math.pi / 4 * t.d ** 2 for t in members)
        area = ch["inner_w"] * ch["inner_h"]
        hmax = max(1.1 * t.d for t in members)
        print(f"  {ch['name']}: width {w:.1f}/{ch['inner_w']:.0f} ({100*w/ch['inner_w']:.0f}%), height {hmax:.1f}/{ch['inner_h']:.0f}, "
              f"area {a:.0f}/{area:.0f} mm2 ({100*a/area:.0f}%)")


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 2 and sys.argv[1] == "--csv":
        write_csv(sys.argv[2])
    else:
        main()
