# Raspberry Pi 4 case (session pi_case-1): fdm, PETG

## Result

- **Builds:** yes. `aicad build parts/pi_case.py` gives `ok — 32 checks passed`, with no warning, no `deprecated` and no `unused-allow`. `aicad test` gives `ok — 2 parts passed`.
- **Checks passing:** 32/32 on the main part. They cover:
  - `no_interference` for the pcb and the lid against the case, and the lid against the pcb and each of the 7 plugs;
  - the lid lip's 0.2 to 0.3mm `gap()`;
  - four board-edge `gap()` checks of 0.5mm or more;
  - three `gap()` checks that the web mouths are within about 1mm;
  - four counterbore-reach checks (USB-C, two micro-HDMI, SD);
  - three roof apex checks;
  - the screw engagement check and the vent free-area check;
  - `min_wall` on the case and the lid;
  - the blind insert hole, boss size and post wall checks.
- **Warnings:** none in the final build. During the work, flat-roofed openings raised `potential-overhang` warnings, and I could not allow them narrowly (see Friction). I removed the cause instead: every opening now has a full 45deg point.
- **Edit->build cycles:** about 24. The failures, and how I found each fix:
  - `unit-mismatch`, mixing floats and Lengths: the error message.
  - `duplicate-name`, a port and a feature both called `usbc`: the error message.
  - Flat-roof `potential-overhang` warnings on the stack and Ethernet cuts:
    - `allow` on the Cut, on its `cut_by`, and on the plug each gave `unused-allow`.
    - I switched to counterbored plugs with full points and raised the case to 33.5mm.
  - `no_interference` overlap of 0.384mm³ with the right-wall pockets at +0.6mm clearance: I put a `meeting()` probe in a scratch file. Pockets sized at +1.0mm pass.
  - `no-effect` on the Shell: the Chamfer was placed before it.
  - A format error on a Quantity and a "cannot multiply lengths" error: error messages.
  - `gap()` refusing a Datum port.
  - A `gap` of 1.3mm against a 1.2mm limit: the nearest point is the opening's rim.
  - The lid's screw holes mirrored: I measured `lid.screws[i].center` against the posts.
  - The option's lid offset by the rim face's centroid: I used a `meeting()` bbox and a section render.
  - A 1mm standoff-root fillet failing with `not a valid solid`: the left standoffs stood 0.25mm from the wall, so I widened the front gap to 1.5mm.
- **Skills the final build lists:** designing-an-object, designing-for-fdm, fitting-parts, housing-electronics. mounting-and-bracing appeared in some intermediate builds and not in the final one.
- **Matches the conventional design:** partially.
  - The pieces are conventional: a printed tub, a lip lid, the Pi on four standoffs with heat-set inserts, passive vents, and every port reached by a plug-envelope opening.
  - Two things depart from it:
    - Lid screws sit at the Pi's own mounting holes (hold-down posts), not in corner bosses. The language can express corner bosses (modelled as option B). The sockets fill three sides, so only two bosses would fit.
    - The case is 33.5mm tall, which is more than a commercial Pi case. The guidance asks for full 45deg points, and the roofs of the 16mm USB stack and the Ethernet jack force that height. That is a guidance trade-off.
  - The Pi's coordinates, the micro-HDMI, USB-A, RJ45 and microSD plug envelopes, and the board outline are my own from memory. The catalog has only `USB_C` (author and guidance: no Pi or connector data to cite).

## Design

