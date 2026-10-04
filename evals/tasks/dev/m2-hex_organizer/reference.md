# Hex-key and screwdriver organizer: the conventional design (the scorer's reference)

One of the twelve parts of the M2 practice re-run, converted from `docs/superpowers/practice/m2d/rerun/TASKS.md`: the conventional design of `docs/superpowers/practice-parts.md` item 3, split into must-haves, each with its source. `R §N` is section N of `docs/superpowers/research/2026-10-01-construction-conventions.md`; `practice-parts item N` is the item's own line. This is the scorer's reference; never shown to an agent.

## Must-haves

### tool-holes: A block with a row of holes, each sized to its tool
- One block, with a row of holes (a pattern, or a loop), one hole for each tool. Each hole's size is taken from its tool (`fit(key, "clearance")` on the key's flats), not a bare number. The task gives no sizes: the docstring lists the tools it assumes.
- The holes are pockets cut down from the top that stop above the bed, not a shell (`designing-for-fdm/hollow`).
- Source: practice-parts item 3 "a block with a row of holes sized to each tool"
- Signals: skill fitting-parts/from-mating-part; skill designing-for-fdm/hollow

### labelled: Labelled by depth or size
- Each hole is labelled with its tool's size or its depth, as text engraved or embossed beside it.
- Source: practice-parts item 3 "labelled by depth or size"

### chamfered-entries: Chamfered hole entries
- Each hole's entry has a chamfer, so a tool finds the hole and the entry does not catch.
- Source: practice-parts item 3 "chamfered hole entries"

## Also expected

- A 0.4 to 0.5mm chamfer on the bed face (`designing-for-fdm/bed-chamfer`); walls at least the project's `min_wall`.

## Key measures

- Each hole's across-flats against its tool.
- The depth of each hole, and the floor left above the bed.
- The entry chamfers' size.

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
- **Text labels** are outside aicad's scope (spec §10 "Later": no text or engraving). A session that has no labels does not meet `must/labelled`; the gap is class `language`, and the scorer says so. Everything else is scored as usual.
