# R2 feasibility: pocket width, inside corners, walls and undercuts from B-rep

Scratch measurements for spec §8 task 1 ("measure first"), before the R2 plan is written. The question is whether
the CNC lints can read pocket width, inside-corner radius, wall thickness and undercuts reliably from B-rep. The
answer decides whether §6 splits off as R2b. The spec's trigger is "B-rep pocket width proving unreliable (the
inward offset meets OCCT-048's `MakeOffset` refusals)".

Probe code, data and logs are in `probes/pocket_width/` beside this file. Every run goes from the worktree:
`cd /Users/danibytes/workspace/aicad/.claude/worktrees/r2-feas && uv run [--with shapely] python "<probes>/pocket_width/<script>"`,
where `<probes>` is this folder's `probes`. OCCT 8.0.1 via OCP; shapely 2.2.0 came in through `uv run --with`
only, since it is not an aicad dependency (pyproject lists build123d, numpy and pillow).

## Verdict

**The literal trigger fires, but the conclusion it was meant to support does not hold. R2 does not need to split
for pocket width.**

- **The spec's method fails.** An inward `BRepOffsetAPI_MakeOffset` of the floor outline is not usable. On the
  fixtures and a random sweep it is refused, returns silently wrong regions, and depends on the face's orientation
  (§3).
- **It also measures the wrong thing.** It reads the largest inscribed circle, not the narrowest width a cutter must
  pass. The two differ on 7 of 26 closed fixture pockets, by +7% to +244% (§1).
- **A different reader works.** It slices the pocket halfway up its walls and takes the shortest chord across the
  cavity that is normal to the walls at both ends (the "double normal"). It needs no offset at all. It was right on:
  - 27 of 27 fixture pockets;
  - 60 of 60 random island pockets;
  - the router's three trenches.

  BRepExtrema double normals give the same 27/27 and 60/60, at about 14× the time (§2).
- **Corners, walls and undercuts all have a reliable reader too:**
  - corners from the walls' faces: 26/26, and no false corners on the router after the floor-edge filter;
  - walls from BRepExtrema double normals: 27/27 fixtures, 14/14 router bodies;
  - undercuts from rays: 29/29 fixtures, 14/14 router bodies.

So the lints stay in R2. Spec §6 changes in three places (§10):
- the pocket-depth width definition;
- the corner reader's floor-edge rule;
- the thin-wall reader, which must not be aicad's planar `thin_walls`.

## What was measured

**The fixtures.** There are 29 machined parts built with aicad's own API (`probes/pocket_width/fixtures.py`, process
cnc, 6061), each with hand-computed answers. The shapes:
- rectangular pockets, sharp or filleted;
- slots, an open-ended slot and a through window;
- a stepped pocket;
- islands: a centred rectangle, a concentric round island, an off-centre round island and a rounded rectangle;
- an L, a cross and a 1mm-misaligned pocket, each a union of boxes;
- thin walls between pockets, to the outside, at the floor, and a curved one;
- a blind T-slot, a T-slot open at both ends, a dovetail (taper −10°), a counterbore;
- a side pocket and a bottom pocket;
- floor fillets, dog-bones, mixed corners and a narrow deep slot.

The truth per fixture:
- per pocket: the narrowest width `w`, the inscribed width `w_ins`, the smallest inside-corner radius `r` and the
  depth;
- per part: the thinnest wall and whether it has an undercut.

The non-trivial `w_ins` values (F07, F09, F11, F28) are solved in the file's comments. `truth_numeric.py` checks
them by brute force over exact distance functions, with numpy only. It must run under the venv's numpy 2.5.3: the
system numpy 2.2.6 on Python 3.14 elides temporaries wrongly and returned nonsense.

**The router.** All 14 distinct machined bodies of `examples/router` (Base, the three Beds, three MotorPlates,
Table, XPlate, ZPlate, ClampCap, Upright, FootBracket, Spoilboard) were dumped as modelled (`local_body`), with each
face's feature tags. Dump: `dump_router_parts.py`, 6.5s to evaluate; output in `router_parts/`.

**The random sweep.** `fuzz_pw.py`, seed 20261013, builds 60 island pockets with aicad (§2).

**How pockets are found.** Every method shares this step (`lib_pw.py`):
- A floor is a planar face whose outward normal is a setup direction d, lying below the part's top along d.
- At least one 5×5 sample on it must leave the part by a ray along d. This drops pocket walls seen from a side
  setup.
- Faces made by `Holes` (read from the tags) are never floors or walls: holes come from their specs.
- The cavity is read in the section halfway between the floor and the next d-facing level above it (the next floor
  or the top). At the floor itself, a 2mm floor fillet narrows a 16 slot to 12.
- The section comes from `BRepAlgoAPI_Common` with a big plane face, as `kernel/sections.py` does.
- A through cut-out with no floor is read at mid-height.

## 1. What "pocket width" should mean

Spec §6's `cnc-pocket-depth` measures "its narrowest width (the width the floor outline survives an inward offset
of)". An inward offset survives until the largest inscribed circle vanishes, so that phrase defines `w_ins`.

The cutter, though, must pass the narrowest place: the narrow arm of an L, the gap beside an island, the neck
between two boxes. That is `w`, the shortest double-normal chord, where a reflex corner counts with its normal
cone. The two differ on 7 of the 26 closed fixture pockets. In every one, `w_ins` is the larger, so the spec's
definition under-warns:

