# Tool tote (session tool_tote-1): woodwork by hand, pine

I reviewed it myself against `reviewing-a-design` and did not hand it to a sub-agent. The part file is `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/tool_tote-1/project/parts/tool_tote.py`.

## Result

- **Builds:** yes. `aicad build parts/tool_tote.py --root <project>` gives `ok`, with no error and no `deprecated` diagnostic.
- **Checks passing:** 43/43 on the main part, and `aicad test <project>` passes. The checks are:
  - `no_interference` on all 15 pairs of the 6 parts;
  - the bottom's play in each groove, 0.1 to 0.25mm a face (8 checks);
  - the dowel's glue line, 0.05 to 0.15mm (2);
  - the strip of wood above and beside each handle hole (4);
  - the screw holes' distance from the lip's edges, at least 1.5 diameters (8);
  - the groove sitting 4mm or more above the floor;
  - the inside length, at least 100mm for a hand;
  - the bottom's span, at most 40 times its thickness;
  - the dowel standing 45mm above the sides;
  - the dowel's bending stress;
  - the screws biting at least 2/3 of their length.
- **Warnings:** none. There are no infos on the main part.
- **Edit->build cycles:** about 25. Eleven of them failed:
  1. `no-effect` on the handle hole. A cut runs against its plane's n; the error message said so and I moved the sketch plane to the far face.
  2. `unknown-param` for `screws: bool`. The message said to use a subclass.
  3. `duplicate-name` for a param called `top`. The message named the cause.
  4. The "dowel 45mm above the sides" check failed at 44mm. I raised the handle to 195mm.
  5. The finger-joint option was refused (`bad-joinery`). It stays unbuilt and is the evidence.
  6. `unit-mismatch` multiplying two lengths. I moved to plain numbers.
  7. `no-effect` on screw holes through a `start` face. I measured the face and found its frame origin is at z=0, not at the centroid.
  8. The ends-over option's `bad-joinery`: the sides had to be shorter.
  9. An `UnboundLocalError` of mine.
  10. `gap()` refused a hole-pattern port. I added a port on the hole wall.
  11. A missing `screw_holes` port in the option file.
  
  The other cycles added features: screws, countersinks, ports, fillets, the swell relief, params and the docstring.
- **Skills the final build lists:** designing-an-object, fitting-parts, making-joints, mounting-and-bracing, reviewing-a-design.
- **Matches the conventional design:** yes. It has two long sides, two tapered end panels, a grooved bottom and a dowel handle along the middle, with glued and screwed rebated corners.
  - One conventional option, finger corners, cannot be built here. The kit refuses a finger joint where the end panel stands above the side (language limit).
  - The kit cuts a groove only as deep as the board reaches. The bottom's room to swell therefore needed a separate `Relief` tool (language limit).

## Design

Pieces, all pine, `process = "none"` (project default):
- **Left and right side**, 500 x 130 x 18mm, grain along the length. Each is rebated at both ends by `wood.rebate(side, end)`: the end panel sits in the step, 9mm deep and 18mm wide. The side's 9mm outer lip is glued and screwed to the end panel's edge. The outside faces carry 4 countersunk clearance holes each.
- **Front and back end panel**, 202mm wide at the foot and 240mm tall, 18mm thick, grain across the width.
  - Tombstone profile: it tapers from the sides' height (130mm) to 100mm at the top, with the top corners rounded 15mm.
  - A 32.2mm hole at z=195mm takes the dowel.
  - Pilot holes in both vertical edges, 2.8mm across and 31mm deep.
  - A groove for the bottom, cut by `wood.groove`.
- **Handle dowel**, 32mm x 500mm, glued through both end panels with 0.1mm a side. It is flush with the sides' ends at 500mm.
- **Bottom**, 476 x 194 x 12mm, grain along the length, unglued. It floats in `wood.groove` cuts in all four walls, 12mm above the floor. It has 0.2mm of play on each face. The sides' grooves are 1mm deeper than it reaches, so it can swell across the grain.
- **Relief** (a `Tool`, not a piece). It cuts that extra 1mm from the floor of each side's groove.
- **Bought in:** 8 wood screws, 4 x 40mm, 2 per corner, plus PVA glue. The catalog has no wood screw, so `WOOD_4x40` is a custom `Bolt` and the screw holes are sized from it.

