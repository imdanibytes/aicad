"""The volute housing, split across the axis into two printed halves screwed together.

Intake
- purpose: the casing of a small fume extractor's centrifugal blower (given)
- a spiral volute from a cut-off near the impeller to a rectangular outlet, a bell-mouth inlet in front of the eye,
  a square outlet flange taking a 40 x 40mm duct with four screw holes (given)
- two printable halves joined by screws, a motor mount on the back half (given)
- PETG on a 250 x 250mm bed (given); 3mm walls (assumed: 7.5 perimeters, stiff enough for a hand-held duct)
- the outlet: 40 x 40mm (the volute 40mm wide, its last turn 40mm deep), so the duct runs straight on (assumed)

Options
- split through the axis (two shells, each a half spiral): every wall then prints as an overhanging arch; rejected.
- split across the axis at z 12 (just behind the impeller's disc): the back half is the back wall, the motor's
  mount and a 8mm rim; the front half is the front wall, the bell-mouth and the rest of the spiral. Each prints with
  its flat wall on the bed and its spiral walls straight up; with the front half off, the impeller's set screw is in
  the open (chosen).
- the bell-mouth: a quarter-round flare outside the front wall would print hanging under the bed, so the flare is
  inside the front wall's thickness and the nozzle, its slope never steeper than 45deg from the bed (a round of 4mm
  into the throat, then a 45deg cone to the face).
"""
from aicad import Box, Cylinder, Datum, Extrude, Holes, Part, Revolve, Sketch, hole, max_overhang, min_wall, mm, xyz
from aicad.cards import nema_motor
from aicad.catalog import M3, M3_HEATSET

from lib import geom as g
from lib import sketches

BACK_T = 4 * mm            # the back wall (the motor's mount)
SPLIT = 12 * mm            # the joint between the halves
INSIDE = 40 * mm           # the volute's width (z 4 to 44)
FRONT_T = 3 * mm           # the front wall
TOP = BACK_T + INSIDE + FRONT_T   # 47mm
LUG_R = 5.5 * mm
FLANGE_T = 4 * mm
FLANGE_W = 68 * mm
FLANGE_PITCH = 56 * mm     # the duct's holes across x
FLANGE_ZS = (7 * mm, 41 * mm)  # and up z (the plate is 47 high: the housing's own height)
MOTOR_PITCH = 31 * mm      # the 42BLF01's M3 square (aicad catalog 42blf01)
THROAT_R = 30 * mm
NOZZLE_T = 2.5 * mm
NOZZLE_TIP = 35 * mm       # the throat's end, 2mm in front of the shroud
LUG_ANGLES = (50, 120, 190, 260, 325)


def lug_points():
    """The joint's lugs: five round the spiral, two on the duct; each lug's centre 5.2mm out from the air, so the
    insert's 4.2mm hole keeps 3.1mm of wall to the air (the air cut trims the lug's inner side)."""
    import math
    pts = []
    for a in LUG_ANGLES:
        r = g.spiral_r(a) + 5.2
        pts.append((r * math.cos(math.radians(a)), r * math.sin(math.radians(a))))
    y = g.DUCT_LEN - 18.0
    pts.append((g.x_in() - 5.2, y))
    pts.append((g.x_out() + 5.2, y))
    return [(x * mm, y * mm) for x, y in pts]


def flange_x():
    return (g.x_in() + g.x_out()) / 2 * mm


