---
name: building-a-cnc-machine
description: Use when the design is a machine that moves a tool over work (a CNC router or mill, a pen plotter, an engraver, a laser or drag-knife gantry) or takes the CNC kit's parts (a spindle or trim router, an end mill and its collet, a grbl or FluidNC controller, a plotter's pen lift): one axis class placed per axis, the travel swept with the tool allowed into the spoilboard and the area covered, the cut stated and each axis driven against it, the tool tip checked with cnc.tip_ok, rated feet, homing switches against the controller's homing, the controller's settings from the model. The axes themselves (rods, rails, screws, belts, motors, cables) are building-mechanisms'.
---

# Building a CNC machine

A CNC machine is a mechanism (building-mechanisms: its guides, screws, belts, motors and cables) that carries a
tool over work. What makes it a machine tool is checked on top: the tool reaches every point of its area and no
further than the spoilboard, the cut it is driven against is stated, its tip holds a stated tolerance under that
cut, it stands on rated feet, it homes against its controller's switches, and its controller's settings come from
the model. The kit is `aicad.kits.cnc` (aicad.parts and mech keep its names: Spindle, EndMill, cutting_force,
cnc.tip_ok, controller_ok).

## Check

- [ ] axes: One axis class per kind of axis, built once in its own frame and placed per axis (a router's ball-screw stage three times, Z on X's plate; a plotter's belt axis twice, the bed's turned 90deg), each exporting its travel (self.port("travel", slide)) and the parts the machine checks; every axis is building-mechanisms' (guide-rods, lead-screw, belt, motor-mount, drive-sizing).
- [ ] travel: The machine sweeps every axis at once with the tool allowed into the spoilboard and nothing else: mech.turns_ok(self, [x, y, z], allow=[(cutter, spoilboard, 2*mm)]); its working area by mech.covers_ok(cutter.tip, area, by=[x, y, z], on=spoilboard), every slide that moves the tip listed, Z included, the area's corners read where the parts are built.
- [ ] tool: The spindle is an aicad.parts Spindle clamped by its band (joint(self.plate.saddle, self.spindle.clamp)), its nose= measured where no maker publishes it, and says so; the cutter an EndMill in its collet jointed to the spindle's nut (joint(spindle.nut, cutter.nut)), its tip from the stickout, never placed by hand.
- [ ] cut: The cut is stated, never assumed: cutting_force(material, cutter, fz=, ap=, ae=, spindle=) for the hardest material it is meant for (aicad help cutting), its force the one each axis is driven against (drives_ok(..., force=)) and the tip is loaded with.
- [ ] drives: Each axis passes mech.drives_ok with the cut's force and its driver's supply (supply=48 for a NEMA 23), a ball screw as a mech.BallScrewPair with its supports and coupler, no stall-thrust or backdrives warning, a vertical axis held by a brake or counter= (aicad help screws).
- [ ] tip: A machine that cuts checks its tip with the cut's force and a stated tolerance: cnc.tip_ok(cutter.tip, work, load=, within=, by=[x, y, z]) passes, or straddles with its decides: line acted on (a fix, or its test) or allowed saying what decides each axis and the test that settles it (self.allow("stiffness-straddles", reason=...)); its top term is read before buying stiffer rails, and no stiffness is typed but a measured one (Spindle(..., stiffness=), a coupon's Bracket(..., stiffness=), a dial's measured=[cnc.Dial(...)]; aicad help tip); no tip_ok on a machine that does not cut.
- [ ] pen-lift: A plotter's pen lift is building-mechanisms' pen-lift (mech.Swing + mech.Follower, mech.lifts_ok), carried on the head's carriage so the machine's sweep moves it with the pen: mech.turns_ok(self, [self.x.travel, self.y.travel]) with the pen up clears the bed and the board everywhere.
- [ ] feet: The machine stands on rated feet (Foot, feet_ok(self)), its weight read from the model, never typed.
- [ ] switches: Each homed axis has its LimitSwitch (aicad.kits.devices) tripped by the slide: mech.trips_ok(switch, slide, "high", speed=, accel=, homing=) against the controller's homing (homing=cnc.GRBL for grbl's defaults; another firmware's from its settings: homing=cnc.Homing("Marlin", seek=25*mm/s, pull_off=2*mm); aicad help electrics).
- [ ] controller: The controller's settings come from the model: yield controller_ok(self) (grbl $ settings or FluidNC axes: steps per mm, travel, homing, speeds), and aicad export --format fab writes them to controller/ (aicad help controller).

