# Raspberry Pi 4 case (session pi_case-2): FDM, PETG

## Result

- **Builds:** yes
- **Checks passing:** 28/28 (no_interference of board/case, lid/case, lid/board and lid with each of 6 plugs; 6 socket mouths within the 1.2mm web; board 0.5mm from every wall; lid bosses clear the board and standoffs; 2mm wall round every insert; lip depth clears the tallest socket; 4 lip gaps 0.2 to 0.3mm; min_wall; insert holes blind; card window spans the card and has a floor under its sill; card window a finger wider than the card). `aicad test` passes (1 part, 28 checks).
- **Warnings:** one, `load-across-layers` on `pi_case.case.foot` (the shelf's `load="up"` on the case's floor, which is the bed face). It is allowed narrowly, `self.allow("load-across-layers", on=self.foot, reason=...)`: the shelf pushes the floor up into its own layers (compression, a column standing on the bed), it does not pull layers apart. No `deprecated` diagnostic. No other lint fires.
- **Edit->build cycles:** 11, after a first build that failed.
  1. A socket box split `board.top`, giving `reference-cardinality` on the second box. The error text suggested a datum, and I placed the boxes on a `Datum.offset`.
  2. The card's box did not touch the body (`invalid-solid`), because I had given it a `lift`. I removed the lift.
  3. `port-obstructed` on the board's underside port, because the hanging card stands on the underside. I stated the board's weight on the case's standoff tops, `load="down"`, which the skill allows.
  4. The first full assembly build failed with `reference-cardinality` on the `mount` port: the pattern centre lies under the components box.
  5. `Holes(...).through(datum)` was refused with `bad-feature-args`. I drilled the holes from the underside instead, which the sockets do not split (u is -x there).
  6. The lid sat 3.8mm off. The rim face's centroid is lopsided with three bosses, which `no_interference` and the lip `gap`s caught. A counterbored screw head also drew `potential-overhang`. I seated the lid on a `Datum.offset(origin, H)` and switched to 45deg countersinks.
  7. Added the `foot` port, which raised the `load-across-layers` misfire. I also added 1mm fillets at the standoff roots.
  8. Allowed the misfire, and added the socket gap checks and the board, boss and lip checks.
  9. Rewrote the docstring.
  10. Made the card-window check non-trivial.
  11. Declared `process` and `material` on Case and Lid.

  Most fixes came from reading the diagnostic text; the lid offset came from `aicad measure` of bbox(lid). The option file `options/pi_case_pointed.py` built first time.
- **Skills the final build lists:** designing-an-object, designing-for-fdm, fitting-parts, housing-electronics, mounting-and-bracing
- **Matches the conventional design:** partially.
  - The lid has three screws, not four (the guidance). Sockets stand on two adjacent edges, the front and the right, so there is no room for a fourth corner boss. `housing-electronics` covers one socket edge only; I used bosses at left-front, left-back and right-back, with the lip alone locating the fourth corner.
  - The catalog has no micro-HDMI, USB-A, RJ45 or Pi board (the guidance), so I wrote three `Connector`s and the board from memory of the Pi 4 drawing. Those dimensions are marked assumed in the docstring.
  - Everything else follows the conventional structure: board on 5mm standoffs with M2.5 heat-set inserts, plug-cut openings through 1.2mm webs, a pointed microSD finger window, pointed vents, a lipped lid on screws.

## Design

The pieces:
- **`pi_case.pcb`** (PiBoard): fr4, process none, bought in. It joins the case by its 58 x 49mm hole pattern, `joint(case.board, pcb.mount, turn=0deg)`, with the front sockets at -y and the Ethernet/USB edge at +x.
- **`pi_case.case`** (Case): PETG, FDM, open side up.
  - Floor on the bed, 0.5mm bed chamfer.
  - 2mm walls.
  - Four 5mm standoffs with 1mm root fillets and M2.5 heat-set inserts.
  - Three 7.5mm bosses with inserts, up to the rim.
  - A pocket in the wall behind each socket, leaving a 1.2mm web.
  - A card window in the left wall.
  - 18 pointed 2mm vent slots in the back wall.
