from aicad import M3, M4, Box, Cylinder, Datum, Extrude, Holes, Part, Sketch, check, hole, mm, xyz

from model.base.dims import BEARING_BOTTOM, BEARING_LIP, HOUSING_SCREW_XY, HOUSING_TOP, J1_BEARING, J1_BELT_Z, J1_CENTRE, J1_MOTOR_FACE_Z, PLATE_TOP, WING_T

TOWER_R = 72 * mm  # the housing's tower is solid PETG round the cavity: its mass (about 1.4kg) is the arm's ballast
CAVITY_R = 32 * mm


class BaseHousing(Part):
    """The printed J1 housing (PETG).  Four M4 screws from under the plate pull it down; its tower holds the 6205 in a seat whose
    lip stops it; the cavity under the ceiling holds the large pulley; a window lets the belt reach the motor, which
    hangs, shaft up, from the wing plate behind the tower, in slots that tension the belt.

    Local frame: origin the plate's top, z up."""

    process = "fdm"
    material = "petg"
    print_direction = (0, 0, 1)

    def build(self):
        tower_h = HOUSING_TOP - PLATE_TOP
        wing_z = J1_MOTOR_FACE_Z - PLATE_TOP
        self.tower = Cylinder(TOWER_R, tower_h)
        # the motor's wing plate on two side walls (the motor hangs between them, shaft up)
        rear, front = J1_CENTRE + 25 * mm, TOWER_R - 10 * mm  # the wing runs from behind the motor into the tower
        self.wing = Box(rear - front, 56 * mm, WING_T).at(-(rear + front) / 2, 0 * mm, wing_z)
        self.walls = Box(rear - front, 6 * mm, wing_z).at_each(
            [xyz(x=-(rear + front) / 2, y=25 * mm * s, z=0 * mm) for s in (-1, 1)]
        )
        # a solid counter-lobe on the far side of the tower from the motor: it balances the motor's weight, so the
        # base's centre of mass stays on the J1 axis and the arm's tipping margin is the same all the way round
        self.counter_lobe = Box(rear - front + 20 * mm, 70 * mm, wing_z + WING_T).at(
            (rear + front) / 2 + 10 * mm, 0 * mm, 0 * mm
        )
        ceiling_bottom = BEARING_BOTTOM - BEARING_LIP - PLATE_TOP
        self.cavity = Extrude(Sketch.circle(CAVITY_R).at(0 * mm, 0 * mm, ceiling_bottom), ceiling_bottom - 6 * mm, cut=True)
        self.belt_frame = Datum.frame(at=(-20 * mm, 0 * mm, J1_BELT_Z - PLATE_TOP), normal="+x")
        self.window = Extrude(Sketch.rect(52 * mm, 14 * mm).on(self.belt_frame), TOWER_R + 12 * mm, cut=True)
        self.seat = Holes(hole.bore(J1_BEARING, fit="press", shoulder=True)).through(self.tower.top)
        self.motor_screws = Holes(
            hole.clearance(M3, slot=4 * mm, along="x"),
            at=[
                xyz(x=-J1_CENTRE + 15.5 * mm * sx, y=15.5 * mm * sy)
                for sx in (-1, 1)
                for sy in (-1, 1)
            ],
        ).through(self.wing.top)
        self.motor_pilot = Holes(
            hole.clearance(M3, d=22 * mm + 4 * mm + 1 * mm),
            at=[xyz(x=-J1_CENTRE, y=0 * mm)],
        ).through(self.wing.top)
        self.plate_pilots = Holes(
            hole.pilot(M4, "forming"),
            at=[xyz(x=HOUSING_SCREW_XY * sx, y=HOUSING_SCREW_XY * sy) for sx in (-1, 1) for sy in (-1, 1)],
        ).through(self.tower.bottom)
        self.port("bearing_face", self.tower.top)
        self.allow(
            "potential-overhang",
            on=self.wing,
            reason="the wing's underside bridges the 44mm between its two walls (a printable bridge)",
        )
        self.allow(
            "potential-overhang",
            on=self.cavity,
            reason="the cavity's roof (57mm across, the ceiling 17mm thick over it) is bridged; no support needed",
        )
        self.allow(
            "potential-overhang",
            on=self.window,
            reason="the belt window's lintel is 52mm wide, bridged",
        )
        self.allow(
            "exceeds-build-volume",
            reason="the housing is 270mm long (the tower, the motor wing and the counterweight lobe, along x): it prints "
            "on a 300mm bed, or is cut in two along x at the tower's middle and screwed through the plate (open point: "
            "the user's printer is not given)",
        )
        self.allow(
            "hole-edge",
            on=self.seat,
            reason="the seat's lip opening is meant to open into the cavity below: the pulley's hub passes through it",
        )

    def checks(self):
        yield check(
            "the bearing's lip is under the seat",
            BEARING_LIP >= 2 * mm,
            measured=BEARING_LIP,
            expected=">= 2mm",
        )
