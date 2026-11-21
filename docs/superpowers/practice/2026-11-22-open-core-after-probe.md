# Open core after-probe: a resin-printing kit from outside `src/`

2026-11-21. A new user's probe of the open core (branch `resin-probe` from `023f6bfa`): add a resin-printing (SLA/MSLA)
kit as a project kit, with no edit under `src/`, learning only from `aicad help`, `CLAUDE.md`, `docs/guide/` and the
source (no `docs/superpowers/`, no `tests/kits_toy/`).

## What was built

`examples/resin_probe/`:

- `project.toml`: `[project] kits = ["resin_kit"]`, `process = "sla"`, `material = "resin_standard"`, and an `[sla]`
  section.
- `resin_kit/` (a package beside `project.toml`), registered by `KIT = register(Kit(name="resin", ...))`:
  - `resin_process.py`: `Process("sla", ...)` with three body lints and their `LintInfo`s: `sla-cupping` (a closed
    hollow, read as a solid's inner shell: trapped resin and a vacuum cup on each peel), `sla-thin-wall` (the core's
    `thin_walls` reading against `[sla] min_wall`) and `sla-build-volume` (bounds against `[sla] build_volume`), plus
    `hole-edge`; `printed`, `part_file="stl"`, a colour and `pack="resin_kit.resin_pack"`.
  - `resin_settings.py`: `SlaSettings`, `[sla]`: `layer_height` (checked 0.01 to 0.3mm), `min_wall`, `min_drain`,
    `build_volume`.
  - `resin_materials.py`: `resin_standard`, density 1.18g/cm³ (typical, assumed), modulus 2800MPa, UTS 65MPa,
    elongation 6%, sourced to the Formlabs Standard (Grey V4) data sheet. The sandbox had no network, so the figures
    are from memory and the `Source` says so ("from memory, unread").
  - `resin_lints.py`: the lints module (`CODES`, `lint(code)`).
  - `resin_pack.py`: the fab pack's `resin.md`: each resin part's resin, density, layer height, file, and the wash
    and cure it needs after printing.
  - `help.toml` and `resin_help.py`: an `aicad help resin` topic. It does not show from the CLI (finding 2).
- `parts/base.py`: a hollow 40 x 40 x 12mm figurine base with a 2mm skin and a 3.5mm drain up through its floor.

Results:

| run | result |
|---|---|
| `aicad build parts/base.py --root examples/resin_probe` | ok, 0 warnings (1 info: `hole-stops-at-wall`, the drain stopping in the hollow as meant) |
| `-o base.drain_d=0mm` (sealed) | `sla-cupping`: "a closed hollow of 10368mm³ (36 x 36 x 8mm) inside the body with no way out ..." |
| `-o base.wall=0.4mm` | 6 x `sla-thin-wall`, each naming its two faces (`base.hollow.end` and `base.body.bottom`, ...) |
| `-o base.width=160mm` | `sla-build-volume` along x |
| a misspelt `[sla] min_wal` | `bad-profile`: `sla.min_wal unknown key (keys: layer_height, min_wall, min_drain, build_volume)` |
| `aicad measure ... "mass(base)"` | 10.40g = 8812.76mm³ x 1.18g/cm³: the kit's material is used |
| `aicad export ... --format fab` | 24 files: BOM (process `sla`, material `resin_standard`), STL and 3MF, drawings, STEP, and the kit's `resin.md`, listed in the pack's README |
| `aicad test examples/resin_probe` | ok |

Everything the task asked for was done with no `src/` edit. Two things the docs promise did not work for a project kit
(findings 1 and 2). Each would need a `src/` edit, and neither stopped the work.

## Cost

- **Tool calls:** about 68, the report and commit included. About 30 were reading (guide, kit contract, cast and
  fdm kits as models, lint plumbing), 10 writing files, and 25 building, exporting and checking.
- **Wall time:** about 6 minutes by the sandbox clock (`date +%s` 1795296344 to 1795296691 before the report), plus
  the report and commit. The clock looked fast for the work done, so treat this figure with care.
- **Tokens and $:** not measured. This agent has no access to its own token counts.
- **Stuck points:**
  1. **A stale build cache after editing the kit** (about 3 calls). After fixing a bug in `resin_lints.py`, the
     default build still showed the old `user-code-error`, while a build with a new `-o` ran the fixed code. I first
     suspected a long-lived worker and checked `ps` for one. `aicad cache --clear` (run in the project folder)
     fixed it. The build cache key does not cover the project kit's source (finding 1).
  2. **OCP binding names** (2 builds, my own code): `Bnd_Box.Get()` does not convert in this OCP build
     ("Unable to convert function return value ... Bnd_Box::Limits"), and `TopoDS.Shell_s` does not exist (the kernel
     uses `TopoDS.Shell`). Each `user-code-error` named the kit file and line, so the fix took 1 call each.
  3. **`aicad help` does not see the project kit** (3 calls). `aicad help project`, `lints`, `materials` and `resin`
     showed none of the kit's declarations, and `aicad help --root` does not exist. Calling
     `aicad.profile.load_profile` and then `aicad.help_pages.topic_text` from Python showed them all, correctly
     worded (finding 2).
  4. **An inline datum** (1 call): `Datum.frame(...)` used inline in `.on()` is `unassigned-feature`. The message
     gave the fix.
  5. **No network for the material's source** (2 calls). The data sheet could not be fetched, so the values were
     cited from memory and marked unread.

