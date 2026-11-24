# Check levels: fast, medium and heavy checks, coarse to exact (step 1 of the build file)

**Date:** 2026-11-23. **Status:** landed 2026-11-24 (approved by Daniel 2026-11-23). **OCCT IDs:** none needed.

Step 1 of three agreed on 2026-11-22 (write-up: https://claude.ai/artifact/EFe8mdPfjWvq23XxXbTQNC): (1) check levels,
this spec; (2) a project's own tasks in `project.toml`, `aicad run TASK`; (3) jobs, `--async` and `aicad jobs`. Steps 2
and 3 get their own specs. The quick fixes of GitHub #62 (a sweep's static clash first, a sweep stopped at its first
failure, chambers read once, `--fail-fast`) land in their own thread and are used here.

## 1. The problem

`aicad build --checks` runs every check but the deferred ones (`build_order`, the analysis kits'), every time, and each
at full fidelity. On a big model a few exact checks are nearly all its cost, and an edit anywhere re-runs them.
Measured on the engine (393 parts, 4-CPU cloud box, `claude/project-thread-bncgdg` with master 2ab71c2):

| Run | Wall | What ran |
| --- | --- | --- |
| Cold build | 83 min | everything; `turns` 96 CPU-min, `passages_ok` coolant 22 min and oil 21 min |
| Rebuild, nothing changed | 6 s | every check replayed (check cache) |
| Rebuild, the dipstick rod 2mm to 1.9mm radius | 44 min | `turns`, coolant and oil re-ran in full |
| The same edit (1.8mm), `--skip turns,coolant,oil` | 102 s | the other 125 of 136 checks |

On the router, `reach` is about 57s of a 94s cold build. An agent's tool call and the 600s default `--timeout` both
end long before the engine's exact checks do.

## 2. The philosophy (Daniel, 2026-11-23)

Checking is graduated, as an engineer works: a quick look first, a closer one when that passes, the full analysis at
the end.

- **Fast** checks answer "is this roughly right?": coarse, high-level correctness, cheap enough for every build.
- **Medium** checks are the middle ground: basic sweeps, each circuit sealed.
- **Heavy** checks are exact and pedantic: the full certified sweep, a leak traced to its breach, torsional vibration
  of a motor shaft, anything that solves a complex model.

**The heavier the check, the more specific its error.** A fast failure says what and roughly where ("the rod meets
the block near 90deg"); a heavy one gives the pose interval, the distances, the path, the part each point lies in.

**One rule makes it safe: a lower level may miss a problem, never invent one.** A fast or medium check reports a
failure only when it is real (a clash found at a pose is a clash). Its pass means "nothing found at this level", and
the build says so. So a fast failure is always worth fixing, and a heavy pass is the only full pass.

## 3. Levels on checks

A check class says which levels it has, and what each does: `Declaration.levels: ClassVar` maps `fast`, `medium`,
`heavy` to the fidelity it runs at. A check need not have all three: one that is already cheap and exact (`min_wall`,
`fits`, a clearance from `measure`) is the same at every level and declares `fast` alone, which every level runs. One
with no coarse form declares `heavy` alone and runs only there.

First graduated checks (this step):

| Check | Fast | Medium | Heavy |
| --- | --- | --- | --- |
| `mech.turns_ok` and the sweeps (`RigidSweep`, `Swept`) | the rest pose and the joint limits' poses, static clash (#62) | a coarse sweep, 12 poses per coordinate, no bisection; the mesh tier decides, and a pair it finds touching is confirmed by one exact reading before it fails | today's certified sweep: every interval proved, OCCT where the mesh can't decide, the closest pose and distance |
| `fluid.passages_ok` | each opening lies on a cavity, and the circuit's parts touch in one connected graph | each circuit's chambers sealed (today's check, chambers read once) | the same, plus the leak's trail as a polyline with the part at each waypoint (#57 item 4) |
| `fluid.walls_ok` | (none) | today's check, on the chambers medium reads | the same |
| `Reach` | the tool fits at its face, straight in | (none) | today's full approach path |
| `build_order`, analysis kits' checks (vibration, growth, rf) | (none) | (none) | as today |

A check that needs the chambers model (`walls_ok` reads the wall round each sealed chamber) starts at medium, where
that model is first read: fast reads no chambers, so a fast build lists `walls` above its level, as it lists
`build_order`.

Every other check (about 60 classes) is `fast` alone at first: it runs every build, as today. A kit adds coarser or
finer forms to its own classes; the core names no kit's check.

- **On a declaration.** Any check takes `runs_at=` to move it: `runs_at="heavy"` on a slow custom check so it runs
  only at heavy, `runs_at="fast"` on a sweep cheap enough to run exactly every time (the check then runs its
  heaviest form at that level). Set once for every check by the `@declares` wrapper, as `function` is; part of the
  declaration, so in its cache key. (`level=` is taken: `smooth(level="G1")`.)
- **Declared, never measured.** A check's level never depends on how long it took, so a build's output is the same on
  every machine. When a check takes over 60s at fast, the build's `slowest` line says so and names `runs_at=`.

`deferred` goes: `build_order` is heavy-only. `analysis` stays, as the flag `aicad analyse` reads. No alias or shim
(no-deprecations rule): every caller moves.

## 4. Running a level

- `aicad build --level fast|medium|heavy` (default `fast`) runs every check at that level, each at the highest form it
  has up to it: at `medium`, the sweeps sweep coarsely and `min_wall` runs as always. The cache keys a result by its
  level as well, and a heavy result stands in for a medium or fast one of the same key (it is finer).
- `aicad test --level` the same. The MCP `build` action takes `level`.
- `aicad export --format fab` needs `heavy`: it runs it (replaying what is current), so a pack never ships on a coarse
  pass. That closes #50.
- `render`, `inspect`, `measure`, `query` and `sim` with `--checks` run `fast`.
- **Ad hoc, like a Gradle task.** `--only` and `--skip` pick checks by name or prefix at any level (`aicad build
  --level heavy --only coolant,oil`). New: `--on PATH,...` keeps the checks declared on those parts and below (`aicad
  build --level heavy --on engine.lubrication`), as Gradle runs `:sub:task`. They combine. A run that leaves checks out
  is partial, as `--only` is today. Step 2 adds named groups a project defines (`aicad run sealing`).

## 5. What a build says

Every check's row says the level it passed or failed at. Below the counts, one line names what the next level up would
still check, from the check cache and a new **last-result index**:

```
ok — 133 checks passed at fast
medium: 2 current (passed); heavy: 3 out of date (turns: last passed 2h ago; coolant, oil: last failed 2h ago):
  aicad build --level heavy
```

- **Current:** the cache holds this check's key at that level; its stored result is the result, exactly as if it ran,
  and a current failure fails the build.
- **Out of date:** a miss, with an entry in the index: its last status and when.
- **Never run:** no entry.

The index is one JSON file inside the check cache (`.aicad/cache/checks-last.json`), keyed by the root file, the checking
part's path, the check's label and the level: `{key, status, seconds, at}`. It only says what was last seen; it never
stands in for a result. JSON: the build block gains `"level"` and `"above": {"medium": {...}, "heavy": {"current",
"stale", "never"}}`.

**Exit code.** A build is `ok` (exit 0) when every check passed at its level and every current result above it
passed. It is a pass at that level, and the counts line names the level; only `heavy` is a pass of the design.

## 6. What changes for an agent

On the engine, the dipstick edit at `fast` comes back in about the 102s of the skipped run plus the fast forms
(the rest-pose clash, the opening graph: seconds), instead of 44 min. A fast failure is real, so the agent fixes it at
once. It runs `--level medium` after a group of changes and `--level heavy` at a milestone, in its shell's background
until step 3 gives it jobs. The skills' `checks-pass` item becomes "ok at fast while working; ok at heavy before
calling the design done".

## 7. Tests

- Levels: a class's forms, `runs_at=` both ways, a fast-only check running at every level, a heavy-only one only at
  heavy, a kit's own class.
- No invented failures: for each graduated check, a fixture where the fast and medium forms pass and heavy fails (a
  clash between two sampled poses, a leak only the trail finds), and none where a lower form fails and heavy passes.
- The three states on a toy model: never run, current after a heavy run, out of date after an edit in its subtree,
  current again after an edit outside it; a heavy result replays for a fast run of the same key.
- The fab pack refuses on a heavy failure that a fast build passed.
- The index survives `aicad cache` GC of unrelated entries; a corrupt index is ignored.
- Fuzz (Hypothesis, `ci` and `fuzz` profiles): on random toy mechanisms, every failure a fast or medium sweep reports
  is confirmed by the heavy sweep at the same pose, and a heavy run's results cover every check a fast run reports.
- Goldens and example tests whose counts include the sweeps, `reach` or `passages_ok` change; each picks the level it
  means to check, and none is loosened.

## 8. Out of scope

- A project choosing levels, tasks, fail-fast and settings: step 2.
- Background runs: step 3.
- Coarse forms for the remaining checks, kit by kit, as they turn out slow.
- Narrower cache keys for the sweeps and `passages_ok` (a dipstick edit should not invalidate the valvetrain's sweep):
  its own issue.

## 9. Risks

- A heavy check left too long hides a failure. The line under every build and the fab pack needing heavy keep it
  visible; a fast pass never reads as a full pass.
- A coarse form that can invent a failure breaks the rule; the fuzz test above guards each graduated check.
- Test churn across the examples; budgeted as its own task in the plan.

## Outcome

Landed on master 2026-11-24 from `claude/project-thread-mppy9l` (plan `2026-11-23-aicad-check-levels-plan.md`): the
`aicad.levels` forms, `runs_at=` on every declaring function, `deferred` removed, the check key by form and the verdict
key by level, a heavier result standing in for a lighter one, the last-result index, the line above a build's level
(current, out of date, never run, not cached), `--level` and `--on PATH`, the fab pack at heavy, graduated sweeps,
`passages_ok` and `reach`, and their fuzz tests (a lighter failure is a heavy failure). Two reviews; their findings
fixed (a failure counted once at its own form; exploded renders build at their own level; heavy sweeps read the built
pose, which a fuzz generator of tangent pins now catches).

**After-probe, the engine** (`examples/engine` on its branch with this merged, 4-CPU cloud box; baseline §1):

| Run | Wall | Before |
| --- | --- | --- |
| Cold build, fast | 501 s | 83 min (all checks) |
| Rebuild, nothing changed, fast | 8 s | 6 s |
| The dipstick edit, fast | 186 s | 44 min |
| The dipstick edit, medium | 407 s | 44 min |
| The dipstick edit, heavy | over 90 min, not finished (the box restarted) | 44 min without build orders |

A fast build says what heavy would still check: `medium: 5 never run (turns(cycle), oil circuit, coolant circuit,
intake, ...)`. Fast `turns(cycle)` still takes 94s (the cycle's cam drives and belts solved at its three poses), and
heavy now runs the default `build_order` of every multi-child assembly (36 on the engine), which no `--checks` build
ran before: heavy is the fab pack's cost.

Carry-overs: graduated forms for `tip_ok` and `cables_ok` (they dominate the router's fast build); fast `passages_ok`'s
connectivity half; narrower cache keys for the sweeps and `passages_ok` (an edit anywhere invalidates them); a cheaper
fast form for a timed cycle sweep; steps 2 (a project's `[tasks]`, `aicad run TASK`) and 3 (jobs, `--async`). The
goldens recorded before levels build through `tests/golden_compare.as_recorded`, which patches the private
`kernel.measure.run._form` to leave build orders and analyses above heavy as master deferred them; re-recording them at
plain heavy would retire it.

Deliberate deviations from the text above, kept on review:

- **The fab pack runs the analyses too.** `aicad export --format fab` runs at heavy, and heavy includes the analysis
  kits' checks (vibration, growth, rf, thermal), which before this step ran only under `aicad analyse`. A failed
  analysis now refuses the pack like any other failed check: a pack ships only on a full pass of the design.
- **Every multi-child assembly lists a `build_order` above a plain build.** An assembly of two or more children that
  declares no `build_order` gets the default one (`_default_orders`), which is heavy alone, so a fast or medium build
  lists it in the line under its counts ("heavy: N never run (build_order, ...)"), not only the assemblies that
  declare one. Its state is read like any other check's: the order is part of what a heavy run would still check.
- **The last-result index lives inside the cache directory** (`.aicad/cache/checks-last.json`, a name the cache's
  collector skips), not beside it as §5 says: a `BuildCache` then owns everything it writes.
- **A fourth state, not cached.** A check the check cache never keys (an analysis kit's, `keyed = False`) is never
  current, so its last-result entry says nothing of this model: it is listed `not cached`, not out of date, and the
  line names `aicad analyse FILE` for the analyses beside `aicad build --level heavy`. The JSON's level gains
  `"uncached"` when it has one.
- **`walls_ok` from medium.** Not in the first draft's table: it needs the chambers model, which fast never reads
  (fast `passages_ok` probes the openings alone), so its lowest form is medium and a fast build lists it above (§3).
- **Fast `passages_ok` reads the openings only.** The connectivity half of §3's fast form (the circuit's parts touching
  in one connected graph) is not implemented: fast checks each opening's probe point against the placed bodies and
  says it did not check sealing. Carried over.
- **Heavy reads the rest pose exactly.** A sweep whose built pose lies between its steps gains that pose as a step of
  its own at heavy (a box's line: each slide's built position along it), so heavy reads every pose fast and medium
  read (§2): its 0.1mm bisection, which never starts from a touch the slack parts, stepped over a touch microns long
  there (two pins built tangent). Heavy step counts move by one where the rest pose is not a step; the goldens holding
  heavy sweep results were re-recorded for that reading alone.
- **The `turns_decls` golden** was re-recorded for the declarations' new `rest_t` field alone.
- **The router's cold build** on the 4-CPU cloud box: 152s at fast against 192s at heavy. `tip_ok` and `cables_ok`
  dominate the fast build; both are candidates for graduated forms later.