**Pieces**
- **Case** (`parts/pi_case.py` `Case`): PETG, a Shell tub printed floor down. It has four 7mm standoffs with M2.5 heat-set inserts, thinned web pockets round the three right-wall sockets, back-wall intake slots, and 0.4mm bed chamfers. It joins the board by the standoff hole pattern (`joint(case.board, pcb.mount)`) and the lid by a rim Datum (`joint(case.rim, lid.seat)`).
- **Lid** (`Lid`): PETG, printed plate down. It has a 1.6mm lip 0.3mm inside the wall, four 6mm posts that stop 0.3mm above the board at its holes, M2.5 clearance holes through the plate and posts, and 12 exhaust slots over the SoC.
- **Raspberry Pi 4 board** (`parts/pi_board.py` `PiBoard`): FR4, `process = "none"`, bought in. Its board, own 2.7mm holes, socket and header envelopes and the SoC box are modelled. Ports are the hole pattern (`hardware=M2_5`), the seven socket mouths as `Datum.frame` ports with `hardware=` Connectors, socket face ports, and the board edge ports.
- **Seven Plug tools:** USB-C, two micro-HDMI, two USB-A stacks, RJ45 and the microSD finger access. Each is jointed on its board port and cut from the case (`Cut(self.case, by=plug)`).
- **Bought in, named only:** 4 x M2.5 inserts, 4 x M2.5 x 32 screws (a 35mm cut to length), the Pi and its cables.

**How the ports are reached**
- The USB-A stacks and the Ethernet jack stand 2mm out of the board's end. The case wall is pocketed from inside to a 1.2mm web, so the mouths sit 1.2mm from the outside.
- The USB-C and micro-HDMI sockets are flush with the board's long edge, 1.5mm from the wall. Their plugs' counterbores run from outside down to the mouth.
- The microSD socket is under the board at the other end, with a 13.6mm-wide, 3.2mm-deep finger counterbore.

**Options**
- **A (chosen):** lid posts on the board's own holes. One set of screws holds the lid and the board, in 91.4 x 64.5 x 35.5mm and 94.3g, with 32/32 checks.
- **B, corner-boss lid** (`options/pi_case_bosses.py`, kept out of `parts/`): `aicad compare parts/pi_case.py --option "bosses options/pi_case_bosses.py"` gives 96.7 x 64.5 x 35.5mm, 96.4g and 31/31 checks.
  - It needs a 6.5mm gap round the board's SD end to clear the board's corners.
  - Only two bosses (SD end) fit, so it has two screws instead of four.
  - The SD mouth sits 8.5mm behind the outside (measured) instead of 3.2mm.
  - So A is smaller, lighter, has four screws, and keeps the card within reach.
- **C, snap lid:** not modelled; the user asked for a screwdriver.
- **D, split shell at board height:** not modelled; every opening would straddle the seam.

**Departures from a skill's convention**
- The lid is not held by corner bosses (see option B).
- The mouths of the USB stacks and the Ethernet jack are checked at 1.3mm, not 1.2mm. The nearest wall material is the opening's rim at a corner, so the `gap()` check has +0.1mm of slack.
- Weights, heights and clearances are mine and marked assumed in the docstring. The SD card's push-push travel is not modelled.
- No fan, feet, GPIO/audio/LED access or camera/display openings (assumed, not asked for).

## Check items

**designing-an-object**
- `designing-an-object/intake`: **holds**. The docstring of `parts/pi_case.py` records purpose, what it carries, what must reach outside, cooling, opening, plain or fancy, process and material, board facts and shelf use, each marked given or assumed.
- `designing-an-object/options`: **holds**. Options A to D are in the docstring. A and B are both modelled, and the why cites `aicad compare` (sizes 91.4 vs 96.7mm wide, mass 94.3 vs 96.4g, checks 32 vs 31, SD mouth 3.2 vs 8.5mm).
- `designing-an-object/pieces`: **holds**. `aicad inspect parts/pi_case.py` shows `pcb` as process none, FR4 (own), and `case` and `lid` as fdm, petg. The `PiCase` Assembly places them. The plugs are Tools.
- `designing-an-object/loads`: **holds**. `aicad inspect parts/pi_case.py pi_case.case.seat` shows `-> pi_case.case.standoffs.top load -z (down)`.
  - The hole-pattern port takes no load, and the build has no `load-unstated` or `load-unsupported` warning.
  - The lid's seat is a closure (a Datum) and states none.
  - I moved the board's weight to the standoff tops because a board-underside port raised `port-obstructed` (the SD socket stands on 3% of it).
