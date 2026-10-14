# CoreXY printer (220 x 220 x 250mm): report

Project: `/Users/danibytes/workspace/aicad/docs/superpowers/practice/corexy-probe/project/`. All four part files build green from the final source:

| File | Result | Cost |
|---|---|---|
| `parts/corexy.py` | 237 checks pass, 5 warnings | about 20 s |
| `parts/corexy_drives.py` | 37 checks pass | seconds |
| `parts/corexy_motion.py` | 36 checks pass | 11 min |
| `parts/corexy_frame.py` | 37 checks pass, 2 warnings | 51 min (run with `--timeout 0`) |

The five warnings on `corexy.py` are `fixity-decides`. The two on `corexy_frame.py` are `fixity-decides` too, so all seven are one kind. They say the check passes with rigid joints but folds with pinned ones: each plate or block is held by single T-nut screws.

Check results are cached per project source. Any edit, even a comment, makes the frame check take about an hour again.

## 1. What I built

**The machine.** It is a 2020 aluminium cube, 416 x 393 x 430mm. Overall it is 448 x 424 x 506mm and about 9.7kg.
- **Frame.** 14 extrusions: 373 x4, 430 x4, 396 x4, 390 x1 and the 280mm X beam. It has 20 corner brackets and 70 T-nuts. A back mid post carries the third Z unit.
- **XY motion.** Two NEMA 17 motors with 20T GT2 pulleys sit at the back corners on ASA mounts. Motor A is at belt plane Z1, motor B at Z2, 10mm higher.
  - Two GT2 6mm belts run in two horizontal planes. Belt 1 is clamped at the toolhead, goes round a stack of two F695 bearings, then pulley A, a front toothed idler, a second front idler and a gantry idler, and back to the clamp. Belt 2 is the mirror image.
  - Every span is parallel to a rail. Neither motor owns an axis: X is the sum of the motors, Y the difference.
  - The gantry is two MGN12H carriages on 300mm rails on the side beams, joined by a 280mm X beam. The toolhead rides an MGN12 rail on the beam's front face.
  - Each belt is cut 1328mm. The clamps are 8-tooth printed slots on the toolhead.
- **Toolhead.** An ASA carriage with a V6-class hot end and a 4010 blower as envelopes. Belt 1's clamps are in a low arm, belt 2's in a taller tower behind it.
- **Z and bed.** Three Z units on the front posts and the back mid post. Each has an MGN12 rail and carriage, a NEMA 17 on an ASA bracket, a coupler and a 305mm Tr8x2 lead screw with a T8 nut. The 235 x 235 x 6mm heated bed sits on a machined 6061 carrier plate with three tongues. Travel is 250mm, and the bed top sits 0.5mm under the nozzle at the top.
- **Cables.**
  - **Toolhead:** two cables, power (CF9_4X05) and signal (CF9_INI_4X034), arch from the toolhead to a printed anchor on the back top beam.
  - **Bed:** one cable (CF10_4G15C) hangs from the carrier to a printed terminal on the back bottom beam.

**Made.**

| Part | Qty | Process and size |
|---|---|---|
| mount_a, mount_b | 2 | ASA, printed |
| toolhead | 1 | ASA, printed |
| zbrk_l / r / b | 3 | ASA, printed |
| anchor, bedterm | 2 | PETG, printed |
| front_l, front_r | 2 | 6061, 70 x 63 x 6mm plate |
| end_l, end_r | 2 | 6061, 116 x 52 or 58 x 20mm |
| carrier | 1 | 6061, 370 x 398 x 52mm, 1.29kg |
| stud_fl_lo / fl_hi / fr_lo / fr_hi | 4 | steel, turned |
| axle_gl, axle_gr, axle_gr2 | 3 | steel, turned |

**Bought.**
- 14 extrusions, 20 brackets, 70 T-nuts.
- 6 MGN12 rails (300 x2, 270 x1, 310 x3) and 6 MGN12H carriages.
- 5 NEMA 17 (2 XY, 3 Z).
- 2 GT2 20T pulleys, 6 GT2 20T toothed idlers (5mm bore), 4 F695 bearings, 2 belts.
- 3 Tr8x2 screws, 3 T8 nuts, 3 couplers.
- Hot end, blower, heated bed.
- Cables, 4 JST XH terminals and 8 ferrules.
- Fasteners as 77 screw groups (M3 and M5).

`exports/bom.tsv` has the table.

**Numbers aicad checked.**

