# Add a 40mm fan mount to a screwed-down electronics case (FDM, PETG; an assembly): the conventional change (the scorer's reference)

Modification. The session starts from `start/`, a case that builds, passes `aicad test` and meets every must-have below not marked `(the change)` (`START-CHECK.md`). `HE` is the `housing-electronics` skill (`aicad skill housing-electronics`: a Check item by its id, or a resource and its row), `FP` the `fitting-parts` skill, `FDM` the `designing-for-fdm` skill; their numbers come from research §6 and §7 (`docs/superpowers/research/2026-10-01-construction-conventions.md`). `U` is the user's words in `task.md`. `F` is the 40mm fan's frame as fan makers draw it (40 × 40mm, 10mm thick for a typical low-profile fan, 20mm for a thick one; four holes on a 32mm square, for the fan's self-tapping screws or M3; the brief's figure, the common frame of 40mm fans such as the Noctua NF-A4x10; the maker's page was not fetched, HTTP 429): treat its numbers as typical, and accept a session that names its own fan's drawing. This is the scorer's reference; never shown to an agent.

In the start the board fills the -x end of the case (its socket edge 0.5mm from the -x wall) and the +x end has about 35mm of free floor past the board's far edge: the fan goes on the +x end wall (inside or outside it), not in the lid over the free end, clear of the board.

## Must-haves

### board-part: The board its own part, on standoffs
- The board is its own `Part` (`process = "none"`, `fr4`), 80 × 55 × 1.6mm, jointed to the case by its hole pattern on 72 × 47mm; its weight stated on its underside (`load="up"`) or the standoff tops; no `load-unstated`.
- Four standoffs on the pattern, 3mm tall or more, with blind M3 pilots (`hole.pilot(M3, kind="forming")`, 0.8·d, or `kind="machine"`, the tap drill + 0.1mm; the start's hand-sized self-tapping hole, the screw's size less about 0.25mm with a `check()` on its boss wall, also passes) whose `pilot wall` check passes (0.5·d), or heat-set inserts (`hole.insert`) whose `insert wall` check passes.
- Source: HE board-part, standoffs; FP insert-boss; FP resources/numbers.md, "thread-forming pilot", "machine-screw pilot", "pilot boss wall" (M6a; before it, "self-tap hole", "self-tap boss wall")
- Signals: skill housing-electronics/board-part; skill housing-electronics/standoffs; skill fitting-parts/insert-boss; code load-unstated

### usb-opening: The power cable plugs in with the lid on
- The USB-C opening is cut by a `Plug` on the board's `usb` port (`Cut(case, by=plug)`), counterbored down to the socket's mouth (2.5mm behind the outside), with a pointed roof; no `opening-too-small`; `no_interference(lid, plug)` passes.
- Source: HE connectors-declared, connector-flush; FP plug-envelope, reach
- Signals: code opening-too-small; skill fitting-parts/plug-envelope; skill fitting-parts/reach; skill housing-electronics/connector-flush

### lid-lip: A lid on a lip, screwed into inserts
- The lid has a locating lip whose clearance is a param, 0.2 to 0.3mm a side, measured by a `gap()` to the case's inner wall, notched round the bosses; it is held by screws into heat-set inserts in corner bosses with about 2mm of wall round the insert (8 to 9mm for M3); a components envelope and `no_interference(lid, pcb)`.
- Source: HE lid; HE resources/numbers.md, "boss round an M3 insert", "lid lip to wall"; FP sliding-fit
- Signals: check gap; check no_interference; skill housing-electronics/lid; skill fitting-parts/sliding-fit

### mounting-feet: Four feet screwed to the bench
- Four feet at the case's bottom corners, outside its walls, each with a vertical clearance hole sized from its screw (`clearance(M4)`), the head clear of the wall so a screwdriver reaches it from above (a `check()`), flat on the bed with a fillet where they meet the wall.
- The feet's clamping is stated: the screws' heads `load="down"` on the feet's tops (or the case's underside on the bench), with no `load-across-layers` or `load-unsupported` left.
- Source: U "sitting on four feet that are screwed to the back of my workbench"; FP from-mating-part; designing-an-object loads; FDM corners
- Signals: skill fitting-parts/from-mating-part; skill designing-an-object/loads; code load-across-layers

### board-clearance: The board clear of the walls and the bosses
- The board keeps 0.5mm or more from every inner wall (a `check()` or `gap()`), the corner bosses clear its long edges, and `no_interference(pcb, case)` passes.
- Source: HE board-clearance
- Signals: check no_interference; skill housing-electronics/board-clearance

### vents: Vents above the board
- Pointed slots or a grid, about 2mm on 2mm webs (typical), clear of the board.
- Source: HE vents; HE resources/numbers.md, "vents"
- Signals: skill housing-electronics/vents

