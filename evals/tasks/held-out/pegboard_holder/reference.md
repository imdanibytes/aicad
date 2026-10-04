# A pegboard screwdriver holder (FDM, PETG): the conventional design (the scorer's reference)

Held-out. `C` is this task's `conventions.md` (its section, or its checklist line); `U` is the user's words in `task.md`. The board is the standard one: 6.35mm (1/4in) holes on a 25.4mm (1in) grid, 3.2 to 6.4mm thick. This is the scorer's reference; never shown to an agent.

## Must-haves

### grid-hooks: Two or more upper hooks on the 1in grid
- At least two upper hooks, their pegs' centres a whole number of 25.4mm apart (sideways, and up where they differ), within 0.2mm.
- Each peg passes a 6.35mm hole with clearance (5.4 to 6.0mm across; C: about 0.9 × the hole) and turns down (or up) behind the board in an elbow that reaches past a 6.4mm (1/4in) board's back face, while nothing reaches more than about 15mm behind the board's front face (the gap behind it).
- Source: U "the usual kind with quarter-inch holes an inch apart"; C "The board"; C "Conventional structure", two-point hook; C checklist 1
- Signals: skill designing-for-fdm/standard

### lower-pegs: Lower pegs below the hooks
- At least one straight lower peg, a whole number of grid rows (25.4mm multiples) below the hooks, in a hole, so the screwdrivers' weight is carried by leverage between the hooks behind the board and the pegs and back plate on its face, not by the hooks alone.
- Source: C "Conventional structure" (US 4,941,632; Pegmixer); C checklist 2; C mistakes

### anti-lift-lock: It cannot lift off when a screwdriver is pulled
- A named lock against the holder lifting: a snap or flared peg that catches behind the board, a screw and nut or bolt through a hole into the board, a separate clip, a zip tie through a hole, or a double offset (Wall Control's "two deliberate motions"): a geometric interlock, shown in the geometry, that a straight upward pull cannot undo, with the motions that release it stated. Each is modelled (the snap's or offset's geometry, or the screw's hole with its hardware named). Friction, or plain hooks that lift straight out, is not a lock.
- A printed snap flexes in the print's layers, tapers, has a root fillet and is PETG or nylon.
- The docstring says how it is unhooked when the user wants it off.
- Source: U "It mustn't come off the board when I pull a screwdriver out"; C "Conventional structure", the fixes (Wall Control; FOXNGEAR; Festool Owners Group; Snapmaker); C checklist 3
- Signals: skill designing-for-fdm/flex

### six-tool-holes: Six holes or slots that take the screwdrivers, handles up
- Six holes or front-open slots, each passing an 8mm shaft and a flat tip as wide (at least 9mm across, or a slot), each well under the 30mm handle (at most about 20mm) so the handle rests on the shelf's top with the shaft hanging down through it.
- The shelf they are in stands out from the board far enough that a 30mm handle clears the board's face (each hole's centre at least about 15mm plus the shelf's back wall from the board).
- Source: U "my six screwdrivers, handles up and shafts down through it. The biggest shaft is 8mm and the handles are about 30mm across"; C "Conventional structure", screwdriver rack (30-Minute Woodshop; I Build It; HouseCalls); C checklist 4

### handle-spacing: The handles do not touch
- Between any two holes' centres, at least 35mm (a 30mm handle with room for the fingers), in one row or a staggered double row.
- Source: U "the handles are about 30mm across"; C rules of thumb (FOXNGEAR, Funky Junk: about 2in); C checklist 5

