# Milestone 2a spike: prism and cut histories

**Date:** 2026-09-28  **OCCT/OCP:** `cadquery-ocp-novtk` 8.0.1.0.0  **Verdict:** GO

The question (spec §10 M2a, §8.8): can `BRepPrimAPI_MakePrism`'s own history name an extrude's faces (`start`, `end`, `side[key]`), and can a boolean cut carry a cut tool's `side[key]` and `end` tags onto the pocket's walls and floor, reliably enough to build M2a on? The kill criterion was any of:

1. `start`, `end` or any `side[key]` needing geometric matching instead of `MakePrism` history in more than 2 of the (sketch kind × scenario × sweep) cases;
2. a cut not carrying the tool's `side[key]`/`end` tags to its walls and floor through history;
3. the rect prism's `describe()` differing from the `MakeBox` box's beyond role names.

None holds. **Geometric-matching fallback used: none** (0 cases). `ops._prism` has no fallback at all: it raises `feature-failed` if the history leaves any face of the prism unnamed, names one twice, or a sketch edge sweeps other than exactly one face. It never did, in any test, sweep or fuzz run.

## What each history API returned

`uv run python` probe over 6 sketches × 5 sweeps (the add sweeps are 5mm along +n; the cuts go into a 30 × 20 × 10 box from its top, the tool swept from the sketch plane itself, as `extrude_cut` builds it after "Fix: cut lift" below; with the original 1mm lift every row was the same except that a blind cut's sides came back `Modified`→1 instead of kept). "Generated" is `MakePrism.Generated(edge)` for each keyed edge, faces only; "named / solid" is the number of distinct faces the history named against the solid's face count. The cut columns are `BRepAlgoAPI_Cut`'s view of the tool's faces: `IsDeleted`, `Modified(face)`, or kept unchanged (same `TShape` in the result).

| sketch | sweep | `FirstShape` | `LastShape` | `Generated(edge)` per key | named / solid | cut: start / end / sides |
|---|---|---|---|---|---|---|
| rect | add +z | Plane | Plane | -v, +u, +v, -u: 1 Plane each | 6/6 | — |
| rect | add, frame turned 30° | Plane | Plane | -v, +u, +v, -u: 1 Plane each | 6/6 | — |
| rect | add, tilted frame (n +x) | Plane | Plane | -v, +u, +v, -u: 1 Plane each | 6/6 | — |
| rect | cut blind 4 | Plane | Plane | -v, +u, +v, -u: 1 Plane each | 6/6 | deleted / kept / kept |
| rect | cut through | Plane | Plane | -v, +u, +v, -u: 1 Plane each | 6/6 | deleted / deleted / Modified→1 |
| circle | add +z | Plane | Plane | None: 1 Cylinder | 3/3 | — |
| circle | add, turned 30° | Plane | Plane | None: 1 Cylinder | 3/3 | — |
| circle | add, tilted | Plane | Plane | None: 1 Cylinder | 3/3 | — |
| circle | cut blind 4 | Plane | Plane | None: 1 Cylinder | 3/3 | deleted / kept / kept |
| circle | cut through | Plane | Plane | None: 1 Cylinder | 3/3 | deleted / deleted / Modified→1 |
| slot | add +z | Plane | Plane | ±v: 1 Plane each; ±u: 1 Cylinder each | 6/6 | — |
| slot | add, turned 30° | Plane | Plane | ±v: 1 Plane; ±u: 1 Cylinder | 6/6 | — |
| slot | add, tilted | Plane | Plane | ±v: 1 Plane; ±u: 1 Cylinder | 6/6 | — |
| slot | cut blind 4 | Plane | Plane | ±v: 1 Plane; ±u: 1 Cylinder | 6/6 | deleted / kept / kept |
| slot | cut through | Plane | Plane | ±v: 1 Plane; ±u: 1 Cylinder | 6/6 | deleted / deleted / Modified→1 |
| hexagon (points) | add +z | Plane | Plane | 0…5: 1 Plane each | 8/8 | — |
| hexagon | add, turned 30° | Plane | Plane | 0…5: 1 Plane each | 8/8 | — |
| hexagon | add, tilted | Plane | Plane | 0…5: 1 Plane each | 8/8 | — |
| hexagon | cut blind 4 | Plane | Plane | 0…5: 1 Plane each | 8/8 | deleted / kept / kept |
| hexagon | cut through | Plane | Plane | 0…5: 1 Plane each | 8/8 | deleted / deleted / Modified→1 |
| triangle (points) | add +z | Plane | Plane | 0…2: 1 Plane each | 5/5 | — |
| triangle | add, turned 30° | Plane | Plane | 0…2: 1 Plane each | 5/5 | — |
| triangle | add, tilted | Plane | Plane | 0…2: 1 Plane each | 5/5 | — |
| triangle | cut blind 4 | Plane | Plane | 0…2: 1 Plane each | 5/5 | deleted / kept / kept |
| triangle | cut through | Plane | Plane | 0…2: 1 Plane each | 5/5 | deleted / deleted / Modified→1 |
| d_shape | add +z | Plane | Plane | arc: 1 Cylinder; flat: 1 Plane | 4/4 | — |
| d_shape | add, turned 30° | Plane | Plane | arc: 1 Cylinder; flat: 1 Plane | 4/4 | — |
| d_shape | add, tilted | Plane | Plane | arc: 1 Cylinder; flat: 1 Plane | 4/4 | — |
| d_shape | cut blind 4 | Plane | Plane | arc: 1 Cylinder; flat: 1 Plane | 4/4 | deleted / kept / kept |
| d_shape | cut through | Plane | Plane | arc: 1 Cylinder; flat: 1 Plane | 4/4 | deleted / deleted / Modified→1 |

So, per sketch kind × role, tagged from history in every sweep case:

| sketch | `start` | `end` | `side[key]` | cut walls (`side[key]`) | cut floor (`end`, blind) | cut `start` |
|---|---|---|---|---|---|---|
| rect | yes | yes | yes (`±u`, `±v`) | yes (blind: kept; through: Modified) | yes (kept) | deleted, never known; the ceiling under an overhang only |
| circle | yes | yes | yes (`side`, no key) | yes | yes | deleted |
| slot | yes | yes | yes (arcs `±u`, flats `±v`) | yes | yes | deleted |
| polygon | yes | yes | yes (`0`…`k-1`) | yes | yes | deleted |
| d_shape | yes | yes | yes (`arc`, `flat`) | yes | yes | deleted |

A through cut's `end` is deleted by the cut: the tag is known (the cut recorded it losing its face) and resolves to 0 faces, as a through `Holes`' `bottom` does.

## Reference scenarios (M0 scenarios 1–6 on extrude faces)

`tests/kernel/scenarios_m2.py`, run at the M0 default dims and across 20 dimension sets from `random.Random("m2a-prism")` (`test_scenarios_m2.py`). A planar role's six scenarios are written once in the role's nominal frame (tools placed along its u, v, n), so the same code covers `end` (n +z) and `side[+u]` (n +x); each asserts the resolution *and* the plane, normal and area (a circle's: radius, axis).

| role | survive a cut | split | delete | merge | fillet | shell | sweep |
|---|---|---|---|---|---|---|---|
| rect `end` | pass | pass | pass | pass (flush) | pass | pass | 120/120 |
| rect `side[+u]` | pass | pass | pass | pass (flush along its u) | pass | pass | 120/120 |
| circle `start` | pass | pass | pass | pass (overlapping discs) | pass | pass | 120/120 |
| circle `end` | pass | pass | pass | pass | pass | pass | 120/120 |
| circle `side` (curved) | pass (cross hole) | pass (ring groove) | pass (tube trim; the bore is the new side) | pass (stacked: one taller side) | pass (both rims) | pass (open at `end`; `inner[side]` at R − t) | 120/120 |

630 cases (5 roles × 6 scenarios × 21 dims), zero silent retargets. The circle `side` shell scenario opens `end` and follows the side, since opening the curved side itself would leave two loose discs.

**Mutation checks** (default dims, spike + scenarios): rotating the sketch's key → edge map by one edge fails 21 of 57; dropping `Modified` from `history.propagate` (M0's mutant) fails 31 of 57. Both restored.

## MakePrism rect vs MakeBox box

`describe()` of a rect 30 × 20 prism 10 deep and of the 30 × 20 × 10 box at the same place, with the box's roles renamed (`top`→`end`, `bottom`→`start`, `right`→`side[+u]`, `left`→`side[-u]`, `back`→`side[+v]`, `front`→`side[-v]`, and a fillet's pair source re-sorted, since `between` orders by the new strings), are **equal**: volume, bounds, and every face's surface type, area, centroid, normal and tags, to 1e-6. The same holds after each M0 scenario: a hole, a slot across `end`, a flush merge, a delete, a fillet on `end`'s edges, and a shell open at `end` (`test_rect_prism_describes_as_the_box`). The unmapped descriptions differ (the check is not vacuous). The sides of a line edge are `Plane`s, as `MakeBox`'s are; the nominal frames match spec §5.2's M2 table.

