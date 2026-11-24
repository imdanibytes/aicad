# Check levels plan: fast, medium, heavy

Spec: `docs/superpowers/specs/2026-11-22-aicad-check-levels-design.md`. Branch `claude/project-thread-mppy9l`, rebased
on master after the #62 thread lands (`sweep_samples(first_failure=)`, `Declaration.typical_seconds`/`shares()`,
`--fail-fast`). Code map: run.py, check_cache.py, _build.py, check_pool.py, actions.py, cli.py, worker.py,
mcp_server.py, diagnostics.py, replies.py, kernel/measure/{grid,sweep}.py, kits/fluid/kernel/fluid_checks.py,
kernel/access.py, fab/declare.py, kernel/fab_export.py. Each task: tests first, affected tests green, a review.

## T1. Levels in the core

- `aicad.levels`: `Level` (`fast < medium < heavy`), parsing, the form a declaration runs at a run's level (its
  highest form at or below it; none when its lowest is above it).
- `Declaration.levels: ClassVar = ("fast",)` and an instance field `runs_at` (None), set by the `@declares` wrapper as
  `function` is (popped from kwargs, validated), so in the cache key. Declarations built outside `@declares`
  (`BuildOrder(default=True)`, `Stack.check`) get it explicitly.
- `deferred` removed everywhere (no shim): `BuildOrder` and every analysis kit's declaration (core kits and the test
  kits) are `levels = ("heavy",)`; `analysis` stays for `aicad analyse`. `run_checks(level=, named=)` replaces
  `deferred`: a declaration with no form at the run's level is skipped into the run's `above` record; `--only NAME`
  runs a named one at its lowest form. `_default_orders` runs when the level is heavy or `build_order` is named.
- The run's level reaches measurers through `CheckRun.level` and `MeasureCall.level`, and check workers through
  `check_pool.Recipe.level`. The check key adds the form's level; the verdict key adds the run's level.

## T2. What a build says above its level

- `CheckStore.load` on a miss at a form tries the same check's keys at higher forms (a heavy result stands in).
- The last-result index `.aicad/cache/checks-last.json` (atomic write, as `check-times.json`): `{key, status, seconds, at}`
  by root, path, label, form; written when a form is measured; a corrupt file is ignored; untouched by cache GC.
- For each declared check, each form above the run's level: current (the cache holds its key: its result counts,
  a failure fails the build), out of date (index entry), never run. `BuildResult.level` and `.above`, `to_dict`,
  `format_result`'s counts line ("passed at fast") and the line under it, `build_summary`, the test text. Exit code
  per spec §5. `owed_to_pack`, `deferred_text`, `ANALYSIS_MARK` and `_stored_deferred` replaced by the above record.

## T3. Commands

- `--level` on `build`, `test` and the reads' `--checks`; the MCP `build` and `test` tools take `level`; `ACTIONS`
  params; worker; `project.build_file`.
- `--on PATH,...`: `CheckFilter.on`, matched on the checking part's path (it or below); `select` gets the paths;
  unknown paths refused (`unknown-path`); `Partial` and `filter_text` name it.
- The fab export runs heavy (replaces `runs_deferred`); `render --explode` runs the build orders at heavy alone, as
  today. `NO_DEFERRED` and `_refuse` read the above record.
- Help: cli docstring, `ONLY_HELP`, fab/render/analysis help, `aicad help checks` gains the levels topic, the
  `designing-an-object` skill's `checks-pass` item (fast while working, heavy before done).

## T4. Graduated sweeps

Kernel route (the declaration and the turns goldens stay as they are): `run_rigid_sweep`/`run_swept` read the form.
- Fast: the steps at t = 0, the rest pose and 1 (a coordinate's `lo`, `at`, `hi`; a `RigidSweep` gains a `rest_t`
  recorded by `sweep_build`), no `between`, no refinement. A clash found is real.
- Medium: 12 steps per coordinate, no bisection; pairs read by the mesh tier (`triangles.apart`), a pair it cannot
  prove apart read once by OCCT at that step, so a failure is always exact.
- Heavy: today's sweep, with #62's first-failure stop.
- Messages say the form ("clear at the rest and end poses (fast)").

## T5. Graduated passages and reach

- `passages_ok` fast: each opening's probe point classified against the placed bodies (no air-box boolean): in
  material means blocked; and the wetted parts (`_chamber_parts`' candidates: the openings' owners and the parts
  between them) connected in the assembly's connection graph. Medium: today's chambers check, the trail only for the
  first fault, as today. Heavy: the trail as a polyline with the part at each waypoint in the result's JSON (#57 item
  4).
- `Reach` fast: the first envelope piece straight in, no hand piece, tilts, fixes or `states.verify`; heavy: today.
  No medium form.

## T6. Tests and fuzz

- New: `tests/core/test_levels.py` (forms, `runs_at=`, the above states, stand-in replays, index), `tests/mech/
  test_sweep_levels.py`, `tests/fluid/test_passages_levels.py`, `tests/reach/test_reach_levels.py`, CLI and MCP
  tests for `--level` and `--on`.
- No invented failures: fixtures where fast and medium pass and heavy fails; fuzz (Hypothesis, `ci`/`fuzz`):
  every fast/medium sweep failure is confirmed by heavy at its pose; heavy's results cover fast's.
- Migrations: the counts-line asserts (~71 in 18 files), the 42 `deferred` test files, the turns goldens (re-recorded
  for the `runs_at` field only), the example tests choosing their level (valve, chair, router, copv...). None loosened.

## Close-out

Final review; after-probe on the engine (the dipstick edit at fast, medium and heavy, cold and warm) against the
baseline in the spec; spec `## Outcome`; CLAUDE.md milestone line; router renders per CLAUDE.md in
`/mnt/project-files/renders/check-levels/`; budgets re-recorded only if the default level moved them by design;
affected tests green; merge to master `--no-ff`.
