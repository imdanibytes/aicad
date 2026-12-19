# R3 feasibility: the section solve, Dunkerley's bound, the kinematic reference

Measured 2026-10-23 on master `07c99c7` (Python 3.13.16, numpy 2.5.3), nothing in `src/`, `tests/` or `examples/` changed. The scripts and their outputs are in `r3_feasibility/solver/`, and every number below names the script that printed it. Timings were taken on a shared machine: other agents held the load average at 2 to 10, so wall times are upper bounds (`uptime` read 9.7 during the router build).

## Takeaways

**A. The warping-function section solve: go, with a geometry cache and a skip rule.**
- `sectionproperties` 3.10.2 installs and runs on 3.13 and on 3.14.6. It imports in 0.6s and takes 0.05 to 0.4s a section for J within 1%.
- On textbook shapes today's class J is within −6% to +2% of FE.
- On the router's real loop slices it is 0.71× to 1.73× FE. The misses on the unsafe side are:
  - non-rectangular regions read "solid" through Roark's equivalent rectangle, up to +73%;
  - the drawn T-slot's open wall, +10%.
- The design to specify:
  - Solve J, C_w and the shear centre by FE on every slice that is not a plain rectangle or a round or annulus.
  - Mesh at area/400.
  - Cache the result by the normalised polygon (centroid at the origin, 1µm, mirror-folded) in a persistent on-disk cache.
- The router's loops slice 689 regions, of which 241 are distinct, 204 up to a mirror, and 110 need FE. That is about 30 to 45s cold, over the build budget, so it has to come from a persistent cache or be budgeted explicitly.
- Warping credit goes to open thin-walled members only, as a band whose stiff end is the Vlasov factor and whose soft end is St Venant alone. It is large for the router's X bed U, ×0.37 at 500mm.

**B. Dunkerley's lower bound: go, and report the lumped model's exact first mode too.** The same unit-load columns that give Dunkerley give the full mass-point compliance matrix F, and the exact first mode of the lumped model is λ_max(M½FM½), a 102×102 eigenproblem on the router. On the router:
- Dunkerley: 16.4 to 17.9Hz.
- Exact lumped: 23.3 to 25.7Hz.
- Rayleigh as reported: 32.2 (Z) to 91.6 (Y).

The true first mode of today's lumped model is therefore **under the research's 30Hz flag at every pose**, where Rayleigh alone clears it. Specify: report the exact lumped mode, bracketed by Dunkerley and Rayleigh. `low-first-mode` is a spec decision, below.

