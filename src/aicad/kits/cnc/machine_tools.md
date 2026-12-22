# Machine tools: a machine that moves a tool over work

A CNC machine is a mechanism (building-mechanisms: its guides, screws, belts, motors and cables) that carries a
tool over work. What makes it a machine tool is checked on top: the tool reaches every point of its area and no
further than the spoilboard, the cut it is driven against is stated, its tip holds a stated tolerance under that
cut, it stands on rated feet, it homes against its controller's switches, and its controller's settings come from
the model. The kit is `aicad.kits.cnc` (its names: Spindle, EndMill, cutting_force,
cnc.tip_ok, controller_ok).

## What to check

- **axes**: One axis class per kind of axis, built once in its own frame and placed per axis (a router's ball-screw stage three times, Z on X's plate; a plotter's belt axis twice, the bed's turned 90deg), each exporting its travel (self.port("travel", slide)) and the parts the machine checks; every axis is building-mechanisms' (guide-rods, lead-screw, belt, motor-mount, drive-sizing).
- **travel**: The machine sweeps every axis at once with the tool allowed into the spoilboard and nothing else: mech.turns_ok(self, [x, y, z], allow=[(cutter, spoilboard, 2*mm)]); its working area by mech.covers_ok(cutter.tip, area, by=[x, y, z], on=spoilboard), every slide that moves the tip listed, Z included, the area's corners read where the parts are built.
- **tool**: The spindle is a cnc.Spindle clamped by its band (joint(self.plate.saddle, self.spindle.clamp)), its nose= measured where no maker publishes it, and says so; the cutter an EndMill in its collet jointed to the spindle's nut (joint(spindle.nut, cutter.nut)), its tip from the stickout, never placed by hand.
- **cut**: The cut is stated, never assumed: cutting_force(material, cutter, fz=, ap=, ae=, spindle=) for the hardest material it is meant for (aicad help cutting), its force the one each axis is driven against (drives_ok(..., force=)) and the tip is loaded with.
- **drives**: Each axis passes mech.drives_ok with the cut's force and its driver's supply (supply=48 for a NEMA 23), a ball screw as a mech.BallScrewPair with its supports and coupler, no stall-thrust or backdrives warning, a vertical axis held by a brake or counter= (aicad help screws).
- **tip**: A machine that cuts checks its tip with the cut's force and a stated tolerance: cnc.tip_ok(cutter.tip, work, load=, within=, by=[x, y, z]) passes, or straddles with its decides: line acted on (a fix, or its test) or allowed saying what decides each axis and the test that settles it (self.allow("stiffness-straddles", reason=...)); its top term is read before buying stiffer rails, and no stiffness is typed but a measured one (Spindle(..., stiffness=), a coupon's Bracket(..., stiffness=), a dial's measured=[cnc.Dial(...)]; aicad help tip); no tip_ok on a machine that does not cut.
- **pen-lift**: A plotter's pen lift is building-mechanisms' pen-lift (mech.Swing + mech.Follower, mech.lifts_ok), carried on the head's carriage so the machine's sweep moves it with the pen: mech.turns_ok(self, [self.x.travel, self.y.travel]) with the pen up clears the bed and the board everywhere.
- **feet**: The machine stands on rated feet (Foot, feet_ok(self)), its weight read from the model, never typed.
- **switches**: Each homed axis has its LimitSwitch (aicad.kits.devices) tripped by the slide: mech.trips_ok(switch, slide, "high", speed=, accel=, homing=) against the controller's homing (homing=cnc.GRBL for grbl's defaults; another firmware's from its settings: homing=cnc.Homing("Marlin", seek=25*mm/s, pull_off=2*mm); aicad help electrics).
- **controller**: The controller's settings come from the model: yield controller_ok(self) (grbl $ settings or FluidNC axes: steps per mm, travel, homing, speeds), and aicad export --format fab writes them to controller/ (aicad help controller).

## Steps

