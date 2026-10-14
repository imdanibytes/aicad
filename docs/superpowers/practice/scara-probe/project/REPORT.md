SCARA PROBE REPORT (aicad, project /Users/danibytes/workspace/aicad/docs/superpowers/practice/scara-probe/project)

Result in one line: a desktop SCARA that builds ok with 131 checks passing (`uv run aicad build parts/scara.py` and `aicad test`, about 2.5 min per full build). The pen-lift servo's cable through the two joints is NOT done (stuck point 11). The elbow motor's cable through the shoulder is done and passes cables_ok.

========================================================
1. WHAT I BUILT
========================================================
File: /Users/danibytes/workspace/aicad/docs/superpowers/practice/scara-probe/project/parts/scara.py (one file; its docstring has the intake, options, pieces, loads and the answers to every skill Check item).

Layout (mm; z up from the table, shoulder axis at the origin, +y toward the sheet)
- Sheet: A4 landscape 297 x 210, centred on the shoulder, near edge 90 in front of the axis. The far corners are 334.7 from the axis.
- Links L1 185, L2 175 (reach 360). Elbow-left kinematics. Joint angles needed over the sheet: shoulder -5.4 to 117.1 deg, elbow -151.2 to -43.2 deg. Stops: -12 to 125 and -158 to -36.
- Poses are params: `-o q1=47.3deg -o q2=-43.2deg`. q1 is the shoulder from +y, CCW positive. q2 is the elbow from link 1.

Made parts (PETG, 0.4 nozzle, all inside the 220 bed)
- Base: deck 100 x 131 x 6 at z 42-48 on 4 legs, 2 under-deck ribs, printed deck down.
- 2 identical bearing housings: 66 mm flange with 3 M3 inserts, 44 mm boss, a 6002 pocket from each end. Printed flange down.
- Link 1: plate 64 x 213 x 5 at z 72-77, 2 edge ribs, hub tower, elbow-motor mount.
- Link 2: plate 50 x 157 x 5 at z 8-13, hub tower, pen end block, servo block.
- Pen sleeve.

Bought parts
- 2 x NEMA 17-40.
- 4 x 6002 bearings: custom spec, not in the catalog.
- 2 hollow steel tubes (15 x 12 mm, 85 and 99 long), spacers and collars.
- 16T pulley on each motor, 80T and 60T pulleys with 15 mm bore (custom specs).
- 2 closed GT2 belts, stock 224 and 332 mm.
- SG90 and horn, 10 x 130 pen.
- 17HS19 lead, igus CF9_INI_4X034 (cut 120 mm +25/-0, 0.14 m).
- M3 and M2 screws, M3 inserts.

How it works
- Shoulder: motor hangs under the deck (low), 16T to 80T = 5:1. The 80T pulley and link 1 clamp onto a hollow shaft turning in two 6002 in the base's housing. The housing hangs under the deck, bolted by 3 M3 into inserts.
- Elbow: motor sits on link 1 55 mm from the shoulder, 16T to 60T = 3.75:1. The 60T pulley and link 2 clamp onto a hollow shaft hanging from two 6002 in a housing on link 1's plate.
- Pen lift: SG90 with mech.Swing on the horn and mech.Follower on the sleeve. Gravity lowers the pen, lift is 0-30 deg.
- Total mass 1487 g (29 parts): base 142 g, link 1 100 g, link 2 206 g, each motor 280 g, each housing 58 g.

Numbers aicad checked (all pass)
- Reach: the pen tip, measured with `aicad measure head.pen.body.bottom.center` at the IK poses, lands within 0.05 mm of each sheet corner and the centre, tip z 0.5 over the paper. Corners (-148.5,300), (148.5,300), (-148.5,90), (148.5,90) and the centre (0,195) were all measured.
- Hand-written checks over a 49 x 33 grid of the sheet:
  - IK solves every point.
  - Stops lie 3 deg beyond the joint angles the sheet needs.
