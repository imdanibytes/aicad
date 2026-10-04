# Wall-mounted filament spool holder (session spool_holder-1): fdm, PETG

## Result

- **Builds:** yes. `aicad build parts/spool_holder.py --root .../project` gives `ok — 46 checks passed`, with no warning, no info and no `deprecated` diagnostic. `aicad test .../project` gives `ok — 2 parts passed` (the main part with 46 checks, the option file `parts/spool_holder_peg.py` with 2).
- **Checks passing:** 46/46. They are:
  - the per-part `min_wall()` checks;
  - bearing press-fit, shoulder and seat-corner checks on the hub and the cap;
  - the insert-rim wall;
  - the nut pocket and screw rows on the plate;
  - assembly `gap()` and `no_interference()` checks;
  - computed checks: bearing share of load, wall-screw pull-out, screw bending stress, screw-end engagement in the nut, head flush with the cap.
- **Warnings:** none. There is no `allow()` anywhere in the project.
- **Edit->build cycles:** 21 on `spool_holder.py`, plus 1 on the peg option file.
  - Three errors came from aicad and each message named its fix:
    - the port name `axle` clashed with a feature (`duplicate-name`);
    - an inline `Datum` in the spool part (`unassigned-feature`);
    - a datum used in `joint()` without being a port (`encapsulation`).
  - Two `load-across-layers` warnings came from my `load="down"` on the two bearing shoulders. A shoulder is only a locating stop, so I removed the load and put the real radial loads on the seat walls.
  - One fillet failed (`feature-failed`): `Fillet(edges_of=pocket.end)`. `edges_between=(pocket.end, pocket.side)` worked.
  - One `NameError` in `checks()` (a local variable) and one failing check on a part parameter I had named like a face (`cap.front`).
  - One real design failure: `no_interference(hub, spool)` overlapped by 1.76mm³. The 2mm root fillet of the hub flange intruded into the spool bore, which clears the sleeve by only 1.5mm. Fixed with a 1mm fillet.
  - `gap(nut.front, cap.face)` reported 1.01mm, because `gap` is a 3D nearest distance. I replaced it with a check computed from parameters.
  - I put a spool port on the wrong face twice, and found it only by measuring (75mm, then 37mm instead of 5mm).
  - A redesign. I first used a hex bolt with its nut at the front, then found that a 13mm socket cannot enter the cap's 16mm bore. I switched to an M8 socket cap screw turned from the front, with the nut trapped in a hex pocket in the plate. That redesign caused two more failures: a `NameError` on `nut.front`, and `no_interference(plate, nut)` overlapping by 5.15mm³ against the pocket's 1mm floor fillet (fixed with a 1mm chamfer on the modelled nut).
  - The rest were docstring and port-name tidy-ups.
- **Skills the final build lists:** designing-an-object, designing-for-fdm, fitting-parts, mounting-and-bracing.
- **Matches the conventional design:** yes, for the bearing-hub version of a wall spool holder: wall plate, steel axle, a hub on two 608 bearings, flanges front and back. The user's "nothing that wears out" rules out the more common printed peg. Two things are not covered by any skill:
  - the guidance (mounting-and-bracing) is about shelf brackets, hooks and cleats, so 6 of its 8 Check items do not apply to an axle that carries a hub;
  - aicad cannot express rotation. "Turns freely" is shown by gaps and `no_interference` only, not by motion.

## Design

Pieces, joined along the axle (x out of the wall, z up). All three printed parts inherit fdm and PETG from `project.toml`. Each bought-in part sets `process = "none"` and `material = "steel"`.

- **plate** (printed, PETG): 80 x 100 x 12mm. Four countersunk wall screws; the M8 nut is trapped in a hex pocket in its back. It joins the wall by its back face and the axle by the clamped screw.
- **hub** (printed, PETG), turns on the bearings and never touches the plate (a 2.5mm gap):
  - the 50mm sleeve the spool's 53mm hole slides over, 80mm long;
  - a 68mm back flange, and a 608 seat in its pocket floor;
  - three M3 heat-set inserts in its 8mm rim.
