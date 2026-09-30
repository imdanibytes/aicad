# Milestone 2b spike: tapered prism, revolve, loft, split and draft histories

**Date:** 2026-09-29  **OCCT/OCP:** `cadquery-ocp-novtk` 8.0.1.0.0  **Verdict:** GO, every builder

The question (spec §10 M2b, the M2b Task 1 brief): does each new operation's OpenCascade history carry aicad's semantic face tags reliably, and can `Draft` taper the split-off foot of a post? The kill criterion was any of:

1. a role of a builder (`start`, `end`, `side[key]`, a split piece, a drafted face) needing geometric matching instead of its builder's history in more than 2 of the (builder × sketch kind × scenario × sweep) cases;
2. a cut through a tapered, revolved or lofted tool not carrying the tool's `side[key]`/`end` tags to its walls and floor through history;
3. a split changing the body's volume (beyond 1e-9 relative) or leaving it other than one valid solid, on both routes;
4. **the post foot:** `DraftAngle` unable to draft the two adjacent below-pieces to a valid solid of the closed-form volume, neither both in one builder nor one face per builder in sequence;
5. item 6's descriptions differing beyond role names.

None holds. **Geometric-matching fallback used: none** (0 cases). The three sweeps (`kernel/sweeps.py`: `tapered_prism`, `revolve`, `loft`) name every face of their solid from the builder's history and raise `feature-failed` if the history leaves a face unnamed, names one twice, or a keyed edge sweeps other than the expected number of faces, as `ops._prism` does. The two face tools (`kernel/faceops.py`: `split_faces`, `draft`) carry the body's tags through `history.propagate`; since fix round 1 (below) each also raises `feature-failed` when the result has a face with no tag although every input face had one, and `draft` refuses a draft that would tilt a face nobody named. No guard fired in any spike test or scenario case, apart from the pinned refusals. The only geometric *classification* is the one the brief prescribes: a split piece is `above` or `below` by the side of the plane its centroid lies on, and a drafted face takes the angle sign of the side its centroid lies on. Neither chooses *which* face a tag goes to.

Two routes differ from the brief's primary route, and one from spec §5.2: the tapered prism is `MakePrism` + `DraftAngle` (not `LocOpe_DPrism`, not the ruled-offset fallback), and the split is `BRepFeat_SplitShape` (route A, not the BOP splitter spec §5.2 names). Both are history routes; the reasons are below. Tasks 2 and 5 update the spec's sentences.

Tests: `tests/kernel/test_m2b_spike.py` (114 tests; each pins one finding below), `tests/kernel/test_scenarios_m2b.py` (1260 cases under the `fuzz` profile, 630 in the normal suite), `tests/kernel/test_derived_roles.py` (every public op of `ops`, `sweeps`, `faceops`).

## 1. Tapered prism

### Routes

