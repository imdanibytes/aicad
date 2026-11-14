The blower is built and its final full build is `ok — 25 checks passed`. One caveat up front: the spin check covers only 30° of rotation, not a full turn, because a full turn ran past a 25-minute timeout without finishing.

**REPORT.md was not written.** The harness refused the write ("Subagents should return findings as text"), so this message is the report, in the brief's six sections. Project: `/home/user/aicad/docs/superpowers/practice/depth-blower-probe/project/`. About 100 tool calls and 75 minutes of wall time, more than half of it waiting on the spin check.

## 1. What I built

**Made parts.** All three are printed in PETG. Files are in `parts/`, and the shared numbers are in `parts/dims.py`.

- **Impeller** (`parts/impeller.py`, 104.5 g, 120 x 120 x 21.5 mm):
  - A 3 mm hub disc, then 14 backward-curved blades 16 mm high and 2 mm thick, then a flat 2.5 mm front shroud with a Ø60 eye.
  - Each blade is a real curve: the centre line is integrated from the blade angle, 25° at the root to 40° at the tip, and offset ±1 mm. The outline is two `spline_through` sides, and 14 `Pose(turn=)` instances pattern it.
  - The wheel turns counterclockwise seen from the inlet, and the tips trail the roots. The section render confirms this.
  - The hub is a Ø22 boss with a 5 mm D-bore. The bore is round for its first 4 mm, where the motor's shaft is still round.
  - Two flat pads at 180° each hold an M3 heat-set insert and an M3x5 set screw. The pair keeps the hub balanced.
  - It prints hub disc down. The shroud bridges about 25 mm between blades; I allowed that warning narrowly, with the span as the reason.
- **Back half** (`parts/housing.py:BackHalf`, 207 g, 204 x 193 x 24 mm, printed back face down):
  - The scroll: a spiral whose radius grows from 64 mm (4 mm clear of the tips) at the cut-off to 104 mm. The cut-off has a 3 mm nose radius.
  - A straight 40 x 40 mm outlet duct.
  - A 4 mm back wall with a Ø22 pilot bore and four countersunk M3 holes for the motor. The heads sit flush inside, 4 mm from the spinning disc.
  - Seven Ø10 lugs with M3 heat-set inserts.
  - The lower half of the outlet flange.
- **Front half** (`FrontHalf`, 158 g, printed front face down):
  - The other half of the scroll and the front wall.
  - The inlet: a 45° cone from Ø88 to a Ø61 throat, ending 2.5 mm above the shroud.
  - Seven counterbored M3 socket-head holes.
  - The upper half of the flange.
- The halves split across the axis at z = 16 mm. The flange is 68 x 46 mm, with its four holes 54 x 34 mm apart beside the opening, so each half still lies flat on the bed.

**Bought parts.**

- **Motor:** a 42BLF01-class 24 V BLDC (42 x 42 x 47 mm, Ø5 shaft with a flat, 4 x M3 on a 31 mm square, Ø22 pilot), modelled at 328 g. aicad has no BLDC, so it is placed as a NEMA 17 frame changed with `dataclasses.replace(nema(17), length=47*mm, source=...)`.
- **Screws:** 4 ISO 10642 M3x8 (motor), 7 ISO 4762 M3x20 (halves), 2 M3x5 set screws.
- **Inserts:** 13 M3 heat-set inserts.
- **Total mass:** 797 g.

**What aicad checked (25 checks pass):**

- **`gap`, all ≥ 1.5 mm:**
  - impeller tip to scroll: 4.0 mm
  - tip to cut-off: 4.0 mm
  - hub disc to back wall: 4.0 mm
  - shroud to inlet throat: 2.5 mm
