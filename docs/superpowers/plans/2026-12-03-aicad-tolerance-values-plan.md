# Tolerance values plan (W6, first half)

Spec: `docs/superpowers/specs/2026-12-03-aicad-tolerance-values-design.md`. Branch `claude/project-thread-kuczuq`,
from master b1fe2ef. Budget: no build-time cost for the router; the engine adds `oil_holes_ok` and the tang notches.

## T1. ISO 286 generated

- `core/iso286.py`: IT01-IT18 and every letter from the formulas, to 3150mm, rounding by Tables 8 and 10; the
  printed exceptions in `core/iso286_tables.py`; the old per-class rows deleted (moved to the test as a reference).
- Tests: `tests/drawing/test_iso286_generated.py` (every reference cell), `tests/drawing/test_fuzz_iso286.py`.

## T2. `Tolerance`

- `core/tolerance.py` (or in `iso286`): `Tolerance`, `.shaft`, `.hole`; `limits`, `fit_text`, `is_shaft` take it.
- `Part.fit` takes it; `fits.declared_fit`, `fits_measured`, the drawing, `PlainBearing` and `EndFloat` read it; the
  tuple forms go; the engine's tuples move to Tolerances.

## T3. Graded fits

- `Part.fit(grades=)`, `BearingShellSpec(wall_grades=)`; `iso286.grade_limits`; `fits_ok` grade-for-grade pairs;
  `PlainBearing`'s selection table; the drawing's `3 GRADES`; the BOM notes.

## T4. Plain bearings round two

- `PlainBearing(None, d=, width=, lining=)`; an aluminium alloy's `bearing_pressure`; `oil_hole_at`; `oil_holes_ok`;
  `tang_notch` and `tang_size`; `hot=`; `fits_ok` leaves shells to the bearing.

## T5. The engine

- Classes and grades on the parts, cam journals as bare bearings, stems and guides on d/e/s/u, shells fed, tanged and
  hot-crushed. The engine's affected tests on this box (fast level); its heavy checks through the coordinator.

## T6. Close-out

Review, fixes, spec Outcome, CLAUDE.md, §10, help, renders, merge.
