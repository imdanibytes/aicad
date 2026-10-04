# Pipe flange, DN25: the conventional design (the scorer's reference)

One of the twelve parts of the M2 practice re-run, converted from `docs/superpowers/practice/m2d/rerun/TASKS.md`: the conventional design of `docs/superpowers/practice-parts.md` item 7, split into must-haves, each with its source. `R §N` is section N of `docs/superpowers/research/2026-10-01-construction-conventions.md`; `practice-parts item N` is the item's own line. This is the scorer's reference; never shown to an agent.

## Must-haves

### turned-hub-and-disc: A revolved hub and disc
- The flange is turned: one `Revolve` of its half-section (hub and disc), with the bolt holes drilled after.
- The type is named (weld neck or slip-on) and the hub is that type's: a weld neck's hub tapers to the pipe's outside diameter and is bored to the pipe's inside; a slip-on's is straight and bored to the pipe's outside plus a clearance.
- Source: practice-parts item 7 "a revolved hub and disc"; R §9 "Choices and decision rules" and checklist 2, 3
- Signals: skill machining-parts/turned; skill working-to-a-standard/type

### standard-dimensions: The standard's dimensions
- Every dimension is the named standard's, none from memory. For EN 1092-1 DN25 PN16: outside diameter 115mm, bolt circle 85mm, 4 holes of 14mm. For ASME B16.5 NPS 1 class 150: 110mm, 79.4mm, 4 holes of 16mm. A weld neck's hub is the table's (EN 1092-1 type 11 PN16 DN25: hub 46mm, wall 2.6mm, overall length 40mm, straight length 6mm, root radius 4mm).
- The docstring names the standard, the part, the size and the class, each constant with its source.
- Source: practice-parts item 7 "a bolt circle to the standard's dimensions"; R §9 "never invent dimensions"; skill numbers.md "Flanges" (EN 1092-1; wermac.org PN16 weld-neck table)
- Signals: skill machining-parts/standard; skill working-to-a-standard/named; skill working-to-a-standard/every-dimension

### bolt-circle: The bolt circle straddles the centre lines
- The bolt count is a multiple of 4, equally spaced, offset by half a pitch: no hole on a centre line, `Holes(at=polar(n, K/2, start=180deg/n))`. One hole's centre is measured on the model.
- Source: practice-parts item 7 "a bolt circle"; R §9 checklist 1
- Signals: skill working-to-a-standard/pattern

### raised-face: A raised face
- A raised face (RF) on the gasket side, to the table's size: for EN 1092-1 DN25 PN16, 68mm across and 2mm proud; for ASME B16.5 NPS 1 class 150, 50.8mm and 1.6mm.
- Source: practice-parts item 7 "a raised face"; R §9 checklist 4; skill numbers.md "Flanges"

### edges-broken: Chamfers on every outside edge
- Every outside edge is broken with a 0.2 to 0.5mm chamfer or round: the rim, the raised face's outer edge, the bore's mouths and each hole's mouth. A drilled hole's exit edge is not counted.
- Source: practice-parts item 7 "chamfers"; R §11 "Common beginner mistakes"
- Signals: skill machining-parts/edges

## Also expected

- The flange's stock, setups and holes are stated (`machining-parts/stock`, `setups`, `holes`); tolerances only on the bore and locating faces.
- A slip-on option compared with `aicad compare` where both types are plausible.

## Key measures

- Outside diameter, bolt circle, hole size and count.
- The raised face's diameter and height; one bolt hole's centre.
- The hub's diameter, length and bore.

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
- **The raised face's outer edge** counted as an outside edge in the re-run; drilled holes' exit edges did not (SCORES.md, scorer's rulings).
- **Hub sizes** from a standard's table are checked against the table, not accepted from the docstring's claim.
