# R3 feasibility: the Ritz plate superelement

Date: 2026-10-23. This is a measure-first probe. Nothing under `src/`, `tests/` or `examples/` was changed.

All scripts and their outputs are in `r3_feasibility/plates/`. Each number below names the script that printed it, by the file name of its `.out.txt`.

Every run used `OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1`. Threaded OpenBLAS on this shared 4-core box ran a 975-square Cholesky about 60× slower. Another agent's solver probe was running at the same time, so the wall times carry noise of about ±15%.

## Takeaway

**GO for the flat plates; NO-GO for the angles.**

Swapping the router's five flat plates for the superelement:
- removes the plate band;
- leaves a rigid-to-mean coupling spread of about 3% at the tip;
- converges in N by N 16;
- keeps exactly 6 rigid modes per element;
- costs about +2 to +6s on a cold build at N 16.

The four foot brackets are angles. They break the mid-plane assumption and make the frame IllConditioned, so they keep R2's band.

Tip bands, µm at 30N wood, stiff/centre/soft (`router_tip.out.txt`):

| | X | Y | Z |
|---|---|---|---|
| R2 | 34.7 / 111.6 / 186.0 | 30.7 / 60.0 / 88.9 | 23.7 / 64.8 / 101.4 |
| SE rigid N 20 | 48.4 / 84.4 / 116.2 | 31.7 / 59.2 / 85.8 | 38.3 / 51.9 / 57.1 |
| SE mean N 20 | 50.4 / 86.9 / 118.8 | 34.3 / 61.7 / 88.3 | 50.5 / 65.9 / 71.3 |

What the swap does to each axis:
- **Z** no longer straddles 100: the soft end falls from 101.4 to at most 71.3.
- **Y** is unchanged and still passes.
- **X** still straddles 100, at 48–119. What width is left comes from the non-plate terms; within the SE, the rigid-to-mean spread is 84.4 against 86.9 at the centre.
- **R2's stiff end was too stiff.** The Ritz rigid-coupled SE is a stiff-side bound, and it reads X 48.4 and Z 38.3 against R2's 34.7 and 23.7.

### The design as the spec should state it

1. **Element.**
   - Fields: Kirchhoff bending w plus plane-stress u, v. Each is a total-degree-N Legendre basis on the minimum-area bounding rectangle of the outline.
   - Basis: orthonormalised over the actual domain (eigen of the mass matrix, drop 1e-12 relative).
   - **N = 16 by default.** N 16 vs N 28 agrees within 1.3% on every tip number.
2. **Geometry from the B-rep.**
   - Mid-plane: between the two largest antiparallel planar faces.
   - Domain: the BRepMesh triangles of the side facing away from the largest face, projected onto the mid-plane.
   - Thickness at each Gauss point: the chord through the solid, Σ sign·height over the facing triangles. It captures pockets and bosses.
   - Integration: Duffy-collapsed Gauss per triangle, adaptive order clamp(q·h/L + 2, 2, N+3).
3. **Applicability gate.** A part is a plate only if volume / (area · t_nom) ≤ about 1.2. The angle reads 1.72 (`breakers.out.txt` §5). Otherwise the part keeps R2's band.
4. **Boss.** Cap the chord thickness at 2·t_nom, and report it as the soft side of the plate's own band (see item 5).
5. **Coupling.** Each attach node is a patch.
   - **Stiff end:** a group of ≥3 non-collinear screws couples **rigidly at the screw centres**.
   - **Soft end:** the **mean (RBE3) coupling**, using the washer ring and the screw centres.
   - Groups of 1–2 screws are always mean. Rigid rings lock.
   - Screws lying in the plate's plane get extra points at ±1.5d along their axes.
   - Nodes that share one patch (a drive nut seen at three poses) ride on one node through rigid arms.
   - A node that lies off the plate or off the mid-plane is carried by an exact rigid offset (|Δ| 1e-13, `breakers.out.txt` §4).
6. **Condensation and checks.**
   - Condense exactly through the SVD null space of the constraint rows. Do not use an augmented-Lagrangian or penalty "fast" path.
   - Project the six rigid modes out of the condensed K.
   - Assert: null count = 6, and |K·rigid|/|K| < 1e-12.