- `designing-an-object/skills-answered`: **holds**. Every item of the four skills is answered below.
- `designing-an-object/checks-pass`: **holds**. `aicad build parts/pi_case.py` gives `ok — 32 checks passed`, no warnings, no allow(); `aicad test` passes.
- `designing-an-object/measured`: **holds**. The user gave no numbers, only things to reach. Each was measured (see Measurements): the six mouths and the SD mouth, the plug bboxes, and the lid lip gap.
- `designing-an-object/explained`: **holds**. See Design (departures).

**designing-for-fdm**
- `designing-for-fdm/orientation`: **holds**. The docstring says the case prints floor down, the lid plate down with lip and posts up. Both are modelled that way up (`bbox(pi_case.case)` min z = 0; the lid is jointed turned over).
- `designing-for-fdm/layers`: **holds**. No part bends, hooks or clamps. `aicad build` shows no `load-across-layers`. The only load is the board's few grams along the layers.
- `designing-for-fdm/bed-face`: **holds**. The case's bottom face is one flat 91.4 x 64.5mm rectangle, `bbox(pi_case.case)` min z = 0, and nothing reaches below it (render `out/pi_case-bottom.png`). The lid's plate bottom is flat, with only the vent slots cut through it.
- `designing-for-fdm/overhangs`: **holds**. No `potential-overhang` warning and no allow(). Every opening and recess has a full 45deg point.
- `designing-for-fdm/round-tops`: **holds**. The connector openings and the vents are pointed (`pointed(...)`, `Plug(point=...)`). The insert holes are blind vertical holes. See `out/pi_case-front-section-yz-44.6mm.png` and `out/pi_case-right-section-yz-44.6mm.png` for the pointed openings.
- `designing-for-fdm/bridges`: **not applicable**. There is no flat roof: every opening is a full point, the lid slots are vertical holes through a flat plate, and the build has no `potential-overhang`.
- `designing-for-fdm/walls`: **holds**. `min_wall` passes on case and lid. The wall is 2mm, the web 1.2mm (measured `distance(pcb.usb2, case.body.right)` = 1.2mm), the lip wall 1.6mm and the post wall 1.25mm. There is no `thin-wall` warning.
- `designing-for-fdm/hollow`: **not applicable**. The case's floor is a wall like the others (Shell, housing-electronics).
- `designing-for-fdm/corners`: **holds**. `Fillet(1mm, edges_between=(floor, standoffs.side))` is on every standoff root, built. It forced `gap_front` to 1.5mm.
- `designing-for-fdm/flex`: **not applicable**. There is no flexing feature.
- `designing-for-fdm/bed-chamfer`: **holds**. `Chamfer(0.4mm, edges_of=body.bottom)` on the case and `Chamfer(0.4mm, edges_of=plate.bottom)` on the lid.
- `designing-for-fdm/standard`: **not applicable**. The case and lid are made to no published standard. The Pi's holes and connector positions are the board's own numbers (assumed from the official drawing as I remember it; see Friction).

**fitting-parts**
- `fitting-parts/from-mating-part`: **holds**.
  - The openings are Plug envelopes.
  - The insert holes come from `insert_hole(M2_5_HEATSET)`.
  - The lid's screw holes come from `clearance(M2_5)`.
  - The board's own holes are the maker's 2.7mm.
  - The slots, pockets and posts are sized from the board.
