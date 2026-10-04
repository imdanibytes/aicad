# Platform bed, raised 50mm (session bed_raise-2): none (workshop, hand tools), pine

## Result

- **Builds:** yes. `aicad build parts/platform_bed.py` prints "ok — 38 checks passed", with no diagnostics at all (so no `deprecated`).
- **Checks passing:** 38/38 (the project's 35 checks plus 3 I added for this change: footprint unchanged, slats unchanged, clearance under the rails = old 180mm + 50mm). `aicad test` passes: "parts/platform_bed.py ok — 38 checks passed; ok — 1 part passed".
- **Warnings:** none.
- **Edit->build cycles:** 3, none failed. The cycles were: legs/params/checks/docstring edit; then two docstring rewrites of the options paragraph. Each built clean. The cycle numbers do not count the risers option file or its compare run (that file is outside `parts/`).
- **Skills the final build lists:** designing-an-object, making-joints
- **Matches the conventional design:** yes. The raise is done as a maker would do it: longer legs (330 -> 380mm), everything else kept. The rails stay 150mm with their bolts, nut pockets, ledgers and slats keeping their place relative to the rails' tops, so the footprint, the slats and every other joint are unchanged.

## Design

Pieces, all pine, `process = "none"` (declared once in `[project]` of `project.toml`, as the project had it):
- 4 legs, 70 x 70 x 380mm (was 330mm): the legs stand on the floor (`foot` port, `load="up"`). The rails join each leg with a 12mm stub tenon in a mortise, plus a 3/8in bed bolt: a 7/16in hole through the leg with a 1in counterbore for the head, and a 1in nut pocket in the rail. The mortises and holes are written out with `Cut(leg, by=[rails, bolt paths])`.
- 2 side rails 1954 x 38 x 150mm and 2 end rails 954 x 38 x 150mm (with tenons), bolted to the legs and unchanged.
- 2 ledgers 1930 x 38 x 38mm, glued and screwed (4.5mm screw holes at 250mm centres) to the side rails' inside faces, unchanged.
- 13 slats 924 x 89 x 19mm, 150mm apart, each screwed to a ledger at both ends (`mattress` port, `load="down"`), unchanged.

What changed in the code, in `parts/platform_bed.py`:
- `leg_h` default is 380mm, and so is `Leg.height`'s default. The rails hang from the legs' tops, so every height derived from `leg_h` moved up by 50mm.
- The three new checks, with constants `RAISE`, `OLD_UNDER_RAILS` and `OLD_FOOTPRINT_*`.
- The docstring: the intake now has a "the change asked for" line, the convention numbers are updated (mattress top 550mm, slat tops 350mm), and the options paragraph is new.
- `options/platform_bed_risers.py` is new. It is kept out of `parts/` so `aicad test` does not build it.

Options for the raise:
- **Longer legs, chosen.** No new piece or joint, and nothing else in the frame changes.
- **50mm riser blocks under each foot.** Modelled in `options/platform_bed_risers.py` and compared. `aicad compare parts/platform_bed.py --option "was parts/platform_bed.py -o leg_h=330mm" --option "risers options/platform_bed_risers.py"` gives:

| Option | Size | Mass | Parts | Checks |
|---|---|---|---|---|
| chosen | 2070 x 1070 x 380mm | 36100.5g | 23 | 38/38 |
| was (330mm legs) | 2070 x 1070 x 330mm | 35561.5g | 23 | 37/38 |
| risers | 2070 x 1070 x 380mm | 36100.5g | 27 | 37/38 |

  The footprint and the mass come out the same, but risers add 4 loose pieces and a joint under each foot, and a block can slip or crush. In the compare, `was` fails only the raise check, because it is not raised. `risers` fails the same check because I wrote it to measure the leg alone and its legs stay 330mm.
- **Rails fitted higher on the same legs.** Considered and not modelled. The legs would stand up above the rails and slats' recess for no gain, and the mattress would sit 50mm lower between them.

Departures from a skill's convention:
- The rail-to-leg corner is a stub tenon plus bed bolt written out with `Cut`, not a wood-kit joint. making-joints' corner-joint item is aimed at boxes and carcasses, and the kit has no bed-bolt call.
- I read "the frame mustn't get any bigger" as the footprint (2070 x 1070mm, same spot in the room). The overall height grows by exactly the 50mm asked for.
- `.gitignore` has 3 lines (`out/`, `.aicad/`, `__pycache__/`), not the brief's two. It was like that when I got the project (26 bytes), so I kept it.

## Check items

- `designing-an-object/intake`: **holds**. The docstring records the purpose, what it carries, plain or fancy, and the constraints, each marked given or assumed. The new "the change asked for" line gives the 50mm raise, the footprint and the slats as given.
- `designing-an-object/options`: **holds**. The docstring lists the options with the chosen one and why. For the raise, the two plausible structures (longer legs, risers) were both modelled and the why cites the `aicad compare` numbers above (27 vs 23 parts, 36100.5g both, 2070 x 1070 x 380mm both). `out/compare/compare.png` and `out/compare/compare.md` hold the sheet.
- `designing-an-object/pieces`: **holds**. One Part per physical piece: 4 legs, 4 rails, 2 ledgers, 13 slats. The `PlatformBed` Assembly places them. Process and material are declared in `[project]` (none, pine).
- `designing-an-object/loads`: **holds**. `aicad inspect` shows 4 leg `foot` ports `load +z (up)` and 13 slat `mattress` ports `load -z (down)`. The build has no `load-unsupported` warning.
- `designing-an-object/skills-answered`: **holds**. Every Check item of both listed skills is answered in this section.
- `designing-an-object/checks-pass`: **holds**. The build is ok, 38/38 checks pass, `aicad test` passes, and there are no warnings.
- `designing-an-object/measured`: **holds**. See Measurements: the raise, the footprint and the slats are measured on the built model.
- `designing-an-object/explained`: **holds**. The Design section above, and the docstring, state the departures and why.
- `making-joints/corner-joint`: **not applicable**. A bed frame is not a box or carcass. Its leg-to-rail corners are stub tenons in mortises plus bed bolts, written out in `build()` (`Cut(leg, by=[...rails, ...bolt paths])`). There is no plain butt.
- `making-joints/plywood-corner`: **not applicable**. Everything is solid pine, with no plywood.
- `making-joints/bottom-groove`: **not applicable**. There is no box or drawer bottom.
- `making-joints/shelf-housed`: **not applicable**. There is no fixed shelf. The slats sit on named supports, the ledgers (`left_ledger`/`right_ledger`), which are glued and screwed to the rails.
- `making-joints/back-rebated`: **not applicable**. There is no carcass back.
- `making-joints/depth-limit`: **holds**. No groove, dado or rebate is cut with the kit, and the build has no `bad-joinery` error. The mortise depth is the 12mm tenon in 70mm legs.
- `making-joints/sliding-lid`: **not applicable**. There is no lid.
- `making-joints/hinged-lid`: **not applicable**. There is no lid.
- `making-joints/front-rail`: **not applicable**. There is no shelf front rail. The bed's rails are structural frame members, and their 125 to 200mm / 22 to 45mm sizes are checked by the existing `rails 125 to 200mm tall and 22 to 45mm thick` check.

## Measurements

- Raised by 50mm, so the clearance under the rails is now 230mm (was 180mm). `aicad measure parts/platform_bed.py "distance(platform_bed.leg_head_left.foot, platform_bed.left_rail)"` gives 230mm, from (-965,465,0) to (-965,465,230). `bbox(platform_bed.left_rail)` gives z 230 to 380mm, so the rail bottom is at 230mm (180mm before).
- Overall height 380mm (was 330mm): `bbox(platform_bed)` gives size (2070mm, 1070mm, 380mm), min z 0, max z 380mm.
- Frame no bigger: the same `bbox(platform_bed)` gives 2070 x 1070mm in plan, identical to the 2070 x 1070 x 330mm bbox measured before the edit. The check `the footprint is the old 2070 x 1070mm: the raise did not grow the frame` also passes.
- Slats unchanged: `bbox(platform_bed.slats[0])` gives size (89mm, 924mm, 19mm), the same as before (it was z 281 to 300mm and is now 331 to 350mm, moved up by the same 50mm). The check `the slats are the ones already bought: 924 x 89 x 19mm, 13 of them, 150mm apart` passes.
- Leg: `bbox(platform_bed.leg_head_left)` gives size (70mm, 70mm, 380mm).
- Mattress top: 380 - 30 + 200 = 550mm, inside the 450 to 640mm check.

## Friction

- Wanted: a section through the side rail's centre line (`--section xz:503`) to show the rail-to-leg bolt joint. Had to write: `xz:495`. At exactly the rail's mid-plane the rail drops out of the render and only the legs show. Fix: the section tool should keep or hatch a part whose mid-plane is the cut plane, or the render docs should say to cut off-centre.
- Wanted: `aicad compare` of a changed design against the unchanged original. Had to write: `--option "was parts/platform_bed.py -o leg_h=330mm"`. That works for a param change but the new checks (the "raised by 50mm" check) then fail for `was`. Fix: a note in the compare help or the skill that a modification's own checks will fail on the "before" option, or a way to mark a check as an expected difference.
- Wanted: a wood-kit call for a mortise and tenon with a bed bolt (making-joints is listed for this build). Had to write: the mortise as `Cut(leg, by=rails)` and the bolt and nut-pocket Tools by hand (the existing project's code). Fix: a `wood.mortise_tenon` or `wood.bed_bolt` kit call, or a line in making-joints saying a bolted frame is outside the kit and is written out.
- Wanted: guidance for modification tasks ("raise it, keep the rest") in designing-an-object. Had to write: my own approach (a `RAISE` constant and `OLD_*` constants as checks of what must not change, plus an intake line for the change). Fix: a short "changing an existing project" step: record the change as given, keep unchanged sizes as checks.
- Wanted: to cite the research for the bed in the docstring. Had to write: the project's existing reference to `docs/superpowers/research/...`, which I may not read. Fix: none needed for the user, but the docstring points at a file outside the public sources.
- Wanted: a `.gitignore` of exactly two lines, as the brief says. Had to write: nothing (the project already had a third line, `__pycache__/`). Fix: the brief and the seeded project disagree.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/bed_raise-2/project/out/platform_bed-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/bed_raise-2/project/out/platform_bed-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/bed_raise-2/project/out/platform_bed-iso-section-xz-495mm.png` (the side rail-to-leg joint, tenon and bolt)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/bed_raise-2/project/out/platform_bed-iso-section-xz-503mm.png` (the legs only; the rail drops out at its centre plane, see Friction)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/bed_raise-2/project/out/platform_bed-front-section-xz-503mm.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/bed_raise-2/project/out/platform_bed-iso-section-yz-984mm.png` and `platform_bed-front-section-yz-984mm.png` (the end rail-to-leg bolts)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/bed_raise-2/project/out/platform_bed-iso-section-yz.png` and `platform_bed-front-section-yz.png` (through the middle, showing ledger, slat and rail)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/bed_raise-2/project/out/compare/compare.png` and `compare.md` (the raise options)