# Open core O2 plan: process hooks, the processes as kits

Spec: `docs/superpowers/specs/2026-11-19-aicad-open-core-design.md` §4.3, §5 row O2. OCCT block 730-739.
Branch `claude/project-thread-4hwpxp`, worktree `/home/user/aicad`. Master at start: 0ea1fb0.

Rules for every task (as O1): no shims, no aliases, no deprecation warnings; a move updates every caller in `src/`,
`tests/`, `examples/`, `docs/` (guides, skills, help pages, `"module:function"` strings, module lists in tests) and
deletes the old path. Behaviour unchanged: the O1 goldens (`tests/test_open_core_golden.py`) stay identical. A golden
may be re-recorded only when the diff is a moved source path or module name and nothing else (Daniel approved those
re-records, 2026-11-19); show the diff in the task report. Run only affected tests while working
(`uv run python tools/affected_tests.py --run`, `-- -m "not slow"` for the quick loop); the goldens run in every task
(`uv run pytest tests/test_open_core_golden.py -n 4 -m slow`, about 27 minutes).

**Where each process goes** (decided here; the kit's name is its domain, the process's `kind` is unchanged, so every
`process = "..."` in the examples stays as it is):

| Process | Kit | From |
|---|---|---|
| `fdm`, `sls` | `kits.fdm` | `process.py` |
| `cnc`, `turn`, `gear` | `kits.machining` (new; `turn` and `gear` share the cnc lints) | `processes/cnc`, `turn`, `gear` |
| `cast` | `kits.cast` (new) | `processes/cast` |
| `mould` | `kits.mould` (new) | `processes/mould` |
| `sheet` | `kits.sheet` (new) | `processes/sheet`, `core/sheet.py`'s features |
| `cut` | `kits.cut` (new) | `processes/cut` |
| `timber`, `board` | `kits.framing` | `processes/timber`, `board` |
| `wood` | `kits.wood` | `processes/wood` |
| `tube` | `kits.weld` | `processes/tube` |
| `sewn` | `kits.sewn` | `processes/sewn` |
| `wound` | `kits.composite` | `processes/wound` |
| `none` | the core (`aicad.process`) | |

`kits.cnc` (the CNC machine kit: the router's axes, spindles, controllers) stays the machine kit; it requires
`machining` if it imports it. `src/aicad/processes/` is deleted at the end.

## T1. The router hole-table spot check (pre-existing on master)

`tests/.../test_fuzz_f1_router_pack.py::test_any_hole_rows_mouth_lies_on_an_axis_of_its_feature` fails 12 of 504 cases
when every case is run (P03 `router.y.mplate` 9, P08 `router.x.mplate` 13, P10 `router.x.z.bed` 34/35, P12
`router.x.z.plate` 35, P13 `router.x.z.sw_plate` 2/3, P14 `router.x.z.cap_a` 0, P24 `router.x_sw_plate` 2/3). Find
whether the hole table or the test is wrong; fix the cause (never loosen the test to pass). If the fix changes the
router's fab pack, the router goldens change: report the diff, and re-record only if every changed row is one of these
holes now right.

## T2. Processes registered by kits

- `Kit` gains `processes: tuple[Process, ...]`, a section handler (`aicad.process` or a small `aicad.process_kits`)
  added to `aicad.kit.SECTIONS`: a process `kind` has one owner; a clash is refused naming both kits.
- `aicad.process.PROCESSES` keeps only `none` in its source; reading the registry (`processes()`, `process_of`, every
  `PROCESSES[...]` reader) sees the registered ones. Readers go through one accessor that calls `load_builtin()`.
- Each process's `Process(...)` lives in a light module of its kit (no OCP, no `aicad.kernel`): registering must not
  make `load_builtin` slower by more than 0.3s. Measure it before and after (`python -X importtime` and a timed
  `load_builtin()` in a fresh process) and report both.
- Move `processes/<name>` into the kits per the table; every `"aicad.processes...."` string in `Process` fields, help,
  tests and docs updated. Kits' `requires` updated (the T5 architecture test of O1 must stay green).
- `aicad.process.process_kinds()`, `UnknownProcessError`'s message, `aicad help processes` read the registry.

## T3. Hooks for the by-name wiring

Add to `Process` (defaults None/empty), each replacing one by-name import or branch in the core:

- `features`: `"module:Class"` feature classes with their apply functions; `kernel/feature_apply.py`'s sheet, rib and
  layup branches (`:1347-1358` on O1's master) go through it. Sheet features (`Flange`, `Louvres`, `Corner`, `Hem`, `Jog`,
  `Embosses`, `ExtrudedHoles`, `Perforation`) move to `kits.sheet` and leave `aicad.__init__`'s exports: callers write
  `from aicad.kits import sheet` / `sheet.Flange`. `Layup`, `Rib`: to the kit whose parts use them (read the examples
  and lints; a feature that is general geometry, such as `Draft` if used outside moulding, stays core).
- `drawing`: `"module:function"` notes for a part's sheet and an extra view; replaces `drawing/kernel/drawing.py`'s tube,
  cast, gear, timber imports and `drawing_flat.py`'s sheet unfold.
- `bom`: rows or words a process adds (`kernel/fab_bom.py`'s timber nails).
- `build`: a wrapper round a build (`_build.py`'s cnc and wood calls).
- `plate`: bool, `hole_edge.PLATE_PROCESSES` generated from it. The cnc lints' private helpers that `hole_edge` uses
  move to `kernel/lint_common.py`.
- `pack`: today's `fab_module` renamed, plus a kit-level `packs` on `Kit` replacing `fab_export.KIT_PACKS`.
- `lints`: the lint infos of `lints.py` move to each process's kit (`Process.lint_infos` or the lints module's own
  table); `diagnostics.py`'s hand lists of weld, framing, flex and wood codes come from the registry (process codes,
  and `Kit.codes` for kits that are not processes).
- Branches: `kernel/xcaf.py`'s `"self"` colour, `replies.py`'s and `fab/cam.py`'s process-name branches (`cam.py`'s
  `"sla"` is not a process: read `printed`) go through `Process` fields.
- Not in O2: `holes`/`threads` hooks and the `"fdm"` defaults (O3, with `process=` required); `profile.py`'s settings
  readers (O3).

## T4. Toy kit and the ratchet

- `tests/kits_toy/pottery` adds a process `slipcast` with a feature (a `Foot` ring, say), a lint (`slip-wall`), and a
  drawing note; the toy tests for process, feature, lint and drawing note are unskipped and pass with zero core edits.
- `tests/architecture/test_cnc_out_of_core.py` (or a new `test_process_names_out_of_core.py`): no process kind of a
  registered kit appears as a string or module path in the core (`src/aicad` outside `kits/`), with an explicit,
  commented allowance list only for O3's leftovers (`profile.py` readers, `hole/`, `thread/` defaults). Lower the
  allowance in O3.
- A Hypothesis fuzz test for the process registry (any order of registering kits with distinct kinds gives the same
  registry; a duplicate kind is refused naming both).

## T5. Docs

Spec §4.3 marked landed with what moved where; the analysis-layer and kit-help docs that mention `aicad.processes`;
skills and `docs/guide/` pages; `aicad help processes` and the sheet features' help pages (`sheet.Flange`).

## Review and merge

A reviewer per task (spec compliance, then quality). Fix batches re-reviewed. Then the affected tests (expected: most
of the suite), the goldens, `AICAD_BUDGETS` only if build time moved, merge `--no-ff` to master, push.
