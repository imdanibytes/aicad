# Drawer pull (session drawer_pull-1): CNC, 6061 aluminium

## Result

- **Builds:** yes. `aicad build parts/drawer_pull.py` prints "ok — 17 checks passed". `aicad test` prints "ok — 2 parts passed". There is no error, no `deprecated` diagnostic and no warning (grepping the build output finds only the checklist's own text).
- **Checks passing:** 17/17 in `parts/drawer_pull.py`. They cover:
  - wall: `min_wall(0.8mm)` and the wall beside the tap drill;
  - stock: thickness, 1mm to machine on the projection, 10mm end margins;
  - inside corners: 4mm against the 6mm cutter and the 12mm cut;
  - pocket depth: the 12mm cut against the 10mm end notch, and the 9mm hole against 4 times its diameter;
  - holes: tap drill 3.3mm, thread 1.5 to 2 times the diameter, the screw's engagement through the 19mm front, and the drill deeper than the thread;
  - the 128mm spacing;
  - finger gap: 25mm or more, as a param check and as `gap(self.grip, self.front_l, at_least=25mm)`;
  - edge break: 0.2 to 0.5mm.
  The option file `parts/drawer_pull_posts.py` also passes, 8/8.
- **Warnings:** none.
- **Edit->build cycles:** 10 on the main file, plus 2 on the option file.
  - Failures and how each was found:
    - `duplicate-name`: the param `front` clashed with a port of the same name. The build message said so; I renamed the param to `drawer_t`.
    - `bad-port`: `port()` was given a list of two foot faces. The message said it takes one face; I made two ports.
    - `bad-feature-args` (a list of Chamfers): the message said to use `self.add`.
    - `bad-feature-args` (`edges_of=[start, end]`): the message said it wants one face reference; I used two Chamfers.
    - `NameError: gap`: I had forgotten the import.
  - The other cycles were check additions, the stock and setups rewrite (below) and docstring edits.
  - I rewrote setup 1 once because my first clamping story was self-contradictory: it gripped the long edges that the outline then cut away. The bar is now 180mm long and held by toe clamps on 10mm end margins, with tabs.
  - Option file: one `unused-port` info on `post_r.top`, fixed by also using it in a `gap()`.
- **Skills the final build lists:** designing-an-object, fitting-parts, machining-parts. mounting-and-bracing is not listed, and the load lints raised nothing.
- **Matches the conventional design:** yes. It is a one-piece bridge pull: a 12 x 12mm bar on two 12mm square feet, 160mm overall, holes 128mm apart, tapped M4 in the feet, screwed from inside the drawer. Two things are not modelled and are only named in the docstring: the thread (guidance: aicad has no threads, as the skill says) and the clamping tabs, which the final shape does not have.

## Design

**The piece.** There is one Part, `DrawerPull`, CNC 6061 aluminium (process and material from `project.toml [project]`). It is milled from 12 x 40mm flat bar, 180mm long. The tapped holes take M4 x 25 screws, bought in and listed in the docstring's bill of materials.
- The drawer front (19mm) is context, not modelled.
- Axes: x along the bar, y out of the drawer front, z across the 12mm stock thickness.
- Feet faces are at y=0, the bar's top at y=38, so the bar's underside is 26mm off the front.
- One `Sketch.path` profile, each edge keyed, is extruded 12mm.
- Two M4 tap-drill holes (3.3mm, 9mm deep, thread 7mm, entry chamfered 0.5mm) go through the foot faces.
- The outside edges are broken 0.5mm: 8 vertical corners plus both flat faces.
- The four inside corners are 4mm round.

**Options considered.**
1. One-piece bridge from flat bar, two setups (chosen).
2. The same bar on two separate posts, joined by M4 double-ended studs (`parts/drawer_pull_posts.py`).
3. A sheet-metal or extruded handle.

The comparison command was `aicad compare parts/drawer_pull.py --option "posts parts/drawer_pull_posts.py"`:

| option | size | mass | parts | checks | lints |
|---|---|---|---|---|---|
| one-piece | 160 x 38 x 12mm | 82.1g | 1 | 17/17 | none |
| posts | 160 x 38 x 12mm | 81.0g | 3 | 8/8 | none |

The one-piece pull is chosen because it has the fewest pieces and fixings (the posts option needs 2 studs and 4 more tapped holes) and no joint on the load path. Option 3 was not modelled: no tapped feet, and the user asked for machined bars.

**Setups.**
1. The bar lies flat on parallels, held by toe clamps on the end margins. The profile is cut with a 6mm end mill through the 12mm, with two small tabs.
2. The pull stands on its top edge in a vice, gripped by the 12mm faces, and the feet are drilled and tapped.

**Departures from a skill's convention.**
- The pocket-depth rule is read for through profile cuts (12mm against the 10mm notch), not as a pocket.
- No heads item applies: the screw heads sit on the drawer's inside, not on this part.
- Loads: the grip's underside carries `load="+y"` (fingers pull the bar outward). Each foot face carries `load="+y"` (the drawer front bears on the feet when the drawer is pushed shut). When the drawer is pulled open the screws carry the force in tension, on the hole-pattern port `fixings`. I could not state a pull-off load on the feet without the load-on-brace case ("pulls the part off the face"), which I did not try, so this is an assumption.

## Check items

- `designing-an-object/intake`: **holds**. The docstring's Intake block and its "assumed" line mark each item given or assumed: purpose, load, plain or fancy, constraints.
- `designing-an-object/options`: **holds**. The docstring lists 3 options, the chosen one, and why. Both plausible structures are modelled (`parts/drawer_pull.py`, `parts/drawer_pull_posts.py`) and the why cites the `aicad compare` numbers above. The sheet is in `out/compare/compare.png` and `out/compare/compare.md`.
- `designing-an-object/pieces`: **holds**. One Part for a one-piece object. `aicad inspect parts/drawer_pull.py` shows "process cnc (project default) material aluminium_6061".
- `designing-an-object/loads`: **holds**. `aicad inspect` shows:
  - `grip -> profile.side[under] load +y`;
  - `front_l`/`front_r -> side[foot_l]`/`side[foot_r] load +y`;
  - `fixings` (a hole pattern, `hardware M4`) with no load, and the load stated on the face ports at the same interface.
  There is no load-unsupported warning. See Design for the tension caveat.
- `designing-an-object/skills-answered`: **holds**. This section answers all of them.
- `designing-an-object/checks-pass`: **holds**. 17/17 checks, no warning, no allow() used; `aicad test` passes.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. See the Design departures above.
- `fitting-parts/from-mating-part`: **holds**. The tapped holes are `Holes(self.screw.d - self.pitch, ...)`, sized from M4 less its pitch (tap drill 3.3mm), and the check "holes: the tap drill is the screw's diameter less its pitch" passes. Measured: `drawer_pull.tapped_holes[0].wall.diameter = 3.3mm`. The drawer front's 4.5mm clearance holes belong to the drawer, not this part (BOM line).
- `fitting-parts/plug-envelope`: **not applicable**. There is no connector.
- `fitting-parts/reach`: **not applicable**. There is no plug, and the build has no opening-too-small warning.
- `fitting-parts/bearing-seat`: **not applicable**. There is no bearing.
- `fitting-parts/insert-boss`: **not applicable**. There is no heat-set insert or self-tap boss; the thread is tapped in solid aluminium. The wall beside the hole is (12 - 3.3)/2 = 4.35mm, covered by the check "every hole wall is at least 0.8mm of metal".
- `fitting-parts/press-stated`: **not applicable**. There is no press fit.
- `fitting-parts/sliding-fit`: **not applicable**. Nothing slides or drops in.
- `machining-parts/stock`: **holds**. The docstring names the stock: 12 x 40mm 6061 flat bar, 180mm long. The checks "stock: ... thickness is the stock's (12mm, not machined)", "stock: the projection fits the bar's 40mm with 1mm or more to machine" and "stock: 10mm or more of end margin each end" all pass.
- `machining-parts/setups`: **holds**. The docstring has a Setups paragraph with 2 setups. Each gives its clamped faces (the end margins under toe clamps; the 12mm faces in a vice), its datum (the stock's underside; the top edge), and why nothing is cut through a clamped face. There are no undercuts.
- `machining-parts/inside-corners`: **holds**. Check "inside corners: 4mm round, 1.3 times the 6mm cutter's radius and a third of the 12mm cut" passes. The four inside corners carry `.fillet(self.corner)`; the top render shows them.
- `machining-parts/pocket-depth`: **holds**. Checks "outline cut: 12mm deep, at most 4 times the narrowest notch's width", "the end notches clear the 6mm cutter (10mm wide)" and "tapped hole: drilled depth at most 4 times its diameter" pass. The hole is 9mm deep against a 13.2mm limit; `tapped_holes[0].bottom.center = (-64, 9, 6)`.
- `machining-parts/walls`: **holds**. `min_wall(0.8*mm)` is in `checks()` and passes.
- `machining-parts/holes`: **holds**. Tap drill 3.3mm (M4 less its 0.7mm pitch). Thread 7mm = 1.75 times the diameter, checked as 1.5 to 2 times. The thread is named on `port("fixings", ..., hardware=M4)` and in the docstring; the thread engaged by the 25mm screw through the 19mm front is 6mm = 1.5 times, within the thread (checked).
- `machining-parts/heads`: **not applicable**. The M4 screw heads bear on the drawer's inside face, not on this part, so nothing is recessed here. This part's hole entries get a 0.5mm chamfer (the `entry` and `entry_r` features).
- `machining-parts/tolerances`: **holds**. No fit tighter than the default (about +-0.1mm) is used, and the docstring says so. `project.toml [fits]` is set to the machined values (clearance 0, press -0.015mm, close 0.01mm) though none is used.
- `machining-parts/edges`: **holds**. 8 vertical outside corners get `corner_break_0..7` (0.5mm), and `edges_back`/`edges_front` break both flat faces' edges. Both tapped holes' entries are chamfered (`entry`, `entry_r`). The check "the edge break is 0.2 to 0.5mm" passes. See `out/drawer_pull-right-section-yz-64mm.png`, where the entry chamfer and the broken edges show.
- `machining-parts/turned`: **not applicable**. It is a milled part.
- `machining-parts/standard`: **not applicable**. No published standard fixes any dimension. The 128mm spacing is the user's, and M4 and the ISO 261 pitch are only the tap-drill source.

## Measurements

- About 160mm long: `aicad measure parts/drawer_pull.py "bbox(drawer_pull)"` gives size (160mm, 38mm, 12mm), x from -80 to 80.
- 128mm spacing:
  - `aicad measure parts/drawer_pull.py "drawer_pull.tapped_holes[0].wall.center" "drawer_pull.tapped_holes[1].wall.center"` gives (-64, 4.75, 6) and (64, 4.75, 6). The centres are 128mm apart, with the holes on the 12mm feet's axes (z=6).
  - `distance(...wall, ...wall)` between the two hole walls reads 124.7mm, which is the nearest-wall distance, not the centre distance.
- 19mm drawer front: the engagement is the param 25mm - 19mm = 6mm. It is not measured on the model, since the front is not modelled. The check "the screw through the 19mm drawer front engages 1.5 to 2 times its diameter and stops short of the thread's end" passes.
- Fingers behind the bar: `aicad measure parts/drawer_pull.py "distance(drawer_pull.grip, drawer_pull.front_l)"` reads 26.39mm. This is the nearest distance, which includes the 0.5mm break on the foot's edge; the straight gap is 26mm (38 - 12).
- Mass: `mass(drawer_pull)` = 82.12g.

## Friction

- Wanted: one port on both feet faces. Had to write: two ports, `front_l` and `front_r`. Fix: let `port()` take a list of faces, or document that it takes one (the error was clear).
- Wanted: break all the outside edges in one Chamfer. Had to write: 8 corner Chamfers via `self.add` in a loop, plus 2 Chamfers for the flat faces, plus 2 for the hole entries (12 features). Fix: an `edges_of=part` or "all outside edges" selector, and a README note that `edges_of` takes one face and a list of features is refused.
- Wanted: measure a hole's depth and a pattern instance's centre directly (`tapped_holes[0].center`). Had to write: `.wall.center` and `.bottom.center` (found from the `not-measurable` message). Fix: a `.depth` property on a Holes instance, and `.center` working on an instance.
- Wanted: a `check()` that reads the built model (the 128mm spacing from the hole centres). Had to write: param arithmetic, with the real evidence in `aicad measure`. Fix: show a `measure`-style expression usable inside `checks()` (only `gap()` is documented there).
- Wanted: guidance for clamping bar stock when the profile cuts away the edges you would grip (tabs, end margins). The skill's worked setups paragraph is a plate in a vice, and its datum text only shows a pillow block. Had to write: my own reasoning (end margins with toe clamps and tabs). Fix: a worked example for flat bar with tabs, in `machining-parts/resources/decisions.md`.
- Wanted: the pocket-depth rule's meaning for a through-profile cut or an open notch. Had to write: I read it as cut depth against the notch width and said so in the check name. Fix: one sentence in the skill.
- Wanted: how to state a drawer pull's load, which is tension through screws. The `load=` guidance covers pushes and hangs against walls. Had to write: "+y" on the grip's underside and on the feet faces, with a docstring caveat. Fix: a worked example in `designing-an-object/resources/decisions.md` or `mounting-and-bracing` for a part that is pulled off its face by screws, saying what to state on the face and on the hole pattern.
- Wanted: `aicad compare` to show the checks side by side and all param differences. It truncated them ("... 9 more param differences") and gives only counts ("17/17" against "8/8"). Fix: list the check names, or a `--full` flag.
- Wanted: to know whether an option file belongs in `parts/` when it builds (the skill says only that one that cannot build stays out). I put `drawer_pull_posts.py` in `parts/`, where `aicad test` builds it as a second main part, so it needs its own `checks()`. Fix: say where a buildable option goes and whether `aicad test` expects meaningful checks from it.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/drawer_pull-1/project/out/drawer_pull-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/drawer_pull-1/project/out/drawer_pull-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/drawer_pull-1/project/out/drawer_pull-top.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/drawer_pull-1/project/out/drawer_pull-right-section-yz-64mm.png` (section through the tapped hole in the +x foot)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/drawer_pull-1/project/out/drawer_pull-top-section-xy-6mm.png` (the profile at mid-thickness)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/drawer_pull-1/project/out/compare/compare.png`, `compare.md`