7. **Frame wiring.** The condensed 6n×6n Kq enters the frame as one member over its attach nodes, and the plate is no longer sliced.

## 1. Fixtures

Sources: `fixtures.out.txt` and `fixtures_patch.out.txt`. These used the raw Legendre basis with SVD condensation. The orthonormal basis gives the same numbers on full-rank cases (`quadrature.out.txt`, "condensation and basis options").

**(a) Corner patches, uniform load**, against 0.025507·q·a⁴/D.
- Mean, pinned: −0.00% to −0.01% for every N from 12 to 28 and every r from 0.1a to 0.005a.
- Rigid, pinned:
  - −6.84% at N 12, r 0.1a; −4.52% at N 28, r 0.1a.
  - −0.19% at N 28, r 0.005a.
  - This is genuine rigid-inclusion stiffening, and it vanishes as r → 0.
- Fixed corners (rotation held): −39% to −84%. The result depends on log r, and rigid-fixed does not converge in N. Full fixity of a point is not a well-posed Kirchhoff condition, so the spec should never hold a patch's rotation as the stiff bound.

**(b) Central point load** (Li et al.), against 0.039142·P·a²/D.
- Mean patch: −0.21% at N 20 and −0.08% at N 32 (rc 0.002).
- Rigid disc: −5.5% to −34% across rc 0.05 to 0.002 and N 16 to 32. It locks, and only creeps toward the answer as N rises.

**(c) SSSS, uniform load** (Batista), against 0.00406235: exact to 8 digits from N 16.

**Null space.** Corners plus a centre at N 20 give exactly 6 under 1e-10.
- Mean: |K·rigid|/|K| = 7.7e-14.
- Rigid: 2.6e-8 before the projection was added. Projection now brings every element to about 1e-16 (`router_tip.out.txt`).

**Screw-group patches** (`fixtures_patch.out.txt`):
- mean4 and rigid4 are identical, by symmetry.
- w converges in every case.
- The rotation under a point moment converges at s = 0.1a (0.1716 → 0.1735 from N 20 to 32). At s = 0.025a it does not (0.2251 → 0.2557). This is the Kirchhoff log singularity of a concentrated moment.
- The router's M5 groups sit at s ≈ 0.02–0.05a. Even so, the router's tip moves under 1% from N 16 to 28, because tip motion is not dominated by local patch rotation.

## 2. The router: plates and tip band, before and after

Source: `router_tip.out.txt`.

R2 bands 9 plate terms. Swapped, as five flat plates:
- `base`: 585×556×12;
- `left` and `x.mplate`: 15 × 160 × 343;
- `x.plate` and `y.plate`: 12mm plates with a 50mm boss, the chord running 1–62mm.

The 4 `brackets_*` are 40×50×45 angles and stay on R2's band (§5).

Convergence, SE mean, X soft: N 16 118.5, N 20 118.8, N 24 119.0, N 28 119.1. All three axes, both couplings: N 16 vs N 28 within 1.3%.

Each plate swapped alone, at N 20, rigid → mean:

| plate | X soft | Z soft | note |
|---|---|---|---|
| base | 178.4 → 180.0 | 68.5 → 80.6 | owns Z: 49–61% of the Z-centre energy |
| left | 145.6 → 145.7 | — | owns X with x.mplate |
| x.mplate | 145.7 → 146.0 | — | owns X with left |
| x.plate | 178.4 → 179.3 | — | |
| y.plate | — | 90.8 → 92.6 | Y soft 84.6 → 84.9 |

Energy shares at the X centre:
- R2: x.z.cutter 29%, left 18%, x.mplate 16%.
- SE: x.z.cutter 39%, left 13%, x.mplate 12%.

The remaining X width is the cutter, the x.bed and the rails, which are not plate terms.

All plates including the brackets, mean N 20: **REFUSED**. IllConditioned, with a spectrum low end of 7.8e-16 to 2.6e-14 against the cut of 1e-13. Each bracket's own Kq has a 7th eigenvalue of 1.6e-6 relative: a two-node, two-M5 angle misread as a plate 44mm thick.

