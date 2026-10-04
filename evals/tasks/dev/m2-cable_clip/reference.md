# Cable clip for a desk edge: the conventional design (the scorer's reference)

One of the twelve parts of the M2 practice re-run, converted from `docs/superpowers/practice/m2d/rerun/TASKS.md`: the conventional design of `docs/superpowers/practice-parts.md` item 2, split into must-haves, each with its source. `R §N` is section N of `docs/superpowers/research/2026-10-01-construction-conventions.md`; `practice-parts item N` is the item's own line. This is the scorer's reference; never shown to an agent.

## Must-haves

### c-clamp: A C-shaped clamp for a given desk thickness
- A C-profile whose two jaws grip a desk's edge. The task gives no thickness: the docstring states the desk thickness it assumes, and the gap between the jaws is measured against it (a clip that grips, not a loose hook).
- The clamp's bend lies in the layers' plane (printed on its side), so the jaws flex along the layers.
- Source: practice-parts item 2 "a C-shaped clamp for a given desk thickness"; R §7 "Snap fits" and checklist 2
- Signals: skill designing-for-fdm/layers; code load-across-layers

### cable-channel: A round channel for the cable
- A round channel runs the length of the clip, sized from the cable's stated diameter (assumed, as the task gives none) with a clearance, not a bare number.
- Source: practice-parts item 2 "a round channel"; R §6 "Clearance"
- Signals: skill fitting-parts/from-mating-part

### snap-slot: A snap-in slot narrower than the cable
- The channel opens through a slot narrower than the cable, so the cable snaps in and stays.
- The lips that give way flex in the bed's plane, taper from root to tip and have a root fillet of half their thickness or more; PETG or nylon, not PLA.
- Source: practice-parts item 2 "a snap-in slot narrower than the cable"; R §7 "Snap fits" and checklist 4
- Signals: skill designing-for-fdm/flex

## Also expected

- A `check()` that the slot is narrower than the cable and the channel wider (`fitting-parts/press-stated` where a press is meant).
- A root fillet of at least 0.5 times the beam's thickness on each jaw (R §7 "Rules of thumb").

## Key measures

- The jaw gap against the stated desk thickness.
- The channel's diameter and the slot's width against the stated cable.
- The jaws' thickness at root and tip.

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