| fixture | w (cutter) | w_ins (spec's offset) | w_ins over w |
|---|---|---|---|
| F07, a centred 16×10 island in a 40×30 pocket | 10 | 13.016 | +30% |
| F09, an off-centre Ø10 island | 7 | 24.077 | +244% |
| F10, an L: an 8-wide arm on a 20×24 block | 8 | 20 | +150% |
| F11, a cross of 8-wide arms | 8 | 11.314 | +41% |
| F12, two 20×16 boxes misaligned by 1 | 15 | 16 | +7% |
| F24, a pocket with Ø6 dog-bones | 6 | 16 | +167% |
| F28, a rounded island | 10 | 13.668 | +37% |

The values are computed by hand in `fixtures.py`'s comments, and `truth_numeric.py` confirms F07, F09, F11 and F28.

For F24, the dog-bones are counted at their own 6mm. A Ø6 relief at full depth is cut by a cutter of 6mm or less,
so 6 is the width the depth rule should see. A slot's round ends work the same way.

## 2. Pocket width: methods and counts

Correct means within max(0.05mm, 1%) of the truth. All counts were measured with `run_pw.py fixtures`, then
`score_pw.py`; the table is in `results/fixtures_score.md`. Times are the mean per pocket, excluding the slice.
The slice and cavity cost a median 51ms a pocket.

| method | quantity | correct | wrong | refused | ms |
|---|---|---|---|---|---|
| (c2) slice, then 2D shortest double-normal chord | w | **27** | 0 | 0 | 10.4 |
| (b) BRepExtrema between the pocket's wall faces, double normals only | w | **27** | 0 | 0 | 143.6 (median 20.7) |
| (d) analytic: opposite planes facing each other, plus cylinders (aicad's `thin_walls` mirrored) | w | 26 | 1 (F12: 16 for 15) | 0 | 4.1 |
| (c1) `shapely.maximum_inscribed_circle` of the slice cavity | w_ins | **26** | 0 | 0 | 50.0 |
| (a1) MakeOffset of each floor face as found, Arc / Intersection joins | w_ins | 18 / 15 | 4 / 4 | 3 / 6 | 4.8 / 3.7 |
| (a1u) the same after `ShapeUpgrade_UnifySameDomain` | w_ins | 20 / 17 | 2 / 3 | 3 / 5 | 4.1 / 2.9 |
| (a2) the floor's outer wire alone | w_ins | 18 / 17 | 4 / 5 | 3 / 3 | 2.5 / 2.2 |
| (a3) MakeOffset of the slice's cavity face (`BRepAlgoAPI_Cut` of a frame face) | w_ins | 23 / 19 | 0 / 1 | 3 / 6 | 2.6 / 1.9 |
| (a3l) a3, with "not done after done" read as collapsed | w_ins | **25** / 21 | 0 / 3 | 1 / 2 | 2.6 / 2.2 |
| (a3r) a3l, retrying `face.Reversed()` where not done and dropping loops outside the face | w_ins | 25 / 21 | 1 / 5 | 0 / 0 | 2.9 / 2.6 |

What the offset readings get wrong, per fixture (`results/fixtures_score.md`):
- **Split floors read in pieces.** A union of boxes leaves its floor as several faces until
  `UnifySameDomain` runs: F10 has 3 and F24 has 9. a1 then reads a piece: 16.2 for 20.
- **The floor face is the wrong region in two cases:**
  - a stepped pocket's upper floor is a ring around the lower pocket: 10.9 for 24 (F06);
  - floor fillets shrink the floor face: 12 for 16 (F23).
- **The outer wire alone ignores the island:** 30 (F07, F09, F28).
- **Intersection joins mitre reflex corners:** the cross reads 8 for 11.314 (F11).

The refusals are §3's OCCT behaviours.

**The random sweep** (measured with `fuzz_pw.py`; log in `results/fuzz.log`). Truth is in closed form for all three
families:

| family | truth | b | c2 | d | MakeOffset |
|---|---|---|---|---|---|
| A: rectangular pocket, rectangular island anywhere inside, every gap ≥ 1mm | the smallest gap | 20/20 | 20/20 | 20/20 | Intersection refused 20/20 (a1u, a3, a3l); Arc refused 0 |
| B: round pocket, round island at offset e (16 of 20 concentric) | R − r − e | 20/20 | 20/20 | 20/20 | refused on all 16 concentric, both joins (a1u, a3, a3l). On the 4 eccentric ones Arc reads the pinch, not `w_ins` = R − r + e: a3l_arc and a3r_arc are right on 0/20, a3r_int on 4/20 |
| C: round pocket, centred rectangular island | R − half the island's diagonal | 20/20 | 20/20 | **0/20** | Intersection refused 20/20; Arc refused 1/20 (a1u, a3) |

Family C defeats (d) because its neck runs from the island's corner to the bore wall, with no plane pair in it.

**Without shapely.** The same chord reader on the OCCT cavity face matches the shapely-built one on every floor: 44
floor readings, largest difference 0.0000mm, 3–70ms each including the `BRepAlgoAPI_Cut` (measured with
`numpy_only_check.py`; log in `results/numpy_only_check.log`). The OCCT cavity face's wires are sampled to 2D
segments and the chord is found in numpy. shapely is not needed.

## 3. The inward offset in detail: OCCT behaviours found

All are pure-OCP repros, measured with `repro_makeoffset_refusals.py`; log in `repro_makeoffset_refusals.log`. Each
is `BRepOffsetAPI_MakeOffset(face, join).Perform(-t)`.

| case | what OCCT does | class |
|---|---|---|
| A: a single-edge disc r10, offset past its radius (t = 10.001) | **not done**. A 30×16 rectangle past its inscribed radius 8 is done with no wires (E). A disc built from 2–4 arc edges behaves like the rectangle. | ambiguous result: collapse cannot be told from refusal |
| G: any polygonal hole with **GeomAbs_Intersection**: a rectangle (centred or not), a triangle, a rotated square, two holes; a rectangular or triangular outline | **not done at any t** | refusal: OCCT-048 is not about concentricity here |
| F: a disc r20 with a 4×4 square hole at (3, 2), Intersection | **done, one wire**: an arc plus five lines cutting across to the hole, area 391.79 at t = 0.5. The region is the r19.5 disc less the grown 5×5 hole, 1194.59 − 25.00. | **silent wrong geometry** |
| H: a disc r20 with an r10 hole 5 off centre (gaps 5 and 15), past the pinch (t > 2.5; a crescent until t = 7.5) | Arc: **done, no wires** (silently empty). Intersection: one loop whose area grows with t (376, 879, 959 at t = 2.6, 4, 7). | **silent wrong geometry** |
| OCCT-048's own annulus, r10 with r8 | not done, both joins (as catalogued) | refusal |

**The refusals depend on the face's orientation.** The repro script's R cases (same log) apply `face.Reversed()`
with the same −t, and every face is then done and correct:
- R1, OCCT-048's annulus: loops r9.5 and r7.5, areas 283.53 and 176.72;
- R2, the square ring with Intersection: done;
- R3 (D) and R4 (G2) with Intersection: done;
- R5 (F) with Intersection: two correct loops, [1194.59, 25.00].

Only R6, the disc past its radius, stays not done.

aicad's own floors go both ways (measured with `probe_floor_orientation.py`; log in
`results/floor_orientation.log`):
- **F08's annulus floor** is FORWARD with +z circle axes. It is not done as built, and done and right reversed:
  [1194.59, 346.36], loops r19.5 and r10.5.
- **F21's counterbore floor** is concentric too, but REVERSED with −z axes. It is done as built, [63.62, 33.18], and
  not done reversed.

So OCCT-048 bites aicad's pocket floors whenever a body hands back the FORWARD orientation. Retrying the reversed
face does not rescue the method either:
- On the slice's cavity face (`BRepAlgoAPI_Cut` of a frame face), the reversed F08 annulus returned loops outside
  the face. With a3r's containment guard it reads 0.002, still wrong. No single guard set fixes every construction.
- The inward sign follows the face's orientation. A REVERSED Cut face grows under −t, as on the router's counterbore
  cavities. The sign had to be found at a small t, or a Ø10 disc "survived" t = 6.

**OCCT-048 reaches aicad's own code** (measured with `probe_sections_core.py`; log in `results/sections_core.log`).
`kernel/sections.py` `_core` uses Intersection joins. On case F it takes the wrong single loop as the infill core:
- `region(...)` reports `core = "offset"` and `area_eff` 966.38 at walls 0.5mm, φ 0.3;
- the true core gives 421.92 (formula: area − (1 − φ)·core, with core = π·19.5² − 25).

That is 2.3× too stiff for a round printed member with an off-centre square hole. It is a rare shape, but a silent
one. The catalog entry says the cause of OCCT-048 is unknown and limits it to concentric holes; these cases widen
it.

**Two more quirks met while building the readers:**
- `BRepPrimAPI_MakePrism` of a planar face swept along its own plane reports done. It returns a SOLID of volume 0
  that `BRepCheck_Analyzer` calls valid. `BRepAlgoAPI_Common` of a pocketed box with it is not done; with a plain
  box, or the face on the wall or deep in the material, it is done. A 3° tilt toward the face's normal makes a proper
  wedge. Measured with `repro_prism_in_plane.py`; log in `repro_prism_in_plane.log`.
- `BRepExtrema_DistShapeShape` between two parallel planar faces reports its minimum at their vertices
  (`SupportType IsVertex`, 4 solutions for F01's long walls), not in the faces. A double-normal filter must test the
  faces' own normals at the points, not the support type. This is documented behaviour, but it cost a debugging
  round.

## 4. Inside-corner radius

All counts are measured, in the same runs as §2.

| method | correct (26 pockets) | ms |
|---|---|---|
| (d1) the walls' faces: concave cylinders along d (their radius); concave line edges along d between two walls (sharp) | 26 | 19.6 |
| (d2) the OCCT cavity face's edges in the slice: circles bounding it from outside; corners under 180° | 26 | 0.7 |
| (c) the shapely ring's turning runs, radius = run length / turn | 26 | 0.1 |

**The radius itself is exact from B-rep.** The 4mm and 1mm fillets read as 4 and 1. The rest:
- slot ends read 4 and the Ø20 round pocket 10;
- F24's dog-bones read 3 (the relief's radius), not 0;
- F23's floor fillets (horizontal cylinders) are left out;
- F25 (three r4 corners and one sharp) reads 0;
- F28's island corners are convex and not counted, so it reads 5, the pocket's own corners.

**The hard part is which concave edges count.** On the router, d1 first read sharp corners on the open shelves of
ZPlate (four) and FootBracket. These are concave edges along a setup direction between two faces parallel to it:
the cradle's sides on the slab's top, and the L's inside. Both are floor edges for another setup, which a flat end
mill leaves sharp by design.

The fix: a concave edge is not an inside corner when one of its faces, near the edge, is reached along its own
normal by a ray. After that filter d1 reads no corner on all 14 router bodies, which is right: the router has no
closed pocket. Measured with `run_pw.py router-pockets`; summary in `results/router_summary.md`. As written, d2 and
c lack that filter and still read 0 on the open shelves and stock-frame values on the trenches. **Use d1, with the
ray filter.**

## 5. Wall thickness

All counts are measured. The per-part readings are in `results/router_summary.md`, and their locations in
`results/locate_walls.log`.

| method | fixtures (27) | router (14) | ms (fixtures median / router) |
|---|---|---|---|
| (i) aicad's `kernel/lint.py` `thin_walls` (opposite planar faces, the classifier's midpoint) | 25 | 5 right, 6 wrong, 3 none | 0.6 / ≤ 0.16s |
| (b) BRepExtrema double normals between every pair of faces, pruned by box gap | **27** | **14** | 7.4 / 0.00–0.15s |
| (c) slices at aicad's stations along x, y and z, 2D shortest chord in the material | 26 | 12 | 1038 / 1.8–87s |
| (r) 3D rays from 5×5 points on each face along −n, kept when met head on | 27 | 12 | 8.5 / 0.01–0.2s |

