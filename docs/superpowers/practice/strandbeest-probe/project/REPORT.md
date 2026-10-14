STRANDBEEST PROBE: REPORT (not written as a file; full text follows)

Project: /Users/danibytes/workspace/aicad/docs/superpowers/practice/strandbeest-probe/project/
Entry points: parts/leg.py (one leg, the brief's core) and parts/strandbeest.py (two legs on one crank, the stretch). Both build at any crank angle: `uv run aicad build parts/strandbeest.py --no-skills -o crank=45deg`. `aicad test` passes on both (185 and 461 checks).

## 1. What I built

**How it works.** Jansen's leg at 2x (1 unit = 2mm; m=30, a=76, l=15.6, b=83, c=78.6, d=80.2, e=111.6, f=78.8, g=73.4, h=131.4, i=98, j=100, k=123.8mm). I took the topology from the web (arXiv 2606.22129 and Firgelli's write-up): O the crank axle, G=(-a,-l) the fixed pivot.
- J1 is the crank tip.
- J2 is |J1J2|=j, |GJ2|=b.
- J3 is |J2J3|=e, |GJ3|=d.
- J4 is |J1J4|=k, |GJ4|=c.
- J5 is |J3J5|=f, |J4J5|=g.
- The foot F is |J4F|=i, |J5F|=h.

There are seven moving bodies: the crank, bars j, k, c and f, triangle T1 (G J2 J3) and triangle T2 (J4 J5 F). The foot is T2's apex. Of the circle-intersection branches, only (-1,-1,+1,-1,+1) gives the flat-bottomed D path. aicad has no linkage kit, so kin.py solves the loop and parts/leg.py and parts/strandbeest.py place the parts from that solution with `.at(x, y, z, turn=)`.

**Layers.** The brief says crossing bars sit in different layers. layering.py colours the conflict graph and finds the minimum is 3 layers with no layer skipped at any pin. The z-stack (leg in front of the plate; the back leg is its mirror):
- Upright plate: z -5..5.
- Layer 0: z 6..12, 6mm thick (crank, T1, T2).
- Layer 1: z 12.5..16.5, 4mm thick (j, c, f).
- Layer 2: z 17..21, 4mm thick (k).
- 0.5mm M3 washers sit in the gaps between layers.
- Bars are 10mm wide, with M3 holes.
- Layer-0 bars carry the nuts in captive nut traps open toward the plate. Outer bars pivot on the screw shank.

**Frame and drive.**
- An upright plate holds the D-shaft axle at O (printed bore) and the M3 pivot at G. It stands in a 5mm groove in a floor plate, held by 3 heat-set inserts and 3 countersunk M3 screws.
- The hand crank is a free-spinning grip on the front leg's crank pin (an M3 screw with a counterbore). Counterclockwise from the front, the foot runs +x on the flat, so the body walks toward -x.
- The axle cannot carry a conventional hand crank. Bars j and k sweep across the axle's position (centre line 0.2mm from O at crank 304 deg and 0.3mm at 66 deg), so the axle must end at the crank hub.
- Second leg (stretch): behind the plate, built at crank+180 deg. Both crank hubs press onto the same 6mm D-shaft (D_SHAFT_6). The back crank's arm is drawn along -x so its flat matches. Both legs share one M3x40 through the plate at G.

**Printed parts (PETG), two-leg model.** Each leg has 7 bars plus a grip.

| Part | Notes |
|---|---|
| Crank | hub 16mm with D bore, 6mm thick, 3.2g |
| T1 | 111.6 x 88.1mm, 20.1g |
| T2 | 74.6 x 137.4mm, 22.0g |
| j, c, f | 4mm thick, 4.3 to 5.4g |
| k | 4mm thick, 6.6g |
| grip (front leg only) | 7.3g |
| Upright | 106 x 213 x 10mm, 286g, prints flat |
| Floor plate | 210 x 150 x 12mm, 472g |

- The back leg's bars are mirrored classes, printed upside down so the trap faces the bed.
- Whole model: 923g, 248.5 x 150 x 271.5mm.
- Largest print is 213mm, so it fits the 220 x 220 bed. No fdm.split was needed.

**Bought parts.**
- M3 screws: 6 x M3x10 (J2, J3, J5 on each leg), 3 x M3x14 (J4 on each leg, J1 on the back leg), 1 x M3x35 (front-leg crank pin through the grip), 1 x M3x40 (shared pivot at G).
- 10 captive M3 nuts, 1 plain nut at G, about 20 x 0.5mm M3 washers.
- 1 x 6mm D-shaft, 24mm long.
- 3 x M3 heat-set inserts and 3 x M3 flat-head screws x12 for the floor.
- The one-leg variant uses an M3x25 at G and a printed collar on the back of the axle.

