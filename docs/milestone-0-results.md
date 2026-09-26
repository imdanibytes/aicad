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

**Mutation check:** history mutant (`for image in images or [key]:` → `for image in [key]:`) → 5 failures, 1 pass (`5 failed, 1 passed, 137 deselected`), matching expectation exactly. Restore verified: `git diff --stat src/` empty, full suite back to 143 passed.

**Geometric-matching fallback used:** none

**OCCT behaviors worth knowing:**
- Shell reports a removed opening as *modified into the rim*; `shell()` consumes opening tags explicitly (spec §5.2 "Deleted").
- OCCT's MakeBox face names differ from ours (its Front is +X); `box()` maps them explicitly.
- Coplanar faces only merge after `ShapeUpgrade_UnifySameDomain`; `fuse()` always unifies.