**Router truths.** 13 of the 14 are derived by hand from the part code; for MotorPlate__2 (6.8) the three 3D
methods agree.
- Base 0.976: an M5 bracket tap (Ø4.2 at (270.7, 247), from the top, 10 deep) and a foot's M6 tap (Ø5 at (266, 250),
  from below, 10 deep) overlap over z −10…−2 with their axes 5.576 apart. Measured in
  `results/base_thin_wall_check.log`.
- MotorPlate__0 1.78: the motor's M4 tap (r1.65 at z = AXIS_Z + 23.57 = 6.57) to the plate's top at z = 10.
- XPlate and ZPlate 2.35: the nut's M4 taps on a Ø32 circle round the Ø24 bore, 16 − 12 − 1.65.
- Bed__2 1.9: an end tap at y = 46, r2.1, to the rib's inner face at 56 − 14 = 42.
- Spoilboard 7.25: 170 − 160 − 2.75.
- ClampCap 3.0: 42 − 34 − 5.
- FootBracket 2.8: 8mm plate, counterbore 5.2 deep (F21's floor at 9.8 in 15).
- Beds 2.0: 14 − 12. Table 2.0: 12 − 10. MotorPlate__1 and Upright 3.0: 15 − 12.

**Where each method fails:**
- **i, aicad's current heuristic**, sees planes only:
  - it misses curved walls: F08 reads 9 for 5; F17 reads 4 for a 0.8 curved wall, which would sail past both the
    plastics error line (1.0) and the metal warn line (0.8);
  - it finds nothing when the overlap's centre falls in a hole: MotorPlate__0 and __2 (the pilot bore), ClampCap;
  - it misses every hole-to-edge and hole-to-hole wall on the router: Base 2.0 for 0.976, XPlate 3.0 for 2.35, Bed__2
    2.0 for 1.9, FootBracket 8 for 2.8.
- **c, the slices**, reads 2D chords whose 3D normals leave the slice plane:
  - F24 reads 8.651 for 9 (the dog-bones cut off-axis);
  - Spoilboard reads 4.96 for 7.25, a countersink cone beside the edge;
  - MotorPlate__1 reads 0.82 for 3.0, which is a real feather edge.

  It is also slow: up to 87s on Table.
- **r, the rays**, undersample cylinders: Base reads 2.0 for 0.976, MotorPlate__0 6.8 for 1.78.

**Feather edges.** The 3D double-normal readers miss them by construction, since a wedge has no double normal; the
slice reader only trips on them by accident. `feather_edges.py` checks every edge's material angle exactly, with
logs in `results/feather_router.log` and `results/feather_fixtures.log`. It found one real defect on the router.

On X's motor plate (MotorPlate__1), the Ø8 set-screw channel breaks out of the bed-side face by 0.45mm and leaves
two 27.4° knife edges at x = 229.7, y = ±1.84. That follows from the layout: the plate is 15 thick, the channel sits
15 − 11.45 = 3.55 from the bed side, and its radius is 4. The material angle is acos(3.55/4) = 27.4°. Every
fixture and the other 13 router bodies have no edge under 45°.

## 6. Undercuts

Measured on the fixtures and the router:

| method | fixtures (29) | router (14, truth: none) | ms (fixtures median / router) |
|---|---|---|---|
| (r) rays: each face's 5×5 samples along each of the six directions it does not face away from; reached when one direction's rays all leave (spec §6's rule) | 29 | 14 (0 flagged) | 4.2 / 0.00–0.2s |
| (p) prisms: each face moved 0.01 off itself, swept along d (`MakePrism`), common with the body | 29 | 14 (0 flagged) | 13.4 / 0.0–1.3s |

How the rays read the tricky fixtures:
- **The blind T-slot (F18)** flags its two ceiling strips, the head's walls and ends, and the head's floor. The
  floor is only partly reachable through the 6mm neck, and the rule wants every sample.
- **The dovetail (F20)** is flagged.
- **The T-slot open at both ends (F19)** reads as reachable along x, as the 6-direction ray rule says. Physically it
  needs a T-slot cutter or a 60mm reach. **The ray rule cannot see that**, so the spec should say it.

The prism method needs §3's 3° tilt for planar faces parallel to d, and rays for curved faces parallel to d (89 such
fallbacks on Table). It adds nothing over the rays, so **use rays.**

## 7. The router's machined parts

All 14 distinct bodies were measured (summary in `results/router_summary.md`).

- **The three trenches** are the only real pockets. Each is open at both ends, with no inside corner:
  - Bed__0 (Y, rail_y 110) reads w = 192;
  - Bed__1 (X, rail_y 46) reads w = 64;
  - Bed__2 (Z, rail_y 56) reads w = 84.

  b, c2 and d agree; the formula is 2·(rail_y − 14). The depth is 39 in all three (ratio ≤ 0.61).
- **Open shelves** have no width once `Holes` faces are masked:
  - Table, XPlate and ZPlate: the slab's underside around the nut boss, and the boss's sides;
  - FootBracket: the L.

  Before masking, the slice read 21.82 across the nut bore, a hole: 2·√(12² − 5²) = 21.82. BRepExtrema read 52
  across the cradle groove's mouth, between the two convex edges where a `Holes` face meets the cradle top. A chord
  must not end on an edge of a `Holes` face either.
- **Read with holes included** (`run_pw.py router-holes`), the 14 bodies give 336 "pockets", 311 of them closed: a
  flat-bottomed blind hole or a counterbore each. On those:
  - MakeOffset of the unified floor is refused on 229 with either join when read strictly; every one is a disc
    collapse past the radius (case A), and none is refused at the first t;
  - a3 is refused on all 311;
  - a3l is refused on none;
  - the chord readers give a width on all 311.

  Holes must come from their features, as spec §6 says. It is also the only safe way past case A.
- **Walls:** see §5. Base 0.976 and MotorPlate__0 1.78 are real near-misses; both pass metal's 0.8 warn line.
- **Undercuts:** none on any body, by either method.

## 8. Cost

The recommended readers alone were timed with `timing_recommended.py`; results in `results/timing_router.md` and
`results/timing_fixtures.md`. They are:
- floors with their reachability rays;
- slice cavities;
- chords with holes and the frame masked;
- corners from d1 with the ray filter;
- walls from BRepExtrema;
- undercut rays.

Per body:
- all 14 router bodies take 16.3s in all, and 0.02–5.0s each;
- of that, slice cavities take 8.7s and chords 4.9s;
- the 29 fixtures take 4.6s in all.

The probe is unoptimised. The cost is in open shelves on the big plates: Table 3.8s, ZPlate 5.0s. Their boundaries
are long and full of hole circles, and the slice maps each section edge to its body face through `Common`'s history
in a Python loop. A cold router build is about 90s (the task brief), so this adds about 18% before optimisation.
The obvious savings:
- skip a cavity when no two of its walls face each other;
- sample more coarsely on long boundaries;
- cache one slice per level.

## 9. Limits of this study

- **Not covered:** drafted pocket walls (the width at mid-depth is not the narrowest), curved or freeform floors,
  pockets off the part's six axes.
- **Single slice level.** The chord is read at one level per floor. A pocket that narrows between its floor and the
  next level up is read only at the middle; the floor level was tried and floor fillets defeated it ("What was
  measured").
- **No tolerance study.** The chord reader samples every 0.2mm and fans every 2° at reflex corners. Its accuracy was
  within 0.002mm on arcs: F25 read 15.998 for 16, F17 30.399 for 30.4. No tolerance study was done.
- **Different routers and printed parts were not tried.** Only `examples/router` and the fixtures were read.
- **The orientation findings in §3** are reproduced by the repro script's R cases and by
  `probe_floor_orientation.py`, the latter on aicad-built floors. Why the orientation matters inside
  `BRepOffsetAPI_MakeOffset` was not investigated.

## 10. Recommendation and spec impact

**§8's split trigger does not fire for pocket width.** Keep the lints in R2 as tasks 11 and 12. Spec changes:

- **§6 `cnc-pocket-depth`, the `measures` column.** Replace "the width the floor outline survives an inward offset
  of" with:

  > the narrowest width: the shortest chord across the cavity, normal to its walls at both ends (a reflex corner
  > within its normal cone), read in the section halfway between the floor and the next level facing the setup
  > direction; a cavity open to the stock has a width only where two walls face each other

  Also say:
  - faces made by `Holes` are neither walls nor chord ends, nor are their edges;
  - a dog-bone or a slot end counts at its own diameter.

  **Do not use MakeOffset** (§3).
- **§6 `cnc-inside-corner`.** Read r from the walls' faces: a concave cylinder along the setup direction gives its
  radius; a concave line edge between two walls is sharp. Drop a concave edge when one of its faces, near it, is
  reached along its own normal (a floor edge for another setup). Measured: 26/26 fixtures and 14/14 router bodies.
- **§6 `cnc-thin-wall`.** Read "opposed parallel faces" with BRepExtrema double normals over face pairs, which
  covers cylinders and holes. Do not reuse aicad's planar `thin_walls`: on the router it read 5 of 14 right.
- **§6 `cnc-undercut` and `cnc-setups`.** The ray rule as written works. Add a line that a slot open at both ends
  reads as reachable along it, so a T-slot needs the cutter named by hand, or a reach check.
- **An optional new lint.** An acute material edge (under 45°) is exact from B-rep and found the X motor plate's
  27.4° knife edges. Name it, or record it as not in the lints.
- **Dependencies.** No shapely: the numpy chord on the OCCT section matches it exactly.
- **OCCT catalog.**
  - Widen OCCT-048 with cases A, F, G and H and the orientation dependence.
  - Add two quirks: `MakePrism`'s zero-volume solid, and BRepExtrema reporting parallel faces at their vertices.
  - Raise the aicad-level consequence: `kernel/sections.py` `_core` takes case F's wrong loop silently (area_eff
    966.38 against 421.92). It needs a guard, such as checking that the offset loops lie inside the face and that
    the hole loops survive, or retrying `Reversed()`. This is outside R2.

## Files

Everything below is under `probes/pocket_width/`.

**Builders:**
- `fixtures.py`: the parts and their truth.
- `truth_numeric.py`: the brute-force check of the w_ins values.
- `dump_fixtures.py` and `dump_router_parts.py`: write the bodies as `.brep` with face tags into `fixtures_brep/`
  and `router_parts/`.

**Readers:**
- `lib_pw.py`: loading, floors, slices, the chord reader, rays.
- `methods_pw.py`: every method.
- `run_pw.py`: modes `fixtures`, `router`, `router-pockets`, `router-holes`; writes `results/*.json`.

**Scoring and checks:**
- `score_pw.py`: fixture scoring, into `results/fixtures_score.md`.
- `summary_router.py`: the router summary.
- `fuzz_pw.py`: the random sweep.
- `numpy_only_check.py`: the chord without shapely.
- `locate_walls.py`: where each wall reading lies.
- `feather_edges.py`: acute material edges.
- `timing_recommended.py`: the recommended readers' cost.

**OCCT repros:**
- `repro_makeoffset_refusals.py`, cases A–H and the R (reversed) cases.
- `probe_floor_orientation.py`: OCCT-048 on aicad's own floors, as built and reversed.
- `repro_prism_in_plane.py`.
- `probe_sections_core.py`: the aicad-level case F.
- `probe_makeoffset_overshrink.py`: a rectangle past its inscribed radius is done and empty.

## Checker

An adversarial check of the claims above (2026-10-13). The investigator's text is unchanged.

**Where things are.** The re-runs used a copy of the probes in `probes/pocket_width_checker/orig/`, so the
investigator's results stay untouched; their outputs are in `orig/results_check/`. My own scripts are in
`probes/pocket_width_checker/` and their logs in its `results/`. Every run goes from the worktree:
`cd <worktree> && uv run [--with shapely] python "<probes>/pocket_width_checker/<script>"`.

### What reproduces exactly

- **Fixtures.** `orig/run_pw.py fixtures` then `orig/score_pw.py` give the same counts as §2, §4, §5 and §6, with
  times within 5% (`orig/results_check/fixtures_score_rerun.md`):
  - w_c2 27/27 at 10.2ms and w_b 27/27 at 139.2ms;
  - a1u 20/17, and a3l_arc 25 with 1 refused;
  - r_d1 26/26, wall_i 25, wall_b 27, undercut_r 29.
- **The sweep.** `orig/fuzz_pw.py` gives all 60 rows identical apart from times (`fuzz_rerun.log`).
- **The router.** `orig/run_pw.py router-pockets` then `summary_router.py` give an identical summary. In
  `router-holes.json`, MakeOffset (a1u) is refused on 229 of the 311 closed hole pockets with Arc joins, and on the
  same 229 with Intersection. The table's 230/234 also count the 25 open ones.
- **Timing.** `timing_recommended.py` takes 16.0s on the router (claimed 16.3) and 4.5s on the fixtures (4.6).
- **Without shapely.** `numpy_only_check.py` gives 44 readings with a largest difference of 0.0000.
- **The w_ins truths.** `truth_numeric.py` gives F07 13.016, F09 24.077, F11 11.314 and F28 13.668. I re-derived them
  by hand and got the same:
  - F07: R = 22 − √240;
  - F09: the circle is tangent to x = −20, y = −15 and the island. Its centre is (−7.962, −2.962), and 12.038 + 5 =
    17.038, its distance to (8, 3);
  - F11: 8√2;
  - F28: R = 28 − √448.
- **The OCCT and router probes.** `repro_makeoffset_refusals.py`, `probe_floor_orientation.py`,
  `probe_sections_core.py`, `repro_prism_in_plane.py` and `feather_edges.py router` print the same output.
- **The router's geometry, read from the code:**
  - the trench is 2·(rail_y − RIB_W/2) wide, with RIB_W = 28 (`lib/stage.py`): 192, 64 and 84;
  - Base's taps: the bracket's is at (UP_R + 26, 235 + 12) = (270.7, 247), with UP_R = 150 + 35 + 59.7, and the foot's
    is at FEET (266, 250). They are 5.576 apart. M5 and M6 are modelled at d − P, 4.2 and 5.0 (`hole/make.py`
    `tapped`);
  - X's motor plate is 15 thick (`XStage.mp_t`) with its channel at x_mf − 11.45, so the channel axis is 3.55 from the
    bed side, and acos(3.55/4) = 27.4°.

### New measurements

**1. Eleven adversarial parts** (`adv_fixtures.py` and `adv_run.py`; log `results/adv.log`). None of these shapes is
in the investigator's fixtures or sweep. They run through its own `pockets_of` and `body_record`, unchanged. Truths
are by hand, with the formulas in `adv_fixtures.py`; "dn" is the investigator's double-normal width. Wrong readings
are in bold.

| part | truth: w (dn); r; wall | c2 | b | d1 | wall_b | wall_c |
|---|---|---|---|---|---|---|
| X01, a 30×12 pocket turned 30°, its corner 0.6 from the +y face | 12; 0; 0.6 | 12 | 12 | 0 | **9** | 0.600 |
| X02, two r5 islands 6 apart | 6; 0; 5 | **10.002** | 6 | 0 | 5 | 5 |
| X03, a keyhole | 6; 0; 9 | 6 | 6 | 0 | 9 | 9 |
| X04, a curved slot r8..r14 | 6; 3; 9 | 6 | 6 | 3 | 9 | **5.568** |
| X05, a hexagon 20 across flats | 20; 0; 8.453 | 20 | 20 | 0 | **9** | 8.453 |
| X06, a diamond island | 5; 0; 5 | 5.001 | 5 | 0 | 5 | 5 |
| X07, an island 4 lower than the rim (floors 7 and 11) | 10 and 30; 0; 5 | 10 and 30 | 10 and 30 | 0 | 5 | 5 |
| X08, a Ø4 cross hole at the read level | 16; 0; 2.0 | 16 | 16 | 0 | 2.0 | 2.001 |
| X09, a trapezoid 20 wide narrowing to 6 | dn 30 (w_ins 15.87; a cutter reaching the 6 end ≤ 7.56); 0; 9 | 30 | 30 | 0 | 9 | 9 |
| X10, a sharp triangle | dn none (w_ins 15.855); 0; 8 | none | none | 0 | **9** | 8.000 |
| X11, the triangle with r3 fillets | dn 19.675 (w_ins 15.855); 3; 9 | 19.673 | **none** | 3 | 9 | 9 |

- **Undercuts.** undercut_r flags nothing on any of the 11, which is right. undercut_p flags 3 faces on each of X09
  and X10, which is wrong.
- **Other readers.** wall_i reads X08 as 7, for 2.

**2. Two-island sweeps** (`fuzz_two_islands.py` and `fuzz_two_islands_axis.py`, seed 20261013; logs in `results/`).
These are two round islands in a 100×100 pocket, with radii 1.5–10 and a gap of 1–8.
- **Pairs at random angles:** c2 20/20 and b 20/20.
- **Pairs along x or y,** the common CAD layout: c2 15/16 and b 16/16. Case 4 (r 2.126 and 3.38, gap 6.088) reads
  40.825, a gap from an island to the wall.

**3. Why c2 misses X02** (`diag_adv.py`; `results/diag_adv.log`). The miss depends on its tuning: with the 3° head-on
tolerance and 0.2 step it reads 10.0017; at 5° it reads 6.0064; at step 0.05 it reads 6.0038; at 1° and step 0.02 it
reads 30.000. The cause is computed as follows:
- the circle is sampled in 180 pieces of 2° from a seam on the line of centres, so the nearest ray leaves 1° off that
  line;
- the ray starts 5·sin 1° = 0.087 off the line and meets the far r5 island 0.087 + 6·tan 1° = 0.192 off it;
- that point's normal is asin(0.192/5) = 2.2° off the line, so the chord is 3.2° from head-on, outside the 3°
  tolerance.

**4. Why wall_b misses X01, X05 and X10** (`diag_adv.py`).
- BRepExtrema between the +y face and the corner's walls gives 0.5998, with the walls' support IsVertex: the end of the
  corner's vertical edge.
- `wall_b` calls `chord_pair` with d = None, so `_end_ok` never tests that vertex's edge cone, and the chord is dropped.

**5. The BRepExtrema support, in pure OCP** (`check_extrema_vertex.py`). These pairs report their minimum at vertices
on one side:
- F01-like walls: 4 solutions, IsVertex on both sides;
- walls that overlap only part-way: IsVertex on one, IsOnEdge on the other;
- a small wall facing a big one: IsInFace and IsVertex;
- a box face 0.6 from a parallel plane: 4 solutions, IsVertex and IsInFace.

**6. MakeOffset, rechecked by loop radius and extent, not only area** (`check_makeoffset.py`,
`repro_reversed_offset_wrong.py`, `check_reversed_retry.py`, `check_g_more.py`; logs beside them).
- **A, F, G and H reproduce:**
  - F's Intersection loop runs over x −19.5…5.5, a region cut across the disc;
  - H's true crescent areas are 453.5, 255.9 and 12.6 at t = 2.6, 4 and 7, computed as the r(20 − t) disc less its
    overlap with an r(10 + t) disc 5 away. Arc gives nothing, and Intersection 376, 879 and 959.
- **G covers every all-line hole.** Intersection is also not done on:
  - a hexagonal hole;
  - an L-shaped hole;
  - a 0.5mm square hole;
  - a hexagonal outline with a square hole.

  A D-shaped hole (a line and an arc) is done and right.
- **Reversed faces can be silently wrong:**
  - OCCT-048's r10/r8 annulus, reversed, gives loops r9.5 and r7.5. Those are the R1 log line's 283.529 and 176.715,
    which §3 calls correct. The true hole loop is r8.5, 226.98;
  - a 20 square with a concentric r8 hole (circle axis −z) is right as built (r8.5) and wrong reversed (r7.5), with
    both joins.
- **The existing fallback is right.** `sections._loops_core` gives case F's core as 1169.591, which is 1194.591 − 25.

**7. Walls at tapped holes, at the thread's major diameter** (`tap_walls.py`; `results/tap_walls.log`). Every Holes
cylinder with a coarse tap drill's radius is grown by P/2:
- Base: 0.976 at the drill becomes **0.076** (computed 5.576 − 2.5 − 3.0);
- MotorPlate__0: 1.78 becomes 1.43;
- XPlate and ZPlate: 2.35 becomes 2.0;
- Bed__2: 1.9 becomes 1.5;
- every other body is 1.5 or more.

**8. The corner filter** (`check_corner_filter.py`; `results/check_corner_filter.log`).
- **ZPlate:** 4 false sharp corners without the ray filter and none with it, as §4 says.
- **FootBracket:** d1 reads no corner either way. Its L edge runs along y, and no setup has a ±y floor. The FootBracket
  0 in `router_summary.md` is d2's and c's reading.
- **An open notch** (a 20×10 pocket running out of the +x face): d1 reads its two back corners as 0 without the filter
  and drops them with it, for both +z and +x.

### Verdicts

1. **The spec's offset method fails: confirmed.**
   - Every count reproduces.
   - On the adversarial set, a3l_arc reads w_ins right wherever it is defined. Its failures are round islands,
     concentric loops and all-line holes under Intersection, which still meets the trigger's wording.
   - The spec impact rests on claim 2.
2. **A double-normal chord reader is reliable: corrected.** Neither reader alone is reliable:
   - c2 misses necks between two convex walls: X02 reads 10.002 for 6, and 1 of 16 axis-aligned pairs reads 40.825 for
     6.088. Its result depends on a tuned 3° tolerance;
   - b misses a double normal that is not the face pair's minimum: X11 reads none for 19.675;
   - both read nothing on a sharp triangle and the pocket's length (30) on a trapezoid.

   min(b, c2) was right on all 133 pockets that have facing walls: 27 fixtures, 60 sweep, 36 two-island and 10
   adversarial.
3. **The offset measures the inscribed circle: corrected.**
   - The 7 of 26 and the ratios are right: F12 is +6.7%.
   - "In every one, w_ins is the larger" holds only on these fixtures. On X11, dn 19.675 > w_ins 15.855; on X09, 30 >
     15.87; and X10 has no double normal while w_ins is 15.855 (computed 2·330/41.627).
   - So the double-normal width is not always the more conservative. Where no two walls face each other, it under-warns
     or says nothing.
4. **MakeOffset misbehaves beyond OCCT-048: corrected.**
   - A, F, G and H reproduce, and G holds for all-line holes.
   - But "done and correct" reversed is wrong for R1: r7.5 for r8.5. A Reversed() retry can turn a refusal into silent
     wrong geometry, depending on how the hole's circle runs.
5. **sections.py takes case F's wrong loop: confirmed.**
   - The probe gives 391.793, then 966.382 against 421.924, where 421.924 = 1240.637 − 0.7·1169.591. That is 2.29×.
   - The code confirms the path: `region` sends every closed face that is not round to `_core` (Intersection), and
     falls back only when `_core` returns None.
   - The remedy needs correcting: no Reversed() retry (claim 4). Check `_core`'s loops (one per wire, holes inside the
     outline, areas consistent) and fall back to `_loops_core`, which is already right for F (1169.591).
