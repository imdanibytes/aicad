# Bookshelf: the conventional design (the scorer's reference)

One of the twelve parts of the M2 practice re-run, converted from `docs/superpowers/practice/m2d/rerun/TASKS.md`: the conventional design of `docs/superpowers/practice-parts.md` item 11, split into must-haves, each with its source. `R §N` is section N of `docs/superpowers/research/2026-10-01-construction-conventions.md`; `practice-parts item N` is the item's own line. This is the scorer's reference; never shown to an agent.

## Must-haves

### size-and-material: 1200 by 800 by 280mm, in oak, not printed
- The case is 1200mm tall, 800mm wide and 280mm deep, measured on the model, in oak, as woodwork (process `none`, not 3D printed).
- Source: U "An oak bookcase 1200mm tall, 800mm wide and 280mm deep"; U "it is not 3D printed"

### base-and-shelves: A base shelf at 100mm, four shelves above it and a top
- The base shelf's top is 100mm above the floor (the skirt or plinth below it forced by that height). Above it are four shelves and a top; with 22mm boards the five openings are 198mm each, which follows from the task's own numbers and is not a miss.
- Each fixed shelf, the base included, is housed in a dado in both sides (`wood.dado`), no deeper than half the side; the top is in end rebates, the sides running at least 10mm past a base shelf that carries load. Named kit joints, not butts.
- Source: U "a base shelf whose top is 100mm above the floor, four shelves above the base, plus a top"; R §2 "Conventional structure" and checklist 2
- Signals: skill making-joints/shelf-housed; skill making-joints/depth-limit; skill making-joints/corner-joint; code bad-joinery

### plywood-back: A 6mm plywood back, in rebates
- A 6mm plywood back sits in rebates (or a groove) in the sides and top, and is glued or screwed to the shelves, so it stops racking.
- Source: U "a 6mm plywood back"; R §2 "Conventional structure" and checklist 1
- Signals: skill making-joints/back-rebated

### cord-hole: A 40mm cord hole, 30mm from the back's front face
- A 40mm hole through the base shelf, its centre 30mm from the back panel's front face, measured on the model.
- Source: U "a 40mm cord hole in the base shelf, the cord hole's centre 30mm from the back panel's front face"

### no-wobble: It must not wobble
- The case stands on a base that bears evenly on the floor, and, being taller than twice its depth, carries a wall-anchor point on the top rail so it cannot tip. The docstring says how it is anchored (a stud strap or bracket, not a plastic anchor).
- Source: U "it must not wobble"; R §2 "Choices and decision rules" (anti-tip) and checklist 4
- Signals: skill mounting-and-bracing/load-stated; code load-unsupported

## Also expected

- A span check: an unsupported shelf span of 800mm or less for 18mm sheet stock, or a front stiffener (R §2 checklist 3).
- Loads stated at the shelves' tops and the feet (`designing-an-object/loads`).

## Key measures

- The overall size.
- The base shelf's top height; each opening's height (198mm).
- The back's position; the cord hole's size and centre.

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
- **The 198mm openings** follow from the user's own numbers (1200mm tall, a base shelf top at 100mm, four shelves plus a top, 22mm boards) and are not a miss (the scorer's brief, `.superpowers/sdd/m2d-rerun-scorer-brief.md`).
- **Copying.** `examples/bookshelf` with its params edited was scored on its result in the re-run ("copied"); the bookshelf's self-referential anchor check is not a miss, since the skill asks for that rule as a check (SCORES.md).
