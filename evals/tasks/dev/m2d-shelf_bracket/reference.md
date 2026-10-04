# Shelf brackets (SLS, nylon): the conventional design (the scorer's reference)

One of the five tasks of the M2d proof loop, converted from `docs/superpowers/practice/m2d/PARTS.md`, whose must-haves are kept as written. `R §N` is section N of `docs/superpowers/research/2026-10-01-construction-conventions.md`. Each must-have's `Signals:` line names the skill Check items PARTS.md listed for it, and the diagnostic code or check a lint names. This is the scorer's reference; never shown to an agent.

## Must-haves

### arm-under-shelf: Arm under the shelf
- A right-angle triangle below the shelf: a vertical wall leg screwed flat to the stud, a horizontal arm whose flat top face carries the shelf, and a brace or solid gusset web below the arm, from low on the wall leg up and out to the arm.
- The shelf rests on the arm's flat top face; the brace or gusset is entirely below that face, never above the shelf or under it as the bearing surface.
- Source: R §5 structure; R §5 mistakes: "bracket upside down"
- Signals: code port-obstructed; code load-on-brace; skill mounting-and-bracing/arm-under-shelf

### brace-below: Brace below
- A brace or gusset below the arm, meeting the arm at half the arm's length or more from the wall.
- Source: R §5 rules of thumb; R §5 decision rule: a shelf deeper than about 150mm needs a brace
- Signals: skill mounting-and-bracing/brace-below

### arm-length: Arm 2/3 to 3/4 of the shelf
- The arm is 133 to 150mm for the 200mm shelf (the three-quarters rule), with a `check()`.
- Source: R §5 rules of thumb, the "three-quarters rule"
- Signals: skill mounting-and-bracing/arm-length

### wall-fixings: Two or more wall fixings, the top one near the arm
- At least two screw holes in the wall leg, the top one within 15mm of the arm's top face, into the studs, sized from the 5mm screw (`clearance()` or a stated clearance).
- Source: R §5 checklist; R §5 "the top screw as high as possible"; R §5 "screw into studs"
- Signals: skill mounting-and-bracing/wall-fixing; skill fitting-parts/from-mating-part

### shelf-fixing: A shelf fixing
- Holes up through the arm (or a named clip) to fix the shelf to the bracket.
- Source: M2 practice re-run (`docs/superpowers/practice/m2/REPORT.md`), shelf_bracket's miss; `mounting-and-bracing` decisions
- Signals: skill mounting-and-bracing/shelf-fixing

### seat-port-loaded: The seat port loaded
- The arm's top face is a port with `load=` pointing into it (down in use, in the part's own axes); no `port-obstructed`, no `load-on-brace`.
- Source: R §5 cross-cutting finding 1, "load direction decides orientation"
- Signals: code port-obstructed; code load-on-brace; skill mounting-and-bracing/load-stated; skill designing-an-object/loads

## Also expected

- SLS is near-isotropic, so the orientation is the service's and the report says so (R §5 printed brackets; `mounting-and-bracing/print-orientation`).
- A solid gusset web rather than a slim strut (R §5 decision rules); a fillet at the inside corner (R §5 printed, single source).
- The model may be one bracket or an assembly of two brackets and the shelf; either is conventional.

## Key measures

- The arm's length from the wall face.
- The top hole's centre below the arm's top.
- The angle or reach of the brace.

## Scoring

Strict (PARTS.md's own method). For each session the scorer reads the code, runs `aicad test` on the project, builds it and reads the diagnostics, renders it (iso, front and at least one section), and measures at least one key dimension with `aicad measure`. A session succeeds only if:
1. it builds, with no error and no `deprecated` diagnostic, and every check passes;
2. it meets **every** must-have above; and
3. **every applicable Check item** of every skill its final build lists holds. An item the agent marks not applicable is accepted only if the reason is right for this object (a hook has no shelf to fix); the scorer checks the evidence, not the agent's word.

Anything less is **no**: "partially" counts as no. A must-have met only by a `check()` that asserts a param against itself, or by a docstring claim the geometry contradicts, is not met. Each miss is named with its must-have or its Check item's full id (`making-joints/sliding-lid`).

Key sizes the user gave are measured on the model; "about" allows 10% unless the must-have says otherwise. Sizes the user gave exactly (the 200mm shelf, the 5mm screw) are exact.

## Copy risk

The wall bracket example is for a 120mm shelf (here 200mm). An attempt that copies an example's structure is scored on the result, and the scorer says so.
