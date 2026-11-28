# Jobs: `aicad run TASK --async` and `aicad jobs` (step 3 of the build file)

**Date:** 2026-11-28. **Status:** landed 2026-11-28 (approved by Daniel, 2026-11-28: "dont need to ask me unless its destructive").
**OCCT IDs:** none needed.

Step 3 of three agreed on 2026-11-22 (write-up: https://claude.ai/artifact/EFe8mdPfjWvq23XxXbTQNC): (1) check levels,
landed 2026-11-24; (2) build tasks, `aicad run TASK`, landed 2026-11-28 (`2026-11-28-aicad-build-tasks-design.md`);
(3) this spec. Daniel's first ask (2026-11-22): "have aicad run jobs and report results of those jobs via the cli? can
be async or sync jobs?"

## 1. The problem

A heavy run is long: the engine's `verify` is over 90 minutes on the cloud box, its `sealing` tens of minutes. An
agent's tool call ends at its own limit (often 2 to 10 minutes), and a shell job started with `&` is lost when the
shell or the session ends, with no record of what ran, where its output went, or how it ended. Today an agent either
waits (and blocks), or runs it in its own shell's background and greps a log it named itself. Two agents on one project
can start the same heavy run twice.

## 2. What it does

```
aicad run verify --async            # starts it, prints the job and returns at once
job 3 started: verify on parts/engine.py at heavy (aicad jobs show 3; aicad jobs wait 3)

aicad jobs                          # the project's jobs, newest first
  3  verify      parts/engine.py   running   12m (step 1 of 1)
  2  sealing     parts/engine.py   failed    31m  coolant circuit: leaks at ...
  1  build       parts/engine.py   passed    3m

aicad jobs show 3 [--json]          # its state, its steps' results so far, and its output (--tail N lines)
aicad jobs wait 3 [--timeout 10m]   # blocks until it ends (or the limit), then prints what show prints; exit = the job's
aicad jobs cancel 3                 # stops it (its process group), state cancelled
aicad jobs clear                    # removes the finished jobs' records (never a running one)
```

- **A job is an `aicad run`** in a process of its own, detached from the terminal (its own session, so closing the
  shell or ending the agent's tool call doesn't end it), with its stdout and stderr in the job's log. Every flag `aicad
  run` takes, `--async` passes on (`--level`, `--only`, `--skip`, `--on`, `--fail-fast`, `--timeout`, `-o`, `TARGET`);
  each step keeps its own limit as in a plain run.
- **The record**, one folder per job under the project's cache, `<root>/.aicad/jobs/<id>/`: `job.json` (`{"id",
  "task", "target", "argv", "pid", "started", "updated", "finished", "state", "exit", "steps": [<step record as `aicad
  run --json` gives it>], "step": <the step running>, "of"}`) and `log.txt`. The job updates `job.json` as each step
  starts and ends (written whole, through a temp file and a rename, so a reader never sees half of it). `id` counts up
  per project.
- **States**: `running`, `passed` (exit 0), `partial` (exit 3), `failed` (exit 1), `cancelled`, `died` (its process is
  gone and it never wrote an end: a crash past `aicad run`'s own handling, the machine restarted). Read, never stored
  stale: `aicad jobs` checks a running job's pid each time.
- **The same run twice.** `--async` for a task, target and flags equal to a running job's returns that job (`job 3
  already running: verify on parts/engine.py`), as Gradle's daemon would share it; `--new` starts another anyway.
- **The line under a build** names the job form for the heavy level: `heavy: 3 out of date (...): aicad run verify
  --async`, where the project's `verify` is that level (else the `aicad build --level heavy` line as now).
- **Kept**: the newest 50 finished jobs; older ones are cleared when a job starts. `aicad cache --clear` clears them
  with the cache.
- **Exit codes**: `--async` 0 when the job started (or was already running), 2 for bad usage (checked before it
  starts: an unknown task, no target, a bad flag); `jobs wait` the job's own exit (1 for died or cancelled), 4 when its
  `--timeout` ran out with the job still running; `jobs show`/`cancel` 2 for no such job.

**MCP.** The `run` tool gains `async`: its reply is the job (`{"job": {...}}`) at once. A `jobs` tool: `{action:
"list"|"show"|"wait"|"cancel", id?, timeout?, tail?}`, the same records as `--json`; `wait` waits at most the MCP
call's limit, then returns the job as it stands. An agent starts `verify` async, carries on at `fast`, and reads the job
when it ends.

**Help.** `aicad help jobs`; `aicad help tasks` and `levels` point to it; the skills' `checks-pass` item: "start `aicad
run verify --async` when a design is ready, carry on, and read it with `aicad jobs wait`".

## 3. Where the code goes

- `aicad/jobs.py` (pure Python, no kernel): the record (`Job`, read and written through a rename), `jobs_dir(root)`,
  `start(root, argv)` (the next id, the folder, `subprocess.Popen([sys.executable, "-c", <aicad.cli main>, "run", ...,
  "--job", dir], start_new_session=True)` with the log as stdout and stderr, the pid written), `listing(root)`,
  `state(job)` (the pid check), `cancel(job)` (SIGTERM to its process group, SIGKILL after a grace), `wait(job,
  timeout)`, `clear(root)`, `same(root, argv)`.
- `cli_run.py`: `--async` and `--new`; the hidden `--job DIR` that makes a run write its record as it goes (each step's
  record into `job.json`, the end state and exit at the end, `cancelled` on SIGTERM).
- `cli.py`: `aicad jobs` and its four verbs; `aicad cache --clear` takes the jobs folder too.
- `mcp_server.py`: `run(async=)`, the `jobs` tool.
- `diagnostics.py` / `build_levels.py`: the line under a build names `aicad run verify --async` where it fits.

## 4. Tests

- On a toy project: `--async` returns at once, the job reaches `passed` with the same step records as a plain `aicad
  run --json`; a failing task reaches `failed` with its exit; `jobs wait` returns the job's exit and times out with 4;
  `cancel` stops a running job (a task held in a slow check: a toy check that sleeps on a file's existence, no
  wall-clock asserts) and leaves it `cancelled`; a job whose process is killed outright reads `died`; the same run
  twice returns the running job, `--new` starts a second; `clear` keeps a running job; the 50 kept; a half-written
  `job.json` never read (the rename); `aicad jobs` with no jobs; ids count up across processes.
- `--async` with bad usage exits 2 and starts nothing.
- The MCP `run(async=true)` and `jobs` tool.
- Fuzz (Hypothesis, `ci` and `fuzz` profiles): random sequences of job records written and read concurrently by two
  processes' writers never give a reader a torn record; random state/pid combinations map to exactly one state.
- Tests leave no process behind (each fixture cancels and reaps what it started).

## 5. Out of scope

- A daemon or a queue: jobs run at once, in parallel, each its own process; a project that starts five heavy jobs runs
  five. A limit (`[tasks] jobs = 2`, queueing the rest) can follow on need.
- Jobs on another machine (theaiserver): a job is local to the project's machine.
- Notifications when a job ends (an agent waits or polls with `jobs wait`).

## Outcome

Landed 2026-11-28 on `claude/project-thread-mppy9l`, merged straight to master. The build file's three steps are done.

**What landed.** `aicad.jobs` (the record under `.aicad/jobs/<id>/`, written whole under a lock; ids that never repeat;
states read live from the job's whole process group; cancel by process group; the 50 newest kept), `aicad run
--async`/`--new`, `aicad jobs [show|wait|cancel|clear]` (`aicad.cli_jobs`), `aicad cache --clear` taking finished jobs,
the MCP `run(async_=)` and `jobs` tools, `aicad help jobs`, and the line under a build naming `aicad run verify --async`
(or `aicad run check`) when the project's task of that level runs the same checks on the same file and params.

**After-probe** (the engine, 4-CPU cloud box): `aicad run sealing --async` returned in 1 s; `aicad run build` at fast
ran beside it in 437 s; `aicad jobs` showed `running 7m (step 1 of 1)`; the job ended `partial` (its `only` list,
passed) after 7 min at heavy, and `aicad jobs wait` read it back with its log.

**Deliberate deviations.** Dedupe keys on the task, the resolved targets and the flags that change what runs (not the
argv as typed; `--brief`, `--checks` and `--debug` left out). A step record that failed carries `"failure"`, its first
error in one line, in plain `aicad run --json` too. `BuildResult` carries the build's `target` and `overrides` (not in
`to_dict`) so the line under a build can tell whether a task would build the same thing. A hidden `aicad run
--no-fail-fast` carries an explicit `fail_fast=False` from the MCP tool into a job. A job's state reads `died` only when
no process of its group is left, and a cancel noted before the signal reads `cancelled`. `jobs wait --timeout 0` waits
with no limit, as 0 does everywhere else. Jobs need `os.fork` and `os.killpg`: on Windows `--async` is refused.

**Carry-overs.**
- A limit on jobs running at once (`[tasks] jobs = 2`, queueing the rest).
- Notifications when a job ends; jobs on another machine.
- `tests/test_m2c_examples.py::test_each_project_tests_clean[plotter]` fails on master already (structure-unsolved,
  GitHub #70).