*Reach and collisions*
- **Reach.** The nozzle tip covers the whole 220 x 220 area at the bed's top (z = 389.5) with 0mm to spare. That is toolhead X +-110 and nozzle Y +-110 (gantry reference Y -64..156).
- **Z sweep.** The bed's 250mm travel is clear in 11 steps, with the bed cable re-solved at each. The closest approach is bed to hot end, 0.5mm, at the top.
- **XY sweep.** The sweep over the rectangle with the belts and cables is clear. The closest approach is gantry end_l to toolhead, 0.8mm, at the toolhead's -110mm end.

*Belts and tension*
- **Belts.**
  - 9 teeth in mesh on the motor pulleys (at least 6).
  - Wrap 180deg (at least 60deg).
  - Smallest toothed wrap is 20T (at least 12).
  - The smooth bearing stacks (Ø13) are above Gates' smooth-idler minimum.
  - Clamp spans are parallel to the rails within 0.0076deg.
  - The loop length changes about 2e-7mm over a stroke.
  - Each belt is cut 1328mm.
- **Tension.** I set 20N (`BELT_T` in `lib/dims.py`). Gates' minimum running tension is 9.34N and its general tension is 44.5N. The drives' peak belt pull of 6.45N leaves 13.5N on the slack span. By hand, the pluck is about 64Hz on the longest 333mm span at 11g/m.

*Torque*
- **XY motors.** Each is sized to carry the whole moving mass along its own diagonal. They need 106mN·m (with the x2 factor) at 636rpm against 261mN·m available, x2.5. Inertia ratio is 7.4 (limit 10). Belt pull is 6.45N against Gates' 173N rating.
- **Z motors.** They need 49.6mN·m at 600rpm against 269mN·m, x5.4. Inertia ratio is 0.2. The Tr8x2 self-locks.

*Frame stiffness*
- **Gantry.** The X beam, end blocks and axles under both belts at 20N pass; the worst member is at x0.533 of its allowable.
- **Whole frame.** The top frame, posts, brackets, T-nuts, corner stands and motor mounts (63 parts, 40 joints) pass, with each belt as its own case. The worst member is x0.134 (belt 1) and x0.175 (belt 2) of its allowable, and it is a front post.
- **Gantry give.** Earlier in the run the belt `frame` rule solved the gantry directly. At 20N it closes 0.103mm (belt 1) and 0.185mm (belt 2), slackening the belt 0.30mm and 0.50mm. That is inside the 0.733mm that would move the tension by Gates' minimum. At Gates' 44.5N belt 2 would slacken 1.1mm, over the limit. Once I added the gantry check, the final build no longer prints these numbers. They come from that earlier run and are quoted in the `belt-tensioner` allow reason in `lib/machine.py`.

*Cables*
- Cut lengths are 400mm each (the A-620 band adds +51/-0):
  - power CF9_4X05: 356mm free plus two 10mm terminals
  - signal CF9_INI_4X034: 353mm free plus two 10mm terminals
  - bed CF10_4G15C: 349.5mm free plus two 15mm ferrules
- Minimum bend radii are R27.5, R25 and R45. Life is 5 million double strokes.
- Bed cable: 10.4A, 0.0106 ohm loop.

*Fits and printability*
- 77 screw groups fit, with at least 5mm of engagement.
- 22 hex-key and screwdriver access checks pass, with a ball-end key on the Z motor screws.
- 24 minimum-wall checks pass. The thinnest wall is 1.3mm, on the toolhead.
- 24 interference checks pass.
- The overhang warnings on the belt clamps and counterbores are allowed with reasons.
- Every printed part is at most 70 x 68 x 54mm, so all fit the 220 x 220 x 250mm bed.

## 2. Stuck points

Items 1 to 4 were written for an earlier session's design and carry over. Items 5, 6, 7, 8 and 12 are inferred from its code comments and calibration, because it left no notes. Items 9 to 11 and the rest are mine.

1. **Whole-frame `holds` is too slow to iterate on.**
   - *Wanted:* try a design change and see the frame verdict.
   - *Did instead:* each belt took about 25 min (51 min for both), with 7-9GB of RAM. The default 600s timeout kills it. I wrote `corner_holds` (12s) for the front stands, and split the checks into four part files selected by a bit mask (the `only` parameter on `CoreXY`, a `Length` used as a mask).
   - *Would help:* named check groups on the CLI (`--only holds`), progress output, per-check timeouts, solving sub-assemblies separately.
