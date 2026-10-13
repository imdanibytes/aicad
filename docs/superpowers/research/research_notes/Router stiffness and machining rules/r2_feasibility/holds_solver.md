# R2 feasibility: today's `holds()` on the router, and where the spring element plugs in

Scratch work for R2 spec §8 task 1 ("measure first"), topic: the E1 frame solver behind `holds()` on
`examples/router`. Done 2026-10-13 on a detached worktree of master at `09de6b39`
(`/Users/danibytes/workspace/aicad/.claude/worktrees/r2-feas`), read-only: nothing under `src/`, `tests/` or
`examples/` was changed. The scripts and their raw outputs are in `r2_feasibility/probes/holds_solver/` (paths below
are relative to it); each is run as `cd <worktree> && uv run python <script> ...` (the harness loads the Router class
from the worktree, builds it with `checks=False` and runs only the probe's declarations, so no file in the example
changes). Machine: 16 cores, numpy on Accelerate; timings were taken with one or two other probes running, so read
them as ±30%.

Every number says where it came from: **measured** (script and output file), **computed** (formula), or **quoted**
(source).

## The answers in brief

1. **The vacuous X is confirmed, but the spec's explanation of it is wrong.** On the spec's path
   `holds(x.bed, left, x.mplate, base)` the X case is a mechanism because the gantry stands on the base on one-way
   contacts only: the foot brackets, the only screws between the uprights and the base, are off the path. Nothing
   slides along the X rails, because the rails, carriages and screw are not on the path at all. `_readings` then
   grounds the free part, `x.bed`, at its off-path neighbours (`spares`): the two rails' screw groups, the BK10, the
   BF10 and the drag chain, all fixed in six dofs. The tip load lands on those same rail screw groups, so it goes
   straight to ground: 6e-32mm, printed "0mm to 0mm". The verdict is a **pass**.
2. **Y's 0.00194mm (both bounds) reproduces exactly.** It is also helped to ground: the right upright is held at its
   brackets and its motor.
3. **`carry()` drops the load's moment.** It moves the tip load onto path parts rigidly through every part off the
   path. When it reaches the path through several equal-length routes (two rails into `x.bed`; the cradle and two caps
   from the spindle), it splits the force equally at each link's entry and keeps only the Load's own moment, not the
   force's moment about the new points. That loses 4.3–5.9 N·m of the cut's 30N × 143.5mm lever. This is a second
   reason the numbers are tiny, independent of the mechanism.
4. **On the tip's own loop (33 parts, every one on it that has stiffness data), X and Z are mechanisms** for the reason
   the spec gives, now located. The ball nut's link to its screw is a "touch" that holds only across the screw
   (dofs 1, 2), and each carriage on its rail is 12 one-way contact patches with nothing along the rail. So the X
   stage (with all of Z) slides along X, and Z's plate slides along Z. Fᵀ·mode is −29.2 N for the X load on the X
   slide and −23.6 N for the Z load on the Z slide; the Y load drives neither, so Y solves (3.6µm). The other two free
   motions are the screws spinning.
   - `holds`' own verdict for X fails (`structure-unsolved`), but it names a motion that is noise: "x.rails[0] is
     free to turn about z (a line through (-537mm, 76mm, 542mm))". The noise comes from the spares' ground nodes,
     which are tied to nothing. Holding them gives the clean X slide (Q1).
5. **Time.** The router's cold build (108.7s measured) is 5.9s of geometry and 102.4s of checks: `reach` 61.2s (OCCT
   booleans of tilted tool cylinders) and `turns` 39.7s. The router declares no `holds`, so none of the ~90s is the
   frame solver.
   - **One solve attempt** on the loop's frame (1122 nodes, 6732 dofs) costs about 12s before any contact is
     released: an 8s dense SVD for the ties' null space, 1.6s for ZᵀKZ and 1.9s for `eigh`.
   - **Each active-set pass** after that costs about 3.3s. Y's rigid reading took 63 passes, 62 contacts released,
     220s.
   - **9 poses × 3 directions** solved this way is 3–8 hours.
   - **Reusing one factorisation** across bands and directions makes it about 3.3s a pose (computed from measured
     steps, below). That needs the arms condensed by `_condense`'s P (SVD 0.8s instead of 8–10s), Cholesky instead of
     `eigh` (0.08s instead of 2–3s), and back-substitution for the directions.
6. **The spring plugs in beside the beams in `structure/frame.py:solve`.** One assembly line, a check in `_checked`,
   and a force and energy readout. On the model side it replaces the carriage–rail contacts and the nut–screw "touch"
   in `kernel/frame_model.py:build_model`, and the joints' rotational dofs in `Model.tied`. The sketch
   (`spring_frame.py`) reproduces PL³/3EI + PL²/kθ to 4e-13. Its strain-energy shares match the closed form's split,
   and their sum matches ½F·u to 7e-13.
7. **Conditioning is not the risk; the mechanism cut is.** On a router-shaped toy, springs of 0.1–1000 N/µm keep
   the Jacobi-scaled condition number at 1.7e5–2.1e8 and the answers within 3e-8 of a 50-digit solve. But the
   router's own frame today, with no springs, already has a live eigenvalue at 3.6e-11 of the largest. That is 36
   times above the solver's fixed mechanism cut (`SINGULAR` 1e-12). Springs at the band's soft end (0.1 N/µm) push
   live modes to 1.7e-12 and get two or three more classed as "free" (08 and 09 differ by one).

   The fix tried: classify free motions once with every spring stiff, then solve the real stiffnesses on the
   complement by Cholesky. It drops the spurious ones and solves in 0.08s. Accuracy is bounded by the frame's own
   spread: a residual of 1e-5 of the load at catalog values, 6e-4 at 0.1 N/µm. Slicing stubby parts into millimetre
   beams is one measured contributor to that spread.

## Q1. `holds()` on the router under the 30N cut at the tip

The load is the R1 example's stated cut: 30N (`CUT = 30 * N`, `examples/router/parts/router.py`), as
`Load(self.x.cutter.tip, (30N, 0, 0))` and its Y and Z twins, in the router's axes. `03_holds_router.py` repeats
`kernel.structure.measure_holds` step by step and keeps the model. It is the same code, called in the same order, with
the same arguments; only the export check `_child` is skipped, so nested parts can be named.

### The spec's path: `holds(x.bed, left, x.mplate, base)`

Measured: `03_holds_router.py spec xyz` → `out_03_spec.txt`.

| axis | verdict | rigid / pinned at the load | how it got there |
|---|---|---|---|
| X | pass ("0mm to 0mm") | 6.3e-32 / 1.8e-30 mm | first solve a mechanism; `x.bed` then grounded at x.rails[0], x.rails[1], x.bk, x.bf, x.chain (spares) |
| Y | pass | 0.00194 / 0.00194 mm | first solve a mechanism; the right upright grounded at x.motor, brackets_r[0], brackets_r[1] |
| Z | pass | 0.000919 / 0.000919 mm | the same grounding; 6 contacts released |

Every verdict carries `capacity-unknown` for the two M5 groups ("metal on metal"). X also carries `needs-fea` for the
base ("L/d 1.1").