1. Read the building-mechanisms skill first: every axis is a mechanism, and its Check items apply to each.
2. Build one axis class in its own frame and place it per axis ("A router's ball-screw axis" below; examples/plotter_axis for a belt axis).
3. Clamp the spindle by its band and joint the cutter to its nut; measure the nose if no maker gives it.
4. State the cut (aicad help cutting) and drive each axis against its force (aicad help screws, belts).
5. Sweep the axes with the cutter allowed into the spoilboard; cover the area with every slide that moves the tip.
6. State a tolerance and a force and run cnc.tip_ok over the axes ("A router's tool tip" below);
   read its top term before buying stiffer rails, and act on a straddle's decides: line (aicad help tip).
7. Stand it on rated feet; home each axis on its switch; derive the controller's settings (controller_ok).

## Decide first

| the machine | in aicad |
|---|---|
| a desktop router | one ball-screw stage class placed three times, `Spindle("DC52_500W", nose=...)`, `EndMill("C3D_201", collet="ERM11")`, a `cnc.DragChain` on the moving axis, rated `Foot`s (examples/router) |
| a pen plotter | one belt axis class placed twice, a servo pen lift, an EiBotBoard (examples/plotter, examples/plotter_axis) |
| the cut | `cutting_force("hardwood", cutter, fz=0.04*mm, ap=2.5*mm, ae=6.35*mm, spindle=self.spindle)` (aicad help cutting) |
| how far the tip gives | `cnc.tip_ok(cutter.tip, spoil, load=30*N, within=0.1*mm, by=[x, y, z])` (aicad help tip) |
| a structure that is not a machine tool | `structure.stiffness_ok(point, ground, load=, within=)` (aicad help stiffness) |
| a firmware other than grbl | `mech.trips_ok(..., homing=cnc.Homing("Marlin", seek=25*mm/s, pull_off=2*mm))` (`from aicad.kits import cnc`), `controller_ok(self, firmware=)` |

## Sounds like

| the user says | in aicad |
|---|---|
| "a CNC router", "a mill", "an engraver" | one ball-screw stage placed three times, turns(..., allow=), covers_ok, drives with a stated cut, tip_ok |
| "a pen plotter", "a drawing machine" | one belt axis class placed twice, a servo pen lift (mech.Swing + mech.Follower, mech.lifts_ok) |
| "how hard can it cut?", "what feed?" | cutting_force(material, cutter, fz=, ap=, ae=, spindle=) (aicad help cutting) |
| "will it chatter", "is the router stiff enough", "how far does the tip move?" | cnc.tip_ok(cutter.tip, spoil, load=, within=, by=[x, y, z]): the band, its top terms and their fixes (aicad help tip) |
| "I measured it with a dial", "my machine deflects 0.1mm at 50N" | tip_ok(..., measured=[cnc.Dial(along=, moved=, force=, resolution=, at=)]); calibration-out-of-range: the model misses a term (aicad help tip) |
| "will it resonate?" | tip_ok's first mode line: the lumped model's, between Dunkerley and Rayleigh on the same model; low-first-mode under 30Hz |
| "homing", "limit switches", "pull-off" | LimitSwitch (aicad.kits.devices) and mech.trips_ok against the controller's homing (grbl's $27 by default; homing=cnc.Homing("Marlin", seek=25*mm/s, pull_off=2*mm)) |
| "grbl settings", "FluidNC config", "steps per mm" | controller_ok(self); aicad export --format fab writes controller/ (aicad help controller) |
| "the spindle's nose", "stickout" | Spindle(..., nose=) measured; EndMill(..., collet=, insert=): the tip from the stickout |

## Known limits

- tip_ok's band is a model's. Held to a measured machine (examples/htmcnc) it brackets or centres within 2x on
  two axes of three and misses on the third. A dial on the built machine (measured=) scales the joints to it; a
  calibration-out-of-range refusal means the model misses a term: find it, never move the reading.
- The cut is a mean force from unit power (kc1.1 at the cut's chip); chatter and tool deflection over a pass are
  not modelled.
- Two-motor gantry axes are not modelled: a router's gantry is fixed and its bed moves.

## Numbers

Each value from its maker's drawing or standard, or labelled typical (a vendor's listing, not a standard). The
CNC kit's full tables, with their sources: `aicad catalog <name>` (aicad.kits.cnc).

