# Organic shapes: status and findings

Daniel's ask (2026-10-28): "test you being able to make less rectangular and square things with it... everything you make is so jagged and boxy", then "model based on parametrics, procedurally, like loft between many curves, and mesh and other ways", and "what is the easiest for a LLM to do... maybe we do something with FFTs as well that can be represented in math to generate shapes?"

The objects were picked, not asked for. Each one's whole form is smooth, with no box under a fillet, and each is a different way of saying a shape in numbers:

- **A fluted vase.** One radius formula r(θ, s), a Fourier series in the angle whose terms change up the height.
- **A boat propeller.** Three skins through NACA airfoil rings, each ring computed from the airfoil's formula.
- **A game controller's shell.** An implicit blend of an ellipsoid and two capsules, hollow and split into a top and a bottom.

All three are in `examples/organic` (process `sls`, PA12). Renders are in `/mnt/project-files/renders/organic/`.

| object | build (cloud box) | what it shows |
|---|---|---|
| `vase.py` | about 9s | `Skin.radial`, 37 rings of 128 points, hollow 2.5mm and open at the top (`wall=`, `open="end"`) |
| `propeller.py` | about 12s | three `Skin`s through 48-point airfoil rings closing to a tip, fused to a `Skin.radial` hub, with a bore cut |
| `controller.py` | top 15s, bottom 7s | `Skin.blob`, hollow 2mm, cut at z 0, the sticks' holes; `no_interference(top, bottom)` |

## The diagnosis: "jagged" was mostly the renderer

The models were smooth, but the pictures were not. Three things in `kernel/render.py` made them look faceted:

1. **No anti-aliasing.** Every silhouette and edge was a one-pixel staircase.
2. **A coarse mesh.** A curved face's chord error was a fixed fraction of the scene, coarse enough for a router but visible on a 60mm part.
3. **Fillet boundaries drawn as hard lines.** Each tangent edge between a fillet and its faces was drawn as dark as a corner, so every fillet looked like a crease. `smooth_edges` used an angle of 1e-9: only exactly tangent edges counted.

The fix:

- 2x supersampling: rasterise at twice the size and average down.
- The chord tolerance is 1e-3 of the scene's diagonal.
- Tangent edges (within 2°) are drawn faint and thin.

The mouse renders before and after are in the renders folder.

**Cost.** The router's default render went from 8.3s to 14.5s on the cloud box (1.7x). The budget's `router.render_s` is 3.71s on theaiserver, and it fails at 2x. That should still pass, but the margin is small. Re-recording the budget needs a run on theaiserver, which waits on Daniel's say-so (the standing rule: no new jobs there without asking).

## What aicad gained

- **`Skin(rings, *, wall=None, open=None, cut=False)`: a loft through many 3D curves.**
  - A ring is a list of points or a closed `Spine.spline`, in any plane or none. The first or last ring may be one point, a tip: the skin closes there.
  - Its roles are `side`, and `start`/`end` where an end is capped.
  - It is one smooth B-spline solid. It fillets, shells, cuts and is cut like any body.
- **Formula constructors**, the "easy for an LLM" path. A shape is a function and a few numbers, sampled at declaration so the cache keys stay plain data:
  - `Skin.radial(r(t, s), height)`: a body of revolution whose radius varies round as well as up. A Fourier term in t is a flute or a lobe, and a phase that grows with s is a twist.
  - `Skin.surface(point(u, v))`: any closed tube written as a parametric surface.
  - `Sketch.polar(r(t))` and `Sketch.fourier(r0, cos={n: a}, sin={n: b})`: closed outlines from a radius formula, for any Extrude, Revolve or Loft.
- **Implicit blends, `Skin.blob([Skin.ball, Skin.capsule, Skin.ellipsoid], smooth=k, axis=)`.**
  - The field is a signed distance, joined by a polynomial smooth-min, so two parts flow together with a neck instead of a crease.
  - It is sliced across an axis into star-shaped rings and skinned. A slice in two pieces, or one that is not star-shaped, is refused with the slice named.
  - This is the "mesh and other ways" route kept inside B-rep. The result is a real solid, not a triangle soup.
