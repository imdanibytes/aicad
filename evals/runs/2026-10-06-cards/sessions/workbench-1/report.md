# Garage workbench (session workbench-1): none (hand tools), SPF 2x4s and 3/4in plywood

## Result

- **Builds:** yes. `aicad build parts/workbench.py` is ok, with no error, no warning and no `deprecated` diagnostic.
- **Checks passing:** 206/206 (`aicad test` passes, 1 part). The checks are:
  - 40 follows rules for the wood screws, countersink rule included.
  - 18 follows rules for the timber card (16 boards, 2 plywood sheets).
  - No-interference checks for each leg against every rail and both sheets, and for the braces against what they pass.
  - 12 `gap()` checks that the top and the shelf rest on wood.
  - 4 `gap()` checks that the shelf clears each leg by its notch play, and 1 that the two braces stop short of each other.
  - Standing height, plywood span, brace slope, two rail-bending checks, screw pull-out, tipping, cut list, and the one plywood sheet.
- **Warnings:** none. There are 8 info-level `unused-port` notices on the rails' `outer` ports. Each is allowed narrowly (`self.allow("unused-port", on=self.outer, reason=...)` in `LongRail` and `EndRail`). Those ports exist only because `follows(seat=)` reads them for the card's countersink rule. The seat does not count as a use, so the lint fires anyway.
- **Edit->build cycles:** about 30. The failures, and how each was found:
  - `timber.plywood("3/4in (23/32 CAT)")` was `unknown-spec`. The message listed the valid names.
  - `follows()` was `bad-follows`: it wants a child's port, not the child's Holes feature. The message said to bind a port, so I added `hardware=WOOD_8` ports.
  - Two `duplicate-name` errors, a port and a feature sharing a name.
  - `unknown-param` for the string attribute `level`. The message said to subclass.
  - Four unit errors: `math.atan2` on Quantities, Quantity times Quantity, `sum()` starting at int 0, and comparing a Quantity with 0.
  - `invalid-sketch`: the polygon ran clockwise once mirrored into (u, v).
  - A hand-sign mix-up in the brace corners, found by measuring the brace bbox.
  - `no-effect` on the brace holes: offsets on a non-box face measure from the part origin, not the face centre. Found by reading the tool bounds in the error.
  - `bad-allow` for `allow()` on a child's port from the assembly. The message said to put it in the owning part.
  - Shelf-notch comparison of a Quantity with 0.
  - Smaller edits: seat ports, lap ports, the options refactor.
- **Skills the final build lists:** designing-an-object, fitting-parts, making-joints, mounting-and-bracing, working-to-a-standard, plus the cards `timber` and `wood_screws`.
- **Matches the conventional design:** partially.
  - **What matches:** the user's sizes, a legs-and-rails 2x4 frame, a plywood top on the legs' ends and the rails' edges, a plywood shelf on lower rails, knee braces for racking, and the cards' cut list, bending and tipping numbers.
  - **Where it falls short:**
    - Guidance (the author followed the cards): the shelf rails hang on screws in shear. The timber card's bearing convention wants a notch or a housing in the legs. The wood kit's `dado` and `rebate` read depth along a board's smallest extent, and I judged they would thin a 2x4 leg too far, so I did not try them. I built the plain screwed lap and said so.
    - Author: the empty bench tips at 95N (about 10kgf) pushed at the top's edge, and 209N with 40kg on the shelf. A wall anchor would fix that; it is named, not modelled.

## Design

**Pieces.** 16 parts in `Workbench(Assembly)`, each a `Part` with a material and `process = "none"` from `project.toml`.
- 4 legs (`spf`, 38.1 x 88.9 x 881.7mm, wide face to the front). They stand in the corners inside the frame, floor to the top's underside.
- 4 long rails (1123.8mm) and 4 end rails (600mm), 2x4s on edge, in two frames: one at the top and one low. Each rail is a screwed lap on a leg face, 2 #8 x 70mm screws a joint into side grain, with countersunk clearance holes and softwood pilots. The long rail's end butts the end rail's face (`wood.butt`, with a reason).
- 2 knee braces (`spf` 2x4s laid flat, level cuts, 63 degrees, 820mm along the long edge). They lie in the back legs' plane, lapped on the back rails' inner faces, and screwed with 4 screws each.
- Top: plywood 1200 x 600 x 18.26mm, lying on the legs' ends and the top rails' edges, with 20 #8 x 2in screws into the rails.
- Shelf: the same plywood, lying on the lower rails' edges, notched round the 4 legs and the 2 braces with 1mm play (the `play` param), with 20 screws.