**What it builds** (measured, same output):
- **Frame:** 132 nodes (792 dofs), 58 beams, 48 arm/meet ties.
- **Members:**
  - `x.bed` along −x, 464.7mm, 45 slices, 13 beams;
  - `left` and `x.mplate` along −z, 342.5mm, 21 and 27 slices, 14 beams each;
  - `base` along x, 585mm, 25 slices, 17 beams.
- **Joints:** `left–x.bed` and `x.mplate–x.bed`, 4 M5 each, "spread". `Joint.held` makes them rigid in both bounds
  (`frame_model.py:44`), so the bounds coincide.
- **Contacts:** 10 one-way ties (left–x.bed, x.bed–x.mplate, base–left, base–x.mplate).
- **Supports:** the five feet, as pinned points on the base (dofs 0–2).
- **Spares:** 17 groups held back, where parts off the path hold path parts.

**What it treats as rigid** (measured, the `carried to` lines): the load reaches `x.bed` through nine parts off the
path, each taken as rigid by `kernel/loads.py:carry`:

> x.z.cutter > x.z.spindle > x.z.plate > x.z.carriages[0] > x.z.rails[1] > x.z.bed > x.plate > x.carriages[0|2] >
> x.rails[1|0]

Two routes of equal length end in `x.bed` (one through each rail), so `carry` splits the force 15N + 15N. It puts the
halves at the two rail joints' screw centroids, (0, 134, 226.5) and (0, 134, 318.5), with moment (0, 0, 0). The tip
is at (0, 0, 129).
- **Skipped:** everything else, including the X screw, its nut and its supports. The load is never routed through
  them because the rails' route is shorter.

**The moment `carry` drops** (computed: Σ p×f of the carried shares minus tip × F):
- X: (0, 4305, −4020) N·mm, 5.9 N·m;
- Y: (−4305, 0, 0) N·mm, 4.3 N·m.

The code path is `kernel/loads.py:carry`, the `len(found) > 1` branch:

```python
return [Carried(h, entry(graph.link(chain[-1], h)), force.force * share, force.moment * share, chain, force)
        for h, chain in found]
```

`force.moment` is the Load's own moment (zero here), not the moment of the force about `entry(...)`. Two chains into
the *same* holder are treated as two supports of a simply supported rod (the docstring's "a rod across two towers").

**Why X is 0mm: the code path.**
1. `kernel/structure.py:_readings` calls `solve`, which raises `Unsolved`. The gantry (`x.bed`, `left`, `x.mplate`)
   touches the base only through one-way contacts, which hold the normal (z) alone. The foot brackets that screw the
   uprights down are not on the path, so nothing holds the gantry along X.
2. `_free_part` names `x.bed`, the member that moves most.
3. `more = [sp for sp in model.spares if sp[0].holder == part ...]` picks the spares that hold `x.bed`. These are its
   screw groups to x.rails[0], x.rails[1], x.bk and x.bf, and its contact with x.chain.
4. `model.tied(bound, extra=...)` ties each to a ground node in all six dofs (`Model.tied`: `Tie(ground, on, h.frame,
   h.dofs ...)`, with `fixed = grounds`).
5. The carried load's two shares sit on the rail screw groups' own points, which are now ground. The solve returns
   about 1e-32. The verdict prints `_mm(deflection)`: "moves its loads 0mm to 0mm", and passes.

So the spec's sentence in §Why ("The load runs along the X rails into the ball screw. To the frame model that is a free
motion") should read: *the frame is free to slide along X on its contacts with the base, because the foot brackets
are off the path; `holds` then grounds `x.bed` at its rails, BK and BF, exactly where the carried load enters, so
the load goes straight to ground.*

**Check, with the brackets on the path** (measured: `03_holds_router.py specb xyz` → `out_03_specb.txt`). The spec's
path plus `brackets_l` and `brackets_r` gives 244 nodes and 10 joints. The four bracket–upright and four
bracket–base groups are 2 M5 rows, so they turn about their line in the pinned bound. No spare is used in any reading
(`held_by=[]`). The tip load is still carried to the rails' screw points with its moment dropped:

| axis | rigid | pinned | contacts released |
|---|---|---|---|
| X | 13.6µm | 25.0µm | 11 |
| Y | 2.5µm | 26.9µm | 11 / 12 |
| Z | 0.93µm | 32.6µm | 14 / 17 |

So X becomes a number as soon as the gantry is screwed down on the path. Its 13.6–25.0µm is the gantry swaying on its
foot brackets, inside the spec's hand budget for "the uprights swaying" (8–33µm along X, quoted from the R2 spec's
table). It is still only the frame's give, with the 143.5mm lever above the tip missing.

### The tip's side of the loop (33 parts)

The path is every part between the cutter and the feet that has stiffness data:
- Z's plate, caps, carriages, rails, bed, nut, screw, BK and BF;
- X's plate, carriages, rails, bed, nut, screw, BK, BF and its motor plate (the right upright);
- `left`, the four foot brackets, and `base`.

The cutter and spindle can't be on it: the spindle has no data (`spindle_dc52_500w`), and a cutter beyond it would be
disconnected. Measured: `03b_model_size.py loop x rigid` → `out_03b_loop_x.txt`; `08_router_springs.py x` →
`out_08_router_springs_x.txt`; `08b_free_motions.py x rigid --no-solve` → `out_08b_free_x_rigid.txt`.

**What it builds:**
- **Frame:** 1122 nodes (6732 dofs), 560 beams, 763 ties: 513 arms and 166 one-way contact ties.
- **Model:** 33 members, 33 joints, 185 bonds, 5 feet, 11 spares.

**The bought parts are sliced like plates:**
- each MGN12H carriage: 11 slices, 17 beams;
- each MGN12 rail: 41–73 slices, 22 beams;
- each BK10: 16 slices, 11 beams; each nut: 11 slices, 12 beams.

The 8 carriages and 4 rails alone are 224 of the 560 beams.

**What joins what** (the pair table in `out_08_router_springs_x.txt`):

| pair | ties |
|---|---|
| carriage–rail | 12 one-way contacts each; nothing along the rail, nothing in moment beyond the patch corners |
| nut–screw | a `touch` holding dofs (1, 2) only: across the screw, not along it |
| BK/BF–screw | 8 one-way contacts and a touch (1, 2) |
| screwed patches | a rigid joint (spread pattern: 6 dofs in both bounds) plus contacts, or four "grip" corners on laps (rails on beds, Z bed on X plate, brackets on base) |

**The load:** `carry` stops at the first path parts. The spindle reaches the Z plate's cradle and both caps, so the
30N is split 10N each at (0, 0, 272.5), (0, 0, 237.5) and (0, 0, 307.5) with no moment. That drops 30N × 143.5mm =
4.3 N·m (computed: the tip at z 129, the shares' mean height 272.5).

**Free motions with every contact engaged** (rigid bound, 3131 reduced dofs: `out_08b_free_x_rigid.txt`):

| motion | moves | Fᵀ·mode for the X / Y / Z load (N; the mode scaled to a largest component of 1) |
|---|---|---|
| X's stage slides along X | x.plate, carriages, nut, all of Z | −29.2 / 0 / −2.7 |
| Z's plate slides along Z | z.plate, caps, carriages, nut | 0.22 / 0 / −23.6 |
| x.screw spins about its axis | the screw | ≈0 |
| x.z.screw spins about its axis | the screw | ≈0 |

(The two slides come out of `eigh` mixed, as any basis of a repeated eigenvalue does.)

So X and Z are mechanisms, Y is not. Y solves:
- **Y rigid** (the reading `holds` makes: `08b_free_motions.py y rigid` → `out_08b_free_y_rigid.txt`): 3.585µm at the
  load nodes, after 63 active-set steps that released 62 of the 166 contacts. That figure carries the moment
  `carry` dropped, and carriages that are rigid blocks on contact patches.

**`holds`' own verdict for X on this path** (measured: `03_holds_router.py loop x` → `out_03_loop_x.txt`; model 9.1s,
rigid reading 19.8s, pinned 371s):

