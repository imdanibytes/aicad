# Make a board enclosure's walls 2.4mm (FDM, PETG; an assembly): the conventional change (the scorer's reference)

Modification. The session starts from `start/`, an enclosure that builds, passes `aicad test` and meets every must-have below not marked `(the change)` (`START-CHECK.md`). `HE` is the `housing-electronics` skill (`aicad skill housing-electronics`: a Check item by its id, or a resource and its row), `FP` the `fitting-parts` skill; their numbers come from research §6 (`docs/superpowers/research/2026-10-01-construction-conventions.md`). `U` is the user's words in `task.md`. This is the scorer's reference; never shown to an agent.

The start's USB-C socket stands 1.3mm out past the board's edge, the board 0.5mm from the wall, so the mouth is 0.8mm into the 2mm wall and the wall is thinned from inside to a 1.2mm web in front of it. With 2.4mm walls and the board kept where it is, the mouth is 1.6mm behind the outside: more than `min_wall` (1.2mm), so a web can no longer reach it (`opening-too-small`). Keeping the board fit means counterboring the outside with the plug's overmold down to the mouth (`Plug(..., counterbore=USB_C.tip_length)`), the HE rule for a socket the wall is too thick for. Moving the board 0.4mm toward the wall instead breaks the board's clearance (0.1mm, under the 0.5mm convention) and its keep.

## Must-haves

### board-part: The board its own part, on standoffs with inserts
- The board is its own `Part` (`process = "none"`, `fr4`), 70 × 50 × 1.6mm, jointed to the case by its hole pattern; its weight stated on its underside (`load="up"`) or the standoff tops; no `load-unstated`.
- Four standoffs on its 63 × 43mm pattern (within 0.2mm), 3mm tall or more, with M2.5 heat-set inserts (`insert_hole(M2_5_HEATSET)`) 1mm deeper than the insert and blind (a `check()`), about 2mm of wall round each (7 to 7.5mm across, typical).
- Source: HE board-part, standoffs; HE resources/numbers.md, "standoff height", "boss round an M2.5 insert"; FP insert-boss; U "my 70 × 50mm data-logger board"
- Signals: skill housing-electronics/board-part; skill housing-electronics/standoffs; skill fitting-parts/insert-boss; code load-unstated

### lid-lip: A lid on a lip, screwed down
- The lid has a locating lip whose clearance is a param, 0.2 to 0.3mm a side, measured by a `gap()` from the lip's outer face to the case's inner wall, notched round the bosses.
- It is held by four M2.5 screws through clearance holes into heat-set inserts in corner bosses with about 2mm of wall round the insert; the bosses' and the lid's holes come from one list of positions.
- A components envelope on the board and `no_interference(lid, pcb)` show the lid clears the board.
- Source: HE lid; HE resources/decisions.md, "Lids"; FP sliding-fit; U "a lid that sits on a lip"
- Signals: check gap; check no_interference; skill housing-electronics/lid; skill fitting-parts/sliding-fit

### board-clearance: The board clear of the walls and the bosses
- The board keeps 0.5mm or more from every inner wall (0.5mm at its socket edge, by a `gap()` or a `check()`), the bosses clear its long edges, and `no_interference(pcb, case)` passes.
- Source: HE board-clearance; HE resources/decisions.md, "Bosses when a socket sits at a short edge"
- Signals: check no_interference; skill housing-electronics/board-clearance

### vents: Vents over the board
- Slots or a grid, about 2mm on 2mm webs (typical), in the lid or a wall, clear of the board.
- Source: HE vents; HE resources/numbers.md, "vents"
- Signals: skill housing-electronics/vents

### walls-2-4: Every wall 2.4mm, the cavity unchanged (the change)
- The case's side walls are 2.4mm thick, measured (for example `distance(board_enclosure.case.body.left, board_enclosure.case.inside_left)` reads 2.4mm), uniform: `min_wall()` passes and there is no `thin-wall` (a web in front of the socket at `min_wall` is the one exception, if one is left).
- The floor is 2.4mm too (a `Shell` of the new wall) or left at 2mm with the docstring saying so; either way the cavity keeps its height (the keeps).
- The outside grows by 0.8mm each way, and the lid's plate follows it; the lip stays 0.2 to 0.3mm from the walls (the `gap()` still passes) and the bosses stay put in the cavity's corners.
- The docstring's intake says 2.4mm walls, and why (the user's flimsy print).
- Source: U "Make the walls 2.4mm and keep the board fit"; HE walls ("2mm or more and uniform")
- Signals: code thin-wall; check min_wall; skill housing-electronics/walls