## 3. Cost

Sources: `cost.out.txt` (unsliced, three repeats) and `router_tip.out.txt` (sliced).

| | shape (s) | of it, the SEs (s) | solve_loop (s) |
|---|---|---|---|
| R2 | 17.9 / 17.9 / 20.6 | — | 10.7 / 10.4 / 11.6 |
| SE mean N 16 | 19.2 / 20.8 / 22.2 | 6.4 / 6.3 / 7.1 | 5.5 / 5.8 / 6.8 |
| SE mean N 20 | 26.4 / 28.2 / 29.4 | 13.8 / 13.4 / 14.1 | 5.7 / 6.3 / 6.5 |

**Shape:**
- N 16 adds +1.3 to +2.9s. Dropping R2's slicing pays back most of the 6–7s the superelements cost.
- N 20 adds +8.5 to +10.3s.
- N 28 is 72s against 19s (`router_tip.out.txt`).

**solve_loop is noisy between processes.**
- In `router_tip.out.txt`, R2 took 3.0s against 5.5–6.2s for the SE runs.
- In `cost.out.txt`, R2 took 10.4–11.6s against 5.5–6.8s.
- Bound it as −5s to +3s.

**Net on the router's ~78s cold build:** about +2 to +6s at N 16, and +9 to +13s at N 20. Both tip checks share one loop, so the shape is paid once.

Where the time goes (`router_tip.out.txt`, N 20):
- Assembly dominates: base 4.4s, x.plate 2.5s, y.plate 2.2s, left 1.5s, x.mplate 1.0s.
- Condensation: 0.03–0.09s.
- Geometry: ≤ 0.21s.
- Assembly scales as Gauss points × coefs²: base N 16 has 33k points and 459 coefs; N 28 has 54k and 975 coefs.
- Adaptive quadrature already cuts points 1.3× to 3× with no change in results (≤ 0.002%, `quadrature.out.txt`).

Further speed, if needed, by order of payoff:
- cache Kq per (part geometry hash, N, E, ν);
- sum-factorise the bending products;
- run assembly in float32 with a refinement step.

## 4. Interplay with the mechanism test

Source: `router_tip.out.txt`.

**Per element:**
- null exactly 6;
- the 7th eigenvalue is 2e-3 to 6e-2 relative (`low` columns);
- |K·rigid|/|K| between 1e-17 and 4e-16.

The SE cannot inject a spurious free motion or hide a real one.

**Frame reference spectrum at pose 0, low end:**
- R2: 1.29e-10.
- SE rigid N 16: 1.18e-11, the lowest, still 100× above the 1e-13 cut.
- SE rigid N 20: 6.6e-10.
- SE mean: 9.3e-9.

Mechanisms are read only at the pinned outer bound, as in R2.
- R2 reads "x.mplate moves freely".
- With the SEs, that reading moves to the banded brackets ("brackets_l[0] / brackets_r[0] moves freely"), because the bracket is now the only banded member at those joints.
- The verdicts are unchanged: X and Z are "mech" at the pinned bound in both.

**Rigid-ring locking.** Rigid washer rings on 1–2-screw groups locked: a near-null mode, and the frame refused (`router_tip_rings_N16.out.txt`). Groups of fewer than 3 screws must use mean coupling.

**Fast condensation.** The "fast" augmented-Lagrangian condensation gave spurious modes on the base at N 16 (`router_tip_fast_N16.out.txt`). Use the SVD.

## 5. What breaks

Source: `breakers.out.txt` unless named otherwise. Supports are 4-screw groups, load 100N and 10 N·m, 6061.

- **B-rep pipeline vs the tensor rectangle:** identical to every printed digit.
- **Large holes.**
  - Ø120 hole: w within 0.1% and θ within 0.7%, N 24 vs 28.
  - 200×100 window: 0.3% and 0.7%. By N 32 both are within 0.3% and 0.8%.
- **L-shape** (re-entrant corner):
  - mean: w +0.2%, θ +1.9% at N 28.
  - rigid: w +1.3% at N 28, +0.8% at N 32.
  - It converges, slowly.
  - With the raw basis, the L lost rigid modes (null 3 or 5, `quadrature.out.txt`, run before the projection). The orthonormal basis plus rigid projection fixed it: null 6 in `breakers.out.txt`.
