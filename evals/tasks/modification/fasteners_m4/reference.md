# Switch a controller box's fasteners from M3 to M4 (FDM, PETG; an assembly): the conventional change (the scorer's reference)

Modification. The session starts from `start/`, a box that builds, passes `aicad test` and meets every must-have below not marked `(the change)` (`START-CHECK.md`). `HE` is the `housing-electronics` skill (`aicad skill housing-electronics`: a Check item by its id, or a resource and its row), `FP` the `fitting-parts` skill, `FDM` the `designing-for-fdm` skill; their numbers come from research §6 (`docs/superpowers/research/2026-10-01-construction-conventions.md`). `U` is the user's words in `task.md`. The catalog's numbers (`aicad catalog bolt`, `aicad catalog insert`): M3 head 5.5mm, M3_HEATSET a 4.0mm hole 5.7mm long; M4 head 7mm across and 4mm tall, M4_HEATSET a 5.6mm hole 8.1mm long. This is the scorer's reference; never shown to an agent.

## Must-haves

### board-part: The board its own part, held by its hole pattern
- The board is its own `Part` (`process = "none"`, `fr4`), 65 × 45 × 1.6mm, jointed to the base by its hole pattern (`joint(base.board, pcb.mount, ...)`), its four holes on a 58 × 38mm rectangle.
- Its weight is stated where it sits: its underside `load="up"` (or the standoff tops `load="down"`); no `load-unstated`.
- Source: HE board-part, standoffs; U "my 65 × 45mm controller board"
- Signals: skill housing-electronics/board-part; code load-unstated

### usb-opening: The power cable plugs in with the lid on
- The USB-C opening is cut by a `Plug` jointed to the board's `usb` port (`Cut(base, by=plug)`), not a hole sized to the socket.
- The socket's mouth, 2.5mm behind the outside, is reached by a counterbore of the overmold's outline down to the mouth (or a wall thinned to a `min_wall` web); no `opening-too-small`.
- The lid and its lip clear the plug's envelope and its pointed roof: `no_interference(lid, plug)` passes.
- Source: HE connectors-declared, connector-flush; HE resources/decisions.md, "Connectors"; FP plug-envelope, reach
- Signals: code opening-too-small; skill fitting-parts/plug-envelope; skill fitting-parts/reach; skill housing-electronics/connector-flush

### lid-lip: A lid that locates on a lip and clears the board
- The lid has a locating lip whose clearance is a param, 0.2 to 0.3mm a side, measured by a `gap()` from the lip's outer face to the base's inner wall, notched round the bosses.
- A components envelope on the board, and `no_interference(lid, pcb)` passes.
- Source: HE lid; HE resources/numbers.md, "lid lip to wall"; FP sliding-fit
- Signals: check gap; check no_interference; skill housing-electronics/lid; skill fitting-parts/sliding-fit

### board-clearance: The board clear of the walls and the bosses
- The board keeps 0.5mm or more from every inner wall (0.5mm at the socket edge), and the corner bosses clear its long edges: `no_interference(pcb, base)` passes and a `check()` or `gap()` states the clearance.
- Source: HE board-clearance; HE resources/decisions.md, "Bosses when a socket sits at a short edge"
- Signals: check no_interference; skill housing-electronics/board-clearance

### vents: Vents above the board
- Pointed slots or a grid in a wall or the lid, about 2mm slots on 2mm webs (typical), clear of the board.
- Source: HE vents; HE resources/numbers.md, "vents"
- Signals: skill housing-electronics/vents

### walls-2mm: Walls 2mm or more
- Uniform walls of 2mm or more: `min_wall()` passes and there is no `thin-wall`.
- Source: HE walls; HE resources/numbers.md, "wall thickness"
- Signals: code thin-wall; check min_wall; skill housing-electronics/walls

### m4-board: The board on M4 inserts, its holes opened for M4 (the change)
- The four standoffs take M4 heat-set inserts (`insert_hole(M4_HEATSET)`: a 5.6mm hole), each hole about 1mm deeper than the insert (9.1mm) and blind, over a floor at least a wall thick (a `check()`), with no insert hole at M3's 4.0mm left.
- Each standoff keeps about 2mm of wall round its insert: about 9.6mm across or more (typical; 1.8mm of wall, 9.2mm, accepted).
- The board's own holes are opened to take an M4 screw (4.3mm or more: ISO 273 fine 4.3mm, normal 4.5mm), and the docstring tells the user to drill them out; the board's hole-pattern port names M4 as its hardware.
- The board does not move: its hole centres stay where they were (the keeps), so the standoffs stay tall enough for the deeper insert without lifting it.
- Source: U "Switch every fastener from M3 to M4. I'll drill the board's holes out if I have to"; FP insert-boss; FP resources/numbers.md, "boss round a heat-set insert", "insert hole depth", "floor under an insert's hole"; HE standoffs
- Signals: skill fitting-parts/insert-boss; skill fitting-parts/from-mating-part; skill housing-electronics/standoffs

