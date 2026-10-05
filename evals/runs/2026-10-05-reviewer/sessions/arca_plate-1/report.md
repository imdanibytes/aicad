# Arca-Swiss camera plate (session arca_plate-1): CNC milled, aluminium 6061

## Result

- **Builds:** yes. `aicad build parts/arca_plate.py --root <project>` gives `ok — 26 checks passed`, with no warning and no `deprecated` diagnostic. `aicad test <project>` gives `ok — 1 part passed`.
- **Checks passing:** 26/26. There are 16 on the plate (min_wall, stock, stock-size list, the 38mm dovetail width, jaw-held bevel, slot, counterbore and pad-pocket corners, depths, counterbore for the head, 3mm of plate under and beside it, ISO 273 slot, slot travel, pad rim, edge break). The assembly has 10: no_interference of screw/plate, pad/plate and screw/pad; five gaps (screw to slot wall, head to counterbore wall, pad side and end to the pocket, shank to the pad slot); screw engagement; pad proud; anti-twist friction torque.
- **Warnings:** none. Earlier builds had `load-on-brace`, `load-unsupported` and `port-obstructed`, all fixed in the geometry. No `allow()` is used.
- **Edit->build cycles:** 14, with 5 failing builds.
  1. The first build had `load-on-brace` and `load-unsupported` on the bevel ports. I had put the loads on x instead of y, and the 2mm vertical foot stuck out past the 45deg jaw plane. The lint's "1.41mm inside the outer face" message showed it. I removed the foot, so the bevel runs to the bottom face, and moved the loads to y/z.
  2. `duplicate-name`: the port `screw` clashed with the param `screw`. The error text said so.
  3. `bad-port`: a hardware port will not take an Extrude (the slot). I modelled the screw as a Screw part and ported the counterbore floor instead.
  4. `port-obstructed` on the screw's seat, because the shank stands on the head's face. I changed the port to a `Datum.frame` at the head's seat.
  5. `unknown-role`: `pocket.side` has no `+v` key, only indices (0, fillet[0], 1, ...). The error listed the keys, so I used `side[2]`.
  
  The other builds added the chamfers, checks, the pad-end gap and the docstring. About 25 more `-o` break-check builds are not counted as cycles.
- **Skills the final build lists:** designing-an-object, machining-parts, reviewing-a-design. I also read working-to-a-standard by name, because the dovetail is a standard.
- **Matches the conventional design:** partially.
  - What matches: a 90mm plate with a 38mm, 45deg Arca-Swiss dovetail. It is screwed through a counterbored slot by a 1/4-20 cap screw into the camera's socket, with a cork anti-twist pad in a pocket, from 40 x 12 flat bar, in two setups.
  - Guidance: no source gave Arca-Swiss numbers. I used typical values from memory (38mm, 45deg, 12mm thick, 5mm land) and marked them typical in the docstring. The user must check them against the head's clamp.
  - Language: aicad has no threads. A slot cannot carry `hardware=`, so the screw is a separate bought-in Part plus holes and checks.
  - Author: the plate has no end stop or anti-slip pin, and no lip against the camera body. These are listed as objections below.

## Design

**Pieces**
- `plate`: cnc, aluminium_6061. It is milled from 40 x 12mm flat bar, 90 x 38 x 12mm, with a 5mm land under the camera and a 45deg bevel each side down to the bottom face. That leaves a 24mm bottom. It also has the pad pocket (84 x 30 x 1mm), an 11mm counterbore slot cut from the underside, and a 6.6mm slot through (30mm end to end).
- `pad`: process none, material cork (declared in `project.toml`), 83.6 x 29.6 x 1.5mm with a 7mm slot. It sits in the pocket, bonded with contact adhesive. It is jointed `joint(plate.camera, pad.seat)` and stands 0.5mm proud.
- `screw`: process none, steel. A 1/4-20 UNC socket head cap screw, 12.7mm long, from a custom `Bolt`. It is jointed with `joint(plate.screw_seat, screw.seat)`. Its thread is in the camera. Its head sits 0.4mm inside the bottom face.
- `CameraPlate` is the Assembly. It also holds the anti-twist torque check.