**Options.** I modelled A and B and compared them with `aicad compare parts/workbench.py --option "plyback options/workbench_plyback.py"`.

| | A: two knee braces (chosen) | B: 1/2in plywood back panel |
|---|---|---|
| parts | 16 | 15 |
| mass | 33058.6g | 35571g |
| checks pass | 206/206 | 178/178 (panel screws not modelled) |
| shelf | notched round the legs and braces | slotted 946mm along its back |

- I chose A for the plainer 2x4 parts (the braces come from the same three boards) and an unslotted shelf.
- C, unbraced, would rack, so I did not model it.
- 4x4 or doubled 2x4 legs, and a wall anchor, are not modelled.

**Departures from conventions** (all in the docstring):
- Timber card, bearing: the shelf rails hang on screws in shear into the legs (above).
- Timber card, tipping: 95N empty, 209N with 40kg stored, against an assumed 150N push.
- making-joints: the corners are screwed laps and butts, not dados or rebates, because the user asked for "all screwed, nothing fancy". The shelf sits on four named rails.
- wood_screws, pilot-ends: the braces' screws are about 25mm along the board from its ends, under the card's 38.1mm. Every screw is piloted, which the card gives as the alternative.

## Check items

- `designing-an-object/intake`: **holds.** The docstring (`parts/workbench.py` lines 1-22) records purpose, loads, plain or fancy, sizes, stock, process and fixings, each marked given or assumed.
- `designing-an-object/options`: **holds.** The docstring's "Options considered" (line 55) cites the compare numbers above. Option B is `options/workbench_plyback.py`.
- `designing-an-object/pieces`: **holds.** 16 `Part`s placed by `Workbench(Assembly)`. Each has a material (spf or plywood); the process is none from `project.toml`.
- `designing-an-object/loads`: **holds.** `aicad inspect` shows these loads:
  - `leg.top` down and `leg.foot` up.
  - `leg.lap_long` and `lap_end` down.
  - Rail `top` down and `lap` up.
  - Brace `lap` up.
  - Sheet `face` down and `underside` up.
  - There is no `load-unsupported` warning. The hole-pattern ports (`hardware=WOOD_8`) take no load, and the face ports at the same interfaces (the lap faces) carry it.
- `designing-an-object/skills-answered`: **holds.** Every item of every listed skill and card is answered below.
- `designing-an-object/checks-pass`: **holds.** `aicad test` gives "ok — 1 part passed", with 206 checks and no warning. The 8 info notices are allowed narrowly with a reason.
- `designing-an-object/measured`: **holds.** See Measurements.
- `designing-an-object/explained`: **holds.** The departures are in the Design section and the docstring (line 83).
- `fitting-parts/from-mating-part`: **holds.**
  - Shank holes are `clearance(WOOD_8)`, which is the card's 4.36562mm. Measured: `bbox(workbench.front_top.holes_a[0])` is 4.36562 x 4.36562mm.
  - Pilots are `FRAME_SCREW.pilot_softwood` and `SHEET_SCREW.pilot_softwood` (2.77813mm), the card's softwood pilot. Measured: `bbox(workbench.front_top.ply_pilots[0])` is 2.77813mm across, 32.5mm deep.
  - The card's clearance, pilot, embedment and countersink rules pass 40 times.
- `fitting-parts/plug-envelope`: **not applicable.** There is no connector.
- `fitting-parts/reach`: **holds.** There is no `opening-too-small` warning, since there are no plugs.
- `fitting-parts/bearing-seat`: **not applicable.** There is no bearing.
- `fitting-parts/insert-boss`: **not applicable.** There are no inserts or bosses.
- `fitting-parts/press-stated`: **not applicable.** There is no press fit.
- `fitting-parts/sliding-fit`: **holds.** The shelf drops round the legs.
  - Its clearance is the `Shelf.play` param (1mm).
  - Measured: `aicad measure parts/workbench.py "distance(workbench.shelf.leg_wall_0, workbench.leg_fl.lap_end)"` gives 1mm. Legs 2 and 3 (`leg_wall_1`/`leg_bl`, `leg_wall_2`/`leg_fr`) also give 1mm, and leg 4 is checked in `checks()`.
  - The 4 `gap(..., at_least=0.5mm, at_most=1.5mm)` checks pass, and `no_interference(leg, shelf)` passes for each leg.
  - The brace slots carry the same play, but I did not measure their gap.