Options considered, in the docstring:
1. **Rebated corners, end panel between the side lips (chosen).**
2. **End panels over the sides' ends**, modelled in `options/tool_tote_ends_over.py`.
3. **Finger joints**, tried in `options/tool_tote_finger.py`. The kit refuses it: `bad-joinery`, "a finger joint needs both boards to end level".
4. **Plain butt corner, screwed.** Rejected, because end grain does not glue.

`aicad compare parts/tool_tote.py --option "ends_over options/tool_tote_ends_over.py"` gave the numbers below. Both options measure 500 x 220 x 240mm, have 6 parts and no warnings.

| | rebated (chosen) | ends over |
|---|---|---|
| mass | 2846g | 2866g |
| checks | 43/43 | 35/35 |
| side length | 500mm | 482mm |
| end panel width | 202mm | 220mm |

It is a near tie. I broke it on exposed end grain at the outer corner: 9mm of side lip in the chosen option against the end panel's whole 18mm edge in the other.

Departures from a skill's convention:
- **`making-joints/shelf-housed`:** the bottom carries the tools but sits in box-bottom grooves in all four walls, not in a dado with the sides running 10mm past it. It is a box bottom, the walls run to the floor, and the lip under each groove is 12mm of pine.
- **`making-joints/bottom-groove`:** the swell room is a `Relief` cut beyond the kit's groove, as explained above.
- **Load stated on the end panels' holes, not on the dowel:** the hand is not a part. I reasoned from the `load-unsupported` lint text that a load on the dowel's underside would warn; I did not build that to confirm it.

Reviewer objections and answers:
- **Screw holes close to the lip's end:** 6.65mm (1.7 diameters), against a check at 1.5. The screws are not loaded along x. The pilot holes are 7.6mm from the panel's faces, which is normal for a 4mm screw in an 18mm board.
- **Dowel tear-out:** 28.9mm of long grain above the hole and 48mm beside it, with checks at 25mm.
- **Dowel strength:** about 7MPa bending stress under 20kg at midspan, against about 10MPa working stress. Both figures are typical.
- **Making it with the user's tools:** the rebates are two saw cuts each. The grooves are sawn and chiselled. The 32mm hole needs a spade or Forstner bit. The user is assumed to borrow or buy a chisel, the bit and a screwdriver. This is stated in the docstring.
- **Bottom swelling:** solid pine across a 194mm width, handled by the relief.

## Check items

**designing-an-object**
- `designing-an-object/intake`: **holds**. The docstring's intake lists purpose, kind, length, material, load, sizes, tools, plain-or-fancy and fixings, each marked given or assumed.
- `designing-an-object/options`: **holds**. Four options are listed. Rebate versus ends-over are both modelled and compared, with the numbers above. Finger joints were tried and refused by the kit, and the refusal is cited.
- `designing-an-object/pieces`: **holds**. There is one Part per physical piece: Side x2, End x2, Dowel, Bottom. They are placed in the `ToolTote` Assembly with `.at()`, and each is pine under the project default.
- `designing-an-object/loads`: **holds**. `aicad inspect` shows `front.handle_hole` and `back.handle_hole` at `load +z (up)`, and `left.foot`, `right.foot`, `front.foot` and `back.foot` at `load +z (up)`. There is no `load-unsupported` warning. The carried load goes on the hole where the dowel bears; the user's hand is not a part. A box-bottom port is not loaded because it floats.
- `designing-an-object/skills-answered`: **holds**. Every item of the five skills is answered in this section.
- `designing-an-object/checks-pass`: **holds**. The build is `ok` with 43 checks passed, no warnings and no infos, and `aicad test` passes.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. The departures are in the docstring and in this report.

