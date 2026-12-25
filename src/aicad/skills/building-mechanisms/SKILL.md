---
name: building-mechanisms
description: Use when a design moves (a carriage on rods or a rail, a lead or ball screw, a motor driving a shaft, a stage, a slide, a belt drive (GT2 pulleys, a belt clamped at a carriage, a tensioner), a linkage (a folding chair, a lamp's arms, a four-bar), a wheel that turns without end (a fan, an impeller, a disc), gears, springs that balance a load, a servo lift) or takes bought-in motion parts (a stepper, a DC motor, a servo, a coupler, LM8UU bearings, rods, a flange nut, a ball screw and its BK/BF supports, MGN rails, 608s, pulleys, idlers, a drag chain, its cables): place the bought-in parts from the mech kit (aicad.kits.mech), prove every motion over its range with turns_ok, declare a belt with mech.Belt and prove it with belt_ok, size each motor with drives_ok, balance and spring it with balance_ok and springs_ok, check its stiffness with stiffness_ok, route the cables with Cable and cables_ok, and every screw's reach. A machine that moves a tool (a router, a plotter): aicad help machine_tools too.
---

# Building mechanisms

A mechanism is mostly bought-in parts held in the right places by made ones. Place each bought-in part as a part
(aicad.kits.mech: Nema, DcMotor, Servo, Coupler, LeadScrew, FlangeNut, BallScrew, BallNut, EndSupport, Rod,
LinearBearing, BallBearing, Rail, Carriage, Pulley, Idler, ServoHorn; aicad.parts: Foot; aicad.kits.cnc: Extrusion,
DragChain), never from memory: its sizes are sourced, and its body lets aicad check interference and measure against it. Then prove every
motion over its whole range, that each motor drives it and each spring holds it, how far it gives under its load,
and that every screw can be reached once the parts are together.

## Check

- [ ] bought-in: Every bought-in part is a catalogue part (the mech kit's, aicad.parts' hardware) or its spec, placed by its ports; no bought-in size is typed from memory (aicad catalog lm8uu); a typical value (a coupler, a T8 nut) is labelled so in the docstring; a parameter no maker publishes is measured, and says so.
- [ ] guide-rods: Two parallel rods: one fixed, pressed (or clamped) at one end, its other end and the other rod in slide bores (floating), so the pair never binds; no rod pressed or clamped at both ends. Each LM8UU is held in a press pocket with a shoulder (hole.bore(LM8UU, fit="press", shoulder=True)), two from either end with a lip between; its under-seat check passes.
- [ ] lead-screw: The lead screw is fixed at one end only (the motor's coupler), its other end free or in a loose guide; the nut floats or the coupler is flexible.
- [ ] motor-mount: The motor's plate follows the nema_motor card (self.follows); its screws pass screw_fits into the motor's threads (into=self.motor.screw_holes: at most their 4.5mm); a printed plate is PETG or ABS, never PLA.
- [ ] stroke: Every motion is proved over its whole range: mech.turns_ok(self, slide), mech.turns_ok(self, train) with the lead screw driving the Slide (over=stroke when it drives the nut), a mech.Linkage swept by its drive, a mech.Spin a whole turn; the carried parts with it: everything that rides on the carriage (bearings, the nut, a clamped tool) is in carried=, since only the Slide's part and carried= move; range= and at= are on one scale you choose, at= where the part is built on it (not offsets from its placement); no parameter-sweep builds. Two axes of one design are one sub-assembly class exporting its motion (self.port("travel", slide)), placed twice and swept from the machine: mech.turns_ok(self, [self.x.travel, self.y.travel]).
- [ ] reach: Every screw passes reach() (at the carriage's position it is driven from: at=slide.to(...)), or the docstring says why the conservative check is wrong there. A machine on feet stands on a desk: a screw driven up from under its base is blocked, unless driven at the bench (reach(..., desk=False)).
- [ ] nut-traps: A nut is held in hole.nut_trap (screw_fits into it), its print orientation stated: a top-loaded pocket opens away from the bed, a captive one has its slot.
- [ ] load-path: structure.holds_ok(...) (from aicad.kits import structure) passes on each belt loop (its towers and what joins them) and on the heaviest load path, and belt_ok's frame rule passes, with no force typed that the model has (aicad help structure); a load hangs from no screw in tension: a flange nut's flange under the carriage. A point that must hold its place under a load is checked: structure.stiffness_ok(point, ground, load=, within=, by=[...]) passes, or straddles with its decides: line acted on (a fix, or its test) or allowed saying what decides each direction and the test that settles it (self.allow("stiffness-straddles", reason=...)); its top term is read before buying stiffer guides, and no stiffness is typed but a measured one (a coupon's Bracket(..., stiffness=); aicad help stiffness).
- [ ] belt: An open belt clamped at the carriage (mech.Belt(..., ends=(clamp_a, clamp_b)), mech.belt_clamp()), its wraps from the mech kit (Pulley, Idler, or a stack of F695s on its back), belt_ok(belt, slide=...) passing; its tensioner a Slide on its idler (tensioner=), locked by a screw (never a free spring on an axis that reverses), its range at least belt_ok's travel (2mm + stretch + installation slack); a closed loop only between shafts, its stock length reached.
- [ ] drive-sizing: Each motor passes mech.drives_ok(motor, motion, accel=, speed=) on its coordinate (a slide, a train, a swing, a spin, a linkage's drive) with no inertia-ratio warning, or the docstring says why (a closed-loop driver); each guide rod passes mech.sag_ok; no mass typed as a constant (mass(part) reads it). A NEMA 23 states its supply (supply=48); a ball screw is a mech.BallScrewPair with its supports and coupler, no stall-thrust or backdrives warning (a vertical axis held by a brake or counter=); a load it works against is stated (force=). Springs are re-solved at every pose (mech.springs_ok); a spring-balanced mechanism passes mech.balance_ok(self, motions, within=).
- [ ] pen-lift: A servo lifts the pen (or a light tool) and gravity lowers it: mech.Swing on the horn plus mech.Follower on the sleeve, turns over the swing (the lift's travel in its message), mech.lifts_ok passing with no servo-preload warning; the pen and holder at most 45g.
- [ ] cables: Each motor's cable is a Cable (aicad help cables), the cable chosen first and the chain by bend's message; a stock lead ends at a junction on the carriage before the chain (a port both cables share, hardware=JST_VH: XH does not hold a 0.5mm² core), never in it; every cable held by catalogue clips (Clip("HT_MB4A", on=self.base, face="+z", at=xyz(...), along="x"): aicad help clips), along= the way the cable runs, cables that run together sharing a clip, no part of your own with a port; span's proposals pasted where a still span runs too long; a wire that has to get past another's run lies over it (Cable(..., over=[self.other]), as apart's failure proposes), the crossing rule passing with each hump laid; each terminal sits on its part (seated); yield from cables_ok(self, by=[...]) passes, every motion that moves an end, a clip or a chain listed; aicad export --format cables writes the cut list and the harness; each core on its pins: yield from wiring_ok(self) passes, matched by role, wiring= only where the match is ambiguous or yours (aicad help wiring).

## Steps

1. List the bought-in parts and find each: aicad catalog <name> gives its sizes, sources and how to place it.
2. Lay the mechanism out from the bought-in parts' own ports: the motor's face on its plate (joint(self.plate.seat,
   self.motor.face)), the coupler on its shaft (joint(self.motor.shaft_tip, self.coupler.seat_a)), the lead screw
   in the coupler (joint(self.coupler.seat_b, self.screw.top)); the nut under the carriage (joint(self.carriage.nut,
   self.nut.flange)). Read the heights off the placed parts (aicad measure), never a hand stack.
3. Make the parts that hold them: rod seats, bearing pockets with shoulders, nut traps, the motor plate (the
   nema_motor card), each printed part's direction chosen so its holes print upright (designing-for-fdm).
4. Declare each motion (a Slide, a Train, a Swing, a Spin, a Linkage) and prove it: turns over its range;
   screw_fits for every screw; reach for every screw at the position it is driven from; no_interference where parts
   meet at rest; structure.holds_ok(...) on each belt loop (aicad help structure).
5. Size each motor against its motion (drives_ok), each spring at every pose (springs_ok), a balanced mechanism's
   residual (balance_ok); check how far a point that must hold its place gives under its load (structure.stiffness_ok).
6. A mechanism of repeated axes: build the axis once as an Assembly in its own frame, exporting its travel, belt,
   carriage and the parts the machine checks (self.port(...)); place it twice; check what meets both axes from the
   machine (resources/decisions.md, "Two axes from one sub-assembly"; examples/plotter).
7. Answer each Check item in the docstring; resources/decisions.md has the recipes, numbers.md the sizes.

## Decide first

| the motion | in aicad |
|---|---|
| a carriage on two rods | `Rod` x 2, `LinearBearing("LM8UU")` in shouldered press pockets, `mech.Slide(carriage, along=, range=)` |
| a carriage on a rail | `Rail("MGN12", length)`, `Carriage("MGN12H")` on its `rail` port, `mech.Slide` |
| a stepper lifting a carriage | `Nema(17)` on a card-made plate, `Coupler`, `LeadScrew("Tr8x2")`, `FlangeNut("T8")` under the carriage, a `mech.Train` of a `mech.LeadScrewPair` |
| a ball-screw axis | `BallScrew("SFU1204", 450*mm)` on `EndSupport("BK10")` and `("BF10")`, `BallNut` under the plate, `Coupler(..., kind="slit")`, `Nema(23, model=...)`, `mech.BallScrewPair(..., supports=, coupler=)` |
| a shaft in two bearings | `BallBearing("608")` x 2 in `hole.bore(..., fit="press", shoulder=True)`, the spacer a `Stack` (fitting-parts) |
| a nut held in a printed part | `hole.nut_trap(M3)`, `screw_fits(..., into=<the trap>)` |
| a belt axis | `Pulley(20)` on the motor, `Idler(20)`, `mech.Belt([...], ends=...)`, `mech.belt_clamp()` on the carriage |
| a servo lift | `Servo("SG90")`, `ServoHorn`, `mech.Swing` + `mech.Follower`, `mech.lifts_ok` |
| arms that fold or reach (a chair, a lamp, a four-bar) | `mech.Linkage(ground, pins, drive=, range=)`, `mech.transmission_ok`, `mech.stands_ok`, `mech.catches_ok`; a four-bar to two poses by `mech.Linkage.synthesise` (aicad help gears) |
| a wheel that turns without end (an impeller in its volute, a fan, a blower, a disc; "spin it a full turn") | `mech.Spin(self.impeller, about=self.motor.shaft, symmetry=14)`, `mech.turns_ok(self, spin)`: the whole turn by its revolved envelope in seconds, one period swept only where a part reaches inside it; about a motor's `shaft` the shaft turns with it (no `rides=[motor]`); never a 360deg `Swing` (aicad help mech.Spin) |
| a part turned at a ratio of another (cams at half the crank, a pump on a belt, a slide on a screw) | `mech.tie(driven, to=driver, ratio=, phase=)`: one motion state, so `mech.turns_ok(self, driver)` sweeps the whole tied family; a tied `mech.Swing(..., range=None)` takes its range from the tie |
| several joints at once, or a family of configurations ("every key, only one opens") | `mech.grid_ok(self, [a, b], lines=4)` or `mech.poses_ok(self, motions, at=[...])`; `mech.every_ok(name, mech.Space(params=..., where=...), test, expect="one")` |
| "this happens before that" over a motion | `mech.before_ok(mech.event(...), mech.event(...), margin=)`; the clearances at the build pose before a long sweep: `aicad measure FILE --clearances MOTION` |
| springs that hold a load up | `mech.ExtensionSpring(spec, a, b)` between two ports, `mech.springs_ok(self, motions)`, `mech.balance_ok(self, motions, within=0.05)` |
| how far it gives under a load | `structure.stiffness_ok(self.arm.end, self.base, load=20*N, within=0.05*mm)` (aicad help stiffness) |
| a cable to the controller | `Cable("CF10_4X05C", ends=(junction, terminal), via=[self.chain, self.clip])`, the motor's stock lead a `Cable` to the junction, `yield from cables_ok(self, by=[...])`; one wire over another `over=[self.other]` (aicad help cables) |
| a switch at a travel's end | `LimitSwitch("D2HW_ROLLER")` (the devices kit's: `from aicad.kits.devices import LimitSwitch`), `mech.trips_ok(switch, slide, "high", speed=, accel=, homing=cnc.GRBL)`; `turns` leaves its actuator to it (aicad help switches) |
| a cable held to a face | `self.clip = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=..., y=...), along="x", fix="screw")`, in each cable's via; span's proposals as printed (aicad help clips) |

## Sounds like

| the user says | in aicad |
|---|---|
| "can I get a key on that screw?" | reach() on every screw, at the carriage's position |
| "is it stiff enough", "how much will it deflect" | structure.stiffness_ok(point, ground, load=, within=): the band, its top terms and their fixes (aicad help stiffness) |
| "GT2", "a timing belt" | mech.Belt and belt_ok (aicad help belts) |
| "it should stay where I leave it", "a spring-balanced lamp" | mech.balance_ok and mech.springs_ok over the motions |
| "wiring", "a cable chain", "cut list for the harness", "which wire goes where", "pinout" | Cable, cables_ok, aicad export --format cables (aicad help cables); each core on its pin: pins=, wiring_ok (aicad help wiring) |
| "limit switch", "endstop", "power supply", "stepper driver" | LimitSwitch and mech.trips_ok, PowerSupply, StepperDriver (aicad.kits.devices) and electrics_ok (aicad help switches, aicad help electrics) |

More in `resources/sounds-like.md`.

## Known limits

- reach() is conservative: the hand zone (Ø20mm, typical) and a screwdriver's handle are typical sizes, so a
  screw it blocks may still be reachable by a careful hand; say so in the docstring when it is.
- A stroke is swept as a rigid motion: no loads, no friction, no backlash; a lead screw's thread is not modelled.
- A belt is flat in one plane: CoreXY and crossed belts are not modelled; its band overlaps its pulleys' teeth.
- drives, sag, lifts and balance are statics: belt dynamics and resonance are unchecked (drives says so).
- structure.holds_ok() is a frame of beams, not FEA: a solid block says "not a beam: needs FEA"; its joints are bounded
  (rigid, pinned), not known (aicad help structure). stiffness_ok bands each joint's stiffness; one it has no row
  for is rigid to EN 1993-1-8's nominally pinned limit, pinned only in the outer bound (aicad help stiffness).
- stiffness_ok solves a flat plate on its loop (a Ritz superelement, banded by how its screws grip) and each slice's
  torsion (a warping solve); an angle, a rib or a printed part keeps a far wider plate band, its term saying "not a
  superelement" and why: a plate meant to be stiff is flat, its faces parallel. Its first mode is the lumped
  model's, between Dunkerley's and Rayleigh's bounds on the same model (the bands' centres), not the machine's.

## Resources

- `resources/decisions.md`: the recipes: guide rods, LM8UU retention, lead screws, motor mounts, the stroke, tool
  reach, the load path; a belt axis, a printed tooth clamp, an idler tensioner, a servo pen lift, a rod along an
  axis; a stiff belt loop; two axes from one sub-assembly.
- `resources/numbers.md`: the bought-in parts' sizes, each with its source.
- `resources/sounds-like.md`: a user's words, and what to apply.
- `example/`: a lead-screw stand (base, top, two rods, LM8UU, Tr8x2, a T8 nut under the carriage).
- `examples/slide`, `examples/stage`, `examples/chair`, `examples/gripper`, `examples/plotter_axis`, `examples/plotter`
  (in aicad's repository): a slide, a stage, a folding linkage, a compliant gripper, one belt axis and the machine of
  two of them, a printed base split in four tiles on feet.
- `aicad help belts`: the belt's declaration, its rules and their sources, drives, sag and lifts; `aicad help
  screws`: a ball-screw drive's parts and drives' speed, thrust and holding; `aicad help gears`: gears, linkages,
  springs and balance; `aicad help machines`: a machine's travel, stance and frame.
- `aicad help stiffness`: stiffness_ok at any point: the loop, springs and joints, plates as superelements and
  their fallback, the section solve, the bands, break-evens and play, reading its report and acting on a straddle,
  the first mode's line, the bracket coupon.
- `aicad help cables`: a cable run: Cable, junctions before the chain, clamps, cables_ok's rules, the cut list and
  the harness (aicad export --format cables); `aicad help clips`: catalogue clips, their mounts, bundles, spans and
  proposals.
- `aicad help machine_tools`: a machine that moves a tool (a router, a plotter): its travel and area, the cut, the tip.
