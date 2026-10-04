# Drawer pull (session drawer_pull-2): CNC, 6061 aluminium

## Result

- **Builds:** yes. `aicad build parts/drawer_pull.py` is ok with no error and no `deprecated` diagnostic. `aicad test` passes (2 parts: `drawer_pull.py` and the option `drawer_pull_slotted.py`).
- **Checks passing:** 14/14 (the main part's checks):
  - `min_wall(0.8mm)`.
  - Stock thickness is a stock size.
  - Profile fits the 50 x 170mm piece with a 5mm vice margin.
  - Inside corners at least 1.3 times the cutter's radius and a third of the depth.
  - Pocket depth at most 4 times its width.
  - Drilled depth at most 4 times the tap drill.
  - Tap drill is 3.3mm.
  - Thread is 1.5 to 2 times the diameter.
  - Drill goes deeper than the thread.
  - M4 x 25 engagement through the 19mm front.
  - Screws 128mm apart.
  - Leg walls beside the hole.
  - Finger gap at least 25mm.
  - Bar bending stress under 150N below a quarter of the 6061-T6 yield.
- **Warnings:** 2 x `load-on-brace`, on `drawer_pull.drawer_a` and `drawer_pull.drawer_b`, allowed with `self.allow(..., on=port, reason=...)`. A pull hangs from its screws when it opens the drawer, so the drawer front's reaction on each foot points away from the foot's face (-x). The lint's case is a bracket upside down with its brace above, which does not apply here. I did not change the load to make the lint go away.
- **Edit->build cycles:** 9 on the main part, plus about 6 on the option file.
  - Cycle 1 failed with `feature-failed chamfer d=0.5mm failed` on `edges_top`. I found the fix by removing the 0.5mm `.fillet()` calls I had put in the sketch at the feet. The top chamfer then built, and the feet's vertical edges became four `Chamfer(edges_between=(foot, leg))`.
  - The other main-part cycles added the chamfers, ports, allows and checks, cleaned up two checks, and edited the docstring three times.
  - Option file failures:
    - `import-error`: `from drawer_pull import` fails. The enclosure example's `from parts.pcb import` fixed it.
    - `reference-cardinality`: the slot split the foot face in two.
    - `bad-feature-args`: `Holes.through(Datum)` is refused.
    - The fix was to drill the holes before cutting the slot.
- **Skills the final build lists:** designing-an-object, fitting-parts, machining-parts, mounting-and-bracing.
- **Matches the conventional design:** yes.
  - It is a straight bar on two legs, one piece milled from flat bar.
  - Sizes: 160mm overall, 128mm between screws, 40mm projection (28mm finger gap plus a 12mm bar).
  - Fixing: tapped M4 holes in the feet, screwed from inside the drawer.
  - Gaps: aicad has no threads, so the thread is named only on the ports and in the docstring. The screw length and engagement are params and checks, not geometry the build can verify.

## Design

**Piece.** One Part, `DrawerPull` (cnc, aluminium_6061), declared on the class and in `project.toml`. It joins its neighbours through two M4 x 25 screws that go through the drawer front and thread into the feet. The screws and the drawer front are not modelled; the screws are in the docstring's bill of materials.

**Shape.** A U-shaped profile lies in the horizontal plane and is extruded 12mm, the stock thickness.
- The bar is 160 long and 12 thick.
- Two legs of 16mm width are centred at y = +-64, so the screws are 128mm apart.
- The bar's ends overhang the legs by 8mm.
- The legs are 28mm long, which is the finger gap.
- The four inside corners are R4 (a 6mm cutter x 1.3, and a third of the 12mm depth).
- The bar's four outside corners are R2.
- The top and bottom perimeter edges, the feet's vertical edges and the tap entries are chamfered 0.5mm.
- Each foot has an M4 tap drill of 3.3mm (the screw's d less the 0.7mm pitch), 10mm deep, to be tapped 8mm.

**Options.**
1. One-piece U milled from 12mm flat bar (chosen).
2. A 40 x 12mm bar with the gap between the legs slotted from the foot side in one setup (`parts/drawer_pull_slotted.py`, modelled and compared).
3. A round bar with two turned posts: three pieces and two more joints for a look the user did not ask for. Not modelled.

**Compare.** `aicad compare parts/drawer_pull.py --option "slotted parts/drawer_pull_slotted.py"` gives:
- Both have a 40 x 160 x 12mm envelope.
- Mass is 90.8g for the chosen design against 105.3g for the slotted option.
- Chamfers are 8 against 1, and Extrudes 1 against 2.
- Every check passes in both.

Option 2's legs are the bar's 24mm ends, with no overhang, so part of the mass difference is that geometry and not only the corners. I chose 1 for three reasons:
- its leg roots are R4, a corner the cutter makes, where option 2's roots are square;
- it is lighter, and plainer as a 160mm pull on 128mm spacing is usually drawn;
- it is one piece with no joints.

The cost is a second setup for the holes, where option 2 needs one. Option 2 is the fallback if the shop wants one setup.

**Departures from a skill's convention** (also in the docstring):
- **Load direction.** Skills ask for a load pressing square into its face. The pull's real load is tension through the screws, so `drawer_a` and `drawer_b` state -x and `load-on-brace` is allowed narrowly. `grip` states +x, square into the bar's inside face.
- **Thread engagement.** 6mm, which is 1.5 times the diameter, the low end of the 1.5 to 2 times rule. M4 x 25 is the stock length for a 19mm front.
- **Counterbore.** None, because the heads are in the drawer, not in the pull.

## Check items

**designing-an-object**
- `designing-an-object/intake`: **holds**. The docstring of `parts/drawer_pull.py` records purpose, load, plainness, length, spacing, fixing, drawer thickness, finger gap, process and material, each marked given or assumed.
- `designing-an-object/options`: **holds**. Three options and the chosen one are in the docstring. 1 and 2 are both modelled, and the why cites the `aicad compare` numbers above.
- `designing-an-object/pieces`: **holds**. A one-piece object is one Part, with process and material declared. `aicad inspect` shows `process cnc (own)  material aluminium_6061 2.7g/cm³ (own)`.
- `designing-an-object/loads`: **holds**, with an allow.
  - `aicad inspect` shows `grip` load +x, `drawer_a` load -x and `drawer_b` load -x.
  - The hole ports `screws_a` and `screws_b` carry `hardware=M4` and no `load=`. The load sits on the foot face ports at the same interface.
  - There is no `load-unsupported` warning.
  - `load-on-brace` is allowed on the two drawer ports, with the reason above.
- `designing-an-object/skills-answered`: **holds**. Every item of the four skills is answered below.
- `designing-an-object/checks-pass`: **holds**. `aicad build` gives `ok — 14 checks passed` with two allowed warnings, and `aicad test` gives `ok — 2 parts passed`.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. See the departures above and the docstring's "Departures" list.

**fitting-parts**
- `fitting-parts/from-mating-part`: **holds**. The tap drill is `self.screw.d - self.pitch` (3.3mm, line `tap = self.screw.d - self.pitch`), sized from the M4 screw. `aicad measure parts/drawer_pull.py "drawer_pull.holes_a.wall.diameter"` gives 3.3mm. The drawer front's 4.5mm clearance holes belong to the cabinet maker, not this part.
- `fitting-parts/plug-envelope`: **not applicable**. There is no connector or plug.
- `fitting-parts/reach`: **not applicable**. There is no Plug, and the build has no `opening-too-small` warning.
- `fitting-parts/bearing-seat`: **not applicable**. There is no bearing.
- `fitting-parts/insert-boss`: **not applicable**. There is no heat-set insert or self-tapping boss. The holes are tapped in aluminium.
- `fitting-parts/press-stated`: **not applicable**. There is no press fit.
- `fitting-parts/sliding-fit`: **not applicable**. Nothing slides or drops in.

**machining-parts**
- `machining-parts/stock`: **holds**.
  - The docstring names 12mm 6061 flat bar, 50mm wide, cut 170mm long.
  - Two `check()`s keep the sizes within it: "12mm flat bar is a stock thickness" and "the profile fits the 50 x 170mm piece with 5mm of margin".
- `machining-parts/setups`: **holds**.
  - Two setups, named in the docstring.
  - Setup 1: the bar lies flat, gripped by its long sides in the vice (5mm margin), datum the underside, cutter from the top.
  - Setup 2: the pull stands on its back face, gripped by the stock's top and underside in soft jaws, drilling down into the feet.
  - No undercut.
- `machining-parts/inside-corners`: **holds**. The four inside corners are R4, in the check "inside corners: at least 1.3 times the cutter's radius and a third of the 12mm depth". The render `out/drawer_pull-top.png` shows the R4 roots.
- `machining-parts/pocket-depth`: **holds**. Two checks:
  - "pocket depth: ... 12mm deep, at most 4 times its 28mm width".
  - "drilled hole depth: at most 4 times the tap drill's diameter" (10mm against 13.2mm).
- `machining-parts/walls`: **holds**. `min_wall(0.8 * mm)` is in `checks()` and passes. A further check keeps 6mm of metal beside the hole.
- `machining-parts/holes`: **holds**.
  - Tap drill 3.3mm (checked).
  - Thread 8mm, which is 2 times the diameter (checked).
  - Drilled 10mm.
  - `self.port("screws_a", self.holes_a, hardware=self.screw)`, and the thread named in the docstring.
- `machining-parts/heads`: **not applicable**. The screw heads sit on the drawer's inside, so the pull has no head seat.
- `machining-parts/tolerances`: **holds**. Nothing is tighter than the shop's default of about +-0.1mm. `project.toml` sets `[fits] clearance = "0mm"`, `press = "-0.015mm"`, `close = "0.01mm"`, and no feature uses a fit.
- `machining-parts/edges`: **holds**.
  - Chamfer 0.5mm on `body.end` and `body.start`, so every top and bottom perimeter edge.
  - Chamfer 0.5mm on the four feet vertical edges.
  - Chamfer 0.5mm on both tap entries (`entry_a` and `entry_b`).
  - R2 on the bar's four outside corners.
- `machining-parts/turned`: **not applicable**. The part is milled.
- `machining-parts/standard`: **not applicable**. The 128mm spacing is a trade convention, not a published standard.

**mounting-and-bracing**
- `mounting-and-bracing/load-stated`: **holds**, with an allow. `grip` +x, `drawer_a` and `drawer_b` -x, as above. There is no `load-unsupported` warning. The two -x loads are the pull-off case, allowed narrowly.
- `mounting-and-bracing/arm-under-shelf`: **not applicable**. There is no arm or shelf. No `port-obstructed` fires.
- `mounting-and-bracing/brace-below`: **not applicable**. It is not a bracket.
- `mounting-and-bracing/arm-length`: **not applicable**. There is no shelf.
- `mounting-and-bracing/wall-fixing`: **not applicable**. It is not wall-mounted. It does have two fixings, one in each leg, 128mm apart, into a 19mm drawer front.
- `mounting-and-bracing/shelf-fixing`: **not applicable**. There is no shelf.
- `mounting-and-bracing/hanging`: **not applicable**. It is not a cabinet or rack.
- `mounting-and-bracing/print-orientation`: **not applicable**. The part is CNC, not printed.

## Measurements

All commands are `aicad measure parts/drawer_pull.py "<expr>" --root <project>`.

- **About 160mm long:** `bbox(drawer_pull)` gives size (40, 160, 12)mm, min y -80 and max y 80. Length is 160mm.
- **128mm screw spacing:**
  - `drawer_pull.holes_a.wall.center` = (5.25, -64, 6).
  - `drawer_pull.holes_b.wall.center` = (5.25, 64, 6).
  - The hole axes are at y = -64 and +64, so 128mm apart.
- **Hole size:** `drawer_pull.holes_a.wall.diameter` = 3.3mm (M4 tap drill).
- **Hole depth:** `drawer_pull.holes_a.bottom.center` = (10, -64, 6), so the hole is 10mm deep from the foot face at x = 0.
- **19mm drawer front:** screw 25mm less 19mm leaves 6mm engaged, inside the 8mm thread and 10mm drill. This is the check "screw: M4 x 25 through the 19mm (given) drawer front ...", which passes.
- **Fingers behind the bar:** `drawer_pull.body.side[grip].center` = (28, 0, 6), and the foot face is at x = 0, so the gap is 28mm. The back face is at x = 40, so the bar is 12mm thick.
- **Mass:** `mass(drawer_pull)` = 90.79g.

## Friction

- Wanted: `Holes(...).through(Datum)` for a two-hole pattern across a face that a later cut splits in two. Had to write: drill first, then cut the slot. Fix: let `through()` take a Datum or a pattern of faces, or let `reference-cardinality` suggest ordering the holes before the cut.
- Wanted: a 0.5mm vertical edge break in the sketch (`.fillet(0.5mm)`) plus a top-edge `Chamfer(edges_of=end)`. Had to write: no sketch fillets, and four `Chamfer(edges_between=(foot, leg))`. `feature-failed chamfer d=0.5mm failed` did not say why, and I found the cause by bisecting. Fix: say which edge or neighbour fails, or document that a chamfer next to a sketch fillet of the same size fails.
- Wanted: state a pull's real load, tension through the screws, without a warning. Had to write: `allow("load-on-brace", on=port, reason=...)` on both feet. Fix: the skills say nothing about pulls and handles, or about loads that hang from fixings by design. A line in `mounting-and-bracing` or `designing-an-object` would settle it.
- Wanted: to know why `mounting-and-bracing` was listed. Had to write: nothing, since its items are all brackets and shelves. The build listed it as "load across grip, drawer_a, screws_a, screws_b" although `grip` states +x, square into its face. Fix: say what makes a load "across", and list the skill only for loads on a wall or shelf.
- Wanted: to split a design across files. Had to write: `from parts.drawer_pull import DrawerPull`. My first try, `from drawer_pull import ...`, gave `import-error`. Only the enclosure example shows the `parts.` form, so it is not in the README prose or the skills.
- Wanted: a check that reads the built geometry, for example the screw spacing from the holes. Had to write: param arithmetic only (`abs(self.spacing - 128mm)`), with the real evidence from `aicad measure`. Fix: let `checks()` call `distance()` or read a feature's centre. A `Holes` feature's `.center` is also not measurable, so the spacing needed two `wall.center` calls.
- Wanted: to check screw length against the drawer front. Had to write: `screw_len` and `drawer_t` params plus a check on `screw_len - drawer_t`. The screw is bought in, so nothing in the build ties the param to the hardware. This is not a defect, just a gap.
- Wanted: a compare that reports geometry differences. `aicad compare` lists only feature counts and mass, so it missed that my option 2's legs are 24mm wide against 16mm. I added that to the docstring by hand.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/drawer_pull-2/project/out/drawer_pull-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/drawer_pull-2/project/out/drawer_pull-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/drawer_pull-2/project/out/drawer_pull-top.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/drawer_pull-2/project/out/drawer_pull-top-section-xy-6mm.png` (through both tapped holes' axes)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/drawer_pull-2/project/out/drawer_pull-front-section-xz-64mm.png` (through the +y hole: 10mm deep, 0.5mm entry chamfer)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/drawer_pull-2/project/out/drawer_pull-top-section-xz-m64mm.png` (through the -y hole)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/drawer_pull-2/project/out/drawer_pull-iso-section-yz-5mm.png` (across both legs)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/drawer_pull-2/project/out/compare/compare.png` (option 1 against option 2)

Files: `project/parts/drawer_pull.py` (main part), `project/parts/drawer_pull_slotted.py` (option 2), `project/project.toml`, `project/.gitignore` (`out/` and `.aicad/`). There are no scratch files left.