# VESA monitor bracket (session vesa_bracket-1): CNC machined, aluminium 6061

## Result

- **Builds:** yes. `aicad build parts/vesa_bracket.py` is ok, with no diagnostics and no deprecated diagnostic. `aicad test` passes 4 parts.
- **Checks passing:** 20/20 on the assembly `vesa_hang`, 11/11 on `parts/bracket.py`, 1/1 each on the shelf and the monitor context parts. The checks are:
  - assembly:
    - the monitor's top is at least 15mm below the shelf;
    - `no_interference` for three pairs (bracket/monitor, shelf/monitor, shelf/bracket);
    - an M5x30 bolt engages 1.5 to 2.5 diameters of the flange thread and stops inside it;
    - each front-row bolt at 10 times the monitor's weight is under 1/5 of M5's 8230N proof load;
    - bolts are 4 diameters or more from every shelf edge.
  - bracket:
    - `min_wall(0.8mm)`;
    - bar stock holds the part;
    - step depth is at most 4 times its width;
    - corner radius is at least 1mm;
    - M4 and M5 hole depths against their diameters;
    - tap drill equals the screw less its pitch;
    - first tapped row clears the fillet;
    - VESA holes keep 3 hole diameters to every edge;
    - the pattern's slack is above the shop default;
    - edge breaks are 0.2 to 0.5mm.
- **Warnings:** none.
- **Edit->build cycles:** about 14.
  - Chamfers on several adjacent faces of a Box-built body failed with `feature-failed`. I found the cause by trying variants in scratch files. I rebuilt the body as one `Sketch.path` L profile with the edge breaks as short segments and the 8mm inside fillet, then chamfered only the two end faces.
  - `bad-port` on the hole-pattern ports: a port with `face=` stopped working once the hole-entry chamfers had changed that face. I dropped `face=`, and the frame came from the holes.
  - `ambiguous-joint` on the symmetric bolt pattern. I added `turn=0*deg` and checked the web lands at the front by measuring bboxes.
  - `duplicate-name`: the monitor port was named `vesa`, the same as a param. Renamed.
  - `unused-port`: an unused shelf port. Removed.
  - One of my own checks failed (a hole-to-fillet clearance written wrongly). Rewritten.
  - A `NameError` in the assembly's `checks()`.
  - In the gusset option: a clockwise polygon, then an inline datum. Both fixed from the error text.
- **Skills the final build lists:** designing-an-object, fitting-parts, machining-parts, mounting-and-bracing. `working-to-a-standard` is not listed, but I read it and applied it to the VESA pattern.
- **Matches the conventional design:** partially. The bracket is a machined L-section: a flange against the shelf underside, bolted through the shelf into tapped holes, and a web carrying the VESA 100x100 pattern on M4 clearance holes. The shelf and monitor are modelled as context parts. Bolts and washers are named in a bill of materials, not modelled.
  - The mounting-and-bracing skill covers a shelf bracket that carries a shelf. This hangs a load from a shelf, so some of its items do not apply (see Check items).
  - The author: the bracket is a solid block of metal. A shop would more likely cut it from angle or two plates, but the user asked for machined.
  - The language: the fixings are not parts, and there are no threads or tolerances. The flange top's load is a compromise (see Design).

## Design

**Pieces**
- `VesaBracket` (`parts/bracket.py`): cnc, aluminium_6061, one machined piece. It is the flange (12mm, tapped M5 through, 4 holes at 90x34mm) and the web (8mm, 4 M4 clearance holes 4.5mm at 100x100mm) with an 8mm inside radius. Overall it is 130x64x245mm and 925g. The 245mm height comes from the monitor: its top has to clear the shelf by 17.5mm (above the 15mm minimum), so the pattern centre hangs 180mm below the shelf.
- `Shelf` (`parts/shelf.py`): process none, plywood, 800x300x18mm, with four 5.5mm holes. The user drills these.
- `Monitor` (`parts/monitor.py`): process none, material `monitor`, a custom 0.5065g/cm3 block so its bounding box weighs 4kg. 540x45x325mm, four M4 threads 8mm deep.
- Joins:
  - bracket to shelf: `joint` by hole pattern, bolted M5x30 from above through the shelf and washers into the flange.
  - bracket to monitor: `joint` by pattern, M4x16 screws through the web into the monitor.

