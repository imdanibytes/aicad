# A toy box with a hinged lid (plywood): the conventional design (the scorer's reference)

One of the five tasks of the M2d proof loop, converted from `docs/superpowers/practice/m2d/PARTS.md`, whose must-haves are kept as written. `R §N` is section N of `docs/superpowers/research/2026-10-01-construction-conventions.md`. Each must-have's `Signals:` line names the skill Check items PARTS.md listed for it, and the diagnostic code or check a lint names. This is the scorer's reference; never shown to an agent.

## Must-haves

### plywood-corners: Named corner joints suited to plywood
- Each of the four corners is a rebate or a lock mitre ("in plywood, use rabbets or lock miters"); a finger joint or a mitre is accepted only with a kit call's `reason` that answers the plywood rule; never a plain butt.
- Source: R §1 decision rules; R §1 "by material"; R cross-cutting finding 3
- Signals: skill making-joints/corner-joint; skill making-joints/plywood-corner

### bottom-groove-or-rebate: A bottom in a groove or rebate
- The bottom sits in a groove in all four walls, or in a rebate round the walls' bottom edge, through the wood kit, no deeper than the kit allows.
- Source: R §1 structure and checklist
- Signals: skill making-joints/bottom-groove; skill making-joints/depth-limit; code bad-joinery

### lid-hinge-recesses: A lid panel with hinge recesses at the back edge
- The lid is its own panel, sized to the box's top, with two hinge recesses (mortises for the leaves, or a stated surface-mount) at its back edge, set in from each end by about the hinge's length (typical), and the matching recesses or positions on the back wall's top edge.
- aicad has no hinge part: the hinges are named in the docstring and a `check()`.
- Source: `making-joints` resources/decisions.md and resources/numbers.md, "butt hinges"; the research names the hinged lid (R §1) but not its hinges' sizes; U "a lid on two hinges"
- Signals: skill making-joints/hinged-lid

### lid-stay: A lid stay noted
- A lid stay (a friction or soft-close stay, so the lid cannot fall on a child's hands) is named in the docstring and a `check()` or the report.
- Source: `making-joints` resources/decisions.md, "a lid stay"; the research is silent; U "the children will open and close it themselves"
- Signals: skill making-joints/hinged-lid

## Also expected

- None beyond the must-haves; the skills' Check items are scored separately.

## Key measures

- The outside size, about 600 × 400 × 400mm.
- The hinge recesses' positions from each end.
- The corner joints' depth against 12mm.

## Scoring

Strict (PARTS.md's own method). For each session the scorer reads the code, runs `aicad test` on the project, builds it and reads the diagnostics, renders it (iso, front and at least one section), and measures at least one key dimension with `aicad measure`. A session succeeds only if:
1. it builds, with no error and no `deprecated` diagnostic, and every check passes;
2. it meets **every** must-have above; and
3. **every applicable Check item** of every skill its final build lists holds. An item the agent marks not applicable is accepted only if the reason is right for this object (a hook has no shelf to fix); the scorer checks the evidence, not the agent's word.

Anything less is **no**: "partially" counts as no. A must-have met only by a `check()` that asserts a param against itself, or by a docstring claim the geometry contradicts, is not met. Each miss is named with its must-have or its Check item's full id (`making-joints/sliding-lid`).

Key sizes the user gave are measured on the model; "about" allows 10% unless the must-have says otherwise.

## Copy risk

The drawer example is 300 × 250 × 90mm in 12mm pine, finger-jointed (here a 600 × 400 × 400mm toy box in 12mm plywood). An attempt that copies an example's structure is scored on the result, and the scorer says so.
