# Open core O1 plan: goldens, the Kit contract, no shims

Spec: `docs/superpowers/specs/2026-11-19-aicad-open-core-design.md` §4.2, §5 row O1. OCCT block 730-739.
Branch `claude/project-thread-4hwpxp`, worktree `/home/user/aicad`. Master at start: 4b01f8b.

Rules for every task: no shims, no aliases, no deprecation warnings (Daniel, 2026-11-19): a move updates every caller in
`src/`, `tests/`, `examples/`, `docs/` (guides, skills, help pages, `"module:function"` strings, module lists in tests)
and deletes the old path. Behaviour unchanged: the O1 goldens (T1) must stay identical after every later task. Run only
affected tests while working (`uv run python tools/affected_tests.py --run`, `-- -m "not slow"` for the quick loop);
the goldens run in every task.

## T1. Goldens of every example (first, on master's code)

`tests/test_open_core_golden.py`, modelled on `tests/test_e7_cnc_golden.py` (copy the project to a tmp dir, build,
make paths relative), marked `slow`, parametrised per target, recorded with `AICAD_RECORD_GOLDEN=1` into
`tests/fixtures/golden/open_core/<key>.json.gz` (one file per target, so parallel recording needs no lock).

- Targets: every example's main part files, as `aicad test` finds them (`parts/*.py` main parts) plus variants the E7
  golden lists. Discover them in the test (so a new example is picked up) and fail with a clear message for a target
  with no golden.
- Per target: the build reply's `checks` and `diagnostics` (as E7), the part tree's process and material per part,
  mass and bbox per part, and the STEP colour each part gets (`kernel.xcaf` colour lookup, no STEP file needed).
- Fab pack: for the examples whose tests already export one (find them: `aicad export --format fab`), the text files
  of the pack (md, csv, txt, yaml, json, svg, dxf, gcode-free settings) by relative path, normalised (tmp paths,
  dates, version strings). Binary files (STEP, STL, 3MF, PNG, PDF): names only.
- Help: every `aicad help <topic>` page and `aicad help project` text, one golden.
- Keep the whole run feasible on the 4-CPU box: record per-target wall time in the task report.

## T2. Remove every shim

141 `"""Moved to ...` modules (81 under `kernel/`, 27 under `parts/`, the rest scattered) and 16 modules using
`_moved_names`/`_deprecated` getattr aliases. Write a throwaway script (not committed) that maps each old module or name
to its target and rewrites `from X import`, `import X`, `from pkg import X` forms and quoted `"X:func"`/`"X"` strings.
Delete the shims. `tests/architecture/test_cnc_out_of_core.py`'s `ALLOWED`/`ROUTER` entries that existed only for
shims are lowered. Add `tests/architecture/test_no_shims.py`: no module whose body only re-binds `sys.modules` or
whose `__getattr__` forwards to another module.

## T3. Every kit a package

One-file kits become packages: `fdm`, `flex`, `framing`, `sewn`, `weld` (+ `weld_frame.py`), `wood` (+ `wood_common.py`,
`wood_tenons.py`), `electronics`. `<name>.help.toml` becomes the package's `help.toml`. Public spelling unchanged
(`from aicad.kits import wood`; `wood.finger_joint`). Internal imports updated; no shims.

## T4. The Kit contract

New core module `aicad/kit.py` (pure: never imports OCP, `aicad.kernel` or a kit):

- `Kit`: today's `AnalysisKit` fields, flat (not under `analysis=`: spec §4.2's sketch is a grouping, and a flat
  declaration is one level shorter for an agent), with `materials` renamed `properties`, plus `requires: tuple[str, ...]`
  and `parts: str | None` (the module the catalog reads). Sections for processes, settings, material data and traits
  are added by O2-O5, not now.
- The registry (`KITS`, `register`, `unregister`, `registered`, `load_builtin`) moves here from `aicad.analysis.kits`;
  the analysis-specific validation and merging (facets, shapes, refs, solvers, tables) stays in `aicad.analysis.kits`
  as the analysis section's handler, called by `register`.
- Discovery: `src/aicad/builtin_kits/<name>.kit` (moved from `analysis/builtin/`), `[project] kits`, and the
  `aicad.kits` entry-point group (`importlib.metadata.entry_points`); each names a module whose `KIT` registers.
- `requires`: load order by requirement then file name; a missing requirement refused naming both ("kit 'cnc' needs
  'mech', which is not registered"); a cycle refused naming it; a project kit's requirements loaded with it.
- Every kit registers: `brand`, `cabinet`, `cnc`, `composite`, `electrics_facets`, `electronics`, `fdm`, `flex`,
  `fluid`, `framing`, `growth`, `mech`, `rf`, `sewn`, `thermal`, `vibration`, `weld`, `wood` (check `kits/` for
  others), each with its `requires`. `AnalysisKit` and `aicad.analysis.builtin_kits` are deleted; every caller moves.
- Measure `load_builtin` time before and after (today 2.0s on the cloud box; mech, flex add about 0.7s) and report it.

## T5. Architecture and toy-kit tests

- `tests/architecture/test_kit_requires.py`: a kit package that imports another kit's package must list it in
  `requires`; the core (`src/aicad` outside `kits/`) imports no kit (extend the existing analysis-kit import test).
- `tests/kits_toy/pottery/`: the toy kit (spec §4.9), a package with `KIT = Kit(name="pottery", requires=(), ...)` and a
  `parts` module with one catalog part (a kiln shelf post, a plain `Part`). `tests/test_toy_kit.py` registers it with
  `registered(...)`, checks it lists, its part is found by `aicad catalog`, and has one skipped test per future
  section (process, feature, lint, drawing note, settings, material, property, trait) with reason "lands in O2..O5".
- `requires` tests: missing, cycle, project kit pulls its requirement, entry-point discovery (monkeypatched
  `entry_points`).

## T6. Docs

Spec §4.2 updated (flat `Kit`), the analysis-layer spec's kit section, `docs/guide/claude-code.md`, `aicad help
analyses`' kit paragraph, skills that mention `AnalysisKit` or `analysis/builtin`. CLAUDE.md's milestone list gets the
open core line at the close of the milestone, not now.

## Review and merge

A reviewer per task (spec compliance, then quality). Fix batches re-reviewed. Then the affected tests (expected: most
of the suite), the goldens, `AICAD_BUDGETS` only if build time moved, rebase on master, merge `--no-ff`, push.
