# Bought-in parts and mechanisms

The mech kit's motion parts (`aicad.kits.mech`: motors, couplers, lead screws, rods, linear bearings) and `aicad.parts`' joining hardware, holes made from them, a slide's stroke and every screw's reach. [Back to the guide](README.md)

A mechanism is mostly bought-in parts: a stepper, a coupler, a lead screw and its nut, rods, linear bearings. The mech kit sells them (`from aicad.kits.mech import Nema, LinearBearing, LM8UU`; `aicad.parts` keeps the joining hardware every process uses: bolts, nuts, washers, pins, clinch nuts, circlips; the cnc kit a machine's extrusions, spindles and boards) and places each as a part: `process = "none"` and a material, so its mass is real; a simple but dimensionally correct body, so `no_interference` and `reach` see it; ports for its mating faces and axes (`Nema(17).face`, `.shaft_tip`; `Coupler(5*mm, 8*mm).seat_a`, `.seat_b`; `FlangeNut("T8").flange`); and every dimension sourced (`aicad catalog lm8uu` prints an LM8UU's 8 x 15 x 24mm and its groove pitch, MYT's catalogue cited, and how to place it). The printed parts that hold them take their holes from them: `hole.bore(LM8UU, fit="press", shoulder=True)` presses a bearing against a retaining lip, `hole.nut_trap(M3)` holds a nut in a hex pocket (ISO 4032's 5.5mm + `[fits] nut`, slotted for a captive nut with `slot=`), and `screw_fits(..., into=<the trap>)` checks the screw reaches past the nut.

Motion is proved the way gears are: `mech.Slide(carriage, along="+z", range=(0*mm, 60*mm))` is a carriage on rods or a rail, and `mech.LeadScrewPair(screw, nut)` a link in a `mech.Train` (travel = lead x turns); `mech.turns_ok(self, slide)` or `mech.turns_ok(self, train, over=60*mm)` sweeps the carriage and what it carries continuously over the stroke and names the first contact. `reach(self.plate.motor_screws)` checks that a hand with the screw's hex key (DIN 911) gets to every screw once the parts are together, at a carriage position with `at=slide.to(0*mm)`; a blocked screw names the part in the way and the fix (the key's short arm, a ball-end key, an access hole). A machine on feet stands on a desk: a screw driven up from under its base is blocked by the plane under its feet, unless it is driven at the bench (`reach(..., desk=False)`). Cables (`Cable`, and so the ones a drag chain carries) are left out of the tool's way: they go in after the screws are driven and a key pushes one aside; `reach(..., cables=True)` puts them back for a screw driven with them in, and drag chains and clips, fitted before the cables, always count. The `building-mechanisms` skill holds the recipes (`aicad skill building-mechanisms`).

```python fragment
from aicad import M3, Assembly, Holes, Part, hole, joint, mm, reach, screw_fits, xyz
from aicad.kits import mech
from aicad.kits.mech import LM8UU, FlangeNut, LeadScrew, Nema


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
        yield mech.turns_ok(self, train, over=60*mm)
        yield screw_fits(M3, 8*mm, through=self.plate.motor_screws, into=self.motor.screw_holes)
        slide = mech.Slide(self.carriage, along="+z", range=(0*mm, 60*mm))
        yield reach(self.plate.motor_screws, at=slide.to(0*mm))
```

[examples/stage/](../../examples/stage/) is a whole focus stage: a NEMA 17 on a plate made to the `nema_motor` card, a helical coupler, a Tr8x2 screw, its T8 nut under a carriage on two rods and four LM8UU, the frame screwed down to a base plate's nut traps, its 70mm stroke and the reach of every screw driven in place proved.