## Cuts, frames and fused hole tools

- A blind rect 10 × 6 pocket 4 deep in the 30 × 20 × 10 box: walls `side[±u]`, `side[±v]` face into the pocket (`side[+u]` n −x at x=5); the floor `end` is at z=6, n +z, nominal frame origin (0, 0, 6), u +x, v +y; no `start` tag; volume 6000 − 240.
- A through cut: 4 tagged walls; `end` known with 0 faces.
- The floor's nominal frame is unchanged by a second pocket elsewhere on the top, and by a pocket in the floor itself.
- **Overlapping holes** in one `holes()` call (r=3 at (0, 0) and (4, 0)) now give one valid solid with every wall face tagged `wall`, volume = box − union of the cylinders (1e-6 relative); blind ones share a tagged `bottom`. `ops.holes` fuses its tools pairwise (`BRepAlgoAPI_Fuse` + `propagate`) before its one cut; separate holes are unchanged.

## Fuzzing

`test_fuzz_ops.py`'s op pool gained `prism` (an add extrude of a random rect / circle / slot / hexagon on a random planar face, fused) and `pocket` (a blind or through `extrude_cut` of the same), with three new invariants (`tests/kernel/invariants.py`): each planar `side[k]` lies in the plane its sketch edge sweeps; `start`/`end` lie on the sketch planes and face −n/+n; no cut tool `start` survives.

