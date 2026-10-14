<!-- Saved by the controller from the probe agent's returned text: the harness refused the agent's own write. -->
# Cable probe (W1 baseline): report

Job: wire the desktop CNC router in `project/` (three NEMA 23 motors to the controller board, the spindle to its speed controller, three limit switches), moving cables in drag chains, then check bend radius, chain fill, "not too short" and clearance with aicad where it can.

Short version: aicad has no cable of any kind (no cable type, route, length, bend check, chain fill, connector, limit switch or speed controller). Everything electrical is in my own pure-Python file `lib/cables.py`. aicad contributed:
- the machine's geometry (read with `aicad measure`);
- the drag-chain catalog data;
- a collision sweep (`turns`) that cables could join once I modelled them as chains of cylinders;
- renders.

Every cable size, bend factor, ampacity and connector below is an assumption or from memory of a catalogue, not a datasheet I read; each says so.

## 1. What I built

### 1.1 The cut list

All cables are flex-rated (chain-rated) PUR with a braid shield, so one spool per size serves the static and moving runs. Cut length = the taut route (corners rounded at the cable's static bend radius) + 20 mm per end (10 stripped + 10 service slack; assumed) + a slack allowance (5 % of the fixed runs, 3 % of the tails of a chain cable; assumed), rounded up to 10 mm. The chain portion is the chain's own length (exact, whole links) and gets no slack.

| ID | Function | Type (OD and bend factors ASSUMED, see 1.2) | Moves? | Route (breakdown, mm) | Cut length | Connector at the machine end | Connector at the board / controller end |
|---|---|---|---|---|---|---|---|
| C1 | Y motor to board | 4 x 0.34 mm2 (AWG22) shielded PUR flex, OD 5.6 | no (Y motor fixed on the base) | fixed 642 | **720 mm** | Molex Mini-Fit Jr 5557-04R 4-way + 5556 crimps, mating the motor's pigtail (assumed) | Phoenix MC 1,5/4-STF-3,81 plug, 0.34 mm2 ferrules |
| C2 | X motor to board | same as C1 | no (X motor on the right upright) | fixed 1084 | **1180 mm** | as C1 | as C1 |
| C3 | Z motor to board | same as C1 | yes: X chain | fixed 836 + X chain 360 + tail 209 | **1480 mm** | as C1 | as C1 |
| C4 | Spindle to speed controller | 2 x 1.0 mm2 (AWG17) shielded PUR flex, OD 6.3 | yes: X chain, then a Z chain | fixed 1020 + X chain 360 + tail 247 + Z chain 240 + tail 170 | **2120 mm** | XT60 (30 A), mating the spindle's flying leads (assumed) | 2-way screw terminal, 1.0 mm2 ferrules |
| C5 | X limit switch to board | 2 x 0.25 mm2 (AWG24) shielded PUR flex, OD 3.8 | no (switch on the left upright) | fixed 468 | **540 mm** | 2.8 x 0.5 mm female push-on receptacles on the switch tabs (assumed) | Phoenix MC 1,5/2-STF-3,81 plug, 0.25 mm2 ferrules |
| C6 | Y limit switch to board | same as C5 | no (switch on the base) | fixed 357 | **420 mm** | as C5 | as C5 |
| C7 | Z limit switch to board | same as C5 | yes: X chain | fixed 872 + X chain 360 + tail 261 | **1570 mm** | as C5 | as C5 |

Totals to buy:
- 3 380 mm of the 4 x 0.34 shielded;
- 2 120 mm of the 2 x 1.0 shielded;
- 2 530 mm of the 2 x 0.25 shielded.

Shields: clamp to the board's ground at the board end, leave floating at the machine end (assumed practice). The machine-readable version is `out/cut_list.csv`; `out/cut_list.txt` is the script's whole printout.

The cut length is the same at every position of the strokes. The script evaluates 9 poses (x_pos -150/0/150 times z_pos -40/0/40; y_pos moves no cable); the "pose spread" printed for every cable is 0.0 mm. That is a consequence of the construction: the fixed runs are fixed, each moving tail rides rigidly on the X plate, and inside a chain the cable's length is the chain's length at every position. So "the worst position" is a statement about the chain (section 1.4), not about the cable.

### 1.2 Cable types, chains, chosen limits (what each number is)

| Item | Value | Source |
|---|---|---|
| Motor current 2.8 A, 56 mm, 1.26 N.m | `aicad catalog 23HS22` (StepperOnline) | catalog |
| Spindle 500 W input at 48 V (so 10.4 A) | `aicad catalog DC52` (power_in 500 W; 12 000 rpm at 48 V) | catalog, my division |
| X chain `IGUS_08_20_R48`: inner 20 x 15, R 48, pitch 20, K 195, outer 28.2 x 19.3, bend height 115 | `aicad catalog IGUS_08_20` (igus E2 micro series 08) | catalog |
| X chain length 360 mm (S/2 + K = 345, rounded up to 18 whole links) | aicad's formula; I measured the drawn chain at x_pos -150/0/150 (bbox max x 87.25/162.25/237.25) and my formula x_b + R + outer_h/2 with L = 360 matches to 0.01 mm | catalog + measure |
| Z chain `IGUS_08_10_R48` (80 mm stroke: 40 + 195 = 235, 12 links = 240 mm) | specified only, not placed in aicad | catalog + my arithmetic |
| Cable ODs 5.6 / 6.3 / 3.8 mm | typical for the class (igus chainflex / Lapp OELFLEX FD style), from memory | assumed |
| Moving bend radius 7.5 x d; static 5 x d | typical flex-rated PUR rules, from memory | assumed |
| Ampacity: 10 A per mm2 up to 1.0 mm2, x 0.8 in a chain bundle | rule of thumb scaled from BS 6500 flexible cords (3 A at 0.5, 10 A at 1.0 mm2), from memory | assumed |
| Fill rule: sum of 1.1 d <= inner width, 1.1 d <= inner height, area <= 60 % | typical igus guidance, from memory | assumed |
| Connectors: Molex Mini-Fit Jr, Phoenix MC 1,5 -STF-3,81, XT60, 2.8 mm push-on | from memory of the makers' catalogues | assumed |
| Termination allowance 20 mm per end; slack 5 % / 3 %; round up to 10 mm | my practice | assumed |
| Board: 100 x 75 mm, no connectors in aicad; I put six plugs along its rear edge (motors 4-way 3.81 mm, limits 2-way) | the router docstring says the board is assumed; the plug positions are mine | assumed |
| Speed controller: a 52 x 90 x 40 box in front of the board; switches 12 x 10 x 10 (+x kind 6 x 12 x 10) with a lever | typical PWM controller and Omron SS-5GL-class switch, from memory | assumed |

### 1.3 Routes (coordinates are the router's, mm, mid-travel; all in `lib/cables.py`)

The Y table, the Y motor and the base are fixed relative to each other, so no cable goes to the table. The X plate rides on the gantry beam and carries Z and the spindle. The X motor sits on the right upright and the Y motor on the base. So C1 and C2 are static; only Z's motor, the Z limit switch and the spindle ride on the X plate.

- **C1 Y motor.** From the motor's connector (32.8, 312.7, 36) rearward, behind the motor to the left lane (x = -206), down at the base's rear edge, forward along the base's left corridor (between the table and the left upright), then fan out to the board's rear-edge plug. Needs a saddle on the motor plate (not modelled).
- **C2 X motor.** From the motor's connector (295.2, 151, 239.7) down, behind the right upright (y = 268), along the beam's lower back edge (y = 194, z = 208) to the left, down behind the beam to the base, then as C1.
- **C3, C4, C7 (X chain cables).**
  - From the chain's fixed end F = (0, 160.5, 342.15), left along the beam's top, over the back edge, then down 340 mm behind the beam (x = -194, -182.5, -188 respectively). That drop needs a bracket about every 100 mm, which I did not model.
  - Along the base's corridor to the board (C3, C7), or on to the controller in front of the board (C4, about 400 mm farther).
  - Then the X chain (360 mm).
  - Then a tail from the chain's moving end M = (x_pos, 160.5, 438.15). C3's tail goes to the Z motor's connector (up to z = 506 to pass over the motor). C7's goes to the Z limit switch under Z's mount plate. C4's goes to a Z chain and the spindle's top.
- **C5 X limit.** The switch is on the left upright's inner face, 1.2 mm off it so it needs a spacer. It sits at (-230.6, 114, 330), and its lever tip goes 0.9 mm into the X plate's edge at x_pos = -150. The cable goes down the upright's front edge and fans to its plug.
- **C6 Y limit.** The switch is on the base at (-183, 262, 36). A dog on the table's left face (x = -170) presses its lever at y_pos = +150: the dog and the lever overlap by 1.5 mm over the last 5 mm of stroke. The cable runs along the corridor to its plug.
- **C7 Z limit.** The switch hangs under Z's motor plate (z 393.1 to 403.1, y 37). The plate's top face presses its lever at the top of Z's stroke (z_pos 39.75 of 40).

### 1.4 The checks

| Check | By | Result |
|---|---|---|
| Bend radius, moving cables vs chain R (assumed 7.5 x d) | my script | X chain R48: motor 42.0 mm (margin +6.0), spindle 47.2 (+0.8, nearly nothing), limit 28.5 (+19.5). Z chain R48: spindle 47.2 (+0.8). At 10 x d the motor (56) and spindle (63) cables fail on every series-08 chain (R48 is the biggest in aicad's catalog). **The router as given (X chain `IGUS_08_20_R38`) fails at 7.5 x d**: motor 42.0 > 38, spindle 47.2 > 38. I changed the chain to `IGUS_08_20_R48` in `parts/router.py`; all 156 original checks still pass with it |
| Chain fill | my script | X chain 20 x 15: width 17.3 of 20 mm (86 %), height 6.9 of 15, area 67 of 300 mm2 (22 %). Z chain 10 x 15: width 6.9 of 10 (69 %), area 21 %. Width is the tight one: a 4th cable would not fit the 20 mm chain |
| No cable too short at any stroke end | my script | The farthest the two ends of each cable get apart (straight line) over the 9 poses, against the usable cable: C1 439 of 680 mm, C2 594 of 1140, C3 612 of 1440, C4 583 of 2080, C5 345 of 500, C6 304 of 380, C7 518 of 1530. All ok. The X chain's ends are at most 178 mm apart against its 360 mm length |
| Current | my script, assumed ampacity | C1, C2 2.8 A on 0.34 mm2: 3.4 A capacity, ok. **C3: 2.7 A capacity vs 2.8 A rated (short by 0.1 A, in the chain). C4: 8.0 A vs 10.4 A (short by 2.4 A).** Open: set the speed controller's current limit to 8 A, or go to 2 x 1.5 mm2 (OD about 7.4, needs R >= 56, which no series-08 chain gives) |
| Cables clear the moving parts | aicad `mech.turns` over X, Y and Z (each slide in turn), cables as parts | The build has 219 checks, all passing (the original 156 plus 63 `no_interference` of each fixed cable against nine fixed parts). An earlier build caught one real collision: the Y limit's dog (on the table, sweeping x -178 to -170, z 40 to 48) hit the spindle cable's vertical drop at x = -178 at y_pos = 112.9. I moved that lane to x = -182.5 |
| Clearances read back | `aicad measure distance(...)` at y_pos = 122 | Dog to spindle cable 1.35 mm. Spindle cable to the controller tray 0.65 mm (tight: the lane is squeezed between the tray at x = -187.5 and the dog's x = -178). X-motor cable to the right upright 1.9 mm. X-limit cable to the left upright about 2.5 mm |
| X limit lever engages | `aicad measure distance(router.sw_x, router.x.plate)` at x_pos = -150 | My first placement left the lever tip 0.3 mm short of the plate's edge at the stroke end, so the switch would never trip. The build passed anyway (a pass says nothing about whether it trips). I found it by measuring; moved the switch 1.2 mm; distance is now 0 (tip 0.9 mm in); the 219 checks still pass |
| Geometry in the model agrees with the script | `aicad measure router.cableN.volume` | volume / cross-section gives the fixed runs' polyline lengths to within 1 % (C1 673 vs 668 mm, C2 1164 vs 1157, C4 1075 vs 1071, C7 904 vs 901). The same coordinates are in both places; this does not check the coordinates themselves |
| X chain at x_pos = +150 | `aicad measure` | The R48 bend reaches x = 237.25, 7.5 mm over the right upright's inner face (229.7), above its top (342.5). It passes `turns`, but overhangs the upright |

### 1.5 What is not done

- The Z chain is specified (IGUS_08_10_R48, 12 links, 240 mm) and its length is in C4's cut, but it is not placed in aicad. A vertical chain needs a support arm and 115 mm of bend height, and the only free sides stick out of the machine's envelope (stuck point 11).
- No mounting hardware:
  - the chain end brackets;
  - a riser of about 33 mm, because R48 puts the chain's moving end at z = 438.15, 43 mm above the X plate's top (395). The model's chain is drawn whole but is not attached to anything;
  - cable clips and saddles;
  - the speed controller's mount;
  - the limit switches' brackets.
- The speed controller's 48 V input and its speed signal to the board, a ground for the limit switches, and the board's own power are not in the brief and are not wired.
- No datasheet was read for any cable. Every OD, bend factor and ampacity needs replacing by the real cable's.
- The renders and STEP below were made before the final 1.2 mm shift of the X switch (otherwise identical).

### 1.6 Changes to the project (all inside `project/`)

- `parts/router.py`:
  - X chain R38 to R48;
  - the Y dog (in `YStage.extras`), the Z limit switch (in `ZStage.extras`) and the moving tails (in `XStage.extras`, converted to the stage frame by hand);
  - the speed controller, the X and Y switches and the seven fixed cable parts;
  - the `turns` allow list for the three switch levers;
  - the 63 `no_interference` checks.
- `lib/stage.py`: a `turns_allow()` hook, so a stage can allow its own switch's lever to touch (the stage's `turns` had none).
- `lib/cables.py` (new, pure Python): cable types, routes, corner-rounded length, cut list, bend radius, fill, current, shortness. Run `python3 lib/cables.py`, or `python3 lib/cables.py --csv out/cut_list.csv`.
- `lib/cable_parts.py` (new): `CablePath` (cylinders along a polyline), `SpeedController`, `LimitSwitch`, `LimitSwitchDown`, `Dog`.

## 2. Stuck points

Each has what I wanted, what I did instead, and what would have helped. The first five cost the most.

1. **No cable at all.**
   - Wanted: declare a cable (type with OD, conductors, section, shield, flex, min bend radius static and moving, source). Route it through ports and waypoints, and have aicad give its length (corners rounded), its tightest bend against its type and against the chain it runs in, and a cut list.
   - Did instead: `lib/cables.py`, about 250 lines of my own arithmetic, with the machine's coordinates copied in by hand.
   - Would help: a `Cable` part with a catalog of types (as `aicad catalog` has for chains), a route of ports/frames, `.length`, a `bend_ok(cable, chain=...)` check and a cut-list export.
   - Evidence: grep of all 16 help topics finds no cable, wire, harness or conductor. The examples mention only "Z's cables" and a lamp-cord hole.
2. **A chain knows nothing about what is in it.**
   - Wanted: a fill check, a bend-radius check, and the chain's length and the path its cables take.
   - aicad has the chain's inner width/height and R in the catalog and draws the whole chain. Nothing reads a cable against them, and neither the length nor the centre line is exposed.
   - Did instead: derived L = S/2 + K rounded up to whole links (the docs say "whole links" but not which way) and verified it by measuring the chain's bbox at three poses. Fill and radius were done by hand. By that arithmetic the router's own R38 chain is too tight for any cable I would put in it.
   - Would help: `chain.length`, a `chain.path` frame, and `chain.carries([...])` with fill and bend checks.
3. **Positions can be read, but only from the command line.**
   - `aicad measure ... .center` gave me every connector position and the chain ends, but a part file cannot read them.
   - So I copied them into `lib/cables.py`. A change to the machine silently invalidates the cables.
   - I also converted between the world and the X, Y and Z stage frames by hand (deriving each from the placement code and checking with `measure`), and routed with literal numbers.
   - Would help: read a port's world frame in Python (`self.x.motor.connector.center`), or place things in the frame of a port.
4. **Nothing electrical in the catalog; the board and the motor have no connectors.**
   - `aicad catalog cable / wire / ferrule / "limit switch" / switch` return nothing. `connector` returns only USB_C.
   - The CTRL_100x75 board is four holes and a slab, so I invented where its plugs are. The NEMA 23 model draws a `connector` box with no port, so I could not `joint` a plug to it.
   - Did instead: boxes for the speed controller and the switches, and connector choices from memory in a Python dict.
   - Would help: catalog entries (a limit switch with lever travel and trigger point; Phoenix- and Molex-style plugs with ports; ferrules; a PWM speed controller), board specs with connector ports, and a port on the motor's connector.
5. **Cable geometry makes the machine about 5 times slower to build.**
   - The router builds in 72 s cold. With ten cable parts (about ten cylinders each), its `turns` sweep and 63 `no_interference` checks took 361 to 375 s. `aicad export` re-runs all the checks (6 min for a STEP).
   - `measure` and `render` skip the checks (1 to 3 s), so I used them to iterate, but a check that fails shows only in a full build.
   - Would help: running a named subset of checks, a cheap cable-vs-fixed-parts check (one distance query per cable), and `export --no-checks`.
6. **No sweep.**
   - The features are Box, Cylinder, Extrude, Revolve, Loft, HelicalSweep and so on, with no sweep along a path.
   - A cable is therefore a chain of straight cylinders with square corners. The renders show right-angle bends in a cable that has a 28 mm bend radius, and the model's volumes overshoot the true length by the corner overlaps.
   - Would help: `Sweep(circle, path)`, or the `Cable` part of point 1 drawing its own bends.
7. **`turns` and touching; no endstop check.**
   - A limit switch's lever must touch what presses it, but `allow=` takes only pairs whose first part has a tip port (a cutter's). The first attempt failed with "sw_x has no tip port". I gave the switches a `tip` port to use it.
   - The Z stage's own `turns` had no allow at all, so I added a hook in `lib/stage.py`.
   - Touching counts as a collision (`required > 1e-06 mm`), so every part that sits on another had to be placed 0.1 to 1.2 mm off.
   - Nothing checks that a switch actually trips. My first X-switch placement was 0.3 mm short and the build passed; only a manual `distance` showed it.
   - Would help: a general `allow(a, b, depth)`, a way to say "mounted on", and an endstop check ("the lever is pressed within the last N mm of the stroke and not before").
8. **A boolean is not a parameter.** `LimitSwitch(down=True)` failed (`unknown-param ... a plain class attribute, not a parameter`). Only Length, Angle or catalog types are params, so a switch with its lever down is a subclass.
9. **Sub-assemblies' encapsulation.**
   - `Router` exports nothing (0 ports), so a wrapper assembly cannot check anything inside it.
   - I had to edit the Router, the Y stage, the Z stage and the X stage themselves, and carry the moving tails in `XStage.extras`. For a user, a cable layer cannot be added without editing the machine's files.
   - Would help: a way to add children to a sub-assembly from outside, in a named frame.
10. **The drag chain is not attached to anything.**
    - The model draws the chain whole, but its moving end hovers over the X plate's top (13.5 mm with R38, 33.5 mm with R48) and nothing says how it mounts.
    - With R48 the bend also overhangs the right upright by 7.5 mm at x_pos = 150. It passes only because it is above the upright.
    - Would help: ports on the chain's end brackets and a `joint`, so a riser is a part with an obvious home.
11. **A chain on Z.**
    - The router has a chain only on X, but the spindle also moves 80 mm in Z. A Z chain (R48: 115 mm bend height, runs 96 mm apart) needs a support arm and a side or the front of the Z column. The nearest free space is outside the base's footprint at the stroke ends.
    - `Slide(chains=)` is documented for any stage, but no example uses it on a vertical one. I did not try.
    - Would help: an example (the router with a Z chain), and a "where can a loop of R and K fit" query.
12. **Length across the strokes.**
    - Wanted: `cable.length(at=any_of([...]))` to evaluate a cable's length at the stroke ends.
    - Did instead: a 9-pose loop in my script. Since every cable is clamped at both ends it is the same everywhere. aicad could not have told me that, and cannot do it for a free cable (a service loop).
13. **Where cables are held.**
    - No clips, saddles, cable-tie mounts or end brackets in `aicad.parts`. The 340 mm vertical drop behind the beam, the run behind the Y motor and the run on the beam's lower back edge are routes in the air in the model and need clips I did not model.
    - Would help: a `CableClip` part and a check that a route is supported at least every N mm.
14. **`measure` quirks.** `.bbox` is refused on a feature (the motor's `connector` box) while `.center` works. `.center` of a feature is its faces' centroid ("as its 5 faces"). I found the connector's place but not its size.
15. **No electrical completeness.**
    - Nothing lists what has to be wired. The brief itself leaves out the speed controller's supply and its signal to the board, and the limit switches' common; I kept that list by hand.
    - Would help: nets, or a "this port must be connected" check on a board's connector ports.

Where aicad did help:
- `help cutting` and the `building-mechanisms` skill explained the chain and the machine in a page.
- `catalog` gave the igus data.
- `measure` and `distance` gave positions and clearances in about 1 s.
- Cached `-o x_pos=...` poses made the stroke ends cheap to look at.
- `turns` found a real collision I would have missed (the dog against the cable drop).
- `render --highlight` drew the cables red.
- The chain re-solved at R48 cleanly.

## 3. Commands that failed

- `aicad measure ... router.y.motor.connector.bbox` (and the `.x.` and `.x.z.` motors): `not-measurable: bbox is a property of parts`. `.center` worked.
- `aicad catalog wire`, `catalog "limit switch"`, `catalog switch`, `catalog ferrule`: no catalog item matches.
- `aicad build parts/router.py` with `LimitSwitch(down=True)`: `unknown-param ... down: bool is a plain class attribute`. Fixed with a subclass.
- The same build, `turns allow`: `sw_x has no tip port: a cutter enters along its tip's direction`. Fixed with a `tip` port on the switches.
- The same build, the Z stage's own check: `turns(plate) ... router.x.z.plate and router.x.z.sw touch or overlap` at 39.75 mm. Fixed by a `turns_allow()` hook I added to `lib/stage.py`.
- The next build, the machine's `turns`: `router.y.dog and router.cable3 touch or overlap ... at y.plate at 112.852mm`. A true finding, not a tool failure. Fixed by moving the cable lane.
- Mine, not aicad's:
  - `sed -i` without an argument on macOS;
  - `-o x_pos=150 40 150mm` and `--highlight $H` from a shell variable under zsh (no word splitting);
  - `cat` of a log before it was written;
  - a stray `======` after `aicad --help`.
- No traceback named a source file.

## 4. Renders and exports

All under `docs/superpowers/practice/cable-probe/project/out/` (inside the project, durable):

- `router-from-x-y+z.png`: the machine from the front left with all cables in red (the fan to the board, the controller, the X limit's cable on the upright).
- `router-from+x+y+z.png`: from the back right (the beam's back with the drops and the long X-motor run, the chain, the Y motor's cable).
- `router-top.png`: the plan (the fan to the board's rear edge, the lanes, the tails over the Z motor).
- `router-back.png`: from behind, x to the left (the chain bend, the tails over the motor, the drops, the X motor's run).
- `pose_xp150_zp40_yp150/` and `pose_xm150_zm40_ym150/`: the same machine at the two stroke-end poses (iso from the front right, and from behind). The tails ride with the plate and the chain bend swings from one side to the other.
- `router.step` (7.5 MB): the whole machine with the cables and the speed controller, at mid-travel. It took 6 min to write because it re-ran the checks.
- `cut_list.csv` and `cut_list.txt`: the cut list and the script's full printout (bend radius, fill, current, shortness).
- Earlier looking-around renders (the baseline iso and top, the sections `router-*-section-*.png`, `router.x*.png`) are in the same folder.
