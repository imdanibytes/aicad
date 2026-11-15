# Lamp probe (after): report

aicad at master 2a67f56f, 2026-11-15. Model: `project/parts/lamp.py` (one file, about 400 lines). Scratch studies:
`project/scratch/balance_opt.py`, `project/scratch/spring_opt.py`.

## 1. What I built

A spring-balanced desk lamp with two parallelogram arms, built as two nested `mech.Linkage`s in one plane
(`normal="-y"`).

- **Lower arm:** the yoke (ground) holds pins A and B. The main bar A-C (20x5 6061) and the rod bar B-D (12x5) carry
  the elbow block C-D, so the elbow block never turns. B sits 30mm from A, 60deg away from the arm's range, so the
  linkage never reaches a toggle. Range: 0 (upright) to -75deg (reaching forward).
- **Upper arm:** a second linkage grounded on the elbow block. The main bar E-G (16x5) and the rod bar F-H (10x5)
  carry the head bracket G-H, which stays level. Range: +60deg (up) to -60deg (folded down). E-F is upright, 30deg
  away from the range at both ends.
- **Layers:** the blocks (yoke, elbow, bracket) are 12mm plates at z -6..6.
  - The lower main bar runs on +z and the lower rod bar on -z.
  - The upper bars sit one layer further out, on 6mm bosses, so the folded arms never meet.
  - The upper spring hangs at z +30 and the lower one at z -28, outside every bar.
- **Balance:** one extension spring per arm, on the zero-length-spring geometry. A 4mm post sits above the arm's pivot
  on the block that does not turn, and a 4mm pin sits up the main bar:
  - lower spring: post 45mm above A, pin 200mm up the bar;
  - upper spring: post 30mm above E, pin 180mm along the bar.
- **Springs** (`mech.ExtensionSpec`, music wire, half loops, 80MPa initial stress):
  - lower: 1.5 x 18mm, 28 coils, L0 65mm, F0 5.9N;
  - upper: 1.6 x 19.2mm, 28 coils, L0 69mm, F0 6.7N.
- **Head:** a 90mm 6061 shade cup with its pivot lug. Inside it are a 60mm pin heat sink and a 10W COB LED module.
  Both are my own `process = "none"` parts with typical sizes, because the catalogue has neither. The head tilts
  -20..45deg on shoulder bolt T (a `mech.Swing`).
- **Base:** a 230mm x 15.5mm steel foot (5.1kg). The yoke swivels on it on an ISO 7379 6.5 M5 shoulder bolt, put in
  from a counterbore underneath.
- **Bought parts:**
  - 9 ISO 7379 5 M4 shoulder bolts (shoulder 6mm) at A to H and T;
  - the two springs;
  - igus CF9 3 x 0.14mm² flex from the LED to a switch terminal on the yoke's base (cut 950mm, from
    `export --format cables`);
  - a typical LED module, heat sink, rocker switch, DC jack and 12V adapter. The last three are named in the
    docstring and not modelled.
- **Mass:** 6.96kg in all.

Numbers aicad checked (final state):

| check | result |
|---|---|
| `mech.balance_ok(self, [lower, upper], within=0.05)` | passes. Lower arm: residual 0.059N·m, 2.8% of its 2.09N·m largest gravity moment (worst at -75deg). Upper arm: 3.8% of 1.34N·m. A ±10% initial-tension band moves these by ±1.3% and ±1.5%. 143 poses on a grid of both arms. |
| `mech.springs_ok(self, [lower, upper])` | passes at 144 poses. Lower spring: 159 to 197mm, 35.6 to 47.7N, at most 720MPa. Upper spring: 159 to 211mm, 36.8 to 54.3N, at most 720MPa. Loops and L_n are within limits and neither spring goes slack. |
| `mech.fits_ok(self)` | passes: 10 of 10 clearance fits. Each is a ⌀5 f9 shoulder in an H8 hole, 0.010 to 0.058mm clear (⌀6.5 for the swivel). |
| `cables_ok(self, by=[lower, upper, tilt])` | passes: turn (R22 = 5·d + d/2), length, slack, clear and span, over both arms and the tilt. The bare ports are cable ties; I allowed `cable-unfixed` with that reason. |
| `mech.turns_ok(self, tilt_swing)` | passes over -20..45deg. At -30deg the shade's rim hit the bracket, so I narrowed the range. |
| my check: centre of mass inside the foot | passes. 62.8mm from the swivel axis as built and 72.5mm at full reach, both under 92mm (80% of the 115mm radius). I wrote it myself because aicad has no tip-over check. |
| `mech.turns_ok(self, [lower, upper], name="sweep both arms")` | see the status line below |

**Status:** the last complete build (build 3) had 22 of 23 checks passing. The one failure was the sweep of both
arms: the flex's span from the upper rod bar to the lower rod bar touched the D bolt's head at lower ≈ -1.5deg. After
that build I moved the upper rod bar's elbow-side tie to 15mm from F, so the flex drops off the bar behind the D bolt.
`cables_ok` passes on that route. The confirming full build (build 4) is recorded at the end of section 4.

