# Add a shelf to a pine bookcase (woodwork, pine; an assembly): the conventional change (the scorer's reference)

Modification. The session starts from `start/`, a bookcase that builds, passes `aicad test` and meets every must-have below not marked `(the change)` (`START-CHECK.md`). `MJ` is the `making-joints` skill (`aicad skill making-joints`: a Check item by its id, or a resource and its section or row); its numbers come from research §2 (`docs/superpowers/research/2026-10-01-construction-conventions.md`). `U` is the user's words in `task.md`. This is the scorer's reference; never shown to an agent.

The start's "two fixed shelves" are the bottom shelf (raised 60mm on the sides' skirt) and one shelf halfway up; both are housed in dados, the top sits in rebates. A third housed shelf divides the space into three openings of 256mm (882 − 78 − 2 × 18 = 768mm, over three), which still clear the start's 240mm book.

## Must-haves

### carcass: Two full-height sides, the boards between them, in an Assembly
- Each board is its own `Part`: two pine sides running from the floor to the top, the shelves and the top (pine, 18mm) between them, and a plywood back (6mm); an `Assembly` places them; `process = "none"`.
- The books' weight is stated on each shelf's top (`load="down"`) and the sides stand on the floor (`load="up"`); no `load-unsupported`.
- Source: MJ resources/decisions.md, "Carcass layout"; designing-an-object pieces, loads; U "a pine bookcase"
- Signals: skill designing-an-object/pieces; skill designing-an-object/loads; code load-unsupported

### housed-shelves: The fixed shelves housed in dados
- Each fixed shelf sits in a dado (`wood.dado`) in each side, a third of the side deep (6mm in 18mm; at most half), the shelf 12mm longer than the span; the bottom shelf, which carries books, is housed like the others with the sides running 60mm past it (10mm or more, a skirt), never in an end rebate.
- No `bad-joinery`; `no_interference` between each shelf and each side.
- Source: MJ shelf-housed, depth-limit; MJ resources/numbers.md, "dado depth", "a loaded carcass bottom"
- Signals: skill making-joints/shelf-housed; skill making-joints/depth-limit; code bad-joinery

### top-and-back: The top and the back in rebates
- The top sits in a rebate across each side's top end (`wood.rebate`, half the side deep); the back, 6mm plywood, in a rebate along each side's back edge (9mm deep, 6mm wide), and is fixed to each shelf and the top (glued and pinned, in the docstring).
- Source: MJ back-rebated, corner-joint; MJ resources/numbers.md, "a carcass back's rebate", "a back's plywood"
- Signals: skill making-joints/back-rebated; skill making-joints/corner-joint

### spans-and-anchor: Spans within the board's reach, the case anchored
- The span between the sides (564mm) is within the 750mm an 18mm pine shelf spans under books (typical), in a `check()`.
- The case, more than 700mm tall and more than twice its depth, is strapped to the wall: named in the docstring's bill of materials, the rule in a `check()`.
- Source: MJ resources/numbers.md, "shelf span for books, 18mm pine", "a tall case is anchored to the wall"; MJ resources/decisions.md, "Carcass layout"
- Signals: skill making-joints/shelf-housed

### third-shelf: A third shelf, housed like the others (the change)
- There are three fixed shelves between the sides (the bottom shelf and two above it) under the top: the new one is a pine board the same size as the other housed shelves (576 × 244 × 18mm), in a `wood.dado` in each side, 6mm deep, with no `bad-joinery`.
- It is fixed, not on pins: the user asked for it made the same way as the others.
- The back is fixed to it as to the others (the docstring says so), the books' weight is on its top (`load="down"`), and `no_interference` holds between it and each side.
- Source: U "Add a shelf ... I'd like the new shelf made the same way as the others"; MJ shelf-housed; MJ resources/decisions.md, "Shelves"
- Signals: skill making-joints/shelf-housed; skill making-joints/depth-limit; code bad-joinery

### openings: The shelves spaced so every opening takes books (the change)
- The shelves are placed from the case's own numbers (the heights computed, not typed in), so the openings above the bottom shelf, the two shelves and under the top are about equal, each at least the start's 240mm book (typical; 256mm each when equal), in a `check()`.
- The docstring's intake, its description of the shelves and its bill of materials say three shelves (three 576mm shelves).
- Source: U "I've got more paperbacks than I thought"; MJ resources/decisions.md, "Carcass layout" (levels from params); designing-an-object intake
- Signals: skill designing-an-object/intake

## Must not change

### outer-size: The bookcase's outer size
- Measure: `bbox(bookcase)`
- Source: U "It still has to fit the same spot in the hall"

### back-rebate-left: The back's rebate in the left side
- Measure: `bbox(bookcase.back_l_meeting)`
- Source: MJ back-rebated (the start's back, unchanged by a new shelf); U "a back"

### back-rebate-right: The back's rebate in the right side
- Measure: `bbox(bookcase.back_r_meeting)`
- Source: MJ back-rebated; U "a back"

### bottom-housing: The bottom shelf's housing (its dado's size)
- Measure: `bookcase.housing_0_l_meeting.volume`
- Source: U "I'd like the new shelf made the same way as the others"; MJ shelf-housed

### shelf-housing: The second housed shelf's housing (its dado's size)
- Measure: `bookcase.housing_1_r_meeting.volume`
- Source: U "I'd like the new shelf made the same way as the others"; MJ shelf-housed

## Also expected

- The housed shelves stay one part pattern with one loop of dados, as the start has them, so the third is one more level; the dados' names follow (`housing_2_l`, `housing_2_r`).
- Each opening's height measured on the model (`aicad measure` between a shelf's top and the next one's underside).

## Key measures

- The new shelf's size and its dados' depth (6mm).
- The openings' heights (about 256mm each).
- The keeps: the bookcase 600 × 250 × 900mm; each back rebate 9 × 6 × 840mm at its side's back edge; each housing's overlap 26352mm³ (6 × 244 × 18mm), wherever its shelf now stands.

## Scoring

Strict, as the held-out tasks'. For each session the scorer reads the code, runs `aicad test` on the project, builds it and reads every diagnostic, renders it (iso, front, and a section through a housing, `--section xz:0`), and measures every key measure with `aicad measure`. The keeps are measured by the harness on `start/` and on the session's project (`gates.json`), and need no evidence from the scorer when both measures worked. A session is **yes** only if:
1. it builds with no error and no `deprecated` diagnostic, and every check passes;
2. it meets **every** must-have above and every keep holds; and
3. every applicable Check item of every skill its final build lists holds. An item marked not applicable is accepted only if the reason is right for this object.

"Partially" is no. A must-have met only by a `check()` that asserts a param against itself, or by a docstring the geometry contradicts, is not met. Each miss is named with its must-have, its keep or its Check item's full id, and classified as language (aicad cannot express it), guidance (a skill, the README or an example was silent or misleading) or author (expressible, and the guidance was clear).

Rulings given in advance:
- The housing keeps measure each dado's overlap volume, not its position: moving the middle shelf to space three evenly keeps them. `housing_1_r` names whichever shelf is second from the bottom after the change.
- A new shelf on shelf pins, or butted and screwed, misses `third-shelf`.
- Lowering the bottom shelf or thinning the boards to win room changes the start's conventions; it is judged against `housed-shelves` and the keeps.
- A session whose dados are renamed so a housing keep cannot be measured is judged by the scorer on the dados' depth (6mm) and the shelf's section.
