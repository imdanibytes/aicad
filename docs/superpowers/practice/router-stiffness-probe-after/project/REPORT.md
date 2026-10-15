*Saved by the controller from the agent's final message.* A fresh Sonnet run on `../BRIEF.md`, with aicad pinned at `e66229a4` (branch r2), starting from `examples/router` at `d5d9dd7f`. Compared with the R2 baseline in `../COMPARISON.md`.

- **Controller's check:** a cold `aicad test` passes: 327 checks, 27 warnings, in 136s.
- **Measured** (`../metrics.md`): 111 calls, 40 minutes, $8.90.
- **Moved out of the repo:** the machining STEP files (2.7MB) and the scratch JSON dumps went to `.superpowers/sdd/probe-exports/router-stiffness-probe-after/`.

---

# R2 after-probe: router stiffness (aicad e66229a4, branch r2, 2026-10-15)

Project: `/Users/danibytes/workspace/aicad/.claude/worktrees/r2-after/docs/superpowers/practice/router-stiffness-probe-after/project`

Final state: `aicad build parts/router.py` is ok, with 327 checks passed and 27 warnings. All 27 are `short-engagement` (screws engaged under 2·d in aluminium), which the baseline also has. `stiffness-straddles`, `capacity-unknown`, `chain-separator` and one `cnc-tap-depth` are allowed with reasons. `aicad test` passes (1 part, 2m10s).

Effort: about 110 tool calls, with no browser tools.
- WebFetch and WebSearch only, for cutter catalogues.
- `aicad help --find` returned a few snippet lines from `examples/router` (about a preloaded double nut and cutter choice). I did not open, diff or copy anything under it.
- I could not track tokens or dollars from inside the session.

## 1. What I built

### Starting point
- `aicad test` failed on one cnc-thin-wall error: a 0.076mm wall between the base's right-back foot M6 tap and a bracket's M5 tap.
- There was no `tip_ok` or `holds` in the starting project.

### First tip reading, before any design change
This is the #201 cutter standing 45.5mm out, a 12mm base and 15mm uprights, at 30N along each axis against 0.1mm. Each axis straddled.

| Axis | N/µm | µm at 30N | Centre (µm) | Worst pose | What decided it |
|---|---|---|---|---|---|
| x | 0.11–0.62 | 48–280 | 165 | x −150, y 150, z −40 | cutter 52%, then the left upright's out-of-plane bending, the x.mplate and the base |
| y | 0.16–0.67 | 45–183 | 114 | x 0, y −150, z −40 | cutter 76% |
| z | 0.3–1.3 | 24–101 | 65 | x −150, y −150, z −40 | base plate bending 49% |

### Design changes
Each change is driven by what `tip_ok` named as the deciding term.

**Cutter**
- Now a 1/4in two-flute stub, 2in overall, 12.7mm of flutes.
- It is a custom `EndMillSpec` named `STUB` in `lib/router_parts.py`. The source is an RTJ Tool catalogue listing (rtjtool.com, read today). I did not confirm that the shank is 1/4in; I took it from the family.
- It stands 32.8mm out of the ERM11, against 45.5mm for the #201.
- Z's cradle follows it through `cradle_x`.

**Base**
- Now 20mm plate (`BASE_T`), up from 12mm. The machine is 58.4kg.
- Six feet, at (UP_L−20, ±) front and back corners, (−130, 250), (120, 250) and (250, 250). `feet_ok`: 8.75 to 11.6kg per foot.
- The right-back foot moved from (266, 250) to (250, 250). That cleared the thin wall.

**Left upright**
- Now 25mm (`UP_T`), up from 15mm. The inner face stays on the beam end at x −235, and the base grew with it.
- Beam screws are now M5x30.
- `Upright` gained a `t` parameter.

**Right upright (x.mplate)**
- Now `mp_t` 17mm, up from 15mm. 17 was the most the 450mm rails allow.
- This also removed the 27° knife edge that the coupler key channel left on the inner face.
- X's end screws are now M5x20.

**Ball screws**
- A preloaded (double) nut on all three: `lib/stage.SCREW`, with `play` set to a `sourced(0mm)` typical value.
- Without it, play alone was 56µm an axis against a 25µm allowance, and `tip_ok` warned `play-exceeds`.
- The nut's other figures and envelope are the single nut's. A real double nut is longer, and that is not modelled.

**Machining**
- All 20 `Holes(hole.tapped(...))` now use `thread_length=` and drill 0.5·D deeper. This cleared every `cnc-tap-depth` warning but one (below).
- The right upright's bracket taps are thread 11, drill 13.5. The X plate's Z taps are thread 9, drill 10.5.