- **`no_interference`** between every pair of parts (5 checks).
- **Spin (`mech.turns_ok` on a `mech.Swing` about the motor's shaft):** passes over 0 to 30° only, which is one blade pitch (25.7°) and a little more, at 4 steps. A full turn never finished (stuck point 1).
- **`screw_fits`:**
  - motor: M3x8 into the motor's tapped holes
  - halves: M3x20 into the lug inserts, engaging 5.5 of 6.7 mm
- **The holes' own checks:** insert wall and under-seat.
- **`min_wall()`** on each printed part.
- **Balance:** a `check()` that the impeller's centre of mass is within 0.01 mm of the axis. It is 0.0004 mm off.
- **Bed fit:** the build-volume lint is silent; the largest part is 204 x 193 mm.
- **Overhangs:** clean apart from three narrow allows: the shroud bridges, the counterbore floors, and a 0.5 mm ledge in the hub bore.

## 2. Geometry I got wrong first

1. **Blade tips stuck out past the disc**, by 0.7 mm at each corner. I ran the blade to the rim and forgot its thickness. The `bbox` measure (121.4 mm across) and the top render showed it.
2. **The volute's cavity was cut the wrong way.** A cut extrude on a datum plane cuts against the plane's normal, so it removed the back wall and left a solid 718 g block. The mass and the iso render showed it. The front half's eye cut had the same mistake.
3. **The motor-screw holes were drilled into the open cavity** while it was wrong (bbox z -4..16). After the flip, the cavity floor is `cavity.end`, not `cavity.start` (an `unknown-reference` error).
4. **The set-screw hole went right through the hub.** I cut it before the bore, so it only stopped at the far wall. `measure bbox` showed it. A first version also raised a `hole-edge` warning.
5. **The bore's flat was on the wrong side** (+x; the motor's flat faces +y). The `parts-overlap` warning named the faces. Fixed by turning the impeller 90°.
6. **The D-bore ran the full hub depth**, but the motor shaft's flat is only its last 15 mm. `no_interference` caught a 2.0 mm³ overlap.
7. **The lug screws didn't fit.** A countersunk M3x30 bottomed out. Then recessing the countersink widened its mouth to Ø13.9, wider than the Ø10 lug (`hole-edge`). I settled on counterbored socket heads with M3x20.
8. **First section render was from the wrong side**: `--section yz:0 --views front` shows the cut edge-on. It needs `--views right`.
9. **The model couldn't show the hub's imbalance.** One insert plus one set screw is about 0.55 g at r ≈ 7.6 mm: about 40 µm off-centre on a 105 g wheel. That exceeds balance grade G6.3 at 4000 rpm (15 µm). aicad counts no mass for bought hardware, so I worked it out by hand and added the opposite pad.

## 3. Stuck points (by cost)

1. **The spin check is far too slow for a full turn.** The 360° `turns_ok` sweep of the 14-blade impeller timed out at 600 s, then again at 1500 s. `aicad export` also runs every check, so two exports timed out at 600 s too.
   - What I did: swept 0 to 30° with `steps=4`, about 270 s.
   - What would help:
     - a rotor-aware check that compares the wheel's swept envelope (a body of revolution) with the housing;
     - or symmetry support or progress output in `turns_ok`;
     - and an export that doesn't run the checks.
   - Cost: about 45 minutes.
2. **The motor's shaft is part of the motor body.** Spinning the impeller about the shaft would sweep the D-bore through the stationary shaft. I had to mark the whole motor `rides=`, which drops the impeller-to-motor check during the spin.
   - What would help: a separate rotor or shaft part on the motor.
3. **No BLDC or DC motor in the catalogue.** I borrowed a NEMA 17 frame. The fab BOM then lists the motor as "NEMA17" with a stepper datasheet as its source instead of mine, and gives it a stepper's density.
4. **The fab BOM dropped my `buy()` rows** ("Bought, not drawn (buy): None"). The set screws and the hub and flange inserts are missing from it.
5. **Bought hardware has no mass**, so `centre_of_mass` misses the imbalance that matters on a small rotor.
6. **Several things the brief asks for have no check:**
   - Fan performance (flow, pressure, efficiency).
   - Tongue noise.
   - Hoop stress or creep in PETG at speed: I found no way to put a speed or centrifugal load on a part.
   - Dynamic balance (only static, through the centre of mass).
   - Bridge span: the 25 mm shroud bridges are only my claim in an `allow`.
