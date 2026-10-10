"""A motorised focus stage for a USB microscope, printed in PETG: a NEMA 17 on a plate at the top of a spine drives a
Tr8x2 lead screw (150mm) through a 5 x 8mm helical coupler; the screw's T8 flange nut, under the carriage, lifts it
70mm (the brief asks for 60 at least) on two 8mm rods and four LM8UU. The carriage's front clamp holds the 32mm tube
with an M4 thumb screw against a captive nut. The frame screws down to a flat base plate (M3 into nut traps); a 40 x
30mm control board sits on the spine's back under a printed cover.

Intake: purpose a microscope focus stage, 60mm of travel at least (given); a USB microscope with a 32mm tube, about
100g (given, mass assumed); NEMA 17 stepper, Tr8x2 x 150mm lead screw and a brass flange nut, LM8UU bearings, 8mm
steel rods (given); PETG on a 0.4mm nozzle (given); the control board 40 x 30mm with M3 holes on a 34 x 24mm rectangle
and 6mm of parts on top (the holes and height assumed); a 5 x 8mm helical coupler and a T8 nut (given, sizes
vendor-typical); a 40mm motor body (assumed); plain, no frills (assumed).
Options: a lead screw (chosen: it holds its height with the motor off and gives 2mm a turn) or a GT2 belt (faster,
but a vertical axis falls unpowered); the motor above the plate (chosen: no cavity, the base stays flat) or below (a
raised frame); a slit ring clamp with an M4 thumb screw and a captive nut (chosen: it grips the whole tube without
marking it, and its screw is reached from the side) or a grub screw straight into the tube (cheaper, marks and tilts
the tube). aicad compare of the stage at travel 0 and 70mm is in REPORT.md. The mechanism follows examples/stage
(read as the skill's reference).
Printing: the frame on its foot (spine up), the motor plate motor face down, the carriage upright (its lower
pockets' lips and its pilots' roofs short bridges, allowed on those features; no bed chamfer on the carriage: its
bed face is two merged blocks cut by pockets and pilots), the base plate flat, the cover back wall down (boss and
holes upright); foot, base plate and cover carry a 0.4mm bed chamfer.

building-mechanisms:
- bought-in: Nema, Coupler, LeadScrew, FlangeNut, Rod, LinearBearing are aicad.parts parts; the coupler and the T8
  nut are vendor-typical sizes.
- guide-rods: the left rod pressed into the foot (fixed), the right one sliding there, both sliding through the
  motor plate.
- bearing-retention: four LM8UU, two per rod pressed in from either end against a 4mm lip (shouldered pockets,
  28mm each); under-seat checks pass.
- lead-screw: fixed at the coupler only; its lower end in a loose 8mm guide in the foot.
- motor-mount: the plate follows the nema_motor card, M3x8 into the motor's 4.5mm threads; PETG.
- stroke: mech.turns(self, train) over the slide's whole 0 to 70mm range.
- reach: foot, spine and cover screws pass reach() as built; the coupler's set screws, turned to the front, pass with the carriage lowered (at=slide.to(0): raised it blocks them); the thumb screw passes with a thumb_screw
  zone. The motor plate's four screws come up from below, reached at carriage 0 with a key held by its short arm
  (hex_key(room=18mm)): the microscope's tube is in the way of a full-length key. The flange nut's four M3 are
  reached at the top of the stroke with a ball-end key held 35mm up its arm (ball_key(room=35mm), tilted away from
  the lead screw), the conservative hand zone being blocked by the screw at 8mm from them. The control board's four
  M3 sit under the cover and are reached with the cover off (the cover's two screws are the ones checked in place).
- nut-traps: the base plate's M3 traps are top-loaded, open away from the bed. The M4 captive nut drops in from
  the carriage's top through a slot (printed upright, the slot open to the top).
- load-path: the T8 flange sits under the carriage; the carriage bears on it.
"""
from aicad import (M3, M4, Chamfer, ball_key, check, hex_key, thumb_screw, Assembly, Box, Holes, Length, Part, Pose, deg, hole, joint, mm, no_interference, reach,
                   screw_fits)
from aicad.kits import mech
from aicad.parts import Coupler, FlangeNut, LeadScrew, LinearBearing, Nema, Rod
from parts.carriage import CLAMP_HALF, NUT_INSET, TUBE_Y, Carriage
from parts.board import ControlBoard, Cover
from parts.frame import FOOT, PLATE_Z, ROD_X, Frame
from parts.plate import MotorPlate
from parts.microscope import Microscope