- `fitting-parts/plug-envelope`: **holds**. 7 x `Cut(self.case, by=plug)`, with `bbox(pi_case.plug_usbc)` 13 x 26.65 x 13.6mm among others.
- `fitting-parts/reach`: **holds**. The build has no `opening-too-small` warning.
- `fitting-parts/bearing-seat`: **not applicable**. There is no bearing.
- `fitting-parts/insert-boss`: **holds**. The boss is 7mm for an M2.5 insert (3.5mm hole, 1.75mm wall), within the skill's 7 to 7.5mm. The check "the insert holes stay blind over a wall-thick floor" passes: 2mm floor + 5mm standoff, less the 5mm hole, leaves 2mm.
- `fitting-parts/press-stated`: **not applicable**. There is no press fit. The inserts are melted into insert_hole sizes.
- `fitting-parts/sliding-fit`:
  - **Lid lip:** `gap(lid.lip_front, case.inside_front, 0.2..0.3mm)` passes; `aicad measure parts/pi_case.py "distance(pi_case.lid.lip_front, pi_case.case.inside_front)"` = 0.3mm. The clearance is the `Lid.gap` param, and `no_interference(lid, case)` passes.
  - **Board in the case:** four `gap(pcb.edge_*, case.inside_*, at_least=0.5mm)` checks pass. The gaps are the params `gap_left`, `gap_front`, `gap_back` and the derived right gap, and `no_interference(pcb, case)` passes.

**housing-electronics**
- `housing-electronics/board-part`: **holds**. `PiBoard` has process "none", material "fr4", and `joint(self.case.board, self.pcb.mount, turn=0 * deg)`.
- `housing-electronics/standoffs`: **holds**.
  - Four 5mm standoffs sit on the 58 x 49mm pattern with blind inserts.
  - `aicad measure parts/pi_case.py "pi_case.case.inserts[0].bottom.center"` and the other three give (-39, -25.5), (-39, 23.5), (19, -25.5) and (19, 23.5), the pattern centred at (-10, -1).
  - The board's weight is on the standoff tops (`load="down"`, no load-unstated).
- `housing-electronics/connectors-declared`: **holds**. Seven board ports (`usbc, hdmi0, hdmi1, usb2, usb3, eth, sd`), each with hardware= a Connector (`USB_C`, `MICRO_HDMI`, `USB_A_STACK`, `RJ45`, `MICRO_SD`) as a `Datum.frame`, and a Plug jointed on each.
- `housing-electronics/connector-flush`: **holds**.
  - Right-wall mouths: `distance(pcb.usb2, case.body.right)` = 1.2mm; the same for `usb3` and `eth`. The `gap()` checks pass.
  - Flush edge sockets use a counterbore from outside to the mouth: `distance(pcb.usbc, case.body.front)` = 3.5mm (the same for `hdmi0` and `hdmi1`), and `distance(pcb.sd, case.body.left)` = 3.2mm. The counterbores are 6.65, 5.5, 5.5 and 15mm, and the "counterbore reaches the socket's mouth" checks pass.
  - No `opening-too-small` warning.
- `housing-electronics/board-clearance`: **holds**. The four `gap` checks are all 0.5mm or more (1.2, 1.5, 3.0 and 1.2mm), and `no_interference(pcb, case)` passes.
- `housing-electronics/lid`: **holds**.
  - The lip is 0.3mm clear, as a param and a `gap()`.
  - It is held by four screws through posts and the board's holes into the 7mm standoff bosses with inserts.
  - The check "an M2.5 x 32 screw engages the insert 3mm or more" passes (3.5mm).
  - The envelopes are the board's socket, header and SoC boxes, and `no_interference(lid, pcb)` and each `no_interference(lid, plug)` pass.
  - It departs from the skill in using posts at the board's holes instead of corner bosses; see Design.
- `housing-electronics/vents`: **holds**.
  - Intake: 20 pointed slots, 2mm wide on a 4mm pitch (2mm webs), in the back wall at z 3 to 11mm. The back-wall gap of 3mm keeps them clear of the board.
  - Exhaust: 12 slots, 2 x 30mm on a 4mm pitch, in the lid over the SoC.
  - The check "passive cooling: intake 3cm² and exhaust 6cm²" passes.
- `housing-electronics/walls`: **holds**. `min_wall` passes on the case and the lid, and there is no `thin-wall` warning. The 1.2mm web is the project's min_wall.

