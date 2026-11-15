"""The blower's impeller: a shrouded centrifugal wheel, printed in PETG, hub disc on the bed.

Intake
- purpose: moves fume-laden air from the inlet eye out into the volute (given: a small fume extractor).
- size: 120mm across (given: about 120mm), 14 blades (given: 12 to 16), backward-curved (given).
- blades: circular-ish arcs from 25deg at the leading edge to 40deg at the tip, measured from the tangent,
  leaning back against the rotation (counterclockwise seen from the inlet): the tip trails the root (given:
  curved, leaning back; the angles assumed, typical of a backward-curved fan).
- drive: a 5mm shaft with a flat (given), a D-bore and an M3 set screw in a heat-set insert (given: a set
  screw; the insert assumed, because an M3 thread cut in PETG strips).
- process: FDM PETG (given), hub disc on the bed so the blades stand along the layers and the shroud is
  bridged between the blades (assumed: the shroud is flat, a 22mm bridge at the tips at most).

Options
- a flat shroud printed in one piece with the blades (chosen): one part, balanced as printed, no glue line.
- a conical shroud (a 45deg cone prints unsupported): rejected, the blade height at the tip would fall to
  nothing over a 30mm radial run.
- the shroud printed apart and glued on: rejected, a glue joint at 4000rpm is a failure point and the halves
  would need aligning.
"""
import math

from aicad import (M3_HEATSET, Box, Cylinder, Datum, Extrude, Holes, Part, Pose, Sketch, check, deg, hole, min_wall, mm)

from parts.dims import (BETA_IN, BETA_OUT, BLADE_H, BLADE_T, BLADES, DISC_T, HUB_H, HUB_R, R_EYE, R_ROOT,
                        R_TIP, SHAFT_5D, SHROUD_T)


def blade_outline():
    """One blade's closed outline in the disc's plane (u = x, v = y), mm: the camber line integrated from the
    blade angle (dtheta/dr = -1 / (r tan beta), negative: the tip trails the root, turning counterclockwise),
    offset half the thickness each side."""
    r1, r2, t = R_ROOT.to(mm), R_TIP.to(mm) - 0.8, BLADE_T.to(mm)   # the tip corners stay inside the disc
    n = 12
    pts, theta, prev = [], 0.0, r1
    for i in range(n + 1):
        r = r1 + (r2 - r1) * i / n
        beta = math.radians(BETA_IN + (BETA_OUT - BETA_IN) * (r - r1) / (r2 - r1))
        if i:
            theta -= (r - prev) / (r * math.tan(beta))
        prev = r
        pts.append((r * math.cos(theta), r * math.sin(theta), theta, beta))
    left, right = [], []
    for x, y, th, beta in pts:
        # the camber line's direction: radial out, turned toward -theta by (90 - beta)
        dx = math.cos(th) * math.sin(beta) + math.sin(th) * math.cos(beta)
        dy = math.sin(th) * math.sin(beta) - math.cos(th) * math.cos(beta)
        nx, ny = -dy, dx       # its left normal
        left.append((x + nx * t / 2, y + ny * t / 2))
        right.append((x - nx * t / 2, y - ny * t / 2))
    return left, right


def blade_sketch():
    left, right = blade_outline()
    q = lambda p: (p[0] * mm, p[1] * mm)
    path = Sketch.path(start=q(right[0]))
    path = path.spline_through([q(p) for p in right[1:]], key="pressure")
    path = path.line_to(q(left[-1]))
    path = path.spline_through([q(p) for p in reversed(left[:-1])], key="suction")
    return path.close()


class Impeller(Part):
    """14 backward-curved blades between a 3mm hub disc and a 2.5mm shroud with a Ø60 eye."""

    def build(self):
        self.disc = Cylinder(R_TIP, DISC_T)                       # z 0..3, on the bed
        self.hub = Cylinder(HUB_R, HUB_H)                          # z 0..15, the boss round the shaft
        self.blades = Extrude(blade_sketch().on(self.disc.top).at_each(
            [Pose(0 * mm, 0 * mm, turn=i * 360 / BLADES * deg) for i in range(BLADES)]), BLADE_H)
        self.shroud_level = Datum.offset(self.origin, DISC_T + BLADE_H)
        self.shroud = Extrude(Sketch.circle(R_TIP).on(self.shroud_level), SHROUD_T)
        self.eye = Extrude(Sketch.circle(R_EYE).on(self.shroud.end), SHROUD_T, cut=True)
        # the D-bore down from the hub's top, its flat facing +x where the set screw bears; the shaft's flat
        # starts 3mm in front of the disc's back (the motor's 15mm flat), so the bore's first 4mm is round
        self.bore = Holes(hole.bore(SHAFT_5D, fit="snug", flat="+x"), depth=HUB_H - 4 * mm).through(self.hub.top)
        self.bore_round = Holes(hole.bore(SHAFT_5D.d, fit="snug"), depth=4 * mm).through(self.disc.bottom)
        self.allow("potential-overhang", on=self.bore_round,
                   reason="a 0.5mm ledge where the round bore meets the D's flat, 4mm up: one bridged layer")
        # a flat pad on the hub's +x side for the set screw's heat-set insert, its face 11mm off the axis
        self.pad = Box(8 * mm, 10 * mm, HUB_H).at(7 * mm, 0 * mm, 0 * mm)
        self.set_insert = Holes(hole.insert(M3_HEATSET), at=[(0 * mm, 1.5 * mm)]).through(self.pad.right)
        # on through to the bore, where the set screw's tip meets the shaft's flat
        self.set_hole = Holes(3.2 * mm).through(self.set_insert.bottom)
        # a second pad, insert and set screw opposite, at -x on the bore's round side: the hub stays balanced
        # with its brass and steel in (aicad's mass leaves bought inserts out), and the shaft is held both ways
        self.pad_2 = Box(8 * mm, 10 * mm, HUB_H).at(-7 * mm, 0 * mm, 0 * mm)
        self.set_insert_2 = Holes(hole.insert(M3_HEATSET), at=[(0 * mm, 1.5 * mm)]).through(self.pad_2.left)
        self.set_hole_2 = Holes(3.2 * mm).through(self.set_insert_2.bottom)
        # the shroud prints over the blades: between two blades a bridge, about 25mm at the tips
        self.allow("potential-overhang", on=self.shroud,
                   reason="the flat shroud bridges between the blades, at most about 25mm at the tip (PETG)")
        self.port("rim", self.disc.side)
        self.port("shroud_rim", self.shroud.side)
        self.port("disc_back", self.disc.bottom)
        self.port("shroud_front", self.shroud.end)

    def checks(self):
        yield min_wall()


__main_part__ = Impeller