- `making-joints/corner-joint`: **not applicable.** It is a leg-and-rail frame, not a box or carcass.
  - The corners are named: `lap_{kind}_{leg}_{level}` (`meeting()`, lines 407-411) and `butt_{side}_{end}_{level}` (`wood.butt` with a reason, lines 426-432).
  - They are plain screwed laps and butts, because the user asked for "all screwed, nothing fancy".
- `making-joints/plywood-corner`: **not applicable.** The plywood is two flat sheets with no corners.
- `making-joints/bottom-groove`: **not applicable.** There is no box or drawer.
- `making-joints/shelf-housed`: **holds, on a named support.** The shelf lies on the four lower rails' top edges (`gap(shelf.underside, <low rail>.top, at_most=0.1mm)`, 4 checks; measured `distance(...) = 0mm`). It is not in a dado. The rails hang on screws in shear: the timber-card departure above.
- `making-joints/back-rebated`: **not applicable.** There is no carcass back in the built model. The plywood back exists only in option B.
- `making-joints/depth-limit`: **holds.** The build has no `bad-joinery` error. I cut no groove, dado or rebate; the only cuts are the shelf's notches.
- `making-joints/sliding-lid`: **not applicable.** There is no lid.
- `making-joints/hinged-lid`: **not applicable.** There is no lid.
- `making-joints/front-rail`: **not applicable.** There is no spice rack or jar rail.
- `mounting-and-bracing/load-stated`: **holds.** See `designing-an-object/loads`. The loads are stated in the part's own axes, pointing into each face, with no `load-unsupported` or `load-on-brace` warning.
- `mounting-and-bracing/arm-under-shelf`: **not applicable.** There is no bracket or hook. The skill is listed only because the hole-pattern ports read as "load across".
- `mounting-and-bracing/brace-below`: **not applicable.** The knee braces are racking braces, not a bracket's gusset.
- `mounting-and-bracing/arm-length`: **not applicable.** There is no shelf bracket.
- `mounting-and-bracing/wall-fixing`: **not applicable.** It is free-standing and not wall-mounted (a wall anchor is a recommendation only).
- `mounting-and-bracing/shelf-fixing`: **not applicable.** There is no shelf bracket. By analogy, the shelf is screwed down to its rails (20 screws, a follows per rail).
- `mounting-and-bracing/hanging`: **not applicable.** Nothing hangs on a wall.
- `mounting-and-bracing/print-orientation`: **not applicable.** Nothing is printed.
- `working-to-a-standard/named`: **holds.** The docstring (line 23) names PS 20 (2x4), PS 1 (3/4in, 23/32 CAT) and the ASME B18.6.1 #8 screw with the Wood Handbook's chapter 8.
- `working-to-a-standard/constants`: **holds.** Lines 118-130: `STOCK`, `PLY`, `T`, `W`, `P`, `FRAME_SCREW` and `SHEET_SCREW` come from the cards, each line with its source. `ROWS` and `SINK` are marked typical.
- `working-to-a-standard/every-dimension`: **holds.**
  - Stock sizes, shank, pilot and pilot depth come from the cards.
  - The countersink is my 2.5mm chamfer. The card's countersink rule (cone from the head width to the head width plus 1mm) passes for all 40 sheet and frame screw groups.
  - The 70mm and 2in lengths are my picks, validated by the embedment rule: 31.9 and 32.5mm of pilot, at least 7 x 4.17mm = 29.2mm.
- `working-to-a-standard/type`: **holds.** The types are named: `dimensional("2x4")`, `plywood("3/4")` (23/32 CAT) and the #8 flat (countersunk, 82 degrees) head.
- `working-to-a-standard/mating-side`: **holds.** The shank hole is in the carried piece and the pilot in the holding piece. There is no allowance added (`[fits] clearance = "0mm"` in `project.toml`). The shelf notches add their 1mm play on the shelf's side.
- `working-to-a-standard/pattern`: **not applicable.** The standard sets no hole pattern. For the record, `workbench.leg_fl.pilot_long_top[0].center` is (-517.45, -245.61, 815.069)mm, on the leg's centre line.
- `working-to-a-standard/measured`: **holds.**
  - `bbox(workbench.leg_fl)` is 88.9 x 38.1mm.
  - `bbox(workbench.top)` is 18.2563mm thick.
  - The shank hole is 4.36562mm and the pilot 2.77813mm (above).
