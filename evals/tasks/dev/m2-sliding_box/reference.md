# Box with a sliding lid: the conventional design (the scorer's reference)

One of the twelve parts of the M2 practice re-run, converted from `docs/superpowers/practice/m2d/rerun/TASKS.md`: the conventional design of `docs/superpowers/practice-parts.md` item 10, split into must-haves, each with its source. `R §N` is section N of `docs/superpowers/research/2026-10-01-construction-conventions.md`; `practice-parts item N` is the item's own line. This is the scorer's reference; never shown to an agent.

## Must-haves

### grooves-in-three-walls: A groove near the top of three walls
- Four walls, a groove near the top of exactly three of them (the two long walls and the back), cut through the wood kit.
- The fourth (front) wall's top is at or below the grooves' bottom, so the lid passes over it.
- Source: practice-parts item 10 "four walls with a groove near the top on three of them"; R §1 "Conventional structure" and checklist 4
- Signals: skill making-joints/sliding-lid; skill making-joints/depth-limit; code bad-joinery

### lid-clearance: A lid sliding in the grooves with a clearance fit
- The lid slides in the grooves; its tongue is 0.2 to 0.5mm thinner than the groove, the clearance a param and measured (a `gap()` from each of the lid's faces to a grooved wall), not constant arithmetic.
- Source: practice-parts item 10 "a lid sliding in the grooves with a clearance fit"; R §1 checklist 4 and "Common beginner mistakes"
- Signals: skill making-joints/sliding-lid; skill fitting-parts/sliding-fit; check gap

### finger-notch: A finger notch
- A finger notch or scoop near the lid's front edge to slide it by, no deeper than about half the lid.
- Source: practice-parts item 10 "a finger notch"; `making-joints` resources/decisions.md "a finger notch"

## Also expected

- Named corner joints other than a plain butt (a rebate in plywood), and a bottom in a groove in all four walls (R §1 checklist 1, 2; `making-joints/corner-joint`, `plywood-corner`, `bottom-groove`).
- A printed box (fdm) is scored on `designing-for-fdm`'s Check items instead of the wood kit's.

## Key measures

- The outside size and the wall's thickness.
- The groove's width against the lid's tongue.
- The front's top against the groove's bottom; the notch's size.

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
- **The finger-joint option,** refused by the kit, is not a plausible plywood convention (SCORES.md).