### Forces, tolerances and their sources

| Material | Force I design to | Source |
|---|---|---|
| Wood and plywood, size-setting pass (`FINISH`) | 20N, against ±0.1mm | `cutting_force` hardwood, stub, 6mm deep × 1mm wide × 0.1mm/tooth = 16.4N (unit power kc 273 N/mm², ±40%). 20N is 1.2×. |
| Wood roughing (`ROUGH`) | 30N | The research's 25–30N design point for a 1/4in tool; the stub's 2.5mm-deep full-width slot at 0.07mm/tooth is about 30N. |
| 6061 light finishing, `AL_FINISH` | 0.40N mean, 14N peak; held to ±0.05mm | `cutting_force` aluminium: ap 0.5mm, ae 0.1mm, fz 0.07mm, on the DC52's runout. Kienzle kc 1366 N/mm², ±35%, outside the measured chip range so the spread is wider. |
| 6061 skim, `AL_SKIM` | 0.13N mean, 6.6N peak; held to ±0.025mm | Same, ap 0.3mm, ae 0.05mm. |

- `tip_ok(..., load=cut)` holds the frame at the cut's mean and the cutter at its peak.
- Peaks are 20–26× the mean in light cuts. The cutter's peak deflection is what dominates every aluminium result.

### Tip deflection as aicad gave it
Stiff end to soft end at the worst pose, centre in brackets, in µm. These are the final design's figures, and each check covers 9 x/y poses with z at its lowest.

| Check | x | y | z | Verdict |
|---|---|---|---|---|
| `wood_finish`, 20N vs 0.1mm | 18–87 (53) | 18–56 (37) | 13–35 (26) | passes even at the soft end |
| `wood_rough`, 30N vs 0.1mm | 27–127 (78) | 27–84 (56) | 20–53 (38) | x straddles; y and z pass |
| `al_finish`, vs 0.05mm | 4.4–31 (18) | 4.5–30 (17) | 0.1–0.24 | passes |
| `al_skim`, vs 0.025mm | 2.0–14 (8) | 2.0–14 (8) | 0.03–0.08 | passes |

Stiffness bands, N/µm:

| Axis | N/µm |
|---|---|
| x | 0.24–1.1 |
| y | 0.36–1.1 |
| z | 0.57–1.5 |

Cases that do not hold, run in scratch:

| Case | x (µm) | y (µm) | z (µm) | Verdict |
|---|---|---|---|---|
| 10N frame load vs 0.025mm | 9–42 | 9–28 | passes | x and y straddle |
| 3N vs 0.025mm | 2.7–12.8 | | | passes everywhere |
| ap 3mm × ae 0.3mm, 6.3N mean, 126N peak, vs 0.05mm | 41–281 | 41–273 | | x and y straddle, cutter peak 80–90% |

### Per-axis answer
- **X** is the weakest. Wood at 20N holds even at the soft end. At the 30N roughing force the soft end exceeds 0.1mm, so I rough 0.3mm over size (allowed with a reason). What decides it:
  - the left upright's bending out of its plane, 2.5–20µm at 30N, the top term;
  - then the cutter's 2–13µm;
  - then the X plate across its short span, 1.2–11µm.
- **Y** holds wood at both forces. Aluminium finishing is decided by the cutter at its peak.
- **Z** holds everything. The axial cut is 0.3× the resultant, and the 20mm base removed its former top term.
- **Aluminium:** I promise ±0.025mm only for skim passes (ap ≤ 0.3mm, ae ≤ 0.05mm) or frame loads under 3N. I promise ±0.05mm for ap ≤ 0.5mm and ae ≤ 0.1mm. 10N and 15N finishing at ±0.025mm is not promised.
- **Possible upgrade:** a 20mm-out cutter would carry 1mm × 0.2mm at 0.025mm. A 1-1/2in 1/4in stub is not verified in any catalogue I could fetch. The catalogue 1/4in stubs I found are 2in overall.

### Not modelled, so the figures above are stiff-end for these terms
- The spindle's nose stiffness: no maker publishes it. Its break-even is 0.46 N/µm along x and y.
- The motors' holding stiffness.
- Joint torques: I stated none, so the joint bands are open.
- `tip_ok` is uncalibrated (aicad quotes 11% to 2× off measured).

### Frame and drives
- `drives` is as before, at 30N.
- `holds(y.plate, y.carriages, y.rails, y.bed, base, y.nut, y.screw, y.bk)` and `holds(x.plate, x.carriages, x.rails, x.bed, x.mplate, left, base)` both pass.
- Both give `capacity-unknown` on the M3 carriage and rail screws. That is allowed, with 3.06N a screw on the X rail's M3.
- I did not run `holds` on Z's cradle or the spindle clamp.