LOWEST = 16 * mm
STROKE = 70 * mm


class BasePlate(Part):
    def build(self):
        self.slab = Box(140 * mm, 130 * mm, 6 * mm).at(0 * mm, -20 * mm, -6 * mm)
        self.bed_edge = Chamfer(0.4 * mm, edges_of=self.slab.bottom)
        self.traps = Holes(hole.nut_trap(M3), at=FOOT).through(self.slab.top)


class Stage(Assembly):
    travel: Length = 0 * mm

    def build(self):
        self.base = BasePlate()
        self.frame = Frame()
        self.plate = MotorPlate().at(0 * mm, 0 * mm, PLATE_Z)
        self.motor = Nema(17, length=40 * mm)
        joint(self.plate.motor_seat, self.motor.face)
        self.coupler = Coupler(5 * mm, 8 * mm)
        joint(self.motor.shaft_tip, self.coupler.seat_a, turn=-90 * deg)
        self.screw = LeadScrew("Tr8x2", 150 * mm)
        joint(self.coupler.seat_b, self.screw.top)
        self.rods = Rod(8 * mm, length=PLATE_Z + 8 * mm - 2 * mm).at_each([Pose(sx * ROD_X, 0 * mm, 2 * mm) for sx in (-1, 1)])
        z = LOWEST + self.travel
        self.carriage = Carriage().at(0 * mm, 0 * mm, z)
        self.bearings = LinearBearing("LM8UU").at_each(
            [Pose(sx * ROD_X, 0 * mm, z + dz) for sx in (-1, 1) for dz in (0 * mm, 28 * mm)])
        self.nut = FlangeNut("T8")
        joint(self.carriage.nut, self.nut.flange)
        self.pcb = ControlBoard()
        joint(self.frame.board, self.pcb.mount, turn=0 * deg)
        self.microscope = Microscope().at(0 * mm, TUBE_Y, z + 10 * mm)
        self.cover = Cover()
        joint(self.frame.cover_seat, self.cover.seat)

    def checks(self):
        slide = mech.Slide(self.carriage, along="+z", range=(0 * mm, STROKE), at=self.travel,
                           carried=[self.bearings, self.nut, self.microscope], rides=[self.rods, self.screw])
        train = mech.Train([(mech.LeadScrewPair(self.screw, self.nut), self.screw, slide)])
        yield mech.turns(self, train)
        yield screw_fits(M3, 12 * mm, through=self.frame.foot_screws, into=self.base.traps)
        yield screw_fits(M3, 8 * mm, through=self.plate.motor_screws, into=self.motor.screw_holes)
        yield screw_fits(M3, 10 * mm, through=self.nut.holes, into=self.carriage.nut_pilots)
        yield screw_fits(M3, 14 * mm, through=self.plate.spine_screws, into=self.frame.plate_inserts)
        yield screw_fits(M3, 8 * mm, through=self.pcb.holes, into=self.frame.board_pilots)
        yield screw_fits(M3, 20 * mm, through=self.cover.screws, into=self.frame.cover_inserts)
        yield reach(self.frame.foot_screws)
        yield reach(self.plate.spine_screws)
        yield reach(self.plate.motor_screws, tool=hex_key(room=18 * mm), at=slide.to(0 * mm))
        yield reach([self.coupler.set_a, self.coupler.set_b], at=slide.to(0 * mm))
        yield reach(self.cover.screws)
        yield reach(self.carriage.thumb, tool=thumb_screw(20 * mm))
        yield reach(self.nut.holes, tool=ball_key(room=35 * mm), at=slide.to(STROKE))
        nut_near = CLAMP_HALF - NUT_INSET - (M4.nut_h + 0.5 * mm)  # the captive nut's face toward the screw's head
        yield check("the M4x35 thumb screw (head on the left face, x -20) passes the whole nut and stops inside the clamp",
                    nut_near + (M4.nut_h + 0.5 * mm) <= -CLAMP_HALF + 35 * mm <= CLAMP_HALF)
        yield no_interference(self.carriage, self.frame)
        yield no_interference(self.motor, self.plate)
        yield no_interference(self.cover, self.pcb)
        yield no_interference(self.microscope, self.carriage)


__main_part__ = Stage
