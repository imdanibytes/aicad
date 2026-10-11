# Plotter probe: report

*The probe agent was refused writing this file, so it returned the report as text. The controller saved it here on 2026-10-10, condensed but faithful. Main file `parts/plotter.py`; shared numbers in `layout.py`; bought-in parts aicad lacks in `hw.py`; option sketches in `options/`. Outputs are in `out/`.*

**Summary.**
- **Builds:** `ok — 122 checks passed, 2 info`.
- **`aicad test`:** `ok — 8 parts passed`.
- **Build time:** 25.4s cold (almost all in `turns()` and `reach()`), 0.9s cached. Any edit to a part file makes the next build cold again.
- **Effort:** about 150 tool calls, about 115 of them aicad. That is about 80 builds (poses and options included), 12 measures, 9 renders, 7 lookups, 2 compares, 2 exports and 2 tests.

## 1. What I built

A 3D-printed 2-axis pen plotter in PETG.
- 18 printed pieces (the largest 181.5 x 30 x 40mm) and 29 bought-in entries.
- Pen travel 210 x 290mm (the brief asks for 200 x 280).
- The machine is 434 x 534 x 130mm and 2.46kg.

**Kinematics: a moving gantry.**
- The paper stays on the desk. The gantry (1.13kg) rides two 8mm Y rods. The pen carriage rides two 8mm X rods on four LM8UU.
- The moving-bed option was sketched in `options/moving_bed.py`. It was 338 x 672mm, its 230 x 310mm bed is over the print bed (`exceeds-build-volume`), and the paper would ride on a moving plate.

**Guides: 8mm rods and LM8UU.**
- Compared with MGN12 rails on the Y axis (`out/compare-guides/`): 579g and 8 parts against 740g and 6.
- On each axis one rod is fixed and the other floats. Every LM8UU sits in a shouldered press pocket.

**Drive.**
- Two NEMA 17s (40mm), 20T GT2 pulleys, and 6mm closed belts in a horizontal plane: X 800mm, Y 856mm.
- The motor plates follow the `nema_motor` card.

**Belt tension.**
- Each idler is two F623 on an M3 bolt, hanging from a slotted plate. The bolt threads into an M3 insert in a slider, and an M4 pull screw through a lug moves the slider.
- Usable travel is 1.6mm, limited by the M4 insert's engagement.

**Pen lift.**
- An 18mm sleeve with a 12.4mm bore, holding the pen by two M3 grub screws, slides in a carriage bore (0.2mm a side).
- An SG90's 12mm horn under the sleeve's 18mm-radius collar lifts the pen 4.24mm over 30°. The lift was found by trial with `distance()` at five poses.

**Frame.**
- Four printed corners, each a tower plus half a crossbar. The halves join in half-laps (two M4 into nut traps each), so no piece is over 220mm.
- Ten bumper feet.

**Controller.** The board sits on 5mm standoffs on a tray bolted across the rear lap joint. A vented cover goes on four posts.

**Screws reachable.**
- `reach()` passes on every screw. Some need a pose: `at=slide.to(0)` for the rear lap screws and the X motor and clamp screws, the carriage at the middle for the servo screws, and the cover off (a cover slide) for the board's screws.

**Full travel.**
- `mech.turns` over Y 0–290mm and X −105 to +105mm.
- Corner poses built with `-o`: six builds, all ok.
- `turns` found a real clash at y=280.5mm: the X idler hung over the Y idler's plate. The rear tower moved back 22mm.

**What it could and couldn't check.**
- **Could, in aicad:**
  - collisions over the travel;
  - 17 `screw_fits` groups;
  - reach of every screw;
  - 18 `no_interference` pairs;
  - the pen lift and bore;
  - print poses and bed fit.
- **Could, by hand in `check()`s.** A `check()` can't read `mass`, so the masses were typed in from `aicad measure`. The checks:
  - motor torque (Y 14.4 mN·m against an assumed 0.4 N·m holding torque, about 28x; X about 140x);
  - belt loop lengths (2·C + π·d);
  - rod sag (0.15mm Y, 0.014mm X);
  - the yaw couple of the one-sided Y belt (about 0.43 N·m).