class _Half(Part):
    """What both halves share: the outline, the lugs, the flange's plate, the volute's air."""

    z0 = 0 * mm
    z1 = SPLIT
    air0 = BACK_T
    air1 = SPLIT

    def shell(self):
        self.base_level = Datum.offset(self.origin, self.z0)
        self.wall = Extrude(sketches.outside().on(self.base_level), self.z1 - self.z0)
        self.lugs = Cylinder(LUG_R, self.z1 - self.z0).at_each([(x, y, self.z0) for x, y in lug_points()])
        self.flange = Box(FLANGE_W, FLANGE_T, self.z1 - self.z0).at(flange_x(), g.DUCT_LEN * mm - FLANGE_T / 2,
                                                                     self.z0)
        self.air_level = Datum.offset(self.origin, self.air1)
        self.volute = Extrude(sketches.air().on(self.air_level), self.air1 - self.air0, cut=True)
        # no bed chamfer: an equal 0.4mm Chamfer on the spline's bed edge reads 45.06deg to max_overhang (the
        # report's stuck points); the elephant's foot is left to the slicer's first-layer compensation
        self.port("scroll", self.volute.side["scroll"])
        self.port("nose", self.volute.side["nose"])
        zs = [z for z in FLANGE_ZS if self.z0 < z < self.z1]
        self.duct_holes = Holes(hole.clearance(M3), at=[xyz(x=flange_x() + s * FLANGE_PITCH / 2, z=z)
                                                        for s in (-1, 1) for z in zs]).through(self.flange.back)

    def checks(self):
        yield min_wall()
        yield max_overhang()


class BackHalf(_Half):
    """The back wall (z 0 to 4, the motor's face on its back) and the spiral's first 8mm; printed back face down."""

    def build(self):
        self.shell()
        # the motor's Ø22 x 2 pilot locates in a through bore (no recess ceiling to bridge)
        self.pilot = Holes(hole.bore(22 * mm, fit="slide"), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.wall.start)
        self.floor_level = Datum.offset(self.origin, BACK_T)
        h = MOTOR_PITCH / 2
        self.motor_holes = Holes(hole.clearance(M3), at=[xyz(x=sx * h, y=sy * h) for sx in (-1, 1)
                                                         for sy in (-1, 1)]).through(self.floor_level)
        self.joint_holes = Holes(hole.clearance(M3)).through(self.lugs.bottom)
        # the 42BLF01's face is a NEMA 17's (NEMA ICS 16: Ø22 x 2 pilot, M3 on a 31mm square)
        self.follows(nema_motor.face(17), pilot=self.pilot, holes=self.motor_holes)
        self.port("mount", self.wall.start, load="-y")  # the motor's weight, the blower standing outlet up


class FrontHalf(_Half):
    """The rest of the spiral and the front wall (z 44 to 47) with the bell-mouth; printed front face down."""

    print_direction = (0, 0, -1)

    z0 = SPLIT
    z1 = TOP
    air0 = SPLIT
    air1 = TOP - FRONT_T

    def build(self):
        self.shell()
        self.axial = Datum.axial("+z")
        nozzle = (Sketch.path(start=(THROAT_R, NOZZLE_TIP)).line_to((THROAT_R + NOZZLE_T, NOZZLE_TIP))
                  .line_to((THROAT_R + NOZZLE_T, TOP - FRONT_T + 0.5 * mm)).line_to((THROAT_R, TOP - FRONT_T + 0.5 * mm))
                  .close())
        self.nozzle = Revolve(nozzle.on(self.axial))
        # the bell: the throat, a 4mm round to 45deg, then a 45deg cone out to the front face
        import math
        rr = 4 * mm
        c45 = math.cos(math.radians(45))
        bend = (THROAT_R + rr * (1 - c45), TOP - FRONT_T - 4 * mm + rr * c45)
        z_bend0 = TOP - FRONT_T - 4 * mm
        past = TOP + 1 * mm
        mouth = (bend[0] + (past - bend[1]), past)
        bell = (Sketch.path(start=(0 * mm, NOZZLE_TIP - 1 * mm)).line_to((THROAT_R, NOZZLE_TIP - 1 * mm))
                .line_to((THROAT_R, z_bend0)).arc_to(bend, center=(THROAT_R + rr, z_bend0), ccw=False)
                .line_to(mouth).line_to((0 * mm, past)).close())
        self.bell = Revolve(bell.on(self.axial), cut=True)
        self.inserts = Holes(hole.insert(M3_HEATSET)).through(self.lugs.bottom)
        self.port("throat", self.bell.side[2])

__main_part__ = None  # built and checked inside parts/blower.py
