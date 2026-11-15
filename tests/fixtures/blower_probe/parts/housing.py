"""The blower's volute housing: two printed PETG halves split across the axis at z = 16mm.

Intake
- purpose: collects the air the impeller throws out and turns it into one 40 x 40mm outlet (given).
- the scroll: a spiral (Archimedean) wall whose radius grows 40mm round the turn, from a cut-off 4mm clear of
  the impeller's tips (given: at least 1.5mm; 4mm assumed, about 7% of the tip diameter, for less tongue noise)
  to the rectangular outlet; the cavity 40mm wide axially, so the scroll's end is the 40 x 40 outlet (assumed).
- the inlet: a bell mouth in front of the eye (given), here a 45deg cone turned inward from the front wall so
  it prints face down with no support (assumed: a true radiused bell would start horizontal at the bed).
- the outlet flange: square, four M3 screws into heat-set inserts for a 40 x 40mm duct (given: four screw
  holes; M3 and the inserts assumed). Its holes stand beside the opening, 54 x 34mm apart, so the flange
  stays inside the halves' thickness and each half still prints flat.
- the joint: seven Ø10 lugs round the outside, M3 heat-set inserts in the back half, countersunk M3 flat
  heads from the front (given: screws; the inserts assumed, PETG threads strip).
- the motor: a 42mm BLDC on the back half's 4mm back wall, four M3 flat heads from inside the cavity, sunk
  flush so the spinning hub disc runs 4mm clear of them; its Ø22 pilot through the wall.
- process: FDM PETG (given), each half printed on its outside face (the back half back down, the front half
  front down), walls 3mm (assumed).

Options
- split across the axis at the scroll's middle (chosen): two trays, both print on a flat face with no
  support, and the outlet flange splits into two equal halves.
- a flat back plate and a deep front shell: rejected, the front shell's open side would print up and its
  front wall would be a 200mm roof, or the inlet would print on the bed.
"""
import math

from aicad import (M3, M3_FLAT, M3_HEATSET, Box, Datum, Extrude, Holes, Part, Revolve, Sketch, check, hole,
                   min_wall, mm, xyz)

from parts.dims import (FLANGE_T, OUTLET_L, R_CUT, TONGUE_R, VOLUTE_GROW, WALL, Z_BACK_IN, Z_BACK_OUT,
                        Z_FRONT_IN, Z_FRONT_OUT, Z_SPLIT, scroll_r, tongue)

Q = lambda x, y: (x * mm, y * mm)
LUG_R = 5.0          # mm
LUG_ANGLES = [75, 145, 215, 285, 345]   # deg, on the scroll
FLANGE_X = (R_CUT.to(mm) + VOLUTE_GROW.to(mm) / 2)  # the outlet's centre in x: 84mm
FLANGE_W = 68.0      # mm, across x
FLANGE_HOLE_DX = 27.0   # each side of the outlet's centre
FLANGE_HOLE_DZ = 17.0   # above and below the split


def _spiral(extra, phi0, phi1, steps=48):
    out = []
    for i in range(steps + 1):
        phi = phi0 + (phi1 - phi0) * i / steps
        r = scroll_r(phi, extra)
        out.append(Q(r * math.cos(math.radians(phi)), r * math.sin(math.radians(phi))))
    return out


def cavity_outline():
    """The air's outline in the xy plane: the duct's inner wall up from the tongue, across the outlet, down the
    duct's outer wall, round the scroll clockwise to the tongue, and round the tongue's nose."""
    cx, cy, phi_t = tongue()
    rc, ro, L = R_CUT.to(mm), R_CUT.to(mm) + VOLUTE_GROW.to(mm), OUTLET_L.to(mm)
    rho = TONGUE_R.to(mm)
    p1 = (cx * rc / (rc + rho), cy * rc / (rc + rho))   # the nose meets the scroll
    path = (Sketch.path(start=Q(rc, cy)).line_to(Q(rc, L), key="duct_in").line_to(Q(ro, L), key="outlet")
            .line_to(Q(ro, 0), key="duct_out"))
    pts = _spiral(0.0, 360.0, phi_t)[1:-1] + [Q(*p1)]
    path = path.spline_through(pts, key="scroll")
    return path.arc_to(Q(rc, cy), center=Q(cx, cy), key="tongue").close()


def outer_outline():
    """The housing's outside: the scroll's wall WALL out, the duct's walls, closed across the outlet."""
    _, _, phi_t = tongue()
    w = WALL.to(mm)
    rc, ro, L = R_CUT.to(mm), R_CUT.to(mm) + VOLUTE_GROW.to(mm), OUTLET_L.to(mm)
    start = _spiral(w, phi_t, phi_t + 1, 1)[0]
    path = Sketch.path(start=start).spline_through(_spiral(w, phi_t, 360.0)[1:], key="scroll")
    return path.line_to(Q(ro + w, L), key="duct_out").line_to(Q(rc - w, L), key="outlet").close()