> **fail** (`structure-unsolved`): "under the sustained loads the frame is a mechanism, not a structure: x.rails[0] is
> free to turn about z (a line through (-537mm, 76mm, 542mm)): nothing on the path holds it that way; join it more
> stiffly, or hold it (supports=)".

That line lies outside the machine. A second run of the same frame (`out_03b_loop_x.txt`, `out_08c_unsolved_x_rigid.txt`)
named "x.rails[1] is free to turn about y (a line through (193mm, 131mm, 226mm))". The motion behind those messages is
noise:
- **Its spread:** every member moves 0.23–0.50 in random directions, and its largest component is a rotation
  (`08c_unsolved_mode.py x rigid`).
- **Holding the spares' ground nodes cleans it** (`08c_unsolved_mode.py x rigid --hold-spares` →
  `out_08c_unsolved_x_rigid_held.txt`). `build_model` makes those nodes, `frame.node(h.point)`, tied to nothing until
  a reading needs them, so holding them changes no physics. The same solve then reports the clean free motion: the
  whole X stage with Z translating along x, every member at |u| = 1, rotations 4.5e-8. The message becomes
  "x.z.cap_b is free to move along x". That is the right motion, though any of the 22 equal members could be the one
  named.
- **Suspected cause** (not proven): those nodes' dofs have a zero diagonal, which `_equilibrium` floors at 1e-300.
  Dividing by its square root (1e-150) lets any share of them that `eigh` mixes into a null vector swamp the free
  motions' basis 1e150-fold.
- **Not reproduced small:** two pure-numpy repros (a sliding rod with up to 400 beams, 300 arms and 11 loose nodes:
  `11_zero_diagonal_repro.py`, `11b_zero_diagonal_arms.py`) stay clean, so the trigger needs more than a loose node.
  The router-level pair of runs is the repro.

This is an aicad solver bug, not an OpenCascade one.

**The pinned bound** found a free part with a spare: `x.z.spindle`, off the path, holding the Z plate and caps.
`holds` grounded the Z plate there, which is where the load enters. Cap_a's load node moved 4.7e-18mm, and the reading
reported 3.8µm after 105 releases. It is the spec path's X pattern again, one level down.

That is the spec's "a drive `holds` couldn't see", located: `kernel/frame_model.py:build_model` makes the nut–screw
link a `touch` (`Tie(..., _frame_of(t.axis), (1, 2))`) because the pair is a press-fit-like `link.touch`, and nothing
reads the `mech.BallScrewPair`.

## Q2. Where the time goes

### The router's cold build (measured: `04_profile_build.py` → `out_04_profile.txt`; cProfile and aicad's spans)

| phase | seconds |
|---|---|
| whole build, checks on, no cache | 108.7 (another probe was running beside it) |
| `build.evaluate` (geometry) | 5.9 |
| lints | 0.2 |
| checks | 102.4 |
| — `reach` (40 declarations) | 61.2: `access._first_hit` 59.7 cumulative over 4871 calls, OCCT `BRepAlgoAPI_Common` of a tool cylinder with each body (cProfile charges the pybind constructor to its caller); `_tilted`, the search for a clear tilt, 56.6 of it |
| — `turns` (`Swept` over the three axes 33.9, three `RigidSweep`s 5.75) | 39.7: `measure._solutions` (distance pairs) 10.0, `VolumeProperties` 6.5, motion transforms 5.7 |
| — hole checks, drives (12), `feet_ok`, `screw_fits` (49), `covers` | 0.55, 0.48, 0.15, 0.03, 0.00 |
| build with `checks=False` | 3.6–5.0 (`01_inventory.py`, `03_*`) |

Slowest single declarations:
- `turns(x.plate, y.plate, x.z.plate)`: 33.9s;
- `reach(nut.holes)` on Z: 8.6s;
- the four rails' `reach`: 4.5–4.9s each.

**The router declares no `holds`, so none of its ~90s is the frame solver.** The spec's "one `holds` case on 23 parts
takes about 95s" is consistent with the loop's costs below (about 12s an attempt and 3.3s an active-set pass), on top
of the build.

### One `holds` solve on router frames (measured)

| frame | nodes / dofs | model build | one solve attempt | active-set passes |
|---|---|---|---|---|
| spec path (4 parts) | 132 / 792 | 1.25s (118 slices, 1.04s) | 0.04s (SVD 0.02, eigh 0.01); with 6 releases 0.10s (`out_06_spec.txt`) | 0–6 |
| loop (33 parts) | 1122 / 6732 | 9.2s | 12s: SVD of the 3449 × 6732 tie rows 8.05s, the one-way rows' null space 0.53s, ZᵀKZ 1.61s, `eigh` of 3221² 1.94s (`out_03b_loop_x.txt`) | each about 3.3s (`eigh` 2.6–3.3s). Y rigid: **220s, 63 `_equilibrium` calls, 62 contacts released** (`out_08b_free_y_rigid.txt`) |

On the small frame a whole `holds` direction takes about 2.4s, and reading the stations (stresses) costs more than the
solve. On the loop the dense linear algebra is everything.
- **Cost growth:** the SVD and `eigh` grow as dofs³ (computed: (6732/792)³ ≈ 614× for the SVD; measured 0.02s →
  8.05s, 400×).
- **Pass count:** each released contact is one more full `eigh` pass. The cap is 8 + 4 × 166 = 672 passes
  (`frame.py:solve`).

### 9 poses × 3 directions, solved the same way (computed from the measured steps)

- **Solves:** 9 poses × 3 directions × (3 band ends + rigid + pinned) = 135 solves.
- **With no contact released:** 135 × 12s = 27 min, plus 9 × 9.2s = 1.4 min of model builds.
- **With Y's rigid reading as the typical solve:** 220s each (63 passes), so 135 × 220s = 8.25 h. Even `holds`' own
  two bounds alone come to 9 × 3 × 2 × 220s = 3.3 h.

Either way it is far past the spec's 30s target, by two to three orders of magnitude.

### Can K be factored once and reused across load directions?

**Yes, while the active set is fixed.** In `solve`, nothing before `_equilibrium`'s `eigh` depends on the loads. That
covers Z0 (the SVD), the one-way rows' null space, ZᵀKZ and the eigendecomposition itself; the loads only enter at
`g = Vᵀ(Fr/d)`. A load in another direction is an O(r²) back-substitution on the same V and w. The decomposition is
lost only when a different set of contacts ends up released.

