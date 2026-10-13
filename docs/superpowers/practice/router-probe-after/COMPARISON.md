# Router after-probe (R1): comparison

Three fresh agents (a, b, c) designed the router from `BRIEF.md` after R1. The baseline is `../router-probe/project/REPORT.md`.

**Sources.** None of the three agents could write its `REPORT.md`: the harness refused report files. Their full report text came back to the controller and is the source for this comparison. The projects are at `a/project`, `b/project` and `c/project`. Some claims were checked against the code:
- each project's `screw_fits` targets and `drives(force=)`;
- the `assumed` labels in each project;
- `src/aicad/kernel/covers.py`;
- `src/aicad/parts/frame.py` and `src/aicad/parts/frame_data.py`.

## 1. Each probe against the baseline

| | Baseline (before R1) | a | b | c |
|---|---|---|---|---|
| Kinematics | moving table | moving gantry, Y driven by 2 screws | moving table | moving gantry, Y driven by 2 screws |
| Tool calls (about) | 105 (90 aicad) | **57** (40 aicad, 13 full builds) | **68** (49 aicad) | **62** (45 aicad, 11 full builds) |
| Discovery calls | 24 | 15 | 18 | 18 |
| Checks | 120 passed, 2 warnings | **340 passed**, 0 warnings | **200 passed**, 3 warnings (needs-fea, fixity-decides x2) | **291 passed, 11 failed**, 1 warning (capacity-unknown) |
| Stuck points (as listed) | 11 (#11 was a list of small items) | 11 (#11 "worked well"; #4 repeats #3, so 9 real) | 15 | 12 |
| Catalog bought parts | rails and carriages only | SFU1204, BK10/BF10, MGN12/12H, 23HS22-2804S, Misumi slit coupler, DC52 500W, C3D #102, HFS5-4040, HNTT5, igus 08.20.038 chain x2, Sorbothane feet | the same, plus HBLFSN5 brackets; one chain; 4040 ladder | the same, plus HFS5-2080/2040 and HBLFSN5; 2 chains |
| Assumed sizes | screw, nut, BK/BF, motor, spindle, chain, feet (all drive parts) | **no drive part**. Assumed: the controller's hole pattern, an M6 wood insert (none in the catalog), the 25mm MDF sheet, a 35N gas strut (stated as a force, not modelled) | **no drive part**. Assumed: the controller's hole pattern, the toe clamp's load, the gas strut | **no drive part**. Assumed: the controller's hole pattern, the DC52 nose (as in the example), a **6mm cutter, 6 x 15 x 50mm** (no metric cutter in the catalog), the gas strut |
| Screws on bought parts checked | BK/BF, motor and nut flange **refused** (no hole spec) | all: rails, carriages, nut, BK, BF, motor, coupler clamps, T-nuts, board | all of these | all, except the 11 bracket side screws, which fail on catalog data (section 4) |
| Drive force stated | none; 50N assumed by hand, outside `drives` | 30N, from `cutting_force` (hardwood 20.9N ±40%), every axis | 25N (hardwood 15.6N), every axis | 30N (hardwood 26.1N with spindle= and rpm=), every axis |
| Z holding | not checked ("the spindle falls") | 35N strut, `drives` holding passes (band 32.2 to 37N) | 35N strut, passes (32.5 to 37.3N) | 35N strut, passes |
| Three-axis sweep | no: `turns` took 2 slides, so pairs only | `turns([x, y, z])`, both chains re-solved | `turns([x, y, z])`, chain re-solved | `turns([x, y, z])`, both chains re-solved |
| `covers` | by hand: corner measures | passes, with 0mm to spare | passes, with 0mm to spare | passes, with 0mm to spare |
| Tip reaches the spoilboard | a 0.5mm gap (contact counted as a collision) | 1mm in, under `allow=` | 1mm in | 1mm in |
| Work clearance | checked with a `work_h` override | about 59mm, measured | 60mm, measured | about 70mm, measured |
| Mass, feet | 48kg; feet not rated | 47.5kg; `feet_ok` on 6 feet | 40.9kg; `feet_ok` on 4 feet | 49.6kg; `feet_ok` on 6 feet |
| Build result | ok | **ok** (with `--timeout 900`, 2.5 to 3 min) | **ok** (75s quiet, 2 to 5 min shared; one build timed out at 120s) | **FAILED**: 11 bracket failures (2 min 45s) |

## 2. Criterion 4 (R1 spec §7)

| Clause | a | b | c |
|---|---|---|---|
| Catalog parts for every bought drive part | met | met | met. The 6mm cutter is assumed, but the cutter is not a drive part, and the catalog has none. |
| Every bought part's screws checked | met | met | met in intent: the bracket screws are checked and fail on catalog data |
| Drives sized with a stated force, and Z back-driving handled | met (30N; strut) | met (25N; strut) | met (30N; strut) |
| All three axes swept | met | met | met |
| Fewer than about 105 calls | met (57) | met (68) | met (62) |
| Fewer than 11 stuck points | borderline: 11 listed, about 9 real | **not met** (15) | **not met** (12) |
| **Per probe** | **met** (with a generous count) | **partly** | **partly** (and the build fails) |

**Overall: partly met.**
- **The capability clauses are met by all three probes, with clear evidence:**
  - catalog drive parts;
  - screws checked on every bought part;
  - a stated force, and Z holding;
  - a three-axis sweep.
- **Calls fell 35 to 46%,** and checks rose 1.7 to 2.8 times.
- **The stuck-point count is not met.** The count is about the same. What changed is the kind of stuck point:
  - the baseline's were missing parts and unreadable holes, which R1 fixed;
  - the after-probes' are next-layer gaps: stiffness, gantry drives, T-slot hardware and frame joints.
  - Most of these are things the baseline's agent could not reach.

The one build failure (c) is an aicad data defect, not the agent's error.

## 3. Stuck points: recurring and one-off

### Recurring (two or more probes): real gaps

| # | Gap | Probes | What happened |
|---|---|---|---|
| R-1 | **No tip-deflection or stiffness chain** | a3, a4, b6, c4 (3/3) | `holds` covers beams only. Carriages are "needs FEA" or left off the path. The screw, nut, BK10 and coupler have no axial stiffness, and the spindle has no stiffness data. A passing `holds` does not print its deflection. A tip load with only the beam on the path "passes" with "nothing to hold" (a). All three summed it by hand. |
| R-2 | **Drive stiffness and backlash: reported, not checked** | a4, b §1, c4 (3/3) | `drives` prints 0.05mm of nut play and the C7 lead error. There is no lost motion under the cut, and the coupler's catalog stiffness is not used. |
| R-3 | **Spindle clamp grip unchecked** | a5, b8, c7 (3/3) | No check of preload × μ against the cut and the spindle torque. Two probes did a hand VDI-style estimate. |
| R-4 | **Extrusion frames in `holds`: T-nut and bracket joints not recognised** | a §1 ("the path is not connected"), b3, b14, c10 (3/3) | b and c got "0 joints" and **a pass**; a got a refusal for the same kind of frame. Brackets are "needs FEA". It is unclear whether the stages' weight reached the members. |
| R-5 | **`screw_fits` cannot pair a hole group with T-nuts** | a6, b4, c (failed commands 7 and 8) (3/3) | A part pattern, a nut's `screws` port and a list of Holes were all refused. All three split their patterns into single-hole `Holes`; a ended with 42 of them. In b the refusal also **stopped the remaining checks**. |
| R-6 | **Work clearance cannot be checked, and `covers` does not require the tip to reach the plane** | clearance: a, b2, c12 (3/3 measured by hand); covers: a2, b1 (2/3) | `covers(by=[x, y, z])` passes while its own message says "never reaching it". `turns(allow=)` reads as "may enter", not "must". |
| R-7 | **Two-motor gantry axis** | a1, c1 (both moving-gantry probes; b chose a moving table to avoid racking) | `drives` charges each motor the whole gantry (23 to 25kg). Both cut Y's acceleration (to 800 and 700mm/s²). Nothing models racking or the two screws staying in step. |
| R-8 | **Motions and checks across sub-assemblies** | a1, b11, c2 (3/3) | A machine-level Slide cannot move parts inside a sub-assembly. `holds` needs re-export ports. Carriages inside a moved sub-assembly are not found as bearings, so friction falls back to a 0.25 placeholder: **90.6N against the true 5.8N** (c). a and c pulled carriages up to machine level. |
| R-9 | **T-slot hardware placement** | b5, b10, c9, c (failed command 3) (2/3) | Slot names go by side, not top or bottom. The u/v axes flip with the extrusion's axis. Ports with "-" cannot be measured. Nothing checks that a T-nut sits in its slot: b's nuts floated 20mm below the rail with no error. c's 63 T-nuts made the build 50% slower. |
| R-10 | **Build time and the default 120s timeout** | a (failed command 6), b12, c9 (3/3) | Full builds took 1.5 to 5 min. Two of three hit `kernel-timeout`, and overrides were skipped to save builds. |
| R-11 | **The spindle cradle is placed for a long cutter** | a8, b (§1), c (§1) (3/3) | All three moved the copied example's cradle 22 to 25.4mm down the Z plate, because a #102 sticks out about 20mm against a #201's 45.5mm. a also needed a thicker spoilboard. |
| R-12 | **The bed's floor against T-nuts** | a (failed command 9), b (§1) (2/3) | The example's 14mm floor over a 6mm T-nut fits no stock M5. Both deepened the counterbore. The check caught it (good), but every frame-mounted copy of the example meets it. |
| R-13 | **Drag-chain ends not mounted** | a10, c11 (2/3) | The chain has no mounting holes. Its moving end floats, and no check ties it to the carriage. |
| R-14 | **Catalog gaps for cutting and work-holding** | c5 and b §1 (no 6mm or metric cutter); a9 (no MDF insert or tee-nut); b9 (no clamp concept) | Each was assumed or modelled by hand. |
| R-15 | **Docs contradict `holds`** | b13, c10 (2/3) | `help structure` says "CNC frames have no allowables", yet 6061 is rated. Sections are labelled "effective: walls round an infill core". |

### One-offs

- a7: `DragChain(tray=)` refuses a `fdm.split` tray, so a has no split printed part left.
- b7: the 25 to 30N design point overloads a 1/8in cutter (72% of its allowable); `drives` never sees this.
- c6: `reach` has no assembly order (the same as the baseline's #5, which R2 plans).
- c8: no static interference check at rest. A rail ran 17mm into a motor plate, and only a later `reach` caught it.
- b15: comparing a NEMA 17 needs another motor plate.
- c3: the bracket data defect (section 4).

## 4. aicad defects the probes hit

| Defect | Command → message | Evidence |
|---|---|---|
| **HBLFSN5 hole 2mm off the slot** | c: `aicad build parts/router.py --root .` → 11 × "2.00mm off-axis ... move by (0, 0, -2)mm"; the suggested move would sink the bracket into the extrusion | `frame.py` puts the holes at `mid = (t + L)/2` = 12mm from the corner, against a 20-series slot centre of 10mm. The leg sizes are `BRACKET_TYPICAL` (Misumi's drawing was not tabulated). Every inside-corner use fails. |
| **`covers` passes when the tip never reaches the plane** | a and b: `pass covers(...) ... the tip stays 24.4mm to 104mm above its plane over these slides, never reaching it: lower it` | `kernel/covers.py:121-146`: the "above" case returns PASS ("passes over"), per Decision 31. The design is deliberate, but two of three agents read it as a false pass, and one shipped a 50mm error until it measured by hand. With Z in `by=`, the check should fail. |
| **`holds` passes vacuously** | a: `holds(x.bed, loads=Load(cutter.tip, 30N))` → "no load reaches the path: nothing to hold" (pass); b and c: extrusion frame "4 parts, 0 joints" (pass) | Unconnected members pass in b and c but are refused in a ("the path is not connected"). The verdict depends on which members are listed. |
| **Friction placeholder inside a moved sub-assembly** | c: `drives` → "no bearing among its parts: a printed bushing's μ 0.25 (a placeholder)"; `carried=` the carriages → "inside gantry, which does not export this motion" | 90.6N of friction against the true 5.8N: Y failed at x0.6 for a wrong reason. |
| **Ports with "-" cannot be measured** | b, c: `aicad measure ... t.ry.slot_-y0.center` → `bad-expression: unexpected character '-' at column 9` | The extrusion's own slot ports cannot be addressed. |
| **One refusal stops the remaining checks** | b: `screw_fits into= takes a Holes ..., got [<Holes>, ...]` → 157 passed, 1 failed, and the rest never ran | The failures after it are hidden. |
| **Default timeout too short for R1's own machine size** | a: `kernel-timeout ... running checks() of router.x.z`; b: `kernel-timeout ... evaluating drag_chain.moving_frame` | Default is 120s; builds take 75s quiet and up to 5 min shared. |
| **The `fdm` import is missing from help** | a: `import-error: cannot import name 'fdm' from 'aicad'` | `aicad help fdm` shows `fdm.split` without `from aicad.kits import fdm`. |
| **A build path relative to the working directory is refused** | c: `aicad build docs/.../parts/probe.py --root docs/.../project` → `bad-target: no such file` | The help says such paths are accepted. The baseline hit the same (its failed command 1). |
| **Misleading `holds` output** | c: the gantry joints print "infkN (... t ?)"; 6061 sections are labelled "effective: walls round an infill core" | The numbers are those of the solid section. |
| Small | c: `aicad help building-mechanisms` → invalid choice (it is a skill); a: a tuple class attribute is read as an unknown parameter; b: `ambiguous-joint` for a T-nut jointed hole to hole | All three messages named the fix. |

Design catches where aicad helped, not defects:
- T-nut screws bottoming out (a, b);
- `reach` naming the ball-end key and the access hole, and the tray facing the desk (a, b);
- `feet_ok`'s per-foot numbers (a);
- the cutter's own deflection at 25N (b);
- `turns` finding the X plate against a gantry plate (a).

## 5. Top gaps for the next milestones

Ranked by recurrence and by how much each one decides whether the machine can do the job:

| Rank | Gap | Probes | W1 (cable runs) | R2 (stiffness) |
|---|---|---|---|---|
| 1 | Tip-to-ground stiffness chain (R-1), drive lost motion (R-2), and a vacuous `holds` pass | 3/3 | no | **yes**: its core ("springs in series, carriage and screw stiffness in `holds`, beam torsion"). It must also print the deflection on a pass, refuse "nothing to hold", and add backlash as lost motion. |
| 2 | Extrusion frames: T-nut and bracket joints in `holds`, and unconnected members refused (R-4) | 3/3 | no | **partly**: "plates and joints" is planned, but T-slot joints must be named in scope |
| 3 | Moving-gantry drives: shared mass, racking and step; Slide, `carried=` and bearings across sub-assemblies (R-7, R-8, and the friction defect) | 2/2 gantry probes; 3/3 for sub-assemblies | no | no (the racking stiffness touches R2) |
| 4 | T-slot hardware: `screw_fits` from hole pattern to nut pattern, a nut-in-slot check, slot naming, measuring "-" ports, the HBLFSN5 hole data (R-5, R-9, and the defects) | 3/3 | no | no |
| 5 | Spindle clamp grip (R-3) | 3/3 | no | **not as drafted**: it sits naturally beside the tip chain (preload × μ against the cut and the torque) |
| 6 | `covers` must reach the plane when Z is in `by=`, and a work-clearance check or `work=` envelope (R-6) | 3/3 | no | no (cheap; could ride with any milestone) |
| 7 | Build time and the timeout (R-10) | 3/3 | no (W1 adds per-pose solving, so it adds time) | no |
| 8 | Drag-chain ends: mounting holes, a moving end tied to the carriage, a tray made of split or several parts (R-13, a7) | 2/3 | **partly**: W1 clamps cables at the chain's brackets but does not tie the chain's moving end to a carriage port | no |
| 9 | The example's cradle placement (R-11), its bed floor against T-nuts (R-12), metric cutters and MDF work-holding (R-14), and the docs (R-15) | 2 to 3/3 | no | no (cleanups to the example, catalog and docs) |
| 10 | `reach` with a part removed (c6), and a static interference pass (c8) | 1/3 each (the baseline also had `reach`) | no | **yes** for `reach` with a part removed; no for interference |

**What W1 covers.** No after-probe listed cables as a stuck point: the brief asks for a drag chain, not cable lengths, and every chain was drawn empty. W1 answers the user's request (wire runs and cut lengths) and the plotter and E1 probes' items. It does not answer any recurring router gap except, in part, rank 8.

**What R2 covers.** Ranks 1 and 10, part of rank 2, and rank 5 if the clamp grip is added. Ranks 3, 4, 6 and 7 are recurring and fall in neither milestone:
- the gantry drives;
- the T-slot hardware;
- the `covers` and work-clearance check;
- build time.

The bracket data (rank 4) and `covers` (rank 6) are small fixes that would turn c's build green and close a false pass seen in two of three probes.
