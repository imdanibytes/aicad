# R3: the router's second stiffness pass — implementation plan

> **For agentic workers:** each task is one subagent's brief. Work test-first, one reviewed commit per task, on branch `claude/project-thread-3ismqv`.

**Goal:** Narrow the router's tip bands where R2 could only bracket them, and hold the model to a machine. Plates become Ritz superelements whose band is only how their patches grip. Sections are solved by `sectionproperties` instead of chosen by class, with warping as a band. The first mode is the lumped model's own, bracketed by Dunkerley and Rayleigh. The mechanism test classifies on a kinematic reference. `tip_ok(measured=)` takes a dial test, and `Bracket(stiffness=)` takes a coupon's. HTMCNC is reconstructed and its band read against its measurement.

**Architecture:** The frame solver (`aicad.structure.frame`) gains a kinematic reference (Task 1) and a multi-node element `Super` (Task 2). The plate's Ritz model is pure numpy (`aicad.structure.plates`, Task 3); the kernel reads its domain, thickness and patches from the B-rep and the connection graph (`aicad.kernel.plates`, Task 4) and wires it into `tip_ok`'s loop (`kernel.tip`). The section solve is the kernel's (`aicad.kernel.warping`, Task 5) behind `kernel.sections.region`, with a persistent store (`aicad.kernel.solve_store`) shared with the plates. Catalogue outlines are data in `aicad.parts` (Task 6). The first mode (Task 7) and calibration (Task 8) are `kernel.tip_report` and `kits.mech.tip`. HTMCNC is `examples/htmcnc` (Task 9).

**Tech stack:** Python 3.13/3.14, numpy, build123d 0.13 / OCP 8.0.1 (kernel only), `sectionproperties` 3.10 (new, required; the kernel only, imported lazily), `threadpoolctl` (new, required; the dense element work single-threaded), pytest and Hypothesis (`ci` and `fuzz` profiles).

**Spec:** `docs/superpowers/specs/2026-10-23-aicad-r3-router-stiffness-design.md` (binding). The feasibility studies and their probes: `docs/superpowers/research/research_notes/Router stiffness R3/r3_feasibility_plates.md`, `r3_feasibility_solver.md`, `r3_feasibility/`. The probes are working prototypes of Tasks 1, 3, 4, 5 and 7: read them before writing code (`plates/plate_se.py`, `plates/router_common.py`, `solver/kin.py`, the section and mode probes).

## Measured while planning (2026-10-23, master `07c99c7`)

From the two feasibility studies (each number's script is named there):
1. **Plates:** the fixtures within 0.1% under the mean coupling; N 16 to 28 within 1.3% at the router's tip; the router at 30N wood, stiff/centre/soft µm: R2 X 34.7/111.6/186.0, Y 30.7/60.0/88.9, Z 23.7/64.8/101.4; superelement (rigid to mean, N 20) X 48.4 to 118.8, Y 31.7 to 88.3, Z 38.3 to 71.3. Cost about +2 to +6s net on the cold build at N 16, single-threaded BLAS.
2. **Sections:** 689 slices on the router's loops, 241 distinct, 110 needing a solve (non-rectangular), 0.05 to 0.4s each at area/400; the class rules 0.71 to 1.73× the solve on the router's slices.
3. **First mode:** Dunkerley 16.4 to 17.9Hz, lumped 23.3 to 25.7Hz, Rayleigh 32.2 to 91.6Hz on the router.
4. **Kinematic reference:** reach of rounding from up to 1.25e-3 to at most 1.4e-9; no router verdict changes; 6 of 81 tests in the 11 conditioning files change (listed in Task 1); +0.05s build, +0.5s `Linear` init.
5. **The router's two tip_ok checks** build their loop and solve in about 56s with the build (`aicad test --only tip_ok`, cold, on this container), R2's measured about 10.5s a check.

## Decisions made while planning

1. **N 16 fixed** for the superelement; degree 24 only in tests.
2. **The store** (`aicad.kernel.solve_store`): one directory, `$AICAD_CACHE_DIR` if set, else the platform's user cache (`~/Library/Caches/aicad` on macOS, `$XDG_CACHE_HOME/aicad` or `~/.cache/aicad` elsewhere), subfolders `sections/` and `plates/`, one file per key (the sha256 of the normalised input and a solver version string, which includes `sectionproperties`' version for sections), written atomically (temp file and rename), read leniently (a corrupt or unreadable entry is a miss, never an error). `tests/conftest.py` sets `AICAD_CACHE_DIR` to a session temp dir so tests never touch the user's cache, and a test reads it cold. This is the one edit to `tests/conftest.py`.
3. **The router's numbers move in three tasks** (4, 5 and 6; 7 for the first mode). Each re-pins `test_the_docstrings_tip_numbers_are_the_builds`' figures and the router docstring's table from the build, and records before and after in its report. The router edit is additive: figures, words and allow rows, never its geometry.
4. **HTMCNC's assumptions are a commit of their own** (Task 9 step 1), made before the example exists, and never edited after its first `tip_ok` runs; the Outcome cites that commit.
5. **`Dial` lives in `aicad.kits.mech`** beside `tip_ok` (`mech.Dial(along=, moved=, force=, resolution=, at=None)`); `at=None` is the check's first pose.
6. **The kinematic reference keeps `ill-conditioned` as the one code** for both its forms (no clear gap; too soft to read), with distinct words and an `IllConditioned.reason` field. No new diagnostic code but `calibration-out-of-range` (Task 8).
7. **The section solve's fallback** (the conversion or the solve raising) is the class rule, its term labelled "the class rule (the solve failed: …)". It is never silent.
8. **Order:** 1 → 2 → 3 → 4 (the plate track), 5 → 6 (the section track; 5 may run beside 3), 7, 8, 9, 10, 11. Tasks 5 and 3 touch different files and may run in parallel worktrees; everything else is sequential.