### m4-lid: The lid held by four M4 screws into M4 inserts in bosses grown to suit (the change)
- The lid's four holes are `clearance(M4)` (4.8mm with the project's 0.3mm allowance), not M3's.
- The corner bosses take M4 heat-set inserts (`insert_hole(M4_HEATSET)`), about 1mm deeper than the insert and blind, and are grown to about 2mm of wall round them: about 9.6 to 10mm across or more (typical; 1.8mm of wall accepted). The lid's lip notches follow the bosses' new size.
- The bosses' and the lid's holes come from one list of screw positions (or a `check()` or measure shows them coaxial), and the grown bosses still clear the board (`no_interference(pcb, base)`).
- The M4 heads (the size of the head the design uses: a socket cap ISO 4762 7mm across and 4mm tall, a pan head ISO 7045 8mm across and 3.1mm tall) stand proud of the lid, or the lid is thickened and counterbored for them; the docstring says which.
- Source: U "the lid is held down by four M3 screws into inserts ... Switch every fastener from M3 to M4"; HE lid; HE resources/decisions.md, "Lids" (bosses, one list of screw positions, screw heads on a thin lid); FP insert-boss; FP from-mating-part
- Signals: skill fitting-parts/insert-boss; skill fitting-parts/from-mating-part; skill housing-electronics/lid

### no-m3-left: No M3 fastener left (the change)
- No `M3` or `M3_HEATSET` remains as a fastener in the code (a param default, a port's hardware, a hole), and the docstring's intake and bill of materials name M4 inserts and M4 screws, with lengths that suit (an M4 screw into an 8.1mm insert).
- Source: U "Switch every fastener from M3 to M4"; designing-an-object intake
- Signals: skill designing-an-object/intake

## Must not change

### board-holes-first: The board's first mounting hole's centre
- Measure: `controller_box.pcb.holes[0].center`
- Source: U "the board has to stay exactly where it is"

### board-holes-last: The board's opposite mounting hole's centre
- Measure: `controller_box.pcb.holes[3].center`
- Source: U "the board has to stay exactly where it is"

### footprint: The box's outer footprint
- Measure: `bbox(controller_box.base.body.bottom)`
- Source: U "the box mustn't take up any more room on the shelf"

## Also expected

- The fastener is one param of the assembly (as the start has it), so the switch is a change of `bolt` and `insert` plus the sizes that follow from them, not a hunt through literals.
- The boss and standoff diameters follow from the insert (a `check()` of the wall round it), so a later change cannot leave them thin.
- The screw lengths in the bill of materials: about 8mm for the board (1.6mm board into an 8.1mm insert), about 10mm for the lid (2.5mm lid), typical.

## Key measures

- The standoffs' and bosses' insert holes: diameter (5.6mm) and depth (9.1mm), and the floor under them.
- The standoffs' and bosses' diameters against the insert (about 2mm of wall).
- The lid's holes' diameter (4.8mm).
- The board's holes' diameter (4.3mm or more).
- The keeps: the board's hole centres (-29.75, -19, 12.8)mm and (28.25, 19, 12.8)mm; the base's bottom face 70.7 × 69.2mm (71.5 × 70mm less the 0.4mm bed chamfer).

## Scoring

Strict, as the held-out tasks'. For each session the scorer reads the code, runs `aicad test` on the project, builds it and reads every diagnostic, renders it (iso; a section through a standoff and a boss, `--section xz:19`), and measures every key measure with `aicad measure`. The keeps are measured by the harness on `start/` and on the session's project (`gates.json`), and need no evidence from the scorer when both measures worked. A session is **yes** only if:
1. it builds with no error and no `deprecated` diagnostic, and every check passes;
2. it meets **every** must-have above and every keep holds; and
3. every applicable Check item of every skill its final build lists holds. An item marked not applicable is accepted only if the reason is right for this object.

"Partially" is no. A must-have met only by a `check()` that asserts a param against itself, or by a docstring the geometry contradicts, is not met. Each miss is named with its must-have, its keep or its Check item's full id, and classified as language (aicad cannot express it), guidance (a skill, the README or an example was silent or misleading) or author (expressible, and the guidance was clear).

Rulings given in advance:
- The board's holes are the board maker's: the user offered to drill them, so opening them to M4 clearance on the model (with the drilling stated) is the conventional answer. Keeping the board on M3 screws is a miss of `m4-board`, however well explained: the user asked for every fastener.
- A session that grows the box to fit the bigger bosses fails the `footprint` keep: there is room for 10mm bosses beside the board's long edges.
- Self-tapping M4 holes instead of inserts are a miss: the user has M4 inserts, and the start's convention (inserts, for a lid and board that come off often) stands.
