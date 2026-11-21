"""A motorised focus stage for a USB microscope, printed in PETG (D1's reference example): a NEMA 17 on a plate at
the top of a spine drives a Tr8x2 lead screw through a helical coupler; the screw's T8 nut, under the carriage,
lifts it on two 8mm rods and four LM8UU over 70mm. Every bought-in part is an aicad.parts part (no size from memory);
the frame screws down to a base plate's nut traps. `aicad build parts/stage.py -o travel=70mm` raises the carriage.

Intake (assumed: this is an example): a USB microscope (about 100g) on the carriage, moved 70mm up and down; a NEMA
17 stepper (40mm body), a 5 x 8mm helical coupler, a Tr8x2 screw (2mm a turn: it holds its height unpowered), two
8mm rods and four LM8UU; PETG on a 0.4mm nozzle (the motor runs warm); M3 screws throughout.
Options: a lead screw (chosen: it holds the carriage's height with the motor off) or a GT2 belt (faster, but a
vertical axis falls when unpowered); the motor above the frame (chosen: its body needs no cavity, and the base stays
flat) or below (its body under the foot, which then stands on legs); two LM8UU per rod (chosen: a 52mm carriage
does not rock on the rods) or one (shorter, as the building-mechanisms skill's example).
Printing: the frame on its foot, the motor plate motor face down, the carriage upright (its lower pockets' lips and
its pilots' roofs short bridges, allowed on those features), the base plate flat: every hole upright.

building-mechanisms: bought-in (aicad.parts throughout; the coupler and the T8 nut are vendor-typical); guide-rods
(the left rod pressed, the right sliding; the bearings in shouldered pockets, under seat 4mm); lead-screw (fixed
at the coupler only, its free end in a loose guide); motor-mount (the nema_motor card, M3x8 into 4.5mm threads,
PETG); stroke (the screw drives a mech.Slide: turns over its 70mm range); reach (the foot, spine and motor screws
and the coupler's set screws, turned to the front, clear of the rods and the spine; the motor's screws come up from
below, reached with the carriage lowered, at=slide.to(0): raised, the carriage blocks them; the nut's four M3 are
driven at the bench, before the lead screw goes through the nut: in place the screw and the foot block the key);
nut-traps (the base plate's, top-loaded, opening away from the bed); load-path (the nut's flange under the
carriage); cables (none modelled: the stage stands alone, its motor's lead to a driver beside it)."""
from aicad import (M3, Assembly, Box, Holes, Length, Part, Pose, deg, hole, joint, mm, no_interference, reach,
                   screw_fits)
from aicad.kits import mech
from aicad.kits.mech import Coupler, FlangeNut, LeadScrew, LinearBearing, Nema, Rod
from parts.carriage import Carriage
from parts.frame import FOOT, ROD_X, Frame
from parts.plate import MotorPlate

LOWEST = 16 * mm  # the carriage's underside at travel 0: its nut's flange 4.5mm over the foot
STROKE = 70 * mm


class BasePlate(Part):
    """140 x 80 x 6mm, z -6..0: four M3 nut traps from its top under the frame's foot holes."""

    def build(self):
        self.slab = Box(140 * mm, 80 * mm, 6 * mm).at(0 * mm, 10 * mm, -6 * mm)
        self.traps = Holes(hole.nut_trap(M3), at=FOOT).through(self.slab.top)


class Stage(Assembly):
    travel: Length = 0 * mm

    def build(self):
        self.base = BasePlate()
        self.frame = Frame()
        self.plate = MotorPlate().at(0 * mm, 0 * mm, 200 * mm)
        self.motor = Nema(17, length=40 * mm)
        joint(self.plate.motor_seat, self.motor.face)
        self.coupler = Coupler(5 * mm, 8 * mm)
        joint(self.motor.shaft_tip, self.coupler.seat_a, turn=-90 * deg)  # its set screws to the front: reach
        self.screw = LeadScrew("Tr8x2", 175 * mm)
        joint(self.coupler.seat_b, self.screw.top)
        self.rods = Rod(8 * mm, length=206 * mm).at_each([Pose(sx * ROD_X, 0 * mm, 2 * mm) for sx in (-1, 1)])
        z = LOWEST + self.travel
        self.carriage = Carriage().at(0 * mm, 0 * mm, z)
        self.bearings = LinearBearing("LM8UU").at_each(
            [Pose(sx * ROD_X, 0 * mm, z + dz) for sx in (-1, 1) for dz in (0 * mm, 28 * mm)])
        self.nut = FlangeNut("T8")
        joint(self.carriage.nut, self.nut.flange)

    def checks(self):
        slide = mech.Slide(self.carriage, along="+z", range=(0 * mm, STROKE), at=self.travel,
                           carried=[self.bearings, self.nut], rides=[self.rods, self.screw])
        train = mech.Train([(mech.LeadScrewPair(self.screw, self.nut), self.screw, slide)])
        yield mech.turns_ok(self, train)  # the rest of the slide's range: 0 to 70mm from travel 0
        yield screw_fits(M3, 12 * mm, through=self.frame.foot_screws, into=self.base.traps)
        yield screw_fits(M3, 8 * mm, through=self.plate.motor_screws, into=self.motor.screw_holes)
        yield screw_fits(M3, 10 * mm, through=self.nut.holes, into=self.carriage.nut_pilots)
        yield screw_fits(M3, 14 * mm, through=self.plate.spine_screws, into=self.frame.plate_inserts)
        yield reach(self.frame.foot_screws)
        yield reach(self.plate.spine_screws)
        yield reach(self.plate.motor_screws, at=slide.to(0 * mm))
        yield reach([self.coupler.set_a, self.coupler.set_b])
        yield no_interference(self.carriage, self.frame)
        yield no_interference(self.motor, self.plate)


__main_part__ = Stage