- Torque at the worst pose, 2 N square to the arm:
  - Shoulder: farthest corner, r 334.7 mm, joint 0.669 N.m, motor 0.141 N.m.
  - Elbow: 2 N x 0.175 m, motor 0.098 N.m.
  - The checks hold each motor to at most half the catalogue's LOW-band holding torque (0.35 N.m; nominal 0.48).
  - Stepper give under 2 N moves the pen 0.82 mm (limit 1 mm). Shoulder 5:1, elbow 3.75:1, 95% per stage (typical).
- Belts (belt_ok):
  - Stock lengths 224 and 332 mm reached by moving motors 0.55 and 2.2 mm.
  - Teeth in mesh 6 and 7, wraps 140 and 165 deg.
  - Tension set to 15 N a span.
  - holds on each belt loop: elbow x0.96 of allowable, shoulder x0.73. They failed at the default 44.5 N (x7.08 and x2.28), so I added ribs and lowered the tension.
- holds on the pen load, 2 N sustained at the worst direction:
  - Link 2 cantilever: x0.06.
  - Link 1 with the force and its moment at the elbow: x0.03.
  - Base at the shoulder: x0.55.
- Collisions:
  - turns over the shoulder window (belts re-solved at every step), the elbow window, and the pen lift (turns on the swing and follower, plus mech.lifts).
  - 28 no_interference pairs pass.
- Fits:
  - screw_fits for the housing screws (M3x8 into inserts), motor screws (M3x10 deck, M3x5 plate) and servo tabs (M2).
  - reach for every screw and grub screw, each at a pose that opens it, with desk=False for the ones driven up from under a plate.
- Printability: min_wall passes, nothing over the bed, 21 potential-overhang warnings all allowed on their feature with a span in the reason (counterbore floors, insert holes, the 3 mm bearing lips bridged over 32 mm, the servo pocket roof over 23 mm). Bridges over 10 mm depart from the designing-for-fdm skill; said in the docstring.
- Cables (cables_ok): the elbow motor's cable is two cables.
  - lead_e: stock lead, a custom 4 x d fixed bend, 41.7 mm free, from the motor to a junction on link 1's hub top.
  - cable_e: CF9_INI_4X034 straight down the hollow shoulder shaft to a bulkhead terminal under the housing. Free 81 mm, cut 120 mm +25/-0.
  - `aicad export --format cables` wrote the cut list and harness.

Departures from the skills (also in the docstring)
- No tensioner as a Slide of an idler. I allowed `belt-tensioner`: each belt is tensioned by sliding its motor.
- The torque check is hand-written because mech.drives cannot size a belt to a rotating joint.
- No fillets or bed chamfers added.
- The options (belt vs planetary vs gears; elbow motor on the arm vs in the base; hollow shaft vs outside loop) are argued in the docstring but not modelled twice for `aicad compare`.

========================================================
2. STUCK POINTS (wanted / did instead / what would help)
========================================================
1. A reach-over-the-sheet check for a rotary workspace.
   - Wanted: `mech.covers(tip, sheet, by=[shoulder, elbow])`.
   - Got: "covers by is the slides the tip reaches over", so it takes slides only.
   - Did: wrote ik()/fk() in Python, a grid check, and measured the pen tip at the corner poses.
   - Would help: covers accepting Swings (or any motion with a pose), and a `Swing.to()` pose sweep returning a tip point.
2. A sweep of two joints together.
   - Wanted: `turns(self, [shoulder, elbow])`.
   - Got: "turns takes a list of Slides or a Swing and its Followers."
   - Did: swept each joint alone over a window of the sheet's inverse-kinematics angles, which my window() computes from the other joint's angle. Combinations come from separate `-o q1= -o q2=` builds.
   - Would help: turns over a rectangle of two Swings, as it does for two Slides, or a pose-grid option.