- **`pi_case.lid`** (Lid): PETG, FDM, printed outside face down.
  - 3mm plate with a 0.5mm bed chamfer.
  - A 3mm-deep, 1.6mm-wall lip 0.3mm inside the wall, notched round the bosses.
  - Three 45deg countersunk M2.5 clearance holes.
  - 7 vent slots, 34 x 2mm, over the processor.
  - It seats on the case's rim datum.
- **`pi_case.plug_*`** (six Plug tools): USB-C from the catalog, 2 micro-HDMI, RJ45, and one slot for each USB stack (a USB_A_PAIR connector, two stacked plugs). Each is jointed on its socket's port and cut from the case with `Cut(self.case, by=plug)`.

Options considered:
- **Lid retention.** A screwed lid is chosen, because the user said screwdriver. Snaps (B) and long posts down to the standoffs (C) are rejected on the user's words and are not modelled.
- **Socket pockets.** Two structures are modelled and compared:
  - D (chosen): pockets run from just under the socket up through the rim, so they need no roof.
  - E: pointed pockets, in `options/pi_case_pointed.py`, kept out of `parts/`.
  - `aicad compare parts/pi_case.py --option "pointed options/pi_case_pointed.py"` gives:

    | option | size (mm) | mass | checks |
    |---|---|---|---|
    | D | 97.95 x 67.95 x 33.45 | 152.161g | 28/28 |
    | E | 97.95 x 67.95 x 33.45 | 152.915g | 28/28 |

    There are no differences in parts, params or joints.
  - D is chosen because E's USB-stack pockets (apex 31.5mm) would cross the 30.45mm rim and leave a 2.2mm sliver notch.

Departures from a skill's convention, and why:
- **Rim height.** The rim is 30.45mm, set by the 45deg point on the USB stack slot (apex 28.95mm plus 1.5mm margin). The case is taller than the sensor-box example for that reason.
- **Web pockets, not a counterbore.** The sockets overhang the board edge (assumed 2mm front, 3mm right), so I used the skill's thin-web recipe with a pocket per socket, not `counterbore`. The front gap is 1.2mm and the right gap 2.2mm, derived from the overhang.
- **Load on the standoff tops.** The board's weight is stated on the case's standoff tops, `load="down"`, not on the board's underside. The card hangs under the board and made the underside port obstructed.
- **Countersinks, not counterbores.** The lid screws are countersunk at 45deg. The skill suggests a counterbore, but its 4.9mm floor drew `potential-overhang` printing outside-down.
- **Audio jack.** It is not requested, so the wall stays closed behind it (a pocket only).
- **Modelled as envelopes.** The microSD card is a box; the plugs for the USB pair and for RJ45 are envelopes.
- **Not modelled.** Heat, cable strain, and screw threads; these are in the docstring.

## Check items