**Options** (all in the `vesa_bracket.py` docstring)
1. One piece milled from flat bar, with the flange bolted through the shelf. This is the one chosen.
2. A 5mm web with a gusset rib, modelled in `options/bracket_gusset.py`. `aicad compare` gives 925g against 706g, both 11/11 checks and no lints. I chose option 1 anyway because:
   - the numbers are small: the web bends at 0.7MPa under the monitor's moment, a tilt of 0.03 degrees;
   - the rib's pockets would need 19mm vertical inside corners that option 2 does not model;
   - option 1 is a single open cut.
3. Wood screws up into the plywood underside, rejected for "safe every day".
4. Bent sheet, rejected because the user asked for machined.

**Where it departs from a skill**
- It hangs a load from a shelf instead of carrying one.
- The flange top, port `shelf`, states `load="down"`, the shelf pressing on it. This is a compromise. The weight itself pulls the bolts, which are the hole-pattern port and take no `load=`. The monitor's forward moment presses the flange's rear half against the shelf, which is the real contact. Stating "up" would trigger `load-on-brace`, because the part hangs off that face.
- The machining uses a 70x135 bar with 30mm of waste at the end, held by strap clamps (setup 1) or the vice (setup 2). A real shop would find this wasteful.
- Fasteners are bought-in and listed in the bill of materials. They are not `Part`s.

## Check items

- `designing-an-object/intake`: **holds**. The `parts/vesa_bracket.py` docstring has the intake, each line marked given or assumed, plus a bill of materials.
- `designing-an-object/options`: **holds**. Four options are in the docstring. The two plausible structures are both modelled, and the why cites `aicad compare parts/bracket.py --option "gusset options/bracket_gusset.py"` (925g against 706g).
- `designing-an-object/pieces`: **holds**. Bracket (cnc, 6061), shelf (none, plywood) and monitor (none, `monitor`) are one Part each, placed by `VesaHang`. Fasteners are in the bill of materials only.
- `designing-an-object/loads`: **holds**. `inspect` shows `bracket.shelf` load -z (down) and `bracket.monitor_face` load -z (down). The hole-pattern ports carry no load, and there is no `load-unsupported` or `load-unstated` warning.
- `designing-an-object/skills-answered`: **holds**. Every item of the four listed skills is answered in this section.
- `designing-an-object/checks-pass`: **holds**. 20/20 and 11/11 checks pass, with no warnings and no allows.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. The Design section above and the docstring state the departures.
- `fitting-parts/from-mating-part`: **holds**.
  - VESA holes: `clearance(M4)`, measured 4.5mm.
  - Shelf holes: `clearance(M5)`, measured 5.5mm.
  - Tapped holes: `M5.d - pitch`, measured 4.2mm.
  - Monitor threads: `M4.d - 0.7mm`, measured 3.3mm.
