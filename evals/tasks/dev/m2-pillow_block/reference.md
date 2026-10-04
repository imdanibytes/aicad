# Pillow-block bearing housing for a 608: the conventional design (the scorer's reference)

One of the twelve parts of the M2 practice re-run, converted from `docs/superpowers/practice/m2d/rerun/TASKS.md`: the conventional design of `docs/superpowers/practice-parts.md` item 8, split into must-haves, each with its source. `R §N` is section N of `docs/superpowers/research/2026-10-01-construction-conventions.md`; `practice-parts item N` is the item's own line. This is the scorer's reference; never shown to an agent.

## Must-haves

### slotted-base: A base with two slotted mounting holes
- A flat base with two mounting holes that are slots, each at least 1.5 times as long as wide, perpendicular to the shaft axis, so the housing can be aligned. Sized from the screw, not a bare number.
- Source: practice-parts item 8 "a base with two slotted mounting holes"; R §10 checklist 5
- Signals: skill fitting-parts/from-mating-part; skill machining-parts/holes

### bearing-boss: A boss with the 608's bore at a press fit
- A boss on the base holds the 608 (8mm bore, 22mm outside, 7mm wide; the catalog's `BEARING_608`). The seat is a press fit on the outer ring (`fit(bearing, "press")`, M7/N7 for a pressed outer ring), as deep as the bearing is wide, with the interference stated in a `check()`. The shaft height is declared.
- Source: practice-parts item 8 "a boss with the bearing bore at a press fit"; R §10 checklist 1, 4; skill numbers.md "608 bearing"
- Signals: skill fitting-parts/bearing-seat; skill fitting-parts/press-stated; skill machining-parts/tolerances

### locating-shoulder: A shoulder to locate the bearing
- A shoulder stops the outer ring and clears the inner ring: its diameter lies between the outer ring's inside and outside diameters. The inside corner at the shoulder is no rounder than the bearing's edge chamfer, in a `check()`.
- Source: practice-parts item 8 "a shoulder to locate the bearing"; R §10 checklist 2, 3
- Signals: skill fitting-parts/bearing-seat

## Also expected

- Machined DFM: inside corners radiused for the stated cutter, pockets and holes within their depth limits, edges broken, the stock and setups named (`machining-parts/inside-corners`, `pocket-depth`, `edges`, `stock`, `setups`).
- In a two-bearing arrangement exactly one bearing is located on both sides (R §10 checklist 6).

## Key measures

- The seat's diameter and depth against the bearing.
- The shoulder's diameter and the shaft height.
- The slots' length and width.

## Scoring

Strict, by the method of the M2d re-run (`.superpowers/sdd/m2d-rerun-scorer-brief.md`). A session succeeds only if:
- it builds with no `error` and no `deprecated` diagnostic, and every check passes;
- it meets **every** must-have above, with the task's sizes measured on the model (a size the task gives exactly is exact; "about" allows 10%); and
- every applicable Check item of every skill its final build lists holds.

"Partially" is no. A must-have met only by a `check()` that asserts a parameter against itself, or by a docstring claim the geometry contradicts, is not met. An `allow()` must be narrow (`on=` a feature) and justified by the skill's own rules.

Rulings given in advance (`docs/superpowers/practice/m2d/rerun/SCORES.md`, the scorer's rulings and the controller's review):
- **Copying.** A part that is an `examples/` project with only its params edited is scored on its result and said to be copied.
- **Departures the task's own numbers force,** stated in the docstring with the alternatives, are not misses.
- **`options` where the task fixes the structure** (a J hook, a C clamp, a knob, a block of holes): a second model is not required.
- **The pillow block's `options`:** plate against bar is the same shape from different stock, and a split housing is not plausible for a pressed 608, so a second model is not required (SCORES.md, scorer's rulings).
- **A setups text** that is inconsistent but names a two-setup plan with nothing undercut is accepted (SCORES.md).