- `designing-an-object/intake`: **holds**. The docstring's Intake block marks every line given or assumed, plus a board-dimension paragraph and a bill of materials (`parts/pi_case.py`, top).
- `designing-an-object/options`: **holds**. The docstring lists A to E with reasons. D vs E is modelled and cited from `aicad compare` (above). The lid options B and C are rejected on the user's words and not modelled.
- `designing-an-object/pieces`: **holds**. `aicad inspect parts/pi_case.py` shows PiBoard (process none (own), fr4), Case and Lid (fdm (own), petg (own)) and the `PiCase` Assembly. The six Plugs are Tools.
- `designing-an-object/loads`: **holds**. `inspect` shows `case.standoff_tops -> standoffs.top  load -z (down)` and `case.foot -> body.bottom  load +z (up)`. There is no load-unstated and no load-unsupported. The only load warning is the allowed `load-across-layers` misfire on the bed face. The lid seat is a closure and needs no load.
- `designing-an-object/skills-answered`: **holds**. This section.
- `designing-an-object/checks-pass`: **holds**. Build ok, 28/28, one warning allowed narrowly on the `foot` port with a reason. `aicad test` passes.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. See Design.
- `designing-for-fdm/orientation`: **holds**. The docstring's printing paragraph: the case floor on the bed, the lid outside face down, both flat and unsupported. Both are modelled that way up, with the project's default +z print direction.
- `designing-for-fdm/layers`: **holds**. Nothing bends, hooks or clamps. The load is the Pi's weight down through the standoffs and the case's weight on the shelf, along the layers. The one `load-across-layers` warning is a misfire on the bed face and is allowed with its reason.
- `designing-for-fdm/bed-face`: **holds**. `out/pi_case.case-bottom.png` shows a flat 97.95 x 67.95mm bottom. `bbox(pi_case.case)` has min z = 0mm, so nothing reaches below it. The lid's plate bottom is flat (`out/pi_case.lid-top.png`).
- `designing-for-fdm/overhangs`: **holds**. No `potential-overhang` warning, and no allow for it. The countersinks are 45deg cones.
- `designing-for-fdm/round-tops`: **holds**. The insert holes and screw holes are 3.5mm or 3.2mm and vertical. Every wall opening is pointed: the six plug windows (points 3.2 to 6.3mm), the card window (`pointed(14, 5)`), and the vents (`pointed(2, 8)`). Evidence: `out/pi_case-right.png`, `out/pi_case-front.png`, `out/pi_case-left.png`.
- `designing-for-fdm/bridges`: **not applicable**. There is no flat roof. The pockets run to the rim, every opening is pointed, and the lip pocket is open upward.
- `designing-for-fdm/walls`: **holds**. The `min_wall` check passes and there is no `thin-wall` warning. Walls are 2mm; the webs in front of the sockets are 1.2mm, which is `min_wall`, three perimeters. The insert walls are 2mm. `out/pi_case-top-section-xy-12mm.png` shows them.
- `designing-for-fdm/hollow`: **not applicable**. The case's floor is a wall like the others (a Shell, per housing-electronics).
- `designing-for-fdm/corners`: **holds**, partly. The standoff roots, where the board's screws pull, have a 1mm fillet (`self.standoff_roots`). The lid bosses merge into the corner walls and are not filleted. They carry only the clamp of three small lid screws, not a load path.
- `designing-for-fdm/flex`: **not applicable**. There are no snaps, clips or flexing features.
- `designing-for-fdm/bed-chamfer`: **holds**. `Chamfer(0.5mm, edges_of=...)` is on the case's bottom face (`self.bed`) and the lid's outside face (`self.bed`). The bottom view shows the bevel.
- `designing-for-fdm/standard`: **not applicable**. No published standard is made; the Pi's drawing sizes are named constants (assumed).
- `fitting-parts/from-mating-part`: **holds**. The six openings are cut by Plugs. The inserts use `insert_hole(M2_5_HEATSET)`, and the lid holes use `clearance(M2_5)`. The Pi's own holes are the bought-in board's 2.7mm. The card window is sized from CARD_W plus a 3mm finger, and the vents are 2mm typical slots; neither is a mating hole.
- `fitting-parts/plug-envelope`: **holds**. `open_usbc`, `open_hdmi0`, `open_hdmi1`, `open_eth`, `open_usb3` and `open_usb2` are `Cut(self.case, by=plug_*)`. For example, `bbox(pi_case.case.cut_by[plug_usb3])` size is 1.2 x 12.6 x 19.2mm.
- `fitting-parts/reach`: **holds**. There is no `opening-too-small` warning.
- `fitting-parts/bearing-seat`: **not applicable**. There are no bearings.
- `fitting-parts/insert-boss`: **holds**. Bosses and standoffs are 7.5mm round a 3.5mm hole, so 2.0mm of wall (check "about 2mm of wall round each M2.5 insert's hole"). Holes are 5mm deep (4mm insert plus 1mm), blind over the 2mm floor (check "the board insert holes stay blind over the floor").
- `fitting-parts/press-stated`: **not applicable**. There are no press fits.
- `fitting-parts/sliding-fit`: **holds**. The lid lip clearance is the param `gap` = 0.3mm. Four gap() checks pass, e.g. `distance(pi_case.lid.lip_front, pi_case.case.inside_front)` = 0.3mm. no_interference(lid, case) and (pcb, case) pass. The board has 1.2mm, 2.2mm and 6.75mm of room round it, and a check states at least 0.5mm.
- `housing-electronics/board-part`: **holds**. PiBoard is process none, fr4, jointed by `joint(self.case.board, self.pcb.mount, turn=0 * deg)`.
- `housing-electronics/standoffs`: **holds**. Four 5mm standoffs on the pattern with blind M2.5 inserts. `bbox(pcb.holes[i])` and `bbox(case.board_inserts[i])` have identical centres: (-36.725, -27.275), (-36.725, 21.725), (21.275, -27.275), (21.275, 21.725). The weight is stated on the standoff tops, `load="down"`, with no load-unstated warning.
- `housing-electronics/connectors-declared`: **holds**. Ports usbc, hdmi0, hdmi1, eth, usb3 and usb2 are each a `Datum.frame` mouth with its Connector as hardware, and each has a Plug jointed on it. The audio jack has no opening, since the user did not ask for one.
- `housing-electronics/connector-flush`: **holds**. `distance(pi_case.pcb.usbc_face, pi_case.case.outside_front)` = 1.2mm. hdmi0, hdmi1, eth, usb3 and usb2 are also each 1.2mm (a web at min_wall), and six `gap()` checks pass. No `opening-too-small`.
- `housing-electronics/board-clearance`: **holds**. The check "the board is 0.5mm or more from every inner wall" passes, and `no_interference(pcb, case)` passes.
- `housing-electronics/lid`: **holds**, with a caveat. The lip is 0.3mm clear (param plus four gap()s). The screws go into inserts in 7.5mm bosses (M2.5: 7 to 7.5mm). The `no_interference` checks of lid with pcb envelope and with all six plugs pass. The caveat is three bosses, not four.
- `housing-electronics/vents`: **holds**. 18 pointed 2mm slots on 4mm pitch (2mm webs) in the back wall: `bbox(pi_case.case.vents[0])` is 2 x 2 x 9mm at z 10 to 19, above the board top (8.4mm) and 6.75mm beyond its edge. 7 lid slots, 34 x 2mm, over the processor. About 780mm2 in total.
- `housing-electronics/walls`: **holds**. `min_wall` passes, there is no `thin-wall`, walls are 2mm, and the web departure is stated.
- `mounting-and-bracing/load-stated`: **holds**. standoff_tops `load="down"` and foot `load="up"` (inspect), with no load-unsupported.
- `mounting-and-bracing/arm-under-shelf`: **not applicable**. There is no bracket or hook.
- `mounting-and-bracing/brace-below`: **not applicable**. There is no bracket.
- `mounting-and-bracing/arm-length`: **not applicable**. There is no shelf bracket.
- `mounting-and-bracing/wall-fixing`: **not applicable**. It is not wall-mounted.
- `mounting-and-bracing/shelf-fixing`: **not applicable**. It is not a shelf bracket.
- `mounting-and-bracing/hanging`: **not applicable**. It is not a hung cabinet or rack.
- `mounting-and-bracing/print-orientation`: **not applicable**. It is not a bracket or hook. The only load-across-layers warning is the allowed foot misfire.

