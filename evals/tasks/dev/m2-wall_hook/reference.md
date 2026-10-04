# Wall hook: the conventional design (the scorer's reference)

One of the twelve parts of the M2 practice re-run, converted from `docs/superpowers/practice/m2d/rerun/TASKS.md`: the conventional design of `docs/superpowers/practice-parts.md` item 1, split into must-haves, each with its source. `R §N` is section N of `docs/superpowers/research/2026-10-01-construction-conventions.md`; `practice-parts item N` is the item's own line. This is the scorer's reference; never shown to an agent.

## Must-haves

### back-plate-holes: A back plate with two countersunk screw holes
- A flat back plate that lies against the wall, with two screw holes through it.
- Each hole is countersunk on the front face, so a screw head sits at or below the face. The holes are sized from the screw (`clearance()` or a stated clearance), not a bare number. The task names no screw: the docstring says which it assumes.
- Source: practice-parts item 1 "a back plate with two countersunk screw holes"
- Signals: skill fitting-parts/from-mating-part

### curved-arm-lip: A curved arm with a lip
- An arm leaves the plate and curves (an arc or fillets, not a straight stub) up into a lip at its tip, so what hangs on it cannot slide off.
- What hangs rests on the arm's top face, never on the lip's outer side.
- Source: practice-parts item 1 "a curved arm with a lip"; R §7 "Hooks: print on the side, so the hook's curve lies in the XY plane"
- Signals: skill mounting-and-bracing/arm-under-shelf

### printed-on-side: Printed on its side for strength
- The docstring says which face lies on the bed and why. The part is modelled on its side (the plate's edge down), or `[fdm] print_direction` says so, so the hook's curve lies in the layers' plane and the load runs along the layers.
- The build has no `load-across-layers` warning.
- Source: practice-parts item 1 "printed on its side for strength"; R §7 checklist 1 and 2
- Signals: code load-across-layers; skill designing-for-fdm/layers; skill mounting-and-bracing/print-orientation

## Also expected

- Every inside corner on the load path has a fillet of 1mm or more (R §7 checklist 3).
- Each screw hole has at least one hole diameter of wall round it (R §7 checklist 5).
- PETG, not PLA, for a sustained load (R §7 "Material"); a 0.4 to 0.5mm chamfer on the bed face (`designing-for-fdm/bed-chamfer`).
- The top screw within about 15mm of the arm, or as high as the driver's clearance allows (`mounting-and-bracing/wall-fixing`); the docstring says which.

## Key measures

- The countersink's diameter against the screw head; the holes' centres.
- The lip's height and the curve's radius; the plate's and arm's thickness.
- Which face is down, and the overall size.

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