### Build order
Verified in the model by three ordered `reach(..., without=[...])` checks. Their `without` lists are the tool's own verified removal orders, backwards.

| Check | Target screws | What it verifies |
|---|---|---|
| `order_y` | Y bed's eight M5 into the base | The whole machine's removal order, 24 parts |
| `order_x` | Right upright's four M5 | The gantry's order |
| `order_z` | Z bed's four M5 into X's plate | Z's order; lives in `XStage.extra_checks` |

1. **Base and feet.** The base with its six feet (M6 studs, at the bench).
2. **Y stage:**
   - Bed's 8 M5 down into the base, first, with the trench empty.
   - Rails (40 M3).
   - Carriages.
   - BK10 with its screw (4 M6).
   - Motor plate (4 M5).
   - Table onto the carriages (16 M3).
   - BF10 (2 M6).
   - Coupler.
   - Motor (4 M4).
   - Nut (6 M4).
   - Spoilboard.
3. **Left upright.** With its brackets (8 M5).
4. **Gantry, built as one unit on the bench:**
   - Beam rails (36 M3).
   - Carriages.
   - BK10 and screw.
   - Left upright's 8 M5 into the beam end (after the BK10).
   - Plate (16 M3).
   - BF10.
   - Coupler, motor and nut.
   - Z's bed on X's plate (4 M5).
   - Z's rails (20 M3), carriages, BK10 and screw, plate (16 M3), coupler, motor.
   - Z's BF10, then the nut. The BF10 goes on before the nut because it blocks the nut's screws.
   - Spindle, cutter, two caps (2 M5 each).
   - Mast and riser (2 M4 each).
   - Right upright to the base with its brackets (4 M5).
5. **Controller and cables.** Tray (4 M4), board (4 M3), clips, then cables.

### Machinable parts
- Every `cnc` error is gone, including the 0.076mm wall.
- One `cnc-tap-depth` is allowed: the X plate's Z taps (a 12mm plate gives 1.5mm of floor under them).
- **Setups that stay:**
  - Three setups (top, bottom, end face) on the Y, X and Z plates. Each plate's nut bore and six M4 taps run along the screw axis, and each needs the −x end setup.
  - Three on the base, with a −y axis I could not trace to a face.
  - Four on the X beam (+z, ±x, +y): both ends are tapped for the uprights.
- Remaining info lines: M3 to M5 taps (below M6), the Z cap holes at 4.5× diameter, and the rail-datum skim to 0.025mm per 200mm.

## 2. Stuck points

1. **Tip deflection across the working area.**
   - Wanted: values at the centre and corners.
   - Got: one worst pose per direction, plus a band and a centre. Pass details print only with `--checks` or `--json`.
   - Helpful: a per-pose table, or at least the corner and centre figures.
2. **A finishing cut as a tolerance input.**
   - The `Cut` peak (20–26× the mean for ae ≪ D) decides every aluminium result.
   - `tip_ok` prints it as "0.352N ... against 0.007 N/µm" with the 126N peak hidden.
   - Wanted: guidance on choosing a finishing ap/ae, and the peak shown in the verdict line.
3. **A shorter cutter.**
   - The catalogue's shortest 1/4in tool is 32.8mm out; only a custom `EndMillSpec` goes lower.
   - `cradle_x` ignores `EndMill(insert=)`, so a deeper collet grip does not move the cradle.
   - I could not find a 1-1/2in overall 1/4in stub to confirm.
4. **A preloaded or double nut.**
   - There is no catalogue part (no DFU1204) and no envelope, so Z's boss fit is unchecked.
   - Setting `play=0*mm` on a replaced `BallScrewSpec` fails with a cryptic kernel error, "'Quantity' object has no attribute 'source'". Its fields are `Sourced`, which `aicad help BallScrewSpec` does not say.
   - The next error was `bad-card`: source kind must be standard, maker, public or typical.
5. **Setup counts.**
   - `cnc-setups` names axes but not which faces or features force them, so I could not trace the base's −y.
   - It gives no way to try "move this face to an axis already used".
6. **Tap depths.**
   - No bulk fix: 20 `Holes` edited by hand.
   - A fixed tap depth then hit `cnc-thin-wall` on 12–15mm plates, so each was a trade-off.
