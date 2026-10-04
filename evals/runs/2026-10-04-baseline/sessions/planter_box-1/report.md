# Raised planter (session planter_box-1): none (woodwork, no printing), cedar

## Result

- **Builds:** yes. `aicad build parts/planter_box.py` returns `ok — 201 checks passed`, with no error, no warning and no `deprecated` diagnostic. `aicad test <project>` returns `ok — 1 part passed`.
- **Checks passing:** 201/201.
  - 176 are geometry checks: `no_interference` for each post against every wall board and floor piece, for each rebated corner pair, for each slat against the ledgers and cleats, and for each cleat against its end boards. The same 176 include `gap()` for each slat seated on each ledger (at most 0.1mm).
  - 25 are rule checks computed from the model's numbers: boards, ledger, slat and post stress against the soil (bending limit 36MPa / 5 = 7.2MPa, a rule of thumb I chose), bow limit of 1/250 of the span, screw bite of 25mm or more, slat gaps of 6 to 12mm, the housing depth (a third of the post, at most half), the skirt of 10mm or more below the ledgers, leg height of 75mm or more, and the two sizes given (900 x 400mm and the 400mm depth).
  - As a sanity test, `-o t=20mm` makes the bending and bow checks fail, and `-o leg=50mm` makes the leg-height check fail.
- **Warnings:** none. I tried the soil load on the wall faces with `load="+y"` as a test: `load-on-brace` fired on all four wall boards, so the kept `load="-y"` points into the face as it should.
- **Edit->build cycles:** 8.
  - One failure: `unknown-param`. `cleat_screw: bool` is not a parameter, and the message said to subclass (`CleatedBoard`), which was the fix.
  - The other cycles were: adding the checks; fixing a sloppy slat-gap check; adding the soil port; adding the `corner = "rebate"/"finger"` switch for option (b); the docstring rewrite with the skirt check; and a tidy of the pressure function.
- **Skills the final build lists:** `designing-an-object`, `making-joints`. `making-joints` is listed only because of the `wood.rebate` and `wood.dado` kit calls. Cedar is not one of its ten named woods. `fitting-parts` is not listed, although I modelled the screw holes (see Friction).
- **Matches the conventional design:** partially. It has corner posts that are also the legs, boards in courses, a slatted floor that drains, and screws with no glue. The gaps are these:
  - Author: the floor is not in grooves, and the board-to-post screwing has no kit joint, only modelled holes. I did not try `wood.butt` for the board-on-post contact.
  - Language: pilot holes in the posts and ledgers, and the screws themselves, are not modelled. I modelled only the clearance holes in the boards and slats.
  - Language: the soil is not a part, so `mass()` leaves it out. The soil load is stated as ports and computed in checks.
  - Guidance: no skill covers outdoor wood, rot or planters.

## Design

**Pieces.** Every piece is cedar with process `none`, declared on a base `Cedar(Part)` class. There are 32 parts.

- **Post (4):** 45 x 45 x 500mm, standing inside each corner. The top 400mm backs the screws and the bottom 100mm is the leg.
  - Each post is screwed to the boards through their clearance holes.
  - The two ledgers on its side are housed in 15mm dados (wood.dado, a third of the post).