| part | value | source |
|---|---|---|
| Carbide 3D #201 | 1/4in shank, 0.75in of flute, 2.5in long, 3 flutes | Carbide 3D, https://shop.carbide3d.com/products/201-25-end-mill-cutter |
| an ER collet's runout | 0.015mm to a 10mm bore, 0.020mm above (DIN 6499 Form B) | DIN 6499, from the standard |
| a 52mm 500W DC spindle | Ø52, about 200mm with its fan, 1.4kg, an ERM11 collet, typical | TwoTrees and VXB listings, https://grobotronics.com/twotrees-500w-high-speed-spindle-motor-kit.html |
| a desktop router's design cut | 25 to 30N roughing wood with 1/4in tools, 10N finishing, typical | aicad help cutting (the R1 research) |
| a pen and its holder | at most 45g on a servo pen lift; no rubber bands | Evil Mad Scientist, https://www.evilmadscientist.com/?p=28109 |
| a tip_ok band against a measured machine | within 2x on two axes of three, typical | examples/htmcnc (aicad help tip) |

## Recipes

Each indented code block below is built clean by aicad's tests (tests/skills/recipes.py), line for line; the
inline forms in the prose are the API's (aicad help api).

### A router's ball-screw axis
A router's axis is bought parts on a machined bed: an SFU1204 between a BK10 (fixed, at the motor) and a BF10, its
nut under the table, the table on four MGN12H, a NEMA 23 through a slit coupler (the 25mm class, 2N·m: a hobby
helical coupler's 1N·m is under a 23HS22-2804S's 1.2N·m holding torque). Joint the screw to its supports by their
shoulders, the coupler to the screw's motor journal and the motor's shaft tip to the coupler (never .at(): a
placement off its seat leaves the shaft short of it); the nut sits on the screw's axis, 22mm up (the BK10's centre
height), under the table:

        self.bk = EndSupport("BK10").at(200 * mm, 0 * mm, 0 * mm, turn=-90 * deg)
        self.screw = BallScrew("SFU1204", 450 * mm)
        joint(self.bk.shoulder, self.screw.shoulder)
        self.bf = EndSupport("BF10")
        joint(self.screw.float_shoulder, self.bf.shoulder)
        self.nut = BallNut("SFU1204").at(0 * mm, 0 * mm, 22 * mm, axis="+x")
        self.coupler = Coupler(6.35 * mm, 8 * mm, kind="slit")
        joint(self.screw.motor_tip, self.coupler.seat_b)
        self.motor = Nema(23, model="23HS22-2804S")
        joint(self.coupler.seat_a, self.motor.shaft_tip)

The slide moves the table and carries the nut and the carriages; it rides the rails and the screw (the parts that
stay put under what it moves):

        slide = mech.Slide(self.table, along="+x", range=(-100 * mm, 100 * mm), at=0 * mm,
                           carried=[self.nut, self.carriages], rides=[self.rails, self.screw])

and drive it as a ball screw, its supports and coupler named, at its driver's supply, with the cut stated:

        pair = mech.BallScrewPair(self.screw, self.nut, supports=(self.bk, self.bf), coupler=self.coupler)
        yield mech.drives_ok(self.motor, slide, via=pair, accel=1000 * mm / s ** 2, speed=100 * mm / s, supply=48,
                          force=30 * N)

drives gives four results: the torque (its accuracy reported), the speed (critical speed, the DN limit), the thrust
(buckling; a stalled motor into the BK10 and through the coupler) and the holding. A vertical axis falls when
unpowered unless a brake holds it, a counterbalance (`counter=`) or its guides' friction does. On this axis,
`Nema(23, model="23HS22-2804S", brake=1.5*N*m)` holds it with no warning. A braked `Nema(23, model="PKP268D28M-L")`
holds it too, but its 2.26N·m stalled on a 1204 pushes 3.2kN into a BK10 rated 3.1kN and is over the coupler's
2N·m: drives warns stall-thrust, and the fix is a driver current limit or the 1.2N·m motor with a brake. The machine sweeps its three axes with the cutter allowed into the spoilboard and
checks the area: `aicad help cutting`. examples/router is a whole router built from this axis.