| route | history | geometry | verdict |
|---|---|---|---|
| `LocOpe_DPrism(face, h, a)` (spec §5.2) | `FirstShape`/`LastShape` are the caps; `Shapes(edge)` names each side. Complete **only** for narrowing tapers of convex kinds and for slots | `h` runs along the slanted side (the end lies at h·cos a; a depth needs h = depth / cos a). A widening taper rounds every convex corner with a cone generated from the vertex, which no key names (rect 10 faces for 6, hexagon 14 for 8, d_shape 6 for 4), and the sharp frustum's volume is lost (rect −5°: 6445.459, not 6447.649); a reflex corner rounds even when narrowing (L 9 for 8); a tapered circle's side comes back as **3** cones. A cut tool sweeps along −n with h and a both negated ((−h, +a) widens) | fails kinds rect, hexagon, d_shape, polygon, circle |
| ruled `ThruSections(wire, MakeOffset(wire))` (the brief's fallback; `MakeOffset(face, GeomAbs_Intersection).Perform(−depth·tan a, Alt=depth)`) | complete: `MakeOffset.Generated(edge)` maps every sketch edge to one offset edge, in wire order; `GeneratedFace(edge)` names each side; all 5 kinds × turned/tilted × ±5° × cut direction named 100% | sharp corners, exact volumes; but every flat side of a *tapered* section is a `BSplineSurface` (a trapezoid's two lines differ in length; the slot's equal-length flats come back `Plane`), so it would have no plane frame | history GO, geometry unusable for planar sides |
| **`MakePrism` + `DraftAngle`** (chosen) | `ops._prism` names the straight prism (`FirstShape`, `LastShape`, `Generated(edge)`); one `BRepOffsetAPI_DraftAngle` (neutral plane = sketch plane, pull = sweep direction, angle = taper) tilts every side. DraftAngle reports a drafted face as **`Generated`** from it (its `Modified` is empty) and a cap as `Modified` (1 each) | sharp corners, planes stay `Plane`, a circle's side one `Cone`; volumes equal the closed forms to 1e-9 | **GO, every kind** |

### History of the chosen route (5 kinds × 7 sweeps, depth 10)

"named / solid": distinct faces the history named against the solid's face count. Every row: `start` = `FirstShape` (image through DraftAngle `Modified`), `end` = `LastShape` (same), `side[key]` = `Generated` image of the prism side; volume = closed form (Simpson over the inset section's exact area) to 1e-9.

| kind | add +z | turned 30° | tilted (n +x) | +5° | −5° | cut tool (−n, +5°) | cut tool (−n, −5°) |
|---|---|---|---|---|---|---|---|
| rect (`±u`, `±v`: Plane) | 6/6 | 6/6 | 6/6 | 6/6 | 6/6 | 6/6 | 6/6 |
| circle (`side`: 1 Cone) | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 |
| slot (`±v` Plane, `±u` Cone) | 6/6 | 6/6 | 6/6 | 6/6 | 6/6 | 6/6 | 6/6 |
| hexagon (`0`…`5`: Plane) | 8/8 | 8/8 | 8/8 | 8/8 | 8/8 | 8/8 | 8/8 |
| d_shape (`arc` Cone, `flat` Plane) | 4/4 | 4/4 | 4/4 | 4/4 | 4/4 | 4/4 | 4/4 |

Pinned values (tests): rect 30 × 20, depth 10, +5°: `start` n −z at z = 0; `end` n +z at z = 10, area 28.2502 × 18.2502; `side[+u]` normal (0.99619, 0, 0.08716); volume 5572.762; −5°: 6447.649. Circle r = 10, +5°: one conical `side`, end radius 9.12511, volume 2874.754. In a turned or tilted frame (also tilted and turned −40°) each `side[±u]` faces cos 5°·(±u) + sin 5°·n and `side[±v]` likewise, computed from the frame's own vectors.

Per kind × role: `start`, `end`, `side[key]` tagged from history in every case, every kind. Route used: `MakePrism` + `DraftAngle` for all five kinds (no kind needs the fallback).

### Cuts through a tapered tool