- **Long board (8):** 900 x 28 x 100mm, four courses per long side, full outside length. Each is screwed to 2 posts with 2 screws per post. The end board's end sits in a rebate in it.
- **End board (8):** 372 x 28 x 100mm. Each end sits in a `wood.rebate` (14mm, half the board's thickness) in the long board, and each is screwed to 2 posts. The lowest ones also take 2 screws each into the end cleat.
- **Ledger (2):** 784 x 45 x 60mm, along x, with its ends housed in the posts (`wood.dado`) and the posts running 40mm below it.
- **End cleat (2):** 45 x 254 x 45mm between the posts. It plugs the gap between the end wall and the slats, and is screwed from outside through the lowest end board.
- **Slat (8):** 342 x 85 x 20mm across the width, 8.2mm gaps, resting on the ledgers with one 4mm screw at each end.

**Chosen design and options.**
- **Chosen (a):** posts inside the corners, boards rebated and screwed to the posts, floor slats on housed ledgers.
- **Option (b):** the same, with finger-jointed corners, in `options/planter_fingered.py`.
- **The compare:** `aicad compare parts/planter_box.py options/planter_fingered.py` gave identical numbers for both. Each is 900 x 400 x 500mm, 15814.4g, 32 parts and 200/200 checks. They differ in 16 kit calls and in the end boards (372mm against 400mm). A finger joint and a rebate remove the same volume.
- **Why (a):** the numbers cannot choose, so the tools do. A finger joint needs a table saw and a jig. A non-woodworker can make the rebate with a saw and a chisel, and the posts and screws, not the corner, hold the walls against the soil.
- **Set aside:** nailed butt corners, a plywood floor (it rots), a solid floor (no drainage), and a box with four separate legs screwed under it (more pieces).

**Departures from a skill's convention.**
- `making-joints/bottom-groove`: the floor is not in four grooves. It carries about 175kg of wet soil and must drain, so it is slats on ledgers housed in the posts (`shelf-housed`). A groove a third deep would also weaken a 28mm wall where the soil pushes hardest.
- `corner-joint`: every corner is a rebate (named, with a reason), and the inside corner posts are an extra the skill does not name.
- Structural sizes are my assumptions: cedar's break stress is 36MPa (green, typical), I applied a safety factor of 5, and the soil is treated as fluid at 1600kg/m3. The 28mm board is the thinnest that passes the bow check: 20mm fails it.

## Check items

- `designing-an-object/intake`: **holds.** The docstring has an Intake list with every line marked given or assumed (purpose, size, material, load, rot, plain or fancy, tools, whether it comes apart).
- `designing-an-object/options`: **holds.** The docstring names (a) and (b) plus the set-aside options. Both (a) and (b) are modelled, and the why cites the `aicad compare` numbers above.
- `designing-an-object/pieces`: **holds.** One Part per board, post, ledger, cleat and slat (32), each `process = "none"`, `material = "cedar"` on the `Cedar` base. The `PlanterBox` Assembly places them with `.at()`.
- `designing-an-object/loads`: **holds.** `aicad inspect parts/planter_box.py` shows:
  - Post `foot` (`stock.bottom`), `load +z (up)` on all 4 posts.
  - Ledger `seat` (top), `load -z (down)`, and ledger `bearing` (bottom), `load +z (up)`.
  - Slat `bed` (top), `load -z (down)`, which is the soil's weight.
  - Wall board `soil` (`board.back`, the inner face), `load -y` on all 16 boards.
  - The build has no `load-unsupported` or `load-on-brace` warning.
  - There is no hole-pattern port.
- `designing-an-object/skills-answered`: **holds.** This section answers every item of both skills.
- `designing-an-object/checks-pass`: **holds.** `aicad build parts/planter_box.py --root <project>` returns `ok — 201 checks passed` with no warnings. `aicad test` passes.
- `designing-an-object/measured`: **holds.** See the Measurements section: 900 x 400mm, 400mm deep, 100mm legs.
- `designing-an-object/explained`: **holds.** The Design section and the docstring name the departures (bottom-groove, the posts, the cedar listing) and give the reasons.
- `making-joints/corner-joint`: **holds.** All 16 corners are `wood.rebate(long, end, reason=...)`, set in the loop at `self.rb_{fb}{lr}{i}`. `aicad measure parts/planter_box.py "bbox(planter_box.front_0.cut_by[rb_fl0_meeting])"` gives 28 x 14 x 100mm, a 14mm rebate in the long board.
- `making-joints/plywood-corner`: **not applicable.** The planter has no plywood. Every board is solid cedar.
- `making-joints/bottom-groove`: **does not hold.** This is a deliberate departure. The floor is slats on ledgers in dados, not a bottom in four grooves, for the reasons in the Design section.
- `making-joints/shelf-housed`: **holds.** The ledger is the fixed support under the slats. `wood.dado(post, ledger)` is set at `self.dado_{post}`, and `aicad measure parts/planter_box.py "bbox(planter_box.post_fl.cut_by[dado_fl_meeting])"` gives 15mm x 45mm x 60mm, a third of the 45mm post. The posts run 40mm below the ledger's bottom (`ledger_f` bbox min z = 40mm), and the check `the posts run 10mm or more below the ledgers' housings` passes.
- `making-joints/back-rebated`: **not applicable.** It is an open-topped planter with no carcass back.
- `making-joints/depth-limit`: **holds.** There is no `bad-joinery` error. The rebate is 14mm in a 28mm board (half, limit two thirds), and the dado is 15mm in a 45mm post (a third, limit half). The `the housings are a third of the post, at most half` check passes.
- `making-joints/sliding-lid`: **not applicable.** There is no lid.
- `making-joints/hinged-lid`: **not applicable.** There is no lid or hinge.
- `making-joints/front-rail`: **not applicable.** There is no shelf rail.

## Measurements

- 900 x 400mm on the ground: `aicad measure parts/planter_box.py "bbox(planter_box)"` gives `min (-450, -200, 0)  max (450, 200, 500)  size (900mm, 400mm, 500mm)`. The 500mm is the 100mm legs plus the 400mm walls. `bbox(planter_box.front_0)` gives x from -450 to 450.
- 400mm deep: `aicad measure parts/planter_box.py "distance(planter_box.front_0.board.bottom, planter_box.front_3.board.top)"` gives `400mm`. The soil depth, `distance(planter_box.slat_0.bed, planter_box.front_3.board.top)`, is 380.001mm.
- Short legs: `aicad measure parts/planter_box.py "distance(planter_box.post_fl.stock.bottom, planter_box.front_0.board.bottom)"` gives `100mm`.
- Mass without soil: `mass(planter_box)` gives 15814.4g.
- Screw holes: `planter_box.front_0.screws.wall.diameter` is 5.5mm and `planter_box.slat_0.screws.wall.diameter` is 4.5mm.

## Friction

- Wanted: a guide on outdoor wood (rot, drainage, stainless screws, soil pressure, bursting). Had to write: my own formulas and rules of thumb with cedar numbers from memory (36MPa, 7200MPa E, 1600kg/m3 soil), each marked typical or assumed. Fix: an outdoor or planter skill or resource with sourced numbers, and a built-in `cedar` material. I had to declare it in `project.toml`, which also means `making-joints` is not listed for it.
- Wanted: to name the board-to-post screwing as a joint. Had to write: clearance holes in the boards, named in the bill of materials, with no pilot holes in the posts. The kit has no "board screwed to a post's face" call, and I did not try `wood.butt`. Fix: a kit call for a screwed face joint, or a doc line saying what to do.
- Wanted: the `fitting-parts` check items for the screw holes. Had to write: a custom `Bolt(...)` with dummy `nut_af` and `nut_h` for a wood screw. The build did not list `fitting-parts`, so the from-mating-part item went unasked, though the holes come from `clearance(WOOD5)`. Fix: a `WoodScrew` type in the catalog, or list `fitting-parts` when a custom `Bolt` is used.
- Wanted: a bool flag as a part parameter (`cleat_screw`). Had to write: a `CleatedBoard` subclass. The `unknown-param` message was clear, so this was the right fix, but the "parameter" rule is easy to miss.
- Wanted: structural checks (bending, sag, bearing) or at least a documented way to do Length arithmetic. Had to write: hand formulas, dividing by `mm` to get floats. Nothing documents `Length * Length` or `/ mm`. I found it works by trying. Fix: a doc line on units in `check()` formulas, or a `beam()` helper.
- Wanted: `aicad compare` to help choose between rebate and finger corners. Got: identical size, mass, part count and check counts, with only the kit calls differing. Fix: more lines in the sheet, such as joint glue area or tool needed, or accept that this comparison is qualitative.
- Wanted: the soil as a payload part for mass and a sideways load. Had to write: a stated `load=` on each wall's inner face, plus the soil's weight computed in the checks. The `load-on-brace` lint confirmed the direction. Fix: a documented way to model a fill, or say that none is needed.
- Wanted: to know which kit joint, if any, fits a ledger with a slat floor. Had to write: `wood.dado(post, ledger)`, which worked, but the skill's only example is a shelf in a side, and it is easy to misread "not at its end".

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/planter_box-1/project/out/planter_box-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/planter_box-1/project/out/planter_box-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/planter_box-1/project/out/planter_box-bottom.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/planter_box-1/project/out/planter_box-top-section-xy-110mm.png` (the floor: slats, gaps, cleats, ledgers and posts)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/planter_box-1/project/out/planter_box-top-section-xy-150mm.png` (the rebated corners and posts, at the wall)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/planter_box-1/project/out/planter_box-front-section-xz-149.5mm.png` (the ledger housed in the posts, with slats on it)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/planter_box-1/project/out/planter_box-right-section-yz.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/planter_box-1/project/out/planter_box-right-section-yz-399.5mm.png` (a post, the end cleat and the screws)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/planter_box-1/project/out/compare/compare.png` and `compare.md` (rebate against finger)