**fitting-parts**
- `fitting-parts/from-mating-part`: **holds**.
  - The screw holes are `clearance(self.bolt)` (line 122, from the custom `Bolt` `WOOD_4x40`).
  - The pilot holes are `PILOT_RATIO * bolt.d` (lines 117-118 and 169-170).
  - The handle hole is `fit(self.hole_d, "clearance")`, measured at 32.2mm.
  - `aicad measure ... "tool_tote.left.nails.wall.diameter"` = 4.7mm.
- `fitting-parts/plug-envelope`: **not applicable**. There is no connector or plug.
- `fitting-parts/reach`: **holds**. There is no `opening-too-small` warning, and there are no plugs.
- `fitting-parts/bearing-seat`: **not applicable**. There are no bearings.
- `fitting-parts/insert-boss`: **not applicable**. There are no heat-set inserts or bosses. The screws go into pilot holes in pine.
- `fitting-parts/press-stated`: **not applicable**. There are no press fits. The dowel is a glued clearance fit with a 0.1mm line, checked by `gap(handle.grip, end.handle_hole, at_least=0.05, at_most=0.15)`. Its measured value is `distance(tool_tote.handle.grip, tool_tote.front.handle_hole)` = 0.1mm.
- `fitting-parts/sliding-fit`: **holds**.
  - The bottom's play is the param `groove_play` = 0.2mm.
  - It is measured by `gap(bottom.upper|lower, groove.faces, at_least=0.1, at_most=0.25)` for each of 4 grooves and 2 faces: 8 checks. `aicad measure distance(bottom.board.top, left.cut_by[groove_l_meeting])` = 0.2mm.
  - Swell room: `bbox(left.cut_by[relief_l])` runs from y=-98.2 to -97.2 against the bottom's edge at -97.
  - The 8 gap checks failed at 0.1 under `-o groove_play=0mm`.
  - `no_interference` covers the pairs, and it failed under `-o tool_tote.handle.diameter=34mm`.

**making-joints**
- `making-joints/corner-joint`: **holds**. Four `wood.rebate(side, end, reason=...)` calls, at line 232.
- `making-joints/plywood-corner`: **not applicable**. There is no plywood.
- `making-joints/bottom-groove`: **holds**. Four `wood.groove` calls, at line 250, one per wall, unglued (reason: "floats"). `bbox(front.cut_by[groove_f_meeting])` = 6.2 x 194.4 x 12.4mm. The side grooves come to 6.2mm deep with the relief (5.2mm kit groove plus the 1mm relief).
- `making-joints/shelf-housed`: **not applicable**. There is no fixed shelf. The bottom is a box bottom in four grooves, with the walls running to the floor (departure noted above).
- `making-joints/back-rebated`: **not applicable**. It is not a carcass and has no back.
- `making-joints/depth-limit`: **holds**. The build has no `bad-joinery` error. The rebate is 9mm in an 18mm board and the grooves are 6mm.
- `making-joints/sliding-lid`: **not applicable**. There is no lid.
- `making-joints/hinged-lid`: **not applicable**. There is no lid.
- `making-joints/front-rail`: **not applicable**. There is no rail.

**mounting-and-bracing**
- `mounting-and-bracing/load-stated`: **holds**. The carried load is stated on `front.handle_hole` and `back.handle_hole` with `load="up"`, and the floor load on the four `foot` ports. There is no `load-unsupported` warning.
- `mounting-and-bracing/arm-under-shelf`: **not applicable**. It is a carried tote with no bracket, hook or shelf.
- `mounting-and-bracing/brace-below`: **not applicable**. There is no brace.
- `mounting-and-bracing/arm-length`: **not applicable**. There is no shelf bracket.
- `mounting-and-bracing/wall-fixing`: **not applicable**. It is not wall-mounted.
- `mounting-and-bracing/shelf-fixing`: **not applicable**. There is no shelf.
- `mounting-and-bracing/hanging`: **not applicable**. It is not wall-hung.
- `mounting-and-bracing/print-orientation`: **not applicable**. It is woodwork, not printed.