## Measurements

The user gave no numeric sizes; the two ways it was put to the test:

- **Every port reaches the outside with the case shut** (measured mouth to outer face):
  - `aicad measure parts/pi_case.py "distance(pi_case.pcb.usb2, pi_case.case.body.right)"` = 1.2mm. `usb3` and `eth` are also 1.2mm.
  - `"distance(pi_case.pcb.usbc, pi_case.case.body.front)"` = 3.5mm. `hdmi0` and `hdmi1` are also 3.5mm, each with its counterbore.
  - `"distance(pi_case.pcb.sd, pi_case.case.body.left)"` = 3.2mm, with its counterbore.
- **Openings** (plug envelope bboxes):
  - `"bbox(pi_case.plug_usbc)"` = size 13 x 26.65 x 13.6mm, top z 20.08.
  - `"bbox(pi_case.plug_usb2)"` = size 32 x 14.6 x 23.9mm, top z 31.8, under the rim at 33.5.
  - `"bbox(pi_case.plug_eth)"` = size 40 x 14.6 x 21.9mm, top z 29.75.
  - `"bbox(pi_case.plug_sd)"` = size 25 x 13.6 x 12.4mm, z 3.45 to 15.85.
- **Assembly:**
  - `"bbox(pi_case)"` = 91.4 x 64.5 x 35.5mm.
  - `"mass(pi_case.case)"` = 35.7g.
  - `"mass(pi_case.lid)"` = 17.3g.
- **Lid lip clearance:** `"distance(pi_case.lid.lip_front, pi_case.case.inside_front)"` = 0.3mm.
- **Cooling and shelf use:** these are given words, answered by the vent checks above (intake 20 slots, exhaust 12 slots). The case sits flat on its 91.4 x 64.5mm floor.

## Friction

- Wanted: the Pi 4 board and its micro-HDMI, USB-A, RJ45 and microSD connectors from the catalog. Had to write: my own `Connector(...)` figures from memory, and the board's outline and positions from memory. The `Connector` arguments were not documented; I found them from a `TypeError` message. Fix: put a `RASPBERRY_PI_4` board and the common connectors (micro-HDMI, USB-A, RJ45, microSD) in the catalog, and show the `Connector(...)` constructor in `aicad catalog connector`, as `aicad catalog bolt` does for `Bolt`.
- Wanted: `allow("potential-overhang", ...)` narrowly on one opening's flat roof (the bridges item). Had to write: avoid flat roofs entirely, with a 33.5mm case so every point is full.
  - The lint belongs to the case part, and the face is `pi_case.cut_eth.cut_by[plug_eth]`.
  - `allow` on the Cut, on `cut.cut_by("plug_eth")` and on the plug each gave `unused-allow`.
  - Only a whole-child `on=self.case` would suppress it, which the skill forbids.
  - Fix: let `allow(on=<a Cut's face or its cut_by>)` match diagnostics attributed to the target part, or say in `aicad help lints` how to narrow it.
- Wanted: a pointed roof on a Plug whose moulding is wider than its tip, without a counterbore. Had to write: counterbore plugs for the right wall too, which cut deeper than needed.
  - `point` is capped at the tip's half width plus clearance, and the roof of the wider box stays flat unless a counterbore is given. That is what the `potential-overhang` lint on the Cut shows.
  - Fix: document in the Plug and `housing-electronics` text that `counterbore` is what gives the full point, and what `point` does without it.