2. **A partial path with no `supports=` passes vacuously.**
   - *Wanted:* check one corner on its own.
   - *Did instead:* the result was "worst member x1e-17" and a pass, because a lone belt's loads are balanced away ("held against rigid motion only"). Giving `supports=` fixed it.
   - *Would help:* a warning when the worst stress is near zero, or when the loads net out.
3. **One slicing axis per part loses a post's moment.**
   - *Wanted:* an idler post as part of its base plate.
   - *Did instead:* the post is an L-shape, and the stand showed zero stress. I made the posts separate steel parts.
   - *Would help:* several axes per part, or a warning when a load node sits far off the slicing line.
4. **Loads are separate cases, so one belt alone yaws a CoreXY gantry.**
   - *Wanted:* the gantry under both belts, where the Y pulls cancel and the X pulls add to 2T.
   - *Did instead:* single-belt cases gave false failures. I wrote four explicit `Load`s from the belt geometry, directions by hand, held at the Y carriages.
   - *Would help:* `holds(loads=[belt1, belt2])` summed, or a belt's span vectors as Loads.
5. **Metal-on-metal joints are not rated.**
   - *Wanted:* a verdict on the T-nut and stud screws.
   - *Did instead:* they pass as "capacity unknown", so making a part aluminium turns a failure into an unrated pass. I checked by hand: the post screws carry about 66N each against kilonewtons for M3, and the T-nut screws about 50N against several hundred.
   - *Would help:* the screw proof loads and a Misumi T-nut rating in the catalogue.
6. **The tensioner can only be an idler's slide.**
   - *Wanted:* a slotted motor mount that tensions both spans without skewing.
   - *Did instead:* an `allow` with a reason, so the tension adjustment is not checked. By aicad's own numbers one 2mm tooth at the clamp is about 25N (EA/L = 12.7N/mm). That is more than the 9.34-44.5N range, so clamps only set tension coarsely. This is also a design gap: no fine tensioner is designed.
   - *Would help:* `tensioner=` taking a pulley's slide.
7. **`belt_ok(...faces)` raises an exception** on a belt riding the back of a smooth bearing-stack idler: "the kernel failed to measure this check (cannot access local variable 'need'...)". I left `faces` out, as the earlier session did.
8. **The belt-on-bearing-stack radius is a calibration.** `RB = 6.88` in `lib/dims.py` was tuned to `belt_ok`'s span angle, not measured. `aicad` could say what radius it assumes.
9. **`measure distance()` reads 0 for touching and for overlapping.** I found the axle-foot-into-idler overlap by comparing bounding boxes. An overlap volume would help.
10. **Z screws have no way to declare a free top end.** Critical speed and buckling are "unchecked: no supports given". By hand: critical speed is about 2500rpm against the 600rpm used, and Euler fixed-free is about 240N against a 24N bed load per screw.
11. **Mixing floats and lengths** gave `unit-mismatch: cannot add 0mm and 2.9e-16` with no variable named.
12. **Not modelled.** Heat (bed power and time, hot-end heat creep into the ASA toolhead), resonance and ringing, and fatigue. `wireviz` is not installed, so the harness drawing is not made.

## 3. Commands that failed

*Failed at cut-off (found built)*
- `uv run aicad build parts/corexy.py --no-skills`: kernel-timeout at 600s in the checks (the full `holds`). A leftover build from the earlier session also finished with `holds(belt1)` failing on the front axles (stress x1.12, joints x1.88, folds).
- The `turns` group failed at toolhead -110, xbeam -64: axle_gr touches belt1. The cause was the 6mm axle feet standing into the idlers (the planes were too low).
- `reach(zbrk_l / r / b .screws)` failed three times: the post blocks the hex key.

*Failed while I worked*
- `aicad measure "gap(...)"`: bad-expression, because `gap()` is a check. `distance()` is the measure.
- `screw_fits` failed four times after I raised the belt planes (M5x20 and M5x30 engage -0.5mm, and no stock length fits). It then failed four more times on the new post screws (M5x16 bottoms out in the 10mm tap).
- The `unit-mismatch` build error (my code, item 11).
- `belt_ok(belt1): faces` (item 7).
- `holds` on the gantry failed twice: single-belt cases failed the ear tab, buckling and axle checks. The combined version passes.
- `holds` with `Support(end_r)` where `end_r` is on the path: refused, with a clear message.
- The first `aicad export --format stl` stopped at a failing check, so nothing was written.
- `aicad test .` would have rerun the 51-minute frame check on a cold cache, so I killed it.
- `sed -i` on macOS (my shell error).
- Two reports from my mini-checks were bad data, not failures. The motor-mount mini-check failed at x1.5 and x2.6 only because the beams were off its path. In the full frame the same screw's head bearing is 21.8N against 262N.