**reviewing-a-design**
- `reviewing-a-design/intake`: **holds**. I re-read the user's words against the docstring. Length 500mm, pine, open top, handle along the middle, 10kg and "knocked about" are all modelled. Saw, drill and clamps are respected, with the chisel, spade bit and screwdriver flagged as assumed. The compared option (ends over) is one the user's words leave open. The wood screw is not in the catalog, so it is named as a custom `Bolt` with the maker's sizes assumed.
- `reviewing-a-design/views`: **holds**. All images are in `.../project/out/`:
  - `tool_tote-iso.png` and `tool_tote-front.png`;
  - `tool_tote-top.png`;
  - `tool_tote-iso-section-xz.png`: the dowel through both ends and the bottom in its end grooves;
  - `tool_tote-iso-section-yz.png`: the bottom in the side grooves and the dowel's cut section;
  - `tool_tote-iso-section-yz-241mm.png`: through the end panels' middle, showing the screw and pilot holes;
  - `tool_tote-iso-section-xy-45mm.png`: the rebated corners with the screws at z=45mm.
- `reviewing-a-design/sizes`: **holds**. See Measurements. Walls between features (all measured):
  - Screw hole to the lip's end: 6.65mm. To the top rim: 27.65mm. To the bottom: 42.65mm.
  - Pilot hole to the panel faces: 7.6mm. To the groove: 19.6mm. To the foot: 43.6mm. To the handle hole: 100.8mm.
  - Dowel hole to the crown: 28.9mm. To the slope: 48.2mm.
  - Lip under the groove: 12mm.
- `reviewing-a-design/evidence`: **holds**.
  - Every check item above has evidence.
  - Each screw is followed end to end:
    - Seat: 4.7mm clearance hole, countersunk 1.65mm so the 8mm head sits flush in the 9mm lip.
    - Run: through the lip into the pilot, 31mm deep, ending inside the panel at y=±70mm with nothing in its path.
    - Length: `screw_length - lip` = 31mm, and a check keeps that at 2/3 of 40mm or more.
    - Clearances: the screw clears the groove by 19.6mm, the handle hole by 100mm and the other screws.
  - The model-measuring checks use `gap()`. The stress and screw-bite checks are param-based, and I say so.
- `reviewing-a-design/break-checks`: **holds**. Each check was tried against a broken model:
  - `-o groove_play=0mm`: the 8 groove gaps failed.
  - `-o handle_z=185mm`, `-o height=170mm`: the 45mm clearance failed.
  - `-o handle_z=215mm`: the crown gap failed (8.9mm).
  - `-o tool_tote.front.top_width=20mm`: the slope gap failed (20.3mm).
  - `-o handle_d=20mm`: the stress check failed.
  - `-o length=130mm`: the 100mm hand-width gap failed (94mm).
  - `-o width=560mm`: the span check failed (524mm against 480mm). `-o width=500mm` did not fail it; the span 464mm is within 480mm.
  - `-o raised=3mm`: the groove-height check failed.
  - `-o screw_length=20mm`: the screw-bite check failed.
  - `-o bolt=M5`: 4 screw edge-distance checks failed.
  - `-o tool_tote.handle.diameter=34mm` or `31mm`: the dowel glue-line gaps failed, and with 34mm `no_interference` failed too.
- `reviewing-a-design/objections`: **holds**. The objections are listed in Design. The tote's life is walked in the docstring: made, put together, used, taken apart. The reaches shown on the model are:
  - the dowel through both holes (`tool_tote-iso-section-xz.png`);
  - the bottom sliding into the grooves (`bbox` of each `groove_*_meeting` cut);
  - the screws' straight path through the lips (`bbox(tool_tote.left.nails)` and `bbox(tool_tote.front.pilot_l)`).

## Measurements

- **Length, about 500mm:** `aicad measure parts/tool_tote.py "bbox(tool_tote)" --root <project>` gives size 500 x 220 x 240mm, x from -250 to 250. Matches.
- **Handle along the middle:** `"bbox(tool_tote.handle)"` gives size 500 x 32 x 32mm, centred at y=0, z=195. Matches.
- **Side:** `"bbox(tool_tote.left)"` gives 500 x 18 x 130mm.
- **End panel:** `"bbox(tool_tote.front)"` gives 18 x 202 x 240mm.
- **Bottom:** `"bbox(tool_tote.bottom)"` gives 476 x 194 x 12mm, z from 12 to 24.
- **Interior:**
  - `"distance(tool_tote.front.inside, tool_tote.back.inside)"` = 464mm.
  - `"distance(tool_tote.left.inside, tool_tote.right.inside)"` = 184mm.