- Normal profile (25 examples): pass.
- `fuzz` profile, 1000 examples each, seeds 1 and 2: pass (after the finding below).
- A prism/pocket-heavy pool (2 in 8 ops each, up to 6 steps), 1500 examples each, seeds 7 and 8: pass (3000 programs).

**Finding — `pocket_under_a_boss_keeps_tool_start`** (fuzz, seed 1, minimised to 3 steps): a pocket whose sketch reaches under a 2mm boss standing on the same face. The cut tool then started 1mm *above* the sketch plane (as `holes`' did), so it also removed the boss's bottom 1mm, and the tool's `start` survived 1mm up inside the boss. History reported this faithfully (not a tracking failure, no fallback), but it was a modelling bug, in `Holes` too. Fixed in this task: see below.

## OCCT behaviours worth knowing

- `BRepBuilderAPI_MakeWire` **copies every edge after the first** as it joins it (`Edge()` is not `IsSame` the input). `sketch_face` maps each key to `MakeWire.Edge()` right after adding it; the face then holds exactly those edges.
- `MakePrism.Generated(edge)` returns the side face in an orientation that can be the **reverse** of its orientation in the solid (every rect side came back with its normal inward). Tags use `FaceKey` (orientation-free), but frames must be computed from the solid's own face: `extrude` takes them from `faces_of(shape)`.
- `FirstShape()` is the swept face itself; in the solid it faces −n (`start`), and `LastShape()` +n (`end`).
- In a cut, a through tool's side faces come back `Modified` (trimmed where they stick out of the body); a blind tool, which now lies wholly inside the body, keeps its sides and floor **unchanged** (same `TShape`), which `propagate` handles through "images or the face itself". The tool's `start` is `IsDeleted` (unless material stands over the opening: then the covered part is the ceiling), and so is a through tool's `end`. (With the original 1mm lift, blind sides were `Modified` too.)
- A cut tool's `start` would otherwise stay *known* (the cut records it losing its face); `extrude_cut` removes it from the body's history when it has no face, so a cut's `start` is never produced where nothing stands over the opening (spec §3.4).

## Fix: cut lift

Cut tools (`extrude_cut` and `holes`) now sweep from the sketch plane itself: the tool is the sketch face swept `depth` along −n (through: the bounds diagonal + 2), with no 1mm lift. A cut therefore only ever removes material below its face's plane, and material standing on the face (a boss over part of a pocket or a hole) keeps its full volume.

- **Coplanar start.** The tool's `start` now lies exactly on the face it cuts. OCCT handles this cleanly with no special case: for all five sketch kinds, blind and through, the cut gives one valid solid, the exact volume, the face opened by exactly the sketch's area (no zero-thickness skin), and a deleted `start` (`test_a_cut_tool_flush_with_the_face_leaves_no_skin`). No offset below the plane was needed.
- **History without the lift** (the probe above, re-run from the sketch plane): `start` deleted in every case; a through cut's `end` deleted and its sides `Modified`→1; in a blind cut the sides now come back *unchanged* (the tool no longer sticks out of the body, so its walls are not trimmed) and the floor unchanged, both carried by `propagate`'s "images or the face itself".
- **An overhang keeps part of `start`.** Where material stands over the opening, that part of the opening is a real face of the body: the boss's underside over the pocket. History names it the tool's `start`; it lies on the sketch plane facing −n (`test_pocket_under_a_boss_leaves_the_boss_whole`: 2 × 4mm of the 4 × 4mm opening). The fuzz invariant `assert_no_tool_start` is unconditional again in this form: a `start` face exists only under material standing on the opening, and then only on the sketch plane facing −n; with nothing over the opening, `start` is not even known. **Decision (M2, 2026-09-28):** the ceiling keeps the name `start`; `start` is registered in `DERIVED_ROLES["extrude_cut"]`, and the ceiling gets a nominal frame, the sketch frame flipped (on the sketch plane, facing −n), so a feature placed on it takes no `missing-frame` (`test_an_overhang_ceiling_has_a_nominal_frame_and_takes_a_placement`). Spec §3.4 and §5.2 say so.
- **Unchanged elsewhere.** The fingerprints (`describe()`: every face's surface, area, centroid, normal and tags) of every example part, `wall_bracket`, the enclosure (`Enclosure`, `Case`, `Lid`, `Pcb`) and `Bookshelf`, are byte-identical before and after.
- **Fuzz after the fix:** the `fuzz` profile (seed 1, 1000 examples) and the prism/pocket-heavy pool (seed 7, 1500 examples) pass with the unconditional invariant.

## Fix round 1 (review)

- **Hole tools fuse per overlapping group.** Pairwise fusing made `holes()` quadratic (45 holes: 0.15s on master, 7.5s). Tools are now grouped by overlapping bounding boxes (connected components); each group of several tools is fused with one multi-argument `BRepAlgoAPI_Fuse` and one `propagate`, and the groups (a lone tool as it is) are cut from one compound, as on master. The reviewer's probe: 45 holes 0.14s through, 0.24s blind, same volumes; a guard test holds 45 holes under 1s. Example and practice-part `describe()` output is byte-identical to master.
- **A hole's ceiling is tagged.** The hole tool's disc on the drilled plane is now `holes.start`, registered in `DERIVED_ROLES["holes"]`; like a cut's, it has a face only under an overhang (then with the drilling frame flipped as its nominal frame) and is otherwise never produced. Spec §3.4 says so for `Holes` too.
