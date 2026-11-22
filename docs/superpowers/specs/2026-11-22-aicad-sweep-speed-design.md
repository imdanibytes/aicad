# Sweep speed: a mesh tier and relative-motion bounds (GitHub #29)

**Date:** 2026-11-22. **Status:** landed. **OCCT IDs:** 750-759, none used.

## 1. The problem

A joint-range sweep (`mech.turns_ok` over a `mech.Swing` or a `mech.Linkage`) took minutes to hours on a real
mechanism: the robot arm's J1 swing 184s (and ended in a false "the belt cannot be routed"), its J2 and J3 four to six
minutes, the car engine's 720deg crank sweep an estimated two and a half hours. Profiled, three things cost it all:

1. **Every reading was OCCT's exact extrema**, 0.1s to 16s each. The arm's 540 exact readings were 176s of its 184s;
   its 1,932 box tests cost nothing and proved little.
2. **The walk's bound moved every point at the mechanism's fastest.** A rod's eye runs 1.5mm round its pin and only
   turns about it, but was bisected against a bound of the linkage's 62mm reach: 3,060 probes for one pair.
3. **Belts were re-solved and re-measured at every pose**, also against the parts that turn with them, where nothing
   changes.

## 2. What changed

Three tiers now stand between a pair and OCCT, each proving what the one before could not, in
`kernel/measure/triangles.py`, `kernel/measure/swept.py` and `kernel/measure/sweep.py`:

- **Boxes** (as before): a pair whose moved boxes stay past `SWEEP_MARGIN` is never measured.
- **The mesh tier** (`triangles`): each unit is triangulated once (0.02mm chord, on a copy: the model's shapes carry no
  triangles of ours) into a tree of spheres read at any pose. `triangles.apart` gives a lower bound on a pair's distance,
  the triangles' distance less a slack for each mesh; past `clear`, OCCT is not asked. Long strips and wide flat
  triangles are halved (`_squarer`) so a sphere never holds half a part.
- **The pair's own relative motion** (`swept`): the pair is seen from one of its units (`Relative`), and its poses
  read as fixed, a turn about one axis, a slide along one line, or free.
  - *A turn or a slide keeps something.* A turn keeps each point's distance from the axis and place along it; a
    slide its place across the line. Two shapes apart in what the motion keeps are apart at every pose
    (`Kept`): a journal in its bearing, a carriage over its rail, proved for the whole sweep at once, whatever
    else carries them both.
  - *A free motion sweeps a volume.* The unit with fewer triangles is swept through the other on a grid
    (`_swept_open`), its own poses first, then finer where it came near: a rod that passes nowhere near a bolt is
    proved clear from a handful of spheres.
  - *What is left open* (a key that does meet a lug) is walked interval by interval with each triangle's own path
    bound (`apart_over`: conservative advancement), not the mechanism's fastest point.
- **OCCT's extrema** read what is left: the steps of a pair that may be the sweep's closest, and a pair that the
  tiers cannot prove.

Round these:

- **Readings are kept by relative pose** (`sweep._reading`, `_apart`, and an interval's proof): a rigid move of both
  units changes no distance, so a pair carried alike is read once for the whole sweep, and a crank's second
  revolution costs nothing.
- **A step's reading is deferred** when the meshes prove the pair past the margin (`_far`, `_settle`): it is measured
  only if it may be the sweep's closest reading, so the check's message and its `measured` are what they were.
- **A belt carried whole** by a turning body (all its holders moved alike, `_Bands.carried`) is the as-built band
  moved, not solved again: quicker, and the end of the false routing failure at a turned pose.

Daniel's asks, as they landed: tiered checks (boxes, then meshes, then exact; convex hulls were left out, as a shaft
in its bore always overlaps by hull), and knowing which parts can never meet (the envelopes and the swept volume).

## 3. What it rests on

Three places take a margin instead of a proof; each is stated where it is used and fuzzed against OCCT:

- a mesh's distance is trusted to `SLACK` (0.1mm, five times the chord error asked: OCCT samples a surface's
  deviation, it does not bound it);
- a pair's motion class and its path between two poses are read from sampled poses (16 a step, more where a free
  motion is swept), a path taken as its chords 1.25 times over, as `mech.Linkage.rates` reads a link's rate;
- a pair proved apart by its triangles is checked not to have one unit inside the other (`_Unit.holds`), as the
  exact reading is.

`kernel.units._FRESH` (the test hook) bypasses all of it.

## 4. Tests

`tests/kernel/test_mesh_tier.py` (triangle distances, the walk against every pair, bounds against OCCT, units with
no mesh), `tests/kernel/test_swept.py` (motion classes, a journal in its bearing, a key and a lug, a carriage and
its stop, free motions near and far), `tests/kernel/test_fuzz_mesh_tier.py` and
`tests/mech/test_fuzz_sweep_mesh_tier.py` (`ci` and `fuzz` profiles): the mesh bound is never past OCCT's distance;
a pair proved apart over an interval is apart at every pose read in it; a swing's `turns` says word for word what it
says with every speed-up bypassed. The fuzz found one bug on the way (a point on a degenerate triangle's line read as
its end's distance), fixed with its case in the unit tests.

## Outcome

Measured on the 4-CPU cloud box:

| sweep | before | after |
| --- | --- | --- |
| the robot arm's J1 swing, 300deg, belts on the turning body | 184s, then a false belt-routing failure | 20s, a real result |
| the car engine's cycle, 720deg, 3,876 pairs (bottom end) | not finished in 28 minutes; 2.5 hours estimated | 5m57s, passing |
| the router's cold build, every check | 236s | 259s, its goldens word for word the same |

The first merge (2ab71c2) made the router's cold build 1,466s: two plates a millimetre apart over their whole faces
cost the mesh tier seconds of spheres that prove nothing, where OCCT reads their few analytic faces in a
millisecond. The meshes' walk now has a budget (`triangles.WALK`; `swept.CROSSING` for an envelope's second pass): a
pair that outruns it is read by OCCT, and is not asked again in that sweep. That made the engine quicker too (its
crankshaft against the casting was 14s a pose on the meshes). The router's 23s are its meshes built and walks that
come to nothing within budget.

In the engine's run the tiers prove every pair between the steps; OCCT is asked 364 times (125s). What is left of
its six minutes: those readings, the envelopes of 141 pairs (102s) and the swept volumes of 54 free pairs (81s).

Carry-overs: a tighter tree than spheres (boxes in the pair's own frame) would let the meshes read close-running
plates and drop the budget; whether a mesh is worth building is still decided by a face count (`WORTH`);
multi-joint sweeps (#30) still sample the joints not being swept; a drag chain and a cable that bends are still
re-solved at every pose on the old path; a roller chain drive is not modelled (a feature, Daniel 2026-11-22); the
mesh tier is single-threaded numpy; `Spin` and `Slide` sweeps go through the same tiers but were not re-measured
here.