- **cap** (printed, PETG): the front flange. Its spigot holds the front 608 and enters the hub pocket with 0.2mm a side. Three M3 screws hold it to the hub's inserts.
- **2 x 608 bearings** (bought in): pressed into the hub floor and the cap spigot.
- **M8 x 90 socket cap screw and M8 nut** (bought in): the screw head is flush with the cap face, and a 6mm hex key reaches it through the cap's 16mm bore. The nut sits in the plate pocket.
- **2 steel spacer tubes** (bought in): 6.5mm behind the back bearing and 58mm between the bearings. The clamp load runs plate, tube, bearing, tube, bearing, screw head, so the inner races never move.
- **spool** (context, not made): modelled at its place on the sleeve.

Options (full text is in the docstring):
1. A printed peg, modelled as `parts/spool_holder_peg.py` and compared with `aicad compare parts/spool_holder.py --option "peg parts/spool_holder_peg.py"`. It is 1 part and 338g of PETG, against 266g of printed plastic here (plate 119g, hub 122g, cap 25g) plus 7 bought-in pieces. Both build clean. Rejected because the spool drags round plastic, which is the wear the user ruled out.
2. A pair of bearing rollers under the rim. Not modelled: the rim and barrel sizes vary by brand, and a spool can walk off rollers.
3. The bearing hub on a steel screw (chosen).

Print orientation (project `print_direction` +z, each part modelled as it prints):
- the plate on its front face, wall side up;
- the hub standing on its back flange, pocket open upward and stopping at 11mm so the floor is solid;
- the cap on its front face, spigot up.

Departures (also in the docstring):
- mounting-and-bracing is about arms under shelves. The hub hangs on a steel screw, so the arm, brace and shelf items do not apply, and the plate prints flat because its loads are in-plane shear.
- The sleeve-to-flange fillet is 1mm, not the 2mm in mounting-and-bracing's numbers, because the spool bore clears the sleeve by only 1.5mm. The pocket floor, which is on the load path, has 2mm.
- There are no removal notches on the bearing seats, because each seat opens on the side its bearing comes out of.
- The nut trap with a front-turned screw is a fixing no skill names.

## Check items

- `designing-an-object/intake`: **holds**. The docstring's Intake section marks each line given or assumed.
- `designing-an-object/options`: **holds**. Three options are listed. The peg is modelled in `parts/spool_holder_peg.py`, and the why cites `aicad compare`: 1 part and 338g against 266g printed here, both with no lints.
- `designing-an-object/pieces`: **holds**. One Part per physical piece, and the Assembly `SpoolHolder` places them with `joint()`. Process and material are on every part, inherited or set.
- `designing-an-object/loads`: **holds**, with one caveat.
  - Loaded ports: `plate.wall +y`, `plate.nut_seat -z`, `hub.sleeve -y`, `hub.seat +y`, `cap.seat +y`.
  - The hole-pattern ports (`plate.fixings`, `plate.axle`, `hub.cap_inserts`, `cap.fixings`) carry no load.
  - `aicad inspect` lists them, and the build has no `load-unsupported`, `load-on-brace` or `load-across-layers` warning.
  - Caveat: the sleeve and seat loads are on curved faces, which the lints do not read.
  - `bbox(spool_holder.plate)` is 12 x 80 x 100mm and `plate.screws[0]` is at z = -40mm, so the plate's +y is up in use.
