"""The housing: a base that holds the worm and the wheel's axle, the motor's plate, and the lid.

Intake (given: it holds the motor, the worm and the wheel shaft; assumed: PETG, 0.4mm nozzle, a hand-built bench
slide). The wheel and pinion turn on an 8mm steel axle: a bought rod pressed into a pedestal on the floor and sliding
in a blind hole in the lid (a plain printed bushing: a 608's 22mm pocket would roof over a bridge too wide to print).
The rail bolts to the front wall (-x); the rack leaves through open-topped notches in the front and back walls, which
the lid closes. The base's -y side is open: the motor's plate closes it, standing on the floor's lip and
screwed to the -y corner post at the front (two M3 into inserts; at the back the motor's flange covers the plate).
Options for the motor's wall: (a) integral with the base, the base upright: the NEMA card's round 22.3mm pilot hole would
sit in a vertical wall and need a teardrop, which the card's own `pilot-fit` rule (round) then fails; (b) the base on
its motor face: the +y wall becomes a 40mm roof; (c) a separate plate, printed flat on its motor face so the pilot and
the screw holes are vertical and round, standing on the floor's lip (chosen).
Printing: base upright; plate on its motor face (print_direction +y); lid plate down (print_direction -z)."""
from aicad import (M3_FLAT, M3_HEATSET, Box, Cylinder, Datum, Extrude, Holes, Part, Sketch, hole, min_wall, mm, xyz)
from aicad.cards import nema_motor
from parts import dims as D

MOTOR = nema_motor.face(17)


class Housing(Part):
    material = "petg"

    def build(self):
        fl, wall = D.FLOOR, D.WALL
        top = D.LID_Z0
        xm = (D.X_BACK + D.X_FRONT) / 2
        self.floor = Box((D.X_BACK - D.X_FRONT) * mm, (D.Y_EAR - D.PLATE_Y0) * mm, fl * mm).at(
            xm * mm, (D.Y_EAR + D.PLATE_Y0) / 2 * mm, 0 * mm)
        self.front = Box(wall * mm, (D.Y_BACK - D.PLATE_Y1) * mm, (top - fl) * mm).at(
            (D.X_FRONT + wall / 2) * mm, (D.Y_BACK + D.PLATE_Y1) / 2 * mm, fl * mm)
        self.back = Box(wall * mm, (D.Y_BACK - D.PLATE_Y1) * mm, (top - fl) * mm).at(
            (D.X_BACK - wall / 2) * mm, (D.Y_BACK + D.PLATE_Y1) / 2 * mm, fl * mm)
        self.side = Box((D.X_BACK - D.X_FRONT) * mm, wall * mm, (top - fl) * mm).at(
            xm * mm, (D.Y_BACK - wall / 2) * mm, fl * mm)
        # the pedestal under the wheel, and the axle's pressed seat
        self.pedestal = Cylinder(D.PEDESTAL_R * mm, (D.PEDESTAL_TOP - fl) * mm).at(0 * mm, 0 * mm, fl * mm)
        self.axle_seat = Holes(hole.bore(D.AXLE_D * mm, fit="press"), depth=(D.PEDESTAL_TOP - D.AXLE_Z0) * mm
                               ).through(self.pedestal.end)
        # lid posts: two inside the -y corners, two ears outside the +y wall (the rack's path keeps the +y inside clear)
        for i, (px, py) in enumerate(D.POSTS):
            blk = self.add(f"post_{i}", Box(D.POST * mm, D.POST * mm, (top - fl) * mm).at(px * mm, py * mm, fl * mm))
            self.add(f"insert_{i}", Holes(hole.insert(M3_HEATSET)).through(blk.end))
        # the motor plate's two screws go into post 0's -y face
        self.plate_inserts = Holes(hole.insert(M3_HEATSET), at=[xyz(x=D.POSTS[0][0] * mm, z=z * mm) for z in D.WALL_ZS]
                                   ).through(self.post_0.front)
        # rack notches: open-topped, through the front and back walls, the tool reaching above the walls
        ymid, zmid = (D.NOTCH_Y0 + D.NOTCH_Y1) / 2, (D.NOTCH_Z0 + top + 2) / 2
        ylen, zlen = D.NOTCH_Y1 - D.NOTCH_Y0, top + 2 - D.NOTCH_Z0
        self.notch_front_at = Datum.frame(at=((D.X_FRONT + wall + 1) * mm, 0 * mm, 0 * mm), normal="+x")
        self.notch_front = Extrude(Sketch.rect(ylen * mm, zlen * mm).on(self.notch_front_at, offset=(ymid * mm, zmid * mm)),
                                   (wall + 1) * mm, cut=True)
        self.notch_back_at = Datum.frame(at=((D.X_BACK - wall - 1) * mm, 0 * mm, 0 * mm), normal="-x")
        self.notch_back = Extrude(Sketch.rect(ylen * mm, zlen * mm).on(self.notch_back_at, offset=(-ymid * mm, zmid * mm)),
                                  (wall + 1) * mm, cut=True)
        # the rail's two screws from inside the front wall, countersunk (see Rail)
        self.dock = Holes(hole.clearance(M3_FLAT, seat="countersink"),
                          at=[xyz(y=y * mm, z=D.DOCK_Z * mm) for y in D.DOCK_YS]).through(self.front.right)

    def checks(self):
        yield min_wall()