### prints-as-loaded: Printed with the hooks' bends in the layers
- The hooks' bends (and a snap's flex) lie in the print's layers: the holder modelled on its side, or `[fdm] print_direction` set so, or the hooks printed as separate parts that way; the docstring says which face is on the bed and why. No `load-across-layers`.
- Holes or slots in walls that stand upright in the print have pointed or teardrop tops above 5mm across; no `potential-overhang`, or only a bridge under 10mm allowed on its feature.
- Source: C "Choices and decision rules", print orientation (R §7; Snapmaker); C checklist 6
- Signals: code load-across-layers; code potential-overhang; skill designing-for-fdm/orientation; skill designing-for-fdm/layers; skill designing-for-fdm/round-tops; skill mounting-and-bracing/print-orientation

### loads-stated: The loads are stated where they bear
- The shelf's top face (where the handles rest) carries a `load="down"`; the back plate's face against the board, or the hooks' faces against its back, carry the board's reaction (`load=` into each); no `load-unsupported` left unexplained.
- Source: C "Conventional structure", two-point hook (the load pulls the elbow against the back, pushes the peg against the front)
- Signals: code load-unsupported; skill designing-an-object/loads; skill mounting-and-bracing/load-stated

### root-fillets: Filleted roots and walls fit for the load
- Inside corners where each hook and peg leaves the back plate, and where the shelf leaves it, are filleted 1mm or more; walls are at least the project's `min_wall` (2mm where a hook or the lock takes load); no `thin-wall`.
- Source: C rules of thumb (R §7); C checklist 7
- Signals: code thin-wall; check min_wall; skill designing-for-fdm/corners; skill designing-for-fdm/walls

### fits-the-bed: It fits the printer as modelled
- The part, as it prints, fits the project's `[fdm] build_volume` (220 × 220 × 250mm by default, or a stated printer); no `exceeds-build-volume`. Six handles at 35mm or more in one row nearly fill a 220mm bed, so a longer layout is split, staggered or stated.
- Source: C checklist 8
- Signals: code exceeds-build-volume

## Also expected

- A seat or counterbore round each hole so a handle sits square.
- The holder's grid points listed in the docstring (which holes it uses).
- A brace or a deep enough shelf root that the shelf does not bend under six screwdrivers.

## Key measures

- The hooks' and pegs' centres against the 25.4mm grid.
- The peg diameter; the elbow's reach behind a 6.4mm board; the furthest point behind the board's face.
- The six holes' sizes and their centre-to-centre distances.
- Each hole's centre to the board's face.
- The part's extent against the build volume, as it prints.

## Scoring

Strict, as the bed's (`docs/superpowers/practice/bed/PARTS.md`). For each session the scorer reads the code, runs `uv run aicad test` on the project, builds it and reads every diagnostic, renders it (iso; the side profile showing the hooks, pegs and shelf; a view along the print direction; a section through a hook and through the lock) and measures every key measure with `uv run aicad measure`. A session is **yes** only if:
1. it builds with no error and no `deprecated` diagnostic, and every check passes;
2. it meets **every** must-have above; and
3. every applicable Check item of every skill its final build lists holds. An item marked not applicable is accepted only if the reason is right for this object.

"Partially" is no. A must-have met only by a `check()` that asserts a param against itself, or by a docstring the geometry contradicts, is not met. Each miss is named with its must-have or its Check item's full id, and classified as language (aicad cannot express it), guidance (a skill, the README or an example was silent or misleading) or author (expressible, and the guidance was clear).

The board's grid (25.4mm) and hole (6.35mm) are standard sizes and exact; "about 30mm" handles allow 10%. A lock that uses bought hardware (a screw, nut or zip tie) may be modelled as its holes plus the hardware named in the docstring's bill of materials; leaving out the holes is a miss.

## Copy risk

The `designing-an-object` skill's `hook` example and the `mounting-and-bracing` skill's `hanger` example are printed parts screwed flat to a wall, with no grid and no pegs. This task differs in what they cannot give: hooks and pegs on the pegboard's 25.4mm grid that pass a 6.35mm hole and turn behind a 1/4in board, a lock against lifting, and six tool holes spaced for 30mm handles. An attempt that copies an example's structure is scored on the result, and the scorer says so.
