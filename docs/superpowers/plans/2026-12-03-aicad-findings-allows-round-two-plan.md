# Findings and allows, round two: plan

Spec: `docs/superpowers/specs/2026-12-03-aicad-findings-allows-round-two-design.md`. Branch
`claude/project-thread-t1lfzm`. OCCT block 820-829 if any OpenCascade misbehaviour turns up. Each task: tests for what
it changes, affected tests green (`uv run python tools/affected_tests.py --run`), a commit, then a review.

1. **The allow rule and subjects** (core). `ScopedAllow` gets `on` as a tuple and `with_`; `PartMarks.allow(on=, with_=)`
   checks every target; `_build._covered` takes the allow; the pair rule; `same_target` over sets; `unused-allow`
   and `_allow_material` text; `Diagnostic.subject` from flags, in `to_dict` and the verdict cache (FORMAT 7);
   `aicad help` pages on allows; fuzz tests of the coverage invariants.
2. **Cast and mould findings by subject; names.** Group by subject key (features and instance index behind the
   faces), a shared helper; faces with no role named by their feature (#47.3); the engine castings'
   `cast-inside-corner` allows narrowed.
3. **`hole-edge` by hole and place.** Flags only the failing instances; a break-out flags where it breaks out and is
   one finding per place; a drilling's entry isn't a break-out (#55.3); engine allows that the place now scopes.
4. **`cut-second-wall` per hole; `until="all"` with depth; taps into air (#42).** Notes carry flags (serialized);
   `cut-second-wall` scopable; the engine's cross drillings narrowed.
5. **Belts and overlaps.** `Kit(scopable=)`; belt warnings flag the belt; `parts-overlap` pairs; the engine's belt and
   plug allows narrowed.
6. **Close-out.** Final review, after-probe on the engine (its allows, its findings before and after), docs (§10,
   CLAUDE.md, roadmap), router renders, merge.
