"""A motorised linear slide's drive, carriage and clamp, printed in PETG (G2a): a stepper's worm turns a 30-tooth
wheel 30:1, a 24-tooth pinion on the wheel's shaft drives a rack, the rack carries a carriage beside a fixed rail, and
an M10 thumb screw in the carriage's tapped hole locks it against the rail. One `travel` parameter places every
member through the train (`aicad build parts/slide.py -o travel=20mm`), and the checks prove the drive meshes and
turns, the carriage clears the rail over the whole stroke, and the clamp's threads mate (aicad help gears, aicad
help threads).

Intake (assumed: this is an example): a 30:1 worm drive from a stepper motor's 5mm D-shaft (4.5mm across its
flat, typical), the wheel and the pinion on one 8mm D-cut shaft (7.5mm across its flat, typical: check the shaft's
drawing), a rack travelling 40mm each way of its middle, an M10 printed clamp; PETG on a 0.4mm nozzle, light hand
loads (no torque rating). The motor, the shafts and the housing carry nothing this example shows and are left out;
the rail stands for the guide the carriage runs along.
Options: the module 1.5mm (1mm is the FDM floor); one start, 30:1 (a 6.12deg lead angle: self-locking possible,
never guaranteed, hence the clamp); a plain helical wheel (point contact, as printed worm drives use; a throated
wheel is not in aicad); a 24-tooth pinion (113mm of rack per wheel turn, so 3.77mm per worm turn); M10 for the
clamp, not M6 or M8: at the default 0.2mm [fits] thread an M10 keeps half its thread's depth engaged, and has room
for more clearance.
Proof: the slide is built at the stroke's start (travel -40mm); one check turns the train over one period (the teeth
mesh), another over the whole 80mm stroke, both ends sampled, the carriage and the screw carried by the rack past
the rail and the wheel.
Printing: the wheel and the pinion flat; the rack on its side; the worm on its end (its flanks overhang: allowed);
the carriage on its face, its tapped hole vertical; the thumb screw knob down, its thread vertical.
building-mechanisms: stroke (mech.turns(self, train) over the whole 80mm stroke, the carriage carried past the rail
and the wheel); bought-in (the stepper is left out: its 5mm D-shaft only, typical, not an aicad.parts Nema); n/a:
guide-rods (one fixed rail, no rods or linear bearings), lead-screw (a rack and pinion), motor-mount (the motor is
left out), reach (the only screw is the M10 thumb screw, turned by its knob), nut-traps (the clamp's thread is tapped
in the carriage), load-path (nothing hangs from a screw) and cables (the motor is left out)."""
from aicad import (Assembly, Cylinder, Datum, Extrude, Holes, Length, Part, Sketch, Thread, deg, fit, hole, joint,
                   mm, no_interference, thread, threads_mate)
from aicad.kits import mech

DRIVE = mech.WormPair(module=1.5*mm, starts=1, wheel_teeth=30, worm_d=14*mm)  # 30:1, centre distance 29.5mm
PINION = mech.GearSpec(24, 1.5*mm)
RACK = mech.Mesh(PINION, mech.RackSpec.of(PINION))  # 113mm of rack per pinion turn
M10 = thread.metric("M10")
WIDTH = 8*mm
RACK_LENGTH = 120*mm
END = 40*mm  # the travel each way of the rack's middle
MOTOR_D, MOTOR_FLAT = 5*mm, 4.5*mm  # the stepper's D-shaft: its diameter and the size across its flat
SHAFT_D, SHAFT_FLAT = 8*mm, 7.5*mm  # the wheel's D-cut shaft


def d_bore(d, flat):
    """A D-bore for a shaft of diameter d, flat across its flat: fit(d, "clearance"), the flat grown by as much."""
    bore_d = fit(d, "clearance")
    return Sketch.d_shape(bore_d, flat + (bore_d - d))


