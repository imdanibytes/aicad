# M2d proof loop: the conventional designs (the scorer's reference)

**Not shown to the practice agents.** This is the scorer's reference for the five tasks of `TASKS.md`: the structure a maker in that trade would expect, stated as must-haves, each with the section of the research it comes from (`docs/superpowers/research/2026-10-01-construction-conventions.md`, cited as §N) or the skill resource that states it where the research is silent. These are the must-haves of the M2d plan's Task 6; they are not changed between rounds.

## Scoring (strict)

For each attempt the scorer reads the code, runs `uv run aicad test` on the project, builds it and reads the diagnostics, renders it (iso, front and at least one section), and measures at least one key dimension with `uv run aicad measure`. An attempt is **yes** only if:

1. it builds, with no error and no `deprecated` diagnostic, and every check passes;
2. it meets **every** must-have below; and
3. **every applicable Check item** of every skill its final build lists holds. An item the agent marks not applicable is accepted only if the reason is right for this object (a hook has no shelf to fix); the scorer checks the evidence, not the agent's word.

Anything less is **no**: "partially" counts as no. A must-have met only by a `check()` that asserts a param against itself, or by a docstring claim the geometry contradicts, is not met. Each miss is named with its must-have or its Check item's full id (`making-joints/sliding-lid`).

Key sizes the user gave are measured on the model; "about" allows ±10% unless the must-have says otherwise. Sizes the user gave exactly (the 200mm shelf, the board's 60 × 35mm and 52 × 27mm, the jars' 45 × 90mm) are exact.

## 1. `shelf_bracket`: shelf brackets (SLS, nylon)

A right-angle triangle below the shelf: a vertical wall leg screwed flat to the stud, a horizontal arm whose flat top face carries the shelf, and a brace or solid gusset web below the arm, from low on the wall leg up and out to the arm (§5 "Conventional structure").

Must-haves:
- **Arm under the shelf.** The shelf rests on the arm's flat top face; the brace or gusset is entirely below that face, never above the shelf or under it as the bearing surface (§5 structure; §5 mistakes: "bracket upside down"). Skill: `mounting-and-bracing/arm-under-shelf`.
- **Brace below.** A brace or gusset below the arm, meeting the arm at half the arm's length or more from the wall (§5 rules of thumb; §5 decision rule: a shelf deeper than about 150mm needs a brace). Skill: `mounting-and-bracing/brace-below`.
- **Arm 2/3 to 3/4 of the shelf.** The arm is 133 to 150mm for the 200mm shelf (§5 rules of thumb, the "three-quarters rule"), with a `check()`. Skill: `mounting-and-bracing/arm-length`.
- **Two or more wall fixings, the top one near the arm.** At least two screw holes in the wall leg, the top one within 15mm of the arm's top face (§5 checklist; §5 "the top screw as high as possible"), into the studs (§5 "screw into studs"), sized from the 5mm screw (`clearance()` or a stated clearance). Skill: `mounting-and-bracing/wall-fixing`, `fitting-parts/from-mating-part`.
- **A shelf fixing.** Holes up through the arm (or a named clip) to fix the shelf to the bracket (M2 practice re-run, shelf_bracket's miss; `mounting-and-bracing` decisions). Skill: `mounting-and-bracing/shelf-fixing`.
- **The seat port loaded.** The arm's top face is a port with `load=` pointing into it (down in use, in the part's own axes); no `port-obstructed`, no `load-on-brace` (§5 cross-cutting finding 1, "load direction decides orientation"). Skill: `mounting-and-bracing/load-stated`, `designing-an-object/loads`.

Also expected (from the skills, not a separate must-have): SLS is near-isotropic, so the orientation is the service's and the report says so (§5 printed brackets; `mounting-and-bracing/print-orientation`); a solid gusset web rather than a slim strut (§5 decision rules); a fillet at the inside corner (§5 printed, single source). The model may be one bracket or an assembly of two brackets and the shelf; either is conventional.

Key measures: the arm's length from the wall face; the top hole's centre below the arm's top; the angle or reach of the brace.

## 2. `sliding_box`: a pencil box with a sliding lid (woodwork, 9mm birch plywood)

Four walls with a bottom in a groove, a thin lid sliding in grooves near the top of three walls, the front wall lowered so the lid passes over it (§1 "Conventional structure").

