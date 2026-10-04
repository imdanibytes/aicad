# Gridfinity bin, 1x2x3u: the conventional design (the scorer's reference)

One of the twelve parts of the M2 practice re-run, converted from `docs/superpowers/practice/m2d/rerun/TASKS.md`: the conventional design of `docs/superpowers/practice-parts.md` item 4, split into must-haves, each with its source. `R §N` is section N of `docs/superpowers/research/2026-10-01-construction-conventions.md`; `practice-parts item N` is the item's own line. This is the scorer's reference; never shown to an agent.

## Must-haves

### grid-footprint: One by two units on the 42mm grid
- The bin covers 1 × 2 units of a 42mm grid; its footprint is the grid less 0.5mm of clearance: 41.5 × 83.5mm.
- Its height is 3 units of 7mm to the top of the wall, with the stacking lip above (generators differ: the docstring names its convention).
- Source: practice-parts item 4 "on a 42 mm grid"; skill numbers.md "Gridfinity grid", "bin footprint", "bin height"
- Signals: skill working-to-a-standard/named; skill working-to-a-standard/constants

### base-profile: The standard's base profile
- Each unit has the standard's foot, 4.75mm tall: 0.8mm at 45 degrees, 1.8mm upright, 2.15mm at 45 degrees, with the bin corner's 3.75mm radius at the foot's top.
- Every dimension of the foot is the standard's, corner radii and gaps included; none rounded or taken from memory.
- Source: practice-parts item 4 "the published standard base profile"; skill numbers.md "Gridfinity foot", "Gridfinity bin corner"; the gridfinity-rebuilt-openscad `src/core/standard.scad`
- Signals: skill working-to-a-standard/every-dimension; skill designing-for-fdm/standard

### stacking-lip: The stacking lip is the standard's
- The lip is 4.4mm tall, drawn from a sharp top edge on the wall's outside face, inward and down: 1.9mm at 45 degrees, 1.8mm upright, 0.7mm at 45 degrees. Its upright is 1.9mm inside the outside face, 0.25mm outside the foot's upright (2.15mm in), so the next bin's foot seats with clearance.
- A lip whose upright sits at the foot's inset, so a stacked bin nests line to line and stands high, is not the standard's.
- Source: practice-parts item 4 "with a stacking lip"; skill numbers.md "Gridfinity stacking lip" (from `STACKING_LIP_LINE` in gridfinity-rebuilt-openscad `src/core/standard.scad`)
- Signals: code thin-wall; skill working-to-a-standard/every-dimension; skill working-to-a-standard/thin-feature

## Also expected

- A hollow bin cut down from the top, stopping above the bed; walls at least `min_wall` (`designing-for-fdm/hollow`, `walls`).
- The lip's thin top is checked on its own, `min_wall(t, on=feature)`, with a narrow `allow()` (`working-to-a-standard/thin-feature`), not a lowered `min_wall` for the project.
- The part's key sizes are measured on the model (`working-to-a-standard/measured`).

## Key measures

- The footprint and the height (the lip included).
- The foot's three steps and its total height.
- The lip's upright against the foot's upright (a stacked bin must clear: about 0.25mm).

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
- **The scorer judges the lip on the model's own geometry** (does a bin stacked on it seat with clearance?), not on memory of the specification (SCORES.md, scorer's rulings).
