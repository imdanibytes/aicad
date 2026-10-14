# Orrery probe: report

Project: `/Users/danibytes/workspace/aicad/docs/superpowers/practice/orrery-probe/project` (main part `parts/orrery.py`; `lib/dims.py`, `gears.py`, `tubes.py`, `base.py`, `arms.py`, `arm_assembly.py`; the tooth-count search is `tools/tooth_search.py`).

## 1. What I built

**Choice I made and state: one turn of the crank is one sidereal month (27.32 days), not one day.** A day per turn would be 365 crank turns for a year; this is 13.36. The crank angle for a date is 360deg x days / 27.32 (`lib.dims.crank_for(days)`). Crank 0deg is the epoch: the Earth on +x, the Moon between the Earth and the Sun (new moon).

**How it works** (z up, three nested rings on one axis):
- The Sun sits on a fixed 8mm steel post (z 2 to 116), pressed into the floor.
- The Moon tube (30mm) turns on two 608s on the post. The Earth tube (48mm) turns on two 6806s on the Moon tube. The post is the only part held to the floor; each ring turns on the one inside it.
- The crank shaft (D-cut rod) carries gear A (30t) and gear X (15t) and a handle.
  - Moon path: A turns idler I (22t), which turns A2 (30t, the Moon tube's foot). That is 1:1 and the same way as the crank.
  - Earth path: X (15t) turns Y (46t) on a countershaft. Y2 (14t) on the same rod turns D (61t, the Earth tube's foot). Two reversals, so the same way as the crank. 15 -> 46 -> 14 -> 61 gives 13.3619:1.
- The Earth arm bolts (4 x M3 into heat-set inserts) to a cone flange on top of the Earth tube. It is 99mm from the Sun to the Earth.
- The Moon drive passes up through the Earth tube. Gc (28t) is pressed on the top of the Moon tube. Idler J (38t) is on a pin in the arm. Gp (28t) is on a stub at the Earth. Gc and Gp are equal with one idler, so Gp turns with Gc in the arm's own frame and the Moon arm turns with the Moon tube in space.
- The Moon arm (28mm radius) is bolted to Gp's hub (3 x M3). The Earth ball sits on the stub above it.

**Parts, made (PETG):** floor and deck (200 x 200 x 10mm, four columns, deck printed top down); handle (32mm crank); gears X, Y, Y2, A, I; Moon tube (with A2); Earth tube (with D, cone flange); Earth arm plate; Gc, J, Gp with hub; Moon arm (with its Moon, a ball cut flat so it prints with no support); Sun and Earth balls (cut flat 45deg below the equator); 9 base sleeve spacers plus 2 on the arm. Module 1.5mm, 7mm wide throughout. The largest print is 200mm; the tallest is the Moon tube at 78mm.

**Parts, bought:** six 8mm steel rods (post 114mm, D-cut crank shaft 59mm, D-cut countershaft 47mm, two 20mm pins, 46mm Earth stub), ten 608 bearings, two 6806 bearings, 11 M3 heat-set inserts, M3x10 x4, M3x8 x3, M3 flat-head x16 x4. Mass is about 1.61kg including the bought parts.

**What aicad checked: 215 checks pass, 0 fail, in builds at crank 0deg, 1203.24deg (day 91.3) and 2406.49deg (day 182.6).**
- **Meshes:** the six meshes (X-Y, Y2-D, A-I, I-A2, Gc-J, J-Gp), all module 1.5. Every flank gap is 0.094mm against the mesh's own 0.094mm (`mech.meshes`, within 0.02). The kit's own checks pass: no undercut, top land, involute reaches contact, contact ratio at least 1.2 (1.557 to 1.671). Shifts 0.123 on the 15t and 0.181 on the 14t. Centre distances 45.93, 56.52, 39.0, 49.5mm.
- **Teeth turning clear:** `mech.turns` over one period of each train, clear. Closest approach during the crank-turn sweep is 0.092mm (Y2/D, a mesh).
- **Ratios against targets** (from `Train.motion` and the arm's relay train):

| Ratio | Result | Target | Error |
|---|---|---|---|
| Moon arm | 1.0000 turns per crank turn, 27.320 days | 27.32 | 0 (by definition) |
| Earth arm | 13.362 crank turns = 365.05 days | 365.25 | -0.056% |
| Moon per Earth turn | 13.3619 | 13.3693 | -0.056% |

  The brief's 1% is met with 18x margin. Both arms turn the same way (checked from the train signs).
- **A full year, no collisions:** the Earth tube turned through 360deg (crank 0 to 4810.29deg, 61 steps), with the arm carried by it, against the deck, handle, both rods, post, Sun, Moon tube and floor. Clear; closest is arm vs Moon tube at 0.05mm (Gc's press bore, by design).
- **The Moon's whole orbit:** swept in the arm's own frame (73 steps, Gc once round), against J, Earth, plate, stub, pin and Gc. Clear, closest 0.094mm (J/Gp mesh). In that frame the Sun, post and tubes look the same at every arm angle.
- **Moon vs Sun:** nearest approach is at the epoch (the Moon points at the Sun): 51.3mm, from `aicad measure`.
- **Crank handle:** swept through a full crank turn (73 steps) against the Earth tube, deck, Moon tube, arm, post and Sun. This caught a real fault, below.
- **Sensitivity (both sweeps tested):** raising the handle into the arm's path fails the year check (at crank +3928deg). A 40mm crank fails the crank-turn check at +105deg.
- **Independent cross-check of the whole chain:** `aicad measure` of the Earth and Moon centres at the three dates against my own trigonometry (Earth at 99mm and 0.0748 of the crank angle; Moon at 28mm and 180deg + crank). Agreement to 0.01mm at day 0, 91.3 and 182.6, for example the Moon at (15.26, 75.58) against (15.26, 75.58) at day 91.
- **Fits and printability:**
  - Every bearing seat is `hole.bore(..., fit="press", shoulder=True)`; "under seat" 3mm or more passes.
  - Insert walls pass (1.85mm at the Gp insert circle, 3.9mm on the Earth tube).
  - Spacer sleeves 11mm are checked in a `check()` against the 608's 10 to 12.2mm inner-ring shoulder. The Moon tube's 34mm step is checked against the 6806's shaft shoulder (stated 33mm).
  - `screw_fits`: arm M3x10 engages 5.2mm in 6.7mm inserts; Moon arm M3x8 engages 5.2mm; floor M3 flat x16 engages 6.2mm.
  - `reach` with a 2.5mm hex key: arm 4 screws, Moon arm 3, floor 4 (floor at the bench, `desk=False`) all reachable.
  - No_interference on all 105 pairs of base parts at rest.
  - `holds(arm.plate, supports=Support(earth_tube))`: worst member 0.064 of allowable, 0.22mm deflection.
  - Seven potential-overhang warnings remain, allowed with reasons: the 0.95mm retaining ring round each bearing opening (5 seats), and each ball's 8mm blind-bore roof (2).
- **Faults found by the checks and fixed:**
  - D-bores overlapped the round rods, so I modelled D-cut rods.
  - A D-bore landed mid-slot in the handle (`Holes.through` defaults to the face centre).
  - The arm's first bolt circle was blocked by idler J (`reach`), so I turned it 45deg.
  - **At day 91 the crank knob (40mm radius) hit the Earth tube's flange.** Only the static check at that date caught it; the year sweep did not, because the handle was not in the train. Fixed: crank 32mm, handle carried by X, a crank-turn sweep added.
  - Moon heading was 134deg off at the epoch (see stuck point 2).

## 2. Stuck points

1. **Gears riding on a turning arm that another train drives** (a differential or epicycle).
   - Wanted: declare gears Gc, J, Gp on the Earth arm, with the arm turned by its own train, and sweep the year with the Moon arm moving against everything as the arm turns.
   - Had to: no aicad object does this (`Planetary` has a ring and a fixed carrier). I split the machine in two frames.
     - The base train carries the arm (`carried=`) for the year sweep.
     - The arm is a sub-assembly in its own frame, with a `rel` parameter equal to the Moon tube's turn minus the arm's turn, and its own relay `Train`. The Moon's orbit is swept there.
     - The Moon-vs-Sun clearance is a measure at the epoch.
   - Consequence: aicad never checks the two frames agree. My Moon-arm ratio check is arithmetic on two trains' `motion` values with the frame relation typed by me; real confirmation came from measuring positions at three dates.
   - Would help: a gear link whose carrier is another motion (`carrier=arm_motion`), or nested motions in one sweep, `mech.turns(self, [arm_swing, moon_swing])`.
2. **A part bolted to a gear: where does it point in space?**
   - Wanted: the Moon arm to point at the Sun at the epoch, with its bolt holes matching Gp's inserts.
   - Had to: `Mesh.pose_b` turns are not periodic in the input angle (a 360deg change in the input changes the driven turn by 360 x za/zb). My first analytic epoch phase used a different 360deg branch than the Train and put the Moon 134deg off (found by measuring the bbox). I now compute the offset from the Train's own epoch pose and pass it as a parameter. The same trap applies to the Earth tube's insert circle (`insert_start`).
   - Would help: `train.turn_at(part, crank)` that returns the unwrapped world turn, or a `train.align(part, heading=)` helper.
3. **No ratio search for a compound spur train.** Only `Planetary.options` exists. I wrote a brute-force tooth-count search outside aicad (`tools/tooth_search.py`, four iterations: equal centre distance, mixed modules, free centres, and "big gear clears the 30mm tube"). Would help: `mech.Train.options(ratio=, stages=2, fits_in=, within=0.1%)` that ranks tooth sets and reports each stage's centre distance.
4. **A ratio-vs-target check.** I wrote the `check()` by hand, formatting the numbers and error myself. Would help: `ratio_is(train, member, target, within=1%)` that prints the error.
5. **A bearing that is not in the catalogue (6806).**
   - Wanted: `BallBearingSpec(name="6806", bore, od, width, shaft_shoulder=33*mm, housing_shoulder=39*mm)` usable in `hole.bore(shoulder=True)`.
   - Had to: plain lengths crashed with a bare traceback, `AttributeError: 'Quantity' object has no attribute 'source'`. `cards.sourced(q, "text")` then failed with "bad-card: 33mm has no Source". I found by Python introspection that it needs `Source(title, where, kind)`, kind one of standard, maker, public, typical.
   - Would help: accept lengths with a `typical=True` note, or say what a shoulder takes in the error. The catalog line "your own: Bearing(name=...)" does not lead to the working form.
6. **No D-cut rod part.** Gears with D-bores interfered with a round `Rod` (the flat intrudes), and `Shaft` is only a hole spec. I made `DRod` (a `process="none"` part). The gearbox example does the same by hand. Would help: `Rod(8*mm, flat=7.5*mm)`.
7. **Holes default to the face centre, not the part origin.** `Holes(...).through(slot_top_face)` put the D-bore at the slot's middle. The only symptom was a no_interference overlap with no hint. A "this hole is 20mm from the part's origin" note would have saved a build.
8. **Sweeps only see what is carried.**
   - The handle on a train member was left still in the 13-turn year sweep until I added `carried=[(handle, x)]`; the knob/flange collision then showed only at one date's static check. A `carried=` omission could be warned when a part shares a Train member's axis.
   - Rigid samples are 80deg of crank apart in the year sweep; fine for the arm (6deg a step) but it cannot prove a fast-turning part, so I added a separate crank-turn sweep.
   - A failing `also=` pair prints "the train binds as it turns: place every member at train.poses(input)", which is wrong advice for a handle touching a flange.
9. **Hand-crank effort, friction and backlash are not modelled.** `mech.drives` is for motors. There is no check of torque through 10 bearings and 4 meshes, of accumulated backlash at the Earth arm's end (4 meshes of 0.1mm), or of printed tooth strength at module 1.5. I assume a light hand.
10. **Axial retention is not modelled** (no retaining ring, E-clip or collar parts; no bearing preload). The stack stays together by gravity; I note it only.
11. **`holds()` cannot take a bearing as a support.** I supported the arm on the Earth tube as if rigid; the post (a steel rod carrying the Sun), the tube-on-tube bearing loads and the Moon tube are not rated.
12. **Check cost and selection.** A full build takes 75 to 80s (the 105 interference pairs plus three sweeps), and I could not run one named check. I iterated with `measure` and `render`, which skip checks.
13. **Overhang noise from the bearing lip.** `shoulder=True` leaves a 0.95mm ring round the maker's 20.2mm opening, flagged 90deg overhang on 5 seats and needing an `allow` each. A lip that small could be excused automatically.
14. **No date parameter.** Crank-angle-for-date lives in my `crank_for()`; the epoch (new moon, Earth on +x) is a convention I built into the phases.

## 3. Commands that failed

My own mistakes:
- `echo ======` in zsh ("= not found"), alongside `aicad help layout` (its text printed; the command exited 1).
- `sed -i` on macOS, three times (BSD sed needs an empty suffix argument).
- First Python probe: `m.centre_distance.to("mm")` raised "UnitError: cannot express 45.9313mm in 'mm'". `.to()` takes a unit object, not a string, and the message does not say so.
- Calling a method named `relay` that clashed with a port `relay`: `AttributeError: 'function' object has no attribute 'motion'` (ports and methods share a namespace). I renamed the method.
- Using `self.arm` in `carried=` before it existed: "unknown-role: orrery has no ... 'arm'".
- `NameError: CJ` inside `checks()` (a missed import): a 54s wasted build.
- Two builds in one tool call exceeded the 120s tool limit and went to the background.
- One Write refused ("modified since read") after I had edited the file with Python.

aicad errors, all with good messages except where noted:
- `aicad build parts/scratch.py`: unknown-param for `pockets: int` ("a plain class attribute, not a parameter ... vary it with a subclass"). Clear.
- Bearing seat with a custom 6806: `AttributeError: 'Quantity' object has no attribute 'source'` (bare traceback), then "bad-card: 33mm has no Source".
- unknown-role: `earth_tube.body has no face 'end': a full (360deg) Revolve has no start or end; faces: side, side[0..5]`. Fixed by keying the top segment.
- unassigned-feature: "uses a datum made inline, never assigned" (the Moon's Datum.axial). Clear.
- screw_fits: M3x10 "engages 7.2mm, deeper than the 6.7mm insert hole: it bottoms out; M3x8 engages 5.2mm" (Moon arm); M3x8 "engages only 3.2mm" (arm to Earth tube, fixed with M3x10); M3 flat x12 "engages only 2.2mm" (fixed with x16). Useful and exact.
- no_interference: D-bore vs round rod (x, y, y2, a, handle); handle bore at the wrong place; handle vs Earth tube at day 91.
- reach: "arm.plate.screws hole 0 at (29mm, 0mm) is blocked by arm.j ... fix: an access hole". Fixed by turning the bolt circle 45deg.

## 4. Renders and exports (inside the project)

- `renders/day-000/orrery-iso.png`, `orrery-top.png`: day 0, crank 0deg, Earth on +x, Moon between Earth and Sun.
- `renders/day-091/orrery-iso.png`, `orrery-top.png`: day 91.3, crank 1203.24deg, Earth at 90.05deg, Moon heading 303deg.
- `renders/day-183/orrery-iso.png`, `orrery-top.png`: day 182.6, crank 2406.49deg, Earth at 180.1deg, Moon heading 66deg.
- `renders/section/orrery-front-section-xz.png`: section through the axis (post, Moon tube, Earth tube, bearings, arm).
- `exports/print/*.stl`: 27 printable parts, each in its print pose (`aicad export --each`), including `orrery.floor.stl`, `orrery.deck.stl`, `orrery.moon_tube.stl`, `orrery.earth_tube.stl`, the gears, the arm parts, `orrery.sun.stl`, spacers. Bought parts are skipped by aicad as "process none: bought in".
- `exports/orrery.step`: the whole assembly at crank 0deg (14MB).

## 5. Tool calls

**About 100 in total** (99 up to the last results, plus one final full-check build at the third date).

| Category | Calls | What |
|---|---|---|
| Learning | 34 | help pages, guides, skills, examples, catalog, probing the gear and train API from Python |
| Building | 38 | tooth-count searches (4), writing the lib parts and the machine, renders, exports, measures |
| Debugging | 14 | build failures and fix cycles, including the Moon-heading branch problem |
| Stuck | 14 | the bearing "source" crash chain (5), D-cut rod and hole-position surprises (3), sweep and carried-part limits (3), frame-agreement and epoch-phase workarounds (3) |

I did not raise any task chips.
