# Open core O3 plan: settings by kits, process required on holes and threads

Spec: `docs/superpowers/specs/2026-11-19-aicad-open-core-design.md` §4.3 (holes/threads), §4.4, §5 row O3. OCCT block
730-739. Branch `claude/project-thread-4hwpxp`. Master at start: 01acf09.

Rules as O1/O2: no shims, aliases or deprecations; every caller in src/, tests/, examples/, docs/ moves in the same
step and the old spelling is deleted. Behaviour unchanged: the goldens (`tests/test_open_core_golden.py`) stay
identical; `help.json.gz` may be re-recorded only for order or a moved name, with the diff in the report. Affected
tests while working; goldens at the end of each task.

## T1. Settings declared by kits

- `aicad.settings` (core, pure): a `Settings` base (a frozen dataclass per `project.toml` section) whose fields carry
  metadata: unit (a `Quantity` dimension or None), help text, a validator (`"module:function"` or a callable), allowed
  values. One generic reader turns a TOML table into the class, refusing unknown keys and bad values with today's
  `bad-profile` messages (same words where a golden or test pins them).
- `Kit.settings: tuple[type[Settings], ...]` with a section handler: a section name has one owner; the core's own
  sections (`project`, `fits`, `drawing`, `materials`, and any other section that is not a process's or a kit's
  domain) are refused to kits. `Process.settings` names its section as today.
- `Profile` keeps `[project]`, `[fits]`, `[drawing]`, `[materials]` (and other genuinely core sections; list them in the
  report with why) and holds the rest as `profile.settings("cnc")` returning that section's object (its defaults
  when the project has no table). `profile.py`'s `_READERS`/`_CHECKS` and every per-process reader and validator move
  into their kits' settings classes. The flat `Profile` fields for kit sections are deleted; every caller (about 86,
  core included, e.g. `profile.cnc_tolerance` in `fab_export.py` and drawings) moves to
  `profile.settings("cnc").tolerance` or the kit's own accessor.
- `aicad help project` is generated from the declarations (core sections, then each kit's in registry order).
- The O2 ratchet's `profile` allowances go to 0.

## T2. `process=` required on hole and thread methods; mech reads the part's process

- The hole and thread methods that default to `process="fdm"` (`hole/spec.py`, `thread/spec.py`, `hole/kernel/holes.py`,
  `hole_checks`, `hole_edge`, `thread_checks`) take `process` as a required keyword, or read it from the part they
  are on where they have one (prefer the part's process: a hole on a cnc part is a cnc hole). Where a printed
  allowance or teardrop applies, it comes from a `Process` hook (`holes`/`threads`: allowance, teardrop and roof,
  modelled or cosmetic) declared by the fdm kit, not from `== "fdm"`.
- Every caller updated (about 361 in tests, `cards/arca.py`, examples, docs).
- The mech kit reads `process_of(part)` instead of the project's process (`kits/mech/spec.py`, `parts.py`, `rack.py`,
  `worm.py`, `planetary.py`): a latent bug fixed; the goldens show whether any example changes (report before
  re-recording).
- The other `"fdm"` leftovers in the O2 ratchet (`_build`'s bare-hole hint, `nema_motor` card, `kernel.members`,
  `lints._FDM`, `port_lints.LAYERED`, profile's default) become `Process` fields; the `"fdm"` ratchet is 0 in the core.

## T3. Toy kit and ratchets

- The pottery kit adds a `[slipcast]` settings section (e.g. shrinkage %, kiln max size) read by its lint; the toy
  settings test is unskipped.
- A flat-name ratchet: no `Profile` attribute for a kit section remains; the process-name ratchet's O3 allowances are
  gone (only non-process kit-name allowances remain, for O5).
- A Hypothesis fuzz test of the settings reader (any valid table round-trips; an unknown key or bad unit is refused
  naming the section and key).

## T4. Docs

Spec §4.4 "Landed in O3"; `docs/guide/` pages and skills that show `project.toml` sections or flat profile names;
kit-help pages for each section.

## Review and merge

A reviewer per task, fix batches re-reviewed, affected tests, goldens, merge `--no-ff` to master, push.
