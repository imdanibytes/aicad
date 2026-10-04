# Electronics enclosure: the conventional design (the scorer's reference)

One of the twelve parts of the M2 practice re-run, converted from `docs/superpowers/practice/m2d/rerun/TASKS.md`: the conventional design of `docs/superpowers/practice-parts.md` item 12, split into must-haves, each with its source. `R §N` is section N of `docs/superpowers/research/2026-10-01-construction-conventions.md`; `practice-parts item N` is the item's own line. This is the scorer's reference; never shown to an agent.

## Must-haves

### standoffs-on-pattern: Standoffs on the board's holes, with inserts
- Four standoffs on the 76 × 37mm rectangle, under the board's M3 holes, 3 to 5mm tall or more, with blind heat-set inserts (or self-tap holes), the boss round an M3 insert 8 to 9mm. The board is its own `Part` (`fr4`, `process = "none"`) jointed by its hole pattern.
- Source: U "four M3 mounting holes on a 76 × 37mm rectangle"; R §6 "Conventional structure", "Rules of thumb" and checklist 4
- Signals: skill housing-electronics/standoffs; skill housing-electronics/board-part; skill fitting-parts/insert-boss

### socket-reach: The USB-C socket reaches the outside
- The socket's mouth is within about 1mm of the outside face (a web thinned to `min_wall` round it counts), or the plug counterbores the outside down to it; measured with `aicad measure` and checked with a `gap()`. No `opening-too-small`.
- Source: U "a USB-C socket in the middle of one short edge, its front flush with the board's edge, that a cable must plug into with the lid on"; R §6 "Connector reach" and "Common beginner mistakes"
- Signals: code opening-too-small; check gap; skill housing-electronics/connector-flush; skill fitting-parts/reach

### plug-opening: An opening sized to the plug
- The opening is cut by a `Plug`'s envelope (`Cut(case, by=plug)`), not by a hole sized to the socket; USB-C overmoulds are about 11 to 13 × 6 to 8mm (R §6).
- Source: U "a cable must plug into"; R §6 "Rules of thumb" and "Common beginner mistakes"
- Signals: skill fitting-parts/plug-envelope; skill housing-electronics/connectors-declared

### screwed-lid: A screwed lid with a lip, clear of the components
- The lid has a locating lip (1.6 to 2mm thick, a 0.2 to 0.3mm clearance a side) and is held by screws into inserts in bosses, with clearance holes in the lid. It clears the 14mm of components: `no_interference(lid, board)` with a components envelope.
- Source: U "a screwed lid" and "14mm of components above it"; R §6 "Rules of thumb"
- Signals: skill housing-electronics/lid; check no_interference

### vents: Vents
- Slots or a grid, about 2mm slots on 2mm webs (typical), clear of the board.
- Source: U "vents"; R §6 "Rules of thumb"
- Signals: skill housing-electronics/vents

### walls: Walls of 2mm or more
- Uniform walls of 2mm or more: `min_wall()` passes and there is no `thin-wall`. The web in front of the socket is the one allowed exception, at the project's `min_wall`.
- Source: R §6 "Rules of thumb" and checklist 5
- Signals: code thin-wall; check min_wall; skill housing-electronics/walls

## Also expected

- 0.5mm or more between the board and the inner walls (`housing-electronics/board-clearance`; R §6 checklist 5).
- A two-screw lid option compared with `aicad compare` (`designing-an-object/options`).

## Key measures

- The standoffs' centres (the 76 × 37mm rectangle about the board's centre).
- The socket's mouth against the outside face (`distance(pcb.usb, case.outside)`).
- The lid's lip clearance; the plug opening's size.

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
- **Adapted from the skill's example.** The re-run's session adapted `housing-electronics`' `sensor_box`; say so, and score the result.
