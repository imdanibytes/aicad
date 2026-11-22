# Check tiers: light checks every build, heavy checks on request (step 1 of the build file)

**Date:** 2026-11-22. **Status:** draft, for Daniel to read. **OCCT IDs:** none needed (no kernel work).

Step 1 of three agreed on 2026-11-22 (write-up: https://claude.ai/artifact/EFe8mdPfjWvq23XxXbTQNC): (1) check tiers and
`aicad verify`, this spec; (2) a project's own tasks in `project.toml`, `aicad run TASK`; (3) jobs, `--async` and
`aicad jobs`. Steps 2 and 3 get their own specs. The quick fixes of GitHub #62 (a sweep's static clash first, a sweep
stopped at its first failure, chambers read once, `--fail-fast`) land in their own thread and are not repeated here.

## 1. The problem

`aicad build --checks` runs every check but the deferred ones (`build_order`, the analysis kits'), every time. On a
big model a few heavy checks are nearly all its cost, and an edit anywhere re-runs them. Measured on the engine (393
parts, 4-CPU cloud box, `claude/project-thread-bncgdg` with master 2ab71c2):

| Run | Wall | What ran |
| --- | --- | --- |
| Cold build | 83 min | everything; `turns` 96 CPU-min, `passages_ok` coolant 22 min and oil 21 min |
| Rebuild, nothing changed | 6 s | every check replayed (check cache) |
| Rebuild, the dipstick rod 2mm to 1.9mm radius | 44 min | `turns`, coolant and oil re-ran in full |
| The same edit (1.8mm), `--skip turns,coolant,oil` | 102 s | the other 125 of 136 checks |

On the router, `reach` is about 57s of a 94s cold build. An agent's tool call and the 600s default `--timeout` both
end long before the engine's heavy checks do.

## 2. Tiers

Every check is **light** or **heavy**.

- **By class.** `Declaration.heavy: ClassVar[bool] = False`. Heavy by default: the sweeps (`RigidSweep`, `Swept`,
  `mech.turns_ok`'s declarations, `mech.folds`), `Reach`, `fluid.passages_ok` (`Passages`), `build_order`
  (`BuildOrder`), and every analysis kit's declaration (`analysis = True`). A kit marks its own classes; the core
  names no kit's check.
- **By the declaration.** Any check takes `heavy=True` or `heavy=False` (`yield check(..., heavy=True)` for a custom
  check that is slow, `heavy=False` for a sweep cheap enough to run every time). It is part of the declaration, so it
  is in the check's cache key.
- **Declared, never measured.** A check's tier never depends on how long it took, so a build's output is the same on
  every machine. When a light check takes over 60s, the build's `slowest` line says so and names `heavy=True`.

`deferred` goes: `build_order` is heavy, and the fab pack runs every heavy check (§4). `analysis` stays, as the flag
`aicad analyse` reads, and an analysis declaration is heavy. No alias or shim for `deferred` (no-deprecations rule):
every caller moves.

## 3. What a build says about the heavy checks

`aicad build` (and every action that builds with checks: `test`, `compare`, `export` other than the fab pack, `render
--highlight diagnostics`, `sim`) runs the light checks. Each heavy check is declared and keyed, not measured; its key
is cheap (the subtree digests are computed for the light checks anyway). Then:

- **Current.** The check cache holds its key: its stored result is the result, exactly as if it ran. It counts in the
  build like any check; a current failure fails the build.
- **Out of date.** The cache misses, and the **last-result index** has an entry for this check: the build reports its
  last status and when, and that it has not run since the change.
- **Never run.** No entry: not run on this model yet.

The last-result index is new: one JSON file beside the check cache (`.aicad/checks/last.json`), keyed by the root
file, the checking part's path and the check's label, holding `{key, status, seconds, at}`. It is written whenever a
heavy check is measured (by `verify`, the fab pack, or `--only`). It only says what was last seen; it never stands in
for a result.

Text form: the counts line covers what ran or was replayed, and one line follows for the rest:

```
ok — 133 checks passed (2 heavy, current)
heavy: 3 out of date (turns: last passed 2h ago; coolant, oil: last failed 2h ago), run by `aicad verify`
```

JSON: the build block gains `"heavy": {"current": [...], "stale": [{"check", "last", "at", "seconds"}], "never": [...]}`.

**Exit code.** A build whose light checks pass and whose current heavy checks pass is `ok` and exits 0, with the
heavy line. It is a pass of what the build checks, not of the design; that is `verify`. (Today's `--only`/`--skip`
partial build still exits 3; it chose its checks by hand.)

## 4. `aicad verify` and the fab pack

- `aicad verify TARGET` builds and runs every check, light and heavy, through the check cache (a current heavy
  check replays). It takes the build's flags (`--only`, `--skip`, `--fail-fast`, `--timeout`, `--json`). It exits 0
  only when everything passed. The MCP server gets a `verify` action, the same reply as `build`.
- `aicad export --format fab` runs verify's checks, so a pack never ships on stale heavy checks. That closes #50: the
  build's heavy line names exactly what the pack will still run.
- `aicad test` follows `build`; `aicad test --verify` follows `verify`.
- `--only NAME` still runs a heavy check alone (as `--only build_order` does today).
- **Ad hoc, like a Gradle task.** `--only` and `--skip` take check names or prefixes, light or heavy (`aicad verify --only coolant,oil`, `--only turns`). New: `--on PATH,...` keeps the checks declared on those parts and below (`aicad verify --on engine.lubrication`), the way Gradle runs `:sub:task`. They combine (`--on engine.valvetrain --only turns`). A run that leaves checks out is partial, as `--only` is today. Step 2 adds named groups of checks a project defines (`aicad run sealing`).

## 5. What changes for an agent

On the engine, the dipstick edit comes back in about 2 minutes (102 s measured) instead of 44 min, with the three heavy checks listed
as out of date. The agent runs `aicad verify` once, at a milestone, in its shell's background (until step 3 gives it
jobs). The skills (`designing-an-object`'s `checks-pass` item) change to "the build is ok, and `aicad verify` passed
before calling the design done".

## 6. Tests

- Tier rules: a class's default, `heavy=` both ways, an analysis declaration heavy, a kit's own class.
- The three states on a toy model with one cheap declared-heavy check: never run, current after `verify`, out of date
  after an edit in its subtree, current again after an edit outside it.
- A current heavy failure fails `build`; a stale one does not.
- The fab pack refuses on a failing heavy check that `build` reported as out of date.
- The last-result index survives a cache GC of unrelated entries (`aicad cache`), and a corrupt index is ignored.
- Fuzz (Hypothesis, `ci` and `fuzz` profiles): over random tier assignments on a toy tree, `verify`'s results are the
  union of `build`'s results and the heavy checks, and a heavy check's replay under `build` equals what `verify`
  measured.
- Goldens and example tests whose counts include `turns`, `reach` or `passages_ok` change their counts; each moves
  to `verify` where it means to check the heavy ones, and is never loosened.

## 7. Out of scope

- A project choosing tiers, tasks, fail-fast and settings: step 2 (`[tasks]` in `project.toml`).
- Background runs: step 3.
- Narrower cache keys for the sweeps and `passages_ok` (a dipstick edit should not invalidate the valvetrain's sweep):
  its own issue. It makes `verify` cheaper after small edits and does not change this design.

## 8. Risks

- A heavy check skipped for a long time hides a failure. The heavy line on every build, and the fab pack running them,
  keep it visible; it never reads as passed.
- Test churn: many example tests count checks. Budgeted as its own task in the plan.