- **Couldn't:**
  - belt tension, stretch, tooth mesh and slip;
  - frame stiffness and racking;
  - real torque at speed;
  - servo torque, friction and PETG creep;
  - wiring, chains and endstops;
  - a given printer's press-fit tolerance.

**Bought-in parts.**

| part | qty | source |
|---|---|---|
| NEMA 17, 40mm | 2 | catalog (`Nema(17, length=40*mm)`) |
| LM8UU | 8 | catalog |
| 8mm rod (Y 408mm x2, X 304mm x2) | 4 | diameter from the catalog, lengths from the layout |
| F623 (3 x 10 x 4mm) | 4 | catalog |
| GT2 pulley, 20T, 5mm bore (16mm long, hub 16 x 8, teeth 12.2 x 6, pitch diameter 12.73) | 2 | memory; pitch diameter computed |
| GT2 belt, 6mm, 1.4mm thick, closed (800 / 856mm) | 2 | memory; lengths computed (a stock length assumed to exist) |
| M3x30 idler bolt (modelled body) | 2 | ISO 4762 proportions (memory) |
| spacer | 2 | assumed |
| SG90 (22.2 x 11.8 x 22.7, tabs 32.2 x 2.5 at 16mm, holes 27.5 apart, shaft 4.8mm) | 1 | memory; hole spacing assumed |
| servo horn (12mm arm) | 1 | assumed |
| pen (11 x 130mm) | 1 | assumed |
| controller board (60 x 55 given; holes 53 x 48 and 14mm parts assumed) | 1 | given / assumed |
| rubber bumper foot (16 x 5mm) | 10 | assumed |
| screws, nuts, inserts, keys | — | catalog |

## 2. Stuck points

Roughly in order of cost.

1. **No belts or pulleys, and no belt-drive check.**
   - Wanted: a kit like `LeadScrewPair`, with the belt path and wrap, its length, a clamp, and the carriage swept along the belt.
   - Had to: write `Gt2Pulley` and a straight-strip `BeltRun` in `hw.py`, leave out the arcs, compute the loop length in a `check()`, and leave tension unchecked.
   - Would help: `mech.BeltDrive`; belt length and wrap in `measure`; GT2/GT3 pulleys and stock belt lengths in the catalog.
2. **Catalog gaps.**
   - `catalog gt2/pulley/belt/sg90/servo/idler/foot/rubber/board` all find nothing. Sizes came from memory.
   - Would help: GT2 pulley and belt, an SG90/MG90 servo with horn, a bumper foot, a generic PCB; holding torque, current and inductance on the NEMA entry.
3. **Torque, tension and stiffness can't be checked.**
   - Hand arithmetic, with masses typed in as constants: `self.car.mass` fails inside `checks()` (`has no feature, part, or port 'mass'`), so the numbers go stale on any edit.
   - Would help: `mass(x)` in checks; a `beam()`/`deflection()` helper; a static-load or racking check; torque data on the NEMA entry.
4. **A rotating link (the servo horn) has no kinematics.**
   - The horn angle came by trial with `distance()`, and the lift formula was derived by hand. Only slides are swept.
   - Would help: a revolute sweep (`Hinge`/`Rotate` over an angle range) and a follower (the collar rides the horn).
5. **Placing a part along a horizontal axis is trial and error.**
   - It took `Datum.frame(normal=...)` per part; the sign of `turn` and which way a Nema's body points were found by bbox. An assembly can't hold a list of datums, so this ran to about 40 lines.
   - Would help: `.at(x, y, z, axis="+y")`, and a worked horizontal rod in `building-mechanisms`.
6. **`reach()` limits.**
   - It takes only `hole.clearance` holes or a screw port: not pilots, not `Screw` bodies.
   - `at=` takes one `Moved`; a list is refused.
   - Grub screws were invented as `set_screw` ports, and the idler bolts were argued in prose.
