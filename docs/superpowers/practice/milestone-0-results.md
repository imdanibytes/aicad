# Milestone 0 results: reference tracking

**Date:** 2026-09-26  **OCCT/OCP:** `cadquery-ocp-novtk` 8.0.1.0.0  **Verdict:** GO

| # | Scenario | Default dims | Sweep (20) |
|---|---|---|---|
| 1 | Survive a cut | pass | 20/20 |
| 2 | Split | pass | 20/20 |
| 3 | Merge | pass | 20/20 |
| 4 | Delete | pass | 20/20 |
| 5 | Fillet | pass | 20/20 |
| 6 | Shell | pass | 20/20 |
| 7 | Parameter sweep: zero silent retargets | — | total 120/120 |

**Mutation check:** history mutant (`for image in images or [key]:` → `for image in [key]:`) → 5 failures, 1 pass (`5 failed, 1 passed, 137 deselected`), matching expectation exactly. Restore verified: `git diff --stat src/` empty, full suite back to 143 passed (at that point in review; see "Scope and known gaps" below — the final suite after the whole-branch review fixes is 148 passed).

**Geometric-matching fallback used:** none

**OCCT behaviors worth knowing:**
- Shell reports a removed opening as *modified into the rim*; `shell()` consumes opening tags explicitly (spec §5.2 "Deleted").
- OCCT's MakeBox face names differ from ours (its Front is +X); `box()` maps them explicitly.
- Coplanar faces only merge after `ShapeUpgrade_UnifySameDomain`; `fuse()` always unifies.

## Scope and known gaps

The GO verdict stands, but the claim is narrower than "reference tracking works":

- Each operation (`cut`, `fuse`, `fillet`, `shell`) is tested **on its own**,
  applied to boxes. The randomized sweep varies dimensions inside one
  well-conditioned topology per scenario (`r <= min(w, d, h) / 4`,
  `t <= min(w, d, h) / 6`); it does not vary topology or chain operations.
- **Chained operations** (fillet→shell, cut→fillet, fuse→shell, ...) are not
  covered by the sweep. Verifying tags survive a *sequence* of operations is
  milestone 1's first test task.
- Shell no-ops found in the final whole-branch review (a shell that leaves
  the solid unhollowed while still reporting success) now raise
  `KernelOpError` instead of silently retargeting `shell.rim` onto the
  original, unshelled face.
- Fillet vertex-blend corner faces (generated where two filleted edges meet,
  not from any single edge) are now tagged `<path>.faces` like the rest of
  the fillet's new faces. Every scenario now asserts that every face in the
  result carries at least one tag (`_assert_all_faces_tagged` in
  `tests/kernel/scenarios.py`).
- **Open decision:** shell inner-face tags use only the source role
  (`shell.inner.<role>`), so they collide across features — for example two
  fused boxes, or a box plus a cylinder, that both have a `top`. This must be
  settled before the milestone 1 reference API is fixed.
- Face/edge dedupe uses raw `hash()` rather than `IsSame` (a theoretical
  collision risk, not yet observed). Tag tables hold live OCCT handles, so
  they are not yet serialisable for the disk cache.