3. Motor torque for a belt reduction to a rotating joint.
   - Wanted: mech.drives for a 2 N side load at the pen over a belt reduction.
   - Got: "a belt link drives a Slide".
   - Did: a check() from the pulley tooth counts, the pen's distance from the shoulder axis at the worst pose, and `NEMA17.torque.holding.tolerance`. I found that attribute by introspecting the spec in Python; it is not in the docs.
   - Would help: a rotary output for Train/drives (the joint torque from a force at a tip port), and the worst-pose search.
4. A tensioner for a stepper belt.
   - Wanted: tension by sliding the motor, the usual way.
   - Got: belt_ok accepts only a Slide of an idler. The nema_motor card's round holes (bolt-square within 0.2) conflict with slots.
   - Did: allowed `belt-tensioner` with a reason, and tuned the shaft spacing to stock lengths.
   - Would help: a motor Slide as a tensioner, with slots allowed by the card.
5. reach() reads only the finished machine.
   - Problem: the housing screws sit under the 80T pulley and under link 1, which are fitted after them.
   - Did: moved the screws out to r 29, narrowed the deck to 100 mm so the key's 20 mm hand clears its edge, picked an `at=` swing pose per screw group, used any_of, and desk=False for the bench ones.
   - Also: the elbow motor's screws, driven from under link 1, have no pose that clears the base; I narrowed the deck's front to y 36.
   - Would help: an assembly order, or a way to check a screw before a later part exists.
6. A pose needs its own swing.
   - Problem: `Swing.to()` outside the swing's own range fails ("lies outside its range").
   - Did: four swings (two windowed for turns, two full-range for reach/cables) and listed all four in cables_ok.