7. **Parts that touch by design fail `turns`.** The belt against its clamp, the seated cover, the horn on the collar. A 0.1–0.2mm gap was kept in each. Would help: `allow_contact=[(a, b)]` or a seated start.
8. **Two slides can't be swept together.** It took two single-axis sweeps plus six `-o` corner builds. Would help: `mech.turns(self, [slide_x, slide_y])` over the rectangle.
9. **Print orientation only by lint after the fact.** The servo pod took four layouts. Would help: overhang area for each of the six directions, and a `print_direction` suggestion.
10. **A face split by a later feature.** `reference-cardinality` came up four times; each was fixed by a datum plane and `Holes.through(datum)`. The error says so and it works.
11. **A pilot in a curved wall.** On an 18mm tube it fails at 1.03mm though the wall is 2.7mm: the rule measures a straight boss. The tube was fattened to a 26mm ring.
12. **Inserts breaking out of their bosses** were caught by checks four times. The tool working well.
13. **An insert-only pull screw has little travel** (`screw_fits` wants 7.1–9.1mm engaged). A nut trap would have allowed more, but there was no room.
14. **Options and compare.**
    - `compare` always writes `out/compare/` (one overwrote the other).
    - An Assembly can't hold a Box, so each option sketch needed a one-line `Slab` part.
15. **housing-electronics** expects connectors that an unknown board doesn't have. Taking the cover off for reach (a `Slide` plus `at=`) isn't in the skill.
16. **Fillets on inside corners.** After the boxes fuse, `Fillet(edges_between=...)` needs a face pair that can't be named. No "fillet this part's inside corners", and the bed chamfer has the same problem.
17. **No wiring:** no cable or harness kit.

## 3. Commands that failed

- **CLI usage:** `aicad skills` (it's `skill`); `aicad help` and `aicad catalog` without an argument; `aicad measure layout.py` (a module, not a part).
- **Model errors, each fixed:**
  - `no-effect` fuse (a lap tongue inside the bar);
  - `bad-feature-args` (a list of datums);
  - `reference-cardinality` (servo tabs);
  - `duplicate-name`;
  - `thin-wall 0.96mm`;
  - `under seat 0.07mm` and `insert wall 0mm` (an insert met a bearing pocket);
  - `pilot wall 1.03mm`;
  - `unassigned-feature` (a datum made inline);
  - `screw_fits M4x18 engages only 7.0mm` and `M4x16 bottoms out`;
  - `insert wall 0mm` (slider, tray);
  - `ambiguous-joint` (the board).
- **`turns` and `reach` failures:**
  - the motor plate overran the block;
  - X idler against the Y idler bolt at 280.5mm (real; the tower moved back);
  - the collar against the servo body (the servo was redesigned);
  - `reach takes a hole.clearance Holes ... got Holes` (pilots);
  - `reach at= takes a position ... got [Moved(...)]`;
  - `reach(board.mounting) is blocked by cover` (a cover slide added).
- **Other:**
  - `check()`: `'mass'` not readable;
  - `measure "gap(a, b)"` (it's `distance()`);
  - `measure plotter.yrod_l.length` gives `unknown-path`;
  - a zsh loop passed `-o a=b -o c=d` as one word;
  - pen-up and tension-limit poses failed as expected;
  - macOS `sed -i`;
  - an 8-pose build loop ran past 120s and was backgrounded (about 25s a build).

## 4. Renders and exports

All in `out/`:
- **Renders:**
  - `plotter-iso/front/top/right/from+x-y+z.png`;
  - `pen-up/` and `corner-x105-y290/`;
  - sections in `sections/`;
  - carriage and corner print-pose renders in `parts/`.
- **Compares:** `compare-guides/` (rods vs rails) and `compare-kinematics/` (gantry vs moving bed).
- **Print files:** `export --each` wrote 18 STLs to `out/print/`, each in its print pose:
  - four corners, 181.5 x 30 x 40;
  - two gantry blocks;
  - the carriage and the pen sleeve;
  - four plates and two sliders;
  - two belt clamps;
  - the tray and the cover.

  Everything fits a 220 x 220 x 250mm bed. The 29 bought-in entries are skipped.