7. **A printable bell mouth isn't a bell.** I used a 45° cone because a true rounded lip would start flat on the bed.
8. **Small API surprises:**
   - A cut on a datum plane goes against its normal.
   - `Holes` need a planar face, so the radial insert needed a flat pad.
   - Holes sit at the face's centroid unless placed with `xyz()`.
   - `gap()` takes only face ports, so I added six ports just to check clearances.

## 4. Slow steps

| command | seconds | waiting for |
|---|---|---|
| `build --only turns` (360°) | 1500, timed out | spin sweep |
| first full build (360°) | 600, timed out | spin sweep |
| `export --format step` (2×, before the fix) | 600 each, timed out | export reruns every check |
| `build --only turns` (30°, 4 steps) | 285 | sweep; passed |
| full build | 304 | `turns` 269 s, `no_interference` 22 s |
| `build --only no_interference` | 28 | |
| `export --format fab` | 38 | |

`inspect`, `measure` and `render` took 3 to 15 s each. Full builds: 6 in all, two of them timed out; the final one passed in 4 s from cache. Plus 6 partial `--only` builds.

## 5. Commands that failed

- **`(64*mm).to("mm")`:** `UnitError: to() takes a unit`. Fixed with `.to(mm)`.
- **`render ...:BackHalf`:** `ZeroDivisionError`, my own `steps=0`.
- **Same render:** `bad-feature-args .on() after .at_each()`. Swapped the order.
- **Same render:** `unknown-reference back_half.cavity.start`. Changed to `cavity.end`.
- **`build --only ...,check,buy`:** `unknown-check`. The message listed the real prefixes.
- **`buy(...)`:** `TypeError: buy() missing ... 'why'`. Added `why=`.
- **`screw_fits(M3x30)`:** "bottoms out; no stock length fits". Fixed by recessing the heads (section 2, item 7).
- **`no_interference(impeller, motor)`:** failed on 2.0 mm³ (section 2, item 6).
- **Three `kernel-timeout` runs:** "did not finish within 600s while running checks()". Fixed by limiting the swing to 30°.
- **`sleep 60`:** blocked by the harness; I used until-loops instead.

## 6. Renders and exports

**Renders** (`project/renders/`, 1600x1200):

- `blower-iso.png`, `blower-front.png`, `blower-top.png`: the whole blower
- `blower-right-section-yz.png`: a section through the axis
- `blower-top-section-xy-10mm.png`: the blades and scroll seen from the front
- `blower-explode-iso.png`: exploded

**Exports** (`project/exports/`):

- `blower.step`, exported before the last two edits (the 0.5 mm hub-bore allow and the hardware counts); the fab pack's copy predates the second only
- `print/blower.{back,front,impeller}.stl`, each in its print pose
- `fab/`: BOM, a 3-step build order, 3 drawings

**Does it look right?** Mostly, yes.

- The front section is a convincing centrifugal blower: the scroll widens counterclockwise from a rounded cut-off into the outlet, and the curved blades lean back against the rotation.
- The axial section shows the stack clearly: the motor behind a 4 mm wall, the hub with its two set screws, and the inlet throat over the shroud's eye.

Caveats:

- The inlet is a straight 45° cone, not a rounded bell.
- The shroud relies on 25 mm bridges.
- The exploded view leaves the motor in place under the back half, where only its shaft shows.
- The flange is a plain block with its holes beside the opening.
- No part has a bed chamfer.
- The lug screw heads sit 5.5 mm deep in counterbores, which reads oddly on the front face.

**What's left:**

- a full-turn spin proof
- a stress check of the impeller at speed
- the missing `buy()` rows in the BOM
- a real BLDC part
- following aicad's NEMA motor card on the motor mount, which the build suggested
- loads on the motor seat