- `designing-an-object/skills-answered`: **holds**. This section answers every item.
- `designing-an-object/checks-pass`: **holds**. Build ok, 46/46 checks, no warnings, no `allow()`, `aicad test` passes.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. The Departures section of the docstring and the Design section above.
- `designing-for-fdm/orientation`: **holds**. The docstring names each bed face and why. `project.toml` has `print_direction = [0, 0, 1]` and every part is modelled that way up.
- `designing-for-fdm/layers`: **holds**. Nothing hooks, clamps or flexes. The build has no `load-across-layers` warning. The plate's loads are in-plane shear, the screws and nut press layers together, and the hub's hoop is loaded along its layers.
- `designing-for-fdm/bed-face`: **holds**. Measured bed faces:
  - plate front: `spool_holder.plate.body.start.area` = 7561.94mm²;
  - hub foot: `spool_holder.hub.body.side[foot].area` = 3298.67mm²;
  - cap front: `spool_holder.cap.body.side[front].area` = 3266.42mm².

  Each profile starts at z = 0 and nothing reaches below it. Only the whole-assembly renders were made, so no render looks along a part's own print direction (see Friction).
- `designing-for-fdm/overhangs`: **holds**. No `potential-overhang` warning and no `allow()`. The plate's screw countersinks are 45deg, and every seat shoulder faces up.
- `designing-for-fdm/round-tops`: **holds**. Every hole wider than 5mm (seats 21.9mm, bores 16mm, bolt hole 9.3mm, nut pocket) has its axis along the print direction. The only side-wall holes are the 4mm insert holes, under 5mm.
- `designing-for-fdm/bridges`: **not applicable**. There is no flat roof. Every pocket and seat opens upward or to the bed.
- `designing-for-fdm/walls`: **holds**. `min_wall` passes on plate, hub and cap with no `thin-wall` warning. The sleeve wall and insert rim are 8mm, the cap flange 4mm, the plate floor under the nut 4.8mm and the hub flange 3mm.
- `designing-for-fdm/hollow`: **holds**. The hub is one pocket (r = 17mm) that stops at z = 11mm above the bed, so the floor is solid. It is cut in the Revolve profile, and there is no `Shell`.
- `designing-for-fdm/corners`: **holds**. Hub pocket floor 2mm, hub flange root 1mm, cap spigot root 1.5mm, plate nut-pocket floor 1mm. The bearing seat corners are left sharp on purpose, as fitting-parts says.
- `designing-for-fdm/flex`: **not applicable**. Nothing flexes.
- `designing-for-fdm/bed-chamfer`: **holds**. `Chamfer(0.5mm)` on the bed face of the plate (`bed_edge`), hub (`bed_edge`, `foot`) and cap (`bed_edge`, `front`).
- `designing-for-fdm/standard`: **not applicable**. No part is made to a published standard. The 608 seat and the insert hole belong to fitting-parts.
- `fitting-parts/from-mating-part`: **holds**. Measured:
  - plate bolt hole is `clearance(M8)`: `spool_holder.plate.axle_hole.wall.diameter` = 9.3mm;
  - wall screws are `clearance(WOOD4)` = 4.8mm;
  - cap screws are `clearance(M3)` = 3.7mm;
  - bearing seats are `fit(BEARING_608, "press")` = 21.9mm;
  - spacer bores are `clearance(M8, "close")` = 8.7mm;
  - insert holes are `insert_hole(M3_HEATSET)` = 4mm, blind at 6.7mm;
  - the nut pocket is `fit(nut_af, "clearance")`.

  The spigot is the pocket radius less 0.2mm, and the 50mm sleeve is sized to the user's 53mm hole.
- `fitting-parts/plug-envelope`: **not applicable**. There is no connector.
- `fitting-parts/reach`: **not applicable**. There is no plug, and the build has no `opening-too-small` warning.
- `fitting-parts/bearing-seat`: **holds** (Hub and Cap checks):
  - seat is `fit(BEARING_608, "press")` = 21.9mm on both parts;
  - 7mm deep: web 4mm to pocket floor 11mm, and in the cap the shoulder at 8mm with the seat open at 15mm;
  - shoulder bore 16mm, which is over the 12.1mm inner ring and under 22 - 2mm (check "the shoulder stops the outer ring and clears the inner ring");
  - `seat_round = 0mm` (check "the seat's inside corner round is under the 608's 0.3mm chamfer").
