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

## Pivot hardware and the grip

The catalogue holds ISO hardware from M3 to M10, each with its source:
- hex bolts ISO 4014 (part-threaded) and ISO 4017 (fully threaded), at their stock lengths;
- nuts ISO 4032 and nyloc ISO 7040;
- washers ISO 7089 and ISO 7093;
- shoulder bolts ISO 7379, Chicago screws, solid rivets DIN 660, blind rivets ISO 15977 and spacer sleeves cut from tube.

Values not read from a table are marked `typical`. Each fastener's `needs` gate keeps it out of a plain `lookup("m8")`, so `lookup("m8 nyloc")` or `lookup("m8 hex bolt")` asks for it.

`Pivot` lays a whole stack out along its local +z: the head washer, a washer in each gap between the layers (or two washers and a sleeve cut to the gap, for the gaps listed in `sleeves=`), the nut washers and the nut. Place it like any part, and hand it to `mech.Pin(bolt=...)` so it turns with its link:

```python
self.bolt = Pivot("ISO 4014 M8", layers=[(0*mm, 25*mm), (28*mm, 53*mm)], length=80*mm).at(x, 0, z, axis="+y")
...
def checks(self):
    yield from grips(self)  # or grip(self.bolt)
```

`grip` reads the stack from the build, intersecting a ring round the bolt's axis with every body. It checks the rules:
- a hex bolt's thread runs at least two pitches past its nut;
- an ISO 4014 bolt's thread starts no later than the nut's face, and in a pivot its plain shank runs past the last layer that turns on it;
- a shoulder bolt's shoulder is longer than its stack by its `play`;
- a solid rivet is its grip plus 1.3–1.6d;
- a blind rivet's grip lies in its length's range.

A failing message names the stock length that fits, or says none does and suggests another washer under the nut. With `length` left out, `Pivot` picks the length that fits. `nut_washers="auto"` packs one to four washers under the nut until a stock length takes the stack, which an ISO 4014 bolt's thread window often needs.

In the fab BOM, every placed bolt, nut, washer and sleeve is a bought row with its standard, size, length and source (a sleeve gives its cut length). A placed bolt is not counted again as a screw inferred from the holes it passes through.

## Gearbox hardware

A gearbox's small bought parts are in the catalogue too, each sourced (`aicad catalog "lip seal 25x40"`):

- retaining rings (circlips): `Circlip("DIN 471 25")` on a shaft, `Circlip("DIN 472 47")` in a bore;
- lip seals: `LipSeal("DIN 3760 A 25x40x7")`, form A;
- shim rings: `Shim("DIN 988 42x52", s=0.3*mm)`, at a stock thickness;
- screw plugs: `ScrewPlug("DIN 908 M16x1.5")`, with its copper ring `SealingRing(screw_plug(...).ring)` (DIN 7603 A);
- a breather cap: `Breather("GN 552.1-31-M16x1.5-100")`, Ganter's.

Each one's axis is its own z. A ring, a seal or a shim lies from z = 0 up by its thickness. A plug or a breather has its seat at z = 0 and its thread along +z. The thread is drawn at the tap drill's diameter, so it sits in a cosmetic `hole.tapped(thread.metric("M16x1.5"))` without overlapping.

A ring's groove is turned with `circlip_groove(self, "groove", "DIN 471 25", z=30*mm, end=40*mm)` in the shaft's (or the bore's) `build()`. It cuts the table's d2 and width m and sets a port, `groove_seat`. `joint(shaft.groove_seat, clip.bottom)` puts the ring in. The groove is refused when its collar to `end` is under DIN 471/472's least n. The ring's thrust capacity (F_N, F_R) is not read: neither table page prints it.

`mech.fits_ok` reads a placed seal both ways:
- its outside against its bore: ISO 6194-1's press-fit allowance (+0.15 to +0.30mm up to Ø50) must make an interference fit. Declare the bore's class: `self.fit(self.seal_bore, "H8")`, as DIN 3760 asks;
- the journal it runs on: it needs a declared class within h11, `self.fit(self.journal, "h11")`. A k6 bearing seat run on by a seal fails. Split the diameter into its seat and its journal, one feature each.

The journal's finish (Ra 0.2 to 0.8µm) and hardness are named in the reading but not checked. `LipSeal.spec.surface_speed(rpm)` gives the lip's sliding speed against the maker's 14 m/s.

Each piece is a bought BOM row with its designation and source, for example `DIN 988 42x52x0.3 shim ring, steel` or `DIN 908 M16x1.5 screw plug with collar, steel 5.8`.

[examples/reducer/](../../examples/reducer/) fits two lip seals on h11 journals in H8 bores, and a 0.3mm shim under each of wall B's caps to set the shafts' end float. It also has a DIN 908 drain plug on its copper ring (a spot face low in wall B) and a breather in the cover. It has no circlip, because its cross-located shafts need none.