### A router's tool tip

How far the tip gives under the cut: state the tolerance the work needs and the cut's force (a light spindle's
nose may hold less than the axes are driven against), and check the cutter's tip against the spoilboard over the
three axes (x, y, z its three `mech.Slide`s):

        yield cnc.tip_ok(self.x.cutter.tip, self.y.spoil, load=20 * N, within=0.1 * mm, by=[x, y, z])

To read the cutter at its cut's peak while the loop stays at the design force (a frame whose modes sit under tooth
passing responds to the mean), pass the cut beside the force; its runout decides the effective teeth:

        cut = cutting_force("hardwood", self.x.cutter, fz=0.04 * mm, ap=2.5 * mm, ae=6.35 * mm, spindle=self.x.spindle)
        yield cnc.tip_ok(self.x.cutter.tip, self.y.spoil, load=20 * N, cut=cut, within=0.1 * mm, by=[x, y, z])

It reads each direction as a band and passes, fails, or straddles naming the smallest set of terms whose stiff
ends settle it (`decides:`), each with its fix and a test. A fail names its top term; a straddle follows
`decides:`, which may pair the top term with another or leave it out. Read the top term before buying stiffer
rails: on the router it is the spindle's nose, tilting under the cutter's moment, so it took a shorter catalogue cutter
(the Onsrud 63-620, 32.8mm out against the #201's 45.5) at 0.04mm a tooth (on the DC52's listed 0.05mm of runout the
#201 at that feed cuts on one tooth, its peak three times the Onsrud's) and a lighter cut than its axes are driven
against. X and Y still straddle, on the nose and the cutter, which a dial settles; Z passes, and the guides never
decide. A one-beam gantry on single brackets fails on the brackets, each a friction
pivot in the beam's torsion, which a second bracket, a joining plate or a brace fix and stiffer rails do not
(`aicad help tip`).

Its plates are read as plates: a flat plate on the loop is a Ritz superelement, banded only by how its screw groups
grip (three or more screws off one line rigid at their centres, to their mean), so a part meant to be a stiff plate
is drawn flat with parallel faces, its ribs and bosses parts of their own; an angle (the router's foot brackets) keeps
R2's far wider band and says "not a superelement" and why. Once the machine is built, a dial at the tip says where
in its band it sits: `measured=[cnc.Dial(along="x", moved=0.06*mm, force=50*N, resolution=0.01*mm)]` on the same
check scales the joints by one factor to the reading. A refusal, `calibration-out-of-range`, means the model misses
a term (its message lists the omitted terms and what a dial reads that the model doesn't): add the term or check
the test, never move the reading. A measured bracket coupon goes on the bracket, `Bracket("HBLFSN5",
stiffness=700*N*m)`. examples/htmcnc is the check against a measured machine: X brackets its reading, Z centres
within 2x, Y and the load-point split miss, each recorded rather than loosened.

## See also

- `aicad help cutting`: the head, the cutter and the cut; `aicad help machines`: the travel, the stance, the frame.
- `aicad help tip`: tip_ok, the tool's springs, the router's report read, calibrating with a dial, the validation
  machine (examples/htmcnc) and a weak router made stiff; `aicad help controller`: the firmware's settings.
- `examples/router` (in aicad's repository): a desktop router, one ball-screw stage placed three times: 300 x 300
  x 80mm of travel, Z counterbalanced, switched on and on the mains (supplies, drivers, limit switches, an e-stop),
  55.3kg on six rated feet, 34 cables cut to length and held by twenty-seven catalogue clips, 1170 checks.
- `examples/htmcnc` (in aicad's repository): a measured aluminium router reconstructed, its assumptions fixed before
  its first tip_ok (ASSUMPTIONS.md), held against its author's dial: tip_ok's validation, misses and all.
- `examples/plotter`, `examples/plotter_axis` (in aicad's repository): a pen plotter and one of its belt axes.