- **Handle hole:** `"tool_tote.front.hole.side.diameter"` = 32.2mm.
- **Mass, empty:** `"mass(tool_tote)"` = 2846.07g, so a 10kg load is about 3.5 times the tote's own weight.
- **Handle clearance above the sides:** the dowel's `bbox` min z is 179mm and the sides' max z is 130mm, so 49mm.

## Friction

- Wanted: finger-jointed corners with tapered end panels that stand above the sides (the second plausible option). Had to write: only rebates, plus the refused finger file as evidence. Fix: let `wood.finger_joint` cut on the shared height and leave the taller board alone, or document that it needs both boards level.
- Wanted: a groove deeper than the board reaches, for swell. `wood.groove` cuts to the overlap plus clearance, and the clearance also loosens the faces. Had to write: a `Tool` and a `Cut` per side as a relief. Fix: a `depth=` or `floor_play=` on `wood.groove`, or say in the numbers that a solid bottom's swell needs this.
- Wanted: a hole in the face frame's centroid, as `aicad help frames` says. Had to write: found by measuring that a profile `Extrude`'s `start` and `end` frames sit at the sketch origin (z=0), while side faces use the centroid (the measured `start.center` is z=107.4mm but its frame origin is z=0). Fix: say in `help frames` which faces use the centroid, or make start and end faces consistent.
- Wanted: a vertical profile in a plane other than the part's origin plane. Had to write: a `Datum.frame(normal="+x")` for the sketch, plus a second datum on the far face because `Extrude(cut=True)` runs against n. The error message was good. Fix: add an upright-panel idiom to the features table (an end panel, a tombstone).
- Wanted: `gap()` between a screw-hole pattern and a face. Had to write: a second port on the hole wall (`self.nails.wall`). Fix: let `gap` read a pattern port's hole walls, or document it.
- Wanted: a hand-carried load on the handle itself. Had to write: the load on the end panels' holes, where the dowel pulls up. Fix: say in `mounting-and-bracing` how a human carry or lift is stated.
- Wanted: to multiply two lengths for areas and centroids. Had to write: plain `/ mm` numbers, then dropped the calculation when I found the frame-origin issue. Fix: area quantities, or a worked example in the docs.
- Wanted: the wood screw I needed in the catalog. Had to write: a custom `Bolt` with dummy `nut_af=0` and `nut_h=0` (required arguments). Fix: a wood screw in the catalog, or make the nut fields optional.
- Wanted: `-o corner=finger`-style options without a subclass. Had to write: subclass files that import `from parts.tool_tote import ...`. The docs cover this and it worked. Fix: none, but the plain-attribute rule is surprising at first.
- Wanted: `making-joints` guidance for a hand-tool maker, and for tote-like objects. Had to write: judgement in the docstring. Fix: say how a groove is made with a saw, and add a tote or handle example to the skill.
- Wanted: `mounting-and-bracing` listed only where it applies. Had to write: answers marked not applicable to 7 of its 8 items, because it is listed whenever any load is stated on a hole. Fix: list it only for brackets, hooks and wall fixings.
- Wanted: the `compare` sheet to say what the lints are. Had to write: read `unused-port ×6` for the ends-over option from the table. This is cosmetic.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/tool_tote-1/project/out/tool_tote-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/tool_tote-1/project/out/tool_tote-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/tool_tote-1/project/out/tool_tote-top.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/tool_tote-1/project/out/tool_tote-iso-section-xz.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/tool_tote-1/project/out/tool_tote-iso-section-yz.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/tool_tote-1/project/out/tool_tote-iso-section-yz-241mm.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/tool_tote-1/project/out/tool_tote-iso-section-xy-45mm.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/tool_tote-1/project/out/compare/compare.png`