## 4. Renders and exports

Everything is inside `/Users/danibytes/workspace/aicad/docs/superpowers/practice/corexy-probe/project/`.

**Renders** (`renders/`, 1400 x 1000):
- `renders/corner_front_left_bed_up/core_x_y-from-x-y+z.png`: nozzle at x -110, y -110, bed at the top (z = 0).
- `renders/corner_front_left_bed_up/core_x_y-top.png`: top view of the same pose.
- `renders/corner_back_right_bed_down/core_x_y-from+x+y+z.png`: nozzle at x 110, y 110, bed lowered 250mm.
- `renders/corner_back_right_bed_down/core_x_y-top.png`: top view of the same pose.

The earlier session's `renders/test` was out of date and I removed it.

**Exports** (`exports/`):
- `exports/core_x_y.step`: the whole assembly.
- `exports/print/*.stl`: anchor, bedterm, mount_a, mount_b, toolhead, zbrk_l, zbrk_r and zbrk_b, each in print pose.
- `exports/machine/*.step`: end_l, end_r, front_l, front_r, carrier, axle_gl, axle_gr, axle_gr2 and stud_fl_lo / fl_hi / fr_lo / fr_hi.
- `exports/cables/core_x_y.cuts.tsv` and `core_x_y.harness.yml`.
- `exports/bom.tsv`, which I wrote by hand from the part tree.

## Continuation

**What I found built.**
- **Code.** `lib/` (dims, frame, hw, machine, xy, zaxis, cabling) and `parts/corexy.py` and `corexy_drives.py`.
- **Passing groups.** Covers, belts, cables, the Z motors, the Z sweep and the 116 screw checks.
- **Open failures.** Three kinds: the XY sweep, hex-key reach on the Z motor screws, and the frame check on the front axles.
- **Problems.** The default build timed out, and `exports/` and `renders/` held old or nested-wrong copies. I treated the earlier session's code as sound and kept it.

**What I changed.**
- **Sweep failure.** The root cause was the 6mm axle feet at the gantry ends sticking up into the idlers.
  - I raised the belt planes by 5mm (`Z1 = H + 32`). The motor mounts (`rise` 15 and 25), the toolhead arm and tower, the cable junctions and the mount screws (M5x25 and M5x35) follow.
  - I added interference checks for every idler against its axle and plate.
- **Reach.** Added a ball-end key for the Z motor screws.
- **Front corners.** The printed plate with 5mm steel pins failed `holds`. I made each a machined 6061 stand with two separate steel posts: Ø13 shoulder, a Ø7 neck on the high idler's post, 5mm pin, three M3 in a spread pattern. I added the `corner_holds` mini-check. Its worst members are x0.134 and x0.175 at 20N.
- **Gantry.** A new gantry holds check (explicit Loads for both belts, held at the carriages) found the PETG end blocks buckling and the ear bending along its layers, and the axle pins and feet over their allowables. I made the end blocks machined 6061 and set the belt tension to 20N.
- **Belt checks.** I added the belt `frame` rule, which reports the gantry's give, and allowed `belt-align` with a reason (the spans square to the stroke are 90deg by design).
- **Project layout.** The four part files with the `only` mask, the `parts/corexy.py` docstring, and refreshed exports and renders.

**What I added.**
- The `corner_holds` and `gantry_holds` checks.
- The interference list.
- `parts/corexy_motion.py` and `parts/corexy_frame.py`.
- The renders, exports and bill of materials described in section 4.
- The stuck points in section 2.

I left a few things alone. The `fixity-decides` warnings stay, because single T-nut screws are the design. The front `holds` passes in the pinned bound only with that caveat, and the metal-on-metal joints are hand-checked rather than rated.

## Tool calls

My own count is 129 (counted from my session log), separate from the earlier run's 141.
- **Learning: 24.** Briefs, code, `aicad help`, guides, skills, and reading the earlier run's logs.
- **Building: 63.** Builds, check groups, exports, renders, the bill of materials, and waiting on and reading their results.
- **Debugging: 28.** Measures, process checks, edits after a failure, and checks of the vacuous holds results.
- **Stuck: 14.** Waits on the whole-frame holds checks (12) and the `aicad test` mishap (2).

*Controller note (2026-10-14): this design took two runs. The first (141 tool calls, about 1.5 h) was cut off when the Claude app restarted. A second agent continued from its files; the report above is the second agent's, covering the whole design. Both runs' metrics are in `../../probe-metrics/`.*