Measured on the spec frame (`06_solve_cost.py` → `out_06_spec.txt`):
- `spring_frame.Reduced` factors once (Z0, then Cholesky of the Jacobi-scaled ZᵀKZ).
- It solves four load vectors in one back-substitution, and a further 3-direction solve costs 0.2ms, against
  40–100ms a source solve.
- Its u agrees with `solve`'s to 5e-8 (Y) and 1.3e-7 (Z, the six released ties held open). X's "difference" (1.8) is
  between two 1e-30 noise fields, the vacuous case.

What that needs for R2:
- **Spring bands don't touch Z0.** Springs are not constraints, so a band change is Kr = Z0ᵀK_mZ0 + Σ α_s
  Z0ᵀK_sZ0, with each piece formed once a pose (`Reduced.B`), then one Cholesky. Measured on the loop frame with 10
  springs: Cholesky of the 3201-dof complement took 0.07–0.08s (`out_09_mechanism_reference.txt`). The `eigh` it
  replaces took 1.9–3.3s.
- **The arms first.** 513 of the loop's 763 ties are rigid arms, and `frame._condense` already builds the map P that
  eliminates them (today it is used only to recover forces). Measured (`out_09_mechanism_reference.txt`): with
  `_condense`'s 518 slave nodes, P is 6684 × 3576 and the remaining rows are 453 × 3576. Condense 0.19s, then the SVD
  0.80s, where the full SVD over 6684 columns took 8–10s.
- **Per pose**, this way: about 0.2 + 0.8 + 1.9 (ZᵀKZ, dense; sparse would be less) + 5 × 0.08 (bands) ≈ 3.3s
  (computed from those measurements), then milliseconds a direction. 9 poses come to about 30s, plus re-placing the
  members. That is near the spec's 30s target, and only because the factorisation is reused.