## 2. Geometry I got wrong first

1. **Every pivot hole and tapped hole was in the wrong place.** I drilled `Holes(spec).through(datum)` from a
   `Datum.frame(at=(x, y, z))` and expected the hole at the datum's origin. aicad puts a hole with no `at=` at the
   *face's centroid*, even when it is drilled through a datum. I found out from the first render's `parts-overlap`
   warnings, which said so, and from bolts overlapping the plates at odd coordinates.
2. **Then I mirrored them.** I took `at=xyz(...)` to be in the drilling frame, whose u is the part's -x on a -z face,
   so I negated x. In fact `at=` is absolute in the part's coordinates. The B tap missed the yoke (`no-effect`, tool
   bounds at x -27..-24).
3. **The foot's bore and counterbore cut nothing.** I drew the sketches without `.on()`, so they sat at z=0 and cut
   along -z, away from the disc (`no-effect`). Fixed with `.on(self.disc.top)` and `.on(self.disc.bottom)`.
4. **The shade's lug eye sat inside the lug's rectangle** (`no-effect`: a fuse with no effect).
5. **The spring posts made an undercut on the yoke's base** (`cnc-undercut`). I drew the 4mm posts as part of the
   plates. I allowed it, with the reason that they are dowels pressed in after machining.
6. **My first springs were wrong**, even though they came from a hand study:
   - balance_ok gave 8.7% (lower) and 13.6% (upper);
   - springs_ok failed on loop torsion and bending, on L_n, and on initial tension just over its band.
   - The cause was that I sized the rates from guessed masses and gave them no limits. I wrote a search over spring
     specs and anchor geometry that keeps springs_ok's limits (`scratch/spring_opt.py`), and that fixed both checks
     in one step.
7. **The foot was too small.** My own centre-of-mass check put the COM 87.9mm out at full reach on a 200mm foot,
   where I wanted under 80mm. I moved to a 230mm foot.
8. **The head's tilt range was too wide.** At -30deg the shade's back rim met the bracket (`turns`). The range is now
   -20..45deg.
