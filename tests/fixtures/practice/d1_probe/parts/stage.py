"""A motorised focus stage for a USB microscope, printed in PETG on a 0.4mm nozzle (assembly of the pieces in this
folder).

Intake (given unless marked assumed):
- purpose: move a 32mm-diameter USB microscope tube up and down at least 60mm over a specimen, driven by a stepper;
- drive: NEMA 17 stepper -> flexible coupler -> bought-in Tr8x2 lead screw (8mm, 150mm long); the lead screw's brass
  flange nut is bolted to the carriage;
- guide: two 8mm steel rods, LM8UU bearings (two per rod, assumed: 24mm LM8UU each); travel at least 60mm vertically;
- clamp: the tube in a split ring, an M4 thumb screw against a captive nut;
- frame screws down to a flat base plate with M3 screws into nut traps;
- a 40 x 30mm control board on the back of the frame under a printed cover (its hole pattern is assumed: 33 x 23mm);
- every screw reachable with a screwdriver or hex key once assembled.

Pieces (five printed, in PETG): base plate, frame, motor plate, carriage, board cover. Bought in: motor, coupler, lead
screw and its flange nut, two rods, four LM8UU, the board, M3/M4 screws, heat-set inserts (M3), M3 nuts, the thumb
screw and its nut (see REPORT.md for the bill of materials).

Options considered:
1. motor on top of the frame, shaft down through a printed motor plate to a coupler, the lead screw hanging below it
   with its free end in a plain guide in the pedestal (chosen): the motor screws and the plate's screws are reachable
   from above or below with the carriage lowered, the carriage's weight bears on the nut flange, every printed piece
   prints flat or upright with round vertical holes;
2. motor at the bottom, shaft up: the motor body hangs below its plate and needs a cavity roofed over 42mm (a bridge
   no printer makes) or a raised frame; the lead screw's upper end then needs its own bearing.

Standard: NEMA ICS 16 frame 17 for the motor's face (motor_plate.py, the nema_motor card); ISO 273 screw holes
(hole.clearance), M3 heat-set inserts (the catalog's M3_HEATSET), Tr8x2 (ISO 2904) for the lead screw: bought in, so only
its 8mm major diameter and the nut's body are modelled.

Printing, each piece on its bed face (aicad export parts/stage.py --format stl --each, out/print/): base plate flat
on its underside; frame upright on its foot (the spine is a vertical wall: the load, the motor's weight and the
microscope's moment, runs along the layers, up the spine); motor plate motor face down (its counterbores open
upward); carriage upside down on its web, so the bearing bores, the nut bore and the tube ring are upright (the ring
flexes in the layers' plane when the thumb screw closes it); cover floor down. The carriage's weight bears
DOWN on the nut flange (compression through the web), never hangs from its four M3 screws.

Assembly: carriage down on the rods from above, rods through the plate into the pedestal; screw up from below through the
pedestal, through the nut (turn it), into the coupler; coupler on the motor's shaft. The carriage's `travel`
(0 to 70mm) places it; every check holds at travel 0 and 70 except the driver-room checks of the motor screws and of
the coupler's set screws, which need the carriage lowered (said below).

Screws, each reachable by a driver or hex key standing on its head (the `reach_*` tools, checked against every part):
4 M3x10 foot screws (down into nuts in the base plate, from above); 2 M3x14 plate-to-spine (from above); 4 M3x8
motor screws (up from below, heads in counterbores; lower the carriage); 4 M3x10 nut-flange screws (up from below,
beside the lead screw); 2 coupler set screws (from the front, carriage lowered); 1 M4 thumb screw (from the side);
2 M3x25 cover screws (from the back). The board's 4 M3x8 screws sit under the cover: lift it (2 screws) to reach them.
Departures from a skill's convention: the cover has no locating lip (it seats on the spine's flat back and its screws
carry it); no connector is declared on the board (the brief names none), the cable notch is a plain U.

Travel: the carriage's `travel` is its height above its lowest stop (0 to 70mm); the checks hold the whole stroke with
a swept envelope (`sweep`)."""
from aicad import (Assembly, M3, deg, Length, Pose, Tool, Box, check, gap, joint, mm, no_interference, screw_fits)
from parts.base_plate import BasePlate
from parts.bought import (Board, Bearing8, Coupler, FlangeNut, LeadScrew, Motor, ReachBack, ReachDown, ReachFront,
                          ReachLeft, ReachUp, Rod, Tube)