## Steps

1. Read building-mechanisms first: every axis is a mechanism, and its Check items apply to each.
2. Build one axis class in its own frame and place it per axis (resources/decisions.md, "A router's ball-screw
   axis"; examples/plotter_axis for a belt axis).
3. Clamp the spindle by its band and joint the cutter to its nut; measure the nose if no maker gives it.
4. State the cut (aicad help cutting) and drive each axis against its force (aicad help screws, belts).
5. Sweep the axes with the cutter allowed into the spoilboard; cover the area with every slide that moves the tip.
6. State a tolerance and a force and run cnc.tip_ok over the axes (resources/decisions.md, "A router's tool tip");
   read its top term before buying stiffer rails, and act on a straddle's decides: line (aicad help tip).
7. Stand it on rated feet; home each axis on its switch; derive the controller's settings (controller_ok).
8. Answer each Check item in the docstring.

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
| "a CNC router", "a mill" | one ball-screw stage placed three times, turns(..., allow=), covers, drives with a stated cut, tip_ok |
| "a plotter", "a pen plotter" | one belt axis class placed twice, turns(self, [self.x.travel, self.y.travel]), a servo pen lift |
| "will it chatter", "is the router stiff enough" | cnc.tip_ok at the cutter's tip: the band, its top terms and their fixes (aicad help tip) |
| "I measured it with a dial" | tip_ok(..., measured=[cnc.Dial(...)]) (aicad help tip) |
| "grbl settings", "FluidNC config" | controller_ok(self); aicad export --format fab writes controller/ (aicad help controller) |

More in `resources/sounds-like.md`.

## Known limits

- tip_ok's band is a model's. Held to a measured machine (examples/htmcnc) it brackets or centres within 2x on
  two axes of three and misses on the third. A dial on the built machine (measured=) scales the joints to it; a
  calibration-out-of-range refusal means the model misses a term: find it, never move the reading.
- The cut is a mean force from unit power (kc1.1 at the cut's chip); chatter and tool deflection over a pass are
  not modelled.
- Two-motor gantry axes are not modelled: a router's gantry is fixed and its bed moves.

## Resources

- `resources/decisions.md`: a router's ball-screw axis; a router's tool tip.
- `resources/numbers.md`: the cutters', spindles' and pen lifts' figures, each with its source.
- `resources/sounds-like.md`: a user's words, and what to apply.
- `example/`: a router's Z: a spindle on a machined saddle, its cutter swept 2mm into the spoilboard.
- `aicad help cutting`: the head, the cutter and the cut; `aicad help machines`: the travel, the stance, the frame.
- `aicad help tip`: tip_ok, the tool's springs, the router's report read, calibrating with a dial, the validation
  machine (examples/htmcnc) and a weak router made stiff; `aicad help controller`: the firmware's settings.
- `examples/router` (in aicad's repository): a desktop router, one ball-screw stage placed three times: 300 x 300
  x 80mm of travel, Z counterbalanced, switched on and on the mains (supplies, drivers, limit switches, an e-stop),
  55.3kg on six rated feet, 34 cables cut to length and held by twenty-seven catalogue clips, 1170 checks.
- `examples/htmcnc` (in aicad's repository): a measured aluminium router reconstructed, its assumptions fixed before
  its first tip_ok (ASSUMPTIONS.md), held against its author's dial: tip_ok's validation, misses and all.
- `examples/plotter`, `examples/plotter_axis` (in aicad's repository): a pen plotter and one of its belt axes.
