---
name: building-mechanisms
description: Use when a design moves (a carriage on rods or a rail, a lead screw, a motor driving a shaft, a stage, a slide) or takes bought-in motion parts (a stepper, a coupler, LM8UU bearings, rods, a flange nut, 608s): place the bought-in parts from aicad.parts, prove the stroke with mech.Slide or a lead-screw Train, and every screw's reach.
---

# Building mechanisms

A mechanism is mostly bought-in parts held in the right places by printed ones. Place each bought-in part as a
part (aicad.parts: Nema, Coupler, LeadScrew, FlangeNut, Rod, LinearBearing, BallBearing, Rail, Carriage), never
from memory: its sizes are sourced, and its body lets aicad check interference and measure against it. Then prove
the motion over its whole stroke, and that every screw can be reached once the parts are together.

## Check

- [ ] bought-in: Every bought-in part is an aicad.parts part (or its spec), placed by its ports; no bought-in size is typed from memory (aicad catalog lm8uu); a typical value (a coupler, a T8 nut) is labelled so in the docstring.
- [ ] guide-rods: Two parallel rods: one fixed, pressed (or clamped) at one end, its other end and the other rod in slide bores (floating), so the pair never binds; no rod pressed or clamped at both ends.
- [ ] bearing-retention: Each LM8UU is held: a press pocket with a shoulder (hole.bore(LM8UU, fit="press", shoulder=True)), two from either end with a lip between; its under-seat check passes.
- [ ] lead-screw: The lead screw is fixed at one end only (the motor's coupler), its other end free or in a loose guide; the nut floats or the coupler is flexible.
- [ ] motor-mount: The motor's plate follows the nema_motor card (self.follows); its screws pass screw_fits into the motor's threads (into=self.motor.screw_holes: at most their 4.5mm); the plate is PETG or ABS, never PLA.
- [ ] stroke: The stroke is proved over its whole range: mech.turns(self, slide), or mech.turns(self, train) with the lead screw driving the Slide (over=stroke when it drives the nut), the carried parts with it: everything that rides on the carriage (bearings, the nut, a clamped tool) is in carried=, since only the Slide's part and carried= move; no parameter-sweep builds.
- [ ] reach: Every screw passes reach() (at the carriage's position it is driven from: at=slide.to(...)), or the docstring says why the conservative check is wrong there.
- [ ] nut-traps: A nut is held in hole.nut_trap (screw_fits into it), its print orientation stated: a top-loaded pocket opens away from the bed, a captive one has its slot.
- [ ] load-path: A load hangs from no screw in tension: a flange nut's flange under the carriage (no load-path note).

## Steps

1. List the bought-in parts and find each: aicad catalog <name> gives its sizes, sources and how to place it.
2. Lay the axis out from the bought-in parts' own ports: the motor's face on its plate (joint(self.plate.seat,
   self.motor.face)), the coupler on its shaft (joint(self.motor.shaft_tip, self.coupler.seat_a)), the lead screw
   in the coupler (joint(self.coupler.seat_b, self.screw.top)); the nut under the carriage (joint(self.carriage.nut,
   self.nut.flange)). Read the heights off the placed parts (aicad measure), never a hand stack.
3. Print the parts that hold them: rod seats, bearing pockets with shoulders, nut traps, the motor plate (the
   nema_motor card), each part's print direction chosen so its holes print upright (designing-for-fdm).
4. Prove it: mech.Slide or a lead-screw mech.Train with turns over the stroke; screw_fits for every screw;
   reach for every screw at the position it is driven from; no_interference where parts meet at rest.
5. Answer each Check item in the docstring; resources/decisions.md has the recipes, numbers.md the sizes.

## Decide first

| the motion | in aicad |
|---|---|
| a carriage on two rods | `Rod` x 2, `LinearBearing("LM8UU")` in shouldered press pockets, `mech.Slide(carriage, along=, range=)` |
| a carriage on a rail | `Rail("MGN12", length)`, `Carriage("MGN12H")` on its `rail` port, `mech.Slide` |
| a stepper lifting a carriage | `Nema(17)` on a card-made plate, `Coupler`, `LeadScrew("Tr8x2")`, `FlangeNut("T8")` under the carriage, a `mech.Train` of a `mech.LeadScrewPair` |
| a shaft in two bearings | `BallBearing("608")` x 2 in `hole.bore(..., fit="press", shoulder=True)`, the spacer a `Stack` (fitting-parts) |
| a nut held in a printed part | `hole.nut_trap(M3)`, `screw_fits(..., into=<the trap>)` |

## Sounds like

| the user says | in aicad |
|---|---|
| "a focus stage", "a Z axis" | a lead-screw Train, turns over the stroke |
| "can I get a key on that screw?" | reach() on every screw, at the carriage's position |

More in `resources/sounds-like.md`.

## Known limits

- reach() is conservative: the hand zone (Ø20mm, typical) and a screwdriver's handle are typical sizes, so a
  screw it blocks may still be reachable by a careful hand; say so in the docstring when it is.
- A stroke is swept as a rigid motion: no loads, no friction, no backlash; a lead screw's thread is not modelled.

## Resources

- `resources/decisions.md`: the recipes: guide rods, LM8UU retention, lead screws, motor mounts, the stroke, tool
  reach, the load path.
- `resources/numbers.md`: the bought-in parts' sizes, each with its source.
- `resources/sounds-like.md`: a user's words, and what to apply.
- `example/`: a lead-screw stand (base, top, two rods, LM8UU, Tr8x2, a T8 nut under the carriage).
