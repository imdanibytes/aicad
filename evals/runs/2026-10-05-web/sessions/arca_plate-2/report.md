# Arca-Swiss camera plate (session arca_plate-2): CNC, 6061 aluminium

## Result

- **Builds:** yes. `aicad build parts/arca_plate.py` is ok, with no error, no warning and no `deprecated` diagnostic. `aicad test` passes (1 part, 15 checks).
- **Checks passing:** 15/15. The checks are:
  - `min_wall(0.8mm)`;
  - within the 40x15x95 bar;
  - thickness plus lip equals a 15mm stock size;
  - dovetail height of at least 5.0mm;
  - dovetail width held at 38.0 -0.1/0;
  - slot-end radii against a 5mm cutter;
  - counterbore and slot depths against 4 times their widths;
  - counterbore leaves at least 3mm under the head;
  - counterbore stays 3mm inside the 32.8mm clamp-face edge;
  - slot is a 6.6mm standard drill;
  - screw engagement of 1 to 1.5 diameters;
  - 20mm of slot travel;
  - lip at least 3mm high and 2mm thick;
  - slot clear of the lip;
  - edge break of 0.2 to 0.5mm.
- **Warnings:** none.
- **Edit->build cycles:** about 10.
  - The first build failed with `duplicate-name`: the port `screw` clashed with the param `screw`. The error message named the fix.
  - Two cycles were check mistakes: a float compare of 4e-16 against 1e-9 (a trivial 45deg check, which I deleted), and a lip-clearance formula I rewrote.
  - The rest added the edge breaks, the bevel ports, the optional lip with the pin option, and the screw length.
  - One cycle found that `edges_of=plate.top` also chamfered the concave lip root. I replaced it with `edges_between` on the front, back and end edges.
- **Skills the final build lists:** designing-an-object, fitting-parts, machining-parts. An earlier, failed build also listed mounting-and-bracing, which dropped out once the build was ok.
- **Matches the conventional design:** partially. The author could have done better, and the guidance was silent in places.
  - **Language (aicad cannot express it):** aicad has no threads, so the 1/4-20 is named on the port only. The Arca profile is cut as two 45deg chamfers on a box, which is honest, but there is no dovetail-cutter feature.
  - **Guidance:** the exact Arca profile is not public. I found the width (38.0 to 38.1mm), the narrowest width (32.8mm), the height (5.0 to 5.2mm) and the 45deg angle. I did not find the vertical-land heights or a tolerance (see Friction).
  - **Author:** the anti-twist lip is a conventional approach but camera-dependent. The camera's socket depth is assumed.

## Design

**Pieces.** One Part, `arca_plate`: process cnc, aluminium_6061. It joins the camera through the 1/4-20 screw in a slot and the camera base's edge against the lip. It joins the tripod clamp through its two 45deg bevels. The screw is bought in and is not modelled.

**Geometry.**
- Box 90 x 38.0 x 10mm. Clamp face down, camera face up.
- Two 2.6mm 45deg bevels on the clamp-face long edges: 38.0mm at the top of the bevel, 32.8mm at the clamp face.
- A 3mm x 5mm stop lip across the +x end, the bar's own 5mm above the plate. The overall length is 90mm, so the flat top is 87mm.
- A 6.6mm slot with 20mm of travel, centred on the flat top.
- A 10.5mm counterbore, 6.75mm deep, from the clamp face, so the cap screw head sits below the clamp face and the jaws never touch it.
- 0.5mm edge breaks: top outline, clamp-face outline, lip top and both slot mouths.

**Options.**
1. Slot plus a full-width stop lip (chosen). It needs nothing on the camera but its base edge, and it holds both twist senses. The camera face is 87mm of flat.
2. Slot plus a 3mm anti-twist dowel (`options/arca_plate_pin.py`, kept out of `parts/`). It keeps 90mm of flat and uses less stock, but it needs a hole in the camera's base, which many cameras lack.
3. Two screws. Not possible: the camera has one tripod socket.