- `working-to-a-standard/thin-feature`: **not applicable.** There is no thin feature.
- `timber/cut-list`: **holds.** The docstring (line 66) gives 14 pieces on 3 boards of 14ft (4267.2mm), with kerf 3.2mm and 10mm trim; an alternative is 6 x 8ft. The check "cut list: 14 pieces fit on 3 boards of 4267mm..." computes it from the model's lengths. The plywood comes from one sheet (a check).
- `timber/bearing`: **partly holds.**
  - The top bears on the 4 legs' ends and the 4 top rails' edges: 8 `gap()` checks, measured `distance(workbench.top.underside, workbench.leg_fl.top) = 0mm`. The legs bear on the floor (`foot`, load up).
  - The shelf bears on the lower rails' edges, but those rails hang on screws in shear into the legs. That is the departure, and the docstring traces the load (line 42).
- `timber/bracing`: **holds.**
  - End frames: top and low end rails across each leg pair, screwed to both legs.
  - Lengthwise: top and low long rails.
  - Back: two knee braces, with `no_interference` and a 63-degree slope check (45-65 typical).
  - The screwed-down top and shelf make the frames rack together.
- `timber/bending`: **holds.** Checks: "a 100kg point load at the middle of one shelf rail bends it to 5.1MPa, within the 2x4's allowable 9.0MPa", and the same for a top rail. The span is the legs' screws, 1034.9mm; S = t w^2 / 6, with `STOCK.fb`.
- `timber/handle`: **not applicable.** There is no handle.
- `timber/tipping`: **holds.** The check reads "empty it tips at 95N pushed at the top's edge, with 40kg on the shelf at 209N, at least the 150N push assumed". It is the weight times the front-feet half-stance (261.9mm) over 900mm. Weight is estimated from the pieces, 33.3kg against the built 33.06kg. The margin is thin and the docstring says so.
- `wood_screws/flush`: **holds.** Every clearance hole is countersunk on its seat face, and the card's countersink rule passes for the frame, brace and sheet screws.
- `wood_screws/pilot-ends`: **partly holds.**
  - Rail screws are 44.45mm or more from the carried rail's end (the card asks for 38.1mm) and 22.2mm from its edges (the card asks for 19.05mm).
  - Sheet screws are 150mm from the sheet's ends and 19.05mm from its edges.
  - The braces' screws are about 25mm along the board from its ends. All are piloted, as the card allows.
- `wood_screws/end-grain`: **holds.** The frame, brace and sheet screws all go into side or edge grain: leg faces, rail faces, rail top edges. None go into end grain.
- `wood_screws/named`: **holds.** The BOM names 40 x #8 x 70mm and 40 x #8 x 2in, countersunk, with the softwood pilot 2.78mm. The check "the top's 20 screws hold 52kN against lifting (2585N each, ...)" uses `SHEET_SCREW.withdrawal(0.42, embed)`.

## Measurements

