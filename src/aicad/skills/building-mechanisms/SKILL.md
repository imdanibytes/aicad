---
name: building-mechanisms
description: Use when a design moves (a carriage on rods or a rail, a lead or ball screw, a motor driving a shaft, a stage, a slide, a belt drive (GT2 pulleys, a belt clamped at a carriage, a tensioner), a servo pen lift, a plotter's axis, a CNC router's axes, its spindle and cutter) or takes bought-in motion parts (a stepper, a coupler, LM8UU bearings, rods, a flange nut, a ball screw and its BK/BF supports, MGN rails, 608s, pulleys, idlers, a servo, a spindle, a drag chain, its cables, rated feet): place the bought-in parts from aicad.parts, declare a belt with mech.Belt and prove it with belt_ok, size the motor with drives, prove the stroke with mech.Slide or a Train, route the cables with Cable and cables_ok, and every screw's reach.
---

# Building mechanisms

A mechanism is mostly bought-in parts held in the right places by printed ones. Place each bought-in part as a
part (aicad.parts: Nema, Coupler, LeadScrew, FlangeNut, BallScrew, BallNut, EndSupport, Rod, LinearBearing,
BallBearing, Rail, Carriage, Pulley, Idler, Servo, ServoHorn, Spindle, EndMill, DragChain, Extrusion, Foot), never
from memory: its sizes are sourced, and its body lets aicad check interference and measure against it. Then prove
the motion over its whole stroke, and that every screw can be reached once the parts are together.

## Check