class MotorPlate(Part):
    """The -y wall: a 4mm plate for the NEMA 17 (card nema_motor), its centre on the worm axis, standing on the floor's lip
    level standing on the floor's lip, screwed to the base's post 0 (two countersunk M3). The motor's M3
    screws come from the housing's inside through the plate into its threads. Printed on its motor face, so every hole
    stands vertical."""

    material = "petg"
    print_direction = (0, 1, 0)

    def build(self):
        x0, x1 = D.X_FRONT, D.PLATE_X1
        h = D.PLATE_Z1 - D.PLATE_Z0
        self.plate = Box((x1 - x0) * mm, D.PLATE_T * mm, h * mm).at((x0 + x1) / 2 * mm, (D.PLATE_Y0 + D.PLATE_T / 2) * mm, D.PLATE_Z0 * mm)
        cx, cz = D.CENTRE * mm, D.WORM_Z * mm
        self.pilot = Holes(MOTOR.pilot_hole(), at=[xyz(x=cx, z=cz)]).through(self.plate.front)
        pat = [xyz(x=cx + u, z=cz + v) for u, v in MOTOR.pattern()]
        self.motor_holes = Holes(hole.clearance(M3_FLAT, seat="countersink"), at=pat).through(self.plate.back)
        self.follows(MOTOR, pilot=self.pilot, holes=self.motor_holes)
        self.fix = Holes(hole.clearance(M3_FLAT, seat="countersink"),
                         at=[xyz(x=D.POSTS[0][0] * mm, z=z * mm) for z in D.WALL_ZS]).through(self.plate.front)

    def checks(self):
        yield min_wall()


class Lid(Part):
    """The lid, 4mm, over the housing; the axle's top end slides in a blind hole under it, and four countersunk M3
    screws go down into the posts' inserts. Printed plate down (print_direction -z)."""

    material = "petg"
    print_direction = (0, 0, -1)

    def build(self):
        x0, x1 = D.X_FRONT, D.X_BACK
        y0, y1 = D.PLATE_Y1, D.Y_EAR
        self.plate = Box((x1 - x0) * mm, (y1 - y0) * mm, D.LID_T * mm).at((x0 + x1) / 2 * mm, (y0 + y1) / 2 * mm, D.LID_Z0 * mm)
        for i, (px, py) in enumerate(D.POSTS):
            self.add(f"screw_{i}", Holes(hole.clearance(M3_FLAT, seat="countersink"), at=[xyz(x=px * mm, y=py * mm)]
                                         ).through(self.plate.top))
        self.axle_hole = Holes(hole.bore(D.AXLE_D * mm, fit="slide"), depth=(D.AXLE_Z1 - D.LID_Z0 + 0.5) * mm,
                               at=[xyz(x=0 * mm, y=0 * mm)]).through(self.plate.bottom)

    def checks(self):
        yield min_wall()


__main_part__ = Housing