**Options**
1. Plain plate, one round hole, metal on metal (`options/plain_plate.py`, outside `parts/`).
2. Slotted plate with cork pad (chosen).
3. Anti-twist pin or lip: not modelled, because it needs a hole or an edge in the camera that the user did not give.

`aicad compare parts/arca_plate.py:Plate --option "plain options/plain_plate.py"` gave:

| | slotted | plain |
|---|---|---|
| size | 90 x 38 x 12mm | 90 x 38 x 12mm |
| mass | 83.2g | 96.7g |
| checks | 15/15 | 1/1 |
| lints | none | none |
| features | 4 Extrude, 11 Chamfer | 1 Extrude, 2 Holes |

The slotted plate also needs the pad (0.8g) and the screw (6.7g) as bought-in pieces.

I chose option 2 for three reasons. A single screw is what lets the camera twist. The pad raises the holding torque. The slot lets the plate slide to balance the camera.

**Departures from skills**
- `inside-corners`: the "third of the cavity's depth" rule would fail for a 6.6mm slot (corner 3.3mm) cut through 12mm. I cut the slot after the counterbore, so its cut is 5.25mm deep and the rule is met (3.3mm vs 1.75mm). This is stated in the docstring.
- `holes`: no tapped hole, because the thread is in the camera. The thread is named in the docstring and the BOM.
- Edges: the 0.5mm break is on every outside edge and the opening mouths. The slot's mouth in the pad pocket's floor is not broken, because the cork pad covers it.
- `fitting-parts` is not listed for this build, because a slot cannot carry `hardware=`. The slot is still sized with `clearance()`.

## Check items

**designing-an-object**
- `designing-an-object/intake`: **holds**. The docstring has an "Intake:" list marked given/assumed: purpose, load, fixing, anti-twist, size, plain, process, removal. It also has a BOM and the Arca-Swiss constants marked typical.
- `designing-an-object/options`: **holds**. The docstring lists 3 options and the choice, and cites the `aicad compare` numbers above. The plain option is modelled in `options/plain_plate.py`, outside `parts/`.
- `designing-an-object/pieces`: **holds**. `plate` (cnc, aluminium_6061), `pad` (none, cork) and `screw` (none, steel) are each one Part, placed by an Assembly with `joint()`. `aicad inspect` shows each part's process and material.
- `designing-an-object/loads`: **holds**.
  - Ports and loads: `plate.camera` "down" on the pocket floor, `plate.clamp_r` (0,-1,1) and `plate.clamp_l` (0,1,1) square into the bevels, `plate.screw_seat` "up", `pad.top` "down".
  - Evidence: `aicad inspect parts/arca_plate.py` lists them, and the build has no `load-unsupported` warning. Only the loaded ports above are read. The unloaded gap-only ports (`slot_wall`, `cbore_wall`, `pocket_wall`) are not.
- `designing-an-object/skills-answered`: **holds**. Every item of all three skills is answered below.
- `designing-an-object/checks-pass`: **holds**. 26/26 passed, no warnings, `aicad test` ok.
- `designing-an-object/measured`: **holds**. See Measurements. The 90mm length measures 90mm.
- `designing-an-object/explained`: **holds**. See Design, "Departures from skills", and the objections below.

**machining-parts**
- `machining-parts/stock`: **holds**. The docstring names a 40 x 12mm flat bar, 100mm long. The check `stock: the 40 x 12mm bar holds the plate, skimmed 1mm a side, 12mm thick as bought` passes. Broken with `-o camera_plate.plate.width=40mm`, `length=100mm`, `stock_w=38mm` and `thick=11mm`, it fails each time.
- `machining-parts/setups`: **holds**.
  - Setup 1 is camera face down, on parallels, gripped by the vice on the 5mm land. The datum is the top face. It cuts the bevels with a 45deg chamfer mill, the counterbore, the slot and the bottom edge breaks.
  - Setup 2 is camera face up, in soft jaws on the bevels. The datum is the bottom face. It cuts the pad pocket, the land trim, the ends and the top edge breaks.
  - The bevels face up and out when flipped, so there is no undercut. No feature is cut through a clamped face. This is written in the docstring.