9. **The cable route took about 12 iterations**, each from `cables_ok` or the sweep:
   - through the head bracket;
   - a turn tighter than R38 (my first, guessed `CableSpec` had k=10) and then tighter than R22;
   - into the upper rod bar while the arms fold (the flex lay in the bar's layer);
   - into the lower rod bar because of a tilted port normal. I had the sign of a via's n backwards: the flex
     *arrives* from -n;
   - into the B and D shoulder bolts' heads.
   - In the end the flex runs on the rod bars' outer faces beside the bolt heads, and drops off the upper rod by F.
10. **Not my geometry, but it looked like a clash:** sweeping the lower arm on its own reported the elbow block
    touching the upper main bar. Swept alone, the lower linkage leaves the nested upper linkage and the springs where
    they were built. Only the sweep of both arms is a true one.

## 3. Stuck points (by cost)

1. **The sweep of the nested arms is very slow** (it cost about 1.5 hours of waiting).
   - Wanted: `mech.turns_ok(self, [lower, upper])` as an ordinary check.
   - Got: 12 to 15 minutes wall time per run on the shared 4-CPU box (the build's "slowest: sweep 2169s to 2584s").
     The lower arm alone took 191s. The default 600s timeout killed my first full build and my first `--only turns`
     run.
   - Every cable change that the sweep can see needs another 13-minute run, so I could not close the last cable
     clash in one sitting.
   - `--only turns` also matched the tilt's `turns`, and `--only cables` ran the sweep's dependencies.
   - Would help: a coarse first pass that reports early, sweeping only the pairs that come near, and progress output.
2. **Routing the flex by bare ports** (about 12 runs of 1 to 2 minutes each, plus two 15-minute sweeps).
   - `cables_ok` reports one failing span at a time.
   - Its `clear` passed a span that the sweep (`turns_ok`) then found touching the D bolt's head at lower ≈ -1.5deg
     and ≈ -8deg. The two checks disagree about the same span.
   - The catalogue has no cable tie that holds a flex to a bar, so I allowed `cable-unfixed`.
   - Would help: one route proposal, every failing span and pose listed together, the same clearance model in
     `cables_ok` and `turns`, and a tie-to-bar fixing.
3. **balance_ok proposes springs that cannot be made.**
   - Its least-squares proposal asked the lower spring for 18.6N of initial tension at its free length. That is about
     230MPa of initial stress, three times the spec's own preferred band, so the proposal is not buildable.
   - Instead I wrote my own search over (d, D, n, highest allowed τ0) and anchor geometry, inside springs_ok's limits
     (`scratch/spring_opt.py`).
   - Would help: a proposal within the spec's limits, or one that moves the anchor geometry, and a catalogue of
     extension springs.
4. **No tip-over check.** I wrote a centre-of-mass check at full reach myself. It moves each link's mass by
   `Linkage.planar()` with a Rodrigues turn. Would help: a stance check for a linkage on a foot (`stands_ok` wants
   feet on links and loads, and does not count a foot part that is not a link).
5. **fits_ok does not know a catalogue shoulder bolt's f9.** It reported "no fit declared" on all 10 pairs. I
   subclassed `ShoulderBolt` to call `self.fit(self.shoulder, "f9")`.
6. **No LED module, heat sink or rocker switch in the catalogue.** I made them my own `process = "none"` parts with
   typical sizes. The switch body is not modelled.
7. **Holes' `at=` semantics** (see section 2, items 1 and 2): absolute part coordinates, and the face's centroid
   when `at=` is left out, even through a datum. That cost three render cycles.
8. **An exploded view needs checks on.** `render --explode --no-checks` explodes nothing ("build orders not run").
   With checks on it returned in 15s from the cache.
9. **The springs are drawn as plain cylinders, and the posts as part of the plates.** A pressed dowel would need
   `hole.dowel` and a placed `DowelPin`. I took the `cnc-undercut` allowance instead.

## 4. Slow steps

| command | wall time | what I was waiting for |
|---|---|---|
| `aicad build parts/lamp.py` (first full build) | 600s, timed out | `turns_ok` over both arms |
| `aicad build --only turns` | 600s, timed out | the same sweep |
| `aicad build --only "sweep lower" --timeout 1500` | 195s | the lower arm alone (191s) |
| `aicad build --timeout 3600` (build 2) | 888s | the three sweeps (2584s of check time in all) |
| `aicad build --only cables,turns` | 726s | the sweep of both arms |
| `aicad build --timeout 3600` (build 3) | 859s | the sweep of both arms (2169s) |
| `aicad export --format cables` | 801s | it runs every check, the sweep included |
| `aicad build --only cables_ok` | 7s to 115s, about 12 runs | the cable solve over both arms and the tilt |

Build count:
- 4 full builds: 1 timed out, 2 completed with failures, and build 4 is the confirmation below;
- plus `export --format cables`, which runs every check;
- plus about 20 partial builds (`--only`);
- plus about 10 renders, each 2 to 6s.

## 5. Commands that failed

| command | first line of the error | fix |
|---|---|---|
| `render` | `no-effect: cut had no effect` (foot.bore) | sketch `.on(self.disc.top)` / `.on(self.disc.bottom)` |
| `render` | `no-effect: fuse had no effect` (shade.lug_eye) | shortened the lug's rectangle so the eye stands out |
| `render` | `no-effect: cut had no effect` (yoke.B_tap at x -27..-24) | `at=xyz(...)` is absolute: dropped my negation of x |
| `render` | `bad-point: xyz(x=0mm, y=0mm) on lamp.yoke.swivel_mouth: z lies in the face's plane` | `xyz(x=0*mm, z=0*mm)` on the -y datum |
| scratch script | `UnitError: to() takes a unit: pass mm, not the string "mm"` | dropped the `.to("mm")` |
| `build` (first full) | `kernel-timeout: the kernel did not finish within 600s while running checks()` | `--timeout 3600` |
| `build --only cables` | `checks: allow() can only be called inside build()` | moved `self.allow("cable-unfixed", ...)` into build() |
| `export --format cables --no-checks` | `bad-export-args: --format cables reads cables_ok's records ... drop --no-checks` | ran it with checks (13 minutes) |
| `render --explode --no-checks` | not an error, but "not exploded: lamp (build orders not run: checks off)" | ran it with checks |

## 6. Renders and exports

**Renders** are in `project/renders/`:
- `lamp-folded-{front,iso}.png`: `-o lower=0deg -o upper=-60deg`;
- `lamp-mid-{front,iso}.png`: `-o lower=-40deg -o upper=0deg`;
- `lamp-reaching-{front,iso}.png`: `-o lower=-75deg -o upper=0deg -o tilt=20deg`;
- `lamp-exploded-{iso,front}.png`.

**Exports** are in `project/exports/`:
- `lamp.step`;
- `cables/lamp.cuts.tsv` (one 950mm cut of CF9 3 x 0.14) and `cables/lamp.harness.yml`.

Does it look right? Mostly yes.
- **The arms read clearly as two parallelograms.** In every pose the head bracket stays level, the shade hangs level,
  and the folded pose folds the upper arm down beside the lower without the bars crossing.
- **The springs are drawn as smooth cylinders, not coils.** They read as springs only from their place along the
  arms. The lower spring is hard to see in the front view because it sits behind the arm.
- **The flex's run from the shade to the first tie looks wrong.** It is about 200mm long and hangs in free air
  across the upper arm, because I found no place on the bracket to tie it that cleared the H bolt. A real lamp
  would tie it at the bracket.
- **The yoke looks plain.** It is a bare slab-and-post block, and its base has no visible switch.
- **The exploded view is only a modest pull-apart.** It pulls the bars and bolts off along their pins. The head's
  heat sink and LED stay inside the shade, and the cable is left out ("not exploded: lamp.cable").
- **The foot is large next to the lamp** (230mm, 5.1kg). That is what the tip-over check asked for at 600mm of reach.

What is left:
- the last sweep clash of the flex against the D bolt, unless build 4 confirms the fix;
- a tie point at the head bracket;
- the switch and DC jack as bodies;
- the springs drawn as coils.