**Numbers aicad checked.**
- Two-leg model: 461 checks pass at crank angles 0, 10, ..., 350 (36 angles, 0 failing lines in the log).
- One-leg model: 185 checks pass at 24 angles (15 deg steps).
- Each run covered:
  - no_interference over all 406 pairs of moving parts, frame and bought parts, every pair at 0mm.
  - screw_fits for the 5 joints per leg and the floor screws.
  - reach for each screw head's hex key.
  - min_wall and max_overhang on every printed part.
  - build volume and printability lints.
- Pin alignment is checked by no_interference of each screw against the bar holes (3.0mm shank in a 3.6mm hole), at all 36 angles.
- Foot path, from `aicad measure ...a_T2.hole_F.center` at 36 angles (matches kin.py to 0.0006mm):
  - Stride: 135.6mm (x -142.9 to -7.3).
  - Step height: 44.6mm (z -183.7 to -139.1). kin.py at 0.5 deg gives 135.8 and 44.9.
  - Flat part, lowest point z = -183.7:
    - within 1mm of the lowest: 100mm long, 37% of the turn.
    - within 3mm: 124mm, 48%.
    - within 5mm: 134mm, 56%.
  - The foot boss reaches 5mm below the pin centre. Its closest approach to the floor plate is 3.33mm.
- analytic.py (my own, outside aicad) checks bars as capsules every 0.5 deg: the tightest edge gap between same-layer bars is 16.5mm, and the closest different-layer pair (k and T1) is 1.8mm in plan.
- Stability, by hand from aicad's centre of mass: COM at x -55, 56mm above the floor top, and the floor spans x -160 to 50 and y +-75. It tips at about 53 deg front-to-back and 62 deg sideways.

**Not checked.** Torque to turn the crank, pin shear or bending of the grip, PETG friction on washers, the 0.5mm layer clearances against real print tolerance. Sweeps are samples at 10 or 15 deg; aicad did not check between them (only analytic.py did, for bar-to-bar).

## 2. Stuck points

1. **No linkage or closed-loop model.**
   - Wanted: declare 7 bodies and 10 revolute pins, drive one pin, and have aicad solve the loop, reject branch flips and move the parts.
   - Did: wrote the five circle-circle intersections in plain Python (kin.py), picked the branch by looking at the foot path, and placed 14 printed parts and 11 pins with computed `.at(x,y,z,turn=)`.
   - Would help: a `mech.Linkage` (bodies, pins, driven angle) that solves and exposes poses, with turns() over it.

2. **No swept collision check for a linkage.**
   - mech.turns takes Slide, Swing, Train and gear sets only.
   - Wanted: one check "no bar hits another over the turn".
   - Did: sweep.sh runs one `aicad measure --checks -o crank=Xdeg` per angle. That is 36 builds x 27s = 16.7 min for two legs, and 24 x 12.6s = 5 min for one. Nothing is checked between samples, so I added analytic.py.
   - Would help: turns() over a linkage, continuous with bisection, as for a Slide.

3. **No foot path or ground contact.**
   - Wanted: stride, step height and the flat part from aicad.
   - Did: measured the foot-pin hole centre per angle. The flat part and its percentage come from kin.py, with a 1/3/5mm tolerance I chose, not from aicad.
   - Would help: `measure path(point, over=turn)` returning the bbox, stride and flat; a ground plane concept.

4. **No layering help.**
   - Wanted: given crossing bars, a layer assignment.
   - Did: layering.py, a brute-force colouring of the bars' conflict graph from capsule distances.
   - It also surfaced that the axle cannot pass through the bar layers; aicad would only have shown that at an unlucky sampled angle.

5. **Hardware is thin.**
   - No washer, spacer, hex-head bolt, nyloc nut or shoulder screw in the catalog; M3 is a socket cap plus a nut size.
   - Did: a Pin class (process none, steel) with shank, washers (0.5mm, ISO 7092, typical), nut and head from M3's catalog sizes. The nut is modelled as a round disc as wide as its flats, because a hex nut in a turned bar's hex pocket never matches orientation.
   - Would help: fasteners and washers as aicad.parts parts with ports.

6. **screw_fits does not match a screw with washers.**
   - It seats the head at the through hole's own face, and it flags a tip standing out of the far face, naming my own modelled screw as the obstruction ("1.5mm into a_pin_J2").
   - A head recessed in a separate hex pocket was seated at the top face, so M3x40 read as 3.5mm short.
   - Did: dropped head washers, made the layer-0 bars 6mm so the nut and tip sit inside, made the grip a free sleeve with `hole.clearance(M3, seat="counterbore")`, and sized pocket depths 3.4 and 3.9mm.
   - Would help: screw_fits aware of washers and of screws modelled as parts.