- **Pocket** (5mm, floor 7mm): N 32 w +0.1%, θ +1.8%. Fine.
- **Boss** (Ø50×40 on 12mm): not converged.
  - Uncapped: +6.6% at N 32. `boss.out.txt`: 3.19 → 3.82µm from N 16 to 44, still creeping.
  - The Ritz value is stiff-side, and a full-thickness Kirchhoff section through a 52mm boss is too stiff.
  - Capped at 2·t: 4.59µm, converged to 0.2% at N 40–44.
  - Capped at 1.5·t: 5.27µm.
  - The true value lies around 4.0–4.6µm. **Spec: cap at 2·t; report the uncapped value as the plate's stiff side.** On the router, x.plate and y.plate carry such bosses, and their tip effect is ≤ 2% (above).
- **Off-mid-plane node:** an exact rigid offset, |Δ| 1e-13 (§4).
- **Angle** (50×40×8×40): the mid-plane is taken between the 2000 and 1680mm² faces. The second leg reads as a 44mm-thick strip, and volume/(area·t) is 1.72.
  - Wrong physics, and it is what made the router's all-plates run IllConditioned (§2).
  - Gate it out (Design 3).
  - A folded-plate or multi-panel SE is a later milestone.

## Decisions the spec should take

1. **Coupling band.** Rigid-at-screw-centres (≥3 non-collinear screws) is the stiff end; RBE3-mean is the soft end. Never hold a patch's rotation, and never use a rigid washer ring or disc: they lock.
2. **N = 16 fixed**, with N 24 as an opt-in "verify" order. Do not make it adaptive in N, which costs too much.
3. **Condensation by SVD only**, plus the orthonormal basis, rigid projection, and the null-6 and |K·rigid| asserts.
4. **Plate gate:** volume / (area·t_nom) ≤ 1.2, two antiparallel planar faces, and the two largest faces covering ≥ 80% of the part's planar area. Otherwise keep R2's band.
5. **Boss cap:** 2·t_nom.
6. **Slicing:** plates that become SEs are no longer sliced into beams. That is where the cost is paid back.
7. **Shared-patch nodes** (drive poses) ride on one node via rigid arms. Screws lying in the plate's plane get ±1.5d axial points.
8. **Mechanisms:** unchanged. They are read at the pinned outer bound.
9. **Single-threaded BLAS** inside the SE assembly (threadpoolctl or an env guard), or a Kq cache.

## Risks

- **Cost.** At N 16 it fits a budget of about +6s. At N 20 it is +9 to +13s. A bigger or holed part, or a second machine with more plates, could take it past the budget. Mitigation: a Kq cache keyed on the geometry hash. A cache hit costs ~0.
- **Boss and thick features** converge slowly, and the 2·t cap is a modelling choice, not a convergence result. A part that is mostly boss should fail the gate.
- **Threaded BLAS** is 60× slower on a shared box. The SE makes the dense linear algebra larger, so the guard is mandatory.
- **Concentrated moments.** Rotation under a small screw group does not converge in N (log singularity; s = 0.025a still +4%/step at N 32). Tip numbers are insensitive today; a part loaded mainly by a moment at a small group would not be.
- **Locking.** Rigid rings, rigid discs and held rotations all lock, by 13% to 84% in the fixtures. The coupling rules must be enforced by code, not left to the user.
- **Angles and folded parts are out of scope.** The brackets stay banded, and they are now the members the pinned-bound mechanism reading names. A folded-plate SE is the follow-up.
- **The X band stays wide.** The SE fixes the plate term only: X is still 48–119µm, around the 100µm line. Narrowing it needs the cutter, x.bed and rail terms, not more plate work.
- **Monkeypatched integration.** The probe hooked `frame._members`, `_node_stiffness`, `_bent`, `tip._motion`, `_joint`, `build_member`, `connections.graph` and `tip._drives`. The real implementation needs a first-class "superelement member" in the frame, with its energy shares, slicing exemption and `kept` entries designed in rather than wrapped.
