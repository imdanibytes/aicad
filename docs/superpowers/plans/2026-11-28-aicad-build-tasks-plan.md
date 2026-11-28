# Build tasks plan (step 2 of the build file)

Spec: `docs/superpowers/specs/2026-11-28-aicad-build-tasks-design.md`. Branch `claude/project-thread-mppy9l`, from
master 45a8b47e. Budget: no build-time cost (a task is a build with flags); `aicad run` with no task reads only
`project.toml`.

## T1. `aicad.tasks`: reading and planning

- `src/aicad/tasks.py` (pure Python): `Task`, `BUILTIN` (`build`, `check`, `verify`, `fab`), `TaskError`
  (`bad-profile`, via `aicad.settings.refused` so the message names `project.toml` and `tasks.<name>.<key>`),
  `read_tasks(root) -> Tasks` (defaults from `[tasks]`, each task with the defaults and built-in laid under it),
  `plan(tasks, name) -> list[Task]` (depth first, each once, cycles refused naming the loop; unknown names refused
  with near matches, code `unknown-task`), `default_target(root, tasks)`, `build_line(task, target)`.
- `aicad.settings.CORE` gains `"tasks"`; `aicad.profile.load_profile` skips it (as `[cache]`), and `[tasks]` is not
  in any cache key.
- Timeouts parsed with `aicad.supervise.parse_timeout` plus `s`/`min`/`h` suffixes (one parser, shared).
- Tests: `tests/core/test_tasks.py` (every field, refusal, built-ins, defaults, plan order, cycle);
  `tests/core/test_fuzz_tasks.py` (random graphs and random tables, `ci`/`fuzz` profiles).

## T2. `aicad run`, the MCP tool, help, examples

- `cli.py`: `run` subcommand (`TASK`, optional `TARGET`, `--checks`, `--brief`, `--json`, `--dry-run`, the build
  flags as overrides of the task, `-o`, `--root`, `--timeout`). Each step through `_build` with the task's params; an
  `export` step through the export action after a passing build (the pack's build at heavy). Each step supervised
  under its own timeout (`supervise.supervised`), the run in-process when `main(argv)` is called by tests.
- Up to date: a step's `BuildResult.check_cache` with no misses and a verdicts hit (or no checks to measure).
- `aicad run` lists the tasks; `--dry-run` prints the build lines.
- `actions.py`/`mcp_server.py`: a `run` tool with the `--json` reply.
- Help: `aicad help tasks`; `aicad help levels` and the `checks-pass` skill item point to it.
- Examples: `[tasks]` in `examples/router/project.toml` (`target = "parts/router.py"`, `probe-pose`) and
  `examples/engine/project.toml` (`target = "parts/engine.py"`, `sealing`, `valvetrain`).
- Tests: `tests/core/test_run_tasks.py` on a toy project (the spec's §6 running list), the MCP tool, help.

## T3. Close-out

Fix batch from a final review; after-probe (engine and router: `aicad run build` twice, `aicad run sealing`, timings vs
the flag form); spec Outcome, CLAUDE.md line, §10 record, renders; affected tests green; merge `--no-ff` to master.