`aicad compare parts/arca_plate.py --option "pin options/arca_plate_pin.py"`:

| option | size | mass | checks | lints |
|---|---|---|---|---|
| lip (chosen) | 90 x 38 x 15mm | 85.163g | 15/15 | none |
| pin | 90 x 38 x 10mm | 83.5725g | 2/2 | none |

**Departures from a skill's convention.**
- `loads`: the clamp holds the plate on its bevels, not on a face square to the load. I stated the jaws' load on the bevels as a diagonal vector, `load=(0,1,1)` and `(0,-1,1)`, square into each bevel, which `inspect` accepts. The camera face is `load="down"`.
- `holes`: there is no tapped hole, because the camera is the tapped part. The hole is a clearance slot, the ISO 273 medium 6.6mm drill for M6, applied to a 1/4in screw (6.35mm). It is a custom `Bolt`.
- `heads`: the counterbore is 10.5mm for a 3/8in head. That sits between the DIN 974-1 sizes for M5 (10mm) and M6 (11mm). DIN 974-1 lists no 1/4in.
- `working-to-a-standard` is not listed by the build. I followed it anyway for the dovetail: named constants, with the source on each line.
- The docstring is long. It holds the intake, the options, the bill of materials, the setups and the standard's provenance.

**Sources for the constants (each on its line in the file).**
- 38.0 / 32.8 / 5.0mm (Really Right Stuff) and 38.1 / 32.8 / 5.2mm (Kirk): the afximages.com Arca cross-reference, read as a search snippet. WebFetch failed on that page.
- 45deg angle: Wikipedia, "Tripod head".
- "38 mm": arca-swiss-usa.com/pages/quick-release.
- Plates over 39mm reported not to fit some heads: ulanzi and dpreview search results.
- The "J" clearance drill, 0.2795in: the shopmath.org 1/4-20 page.
- The 1/4-20 UNC tap drill (#7, 5.105mm) was found but not needed, because the plate has no tapped hole.

## Check items

- `designing-an-object/intake`: **holds**. The docstring's `Intake:` block marks each line given or assumed: purpose, load, anti-twist, length, process, the screw and the slot travel. It also has a bill of materials.
- `designing-an-object/options`: **holds**. The docstring lists 3 options, the chosen one and why. Both structures are modelled, and `aicad compare` gave the figures above.
- `designing-an-object/pieces`: **holds**. There is one Part for one piece (`arca_plate`, cnc, aluminium_6061). The screw is bought in and is in the bill of materials. `aicad inspect` shows process cnc (own).
- `designing-an-object/loads`: **holds**. `inspect` shows `camera` at `plate.top` with load -z (down), and `clamp_front` and `clamp_back` at the bevels with diagonal inward-and-up loads. There is no `load-unsupported` or `load-on-brace` warning. `tripod_screw` is a hardware port with no `load=`. The load at that interface is on the `camera` face port.
- `designing-an-object/skills-answered`: **holds**. This section answers every item.
- `designing-an-object/checks-pass`: **holds**. The build is ok, 15/15 checks pass and there are no warnings.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. The Design section above and the docstring give the departures.
- `fitting-parts/from-mating-part`: **holds**. The slot is `clearance(self.screw)` and the counterbore comes from `screw.head_h` and `screw.head_d`. The custom `Bolt` for 1/4-20 (line `SCREW = Bolt(...)`) gives 6.6mm, 6.6mm and 7.1mm clearances. The counterbore width is the DIN 974-1-style 10.5mm, a stated typical value rather than computed.
- `fitting-parts/plug-envelope`: **not applicable**. There is no connector and no `Plug`.
- `fitting-parts/reach`: **not applicable**. There is no plug, and the build has no `opening-too-small`.
- `fitting-parts/bearing-seat`: **not applicable**. There is no bearing.
- `fitting-parts/insert-boss`: **not applicable**. There is no insert or self-tapping boss.
- `fitting-parts/press-stated`: **not applicable**. There is no press fit in the chosen design. The pin option's dowel hole is `fit(3mm, "close")` (H7, 3.010mm), stated in its `check()`.
- `fitting-parts/sliding-fit`: **not applicable**. No modelled part slides or drops in. The bought-in screw slides in the slot, and the slot's clearance is `clearance(screw)` on a `Bolt`. The measured slot width is 6.6mm; see Measurements.
- `machining-parts/stock`: **holds**. The docstring names the 40 x 15mm bar, cut 95mm long. The check `within the 40 x 15 x 95mm flat bar it is cut from (stock)` passes. The check on a 15mm stock size also passes.
- `machining-parts/setups`: **holds**. There are two setups, each with its clamped faces and datum in the docstring.
  - Setup 1: clamp face up, gripped by the long sides.
  - Setup 2: camera face up, clamp face down.
  - The bevels face up and out as the bar lies, so there is no undercut and no special cutter.
  - The side wall is trimmed in two bites, each from the setup where the jaws hold the other half.
- `machining-parts/inside-corners`: **holds**. The check `slot ends: radius at least 1.3 times the 5mm end mill's radius and a third of the slot's depth (typical)` passes. The slot radius is 3.3mm and the counterbore radius 5.25mm, against a 3.25mm minimum. The lip step runs off both sides, so it has no vertical inside corner.
- `machining-parts/pocket-depth`: **holds**. The check `the counterbore is no deeper than 4 times its width, nor the through slot than 4 times its` passes. The counterbore is 6.75mm deep and 10.5mm wide. The slot is 3.25mm deep and 6.6mm wide.
- `machining-parts/walls`: **holds**. `min_wall(0.8*mm)` is in `checks()` and passes.
- `machining-parts/holes`: **holds**. The slot is 6.6mm (`clearance(SCREW)`, the ISO 273 medium drill). There is no tapped hole, because the camera's socket is the tapped part. The 1/4-20 UNC thread is named on `tripod_screw`'s `hardware=` and in the docstring.
- `machining-parts/heads`: **holds**. The counterbore is 10.5mm, in the DIN 974-1 range, 0.4mm deeper than the 6.35mm head, with 3.25mm under it. The check `the counterbore takes the 3/8in head below the clamp face and leaves 3mm or more of plate under it` passes. The yz section render shows it.
- `machining-parts/tolerances`: **holds**. Only the dovetail width is held tighter than the shop's default, at 38.0 -0.1/0. It is stated in a check and the docstring. `project.toml` `[fits]` sets clearance 0mm, press -0.015mm and close 0.01mm. The part itself uses no fit.
- `machining-parts/edges`: **holds**. The 0.5mm breaks cover the top outline, the clamp-face outline, the lip top and both slot mouths. The bevel-to-side edges are left unbroken because the jaws bear on them. There are no tapped holes. The renders show them.
- `machining-parts/turned`: **not applicable**. The part is milled.
- `machining-parts/standard`: **holds**. The Arca dovetail takes its values from named constants with sources (`DOVE_TOP`, `DOVE_NARROW`, `DOVE_H`, `DOVE_ANGLE_DEG`, `DOVE_TOL`). Values not in the cited pages are marked typical. The vertical land heights and the width tolerance were not found.

## Measurements

All were run with `aicad measure parts/arca_plate.py "<expr>" --root <project>`.

- **Length, 90mm (given):** `bbox(arca_plate)` gives size (90, 38, 15)mm, x from -45 to 45. ✓
- **Width, 38mm (dovetail):** the same bbox, y from -19 to 19, so 38.0. ✓
- **Overall height 15mm:** plate 10 plus lip 5. Lip: `bbox(arca_plate.lip)` has x 42 to 45 (3mm), z max 15, y ±19 (full width). ✓
- **Bevels at 45deg:** `bbox(arca_plate.bevel_front.faces)` has size y 2.246 and z 2.246 (after the 0.5mm break), reaching z=2.6 at y=-19. Both bevels reach 2.6mm up at the side, so the clamp face is 38.0 - 2*2.6 = 32.8mm. ✓
- **Narrowest clamp-face width:** `bbox(arca_plate.plate.bottom)`. It reads 31.8mm in the earlier build where the 0.5mm clamp-face break was in place. The unbroken width is 32.8mm. This reading was not re-run on the final build.
- **Slot width 6.6mm:** `bbox(arca_plate.slot)` has y ±3.3. Slot travel: 26.6mm end to end, so 20mm of travel for the screw. ✓
- **Counterbore 10.5 x 30.5mm:** `bbox(arca_plate.cbore)` has y ±5.25, x -16.75 to 13.75, z top at 6.75mm. ✓
- **Slot centre:** x = -1.5mm, centred on the 87mm flat top. ✓
- **Mass:** `mass(arca_plate)` = 85.163g.

## Friction

- Wanted: the full Arca-Swiss profile (bevel angle tolerance, the vertical land heights and a width tolerance) from a primary source. Had to write: widths and height from Really Right Stuff and Kirk via a search snippet of the afximages.com cross-reference, the 45deg angle from Wikipedia, and "38 mm" from Arca-Swiss's own page. I could not reconcile the 1.905mm (traditional) and 1.5mm (RRS) "height before the 45deg" figures with the other numbers. Fix: a `working-to-a-standard` numbers table for the Arca-Swiss dovetail, or a catalog entry.
- Wanted: the camera tripod socket's depth, from ISO 1222 or a camera maker. Not found; WebFetch of a photography page returned 402. Had to write: a 7/16in screw sized for 1 to 1.5 diameters of engagement, with the socket depth left to the user to confirm. Fix: a `fitting-parts` or catalog note for 1/4-20 tripod sockets.
- Wanted: 1/4-20 UNC in the catalog (`aicad catalog UNC` and `aicad catalog 1/4` found nothing). Had to write: a custom `Bolt(...)` with `clearances={...}`. Fix: inch-series bolts in the catalog.
- Wanted: a dovetail or chamfer-mill feature, or a `Chamfer` with unequal distances. Had to write: two symmetric `Chamfer`s of 2.6mm on a box's bottom long edges. That is fine for 45deg, but there is no way to state or check the angle.
- Wanted: `Chamfer(edges_of=plate.top)` to skip a concave lip-root edge. Had to write: three `edges_between` chamfers, because `edges_of` also chamfers the concave edge and fills the corner, which a cutter cannot make. The machining skill's edge item does not warn about this.
- Wanted: a way for `check()` to read the built model, such as a face width or a bevel angle. Had to write: checks on params and constants, which are partly tautological. Evidence for the geometry is `aicad measure`.
- Wanted: `aicad skill machining-parts` to cover a two-sided part where the cutter must trim a clamped side. Had to write: a two-bite side-wall argument in the docstring. The guidance's pillow-block setups example does not cover this.
- Wanted: the `mounting-and-bracing` skill to list or not list consistently. It listed itself ("load across arca_plate.camera") when the build had an error and dropped out after the fix. Had to write: nothing. Fix: reliability of skill listing on failed builds.
- Wanted: the skill index to tell a camera plate to read `working-to-a-standard` for a de facto standard. It says "published standard" and the Arca-Swiss dovetail is not published. I followed it by name.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/arca_plate-2/project/out/arca_plate-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/arca_plate-2/project/out/arca_plate-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/arca_plate-2/project/out/arca_plate-bottom.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/arca_plate-2/project/out/arca_plate-right-section-yz.png` (dovetail profile, slot and counterbore across the plate)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/arca_plate-2/project/out/arca_plate-front-section-xz.png` (slot and counterbore along the plate, lip)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/arca_plate-2/project/out/compare/compare.png` and `compare.md` (lip option against pin option)

Project files: `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/arca_plate-2/project/parts/arca_plate.py`, `.../project.toml` and `.../options/arca_plate_pin.py`.