## Findings: the docs and help

1. **No kit-writing guide.** The only how-to is the "Kits" paragraphs of `docs/guide/claude-code.md`, a dense block
   in a page about the Claude Code plugin. Its worked example is `tests/kits_toy/pottery`, which this probe could not
   read. `aicad help` has no `kits` topic, `docs/guide/projects.md` mentions `[project] kits` in one clause, and
   `aicad help --find kit project process lint` gives 3 hits. What I used in its place: the `aicad.kit`,
   `aicad.process.Process` and `aicad.settings` docstrings (complete and good) and the cast kit as a model.
2. **Help never loads the project.** `cmd_help` (`src/aicad/cli.py`) prints the pages without reading
   `project.toml`. So a project kit's `[sla]` section, lints, material and `help.toml` topic are missing from
   `aicad help project`, `lints`, `materials` and the index. This holds even when the command runs inside the
   project. Two docs say otherwise:
   - `claude-code.md` says "`aicad help project` shows it from the declaration".
   - `aicad.kit_help`'s docstring names "a project's `my_kit.py` and `my_kit.help.toml`" as found.

   The declarations render correctly once the profile is loaded, so only the CLI wiring is missing.
3. **The lint signature is not fully documented.** The guide gives `(shape, part, names, sources, profile) ->
   diagnostics` but does not say what `names` and `sources` are. I learned from `kernel/print_lints.py` and
   `kernel/common.findings_lint` that `names(face)` gives a face's path, `sources(*faces)` gives `file:LINE`,
   `sources.flags(*faces)` gives the flags `allow(on=)` reads, and `sources.node` gives the built node.
4. **No helper API for kit authors.** A kit's lints reach into kernel internals: `thin_walls` is public, but the
   bounds (`_tight_bounds`), `_diag` and `_flags_of` are private. I wrote my own bounds and diagnostic helpers.
5. **A kit's help heading shows its module, not its name.** The index reads "resin_kit kit (import resin_kit)", not
   the `Kit(name="resin")` it registers.
6. **The project kit's import path is temporary.** `[project] kits` puts the project folder on `sys.path` only while
   the kits import, and the docs do not say so. A package's submodules named later by string (`lints_module`,
   `pack`) still import, because the package is in `sys.modules`. A top-level module that a one-file kit names by
   string after loading would probably not import. I did not test this.
7. **Machining boilerplate in a resin pack.** The fab pack's `cam.md` tells a resin part about "+Z is the first
   setup's spindle side" and 6061 tempers. `bom.md` lists "screws: 0, none in the model" rows for a single printed
   part.
8. **`hole-stops-at-wall` cannot be marked as meant.** A drain hole is designed to stop in the hollow, but the
   `hole-stops-at-wall` info fires on it, and the kit has no way to say so. This is only an info, not a warning.
9. **The process colour stops at the STEP.** `Process.colour` colours the assembly STEP only. `aicad render` draws the
   resin part in the default colour.

## `src/` edits that would have been needed

1. `src/aicad/cache.py` (or wherever the build cache key is made): hash the source files of the project's
   `[project] kits` modules into the key, as the part files are. Without this, a kit edit replays stale lints and
   errors until `aicad cache --clear`. This is a correctness bug, not just friction.
2. `src/aicad/cli.py` `cmd_help` (and the MCP resources): load the project's profile from `find_root(cwd)`, or from a
   `--root`, before the pages are written. A project kit's sections, lints, materials and topics then show, as the
   docs promise.

## Suggestions

- Add `docs/guide/kits.md`: a project kit in five files, each with its signature (process, settings, material, a
  lints module, a pack hook), with this probe's resin kit or the pottery toy reproduced in it rather than pointed to.
  Add an `aicad help kits` topic that prints the contract.
- Make the two `src/` fixes above. Add a test: edit a project kit's lint, rebuild, and get the new result with no
  `aicad cache --clear`.
- Export a small, stable `aicad.kit_lints` helper module: `bounds(shape)`, `shells(shape)`, `diag(code, part, msg,
  faces=...)` (source and flags filled in), `thin_walls`. A kit's lints then need nothing private.
- Name a kit in help by its `Kit.name`.
- Let a process word its own `cam.md` row and boilerplate, as `blank` does for the BOM's stock, so a printed process
  gets no spindle text.

## Follow-up (fixed on the O6 branch)

- Finding 1 and stuck point 1: the build cache keys every project kit's source (`aicad.cache.kit_sources`: each file
  of the kit's package, or its module and the project files it imports), so a kit edit misses with no
  `aicad cache --clear` (`tests/test_project_kits.py`).
- Finding 2: `aicad help` loads the project's profile, from the working directory or `--root DIR`, and so does
  `aicad mcp serve`, so a project kit's sections, lints, materials and topics show
  (`aicad.help_pages.load_project_kits`).
- Finding 5: the index names a kit by its `Kit.name` ("resin kit (import resin_kit)").
- Findings 1, 3 and 4 of the docs: `docs/guide/kits.md`, the kit-writing guide with a resin kit worked through, and
  `aicad help kits`. The lint helpers are public, in `aicad.kernel.lint_common`: `diag`, `face_diag`, `flags_of`,
  `tight_bounds` and `mm_text`, renamed from `_diag`, `_flags_of` and `_tight_bounds` with their callers.
- Findings 6 to 9 are carry-overs in `docs/superpowers/roadmap.md` §5.
