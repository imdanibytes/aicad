"""A motorised linear slide printed in PETG on a 0.4mm nozzle: a NEMA 17 stepper turns a worm, the worm a 30-tooth wheel
(30:1), a 24-tooth pinion on the wheel's shaft drives a 49-tooth rack, and the rack carries a carriage along a printed
rail through 154mm; a printed M10 thumb screw in the carriage clamps it to the rail. One `travel` param places every
member through the gear train (`aicad build parts/slide.py -o travel=-30mm`), and the checks prove the drive meshes and
turns, the rack, carriage and screw clear everything over the whole stroke, and the clamp's threads mate.

Intake. Given: FDM, 0.4mm nozzle, PETG; NEMA 17 stepper with a 5mm D-shaft; a worm and a worm wheel at about 30:1; a spur
pinion on the wheel's shaft and a straight rack fixed to a carriage; at least 150mm of travel along a printed rail; the
carriage clamped by a printed thumb screw with an M10 thread into a printed nut; a housing for the motor, the worm and
the wheel shaft; 608 bearings or plain bushings (my choice); show the gears mesh and the full travel. Assumed: a 250mm
bed ([fdm] build_volume in project.toml: the rack is 231mm, aicad's default bed is 220mm); the motor's body (42.3mm
square, 40mm long) and a long 5mm D-shaft (48.5mm past its pilot boss: a stock motor's is 22-24mm, see below); an 8mm
D-cut shaft for the wheel train (flat 7.5mm across, typical); light hand loads, no torque rating; the motor's 4.5mm
flat across the 5mm D (typical).

Options considered. (1) The worm on a stock motor's short shaft: the wheel's rim stands 24mm off the worm's mesh point
along the motor axis, and the motor's 42mm flange must stay clear of it, so the shaft would end at the worm's middle
and carry half of it: rejected for a long-shaft motor with the far end of the shaft in a plain printed bushing (the
pier in the base), which also takes the worm's side load off the motor's bearing. (2) 608 bearings or printed bushings
for the wheel's shaft: 608 bearings chosen (8mm bore on the 8mm D-cut shaft, one in the base's pedestal, one in the
lid), the wheel and pinion axial positions held by printed spacers; the worm's tip runs in a printed bushing (a
5mm "slide" bore). (3) Rack on its back vs. its side, carriage under or over the rail: the rack's back is fixed to the
carriage's skirt, the carriage rides on top of the rail with its M10 clamp pressing down on the rail's top.

Layout. World axes: the wheel's shaft is z through the origin, the worm's axis y at x = 29.5mm (the centre distance),
the rack along x at y = -18 (pitch line), z 6 to 14. The wheel's mid-plane is z = 0, the pinion z 6 to 14 above it.
The housing box is x -30 to 44, y -34 to 32; the rack passes through two open-topped notches in its x walls, closed
by the lid; the carriage runs on the -x side, the rail bolted to an ear of the housing there. The carriage is at the
rack's -x end, so it stops 1.9mm short of the rail's flange when the rack is fully in, 154mm of stroke from
fully out (the rack's far end 7mm past the pinion). `travel` is the rack's middle from the pinion, -108.45mm when
the carriage is fully out (where it is built, so the stroke check sweeps the whole way).

Printing. Base: floor down (its 6mm +y plate stands up). Lid: plate down, boss and seat up. Wheel, pinion and spacers
flat; rack on its side (230mm on a 250mm bed); the worm on its end (its flanks overhang: allowed); the carriage web
down, the tapped hole vertical; the thumb screw knob down, its thread vertical; the rail flat, its flange standing.
Bed chamfers on the base, lid and rail; none on the gears (a 0.5mm chamfer takes most of a 1.5mm-module tooth's top
land), the carriage and the screw (their holes mate flat with threads).

Departures from the skills, and what aicad could not model: the rack is a ready-made part, so the carriage is not
screwed to it (no holes can be cut in it): an end plate behind the rack's end takes its pull when it runs out and
the other way it is bonded (cyanoacrylate or a PETG weld); the shaft's axial retention (E-clips or collars) and the
carriage's lift-off retention are not modelled; the rail is a cantilever 190mm long (a fixed foot at its free end
would stiffen it)."""
from aicad import (Assembly, check, Cylinder, Extrude, Length, M3_FLAT, Part, Pose, Sketch, deg, fit, joint, mm, no_interference,
                   screw_fits, threads_mate)
from aicad.kits import mech
from parts.carriage import RAIL_X0, Carriage, Rail, ThumbScrew
from parts.housing import Base, Lid
from parts.hw import MOTOR_D, MOTOR_FLAT, SHAFT_D, SHAFT_FLAT, Bearing608, DShaft, Stepper
from parts.layout import DRIVE, GEAR_W, PINION, RACK, RACK_H, RACK_LEN, WORM_LEN

STROKE = 154*mm  # the carriage's travel, end to end
REACH = 7*mm  # the rack's end past the pinion's centre when the carriage is fully out
START = REACH - RACK_LEN / 2  # `travel` (the rack's middle, from the pinion) with the carriage fully out
Z_SHAFT0, Z_SHAFT1 = -17*mm, 27*mm  # the shaft's ends: the lower bearing's foot, the upper bearing's top


def d_bore(d, flat):
    """A D-bore for a shaft of diameter d, flat across its flat: fit(d, "clearance"), the flat grown by as much."""
    bore_d = fit(d, "clearance")
    return Sketch.d_shape(bore_d, flat + (bore_d - d))


class Spacer(Part):
    """A printed spacer ring on the D-shaft, between a gear or bearing and its neighbour."""

    length: Length = 6*mm
    od: Length = 11*mm

    def build(self):
        self.ring = Extrude(Sketch.circle(self.od / 2), self.length)
        self.bore = Extrude(d_bore(SHAFT_D, SHAFT_FLAT).on(self.ring.end), None, cut=True)