**C. The kinematic reference: go on the global-length scaling, not the per-beam one. It empties the grey band.**
- **Scaling:** each beam's stiffness on the reference is s·D·P·D, where P projects off its six rigid motions in coordinates with rotations × ℓ. ℓ must be one global length (the median beam length). Per-beam ℓ made a real frame's reference itself ill-conditioned (the Y drive path in `holds`).
- **Hard cases:** every load's reach of rounding falls from up to 1.25e-3 to at most 1.4e-9. Every load the tests call `Undecided` or `ill-conditioned` gets a decided verdict that matches a 50-digit check.
- **The router:** no verdict changes. Its reach falls from 5.7e-10 to 7.5e-11, and its gap grows from 5.5e5 to 9e7.
- **Tests:** 6 of the 81 tests in the 11 conditioning-related test files change outcome (listed under C's numbers). The Hypothesis properties under `ci` all pass.
- **Cost:** 0.05s to build the reference for the router loop's 182 beams, and +0.5s on its `Linear` init. Classification costs the same as today.
- **What it leaves open:** `REACH_CAP`, `FREE_LEAK` and the `Undecided` machinery become dead weight. A new question replaces them: how accurate is the finite solve on the true K? 1000 × 1.0 to 1.2mm wires read finite to 3e-5 to 6e-5 of 50 digits (κ 2e12 to 4e12). 0.5mm wires fall to the relative-cut fallback and read "mechanism", a false mechanism.

---

## A. The warping-function section solve

### A1. Install, import, solve time, convergence

| | value | script |
|---|---|---|
| `sectionproperties` / shapely / scipy / cytriangle | 3.10.2 / 2.2.0 / 1.18.1 / 3.0.2 on 3.13.16; the same versions on 3.14.6 (40 packages, matplotlib and jedi among them) | shell checks in this session (see A's risks) |
| import (`sectionproperties.analysis`, `.pre.geometry`, shapely) | 0.61s (warm), 0.69s; 2.97s cold on 3.14 | `a_sections.py`; `uv run --python 3.14` check |
| solve time a section, J within 1% of the finest mesh | 0.023 to 0.30s (64 to 633 elements) | `a_sections.out` |
| mesh needed for 1% | area/50 for most shapes; area/200 for the drawn T-slot (5.3mm² on 1064mm²) | `a_sections.out` |
| area/200 against area/400, 241 router sections | at most 0.32% apart | `a_router.out` |
| router sections at area/400 | median 0.41s, max 2.12s, median 636 elements (loaded machine) | `a_outliers.out` |

J converges from above: a coarse mesh is stiff, which is the unsafe side. Convergence of the drawn T-slot without a bore, mesh area → J (`a_sections.out`): 21.3mm² +2.14%, 10.6 +1.65%, 5.32 +0.76%, 2.66 +0.32%, 1.33 +0.16%, 0.665 +0.05%, 0.333 (reference) 29,735mm⁴. The 1,252 to 5,041-element meshes take 1.4 to 4.7s, so a mesh finer than area/400 isn't worth it.

The OCCT face is converted to a shapely polygon by `occ_poly.polygon`: each wire walked in order, arcs split to a 5µm sagitta, other curves into 64 pieces. The areas agree with OCCT's to 0.02% (e.g. a round tube at 113.06 against 113.10, `a_sections.out`). All 689 router slices converted, none failed (`a_router.out`).

### A2. FE J against today's class J (`a_sections.out`)

| shape | today's class | today J mm⁴ | FE J mm⁴ | today/FE | C_w mm⁶ | shear centre off the centroid |
|---|---|---|---|---|---|---|
| rect 40×10 | solid (Roark) | 1.123e4 | 1.123e4 | 1.000 | 3.43e5 | 0 |
| square 20×20 | solid (Roark) | 2.253e4 | 2.249e4 | 1.002 | 8.60e3 | 0 |
| round tube 20/16 | round | 9274 | 9264 | 1.001 | 0 | 0 |
| square 20 round an 18 bore | closed (Bredt, ∮ds/t) | 1.107e4 | 1.105e4 | 1.002 | 1.96e4 | 0 |
| square tube 20×20×1.5 | closed (Bredt) | 9716 | 9890 | 0.982 | 770 | 0 |
| angle 40×40×3 | open wall | 672.1 | 682.5 | 0.985 | 8.47e4 | 13.5mm (9.54, 9.54) |
| channel 50×25×3 | open wall | 818.4 | 841.4 | 0.973 | 6.39e6 | 14.5mm |
| tee 40×40×4 | open wall | 1526 | 1617 | 0.943 | 1.22e5 | 9.15mm |
| slit tube 20/16, 1mm slit | open wall | 145.4 | 144.9 | 1.004 | 8.32e5 | 17.6mm |
| router X bed U 120×53, plain station | open wall | 6.134e5 | 6.063e5 | 1.012 | 1.79e9 | **30.0mm** |
| drawn T-slot 40×40, no bore | open wall | 3.271e4 | 2.973e4 | **1.100** | 6.72e6 | 0 |
| drawn T-slot 40×40, Ø8 bore | open wall (held, R2) | 3.271e4 | 2.933e4 | **1.115** | 6.72e6 | 0 |

- The drawn T-slot's open-wall J, R2's safe choice, is **10 to 11.5% stiffer than its own FE J**. It is on the unsafe side, though far from Bredt's 7.61cm⁴. The FE figure, 2.93cm⁴ bored, matches the R2 spec's "at least 2.56× its own J by a Prandtl solve" (7.61/2.56 = 2.97). item's 1.88cm⁴ stays the maker's figure for the real profile.
- **The router's own loop slices** (`a_router.out`, `a_outliers.out`; 241 distinct, every one solved):

  | class | sections | today/FE | over 1.10 | under 0.90 |
  |---|---|---|---|---|
  | solid | 173 | 0.987 to **1.727** (median 1.000) | 35 | 0 |
  | open | 64 | **0.707** to 1.243 (median 0.992) | 7 | 24 |
  | closed | 4 | 0.943 to 1.003 | 0 | 0 |

  The worst unsafe ones are solid regions that are not rectangles, read through Roark's equivalent rectangle:
  - y.bed, 1934mm², at 1.727 (2 stations);
  - x.z.bed, 1701mm², at 1.581, and 1657mm² at 1.500;
  - x.bed, 1554mm², at 1.295.

  The open walls are 0.71 to 0.89 on x.z.plate, x.bed and y.bed (safe side), and 1.18 to 1.24 on x.plate and y.plate (unsafe side).
- Per part (`a_router.out`), the today/FE range:

  | part | today/FE |
  |---|---|
  | base | 0.998 to 1.025 |
  | x.bed | 0.867 to 1.295 |
  | y.bed | 0.883 to 1.727 |
  | x.z.bed | 0.886 to 1.581 |
  | x.z.plate | 0.707 to 1.190 |
  | x.plate | 0.987 to 1.240 |
  | y.plate | 0.995 to 1.243 |
  | brackets_l, brackets_r | 0.943 to 1.139 |
  | left, x.mplate | 0.997 to 1.097 |
  | x.z.cap_a | 0.990 to 1.150 |

### A3. Distinct sections on the router's two tip_ok loops

| | count | script |
|---|---|---|
| slices `region()` read while `tip.build_loop` built the loops (both checks, every station; the two checks share one loop) | 689, over 15 parts | `router_probe.py` → `a_router.out` |
| distinct geometries (centroid at the origin, 1µm, normalised) | 241 | `a_router.out` |
| distinct up to a mirror | 204 | `a_skip.out` |
| of those, plain rectangles (Roark exact) | 94; **110 left for FE** | `a_skip.out` |
| FE over all 241 | 116.0s at area/400, 60.8s at area/200 (load 2 to 10) | `a_router.out` |
| FE over the 110, estimated from the measured medians (0.25 to 0.41s) | about 27 to 45s | `a_skip.out`, `a_outliers.out` |

The router's cold build is 78s, and R2 added 21s against a 30s budget. Even the 110 are over any reasonable per-milestone budget if solved on every cold build. Sharing is already 2.86× (689 → 241). A persistent cache keyed by the normalised polygon makes it a one-time cost per geometry.

### A4. C_w and the Vlasov factor (`a_vlasov.out`, 6061: E 69GPa, G 26GPa)

The prompt's 1 − tanh(kL/4)/(kL/4) is a torque at mid-span of a member fixed at both ends, warping restrained at both: the gantry with the Z stage mid-beam. For a torque at one end of a member restrained at both ends, use kL/2. k = √(GJ/(E·C_w)).

| section | C_w/J mm² | 1/k mm | mid-span L 200 / 300 / 500 / 700 | end torque L 200 / 300 / 500 / 700 |
|---|---|---|---|---|
| drawn T-slot 40×40 (bored) | 229 | 24.7 | 0.524 / 0.673 / 0.803 / 0.859 | 0.754 / 0.836 / 0.901 / 0.930 |
| router X bed U 120×53 | 2950 | 88.5 | **0.094 / 0.186 / 0.372 / 0.514** | 0.282 / 0.449 / 0.649 / 0.747 |
| channel 50×25×3 | 7600 | 142 | 0.039 / 0.084 / 0.197 / 0.316 | 0.138 / 0.258 / 0.465 / 0.600 |
| slit tube 20/16 | 5740 | 123 | 0.051 / 0.107 / 0.243 / 0.373 | 0.173 / 0.310 / 0.523 / 0.650 |
| angle 40×40×3 | 124 | 18.1 | 0.640 / 0.758 / 0.855 / 0.896 | 0.819 / 0.879 / 0.927 / 0.948 |
| tee 40×40×4 | 75.3 | 14.1 | 0.718 / 0.812 / 0.887 / 0.919 | 0.859 / 0.906 / 0.943 / 0.960 |
| square tube 20×20×1.5 (closed) | 0.078 | 0.46 | 0.991 to 0.997 | 0.995 to 0.999 |

For an open section like the X bed U the restrained-warping term dominates: the twist is ×0.37 of St Venant's at the 514mm beam's length (mid-span torque). But it holds only if the ends really stop warping, and the X bed's ends are four M5 into the uprights. So it is a band, not a credit. For an angle or a tee, thin-wall theory gives C_w ≈ 0, and the FE's small figure is a thickness effect. For solids (a 40×10 rectangle reads 0.82 at 200mm) 1-D Vlasov theory is not the right model, so they get no credit.

### A: decisions the spec should take
1. **Where FE replaces the class.** Every slice except a plain rectangle (4 vertices), a circle or an annulus. That covers the non-rectangular solids (the +73% misses), every open wall and every closed cell. Keep the class J as the fallback when the conversion or the solve fails, and label it.
2. **The drawn T-slot.** Today's open-wall hold reads 10 to 11.5% over its own FE J. With FE in, drop the hold and read FE. Keep `Extrusion` with the maker's It as the recommended path, since a drawn profile is simplified (R2 §10).
3. **Mesh.** Max triangle area/400, which agrees with area/200 to 0.32% over 241 sections. Or a two-mesh Richardson check if the cost allows.
4. **The cache.**
   - Key: the normalised polygon's WKB, with the centroid at the origin, coordinates to 1µm, and mirror-folded.
   - Persistence: on disk, beside the check cache, so a cold build of an unchanged design pays nothing.
   - Budget: state one for a cold cache. About 30 to 45s on the router as measured, and 2 to 3× less on an idle machine.
5. **Warping credit.**
   - Applies to open thin-walled members only.
   - It is a band: St Venant alone at the soft end (warping free), and the Vlasov factor at the stiff end only where both ends are joined by a spread pattern.
   - The load form (mid-span or end) comes from where the loop's torque enters the member.
6. **The shear centre.** FE gives it, and the X bed U's is 30mm off the centroid. Today's beam sits on the centroid line, so a transverse load on an open U couples into torsion that the frame never sees. The spec must choose: model the shear-centre offset (an eccentric beam, a larger change), or name it as an omission with a break-even.
7. **The dependency.** `sectionproperties` as an optional extra (`aicad[fea]`) with the class J as the fallback, or a required one. A numpy-only finite-difference Prandtl and warping solve is the alternative if the 40-package tree (scipy, matplotlib, cytriangle) is unwelcome.

### A: risks
- **Dependency weight and platforms.** 40 packages, cytriangle among them, a compiled wheel. Checked here on linux x86-64 only, for 3.13 and 3.14. macOS arm64, the user's Mac, is unchecked.
- **Cold-cache cost.** It sits on top of the router's 78s build, so without persistence it busts the budget.
- **Today's figures move.** The router's tip_ok numbers will move once FE replaces the class: x.bed's open sections stiffen about 11%, while some x.bed and y.bed stations soften by up to 42%. The docstring pins and the help sample report (`test_the_docstrings_tip_numbers_are_the_builds`) will need re-pinning.
- **Warping credit can be unconservative** if end restraint is assumed where the joint doesn't provide it. Hence the band.

---

## B. Dunkerley's lower bound for the first mode

### What was done
`router_probe.py` patches `tip_report._first_mode` during one cold build of the router's two checks. At each check's 9 poses it does the following:
- **Lumping:** the moving parts' masses are lumped exactly as `_first_mode` lumps them: 34 parts, 15.93kg, each at its centre at that pose, on its nearest own node, carried rigidly.
- **Unit loads:** 3 per mass point (102 columns) on the same `Linear` reduction: band centres, the cutter at its own stiffness (`own=True`), the work held. The lift-off rule is not applied, because a unit load's sign is arbitrary.
- **From the unit-load columns:** F (102×102, symmetrised), Dunkerley's ω² ≥ 1000/Σmᵢ·trace(Fᵢ), and the lumped model's exact first mode, 1000/λ_max(M½FM½).
- **Beside them:** the kernel's own Rayleigh per direction at each pose.

### Numbers (`b_modes.out`, from `router_modes.json`)

| check, pose (x, y, z) | Dunkerley Hz | exact lumped Hz | Rayleigh x / y / z Hz |
|---|---|---|---|
| wood, −150, −150, −40 | 16.4 | 23.3 | 37.3 / 76.8 / 32.2 |
| wood, −150, 0, −40 | 17.0 | 24.2 | 38.2 / 79.6 / 34.4 |
| wood, −150, 150, −40 | 16.7 | 23.5 | 37.7 / 83.2 / 32.4 |
| wood, 0, −150, −40 | 17.3 | 25.0 | 37.6 / 84.9 / 44.5 |
| wood, 0, 0, −40 | 17.9 | 25.7 | 38.5 / 87.6 / 47.0 |
| wood, 0, 150, −40 | 17.6 | 25.0 | 38.0 / 91.6 / 44.6 |
| wood, 150, −150, −40 | 16.6 | 23.6 | 38.3 / 76.8 / 32.7 |
| wood, 150, 0, −40 | 17.2 | 24.6 | 39.1 / 79.5 / 34.9 |
| wood, 150, 150, −40 | 16.8 | 23.8 | 38.6 / 83.2 / 32.8 |
| aluminium (same poses) | 16.4 to 17.9 | 23.3 to 25.7 | 37.3 to 39.1 / 76.4 to 91.0 / 32.3 to 47.0 |

- The report's own lines are unchanged: Rayleigh ≤ 37.7 (X), 84.9 (Y), 32.2 (Z) for wood, and 37.6 / 84.5 / 32.3 for aluminium (`router_probe.out`).
- **The bracket holds everywhere:** Dunkerley ≤ exact ≤ min(Rayleigh). Rayleigh's static-shape guess is 38% over the exact lumped mode at the Z-worst pose (32.2 against 23.3).
- **Which masses dominate Dunkerley's sum:** x.z.bed 23 to 24%, x.z.spindle 12%, x.plate 11%: the Z stage on the gantry. The per-axis trace sums (information only, not bounds) are 24.5 to 25.6 (x), 29.4 to 31.1 (y), 33.5 to 43.5Hz (z) (`b_modes.out`).
- **Cost:**
  - In the probe: 34.5s over 18 poses, 0.70 to 2.8s a pose for wood and 5 to 10s for aluminium, while the machine was most loaded (`router_probe.out`). Each pose re-factorises and computes every beam's energy for all 102 columns.
  - The kernel's Rayleigh: 1.21s in all.
  - A lean version: reuse the shape solve's factor, back-substitute only, at the report's worst poses only (3 a check). Estimated under 1s a check, not measured.

### What the bound assumes
- **The frame is grounded at the work.** The loop holds the work part (`Loop.fixed`), so the mode is the tool against a rigid work, base and floor. The base on its feet and the bench are not in it.
- **Only the moving parts' masses.** The stationary frame's mass (uprights, the X bed beam, the base) is left out. So is every part's rotary inertia: the Z stage's, the spindle's, the plates'. Each omission makes the true mode lower still.
- **Omitted compliances make it lower still too:** the spindle's nose, the motors' holding stiffness, the work. So do the band's soft end and anything taken rigid ("rigid: a block").
- **Linear, at the band centres, the lift-off rule not applied.** At a band's soft end every figure falls.

### B: decisions the spec should take
1. **What to report.** The lumped model's exact first mode, with Dunkerley and Rayleigh as its bracket: "first mode 23.3Hz (lumped; Dunkerley 16.4 ≤ f ≤ Rayleigh 32.2)". The eigen-solve is free once F exists. Report it at the band centres, and perhaps at the soft end too.
2. **`low-first-mode`.** It warns today only when Rayleigh is under 30Hz, so the router passes. On the exact lumped mode, or on Dunkerley, it warns on the router at every pose. The flag must be restated: which figure is compared with 30Hz, and is it a warning or info? Any choice other than Rayleigh needs an allow (with a reason) on the router, or a design change.
3. **Which poses.** Each direction's worst pose only (≤ 3 a check), or all 9. Budget it. The lean version has no measured cost yet.
4. **Mass completeness.** Whether to add the stationary loop parts' masses (they move under the cut), and rotary inertia (a 6×6 lumped mass a part). Both lower the figure and both are cheap with F in hand.

### B: risks
- **Rotary inertia** of the Z stage (tall, offset) is likely significant. The lumped figure is an upper bound of the true one in that respect.
- **Dunkerley's gap** to the exact mode is 30% here (16.4 against 23.3). Reporting Dunkerley alone would read as a 30% under-estimate, so report the exact mode.

---

## C. The kinematic reference for the mechanism test

### What was prototyped (`kin.py`, installed by monkeypatching)
- **Beams.** Each beam's 12×12 is replaced on the reference by s·D·P·D:
  - P = I − QQᵀ, where Q spans the beam's six rigid motions in q = D·x coordinates;
  - D = 1 on translations and ℓ on rotations;
  - s = 1.

  Since null(D·P·D) = N for any positive D, the reference has exactly the true frame's free motions.
- **Springs** keep `reference()`, each nonzero row at the kinematic members' node stiffness (`_node_stiffness` on the kinematic elements).
- **What the patch touches:**
  - `_node_stiffness`, which returns the kinematic node stiffness and stashes the kinematic K;
  - `_add_springs`, where a reference built with `ks` sits on the kinematic K;
  - `Linear.__init__`, which keeps Zᵀ·K_kin·Z;
  - `Linear._classified`, which classifies on it.
- **Untouched:** `solve` and `Linear` without springs still use E1's relative cut (no reference). The physical solve (`_hold`, `_spd_solve`) is untouched.
- **Three scalings of ℓ:**
  - "own": each beam's length;
  - "global": the median beam length;
  - "unit": 1mm.

### C1. The hard cases (`c_cases.py`; `c_cases_own.out`, `c_cases_global.out`)

Selected rows; the outputs list every load. The work is per unit of the free motion at the load, as `verdict` takes it. Reach is `_Free.bound`/|F|.

| case | today | kinematic (global) |
|---|---|---|
| I1 slender repro, 1000×8 | 1 free, softest real 1.2e-10, gap 5.4e5; reach ≤ 7.8e-7; 1 mechanism + 3 finite | softest real 7.6e-3, gap 2.0e13; reach ≤ 3e-12; same verdicts and readings |
| hair 1000×0.5, free about x | **ill-conditioned** (softest 2.6e-15, 1.1e-12: no gap) | 1 free, gap 3.8e13: 3 finite (3.48, 2.27e8, 2.27e8mm), the moment a mechanism |
| wires 1000×1.2 / 1.0, root free along x | **ill-conditioned** | the x load a mechanism; across, finite 6.86e6 / 1.42e7mm |
| 1000×2, root free along x | across: **Undecided (capped)**, reach 3.6e-4 | finite 8.89e5mm, reach 3.5e-12 |
| sound 1800×2, turned, no free joint | **ill-conditioned** (6.5e-14, 7.8e-14) | 0 free: finite 0.286 to 3.9e6mm |
| 1000×2 slide, 3e-3 toward it | **Undecided (grey)**: work 1.22e-3, reach 3.6e-4 | **mechanism**: work 3.0e-3, reach 3.5e-12 |
| turned chain 1805×6.5, loads 1, 2 | **Undecided (grey)**: work 2.2e-6 / 4.0e-6, reach 1.2e-3 | finite 3.80e4 / 4.32e4mm; work 1.5e-9 / 1.4e-9, reach 2e-8 ("own") |
| SLENDER_SLIDES (6 cases) | 5 Undecided, 1 mechanism | 6 mechanism, work = the drive exactly (3e-3 … 1e-5) |
| hidden (A3rr I1), 1666×5.15 | **Undecided (capped)**: work 7e-17 on today's Q, reach 5.5e-5 | **mechanism**: work 1.37e-5 on the exact Q |
| crit ± rod; arm of 100 nodes; armed with two rods | mechanism / finite as today | unchanged |

- **Load outcomes changed in either solver:** 27 (both scalings).
- **Today's and the kinematic free spaces lie apart by** sin 1.6e-16 to 9e-6. The largest gaps are where today's grey band was: the hidden case at 9e-6, and the turned chain at 5.7e-6.
- **Largest reach over every load:** 1.4e-9 with global scaling, 2.35e-8 with own (the turned chain). DRIVEN is 1e-6, so **the grey band is empty**.
- **The least driven work** is 3e-6, the arm's true drive, found on both.

**Accuracy of the finite readings the kinematic reference lets through** (`c_accuracy.py`, `c_accuracy.out`; 50-digit mpmath on the same reduced K, its free space the kinematic count):

| case | κ off the free motions (Jacobi-scaled) | float error vs 50 digits |
|---|---|---|
| 1000×8 | 1.0e9 | 1e-9 to 1e-8 |
| 1000×3 | 5.3e10 | 1.2e-6 |
| 1000×2 | 2.7e11 | 4.4e-6 |
| 1000×1.2 | 2.1e12 | 6.4e-5 |
| 1000×1.0 | 4.3e12 | 3.4e-5 |
| sound 1800×2 | 3.5e12 | 3e-5 to 8.5e-5 on forces; **9.6e-3** on the moment's reading |
| turned chain, loads 1, 2 | 5.0e10 | 6.5e-5, 6.2e-5 |
| **1000×0.5** | beyond 1e15 | the held Cholesky fails (`SINGULAR` pivot) and the relative-cut fallback calls every load a **mechanism**: a false mechanism |

The mechanism question is settled exactly. The remaining limit is the physical solve's conditioning, which only bites past κ ≈ 1e13: wires under about 1mm a metre.

### C2. The router's loops (`c_router.py`; `c_router.out` "own", `c_router_global.out` global)
- One `Linear` (522 nodes, 182 beams, 1164 reduced dofs), 10 placements, 18 zero patterns, 371 solves.
- **Free motions:** the same count on every pattern. The free spaces lie sin 1.6e-8 to 3.9e-8 apart.

| | today | kinematic, global |
|---|---|---|
| softest real mode | 1.3e-10 | 2.8e-8 |
| least gap | 5.5e5 | 9.0e7 |
| undriven loads (990): work ≤ | 2.4e-10 | 3.9e-11 |
| undriven loads: reach ≤ | 5.7e-10 | 7.5e-11 |
| driven loads (36): work ≥ | 0.011 | 0.011 |
| patterns whose verdicts change | | **0** |

- **Cost:**
  - Building the kinematic K: 0.05s.
  - `Linear` init: 0.53 → 0.57s quiet ("own") and 1.07 → 1.60s loaded (global).
  - Classification: 0.15 / 0.16s a pattern quiet; 7.9 / 8.1s loaded. Same cost: one dense eigh either way.

### C3. Existing tests whose outcomes change (`c_pytest_kin_global.out`; "own" in `c_pytest_kin.out`, `c_pytest_holds_modes.out`)

The 11 files: `test_r2_linear_conditioning`, `test_r2_drive_per_load`, `test_r2_drive_gaps`, `test_fuzz_r2_conditioning`, `test_fuzz_r2_drive_per_load`, `test_fuzz_r2_drive_gaps`, `test_r2_linear_mechanisms`, `test_fuzz_r2_linear`, `test_fuzz_r2_springs`, `test_r2_springs` and `test_r2_h1_holds`. All are in `tests/structure/`, run under `ci`.
- **Global:** 6 failed, 75 passed (2m42s).
- **"Own":** 7 failed, 74 passed (12m20s, loaded).

1. `test_r2_linear_conditioning::test_an_ill_conditioned_frame_is_refused_…` (the 0.5mm hair, free about x). It is no longer `IllConditioned`: it reads finite, and the moment is a mechanism. The finite figures (2.27e8mm across) are absurd but honest. With κ > 1e15 this is the case that needs a solve-conditioning refusal.
2. `test_r2_drive_per_load::test_a_load_rounding_cant_place_is_refused_…` (1000×2, 3e-3 toward the slide). Not `Undecided`: a **mechanism** in both solvers, which is the right answer (it does 3e-3 of itself of work on the exact slide).
3. `test_r2_drive_per_load::test_an_undriven_load_rounding_puts_over_driven_is_refused_…` (the turned chain). Loads 1 and 2 read **finite**, 3.80e4 and 4.32e4mm, accurate to 6.5e-5 (C1), not `Undecided`. Load 3 is still a mechanism.
4. `test_r2_drive_gaps::test_a_drive_rounding_could_hide_under_driven_is_refused_…` (hidden). `['finite', 'finite']` instead of `['refused', 'refused']` in that test's `verdicts`. In `c_cases` the same load reads a mechanism in both solvers: work 1.37e-5 on the exact Q, the drive today's rounding hid.
5. `test_r2_drive_gaps::test_holds_refuses_a_load_it_cant_place_in_the_users_terms`. This test forces `FREE_LEAK` = 1e30 and `REACH_CAP` = 0, so it is still refused. But the "members it bends" now names carriages[0], carriages[2] and the plate, not the rails: `_Free.response` reads the **reference's** soft modes, which on a kinematic reference say nothing about physical softness.
6. `test_r2_h1_holds::test_an_ill_conditioned_drive_path_names_the_drive_parts_missing_from_it`. The Y path without its drive **passes** (with its "capacity unknown" lines), where today it is refused `ill-conditioned`. The rails' free slide is classified cleanly, and the load does no work on it.
7. "Own" scaling only: `test_r2_h1_holds::test_with_its_drive_parts_on_it_the_path_holds` **fails**. The kinematic reference itself is ill-conditioned ("7.8e-14 … bend y.bed, base, y.plate"), because per-beam ℓ² mixes 0.15mm and 500mm beams' rotational scales. Global and unit scaling pass it, so per-beam scaling is ruled out.

Not run: `tests/mech/test_r2_tip_conditioning.py` (it builds the weak router; heavy). Its assertions are margins over today's cut and gap, and C2 suggests they would only grow.

### C: decisions the spec should take
1. **Scaling.** One global ℓ, the median beam length (or the frame's size), never per-beam. Pin a property: the kinematic reference's softest real mode stays over 1e3·FREE_CUT on random frames. A chain of n kinematic beams softens as about n⁻⁴: the 100-node arm reads 3.5e-8 (`c_cases_*.out`), so about 1000 beams in series would reach the cut.
2. **What retires.**
   - With the reach at ≤ 1.4e-9, the following become unreachable on everything measured: `REACH_CAP`, `FREE_LEAK`, the `Undecided` grey refusal, and "ill-conditioned: no clear gap" on the reference.
   - Keep the gap test as a guard, since a kinematic reference with no gap means a modelling error.
   - Either delete `REACH_CAP` and `FREE_LEAK`, or keep them as asserted invariants.
3. **A new refusal in their place: the solve's conditioning.**
   - The trigger: when the held Cholesky on the true K fails its pivot test, or its κ passes about 1e13 (error over about 1e-3).
   - The verdict: refuse as "too soft to read" (`ill-conditioned`, naming the softest members from the true K's response). Today the relative-cut fallback calls it a mechanism instead.
   - The fallback stays only for band ends whose own null space is larger than the reference's (a member band zeroing a beam).
4. **"What it bends".** Name members from the true K's response (a back-substitution under the load), never from the reference's soft modes (C3 item 5).
5. **The tests.** The six above are re-stated by their new outcomes: 2 and 4 become mechanisms, 3 finite at stated accuracy, 1 the new conditioning refusal, 5 a re-worded member list, and 6 a pass, with the H1 "drive parts missing" hint kept for the case that is still refused.

### C: risks
- **Absurd but honest readings.** The 1.2 and 1.0mm wires now read finite deflections of km (6.86e6mm). That is honest, and the verdict check fails them on the target anyway, but help text that said "refused, rightly: wires" changes.
- **`holds` paths.** Behaviour moves on `holds` paths (C3 item 6): a path missing its drive may now pass where it was refused. That is right when the loads are square to the slide, but it removes the nudge H1 gave the after-probe.
- **The n⁻⁴ chain softening** is untested on long printed frames, such as a CoreXY's many short members.
- **Both solvers patched together.** `solve` and `Linear` must stay on one rule (R2's invariant). The prototype patched both, and the `ci` fuzz properties agreeing (`test_fuzz_r2_conditioning`, `_linear`, `_springs` all pass) is the evidence. The `fuzz` profile was not run.

---

## Scripts and outputs

| script | what it prints | output |
|---|---|---|
| `occ_poly.py` | an OCCT face as a shapely polygon; a sectionproperties warping solve and a convergence loop | (library) |
| `a_sections.py` | A1, A2, the C_w column | `a_sections.out`, `a_sections.json` |
| `a_vlasov.py` | A4 | `a_vlasov.out` |
| `router_probe.py` | one cold build of the router's two tip_ok checks, instrumented (A3's slices, B, C's Linear); 536.8s wall at load about 10 | `router_probe.out`, `router_sections.pkl`, `router_modes.json`, `router_linear.pkl` |
| `a_router.py`, `a_outliers.py`, `a_skip.py` | A3, A2's router table | `a_router.out`, `a_outliers.out`, `a_skip.out`, `a_router.pkl` |
| | the pickles (`router_sections.pkl`, `router_linear.pkl`, `a_router.pkl`) are not kept: binary, and `router_probe.py` and `a_router.py` write them again | |
| `b_modes.py` | B's table | `b_modes.out` |
| `kin.py`, `kin_plugin.py` | the kinematic reference (`KIN_MODE` = own, global or unit) and its pytest plugin | |
| `c_cases.py` | C1 | `c_cases_own.out`, `c_cases_global.out` |
| `c_accuracy.py` | C1's accuracy table | `c_accuracy.out` |
| `c_router.py` | C2 | `c_router.out`, `c_router_global.out` |
| pytest `-p kin_plugin` over the 11 files | C3 | `c_pytest_kin.out` (own), `c_pytest_kin_global.out`, `c_pytest_holds_modes.out` |
