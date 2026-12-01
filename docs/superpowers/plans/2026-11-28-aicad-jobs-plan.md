# Jobs plan (step 3 of the build file)

Spec: `docs/superpowers/specs/2026-11-28-aicad-jobs-design.md`. Branch `claude/project-thread-mppy9l`, from master
b217747f. Budget: no build-time cost; `aicad jobs` reads only `.aicad/jobs/`.

## T1. `aicad.jobs` and the CLI

- `src/aicad/jobs.py`: the record, start, listing, states (died by pid), cancel (process group), wait, clear, same-run
  dedupe, the 50 kept.
- `cli_run.py`: `--async`, `--new`, the hidden `--job DIR` record writer, SIGTERM -> cancelled.
- `cli.py`: `aicad jobs [show|wait|cancel|clear]`, `--json`, `--tail`, `--timeout`; `aicad cache --clear` takes jobs.
- Tests: `tests/core/test_jobs.py`, `tests/core/test_fuzz_jobs.py`.

## T2. MCP, help, the line under a build

- `mcp_server.py`: `run(async=)`, the `jobs` tool; tool lists and tests.
- `aicad help jobs`; tasks/levels help, the `checks-pass` skill item point to it; the help golden re-recorded.
- The line under a build names `aicad run verify --async` where the project's verify task is that level.

## T3. Close-out

Review fix batch, final review, after-probe (the engine's `sealing` as a job while working at fast), spec Outcome,
CLAUDE.md, §10, renders, theaiserver suite through the coordinator, merge.
