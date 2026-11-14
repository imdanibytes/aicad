# Lamp probe: report

I couldn't write `docs/superpowers/practice/depth-lamp-probe/REPORT.md`: the Write tool refused it ("Subagents should return findings as text, not write report files"), so the report is here in full. Please save it there.

aicad at 4648f18, 2026-11-14. Project: `/home/user/aicad/docs/superpowers/practice/depth-lamp-probe/project/`. The model is `parts/lamp.py`, with `parts/lamp_sweep.py` for the range-of-motion sweep. The spring search scripts are `scratch/opt.py` and `scratch/opt2.py`.

**Cost:** about 115 tool calls and 47 minutes of wall time. I have no token meter, so I can't give tokens by kind or a $ figure.

**Status:** both part files build. `lamp.py` passes all 32 of its checks and `lamp_sweep.py` passes its 2. The fab pack is blocked by `build_order` (stuck point 5), so I exported a STEP file instead.

## 1. What I built

An Anglepoise/Luxo-style lamp with two parallelogram arms. Each arm is 300mm between its pins (measured: the pin heads are 290mm apart and each is Ø10). The arms stand on a yoke that swivels on a weighted steel foot. The head tilts on a head block that stays level.

**Made parts:**
- **Lower arm:** two laser-cut 5mm 6061 bars, 12mm wide. L1a is the main bar and has a bell-crank tail that takes the spring; L1b is the parallel bar. Both sit on the −y side.
- **Upper arm:** L2a (with the spring tail) and L2b, the same kind of bars, on the +y side.
- **Blocks:** the yoke upright, the elbow block and the head block, each cut from 8mm 6061 plate in the middle layer. The parallelograms keep the elbow and head blocks level; the elbow block also has a long arm for the upper spring's anchor.
- **Base:** a turned 6061 turntable, and a turned steel foot disc (Ø230 x 20, 6.5kg) tapped M6 for the swivel bolt.
- **Head:** a printed PETG shade (Ø100 x 60) and a 6061 head lug.

**Bought parts:**
- Nine ISO 7379 6.5 M5 shoulder bolts as pivots, using aicad's `Pivot` (ISO 7089 washers, ISO 7040 nylocs, spacer sleeves).
- Four ISO 8734 4mm dowels as spring hooks.
- Two music-wire extension springs:
  - lower: d1.4, D12, 35 coils; k 0.647N/mm, F0 9.9N, L0 71.6mm;
  - upper: d1.2, D10, 51 coils; k 0.414N/mm, F0 7.5N, L0 80mm.
- A 60mm heat sink and a Ø40 12V COB LED module.
- A rocker switch and a DC socket on the foot.
- Eight SJ5303 Bumpons under the foot.
- `buy()` rows for the 2-core lead (950mm cut), a 12V supply, clips and a grommet.

**How it works.** The parallelograms keep the blocks level, so each arm's weight moment depends only on its own angle. I took that moment by virtual work from `mass()` and `centre_of_mass()`. Each spring pulls a short tail behind its arm's pivot, from an anchor on the block that stays still relative to that arm: the yoke for the lower arm, the elbow block for the upper.

Real springs have a free length and an initial tension, so I couldn't use the zero-length-spring formula. Instead I searched each spring's anchor, tail radius and angle, and coil count with scipy differential evolution, outside aicad (`scratch/opt2.py`). The search was fitted to the model's measured weight moments and kept within body and hook stress limits. The arm ranges are 20 to 80deg (lower) and −42 to 45deg (upper).

**Checked by aicad** (all pass):
- `turns(shoulder)`: clear. Closest is pin_g2's washer to L1a, 5.28mm.
- `turns(elbow)`: clear. Closest is pin_u2's washer to L2a, **0.37mm** at −57deg, which is tight.
- `grip` on all 9 pivots: M5 x 16 shoulders over a 15.9mm stack, M5 x 25 over 22.1mm.
- `fits_ok`: the 4 dowels, m6 in H7, are transition fits.