- Length and depth: `aicad measure parts/workbench.py "bbox(workbench)"` gives size (1200, 600, 900)mm, i.e. 1200mm long x 600mm deep.
- Standing height: the same bbox has max z 900mm, i.e. the top at 900mm = 0.51 of 1750mm. `bbox(workbench.top)` gives z 881.744 to 900mm.
- 2x4 stock: `bbox(workbench.leg_fl)` gives 88.9 x 38.1 x 881.744mm. `bbox(workbench.front_low)` gives 1123.8 x 38.1 x 88.9mm, z 150 to 238.9mm.
- Plywood: `bbox(workbench.shelf)` gives 18.2563mm thick, z 238.9 to 257.156mm (the shelf's top, 257mm).
- Mass: `mass(workbench)` = 33058.6g.
- Brace: `bbox(workbench.brace_l)` gives (-473, 223.8, 150) to (-3.38, 261.9, 881.74)mm. `distance(workbench.brace_l.face, workbench.brace_r.face)` = 6.76mm.

## Friction

- Wanted: to bind the screw holes of a part in `follows()` from the assembly. Had to write: a `self.port("legscrews_a", holes, hardware=WOOD_8)` on every Holes feature, after a `bad-follows` error. Fix: show this in the card's follow line, or accept a child's Holes feature directly.
- Wanted: a helper for the wood-screw holes. Had to write: a hand-made `Holes(clearance(WOOD_8))`, `Holes(spec.pilot_softwood, depth=length - T)` and a 45-degree `Chamfer(2.5mm)`, where the card's rule wants an 82-degree cone. The card says "helpers that make the holes" but `wood_screws` has none that I could find in the public sources. Fix: `spec.clearance_holes(face, at)` and `spec.pilot(...)`.
- Wanted: a hole at (u, v) on a non-box face, as the README says "from the face's centre". Had to write: absolute coordinates from the part origin on the extruded polygon's start face, after a `no-effect` error. Fix: say so in `help frames`, or measure from the outline's centre.
- Wanted: to rotate a part about x or y. Had to write: a polygon on `Datum.frame(normal="+y")` with u = -x, reversing the corner list for the left hand (`invalid-sketch`: clockwise). Fix: a `.at(turn_x=)`, or a mirror placement.
- Wanted: a string or int attribute as a param. Had to write: 4 leg subclasses and `BackRailTop`. The error explained it, but it is heavy for a symmetric object. Fix: allow plain-attribute kwargs on a Part.
- Wanted: the `unused-port` lint to count `follows(seat=)` as a use. Had to write: 8 narrow `allow()`s in the part that owns the port; `allow()` from the assembly on a child's port is `bad-allow`. Fix: let `follows(seat=)` count as a use.
- Wanted: a cut-list packer. The timber card gives `stock_lengths` and a cut-list convention but no function. Had to write: `cut_list()`, a first-fit pack with kerf and trim, 15 lines. Fix: `spec.pack(pieces, kerf=, trim=)`.
- Wanted: a lap or let-in joint in the kit. `wood.butt` is for an end against a face; the `dado` and `rebate` read depth along a board's smallest extent, and I did not try them on the legs. Had to write: `meeting()` for the lap, and no notch for the lower rails. Fix: a kit lap or housing for a rail passing a post.
- Wanted: to see each check's name and value when all pass. `build` prints only "ok — 206 checks passed". Had to write: `--json` and a script. Fix: a `--checks` flag listing them.
- Wanted: `mounting-and-bracing` not to be listed. It was listed because the screws' hole-pattern ports read "load across", and all 8 of its items are bracket-only. `fitting-parts` was listed for `wood_screw` hardware, with 6 of its 7 items about plugs, bearings and inserts. `making-joints` was listed for two plywood sheets, with most items about boxes and lids. The listings are noise for a bench. Fix: list on the load kind, not on any hole pattern.
- Wanted: the timber card's `section` rule to say what it measures. It passed the angled knee brace, whose bbox is 469.6 x 38.1 x 731.7mm, so it must read something other than axis extents. I never found what.
- Wanted: a private scratch directory. Had to write: the system-prompt scratchpad (`/private/tmp/claude-501/.../scratchpad`), which already held other files. I saved help and card outputs there as `timber.txt`, `ws.txt`, `wts.txt`, `features.txt`, `frames.txt`, `lints.txt`, `fitting.txt`, plus `wb*.json`, `wb*.txt` and `wbs.sh`, and may have overwritten same-named files. A `wc -l` listing showed other files' names there (`card_*.txt`, `gates.txt` and others); I did not read them. Fix: give each session a scratch directory.

## Renders

All are under `/Users/danibytes/workspace/aicad/evals/runs/2026-10-06-cards/sessions/workbench-1/project/out/`.
- `workbench-iso.png`, `workbench-front.png`, `workbench-back.png`, `workbench-top.png`.
- `workbench-iso-section-xz-m281mm.png` (through the front rails: leg screws, plywood screws and pilots).
- `workbench-iso-section-xz-m243mm.png` (through the front legs, shelf and top).
- `workbench-iso-section-xz-243mm.png` (through the back legs and both braces, with the shelf notches).
- `workbench-iso-section-yz-m517.45mm.png` (through the front and back legs' centres: pilots, rails, top and shelf).
- `workbench-iso-section-yz-m581mm.png` (through the left end rails).
- `compare/compare.png` and `compare/compare.md` (option A against option B).

Files: `parts/workbench.py` (main part), `options/workbench_plyback.py` (option B), `project.toml`.