- `fitting-parts/plug-envelope`: **not applicable**. No connector.
- `fitting-parts/reach`: **holds**. The build has no `opening-too-small` warning (empty diagnostics).
- `fitting-parts/bearing-seat`: **not applicable**. No bearing.
- `fitting-parts/insert-boss`: **not applicable**. No insert or boss.
- `fitting-parts/press-stated`: **not applicable**. No press fit.
- `fitting-parts/sliding-fit`: **not applicable**. Nothing slides or drops in. The monitor-to-shelf clearance is a `gap()` check: `distance(monitor.top, shelf.underside)` = 17.5mm, at least 15mm. `no_interference` is checked for all three pairs.
- `machining-parts/stock`: **holds**. The bracket docstring names 6061 flat bar, 70x135mm, sawn 275mm long. The `check` "stock: 70 x 135mm ... holds the part" keeps the part within it.
- `machining-parts/setups`: **holds**. There are two setups, each with its clamped faces and datum named in the `parts/bracket.py` docstring. Setup 1 works from the rear with the front face as datum, clamped on the waste end. Setup 2 works from the flange top with the stock end as datum. Nothing is undercut, and no feature is cut on a clamped face.
- `machining-parts/inside-corners`: **holds**. The step behind the web is open at both ends, so it has no vertical inside corner. The floor-to-wall corner is the 8mm corner-radius cutter's, covered by the check "the inside corner is the corner-radius cutter's, 1mm or more". The 8mm figure and the cutter are my choice; I did not compute a cutter-based radius.
- `machining-parts/pocket-depth`: **holds**. The checks "the step ... 56mm deep, far under 4 times its 130mm width" and "the M4 holes ... under 4 times their 4.5mm" cover it. The M5 hole is 12mm through a 4.2mm drill, which is 2.9 times its diameter, under 4 times.
- `machining-parts/walls`: **holds**. `min_wall(0.8mm)` passes.
- `machining-parts/holes`: **holds**. The M4 holes are 4.5mm (ISO 273). The M5 tap drill is 4.2mm. The thread is 12mm, 2.4d, with a 30mm bolt engaging 10.8mm = 2.16d. This is slightly over the "about 2" guidance, and I kept the flange at the 12mm stock thickness for it. M5x0.8 is named on the `fixings` port's `hardware=` and in the docstring.
- `machining-parts/heads`: **not applicable**. No head has to sit flush or below. The M5 heads sit proud on the shelf top over washers, and the M4 heads sit on the rear of the web with room around them.
- `machining-parts/tolerances`: **holds**. There are no fits. Everything is at the shop default of about ±0.1mm. The check "the pattern: a 4.5mm hole on an M4 screw takes ±0.25mm ... more than the shop's default" states why the VESA pattern needs nothing tighter.
- `machining-parts/edges`: **holds**. Every outside edge is broken with a 0.5mm chamfer. These are the profile segments plus `break_left` and `break_right` on the end faces. The M5 entries are chamfered by `tap_entry`, and both M4 mouths by `vesa_front` and `vesa_back`. The bottom end of the web is broken in the profile; the sawn-off waste end is deburred at the bench.
- `machining-parts/turned`: **not applicable**. The part is milled.
- `machining-parts/standard`: **holds**. The VESA FDMI MIS-D 100x100mm pattern with M4 screws is the constant `vesa` (the source URL is on its line), measured as a 100x100mm pattern in `inspect`.
- `mounting-and-bracing/load-stated`: **holds**. `bracket.shelf` and `bracket.monitor_face` state `load="down"`. No `load-unsupported` warning.
- `mounting-and-bracing/arm-under-shelf`: **not applicable**. This hangs a load from a shelf instead of carrying one. Nothing stands on the flange's top, and the build has no `port-obstructed` or `load-on-brace` warning.
- `mounting-and-bracing/brace-below`: **not applicable**. It is not a braced shelf bracket. The 8mm fillet is the only corner reinforcement, and the gusset option is documented but not chosen.
- `mounting-and-bracing/arm-length`: **not applicable**. It is not a shelf bracket.
- `mounting-and-bracing/wall-fixing`: **not applicable** as written. The nearest equivalent is four M5 bolts, two rows of two, tapped through a 12mm flange (10 times the weight at the bolts is checked), and the plywood is the 18mm shelf.
- `mounting-and-bracing/shelf-fixing`: **holds**, as the four bolts through the shelf.
- `mounting-and-bracing/hanging`: **not applicable**. It is not a cabinet or rack.
- `mounting-and-bracing/print-orientation`: **not applicable**. It is machined, not printed.

## Measurements

- 100x100mm VESA pattern: `aicad inspect parts/vesa_bracket.py vesa_hang.bracket.vesa_pattern` gives "pattern, 4 holes 100 x 100mm". The monitor's pattern is the same.
- Monitor weight 4kg: `aicad measure parts/vesa_bracket.py "mass(vesa_hang.monitor)"` = 3999.95g.
- Shelf thickness 18mm: `aicad measure ... "bbox(vesa_hang.shelf)"` = size (800, 300, 18)mm.
- Hole sizes:
  - `vesa_hang.bracket.vesa_holes.wall.diameter` = 4.5mm
  - `vesa_hang.bracket.tapped.wall.diameter` = 4.2mm
  - `vesa_hang.shelf.holes.wall.diameter` = 5.5mm