7. Sub-assemblies and carried=.
   - Problem: a sub-assembly part in carried= is refused ("head.servo is inside head, which does not export this motion").
   - Did: carry the whole sub-assembly.
   - Would help: a nested motion that follows its parent swing automatically (the elbow's axis moves with the shoulder).
8. Support for holds needs a part or a port.
   - Problem: a table Part works as Support(part) but then blocks reach(), since the desk counts as geometry.
   - Did: a feet frame port on the legs.
   - Also: holds cannot cross a bearing, so the load path is three holds with a force and moment I computed.
9. PETG against a stepper.
   - holds derates PETG to x0.52 for anything touching a stepper (assumed 50 C) and suggests ASA. The brief says PETG.
   - Result: ribs and a 15 N belt tension. The tension is my design value, said in the docstring.
10. Cables through a hollow shaft.
    - cables_ok sees only a straight span down the axis. There is no torsion model (+-68 deg over 81 mm is about 840 deg/m).
    - Its life line still says "bends at 5.d: 5 million double strokes", which does not apply to a twist.
    - Would help: a torsion rating on the cables (CFROBOT) and a twist check for spans whose ends turn about their own line.
11. The pen-lift cable is not routed through the joints.
    - Wanted: servo to controller through the elbow and the shoulder.
    - Evidence, built in `experiments/servo_cable.py` (kept outside parts/, it fails by design). The unrouted span says "can't turn at R20 ... needs 210.5mm" and "passes into link1 ... add a clip".
    - Why I stopped: the elbow's tower has no side exit, a 90 deg turn needs R20 free space around a 12 mm bore, there is no room under link 2 (8 mm to the paper), and there is only 24 mm between the deck and link 1 for an outside loop (needs 40-70). Each clip is placed by hand and each trial costs a 2.5 min build.
    - Would help: a larger-bore hollow joint or a service-loop helper, routing around obstacles, and a cable-room check that says how much room a loop needs.
12. Cable seating and bends.
    - The stock lead's default 10.d bend failed the turn (needs 61 mm, had 39). I made a custom 4.d fixed lead spec.
    - A terminal 15.9 mm off its part failed JST_XH's 10 mm allowance. I made a custom 20 mm bulkhead terminal.
    - Both are unverifiable assumptions, labelled in the docstring.
13. Bought-in sizes outside the catalog.
    - 6002 bearing, 80T and 60T pulleys with 15 mm bore, 15 mm tube. `hole.bore(shoulder=True)` refused the custom bearing ("give the lip's diameter").
    - The skills' "no bought-in size from memory" rule cannot be checked for these.
14. Little documentation.
    - Only the servo recipe documents Swing, Follower and Slide-like motions. `planar_motion` is exported but undocumented.
    - `help api` printed two different mech lists on two runs (the repo was being edited), so a name's presence is not stable.
15. check() detail.
    - The third positional argument of check(name, ok, detail) is not shown when a check passes (just "passed"), so I put the numbers in the check names.
16. Run time.
    - A full build is about 2.5 min, with 15 other aicad builds running in the repo. cables_ok and the sweeps are most of it.
    - I added an env var `SCARA_FAST` that skips them while iterating (25 s).

========================================================
3. COMMANDS THAT FAILED
========================================================
aicad failures (errors, not design failures):
- `aicad inspect FILE PATH --no-skills`: "unrecognized arguments: --no-skills" (inspect, measure, render take no skills flag; only build does). Hit 7 times in one loop.
- `mech.turns(self, [swing, swing])`: refused (see 2.2).
- `mech.covers(..., by=[Swing, Swing])`: refused (2.1).
- `mech.drives` with a belt-to-pulley Train: "a belt link drives a Slide" (2.3).
- `mech.Swing(about=<Datum feature>)`: bad-gear, "about is a frame or datum port" (a port with the same name as its feature returns the feature).
- Swing carried=[head.servo]: refused (2.7).
- `hole.bore(<custom bearing>, shoulder=True)`: bad-hole, "no shoulder data".
- Port named like a param: duplicate-name 'lift'.
- cables_ok: "by= does not list" a swing, twice; two cables ending at one junction: bad-cable.
- `Swing.to(-12deg)` out of range.
- `aicad build` ambiguous-part without `__main_part__`.
- The unrouted servo cable (experiments/servo_cable.py): turn, clear and length fail.

Build or check failures I fixed:
- exceeds-build-volume for link 1 at 225 mm.
- screw_fits wrong lengths, 4 first-try.
- Pilot wall 0 on link 2's grub holes.
- Interference of the rib with the flange.
- Several reach blocks.
- holds: belts x7.08 and x2.28 at 44.5 N; the elbow belt x2.84 after the ribs.
- Cable turn, seated and clear failures.

My own shell and tooling mistakes, not aicad: `sed -i` on macOS, a zsh `echo ====` and `grep --include` glob, and a Python patch that duplicated half of scara.py (repaired by splicing the file).

========================================================
4. RENDERS AND EXPORTS (all under project/)
========================================================
renders/ (pose angles are q1, q2)
- scara-pose-far_left_corner-iso.png and -top.png (47.3, -43.2)
- scara-pose-sheet_centre-iso.png and -top.png (54.77, -114.47)
- scara-pose-near_right_corner-iso.png and -top.png (-0.47, -122.4)
- scara-compare-poses.png: `aicad compare` of the 3 poses (also exports/scara-compare-poses.md)

exports/
- scara.step and scara.3mf: the assembly
- print/: 6 print-pose STLs, scara.base, scara.link1, scara.link2, scara.housing_s, scara.housing_e, scara.head.sleeve
- cables/scara.cuts.tsv and scara.harness.yml; the cut list is in the file, wireviz is not installed so no harness drawing

experiments/servo_cable.py: the failing servo-cable experiment (not in parts/, so `aicad test` stays green)

========================================================
5. TOOL CALLS
========================================================
About 175 in total. I counted exactly for the first 60 and estimated after that, so treat the breakdown as approximate.
- Learning: about 45 (help pages, skills, guides, three example projects, catalog lookups, a toy Swing test, API probes).
- Building: about 90 (writing and editing the part, builds, renders, exports, measures, docstring).
- Debugging: about 30 (reach rework, holds and belt stiffness, cable seating and turn, the file repair).
- Stuck: about 10 (covers, drives, two-swing turns, the servo-cable experiment).