**My own `check()`s**, computed from the model's masses:
- **Lower arm balance** at 20, 35, 50, 65 and 80deg: +2.24%, +0.03%, −1.79%, −2.33%, +2.48% (bar ±3%).
- **Upper arm balance** at −42, −20, 2, 23 and 45deg: −0.91%, +0.73%, +0.46%, −0.47%, −0.60%.
- **Spring body shear:**
  - lower 753MPa, against 0.45 Rm = 949MPa (aicad's EN 10270 Rm of 2109MPa);
  - upper 729MPa, against 974MPa.
- **Hook bending** (Shigley's curved-beam formula): 1460MPa against 1582MPa (lower), 1412MPa against 1623MPa (upper).
- **The springs never go slack:** lower 128 to 146mm against L0 71.6mm; upper 137 to 165mm against 80mm.
- **The spring lines stay clear of the pivot nuts in their layers:** 25.1mm (lower) and 12.7mm (upper).
- **Tip:** with 5N pressed down on the head at the worst pose, at any swivel angle, the lamp holds at 1.84x (bar 1.25x).
  - That is about the apothem of the 8 feet (97mm).
  - Worst pose: lower arm 20deg, upper −1deg. The head is 625mm out, the centre of mass 30mm out, and the lamp weighs 7.38kg.
- **Cable:** the route is 844 to 880mm, so a 950mm cut is never stretched, and the route changes only 36mm over the range (bar < 50mm).

## 2. Geometry I got wrong first

1. **One elbow pin for both arms.** I planned a single pin at the elbow. I realised before building that a `LinkPin` bolt belongs to one linkage, so the other linkage's sweep would hit it. I split it: a separate upper pivot U1 on the elbow block, 25mm and later 35mm above E1.
2. **A leftover layer on pivot e1.** It still listed the upper bar's layer from the first plan. The `grip` check caught it: the bolt was 9mm too long.
3. **U2 in the tail's path.** I put the second upper pivot at 100deg from U1, inside the arc swept by L2a's spring tail. `turns(elbow)` caught it at −60deg ("pin_u2.bolt and l2a.bar touch"). I moved it to 75deg.
4. **U1 too close to E1.** At 25mm above E1, L2a's bar reached pin e2's nut. `turns(elbow)` caught it at −57deg. I raised U1 to 35mm; the clearance there is now 0.37mm.
5. **Masses guessed from dimensions.** The model came out 20 to 35% different, so the first balance checks failed at +26% to +41%. I re-tuned the springs three times, because each time the elbow block (and its anchor arm) grew heavier, the lower arm's balance drifted out again (−4.6%, then −3.05%).
6. **A spring anchor inside the foot.** One optimiser run put the lower spring's anchor at z=20, the top of the foot. I only noticed from the optimiser's output. I limited the anchor depth and raised the pivot to z=175.
7. **Overstressed hooks.** The d1.0 springs were overstressed at the hooks (1869 and 2073MPa). My own hook check caught it; the optimiser had no hook limit at first.
8. **Too light a foot.** Ø220 x 16 on 6 feet gave 0.94x on my tip check. I enlarged it to Ø230 x 20 on 8 feet.
9. **The head lug overlapped the shade's top by 7mm.** The `parts-overlap` warning caught it.
10. **The shade's window was cut from the wrong side.** `no-effect` caught it.
11. **Eyes and corners on the plates.** An eye I placed inside a stroke's mitred corner gave `no-effect`. The mitred corners also gave six `cnc-inside-corner` errors. I made the plates `process = "cut"` (laser cut), with the holes drilled and reamed after, allowed with that reason.

## 3. Stuck points (most costly first)

1. **No extension spring or spring-balance support.** There is nothing for rate, initial tension, free length, hook stress, or a moment check over a range.
   - I wrote a scipy optimiser outside aicad and ran it about 8 times.
   - I wrote the torque, stress, hook and slack checks by hand, borrowing `CompressionSpring` only for Rm and Bergsträsser's k.
   - I drew each spring as a `CoilSpring` with no hooks.
   - What would have helped: a `mech.ExtensionSpring` with an EN 13906-2 `checks()`, a spring catalogue, and a `balance_ok(linkage, spring, anchor, tail, over=)`.
2. **A Linkage has one degree of freedom and can't be nested.** Giving the upper linkage a link of the lower one as its ground made `upper.place()` fail with `bad-joint`.
   - I placed the upper links by hand from `pose()` and `world()`, shifted the upper linkage's `origin` by the elbow block's movement, and made the lower linkage carry the upper parts.
   - Each sweep holds the other arm still.
3. **`turns_ok` can't follow a part that stretches.** A spring between a still anchor and a moving tail touched the tail dowel 5.6deg into the sweep. I moved the sweep to `lamp_sweep.py`, a subclass with the springs left out, and checked each spring's line against the pivot nuts in 2D myself. An `ignore=` option, or a strut part that the sweep re-solves, would have helped.
4. **`cables_ok` refuses a Linkage** in `by=` ("which cables_ok can't sample"). I wrote my own route-length check over a 13 x 19 grid of poses. The cable is not drawn, so pinching and bend radius at the joints are **not checked**.
5. **The fab pack is blocked by `build_order`.** It treats each `Pivot` (bolt, nut and washers) as one rigid unit that can't come out of its holes ("no straight way out"). So `export --format fab` is `export-blocked` after 108s, and I exported STEP only.
6. **`stands_ok` doesn't model springs.** So I did the tip check by hand from `mass()` and `centre_of_mass()` over a 14 x 20 grid of poses. The `.to(kg)` error message was a useful pointer.
7. **`fits_ok` read only the dowels.** It ignored the f9 shoulder bolts in their 6.5 H7 bores, so the pivots' running fit is unchecked by aicad. By hand it is 0.013 to 0.064mm of clearance.
8. **No catalogue entries for an LED module, a heat sink or a rocker switch.** I made them as my own bought parts (`process = "none"`).
9. **The swivel isn't modelled as a motion, and the head tilt is a param I didn't sweep.** The round foot makes the tip check hold at any swivel angle.
10. **`aicad help mech.Linkage` points to "the module docstring", which help can't show.** The "Linkages" section of `docs/guide/gears.md` and `examples/chair` filled the gap.
11. **`Sketch.stroke` has only square ends and mitred corners.** Each eye needs its own cylinder, and the corners trip `cnc-inside-corner`.

## 4. Slow steps

| command | time | waiting on |
|---|---|---|
| `aicad build parts/lamp.py`, first run with the sweeps | 198s | turns 171s, grip 21s |
| `aicad build parts/lamp_sweep.py`, run 3 times | about 175s each | the two turns sweeps |
| `aicad render --explode --size 1600x1200` | 201s | the exploded view |
| `aicad export --format fab` | 174s | build_order 108s, then refused |
| `aicad build parts/lamp.py`, without the sweeps | 65 to 75s | grip and fits |
| `aicad build … --only cables` | 49s | then refused |
| `opt2.py` (scipy, outside aicad) | 2 to 5 min each | the spring search |

10 full builds in all: 7 of `lamp.py` and 3 of `lamp_sweep.py`. Plus 5 partial builds and about 6 renders of 8 to 14s.

## 5. Commands that failed

| command | first line of the error | fix |
|---|---|---|
| `aicad render … -o renders/try1` | argument -o/--override: expected KEY=VALUE | `--out DIR` |
| `aicad inspect` | `bad-joint` lamp.elbow_end is already placed | placed the upper links by hand |
| `aicad inspect` | `bad-feature-args` an Extrude has no .at() | `sketch.on(Datum.frame(...))` |
| `aicad inspect` (twice: a feature's plane, a port) | `unassigned-feature` datum made inline | assign the datum first |
| `aicad inspect` | `no-effect` fuse had no effect (an eye inside the stroke) | eyes only at free ends |
| `aicad inspect` | `no-effect` cut had no effect (the shade's window) | `.on(self.cup.start)` |
| `aicad inspect parts/lamp_sweep.py` | `import-error` No module named 'lamp' | `from parts.lamp import Lamp` |
| `aicad build` | to() takes a unit: pass kg, not the string "kg" | `m.to(kg)` |
| `aicad build … --only cables` | cables_ok: by= lists a Linkage | wrote my own route check |
| `aicad export --format fab` | `export-blocked` build_order: no order frees base, … | not fixed; STEP instead |
| `sleep 60; cat …` (the shell) | blocked by the harness | an `until … sleep 5` loop |

## 6. Renders and exports

All under `/home/user/aicad/docs/superpowers/practice/depth-lamp-probe/project/`:
- `renders/folded/lamp-iso.png` and `lamp-back.png`: shoulder +35deg (lower arm at 80deg), elbow −57deg (upper arm at −42deg).
- `renders/mid/lamp-iso.png` and `lamp-back.png`: as built, lower 45deg and upper 15deg.
- `renders/reaching/lamp-iso.png` and `lamp-back.png`: lower 20deg, upper 1deg.
- `renders/exploded/lamp-explode-iso.png`
- `exports/lamp.step` (exported with `--no-checks`)

**Does it look right?** Mostly. It clearly reads as a two-arm parallelogram desk lamp: both parallelograms show, the springs run from short tails to their anchors, the yoke sits on a turntable on a heavy disc, and the poses look right. What looks off:
- The shade is a plain can, with the heat sink's fins on top.
- The elbow block's anchor arm hangs about 160mm down behind the elbow. That is the price of long springs that behave close to zero-length.
- The springs have no hooks, and the cable isn't drawn.
- The 6.5kg foot is heavier than a commercial lamp's.
- The exploded view mostly pulls the pivot hardware out sideways; the plates barely separate.

**What's left:** sweep the head tilt and give it a friction washer; model the swivel as a motion; draw the spring hooks and the cable, and check pinching at the joints; the fab pack; and widen the 0.37mm clearance at pin u2.
