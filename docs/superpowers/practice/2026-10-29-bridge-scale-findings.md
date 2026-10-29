# Truss footbridge: a large welded object at scale

A scale test after the LEGO house. Daniel asked "Can you model a truss bridge? Testing for scale". The LEGO house
tested hundreds of small identical bought parts, which instancing makes cheap. A bridge tests the other kind of
scale: a large object (30m) of many members that are alike but each cut differently, joined by kit joints, and loaded
as a structure. The model is `examples/bridge`, written as steps (lists of children, one kit call per joint).

## The model

- **What**: a 30m welded steel Warren through truss footbridge, 3m deep and 3m wide, a 2.5m timber deck, four
  elastomeric bearings. Its span is a parameter (`-o span=6m` is two panels), so one model gives each scale step.
- **Steelwork** (`Truss`, process `tube`, S355J2H CHS to EN 10210-2): 4 chords 219.1 x 8, 40 diagonals 114.3 x 5
  (the four end ones 139.7 x 6.3), 11 cross girders 139.7 x 8, 10 top struts 114.3 x 5, 19 plan braces 76.1 x 4.
  84 tubes, 160 `weld.cope` joints, 80 vents. The diagonals meet the chords as gap K-joints (20mm between toes, the
  noding eccentricity solved for it, about 31mm, within EN 1993-1-8's 0.25 d0).
- **Deck** (`Deck`, process `timber`, C16): 50 stringers 75 x 225 on the girders, 192 boards 47 x 150 across them,
  960 `framing.nail` joints of 2 nails each.
- **Bearings**: four bought envelopes.
- **Total**: 566 parts, 1,373 checks.
- **Checks** (all pass): every weld joint and vent; `weld.frame_checks` over three cases (EN 1991-2's 4.0kN/m² crowd,
  the steel's and the deck's weight, EN 1990 A2's 1.35 factors): yield (worst 140MPa, a diagonal's end bending at
  its eccentric node), buckling (worst 111kN of 320kN), the crowd's sag (15mm of span/360), the first vertical
  frequency (7.7Hz, over EN 1990 A2.4.3.2's 5Hz); every nailing (EC5); the middle stringer's `framing.span`; the
  steel's mass (8.4t). The checks sized the steel: the first sizes (219.1 x 10 chords, 114.3 x 6.3 diagonals) read
  120MPa and 29% in buckling at 9.9t.

## What was added to aicad

- **Steel S355** (`steel_s355`): density, E, G, f_y 355MPa, f_u 490MPa (EN 1993-1-1 Table 3.1, from memory).
- **EN 10210-2 sizes** in the `tube-stock` lint (`tube_rules.CHS`, `structural_for`): a structural tube now reads as
  a listed size instead of "not a listed size: 4130 chromoly".
- **`weld.frame_checks` grows four readings**, each tested against a hand calculation
  (`tests/kernel/test_weld_frame_bridge.py`):
  - `weld.Weight(factor)` in a case: the tubes' own weight, each stretch's mass halved onto its nodes.
  - `buckling=weld.Buckling(curve, gamma_m1, k)`: each tube in compression against EN 1993-1-1 6.3.1, over the
    length between the points it is held at (its welds and holds; points within one OD are one hold, so a gap
    K-joint's two nodes count once).
  - `deflection=[weld.Deflection(case, at=, along=, limit=)]`.
  - `frequency=[weld.Frequency(case, floor=)]`: Rayleigh's quotient on the case's static shape.
- **The weld joint check, 20x faster on long tubes** (`kernel.welds._gap`): "the branch touches the run" read the
  whole bodies' `BRepExtrema_DistShapeShape`, about 0.85s a joint against a 6.5m chord and growing with its
  length; it now tries the branch's vertices first (a cope's edges end on the run's outside), and measures the
  bodies only when no vertex touches. On the 2-panel bridge the 32 joint checks went from 30.7s to 1.5s; on the
  full bridge, 160 joints take 9s (they would have taken several minutes).

## The scale steps (the cloud box: 4 cores, 15GB; cold cache; beads off)

| span | parts | checks | cold build | peak RSS |
|---|---|---|---|---|
| 6m (2 panels) | 116 | 281 | about 33s | not measured |
| 12m | not counted | 551 | 78s | 377MB |
| 18m | not counted | 827 | 124s | 461MB |
| 30m (the model) | 566 | 1,373 | 3m09s | not measured |
| 45m | not counted | 2,054 | 6m42s | 1,135MB |

The 12m, 18m and 45m builds ran while an exploded render held a core, so they read slow. Time and memory grow about
linearly with the span. At 45m the 3m deep truss fails its frequency check (3.78Hz, under 5Hz): a longer span wants
a deeper truss, which the checks say rather than the model hiding it. Its steel is 12.6t, 279kg a metre, so the
mass check is per metre of span (under 350kg: the two-panel bridge, mostly end posts and portals, reads 300kg).

Where the 30m build's 3m09s goes (`AICAD_TIMING`):

| phase | seconds | what |
|---|---|---|
| `feature.Cut(assembly)` | 94 | 240 kit cuts (160 copes, 80 vents), about 0.39s each, with their guard booleans |
| `lint.parts-overlap` | 42 to 45 | every pair whose boxes meet: a 30m chord's box meets every diagonal, girder and stringer |
| checks | 40 to 48 | 960 nail joints (13s), 160 weld joints (9s), the frame solve, the rest |
| the rest | about 10 | tree, keys, lints |

The render (four views, warm cache) takes 67s.

## Findings

1. **Every kit cut is a real boolean, and nothing shares them.** The LEGO house's 1,129 parts build in 29s because
   14 classes are built once each. A truss's 84 tubes are each cut differently (their copes), so each pays its
   booleans: 0.39s a cope or vent, plus the guards. This is the build's floor at this size (half of it).
2. **Beads are expensive at this size.** A `weld.Bead` costs about 1.2s on these tubes (two minutes over 160
   copes), so the example leaves them off (`BEADS = False`); the weld checks still read each fillet's leg and length.
3. **Whole-body distances on long members do not scale.** Two places measured the distance between whole bodies:
   the weld joint check (fixed here) and the build order's sweeps (`kernel.states._gap`, below). A 30m cylinder's
   extrema against a coped face is slow in OCCT, and both called it once a joint or more.
4. **The build order is the wall: `aicad render --explode` did not finish.** It timed out at 600s on the 30m bridge,
   in the truss's build order: every candidate tube swept along each axis, each step an extrema between coped faces
   and the chords' cylinders, and the greedy plan rescans after each removal. On the 2-panel bridge (116 parts) it
   ran over 23 minutes before it was stopped. The truss is one weldment (`build_order.weldment`), whose real order is a tack order in a jig: it
   could be planned from the weld graph alone, without sweeping a tube that is never slid anywhere. Not done here:
   it changes the bike's and the chair's orders and their exploded views, and wants its own spec.
5. **`parts-overlap` grows with long boxes.** 42s at 566 parts against the LEGO house's 9.8s at 1,129: a long
   member's box meets most others', so the pair count is far above the touching pairs.
6. **The step style held at this size.** 84 tubes and 160 copes are 30 lines of `build()`: lists of tubes and lists of
   copes, named `diagonals[i]`, `girder_ends[i]`. Overrides and checks name list items. Two frictions: a list must
   be built whole before `self.x = [...]` (appending to `self.x` after records nothing, an `unassigned-feature`
   error that does not say so), and a check in a parent can't name a child's list item without a `port` in the
   child (`framing.span` on a deck stringer over truss girders needed three ports).
7. **Assembly params must be quantities.** `panels: int` is refused; `span: Length` rounded to panels works.

## What is missing (against a buildable footbridge)

- The joints' own resistance: EN 1993-1-8 7.4's CHS K-joint checks (chord face failure, punching shear), which govern
  most tubular trusses, and the welds' throats.
- Parapets (a 1.15 to 1.4m infill parapet on each side), the deck's surfacing and drainage, end caps on the open
  chords, galvanising vent and drain holes (the kit's vents are 2mm).
- Chord splices: each chord is one 30.5m length; a real one is spliced to ship.
- Loads: wind, the lateral frequency, a crowd's dynamic response, accidental loads, fatigue.
- Bearings as designed parts: a bearing plate welded under each chord end, the bearing's capacity, the abutments.
- Rolled sections (I, channel, angle) and bolted gussets: needed for a Pratt truss or a road bridge's cross girders.

OCCT IDs 520 to 529: unused (no OpenCascade misbehaviour found; the slowness is extrema on long curved faces, which
works, slowly).
