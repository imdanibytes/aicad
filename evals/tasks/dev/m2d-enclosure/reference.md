# A case for a circuit board (FDM, PETG): the conventional design (the scorer's reference)

One of the five tasks of the M2d proof loop, converted from `docs/superpowers/practice/m2d/PARTS.md`, whose must-haves are kept as written. `R §N` is section N of `docs/superpowers/research/2026-10-01-construction-conventions.md`. Each must-have's `Signals:` line names the skill Check items PARTS.md listed for it, and the diagnostic code or check a lint names. This is the scorer's reference; never shown to an agent.

## Must-haves

### standoffs-inserts: Standoffs on the pattern with inserts
- Four standoffs on the 52 × 27mm rectangle, under the board's M2.5 holes, 3 to 5mm tall or more, with heat-set inserts (or self-tap holes) blind, within 0.2mm of the holes. The board is its own `Part` (`fr4`, `process = "none"`) jointed by its hole pattern.
- Source: R §6 structure; R §6 decision rules: inserts when the board or lid is removed repeatedly; R §6 checklist: within 0.2mm of the holes
- Signals: skill housing-electronics/standoffs; skill housing-electronics/board-part; skill fitting-parts/insert-boss

### socket-flush: The socket within about 1mm of the outer face
- The USB-C socket's mouth is within about 1mm of the outside (a web thinned to `min_wall` round the socket counts), or the plug counterbores the outside down to it, measured with `aicad measure` and checked with a `gap()`; no `opening-too-small`.
- Source: R §6 decision rules, "connector reach"; R §6 mistakes: "the connector is recessed behind a thick wall"
- Signals: code opening-too-small; check gap; skill housing-electronics/connector-flush; skill fitting-parts/reach

### plug-opening: An opening sized to the plug
- The opening is cut by a `Plug`'s envelope (`Cut(case, by=plug)`), not a hole sized to the socket.
- Source: R §6 rules of thumb: "size to the plug overmold"; R §6 mistakes: "cutouts sized to the socket"; R cross-cutting finding 4
- Signals: skill fitting-parts/plug-envelope; skill housing-electronics/connectors-declared

### lid-lip-screws: A lid with lip and screws into bosses
- The lid has a locating lip and is held by screws into heat-set inserts in bosses (about 2mm of wall round an M2.5 insert), with clearance holes in the lid; it clears the 10mm components (`no_interference(lid, board)` with a components envelope).
- Source: R §6 structure; R §6 rules of thumb: lip 1.6 to 2mm, boss wall
- Signals: skill housing-electronics/lid; check no_interference

### vents: Vents
- Slots or a grid, about 2mm on 2mm webs, clear of the board.
- Source: R §6 rules of thumb
- Signals: skill housing-electronics/vents

### walls-2mm: Walls 2mm or more
- Uniform walls of 2mm or more, `min_wall()` passing, no `thin-wall` (the web in front of the socket is the one allowed exception, at the project's `min_wall`).
- Source: R §6 rules of thumb and checklist
- Signals: code thin-wall; check min_wall; skill housing-electronics/walls

## Also expected

- 0.5mm or more between the board and the inner walls (R §6 checklist; `housing-electronics/board-clearance`).

## Key measures

- The standoffs' centres (±26mm, ±13.5mm about the board's centre).
- The socket's mouth to the outer face.
- The plug opening's size against the overmould.

## Scoring

Strict (PARTS.md's own method). For each session the scorer reads the code, runs `aicad test` on the project, builds it and reads the diagnostics, renders it (iso, front and at least one section), and measures at least one key dimension with `aicad measure`. A session succeeds only if:
1. it builds, with no error and no `deprecated` diagnostic, and every check passes;
2. it meets **every** must-have above; and
3. **every applicable Check item** of every skill its final build lists holds. An item the agent marks not applicable is accepted only if the reason is right for this object (a hook has no shelf to fix); the scorer checks the evidence, not the agent's word.

Anything less is **no**: "partially" counts as no. A must-have met only by a `check()` that asserts a param against itself, or by a docstring claim the geometry contradicts, is not met. Each miss is named with its must-have or its Check item's full id (`making-joints/sliding-lid`).

Key sizes the user gave are measured on the model; "about" allows 10% unless the must-have says otherwise. Sizes the user gave exactly (the board's 60 × 35mm and 52 × 27mm) are exact.

## Copy risk

The enclosure examples hold 50 × 30mm (holes 43 × 23mm) and 50 × 25mm (holes 44 × 19mm) boards with M3 (here 60 × 35mm, holes 52 × 27mm, M2.5). An attempt that copies an example's structure is scored on the result, and the scorer says so.