- **One-way contacts are what forbid reuse.** The carriages are 96 of the loop's 166 one-way ties, and the BK/BF
  shoulders 32. R2's springs replace those. If `tip_ok` also takes a screwed face-to-face patch as closed while it is
  under its decompression moment (spec §2's "rigid below decompression"), and checks decompression after the solve,
  the tip's frame is linear: one factorisation per pose and band, all directions by back-substitution.
- **A smaller frame.** Taking the rail into the bed and the carriage into the plate (spec §1) drops 224 of 560 beams
  and their arms.

## Q3. Where a spring element enters

### Today's node and dof model (`src/aicad/structure/frame.py`, `kernel/members.py`, `kernel/frame_model.py`)

**Nodes and dofs.** Every node has six dofs (u, v, w, θx, θy, θz), numbered 6·node + d, in one dense K (6n × 6n):
`frame.py:solve`, the loop at line 273.

**Members.** A path part becomes a `Member` (`members.py:build_member`):
- It is sliced at stations along one of its own axes (`member_axis`).
- Each station's regions are grouped; a hole's split joins as one composite section.
- Chains of single links become `Beam`s between nodes on the chain's centroid line. Nodes go at chain ends, at every
  attach point's height, and about every span/10.
- Each beam integrates 1/EA, 1/EI and 1/GJ over the stations it spans (`_beam`).
- Chains that meet are held by a rigid arm (`Tie(..., arm=True, tag=("meet", ...))`).

**Attach points.** `Member.attach(frame, p)` adds a node at any point p, held to the member's nearest node at p's
height by a rigid arm (`members.py:108`). Joints, contacts, loads and supports all hang on such nodes.

**Joints and bonds.**
- **Joints** (`frame_model.py:build_model`):
  - a screw group is one `Joint`, with two coincident nodes `j.nodes = (ma.attach(...), mb.attach(...))`, one on each
    part;
  - `Model.tied(bound)` ties them with `Tie(j.nodes[0], j.nodes[1], j.frame, j.held(bound))` at `frame_model.py:86`;
  - `held` is all six dofs for a spread pattern in both bounds; five for a row when pinned (free about its line);
    three for a single screw.
- **Other bonds:**
  - contacts are one-way ties at patch corners, each corner node on arms;
  - touches hold (1, 2) across an axis;
  - slides hold (1, 2, 4, 5) when rigid and (1, 2) when pinned;
  - bare `joint()`s are rigid.
- **Supports:** ties to fresh ground nodes that are held in `fixed`.

**The solve.** Every tie is a constraint row, eliminated by the null space of all rows (`_null`, a full SVD). One-way
ties go through a primal active set. A free motion is detected in `_equilibrium` by the Jacobi-scaled eigenvalues
against `SINGULAR` = 1e-12 of the largest.

### The change (sketched in `spring_frame.py`, not in src)

1. **`Spring(i, j, k, frame, tag)`**, a dataclass beside `Beam` and `Tie`:
   - k is a (6,) diagonal or a (6, 6), in the spring's own rows. The rows are a Tie's `frame`: dofs 0–2 along them,
     3–5 about them.
   - Its local matrix is [k −k; −k k] on (u_i, θ_i, u_j, θ_j), turned by T = kron(I₄, R). That is the beams' own T:
     `beam_local`'s `np.kron(np.eye(4), R)`.
   - `Frame` gains `springs: list`.
2. **`solve`:** after the beams' loop (`frame.py:273–279`), add
   `K[np.ix_(idx, idx)] += T.T @ s.local() @ T` for each spring, with `idx = r_[6i:6i+6, 6j:6j+6]`. Nothing else in
   the solve changes: the null space, active set, mechanism test and forces all stay as they are.
3. **`_checked`:** a spring's two nodes at one point (`AT_ONE_POINT`, as for a joint; arms bring them there), and its
   k symmetric and not negative.
4. **`Solution`:** each spring's force `−k·δ`, with δ = R(u_j − u_i) ⊕ R(θ_j − θ_i), and each element's strain energy:
   - a beam's ½ (T uₑ) · ends: the end forces `solve` already computes;
   - a spring's ½ δᵀkδ.

   Ties do no work: Cu = 0 for every engaged row, released ties carry nothing, and ground nodes don't move. So the
   energies sum to ½F·u, and each element's share of F·u is its energy over the sum.
5. **`kernel/frame_model.py`** emits springs where it emits ties today:
   - **A carriage on its rail.** Today `build_model`'s contact branch turns the carriage–rail link into 12 one-way
     corner ties (lines 279–286). Recognise the Carriage–Rail pair instead, as `structure._through_bearings`
     recognises a `LinearBearing`. Put one Spring at the block's centre between the plate's node and the bed's node,
     each on an arm, with dofs: along the rail 0, radial k, lateral 0.7k, roll k·r², pitch and yaw k·L²/12 (spec §1).
     With the rail and carriage off the member list (the rail part of the bed, the carriage part of the plate), the
     spring's nodes are `plate.attach(c)` and `bed.attach(c)`.
   - **A ball-screw pair.** Today `link.touch` gives `Tie(..., (1, 2))` (line 316). Read the `mech.BallScrewPair` of
     the slide, and put an axial Spring (row 0 along the screw, k from 1/K = 1/Ks + 1/Kn + 1/Kb + 1/Kc at the pose)
     between the plate's node at the nut and the bed's node at the same point. Both are on arms, so the spring is
     still at one point and needs no lever terms.
   - **A bolted joint with a rotational band.** `Model.tied` (line 86) keeps the Tie for the translations (0, 1, 2)
     and adds `Spring(j.nodes[0], j.nodes[1], [0, 0, 0, kθ, kθ, kθ], j.frame)`. The kθ comes from the joint table
     (spec §2) at the band end the bound asks for. `holds` keeps E1's rigid and pinned for strength.
   - **Bands.** `Model.tied(bound)` already varies the ties by bound. It would also pick each spring's stiffness by
     bound: stiff, centre or soft for `tip_ok`, and the stiff and soft ends for `holds`' two bounds (spec §5).

### The 2-node closed-form test (measured: `05_spring_closed_form.py` → `out_05_closed_form.txt`)

The setup:
- a 6061 bar (E 69000, G 26000), 20 × 40, L 200mm, 30N at the tip along z;
- the root's rotation about y on a Spring, its other five dofs on a Tie between the same two coincident nodes, so a
  spring and a tie share a node pair.

Want: w = PL³/3EIy + PL²/kθ (+ PL/κGA for Timoshenko).

| case | worst relative error |
|---|---|
| A: kθ 1e5 to 1e10 N·mm/rad (0.1 kN·m/rad to 10 MN·m/rad), Euler-Bernoulli | 4e-13 |
| C: the same, Timoshenko (Ay = Az = 5/6 A) | 5e-13 |
| B: the spring's rows turned (Rx 90°·Ry 30°), diagonal, full 6x6, and the same spring as a full 6x6 in world rows | 5e-14 |
| D: two translational springs in series to ground, k 1e2/1e6 both ways, no beam (rotations free and unloaded) | 2e-12 |
| E: energy shares against the closed form's split, and Σ/½F·u − 1 | 1e-12, 7e-13 |
| F: `springs=()` against `aicad.structure.frame.solve` | 0 (bit for bit) |

The spring's moment comes out 6000 N·mm = PL in every case.

## Q4. Conditioning with springs of 0.1 to 1000 N/µm

### On the router-shaped toy (measured: `07_conditioning.py` → `out_07_conditioning.txt` for sweeps 1 and 2,
`out_07_conditioning_34.txt` for 3 and 4; the first file's traceback is the run before sweep 3 caught `Unsolved`)

The model has 49 nodes and a reduced size of 246 dofs:
- a fixed base beam; two uprights; a box gantry beam on bracket-like rotational springs;
- an X carriage-and-drive 6x6 spring; a Z plate and a second carriage spring;
- a rigid spindle arm and a carbide cutter.

The stiffest member's diagonal is 2.3e10. Each answer is checked against the same reduced system solved by mpmath at
50 digits.

| springs | λmin/λmax (Jacobi-scaled) | flagged free | worst error vs 50 digits | residual |
|---|---|---|---|---|
| all 0.1 N/µm, kr 1e4 N·mm/rad | 4.7e-9 | 0 | 2e-8 | 2e-7 |
| 1, 10, 100, 1000 N/µm (kr 1e5–1e9) | 4.7e-8 to 5.8e-6 | 0 | 2e-10 to 7e-13 | ≤ 1e-8 |
| mixed, 1e2 and 1e6 N/mm in one matrix (4 cases) | 4.7e-9 to 8.1e-7 | 0 | ≤ 3e-8 | ≤ 2e-7 |
| the router's nominal (63 N/µm, 15 N/µm, 2.7e6 N·mm/rad) | 1.1e-6 | 0 | 5e-11 | 8e-10 |
| penalty: 1e2 × the stiffest diagonal | 5.7e-11 | 0 | 3e-7 | 8e-7 |
| penalty: 1e4, 1e6, 1e8 × | 5.6e-13 to 5.0e-17 | 2 to 13 | `Unsolved` (a false mechanism), or 50% off | — |
| a rotational spring of 1, 1e-2, … N·mm/rad | 4.8e-13 and below | 2 to 7 | `Unsolved` | — |

Clapeyron (Σ energies / ½F·u − 1) holds to ≤ 7e-9 wherever it solves.

**So springs within the catalog's range are benign.** Physical springs are 1e-4 to 1 of the members' diagonals, the
opposite end from E1's failed penalties (1e2 to 1e6 × the stiffest member). They lose at most 8 digits of 16. What
fails first is not accuracy but `SINGULAR`: when λmin/λmax falls under 1e-12, `_equilibrium` calls the mode free. That
happens at 1e4 × the stiffest member, or at 1 N·mm/rad, four decades below the softest physical rotational spring
(a 20-series bracket's 0.7 kN·m/rad is 7e5 N·mm/rad, quoted from spec §2).

### On the router's own frame (measured: `08_router_springs.py x` → `out_08_router_springs_x.txt`)

Today's loop frame, rigid bound, every contact engaged, no springs:
- 4 free motions: the two slides and the two screw spins.
- The lowest live λmin/λmax is **3.6e-11**, in x.z.bed, x.plate and x.rails[1].

That spread comes from today's members and arms, not from any spring.

The swap: 10 springs by hand. The 8 carriages each become an MGN12H 6x6, built from the catalogue:
- radial 63 N/µm (HIWIN table 3.77, R1's `_RATINGS`), lateral 0.7×;
- roll k·r² with r = M0X/C0 = 38.2/5.88 = 6.50mm, which is 2.66e6 N·mm/rad;
- pitch and yaw k·45.4²/12 = 1.08e7 N·mm/rad.

The two nut–screw touches each gain a 15 N/µm axial spring. The results:

| springs | free motions | live λmin/λmax | lowest live modes in |
|---|---|---|---|
| none (today) | 4 (slides, spins) | 3.6e-11 | x.z.bed, x.plate, x.rails[1] |
| nominal | 2 (the screws' spins: the slides are now held) | 1.3e-11 | x.z.cap_a, x.z.cap_b, x.z.plate |
| all × 1/630 (carriages 0.1 N/µm) | 5: the spins, x.z.cap_a, x.z.bed | 1.7e-12 | x.z.rails[1], x.plate, x.z.carriages |
| all × 16 (carriages 1000 N/µm) | 2 | 1.5e-11 | x.z.cap_a, x.z.cap_b |

A solve with the nominal springs (3 passes cap) moved the load nodes 34.4µm along X, with 3 contacts released. It was
not settled (`converged False`). The X slide no longer makes the frame a mechanism.

So on the real frame the soft end of the band produces two or three spurious "free motions". R2's task 2 needs a mechanism
test that doesn't depend on a fixed fraction of the largest eigenvalue. Tried in `09_mechanism_reference.py`:
1. Classify the free motions once on a reference frame, every spring stiff (1e3 N/µm, 1e9 N·mm/rad). A motion free
   there is a missing tie: a true mechanism.
2. Solve the real stiffnesses on the complement of those motions by Cholesky, with no eigenvalue cut.

Measured: `09_mechanism_reference.py` → `out_09_mechanism_reference.txt`; same frame and swap as 08: 1114 nodes,
3203 reduced dofs, 10 springs.
- **The reference:** 2 free motions, the two screws spinning. The X, Y and Z loads put 1.3e-8, 5.4e-9 and 2.5e-8 of
  their size on them, which is rounding: no load drives them.

| springs | the source's cut would flag | complement λmin/λmax | Cholesky | relative residual (X, Y, Z) | F·u/\|F\|² (X, Y, Z) |
|---|---|---|---|---|---|
| nominal (63 N/µm carriages, 15 N/µm drives) | 2 (true) | 1.4e-11 | 0.08s | 7.5e-6, 1.3e-6, 6.0e-6 | 1.10, 0.125, 0.746 µm/N |
| 1000 N/µm | 2 (true) | 1.6e-11 | 0.08s | 6.0e-6, 1.3e-6, 5.5e-6 | 0.987, 0.112, 0.585 µm/N |
| 0.1 N/µm (the band's soft end) | 4 (2 spurious) | 2.0e-13 | 0.07s | 6.0e-4, 7.6e-6, 5.3e-4 | 68.0, 0.94, 71.7 µm/N |
| 0.01 N/µm | 7 (5 spurious) | 2.0e-14 | 0.08s | 4.4e-3, 4.8e-5, 4.7e-3 | 670, 1.70, 710 µm/N |

So the reference test removes the spurious mechanisms, and Cholesky solves what is left in 0.08s against `eigh`'s
2–3s. Accuracy, though, is bounded by the frame's own spread:
- at the catalog's values the residual is about 1e-5 of the load;
- at the band's soft end it is 6e-4: still a usable compliance, but the frame is near its precision limit.

That limit is the members' and arms', not the springs'. With every spring at 1000 N/µm the complement still sits at
1.6e-11.

**One contributor, measured** (`10_short_beams.py` → `out_10_short_beams.txt`): a 200mm 6061 cantilever with a 30mm
block at its tip, the block cut into k beams. Slicing a stubby part into millimetre beams spreads the scaled spectrum
by about (beam length)²:

| beam length | λmin/λmax |
|---|---|
| 30mm | 6.5e-5 |
| 1.76mm (a router carriage's: 45.4mm in 17 beams) | 7.2e-7 |
| 0.5mm | 5.8e-8 |

The tip deflection is unchanged throughout (16.9448µm). A rigid arm for the block gives 4.8e-5.

The router's frame slices its carriages, caps, BKs and nuts this way: 11–17 beams over 30–45mm. Taking such blocks as
rigid arms, or as springs (spec §1 and §4's "a stubby part is taken rigid"), should recover part of the router's
spread. The rest (the frame is 1e-11 where this toy is 1e-6) is not attributed here.

## OpenCascade

None hit. No OCCT call failed, refused or returned wrong geometry in any of these runs:
- 13 router builds without checks;
- one full cold build with all 156 checks;
- the slicing for 33 members.

No repro script is needed.

## What the R2 spec and plan should take from this

- **§Why, "Along the beam (X)":** replace the explanation (Q1).
  - The gantry is free on its contacts with the base, because the foot brackets are off the path. `holds` grounds
    `x.bed` at its rails, BK and BF, where the carried load enters, and passes "0mm".
  - Add the `carry` moment drop. It makes even the Y figure (0.00194mm) a figure for a load moved 143.5mm up with
    4.3 N·m discarded.
  - With the brackets on the path, X reads 13.6–25.0µm.
- **§1 / task 2 (the spring element):**
  - Keep "springs within a few decades of the members": measured benign up to a scaled condition of 2e8, the answers
    within 3e-8 of 50 digits.
  - Add to the task: replace the `SINGULAR` 1e-12 relative cut by a mechanism test at reference stiffness (free with
    every spring stiff = a mechanism), and solve the complement by Cholesky. On the router's frame this drops the
    spurious free motions that soft springs make, and costs 0.08s against `eigh`'s 2–3s.
  - Unit tests: the closed forms of `05_spring_closed_form.py` (A–F). Property test: the toy sweep of
    `07_conditioning.py`, every answer against the 50-digit solve.
  - Strain-energy shares need nothing beyond the element energies. Σ ½uₑᵀKₑuₑ = ½F·u held to 1e-12 with ties,
    one-way ties and supports present (ties do no work).
- **§1, guides and drives:** replace the nut–screw `touch` (1, 2) and the 12 corner contacts per carriage (the
  integration points are in Q3). Take the rails and carriages off the member list: 224 of the loop's 560 beams, 96
  of its 166 one-way ties, and some of the millimetre beams that spread the spectrum.
- **§3 / §4 "a stubby part is taken rigid":** extend it to the bought blocks that are sliced today (BK10s, nuts,
  caps: 11–20 beams over 30–45mm). It improves conditioning (`10_short_beams.py`) and halves the frame.
- **§4, the 30s budget and "slicing happens once per part":** today's dense solve won't fit. On the loop it is about
  12s an attempt, 3.3s an active-set pass, 220s for one reading; 135 such solves are 3–8 hours.
  - Plan for, per pose: the arms condensed by `_condense`'s P (null space SVD 0.8s instead of 8–10s); ZᵀK_mZ and
    each spring's ZᵀK_sZ once; a band = A + Σα_sB_s, one Cholesky (0.08s); the three directions by
    back-substitution. Estimated about 3.3s a pose and about 30s for 9 (computed from measured steps).
  - Make the tip check linear, so the factorisation is reusable: screwed patches closed below decompression (§2's
    "rigid below decompression"), with the decompression check after the solve. Each released contact costs one more
    full factorisation today.
- **§5, `holds` gains drives:** `carry` must keep the force's moment when it moves a load (Σ (p − p_h) × f at each
  holder, or the load carried as a wrench). Otherwise `holds` with a tip load stays wrong by the lever even after the
  drive is read.
- **§5, `load-not-carried`:** the spare-grounding fallback in `_readings` is what makes a 0mm pass possible. It
  grounds the free part at its off-path neighbours, and those can be where the load enters. That fallback should not
  ground a node that carries a load, or the verdict should say what it grounded. Today it only lists `held_by` in the
  reading, never in the message.
- **§5, mechanism messages** (a solver bug for task 2): on the loop the true free motion is the X stage sliding along
  X. `holds` reports noise instead: "x.rails[0] is free to turn about z (a line through (-537mm, 76mm, 542mm))" in
  one run, "x.rails[1] ... about y" in another. The spares' ground nodes are tied to nothing, and holding them
  (`08c_unsolved_mode.py --hold-spares`) gives the clean slide. Suspected cause: their zero diagonal, floored at
  1e-300 in `_equilibrium`'s scaling.
  - Don't create a spare's ground node until a reading ties it, or hold it until then.
  - Name the motion from its dominant rigid body: "x.plate and x.z.* slide along x together", rather than one of 22
    equal members.
  - A regression test needs the router-level pair, since a small repro stayed clean (`11_*`).

## Checker

An adversarial check of the 13 claims above, done 2026-10-13 on the same worktree (`09de6b39`), read-only. My
scripts and raw outputs are in `r2_feasibility/probes/holds_solver_check/`. The investigator's probes were re-run from
`probes/holds_solver/` into that folder (`out_*_rerun.txt`). Each was run as `cd <worktree> &&
VECLIB_MAXIMUM_THREADS=4 uv run python -u <script> ...`, with a fresh build cache. The machine's load average was
about 4–5 of 16 cores, lighter than during the investigation, so every timing below is lower than the investigator's.
The pass, release and node counts are what to compare.

### Verdicts

| # | claim (short) | verdict | what I re-ran or re-derived |
|---|---|---|---|
| 1 | spec path X is vacuous; the gantry is free on base contacts; spares grounded at the load entry | **confirmed** | `03 spec xyz` → `out_03_spec_rerun.txt`: identical (6.26e-32 / 1.80e-30mm, held_by rails[0], rails[1], bk, bf, chain, "0mm to 0mm", pass). `c01_first_mode.py spec x\|y rigid` → `out_c01_first_mode_spec.txt`: the first attempt's mode is x.bed, left and x.mplate at mean u_x 0.94–0.95 with the base still. left–base and x.mplate–base are 0 screws and 1 contact each, and only `brackets_l/r[*]` are screwed to both an upright and the base. Nit: in the pinned bound a line-pattern spare (the rails' 18 M3, the BF's 2 M6) holds 5 dofs, not 6 (`Model.tied` uses `h.pinned_dofs`). |
| 2 | with the brackets on the path, X 13.6–25.0µm, Y 2.5–26.9, Z 0.93–32.6, no spare | **confirmed** | `03 specb xyz` → `out_03_specb_rerun.txt`: identical, held_by=[] in all 6 readings, releases 11/11, 11/12, 14/17. The spec's hand budget row is "8–33µm" along X (spec line 52). |
| 3 | `carry` drops the force's moment on multi-route splits | **confirmed** | Code: `loads.py:264-266` (the single-holder branch keeps the load at its own point on an arm, so only the split loses it). Recomputed from the carried lines: Σp×f − tip×F = (0, 8175, −4020) − (0, 3870, 0) = (0, 4305, −4020) N·mm, 5.89 N·m (X); (−8175, 0, 0) − (−3870, 0, 0) = (−4305, 0, 0) (Y); loop 10N × (272.5 + 237.5 + 307.5) − 30N × 129 = 4305 N·mm. |
| 4 | loop: 1122 nodes, 560 beams, 763 ties (513 arms, 166 one-way); 12 contacts per carriage; nut–screw touch (1, 2); X and Z slide, screws spin; Y 3.585µm | **confirmed** | `08b x rigid --no-solve` → `out_08b_free_x_rigid_rerun.txt`: identical (−29.2 / −23.6). `c05` model: 1122 nodes, 11 spares. Ties computed: 513 + 5 supports + 33 joints + 9 lap joints × 4 grips + 166 + 10 touches = 763. Beams 8 × 17 + 4 × 22 = 224; one-way ties 8 × 12 = 96. `08b y rigid` → `out_08b_free_y_rigid_rerun.txt`: 3.585µm, 63 `_equilibrium` calls, 62 released, identical. Caveat: 08b builds with `spare=[]` (1098 nodes, Z 6588 rows), so its Y figure is not byte-for-byte holds' frame (1122 nodes). Y needs no spare. |
| 5 | holds' X message on the loop is noise **caused by the spares' unheld ground nodes** (zero diagonal floored at 1e-300); hold them or don't create them; the regression test needs the router | **corrected** | The message is noise, but the cause is different and the proposed fix is moot. See "Claim 5" below. |
| 6 | cold build 108.7s, checks 102.4s, reach 61.2s, turns 39.7s, no `holds` declared | **confirmed** | `04_profile_build.py` → `out_04_profile_rerun.txt`, at a lighter load: 98.0s, evaluate 5.4s, lints 0.23s, checks 92.2s. Reach 55.2s (`_first_hit` 53.9s over 4871 calls, `_tilted` 51.1s); turns 35.7s (Swept 30.8 + RigidSweep 4.9); every other declaration type ≤ 0.48s; 156 checks, 0 failed. The same split, 10% faster. `grep -rnE "holds *\(\|Holds\|tip_ok" examples/router` finds nothing. |
| 7 | one loop attempt ≈ 12s, a pass ≈ 3.3s, Y 220s; 135 solves = 27 min / 8.25 h | **corrected** (timings and count; the conclusion stands) | Pass and release counts reproduce exactly; the seconds don't. Measured: an attempt took 6.8–7.1s (5 attempts in `out_c05_trace_x_rigid.txt`), Y rigid took 147.5s for 63 passes (2.3s a pass). So the seconds track the machine's load, 7–12s an attempt. The count is wrong: spec line 179 applies each direction **with both signs**, so it is 9 × 3 × 2 × 5 = 270 solves. That is 32–54 min with no release and 11–16.5 h at Y's 63 passes, computed at 7–12s and 147–220s. Still far past 30s. |
| 8 | factorisation reuse; ≈3.3s a pose, ≈30s for 9 poses | **corrected** (the estimate; the reuse is confirmed) | `06` on my `spec.pkl` → `out_06_rerun.txt`: 0.2ms, agreement 5.0e-8 to **1.7e-7** (Z pinned; the claim says 1.3e-7). `09` → `out_09_rerun.txt`: identical numbers, today's times SVD 0.44s, ZᵀKZ 0.90s, Cholesky 0.05s. Claim 11's method also needs one **eigh at reference stiffness a pose** to classify free motions (`09`'s `scaled_eigs(ref)`) and a complement projection Pcᵀ·Kr·Pc. Measured on a 3203² stand-in (`c08_dense_costs.py` → `out_c08_dense_costs.txt`): eigh 1.33s, projection 0.17s. Under the investigator's load eigh was 1.9–3.3s (out_03b, out_08b). With those two steps a pose is 0.07 + 0.44 + 0.90 + 1.33 + 0.17 + 5 × 0.05 ≈ 3.2s at today's load and ≈ 6s at the investigator's. 9 poses therefore take **29–55s**, plus the one-off model build (7.8–9.2s) and any deciding-term swings (see Missed). |
| 9 | Spring element; closed forms to 4e-13, Timoshenko 5e-13, turned 5e-14, series 2e-12; shares 1e-12; Clapeyron 7e-13; bit for bit with `springs=()` | **confirmed** | `05` → `out_05_rerun.txt`: identical to the original. Re-derived by hand: Iy = 20·40³/12 = 106,667 mm⁴, PL³/3EI = 0.0108696mm, PL²/kθ = 12.0mm at 1e5 N·mm/rad, PL/κGA = 3.46e-4mm. The worst error over A–F is 1.54e-12 (series case D). |
| 10 | toy: springs 0.1–1000 N/µm benign; λmin/λmax 4.7e-9–5.8e-6; within 3e-8 of 50 digits; failure from SINGULAR | **confirmed** | `07 1234` → `out_07_rerun.txt`: sweeps 1–4 identical. Caveat: the toy is 5 decades better conditioned than the real loop (nominal 1.1e-6 against 1.3e-11, `out_08`), so it shows the springs' own contribution is benign, not that the router frame is. |
| 11 | loop: live 3.6e-11; soft end gives 2–3 spurious free motions; reference-stiffness test plus Cholesky; compliance 1.10 / 0.125 / 0.746 µm/N | **confirmed**, with caveats | `09` → `out_09_rerun.txt`: identical (2 reference free motions, loads' share 1.3e-8 / 5.4e-9 / 2.5e-8, residuals and compliances to 4 figures). Caveats: (a) `09` treats every one-way tie as **bilateral**, drops the spares' attach nodes and uses `carry`'s moment-free loads. So 1.10 / 0.125 / 0.746 µm/N is a linearised, contacts-closed figure, not a tip prediction (`08`'s spring solve had already moved X to 34.4µm against 32.9 after 3 releases, unconverged). (b) The reference test fixes the eigenvalue cut but not the separate "do the loads drive it" test, which has its own relative-rounding failure (claim 5). |
| 12 | slicing stubby parts into mm beams spreads the spectrum ~(beam length)²; the router slices carriages, caps, BKs, nuts into 11–20 beams over 30–45mm | **corrected** (the details; the toy numbers are confirmed) | `10` → `out_10_rerun.txt`: identical. But the router's beams, measured with `c05b_second_attempt.py` → `out_c05b_second_attempt.txt`: each carriage is a **10mm** member along y in 3 chains with 17 beams of **0.83–1.00mm**, not 45.4mm in beams of 1.76mm. Caps are 20 beams of 2.5–4.9mm over 31mm, nuts 12 of 2.5–3.75mm over 40mm, BK/BF 11 of 3.4–3.7mm over 39mm. The shortest beams are in long members, not blocks: base 0.15mm, x.z.plate and x.z.bed 0.50mm, x.z.rails 0.84mm, x.bed 1.0mm. So taking the blocks rigid won't remove them; the slicer's node placement (attach points close together) makes them. (L)² holds only for short beams: 3 → 0.5mm gives 35× against 36×, but 30 → 1.76mm gives 91× against 289×. |
| 13 | no OpenCascade misbehaviour | **confirmed** | One cold build with 156 checks (0 failed), about 10 builds without checks and the slicing of 33 members in my runs. No kernel error, refusal or traceback in any `out_*` of the check folder. |

### Claim 5: what actually produces holds' noisy message

- **The premise is false.** `_readings` already holds every spare's ground node: `kernel/structure.py:300`
  `grounds = {ground: range(6) for _, _, ground in (*model.supports, *model.spares)}`, and `fixed = grounds`
  (line 308; in the balanced branch it also contains them). `_readings` is the only caller of `frame.solve` in src.
  So no frame holds solves has a loose node. "Without `--hold-spares`" in `08c`, and `03b`'s "source solve, no
  spares" (70 free motions, 66 of them the 11 loose nodes' dofs), are configurations holds never builds. "x.rails[1]
  is free to turn about y" comes from those two probes, not from holds. The suspected cause (the 1e-300 floor) and
  the fix ("don't create a spare's ground node until a reading ties it, or hold it") don't apply.
- **What holds does** (traced by `c05_readings_trace.py x rigid --repeat 2` → `out_c05_trace_x_rigid.txt`):
  1. **Attempt 1** is the clean X slide: 20 members at |u| = 1, rotations 4.5e-8, "x.z.cap_b is free to move along
     x". Two repeats gave the same answer. It is deterministic, and it is what `08c --hold-spares` printed.
  2. `_readings` then grounds **x.z.cap_b at its x.z.spindle spare**, at (0, 0, 307.5): cap_b's own load share's
     point, in 6 dofs.
  3. **Attempt 2** raises `Unsolved`. The mode is the two screws spinning: x.screw θ 0.167, x.z.screw 0.065;
     member-node translations ≤ 1e-9.
- **Why attempt 2 fails** (`c05b_second_attempt.py` → `out_c05b_second_attempt.txt`):
  - With cap_b grounded, the arms, the caps' rigid single-M5 joints and their touches lock **all three load nodes**.
    In the allowed space, cap_a's and cap_b's load nodes have no motion in any dof, and the plate's only along z and
    about z.
  - So ZᵀF is 3.2e-13 N against 10N shares, and every g in `_equilibrium` is rounding (max |g| 3.2e-17).
  - The mechanism test (`frame.py:250`, `|g[free]| > 1e-6 · max|g|`) is purely relative. The two spins, at 1.1e-5
    and 4.8e-7 of that rounding, pass it and are called load-driven.
  - Solved with the spins left out, the load nodes move 1e-21 to 1e-32mm. Had the test not tripped, the rigid
    reading would have been **another vacuous 0mm**, the spec path's X pattern.
- **Why the message is noise:** a pure spin about a member's own axis moves none of that member's nodes, and
  `_free_part` (structure.py:605) looks only at member-node translations. So it picks the largest ~1e-9 rounding
  (x.rails[0]), and `_free_motion` turns that noise into "turn about z (a line through (-537mm, 76mm, 542mm))".
- **A small repro exists**, contrary to "needs the router-level pair": `c05c_locked_load_repro.py` →
  `out_c05c_locked_load_repro.txt`. It has two parts: a load on a node locked to the ground by a tie and an arm, and
  a separate unloaded rod free only to spin about its axis. It raises `Unsolved`, with the spin as the mode, in 20 of
  20 random geometries. With the load moved to a live node it solves. It is an aicad solver issue, not OpenCascade.
- **The pinned reading** (from `out_03_loop_x.txt`'s load nodes) grounded **x.z.cap_a**, not the Z plate. cap_a's
  load node moved 4.7e-18mm; the plate's moved 1.9e-3mm and cap_b's 3.8e-3mm.
- **For the spec (§5, task 2):**
  - Judge "driven" against the loads' own size (|F| or ‖F‖·‖mode‖), not against max |g|.
  - Let `_free_part` / `_free_motion` see rotations, so a screw spinning about its axis is named as that.
  - Stop the spare fallback grounding a node that carries, or locks, a load: here one spare locked all three load
    entries.
  - `c05c` is the regression test.

### Missed

- **Both signs (spec line 179).** Each direction is applied with both signs because one-way contacts make the frame
  nonlinear. That doubles every solve count in Q2. If the tip check is linearised as the investigator proposes, a
  sign costs nothing, and the plan should say so.
- **Deciding terms (spec line 208).** On a straddle, each uncertain term is moved alone across its band. That is
  about 10 springs plus every banded joint, × 2 ends, per worst pose and direction, and none of it is in the per-pose
  estimate. Each swing changes one spring (rank ≤ 6). A low-rank update of the factor (Woodbury) would keep each
  swing to milliseconds; refactoring would cost ~0.05–0.08s each.
- **The reference classification's eigh** (1.3–3.3s a pose) is the largest single step left in the per-pose budget
  (claim 8). If the free-motion set is the same at every pose (the screws' spins), classify once and only re-project,
  or use a rank-revealing factorisation.
- **The 1e-6 relative test is the second mechanism bug** (above), separate from the `SINGULAR` cut that claim 11
  fixes. The reference-stiffness method's own load share (`09`'s ‖QᵀFr‖/‖Fr‖) is also relative to ‖Fr‖. It needs
  the same floor against |F|.
- **The rigid loop reading would also have been vacuous.** The investigator saw the spare grounding at the load entry
  only in the pinned bound. It happens in both.
- **The spec's own quote** in §Why, "the 23-part path is a mechanism ('x.z.rails[1] is free to turn about x')"
  (spec line 31), names a rail turning about its own axis, like the noise here. It should be re-checked against the
  real free motion before the spec cites it (plausible, not reproduced: that 23-part path was not re-run).
- **Sub-millimetre beams in long members** (base 0.15mm, Z plate and Z bed 0.5mm) are a conditioning source the
  stubby-block rule doesn't touch (claim 12). The plan's conditioning task should merge attach points closer than
  about a section depth, or put them on arms.