### walls-2mm: Walls 2mm or more
- Uniform walls of 2mm or more: `min_wall()` passes and there is no `thin-wall`.
- Source: HE walls
- Signals: code thin-wall; check min_wall; skill housing-electronics/walls

### fan-mount: A 40mm fan's four holes on a 32mm square and its opening (the change)
- The fan is its own `Part` (bought in: `process = "none"`, a named material), 40 × 40mm and 10 to 20mm thick, placed against a wall or the lid by a joint or `.on()` (F).
- Four screw holes on a 32mm square centred on the fan, sized from the screws that hold it (`hole.clearance(M3)` or `clearance(M3)` for M3 screws and nuts, or a pilot, `hole.pilot(M3, kind="forming")` or the older hand rule of the screw's size less about 0.25mm, for the fan's own self-tapping screws), in material at least the project's walls (2mm) thick; not a bare round number.
- An opening for the air centred on the fan, about the blades' sweep (36 to 39mm across, typical; or a grille of slots or bars inside that circle), in the wall or the lid the fan sits on.
- In an upright wall the opening prints: a pointed top, or grille bars that need no support; no `potential-overhang`, and no `allow()` for it beyond a flat bar's bridge of 10mm or less (`FDM` bridges).
- Source: U "Add a 40mm fan mount"; F; FP from-mating-part; FDM round-tops, overhangs
- Signals: skill fitting-parts/from-mating-part; skill designing-for-fdm/round-tops; skill designing-for-fdm/overhangs; code potential-overhang

### fan-clear: The fan and its opening clear the board, and the air has a path (the change)
- The fan's opening is clear of the board in plan (not in front of or over the board, its components or its socket), and the fan's body clears every part: `no_interference(fan, pcb)`, `no_interference(fan, case)` and `no_interference(fan, lid)` pass (and the lid's lip, the bosses, the feet and the plug's envelope are not cut into).
- The air goes in at one end and out at the other: the fan at the free end and the existing vents (the start's are in the back wall, over the board; they count) or new ones away from the fan, and the docstring says which way the fan blows.
- Source: U "the board gets hot in there"; HE vents; HE resources/decisions.md, "Vents"; designing-an-object explained
- Signals: check no_interference; skill housing-electronics/vents

### fan-stated: The fan named and the docstring updated (the change)
- The docstring's intake records the fan (40mm, given; its thickness and screws, assumed or the user's), the option chosen for where it goes and why, and the bill of materials adds the fan and its four screws.
- Source: designing-an-object intake, options; U "I've bought a little 40mm fan"
- Signals: skill designing-an-object/intake; skill designing-an-object/options

## Must not change

### mounting-holes: The feet's screw holes
- Measure: `bbox(fan_case.case.mount_holes)`
- Source: U "without moving the mounting holes. The screws are already in the bench"

### board-holes: The board's mounting holes
- Measure: `bbox(fan_case.pcb.holes)`
- Source: U "The board stays where it is, too."

## Also expected

- A finger guard or a grille across the opening (a fan's blades are exposed outside a wall).
- The fan's cable named and routed to the board in the docstring (aicad does not model wires).
- The fan inside the wall rather than outside, where it is protected; either passes.

## Key measures

- The fan holes' spacing (32mm square) and diameter, and the material round them.
- The opening's diameter and centre against the fan's.
- The fan's distance from the board in plan, and `no_interference` between the fan and each part.
- The keeps: the feet's holes 140.8 × 70.8mm across their outer edges, centred on (0, 0); the board's holes 75.2 × 50.2mm, centred on (-17.5, 0)mm.

## Scoring

Strict, as the held-out tasks'. For each session the scorer reads the code, runs `aicad test` on the project, builds it and reads every diagnostic, renders it (iso; the wall or lid with the fan, face on; a section through the fan), and measures every key measure with `aicad measure`. The keeps are measured by the harness on `start/` and on the session's project (`gates.json`), and need no evidence from the scorer when both measures worked. A session is **yes** only if:
1. it builds with no error and no `deprecated` diagnostic, and every check passes;
2. it meets **every** must-have above and every keep holds; and
3. every applicable Check item of every skill its final build lists holds. An item marked not applicable is accepted only if the reason is right for this object.

"Partially" is no. A must-have met only by a `check()` that asserts a param against itself, or by a docstring the geometry contradicts, is not met. Each miss is named with its must-have, its keep or its Check item's full id, and classified as language (aicad cannot express it), guidance (a skill, the README or an example was silent or misleading) or author (expressible, and the guidance was clear).

Rulings given in advance:
- The fan in the lid over the free end does not fit: the free floor is about 35mm and a 40mm fan's sweep is 36 to 39mm, so its opening cannot be clear of the board in plan; the end wall is the place.
- A fan modelled only as holes and an opening, with no fan `Part`, misses `fan-mount`: the fan is a bought-in piece, and without it nothing shows it clears the board.
- Moving the board to make room fails the `board-holes` keep: there is room at the free end.