class Slide(Assembly):
    travel: Length = START  # the rack's middle from the pinion's centre: START is the carriage fully out

    def build(self):
        self.base = Base()
        self.lid = Lid()
        self.rail = Rail()
        self.worm_axis = DRIVE.worm_frame()
        self.worm = mech.Worm(DRIVE, WORM_LEN, bore=d_bore(MOTOR_D, MOTOR_FLAT))
        self.wheel = mech.WormWheel(DRIVE, GEAR_W, bore=d_bore(SHAFT_D, SHAFT_FLAT))
        self.pinion = mech.SpurGear(PINION, GEAR_W, bore=d_bore(SHAFT_D, SHAFT_FLAT))
        self.rack = mech.Rack(PINION, RACK_LEN, RACK_H)
        self.carriage = Carriage()
        joint(self.rack.back, self.carriage.mount, offset=(0*mm, 0*mm, 0*mm))
        self.screw = ThumbScrew()
        joint(self.carriage.lock, self.screw.seat, offset=(0*mm, 0*mm, 1.5*mm))
        train = self.train()
        poses = train.poses(train.input_at(self.rack, self.travel - RACK_LEN / 2))
        self.worm.on(self.worm_axis, turn=poses[self.worm].turn)
        self.wheel.at(poses[self.wheel])
        self.pinion.at(poses[self.pinion])
        self.rack.at(poses[self.rack])
        self.allow("potential-overhang", on=self.worm, reason="the worm prints on its end: its flanks overhang")
        # bought in: the stepper (its shaft flat turned with the worm's bore), the wheel train's shaft and bearings
        self.motor = Stepper(flat_turn=poses[self.worm].turn).on(self.worm_axis)
        turn = poses[self.wheel].turn
        self.shaft = DShaft().at(Pose(0*mm, 0*mm, 0*mm, turn=turn))
        self.bearing_low = Bearing608().at(0*mm, 0*mm, Z_SHAFT0)
        self.bearing_up = Bearing608().at(0*mm, 0*mm, Z_SHAFT1 - 7*mm)
        self.spacer_low = Spacer(length=6*mm).at(Pose(0*mm, 0*mm, -10*mm, turn=turn))
        self.spacer_mid = Spacer(length=2*mm, od=12*mm).at(Pose(0*mm, 0*mm, 4*mm, turn=turn))
        self.spacer_up = Spacer(length=6*mm).at(Pose(0*mm, 0*mm, 14*mm, turn=turn))

    def train(self):
        return mech.Train([(DRIVE, self.worm, self.wheel), (RACK, self.pinion, self.rack, -90*deg)],
                          same_shaft=[(self.wheel, self.pinion, 6*mm)],
                          carried=[(self.carriage, self.rack), (self.screw, self.rack)])

    def checks(self):
        train = self.train()
        yield from DRIVE.checks()
        yield from RACK.checks()
        yield mech.meshes(self.worm, self.wheel, DRIVE)
        yield mech.meshes(self.pinion, self.rack, RACK)
        yield mech.turns(self, train, also=[(self.worm, self.rack), (self.worm, self.pinion), (self.worm, self.base),
                                            (self.wheel, self.base), (self.pinion, self.base), (self.pinion, self.lid)])
        # the whole stroke, from where the slide is built (the carriage fully out), both ends sampled, a sample
        # per ~5mm: the rack, the carriage and the screw (carried) past the housing, the rail and the worm
        if self.travel < START + STROKE:
            yield mech.turns(self, train, over=train.input_for(self.rack, START + STROKE - self.travel), steps=32,
                             also=[(self.rack, self.base), (self.rack, self.lid), (self.rack, self.worm),
                                   (self.carriage, self.base), (self.carriage, self.lid), (self.carriage, self.rail),
                                   (self.screw, self.base), (self.screw, self.rail)],
                             name="stroke")
        yield threads_mate(self.screw.thread, self.carriage.tapped)
        yield screw_fits(M3_FLAT, 10*mm, through=self.lid.screws_back, into=self.base.pilots_back)
        yield screw_fits(M3_FLAT, 10*mm, through=self.lid.screws_front, into=self.base.pilots_front)
        yield check("the carriage's stroke is at least the 150mm asked for", STROKE >= 150*mm)
        yield check("the drive is 30:1", DRIVE.ratio == 30)
        yield check("the rail carries the carriage's channel over the whole stroke (its free end past the rack's start)",
                    RAIL_X0 <= START - RACK_LEN / 2)
        yield no_interference(self.wheel, self.pinion)
        for a, b in [(self.base, self.lid), (self.base, self.motor), (self.base, self.shaft), (self.base, self.bearing_low),
                     (self.lid, self.bearing_up), (self.lid, self.shaft), (self.lid, self.motor),
                     (self.bearing_low, self.shaft), (self.bearing_up, self.shaft), (self.worm, self.motor),
                     (self.wheel, self.shaft), (self.pinion, self.shaft), (self.spacer_low, self.shaft),
                     (self.spacer_mid, self.shaft), (self.spacer_up, self.shaft), (self.base, self.spacer_low),
                     (self.lid, self.spacer_up), (self.base, self.spacer_mid), (self.rail, self.base),
                     (self.carriage, self.rail), (self.screw, self.rail), (self.screw, self.carriage),
                     (self.rack, self.carriage), (self.lid, self.wheel), (self.base, self.wheel),
                     (self.base, self.pinion), (self.base, self.worm), (self.base, self.rack), (self.lid, self.rack)]:
            yield no_interference(a, b)


__main_part__ = Slide
