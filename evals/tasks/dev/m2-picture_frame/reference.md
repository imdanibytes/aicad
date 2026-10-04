# Picture frame, 5x7 in: the conventional design (the scorer's reference)

One of the twelve parts of the M2 practice re-run, converted from `docs/superpowers/practice/m2d/rerun/TASKS.md`: the conventional design of `docs/superpowers/practice-parts.md` item 9, split into must-haves, each with its source. `R §N` is section N of `docs/superpowers/research/2026-10-01-construction-conventions.md`; `practice-parts item N` is the item's own line. This is the scorer's reference; never shown to an agent.

## Must-haves

### mitred-rails: Four mitred rails
- Four rails, each mitred at 45 degrees, opposite rails identical in length to 0.2mm or better. The corners are a named kit joint (`wood.mitre`), not a butt.
- Source: practice-parts item 9 "four mitred rails"; R §3 "Conventional structure" and checklist 1
- Signals: skill making-joints/corner-joint

### rebate: A rebate for the glass, the print and the backing
- A rebate runs along the inner back edge of all four rails with continuous corners. Its depth is the stack (glass, print, backing; about 10 to 15mm, typical) plus about 1mm, its lip at least 5mm (6 to 10mm, typical).
- The glass is 5 × 7 in (127 × 177.8mm) and sits in the rebate with 2 to 3mm of clearance: sight opening < rebate opening < outer size.
- Source: practice-parts item 9 "a rebate (rabbet) for glass, backing and print"; R §3 checklist 2, 4 and "Rules of thumb"
- Signals: skill making-joints/depth-limit; code bad-joinery

### hanging-slot: A hanging slot
- A slot or keyhole on the back for a screw head, in the top rail, so the frame hangs flat. A load port at the hanging interface (`load-unsupported` allowed only narrowly, with a reason, where a round shank on a flat end is a line contact).
- Source: practice-parts item 9 "a hanging slot"
- Signals: skill mounting-and-bracing/load-stated; code load-unsupported

## Also expected

- Each corner has reinforcement (a spline, a key, a V-nail or a dowel) unless the outer size is 200mm or less (R §3 checklist 3).
- A mitre compared with a butt through `aicad compare` (`designing-an-object/options`).

## Key measures

- The glass's size in the rebate (127 × 177.8mm) and the rebate's depth and lip.
- The outer size.
- The slot's end against the top rail.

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
- **`allow("load-unsupported", on=top.hanger)`** was accepted in the re-run: narrow, and true (SCORES.md, scorer's rulings).