- Wanted: `gap(self.pcb.usb2, self.case.outside_right)` from the mouth Datum (the skill's connector-flush text suggests it). Had to write: a socket face port and a tolerance of +0.1mm.
  - `gap` refuses frame ports.
  - The face-to-face distance goes to the opening's rim at a corner (1.3mm), not to the plane 1.2mm away.
  - Fix: let `gap` accept a Datum or frame port, or have the skill say the face distance can exceed the mouth distance.
- Wanted: the lid's joint rule for hole positions. Had to write: two lists (`screws_at` unmirrored for holes on `plate.bottom`, a mirrored list for posts on `plate.top`).
  - The bottom face has u = -x, and the joint turns the lid over about y, so a `Holes(at=...)` on `plate.bottom` lands at the opposite x from a post on the top face. I found out from measures.
  - Fix: put a worked example of a lid with posts and holes in the `housing-electronics` skill, or a note in `aicad help frames`.
- Wanted: `rim` port on `cavity.rim` for any case with a boss at the rim. Had to write: `Datum.offset(self.origin, height)` as the rim port.
  - The rim face's centroid shifts when bosses reach the rim plane, so the lid joint was offset 2.3mm (option B only).
  - Fix: warn in the skill that a face port's frame is its centroid, or add a `rim` role that stays at the outline's centre.
- Wanted: lengths multiplied for areas in `checks()` (vent free area). Had to write: divide by `mm` and compute floats. Fix: the error "aicad has no area quantities yet" is clear, but a worked vent-area example would help.
- Wanted: a pocket 0.3mm each side round the stack bodies (13.7mm vs 13.1mm). Had to write: +1.0mm total.
  - At +0.6mm, `no_interference(pcb, case)` reported 0.384mm³ in the pocket zone, and the meeting's bbox was a thin strip, so I could not see the cause.
  - Fix: the `no_interference` message could name the features that overlap.
- Wanted: a 1mm fillet at the standoff roots with a standoff boss 0.25mm from the wall. Got: `fillet r=1mm failed: result is not a valid solid`. Had to write: a wider front gap (1.5mm). Fix: the message could say it runs into a neighbouring wall.
- Wanted: screw length against insert depth guidance. Had to write: an assumed M2.5 x 32, and a check that it engages the insert 3mm or more and stays above the hole's floor. The case height fixed the screw length, and the skill's `insert_hole` + 1mm gives only 5mm of depth. Fix: the fitting-parts skill could say how to size a screw to the insert and span.
- Wanted: `aicad measure` of `pi_case.case.inserts[0].center`. Got `not-measurable`; had to write `inserts[0].bottom.center`. Fix: allow `.center` on a pattern instance.
- Wanted: a board edge or underside port carrying the load. Got: `port-obstructed` when a part stands on 3% of its face (the SD socket). Had to write: the load on the case's standoff tops instead. The `housing-electronics` skill offers both, but the board-underside default breaks for any board with an underside socket.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/pi_case-1/project/out/pi_case-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/pi_case-1/project/out/pi_case-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/pi_case-1/project/out/pi_case-top.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/pi_case-1/project/out/pi_case-bottom.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/pi_case-1/project/out/pi_case-from+x-y+z.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/pi_case-1/project/out/pi_case-from-x+y+z.png`
- Sections:
  - SD opening and the lid: `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/pi_case-1/project/out/pi_case-front-section-xz-m0.75mm.png`
  - Front wall counterbores (USB-C and micro-HDMI): `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/pi_case-1/project/out/pi_case-front-section-xz-m32mm.png`
  - Right-wall stack and Ethernet openings: `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/pi_case-1/project/out/pi_case-right-section-yz-44.6mm.png`
  - Posts, board holes and inserts: `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/pi_case-1/project/out/pi_case-right-section-yz-m39mm.png`
  - Plan through the board and standoffs: `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/pi_case-1/project/out/pi_case-top-section-xy-20mm.png`
  - Plan through the lid's lip: `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/pi_case-1/project/out/pi_case-top-section-xy-32mm.png`
- Option comparison: `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/pi_case-1/project/out/compare/compare.png`

Project files: `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/pi_case-1/project/project.toml`, `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/pi_case-1/project/.gitignore`, `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/pi_case-1/project/parts/pi_case.py`, `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/pi_case-1/project/parts/pi_board.py`, `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/pi_case-1/project/options/pi_case_bosses.py`.