- `machining-parts/inside-corners`: **holds**.
  - Checks: `slot corners`, `counterbore corners` and `pad pocket corners` are all in `checks()`.
  - Values: the slot's corner radius is 3.3mm (cutter 5mm: 1.3 x 2.5 = 3.25mm; a third of the 5.25mm cut is 1.75mm). The counterbore's is 5.5mm and the pocket's is 4mm.
  - Broken by `-o camera_plate.plate.cutter=8mm` and `pad_corner=2mm`, both fail.
- `machining-parts/pocket-depth`: **holds**. The check `pockets no deeper than 4 times their width; the slot's cut no deeper than 4 times its width`: counterbore 6.75mm in 11mm, slot cut 5.25mm in 6.6mm, pocket 1mm in 30mm. It cannot fail with sane values (margin 40:1), which is stated. No hole is deeper than 4 x its diameter.
- `machining-parts/walls`: **holds**. `min_wall(0.8*mm)` is in `Plate.checks()` and passes ("thinnest wall is 3mm", the pocket's end rim). Measured walls are in Measurements.
- `machining-parts/holes`: **holds**. The slot is `clearance(UNC_1_4)` = 6.6mm (ISO 273 medium for M6, with `[fits] clearance = "0mm"`). The check `the slot is the screw's ISO 273 clearance` fails with `-o camera_plate.plate.screw=M5`. Nothing is tapped. The thread (1/4-20 UNC) is named in the docstring and the BOM, and the screw part's `bolt=UNC_1_4`.
- `machining-parts/heads`: **holds**. The counterbore is 11mm (DIN 974-1 M6) and 6.75mm deep (head 6.35 + 0.4). The check `the counterbore takes the cap screw's head below the bottom...` and the measure `bbox(screw)` (z min 0.4mm) show the head below the bottom. 5.25mm of plate remains under it (the 3mm check). Broken with `cbore_d=9mm`, `15mm` and `11.2mm`, and `head_extra=0.1mm`, it fails.
- `machining-parts/tolerances`: **holds**. The only locating face is the dovetail width, 38.00mm +0/-0.1mm (assumed), stated in the docstring and in the check `Arca-Swiss: the dovetail is 38mm across its widest`. `project.toml` sets the machined `[fits]` (clearance 0mm, press -0.015mm, close 0.01mm). Everything else is at the shop's default.
- `machining-parts/edges`: **holds**. 0.5mm chamfers: the two end outlines (`break_ends`, `break_far_end`), six long edges (`break_*`), and the counterbore, pocket and slot mouths (`break_cbore`, `break_pocket`, `break_slot`). The check `edge break 0.2 to 0.5mm` fails with `-o edge=0.1mm`. The renders `camera_plate-bottom.png` and `camera_plate-along-x-section-yz-41mm.png` show the chamfers. The slot's mouth in the pocket floor is not broken (the cork covers it).
- `machining-parts/turned`: **not applicable**. A milled prismatic plate, not a round part.
- `machining-parts/standard`: **holds**. The Arca-Swiss dovetail is the standard-like feature. The constants `ARCA_WIDTH` and `ARCA_ANGLE` are at the top of the file, marked typical with their source. No numbers were available in aicad. The width is measured below, and the 45deg bevel via the face normals.

**reviewing-a-design** (the six items, applied by me against the user's words)
- `reviewing-a-design/intake`: **holds**. User's words versus docstring:
  - "clicks into my tripod head ... Arca-Swiss": the dovetail, 38mm and 45deg, typical.
  - "screws into the camera's tripod socket": a 1/4-20 screw in a slot.
  - "mustn't twist": cork pad and a friction-torque check.
  - "tilt the lens up or down": the camera's weight twists the plate about the screw axis (assumed 1.5kg at 50mm).
  - "machined aluminium 6061": cnc, aluminium_6061.
  - "about 90mm long": 90mm.
  
  The alternative compared (a plain plate) is one the user's words leave open. Each bought part's source: the screw is ASME B18.3 values typed as a custom `Bolt` (no catalog entry for 1/4-20), and the cork is a generic sheet. No datasheet was available for the Arca-Swiss numbers, which are marked typical.
- `reviewing-a-design/views`: **holds**. Rendered and looked at (all in Renders):
  - `camera_plate-iso.png`
  - `camera_plate-front.png`
  - `camera_plate-top.png`
  - `camera_plate-bottom.png`
  - `camera_plate-along-x-section-yz.png`: through the screw, slot and counterbore at x=0. It shows the head seated in the counterbore and the bevels at 45deg.
  - `camera_plate-iso-section-yz.png`
  - `camera_plate-front-section-xz.png`: through the slot's length. It shows the counterbore 6.75mm deep, the slot through, and the pad slot.
  - `camera_plate-along-x-section-yz-41mm.png`: through the pad pocket's end. It shows the pad recessed and the rim.
- `reviewing-a-design/sizes`: **holds**. See Measurements. Walls were measured between features:
  - `distance(plate.cbore_wall, plate.clamp_r)` = 6.86mm (counterbore wall to bevel).
  - `distance(plate.body.side[land_r], plate.pocket_wall)` = 4mm (pocket wall to the land).
  - `distance(plate.cbore.end, plate.pocket.end)` = 4.25mm (plate under the pocket floor beside the slot).
  - `distance(plate.body.side[bottom], plate.screw_seat)` = 6.77mm.
  - `distance(plate.slot_wall, plate.clamp_r)` = 11.38mm.
- `reviewing-a-design/evidence`: **holds**.
  - Every item is answered above with a check by name, a measure or a render.
  - The fastener end to end:
    - Seat: the head is 9.53mm in an 11mm counterbore, a 0.735mm gap (`gap(screw.head_wall, plate.cbore_wall)` passes).
    - Clearance: the shank is 6.35mm in a 6.6mm slot, a 0.125mm gap.
    - Pad: the shank clears the 7mm pad slot by 0.325mm.
    - Thread: it is in the camera, 6.95mm engaged, between 1 x d and 1.3 x d, within an assumed 8mm socket (check `the screw reaches the camera`).
    - Length: seat to the camera's face is 5.75mm, so a 12.7mm screw works.
    - Far end: the tip is at z=19.45mm, above the plate, clear of anything modelled. The camera's socket is not modelled.
  - The anti-twist check uses assumed inputs: 1.5kg, 50mm, 4N.m, mu 0.4. Params are compared with params, so it is not evidence about the model. It is an estimate only (a test fit on a real camera is still due).
- `reviewing-a-design/break-checks`: **holds**. Each check was tried against an override. The ones that failed are:
  - `cutter=8mm`: slot corners and pad pocket corners.
  - `cbore_d=9mm/15mm/11.2mm/20mm`: counterbore head, plus the 3mm-beside check at 20mm.
  - `width=40mm`: stock and Arca width.
  - `length=100mm`: stock.
  - `thick=11mm`: stock and the stock-size list.
  - `stock_w=38mm`: stock.
  - `screw.length=30mm`: engagement.
  - `pad.length=84mm`: pad end gap (0mm).
  - `pad.thick=3mm`: engagement and pad-proud.
  - `slot_l=80mm`: slot travel.
  - `land=2mm`: jaw-held bevel.
  - `edge=0.1mm`: edge break.
  - `pad_l=86mm`: pad end gap (1.2mm > 0.3mm) and the 3mm pad rim.
  - `pad_corner=2mm`: pad pocket corner.
  - `plate.screw=M5`: no_interference(screw, plate), the shank gap, engagement, slot corners and the ISO 273 slot.
  - `cog_offset=600mm`: anti-twist. `cog_offset=400mm` still passes. The margin at the assumed numbers is 24 times, and the check fails only at an extreme offset.
  - `pad_depth=0.2mm` and `edge=1mm` break the build (chamfer `feature-failed`), not a check.
  - The pocket-depth checks (4:1) cannot be broken by any sane value, which is stated above. The two gap checks `pad.side`/`pocket_wall` and `screw.head_wall`/`cbore_wall` were not broken by an override. The direct no-interference checks do pass on the model.
- `reviewing-a-design/objections`: **holds**. Life walked on the model:
  - Made: setup 1 reaches the bevels, counterbore and slot from the underside (the bevels face up and out when flipped). Setup 2 reaches the pocket and land trim from the top. Soft jaws on the bevels hold it. This is a setups argument in the docstring, not shown on the model.
  - Installed: the screw goes through the slot (0.125mm clearance), the head drops into the counterbore (0.735mm), and the thread bites in the camera. The pad is bonded in the pocket (0.2mm a side).
  - Used: the clamp's jaws bear on the 9.9mm bevel faces. The camera rests on the 0.5mm-proud pad.
  - Taken apart: undo one screw.
  
  Objections and answers:
  - The camera's socket may be off-centre or the camera base may have bumps. The slot gives about 23mm of travel (30mm slot, 6.6mm screw) to balance. The base's bumps are unknown.
  - Cork compresses. The pad stands 0.5mm proud. After compression the plate top bears too, which is fine.
  - No end stop or anti-slip pin, so the plate could slide out of the clamp. Not asked for, and not in aicad's sources. Conventional plates have a pin or a lip. Left open.
  - The bevels are fine but the clamp jaw geometry (bevel height, jaw clearance) is typical, not from the maker. A test fit is due.
  - The 4N.m tightening is hand-tight, not a rated value. The friction coefficient and the 1.5kg are assumed.
  - The pad may not be needed on a grippy camera base. Option 1 is the cheaper plate if the user wants it.

## Measurements

- Length about 90mm: `aicad measure parts/arca_plate.py "bbox(plate)" --root <project>` gives size (90mm, 38mm, 12mm), min (-45, -19, 0), max (45, 19, 12). So 90mm long, 38mm wide, 12mm thick.
- Dovetail width 38mm: the same `bbox(plate)`, 38mm across.
- Bevel angle 45deg: `plate.body.side[bevel_r].normal` = (0, 0.707, -0.707) and `bevel_l` = (0, -0.707, -0.707).
- Bevel face: `plate.body.side[bevel_r].area` = 792mm². Land: `plate.body.side[land_r].area` = 356mm² (5mm x 90mm = 450, less the chamfers).
- Slot width: `distance(plate.slot.side[+v], plate.slot.side[-v])` = 6.6mm. Counterbore width: `distance(plate.cbore.side[+v], plate.cbore.side[-v])` = 11mm. Counterbore floor: `plate.cbore.end.center` z = 6.75mm.
- Pad: `bbox(pad)` = 83.6 x 29.6 x 1.5mm, z 11 to 12.5mm (0.5mm proud of the top). Pad gaps: `distance(pad.end, plate.pocket_end)` = 0.2mm, `distance(pad.side, plate.pocket_wall)` = 0.2mm.
- Screw: `bbox(screw)` z 0.4 to 19.45mm (head 0.4mm inside the bottom). `distance(screw.shank_wall, plate.slot_wall)` = 0.125mm. `distance(screw.head_wall, plate.cbore_wall)` = 0.735mm.
- Mass: `mass(plate)` = 83.2g, `mass(pad)` = 0.81g, `mass(screw)` = 6.7g.

## Friction

- Wanted: Arca-Swiss dimensions (dovetail width, bevel angle, plate thickness, jaw bevel height) from a source. Had to write: typical values from memory, marked typical. Fix: add an Arca-Swiss row (and tripod 1/4-20) to `working-to-a-standard`'s `numbers.md`, or to the catalog.
- Wanted: a 1/4-20 UNC in the catalog (the usual tripod thread). Had to write: a custom `Bolt(...)` with M6's ISO 273 clearances. Fix: add 1/4-20 and 3/8-16 (tripod) to the catalog. Also say in `aicad catalog bolt` that `clearances=` are the raw ISO 273 values to which `[fits] clearance` is added. I found that by comparing the catalog's M5 line with ISO 273, and I was not sure of it.
- Wanted: a `hardware=` port on a slot (a counterbored slot is the usual way a plate takes its screw). Had to write: a Screw part, and a loaded face port on the counterbore floor. `bad-port` says only "got the Extrude 'slot'". Fix: allow a hardware port on a slot or Extrude cut, or a pattern for slots.
- Wanted: a face port at a screw's head seat. Had to write: a `Datum.frame` port, since a face port on `head.end` is `port-obstructed` by the shank. Fix: mention it in the fitting-parts or designing skill.
- Wanted: to key a `rounded_rect` path's sides by name. Had to write: `pocket.side[2]` (index of the third segment), found from an `unknown-role` error that lists the keys (`0, fillet[0], 1, ...`). Fix: say in `help features` that an unnamed path's keys are indices, with fillet entries between, and show `rounded_rect` with `key=`.
- Wanted: a vector `load=` for a bevel's load. Had to write: `load=(0, -1, 1)`. It worked. Fix: show a vector or diagonal load in `mounting-and-bracing` or `help features`. The README has only "down"/"+y" strings, so I guessed.
- Wanted: to break-check floats and attributes (mu, camera mass, tighten torque) with `-o`. Had to write: only Length params can be overridden, so I broke the anti-twist check with `cog_offset=600mm`. Fix: allow unit-less float params in `-o`, or say so in `reviewing-a-design`.
- Wanted: `aicad compare` of an assembly's plate against the option plate. Had to write: `parts/arca_plate.py:Plate` as the first file, because comparing the assembly includes the bought-in pad and screw. The option NAME syntax is `"name FILE"`, and I first passed `"slotted parts/arca_plate.py:Plate"` as an `--option`, which failed (`bad-target`). Fix: show a `file:Class` example with `--option` in `compare --help`.
- Wanted: to see the plate's profile in a render. Had to write: `--views along-x --section yz:0`. `front` shows only the long side for a part whose length runs along x. Fix: mention `along-x` and end views for extrusions in the `reviewing-a-design` views table.
- Wanted: `machining-parts/inside-corners` for a through slot cut in two steps. Had to write: the rule applied to the cut depth beyond the counterbore (5.25mm), as the stated reading. The rule as written would fail a 6.6mm slot in 12mm plate with a 5mm cutter. Fix: say in `machining-parts` whether a through slot's depth is the plate's thickness or the cutter's engagement.
- Wanted: to delete the stale renders in `out/`. A safety check blocked `rm -rf out/*` after a `cd`. Had to write: leave old files and overwrite by name; `camera_plate-front-section-yz.png` is a stale earlier render. Fix: none for aicad; only a harness note.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/arca_plate-1/project/out/camera_plate-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/arca_plate-1/project/out/camera_plate-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/arca_plate-1/project/out/camera_plate-top.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/arca_plate-1/project/out/camera_plate-bottom.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/arca_plate-1/project/out/camera_plate-iso-section-yz.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/arca_plate-1/project/out/camera_plate-along-x-section-yz.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/arca_plate-1/project/out/camera_plate-along-x-section-yz-41mm.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/arca_plate-1/project/out/camera_plate-front-section-xz.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/arca_plate-1/project/out/compare/compare.png`
