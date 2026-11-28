# Build tasks: a project's own tasks in `project.toml`, `aicad run TASK` (step 2 of the build file)

**Date:** 2026-11-28. **Status:** landed 2026-11-28 (approved by Daniel, 2026-11-28: "dont need to ask me unless its destructive").
**OCCT IDs:** none needed.

Step 2 of three agreed on 2026-11-22 (write-up: https://claude.ai/artifact/EFe8mdPfjWvq23XxXbTQNC): (1) check levels,
landed 2026-11-24 (`2026-11-22-aicad-check-levels-design.md`); (2) this spec; (3) jobs, `--async` and `aicad jobs`.

## 1. The problem

Daniel's idea (2026-11-22): the build should read like a Gradle script, where a project adds checks and configures how
they run (fail on first failure, ...), and a task runs by name ("can verify run specific checks ad hoc like gradle can
run specific tasks").

Step 1 gave every knob as a flag: `--level`, `--only`, `--skip`, `--on`, `--fail-fast`, `--timeout`, `-o`. An agent
working on the engine retypes the same long line each time (`aicad build parts/engine.py --level heavy --on
engine.lubrication --only coolant,oil --fail-fast --timeout 3600`), and nothing in the project says which runs matter,
which target is the project's, or what "done" means for it. A second agent, or Daniel, has to be told.

## 2. What a project writes

A `[tasks]` table in `project.toml`. Its own keys are the defaults every task shares; each `[tasks.<name>]` is a task.

```toml
[tasks]
target = "parts/engine.py"        # the project's main target; `aicad run TASK [TARGET]` overrides it

[tasks.sealing]
description = "the coolant and oil passages, exactly"
level = "heavy"
only = ["passages_ok", "walls_ok"]
on = ["engine.cooling", "engine.lubrication"]
fail_fast = true
timeout = "60min"

[tasks.probe-pose]
description = "the router at the probe pose"
target = "parts/router.py"
overrides = { x_pos = "150mm", y_pos = "-150mm", z_pos = "-40mm" }

[tasks.release]
description = "everything, then the fab pack"
depends = ["verify"]
export = "fab"

[tasks.build]                      # a built-in task, changed
skip = ["reach"]
```

A task's fields, each optional:

| Field | Meaning | Flag it stands for |
| --- | --- | --- |
| `description` | one line, shown by `aicad run` | |
| `target` | the file (`parts/x.py[:Class]`), relative to the root | `TARGET` |
| `level` | `fast`, `medium` or `heavy` | `--level` |
| `only`, `skip` | check name prefixes | `--only`, `--skip` |
| `on` | part paths | `--on` |
| `fail_fast` | stop at the first failing check | `--fail-fast` |
| `timeout` | `"90s"`, `"20min"`, `"2h"` or seconds; 0 for none | `--timeout` |
| `overrides` | params, as `-o` takes them | `-o` |
| `depends` | tasks run first, in order; the first that fails stops the run | |
| `export` | after the build passes, an export format (`fab`, `step`, ...; `fab` forces `heavy`) | `aicad export --format` |

Tolerances and pass limits stay in the parts' `checks()`, where the design states them: a task picks which checks run,
when and how, never what passes (the write-up's rule). A part can still move a check's level with `runs_at=`.

**Built-in tasks**, there with no `[tasks]` at all, each changeable by a `[tasks.<name>]` of that name (its fields laid
over the built-in's):

| Task | Is |
| --- | --- |
| `build` | `level = "fast"`: the quick look, what `aicad build` does |
| `check` | `level = "medium"` |
| `verify` | `level = "heavy"`: a pass of the design |
| `fab` | `depends = ["verify"]`, `export = "fab"` |

`[tasks]`'s own keys (`target`, `level`, `timeout`, `fail_fast`, `overrides`) are defaults under each task's own. A
project task sets `level` or takes `[tasks] level`, else fast.

**Refused** (`bad-profile`, naming the line's key, as every section is): an unknown key, a wrong type, an unknown
level or export format, a bad timeout, a task name that is not `[a-z0-9_-]+`, a `depends` naming no task, a cycle of
`depends` (named: `release -> verify -> release`). `[tasks]` is read apart from the profile, as `[cache]` is: it decides
what runs, never a result, so changing it misses no cache entry. The build's own load still refuses a bad section.

## 3. `aicad run`

```
aicad run                       # the project's tasks: name, what it runs, description
aicad run TASK [TARGET] [--checks] [--brief] [--json] [-o NAME=VALUE ...] [--root DIR] [--timeout ...]
aicad run TASK --dry-run        # the build lines it stands for, nothing run
```

- `aicad run TASK` runs `TASK`'s `depends` first (each once, depth first, in order), then `TASK`; the first that fails
  stops the run, and the rest are listed as not run. Each step prints a header (`> verify: parts/engine.py at heavy`),
  then what `aicad build` prints for it (`--brief` and `--checks` pass through); an export step adds what `aicad
  export` prints.
- The target: `TARGET`, else the task's `target`, else `[tasks] target`, else the one `parts/*.py` with a main part;
  else refused (`no-target`, naming the files and `[tasks] target`).
- A flag given on the line wins over the task's field (`aicad run sealing --level medium`): `--level`, `--only`,
  `--skip`, `--on`, `--fail-fast`, `--timeout`; `-o` adds to and replaces the task's `overrides` key by key.
- **Up to date.** A step whose parts all came from the build cache and whose every check replayed from the check
  cache, or whose verdicts did, says `up to date` after its header, as Gradle's `UP-TO-DATE`: nothing measured (a
  check never keyed, a plain `check(...)` or an analysis kit's, is measured, so counts against it). An export step
  always writes, and only after a full pass of its build (exit 0): a partial one's export is not run.
- **Timeout.** A step runs under `--timeout` when given, else its task's `timeout`, else `AICAD_TIMEOUT`, else 600s), as `aicad
  build` does.
- **Exit codes**: as `aicad build` for the last step run (0 ok, 1 a failure, 3 partial and passed), 2 for bad usage
  (an unknown task names the near ones).
- `--json`: `{"task", "target", "steps": [{"task", "target", "level", "up_to_date", "build": <build_summary>,
  "export"?: <export reply> or null (not run after a partial pass), "error"?: {"code", "message"} (a step refused,
  stopped or crashed, with `"build": null`)}], "not_run": [names], "ok"}`.
- `aicad run` lists every task, the built-in ones marked, with the build line each stands for (`--dry-run`'s).

**MCP.** A `run` tool: `{task, target?, root?, level?, only?, skip?, on?, fail_fast?, overrides?}`, the same reply as
`--json`; `run` with no task lists them (`{"tasks": [...]}`).

**Help.** `aicad help tasks`: the table, the fields, the built-ins, an example; the build-file write-up's steps.
`aicad help levels` points to it. The skills' `checks-pass` item names `aicad run verify`.

## 4. What changes for an agent

On the engine: `aicad run build` while working (fast), `aicad run sealing` after a passage change, `aicad run verify`
at a milestone, `aicad run fab` to ship. `aicad run` alone tells a new agent what the project checks. Step 3 turns any
of them into a job (`aicad run verify --async`).

## 5. Where the code goes

- `aicad/tasks.py` (pure Python, no OCP): `Task` (frozen dataclass of the fields), `BUILTIN`, `read_tasks(root)` (the
  file's `[tasks]` made into tasks, built-ins laid under, refused as above), `plan(tasks, name)` (the ordered steps,
  cycles refused), `default_target(root, tasks)`, `build_line(task)` (the `aicad build ...` it stands for).
- `aicad.settings.CORE` gains `tasks`, so the profile reader accepts the section and leaves it to `aicad.tasks`.
- `cli.py`: `cmd_run`, its parser; each step through the existing `_build` (and the export action for `export`),
  each under `supervised` with its own timeout.
- `actions.py` / `mcp_server.py`: the `run` action and tool.
- `aicad help tasks` (`cli_help.py` or the help pages' table).

## 6. Tests

- Reading: each field, each refusal (with the key in the message), the built-ins with no `[tasks]`, a built-in changed,
  `[tasks]` defaults under a task's own, a cycle named.
- Planning: `depends` order, a shared dependency run once, the first failure stopping the rest (`not_run`).
- Running, on a toy project: `aicad run build` equals `aicad build` (same verdicts, same exit), a task's `only`/`on`
  making a partial run (exit 3), flags winning over fields, `-o` merged, the second run `up to date`, an edit making it
  not, `fab` running verify then the pack, `--dry-run` and the list, `--json`'s shape, the MCP tool.
- Changing `[tasks]` leaves the check cache's keys alone (a run after editing only `[tasks]` replays).
- Fuzz (Hypothesis, `ci` and `fuzz` profiles): random task graphs: `plan` puts every dependency before its dependant,
  runs each task once, and refuses exactly the graphs with a cycle; random `[tasks]` tables either read or are refused
  as `bad-profile`, never another error.
- The router and the engine get a `[tasks]` table (`examples/router/project.toml`, `examples/engine/project.toml`),
  each listed and dry-run by the tests; the after-probe runs the router's `build` and `probe-pose` through `aicad run`
  (a real router build is ~90s, too slow for the quick tests).

## 7. Out of scope

- Jobs, `--async`, `aicad jobs`: step 3.
- A task setting a kit's settings section (`[fdm] nozzle` for one task): later, on need; it changes the profile and so
  the cache keys, which is right, but no example needs it yet.
- A task's own checks declared in project.toml (a check is code: it stays in `checks()`).
- Tasks over many targets (`aicad test` stays that).

## Outcome

Landed 2026-11-28 on `claude/project-thread-mppy9l`, merged straight to master.

**What landed.** `[tasks]` in `project.toml` (`aicad.tasks`: the fields of §2, the built-ins `build`, `check`,
`verify` and `fab`, `[tasks]` defaults, `depends`, `export`, every refusal `bad-profile` at its key); `aicad run`
(`aicad.cli_run`: the list, `--dry-run`, each step under its own limit in a child of its own, `up to date`, `--json`);
the MCP `run` tool; `aicad help tasks`; the router's `probe-pose` and the engine's `sealing` and `valvetrain` tasks.
`--timeout` and `[tasks] timeout` take `90s`, `20min`, `2h`.

**Found and fixed on the way (both also on master).** The router's warm rebuild never replayed: 16 holes drilled into
the base after the router's own assembly cut (`zc_mount`) were never stored, because the drilled body's tags were named
through the base's feature graph only and the failure was swallowed (`kernel/drill.py`, `drill_paths`). And the first
build in a process keyed some parts differently from a later one: the built-in kits' import-time profile reads were
counted as the part's (`aicad.kit.load_builtin`).

**After-probe** (the router, 4-CPU cloud box, `aicad run`):

| Run | Wall |
| --- | --- |
| `run build`, cold | 139 s |
| `run build`, nothing changed | 34-43 s (90 s before the drill fix: nothing replayed) |
| `run probe-pose`, cold at that pose, then again | 90 s, 47 s |
| `run check` (medium) warm, then `run build` | 36 s, 34 s |

**Deliberate deviations.** Flags on the line apply to every step of the run, not only the named task (`aicad run fab
--timeout 2h` covers its verify). An export runs only after a full pass (exit 0), as `build_line`'s `&&` says. The
engine's `sealing` task has no `on`: its passage and gland checks are declared at the root, so it picks them by name
(`oil`, `coolant`, `water pump`, `thermostat`, `pickup`). A built-in's own fields win over `[tasks]` defaults
(`[tasks] level = "heavy"` does not make `build` heavy). The names `target`, `level`, `timeout`, `fail_fast` and
`overrides` are `[tasks]`'s own keys, never task names. The kernel's `check_pool.Task` is now `CheckTask`. The run code
is its own module (`cli_run.py`), with `cli`'s shared helpers moved there.

**Carry-overs.**
- The router is never `up to date`: six of its checks are re-measured every build because the check cache cannot key
  them (`tip_ok`, `feet_ok` and `controller_ok`: "user code ran while it measured"; three drilled holes' `under seat`:
  "a part in its tree names a part above it"). They are most of the warm 34 s. Keying them is its own piece of work.
- A task setting a kit's settings section; tasks over many targets.
- Step 3: jobs, `aicad run TASK --async`, `aicad jobs`.