## File structure

- **Pure, new:** `src/aicad/structure/plates.py` (Task 3); `src/aicad/structure/modes.py` (Task 7: Dunkerley, the lumped mode, Rayleigh's ordering).
- **Pure, modified:** `structure/frame.py` (Tasks 1, 2); `structure/member_bands.py` (Tasks 4, 6); `structure/tip_data.py`, `structure/stiffness_help.py`, `structure/help.py` (Tasks 7 to 10); `structure/joint_springs.py` (Task 8); `parts/frame.py`, `parts/frame_data.py` (Tasks 6, 8, 9); `kits/mech/tip.py`, `kits/mech/__init__.py` (Task 8); `diagnostics.py` (Task 8); `check_cache.py` (Tasks 4, 5, 8: the store is not the check cache, but `measured=` and `Bracket(stiffness=)` are keyed by value).
- **Kernel, new:** `kernel/solve_store.py` (Task 4, used by 5), `kernel/plates.py` (Task 4), `kernel/warping.py` (Task 5).
- **Kernel, modified:** `kernel/tip.py` (Tasks 4, 6, 8), `kernel/tip_report.py` (Tasks 4, 7, 8), `kernel/sections.py` (Task 5), `kernel/members.py` (Tasks 4, 6).
- **Examples:** `examples/router/parts/router.py` docstring and allows only (Tasks 4 to 7); `examples/htmcnc/` (Task 9).
- **Deps:** `pyproject.toml` and `uv.lock` (`sectionproperties`, `threadpoolctl`: Task 2 adds threadpoolctl, Task 5 sectionproperties).
- **OCCT:** `docs/superpowers/occt-issues.md` and `tests/occt/test_occt_07N.py`, IDs 070 to 079 only.
- **Docs:** main spec §4.2 for the new code (Task 8); `docs/guide/` pages the help tasks name (Task 10); the R3 spec's Outcome (Task 11). Not main spec §10, the roadmap or CLAUDE.md (the parallel rules: the merge commit only).

## Global constraints

From the spec:
- **Bands, not numbers.** Every new term has a kind, a source and a band. The superelement's band is its two couplings; a section's is its fixture error or its warping band.
- **Compute before you label, and fixtures decide trust** (spec Principles).
- **A reconstruction fixes its assumptions first** (Decision 4).
- **One solver:** `holds` and `tip_ok` share `aicad.structure.frame`; `solve` and `Linear` share one mechanism rule.
- Out of scope (spec §9): `holds` on superelements, folded plates, eccentric beams, chatter, FEA, the LongMill.

Project rules (R2's, kept):
- **Purity.** `aicad.structure`, `aicad.parts`, `aicad.kits` and the other `tests/test_meta.py` `PURE` layers never import OCP, `aicad.kernel` or `sectionproperties`. All geometry and the section solve are the kernel's. `aicad.structure.plates` is numpy only (and threadpoolctl).
- **Sourced or labelled.** Every number is a `Source`-backed value or labelled ("assumed:", "derived", "typical"). A task that finds a value missing from the research stops and reports it.
- **Messages name a fix that works.** No `!r` of a value in a model-layer message.
- **Errors.** Every refusal is an `AicadError` with a code at the user's line. A new code is in `aicad.diagnostics` and in main spec §4.2 in the same commit (`tests/test_codes.py`).
- **The check cache.** Every new declaration field is keyed by `check_cache.py` or listed uncached with its reason.
- **OCCT.** Probes run as `uv run python tools/quiet.py probe.py`. Every OpenCascade misbehaviour gets an entry in `docs/superpowers/occt-issues.md` with its Index row and a pure-OCP repro test `tests/occt/test_occt_0NN.py`, R3's IDs 070 to 079 (the next free is 070); a crash repro runs in a subprocess with the `crash` marker.
- **Old behaviour** is unchanged except where the spec changes it. Each task lists the existing tests it may change and why; a task that finds another existing test failing stops and reports it. Where a task's list says "re-pin from the build", the report gives every before and after.
- **TDD.** Failing tests first, seen failing, then the code, then seen passing.
- **Tests.** `uv run pytest <files> -q -p no:randomly`, each file named explicitly. **Never run the full suite in a task** (the controller runs it once, in Task 11). Each task commits Hypothesis properties under `ci` (about 25 examples, each file about 25s or less), named `test_fuzz_r3_*.py`. Share router builds through module-scoped fixtures.
- **CPU.** This is a 4-core container. At most two heavy processes at a time (a router build, a test file that builds one). Kill only processes you started (`pgrep -fl python`). Dense numpy work in new code runs inside `threadpoolctl.threadpool_limits(1)`; set `OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1` for your own probes.
- **Scratch** (probes, timings) lives in your scratchpad, never in the repository.
- **Commits.** Local, on `claude/project-thread-3ismqv`, one per task (plus Task 9's assumptions commit). Never push; the controller pushes. Every commit message ends with:
  ```
  Co-Authored-By: Claude Opus 5.5 (1M context) <noreply@anthropic.com>
  Claude-Session: https://claude.ai/code/session_016CDaETUxHeVZJyJ9VFD8HC
  ```
- **Size.** Build the product; once a feature is correct and tested, stop.
- **The shell** is bash on Linux (GNU tools).

## Names used in every task

| name | where | task |
|---|---|---|
| `kinematic(frame, ell)`, `KIN_SCALE`, `IllConditioned.reason` ("no-gap", "too-soft") | `aicad.structure.frame` | 1 |
| `Super(nodes, K, tag)`, `Frame.supers`, `Solution.super_energy` | `aicad.structure.frame` | 2 |
| `Plate(outline, holes, thickness_at, ...)`, `Patch(node_point, points, kind)`, `condense(plate, patches, coupling, degree=16)`, `PlateModel`, `DEGREE` | `aicad.structure.plates` | 3 |
| `plate_member(b, attach, profile)`, `gate(b)`, `PlateMember` (`.attach(frame, p)`, `.super`) | `aicad.kernel.plates` | 4 |
| `store_dir()`, `get(kind, key)`, `put(kind, key, value)` | `aicad.kernel.solve_store` | 4 |
| `solve_section(face, normal)` → `Solved(j, cw, shear_centre, mesh, source)` | `aicad.kernel.warping` | 5 |
| `OUTLINES`, `ExtrusionSpec.outline`, `warping_band(...)` | `aicad.parts.frame_data`, `aicad.structure.member_bands` | 6 |
| `dunkerley(F, M)`, `lumped_mode(F, M)`, `MassPoint` | `aicad.structure.modes` | 7 |
| `mech.Dial`, `tip_ok(..., measured=)`, `calibration-out-of-range`, `Bracket(..., stiffness=)` | `aicad.kits.mech`, `aicad.parts` | 8 |
| `examples/htmcnc` | | 9 |

---

### Task 1: The kinematic reference (model: most capable)

**Spec §6.** Read `structure/frame.py`'s mechanism test whole (`_free_motions`, `_Free`, `_referenced`, `_equilibrium`, `_relative*`, `Linear`, `IllConditioned`, `Undecided`), R2's Outcome departure 5, and the study's §C and `r3_feasibility/solver/kin.py` (a monkeypatched prototype: build it properly).

1. **The reference:** each beam's and spring's stiffness on the reference is s·D·P·D, P the projector off its own rigid motions in coordinates where rotations are scaled by one global ℓ (the frame's median beam length; a frame with no beam, its node cloud's size), D the matching scaling, s one reference scale. Ties stay exact. Free motions are the reference's null space (the existing gap test, `FREE_GAP`, as a guard).
2. **Driven or not:** a load is driven when its work on the free motions is over `DRIVEN` of itself, else undriven. Retire `REACH_CAP`, `FREE_LEAK`, `SOFT_KEEP` if it is only theirs, `_Undecided`'s capped path and `Undecided`. Keep `Undecided` as a name only if something outside `frame.py` imports it (grep; then alias it to `IllConditioned` with a docstring saying why).
3. **"Too soft to read":** when the true stiffness's held Cholesky fails its pivot test, or its estimated condition (the ratio of the largest to smallest pivot squared is enough) passes `TOO_SOFT` (1e13, aicad's: error over about 1e-3), refuse `ill-conditioned` with `reason="too-soft"`, naming the softest members from the true stiffness's response under the load (a back-substitution), and the fix (stiffen or shorten them, or hold the part). The relative-cut fallback stays only for a band end whose own null space is larger than the reference's (a member band zeroing a beam).
4. **"What it bends"** (`_bent`, `_Free.response`) reads the true stiffness's response, never the reference's soft modes.
5. **Both solvers** (`solve` and `Linear`) on the one rule.

**Tests (new):** `tests/structure/test_r3_kinematic.py`: the 1.8 to 2m × 2 to 2.6mm rods are not mechanisms; the study's hard cases (`c_cases.py`) decided and matching a high-precision check (mpmath is available through sympy? if not, compare against `np.longdouble` or the study's recorded 50-digit values); the router's loop classified as before; "too soft to read" on the 0.5mm wire with its member named. `tests/structure/test_fuzz_r3_kinematic.py`: the reference's softest real mode over 1e3·`FREE_CUT` on random frames; `solve` and `Linear` agree on random frames.

**Existing tests that change** (the study's C3; each restated, its new assertion and a one-line comment saying why):
1. `tests/structure/test_r2_linear_conditioning.py::test_an_ill_conditioned_frame_is_refused_…` (the 0.5mm hair): `IllConditioned` with `reason="too-soft"`.
2. `tests/structure/test_r2_drive_per_load.py::test_a_load_rounding_cant_place_is_refused_…`: a mechanism in both solvers.
3. `test_r2_drive_per_load.py::test_an_undriven_load_rounding_puts_over_driven_is_refused_…`: loads 1 and 2 finite (to 1e-4 relative of the study's values), load 3 a mechanism.
4. `tests/structure/test_r2_drive_gaps.py::test_a_drive_rounding_could_hide_under_driven_is_refused_…`: mechanisms.
5. `test_r2_drive_gaps.py::test_holds_refuses_a_load_it_cant_place_in_the_users_terms`: the member list read from the true stiffness (whatever it names, assert it names the rails or says why not: report it).
6. `tests/structure/test_r2_h1_holds.py::test_an_ill_conditioned_drive_path_names_the_drive_parts_missing_from_it`: the path without its drive passes with "capacity unknown"; keep the drive-missing hint where a path is still refused (find or build one such case and pin it).
Any other existing test that changes: stop and report. Also run `tests/mech/test_r2_tip_conditioning.py` (it builds the weak router: heavy, run it alone) and every `tests/structure/test_*r2*` and `test_fuzz_r2_*` file under `tests/structure/`.

**Done when:** the new tests pass, the six restated, the R2 structure files and `tests/mech/test_r2_tip_conditioning.py` pass, `tests/test_codes.py` and `tests/test_meta.py` pass.

### Task 2: The frame's multi-node element (model: most capable)

**Spec §1 "In the frame".** `Super(nodes, K, tag)`: a symmetric positive-semidefinite (6n × 6n) stiffness over n frame nodes, its null space exactly the six rigid motions of its nodes (asserted on construction, |K·rigid|/|K| < 1e-12, null count 6 by SVD on the node-scaled matrix).
1. `Frame.supers`; assembly in `solve` and in `Linear` (placed once, like members; a `Super`'s K is fixed per band end: `Linear.place` accepts a per-end list or a callable, whichever the code's shape takes better).
2. The kinematic reference (Task 1): a `Super` enters as s·D·P·D like any element.
3. Strain-energy shares: `Solution.super_energy` (½uᵀKu per element) so the shares still sum to the tip's compliance; `_bent` names a `Super` by its tag.
4. `threadpoolctl` added to the dependencies; the dense work in `Super`'s checks and in `Linear` runs under `threadpool_limits(1)` (measure the router's two tip_ok before and after: report both).

**Tests:** `tests/structure/test_r3_super.py`: a beam's own 12×12 as a `Super` reproduces the beam exactly (displacements to 1e-10, energy shares); a `Super` with a wrong null space is refused at construction; shares sum to the work. `tests/structure/test_fuzz_r3_super.py`: random frames with a random subset of beams turned into `Super`s solve identically in `solve` and `Linear`. No existing test changes.

### Task 3: The Ritz plate (model: most capable)

**Spec §1.** Pure numpy in `aicad.structure.plates`, from the study's `plate_se.py` (read it, and its fixtures). Inputs are plain data: the plate's mid-plane frame (origin, two in-plane axes, normal), its outline and holes as triangles in plate coordinates (the kernel's triangulation, Task 4), a thickness at each Gauss point (a callable or an array the kernel fills), E and ν, and the patches.
1. **The basis:** total-degree-`DEGREE` (16) Legendre on the outline's minimum-area bounding rectangle, w for bending, u and v for membrane; orthonormalised over the real domain (the mass matrix's eigen, dropping under 1e-12 relative); collapsed Gauss per triangle at the study's adaptive order.
2. **The energy:** Kirchhoff D(x, y) = E·t³/12(1 − ν²) and membrane A = E·t/(1 − ν²), plane stress; thickness capped at 2·t_nom (the cap reported).
3. **Couplings:** `Patch(node_point, points, kind)` with kind "screws" (three or more non-collinear points: rigid at its stiff end) or "mean". The stiff end: rigid at the screw centres (field equals the node's rigid motion at each point: w, u, v only; never the field's rotation). The soft end: the RBE3 mean over the points (6 rows). A screw in the plate's plane: points ±1.5·d along its axis. Nodes off the mid-plane: an exact rigid offset. The code refuses a held rotation, a ring or a disc by construction (there is no API for them).
4. **Condensation:** exact through the SVD null space of the coupling rows, the six rigid motions projected out, null count 6 and |K·rigid|/|K| < 1e-12 asserted; returns the node-space K for `Super`.
5. **Refusals** (a `PlateError` the kernel turns into the fallback with its words): fewer than three non-collinear attach points (the plate is free), a patch outside the domain.

**Tests:** `tests/structure/test_r3_plates.py`: the corner square's 0.025507 (uniform; the load is a patch too, or a consistent load vector: say which), Li's 0.039142 (central point), Batista's 0.00406235 (edges as a fine row of mean patches), each within 1% under the mean coupling; degree 16 against 24 within 2% at the loaded node on each fixture; rigid ≤ mean compliance; a holed plate softer than the unholed; a pocket softer; the boss cap applied. `tests/structure/test_fuzz_r3_plates.py`: random rectangles, holes and patch sets: null space six, K symmetric PSD, rigid ≤ mean at every node, invariance under moving and turning the plate's frame.

### Task 4: Plates on the loop (model: most capable)

**Spec §1.** Read `kernel/tip.py` (`_shape`, `_member_band`, `Term`, the shares and deciding terms), `kernel/members.py`, the study's `router_common.py` (what it monkeypatched is the list of what this task designs in) and `kernel/tip_report.py`.
1. **`aicad.kernel.solve_store`** (Decision 2) and the `tests/conftest.py` env setting.
2. **`aicad.kernel.plates`:** the gate (spec §1), the mid-plane from the two largest antiparallel planar faces, the domain by `BRepMesh_IncrementalMesh` projected, the thickness by chords (the study's method), the patches from the connection graph: a joint's screws (`j.screws`' points), a carriage's (its four screws, mean), a drive support's (mean), the tip's point (mean), a load point (mean). `PlateMember` with `attach(frame, p)` like `Member`'s, and its `Super`, the stiff and soft K per band end, stored by a key over the plate's geometry fingerprint, its attach points, its patches, E, ν and `DEGREE`.
3. **In `_shape`:** a member that `member_bands.plate` would band and that passes the gate becomes a `PlateMember` (not sliced); one that fails keeps R2's band with the words "…: not a superelement (<why>)". The term: kind "derived", cls "plate", its band the two couplings' (`uncertain` when they differ by over 1%), its model "Ritz, degree 16, <outline> with <n> holes, <k> patches (<m> rigid at their screws at the stiff end, the rest mean)" plus the cap and the moment note where they apply. The foot brackets (angles) fail the gate.
4. **The report:** a plate term ranks, shares and decides like any; its fix (`tip_data.FIXES["plate"]`) is restated: thicker, held at more screws, or screwed nearer the load (read what it says today and make it true for a superelement).
5. **The router** (Decision 3): re-pin the docstring's table and `test_the_docstrings_tip_numbers_are_the_builds` from the build; record before and after. Expected near the study's (X about 48 to 119µm, Y 32 to 88, Z 38 to 71; verdicts X straddles, Y passes, Z passes). The Z straddle's allow, if any, goes; a new one is added only with its reason.
6. **The budget:** time the router's `aicad test --only tip_ok` cold, before and after, back to back, with the store cold and warm; report all four.

**Existing tests that may change:** pins of the router's tip numbers (`tests/test_router.py`, `tests/mech/test_r2_tip_*.py`, `tests/test_r2_weak_router.py`, `tests/test_r2_help.py`'s sample report, `stiffness_help`'s quoted report): re-pin from the build, every before and after in the report. A plate band test in `tests/structure/test_r2_members.py` stays (the band remains the fallback).

**Tests (new):** `tests/mech/test_r3_tip_plates.py`: the router's plates are superelements, the foot brackets fall back with their reason, the term's words and kind, the store hit on a rebuild (no recompute), a holed plate in a small fixture loop softer than unholed; `tests/mech/test_fuzz_r3_tip_plates.py`: small plate loops with random patches solve, shares sum, stiff ≤ soft.

### Task 5: The section solve (model: most capable; may run beside Task 3)

**Spec §2, first four bullets.** Read `kernel/sections.py` (`region`, `slice_regions`), `structure/sections.py` (`torsion`, `Section`), and the study's section probes.
1. `sectionproperties` added to the dependencies (`uv add sectionproperties`; commit `uv.lock`).
2. **`aicad.kernel.warping.solve_section(face, normal)`:** the face to a shapely polygon (arcs discretised to a 0.01mm chord error, or what the study used), meshed at A/400, solved (geometric and warping analysis) for J, C_w and the shear centre; the result stored (Task 4's store, `sections/`) by the normalised polygon (centroid at the origin, 1µm, mirror-folded) and the solver version; lazy import.
3. **In `region`:** every slice but a plain rectangle (four vertices), a circle or an annulus takes the solved J (its `kind` keeps the class name for its other readings; `Section` gains `cw`, `shear_centre` and `j_source`). A failure falls back to the class rule, labelled (Decision 7). Drawn T-slots read the solve (their open-wall hold goes: find it, its test re-pins).
4. **Time:** the router's cold `--only tip_ok` with the store cold and warm (report both) and the count of solves.

**Existing tests that may change:** J pins on non-rectangular slices (`tests/structure/test_r2_members.py`'s drawn T-slot, E1's section tests under `tests/structure/` and `tests/kernel/`, the router's numbers): re-pin from the solve, each with before, after and the solve's figure, and say which were the class rule's known misses (study A2). Anything else: stop.

**Tests (new):** `tests/kernel/test_r3_warping.py`: Roark's rectangle and πd⁴/32 within 1%, a thin strip's bt³/3 within 2%, a drawn 40×40 against the study's figure, the store keyed so a moved or mirrored polygon hits, a corrupt store entry is a miss; `tests/kernel/test_fuzz_r3_warping.py`: random polygons with holes: J positive and under the polar moment, invariant under moves and mirrors.

### Task 6: Catalogue sections and warping (model: standard)

**Spec §2, last three bullets.**
1. **Outlines as data:** the six Misumi profiles' traced outlines from `extrusion_outlines.json` into `aicad.parts.frame_data` (a pure data module or a JSON file read at import: the catalogue's existing idiom), each with its source (the trace's notes, each dimension stated or inferred). The two item fixture outlines go in the tests' fixtures, not the catalogue.
2. **Their It:** the solve on the traced outline, run once by a script and stored as data (the kernel never solves a catalogue section at build time: the numbers are in the catalogue with their mesh and version), banded: single-module ±7% (the fixture's error), multi-module from the solve to 0.10·I. `member_bands.torsion` reads the new band; its words say which.
3. **Warping:** `member_bands.warping_band(j, cw, e, g, length, form)`, Vlasov's factor at the stiff end for an open thin-walled member with both ends joined by spread patterns, the form (mid-span or end) from where the loop's torque enters (the nearest attach point carrying the tip's moment); St Venant at the soft end. "Open thin-walled": the class rule's "open" kind or C_w/J over a threshold the study's table supports (say which and why).
4. **The shear centre's words** (spec §2's last bullet).
5. **The router:** re-pin (Decision 3).

**Tests:** `tests/structure/test_r3_sections.py`: the item fixtures' solved J within ±7% of their published It (solved in the test through the kernel, so this file is a kernel test: put it under `tests/kernel/`); the Misumi data's J matches a fresh solve of its outline within 0.5%; the bands' ends; Vlasov's factor against the study's table (0.372 for the X bed U at 500mm mid-span); a closed section gets no warping band. `tests/structure/test_fuzz_r3_warping_band.py`: the factor in (0, 1], monotone in L.

### Task 7: The first mode as a band (model: standard)

**Spec §3.** `aicad.structure.modes` (pure): `dunkerley(F, M)`, `lumped_mode(F, M)` (λ_max of M½FM½ by a symmetric eigensolve), `MassPoint`. In `tip_report._first_mode`: every loop part but the work, each a 6×6 lumped mass at its centre with its rotary inertia (from its solid: the kernel's mass properties), carried rigidly from its nearest own node; unit loads at each mass point's six dofs on the pose's factorisation; the line "first mode 23.3Hz (lumped; Dunkerley 16.4 ≤ f ≤ Rayleigh 32.2)" at each direction's worst pose; `low-first-mode` on the lumped mode under `FIRST_MODE_FLAG`; the help's words. The ordering asserted.
**The router:** its `low-first-mode` allowed with the reason the spec gives (Decision 3); re-pin the first-mode figures.
**Tests:** `tests/structure/test_r3_modes.py`: a two-mass chain's closed form for all three; `tests/structure/test_fuzz_r3_modes.py`: Dunkerley ≤ lumped ≤ Rayleigh on random SPD F and diagonal-positive M; `tests/mech/test_r3_tip_modes.py`: the router's line and warning.

### Task 8: `measured=` and `Bracket(stiffness=)` (model: standard)

**Spec §5.** `mech.Dial` (Decision 5); `tip_ok(..., measured=)` (a Dial or a list, one per direction; keyed by the check cache by value); the fit (s at the dial's pose with every non-joint term at its centre: a Brent or secant on the re-solved centre compliance, starting from the shares' first-order estimate), its interval from the resolution, the calibrated reading (joints at s's interval, the rest on their bands), the report's line and kinds, the accuracy line replaced. `calibration-out-of-range` (an error, in `diagnostics` and main spec §4.2), `bad-check-args` for a resolution over half the reading or a direction with no joint term. `Bracket(..., stiffness=)`: a given rotational stiffness (N·m/rad) replacing `joint_springs.bracket`'s row for that bracket, kind `given`, keyed; the help's coupon paragraph says how to turn a dial's reading into it.
**Tests:** `tests/mech/test_r3_measured.py`: a small loop whose joints are scaled by a known s recovers it (within the resolution's interval); 0.25× and 4× refuse naming the omitted terms; the report's line; `tests/parts/test_r3_bracket_stiffness.py`; `tests/mech/test_fuzz_r3_measured.py`: recovered s brackets the true one over random s in [0.3, 3] and random resolutions.

### Task 9: HTMCNC (model: most capable)

**Spec §4.** Read `htmcnc_geometry.md` whole.
1. **The assumptions commit, first** (Decision 4): `examples/htmcnc/ASSUMPTIONS.md`, every unknown the research lists with the rule chosen for it and why (the research's reading, a stated convention, or the median of hobby practice it can source), each one fixed: beam and rail spacings, block counts and spacing, the gantry sides (the "truss" of short 2040s and brackets the article names), the Z plate (thickness, outline from the 300×300×12 or 250×250×10 stock), the router mount (from the 25×50×200 bars, a clamp round the Makita's 65mm body), the parked pose (centred, Z mid-travel), the pin (6mm, 25mm out), the supports (BK12/BF12 per the kit, or 7001 pairs: choose and say why), and how each measured load case is read (the X, Y, Z pushes; Y's "middle of the router or the gantry"). Commit it alone. It is never edited after the example's first `tip_ok` runs; a mistake found later is a note appended below a line "Found after the first result:", not an edit.
2. **Parts:** what the catalogue lacks, additive and sourced (BK12/BF12 or a 7001 pair, HGH15CA's ratings if missing, SFU1605's nut, the corner brackets' specs, the Makita's body as a `Spindle`-like head if not already right).
3. **The example:** `examples/htmcnc/project.toml`, `parts/htmcnc.py`, `lib/` as needed, the docstring stating the assumptions and pointing at `ASSUMPTIONS.md`; `tip_ok` along X, Y, Z at 50N (X, Y) and 70N (Z) at the parked pose with `within=` the measurement's own deflection (so the verdict reads the band against it); the load-point pushes where the model can place them.
4. **The test:** `tests/test_r3_htmcnc.py`: builds clean; each axis's band brackets the measurement or its centre is within 2×; the load-point split (X: about 0.06 of 0.14mm at the gantry); the sensitivity to the top three assumptions printed (a parametrised variant or `-o` overrides), not asserted. If an axis misses by more than 2×, stop and report the band, its top terms and the likely cause: the controller decides on a fix batch.

### Task 10: Help and skills (model: standard)

**Spec §7.** `aicad help stiffness`, `help structure`, the `building-mechanisms` skill's router section (within `tests/test_skills.py`'s caps), the guide pages that name plates, sections or the first mode (`docs/guide/frame-strength.md`, `router.md`). The help's quoted report held to the build (R2's test). **Tests:** `tests/test_r3_help.py`: each topic covers its parts; every new refusal's message names what to add (a property over the refusals' constructors, as R2's discovery fuzz).

### Task 11: The close (controller-run)

1. Rebase on master if it moved; if F1 merged first, re-run its router tests and re-measure against the combined budget (the parallel rules).
2. The fuzz run: every `test_fuzz_r3_*` and the R2 structure fuzz files under `--hypothesis-profile=fuzz`.
3. The full suite, once.
4. The budget: the router's cold build against master's, back to back, twice each, store warm and store cold: within +10s warm.
5. The after-probe against a fresh baseline: R2's brief unchanged (R2 plan Task 13), the starting project `examples/router` as R2 left it on master (`07c99c7`), the baseline on master and the after on this branch, two fresh agents, `docs/superpowers/practice/router-r3-probe-baseline/` and `router-r3-probe-after/`, scored in `COMPARISON.md` with `evals/probe_runs.py`'s cost.
6. The final review of the whole diff.
7. The Outcome, then the merge commit's edits (main spec §10's row, the roadmap, CLAUDE.md's Next line, memory) after rebasing, per the parallel rules.

## Success criteria → their tests

| Spec §10 | Where |
|---|---|
| 1. Plates: the three fixtures within 1%, null six, degree 16 vs 24 | Task 3 `tests/structure/test_r3_plates.py`, its fuzz |
| 1. Sections: Roark, πd⁴/32, bt³/3; the item fixture ±7%; the store's key | Task 5 `tests/kernel/test_r3_warping.py`; Task 6 `tests/kernel/test_r3_sections.py` |
| 1. The first mode: the closed form; the ordering | Task 7 `tests/structure/test_r3_modes.py`, its fuzz |
| 1. Calibration: s recovered; out of range refused | Task 8 `tests/mech/test_r3_measured.py`, its fuzz |
| 1. The kinematic reference: the restated six; long rods; no `Undecided`; the reference's gap | Task 1 `tests/structure/test_r3_kinematic.py`, its fuzz |
| 2. Honesty: kinds, degree, mesh, bands; the fallback's words; the assumptions commit; the calibration's words | Tasks 4, 5, 8, 9 |
| 3. The router narrows; HTMCNC within 2×; speed | Tasks 4 to 7 (re-pins), Task 9, Task 11 step 4 |
| 4. Discovery | Task 10 |
| 5. The after-probe | Task 11 step 5 |

## Self-review

- **Spec coverage:** §1 Tasks 2 to 4; §2 Tasks 5, 6; §3 Task 7; §4 Task 9; §5 Task 8; §6 Task 1; §7 Task 10; §8 eleven tasks, under the split's 14; §10 the table.
- **What could go wrong:** the store's cold cost on the router (Task 5 measures it; if the warm build is over budget the superelement's saving is counted against it); the router numbers moving three times (each task re-pins and reports, so the Outcome can chain them); HTMCNC missing by more than 2× (Task 9 stops; the controller decides); F1 merging first (Task 11 step 1).
