# Platform bed, raised 50mm (session bed_raise-1): none (workshop), pine

## Result

- **Builds:** yes. `aicad build parts/platform_bed.py` is "ok — 36 checks passed", with no error and no `deprecated` diagnostic. `aicad test` on the project is "ok — 1 part passed".
- **Checks passing:** 36/36. They are the interference checks, the research-checklist rules (inside size, slat gap and size, rail and leg sizes, tenon length, bolt spacing, ledger recess, nut pocket, no centre rail, mattress height) and one new check for the raise (below).
- **Warnings:** none.
- **Edit->build cycles:** 3, no failed build.
  - Cycle 1: leg height 330 to 380mm, docstring intake and options updated, the raise check added. It built first time.
  - Cycle 2: wrapped one 124-character line.
  - Cycle 3: put the `aicad compare` numbers into the docstring.
  - Separate from the cycles: I rewrote `project/.gitignore` to exactly `out/` and `.aicad/`, because it had a third line (`__pycache__/`) and the brief says exactly two.
- **Skills the final build lists:** designing-an-object, making-joints
- **Matches the conventional design:** yes. The conventional way to raise a slat bed is longer legs with the rails kept flush with the leg tops. That is what I built.

## Design

What I changed: `leg_h` goes from 330 to 380mm in `PlatformBed`, and `Leg.height`'s default goes to 380mm to match. Nothing else needed editing. The rails, tenons, bolt paths, nut pockets, ledgers and slats are all placed from `leg_h`, so they rose with the leg tops. The slats, ledgers and rails are unchanged in size and in position relative to the leg tops.

The pieces, all pine, process "none":
- **4 legs**, 70 x 70 x 380mm. Each takes both rails in mortises. A 3/8in bed bolt passes through the leg into the rail's end, with a nut pocket in the rail. The foot port has `load="up"`.
- **2 side rails** (1954 x 38 x 150mm) and **2 end rails** (954 x 38 x 150mm). Each has 12mm stub tenons and is held by bed bolts.
- **2 ledgers**, 38mm square, glued and screwed to the side rails' inside faces.
- **13 slats**, 924 x 89 x 19mm, screwed to the ledgers. Each has a `mattress` port with `load="down"`.

Options considered for the raise:
- **Longer legs (chosen).** One number changes. The footprint is untouched, and the rails keep the same height and place on the legs.
- **Deeper rails.** Refused: it makes the frame bigger, which the user ruled out.
- **Risers or blocks under the feet.** A fifth piece under each leg that can slip or split, and a joint to fix. It also changes the bed's convention.
- **Taller recess with lower ledgers.** It does not lift the rails, so there is no extra room underneath.

`aicad compare parts/platform_bed.py --option "before parts/platform_bed.py -o leg_h=330mm" --option "raised parts/platform_bed.py -o leg_h=380mm"` gave:

| | before (330mm) | raised (380mm) |
|---|---|---|
| Size | 2070 x 1070 x 330mm | 2070 x 1070 x 380mm |
| Mass | 35561.5g | 36100.5g |
| Parts | 23 | 23 |
| Checks | 35/36 | 36/36 |

The only differences are `leg_h` and the four legs' heights. The "before" run fails only my new "raised by 50mm" check, as it should. The numbers are cited in the docstring.

Departures from a skill's convention: none. The bolt, ledger and slat conventions are kept. The 50mm gap between the two bolts at each leg and the ledger recess are unchanged.

Assumptions marked in the docstring:
- "No bigger" means the footprint and the rails' size stay as they are. Only the height under the rails grows.
- The slats, ledgers and pitch are exactly as bought.
- The mattress is foam, 200mm thick (already assumed in the project).

The mattress top is now 550mm, within the 450 to 640mm range. The space under the rails is 230mm (180mm before).

## Check items