A blind 10 × 6 pocket 4 deep, +5° (the tool swept along −n from the box's top, `direction=-1`): the walls carry `side[key]` (`side[+u]` faces (−cos 5°, 0, sin 5°), into the pocket), the floor `end` at z = 6 facing +z with area (10 − 8 tan 5°)(6 − 8 tan 5°), no `start` face; volume removed = the frustum's. A through tool (−5°, widening downward): 4 walls tagged, `end` known with 0 faces, removed volume exact.

## 2. Revolve

`BRepPrimAPI_MakeRevol(sf.face, gp_Ax1(axis point, frame.u | frame.v), angle)`, axis point `frame.point(offset, 0)` for `axis="v"`, `frame.point(0, offset)` for `axis="u"`.

**Finding: `MakeRevol.Generated` is incomplete at 360°.** For an edge perpendicular to the axis (the discs of a cylinder, the annuli of a tube) it returns nothing and `IsDeleted` says True, though the face is in the solid. At 90° it is complete. The sweep underneath, `MakeRevol.Revol().Shape(edge)` (`BRepSweep_Revol`), names every face at every angle; the core reads sides from it. For an edge on the axis the sweep's shape is **null**, and asking a null shape its `ShapeType()` segfaults OCCT: the core asks only `IsNull()`.

| profile (frame n −y, u +x, v +z; axis v) | angle | faces | `Generated(edge)` names | sweep `Revol().Shape(edge)` names | `FirstShape`/`LastShape` in solid | volume (Pappus) |
|---|---|---|---|---|---|---|
| rect on the axis [(0,0),(10,0),(10,20),(0,20)] | 360 | 3 | 1 (the cylinder only) | 3; edge 3 (on axis): null | no, no | 6283.185 |
| rect on the axis | 90 | 5 | 3 + caps: 5 | 3 + caps: 5; edge 3: null | yes, yes | 1570.796 |
| tube [(5,0),(10,0),(10,20),(5,20)] | 360 | 4 | 2 (the cylinders) | 4 | no, no | 4712.389 |
| tube | 90 | 6 | 6 | 6 | yes, yes | 1178.097 |
| triangle touching the axis [(0,0),(10,0),(5,10)] | 360 | 3 (disc + 2 cones; `HasDegenerated`) | 2 | 3 | no, no | 1570.796 |
| triangle | 90 | 5 | 5 | 5 | yes, yes | 392.699 |

The same in the frame turned 30° and in a tilted frame (n −z), every row. Pinned: 360° of the rect on the axis: `side[0]` a disc at z = 0 (n −z), `side[1]` a cylinder r = 10, `side[2]` a disc at z = 20 (n +z), `side[3]` known with no face, no `start`/`end` tag (not even known); 90°: `start` n −y in the plane y = 0 (turning right-handed about +v carries the sketch toward −n, so the solid lies on the sketch's −n side and `start` faces +n), `end` n −x in the plane x = 0 (the sketch plane turned 90°, facing back); the tube's `side[3]` a cylinder r = 5. Axis `"u"` with offset 12 turns a 4 × 4 rect into a ring of volume 16·2π·12, its `side[-v]` a cylinder r = 14.

An on-axis edge's `side[key]` is recorded as *known with no face*, its change attributed to the revolve itself, so `.one()` says "expected 1 face, got 0 (consumed by 'r')". Task 3 should word it for the edge on the axis.

**Cut through a revolved tool:** a 360° ring groove (profile 3..6 × −2..1 about the box's vertical axis through its top): the groove's floor carries `side[0]` (facing +z at z = 8), its outer and inner walls `side[1]` (r = 6) and `side[3]` (r = 3); removed volume π(36 − 9)·2.

## 3. Loft

`BRepOffsetAPI_ThruSections(True, ruled)`; with `keyed=True`, `CheckCompatibility(False)`; `start` = `FirstShape`, `end` = `LastShape`, `side[key]` = `GeneratedFace(edge)` of the key's edge in every section but the last.

| sections | ruled | compat | valid | faces | `GeneratedFace` per section (first … last) | side surfaces | volume |
|---|---|---|---|---|---|---|---|
| rect 40 → rect 20 (z 0 → 30) | both | both | yes | 6 | face, null | **BSplineSurface** | 28000 (prismatoid) |
| rect → rect turned 30° | both | both | yes | 6 | face, null | BSplineSurface | 26928.203 |
| rect → rect turned 150° | both | **off** | yes (`BRepAlgoAPI_Check` passes) | 6 | face, null | BSplineSurface | **13071.797** (keys kept: twisted) |
| rect → rect turned 150° | both | **on** | yes | 6 | face, null | BSplineSurface | 26928.203 (OCCT re-paired the edges) |
| rect → rect → rect (40, 20, 30) | ruled | both | yes | 10 | face, face, null (one per segment) | BSplineSurface | 23500 |
| rect → rect → rect | smooth | both | yes | 6 | face, null, null | BSplineSurface | 19303.223 |
| rect → circle | both | off | **no** | 3 | — | — | — |
| rect → circle | both | on | yes | 7 | `+u` null, circle null | BSplineSurface | 26344.123 |
| circle → circle | both | both | yes | 3 | face, null | Cone | 21991.149 |
| hexagon → hexagon | both | both | yes | 8 | face, null | BSplineSurface | 18186.533 |

Findings:

- **Every loft side is a `BSplineSurface`, ruled or smooth, even a 2-section rect → rect whose sides are planar.** A ruled and a smooth 2-section loft have the same volume. So building every 2-section loft ruled (the brief's contingency) does not give planes. Consequences, pinned by the scenarios: a loft side has no nominal frame (`is_planar` is False, so a placement on it is `not-planar`, and `Draft` refuses it); `Shell` cannot open it (`no-effect` or `feature-failed` by size, 21 of 21 dims); `UnifySameDomain` merges it with a coplanar plane at **some sizes only** (14 of 21 dims). Its tags still resolve correctly in every case. Task 4 should decide whether to rebuild planar B-spline sides as planes (a prototype with `BRepLib_FindSurface(face, OnlyPlane=True)` + `BRepTools_ReShape` found the planes but lost the faces' orientation, so it needs care) or document the limits.
- `GeneratedFace` of each section's edge but the last names one face per segment of a ruled loft; `Generated(edge)` of *any* section's edge returns the whole column (2 faces for 3 sections). The core uses `GeneratedFace` and expects n − 1 faces (ruled) or 1 (smooth) per key.
- `CheckCompatibility(True)` may shift a wire's start and so re-pair the keys (150°: +u is paired with the edge 90° away): confirmed. With the check off, the keyed loft through 150° is twisted but valid; `BRepAlgoAPI_Check` passes it, and it does **not** self-intersect (every horizontal section is a square, the 4 rulings being 90° rotations of each other). Task 4 may want to warn about a large twist; nothing reports it.
- rect → circle needs the compatibility check (without it, an invalid solid); with it, OCCT matches the wires itself and every side face is `Generated` from some section edge: `keyed=False` tags them plain `side` (7 faces, all named).
- Pinned: rect 40 × 40 at z = 0 → rect 20 × 20 at z = 30: volume 28000; `side[+u]` normal (0.94868, 0, 0.31623) (checked by sampling the B-spline); `start` n −z, `end` n +z; turned 30°, `side[+u]` runs from the bottom's `+u` edge to the top's.

**Cut through a lofted tool:** an 8 × 8 → 4 × 4 frustum from the box's top down to z = 6: 4 walls carry `side[key]`, the floor `end` faces +z at z = 6, no `start`; removed volume 4/3·(64 + 16 + 32).

## 4. Split

### Routes

| case | A: `BRepFeat_SplitShape` + `BRepAlgoAPI_Section` edges (`Section.Generated(face)`) | B: `BRepAlgoAPI_Splitter` per face + `BRepTools_ReShape` |
|---|---|---|
| side of a 30 × 20 × 10 box at z = 4 | 1 solid, Δvol 0, 6→7 faces, `Modified(face)` = 2 pieces (80, 120) | 1 solid, Δvol 0; history maps the face to one **compound** of the pieces |
| post 40 × 40 × 1600, `side[+u]` and `side[+v]` at z = 150 | 1 solid, Δvol 4.7e-10 (1.8e-16 rel), 6→8, 2 + 2 pieces (6000, 58000) | same, compound history |
| top pierced by a hole, split across the hole | 1 solid, 7→8, 2 pieces (285.863 each) | result a **COMPOUND**, not a solid |
| L's top, split by x + y = 5 | 1 solid, 2 pieces above (12.5 each), 1 below (275) | — |
| cylinder side at mid-height | 1 solid, 3→4, 2 pieces (628.319 each) | 1 solid |
| plane misses the face | 0 section edges; `Modified` = the face itself | no pieces |
| plane in the face's own plane | 0 section edges; unchanged | **invalid solid, −3500 volume** |

**Chosen: A.** It keeps one valid solid of unchanged volume in every case, and `Modified(face)` returns the pieces themselves, which `propagate` carries directly. B fails kill condition 3 on the coplanar plane, and its history would need unwrapping. Spec §5.2 names `BOPAlgo_Splitter`: Task 5 updates that sentence. The core raises `no-effect` naming the face's ref when the section gives it no edges (the plane misses it or lies in it), or when it yields fewer than 2 pieces.

Findings:

- **One builder = one face at a time**: splitting `side[+u]` and `side[+v]` of the post together, or one then the other, `describe()` alike.
- **Neighbours are reported `Modified`**: SplitShape rebuilds every face whose boundary edge it split (`side[+v]`, sharing the knee vertex, comes back a new face) and reports every other face `Modified` into *itself* (`end`: its image `IsSame` it). `propagate` carries both.
- **The split edge is smooth.** SplitShape gives the edge between two pieces of one face continuity **CN** (the pieces share one `Geom_Plane`). `DraftAngle` spreads a draft across every smooth edge, so drafting a raw below-piece tilts its coplanar upper sibling too (a valid solid of volume 6706005.473, `ConnectedFaces` = both pieces; pinned). `split_faces` therefore marks each edge two pieces of one face share as a crease (`BRep_Builder.Continuity(edge, a, b, GeomAbs_C0)`). Those edges are the split's own new edges, held by no other shape (the input body's edges are untouched: pinned). Removing the crease fails 5 spike tests (mutation check).
- **Tags**: each piece keeps every tag of its source (so `p.side[+u]` resolves to both pieces, cause the split) and gains `split.below` / `split.above` and `split.below[p.side[+u]]` / `split.above[p.side[+u]]`; the body's nominal frames are unchanged. Pinned: the box side's pieces have areas 80 (below) and 120 (above), every vertex of the below piece at z ≤ 4 + 1e-9 and of the above piece at z ≥ 4 − 1e-9 (checked on vertices, while the core classifies by centroid); volume 6000 to 1e-9.

## 5. Draft

`BRepOffsetAPI_DraftAngle(target)`, per face `Add(face, gp_Dir(neutral.n), ±radians(angle), gp_Pln(neutral.ax3()))`.

**Sign convention found:** with pull direction `neutral.n`, a **positive** OCCT angle moves a face on the n side of the neutral plane into the material (more with distance from it), and a **negative** angle a face on the −n side. So the core gives each face the sign of the side its centroid lies on, and a positive `Draft` angle narrows the part away from the neutral plane on either side (spec §3.4).

| case | done | valid | volume vs closed form | drafted face's history | neighbours' history |
|---|---|---|---|---|---|
| box 30 × 20 × 10 `side[+u]`, neutral at its bottom, +2° | yes | yes | 6000 − 20·10²/2·tan 2° exact | `Generated` 1, `Modified` 0 | `start`, `end`, `side[±v]` `Modified` 1; `side[-u]` (not adjacent) kept |
| same, −2° | yes | yes | 6000 + the wedge, exact | same | same |
| neutral at mid-height (crosses the face), +2° | yes | yes | 6000 (tilts about its middle: in above, out below) | same | same |
| **post foot**: both below-pieces, one `DraftAngle`, 2°, neutral the knee | yes | yes, 1 solid | **2529943.200** = 2560000 − (40·150²·tan 2° − 150³·tan² 2°/3), to 1e-9 | `Generated` 1 each | upper pieces `Modified` 1 (still at x, y = 20); `start` `Modified` 1; `end` kept |
| **post foot**, one face per builder in sequence | yes | yes | 2529943.200 | the second piece is `Modified` 1 by the first draft | — |
| post foot without the crease (raw split) | yes | yes | **6706005.473 (wrong)**: the upper pieces tilt too | `ConnectedFaces` = lower + upper | — |
| oblique face: `side[+u]` of a +5° tapered prism, 2°, neutral its start | yes | yes | the side at **2°** (not 5 + 2°): exact | `Generated` 1 | `Modified` |
| face parallel to the neutral plane (the box's `end`) | `AddDone()` False, `Draft_FaceRecomputation` | — | — | — | — |
| box `side[+u]`, neutral at its top, 60° and 70° | yes | yes | 6000 − 20·50·tan a exact (the foot reaches x = −2.32, −12.47) | | |
| same, 75° (the face would pass the −u side) | **not done**, `Draft_EdgeRecomputation`, `ProblematicShape` set; `Shape()` raises | — | — | — | — |

The post foot: floor face spans x, y ∈ [−20, 14.76188] (−20 + 40 − 150·tan 2°); `side[+u]` has 2 faces, the upper still at x = 20, the lower facing (cos 2°, 0, −sin 2°) through the knee line; `taper.faces` has 2 faces. **Kill condition 4 does not hold: both routes give the closed form, given the split's crease.**

Findings for Task 6:

- A drafted face keeps its tags and gains `<draft>.faces`. Its image comes from `Generated` (DraftAngle's `Modified` is empty for it), so the core adds its tags as `propagate`'s `extra`.
- **DraftAngle sets an oblique face's angle from the pull direction** (absolute), it does not add to its tilt: a +5° side drafted 2° ends at 2°. Spec §3.4 should say which it means.
- The core drops the nominal frame of a tag whose every face was drafted (the frame no longer lies on it); a tag with an undrafted face left (the post's `side[+u]`, whose upper piece stays) keeps it. `evaluate._flat_frame` would call a primitive tag without a frame `missing-frame`: Task 6 anchors it at its centroid frame (spec §3.4).
- A curved face is refused by the core (`not-planar`), a face parallel to the neutral plane `feature-failed`, each naming its ref's label; an angle too steep for a neighbour comes back from OCCT not done, and the core says `feature-failed` (the cause is Task 6's).
- A face whose centroid lies on the neutral plane takes the n side's sign.

## 6. `MakeBox` against `MakePrism` for adds

The 40 × 40 × 1600 post built by `ops.extrude` (the `MakeBox` route) and by the prism route (`dataclasses.replace(sf, primitive=None)`): `describe()` (volume, bounds, every face's surface, area, centroid, normal and canonical tags) is **equal** as built, after the split at the knee, and after the post-foot draft (whose volume is the closed form). Both routes already tag with the same canonical roles, so no renaming was needed. Kill condition 5 does not hold.

## 7. A coplanar merge after a split

After the post's split, a `fuse` of a 10 × 10 × 5 boss on its `end`: `fuse`'s `ShapeUpgrade_UnifySameDomain` **merges each pair of split pieces back** into one face (area 40 × 1600; the split is undone). `p.side[+u]`, `split.below[p.side[+u]]` and `split.above[p.side[+u]]` then all name that one face. With `KeepShape(edge)` on each split edge, UnifySameDomain keeps the pieces (2 faces per side, valid). Not a kill condition. Task 5 designs around it: a later `fuse` (and any op that unifies) must `KeepShape` the split's edges, which the body then has to remember (for example, the creases the split marks, or the edges between faces carrying `split.*` tags).

## Reference scenarios (M0 scenarios 1–6)

`tests/kernel/scenarios_m2b.py`, run at the M0 default dims and across 20 dimension sets from `random.Random("m2b-spike")` (`test_scenarios_m2b.py`). A planar role's six scenarios are written once, in its centroid frame, from a description computed in the test (corners, the outward normals across its edges): the area after a fillet is the polygon inset by r·cot(θ/2) per edge, a shell's rim the area outside the polygon inset by t/sin θ; the revolve's start and annulus, whose neighbours are cylinders, have their own closed forms. The curved roles have their own six.

| role | survive a cut | split | delete | merge | fillet | shell | sweep |
|---|---|---|---|---|---|---|---|
| taper `end` (+5°) | pass | pass | pass | pass | pass (95° edges) | pass (rim t/cos 5°) | 126/126 |
| taper `side[+u]` | pass | pass | pass | pass | pass (85°/95°/90.4° edges) | pass | 126/126 |
| taper circle `side` (cone) | pass (cross hole) | pass (ring groove) | pass (trim) | pass (a stacked frustum on the same cone: one face) | pass (both rims; 85° and 95°) | pass (open `end`; `inner[side]` the cone t/cos 5° in) | 126/126 |
| revolve `start` (90°, tube) | pass | pass | pass | pass | pass (contact at sqrt((b − r)² − r²)) | pass | 126/126 |
| revolve `side[0]` (quarter annulus) | pass | pass | pass | pass | pass | pass | 126/126 |
| revolve `side[1]` (quarter cylinder) | pass (radial hole; area to 1e-9) | pass (ring groove) | pass (trim) | pass (stacked: one taller side) | pass (4 edges) | pass (open `end`; `inner[side]` at R − t) | 126/126 |
| loft `end` | pass | pass | pass | pass | pass | pass | 126/126 |
| loft `side[+u]` (B-spline) | pass | pass | pass | pass: merged at 14 of 21 sizes; unmerged, the role keeps its own face | pass | **cannot open** (`no-effect`/`feature-failed`, 21/21) | 126/126 |
| split `below(end)` | pass | pass | pass | pass (both pieces merge into the plate's top; since Task 5, `fuse` keeps the crease and the piece stays its own face) | pass (the source face's outer edges) | **cannot open one piece** (`no-effect`, 21/21) | 126/126 |
| draft `faces` (box side, 3°) | pass | pass | pass | pass | pass (87°/93°/90° edges) | pass | 126/126 |

1260 cases (10 roles × 6 scenarios × 21 dims), **zero silent retargets**. Since fix round 1 the normal suite runs 630 of them: the default dims plus 20 dimension sets for the scale-sensitive roles (the loft's B-spline side, the cone, the cylinder) and 5 for the other seven; the `fuzz` Hypothesis profile runs all 1260. The 1260 all passed before the trim; the two "cannot open" cells are OCCT refusing the shell (an error, pinned), never a wrong shell. A curved face's area is checked with adaptive integration (`BRepGProp.SurfaceProperties_s(face, props, 1e-9)`): the default Gauss rule is good to only about 1e-5 on faces bounded by intersection curves or B-splines.

**Mutation checks** (spike + derived roles + default-dim scenarios, 165 tests): the draft sign flipped fails 13; `above`/`below` swapped fails 8; the split crease removed fails 5; the loft's compatibility check always on fails 1 (the 150° loft); the tapered prism's key → edge map rotated by one fails 12; `propagate` without `Modified` (M0's mutant) fails 65. All restored.

## Guards

`test_split_and_draft_forty_faces_in_time`: a 40-gon prism, all 40 sides split at z = 10 and all 40 below-pieces drafted 2° in one `draft`: 40 pieces, 40 drafted faces, the closed-form volume, in about 0.25s together (bounds 1s each). Every OCCT list is read with `history.shapes_of`.

## Per builder: GO / NO-GO

| builder | route | tagged from history in every case | fallback cases | cut carries the tool's tags | verdict |
|---|---|---|---|---|---|
| tapered prism (Task 2) | `MakePrism` + `DraftAngle` | yes: 5 kinds × 7 sweeps, 3 scenario roles × 126 | 0 | yes (blind and through) | **GO** |
| revolve (Task 3) | `MakeRevol`, sides from `Revol().Shape(edge)` | yes: 3 profiles × 2 angles × 3 frames, axis u with offset, 3 roles × 126 | 0 | yes | **GO** |
| loft (Task 4) | `ThruSections`, `GeneratedFace`, compatibility off when keyed | yes: 10 configurations, 2 roles × 126 | 0 | yes | **GO** (B-spline sides: see §3) |
| split (Task 5) | `BRepFeat_SplitShape` + `Section`, creased | yes: 7 cases, 1 role × 126; volume unchanged to 1e-9, one valid solid | 0 | — | **GO** |
| draft (Tasks 6, 9) | `DraftAngle`, sign by side | yes: 9 cases, 1 role × 126; the post foot in one builder and in sequence | 0 | — | **GO** |

Spec §3.8's `Post` is not blocked.

## OCCT behaviours worth knowing

- `LocOpe_DPrism`'s height is measured along the slanted side, not along n; it rounds corners that move outward and splits a tapered circle's cone in three.
- `BRepOffsetAPI_MakeOffset(face, GeomAbs_Intersection)` keeps one offset edge per spine edge, in order, reported by `Generated(edge)`; `Perform(offset, Alt)` raises the result `Alt` along the face's normal.
- A ruled `ThruSections` between two lines of different lengths is a B-spline, not a plane.
- `DraftAngle` reports a drafted face as `Generated` (never `Modified`), spreads a draft across smooth edges (`ConnectedFaces`), sets an absolute angle from the pull direction, and raises `Draft_FaceRecomputation` at `Add` for a face parallel to the neutral plane.
- `BRepFeat_SplitShape` shares one surface between a face's pieces and makes the edge between them CN; it reports untouched faces as `Modified` into themselves.
- `MakeRevol.Generated` misses (and `IsDeleted` claims deleted) the faces swept by edges perpendicular to the axis at 360°; `Revol().Shape(edge)` has them. A null `TopoDS_Shape`'s `ShapeType()` segfaults.
- `CheckCompatibility(True)` can re-pair a loft's edges; with it off, a rect → circle loft is invalid.
- `BRepGProp`'s default surface integration is good to about 1e-5 on trimmed curved or B-spline faces; pass an epsilon for tighter checks.

## Fix round 1 (review)

- **`draft` spread silently across tangent edges.** `DraftAngle` also tilts every face joined to a drafted one by a smooth edge, and reports it as `Generated` from its face, which `propagate` does not read. The review's probe: the box with its +u|+v edge filleted, then +u, +v and the fillet split at z = 4. Drafting only +u's below piece also tilted the fillet's lower piece and +v's below piece and left them untagged (pinned in `test_draftangle_spreads_across_a_tangent_edge_and_reports_the_face_generated`). **Decision (controller): refuse.** After building, `draft` asks `Generated` of every body face it was not given; if any has an image, it raises `feature-failed`: "drafting <X> also tilts <Y>, joined to it by a smooth edge: draft both, or break the edge". `Modified` is not asked, because every neighbour whose edges move comes back `Modified`, drafted or not. The split's own creases (C0) keep a split piece's coplanar sibling out of this.
- **Completeness guard.** `split_faces` and `draft` now raise `feature-failed` ("the history leaves N face(s) untagged") when, after `propagate`, a result face carries no tag although every input face carried one (`_prism` style). The guard is tested with a lossy `propagate`. Every draft test also asserts that every face is tagged.
- **Same-face siblings (Task 6).** `side[+u]` of the 30 × 20 × 10 box split at z = 3, then drafted about z = 0. The below piece alone is left with a plane that no longer meets its undrafted sibling at the crease, so OCCT builds an invalid solid. Both pieces together OCCT cannot build at all. Both cases are `feature-failed` (pinned), never a wrong solid. But the message only says "draft angle=2deg failed". **Task 6 must give this a clear diagnostic or a rule:** for example, draft the pieces of one source face only about their own crease, or say that a piece's sibling does not follow. *(Done in M2b Task 6: a rule. A drafted face meeting a neighbour in its own plane along an edge off the neutral plane is refused before building, saying the sibling cannot follow, or that two siblings would need one plane to narrow two ways; the post foot's pieces meet theirs at the knee, its neutral plane. A face the neutral plane crosses is refused too, rather than given the centroid's side.)*
- The sweep was trimmed as described above.