- Clearance under the shelf: `distance(vesa_hang.monitor.top, vesa_hang.shelf.underside)` = 17.5mm.
- Bracket size and mass: `bbox(vesa_hang.bracket)` = 130x64x245mm, `mass(vesa_hang.bracket)` = 924.79g.
- "24-inch" is modelled as 540x325x45mm (assumed). This is a bounding box, not a diagonal.

## Friction

- Wanted: a chamfer on all outside edges of an L-shaped body built from two Boxes. Had to write: a keyed `Sketch.path` profile with each edge break as a short segment, and chamfers only on the two end faces. Several `Chamfer(edges_of=face)` on adjacent faces fail with only `feature-failed chamfer d=0.5mm failed`. Fix: say that the skill's "break the edge" recipe fails cumulatively, or accept a list of faces.
- Wanted: `port(..., face=<top face>)` on a hole pattern whose entries I had chamfered. Had to write: no `face=` (the frame comes from the holes). The error `bad-port ... hole 0 of 4 does not pass through ...` is misleading. The face identity is lost after `Chamfer(edges_between=(face, holes.wall))`. Fix: keep the port's face valid after the chamfer, or say so in `machining-parts`' tapped-hole recipe.
- Wanted: a load convention for a part that hangs from the thing it is fixed to. Had to write: "down" on the flange top, with the weight reasoning in the docstring. Fix: a skill line for hung-from-above parts. Only the carry-under convention exists, and "up" on the hanging face would fire `load-on-brace`.
- Wanted: a plywood bearing or pull-through strength under a washer. Did not find: a source for compression perpendicular to the face of 18mm plywood (the search gave only in-plane values). Had to write: the safety factor and the bolt's proof load (ISO 898-1, 8230N) only, with no plywood check. Fix: a numbers table for common fixings into sheet goods.
- Wanted: the monitor's VESA thread depth and screw length. Did not find: the standard's screw length or thread depth in the free sources (the search gave "M4x10" plus plate thickness; one page said that over-long screws damage the electronics). Had to write: 8mm thread depth (assumed) and M4x16. The official FDMI document is paywalled.
- Wanted: a 24-inch monitor's real outside size and a VESA centre. Did not find: one authoritative number (only the 531x299mm panel, with bezels extra). Had to write: 540x325x45mm and the VESA centre at the middle (both assumed).
- Wanted: M5 washer sizes (DIN 9021). Did not find: a source page. Had to write: 15mm OD x 1.2mm marked "typical".
- Wanted: a vice-setup recipe for a tall 245mm part from bar stock. Had to write: strap clamps on a waste end, then standing it on end. The machining-parts skill's worked setup paragraph is for a short pillow block. Fix: an example for a tall part, or a statement that such a part is normally cut from angle or plate.
- Wanted: a shelf-hung bracket shape in `Part` terms. Had to write: an L as a keyed path profile on `Datum.frame(normal="+x")`, since Boxes plus `.on(bottom)` drop the web's front face when it merges with the flange. Fix: an example of a hung L-section in `mounting-and-bracing`.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/vesa_bracket-1/project/out/vesa_hang-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/vesa_bracket-1/project/out/vesa_hang-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/vesa_bracket-1/project/out/vesa_hang-right.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/vesa_bracket-1/project/out/vesa_hang-iso-section-yz-45mm.png` (through the bolt column: shelf holes, flange and web profile)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/vesa_bracket-1/project/out/vesa_hang-iso-section-yz-50mm.png` (through the VESA hole column)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/vesa_bracket-1/project/out/vesa_hang-iso-section-xz-m25mm.png` (through the front bolt row)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/vesa_bracket-1/project/out/vesa_bracket-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/vesa_bracket-1/project/out/vesa_bracket-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/vesa_bracket-1/project/out/vesa_bracket-right.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/vesa_bracket-1/project/out/compare/compare.png` (the gusset option against the chosen bracket)