- [ ] bought-in: Every bought-in part is an aicad.parts part (or its spec), placed by its ports; no bought-in size is typed from memory (aicad catalog lm8uu); a typical value (a coupler, a T8 nut) is labelled so in the docstring; a parameter no maker publishes (a spindle's nose=) is measured, and says so.
- [ ] guide-rods: Two parallel rods: one fixed, pressed (or clamped) at one end, its other end and the other rod in slide bores (floating), so the pair never binds; no rod pressed or clamped at both ends. Each LM8UU is held in a press pocket with a shoulder (hole.bore(LM8UU, fit="press", shoulder=True)), two from either end with a lip between; its under-seat check passes.
- [ ] lead-screw: The lead screw is fixed at one end only (the motor's coupler), its other end free or in a loose guide; the nut floats or the coupler is flexible.
- [ ] motor-mount: The motor's plate follows the nema_motor card (self.follows); its screws pass screw_fits into the motor's threads (into=self.motor.screw_holes: at most their 4.5mm); the plate is PETG or ABS, never PLA.
- [ ] stroke: The stroke is proved over its whole range: mech.turns_ok(self, slide), or mech.turns_ok(self, train) with the lead screw driving the Slide (over=stroke when it drives the nut), the carried parts with it: everything that rides on the carriage (bearings, the nut, a clamped tool) is in carried=, since only the Slide's part and carried= move; range= and at= are on one scale you choose, at= where the part is built on it (not offsets from its placement); no parameter-sweep builds. Two axes of one design are one sub-assembly class exporting its motion (self.port("travel", slide)), placed twice and swept from the machine: mech.turns_ok(self, [self.x.travel, self.y.travel]); a router's three with its cutter allowed into the spoilboard, mech.turns_ok(self, [x, y, z], allow=[(cutter, spoilboard, 2*mm)]), and its area by mech.covers_ok(cutter.tip, area, by=[x, y, z]) (every slide that moves the tip, Z included).
- [ ] reach: Every screw passes reach() (at the carriage's position it is driven from: at=slide.to(...)), or the docstring says why the conservative check is wrong there. A machine on feet stands on a desk: a screw driven up from under its base is blocked, unless driven at the bench (reach(..., desk=False)).
- [ ] nut-traps: A nut is held in hole.nut_trap (screw_fits into it), its print orientation stated: a top-loaded pocket opens away from the bed, a captive one has its slot.
- [ ] load-path: holds_ok(...) passes on each belt loop (its towers and what joins them) and on the heaviest load path, and belt_ok's frame rule passes, with no force typed that the model has (aicad help structure); a load hangs from no screw in tension: a flange nut's flange under the carriage.
- [ ] belt: An open belt clamped at the carriage (mech.Belt(..., ends=(clamp_a, clamp_b)), hole.belt_clamp()), its wraps from aicad.parts (Pulley, Idler, or a stack of F695s on its back), belt_ok(belt, slide=...) passing; its tensioner a Slide on its idler (tensioner=), locked by a screw (never a free spring on an axis that reverses), its range at least belt_ok's travel (2mm + stretch + installation slack); a closed loop only between shafts, its stock length reached.
- [ ] drive-sizing: Each motor passes mech.drives_ok(motor, train, accel=, speed=) with no inertia-ratio warning, or the docstring says why (a closed-loop driver); each guide rod passes mech.sag_ok; no mass typed as a constant (mass(part) reads it). A NEMA 23 states its supply (supply=48); a ball screw is a mech.BallScrewPair with its supports and coupler, its speed, thrust and holding results pass with no stall-thrust or backdrives warning (a vertical axis held by a brake or counter=); a cutting force is stated (force=), from cutting_force, never assumed. A machine that cuts checks its tip with that force and a stated tolerance: mech.tip_ok(cutter.tip, work, load=, within=, by=[x, y, z]) passes, or straddles with its decides: line acted on (a fix, or its test) or allowed saying what decides each axis and the test that settles it (self.allow("stiffness-straddles", reason=...): it covers the check's other warnings, so the reason speaks to each); its top term is read before buying stiffer rails, and no stiffness is typed but a measured one (Spindle(..., stiffness=), a coupon's Bracket(..., stiffness=), a dial's measured=[mech.Dial(...)]; aicad help stiffness); no tip_ok on a machine that does not cut.
- [ ] pen-lift: A servo lifts the pen and gravity lowers it: mech.Swing on the horn plus mech.Follower on the sleeve, turns over the swing (the lift's travel in its message), mech.lifts_ok passing with no servo-preload warning.
- [ ] cables: Each motor's and the spindle's cable is a Cable (aicad help cables), the cable chosen first and the chain by bend's message; a stock lead ends at a junction on the carriage before the chain (a port both cables share, hardware=JST_VH: XH does not hold a 0.5mm² core), never in it; every cable held by catalogue clips (Clip("HT_MB4A", on=self.base, face="+z", at=xyz(...), along="x"): aicad help clips), along= the way the cable runs, cables that run together sharing a clip, no part of your own with a port; span's proposals pasted where a still span runs too long; a wire that has to get past another's run lies over it (Cable(..., over=[self.other]), as apart's failure proposes), the crossing rule passing with each hump laid; each terminal sits on its part (seated); yield from cables_ok(self, by=[...]) passes, every motion that moves an end, a clip or a chain listed; aicad export --format cables writes the cut list and the harness; each core on its pins: yield from wiring_ok(self) passes, matched by role, wiring= only where the match is ambiguous or yours (aicad help wiring).

## Steps

1. List the bought-in parts and find each: aicad catalog <name> gives its sizes, sources and how to place it.
2. Lay the axis out from the bought-in parts' own ports: the motor's face on its plate (joint(self.plate.seat,
   self.motor.face)), the coupler on its shaft (joint(self.motor.shaft_tip, self.coupler.seat_a)), the lead screw
   in the coupler (joint(self.coupler.seat_b, self.screw.top)); the nut under the carriage (joint(self.carriage.nut,
   self.nut.flange)). Read the heights off the placed parts (aicad measure), never a hand stack.
3. Print the parts that hold them: rod seats, bearing pockets with shoulders, nut traps, the motor plate (the
   nema_motor card), each part's print direction chosen so its holes print upright (designing-for-fdm).
4. Prove it: mech.Slide or a lead-screw mech.Train with turns over the stroke; screw_fits for every screw;
   reach for every screw at the position it is driven from; no_interference where parts meet at rest; holds_ok(...)
   on each belt loop (aicad help structure).
5. A machine of repeated axes: build the axis once as an Assembly in its own frame, exporting its travel, belt,
   carriage and the parts the machine checks (self.port(...)); place it twice; check what meets both axes from the
   machine (resources/decisions.md, "Two axes from one sub-assembly"; examples/plotter).
6. A router: one ball-screw stage class placed three times (Z on X's plate), the spindle clamped by its band, the
   cutter in its collet (its tip from the stickout), a drag chain on the moving axis, rated feet (feet_ok); state
   the cut (aicad help cutting) and drive each axis with it (aicad help screws; resources/decisions.md, "A router's
   ball-screw axis"; examples/router). State a tolerance and a force and run mech.tip_ok over the axes; read its
   top term before buying stiffer rails, and act on a straddle's decides: line (aicad help stiffness).
7. Answer each Check item in the docstring; resources/decisions.md has the recipes, numbers.md the sizes.

## Decide first

| the motion | in aicad |
|---|---|
| a carriage on two rods | `Rod` x 2, `LinearBearing("LM8UU")` in shouldered press pockets, `mech.Slide(carriage, along=, range=)` |
| a carriage on a rail | `Rail("MGN12", length)`, `Carriage("MGN12H")` on its `rail` port, `mech.Slide` |
| a stepper lifting a carriage | `Nema(17)` on a card-made plate, `Coupler`, `LeadScrew("Tr8x2")`, `FlangeNut("T8")` under the carriage, a `mech.Train` of a `mech.LeadScrewPair` |
| a ball-screw axis | `BallScrew("SFU1204", 450*mm)` on `EndSupport("BK10")` and `("BF10")`, `BallNut` under the plate, `Coupler(..., kind="slit")`, `Nema(23, model=...)`, `mech.BallScrewPair(..., supports=, coupler=)` |
| a spindle and its cutter | `Spindle("DC52_500W", nose=...)` clamped by its band, `EndMill("C3D_201", collet="ERM11")`, `joint(spindle.nut, cutter.nut)` |
| a shaft in two bearings | `BallBearing("608")` x 2 in `hole.bore(..., fit="press", shoulder=True)`, the spacer a `Stack` (fitting-parts) |
| a nut held in a printed part | `hole.nut_trap(M3)`, `screw_fits(..., into=<the trap>)` |
| a belt axis | `Pulley(20)` on the motor, `Idler(20)`, `mech.Belt([...], ends=...)`, `hole.belt_clamp()` on the carriage |
| a pen lift | `Servo("SG90")`, `ServoHorn`, `mech.Swing` + `mech.Follower`, `mech.lifts_ok` |
| a wheel that turns without end (an impeller, a fan, a pulley, a disc) | `mech.Spin(self.impeller, about=self.motor.shaft, symmetry=14)`, `mech.turns_ok(self, spin)`: the whole turn by its revolved envelope in seconds, one period swept only where a part reaches inside it; about a motor's `shaft` the shaft turns with it (no `rides=[motor]`); never a 360deg `Swing` (aicad help mech.Spin) |
| a cable to the controller | `Cable("CF10_4X05C", ends=(junction, terminal), via=[self.chain, self.clip])`, the motor's stock lead a `Cable` to the junction, `yield from cables_ok(self, by=[...])`; one wire over another `over=[self.other]` (aicad help cables) |
| a switch at a travel's end | `LimitSwitch("D2HW_ROLLER")`, `mech.trips_ok(switch, slide, "high", speed=, accel=)`; `turns` leaves its actuator to it (aicad help electrics) |
| a cable held to a face | `self.clip = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=..., y=...), along="x", fix="screw")`, in each cable's via; span's proposals as printed (aicad help clips) |
| a rod or a motor lying down | `.at(x, y, z, axis="+y")` |

## Sounds like

| the user says | in aicad |
|---|---|
| "a focus stage", "a Z axis" | a lead-screw Train, turns over the stroke |
| "can I get a key on that screw?" | reach() on every screw, at the carriage's position |
| "a plotter", "a pen plotter", "a CNC axis" | one belt axis class placed twice, turns(self, [self.x.travel, self.y.travel]) |
| "a CNC router", "a mill" | one ball-screw stage placed three times, turns(..., allow=), covers, drives with a stated cut |
| "is it stiff enough", "how much will it deflect", "will it chatter" | mech.tip_ok with a stated tolerance and force: the band, its top terms and their fixes (aicad help stiffness) |
| "a fan", "a blower", "an impeller in its volute", "spin it a full turn" | mech.Spin and turns_ok: the revolved envelope proves every angle at once |
| "GT2", "a timing belt" | mech.Belt and belt_ok (aicad help belts) |
| "wiring", "a cable chain", "cut list for the harness", "which wire goes where", "pinout" | Cable, cables_ok, aicad export --format cables (aicad help cables); each core on its pin: pins=, wiring_ok (aicad help wiring) |
| "limit switch", "homing", "endstop", "power supply", "stepper driver" | LimitSwitch and mech.trips_ok, PowerSupply, StepperDriver and electrics_ok (aicad help electrics) |
| "cable clips", "tie mounts", "zip-tie the wires down" | Clip from the catalogue (aicad catalog clip), its mount cut for you (aicad help clips) |

More in `resources/sounds-like.md`.

## Known limits

- reach() is conservative: the hand zone (Ø20mm, typical) and a screwdriver's handle are typical sizes, so a
  screw it blocks may still be reachable by a careful hand; say so in the docstring when it is.
- A stroke is swept as a rigid motion: no loads, no friction, no backlash; a lead screw's thread is not modelled.
- A belt is flat in one plane: CoreXY and crossed belts are not modelled; its band overlaps its pulleys' teeth by
  design.
- drives, sag and lifts are statics: belt dynamics and resonance are unchecked (drives says so).
- holds_ok() is a frame of beams, not FEA: a solid block says "not a beam: needs FEA"; for strength its joints are
  bounded (rigid, pinned), not known (aicad help structure). tip_ok bands each joint's stiffness; one it has no
  row for is rigid to EN 1993-1-8's nominally pinned limit, pinned only in the outer bound (aicad help stiffness).
- tip_ok solves a flat plate on its loop (a Ritz superelement, banded by how its screws grip) and each slice's
  torsion (a warping solve); an angle, a rib or a printed part keeps a far wider plate band, its term saying "not a
  superelement" and why: a plate meant to be stiff is flat, its faces parallel. Its first mode is the lumped
  model's, between Dunkerley's and Rayleigh's bounds on the same model (the bands' centres), not the machine's.
- tip_ok's band is a model's. Held to a measured machine (examples/htmcnc) it brackets or centres within 2x on
  two axes of three and misses on the third. A dial on the built machine (measured=) scales the joints to it; a
  calibration-out-of-range refusal means the model misses a term: find it, never move the reading.

## Resources

- `resources/decisions.md`: the recipes: guide rods, LM8UU retention, lead screws, motor mounts, the stroke, tool
  reach, the load path; a belt axis, a printed tooth clamp, an idler tensioner, a servo pen lift, a rod along an axis;
  a stiff belt loop; two axes from one sub-assembly; a router's ball-screw axis; a router's tool tip.
- `resources/numbers.md`: the bought-in parts' sizes, each with its source.
- `resources/sounds-like.md`: a user's words, and what to apply.
- `example/`: a lead-screw stand (base, top, two rods, LM8UU, Tr8x2, a T8 nut under the carriage).
- `examples/plotter_axis` (in aicad's repository): one belt-driven X axis of a pen plotter, a servo pen lift on its
  carriage.
- `examples/plotter` (in aicad's repository): the whole pen plotter, one belt axis class placed twice (the bed's
  turned 90deg), a printed base split in four tiles on feet.
- `aicad help belts`: the belt's declaration, its rules and their sources, drives, sag and lifts.
- `aicad help screws`: a ball-screw drive's parts and drives' speed, thrust and holding; `aicad help cutting`: the
  tip, the cut, turns(allow=), covers, drag chains, feet_ok.
- `aicad help stiffness`: the tool tip's stiffness: tip_ok, its loop, springs and joints, plates as superelements
  and their fallback, the section solve, the bands, break-evens and play, reading its report (the router's, quoted)
  and acting on a straddle, the first mode's line, the bracket coupon, calibrating with a dial (measured=) and what
  its refusal means, the validation machine (examples/htmcnc), and a weak router made stiff.
- `aicad help cables`: a cable run: Cable, junctions before the chain, clamps, cables_ok's rules, the cut list and
  the harness (aicad export --format cables); `aicad help clips`: catalogue clips, their mounts, bundles, spans and
  proposals.
- `examples/router` (in aicad's repository): a desktop router, one ball-screw stage placed three times: 300 x 300
  x 80mm of travel, Z counterbalanced, switched on and on the mains (supplies, drivers, limit switches, an e-stop),
  55.3kg on six rated feet, 34 cables cut to length and held by twenty-seven catalogue clips, 1170 checks.
- `examples/htmcnc` (in aicad's repository): a measured aluminium router reconstructed, its assumptions fixed before
  its first tip_ok (ASSUMPTIONS.md), held against its author's dial: tip_ok's validation, misses and all.
