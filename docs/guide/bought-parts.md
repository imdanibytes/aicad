# Bought-in parts and mechanisms

`aicad.parts` (motors, couplers, lead screws, rods, linear bearings), holes made from them, a slide's stroke and every screw's reach. [Back to the README](../../README.md#documentation)

A mechanism is mostly bought-in parts: a stepper, a coupler, a lead screw and its nut, rods, linear bearings. `aicad.parts` places each as a part (`from aicad.parts import Nema, LinearBearing, LM8UU`): `process = "none"` and a material, so its mass is real; a simple but dimensionally correct body, so `no_interference` and `reach` see it; ports for its mating faces and axes (`Nema(17).face`, `.shaft_tip`; `Coupler(5*mm, 8*mm).seat_a`, `.seat_b`; `FlangeNut("T8").flange`); and every dimension sourced (`aicad catalog lm8uu` prints an LM8UU's 8 x 15 x 24mm and its groove pitch, MYT's catalogue cited, and how to place it). The printed parts that hold them take their holes from them: `hole.bore(LM8UU, fit="press", shoulder=True)` presses a bearing against a retaining lip, `hole.nut_trap(M3)` holds a nut in a hex pocket (ISO 4032's 5.5mm + `[fits] nut`, slotted for a captive nut with `slot=`), and `screw_fits(..., into=<the trap>)` checks the screw reaches past the nut.

Motion is proved the way gears are: `mech.Slide(carriage, along="+z", range=(0*mm, 60*mm))` is a carriage on rods or a rail, and `mech.LeadScrewPair(screw, nut)` a link in a `mech.Train` (travel = lead x turns); `mech.turns(self, slide)` or `mech.turns(self, train, over=60*mm)` sweeps the carriage and what it carries continuously over the stroke and names the first contact. `reach(self.plate.motor_screws)` checks that a hand with the screw's hex key (DIN 911) gets to every screw once the parts are together, at a carriage position with `at=slide.to(0*mm)`; a blocked screw names the part in the way and the fix (the key's short arm, a ball-end key, an access hole). A machine on feet stands on a desk: a screw driven up from under its base is blocked by the plane under its feet, unless it is driven at the bench (`reach(..., desk=False)`). Cables (`Cable`, and so the ones a drag chain carries) are left out of the tool's way: they go in after the screws are driven and a key pushes one aside; `reach(..., cables=True)` puts them back for a screw driven with them in, and drag chains and clips, fitted before the cables, always count. The `building-mechanisms` skill holds the recipes (`aicad skill building-mechanisms`).

```python fragment
from aicad import M3, Assembly, Holes, Part, hole, joint, mm, reach, screw_fits, xyz
from aicad.kits import mech
from aicad.parts import LM8UU, FlangeNut, LeadScrew, Nema


class Carriage(Part):
    def build(self):
        ...  # its block, then an LM8UU pressed down against a lip
        self.pockets = Holes(hole.bore(LM8UU, fit="press", shoulder=True), at=[xyz(x=-26*mm, y=0*mm)]).through(
            self.block.top)


class Stage(Assembly):
    def build(self):
        ...  # the frame, the motor plate, the rods, the carriage (printed parts of your own)
        self.motor = Nema(17, length=40*mm)  # bought-in parts, placed by their ports
        joint(self.plate.motor_seat, self.motor.face)
        self.screw = LeadScrew("Tr8x2", 175*mm)
        self.nut = FlangeNut("T8")
        joint(self.carriage.nut, self.nut.flange)  # the flange under the carriage: its weight bears on it

    def checks(self):  # the stroke, the screws' length and every screw's reach
        lead = mech.LeadScrewPair(self.screw, self.nut)
        train = mech.Train([(lead, self.screw, self.nut)], carried=[(self.carriage, self.nut)], rides=[self.rods])
        yield mech.turns(self, train, over=60*mm)
        yield screw_fits(M3, 8*mm, through=self.plate.motor_screws, into=self.motor.screw_holes)
        slide = mech.Slide(self.carriage, along="+z", range=(0*mm, 60*mm))
        yield reach(self.plate.motor_screws, at=slide.to(0*mm))
```

[examples/stage/](../../examples/stage/) is a whole focus stage: a NEMA 17 on a plate made to the `nema_motor` card, a helical coupler, a Tr8x2 screw, its T8 nut under a carriage on two rods and four LM8UU, the frame screwed down to a base plate's nut traps, its 70mm stroke and the reach of every screw driven in place proved.