## Measurements

The user gave no numeric sizes. Their requirements are openings and cooling, measured as follows (project root omitted for brevity).
- Overall size: `aicad measure parts/pi_case.py "bbox(pi_case)"` = 97.95 x 67.95 x 33.45mm. The case is 30.45mm tall and the lid 6mm (3mm plate plus 3mm lip).
- USB-C power: `"bbox(pi_case.case.cut_by[plug_usbc])"` = 8.85 x 1.2 x 7.425mm through the web, and `"distance(pi_case.pcb.usbc_face, pi_case.case.outside_front)"` = 1.2mm.
- Micro-HDMI 0 and 1: `"bbox(pi_case.case.cut_by[plug_hdmi0])"` and `"bbox(pi_case.case.cut_by[plug_hdmi1])"` = 6.43 x 1.2 x 6.015mm each, with mouths 1.2mm from outside. Centres are 13.5mm apart on the board.
- Network: `"bbox(pi_case.case.cut_by[plug_eth])"` = 1.2 x 12.3 x 14.85mm, mouth 1.2mm (`distance(pi_case.pcb.eth_face, pi_case.case.outside_right)`).
- The four USB-A ports: `"bbox(pi_case.case.cut_by[plug_usb3])"` and `"...[plug_usb2]"` = 1.2 x 12.6 x 19.2mm each, one slot per stack of two ports, mouths 1.2mm.
- microSD out without opening: `"bbox(pi_case.case.card_window)"` = 2 x 14 x 12mm through the left wall, centred on the card's y. `"bbox(pi_case.pcb.card)"` = 15 x 11 x 1mm, with its end 4.25mm clear of the inner wall.
- Cool: `"bbox(pi_case.case.vents[0])"` = 2 x 2 x 9mm (18 in the back wall); `"bbox(pi_case.lid.vents[0])"` = 34 x 2 x 3mm (7 in the lid). That is about 780mm2 of opening.
- Opens with a screwdriver: 3 x M2.5 screws. `bbox(pi_case.lid.screws[i])` centres (44.725, 29.725), (-44.725, -29.725), (-44.725, 29.725) equal `bbox(pi_case.case.lid_inserts[i])` centres.
- Lip clearance: `distance(pi_case.lid.lip_front, pi_case.case.inside_front)` = 0.3mm. The back, left and right gaps are also 0.3mm.
- Mass: `"mass(pi_case)"` = 152.161g, including the board (case about 40g, lid about 25g).

