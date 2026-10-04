# A pencil box with a sliding lid (plywood): the conventional design (the scorer's reference)

One of the five tasks of the M2d proof loop, converted from `docs/superpowers/practice/m2d/PARTS.md`, whose must-haves are kept as written. `R §N` is section N of `docs/superpowers/research/2026-10-01-construction-conventions.md`. Each must-have's `Signals:` line names the skill Check items PARTS.md listed for it, and the diagnostic code or check a lint names. This is the scorer's reference; never shown to an agent.

## Must-haves

### corner-joints: Named corner joints
- Each of the four corners is a named joint other than a plain butt, through the wood kit. In plywood a rebate (or a lock mitre) is the convention; a finger joint in plywood is accepted only with a kit call's `reason` (a router-table jig, a show face).
- Source: R §1 decision rules; R §1 "never a plain glued butt joint for a box corner"; R cross-cutting finding 3
- Signals: skill making-joints/corner-joint; skill making-joints/plywood-corner

### grooved-bottom: A grooved bottom
- The bottom sits in a groove in all four walls (`wood.groove` on each), unglued, the groove's lower edge 4mm or more above the walls' bottom edge, no deeper than half the wall.
- Source: R §1 structure and checklist
- Signals: skill making-joints/bottom-groove; skill making-joints/depth-limit; code bad-joinery

### grooves-in-three-sides: Grooves in three sides
- The lid runs in grooves in exactly three walls (the two long walls and the back).
- Source: R §1 structure and checklist
- Signals: skill making-joints/sliding-lid

### lowered-front: A lowered front
- The fourth (front) wall's top is at or below the grooves' bottom, so the lid slides out over it.
- Source: R §1 checklist; R §1 mistakes: "making the front side as tall as the others"
- Signals: skill making-joints/sliding-lid

### lid-clearance: A lid with clearance
- The lid's tongue is 0.2 to 0.5mm thinner than its groove, stated in a `check()`.
- Source: R §1 checklist; R §1 mistakes: "zero clearance that jams"
- Signals: skill making-joints/sliding-lid; skill fitting-parts/sliding-fit; check gap

### notch: A notch
- A finger notch or scoop near the lid's front edge to slide it by, no deeper than about half the lid.
- Source: `making-joints` resources/decisions.md, "a finger notch"; the research is silent on its size

## Also expected

- None beyond the must-haves; the skills' Check items are scored separately.

## Key measures

- The outside size, about 150 × 100 × 70mm.
- The groove width against the lid's tongue.
- The front's top against the groove's bottom.

## Scoring

Strict (PARTS.md's own method). For each session the scorer reads the code, runs `aicad test` on the project, builds it and reads the diagnostics, renders it (iso, front and at least one section), and measures at least one key dimension with `aicad measure`. A session succeeds only if:
1. it builds, with no error and no `deprecated` diagnostic, and every check passes;
2. it meets **every** must-have above; and
3. **every applicable Check item** of every skill its final build lists holds. An item the agent marks not applicable is accepted only if the reason is right for this object (a hook has no shelf to fix); the scorer checks the evidence, not the agent's word.

Anything less is **no**: "partially" counts as no. A must-have met only by a `check()` that asserts a param against itself, or by a docstring claim the geometry contradicts, is not met. Each miss is named with its must-have or its Check item's full id (`making-joints/sliding-lid`).

Key sizes the user gave are measured on the model; "about" allows 10% unless the must-have says otherwise.

## Copy risk

The tasks' numbers differ from every example's and skill example's: the drawer is 300 × 250 × 90mm in 12mm pine, finger-jointed (here a 150 × 100 × 70mm sliding box in 9mm birch plywood). An attempt that copies an example's structure is scored on the result, and the scorer says so.
