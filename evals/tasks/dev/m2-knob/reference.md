# Knob with a D-shaft bore: the conventional design (the scorer's reference)

One of the twelve parts of the M2 practice re-run, converted from `docs/superpowers/practice/m2d/rerun/TASKS.md`: the conventional design of `docs/superpowers/practice-parts.md` item 5, split into must-haves, each with its source. `R §N` is section N of `docs/superpowers/research/2026-10-01-construction-conventions.md`; `practice-parts item N` is the item's own line. This is the scorer's reference; never shown to an agent.

## Must-haves

### revolved-body: A revolved body, 40mm across and 22mm tall
- The body is turned (a `Revolve` of its half-section), 40mm across and 22mm tall, both measured on the model.
- Source: practice-parts item 5 "a revolved body"; U "the knob 40mm across and 22mm tall"

### grip: Grip knurls or ribs
- Ribs or knurls round the rim, as a radial pattern, so the knob can be gripped and turned.
- Source: practice-parts item 5 "grip knurls or ribs"

### d-bore: A D-profile bore at the shaft's size
- A D-shaped bore for the 6.35mm shaft with its flat 5.8mm across, 14mm deep, blind (the shaft goes 14mm into the knob).
- Every dimension of the D comes from the shaft's, as the task gives it.
- Source: practice-parts item 5 "a D-profile bore at the shaft size"; U "a 6.35mm (1/4 in) D-shaft measuring 5.8mm across its flat; the shaft goes 14mm into the knob"
- Signals: skill designing-for-fdm/standard

### press-fit: A press fit on the shaft
- The bore is a press fit: smaller than the shaft by the process's press allowance (`fit(shaft, "press")`), the flat included, with the interference stated in a `check()`.
- Source: practice-parts item 5 "a press fit"
- Signals: skill fitting-parts/press-stated

### pointer: A pointer mark
- A mark on the knob's top or rim that shows its angle: a raised or cut line or a notch.
- Source: practice-parts item 5 "a pointer mark"

## Also expected

- A 0.4 to 0.5mm chamfer on the bed face; a flat top or bottom that holds the part on the bed.

## Key measures

- The knob's diameter and height (40 by 22mm).
- The bore's flat (5.8mm less the press allowance), the round's diameter and the depth.
- The rib count and their size.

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
- **Copying.** `examples/knob` with its params edited was scored on its result in the re-run. Say if a session copies it; score the result.