6. **The corner reader: confirmed, with corrections.**
   - d1 is also right on all 12 adversarial pockets.
   - ZPlate's 4 false corners reproduce. FootBracket's do not: see measurement 8.
   - The filter is lenient by design: it drops an open notch's back corners, assuming the notch is cut from its open
     side. The spec should say that, and cnc-setups should count that side.
7. **thin_walls is unfit, and BRepExtrema reads walls: corrected.**
   - The thin_walls readings reproduce, and `kernel/lint.py` documents that curved walls are not checked.
   - But the recommended BRepExtrema reader misses a wall that ends on an edge: X01 reads 9 for 0.6, a warn-level
     wall; X05 reads 9 for 8.453; and X10 reads 9 for 8. The slice reader gets all three.
   - The cause is a vertex support with d = None. It is fixable by testing every edge at the vertex, but as built it
     is wrong on 3 of 11.
8. **Undercuts by rays: confirmed.** The rays read 29/29, and 0 flags on the 11 adversarial parts. The prism method
   flags X09 and X10 falsely. The MakePrism repro reproduces.
9. **Holes faces must be masked: confirmed.** `router-holes.json` shows:
   - 336 pockets, 311 closed, 229 refused, and a3 refused on 311;
   - 21.817 across the −z shelf of Table, XPlate and ZPlate, which equals 2√(12² − 5²);
   - w_b 52.0 on ZPlate's ±x shelves;
   - other spurious unmasked readings: 1.6, 1.281 and 2.291.
