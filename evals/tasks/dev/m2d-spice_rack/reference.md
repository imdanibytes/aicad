# A wall spice rack for twelve jars (pine): the conventional design (the scorer's reference)

One of the five tasks of the M2d proof loop, converted from `docs/superpowers/practice/m2d/PARTS.md`, whose must-haves are kept as written. `R §N` is section N of `docs/superpowers/research/2026-10-01-construction-conventions.md`. Each must-have's `Signals:` line names the skill Check items PARTS.md listed for it, and the diagnostic code or check a lint names. This is the scorer's reference; never shown to an agent.

## Must-haves

### sides-housed-shelves: Sides with housed shelves
- Two shelves, each taking six 45mm jars side by side (an inside width of 270mm or more, with clearance), each housed in a dado in both sides (`wood.dado`), no deeper than half the side.
- The shelves are at least 45mm deep inside the rail, and the gap above each shelf takes a 90mm jar (with clearance).
- Source: R §2 structure and checklist: "every fixed shelf is housed in a dado"
- Signals: skill making-joints/shelf-housed; skill making-joints/depth-limit; code bad-joinery

### rail-per-shelf: A rail per shelf
- A rail across the front of each shelf, high enough to stop a 90mm jar tipping out (about a quarter to a third of the jar's height), joined to the sides (housed, or in holes for a dowel rail), not just touching.
- Source: woodworking practice, no research source (the quarter to a third); U "a rail along the front so the jars can't fall off"; R §2 "a plain butt joint with nails only is not acceptable"
- Signals: skill making-joints/front-rail

### back-or-hanging-rail: A back or a hanging rail
- A back panel in rebates (or a groove) in the sides, or a hanging rail across the back between the sides, joined to them.
- Source: R §2 structure: "the back is what stops racking"
- Signals: skill making-joints/back-rebated

### hung-on-cleat: Hung on a cleat or a rail into studs or named anchors
- The rack hangs on a French cleat or a hanging rail, screwed into the studs or into anchors named for plasterboard (a rated cavity anchor), not on screws through a thin back and not on bare screws in plasterboard.
- Source: R §5 French cleat; R §5 mistakes: "screws in drywall only"; R §2 "not a plastic anchor"
- Signals: skill mounting-and-bracing/hanging; skill mounting-and-bracing/wall-fixing

### load-at-hanging: The load stated at the hanging interface
- The cleat's or rail's bearing face is a port with `load=` (twelve jars of about 150g, about 1.8kg, plus the rack); the shelves' tops may carry loaded ports too.
- Source: R cross-cutting finding 1; `mounting-and-bracing` decisions, "state the load at the hanging interface"
- Signals: code load-unsupported; skill mounting-and-bracing/load-stated; skill designing-an-object/loads

### no-butt-corners: No butt corners
- Where a side meets a top, bottom or shelf, the joint is a named kit joint (dado, rebate, finger joint), not a plain butt; a `wood.butt` must carry a reason and is not used for a loaded shelf or a corner.
- Source: R §2 decision rules; R cross-cutting finding 3
- Signals: skill making-joints/corner-joint

## Also expected

- None beyond the must-haves; the skills' Check items are scored separately.

## Key measures

- The inside width between the sides.
- The clear height above each shelf.
- The rail's height above the shelf.

## Scoring

Strict (PARTS.md's own method). For each session the scorer reads the code, runs `aicad test` on the project, builds it and reads the diagnostics, renders it (iso, front and at least one section), and measures at least one key dimension with `aicad measure`. A session succeeds only if:
1. it builds, with no error and no `deprecated` diagnostic, and every check passes;
2. it meets **every** must-have above; and
3. **every applicable Check item** of every skill its final build lists holds. An item the agent marks not applicable is accepted only if the reason is right for this object (a hook has no shelf to fix); the scorer checks the evidence, not the agent's word.

Anything less is **no**: "partially" counts as no. A must-have met only by a `check()` that asserts a param against itself, or by a docstring claim the geometry contradicts, is not met. Each miss is named with its must-have or its Check item's full id (`making-joints/sliding-lid`).

Key sizes the user gave are measured on the model; "about" allows 10% unless the must-have says otherwise. Sizes the user gave exactly (the jars' 45 × 90mm) are exact.

## Copy risk

The bookshelf is 1600mm tall with 300mm shelves (here a twelve-jar spice rack). An attempt that copies an example's structure is scored on the result, and the scorer says so.
