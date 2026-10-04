# Electronics case with a 40mm fan (session fan_mount-1): fdm, PETG

## Result

- **Builds:** yes. `aicad build parts/fan_case.py` is ok. `aicad test` passes (1 part).
- **Checks passing:** 28/28. The 28 are the project's original 14 plus 14 new ones:
  - fan clearances: `no_interference` of the fan against the case, the board, the lid and the plug;
  - the fan's floor lift, the 5mm clear of the board's end, the M3 screw length, and the 5mm clear of the lid bosses;
  - the opening: its roof leaves 2mm under the rim, it stays above the floor, its flat is a bridge of 10mm or less, and 1.2mm of web is left to each screw hole;
  - the two "stays" checks: the bench screws (136 x 66mm) and the board (centre at x = -17.5mm).
- **Warnings:** one, `potential-overhang` on `case.fan_hole.side[2]`, allowed narrowly by `self.allow("potential-overhang", on=self.fan_hole, reason=...)` at `parts/fan_case.py:252`. It is the 8mm flat roof of the fan opening, a bridge under the 10mm typical. A full 45deg point on the 38mm bore would stand 26.9mm above the opening's centre and pass the rim: the cavity is only 45.5mm high. There are no other warnings and no info lines. No `deprecated` diagnostics.
- **Edit->build cycles:** 7 on the main part, plus 3 builds of the option file.
  1. Fan part and case opening added. The build gave a `load-unsupported` warning on `case.fan_wall`, because no fan was in the assembly yet. Fixed by adding the fan.
  2. Fan joined by its pattern. It sat 1mm low (z 1.2 to 41.2). I found it with `measure bbox(fan)`. The inner face's offsets run from the outer face's centre, so I used `height/2`, not `(wall+height)/2`. My `sed -i` then failed on macOS, and I redid the edit in Python.
  3. Checks added with a floor port. That gave a `port-obstructed` warning, because standoffs and bosses stand on the floor face and the port was only a `gap()` reference.
  4. Floor and underside ports removed. The fan's lift became a param check.
  5. Docstring: intake, options and fan convention.
  6. Docstring numbers corrected: 2.6 to 2.4mm of wall above the opening, 22g to 20g (`mass(fan)` = 20.09g).
  7. Comment and line-length tidy-up, with no geometry change.
  - Option file: `reference-cardinality` error (the lid's `plate.top` is split by the notches), then `bad-feature-args` (`Holes.through` takes no datum), then ok. The fix was holes through `plate.bottom` and a `Datum.frame` seat for the fan.
- **Skills the final build lists:** designing-an-object, designing-for-fdm, fitting-parts, housing-electronics, mounting-and-bracing. I also read `working-to-a-standard`, although no build lists it.
- **Matches the conventional design:** yes. A fan on a printed enclosure is conventionally an opening through a wall, sized from the fan's bore. It is screwed with clearance screws and nuts, not threaded into the print, and it is its own bought-in part. The language covered it. Two small gaps were friction, not blockers (below).

## Design

The user's words are in the part's docstring, each line marked given or assumed. The docstring covers intake, options, the fan convention and the bill of materials.

Pieces:
- **`ControlBoard`**: process none, fr4. Unchanged. Jointed to the standoffs by its hole pattern.
- **`Case`**: fdm, PETG (project default). Unchanged except for the fan opening, the four M3 clearance holes (3.7mm, `clearance(M3)`) and the ports `fan_screws` and `fan_wall`. The fan opening and holes are in the +x end wall.
- **`Lid`**: fdm, PETG. Unchanged. Screwed to the case's heat-set inserts.
- **`Fan`** (new): process none, material `fan`, bought in, 40 x 40 x 10mm, 32mm hole pitch, 38mm bore. Jointed to the case by `joint(case.fan_screws, fan.mount)`. It is held by four M3 x 16 screws from outside through the 2mm wall and the fan, with an M3 nut on each, on the fan's board side.
- **`Plug`** (a tool): unchanged. It cuts the USB-C opening.
- **`FanCase`** (assembly): places everything.
- **`project.toml`:** I added a `[materials.fan]` entry, density 4.7g/cm3, an effective value so the modelled frame weighs about the fan's 20g.

What stayed fixed, measured identical before and after:
- The four foot holes at (±68, ±33), 4.8mm.
- The board holes at (-53.5, ±23.5) and (18.5, ±23.5).
- The pcb bbox, min (-57.5, -27.5, 10), max (22.5, 27.5, 29.6).
- The case body 120 x 80mm.

The fan sits inside, so the outside is not changed.

Options (`aicad compare --option "wall parts/fan_case.py" --option "lid options/fan_on_lid.py"`, sheet at `out/compare/compare.md`):

| option | mass | parts | checks | lints |
|---|---|---|---|---|
| wall mount (chosen) | 230.693g | 4 | 28/28 | 1 allowed |
| fan under the lid (`options/fan_on_lid.py`) | 230.101g | 4 | 11/11 | `load-across-layers` x1, `load-on-brace` x1, `unused-port` x2 |

- **Fan under the lid:** modelled, but it hangs from its screws and pulls the lid plate's layers apart. The fan's lead would also travel with the lid every time it comes off, and the lid comes off often.
- **Fan on the outside of the wall:** not modelled. It adds 10mm past the user's 120mm at that end, between the feet.
- **Fan on the back wall:** not modelled. It has the same 45.5mm height problem as the end wall and gives up the vents.
- **32mm pointed opening:** not modelled. It avoids the allow() but passes only about 71% of the bore's area.

Departures from a skill's convention:
- **Bridge allow:** designing-for-fdm prefers a pointed top over a bridge. The 38mm bore cannot take a full point in this cavity, so I used the 8mm flat bridge, allowed on the opening alone, with its span in the reason.
- **Fan clearance check:** fitting-parts says a drop-in part has its gap measured with `gap()` between face ports. The fan sits on a hole pattern, and a floor port is `port-obstructed` by the standoffs, so I used a param check plus `measure bbox(fan)` (min z 2.2mm, floor top 2mm).
- **No finger guard:** the fan has none, stated as assumed in the docstring.
- **No fan header or lead path:** the fan's power and lead are the user's, stated as assumed.

## Check items

- `designing-an-object/intake`: **holds**. The docstring's "Intake (the fan's, then the case's as it was)" lists purpose, load, plain or fancy, direction, fixings and constraints, each marked given or assumed. The original intake is kept under "The case as it was".
- `designing-an-object/options`: **holds**. "Options considered for the fan" lists five options, with the two plausible structures both modelled. It cites the compare numbers above (230.693g and 28/28 against 230.101g and 11/11 with two warnings), and the sheet is at `out/compare/compare.md`.
- `designing-an-object/pieces`: **holds**. One Part per piece: ControlBoard (none, fr4), Fan (none, fan), Case and Lid (fdm, petg), Plug (tool). `FanCase` is the Assembly and has no body of its own.
- `designing-an-object/loads`: **holds**. `aicad inspect` shows:
  - `fan.seat` load +z (up);
  - `case.fan_wall` load -z (down);
  - `pcb.underside` up;
  - `case.clamp` down.
  The fan's hole-pattern port `fan.mount` takes no load. The load is stated on the face ports at the same interface, `fan.seat` and `case.fan_wall`. The build has no `load-unsupported` and no `load-unstated` warning. The lid is a closure, so it states none.
- `designing-an-object/skills-answered`: **holds**. This section answers every item.
- `designing-an-object/checks-pass`: **holds**. The build is ok with 28/28 checks, `aicad test` passes, and the one warning is allowed on its feature with a reason (`parts/fan_case.py:252`).
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. This section and the docstring state the departures.
- `designing-for-fdm/orientation`: **holds**. The docstring says the base floor goes down, feet flat on the bed, lid outside face down. The model is in that orientation: `bbox(fan_case)` min z is 0mm. The end wall prints upright with the fan opening in it.
- `designing-for-fdm/layers`: **holds**. Nothing bends, hooks or flexes. The fan's 20g load runs down the wall as a column to the floor, and there is no `load-across-layers` warning. The lid-hung option does trigger that warning, which is a reason it was rejected.
- `designing-for-fdm/bed-face`: **holds**. `out/fan_case-bottom.png` shows a flat floor with the four feet flush. Nothing is below z = 0; `bbox(case.body)` min z is 0mm.
- `designing-for-fdm/overhangs`: **holds**. The only `potential-overhang` is the allowed bridge below. There are no other overhangs. The opening's 45deg sides, the USB-C point and the vent points are pointed, not flat.
- `designing-for-fdm/round-tops`: **holds**.
  - The 38mm opening has 45deg sides rising from the round to an 8mm flat (`fan_opening()`).
  - The screw holes are 3.7mm, under 5mm.
  - The vents and the USB-C opening are pointed (existing).
- `designing-for-fdm/bridges`: **holds**. There is one flat roof, the opening's 8mm flat. It is covered by `self.allow("potential-overhang", on=self.fan_hole, reason=...)` with the span in the reason. The check "the fan's opening roof's flat is a bridge of 10mm or less (typical)" passes.
- `designing-for-fdm/walls`: **holds**. `min_wall()` is in `Case.checks`, passes, and there is no thin-wall warning. The wall is 2mm. The checks keep 2.4mm of wall above the opening (`bbox(case.fan_hole)` z top 45.07mm under a 47.5mm rim) and 1.8mm of web between each screw hole and the opening.
- `designing-for-fdm/hollow`: **not applicable**. The floor is a wall like the others (a `Shell`), as housing-electronics has it.
- `designing-for-fdm/corners`: **holds**. Nothing new is on a load path. The 20g fan hangs on screws through a 2mm wall. The existing feet keep their 1mm root fillets.
- `designing-for-fdm/flex`: **not applicable**. Nothing flexes.
- `designing-for-fdm/bed-chamfer`: **holds**. `self.bed_edge = Chamfer(0.4mm, edges_of=body.bottom)` (`parts/fan_case.py:257`) and the lid's (line 311). The fan opening is not on the bed face.
- `designing-for-fdm/standard`: **holds**, with a caveat. The fan's 32mm pitch, 38mm bore and 3.5mm holes are named `Fan` params, each marked typical and "check the fan's drawing". I read no published document, so I marked them typical and not as standard. The user should confirm them against their own fan.
- `fitting-parts/from-mating-part`: **holds**.
  - The fan screw holes are `Holes(clearance(self.fan_bolt))`; `measure case.fan_holes.wall.diameter` = 3.7mm.
  - The opening is sized from the fan's bore, passed as `fan_bore=self.fan.bore`.
  - The foot, insert and board holes are unchanged and use `clearance()` or `insert_hole()`.
  - The fan's own 3.5mm holes are the bought-in part's, typical.
- `fitting-parts/plug-envelope`: **holds**. `self.usb = Cut(self.case, by=self.plug)` (`parts/fan_case.py:345`), unchanged.
- `fitting-parts/reach`: **holds**. No `opening-too-small` warning in the build.
- `fitting-parts/bearing-seat`: **not applicable**. No bearing.
- `fitting-parts/insert-boss`: **holds**. The 9mm lid bosses and their insert holes are unchanged. The checks "about 2mm of wall round each insert" and "the self-tapping bosses' wall is at least the hole's diameter" pass. The fan uses through screws and nuts, so it has no boss.
- `fitting-parts/press-stated`: **not applicable**. No press fit.
- `fitting-parts/sliding-fit`: **holds**, with a caveat.
  - The lid's lip is 0.3mm clear: `measure distance(lid.lip_front, case.inside_front)` = 0.3mm, and the lip `gap()` check passes.
  - `no_interference` passes for board/case, lid/case, lid/board and lid/plug, and for fan/case, fan/board, fan/lid and fan/plug.
  - The fan's lift is a param (`fan_lift` 0.2mm) with the check "the fan's underside is 0.1 to 0.5mm over the floor". `measure bbox(fan)` min z = 2.2mm over the floor top at 2mm.
  - The fan's lift is a param check, not a `gap()`, because a floor port is flagged `port-obstructed`.
- `housing-electronics/board-part`: **holds**. `ControlBoard` is process "none", material "fr4", with `joint(self.case.board, self.pcb.mount, turn=0 * deg)` (`parts/fan_case.py:338`).
- `housing-electronics/standoffs`: **holds**. 8mm standoffs on the board's pattern with blind self-tap holes. The board's weight is stated on `pcb.underside` up. No `load-unstated` warning.
- `housing-electronics/connectors-declared`: **holds**. `pcb.usb` is a `Datum.frame` port with `hardware=USB_C`, and `joint(self.pcb.usb, self.plug.tip)` jointed the Plug.
- `housing-electronics/connector-flush`: **holds**. The plug counterbores down to the mouth with `counterbore=USB_C.tip_length`. `measure distance(pcb.usb, case.body.left)` = 2.5mm. The check "the counterbore reaches the socket's mouth" passes, and there is no `opening-too-small` warning.
- `housing-electronics/board-clearance`: **holds**. The check "the board is 0.5mm or more from every inner wall (typical)" passes, and `no_interference(pcb, case)` passes. The board is unmoved.
- `housing-electronics/lid`: **holds**. The lip has a 0.3mm clearance, measured as above. Four M3 screws go into 9mm bosses. `no_interference` passes for lid/pcb, lid/plug and lid/fan (`measure distance(fan, lid)` = 2.3mm).
- `housing-electronics/vents`: **holds**. `bbox(case.vents)` = 42 x 2 x 9mm in the back wall: 11 pointed slots, 2mm on 2mm webs, over the board (existing). With the exhaust fan they are the intake.
- `housing-electronics/walls`: **holds**. `min_wall()` passes and there is no thin-wall warning.
- `mounting-and-bracing/load-stated`: **holds**. `fan.seat` has `load="up"` (held against a wall, along the face) and `case.fan_wall` has `load="down"` (the fan's weight on the wall, along it). No `load-unsupported` or `load-on-brace` warning. The fan touches the wall face, so the face bears.
- `mounting-and-bracing/arm-under-shelf`: **not applicable**. No bracket, hook or shelf, and no `port-obstructed` warning.
- `mounting-and-bracing/brace-below`: **not applicable**. No brace.
- `mounting-and-bracing/arm-length`: **not applicable**. No shelf bracket.
- `mounting-and-bracing/wall-fixing`: **not applicable**. This is not a wall-mounted bracket. The fan has four M3 fixings, two rows, `fan_screws` hardware M3.
- `mounting-and-bracing/shelf-fixing`: **not applicable**. No shelf.
- `mounting-and-bracing/hanging`: **not applicable**. No cabinet or cleat.
- `mounting-and-bracing/print-orientation`: **holds**. The wall prints upright and the 20g load runs down it as a column to the floor. There is no `load-across-layers` warning, and the case is the printed part.

## Measurements

Run from `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/fan_mount-1/bin/aicad measure parts/fan_case.py --root <project>`.

- 120 x 80mm case, `"bbox(case.body)"`: min (-60, -40, 0), max (60, 40, 47.5), size 120 x 80 x 47.5mm.
- 50mm closed height, `"bbox(fan_case)"`: min (-78, -40, 0), max (78, 40, 50), size 156 x 80 x 50mm. The 156mm width is the 120mm body plus the existing feet.
- Lid, `"bbox(lid)"`: z 44.5 to 50mm.
- 40mm fan, `"bbox(fan)"`: min (48, -20, 2.2), max (58, 20, 42.2), size 10 x 40 x 40mm, centre (53, 0, 22.2).
- Fan opening, `"bbox(case.fan_hole)"`: size 2 x 38 x 41.87mm. The opening is 38mm wide, z 3.2 to 45.07mm.
- Fan screw holes, `"case.fan_holes.wall.diameter"` = 3.7mm.
- Mounting holes unchanged, `"case.mount_holes[i].wall.center"`: (-68, -33, 2.7), (-68, 33, 2.7), (68, -33, 2.7), (68, 33, 2.7). Diameter 4.8mm. The same as the baseline measured before editing.
- Board unchanged, `"case.board_holes[i].bottom.center"`: (-53.5, ±23.5, 4) and (18.5, ±23.5, 4). `"bbox(pcb)"` min (-57.5, -27.5, 10), max (22.5, 27.5, 29.6). `"pcb.holes[0].center"` = (-53.5, -23.5, 10.8). All identical to before.
- Fan to board, `"distance(fan, pcb)"` = 25.5mm.
- Fan to lid bosses, `"distance(fan, case.bosses[2].side)"` and `"distance(fan, case.bosses[3].side)"` = 10.5mm each.
- Fan mass, `"mass(fan)"` = 20.09g. `mass(fan_case)` = 230.693g (it was 213.751g before the fan).
- Lid lip, `"distance(lid.lip_front, case.inside_front)"` = 0.3mm.
- USB-C mouth, `"distance(pcb.usb, case.body.left)"` = 2.5mm.

## Friction

- Wanted: to place a hole pattern through the lid's inside face for the lid-hung option. Had to write: holes through `plate.bottom` and a `Datum.frame` seat for the fan, with the fan jointed by its face. `Holes.through` refuses a datum (`bad-feature-args`) and a face split by the notches (`reference-cardinality`). Fix: let `Holes.through` take a `Datum.frame`, or name the face the notches split.
- Wanted: a `gap()` from the fan's underside to the floor. Had to write: a param check plus `measure bbox(fan)`. The floor's inner face is `port-obstructed` by the standoffs and bosses when I used it as a `gap()` reference, which is a misfire for a port that only measures. Fix: let the `port-obstructed` lint ignore a face port used only by a `gap()`, or let a `gap()` take a `distance()`-style path without a port.
- Wanted: to measure one hole of a multi-position `Holes` (the fan holes, `Holes(at=[...])`). Had to write: only the aggregate `case.fan_holes.wall.center` (the centroid) and `.diameter`. The 4-instance feet pattern gave per-hole `mount_holes[i].wall.center`, but `Holes(at=[...])` does not. Fix: index `Holes(at=...)` instances like patterns.
- Wanted: to place the fan's holes on the inner face of a `Shell` from that face's real centre. Had to write: offsets from the outer face's centre (`height / 2`). The README and `aicad help features` say offsets run from the face's centre, and for `inner(...)` that centre is the original face's, not the inner face's. I found the 1mm error only by measuring. Fix: say so in `aicad help features` or `aicad help frames`, in the `Shell` entry.
- Wanted: a fan or other bought-in plastic part in the catalog (no fan, `aicad catalog fan` finds nothing), with its density. Had to write: a `Fan` part and an invented effective density in `[materials.fan]`. Fix: a catalog of common bought-in modules (fans, headers), or guidance on a bought-in part's density.
- Wanted: to state a load on a part carried along a wall face. The housing and fitting guidance covers a board on standoffs, but the "hung along a face" case only appears in `designing-an-object/resources/decisions.md` and the lint text. The working pair was `"up"` on the fan's wall face and `"down"` on the wall (θ = 90deg, which passes), but nothing says what mapping to use for a part modelled with its axis along x. Fix: an example in `mounting-and-bracing` of a small part held to a vertical wall by screws.
- Wanted: `.gitignore` containing exactly the brief's two lines. The existing file also holds `__pycache__/`, which I left (the task said to keep what was not asked to change). Fix: the brief and the starting project should agree.
- `aicad compare` has no example in the skill for a subclass option that imports from `parts/` (`from parts.fan_case import ...` worked from `options/`). Fix: one line in the skill saying that it works.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/fan_mount-1/project/out/fan_case-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/fan_mount-1/project/out/fan_case-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/fan_mount-1/project/out/fan_case-right.png` (the end wall with the fan opening and screw holes)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/fan_mount-1/project/out/fan_case-bottom.png` (the bed face, feet flush)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/fan_mount-1/project/out/fan_case-iso-section-xz.png` (through the USB-C opening and the fan opening, y = 0)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/fan_mount-1/project/out/fan_case-iso-section-xz-16mm.png` (through the fan's screw holes, y = 16)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/fan_mount-1/project/out/fan_case-right-section-yz-53mm.png` (through the fan: its holes aligned, clear of the bosses)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/fan_mount-1/project/out/fan_case-iso-section-xy-22.2mm.png` (through the fan's centre height)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/fan_mount-1/project/out/compare/compare.png` and `compare.md` (the two fan options side by side)

Files changed, all inside the project: `parts/fan_case.py`, `project.toml`, and the new `options/fan_on_lid.py`. Nothing was committed.