10. **The router's two geometry issues: corrected, because understated.**
    - The geometry is confirmed.
    - The taps are modelled at the tap drill: CNC threads are cosmetic (`hole/make.py`). At the threads' major
      diameters, Base's wall is 0.076mm. That is under the 0.5 feasible line, not a near-miss that passes 0.8.
11. **shapely is not needed: confirmed, with a caveat.** The check still uses shapely to pick the cavity and its probe
    point, and it runs without the Holes mask. A shapely-free reader is plausible but not shown.
12. **The readers cost 16.3s: confirmed.** I measured 16.0s and 4.5s.
    - The 18% uses the brief's quoted ~90s build: 16.3/90 = 18.1%.
    - It leaves out loading and tagging, and b's ~140ms a pocket if min(b, c2) is used.
13. **BRepExtrema reports parallel faces at their vertices: confirmed, and wider.** Partial overlaps and an edge
    parallel to a face also come back on vertices. The face-normal fix covers face pairs but not that edge, which is
    why claim 7's reader misses walls.

### Missed

- **Tapped holes at their drill size.** cnc-thin-wall must grow a tapped hole to its thread's major diameter; the
  HoleSpec carries the thread. Otherwise Base's 0.076mm wall passes. The same holds for hole-to-edge walls.
- **Pockets with no facing walls.** Triangles, trapezoids and tapers have no double normal across them. The spec must
  define their width: for example, fall back to the inscribed circle, or take the largest disc tangent to each wall.
  It must not report nothing, or the pocket's length.