- `fitting-parts/insert-boss`: **holds**. Check "the rim round each insert keeps 2mm or more of wall": (25 - 17 - 4)/2 = 2mm each side. The hole is blind (6.7mm deep in a 69mm rim).
- `fitting-parts/press-stated`: **holds**. The check "press fit: the seat is 0.05 to 0.15mm under the bearing's OD" is in Hub.checks and Cap.checks (0.1mm).
- `fitting-parts/sliding-fit`: **holds**. The cap spigot drops into the hub pocket:
  - the clearance is a parameter (spigot_r = 16.8mm in a 17mm pocket);
  - `gap(cap.spigot, hub.pocket_wall, 0.15 to 0.3mm)` measures 0.2mm;
  - `no_interference(hub, cap)` passes;
  - the spool on the sleeve is likewise `gap(hub.sleeve, spool.hole, 1 to 3mm)` = 1.5mm.
- `mounting-and-bracing/load-stated`: **holds**. Same ports as `loads` above, each pointing into its face, with no `load-unsupported` warning. I did not restate the loads on forwarding ports in the assembly.
- `mounting-and-bracing/arm-under-shelf`: **not applicable**. There is no arm or shelf. The spool hangs on the hub sleeve (`hub.sleeve`, `load="-y"`), and nothing stands on a loaded face (no `port-obstructed`, no `load-on-brace`).
- `mounting-and-bracing/brace-below`: **not applicable**. There is no brace. The screw takes the bending (about 21MPa, check below).
- `mounting-and-bracing/arm-length`: **not applicable**. There is no shelf.
- `mounting-and-bracing/wall-fixing`: **holds**. Four screws in two rows 80mm apart. The top row is 10mm from the plate's top edge (checks "the top screws are as high as the plate allows..." and "wall fixings: 4 screws in two rows 60mm or more apart"). The screws go into studs or 6mm plugs, and the docstring's bill of materials names M4 cavity anchors rated 10kg for plasterboard.
- `mounting-and-bracing/shelf-fixing`: **not applicable**. There is no shelf.
- `mounting-and-bracing/hanging`: **not applicable**. It is not a cabinet or rack. The load is about 12N on a four-screw plate (check: each top screw is pulled by under 20N).
- `mounting-and-bracing/print-orientation`: **holds**, with a departure. It is not a bracket and does not lie on its side. The plate prints flat because its load is in-plane shear. There is no `load-across-layers` warning.

## Measurements

The user gave a spool about 200mm across, 70mm wide, with a 53mm hole, 1kg, wall-mounted, and nothing printed that wears.

- Spool as modelled: `aicad measure parts/spool_holder.py "bbox(spool_holder.spool)"` gives 70 x 200 x 200mm.
- Spool hole: `"spool_holder.spool.body.side[hole].diameter"` = 53mm.
- Sleeve: `"spool_holder.hub.body.side[sleeve].diameter"` = 50mm.
- Sleeve clearance in the spool hole: `"distance(spool_holder.hub.sleeve, spool_holder.spool.hole)"` = 1.5mm a side.
- Flange to flange: `"distance(spool_holder.hub.flange_face, spool_holder.cap.mate)"` = 77mm, which takes the 70mm spool with 7mm to spare.
- Spool cheek to the plate: `"distance(spool_holder.plate.front, spool_holder.spool.wall_cheek)"` = 5.5mm.
- Turning flange to the plate: `"distance(spool_holder.plate.front, spool_holder.hub.back)"` = 2.5mm.
- Cap spigot to hub pocket wall: `"distance(spool_holder.cap.spigot, spool_holder.hub.pocket_wall)"` = 0.2mm.
- Bearing seats: `side[seat_wall].diameter` = 21.9mm on hub and cap.
- Spacer to bearing: `"distance(spool_holder.spacer_mid.b, spool_holder.bearing_front.back)"` = 0mm.
- Screw end inside the nut: `"distance(spool_holder.bolt.tip, spool_holder.nut.back)"` = 0.1mm.
- Overall: `"bbox(spool_holder)"` = 98.5 x 200 x 200mm.
- Printed mass: plate 118.853g, hub 121.553g, cap 25.3047g (`mass(...)` of each), 265.7g in all. The peg option is 337.858g (`aicad compare`).
- "Nothing printed wears": no printed face touches anything that turns relative to it. `no_interference` of hub against plate, spool, cap, screw, nut and both spacers passes, and the only relative rotation is inside the two 608s.
- 1kg of spool is covered by the weight checks: 1.2kg is assumed, each bearing carries under 33N, each top wall screw is pulled by under 20N, and bending in the M8 is under 64MPa (about 21MPa).

