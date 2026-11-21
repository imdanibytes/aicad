# Belts and drives

GT2 belts (`mech.Belt`, `belt_ok`), sizing the motor (`drives`), rod sag and a servo pen lift; the full reference is `uv run aicad help belts`. [Back to the README](../../README.md#documentation)

A belt is declared, not drawn. `aicad catalog gt2` lists the GT2 pulleys, idlers and belts, each value sourced; `from aicad.kits.mech import Pulley, Idler, Servo` places them as parts. `mech.Belt([(self.pulley, "ccw"), (self.idler, "ccw")], ends=(self.carriage.clamp_a, self.carriage.clamp_b))` names the wraps in order along the belt, each with its sense seen from the belt plane's side, and the two ends clamped in the carriage (`hole.belt_clamp()`, a printed tooth clamp; a port on it is an end). aicad solves the path at the pitch line, its length, wrap and teeth in mesh, and builds the band as a child part. `mech.belt_ok(belt, slide=...)` yields one check per rule, each citing its source (Gates' Light Power & Precision manual for the most): teeth in mesh, wrap, idler sizes, faces, clamps, the spans over the stroke, the length to cut and the tensioner's range (`tensioner=`, a `mech.Slide` on the idler's slider, locked by a screw).

A belt is a link in a `mech.Train`, `(belt, pulley, slide)`, as a lead screw is: `mech.turns_ok(self, slide)` re-solves the band at every step of the stroke, and `mech.turns_ok(self, [slide_x, slide_y])` sweeps two axes together. The motor is sized from the parts' own masses (`mass(part)` reads them in `checks()`): `mech.drives_ok(motor, train, accel=, speed=)` sets the torque at speed against the motor's pull-out (MOONS' curve) and the inertia ratio against Oriental's 10:1; `mech.sag_ok(rod, slide)` the rods' deflection; `mech.lifts_ok(servo, follower)` a servo pen lift, a `mech.Swing` on the horn and a `mech.Follower` riding it. `.at(x, y, z, axis="+y")` lays a rod, a motor or a servo along an axis. `aicad help belts` has the rules and a worked axis.

```python fragment
from aicad import Assembly, Holes, Part, hole, joint, mm, s, xyz
from aicad.kits import mech
from aicad.kits.mech import Idler, Nema, Pulley


class Carriage(Part):
    def build(self):
        ...  # its block, then a toothed clamp at each end, clamp_pitch_offset under the top run
        self.slot_a = Holes(hole.belt_clamp(), at=[xyz(x=-30*mm, y=6.05*mm)]).through(self.block.top)
        self.port("clamp_a", self.slot_a)


class Axis(Assembly):
    def build(self):
        self.motor = Nema(17, 40*mm).at(-150*mm, 0*mm, -2*mm)
        self.pulley = Pulley(20)
        joint(self.motor.shaft, self.pulley.bore)
        self.idler = Idler(20).at(150*mm, 0*mm, 5.75*mm)
        ...  # the carriage, the idler's slider and its tensioner slide
        self.belt = mech.Belt([(self.pulley, "ccw"), (self.idler, "ccw")],
                              ends=(self.carriage.clamp_a, self.carriage.clamp_b), tensioner=self.tension)

    def checks(self):
        x = mech.Slide(self.carriage, along="+x", range=(-90*mm, 90*mm), at=0*mm)
        yield from mech.belt_ok(self.belt, slide=x)
        yield mech.turns_ok(self, x)  # the band re-solved at every step
        yield mech.drives_ok(self.motor, mech.Train([(self.belt, self.pulley, x)]), accel=2000*mm/s**2, speed=200*mm/s)
```

[examples/plotter_axis/](../../examples/plotter_axis/) is one X axis of a pen plotter: this belt on a NEMA 17, the carriage on two rods and four LM8UU, an idler tensioner locked by a pull screw, and an SG90 pen lift on the carriage, with `belt_ok` (its frame rule too), `drives`, `sag`, `lifts` and `turns` passing, and `holds` on its belt loop.
