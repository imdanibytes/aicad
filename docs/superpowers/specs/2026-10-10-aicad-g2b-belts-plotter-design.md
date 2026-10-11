# G2b: Belts and the plotter drive

**Status:** done (2026-10-11, branch g2b). Approved 2026-10-10. On 2026-10-10 the user adopted a 2-axis pen plotter as the north star ("agree, let's do the plotter") and asked Claude to set the scope from the probe and execute ("figure out what the scope needs to be when it returns and start executing"). The decisions below rest on:
- **The probe:** `docs/superpowers/practice/plotter-probe/project/REPORT.md`, a moving-gantry pen plotter on current master. It built, with 122 checks passing, about 150 tool calls and 17 stuck points.
- **The research:** `docs/superpowers/research/reports/Belts and the plotter drive.md` and its notes. It covers GT2 practice from the Gates *Light Power & Precision* manual, sourced plotter parts data, and axis sizing checks. It builds on `research_notes/Gears II and threads in CAD/bevel_and_pulleys.md` §2.

**Roadmap:** this is G2b, re-scoped. The plotter needs belts, not bevel gears, so **bevel gears move to G2c**. G2b adds what the probe was most stuck on: belts and pulleys, the plotter's bought-in parts, the first engineering checks (mass, motor torque, inertia, rod sag, servo lift), and motion over two axes and a rotating link.

## Why

The probe built a whole plotter, which says the geometry tools hold up. Its cost went to the drive and to engineering judgement:

- **No belts.**
  - It wrote its own pulley and a straight belt strip, left out the wrap arcs, and computed loop lengths by hand. It never checked tension, teeth in mesh or wrap.
  - It chose closed 800/856mm loops on both axes. Practice is an open belt clamped to the carriage, and neither length is a Gates stock length.
  - Its idlers were twin F623s (10mm) with the belt's teeth running on them, 40% of Gates' 25.4mm minimum for a smooth idler on the tooth side.
  - Its tensioner had 1.6mm of travel: enough for hobby tension, not for Gates' general tension or for fitting the belt.
- **Parts from memory.** `aicad catalog` found no GT2 pulley, belt, idler, SG90, bumper foot or board. Every remembered size was close but wrong by enough to misplace a hole: SG90 holes 27.5 apart where the drawing gives 27.1, a board's holes where the EiBotBoard's are a 48.26mm square, a 16 x 5 foot where the real part is 16 x 7.9.
- **Engineering by hand.**
  - Torque, belt length and rod sag were typed into `check()`s with masses copied from `aicad measure`, because `mass` can't be read in `checks()`. The numbers go stale on every edit.
  - The research shows the binding limit is not torque, which has 6x margin, but the load-to-rotor **inertia ratio**: about 9:1 on the probe's gantry, against Oriental Motor's 10:1 for open-loop steppers.