## Friction

- Wanted: to joint the spool and hub by a datum (a rest plane). Had to write: `self.port("name", datum)` after hitting `unassigned-feature` for an inline `Datum`, then `encapsulation` for jointing an unported datum. Fix: the README says `joint` takes "a port or datum". It should say a datum must be assigned to `self` and exposed with `port()`.
- Wanted: to check the nut's axial recess below the cap face with `gap(nut.front, cap.face)`. Had to write: a check computed from parameters. `gap` is the 3D nearest distance and gave 1.01mm instead of 0.2mm. Fix: state "nearest 3D distance" in the README's `gap` line, or add an axial offset between parallel faces.
- Wanted: a 1mm `Fillet(edges_of=nut_pocket.end)` on a pocket floor that also has a through-hole. Had to write: `edges_between=(pocket.end, pocket.side)`. Fix: `feature-failed fillet r=1mm failed` gives no reason. It could name the cause or suggest `edges_between`. This is a probable OpenCascade misbehaviour for the controller's occt-issues catalog; I could not write there.
- Wanted: a render of a part along its own print direction (the bed-face Check item says to render it). Had to write: whole-assembly renders only, since `--part` draws the part in its assembly pose and the views are world-fixed. Fix: `--part` could render a part unplaced, in its own frame, or support views relative to it.
- Wanted: an M8 socket cap screw and nut, and a wood screw, in the catalog (it stops at M5). Had to write: custom `Bolt(...)` objects for M8 and WOOD4. `Bolt` has no hex-key size, so I added a `key` parameter on the part. Fix: add M6 to M10, ISO 4762 head and key sizes, and a wood screw to the catalog.
- Wanted: `clearance(bolt, "close")` for a spacer-tube bore. Had to write: I guessed the second argument from the catalog's `close/normal/loose` names and it worked. Fix: show the selector in the README or `fitting-parts`, which only show `clearance(M3)`.
- Wanted: guidance for a load on a rotating hub (a spool, reel or towel roller). Had to write: radial loads on curved seat and sleeve ports that no lint reads. Fix: a skill note on holders with an axle, and that curved ports are unchecked.
- Wanted: `aicad compare` to show only the made parts. Had to write: separate `mass()` measures. The main design's 1063g and 98.5 x 200 x 200mm include the context spool, against the peg's 338g. Fix: leave context parts or Tools out of the mass and size, or let a part be marked context.
- Wanted: mounting-and-bracing to separate its shelf-bracket items from the others, so a hung round object is not scored against six irrelevant items. Had to write: six `not applicable` answers. Fix: tag the items by object kind, or list only the items that match the ports.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/spool_holder-1/project/out/spool_holder-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/spool_holder-1/project/out/spool_holder-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/spool_holder-1/project/out/spool_holder-front-section-xz.png` (through the axle, bearings, spacers, nut and cap screw hole)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/spool_holder-1/project/out/spool_holder-front-section-xz-28mm.png` (through the wall-screw holes)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/spool_holder-1/project/out/spool_holder-front-section-xz-m28mm.png` (the other wall-screw column)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/spool_holder-1/project/out/spool_holder.hub-iso-section-xz.png` (the hub's pocket, seat and insert hole)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/spool_holder-1/project/out/compare/compare.png` and `compare.md` (chosen design against the printed peg)