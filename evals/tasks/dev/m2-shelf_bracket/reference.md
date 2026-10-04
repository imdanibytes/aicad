# Shelf bracket: the conventional design (the scorer's reference)

One of the twelve parts of the M2 practice re-run, converted from `docs/superpowers/practice/m2d/rerun/TASKS.md`: the conventional design of `docs/superpowers/practice-parts.md` item 6, split into must-haves, each with its source. `R §N` is section N of `docs/superpowers/research/2026-10-01-construction-conventions.md`; `practice-parts item N` is the item's own line. This is the scorer's reference; never shown to an agent.

## Must-haves

### l-shape: An L: a wall leg and an arm
- A wall leg screwed flat to the wall and a horizontal arm at its top whose flat top face carries the shelf, in the order a bracket is conventionally made: the triangle below the shelf, never above it. The task gives no shelf: the docstring states the depth it assumes.
- Source: practice-parts item 6 "an L with a diagonal gusset"; R §5 "Conventional structure"
- Signals: skill mounting-and-bracing/arm-under-shelf; code port-obstructed; code load-on-brace

### diagonal-gusset: A diagonal gusset below the arm
- A gusset (a solid web, not a slim strut) runs from low on the wall leg up and out to the arm, entirely below the arm's top face, meeting the arm at half the arm's length or more from the wall.
- The arm is 2/3 to 3/4 of the stated shelf depth, in a `check()`.
- Source: practice-parts item 6 "a diagonal gusset"; R §5 "Rules of thumb" and "Choices and decision rules"
- Signals: skill mounting-and-bracing/brace-below; skill mounting-and-bracing/arm-length

### slotted-holes: Slotted screw holes on the wall leg
- Two or more slotted holes in the wall leg, so the bracket can be adjusted to the wall's fixings. The top one is within 15mm of the arm's top face, or as high as the screw head's clearance allows; sized from the screw, not a bare number.
- Source: practice-parts item 6 "slotted screw holes on the wall leg"; R §5 checklist 5
- Signals: skill mounting-and-bracing/wall-fixing; skill fitting-parts/from-mating-part

### load-along-gusset: The load stated, along the gusset
- The arm's top face is a port with `load=` pointing into it, in the part's own axes (down, in use), so the gusset carries the load in compression. No `port-obstructed`, no `load-on-brace`, no `load-unsupported`.
- Printed in SLS, the part is near-isotropic: the service decides its orientation, and the report says so. In CNC aluminium, the setups are named.
- Source: practice-parts item 6 "load along the gusset"; R cross-cutting finding 1; R §5 "Printed brackets"
- Signals: code load-unsupported; code port-obstructed; code load-on-brace; skill mounting-and-bracing/load-stated; skill designing-an-object/loads; skill mounting-and-bracing/print-orientation

## Also expected

- Shelf fixing: holes up through the arm, or a named clip (`mounting-and-bracing/shelf-fixing`).
- A fillet of 2mm or more at the inside corner and a boss round each screw hole (R §5 "Rules of thumb", single source).

## Key measures

- The arm's length from the wall face, against the stated shelf depth.
- The top slot's distance below the arm's top face.
- Where the gusset meets the arm, and its thickness.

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