## Friction

- Wanted: a micro-HDMI, USB-A, RJ45 or microSD connector, or the Pi board, from the catalog. Had to write: three `Connector(name=..., socket_w=..., tip_w=..., ...)` from typical plug sizes. `aicad catalog connector` printed only USB_C, with no "your own:" constructor line as `bolt` and `insert` have. I guessed the field names from USB_C's printout, and `from aicad import Connector` worked. Fix: print the constructor like `catalog bolt`, and note in `housing-electronics` that a board with several connectors needs custom ones.
- Wanted: `Holes(...).through(self.top)` on a datum, so the board's mount port survives sockets splitting its top face. Had to write: holes through `board.bottom` with the pattern's x mirrored. The `reference-cardinality` error says "anchor it on a datum" and `Holes.through` refuses a datum (`bad-feature-args`). Fix: let `Holes.through` take a datum, or the error name the other face.
- Wanted: `joint(case.rim, lid.seat)` to centre the lid. Had to write: a `Datum.offset(self.origin, H)` rim port on the case. With three bosses the rim face's centroid shifted the lid (-3.8, +2.5)mm. Only `no_interference` and the lip `gap`s caught it, silently. The skill's example has four symmetric bosses and hides this. Fix: say in `housing-electronics` to seat the lid on a datum at the origin, or lint a joint whose offset exceeds the face's inset.
- Wanted: `load="up"` on the case's floor (the case rests on a shelf, per `designing-an-object` and `mounting-and-bracing`) with no warning. Had to write: `allow("load-across-layers", on=foot, ...)`. The lint reads +z within 45deg of the print direction as a pull, though the face is the bed face and the push is compressive. The port also pulls the `mounting-and-bracing` skill (8 bracket items) into the build. Fix: exempt a load on a face at the bed (the bed face's own load), or state the right sign.
- Wanted: a counterbored screw head on the lid, as `housing-electronics` recommends (a 4.9mm counterbore, under the 5mm round-top exemption). Had to write: a 45deg countersink, because `potential-overhang` fired ("heads.bottom overhangs 90deg") for the counterbore floor. Fix: the skill should say a counterbore printed outside-down is a bridge and recommend a countersink, or the lint should apply its round exemption to counterbore floors.
- Wanted: guidance for a roof on a tall stacked connector slot (two USB-A ports, 15.6mm tall). Had to write: a made-up `USB_A_PAIR` Connector, tip 12 x 12.3mm, so the full 45deg point reaches 28.95mm. That sets the case height (30.45mm). Fix: a note in `housing-electronics` on stacked connectors and on the rim height they set.
- Wanted: lid-boss guidance when sockets stand on two adjacent edges. Had to write: three bosses (the corners with room), the fourth corner located by the lip. `housing-electronics` covers only a socket on one short edge. Fix: say what to do for two connector edges.
- Wanted: to measure a `Holes` instance's centre, as `housing-electronics` decisions.md suggests (`distance(case.lid.screws[0].center, ...)`). Had to write: `bbox(pcb.holes[i])`, because `.center` on `pcb.holes[0]` returns not-measurable. Fix: update decisions.md, or accept `.center` on an instance.
- Wanted: a face port on the board's underside for its weight, as the skill's first option. Had to write: the load on the case's standoff tops, because `port-obstructed` fired (the card stands on the underside). Fix: mention in `housing-electronics` that a feature under the board makes the standoff-top option the right one.
- Note for the controller, not aicad friction: early on I wrote four help-text dumps (`features.txt`, `frames.txt`, `lints.txt`, `help.txt`) into the shared scratchpad `/private/tmp/claude-501/-Users-danibytes-workspace-aicad/9c0442dc-8c93-48bf-96e4-792b49a1e536/scratchpad/`. They overwrote same-named files there. I also wrote and deleted one stray `/tmp/x`. I changed nothing else outside my session directory.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/pi_case-2/project/out/pi_case-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/pi_case-2/project/out/pi_case-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/pi_case-2/project/out/pi_case-right.png` (Ethernet and both USB stack windows)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/pi_case-2/project/out/pi_case-left.png` (microSD window)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/pi_case-2/project/out/pi_case-from+x-y+z.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/pi_case-2/project/out/pi_case-from-x+y+z.png` (back-wall vents, lid vents)
- Sections through the openings:
  - USB-C: `pi_case-right-section-yz-m29.025mm.png`
  - micro-HDMI 0: `pi_case-right-section-yz-m14.225mm.png`
  - micro-HDMI 1: `pi_case-right-section-yz-m0.725mm.png`
  - Ethernet: `pi_case-front-section-xz-m20.525mm.png`
  - USB stack 3: `pi_case-front-section-xz-m1.775mm.png`
  - USB stack 2: `pi_case-front-section-xz-16.225mm.png`
  - microSD window and card: `pi_case-front-section-xz-m2.775mm.png`
  - lid vents: `pi_case-front-section-xz-m14.775mm.png`
- Sections through the joints:
  - lid boss, screw, insert and lip at the right-back corner: `pi_case-right-section-yz-44.725mm.png`
  - lid boss, screw, insert and lip at the left corners: `pi_case-right-section-yz-m44.725mm.png`
  - back-wall vent: `pi_case-right-section-yz-34mm.png`
  - board standoff and insert: `pi_case-right-section-yz-m36.725mm.png`
  - lid boss at the back, along x: `pi_case-front-section-xz-29.725mm.png`
- Horizontal sections: `pi_case-top-section-xy-12mm.png` (board, pockets and bosses) and `pi_case-top-section-xy-4mm.png` (floor, standoffs and card window).
- Bed faces: `pi_case.case-bottom.png` and `pi_case.lid-top.png`.
- Option comparison: `compare/compare.png` and `compare/compare.md`.

All files are under `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/pi_case-2/project/out/`.