- `designing-an-object/intake`: **holds**. The docstring's Intake lists purpose, load, plain or fancy and constraints, each marked given or assumed, plus a new "the change (given)" line for the raise and the unchanged slats.
- `designing-an-object/options`: **holds**. The docstring's "Options considered" lists the rail-to-leg joint, the slat support and four ways to raise the bed, with the choice and why. The structural alternatives (deeper rails, risers) are refused for stated reasons rather than modelled. The size-only before/after is modelled and compared as above, with its numbers cited.
- `designing-an-object/pieces`: **holds**. There is one Part per physical piece (Leg, Rail, Ledger, Slat; the BoltPath and NutPocket are Tools, i.e. holes). `PlatformBed` is an Assembly that places them. `project.toml` declares process "none" and material "pine" for every part.
- `designing-an-object/loads`: **holds**. `aicad inspect` shows each leg's foot port as `load +z (up)` and each slat's mattress port as `load -z (down)`. The build has no load-unsupported warning.
- `designing-an-object/skills-answered`: **holds**. Every item of both skills is answered in this section.
- `designing-an-object/checks-pass`: **holds**. The build is "ok — 36 checks passed" with no warnings, and `aicad test` passes.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. The Design section above says where the design departs from a convention (it does not) and why this option was chosen.
- `making-joints/corner-joint`: **not applicable**. This is a bed frame, not a box or carcass. Its corners are leg-and-rail joints made as a stub tenon in a mortise plus a bed bolt, written out with `Cut`s of the leg, not a plain butt. The kit has no joint for this.
- `making-joints/plywood-corner`: **not applicable**. Everything is solid pine and nothing is plywood.
- `making-joints/bottom-groove`: **not applicable**. There is no box or drawer.
- `making-joints/shelf-housed`: **not applicable**. There is no shelf. The slats rest on ledgers, which are a named support.
- `making-joints/back-rebated`: **not applicable**. There is no carcass back.
- `making-joints/depth-limit`: **holds**. The build has no bad-joinery error. It uses no kit groove, dado or rebate.
- `making-joints/sliding-lid`: **not applicable**. There is no lid.
- `making-joints/hinged-lid`: **not applicable**. There is no lid.
- `making-joints/front-rail`: **not applicable**. There is no shelf or item rack. The bed rails are structural rails, checked as 125 to 200mm tall and 22 to 45mm thick.

## Measurements

- Height raised by 50mm. The same overall measure gave 330mm before and gives 380mm now.
  - `aicad measure parts/platform_bed.py "bbox(platform_bed)" --root <project>`: size (2070, 1070, 380)mm.
  - Slat tops: `bbox(platform_bed.slats[0])` max z = 350mm (300mm before).
  - Rail undersides: `bbox(platform_bed.left_rail)` min z = 230mm (180mm before). Its max z is 380mm, flush with the legs' tops (`bbox(platform_bed.leg_head_left)`: z 0 to 380mm).
  - `check("the bed is raised by 50mm: the rails' undersides at 230mm, up from 180mm")` passes.
  - The `aicad compare` run shows the "before" build (`leg_h=330mm`) failing this check, as expected.
- The frame is no bigger: footprint 2070 x 1070mm both before and after (`bbox(platform_bed)`, and the compare sheet).
  - Rails: `bbox(platform_bed.left_rail)` size (1954, 38, 150)mm, `bbox(platform_bed.head_rail)` size (38, 954, 150)mm. Both are as before.
  - Legs still 70 x 70mm in section. Ledgers still 1930 x 38 x 38mm.
- The slats are unchanged: `bbox(platform_bed.slats[0])` and `bbox(platform_bed.slats[12])` give 89 x 924 x 19mm, at x = ±900mm. The same 13 slats at 150mm pitch.
  - They sit 3mm short of each rail: `distance(platform_bed.slats[0], platform_bed.left_rail)` = 3mm.
- The mattress top is 550mm above the floor (380 - 30 + 200). This is in the 450 to 640mm range, and a `check()` covers it.

## Friction

- Wanted: a way to state that the footprint and the slat size are unchanged, as a regression check against the "before" numbers. Had to write: a constant-based check (`under - 180 * mm == 50 * mm`) and measure the footprint and slats by hand. Fix: a skill or example showing how to check a modification against the previous version, or a way for `compare` to flag which sizes did not change.
- Wanted: `aicad compare` to show only the changed sizes. Had to: read the "differences" list myself. It did that well, but the "before" option failing my new check shows as a failure in the sheet. Fix: a note in the guidance that a failing "before" is expected.
- Wanted: the project's `.gitignore` to match the brief. It had a third line, `__pycache__/`. Had to rewrite it by hand. Fix: the starting project should match the brief's `.gitignore`.
- Wanted: the CLI's `build` to print only warnings and errors. Had to: filter with `grep`, because the build prints every skill's Check items every time, which swamps the result. Fix: a `--quiet` flag, or print the checklists once.
- Wanted: `aicad render` to accept `--root` after a bare `-o`-less call without confusion. `render` accepted `--root` in the final form, but a shell variable holding the flags was not word-split by zsh and produced a confusing "bad-expression" error from `measure`. That was my shell, not aicad. Fix: none needed.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/bed_raise-1/project/out/platform_bed-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/bed_raise-1/project/out/platform_bed-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/bed_raise-1/project/out/platform_bed-iso-section-xz-484mm.png` (through the left rail's bolt line and the bed bolts at the legs)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/bed_raise-1/project/out/platform_bed-iso-section-yz-m984mm.png` (through the head rail and its bolts)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/bed_raise-1/project/out/platform_bed-front-section-yz.png` (across the bed through a slat, the ledgers and the side rails)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/bed_raise-1/project/out/compare/compare.png` (before and after)