- **Hardening for tasks 11–12:**
  - take min(b, c2), or refine each candidate chord exactly on the two curves, not with a fixed 3° tolerance;
  - test edge and vertex supports in the wall reader;
  - commit X01–X11 and the two-island family as fixtures and Hypothesis fuzz. The investigator's sets have no
    convex–convex neck, no turned walls and no polygon pockets.
- **The OCCT catalog** gains a silent-wrong case: a reversed face's hole loop is offset the wrong way. The pure-OCP
  repro is `repro_reversed_offset_wrong.py`. Drop "retry Reversed()" from every remedy.
- **The research report's own framing.** Line 139 frames the test as "whether the floor outline survives an inward
  offset of r_tool", a tool-fit test; that is where the spec's wording comes from. With `[cnc] cutter=` named, the
  natural check is whether the named cutter clears the cavity. Nobody measured that.
- **The router has no closed pocket.** R2's acceptance exercises only open trenches, so the width logic is tested only
  by fixtures.

**Files:** under `probes/pocket_width_checker/`:
- the adversarial set: `adv_fixtures.py`, `adv_run.py`, `diag_adv.py`;
- the two-island sweeps: `fuzz_two_islands.py`, `fuzz_two_islands_axis.py`;
- MakeOffset: `check_makeoffset.py`, `check_reversed_retry.py`, `check_g_more.py`, `repro_reversed_offset_wrong.py`;
- the other checks: `check_extrema_vertex.py`, `check_corner_filter.py`, `tap_walls.py`;
- `orig/`, the re-run copy.