- **Hollow skins, `wall=` and `open=`.**
  - The inner rings are the outer ones moved in along the surface normal (`core/inset.py`). The kernel sews the outer skin, the inner skin and a flat `rim` at an open end into one solid, with no boolean and no offset. The new roles are `inner` and `rim`.
  - A tip moves in along its neighbour's plane normal.
  - An open end's inner ring slides along the skin into the cap's plane. Projecting it straight down thinned a flaring rim to 2.27mm of 2.5.
  - Inner rings that would cross an open end's plane, or sit behind a capped end's inner cap, are dropped. The vase's inner wall had poked 0.4mm past its rim before that.
- **Faster freeform booleans, from shared ring parameters (OCCT-350).**
  - Every ring of a skin is now interpolated at the same averaged chord-length parameters.
  - Before, each ring had its own knots, and ThruSections took the union of them all: 33 rings of 48 points made a surface of 1331 poles round.
  - The propeller went from 164s to 12s.
  - Two holes through the hollow controller went from 80s to 14s. A box cut across it had given an invalid solid, and now works.
  - A raw `MakeThickSolidByJoin` of a vase-sized skin went from past ten minutes to 0.7s.
- **A lighter boolean guard for curved tools.** A `Skin` never fills its box, so `_note_tool` skips its box-volume integral (`curved=True`). That took the vase's evaluate from 64s to 8s.
- **Tests and docs:**
  - `tests/core/test_skin.py` (29 tests) and `tests/core/test_fuzz_skin.py` (Hypothesis, `ci` and `fuzz` profiles). The fuzz tests check that a random Fourier `Skin.radial` holds its exact volume integral, that the inset keeps its wall along the normals, that a ball's blob rings lie on its sphere, and that the blend never rises above either part.
  - `tests/test_organic.py` (slow): sizes, the vase's wall, the split.
  - `tests/occt/test_occt_350.py`, the feature reference and the features guide.

## Where aicad still falls short (findings)

1. **No curve networks.** A `Skin` runs through rings in one direction. A surface fitted to curves in two directions (a Gordon or Coons surface, like a car body from its sections and its feature lines) is not there. `BRepFill_Filling` or `GeomFill_Gordon` would be the way in.
2. **Blobs must slice star-shaped.** A U-shaped or branching slice is refused. The controller had to be sliced across x, so its grips' ends close to tips, and its shoulders show a slight ripple where the slices change fastest. A true implicit-to-B-rep path (marching cubes, then a surface fit) would lift both limits, at a cost.
3. **`Loft` through `Sketch.spline` sections still has the knot blow-up.** `sweeps.loft` interpolates each section at its own parameters. The mouse's and the drill's shells probably pay for it, and sharing their parameters is a quick carry-over. The same goes for `Sweep(sections=)`.
4. **`Shell` cannot hollow a capped skin.** OCCT's join offset fails, and aicad's smooth fallback needs the cap's edge rounded first (OCCT-160). `wall=` is the working route. `Shell` on a skin no longer hangs, though: it fails at once.
5. **`min_wall` and the `thin-wall` lint read only opposite flat faces.** A skin's curved wall is unchecked. The tests measure it with `BRepExtrema`. A wall check by rays along the normals, as `fluid.walls` does, would cover freeform parts.
6. **The boolean guard is still the slow part of a freeform build.** It integrates the tool and two boolean results at 1e-7 accuracy, and that is half of the propeller's 12s. A coarser mode for curved tools would halve it again.
7. **OCCT's default volume is far off on skins** (OCCT-029, known): 8.7% low on a fluted column. Every number a user reads already goes through the exact integral.
8. **No continuity check across a skin's own rings.** The side is one face, C2 inside by construction, so `continuity()` has nothing to read. A rim's edge is sharp by design.

## Cost

Tool calls, wall time and tokens for this thread are not broken out yet. The thread ran about four hours on the 4-CPU cloud box. Most of the wall time went into OCCT's slow booleans on freeform tools, until OCCT-350 was found.

## OCCT issues

- **OCCT-350:** `ThruSections` makes its sections compatible by taking every section's knots. Handled for `Skin`; `Loft` is a carry-over.
- The block 351-359 is unused.