A part no kit sells, but whose maker gives a STEP model, is a part whose body is that file: [a body from a STEP file](modelling.md#a-body-from-a-step-file).

## Pivot hardware and the grip

The catalogue holds ISO hardware from M3 to M10, each with its source:
- hex bolts ISO 4014 (part-threaded) and ISO 4017 (fully threaded), at their stock lengths;
- nuts ISO 4032 and nyloc ISO 7040;
- washers ISO 7089 and ISO 7093;
- shoulder bolts ISO 7379, Chicago screws, solid rivets DIN 660, blind rivets ISO 15977 and spacer sleeves cut from tube.

Values not read from a table are marked `typical`. Each fastener's `needs` gate keeps it out of a plain `lookup("m8")`, so `lookup("m8 nyloc")` or `lookup("m8 hex bolt")` asks for it.

`Pivot` lays a whole stack out along its local +z: the head washer, a washer in each gap between the layers (or two washers and a sleeve cut to the gap, for the gaps listed in `sleeves=`), the nut washers and the nut. Place it like any part, and hand it to `mech.LinkPin(bolt=...)` so it turns with its link:

```python fragment
self.bolt = Pivot("ISO 4014 M8", layers=[(0*mm, 25*mm), (28*mm, 53*mm)], length=80*mm).at(x, 0, z, axis="+y")
...
def checks(self):
    yield from grips_ok(self)  # or grip_ok(self.bolt)
```

`grip` reads the stack from the build, intersecting a ring round the bolt's axis with every body. It checks the rules:
- a hex bolt's thread runs at least two pitches past its nut;
- an ISO 4014 bolt's thread starts no later than the nut's face, and in a pivot its plain shank runs past the last layer that turns on it;
- a shoulder bolt's shoulder is longer than its stack by its `play`;
- a solid rivet is its grip plus 1.3–1.6d;
- a blind rivet's grip lies in its length's range.

A failing message names the stock length that fits, or says none does and suggests another washer under the nut. With `length` left out, `Pivot` picks the length that fits. `nut_washers="auto"` packs one to four washers under the nut until a stock length takes the stack, which an ISO 4014 bolt's thread window often needs.

In the fab BOM, every placed bolt, nut, washer and sleeve is a bought row with its standard, size, length and source (a sleeve gives its cut length). A placed bolt is not counted again as a screw inferred from the holes it passes through.

## Dowel pins and screws up through a base

`DowelPin("ISO 8734 2", length=12*mm)` is a hardened m6 dowel pin (ISO 8734, type A). `DowelPin("ISO 2338 6 h8", ...)` is an unhardened one (ISO 2338, m6 or h8). Each comes at its stock lengths. The diameters, tolerance classes and chamfers are read from the standards' previews. The length range of each diameter is marked `typical`. The pin's axis is its z, from 0 to `length`, and the BOM row reads `ISO 8734 2 m6 x 12, type A, hardened steel`.

`hole.dowel(pin, fit="press")` makes the hole the pin is pressed into. On a machined or bought part it is drilled and reamed H7, and the drawing reads `⌀2 H7 (+0.01/0)`. `fit="slip"` makes the side that locates on the pin and lifts off it: F7, typical. On a print the bore takes `hole.bore`'s press or slide allowance instead. The gripper's horn is reamed H7 for its pin:

```python fragment
self.pin_hole = Holes(hole.dowel(PIN, fit="press"), at=[xyz(x=10*mm, y=0*mm)]).through(self.arm_0.top)
```

The fab pack finds a screw either way up. A screw may come up through a base's clearance hole into a pilot or tap above it, while the clearance hole was drilled down from the base's top. The pack counts the screw's head from the hole's far end, where it actually bears, and gives the length by rule C. A hole drilled from the screw's own side has always worked this way. The gripper's two M3 bracket screws (up through the base) and the servo's M2 tab screws (down through the flipped servo's tabs) are found and listed.

`hole.clearance` and `hole.pilot` take a wood screw too: `hole.clearance(WOOD_8_PAN)` gives the shank hole, and `hole.pilot(WOOD_8_PAN, "hardwood")` gives the makers' pilot. Rule C picks the length from the stock inch lengths (1/2 to 3in) so the thread engages at least 3·d (typical, a screw in withdrawal). The table's buttons take `wood.Button(screw=WOOD_8_PAN)`, a shank hole up through the body. The top has a 16mm pilot over each one. The BOM lists `ASME B18.6.1 #8 pan head wood screw x 1-1/4in (31.75mm)`, 14 of them. The screw holds the button to the top, and the tongue stays free in the apron's groove.

## Sheet and moulded hardware

**PEM self-clinching nuts and standoffs** (`CLS`/`CLSS` nuts, `SO`/`BSO`/`TSO` standoffs) are pressed into a sheet's punched hole. `aicad.parts` holds PennEngineering's figures for each: the mounting hole, the least sheet thickness and the least distance from the hole's centreline to an edge. Figures with no table read are marked `typical`. Look one up with `clinch("CLS-M3-1")`, or with `aicad lookup "clinch nut"` and `"m3 standoff"`.

```python fragment
self.nut_holes = Holes(hole.clinch(NUT), at=[...]).through(self.lip.outer)      # the sheet
self.nut = ClinchNut("CLS-M3-1").at(x, y, z, axis="+x")                           # the assembly
self.ride(self.nut, on=self.chassis)                                              # fitted with the sheet
```

- `hole.clinch(item)` cuts the maker's hole, with nothing added.
- The sheet's `sheet-clinch` lint warns when the sheet is thinner than the part needs, or when the hole sits too near an edge or a bend. It also notes a stainless sheet, which needs the SP (400-series) hardware.
- `ClinchNut` and `Standoff` carry their own thread (`hole.clinch_thread`). The fab pack finds a screw driven into that thread as it would one into a tap, sizes it by rule C (a nut engages its whole thread, a standoff 1·d), and lists it in the BOM. The nut or standoff is a bought row of its own.
- A plain SO needs a 1.02mm sheet. On 1mm steel, use the thin-sheet TSO.

**Thread-forming screws for plastics** (EJOT PT / Plastite: `PT_K22` to `PT_K50`) cut their own thread in a moulded boss. `hole.pilot(PT_K30, "forming", material="abs", wall=2*mm)` reads EJOT's design table for the plastic:
- the pilot;
- a boss of the outside diameter (2–2.5·d), checked as `pilot wall`;
- the engagement (1.7–2.2·d) that rule C sizes the screw to.

The screw's BOM row uses the PT series' own lengths ("PT K30x10 (EJOT WN 1452 pan head)"). `wall=` is the part's nominal wall. A boss wall over 60% of it may sink the face behind it, and the mould lint `mould-boss-sink` notes this at info level. Coring the boss, or thinning it to the table's least, is the fix. The worked examples are `examples/pc_case` (the clinch nuts and the board's standoffs), `examples/drill` (the housing's PT K30 screws) and `examples/mouse` (the base screwed into two bosses in the shell).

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