Must-haves:
- **Named corner joints.** Each of the four corners is a named joint other than a plain butt, through the wood kit (§1 decision rules; §1 "never a plain glued butt joint for a box corner"; cross-cutting finding 3). In plywood a rebate (or a lock mitre) is the convention (§1 "by material"); a finger joint in plywood is accepted only with a kit call's `reason` (a router-table jig, a show face). Skill: `making-joints/corner-joint`, `making-joints/plywood-corner`.
- **A grooved bottom.** The bottom sits in a groove in all four walls (`wood.groove` on each), unglued, the groove's lower edge 4mm or more above the walls' bottom edge, no deeper than half the wall (§1 structure and checklist). Skill: `making-joints/bottom-groove`, `making-joints/depth-limit`.
- **Grooves in three sides.** The lid runs in grooves in exactly three walls (the two long walls and the back) (§1 structure and checklist). Skill: `making-joints/sliding-lid`.
- **A lowered front.** The fourth (front) wall's top is at or below the grooves' bottom, so the lid slides out over it (§1 checklist; §1 mistakes: "making the front side as tall as the others"). Skill: `making-joints/sliding-lid`.
- **A lid with clearance.** The lid's tongue is 0.2 to 0.5mm thinner than its groove, stated in a `check()` (§1 checklist; §1 mistakes: "zero clearance that jams"). Skill: `making-joints/sliding-lid`, `fitting-parts/sliding-fit`.
- **A notch.** A finger notch or scoop near the lid's front edge to slide it by, no deeper than about half the lid (`making-joints` `resources/decisions.md`, "a finger notch"; the research is silent on its size).

Key measures: the outside size, about 150 × 100 × 70mm; the groove width against the lid's tongue; the front's top against the groove's bottom.

## 3. `enclosure`: a case for a circuit board (FDM, PETG)

A base (tub) and a lid; the board on standoffs on its own hole pattern; the USB-C socket's mouth at the outside wall with an opening sized to the plug; a lid that locates with a lip and is screwed into inserts; vents (§6 "Conventional structure").

Must-haves:
- **Standoffs on the pattern with inserts.** Four standoffs on the 52 × 27mm rectangle, under the board's M2.5 holes, 3 to 5mm tall or more, with heat-set inserts (or self-tap holes) blind (§6 structure; §6 decision rules: inserts when the board or lid is removed repeatedly; §6 checklist: within 0.2mm of the holes). The board is its own Part (`fr4`, `process = "none"`) jointed by its hole pattern. Skill: `housing-electronics/standoffs`, `housing-electronics/board-part`, `fitting-parts/insert-boss`.
- **The socket within about 1mm of the outer face.** The USB-C socket's mouth is within about 1mm of the outside (a web thinned to `min_wall` round the socket counts), or the plug counterbores the outside down to it, measured with `aicad measure` and checked with a `gap()`; no `opening-too-small` (§6 decision rules, "connector reach"; §6 mistakes: "the connector is recessed behind a thick wall"). Skill: `housing-electronics/connector-flush`, `fitting-parts/reach`.
- **An opening sized to the plug.** The opening is cut by a `Plug`'s envelope (`Cut(case, by=plug)`), not a hole sized to the socket (§6 rules of thumb: "size to the plug overmold"; §6 mistakes: "cutouts sized to the socket"; cross-cutting finding 4). Skill: `fitting-parts/plug-envelope`, `housing-electronics/connectors-declared`.
- **A lid with lip and screws into bosses.** The lid has a locating lip and is held by screws into heat-set inserts in bosses (an 8 to 9mm boss for M3; about 2mm of wall round an M2.5 insert), with clearance holes in the lid; it clears the 10mm components (`no_interference(lid, board)` with a components envelope) (§6 structure; §6 rules of thumb: lip 1.6 to 2mm, boss wall). Skill: `housing-electronics/lid`.
- **Vents.** Slots or a grid, about 2mm on 2mm webs, clear of the board (§6 rules of thumb). Skill: `housing-electronics/vents`.
- **Walls 2mm or more.** Uniform walls of 2mm or more, `min_wall()` passing, no `thin-wall` (the web in front of the socket is the one allowed exception, at the project's `min_wall`) (§6 rules of thumb and checklist). Skill: `housing-electronics/walls`.

Also expected: 0.5mm or more between the board and the inner walls (§6 checklist; `housing-electronics/board-clearance`).

Key measures: the standoffs' centres (±26mm, ±13.5mm about the board's centre); the socket's mouth to the outer face; the plug opening's size against the overmold.

## 4. `spice_rack`: a wall spice rack for twelve jars (woodwork, pine)

A small open carcass: two sides with two shelves housed in them, a rail across the front of each shelf, a back or a hanging rail, hung on a French cleat or a hanging rail screwed into the studs or into named anchors (§2 structure; §5 French cleat).