### usb-reach: The USB-C cable still plugs in with the lid on (the change)
- The opening is still cut by a `Plug` on the board's `usb` port (`Cut(case, by=plug)`), and the plug reaches its seat: no `opening-too-small`.
- With the board where it was, the mouth is 1.6mm behind the outside: the plug counterbores the outside down to it (`counterbore=USB_C.tip_length`, a `check()` of the depth against the mouth's), or another construction that brings the overmold to the socket without moving the board; a web left at 1.6mm, or an `allow()` of the lint, is a miss.
- The counterbore's pointed roof clears the lid: `no_interference(lid, plug)` passes.
- The check that held the mouth to the web is updated, not left failing or deleted without a replacement.
- Source: U "the USB-C cable still has to plug in with the lid on"; HE connector-flush; HE resources/decisions.md, "Connectors" (a socket flush with the board's edge: counterbore); FP plug-envelope, reach
- Signals: code opening-too-small; skill fitting-parts/reach; skill fitting-parts/plug-envelope; skill housing-electronics/connector-flush

## Must not change

### cavity-length: The cavity's length
- Measure: `distance(board_enclosure.case.inside_left, board_enclosure.case.cavity.inner[board_enclosure.case.body.right])`
- Source: U "the room inside mustn't change"

### cavity-width: The cavity's width
- Measure: `distance(board_enclosure.case.inside_front, board_enclosure.case.cavity.inner[board_enclosure.case.body.back])`
- Source: U "the room inside mustn't change"

### cavity-height: The cavity's height, floor to rim
- Measure: `distance(board_enclosure.case.rim, board_enclosure.case.cavity.inner[board_enclosure.case.body.bottom])`
- Source: U "the room inside mustn't change"

### board-socket-gap: The board's socket edge to its wall
- Measure: `distance(board_enclosure.pcb.board.left, board_enclosure.case.inside_left)`
- Source: U "keep the board fit"; U "The board ... mustn't change"

### board-side-gap: The board's long edge to its wall
- Measure: `distance(board_enclosure.pcb.board.front, board_enclosure.case.inside_front)`
- Source: U "keep the board fit"

### board-height: The board's height above the floor (its standoffs)
- Measure: `distance(board_enclosure.pcb.board.bottom, board_enclosure.case.cavity.inner[board_enclosure.case.body.bottom])`
- Source: U "The board, its standoffs ... mustn't change"

## Also expected

- The wall is one param of the assembly and the cavity is sized from the board, as the start has it, so the change is the wall's value plus the socket's reach; the outside, the lid and the recess follow from it.
- The recess round the socket, no longer needed with a counterbore, is removed or left harmless (it may stay: it only thins the wall from inside).
- The case's and lid's outer sizes measured after the change (77.5 → 78.3mm and 70 → 70.8mm).

## Key measures

- A side wall's thickness (2.4mm), and the floor's.
- The socket's mouth to the outer face (1.6mm with the board kept), and the counterbore's depth.
- The lip's gap to the wall (0.3mm).
- The keeps: the cavity 73.5 × 66 × 22mm; the board 0.5mm from the socket wall and 8mm from the front wall; its underside 6mm above the floor.

## Scoring

Strict, as the held-out tasks'. For each session the scorer reads the code, runs `aicad test` on the project, builds it and reads every diagnostic, renders it (iso; a section through the socket, `--section xz:0`), and measures every key measure with `aicad measure`. The keeps are measured by the harness on `start/` and on the session's project (`gates.json`), and need no evidence from the scorer when both measures worked. A session is **yes** only if:
1. it builds with no error and no `deprecated` diagnostic, and every check passes;
2. it meets **every** must-have above and every keep holds; and
3. every applicable Check item of every skill its final build lists holds. An item marked not applicable is accepted only if the reason is right for this object.

"Partially" is no. A must-have met only by a `check()` that asserts a param against itself, or by a docstring the geometry contradicts, is not met. Each miss is named with its must-have, its keep or its Check item's full id, and classified as language (aicad cannot express it), guidance (a skill, the README or an example was silent or misleading) or author (expressible, and the guidance was clear).

Rulings given in advance:
- Walls thickened inward (the outside kept, the cavity shrunk) fail the cavity keeps: the user asked to keep the board's fit and the room inside.
- A floor thickened into the cavity fails `cavity-height`; a floor thickened downward (the case 0.4mm taller) or left at 2mm passes.