7. **nut_trap's bridge layer fails no_interference.**
   - hole.nut_trap's default 0.2mm bridge over the bore overlaps the screw by 1.41mm3 at every trap. With `roof=None`, max_overhang fails (90 deg).
   - Did: kept the bridge and passed `allow=1.5*mm3` on the 10 trap-and-pin pairs.
   - Would help: no_interference ignoring a hole's sacrificial bridge.

8. **A D-bore's flat follows the face frame of the sketch it came from.**
   - A crank hub drawn on a slot turned 180 deg got its flat flipped, and the axle overlapped by 31.6mm3. aicad's docs say the flat is on +v.
   - Found only by a failing check. Neither hub.start nor through(start) fixed it.
   - Did: never turn a slot beyond +-90 deg (a slot is symmetric).
   - Would help: a `turn=` or flat direction on hole.bore.

9. **No mirror for the leg behind the plate.**
   - Did: SIDE and FLIP flags on mirrored subclasses, pins placed with `axis="-z"`, print_direction flipped and trap faces swapped by hand.
   - Would help: a mirrored placement or sub-assembly.

10. **A planar mechanism drawn in the xy plane renders lying down.**
    - World z is up, so default views showed a slab.
    - Did: built it as an inner Mechanism assembly and stood it up from an outer one with `.at(0,0,0, axis="-y")`. Checks run in the inner frame.

11. **No structural check for a mechanism.**
    - Wanted: torque to turn the crank, pin shear, and the grip's bending (hand force at a 24mm grip over a 4mm bar stack).
    - Did: nothing. holds() is for beams and supports.

12. **Process friction.**
    - `aicad test` refuses a shared module placed in parts/ (ambiguous-part); the module lives at the project root.
    - Rendered files carry no crank angle in their name, so I used a separate `--out` per angle.

## 3. Commands that failed

- `aicad catalog` with no query: usage error (a query is required).
- First prototype build: `.top` and `.bottom` on an Extrude gave unknown-role (they are Box aliases; use start and end).
- Prototype hole outside the body: no-effect.
- `Extrude(...).at()` for the hex nut and head: bad-feature-args (place the sketch, via Datum.offset).
- First two-part builds: 12 failed checks (bridge layer, nut orientation, screw_fits), then 4, then 1 (a D flat mismatch); fixed in turn.
- Two-leg build: `no_interference(axle, b_C)` failed 3 times before the slot-turn fix.
- `aicad test`: ambiguous-part on parts/linkage.py. Fixed by moving it to linkage.py at the project root.
- My own errors, not aicad's:
  - `sed -i` on macOS (BSD).
  - A stray `=====` that zsh read as a command.
  - A class-scope generator that raised a NameError.
  - A background-task note fired before the sweep ended; the sweep itself finished fine.

## 4. Renders and exports (all under the project)

Renders, 1000x800, four crank angles 0, 90, 180, 270:
- renders/one_leg_crank{0,90,180,270}/one_leg-front.png and one_leg-from+x-y+z.png
- renders/two_legs_crank{0,90,180,270}/strandbeest-front.png, strandbeest-back.png and strandbeest-from+x-y+z.png

Exports:
- exports/two_legs/print/*.stl: 15 printed parts in print pose (a_C, a_j, a_k, a_c, a_T1, a_f, a_T2, a_knob, the b_ versions without the knob, upright, floor). Bought parts are skipped by aicad.
- exports/two_legs/strandbeest.step: assembly at crank 0.
- exports/one_leg/one_leg.3mf, plus exports/one_leg/print/*.stl (11 files).
- exports/sweep-strandbeest.csv and .log (36 angles, both feet, all checks); exports/sweep-one_leg.csv and .log (24 angles).
- exports/analytic.txt (bar clearances and foot stats), exports/layering.txt, exports/foot-path.svg (the D path, aicad's measured points as circles, the flat in red).

Sources (my own scripts): kin.py, linkage.py, parts/leg.py, parts/strandbeest.py, analytic.py, layering.py, sweep.sh.

## 5. Tool calls

77 total, plus this hand-back.
- Learning: 23 (help, skills, guides, catalog, the web topology lookup, API probes).
- Building: 21 (writing files, first builds, renders, exports, masses).
- Debugging: 14 (failed builds, checks and fixes).
- Stuck: 19 (workarounds for what aicad lacks: kinematics exploration, layering, the sweep driver and waits, analytic checks, the foot plot).