Must-haves:
- **Sides with housed shelves.** Two shelves, each taking six 45mm jars side by side (an inside width of 270mm or more, with clearance), each housed in a dado in both sides (`wood.dado`), no deeper than half the side (§2 structure and checklist: "every fixed shelf is housed in a dado"). The shelves are at least 45mm deep inside the rail, and the gap above each shelf takes a 90mm jar (with clearance). Skill: `making-joints/shelf-housed`, `making-joints/depth-limit`.
- **A rail per shelf.** A rail across the front of each shelf, high enough to stop a 90mm jar tipping out (about a quarter to a third of the jar's height; woodworking practice, no research source), joined to the sides (housed, or in holes for a dowel rail), not just touching (the task; §2 "a plain butt joint with nails only is not acceptable").
- **A back or a hanging rail.** A back panel in rebates (or a groove) in the sides, or a hanging rail across the back between the sides, joined to them (§2 structure: "the back is what stops racking"). Skill: `making-joints/back-rebated` where there is a back.
- **Hung on a cleat or a rail into studs or named anchors.** The rack hangs on a French cleat or a hanging rail, screwed into the studs or into anchors named for plasterboard (a rated cavity anchor), not on screws through a thin back and not on bare screws in plasterboard (§5 French cleat; §5 mistakes: "screws in drywall only"; §2 "not a plastic anchor"). Skill: `mounting-and-bracing/hanging`, `mounting-and-bracing/wall-fixing`.
- **The load stated at the hanging interface.** The cleat's or rail's bearing face is a port with `load=` (twelve jars of about 150g, about 1.8kg, plus the rack); the shelves' tops may carry loaded ports too (cross-cutting finding 1; `mounting-and-bracing` decisions, "state the load at the hanging interface"). Skill: `mounting-and-bracing/load-stated`, `designing-an-object/loads`.
- **No butt corners.** Where a side meets a top, bottom or shelf, the joint is a named kit joint (dado, rebate, finger joint), not a plain butt; a `wood.butt` must carry a reason and is not used for a loaded shelf or a corner (§2 decision rules; cross-cutting finding 3). Skill: `making-joints/corner-joint`.

Key measures: the inside width between the sides; the clear height above each shelf; the rail's height above the shelf.

## 5. `storage_box`: a toy box with a hinged lid (woodwork, 12mm plywood)

A plywood box with named corner joints, a bottom in a groove or rebate, and a lid panel hinged at the back with recesses for the hinges and a lid stay (§1 structure: a hinged lid; `making-joints` `resources/decisions.md`, "hinged lids and doors").

Must-haves:
- **Named corner joints suited to plywood.** Each of the four corners is a rebate or a lock mitre (§1 "by material: in plywood, use rabbets or lock miters"); a finger joint or a mitre is accepted only with a kit call's `reason` that answers the plywood rule; never a plain butt (§1 decision rules; cross-cutting finding 3). Skill: `making-joints/corner-joint`, `making-joints/plywood-corner`.
- **A bottom in a groove or rebate.** The bottom sits in a groove in all four walls, or in a rebate round the walls' bottom edge, through the wood kit, no deeper than the kit allows (§1 structure and checklist). Skill: `making-joints/bottom-groove`, `making-joints/depth-limit`.
- **A lid panel with hinge recesses at the back edge.** The lid is its own panel, sized to the box's top, with two hinge recesses (mortises for the leaves, or a stated surface-mount) at its back edge, set in from each end by about the hinge's length, typical; the matching recesses or positions on the back wall's top edge (`making-joints` `resources/decisions.md` and `resources/numbers.md`, "butt hinges"; the research names the hinged lid (§1) but not its hinges' sizes). aicad has no hinge part: the hinges are named in the docstring and a `check()`.
- **A lid stay noted.** A lid stay (a friction or soft-close stay, so the lid cannot fall on a child's hands) is named in the docstring and a `check()` or the report (`making-joints` `resources/decisions.md`, "a lid stay"; the research is silent).

Key measures: the outside size, about 600 × 400 × 400mm; the hinge recesses' positions from each end; the corner joints' depth against 12mm.

## Copy risk

The tasks' numbers differ from every example's and skill example's: the wall bracket is for a 120mm shelf (here 200mm); the enclosure examples hold 50 × 30mm (holes 43 × 23mm) and 50 × 25mm (holes 44 × 19mm) boards with M3 (here 60 × 35mm, holes 52 × 27mm, M2.5); the drawer is 300 × 250 × 90mm in 12mm pine, finger-jointed (here a 150 × 100 × 70mm sliding box in 9mm birch plywood, and a 600 × 400 × 400mm toy box in 12mm plywood); the bookshelf is 1600mm tall with 300mm shelves (here a twelve-jar spice rack). An attempt that copies an example's structure is scored on the result, and the scorer says so.