from parts.carriage import Carriage, HEIGHT as CARRIAGE_H, SCREW_Z, EAR_X
from parts.cover import Cover
from parts.dims import (BOARD_HOLES, COUPLER_BOTTOM, COUPLER_D, COUPLER_L, FRAME_W, MOTOR, PEDESTAL_H, PLATE_BOTTOM,
                        PLATE_T, PLATE_TOP, ROD_BOTTOM, ROD_L, ROD_X, SCREW_BOTTOM, SPINE_T, SPINE_Y0, TUBE_Y)
from parts.frame import BOARD_Z, FOOT_SCREWS, Frame, WING_T
from parts.motor_plate import MotorPlate

LOWEST = PEDESTAL_H + 2 * mm  # the carriage's lowest bottom: 2mm over the pedestal
STROKE = 70 * mm  # the stroke the stage is built for (at least 60mm asked)
HEAD_M3 = M3.head_h


class Sweep(Tool):
    """The room the carriage's housings, web and ring sweep through over the whole stroke: one box, not a piece."""
    height: Length = CARRIAGE_H + STROKE

    def build(self):
        self.body = Box(2 * (ROD_X + 10 * mm), 82 * mm, self.height).at(0 * mm, -31 * mm, 0 * mm)  # y -72..10


class Stage(Assembly):
    travel: Length = 0 * mm  # the carriage's height over its lowest stop, 0 to STROKE

    def build(self):
        z_c = LOWEST + self.travel
        self.base = BasePlate()
        self.frame = Frame()
        self.plate = MotorPlate().at(0 * mm, 0 * mm, PLATE_BOTTOM)
        self.motor = Motor().at(0 * mm, 0 * mm, PLATE_TOP)
        self.coupler = Coupler().at(0 * mm, 0 * mm, COUPLER_BOTTOM)
        self.screw = LeadScrew().at(0 * mm, 0 * mm, SCREW_BOTTOM)
        self.rods = Rod(length=ROD_L).at_each([Pose(sx * ROD_X, 0 * mm, ROD_BOTTOM) for sx in (-1, 1)])
        self.carriage = Carriage().at(0 * mm, 0 * mm, z_c)
        self.nut = FlangeNut()
        joint(self.carriage.nut, self.nut.seat)
        bearing_at = [Pose(sx * ROD_X, 0 * mm, z_c + dz) for sx in (-1, 1) for dz in (0.2 * mm, 27.8 * mm)]
        self.bearings = Bearing8().at_each(bearing_at)
        self.tube = Tube().at(0 * mm, TUBE_Y, z_c - 20 * mm)
        self.board = Board()
        joint(self.frame.board, self.board.mount, turn=0 * deg)  # 33 x 23mm: 0 or 180deg alike
        self.cover = Cover()
        joint(self.frame.cover, self.cover.seat)
        self.sweep = Sweep().at(0 * mm, 0 * mm, LOWEST)
        # the room a driver or hex key needs along each screw's axis, standing on its head
        self.reach_foot = ReachUp(radius=5 * mm, length=40 * mm).at_each(
            [Pose(x, y, WING_T + HEAD_M3) for x, y in FOOT_SCREWS])
        self.reach_plate = ReachUp(radius=4 * mm, length=30 * mm).at_each(
            [Pose(sx * 24 * mm, SPINE_Y0 + SPINE_T / 2, PLATE_TOP + HEAD_M3) for sx in (-1, 1)])
        self.reach_motor = ReachDown(radius=4 * mm, length=35 * mm).at_each(
            [Pose(u, v, PLATE_BOTTOM) for u, v in MOTOR.pattern()])
        self.reach_nut = ReachDown(radius=3 * mm, length=30 * mm).at_each(
            [Pose(sx * 5.657 * mm, sy * 5.657 * mm, z_c + 32.5 * mm) for sx in (-1, 1) for sy in (-1, 1)])
        self.reach_coupler = ReachFront(radius=2.5 * mm, length=40 * mm).at_each(
            [Pose(0 * mm, -COUPLER_D / 2, COUPLER_BOTTOM + dz) for dz in (6 * mm, 19 * mm)])
        self.reach_thumb = ReachLeft(radius=8 * mm, length=30 * mm).at(-EAR_X / 2, TUBE_Y - 26 * mm, z_c + SCREW_Z)
        cover_out = SPINE_Y0 + SPINE_T + self.cover.inner_depth + 2 * mm + HEAD_M3
        self.reach_cover = ReachBack(radius=4 * mm, length=30 * mm).at_each(
            [Pose(sx * 30 * mm, cover_out, BOARD_Z) for sx in (-1, 1)])

    def checks(self):
        solids = [self.base, self.frame, self.plate, self.motor, self.coupler, self.screw, self.rods, self.carriage,
                  self.nut, self.bearings, self.tube, self.board, self.cover]
        reaches = [self.reach_foot, self.reach_plate, self.reach_motor, self.reach_nut, self.reach_coupler,
                   self.reach_thumb, self.reach_cover]
        # the parts stand clear of each other (those that touch only by design are left out)
        yield no_interference(self.carriage, self.frame)
        yield no_interference(self.carriage, self.plate)
        yield no_interference(self.carriage, self.motor)
        yield no_interference(self.carriage, self.coupler)
        yield no_interference(self.carriage, self.screw)
        yield no_interference(self.carriage, self.rods)
        yield no_interference(self.carriage, self.nut)
        yield no_interference(self.carriage, self.bearings)
        yield no_interference(self.carriage, self.cover)
        yield no_interference(self.nut, self.screw)
        yield no_interference(self.coupler, self.motor)
        yield no_interference(self.coupler, self.screw)
        yield no_interference(self.coupler, self.plate)
        yield no_interference(self.motor, self.plate)
        yield no_interference(self.rods, self.frame)
        yield no_interference(self.rods, self.plate)
        yield no_interference(self.rods, self.bearings)
        yield no_interference(self.screw, self.frame)
        yield no_interference(self.tube, self.carriage)
        yield no_interference(self.tube, self.frame)
        yield no_interference(self.tube, self.plate)
        yield no_interference(self.tube, self.base)
        yield no_interference(self.plate, self.frame)
        yield no_interference(self.frame, self.base)
        yield no_interference(self.board, self.frame)
        yield no_interference(self.board, self.cover)
        yield no_interference(self.cover, self.frame)
        # the whole stroke: the carriage's swept envelope against what stands still
        for other in (self.frame, self.plate, self.motor, self.coupler, self.cover, self.base, self.board):
            yield no_interference(self.sweep, other, name=f"the carriage's whole stroke clears {other.name}")
        # the room between the pedestal's top and the coupler's bottom holds the carriage, its 70mm stroke and
        # the 2mm stops at each end (measured on the placed parts)
        yield gap(self.frame.pedestal_top, self.coupler.bottom, at_least=CARRIAGE_H + STROKE + 4 * mm,
                  name="the pedestal's top to the coupler's bottom holds the carriage, a 70mm stroke and 2mm stops")
        yield check("the stroke is at least the 60mm asked", STROKE >= 60 * mm)
        # the motor screws (M3x8, up from below, head in a 3.2mm counterbore): the plate's 4.8mm above the counterbore
        # floor, then the motor's threads, which are 4.5mm deep (the nema_motor card's `tapped`), engaged at least 1d
        engaged = 8 * mm - (PLATE_T - (M3.head_h + 0.2 * mm))
        yield check("the motor screws (M3x8) engage 1d to the threads' depth (3mm to 4.5mm)",
                    M3.d <= engaged <= MOTOR.tapped)
        # the foot screws (M3x10, down from the wing's top): wing 6mm, then the nut's trap
        yield check("the foot screws (M3x10) pass the wing (6mm) and the 3mm trap, 1mm to spare past the nut",
                    10 * mm >= WING_T + (M3.nut_h + 0.6 * mm) + 1 * mm)
        # screws: lengths against their holes
        yield screw_fits(M3, 14 * mm, through=self.plate.spine_screws, into=self.frame.plate_inserts)
        yield screw_fits(M3, 8 * mm, through=self.board.mounting, into=self.frame.board_inserts)
        yield screw_fits(M3, 10 * mm, through=self.nut.holes, into=self.carriage.nut_pilots)
        yield screw_fits(M3, 25 * mm, through=self.cover.screw_left, into=self.frame.cover_insert_left)
        yield screw_fits(M3, 25 * mm, through=self.cover.screw_right, into=self.frame.cover_insert_right)
        # every screw's room, against every part (the reach standing on its head touches only its own part's face)
        for r in reaches:
            for part in solids:
                yield no_interference(r, part, name=f"driver room {r.name} clear of {part.name}")


__main_part__ = Stage