- **Motion gaps:**
  - The servo horn has no kinematics (its lift was found by trial at five poses).
  - Two slides can't be swept together (six `-o` corner builds).
  - `reach(at=)` takes one pose.
  - Parts that touch by design fail `turns` (the probe didn't find `rides=`).
- **Placing a part along a horizontal axis took trial and error.** Rods, motors and the servo needed `Datum.frame(normal=...)` per part, about 40 lines, and a bbox to learn which way a body points.

## Principles

- **A belt is declared, not drawn.** The agent names the pulleys, idlers, sides and clamps. aicad solves the path at the pitch line, its length, wrap and teeth in mesh, and builds the belt's body.
- **Geometric rules are errors and warnings; strength margins are info.** Per the research, torque, belt strength and servo force pass by 5–50x at plotter scale. Teeth in mesh, idler size, clamp length, span parallelism, tensioner travel and the inertia ratio change designs. Verdicts follow Gates: an error where a rule protects function, a warning, with the reason, where it protects life and quiet running.
- **Every engineering check carries its provenance.** It reports:
  - the formula;
  - each input, marked as measured from the model, declared, datasheet or typical, with its source;
  - the safety factor and its source;
  - the demand, the capacity, the margin and the verdict;
  - named caveats, such as LM8UU seal drag extrapolated from a THK part.
- **One motion system.** Belts join `Train` as a link kind, the way lead screws did in D1. A rotating link joins `Slide`. `turns` proves them all.

## 1. Bought-in parts (`aicad.parts`)

Every value is sourced and labelled standard, maker or typical, as in D1. There are placeable Parts with bodies, ports and masses, and lookups that raise `bad-part`.

- **GT2 pulleys:** `Pulley(teeth=20, bore=5, belt=6)` for 16T and 20T, 5mm bore, 6mm and 9mm belt.
  - Profile values from Misumi and Gates:
    - pitch diameter `teeth·2/π` (10.19 and 12.73mm);
    - OD = PD − 0.508;
    - flange diameter (typical);
    - face width belt + 1.0 flanged.
  - Hobby layout, from NopSCADlib: hub with two M3 grub screws, flange, teeth, flange.
  - Ports: `bore` (the axis, n along it), `belt` (the pitch circle's mid-plane), and `grub_a`/`grub_b` (set-screw frames carrying `set_screw(M3)`, so `reach` checks them).
- **GT2 idlers:** `Idler(teeth=20 | None, bore=3|5, belt=6|9)`, toothed (16T, 20T) or smooth. A stack of `BallBearing`s (F623, F695) also counts as a smooth idler, through `as_idler=` or `mech.Idler(stack)`. Ports `bore` and `belt`.
- **GT2 belt data:** `gt2_belt(width=6|9)`. It holds:
  - pitch 2;
  - total thickness 1.38 (hobby, NopSCADlib), with the GT3 1.52 noted;
  - tooth height 0.75;
  - EA 16.9/25.4kN (Gates Table 6);
  - mass per metre 11.0 g/m for 6mm, with the conflicting 6.7 g/m named;
  - the Gates working-tension and tension tables (minimum 9.3/14.2N, general 44.5/75.6N, rated working 170/280N), with SDP/SI's 26N as a conservative note;
  - the stock closed-loop lengths: Gates 2MR, plus the common hobby list.
- **Servos:** `Servo("SG90" | "MG90S")`.
  - Body, tabs, tab holes (Ø2, 27.1 apart), shaft offset and height, spline 21T, stall torque (0.177N·m at 4.8V), speed, mass and range (typical 0–150°). The tab height's spread across makers (15.9–17mm) is stated.
  - `horn="single" | "double" | "cross"` adds a horn body. Its dimensions are **assumed** and labelled so: no sourced horn drawing was found.
  - Ports: `tabs` (the hole pattern), `shaft` (the output axis), `horn_tip` (the arm's end, which moves with the angle).
- **Feet:** `Foot("SJ5003" | ...)`. 3M Bumpon self-adhesive feet (diameter x height table) and Keystone 720–729 screw-on feet (base, height, counterbore, hole, screw). Port `base`.
- **Boards:** `Board("arduino_uno" | "eibotboard" | "skr_mini_e3_v3" | "mks_dlc32")`, with outline, thickness 1.6, hole pattern and a components envelope (typical height). Hole diameters that weren't found are labelled assumed (Ø3.2). Ports `mounting` (the hole pattern, for `screw_fits` and `reach`) and `top`.
- **NEMA torque data.** `Nema` gains:
  - holding torque by body length (34/40/48mm: typical ranges and a representative value per length);
  - rated current, resistance, inductance, rotor inertia (MOONS, Trinamic, StepperOnline);
  - the pull-out fraction table (fraction of holding torque at 0, 300, 600, 900, 1200 and 1800rpm; 24V, about 2A; MOONS 2013, labelled so).
  - `Nema(17, 40, torque=0.45*N*m, inertia=...)` overrides with a user's datasheet.
- **Catalog.** `aicad catalog gt2`, `pulley`, `idler`, `belt`, `servo`, `sg90`, `foot`, `bumper` and `board` find them, with "place it:" lines.

## 2. Belts: `mech.Belt`

```python
self.y_belt = mech.Belt(
    [(self.y_motor.pulley, "ccw"), (self.rear_idler, "ccw")],  # order along the belt, the side it wraps
    ends=(self.gantry.clamp_a, self.gantry.clamp_b),           # open: both ends clamped (frame ports)
    width=6 * mm,
)
```

**What it declares:**
- An ordered list of wraps: a `Pulley`, an `Idler`, or a bearing stack, with the wrap direction.
- Either `ends=` (an open belt clamped at two frame ports, the carriage's) or `closed=True` (a loop).

**What aicad solves**, at the pitch line:
- A toothed pulley contributes PD/2. A smooth idler on the belt's back contributes OD/2 + thickness − pitch-line depth, as NopSCADlib's `belt()` does.
- The tangent spans and the wrap arcs follow from those radii.
- The wrap and teeth in mesh of each pulley come from the path's tangents. The two-pulley arc formula doesn't hold with more pulleys.
- **The length.** Open: the path plus 2 x the clamp engagement, rounded up to an even mm. Closed: snapped to the nearest stock length that the tensioner can reach, with Gates' Table 11 centre-distance tolerance.
- Each span's direction and length.

**What it builds:**
- **The belt's body:** a thin band of the belt's width and thickness, swept along the path. It is a child the build adds, `process = "none"`, with no print file. `no_interference` and `turns` see it.
- **Its motion:** a `Belt` is a `Train` link, where a pulley's turn moves the clamps, through `pair_relation("belt")`, travel = PD/2·θ. A `Slide` whose part carries the clamps is driven by the motor's turn.
- **Under `turns`:** the band is re-solved at each step, the spans changing length as the carriage moves. It is swept against every part except its pulleys, idlers and clamps.

**Checks.** `belt_ok(belt)` yields one check per rule, each named and sourced. `building-mechanisms`' belt item asks for it.

| check | verdict |
|---|---|
| teeth in mesh on each loaded pulley: floor(arc·n/360) | error at ≤ 2; warning at 3–5 (×0.4–0.8 rating); pass at ≥ 6 |
| wrap on a loaded pulley | warning under 60° |
| smallest toothed pulley or idler | error under 12T; info under 16T |
| smooth idler | warning: on the back under 12.7mm OD, on the teeth under 25.4mm OD ("noise and wear", Gates) |
| face width and flanges | warning if the pulley's belt face is under the belt + 1.0 flanged (+3.0 unflanged); info if a span is ≥ 12× the pulley's diameter and a pulley is unflanged |
| clamp engagement | error under 6 teeth (12mm) per end; the belt must not stray more than 0.2mm (assumed) across the clamp's grip off its span's tangent (a clamp facing away from its span is `bad-belt`) |
| span parallelism | error if the loop's length change over the whole stroke would change the tension by more than Gates' minimum, EA·ΔL/L > T_min (9.3N for 6mm); warning `belt-align` if a span is more than ¼° (unit assumed) off the slide (the belt tracks toward lower tension). The same ΔL limit, T_min·L/EA, is the stroke guard in `turns` |
| clamps clear of flanges | at both ends of the stroke (this is the swept band's check) |
| closed loop length | error if no stock length is reachable within the tensioner's travel |
| tensioner | warning if it isn't lockable (a free spring on a reversing axis, Gates). Travel ≥ (2mm + T·L/EA + length tolerance)/2 plus installation slack (a default, stated as a heuristic) |
| tension | info: Gates minimum and general, the hobby frequency target, and its mass assumption |

**Tensioner.** It is declared as a `Slide` (D1) on the idler's part with its range: `mech.Belt(..., tensioner=idler_slide)`. The travel check reads the slide's range. `-o` builds at the range's ends are unnecessary.

**Belt clamps.**
- `hole.belt_clamp(width=6)` is a printed tooth clamp pocket: a slot the belt drops into, with GT2 teeth moulded in, as long as the engaged teeth (default 8; at least 6 checked).
- It gives the frame port that `ends=` takes, at the pitch line, its u along the exit tangent.
- A plain slot with a screw-down plate is the alternative: `belt_clamp(teeth=False)`, with a clamp screw.

## 3. Engineering checks (`aicad.checks`)

- **Physical units.** Today aicad's quantities are powers of length plus angle. They gain mass, time and their products: `g` and `kg`; `s`; `N` (kg·m/s²); `N*m` for torque; `mm/s` and `mm/s**2` for speed and acceleration; `rpm`.
  - **Internals.** A dimension becomes a small exponent vector (length, mass, time), with angle kept apart as today. The base units stay mm, g and s, so N = 1e6 g·mm/s² internally, and printing chooses the readable unit (N, mN·m, g).
  - **Compatibility.** Existing length, area, volume and angle behaviour and messages are unchanged, and a mismatch is still `unit-mismatch`.
  - **Measures.** `aicad measure` and the tree print masses as today.
- **`mass(part)` in checks.** `self.gantry.mass` and `mass(self.gantry, *carried)` read the evaluated mass inside `checks()` and `check()` lambdas, as quantities. The probe's typed-in constants go away.
- **`drives(motor, load, *, accel, speed, safety=2)`** is a motor-sizing check (Oriental Motor's chain).
  - **The load:** a `Belt`, a `LeadScrewPair` or a `Slide`, which gives the moved mass (read), the pulley's PD or the screw's lead, and the friction. Friction is per carried bearing kind: LM8UU μ 0.001–0.003 plus seal drag 0.3N each (extrapolated, named); printed bushings 0.25 (placeholder); Drylin 0.06–0.18.
  - **It reports:**
    - the required torque (T_L + T_a)·S_f against pull-out at the speed's rpm, from the fraction table;
    - the **inertia ratio** m·(PD/2)²/J_rotor against 10 (open loop). This is a warning, naming the fixes: a longer motor, a smaller pulley (then re-check its teeth in mesh), or closed loop;
    - belt pull against Gates' rated working tension × the teeth-in-mesh factor;
    - an info line for a stalled motor's pull.
  - **Verdicts:** torque short is an error; inertia over the limit is a warning; the margins are info.
- **`sag(rod, load, span=None)`.** The point-load deflection at mid-span, simply supported (the bound used) with the fixed-end bound beside it, plus self-weight. It is checked against `limit=` (default 0.1mm, stated as a judgement: no published limit exists). `span` is read from the rod's supports when the rod rides in two Holes.
- **`lifts(servo, load, arm=None)`.** F·r against 0.5 × stall. The 0.5 is labelled unverified. It flags a servo holding a preload (it presses down, rather than letting gravity lower the pen) as a warning, citing EMSL.
- **Racking (info inside `drives` for a one-sided gantry):** the yaw moment as radial load on the driven-side bushings against their rating, and the span against 1m (Linear Motion Tips). For plain bushings, h/L ≤ 1/(2μ).

**The record.** Each check's message gives:
- the margin, e.g. "drives: 55 mN·m needed (×2) at 300rpm, 330 available: ×6.0; inertia ratio 9.1 (limit 10, Oriental): close";
- the inputs with their provenance, in `--verbose` and `inspect`.

## 4. Motion

- **A rotating link.** `mech.Swing(part, about=<an axis port>, range=(lo, hi), *, at=None, carried=(), rides=())` mirrors `Slide`, with `.to(angle)` and `turns(self, swing)`.
  - `mech.Follower(part, along, rides_on=<swing part>)`: a part (the pen sleeve) that is lifted by a swing and falls back under gravity. Its position at each angle is solved by contact along `along`, and its travel range is reported.
  - So the pen lift is proved: the travel at the swing's ends, and no collision in between.
- **Several axes together.** `turns(self, [slide_x, slide_y])` sweeps the product of the ranges: each pair along the motion it has relative to the other. A pair moved by both is swept along the second slide's whole range, continuously (the D1 refinement), on its own lines of the first: spaced under the two parts' combined width across the lines, over the band where their boxes meet. A region where they touch spans that width, so a part met anywhere inside the rectangle is found, not only on its edges. `reach(..., at=[slide_x.to(105*mm), slide_y.to(0)])` combines poses.
- **Touching by design.** A first-step touch between a moving part and a still one is reported once, with the hint "if they touch by design, list X in rides=". The probe never found `rides=`. It is now in the `turns` failure and in `building-mechanisms`.
- **`reach` targets.** Any `Holes` spec whose hardware is a screw (pilot, insert, tapped, nut trap), plus `set_screw` ports. A Holes with no screw stays refused, with the fix.

## 5. Placement along an axis

`Part.at(x, y, z, axis="+y", turn=0*deg)` (also `Feature.at`) lays the part's own +z along the named axis (`"+x"` … `"-z"`, or a direction). `turn` is about that axis, right-handed, from a stated reference: the part's +x goes to the first of +x, +y, +z that is not parallel to the axis. `aicad help frames` shows a rod, a NEMA and a servo laid along y with their resulting axes, and `building-mechanisms` uses it. This replaces the per-part `Datum.frame(normal=)` the probe needed.

## 6. Messages, help and skills

- **`aicad help belts`** (MCP `aicad://reference/belts`): declaring a belt, open versus closed, sides, clamps, tensioners, the check table with sources, and a worked one-axis example.
- **`building-mechanisms` gains:**
  - **Check items:** `belt` (an open belt clamped at the carriage, `belt_ok` passing), `tensioner` (lockable, travel checked), `drive-sizing` (`drives` with the inertia ratio), `pen-lift` (`Swing` plus `Follower`, `lifts`).
  - **Recipes:** a belt axis, a printed tooth clamp, an idler tensioner on a slot with a captive nut and a pull screw, a servo pen lift, and a rod laid along y with `axis=`.
  - **Pointers:** to `examples/plotter_axis`.
- **`examples/plotter_axis`:** one belt axis. A NEMA 17 with a 20T pulley, an idler on a tensioner slide, two rods with LM8UU, a carriage with two tooth clamps, and a servo pen lift. It passes `belt_ok`, `drives`, `sag`, `lifts` and `turns`. The full plotter is the after-probe, not an example.

## 7. Error codes

- **`bad-belt`** (error, at the line): a belt that can't be solved. That covers a wrap list under two pulleys, crossing spans, a pulley off the belt's plane, ends that aren't frame ports, and a closed loop with clamps.
- **`bad-part`** (D1) covers the new lookups.
- **The new checks** fail as ordinary checks. Their messages name the rule's source and the fix.

## 8. Out of scope

- **Bevel gears:** these are G2c (research done).
- **Other ways of making parts and drawing them:** sheet metal, CNC, drawings.
- **Engineering beyond the checks above:** FEA, frame stiffness and racking beyond the yaw-moment info, belt dynamics and resonance (named in `drives`' caveats as unchecked), and closed-loop stepper control.
- **Other drive layouts:** CoreXY and H-bot kinematics. Belts that cross or change height are refused by `bad-belt` until later.
- **The probe's smaller stuck points:**
  - wiring and cable chains;
  - fillets on inside corners;
  - a print-orientation table;
  - `compare --out`;
  - a pilot in a curved wall;
  - an Assembly holding a Box;
  - lists of datums.

  These are recorded as carry-overs.

## 9. Success criteria

1. **Unit tests pin the sourced numbers:**
   - units: `0.4*N*m` / `(6.37*mm)` is about 62.8N, and `1.2*kg * 2000*mm/s**2` is 2.4N;
   - 20T PD 12.73 and OD 12.22;
   - Gates teeth in mesh: a 20T at 180° gives 10, a 20T at 90° gives 5 (×0.8);
   - smooth idler minimums 12.7 and 25.4;
   - 6mm EA 16.9kN;
   - SG90: 27.1 hole spacing, 0.177N·m;
   - the NEMA 17-40 pull-out fraction at 600rpm, within the table's range;
   - the inertia ratio on the probe's gantry (1.2kg, 20T, 40mm motor), about 9.
2. **Real models:**
   - An open belt on a slide solves its length and passes `belt_ok`.
   - A belt leaving a 20T at a right angle warns at 5 teeth.
   - F623 idlers on the tooth side warn.
   - A closed loop between two shafts snaps to stock.
   - `turns` over a carriage with its belt re-solves the band and catches a clamp hitting a flange at the stroke's end.
   - `drives` passes the example and warns at a 9.5:1 inertia ratio.
   - A `Swing` plus `Follower` pen lift reports its travel.
   - `turns` over two slides covers the rectangle.
   - `Rod(...).at(..., axis="+y")` lies along y.
3. **Discovery:**
   - `aicad catalog gt2` and `sg90` find the parts;
   - `aicad help belts` exists;
   - a `turns` touch at the first step suggests `rides=`.
4. **The after-probe:** a fresh agent on the plotter brief:
   - models no belt, pulley, servo, foot or board from memory;
   - uses `mech.Belt` with `belt_ok`, `drives` and a two-axis `turns`;
   - types no masses as constants;
   - needs noticeably fewer than 150 tool calls;
   - has fewer than 17 stuck points.

## Decisions

- **Re-scope G2b to belts and the plotter, and move bevels to G2c.** The north star needs belts; nothing in the plotter needs a bevel.
- **Open belts clamped to the carriage are the default;** closed loops are for shaft-to-shaft drives. This is universal practice (Prusa, Ender, Voron, EleksDraw) and Gates' long-length belting use.
- **Geometric rules carry the verdicts;** strength margins are info. At plotter scale the margins are 5–50x (the research's main finding), and hobby machines run outside Gates on idlers and tension with only noise and wear as the cost. So those are warnings with the reason, not errors.
- **The inertia ratio is a warning, not an error.** Oriental's 10:1 is an open-loop guideline. Closed-loop drivers allow 30:1.
- **`mass` becomes readable in checks.** Typed-in masses go stale; the probe said so.
- **Pull-out comes from a measured fraction table, not the corner-speed formula.** The formula overstates torque at speed by about 2x against MOONS' curves.
- **Unsourced values ship labelled.** That covers horn dimensions, LM8UU seal drag, the 0.5 servo fraction, the ¼ unit, the belt's mass per metre, and the 0.1mm sag limit. Each is named in its check's caveats, so a user can replace it with their datasheet.
- **Physical units now, minimally.** The checks need N, N·m, kg, rpm and mm/s². A small exponent-vector dimension keeps every existing length-power behaviour. This is the roadmap's M8a units in its smallest useful form.
- **Placement along an axis is in scope** because it cost the probe about 40 lines and repeated bbox trials. It is a small core change that every horizontal part benefits from.

## Outcome

G2b was built in 11 planned tasks, each reviewed, almost all with a fix round. Then came an after-probe on the plotter brief, a final whole-branch review and one final fix round. It starts from master `66b77a0`; the ledger is `.superpowers/sdd/progress.md`.

**Changes made during the build and review**

*Units and parts*
- **Physical units.** An exponent vector (length, mass, time) plus angle. An angle times an angle, or an angle times a time, stays refused. Compound units print as `g/(mm·s)`. Records round to 3 significant figures (`force_text`/`record_text`), with full precision kept in the JSON.
- **Honest labels.** Gates' "¼" misalignment carries an assumed unit (degrees), and every assumed value says "assumed:".
- **The servo horn is a part of its own** (plan Decision 9). It seats on the spline.
- **Fitted masses.** Masses are fitted per servo model (SG90 9g, MG90S 13.4g). Boards use a fitted `pcb_assembly` density (Uno 25g); solid FR4 had read 2–5x too heavy.

*Belts*
- **The solver refuses impossible belts** (`bad-belt`): ends swapped (collinear spans overlapping), a span through a non-adjacent wrap, an untouched wrap, an idler behind a clamp, and a non-coaxial bearing stack.
- **OCCT-047.** A near-zero back-idler arc crashed `GC_MakeArcOfCircle`; such pieces are now dropped and the wire joined.
- **The belt link's direction is geometric** and measured at build: `s·sign(z·N)·sign(d·u)`. This revises plan Decision 16. Stroke messages name the measured direction.
- **One shared length limit,** `stroke_limit` = T_min·L/EA, used by both `turns` and `belt_ok`'s `spans`. `spans` fails on the tension change over the whole stroke (a golden-section search finds it) and warns `belt-align` over ¼°. A tensioner stroke may change length.
- **The clamp rule** measures how far the belt strays across the grip (≤ 0.2mm, assumed). `hole.belt_clamp` has the roles `clamp` and `teeth`.
- **The band memo.** Bands are memoised by their owners' translations, which took a two-slide sweep from 7.1s to 1.8s. `reach(at=)` re-solves bands at the pose.

*Checks*
- **`mass()`** is readable in checks. One mass function serves both `aicad measure` and the checks.
- **`drives`:**
  - pull-out follows the MOONS curve shape by rpm (typical) for motors without their own curve;
  - provenance is labelled per value: declared or datasheet;
  - a lead screw's η is computed from the thread (μ 0.15, typical);
  - the inertia ratio warns near 10 (30 closed-loop);
  - placement is honoured for gravity and racking;
  - its load is the first link of a Train (plan Decision 23).
- **`sag`** is a warning (Decision 25) and ignores weight along a vertical rod.
- **`lifts`** reads the arm from a `Follower`, and warns on a servo holding a preload.
- **Racking:** the 2:1 rule uses the bushing's length along the motion.
- **The verdict cache** never stored a build that had a `drives` check: a `Sourced` torque in its records failed the cache's exact `Quantity` test. Every command on the after-probe plotter took 53s; cached, it now takes 0.9s.

*Motion*
- **`Swing` and `Follower`.** A follower rises against the built root's gravity and is checked at the steps.
- **Two-slide `turns`** sweeps per-pair lines, spaced under the pair's summed extents across the lines (revising Decision 31's serpentine, which passed a post between its lines). A belt rigid with the first slide is counted, so the slide order no longer matters.
- **`reach`:**
  - `at=` takes lists, applying each unit's rotations before its translations;
  - it takes pilot, insert, tapped and nut-trap holes, and hole-pattern ports;
  - a screw's head seats on the clamped part's outer face;
  - the `rides=` hint fires only when nothing moved.
- **`.at(axis=)`.** A bad direction is `bad-feature-args`. `HelicalSweep` and `SpurGear` refuse `axis=`. A cut placed above z=0 now says so.

*Messages and docs*
- **`aicad help belts`** was verified against the code.
- **The skill.** `building-mechanisms` gained `belt`, `drive-sizing` and `pen-lift`. That makes 12 Check items, the cap, so the tensioner is folded into `belt`.
- **`examples/plotter_axis`** has 42 checks.
- **Documented after the probe:** `Slide` positions are on the user's scale along the slide, and sibling modules import as `from parts.<module> import`.

**Criteria**
1. **Sourced numbers.** Pinned by `tests/parts/test_drive_data.py`, `tests/mech/test_belt*.py` and `tests/mech/test_sizing.py`:
   - 20T PD 12.73 and OD 12.22;
   - teeth in mesh 10 at 180° and 5 at 90° (×0.8);
   - idler minimums 12.7 and 25.4;
   - EA 16.9kN;
   - SG90 27.1 and 0.177N·m;
   - pull-out at 600rpm;
   - the probe gantry's inertia ratio of 8.6.
2. **Real models.** Pinned by `tests/mech` (`test_belt.py`, `test_belt_motion.py`, `test_belt_ok.py`, `test_sizing.py`, `test_swing.py`, `test_two_axes.py`) and `tests/core/test_at_axis.py`:
   - an open belt on a slide;
   - the 5-tooth warning;
   - F623 on the teeth warns;
   - a closed loop snapping to stock;
   - a clamp meeting a flange at the stroke's end;
   - `drives` passing and warning;
   - the pen lift's travel;
   - the two-axis rectangle;
   - `.at(axis=)`.
3. **Discovery.** `aicad catalog gt2` and `sg90`, `aicad help belts`, and the `rides=` hint (`tests/test_g2b_discovery.py`).
4. **After-probe.** The report is `docs/superpowers/practice/plotter-probe-after/project/REPORT.md`, against the first probe:

   | | after | first probe |
   |---|---|---|
   | build | ok, 167 checks | ok, 122 checks |
   | tool calls | about 75 | about 150 |
   | stuck points | 16 (a new kind) | 17 |
   | drive parts from memory | none | pulleys, belts, idlers, servo, feet, board |
   | masses typed in | none | all |
   | build time | 55s cold, 0.9s cached (after the final fix) | 25s cold, 0.9s cached |

   - It used `mech.Belt` with `belt_ok`, `drives`, `sag`, `lifts`, and one `turns` over both axes.
   - It chose a moving bed from `drives`' measured masses.

**Carry-overs**
- **Frame strength and printing:**
  - frame stiffness: a `deflects()` check, and insert pull-out in `screw_fits`;
  - an FDM seam/split helper for large printed pieces;
  - counterbores on horizontal FDM axes, and the card's `pilot_hole()` returning a spec.
- **Checks:**
  - `reach(without=[part])` and `at=any_of(...)`;
  - a parameter-range check (pen 8–12mm);
  - comparing kinematic options cheaply.
- **Missing parts and roles:**
  - a set-screw-into-bore hole role;
  - axle bolts, end stops, clips and wiring/drag chains;
  - rod axial retention;
  - pen contact force.
- **Cold `turns` time:** 51s of the 55s on the after-probe plotter is distance queries and face splitting.
- **Two-axis sweep limits.** The first contact isn't bisected across lines. Rounded parts whose touching slice is narrower than their boxes can slip between lines; the fix is the extent within the common normal slab.
- **Belt limits:**
  - a moving idler between about −140 and −150mm on the test layout routes oddly;
  - a belt in a placed sub-assembly is covered only for a translate-and-turn.
- **Data:**
  - `sag` uses steel's E for any rod;
  - EiBotBoard's mass is by volume;
  - `ball_bearing("608ZZ")` is open.
- **Later machines:** HTD/GT3 profiles, double-sided belts, roller chain, ball screws with BK/BF supports.
- **G2c bevel gears.**
- The review's other carry-overs are in `.superpowers/sdd/g2b-final-review.md`.