def lug_points():
    pts = []
    for a in LUG_ANGLES:
        r = scroll_r(a, WALL.to(mm) + LUG_R - 1.5)
        pts.append((r * math.cos(math.radians(a)), r * math.sin(math.radians(a))))
    ro = R_CUT.to(mm) + VOLUTE_GROW.to(mm) + WALL.to(mm)
    pts.append((ro + LUG_R - 1.5, 50.0))                       # beside the duct's outer wall
    pts.append((R_CUT.to(mm) - WALL.to(mm) - LUG_R + 1.5, 60.0))   # beside its inner wall
    return pts


class HousingHalf(Part):
    """What both halves share: the outside extruded z0..z1, the cavity, the lugs and the flange half."""
    z0 = Z_BACK_OUT
    z1 = Z_SPLIT

    def shell(self, cav0, cav1, flange_z):
        h = self.z1 - self.z0
        self.base_level = Datum.offset(self.origin, self.z0)
        self.body = Extrude(outer_outline().on(self.base_level), h)
        self.lugs = Extrude(Sketch.circle(LUG_R * mm).on(self.base_level)
                            .at_each([Q(x, y) for x, y in lug_points()]), h)
        self.flange = Box(FLANGE_W * mm, FLANGE_T, h).at(FLANGE_X * mm, OUTLET_L - FLANGE_T / 2, self.z0)
        # a cut on a datum goes against its normal: from cav1 down to cav0
        self.cavity_level = Datum.offset(self.origin, cav1)
        self.cavity = Extrude(cavity_outline().on(self.cavity_level), cav1 - cav0, cut=True)
        # the duct's flange: two M3 inserts in this half, beside the opening
        self.duct_inserts = Holes(hole.insert(M3_HEATSET), at=[
            xyz(x=(FLANGE_X - FLANGE_HOLE_DX) * mm, z=flange_z), xyz(x=(FLANGE_X + FLANGE_HOLE_DX) * mm, z=flange_z)
        ]).through(self.flange.back)
        self.port("scroll", self.cavity.side["scroll"])
        self.port("tongue", self.cavity.side["tongue"])


class BackHalf(HousingHalf):
    """The back half, printed back face down: the scroll's back 20mm, the back wall and the motor mount."""
    print_direction = (0, 0, 1)

    def build(self):
        self.shell(Z_BACK_IN, Z_SPLIT + 1 * mm, Z_SPLIT - FLANGE_HOLE_DZ * mm)
        self.lug_inserts = Holes(hole.insert(M3_HEATSET)).through(self.lugs.end)
        # the motor: its Ø22 pilot through the wall, four M3 flat heads sunk flush in the cavity's floor
        self.pilot = Holes(hole.bore(22 * mm, fit="slide"), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.body.start)
        self.motor_screws = Holes(hole.clearance(M3_FLAT, seat="countersink"), at=[
            xyz(x=sx * 15.5 * mm, y=sy * 15.5 * mm) for sx in (-1, 1) for sy in (-1, 1)]).through(self.cavity.end)
        self.motor_datum = Datum.frame(at=(0 * mm, 0 * mm, Z_BACK_OUT), normal="-z")
        self.port("motor_seat", self.motor_datum)
        self.port("floor", self.cavity.end)

    def checks(self):
        yield min_wall()


class FrontHalf(HousingHalf):
    """The front half, printed front face down: the scroll's front 20mm, the front wall and the bell mouth."""
    z0 = Z_SPLIT
    z1 = Z_FRONT_OUT
    print_direction = (0, 0, -1)

    def build(self):
        self.shell(Z_SPLIT - 1 * mm, Z_FRONT_IN, Z_SPLIT + FLANGE_HOLE_DZ * mm)
        # M3 socket heads sunk 5.5mm in counterbores, so a stock M3x20 reaches 5.5mm into the 6.7mm inserts
        self.lug_screws = Holes(hole.clearance(M3, seat="counterbore", recess=5.5 * mm)).through(self.lugs.end)
        # printed face down, each counterbore's floor is a ring bridge 1.3mm wide round the bore
        self.allow("potential-overhang", on=self.lug_screws,
                   reason="each counterbore's floor bridges a 1.3mm ring round its Ø3.6 bore")
        # the eye: open the front wall, then turn the bell mouth's ring back into it
        self.eye_level = Datum.offset(self.origin, Z_FRONT_OUT + 1 * mm)
        self.eye = Extrude(Sketch.circle(44 * mm).on(self.eye_level), WALL + 2 * mm, cut=True)
        self.axial = Datum.axial("+z")
        zf, zi = Z_FRONT_OUT.to(mm), Z_FRONT_IN.to(mm)
        rt, t = 30.5, 2.5              # the throat's radius and the ring's thickness (mm)
        zt = zf - (44 - rt)            # where the 45deg cone meets the throat
        section = (Sketch.path(start=Q(44, zf)).line_to(Q(rt, zt), key="cone").line_to(Q(rt, 24), key="throat")
                   .line_to(Q(rt + t, 24), key="lip").line_to(Q(rt + t, zt), key="neck")
                   .line_to(Q(rt + t + (zi - zt), zi), key="back").line_to(Q(50, zi)).line_to(Q(50, zf)).close())
        self.bell = Revolve(section.on(self.axial))
        self.port("throat_lip", self.bell.side["lip"])

    def checks(self):
        yield min_wall()


__main_part__ = None
