"""A motorised linear slide's drive and clamp, printed in PETG (G2a): a stepper's worm turns a 30-tooth wheel 30:1,
a 24-tooth pinion on the wheel's shaft drives a rack, and an M10 thumb screw in a printed nut clamps it. One `travel`
parameter places every member through the train (`aicad build parts/slide.py -o travel=20mm`), and the checks prove
the drive meshes and turns over its motion and the clamp's threads mate (aicad help gears, aicad help threads).

Intake (assumed: this is an example): a 30:1 worm drive from a stepper motor's 5mm D-shaft (4.5mm across its
flat, typical), the wheel and the pinion on one 8mm D-cut shaft (7.5mm across its flat, typical: check the shaft's
drawing), a rack travelling 40mm each way of its middle, an M10 printed clamp; PETG on a 0.4mm nozzle, light hand
loads (no torque rating). The motor, the shafts, the housing and the rail carry nothing this example shows and are left out.
Options: the module 1.5mm (1mm is the FDM floor); one start, 30:1 (a 6.12deg lead angle: self-locking possible,
never guaranteed); a plain helical wheel (point contact, as printed worm drives use; a throated wheel is not in
aicad); a 24-tooth pinion (113mm of rack per wheel turn, so 3.77mm per worm turn); M10 for the clamp, not M6 or M8:
at the default 0.2mm [fits] thread an M10 keeps half its thread's depth engaged.
Printing: the wheel and the pinion flat; the rack on its side; the worm on its end (its flanks overhang: allowed);
the thumb screw knob down and the nut on a face, their threads vertical."""
from aicad import (Assembly, Cylinder, Extrude, Holes, Length, Part, Sketch, Thread, deg, fit, hole, mm,
                   no_interference, thread, threads_mate)
from aicad.kits import mech

DRIVE = mech.WormPair(module=1.5*mm, starts=1, wheel_teeth=30, worm_d=14*mm)  # 30:1, a 29.5mm, lead angle 6.12deg
PINION = mech.GearSpec(24, 1.5*mm)
RACK = mech.Mesh(PINION, mech.RackSpec.of(PINION))  # 113mm of rack per pinion turn
M10 = thread.metric("M10")
NUT = thread.nut_hex(M10)  # ISO 4032: 16mm across flats, 8.4mm thick
WIDTH = 8*mm
RACK_LENGTH = 120*mm
MOTOR_D, MOTOR_FLAT = 5*mm, 4.5*mm  # the stepper's D-shaft: its diameter and the size across its flat
SHAFT_D, SHAFT_FLAT = 8*mm, 7.5*mm  # the wheel's D-cut shaft


def d_bore(d, flat):
    """A D-bore for a shaft of diameter d, flat across its flat: fit(d, "clearance"), the flat grown by as much."""
    bore_d = fit(d, "clearance")
    return Sketch.d_shape(bore_d, flat + (bore_d - d))


class ThumbScrew(Part):
    """An M10 thumb screw: a 30mm knob, 15mm of thread on its top."""

    def build(self):
        self.knob = Cylinder(15*mm, 8*mm)
        self.thread = Thread(M10, 15*mm).on(self.knob.top)
        self.allow("potential-overhang", on=self.thread, reason="a 60deg thread's flank, as on any printed screw")


class Nut(Part):
    """A printed M10 nut: ISO 4032's hex, tapped through."""

    def build(self):
        self.body = Extrude(Sketch.polygon(6, across_flats=NUT.across_flats), NUT.thickness)
        self.tapped = Holes(hole.tapped(M10)).through(self.body.end)
        self.allow("potential-overhang", on=self.tapped, reason="an internal thread's flank, as in any printed nut")


class Slide(Assembly):
    travel: Length = 0*mm  # the rack's travel from its middle: -40 to 40mm

    def build(self):
        self.worm_axis = DRIVE.worm_frame()
        self.worm = mech.Worm(DRIVE, 30*mm, bore=d_bore(MOTOR_D, MOTOR_FLAT))
        self.wheel = mech.WormWheel(DRIVE, WIDTH, bore=d_bore(SHAFT_D, SHAFT_FLAT))
        self.pinion = mech.SpurGear(PINION, WIDTH, bore=d_bore(SHAFT_D, SHAFT_FLAT))
        self.rack = mech.Rack(PINION, RACK_LENGTH, 10*mm)
        train = self.train()
        # the rack's origin (its end) RACK_LENGTH/2 behind the pinion at travel 0: its middle meets the pinion
        poses = train.poses(train.input_at(self.rack, self.travel - RACK_LENGTH / 2))
        self.worm.on(self.worm_axis, turn=poses[self.worm].turn)
        self.wheel.at(poses[self.wheel])
        self.pinion.at(poses[self.pinion])
        self.rack.at(poses[self.rack])
        self.allow("potential-overhang", on=self.worm, reason="the worm prints on its end: its flanks overhang")
        self.screw = ThumbScrew().at(-40*mm, 40*mm, -2*mm)
        self.nut = Nut().at(-40*mm, 40*mm, 8*mm)

    def train(self):
        return mech.Train([(DRIVE, self.worm, self.wheel), (RACK, self.pinion, self.rack, -90*deg)],
                          same_shaft=[(self.wheel, self.pinion, 6*mm)])

    def checks(self):
        yield from DRIVE.checks()
        yield from RACK.checks()
        yield mech.meshes(self.worm, self.wheel, DRIVE)
        yield mech.meshes(self.pinion, self.rack, RACK)
        yield mech.turns(self, self.train(), also=[(self.worm, self.rack), (self.worm, self.pinion)])
        yield threads_mate(self.screw.thread, self.nut.tapped)
        yield no_interference(self.wheel, self.pinion)
        yield no_interference(self.wheel, self.rack)


__main_part__ = Slide