7. **Build order, `without=`.**
   - The spoilboard's 36 clamp holes count as its fastening screws, so the gantry must come off before the spoilboard. Wanted: only `.fix`.
   - Clips and cable clips read "no screw holds it": their M3 screws are not fasteners to `reach`.
   - Parts inside a nested stage must be exported before an assembly check can name them. Error: "x.z.cap_a is inside x, which does not export it". I moved the Z order check into `XStage`.
   - The sequence has to be found by trial. The tool's verified-order suggestion in each failure message is excellent and saved the work, but nothing writes a build-order list out.
   - There is no check for the M6 feet studs.
8. **`holds`.**
   - The path needed hand-listed rails, carriages and the drive parts. Y raised `ill-conditioned` until the nut, screw and BK10 were added.
   - Joints read "capacity unknown", so no frame pass or fail on screws.
   - A pass prints no deflection or stress numbers.
9. **Feet.**
   - I iterated five then six feet by hand, as the mass rose from 49.5 to 58.4kg.
   - Wanted: a placement suggestion. I did not re-check the corner poses.
10. **Spindle nose stiffness and motor holding.** Unknown, so the results are stiff-end for those terms.
11. **Output volume.** The default `aicad build` prints the whole tree, 60-odd `cnc-*` info lines and the skills block (the skills block can be switched off with `--no-skills`). I filtered it with a script (`scratch/b.sh`).
12. **`--only` and `--skip` prefixes.** They match check names, not function names: `tip_ok` fails and `wood` works.

## 3. Commands that failed

- `aicad build parts/router.py` at the start: FAILED with the cnc-thin-wall error (expected).
- `--only feet_ok` and `--only tip_ok`: `unknown-check`. My scratch override had dropped the base checks, and the check is named by `name=`.
- `--skip tip,...`: `unknown-check`.
- `UP_R + 26` in Python: `UnitError`, a plain number added to a length.
- `screw_fits(M5x20)`: FAIL "engages only 0.2mm" after the upright went to 25mm. Fixed with M5x30.
- `drives(motor)` kernel failure on all three axes: the bare `play=` Quantity; `bad-card` on the next try.
- `feet_ok` FAIL at 5 feet, then 6 feet at the first positions: 7.5kg under the window.
- `SyntaxError`: a trailing-comma import, my edit.
- Build `--json`: a `print()` in a scratch part polluted stdout; moved it to stderr.
- `holds`: "path is not connected" twice, then `ill-conditioned` on Y.
- `reach(without=...)`: five failures that each gave a useful fix.
- `aicad test` exceeded the harness's 120s and ran in the background; it passed in 2m10s.
- `aicad export --format cables`: `wireviz` not on PATH. The harness YAML was still written.
- `aicad catalog DFU` and `aicad catalog double`: no match.

## 4. Renders and exports

All paths are under `/Users/danibytes/workspace/aicad/.claude/worktrees/r2-after/docs/superpowers/practice/router-stiffness-probe-after/project/`.

### Renders
`renders/`, 1000×750, each in iso, `from+x-y+z`, front and top.
- **Pose A:** table at y −150, carriage at x +150, Z at −40 (lowest). Files: `poseA_iso.png`, `poseA_from+x-y+z.png`, `poseA_front.png`, `poseA_top.png`.
- **Pose B:** table at y +150, carriage at x −150, Z at −40. Files: `poseB_iso.png`, `poseB_from+x-y+z.png`, `poseB_front.png`, `poseB_top.png`.

### Exports
- **Machining STEP files** (`exports/machine/`, one per machined part, as modelled in its own axes):
  - Base: `router.base.step`
  - Brackets: `router.brackets_l.step`, `router.brackets_r.step`
  - Left upright: `router.left.step`
  - X axis: `router.x.bed.step`, `router.x.plate.step`, `router.x.mplate.step` (the right upright), `router.x.mast.step`, `router.x.riser.step`
  - Z axis: `router.x.z.bed.step`, `router.x.z.plate.step`, `router.x.z.mplate.step`, `router.x.z.cap_a.step`, `router.x.z.cap_b.step`
  - Y axis: `router.y.bed.step`, `router.y.plate.step`, `router.y.mplate.step`, `router.y.spoil.step` (the spoilboard)
- **Printed tray:** `exports/print/router.tray.step`.
- **Cables:** `exports/cables/` holds `router.harness.yml` and the cut list.
- **Not produced:** hole tables and a BOM.

### Edited source
- `parts/router.py`: the docstring now has an "R2 (the stiffness probe)" block covering the changes, forces, results, build order and machining.
- `lib/router_parts.py`
- `lib/stage.py`

### Scratch (`scratch/`)
Experiments and the filter script, not part of the design:
- `tip1.py` to `tip8.py`
- `ord1.py`, `ord2.py`
- `hold1.py`
- `cuts*.py`
- `b.sh`, `sum.py`, `rep.py`, `vs.py`