class Carriage(Part):
    """A block on the rack's back, 60mm along it and 18mm deep; 12mm thick, 4mm of it beside the rack, where the
    clamp's M10 is tapped through (12mm of thread, at least 0.8·d)."""

    def build(self):
        self.body = Extrude(Sketch.rect(60*mm, 18*mm).at(30*mm, -9*mm, -4*mm), 12*mm)
        self.top = Datum.frame(normal="+y")  # the face on the rack's back
        self.port("mount", self.top)
        self.tapped = Holes(hole.tapped(M10)).through(self.body.start)
        self.allow("potential-overhang", on=self.tapped, reason="an internal thread's flank, as in any printed nut")
        self.under = Datum.frame(at=(30*mm, -9*mm, -4*mm), normal="-z")  # the tapped hole's mouth, below
        self.port("lock", self.under)


class ThumbScrew(Part):
    """An M10 thumb screw: a 20mm knob, 15mm of thread on its top; its seat the knob's top."""

    def build(self):
        self.knob = Cylinder(10*mm, 8*mm)
        self.thread = Thread(M10, 15*mm).on(self.knob.top)
        self.allow("potential-overhang", on=self.thread, reason="a 60deg thread's flank, as on any printed screw")
        self.knob_top = Datum.frame(at=(0*mm, 0*mm, 8*mm), normal="+z")  # a datum: the face has the thread on it
        self.port("seat", self.knob_top)


class Rail(Part):
    """The fixed guide the carriage runs beside; the thumb screw's tip locks against its face."""

    def build(self):
        self.body = Extrude(Sketch.rect(180*mm, 18*mm), 8*mm)


class Slide(Assembly):
    travel: Length = -END  # the rack's travel from its middle, -40 to 40mm: the stroke's start

    def build(self):
        self.worm_axis = DRIVE.worm_frame()
        self.worm = mech.Worm(DRIVE, 30*mm, bore=d_bore(MOTOR_D, MOTOR_FLAT))
        self.wheel = mech.WormWheel(DRIVE, WIDTH, bore=d_bore(SHAFT_D, SHAFT_FLAT))
        self.pinion = mech.SpurGear(PINION, WIDTH, bore=d_bore(SHAFT_D, SHAFT_FLAT))
        self.rack = mech.Rack(PINION, RACK_LENGTH, 10*mm)
        self.carriage = Carriage()
        joint(self.rack.back, self.carriage.mount, offset=(30*mm, 0*mm, 0*mm))  # under the rack's middle 60mm
        self.screw = ThumbScrew()
        joint(self.carriage.lock, self.screw.seat)  # screwed home: the knob on the carriage
        self.allow("parts-overlap", on=self.screw, reason="its thread is modelled at one phase in the carriage's "
                   "tapped hole: threads_mate finds the phases they clear at")
        train = self.train()
        # the rack's origin (its end) RACK_LENGTH/2 behind the pinion at travel 0: its middle meets the pinion
        poses = train.poses(train.input_at(self.rack, self.travel - RACK_LENGTH / 2))
        self.worm.on(self.worm_axis, turn=poses[self.worm].turn)
        self.wheel.at(poses[self.wheel])
        self.pinion.at(poses[self.pinion])
        self.rack.at(poses[self.rack])
        self.allow("potential-overhang", on=self.worm, reason="the worm prints on its end: its flanks overhang")
        rack = poses[self.rack]  # the rail beside the carriage, 0.5mm past the screw's tip
        self.rail = Rail().at(0*mm, rack.v - 17.5*mm, rack.n + 11.5*mm)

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
        yield mech.turns(self, train, also=[(self.worm, self.rack), (self.worm, self.pinion)])
        # the rest of the stroke, from where the slide is built, both ends sampled, a sample per 8mm of an 80mm
        # stroke: the carriage and the screw (carried) past the rail and under the wheel; the rack, the same all
        # along, passes the worm in the check above
        if self.travel < END:
            yield mech.turns(self, train, over=train.input_for(self.rack, END - self.travel), steps=10,
                             also=[(self.carriage, self.rail), (self.screw, self.rail), (self.carriage, self.wheel),
                                   (self.screw, self.wheel)], name="stroke")
        yield threads_mate(self.screw.thread, self.carriage.tapped)
        yield no_interference(self.wheel, self.pinion)
        yield no_interference(self.wheel, self.rack)


__main_part__ = Slide
