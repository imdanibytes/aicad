# Ball screws and a router

Ball-screw axes, spindles and cutters, the cut force, the working area and the feet of a CNC router; the full references are `uv run aicad help screws` and `uv run aicad help cutting`. [Back to the guide](README.md)

A router's axes are ball screws, rails and a spindle, all bought: `aicad catalog sfu1204`, `aicad catalog bk10`, `aicad catalog spindle`, `aicad catalog extrusion`, each value with its source, the conservative one where makers disagree, and a parameter where none publishes one (a spindle's nose, `Spindle("DC52_500W", nose=45*mm)`: measure yours). Every bought part's holes name their screw (a NEMA 23's Ø5.0 takes an M4, a BK10's Ø6.6 under its Ø10.8 counterbore an M6), so `screw_fits` and `reach` read them. `mech.BallScrewPair(screw, nut, supports=(bk, bf), coupler=)` drives a slide as a lead screw does, and `drives` on it gives four results: the torque at the driver's supply (`supply=48`: NEMA 23 pull-out curves at 24, 45 and 75V, Novanta's for its two models and a twin's, typical, for the others) with the cut you state (`force=`), the screw's critical speed and DN limit, its buckling and the thrust a stalled motor pushes into the BK10 (a warning, `stall-thrust`), and whether an axis off level falls when unpowered (a brake, `counter=` or the guides' friction hold it; else a `backdrives` warning names the fix). aicad estimates the cut, `cutting_force(material, cutter, fz=, ap=, ae=)`, and prints its coefficient's source and spread; you state the force you design to, there is no default. `mech.turns_ok(self, [x, y, z], allow=[(cutter, spoilboard, 2*mm)])` sweeps the three axes with the cutter allowed into the spoilboard, `mech.covers_ok(cutter.tip, area, by=[x, y, z])` checks the working area (every slide that moves the tip, Z included), a `cnc.DragChain` on a slide rolls at half its travel (the cnc kit's: `from aicad.kits import cnc`, its rows `cnc.CHAINS`), and `structure.feet_ok(self)` puts the machine's weight on rated feet. `aicad help screws` and `aicad help cutting` have the rules.

```python fragment
from aicad import Assembly, N, deg, joint, mm, s
from aicad.kits import mech
from aicad.kits.mech import BallNut, BallScrew, Coupler, EndSupport, Nema


class Axis(Assembly):
    def build(self):
        ...  # the bed, the rails (self.rails) and carriages, the table on them (6061 plates of your own)
        self.bk = EndSupport("BK10").at(200*mm, 0*mm, 0*mm, turn=-90*deg)  # the fixed end, at the motor
        self.screw = BallScrew("SFU1204", 450*mm)
        joint(self.bk.shoulder, self.screw.shoulder)  # the screw on the BK10's axis, 22mm up
        self.bf = EndSupport("BF10")
        joint(self.screw.float_shoulder, self.bf.shoulder)
        self.nut = BallNut("SFU1204").at(0*mm, 0*mm, 22*mm, axis="+x")  # on the screw, under the table
        self.coupler = Coupler(6.35*mm, 8*mm, kind="slit")
        joint(self.screw.motor_tip, self.coupler.seat_b)
        self.motor = Nema(23, model="23HS22-2804S")
        joint(self.coupler.seat_a, self.motor.shaft_tip)

    def checks(self):
        slide = mech.Slide(self.table, along="+x", range=(-100*mm, 100*mm), at=0*mm,
                           carried=[self.nut, self.carriages], rides=[self.rails, self.screw])
        pair = mech.BallScrewPair(self.screw, self.nut, supports=(self.bk, self.bf), coupler=self.coupler)
        yield mech.drives_ok(self.motor, slide, via=pair, accel=1000*mm/s**2, speed=100*mm/s, supply=48, force=30*N)
```

The recipe "A router's ball-screw axis" in `aicad help machine_tools` builds this axis whole. [examples/router/](../../examples/router/) is a desktop router built from one such axis placed three times: 300 x 300 x 80mm of travel, 55.3kg on six rated feet, its 34 cables declared, cut to length and held by twenty-seven catalogue clips (Z's motor, its limit switch and the spindle through X's drag chain, X's and Y's motors along the frame, the mains cords under the base), its 1170 checks passing.

W3 switched it on. The bay sits on the base inside its footprint: an LRS-350-48 on a panel at the right edge feeds three DM556T drivers (the DM556's 45V top failed `volts` at 48V), an LRS-50-24 at the front left feeds the DLC32 and a PWM-to-0-10V converter (the board's spindle output is PWM, the KIT_GOVERNOR_500W's control 0-10V), and the governor sits under two straps behind the tray. Each motor's cable ends at its driver, the spindle's at the governor (5A from the circuit, 500W at 100V, no `current=`). Three limit switches, each `adjusted=True` and set at assembly on slots `trips` reads (X's and Z's on their own 6061 plates through two M3 slots along the travel, Z's in a step of its motor plate; Y's post on two M4 slots), are checked by `mech.trips_ok`: X and Y (D2HW_ROLLER on dogs) at the homing seek only, since at the rapid their 5mm stopping distance runs past the hard stop (a recorded decision against the spec's "no seek_only": the design depends on grbl's soft limits, which the fab pack's build order and GAPS.md say); Z (D2HW_LONG_HINGE, head-on) at its rapid. `electrics_ok(self, rated="list", margin=0.1)` passes with nineteen gaps listed (the stock motor leads' gauge, the drivers' DC blocks, three unmodelled terminals, the governor's derating, two unpublished draws, and seven draws from typical rows, not their makers': the three motors' windings, the spindle's watts, and the three drivers' shares, Geckodrive's 0.67 applied to another maker's driver): `rated="all"` cannot pass honestly on these parts' published data (recorded in the router's docstring).

How stiff the tool's tip is under the cut is `cnc.tip_ok(self.x.cutter.tip, self.y.spoil, load=20*N, within=0.1*mm, by=[x, y, z])`: each direction a band over the poses, passing, failing or straddling with the terms that decide it, each with its fix and a test. On the router the #201's stickout came first along X and Y, so it takes a shorter catalogue cutter (the Onsrud 63-620, 32.8mm out) at 0.04mm a tooth, its peak read beside the design force (`cut=cutting_force(...)`). Along Z it passes (24.3 to 48µm) since R3 reads the flat plates as superelements held where they are screwed. The spindle's nose is read from the DC52's shaft and bearings (an 8mm shaft on two 608s, typical), its tilt under the cutter's moment included, and is the first term: X (85.7 to 504µm) and Y (74.7 to 484µm) straddle until the nose and the cutter are at their stiff ends (X's bed with them along X), which only a dial test settles, at the nut and then at the tip. The nose sets the cuts: the 30N the axes are driven against moves the tip more than 0.1mm even at the stiff end, so the wood check is a slot 1.5mm deep at 20N, and the aluminium check one 0.125mm deep at 5N against 0.025mm, which straddles. A deeper cut needs a stiffer spindle. The `decides:` line says which terms settle a straddle, and the allow's reason names them (`uv run aicad help stiffness`: reading the report, acting on a straddle, and a weak router made stiff).

What R3 changed in what the router reads:
- **Its plates are solved.** Its five flat plates on the loop (the base, the left upright, X's motor plate, and X's and Y's moving plates) are each one Ritz plate superelement over its real outline and holes, held where its screws hold it. Its band is only how its screw groups grip: rigid at their screw centres at the stiff end, their mean at the soft (the term reads "a plate (Ritz, its patches rigid at their screw centres to mean)"). The foot brackets are angles, so the plate gate refuses them, and they keep R2's far wider band, their terms saying "not a superelement" and why.
- **Its sections are solved.** Each slice's torsion constant is a warping-function solve (sectionproperties), kept in a store outside the project, so a cold build of the unchanged router solves nothing it solved before. The X bed's open U, held at both ends by spread screw patterns, takes Vlasov's restrained warping at its stiff end and St Venant's at its soft. Its shear centre lies off its centroid, and its term names that rather than modelling it.
- **Its first mode is the lumped model's.** The line reads the lumped figure, with Dunkerley's lower bound and Rayleigh's upper bound on the same model beside it. The router is held at its six feet, and every loop part's mass and rotary inertia are counted.
- **Once it is built, a dial calibrates it.** A dial at the cutter under a known push, passed as `tip_ok(..., measured=[cnc.Dial(along="x", moved=..., force=..., resolution=...)])`, scales the joint terms to the reading, and the report says so. A `calibration-out-of-range` refusal means the model misses a term: find the term, and don't move the reading. A bracket coupon's result goes on the bracket as `Bracket("HBLFSN5", stiffness=...)`.
- **How far to trust the band:** [examples/htmcnc/](../../examples/htmcnc/) holds `tip_ok` to a measured aluminium router. X brackets its reading and Z centres within 2x. Y and the load-point split miss, and both misses are recorded, not loosened. ASSUMPTIONS.md and `tests/examples/test_htmcnc.py` have the figures and the diagnosis.

How the cables are declared, checked and cut is in [Cable runs](cables.md).

## The fab pack

`uv run aicad export parts/router.py --format fab` writes the router's whole fab pack to `out/fab/` (`aicad help fab` explains every file):

- `bom.csv`, `bom.md` and `bom.json`: the made parts (alike ones on one row: the two spindle caps, the four foot brackets), the bought parts from the tree, every screw from the joint it holds (the 96 rail screws, 48 carriage screws and the rest, each length checked or derived), what comes with a part (the couplers' clamp screws, the feet's studs), stock by length (rails, ball screws, the drag chain, the cables by the metre), and what the model draws no body for from `buy(...)` in its checks: the chain's two mounting brackets, Z's gas strut, the drivers, supplies and governor now come from the tree (W3);
- `parts/`: a STEP per machined part and an STL and 3MF for the printed tray, each in its shop frame, and `router.step`, the whole machine as one assembly;
- `holes/` and `holes.md`: a hole table per machined part, every hole's mouth in the shop frame with its drill, thread, seat and the screw it takes;
- `cuts.tsv` and `cuts.md`: the rails' end distances, the ball screws' journals, the chain's links and the cables' cut list;
- `build-order.md`: the deferred `build_order` on the router and on each `Stage`, every step verified, with the three `step_note`s (the tray's heat-set inserts, each motor turned on its square, the spoilboard cut on the machine as its first job);
- `GAPS.md`: what the pack cannot fill (the clip screws' length, the rails' and ball screws' stock lengths, the JST XH crimp contact) and every allowed warning with its reason.

A plain `aicad build` is still the 1170 checks; it lists the four build orders as deferred, and the pack runs them. Measured on a 4-CPU cloud box (about 3x slower than the Mac the build's 77s is from), back to back: the pack takes 313s cold against the plain build's 231s, and 17s again unchanged (most of that is loading the cached build); most of the pack's own time is the build orders' sweeps.
