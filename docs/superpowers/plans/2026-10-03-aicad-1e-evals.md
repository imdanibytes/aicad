# aicad Milestone 1e: Evals, and the design-time loop — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** build the measurement every later milestone is judged by, and use it once. This plan delivers the 1e spec (`docs/superpowers/specs/2026-10-03-aicad-1e-evals-design.md`, approved section by section 2026-10-03):
- **the trace** (`AICAD_TRACE`): one JSON line per CLI or MCP call, written identically by both surfaces, nothing at all when unset (spec §2);
- **the harness** under `evals/`, run as `uv run python -m evals ...`: run manifests, a runner with a Claude Code adapter, gates re-run by the harness, an evidence-bound scorer whose evidence is re-run, agreement, the §5 metrics, run records and reports (spec §3, §4, §5);
- **the task suite**: the dev set converted from the practice rounds, about 7 researched held-out tasks with a recorded leak check, and about 5 modification tasks with `start/` projects (spec §1);
- **the baseline**, recorded and scored, with scorer agreement of at least 80% before any arm runs, and frozen as M3a's bar (spec §7.1, §7.4);
- **three improvements under test**: `aicad review`, `aicad test --strict` and the `reviewing-a-design` skill (spec §6), each self-contained and revertible as a unit;
- **the arms** and the adoption decision by spec §7's rule, fixed here before any result (spec §7.2, §7.3);
- the 1e spec's status, the main spec's §10 (1e done; the 1d carry-overs moved), the roadmap, the friction log and the ledger.

**Architecture:**
- **The trace (`aicad.trace`, pure).** A `Call` is started where a command enters a front end and finished where its reply is complete: in the CLI around each handler (`cli._traced`), and in the supervising parent for a build it killed or saw crash (`supervise._report`); in the MCP server around each worker call (`AicadTools._reply`) and each skill resource read. Both surfaces hand it the same dict forms (`BuildResult.to_dict()` and the action's output), so their records are equal but for time, duration and surface. The worker never writes. Unset, `trace.start()` returns None and nothing else runs.
- **The harness (`evals/`, not in the package).** It never imports aicad: it drives a checkout's CLI (`--json`) through `evals.aicad.Aicad`, so one harness measures any checkout. A run is a manifest (`evals/runs/<date>-<arm>/manifest.json`) whose sessions move through states `planned → prepared → ran → gated → scored`; every command is idempotent and resumes from the manifest. Sessions call aicad through a per-session wrapper (`bin/aicad`) that sets `AICAD_TRACE`. Grading is gates (re-run by the harness), then a blind scorer's JSON verdict whose every evidence command or quote the harness re-runs, then a second scorer on a seeded 25% sample. Metrics and the adoption rule are pure functions of the trace, the verdicts, the gates and the usage.
- **Arms as checkouts.** The baseline runs from a worktree made in Task 7 at commit **B**: the product as Tasks 1 to 6 leave it. Each single-feature arm runs from a branch made of B plus that feature's product commit; the combined arm from B plus all three. No feature can leak into another arm's sessions (a listed skill, a `--help` line).
- **`aicad review` (`aicad.review`, pure; the `review` action).** It builds, then judges every Check item of every listed skill as holds, fails or needs-judgement, from optional machine forms in each skill's `aicad.toml` (`[review.<id>]`).
- **`aicad test --strict` (`aicad.strict`, orchestration).** It rebuilds each part file under ±10% perturbations of its Length and Angle params (capped) and warns `check-never-fails` for a check that passes under every one.
- **The `reviewing-a-design` skill.** A ninth skill in the package; two new `[match]` keys (`assemblies`, `checked`) list it for an assembly and for any build with `checks()`.

**Tech stack:** Python 3.14, the existing aicad CLI and MCP server (`mcp` SDK 2.2), `tomllib`, `json`, `hashlib`, `subprocess`, `random`/`math` (sampling, Fisher's exact test, a bootstrap), pytest. No new dependency.

**Spec:** the 1e spec above, and `docs/superpowers/specs/2026-09-26-aicad-design.md`: §4.2 (codes), §4.3 (structured results), §6 (the CLI, MCP and skills), §8.5 (AI evals), §10 (the 1e row, the 1d carry-overs).

**Evidence** (what 1e formalises):
- the practice briefs and references: `docs/superpowers/practice/m2d/` (`BRIEF.md`, `TASKS.md`, `PARTS.md`, `rerun/`), `docs/superpowers/practice/bed/` (`BRIEF.md`, `TASKS.md`, `PARTS.md`, `SCORES.md`), `docs/superpowers/practice/m2/TASKS.md`, `docs/superpowers/practice-parts.md`;
- the scorer brief `.superpowers/sdd/m2d-rerun-scorer-brief.md`;
- the misses the loop could not see: `docs/superpowers/practice/bed/SCORES.md` ("Feedback gaps the inner loop did not catch"), `docs/superpowers/practice/m2d/rerun/SCORES.md` (self-scores against the scorer).

**Plan style:** as M2d: each task gives **Files**, **Interfaces** (exact names and signatures), **Design**, **Tests** (the contract: written first, watched failing, all implemented) and **Steps**. Code is shown for every seam where a name or a format is binding. **Tasks 7 and 11 are run by the controller**: an implementer writes the files and tests those tasks name; the practice sessions, the scorers and every judgement are the controller's.

## File structure

```
src/aicad/
  trace.py                     NEW  pure: AICAD_TRACE records (Task 1)
  review.py                    NEW  pure: judging Check items from their machine forms (Task 8)
  strict.py                    NEW  orchestration: perturbed rebuilds, check-never-fails (Task 9)
  cli.py                       MOD  trace around handlers (1); `review` (8); `test --strict` (9)
  supervise.py                 MOD  the parent records a build it stopped (1)
  mcp_server.py                MOD  trace in _reply and skill reads (1); `review` tool (8); test strict params (9)
  actions.py                   MOD  `review` action (8); run_tests strict (9)
  replies.py                   MOD  review_text (8); strict lines in test_text (9)
  diagnostics.py               MOD  check-never-fails in ADVISORY (9)
  skills/__init__.py           MOD  [review.<id>] forms (8); Match.assemblies, Match.checked (10)
  _build.py                    MOD  skill matching sees which parts have checks (10)
  skills/*/aicad.toml          MOD  machine forms for the items listed in Task 8
  skills/reviewing-a-design/   NEW  SKILL.md, aicad.toml, resources/, example/ (10)
evals/                         NEW  the harness: test tooling, never shipped
  README.md                         developer doc: the trace format (1), the harness and the Claude Code procedure (2)
  __init__.py, __main__.py          `uv run python -m evals <command>`
  model.py                          the manifest, sessions, states, paths
  tasks.py                          task folders: task.toml, task.md, reference.md, start/
  aicad.py                          a checkout's CLI as a subprocess (never traced)
  runner.py                         plan, prepare, collect, status
  adapters/__init__.py, adapters/claude_code.py
  gates.py                          build, test, export, determinism; keeps; strict measurement (9)
  verdicts.py                       the verdict schema, reproduction, evidence re-run (3)
  scoring.py                        blind packets, the second sample, rechecks, rulings, agreement (3)
  trace.py                          reading trace files (4)
  signals.toml, metrics.py          attribution table; per-session metrics (4)
  report.py                         results.json, REPORT.md, worst tasks, the adoption rule, noise, the bar (4)
  briefs/base.md                    the practice agents' brief (2)
  briefs/arms/{review,strict,reviewer}.md   each arm's instruction (8, 9, 10)
  briefs/scorer.md, briefs/recheck.md       (3)
  tasks/dev/<18 ids>/                (5)
  tasks/held-out/<7 ids>/, README.md, LEAK-CHECK.md   (5)
  tasks/modification/<5 ids>/, START-CHECK.md          (6)
  runs/<date>-<arm>/                 run records (7, 11)
  bars/m3a.json                      M3a's regression bar (7)
  tests/                             the harness's own tests, collected by the normal suite
tests/
  test_trace.py, test_mcp_trace.py                           (1)
  test_review_forms.py, test_review.py, test_review_cli.py  (8)
  test_strict.py, test_strict_cli.py                        (9)
  test_skill_match_review.py                                (10)
  fixtures/review_skills/reviewed/                          (8)
pyproject.toml                 MOD  testpaths, pythonpath; sdist excludes /evals (2)
.gitignore                     MOD  blind packets, worktrees (2)
```

## Global Constraints

- **Inherited.** Everything in `.superpowers/sdd/m2b-constraints.md` still applies (and through it m2a, m1d, m1c, m1b, m1a), and so do the M2d plan's binding values. In particular:
  - Only `src/aicad/kernel/` imports OCP. The pure layers never import OCP or `aicad.kernel` (`tests/test_meta.py`). **1e adds these pure modules to `PURE`**: `aicad.trace` (Task 1), `aicad.review` (Task 8). `aicad.strict` is orchestration (it imports `aicad.project`), as `aicad.determinism` is.
  - Every exception raised by aicad code derives from `aicad.errors.AicadError`; codes are kebab-case; messages start with the path of the thing at fault; lengths carry units (`2mm`), angles `deg`.
  - Test oracles never call the code under test or its helpers.
  - **Never run a script that may crash natively as bare `python`**: `uv run python tools/quiet.py probe.py`.
  - **Process cleanup:** kill only PIDs you started, checked with `ps -p <pid> -o command`; never `pkill -f` or `killall`.
  - **OpenCascade catalog:** any OCCT misbehaviour found (in a session, a gate or a scorer's measure) gets an entry in `docs/superpowers/occt-issues.md`.
  - **CPU and battery** (the user's standing rule): at most one full suite at a time, never alongside practice agents or another suite; run the task's own tests while iterating and the full suite once at the end of the task; after a run, check for stray `python` processes you started (by PID) and end them.
- **The harness is test tooling, not product** (spec Principles, §3):
  - It lives under `evals/` at the repo root. It is not in `src/aicad`, not an `aicad` command, and not in the installed package: the wheel ships only `src/aicad` (`[tool.hatch.build.targets.wheel] packages = ["src/aicad"]`, unchanged) and the sdist excludes `/evals` (Task 2).
  - It runs as `uv run python -m evals <command>` from the repo root.
  - Its tests live in `evals/tests/` and run in the normal suite: `[tool.pytest.ini_options] testpaths = ["tests", "evals/tests"]`, `pythonpath = ["."]` (Task 2).
  - Its tests use canned sessions (trace files, reports, verdicts, gates, usage written as fixtures), **never live agents**. A test may run the aicad CLI on a tiny fixture project.
  - It never imports `aicad` (`evals/tests/test_packaging.py` checks): it drives a checkout's CLI, so it can measure any commit.
  - Its own aicad calls are never traced: `evals.aicad.Aicad` removes `AICAD_TRACE` from the child's environment.
- **The trace** (spec §2):
  - `AICAD_TRACE` unset or empty: nothing is read, computed or written, and no output, exit code or reply changes.
  - A trace record that cannot be made or written is dropped silently: never an error of the command, never a line on stderr.
  - Every record carries `"trace": 1` and exactly the keys `trace.RECORD_KEYS` (Task 1).
  - Documented for developers only: `evals/README.md` ("The trace") and `aicad.trace`'s docstring; never the user `README.md` or a skill (Task 1 checks).
- **The scorer's verdict** is JSON with the schema of Task 3 (`"verdict": 1`). Every yes or no carries evidence: an aicad command (`build`, `measure`, `inspect`, `query`, `test`) and the result the scorer saw, or a quote from a project file. The harness re-runs every piece of evidence and records whether it reproduced.
- **The adoption rule, fixed now** (spec §7.3, verbatim; Task 4 codes it, Task 11 applies it). An improvement ships if both hold, on its tasks:
  - it raises successes by at least 2 of 12 sessions, or raises the must-haves met by at least 10% with no drop in successes; and
  - it raises the token cost by no more than 50%.
  The combined arm decides whether the winners stack. An improvement that fails the rule is recorded with its numbers and is not merged.
- **Agreement before arms** (spec §4.3, §8.3): scorer agreement of at least 80% per item on the double-scored sample (as Decision 13 defines "per item") before any arm runs; if lower, the scorer brief is fixed and the sample re-scored.
- **Process rules for agent sessions and the controller** (spec §3):
  - at most 3 sessions (practice agents and scorers together) at once;
  - no pytest inside sessions, ever;
  - probes only via `tools/quiet.py`;
  - kill only your own PIDs, never `pkill -f`;
  - one full suite at a time, never while sessions run; `gate` and `score-collect` build, so they run between batches, not beside three agents.
  - Sessions use public sources only, never `reference.md`; each writes only its own directory; the report is returned as text and the harness saves it.
- **The held-out fence.** `evals/tasks/held-out/` and `evals/tasks/modification/` are never read by an implementer of Tasks 8, 9 or 10, nor while writing or tuning a skill, an example or a brief. The baseline's session projects and reports are not read by those implementers either. The dev set may be read freely.
- **Frozen between baseline and arms.** From commit B (Task 7) to the end of Task 11's sessions, the only product changes are Tasks 8, 9 and 10. No skill, example, README text or brief is tuned in between.
- **The improvements are self-contained and revertible as a unit.** Each of Tasks 8, 9 and 10 makes exactly two commits:
  - **the product commit**: `src/`, `tests/`, `README.md` and the main spec's lines for that feature, and nothing else. It is the unit Task 11 cherry-picks onto B and, if the feature does not ship, reverts on `1e-evals`. Fix rounds are squashed into it before the next task starts (`git reset --soft <the commit before it>`, then commit again; interactive rebase is unavailable).
  - **the harness commit**: its arm's brief, any `evals/` change, the 1e spec's decision records and any `LEAK-CHECK.md` row. It is never reverted, so what was tried stays recorded.
  The product commit touches only its own files and regions, so `git cherry-pick` onto B and `git revert` on `1e-evals` each apply cleanly. None names another: `aicad review`'s output never mentions `--strict` or the skill; the skill never mentions `aicad review` or `--strict` (step 5 breaks checks by hand with `-o`); `--strict`'s output names neither. Cross-links, if any, are the close-out's (Task 12), between adopted features only.
- **Code sets.** 1e adds exactly one diagnostic code: `check-never-fails` (warning, in `ADVISORY`: `allow()` refuses it, it never stops a build), added by Task 9 with its spec §4.2 line. Every other refusal uses an existing code (`bad-request`, `bad-skill`).
- **Schema 1, additive.** Every structured reply keeps `"schema": 1`; new keys only: `aicad review --json` and the MCP `review` tool are a new reply kind (Task 8); an `aicad test --json` part entry gains `"strict"` when `--strict` is given (Task 9). The trace is not a reply; it has its own `"trace": 1`.
- **Skills format.** Additive: `[review.<id>]` tables in `aicad.toml` (Task 8); `[match]` keys `assemblies` and `checked` (Task 10). Readers ignore what they do not know; the strict check refuses unknown keys and values, as today.
- **Copy.** Skills, briefs, references and READMEs are written as the repo's docs are: plain English, short sentences, British spelling in prose, units on every number; a rule of thumb is labelled `typical` or carries its source.
- **Compatibility.** Every existing test keeps passing, with only these sanctioned edits (each task's report lists each one it made):
  1. `tests/test_meta.py`'s `PURE` gains `aicad.trace` (Task 1) and `aicad.review` (Task 8).
  2. `tests/test_worker_actions.py::test_the_registry_names_every_action`: `ACTIONS` gains `"review"`, and the `needs_build` set gains it (Task 8).
  3. `tests/test_mcp.py`: the tool set gains `"review"`, read-only (Task 8); a test asserting the `test` tool's or action's params exactly gains `strict` and `strict_rebuilds` (Task 9).
  4. `tests/test_skills.py`: `NAMES`, `CHECK_IDS` and `MATCHES` gain `reviewing-a-design`; `tests/skill_blocks.py`'s `IDS` gains it; a test asserting the whole skills block (or the exact list of skill names) of a build that has checks or an assembly gains the `reviewing-a-design` block, and nothing else (Task 10). A test counting the plugin's skills counts nine.
  5. `README.md`: the CLI section gains one line for `aicad review` (Task 8) and one for `aicad test --strict` (Task 9); the sample build output of the `Kit` assembly gains the `reviewing-a-design` block (Task 10); generated sections are regenerated where a test asks.
  6. A test asserting `aicad --help`'s command list or `aicad test --help` exactly gains the new command or flags (Tasks 8, 9).
  Nothing else in an existing test is edited.
- **TDD.** Write each task's tests first, watch them fail, then implement. The suite stays green after every task (`uv run pytest -q`; 6192 tests at 90de860, plus the harness's from Task 2).
- **Commits.** One commit per task, except Tasks 8 to 10 (a product commit and a harness commit each, above) and Tasks 7 and 11 (one per recorded step, as named). End every message with a blank line, then `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- **Spec decisions.** Each task records its decisions in the 1e spec, in the section they belong to, marked *(1e decision, 2026-10-03, Task N)*.

---

### Task 1: The trace hook — `AICAD_TRACE`

**Files:**
- Create: `src/aicad/trace.py`; `tests/test_trace.py`, `tests/test_mcp_trace.py`; `evals/README.md` (its first section, "The trace"; Task 2 adds the rest).
- Modify:
  - `src/aicad/cli.py` (`main` starts the call; `_traced` runs the handler and finishes it; `_build`, `cmd_test`, `cmd_compare`, `cmd_catalog` attach their replies; the module docstring gains one line pointing to `evals/README.md` for developers);
  - `src/aicad/supervise.py` (`supervised(..., trace=None)`; `_Parent` keeps it; `_report(..., trace=None, exit_code=1)` records a build the parent stopped or saw crash);
  - `src/aicad/mcp_server.py` (`AicadTools._reply` records each worker call; `_skill_resource` records each skill read; the index resource goes through `_skills_index`);
  - `tests/test_meta.py` (sanctioned edit 1);
  - `docs/superpowers/specs/2026-10-03-aicad-1e-evals-design.md` (§2: the decisions below).

**Interfaces:**
- *Consumes:* `BuildResult.to_dict()` (`ok`, `diagnostics` with `level`, `code`, `path`, `suppressed_reason`; `checks` with `status`, `name`, `path`; `skills` with `name`); `run_tests()`'s output (`ok`, `parts[*].result`, `parts[*].determinism`); `aicad.compare` rows (`status`, `errors`); `aicad.client.project_root`; `aicad.replies.test_dir`.
- *Produces:*
  - `aicad.trace.ENV = "AICAD_TRACE"`, `FORMAT = 1`, `RECORD_KEYS: tuple[str, ...]`, `TRACED: frozenset[str]`, `BUILDING: frozenset[str]`;
  - `aicad.trace.enabled() -> bool`;
  - `aicad.trace.start(surface: str, command: str, target: str, overrides: dict | None = None, root=None) -> Call | None`;
  - `aicad.trace.Call.attach(*, result: dict | None = None, out: dict | None = None, root=None) -> None`, `Call.record(exit_code: int) -> dict`, `Call.finish(exit_code: int) -> None`;
  - `aicad.trace.facts(command: str, result: dict | None, out: dict | None) -> dict`, `exit_code(command, result, out) -> int`, `source_hash(root) -> str | None`, `skill_target(name: str | None, file: str | None = None, example: bool = False) -> str`;
  - `supervise.supervised(..., trace=None)`, `supervise._report(diagnostic, *, command, target, root, json_out, trace=None, exit_code=1)`.

**Design:**
- **The record** (one line, compact JSON, keys in this order):

  ```json
  {"trace": 1, "time": "2026-10-03T14:02:11.482Z", "surface": "cli", "command": "build",
   "target": "parts/plate.py", "root": "/abs/plate", "overrides": {"width": "35mm"},
   "ok": true, "exit": 0, "error": null,
   "diagnostics": [{"code": "thin-wall", "level": "warning", "path": "plate", "allowed": false}],
   "checks": {"passed": ["plate: width at least 30mm"], "failed": []},
   "skills": ["designing-an-object", "designing-for-fdm"],
   "source_hash": "sha256:9f2c...", "duration_ms": 812}
  ```

  - `surface` is `cli` or `mcp`; `command` the CLI command or MCP tool (`skill` for a skill read on either surface); `target` what the caller named (the part file as given; for `test` the resolved directory; for `catalog` the query; for `compare` the first option's file; for `skill` `""`, `NAME`, `NAME/FILE` or `NAME/example`).
  - `ok` is the build's `ok` for a command that builds, else `exit == 0`; `exit` is the CLI's exit code (an MCP record carries the code the CLI gives for that reply, `exit_code()`; a crash is 1 on MCP and the crash's status on the CLI); `error` is the action's error code or null.
  - `diagnostics` is every diagnostic of the reply (for `test`, of every part file, plus determinism findings), as `code`, `level` (the spec's "severity"), `path` and `allowed` (an `allow()` covered it); `checks` names each check `"<part path>: <check name>"`; `skills` lists the skills the build listed, in order, once each.
  - `source_hash` is `sha256:` over `project.toml` and `parts/*.py` under the project root (each file's root-relative path and bytes, in name order), or null without a root (a skill read, a catalog lookup).
- **Not traced:** a usage error (exit 2: a request refused before it runs, on either surface), `help`, `guide` and `mcp serve` (the server traces its own calls).
- **The code** (`src/aicad/trace.py`, complete):

  ```python
  """The developer trace (1e spec §2, `docs/superpowers/specs/2026-10-03-aicad-1e-evals-design.md`).

  With `AICAD_TRACE=<path>` in the environment, each traced CLI command and
  MCP call appends one JSON line to <path> as it completes (the format is in
  `evals/README.md`, "The trace"). Without it nothing is read, computed or
  written, and no output changes. A record that cannot be made or written is
  dropped silently: the trace is never an error of the command. A usage
  error (exit 2: a request refused before it runs) is not traced.

  For developers (the eval harness under `evals/`) only: not in the user
  README or the skills.

  Pure Python: never imports OCP or the kernel."""
  import hashlib
  import json
  import os
  import time
  from datetime import datetime, timezone
  from pathlib import Path

  ENV = "AICAD_TRACE"
  FORMAT = 1
  RECORD_KEYS = ("trace", "time", "surface", "command", "target", "root", "overrides", "ok", "exit", "error",
                 "diagnostics", "checks", "skills", "source_hash", "duration_ms")
  # what is traced: the commands (and MCP tools) that build, catalog lookups and skill reads
  TRACED = frozenset({"build", "inspect", "measure", "query", "render", "export", "compare", "catalog", "test",
                      "skill"})
  BUILDING = frozenset({"build", "inspect", "measure", "query", "render", "export"})


  def enabled() -> bool:
      return bool(os.environ.get(ENV))


  def skill_target(name: str | None, file: str | None = None, example: bool = False) -> str:
      """A skill read's target: `""` (the index), `NAME`, `NAME/FILE` (a resource, by its file name)
      or `NAME/example`."""
      if not name:
          return ""
      if example:
          return f"{name}/example"
      return f"{name}/{Path(file).name}" if file else name


  def source_hash(root) -> str | None:
      """`sha256:<hex>` over `project.toml` and `parts/*.py` under `root`, each as its root-relative
      path and its bytes, in name order; None without a root, or with neither."""
      if root is None:
          return None
      root = Path(root)
      files = sorted(p for p in (root / "parts").glob("*.py") if p.is_file())
      if (root / "project.toml").is_file():
          files.insert(0, root / "project.toml")
      if not files:
          return None
      digest = hashlib.sha256()
      for path in files:
          digest.update(path.relative_to(root).as_posix().encode("utf-8") + b"\0" + path.read_bytes() + b"\0")
      return f"sha256:{digest.hexdigest()}"


  def _results(command: str, result: dict | None, out: dict | None) -> list[dict]:
      """The build results a reply holds: the build's own, or each part file's for `test`."""
      if command == "test":
          return [e["result"] for e in (out or {}).get("parts", ()) if isinstance(e.get("result"), dict)]
      return [result] if isinstance(result, dict) else []


  def facts(command: str, result: dict | None, out: dict | None) -> dict:
      """`{"diagnostics", "checks", "skills", "error"}` of a reply, as the record holds them."""
      diagnostics, passed, failed, skills = [], [], [], []
      for res in _results(command, result, out):
          for d in res.get("diagnostics", ()):
              diagnostics.append({"code": d["code"], "level": d["level"], "path": d["path"],
                                  "allowed": d.get("suppressed_reason") is not None})
          for c in res.get("checks", ()):
              (passed if c["status"] == "pass" else failed).append(f"{c['path']}: {c['name']}")
          for s in res.get("skills", ()):
              if s["name"] not in skills:
                  skills.append(s["name"])
      if command == "test":
          for entry in (out or {}).get("parts", ()):
              diagnostics += [{"code": d["code"], "level": d["level"], "path": d["path"], "allowed": False}
                              for d in entry.get("determinism") or ()]
      if command == "compare":
          for row in (out or {}).get("options", ()):
              diagnostics += [{"code": e["code"], "level": "error", "path": e["path"], "allowed": False}
                              for e in row.get("errors", ())]
      error = (out or {}).get("error")
      return {"diagnostics": diagnostics, "checks": {"passed": passed, "failed": failed}, "skills": skills,
              "error": error.get("code") if isinstance(error, dict) else None}


  def exit_code(command: str, result: dict | None, out: dict | None) -> int:
      """The exit code `aicad <command>` gives for this reply (`aicad.cli`'s rules), so an MCP call's
      record reads as the same CLI call's. A reply the worker never answered (a crash: no output,
      a failed synthetic result) is 1."""
      if not out and command not in BUILDING and isinstance(result, dict) and not result.get("ok"):
          return 1
      out = out or {}
      error = out.get("error")
      if command == "test":
          return 0 if out.get("ok") else 1
      if command == "compare":
          return 0 if error is None else (2 if error.get("code") == "bad-request" else 1)
      if command in ("catalog", "skill"):
          return 1 if error else 0
      built = bool(result and result.get("ok"))
      if command == "build":
          return 0 if built else 1
      failed = error is not None or any("error" in item for item in out.get("results", ()))
      return 1 if failed or not built else 0


  class Call:
      """One traced command or MCP call, from `start()` to `finish()`."""

      def __init__(self, path: str, surface: str, command: str, target: str, overrides: dict | None, root):
          self.path, self.surface, self.command, self.target = path, surface, command, target
          self.overrides = {str(k): str(v) for k, v in (overrides or {}).items()}
          self.root = root
          self.result: dict | None = None
          self.out: dict | None = None
          self._time = datetime.now(timezone.utc)
          self._started = time.monotonic()

      def attach(self, *, result: dict | None = None, out: dict | None = None, root=None) -> None:
          """Hand the call its reply: the build's `to_dict()`, the action's output, the project root."""
          if result is not None:
              self.result = result
          if out is not None:
              self.out = out
          if root is not None:
              self.root = root

      def record(self, exit_code: int) -> dict:
          found = facts(self.command, self.result, self.out)
          ok = bool(self.result and self.result.get("ok")) if self.command in BUILDING else exit_code == 0
          return {
              "trace": FORMAT,
              "time": self._time.isoformat(timespec="milliseconds").replace("+00:00", "Z"),
              "surface": self.surface, "command": self.command, "target": self.target,
              "root": str(Path(self.root).resolve()) if self.root is not None else None,
              "overrides": self.overrides, "ok": ok, "exit": exit_code, "error": found["error"],
              "diagnostics": found["diagnostics"], "checks": found["checks"], "skills": found["skills"],
              "source_hash": source_hash(self.root),
              "duration_ms": round((time.monotonic() - self._started) * 1000),
          }

      def finish(self, exit_code: int) -> None:
          """Append the record, unless `exit_code` is 2 (a usage error). Never raises."""
          if exit_code == 2:
              return
          try:
              line = json.dumps(self.record(exit_code), ensure_ascii=False, separators=(",", ":"),
                                allow_nan=False)
              with open(self.path, "a", encoding="utf-8") as stream:
                  stream.write(line + "\n")
          except Exception:  # builtin-ok: the trace is never an error of the command (1e spec §2)
              pass


  def start(surface: str, command: str, target: str, overrides: dict | None = None, root=None) -> Call | None:
      """A `Call` to attach the reply to and finish, or None when `AICAD_TRACE` is unset or empty, or
      `command` is not traced: then nothing else is done."""
      path = os.environ.get(ENV)
      if not path or command not in TRACED:
          return None
      return Call(path, surface, command, target, overrides, root)
  ```

- **The CLI** (`src/aicad/cli.py`):

  ```python
  from aicad import trace
  ...

  def _trace_call(args):
      """This command's trace (`aicad.trace`), or None when `AICAD_TRACE` is unset."""
      if not trace.enabled():
          return None
      command = args.command
      if command == "test":
          target = str(test_dir(args.dir))
      elif command == "compare":
          files = list(args.files) + [o.file for o in args.option]
          target = files[0] if files else ""
      elif command == "catalog":
          target = args.query
      elif command == "skill":
          target = trace.skill_target(args.name, args.file, args.example)
      else:
          target = getattr(args, "target", "")
      return trace.start("cli", command, target, dict(getattr(args, "override", None) or ()))


  def _attach(args, **reply) -> None:
      """Hand a command's reply to its trace, when there is one."""
      call = getattr(args, "trace", None)
      if call is not None:
          call.attach(**reply)


  def _traced(args) -> int:
      """Run the command, then append its trace record (when `AICAD_TRACE` is set)."""
      code = args.handler(args)
      call = getattr(args, "trace", None)
      if call is not None:
          call.finish(code)
      return code
  ```

  `_build` ends `_attach(args, result=result.to_dict(), out=out, root=root)` before returning; `cmd_test` calls `_attach(args, out=out, root=directory)`; `cmd_compare` and `cmd_catalog` call `_attach(args, out=out)`. In `main`, right after `parse_args`: `args.trace = _trace_call(args)`; the two direct `return args.handler(args)` become `return _traced(args)`; the supervised call becomes `supervised(lambda: _traced(args), ..., trace=args.trace)`. Under supervision the child writes the record when its handler returns.
- **The supervising parent** (`src/aicad/supervise.py`): `supervised` and `_Parent.__init__` take `trace=None` and keep it. `_time_out` calls `_report(..., trace=self.trace, exit_code=1)`; `_report_crash` calls it with `exit_code=self.status if self.status >= 0 else 128 - self.status`. `_report` computes `result = synthetic_reply(diagnostic, root, target)["result"]` and `error` once (it already builds both for `--json`), prints as today, and then:

  ```python
      if trace is not None:
          out = None if command == "build" else (
              {"schema": SCHEMA, "error": error} if command == "test" else
              {"schema": SCHEMA, "error": error, "build": build_summary(result)})
          trace.attach(result=None if command == "test" else result, out=out)
          trace.finish(exit_code)
  ```

  A child the parent killed or saw crash never wrote its own record, so the call has exactly one.
- **The MCP server** (`src/aicad/mcp_server.py`): the body of `_reply` moves to `_answer` unchanged, and `_reply` becomes:

  ```python
      async def _reply(self, action: str, params: dict, file: str | None, root: str | None,
                       timeout_scale: float = 1.0) -> tuple[dict, bool]:
          """`_answer`, traced (`aicad.trace`, when `AICAD_TRACE` is set)."""
          call = trace.start("mcp", action, _trace_target(action, params, file), params.get("overrides"),
                             _trace_root(action, params, root, file))
          reply, internal = await self._answer(action, params, file, root, timeout_scale)
          if call is not None:
              call.attach(result=reply.get("result"), out=reply.get("action"))
              call.finish(trace.exit_code(action, reply.get("result"), reply.get("action")))
          return reply, internal
  ```

  with module helpers:

  ```python
  def _trace_target(action: str, params: dict, file: str | None) -> str:
      """What the call names, as the CLI's record names it."""
      if file is not None:
          return file
      if action == "test":
          return params["dir"]
      if action == "catalog":
          return params["query"]
      if action == "compare":
          return params["options"][0]["file"]
      return ""


  def _trace_root(action: str, params: dict, root: str | None, file: str | None):
      if action == "test":
          return params["dir"]
      if action in ("catalog", "compare"):
          return None
      return project_root(root, file)
  ```

  A request refused before the call (`_refused`) is a usage error and is not traced. Skill reads:

  ```python
  def _skill_resource(read, target: str, *args) -> str:
      call = trace.start("mcp", "skill", target)
      try:
          text = read(*args)
      except SkillError as err:
          if call is not None:
              call.finish(2 if isinstance(err, UnknownSkillError) else 1)
          cls = UnknownSkillResourceError if isinstance(err, UnknownSkillError) else SkillResourceError
          raise cls(err.message, path=err.path, code=err.code) from err
      if call is not None:
          call.finish(0)
      return text


  def _skills_index() -> str:
      return _skill_resource(skills_index_text, "")


  def _skill(name: str) -> str:
      return _skill_resource(skill_text, trace.skill_target(name), name)


  def _skill_file(name: str, file: str) -> str:
      return _skill_resource(resource_text, trace.skill_target(name, file), name, file)


  def _skill_example(name: str) -> str:
      return _skill_resource(example_text, trace.skill_target(name, example=True), name)
  ```

  and `create_server` registers `_skills_index` for `SKILLS_URI` (its text is byte-equal to `skills_index_text()`).
- **`evals/README.md`, "The trace"**: who it is for (developers and the harness, not users); how to set it; that it is append-only JSONL with `"trace": 1`; every key with its meaning, as above; what is not traced; that a failed write is silent; that the worker never writes (the front ends do); and that the format changes only with a new `"trace"` number.

**Tests:**
- `tests/test_trace.py` (CLI, in-process `main(argv)`, a tiny project written in the test):

  ```python
  """The developer trace (1e Task 1; 1e spec §2): `AICAD_TRACE=<path>` appends one JSON line per
  CLI command; unset, nothing is written and nothing changes; a failed write is never an error."""
  import json
  from pathlib import Path

  import pytest

  from aicad import trace
  from aicad.cli import main

  REPO = Path(__file__).parents[1]
  PART = '''"""A plate with one check."""
  from aicad import Box, Length, Part, check, mm


  class Plate(Part):
      width: Length = 40 * mm

      def build(self):
          self.base = Box(self.width, 30 * mm, 4 * mm)

      def checks(self):
          yield check("width at least 30mm", self.width >= 30 * mm, measured=self.width, expected=">= 30mm")
  '''


  @pytest.fixture
  def project(tmp_path, monkeypatch) -> Path:
      root = tmp_path / "plate"
      (root / "parts").mkdir(parents=True)
      (root / "project.toml").write_text('[project]\nprocess = "fdm"\nmaterial = "petg"\n')
      (root / "parts" / "plate.py").write_text(PART)
      monkeypatch.chdir(root)
      monkeypatch.delenv(trace.ENV, raising=False)
      return root


  def records(path: Path) -> list[dict]:
      return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


  def test_unset_writes_nothing(project, tmp_path):
      assert main(["build", "parts/plate.py"]) == 0
      assert trace.start("cli", "build", "parts/plate.py") is None
      assert not list(tmp_path.rglob("*.jsonl"))


  def test_a_build_appends_one_record(project, tmp_path, monkeypatch):
      log = tmp_path / "trace.jsonl"
      monkeypatch.setenv(trace.ENV, str(log))
      assert main(["build", "parts/plate.py", "-o", "width=35mm"]) == 0
      [record] = records(log)
      assert tuple(record) == trace.RECORD_KEYS
      assert (record["trace"], record["surface"], record["command"]) == (1, "cli", "build")
      assert (record["target"], record["overrides"]) == ("parts/plate.py", {"width": "35mm"})
      assert record["root"] == str(project.resolve())
      assert (record["ok"], record["exit"], record["error"]) == (True, 0, None)
      assert record["checks"] == {"passed": ["plate: width at least 30mm"], "failed": []}
      assert "designing-an-object" in record["skills"]
      assert record["source_hash"].startswith("sha256:") and record["duration_ms"] >= 0
      assert record["time"].endswith("Z")


  def test_a_failed_check_is_recorded(project, tmp_path, monkeypatch):
      log = tmp_path / "trace.jsonl"
      monkeypatch.setenv(trace.ENV, str(log))
      assert main(["build", "parts/plate.py", "-o", "width=20mm"]) == 1
      [record] = records(log)
      assert (record["ok"], record["exit"]) == (False, 1)
      assert record["checks"] == {"passed": [], "failed": ["plate: width at least 30mm"]}


  def test_the_source_hash_follows_part_sources_only(project, tmp_path, monkeypatch):
      log = tmp_path / "trace.jsonl"
      monkeypatch.setenv(trace.ENV, str(log))
      main(["build", "parts/plate.py"])
      (project / "NOTES.md").write_text("not a part source")
      main(["build", "parts/plate.py"])
      (project / "parts" / "plate.py").write_text(PART.replace("30 * mm, 4 * mm", "30 * mm, 5 * mm"))
      main(["build", "parts/plate.py"])
      first, unchanged, edited = (r["source_hash"] for r in records(log))
      assert first == unchanged != edited


  def test_the_output_is_the_same_with_and_without_it(project, tmp_path, monkeypatch, capsys):
      for argv in (["build", "parts/plate.py"], ["build", "parts/plate.py", "--json"], ["test", "."]):
          code = main(argv)
          plain = capsys.readouterr()
          monkeypatch.setenv(trace.ENV, str(tmp_path / "trace.jsonl"))
          assert main(argv) == code
          traced = capsys.readouterr()
          monkeypatch.delenv(trace.ENV)
          if "--json" in argv:  # the cache's hits and misses differ between a first and second build
              a, b = json.loads(plain.out), json.loads(traced.out)
              a.pop("cache"), b.pop("cache")
              assert a == b
          else:
              assert traced.out == plain.out and traced.err == plain.err


  @pytest.mark.parametrize("where", ["a directory", "a missing directory"])
  def test_a_failed_write_is_not_an_error(project, tmp_path, monkeypatch, capsys, where):
      main(["build", "parts/plate.py"])
      plain = capsys.readouterr()
      bad = tmp_path if where == "a directory" else tmp_path / "missing" / "trace.jsonl"
      monkeypatch.setenv(trace.ENV, str(bad))
      assert main(["build", "parts/plate.py"]) == 0
      traced = capsys.readouterr()
      assert traced.out == plain.out and traced.err == ""


  def test_a_usage_error_is_not_traced(project, tmp_path, monkeypatch):
      log = tmp_path / "trace.jsonl"
      monkeypatch.setenv(trace.ENV, str(log))
      assert main(["skill", "no-such-skill"]) == 2
      assert not log.exists()


  def test_skill_reads_are_traced(project, tmp_path, monkeypatch):
      log = tmp_path / "trace.jsonl"
      monkeypatch.setenv(trace.ENV, str(log))
      main(["skill", "designing-an-object"])
      main(["skill", "designing-an-object", "resources/numbers.md"])
      main(["skill", "designing-an-object", "--example"])
      main(["skill"])
      assert [(r["command"], r["target"], r["exit"], r["root"]) for r in records(log)] == [
          ("skill", "designing-an-object", 0, None), ("skill", "designing-an-object/numbers.md", 0, None),
          ("skill", "designing-an-object/example", 0, None), ("skill", "", 0, None)]


  def test_a_test_run_records_every_part_file(project, tmp_path, monkeypatch):
      log = tmp_path / "trace.jsonl"
      monkeypatch.setenv(trace.ENV, str(log))
      assert main(["test", str(project)]) == 0
      [record] = records(log)
      assert (record["command"], record["target"], record["root"]) == ("test", str(project.resolve()),
                                                                      str(project.resolve()))
      assert record["checks"]["passed"] == ["plate: width at least 30mm"]


  def test_a_build_the_cli_stopped_is_recorded(project, tmp_path, monkeypatch, capsys):
      from aicad.supervise import _report, timeout_diagnostic

      log = tmp_path / "trace.jsonl"
      monkeypatch.setenv(trace.ENV, str(log))
      call = trace.start("cli", "build", "parts/plate.py", {}, project)
      _report(timeout_diagnostic(None, "parts/plate.py", 5.0, "build"), command="build",
              target="parts/plate.py", root=str(project), json_out=False, trace=call, exit_code=1)
      [record] = records(log)
      assert (record["ok"], record["exit"]) == (False, 1)
      assert [d["code"] for d in record["diagnostics"]] == ["kernel-timeout"]


  def test_the_trace_is_documented_for_developers_only():
      assert "AICAD_TRACE" in (REPO / "evals" / "README.md").read_text(encoding="utf-8")
      assert "AICAD_TRACE" not in (REPO / "README.md").read_text(encoding="utf-8")
      for path in (REPO / "src" / "aicad" / "skills").rglob("*.md"):
          assert "AICAD_TRACE" not in path.read_text(encoding="utf-8"), path
  ```

  plus pure unit tests of `facts`, `exit_code` (each branch, from hand-written reply dicts: a crash reply's synthetic result, a measure list with one error, a compare `bad-request`) and `source_hash` (no root; neither file; a nested `parts/sub/x.py` is not hashed).
- `tests/test_mcp_trace.py` (`pytest.importorskip("mcp")`; a module-scoped `AicadTools(WorkerClient(timeout=120))`, closed at the end; the same `PART` project, the server's working directory the project): for each of a clean build, a build whose check fails (`width=20mm`), a measure of an unknown path (an action error), a measure that works, and a test run, the MCP record equals the CLI record of the same call once `time`, `duration_ms` and `surface` are removed:

  ```python
  CASES = [
      ("build", {}, ["build", "parts/plate.py"]),
      ("build", {"overrides": {"width": "20mm"}}, ["build", "parts/plate.py", "-o", "width=20mm"]),
      ("measure", {"expr": "nothing.volume"}, ["measure", "parts/plate.py", "nothing.volume"]),
      ("measure", {"expr": "plate.volume"}, ["measure", "parts/plate.py", "plate.volume"]),
  ]


  @pytest.mark.parametrize("tool, extra, argv", CASES)
  def test_an_mcp_call_is_recorded_as_the_same_cli_call(tools, project, tmp_path, monkeypatch, tool, extra, argv):
      cli_log, mcp_log = tmp_path / "cli.jsonl", tmp_path / "mcp.jsonl"
      monkeypatch.setenv(trace.ENV, str(cli_log))
      main(argv)
      monkeypatch.setenv(trace.ENV, str(mcp_log))
      anyio.run(partial(getattr(tools, tool), "parts/plate.py", **extra))
      [cli], [mcp] = records(cli_log), records(mcp_log)
      for record in (cli, mcp):
          record.pop("time"), record.pop("duration_ms")
      assert (cli.pop("surface"), mcp.pop("surface")) == ("cli", "mcp")
      assert mcp == cli
  ```

  and the same for `tools.test(dir=str(project))` against `main(["test", str(project)])`, and for reading `aicad://skills/designing-an-object` through `create_server(tools).read_resource` against `main(["skill", "designing-an-object"])`; with the variable unset, the MCP calls write nothing; a refused MCP request (`build` with `overrides` not an object) writes nothing.

**Steps:**
- [ ] Write `tests/test_trace.py` and `tests/test_mcp_trace.py`; run `uv run pytest tests/test_trace.py tests/test_mcp_trace.py -q`; expect `ImportError: cannot import name 'trace' from 'aicad'`.
- [ ] Write `src/aicad/trace.py` as above; add `aicad.trace` to `PURE` (sanctioned edit 1).
- [ ] The CLI changes, then `supervise.py`, then `mcp_server.py`, as above.
- [ ] Write `evals/README.md` with its "The trace" section.
- [ ] Run the task's tests until they pass, then `uv run pytest -q` once (with `AICAD_TRACE` unset: the suite is the proof that the hook changes nothing, spec criterion 5).
- [ ] Record in the 1e spec §2, marked *(1e decision, 2026-10-03, Task 1)*: Decisions 1 to 4.
- [ ] Commit: `git commit -m "1e Task 1: the AICAD_TRACE hook: one JSON line per CLI or MCP call, identical on both surfaces, nothing when unset"`.

---

### Task 2: The harness skeleton — tasks, manifests, the runner, the Claude Code adapter, gates

**Files:**
- Create:
  - `evals/__init__.py` (a docstring only), `evals/__main__.py`, `evals/model.py`, `evals/tasks.py`, `evals/aicad.py`, `evals/runner.py`, `evals/adapters/__init__.py`, `evals/adapters/claude_code.py`, `evals/gates.py`, `evals/briefs/base.md`;
  - `evals/tests/__init__.py`, `evals/tests/conftest.py`, `evals/tests/test_packaging.py`, `evals/tests/test_tasks.py`, `evals/tests/test_runner.py`, `evals/tests/test_gates.py`;
  - fixtures `evals/tests/fixtures/tasks/held-out/plate/` (`task.toml`, `task.md`, `reference.md`) and `evals/tests/fixtures/tasks/modification/plate_wider/` (`task.toml`, `task.md`, `reference.md`, `start/project.toml`, `start/parts/plate.py`, `start/.gitignore`).
- Modify: `pyproject.toml`, `.gitignore`, `evals/README.md` (the harness, the Claude Code procedure), the 1e spec (§1, §3).

**Interfaces:**
- *Consumes:* Task 1's trace (sessions write it through their wrapper); the aicad CLI's `--json` replies (`build`: `BuildResult.to_dict()`; `test`: `{"root", "ok", "parts", "skipped"}`; `export`: `{"format", "files", ...}`; `measure`: `{"expr", "value"}` or `{"expr", "error"}`).
- *Produces:*
  - `evals.model`: `REPO: Path`, `RUNS: Path` (`REPO / "evals" / "runs"`), `STATES = ("planned", "prepared", "ran", "gated", "scored")`, `ARMS = ("pilot", "baseline", "review", "strict", "reviewer", "combined")`, `HarnessError(Exception)`, `SessionEntry` (dataclass: `id: str`, `task: str` (the task key `<set>/<id>`), `attempt: int`, `state: str = "planned"`, `second: bool = False`, `blind: dict[str, str]`), `Manifest` (dataclass: `run`, `sets: list[str]`, `arm`, `attempts`, `tasks: list[str] | None`, `checkout: str`, `commit: str`, `aicad: list[str]`, `scoring_aicad: list[str]`, `strict_aicad: list[str] | None`, `adapter`, `agent_model`, `scorer_model`, `created`, `sessions: list[SessionEntry]`; `load(path) -> Manifest`, `save(path)`, `entry(id) -> SessionEntry`, `plan_args() -> dict`), `run_dir(run: str, runs: Path = RUNS) -> Path`, `session_dir(run_dir: Path, session: str) -> Path`;
  - `evals.tasks`: `TASKS_DIR`, `SETS = ("dev", "held-out", "modification")`, `TaskError(Exception)`, `Signal(kind: str, value: str)`, `MustHave(id, title, body, sources: tuple[str, ...], signals: tuple[Signal, ...])`, `Keep(id, title, expr, sources)`, `Task(id, set, title, main, processes: tuple[str, ...], path: Path, task_text: str, must_haves: tuple[MustHave, ...], keeps: tuple[Keep, ...], start: Path | None)` with `key -> str` and `must_have(id) -> MustHave`; `parse_reference(text: str, where: str) -> tuple[tuple[MustHave, ...], tuple[Keep, ...]]`; `load_task(path: Path) -> Task`; `load_set(name: str, root: Path = TASKS_DIR) -> list[Task]`; `find_task(key: str, root: Path = TASKS_DIR) -> Task`;
  - `evals.aicad`: `Completed(code: int, stdout: str, stderr: str)`, `Aicad(command: list[str])` with `run(args: list[str], *, timeout: float = 1800) -> Completed` and `json(args: list[str], *, timeout: float = 1800) -> dict | None`, `for_checkout(checkout: Path) -> Aicad`;
  - `evals.runner`: `plan(*, sets, arm, attempts, checkout, date, tasks=None, adapter="claude-code", agent_model="sonnet", scorer_model="opus", runs=RUNS, task_root=TASKS_DIR) -> Manifest`, `prepare(manifest, run_dir, *, task_root=TASKS_DIR) -> list[tuple[str, str]]` (session id, the prompt to dispatch), `collect(manifest, run_dir, session, *, report: str, tokens: int, tool_uses: int, wall_ms: int) -> None`, `status(manifest) -> dict[str, int]`, `render_brief(text: str, values: dict[str, str]) -> str`, `write_wrapper(path: Path, aicad: list[str], trace_file: Path) -> None`;
  - `evals.adapters`: `Adapter` (Protocol: `name`, `session_prompt(brief: Path, session: str) -> str`, `scorer_prompt(packet: Path) -> str`), `ClaudeCodeAdapter`, `ADAPTERS: dict[str, Adapter]`;
  - `evals.gates`: `GATES_FORMAT = 1`, `gate_project(project: Path, main: str, aicad: Aicad, out_dir: Path) -> dict`, `measure_keeps(task: Task, project: Path, aicad: Aicad) -> dict`, `values_equal(a, b, tol: float = 0.01) -> bool`, `gate_session(manifest, run_dir, entry, *, task_root=TASKS_DIR) -> dict`;
  - CLI: `python -m evals plan|prepare|collect|gate|status` (below).

**Design:**
- **Packaging** (`pyproject.toml`):

  ```toml
  [tool.hatch.build.targets.sdist]
  exclude = ["/evals"]

  [tool.pytest.ini_options]
  testpaths = ["tests", "evals/tests"]
  pythonpath = ["."]
  ```

  (the existing `markers` line stays). `.gitignore` gains `.worktrees/`, `evals/runs/*/blind/` and `evals/runs/*/sessions/*/gates/export/`.
- **A task folder** (`evals/tasks/<set>/<id>/`): `task.md` (the user's words, shown to the agent), `reference.md` (hidden), `task.toml` (metadata), and for a modification task `start/` (a project). `task.toml`:

  ```toml
  id = "plate_wider"            # [a-z0-9_]+(-[a-z0-9_]+)*, the folder's name
  set = "modification"          # the folder's set
  title = "Make the plate wider"
  main = "parts/plate.py"       # the main part file, relative to the project
  processes = ["fdm"]           # for the spread of the set; any of fdm, sla, sls, cnc, none
  origin = "evals/tests/fixtures"   # dev tasks: the practice round they come from
  ```

- **`reference.md`'s grammar** (the form of `practice/bed/PARTS.md`, made parseable): a title; a `## Must-haves` section of `### <id>: <title>` headings (kebab-case ids, unique in the task), each followed by bullets, one of them `- Source: ...` (required) and optionally `- Signals: <kind> <value>; ...` with kinds `code` (a diagnostic code), `check` (a check name prefix) and `skill` (`NAME` or `NAME/ITEM`); for a modification task, a `## Must not change` section of `### <id>: <title>` headings each with `- Measure: \`<expr>\`` (an aicad measure expression valid on `start/`) and `- Source:`; then free sections (`## Also expected`, `## Key measures`, `## Scoring`), which the scorer reads and the parser ignores. A must-have id `x` is scored as `must/x`; a keep id as `keep/x`.

  ```python
  _HEADING = re.compile(r"### ([a-z0-9]+(?:-[a-z0-9]+)*): (\S.*)")
  _SIGNAL_KINDS = ("code", "check", "skill")


  def parse_reference(text: str, where: str) -> tuple[tuple[MustHave, ...], tuple[Keep, ...]]:
      """The must-haves and keeps of a `reference.md` (`where` names it in errors)."""
      sections = _sections(text)  # "## <name>" -> its lines
      if "Must-haves" not in sections:
          raise TaskError(f"{where}: no '## Must-haves' section")
      must, keeps = [], []
      for ident, title, bullets in _items(sections["Must-haves"], where):
          sources = tuple(b[len("Source: "):] for b in bullets if b.startswith("Source: "))
          if not sources:
              raise TaskError(f"{where}: must-have {ident} has no '- Source:' line")
          signals = tuple(_signals(b[len("Signals: "):], where, ident) for b in bullets
                          if b.startswith("Signals: "))
          body = "\n".join(f"- {b}" for b in bullets if not b.startswith(("Source: ", "Signals: ")))
          must.append(MustHave(ident, title, body, sources, tuple(s for group in signals for s in group)))
      for ident, title, bullets in _items(sections.get("Must not change", []), where):
          exprs = [b for b in bullets if b.startswith("Measure: `") and b.endswith("`")]
          if len(exprs) != 1:
              raise TaskError(f"{where}: keep {ident} needs exactly one '- Measure: `<expr>`' line")
          sources = tuple(b[len("Source: "):] for b in bullets if b.startswith("Source: "))
          keeps.append(Keep(ident, title, exprs[0][len("Measure: `"):-1], sources))
      ids = [m.id for m in must] + [k.id for k in keeps]
      if len(ids) != len(set(ids)):
          raise TaskError(f"{where}: an id is used twice")
      return tuple(must), tuple(keeps)
  ```

  (`_sections` splits on lines starting `## `; `_items` yields `(id, title, bullets)` per `### ` heading, a bullet being a line starting `- ` with its continuation lines joined; `_signals` splits on `;`, each `<kind> <value>` with `kind` in `_SIGNAL_KINDS`, else `TaskError`.) `load_task` checks: the folder name equals `id`, `set` equals the parent folder, `main` starts `parts/` and ends `.py`, `task.md` is not empty, a modification task has `start/` with `project.toml` and its `main` and at least one keep, and no other task has a `start/`.
- **A run** is `evals/runs/<date>-<arm>/` (`date` as `YYYY-MM-DD`, given or today): `manifest.json`; per session `sessions/<task id>-<attempt>/` holding `brief.md`, `task.md`, `bin/aicad`, `project/`, and later `report.md`, `trace.jsonl`, `usage.json`, `gates.json`, `verdicts/<scorer>.json`, `rulings.json`; at run level `blind/` (gitignored), `results.json`, `REPORT.md`.
- **The manifest** (`"manifest": 1`): the plan's arguments (sets, arm, attempts, tasks), the checkout and its commit (`git -C <checkout> rev-parse HEAD`), `aicad` (the session's command: `["uv", "run", "--project", <checkout>, "aicad"]`), `scoring_aicad` (the repo's own: `["uv", "run", "--project", <REPO>, "aicad"]`), `strict_aicad` (null until Task 9), the adapter, the models and the creation time; then the sessions (task key, attempt, state, `second`, `blind` ids), task by task in set order, then by id, then attempt. `plan` on an existing run with the same `plan_args()` returns it unchanged (resume); with different ones it is a `HarnessError` naming the difference (the manifest is the record of what was meant to run).
- **States and resumption.** Each command acts on the sessions in the state before its own and leaves the others alone: `prepare` (planned → prepared), `collect` (prepared → ran, one session), `gate` (ran → gated), scoring (gated → scored, Task 3). Re-running a command skips sessions already past it; `--session ID` limits it to one; `--force` redoes one session's step (and resets the steps after it). `status` prints the count per state and the sessions still to do.
- **`prepare`** for each planned session: makes the directory; copies `task.md`; makes `project/` (a copy of `start/` without `out/` and `.aicad/` for a modification task, else empty); writes `bin/aicad`; renders `brief.md`; returns the prompt the adapter gives for it. The wrapper (`write_wrapper`):

  ```python
  def write_wrapper(path: Path, aicad: list[str], trace_file: Path) -> None:
      """`bin/aicad`: the session's aicad (its arm's checkout), every call traced to `trace_file`
      (Claude Code cannot set a subagent's environment, so the session calls this instead)."""
      path.parent.mkdir(parents=True, exist_ok=True)
      path.write_text("#!/bin/sh\n"
                      "# aicad for one eval session (1e spec §3): its arm's checkout, traced\n"
                      f"AICAD_TRACE={shlex.quote(str(trace_file))} exec {shlex.join(aicad)} \"$@\"\n",
                      encoding="utf-8")
      path.chmod(0o755)
  ```

- **The brief** (`evals/briefs/base.md`): the bed brief (`docs/superpowers/practice/bed/BRIEF.md`) generalised, with placeholders `{{session}}`, `{{project}}`, `{{task}}`, `{{aicad}}`, `{{checkout}}`, `{{quiet}}` (`uv run --project <checkout> python <checkout>/tools/quiet.py`) and `{{main}}`, filled by `render_brief` (a plain replace; a `{{` left over is a `HarnessError`). Its sections, in order:
  1. who you are (designing one object for a non-maker, knowing aicad only from its public documentation; other agents work at the same time);
  2. your directory (`{{project}}`) and your report (returned as your final message; never written to a file);
  3. sources: `{{checkout}}/README.md`, `{{checkout}}/examples/`, `{{aicad}} --help` and each command's `--help`, `{{aicad}} skill` (index, a skill, a resource, `--example`), `{{aicad}} help features|frames|lints`, `{{aicad}} catalog QUERY`, `{{task}}` and the brief; forbidden: `src/`, `tests/`, `docs/`, `evals/` (but your own session directory), `.superpowers/`, any other project, the git history, the installed package's source; a gap in the public sources is a finding, written as friction;
  4. the MCP-to-CLI table from the bed brief;
  5. the project (`project.toml` with process and material, `{{main}}` as the main part, `.gitignore` with `out/` and `.aicad/`) and how to run every command: `{{aicad}} build {{main}} --root {{project}}`, `{{aicad}} test {{project}}`, `{{aicad}} render {{main}} --views iso,front --root {{project}}`, `{{aicad}} measure {{main}} "<expr>" --root {{project}}`; always through `{{aicad}}`, never `uv run aicad` (the wrapper records your session);
  6. done when (the bed brief's five bullets);
  7. rules: probes only through `{{quiet}} probe.py`, scratch files inside your project and deleted after; kill only your own PIDs, never `pkill -f` or `killall`; never run pytest; no installs; write only your own directory;
  8. workflow: the `designing-an-object` skill (intake, options, pieces, model, check, explain), read every skill the build lists, answer every Check item of every listed skill with evidence; count your edit→build cycles; do not fake what aicad cannot express;
  9. the report format (the bed brief's, with `{{session}}` in the title line), unchanged in its sections (`## Result`, `## Design`, `## Check items` with `- \`<skill>/<id>\`: **holds** / **not applicable** / **does not hold**. <evidence>`, `## Measurements`, `## Friction`, `## Renders`).

  An arm adds a `## Before you finish` section built from `evals/briefs/arms/<arm>.md` (`combined` is the three arm files, joined in the order review, strict, reviewer); the baseline and the pilot add nothing. A missing arm file is a `HarnessError` at `prepare`.
- **The Claude Code adapter** (`evals/adapters/claude_code.py`): a documented procedure plus the prompts. `session_prompt(brief, session)` returns `"You are a practice agent in aicad's eval harness. Read {brief} and follow it exactly: your session is {session}. Return your report, in the brief's format, as your final message."`; `scorer_prompt(packet)` returns `"You are a scorer in aicad's eval harness. Read {packet}/prompt.md and follow it exactly. Return only the verdict JSON as your final message."`. An Agent SDK adapter (later) implements the same Protocol.
- **`collect`** saves the agent's returned report as `report.md` (from a file the controller wrote, `--report FILE`), writes `usage.json` (`{"tokens", "tool_uses", "wall_ms"}`, from the Agent tool's completion), checks `project/` holds `project.toml` and the main file (a missing one is recorded, not refused: the session simply fails its gates), notes when `trace.jsonl` is missing, and advances the session to `ran`.
- **`evals.aicad.Aicad`**: `run` executes `[*command, *args]` with `capture_output`, `text`, the given `timeout` (a backstop: building commands also get `--timeout 600`), and the environment without `AICAD_TRACE`; `json` parses the last non-empty stdout line, or returns None.
- **Gates** (`gate_project`), each re-run by the harness with the session's own checkout, never taken from the agent:
  - `build`: `aicad build <main> --root P --json --timeout 600` → passes when no unsuppressed error and no `deprecated`; also records `skills` (`[{"name", "why", "checks": [{"id", "text"}]}]`, for the scorer's Check items) and the check count;
  - `test`: `aicad test P --json --timeout 600` → `ok`;
  - `export`: `aicad export <main> --format step --root P --out <session>/gates/export --json --timeout 600` → no `error` and every listed file exists;
  - `determinism`: `aicad test P --determinism --json --timeout 600` → `ok` and no determinism finding;
  - `passed` is all four; `strict` is null until Task 9.
- **Keeps** (`measure_keeps`, modification tasks): each keep's expression measured with `aicad measure <main> <expr> --root <dir> --json` on the task's `start/` and on the session's project; `equal` is `values_equal(before, after)` (every number in the two values' structures within 0.01mm, units equal), or null when either measure failed (`"error"` kept). `gates.json`:

  ```json
  {"gates": 1, "build": {"passed": true, "errors": 0, "deprecated": 0, "checks": 4, "skills": [...]},
   "test": {"passed": true}, "export": {"passed": true, "files": ["/abs/.../plate.step"]},
   "determinism": {"passed": true}, "passed": true,
   "keeps": {"holes-fixed": {"before": {...}, "after": {...}, "equal": true}}, "strict": null}
  ```

- **`python -m evals`** (`evals/__main__.py`, argparse, a subcommand each; every command prints a short report and exits 1 on a `HarnessError` with its message):
  - `plan --set SET[,SET] --arm ARM --attempts N [--tasks ID[,ID]] [--checkout DIR] [--date YYYY-MM-DD] [--agent-model M] [--scorer-model M]` (checkout defaults to the repo);
  - `prepare --run RUN [--session ID]` (prints each prompt under a `== <session>` line);
  - `collect --run RUN --session ID --report FILE --tokens N --tool-uses N --wall-ms N`;
  - `gate --run RUN [--session ID] [--force]`;
  - `status --run RUN`.
- **`evals/README.md`** gains: what the harness is and is not; the task folder and `reference.md` grammar; the run layout and states; every command; **the Claude Code procedure** (plan; make the arm's worktree and `uv sync` in it; prepare; dispatch at most 3 sessions at once with the Agent tool and the printed prompt, model `sonnet`; save each final message to a file and `collect` it with the usage line of the Agent result; `gate` between batches; then Task 3's scoring and Task 4's metrics and report); and the process rules.

**Tests:**
- `evals/tests/test_packaging.py`: the wheel's `packages` is exactly `["src/aicad"]`; the sdist excludes `/evals`; `testpaths` holds `evals/tests`; no module under `evals/` (tests included) imports `aicad` (an `ast` scan of `import` and `from` nodes).
- `evals/tests/test_tasks.py`: the two fixture tasks load with their must-haves, sources, signals and keeps; each malformed `reference.md` (no `## Must-haves`; a must-have without `Source:`; a bad id; a duplicate id; a keep with no or two `Measure:` lines; an unknown signal kind) is a `TaskError` naming the file and the item; `task.toml` mismatches (folder name, set, `main`) are refused; a held-out task with a `start/` is refused; `find_task("held-out/plate")` works and an unknown key is refused.
- `evals/tests/test_runner.py` (every run in `tmp_path`, `runs=` and `task_root=` the fixtures; `checkout` a `git init` directory in `tmp_path` with one commit):
  - `plan` of both sets, 2 attempts: four sessions in order, all `planned`, the commit recorded, `aicad` naming the checkout; re-planning with the same arguments returns the same manifest; with 3 attempts is refused naming `attempts`;
  - `prepare`: each session's directory, `task.md` equal to the task's, the modification session's `project/` equal to `start/` (file by file), the held-out session's empty; `bin/aicad` executable, naming the trace file and the checkout; `brief.md` has no `{{` and holds the session's project path and main file; one prompt per session naming its `brief.md`; a second `prepare` changes nothing and returns no prompt;
  - an arm with no `evals/briefs/arms/<arm>.md` is refused at `prepare` (monkeypatched briefs directory);
  - `collect` writes `report.md` and `usage.json` and advances the session; collecting a `planned` session is refused;
  - **resumption** (`test_a_run_resumes_from_its_manifest`): plan, prepare, collect one session, reload the manifest from disk in a fresh call, `status` shows `{"prepared": 3, "ran": 1}`, and `prepare` and `collect` of the others continue from there.
- `evals/tests/test_gates.py` (the aicad command `[sys.executable, "-c", "import sys; from aicad.cli import main; sys.exit(main())"]`; the fixture `start/` copied to `tmp_path` as a finished project):
  - all four gates pass on the copy, the STEP file exists, `skills` lists `designing-an-object`;
  - a project whose part raises fails `build`, `test`, `export` and `determinism`, and `passed` is false;
  - keeps: the unchanged copy keeps every keep; a copy whose hole moved by 1mm has `equal: false`; a keep whose expression names a removed part has `equal: null` and the error;
  - `values_equal` on nested quantities and lists, within and beyond 0.01mm, with differing units;
  - the harness's own calls are not traced: with `AICAD_TRACE` set in the test's environment, running the gates writes nothing to it.

**Steps:**
- [ ] Write the fixtures and the five test files; run `uv run pytest evals/tests -q`; expect collection errors (`ModuleNotFoundError: evals.model`) until `pyproject.toml` collects them, then import errors.
- [ ] `pyproject.toml` and `.gitignore`; `evals/model.py`, `evals/tasks.py`, `evals/aicad.py`.
- [ ] `evals/runner.py`, the adapter, `evals/briefs/base.md`, `evals/__main__.py`.
- [ ] `evals/gates.py`.
- [ ] `evals/README.md`: the harness and the Claude Code procedure.
- [ ] Task tests, then `uv run pytest -q` once.
- [ ] Record in the 1e spec (§1 the task folder format; §3 the run layout, states, wrapper, checkouts), marked *(1e decision, 2026-10-03, Task 2)*: Decisions 5 to 9 and 14.
- [ ] Commit: `git commit -m "1e Task 2: the eval harness skeleton: task folders, run manifests and resumption, the runner and the Claude Code adapter, gates re-run by the harness"`.

---

### Task 3: The evidence-bound scorer — verdicts, evidence re-run, rechecks, agreement

**Files:**
- Create: `evals/verdicts.py`, `evals/scoring.py`, `evals/briefs/scorer.md`, `evals/briefs/recheck.md`; `evals/tests/test_verdicts.py`, `evals/tests/test_scoring.py`; fixtures `evals/tests/fixtures/verdicts/` (a valid verdict for the fixture held-out task, and one per malformation below).
- Modify: `evals/__main__.py` (`score-prep`, `score-collect`, `rule`), `evals/README.md` (scoring), the 1e spec (§4).

**Interfaces:**
- *Consumes:* Task 2's manifest, sessions, `gates.json` (`build.skills`, `keeps`), `Task.must_haves`/`keeps`, `Aicad`.
- *Produces:*
  - `evals.verdicts`: `VERDICT_FORMAT = 1`, `VERDICTS = ("yes", "no", "n/a")`, `CLASSES = ("language", "guidance", "author")`, `COMMANDS = ("build", "measure", "inspect", "query", "test")`, `VerdictError(Exception)`, `expected_items(task: Task, skills: list[dict]) -> dict[str, str]` (item id → its text), `validate(data: dict, expected: dict[str, str], *, scorer: str) -> dict`, `reproduces(saw: str, output: str) -> bool`, `rerun(verdict: dict, aicad: Aicad, project: Path) -> dict`;
  - `evals.scoring`: `SCORERS = ("primary", "second", "recheck")`, `blind_id(run: str, session: str, scorer: str) -> str`, `second_sample(ids: list[str], run: str) -> set[str]`, `make_packet(manifest, run_dir, entry, task, scorer: str, items: dict[str, str]) -> Path`, `score_prep(manifest, run_dir, *, recheck: bool = False) -> list[tuple[str, str]]`, `score_collect(manifest, run_dir, packet: str, file: Path) -> list[str]` (the unreproduced item ids), `pending_rechecks(run_dir, entry) -> list[str]`, `final_items(run_dir, entry) -> dict[str, dict]`, `Agreement` (frozen dataclass: `items: dict[str, tuple[int, int]]`, `kinds: dict[str, tuple[int, int]]`, `overall: tuple[int, int]`; `passes -> bool`, `failing() -> list[str]`), `agreement(pairs: list[tuple[str, dict, dict]]) -> Agreement`, `MIN_RATE = 0.8`, `MIN_PAIRS = 3`.

**Design:**
- **The verdict schema** (`"verdict": 1`), returned by the scorer as its final message and saved by the controller:

  ```json
  {"verdict": 1, "packet": "b3f9a1c2e", "scorer": "primary",
   "items": [
     {"id": "must/knock-down", "verdict": "no", "class": "guidance",
      "reason": "The locating tenon is 38.1mm long, against 12 to 20mm.",
      "gap": "No skill gives a locating tenon's length for a bolted rail.",
      "evidence": [{"args": ["measure", "parts/slat_bed.py", "bbox(slat_bed.mortise_head_r_side).size"],
                    "saw": "(25.4mm, 38.1mm, 114.3mm)"}]},
     {"id": "check/designing-an-object/intake", "verdict": "yes", "class": null,
      "reason": "Each answer is marked given or assumed.", "gap": null,
      "evidence": [{"file": "parts/slat_bed.py", "saw": "mattress: 60 x 80in foam, about 10in thick (given)"}]},
     {"id": "check/making-joints/sliding-lid", "verdict": "n/a", "class": null,
      "reason": "A bed has no lid.", "gap": null, "evidence": []}
   ]}
  ```

  Rules (`validate`; each breach is a `VerdictError` naming the item):
  - `verdict` is 1, `scorer` is the expected one, `packet` matches;
  - the ids are exactly `expected_items(task, skills)`: every `must/<id>`, every `keep/<id>`, and `check/<skill>/<item>` for every Check item of every skill the final build listed (`gates.json`'s `build.skills`), each once;
  - `verdict` in `VERDICTS`; `must/` and `keep/` items take only yes or no ("partially" is no);
  - `class` is in `CLASSES` for a no and null otherwise; `reason` is a non-empty string; `gap` is a string or null (for a no: what aicad could have said);
  - every yes or no has at least one evidence entry; an entry is either `{"args": [...], "saw": str}` with `args[0]` in `COMMANDS`, no `--root`, no `--json`, no `--out`; or `{"file": <a path relative to the project, no "..">, "saw": str}`; `saw` is non-empty.
- **Reproduction** (`reproduces`): the text the scorer saw must appear in the re-run's output (or the quoted file) as the same tokens in a row, whitespace ignored, numbers equal within 1e-6 relative:

  ```python
  _TOKEN = re.compile(r"-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?|[^\s\d]+|\d")


  def _same(a: str, b: str) -> bool:
      if a == b:
          return True
      try:
          x, y = float(a), float(b)
      except ValueError:
          return False
      return abs(x - y) <= 1e-6 * max(1.0, abs(x), abs(y))


  def reproduces(saw: str, output: str) -> bool:
      """Whether `saw` appears in `output`: the same tokens in a row, whitespace ignored, numbers equal
      within 1e-6 relative."""
      want, have = _TOKEN.findall(saw), _TOKEN.findall(output)
      if not want:
          return False
      return any(all(_same(w, h) for w, h in zip(want, have[i:i + len(want)]))
                 for i in range(len(have) - len(want) + 1))
  ```

- **The re-run** (`rerun`): each `args` entry runs as `[*args, P]` for `test` and `[*args, "--root", P]` otherwise, with the manifest's `scoring_aicad` on the session's own project `P`; each `file` entry reads `P/<file>`. Each entry gains `"reran": {"exit": int | null, "matched": bool}`; each item gains `"reproduced"` (every entry matched; an item with no evidence, an `n/a`, is reproduced). The processed verdict is written to `sessions/<id>/verdicts/<scorer>.json`.
- **Blind packets** (`make_packet`): `evals/runs/<run>/blind/<blind id>/` holds `project/` (a copy of the session's project without `out/` and `.aicad/`), `report.md`, `reference.md` (the task's), `task.md`, `gates.json`, `items.json` (the expected ids with their texts; for a recheck only the items to recheck), `bin/aicad` (a wrapper on `scoring_aicad`, not traced) and `prompt.md` (the rendered scorer or recheck brief). Nothing in a packet names the run, the arm or the session: the blind id is `"b" + sha256(f"{run}:{session}:{scorer}")[:8]` and the manifest keeps the map. The agent's report may still say which tools it ran; the run's `REPORT.md` says so (spec "Honest about noise").
- **The second scorer** (`second_sample`): `ceil(n / 4)` sessions of the run, `random.Random(f"second:{run}").sample(sorted(ids), k)`, drawn once at the first `score-prep` and stored in the manifest (`second: true`). A session is scored by a fresh primary scorer and, when sampled, by a different fresh second scorer, each blind to the other.
- **Rechecks.** `score-collect` reports the unreproduced items. `score-prep --recheck` makes a recheck packet for each session with unreproduced items of its primary verdict, listing only those; a fresh third scorer judges them (`evals/briefs/recheck.md`: the scorer brief, plus "your evidence will be re-run; quote exactly what the command prints"). An item still unreproduced after its recheck needs the controller's ruling: `python -m evals rule --run R --session S --item ID --verdict yes|no [--class C] --reason TEXT` appends to `sessions/<id>/rulings.json`. A session moves to `scored` when its primary (and second, when sampled) verdicts are in and no item is unresolved.
- **Final items** (`final_items`): the primary verdict, each item replaced by its recheck's, then by a ruling; then each `keep/` item replaced by the harness's own measurement when `gates.json` has `equal` true or false (yes or no, class `author` for a no, evidence the two values), the scorer's verdict standing only where the measurement is null.
- **Agreement** (`agreement`): for each double-scored session, the primary's and the second's raw verdicts are compared item by item (yes, no, n/a must be equal). An item's key is `f"{task}:{id}"` for `must/` and `keep/` items (task-specific) and its id for `check/` items (shared across tasks). `kinds` pools `must` (must and keep items) and `check`. `passes` is true when the overall rate, each kind's rate, and the rate of each item with at least `MIN_PAIRS` pairs are all at least `MIN_RATE`; `failing()` names what fell short. (Decision 13: with about 6 double-scored sessions a task's must-have has at most 2 pairs, so "per item" is read as every item with 3 or more pairs, and each kind pooled.)
- **The scorer brief** (`evals/briefs/scorer.md`, from `.superpowers/sdd/m2d-rerun-scorer-brief.md` and `practice/bed/PARTS.md`'s "Scoring"): you are fresh and strict; the inputs (the packet's files; the agent's report is a claim, not evidence); method (read the code; build; `test`; render iso, front and the sections that matter into `<packet>/project/out/score/`; measure every number the reference names); run aicad only as `<packet>/bin/aicad <command> ... --root <packet>/project`; judge every item of `items.json` and nothing else; "partially" is no; a must-have met only by a check that compares a param with itself, or by a docstring the geometry contradicts, is not met; an `allow()` must be narrow and justified; classify each no (language, guidance, author) and say in `gap` what aicad could have said; evidence rules (above) with an example of each kind, and "copy `saw` from what the command printed; the harness re-runs it"; the arm is hidden from you, judge the artefact; output exactly the JSON schema above and nothing else; process rules (quiet probes, own PIDs, no pytest, write only under `out/score/`).
- **Commands:** `score-prep --run RUN [--recheck]` (prints each packet's prompt under `== <blind id> (<scorer>)`), `score-collect --run RUN --packet BLIND --file VERDICT.json` (validates, re-runs, saves, prints the unreproduced ids; a `VerdictError` leaves nothing saved), `rule` as above.

**Tests:**
- `evals/tests/test_verdicts.py`:
  - the valid fixture validates; each malformed fixture is refused naming its item: a missing id, an extra id, a duplicate, `partially`, `n/a` on a must-have, a no without a class, a yes with a class, no evidence on a yes, `args` starting `render`, `--root` in `args`, a `file` with `..`, an empty `saw`, the wrong scorer;
  - `expected_items` for the fixture task and a `skills` list of two skills: every must, keep and check id, with texts;
  - `reproduces`: exact; extra whitespace and line breaks; `38.10mm` against `38.1mm`; a 1e-9 difference; a 1e-3 difference refused; a token out of order refused; an empty `saw` refused; a match in the middle of a long output;
  - `rerun` on the fixture project with the in-process aicad command: a measure whose `saw` is right reproduces; one whose number is wrong does not; a file quote present and absent; the processed verdict carries `reran` and `reproduced`.
- `evals/tests/test_scoring.py`:
  - `blind_id` is stable and differs per scorer; `second_sample` takes `ceil(n/4)` (1 of 2, 2 of 5, 6 of 24) and is stable for a run name;
  - `make_packet`: the files above; no path or text in the packet holds the run name, the arm or the session id (a scan of every file); the project copy has no `out/` or `.aicad/`;
  - the flow on a canned run (fixture sessions in state `gated`): `score_prep` makes primary packets (and second ones for the sample); `score_collect` of a verdict with one wrong measure reports that item; `score_prep(recheck=True)` makes one recheck packet listing only it; a recheck that reproduces resolves it; one that does not leaves the session unscored until a `rule`; `final_items` applies recheck, ruling and keep measurement in that order;
  - `agreement` on hand-made pairs: rates per item, per kind and overall; an item with 2 pairs that disagree does not fail `passes`, one with 3 pairs at 2 of 3 does; `failing()` names it.

**Steps:**
- [ ] Write the fixtures and both test files; run `uv run pytest evals/tests/test_verdicts.py evals/tests/test_scoring.py -q`; expect import errors.
- [ ] `evals/verdicts.py`, then `evals/scoring.py`, then the commands.
- [ ] `evals/briefs/scorer.md` and `evals/briefs/recheck.md`; `evals/README.md`'s scoring section.
- [ ] Task tests, then `uv run pytest -q` once.
- [ ] Record in the 1e spec §4, marked *(1e decision, 2026-10-03, Task 3)*: Decisions 10 to 13.
- [ ] Commit: `git commit -m "1e Task 3: the evidence-bound scorer: the verdict schema, every piece of evidence re-run, blind packets, rechecks and rulings, scorer agreement"`.

---

### Task 4: Metrics, reports and the adoption rule

**Files:**
- Create: `evals/trace.py`, `evals/signals.toml`, `evals/metrics.py`, `evals/report.py`; `evals/tests/test_trace_read.py`, `evals/tests/test_metrics.py`, `evals/tests/test_report.py`; a canned run `evals/tests/fixtures/runs/2026-01-01-baseline/` and `evals/tests/fixtures/runs/2026-01-02-review/` (manifests; per session `trace.jsonl`, `report.md`, `usage.json`, `gates.json`, `verdicts/primary.json` and for one `second.json`).
- Modify: `evals/__main__.py` (`metrics`, `report`, `worst`, `freeze`), `evals/README.md` (metrics, reports, the rule), the 1e spec (§5, §7).

**Interfaces:**
- *Consumes:* Task 1's record keys; Task 2's manifest, tasks and gates; Task 3's `final_items`, `agreement`.
- *Produces:*
  - `evals.trace`: `TraceLog(records: list[dict], bad_lines: int)`, `read_trace(path: Path) -> TraceLog` (a line that is not JSON, or has no `"trace": 1`, is counted, not kept; a missing file is an empty log);
  - `evals.metrics`: `STATEFUL: frozenset[str]`, `load_signals(path: Path = SIGNALS) -> dict[str, dict]`, `iterations(records) -> int`, `regressions(records) -> tuple[int, int]`, `calibration(report: str, final: dict[str, dict]) -> dict`, `signals_for(item: str, task: Task, table: dict) -> list[Signal]`, `attribution(final: dict[str, dict], records: list[dict], task: Task, table: dict) -> list[dict]`, `check_quality(gates: dict) -> dict | None`, `session_metrics(entry, task, gates, final, records, report, usage, table) -> dict`;
  - `evals.report`: `ArmStats` (frozen dataclass: `sessions`, `successes`, `must_met`, `must_total`, `tokens_mean: float`; `must_fraction -> float`), `Adoption` (frozen dataclass: `ships: bool`, `success_gain: int`, `must_gain: float`, `token_ratio: float`, `quality: bool`, `cost: bool`, `why: str`), `adopt(arm: ArmStats, base: ArmStats) -> Adoption`, `arm_stats(sessions: list[dict], tasks: set[str]) -> ArmStats`, `stack(combined: Adoption, singles: dict[str, Adoption], single_stats: dict[str, ArmStats]) -> list[str]`, `worst_tasks(sessions: list[dict], n: int = 6) -> list[str]`, `headline(sessions: list[dict]) -> dict`, `fisher_exact(a: int, b: int, c: int, d: int) -> float`, `bootstrap_interval(arm: list[float], base: list[float], *, seed: str, draws: int = 2000, level: float = 0.9) -> tuple[float, float]`, `results_for(manifest, run_dir, *, task_root=TASKS_DIR) -> dict`, `report_text(results: dict, against: dict | None = None) -> str`, `freeze(results: dict, name: str, bars: Path) -> Path`.

**Design:**
- **Per session** (`session_metrics`), written into `results.json`:

  ```json
  {"session": "pegboard_holder-1", "task": "held-out/pegboard_holder", "set": "held-out", "attempt": 1,
   "gates": {"build": true, "test": true, "export": true, "determinism": true, "passed": true},
   "success": false, "must_haves": {"met": 9, "total": 11, "fraction": 0.818},
   "check_items": {"held": 30, "applicable": 34, "fraction": 0.882},
   "iterations": 14, "regressions": 1, "edits": 13, "regression_rate": 0.077,
   "cost": {"tokens": 123456, "tool_uses": 87, "wall_ms": 1234567},
   "calibration": {"claimed_holds": 30, "agreed": 27, "precision": 0.9, "claimed_conventional": "partially"},
   "attribution": [{"item": "must/fixed-to-pegboard", "class": "guidance", "signal": "none",
                    "pointers": [], "skill_read": null, "gap": "..."}],
   "check_quality": {"checks": 12, "tested": 11, "never_fail": 3, "share": 0.273},
   "trace": {"calls": 40, "bad_lines": 0}}
  ```

  - **Success**: the gates passed, every `must/` and `keep/` final item is yes, and every applicable Check item (`check/` items) is yes, as in every practice round's strict "yes" (spec §5, corrected 2026-10-03).
  - **Iterations**: the calls with a source hash whose hash differs from the previous hashed call's; the first counts (the first write→build cycle).

    ```python
    def iterations(records: list[dict]) -> int:
        count, last = 0, None
        for record in records:
            digest = record.get("source_hash")
            if digest is None:
                continue
            if digest != last:
                count += 1
            last = digest
        return count
    ```

  - **Regressions**: per target, the last state (`ok`, the set of passing checks); a call after an edit (its hash differs from the previous hashed call's) on a target with a state is an edit; it regressed when the target was ok and is not, or a check that passed now fails. The rate is regressions over edits (null with no edit).

    ```python
    STATEFUL = frozenset({"build", "test", "inspect", "measure", "query", "render", "export", "review"})


    def regressions(records: list[dict]) -> tuple[int, int]:
        """`(regressions, edits)` over a session's trace (1e spec §5)."""
        state: dict[str, tuple[bool, frozenset]] = {}
        last, edits, regressed = None, 0, 0
        for record in records:
            digest = record.get("source_hash")
            if digest is None or record["command"] not in STATEFUL:
                continue
            target = record["target"]
            passed, failed = frozenset(record["checks"]["passed"]), frozenset(record["checks"]["failed"])
            if last is not None and digest != last and target in state:
                edits += 1
                was_ok, passed_before = state[target]
                if (was_ok and not record["ok"]) or (passed_before & failed):
                    regressed += 1
            state[target] = (record["ok"], passed)
            last = digest
        return regressed, edits
    ```

  - **Cost**: `usage.json`.
  - **Calibration**: the report's `## Check items` lines (`^- \`(<skill>/<item>)\`: \*\*(holds|not applicable|does not hold)\*\*`); precision is, of the items the agent marked holds and the scorer judged yes or no, the share judged yes; `claimed_conventional` from `**Matches the conventional design:** yes|partially|no`.
  - **Attribution** (Decision 16): for each final item that is no, its signals (`signals_for`): a Check item `check/S/I` is pointed at by the skill `S` being listed (the build pushed the item) plus the entry for `S/I` in `evals/signals.toml`; a must-have by its reference's `Signals:` line. A signal points in a record when: `code X` — an unallowed diagnostic with code X; `check P` — a failed check whose name starts with P (`*`: any); `warning *` — an unallowed warning; `skill S` or `skill S/I` — S among the record's skills. The outcome is `none` (no record points: a feedback gap, with the scorer's `gap`), `acted` (an edit came after the first pointing record and no code or check signal still points in the final stateful record), or `ignored` (otherwise). `skill_read` is whether a `skill` record reads S (null without a skill signal).
  - **Check quality**: from `gates.json`'s `strict` (Task 9): `checks`, `tested`, `never_fail` and `share` (never_fail over tested); null until a strict measurement exists.
- **`evals/signals.toml`** (the table of trace signals per Check item, read by attribution):

  ```toml
  # Which trace signals point at which Check item (1e Task 4). A Check item is also pointed at
  # whenever its skill is listed in a build. codes: diagnostic codes; checks: check-name prefixes
  # ("*" any failed check); warnings: any unallowed warning.
  ["designing-an-object/loads"]
  codes = ["load-unsupported", "load-unstated"]
  ["designing-an-object/checks-pass"]
  checks = ["*"]
  warnings = true
  ["fitting-parts/reach"]
  codes = ["opening-too-small"]
  ["fitting-parts/sliding-fit"]
  checks = ["gap", "no_interference"]
  ["housing-electronics/connector-flush"]
  codes = ["opening-too-small"]
  checks = ["gap"]
  ["housing-electronics/board-clearance"]
  checks = ["gap", "no_interference"]
  ["housing-electronics/walls"]
  codes = ["thin-wall"]
  checks = ["min_wall"]
  ["making-joints/depth-limit"]
  codes = ["bad-joinery"]
  ["mounting-and-bracing/load-stated"]
  codes = ["load-unsupported"]
  ["mounting-and-bracing/arm-under-shelf"]
  codes = ["port-obstructed", "load-on-brace"]
  ["mounting-and-bracing/print-orientation"]
  codes = ["load-across-layers"]
  ["designing-for-fdm/layers"]
  codes = ["load-across-layers"]
  ["designing-for-fdm/overhangs"]
  codes = ["potential-overhang"]
  ["designing-for-fdm/bridges"]
  codes = ["potential-overhang"]
  ["designing-for-fdm/walls"]
  codes = ["thin-wall"]
  checks = ["min_wall"]
  ["machining-parts/walls"]
  codes = ["thin-wall"]
  checks = ["min_wall"]
  ["working-to-a-standard/thin-feature"]
  codes = ["thin-wall"]
  ```

- **Per run** (`results_for`, `results.json`, `"results": 1`): the run's identity (run, arm, commit, models); every session's metrics; per task (sessions, successes, must-haves met and total pooled, mean iterations, mean regression rate, mean tokens); the **headline** (spec §1): `(S_h + 2·S_m) / (N_h + 2·N_m)` over held-out (h) and modification (m) sessions, with its parts; agreement (Task 3's, over the run's double-scored sessions); `scored` and `unscored` counts. A session not yet `scored` is listed as unscored and left out of every figure; `results_for` refuses (`HarnessError`) when a scored session has an unresolved item.
- **The adoption rule** (spec §7.3, fixed now; Decision 17):

  ```python
  def adopt(arm: ArmStats, base: ArmStats) -> Adoption:
      """Spec §7.3, on one arm's tasks: ships when (successes up by at least 2, or must-haves met up by
      at least 10 percentage points with no drop in successes) and mean tokens per session up by no
      more than 50%."""
      success_gain = arm.successes - base.successes
      must_gain = arm.must_fraction - base.must_fraction
      token_ratio = arm.tokens_mean / base.tokens_mean if base.tokens_mean else float("inf")
      quality = success_gain >= 2 or (must_gain >= 0.10 and success_gain >= 0)
      cost = token_ratio <= 1.5
      why = (f"successes {base.successes} -> {arm.successes} of {arm.sessions} ({success_gain:+d}); must-haves "
             f"{base.must_fraction:.0%} -> {arm.must_fraction:.0%} ({must_gain:+.0%}); tokens x{token_ratio:.2f}")
      return Adoption(quality and cost, success_gain, must_gain, token_ratio, quality, cost, why)
  ```

  `arm_stats(sessions, tasks)` takes only the scored sessions whose task is in `tasks` (the arm's six), so an arm is always compared with the baseline's sessions on the same tasks.
- **Stacking** (`stack`, Decision 20): the winners are the singles that ship; if the combined arm also ships against the baseline, all winners ship; otherwise only the single winner with the most successes (then the higher must-have fraction, then the lower token ratio) ships, and the others are recorded as not stacking.
- **The worst tasks** (`worst_tasks`, Decision 18): per task, must-haves met over must-haves total, pooled over its attempts; ascending; ties to modification tasks, then to fewer successes, then by task key.
- **Noise** (Decision 19): `fisher_exact` gives the two-sided p of the successes table (arm's successes and failures against the baseline's); a success difference with p ≥ 0.05 is "inside the noise". `bootstrap_interval` (2000 resamples of sessions, seed `f"{arm run}:{base run}:<metric>"`) gives a 90% interval for the difference in per-session must-have fraction and in tokens; an interval containing 0 is "inside the noise". `REPORT.md` says, for each difference, which side it is on, in one plain sentence.

  ```python
  def fisher_exact(a: int, b: int, c: int, d: int) -> float:
      """Two-sided p of the 2x2 table [[a, b], [c, d]]: the summed probability of every table with the
      same margins that is no likelier than this one."""
      n1, n2, k = a + b, c + d, a + c

      def p(x: int) -> float:
          return comb(n1, x) * comb(n2, k - x) / comb(n1 + n2, k)

      seen = p(a)
      return min(1.0, sum(p(x) for x in range(max(0, k - n2), min(k, n1) + 1) if p(x) <= seen * (1 + 1e-9)))
  ```

- **`REPORT.md`** (`report_text`): the run's identity; the headline; a table per task (sessions, successes, must-haves, iterations, regression rate, tokens, check quality); the gates' failures; the misses with their classes; attribution counts (none, ignored, acted) and the gaps named; calibration; agreement and whether it passes; the noise statement; with `against` (the baseline's results): the arm's six tasks, both arms' `ArmStats`, the `Adoption` with its `why`, and the noise statement for each difference. `report --against BASELINE_RUN` also writes `adoption.json` (`{"adoption": 1, "arm", "baseline", "tasks", "arm_stats", "base_stats", "decision": Adoption}`).
- **The bar** (`freeze`): `evals/bars/<name>.json` (`{"bar": 1, "name", "run", "commit", "tasks": {key: {"sessions", "successes", "must_met", "must_total"}}, "headline"}`).
- **Commands:** `metrics --run RUN` (writes `results.json`), `report --run RUN [--against RUN]` (writes `REPORT.md`, and `adoption.json` with `--against`), `worst --run RUN [--n 6]` (prints the task keys), `freeze --run RUN --as NAME`.

**Tests:**
- `evals/tests/test_trace_read.py`: a canned trace with a bad line and a `"trace": 2` line keeps the rest and counts 2; a missing file is empty.
- `evals/tests/test_metrics.py` (hand-made records, each test's expected numbers worked out in the test):
  - `iterations`: skill reads ignored; two builds of one hash are one; an edit back to an earlier source counts (`a, b, a` is 3);
  - `regressions`: a check passing then failing after an edit is 1 of 1; a failing check that stays failing is 0; an ok build turning into an error is 1; two targets tracked apart; a rebuild with no edit is not an edit;
  - `calibration` on a canned report: claimed holds, agreed, precision; an item the scorer judged n/a left out; no Check items section gives null precision;
  - `attribution`: a `fitting-parts/reach` miss with `opening-too-small` in the trace, fixed by an edit and gone from the final build: `acted`; the same never edited: `ignored`; a must-have whose `Signals:` match nothing: `none` with the gap; a Check item whose skill was listed and never read: `skill_read` false;
  - `check_quality` from a canned `strict` block, and null without one;
  - `session_metrics` of a canned session holds every key of the example above.
- `evals/tests/test_report.py`:
  - `adopt`, each branch: +2 successes ships; +1 success and +12pp must-haves ships; +12pp with −1 success does not; +9pp with no change does not; +2 successes at tokens ×1.6 does not; exactly ×1.5 ships; exactly +2 ships;
  - `stack`: both singles ship and the combined ships → both; the combined fails → the better single only;
  - `worst_tasks` on canned sessions, ties broken by modification then successes;
  - `headline` with modification counted double (closed form in the test);
  - `fisher_exact` against values computed in the test from the hypergeometric formula for small tables ([[3, 9], [9, 3]], [[6, 6], [6, 6]] = 1.0), and `bootstrap_interval` is stable for a seed and contains 0 for equal samples;
  - `results_for` and `report_text` on the canned runs: every section present, the adoption line for the review arm, an unscored session counted and left out; `freeze` writes the bar.

**Steps:**
- [ ] Write the canned runs and the three test files; run `uv run pytest evals/tests/test_trace_read.py evals/tests/test_metrics.py evals/tests/test_report.py -q`; expect import errors.
- [ ] `evals/trace.py`, `evals/signals.toml`, `evals/metrics.py`.
- [ ] `evals/report.py` and the commands; `evals/README.md`'s metrics and rule sections.
- [ ] Task tests, then `uv run pytest -q` once.
- [ ] Record in the 1e spec (§5 the metric definitions, success and attribution; §7 the rule's reading and stacking), marked *(1e decision, 2026-10-03, Task 4)*: Decisions 15 to 20 and 31.
- [ ] Commit: `git commit -m "1e Task 4: metrics (success, iterations, regressions, cost, calibration, attribution, check quality), run reports, the adoption rule and the noise statement"`.

---

### Task 5: The task suite — the dev set converted, the held-out set researched and written, the leak check

**Files:**
- Create:
  - `evals/tasks/dev/<id>/` (`task.toml`, `task.md`, `reference.md`) for the 18 dev tasks below;
  - `evals/tasks/held-out/README.md` (the fence: who may read this directory, and when);
  - `evals/tasks/held-out/<id>/` (`task.toml`, `task.md`, `reference.md`, `conventions.md`) for the 7 held-out tasks below;
  - `evals/tasks/held-out/LEAK-CHECK.md`;
  - `evals/tests/test_task_suite.py`.
- Modify: the 1e spec (§1: the held-out objects).

**Interfaces:**
- *Consumes:* Task 2's task format and `parse_reference`.
- *Produces:* the task keys every later task uses: `dev/<id>`, `held-out/<id>`.

**Design:**
- **The dev set** (spec §1: "the M2 twelve, the M2d five, and the slat bed"), converted, not rewritten; each `task.toml` names its `origin`:

  | ids | `task.md` from | `reference.md` from |
  |---|---|---|
  | `m2-wall_hook`, `m2-cable_clip`, `m2-hex_organizer`, `m2-gridfinity_bin`, `m2-knob`, `m2-shelf_bracket`, `m2-sliding_box`, `m2-enclosure`, `m2-pipe_flange`, `m2-pillow_block`, `m2-picture_frame`, `m2-bookshelf` | `docs/superpowers/practice/m2d/rerun/TASKS.md` (the fixed wordings) | each task's "Conventional design" and `docs/superpowers/practice-parts.md`'s item, as must-haves, with the rulings of `practice/m2d/rerun/SCORES.md` and `.superpowers/sdd/m2d-rerun-scorer-brief.md` (the bookshelf's 198mm openings; text labels outside scope) in a `## Scoring` section |
  | `m2d-shelf_bracket`, `m2d-sliding_box`, `m2d-enclosure`, `m2d-spice_rack`, `m2d-storage_box` | `docs/superpowers/practice/m2d/TASKS.md` | `docs/superpowers/practice/m2d/PARTS.md`, must-haves as written, their skill names as `Signals: skill ...` |
  | `bed-slat_bed` | `docs/superpowers/practice/bed/TASKS.md` | `docs/superpowers/practice/bed/PARTS.md`, with MH5's struck bullet left out and the controller's note kept under `## Scoring` |

  Each must-have keeps its source (the research section, the task's words). Where a practice reference gives a must-have that a lint or check names, its `Signals:` line says so (`code port-obstructed` for the bracket's arm, `code opening-too-small` for the enclosure's reach).
- **The held-out set** (spec §1; Decision 21): seven objects spanning fdm, cnc, woodwork and assemblies, none an M2, M2d or bed object, an `examples/` project or a skill example (`hook`, `phone_stand`, `bearing_block`, `sensor_box`, `adapter_plate`, `drawer`, `hanger`, `motor_plate`). The user's words (`task.md`, each followed by "Anything the user did not say, assume the conventional answer and mark it assumed in the docstring."):

  | id | process, material | the user's words |
  |---|---|---|
  | `pegboard_holder` | fdm, PETG | "I've got a pegboard over my workbench, the usual kind with quarter-inch holes an inch apart. I'd like a printed holder for my six screwdrivers, handles up and shafts down through it. The biggest shaft is 8mm and the handles are about 30mm across. It mustn't come off the board when I pull a screwdriver out." |
  | `pi_case` | fdm, PETG (an assembly: base, lid, the board) | "A case for my Raspberry Pi 4. I need to plug in the USB-C power, both micro-HDMI, the four USB ports and the network cable with the case shut, and get the microSD card out without opening it. It'll sit on a shelf running all day, so it has to stay cool. I'd like to open it with a screwdriver if I need to." |
  | `shaft_collar` | cnc, aluminium 6061 | "I need a clamp-on collar for a 12mm steel shaft on a small machine I'm building, to stop a pulley sliding along it. It has to grip hard, come off again, and not chew up the shaft. Machined aluminium." |
  | `drawer_pull` | cnc, aluminium 6061 | "Handles for my kitchen drawers: plain machined aluminium bars, about 160mm long, screwed on from inside the drawer at the usual 128mm spacing. The drawer fronts are 19mm thick. I want to get my fingers behind them easily." |
  | `step_stool` | woodwork (`none`), pine | "A two-step stool in pine so my kids can reach the bathroom sink, with the top step about 450mm up. It mustn't tip or wobble when they stand on the edge of a step, and it should be light enough for them to move." |
  | `planter_box` | woodwork (`none`), cedar | "A raised planter for my patio, about 900 by 400mm and 400mm deep, in cedar, on short legs so it's off the ground. I'll fill it with soil, so it has to take the weight and not rot or burst. I'm not a woodworker." |
  | `spool_holder` | an assembly: fdm (PETG) brackets, a steel rod, two 608 bearings | "A wall-mounted holder for a 1kg filament spool next to my printer, so the spool turns freely as the printer pulls the filament. The spools are about 200mm across and 70mm wide with a 53mm hole. I'd rather not print anything that wears out." |

- **Their conventions** (`conventions.md`, one per task, written the way `docs/superpowers/research/2026-10-01-construction-conventions.md` is): conventional structure; rules of thumb with numbers and their sources (published standards, makers' and manufacturers' documents, established craft references; URLs or document names), labelled `typical` where they are; common mistakes; a checklist; and a "how people ask" table. Research is done with web search by the implementer; nothing is written from memory without a source. The `pi_case` uses the Raspberry Pi 4 Model B mechanical drawing (board 85 × 56mm, four M2.5 holes at 58 × 49mm) and the port positions from it; `pegboard_holder` the pegboard standard's 1/4in holes on a 1in grid; `drawer_pull` the 96/128/160mm hole-centre series; `shaft_collar` the clamp collar's split, screw and bore conventions; `spool_holder` the 608's 8 × 22 × 7mm and a bearing-axle arrangement.
- **Their references** (`reference.md`): 6 to 12 must-haves each, drawn from `conventions.md`'s checklist and the user's words, each with `- Source:` (a `conventions.md` section, or `U "<quote>"`) and `Signals:` where a lint or check names it; `## Also expected`; `## Key measures`; `## Scoring` (strict, as the bed's).
- **The leak check** (spec §1): after the references are written, the controller dispatches one fresh reviewer agent (opus) with the held-out tasks, `examples/` and every skill's example (`aicad skill NAME --example`), and the question: does any example or skill example answer a held-out task, so that a pass could come from copying (the same object, or one whose parts and sizes could be lifted with only params changed)? `LEAK-CHECK.md` records the date, the reviewer, the commit of `examples/` and `src/aicad/skills/` it checked, and a table: task, the nearest example, verdict (`passes` or `leaks`) and why. A `leaks` verdict changes the held-out task (not the example), and the check is re-run for it.

**Tests** (`evals/tests/test_task_suite.py`, loading the real `evals/tasks/`):
- every task of every set loads; ids are unique within a set;
- the dev set is exactly the 18 ids above, each with an `origin` that exists; the held-out set has 7 tasks, at least one each with process `fdm`, `cnc` and `none`, and at least two assemblies (the word `Assembly` in a must-have's title or body);
- every must-have has a source; every held-out `conventions.md` has at least 8 cited sources (lines with `http` or a named standard: `ISO`, `DIN`, `EN`, `ANSI`, `ASME`) and a checklist section;
- every held-out `task.md` is in the user's voice: the quoted request is at most 120 words, and the file has no bullet list and no "conventional design" (the structure is the reference's, never the task's);
- `LEAK-CHECK.md` lists every held-out task exactly once, each `passes`, and names a commit.

**Steps:**
- [ ] Write `evals/tests/test_task_suite.py`; it fails (no tasks).
- [ ] Convert the dev set (18 folders); the dev tests pass.
- [ ] Research and write each held-out task's `conventions.md`, then its `reference.md` and `task.md`; write `evals/tasks/held-out/README.md`.
- [ ] (Controller) Dispatch the leak-check reviewer; record `LEAK-CHECK.md`; change any task that leaks and re-check it.
- [ ] Task tests, then `uv run pytest -q` once.
- [ ] Record in the 1e spec §1, marked *(1e decision, 2026-10-03, Task 5)*: Decision 21 (the seven objects, where their conventions live, the leak check's record).
- [ ] Commit: `git commit -m "1e Task 5: the task suite: the dev set converted (18), the held-out set researched and written (7), the leak check passed"`.

---

### Task 6: The modification tasks

**Files:**
- Create: `evals/tasks/modification/<id>/` (`task.toml`, `task.md`, `reference.md`, `start/` with `project.toml`, `.gitignore`, `parts/*.py`) for the five tasks below; `evals/tasks/modification/START-CHECK.md`; `evals/tests/test_modification_tasks.py`.
- Modify: the 1e spec (§1: the modification tasks and their keeps).

**Interfaces:**
- *Consumes:* Task 2's format (`## Must not change`, `Measure:`), `gates.measure_keeps`.
- *Produces:* the task keys `modification/<id>`.

**Design:**
- **The five** (spec §1's list; Decision 22). Each `start/` is a fresh project written for this task (not a copy of an example, a skill example, a held-out task or a dev attempt), modelled to its skills' conventions, that builds clean and passes `aicad test`. Each `task.md` is the user's request in a non-maker's voice, naming the project as theirs ("my project is in your directory").

  | id | `start/` | the change (`task.md`) | must not change (keeps) |
  |---|---|---|---|
  | `fasteners_m4` | a printed (PETG) controller box for a 65 × 45mm board on four M3 standoffs with heat-set inserts, and a lid held by four M3 screws into inserts in bosses | "Switch every fastener from M3 to M4." | the board's mounting hole centres; the box's outer footprint |
  | `walls_2_4` | a printed (PETG) enclosure for a 70 × 50mm board, 2mm walls, a lid with a locating lip | "Make the walls 2.4mm and keep the board fit." | the inner cavity; the board's position and clearance to the walls |
  | `fan_mount` | a printed (PETG) electronics case 120 × 80 × 50mm on four mounting feet with screw holes, a board on standoffs | "Add a 40mm fan mount without moving the mounting holes." | the case's mounting hole centres; the board's mounting hole centres |
  | `add_shelf` | a pine bookcase 900mm tall, 600mm wide, 250mm deep, two fixed shelves in dados, a back in rebates | "Add a shelf." | the outer size; the back's rebates; the existing shelves' housing (dado depth) |
  | `bed_raise` | a pine single platform bed for a 90 × 190cm mattress: four legs, rails joined to the legs with bed bolts, slats on ledgers | "Raise the bed by 50mm." | the footprint; the inside length and width (the mattress fit); the slat count and spacing |

- **References**: `## Must-haves` covers the object as it must be after the change (the start's own conventions, which `start/` meets, plus the change's: `clearance(M4)` holes and M4 inserts with bosses grown to suit; 2.4mm walls measured; a 40mm fan's 32mm screw square with an opening clear of the board; a third shelf housed like the others; the mattress top 50mm higher with the legs, not a spacer, made longer); `## Must not change`, one keep per row above, each with a `Measure:` expression valid on `start/` (for example `bbox(controller_box.base.board_holes)`); sources from the skills' resources and the research (cited by section) and the user's words.
- **`START-CHECK.md`**: after the five are written, the controller dispatches one fresh scorer (opus) to score each `start/` against its reference's must-haves that concern the object before the change (the reference marks the change's own must-haves with `(the change)` in their title, which this check skips); the record is a table: task, must-have, verdict, evidence. A miss is fixed in `start/` and re-checked.

**Tests** (`evals/tests/test_modification_tasks.py`, the in-process aicad command of Task 2's gate tests, each `start/` copied to `tmp_path`):
- the set has exactly the five ids, each with a `start/`;
- each `start/` passes all four gates (`gate_project`), with no unallowed warning;
- each keep measures on `start/` (`measure_keeps` of the copy against itself: every keep `equal: true`);
- `START-CHECK.md` lists every must-have of every task not marked `(the change)`, each with a yes.

**Steps:**
- [ ] Write `evals/tests/test_modification_tasks.py`; it fails.
- [ ] Write each `start/` (its own `aicad test` green as you go), then its `task.md` and `reference.md`.
- [ ] (Controller) Dispatch the start check; record `START-CHECK.md`; fix and re-check any miss.
- [ ] Task tests, then `uv run pytest -q` once.
- [ ] Record in the 1e spec §1, marked *(1e decision, 2026-10-03, Task 6)*: Decision 22.
- [ ] Commit: `git commit -m "1e Task 6: five modification tasks with start projects that pass and meet their references, and keeps measured before and after"`.

---

### Task 7: The pilot and the baseline (controller-run)

This task is run by the controller. An implementer writes `evals/tests/test_baseline_record.py`; the controller runs the sessions and scorers, checks the scores, and records everything.

**Files:**
- Create: `evals/runs/<date>-pilot/` and `evals/runs/<date>-baseline/` (manifests, sessions, `results.json`, `REPORT.md`); `evals/bars/m3a.json`; `evals/tests/test_baseline_record.py`.
- Modify: `evals/briefs/scorer.md` (only if agreement falls short, below); `docs/superpowers/friction-log.md` (new entries from 146); `docs/superpowers/occt-issues.md` (if any); harness files, if the pilot finds a harness bug (fixed with a test, as any bug).

**Interfaces:**
- *Consumes:* Tasks 1 to 6.
- *Produces:* commit **B** (the commit the baseline's worktree is made at: the product as Tasks 1 to 6 leave it, recorded in the baseline's manifest as `commit`), the baseline's `results.json` (the worst six tasks for Task 11), the M3a bar.

**Design:**
- **The pilot** (Decision 23): `plan --set dev --tasks m2-wall_hook --attempts 1 --arm pilot`, from a worktree at the current commit; one fresh practice agent (sonnet); gate; one primary and one second scorer (opus); metrics; report. It proves the procedure end to end (the wrapper, the trace, collection, packets, evidence re-run, metrics) before the baseline spends 24 sessions. A harness bug it finds is fixed with a test before the baseline starts; the pilot is re-run only if the fix touched what it exercises.
- **The baseline** (spec §7.1): a worktree `.worktrees/1e-baseline` at the commit after the pilot, which is **B** (`git worktree add .worktrees/1e-baseline HEAD`, then `uv sync` in it; later commits of this task add only records and, if needed, scorer-brief rounds, never product); `plan --set held-out,modification --arm baseline --attempts 2 --checkout .worktrees/1e-baseline`: 24 sessions; at most 3 at once (8 batches); `gate` between batches; then `score-prep` (24 primary packets, 6 second), scorers at most 3 at once, `score-collect` each, rechecks and rulings until every session is `scored`.
- **Agreement before arms** (spec §8.3): `metrics` reports it. If it does not pass, the controller reads the disagreements, fixes `evals/briefs/scorer.md` (a rule that was ambiguous, an example that was missing), and re-scores the double-scored sample with fresh primary and second scorers; at most three rounds, then report to the user before going on. Each round's brief change is its own commit (`1e Task 7: scorer brief round <r>: ...`).
- **The record:** `metrics`, `report`, `freeze --as m3a` (spec §7.4: the baseline's tasks and scores are M3a's bar; the modification tasks are its cheaper smoke subset, `plan --set modification`). Friction the reports name is numbered from 146 in `friction-log.md`, each with a status (fixed in 1e, deferred with a target, or open); a new OCCT misbehaviour goes into `occt-issues.md`.
- **Nothing is tuned** from what the baseline shows: no skill, example or brief changes (Global Constraints, the frozen window). Its findings go to friction entries and to Task 12's carry-overs.

**Tests** (`evals/tests/test_baseline_record.py`, written before the run, failing until the record exists): the baseline run named in `evals/bars/m3a.json` exists; its manifest has 24 sessions over the 12 held-out and modification tasks, 2 attempts each, all `scored`; every session in `results.json` has every metric key of Task 4 (check quality may be null until Task 11 re-gates it); every verdict file's evidence entries carry `reran`; agreement `passes`; the bar's tasks equal the manifest's; `REPORT.md` holds a noise statement.

**Steps:**
- [ ] (Implementer) Write `evals/tests/test_baseline_record.py`; it fails. Commit: `git commit -m "1e Task 7: the baseline's record test"`.
- [ ] (Controller) The pilot: plan, worktree, prepare, one session, collect, gate, score (primary and second), metrics, report. Fix any harness bug with a test. Commit: `1e Task 7: the pilot run (dev, m2-wall_hook)`.
- [ ] (Controller) The baseline sessions: plan, worktree, prepare, 24 sessions in batches of at most 3, collect, gate.
- [ ] (Controller) Scoring: packets, scorers, collection, rechecks, rulings; agreement, with brief rounds if needed.
- [ ] (Controller) `metrics`, `report`, `freeze --as m3a`; friction and OCCT entries; `uv run pytest evals/tests/test_baseline_record.py -q`, then the full suite once.
- [ ] Record in the 1e spec (§3 and §7.1), marked *(1e decision, 2026-10-03, Task 7)*: Decisions 23 and 24, and commit B as the baseline's.
- [ ] Commit: `git commit -m "1e Task 7: the baseline at <B>: 24 sessions gated and scored, agreement <rate>, headline <rate>; the M3a bar frozen"`.

---

### Task 8: `aicad review`

**Files:**
- Create: `src/aicad/review.py`; `tests/test_review_forms.py`, `tests/test_review.py`, `tests/test_review_cli.py`, `tests/test_review_webs.py` (Decision 35); fixtures `tests/fixtures/review_skills/reviewed/` (`SKILL.md`, `aicad.toml`, `resources/notes.md`) and `tests/fixtures/projects/review/` (`project.toml`, `parts/bracket.py`); `evals/briefs/arms/review.md`.
- Modify:
  - `src/aicad/skills/__init__.py` (`ReviewForm`; `Skill.review`; `[review.<id>]` parsed; the strict check of its keys and values);
  - `src/aicad/kernel/lint.py` (`webs`, Decision 35: not called by the build), `src/aicad/actions.py` (the `review` action), `src/aicad/cli.py` (`aicad review`; the docstring), `src/aicad/mcp_server.py` (the `review` tool; the docstring), `src/aicad/replies.py` (`review_text`), `src/aicad/trace.py` (`review` in `TRACED` and `BUILDING`);
  - the `aicad.toml` of `designing-an-object`, `fitting-parts`, `housing-electronics`, `making-joints`, `mounting-and-bracing`, `designing-for-fdm`, `machining-parts`, `working-to-a-standard` (the forms below);
  - `README.md` (sanctioned edit 5); `tests/test_meta.py`, `tests/test_worker_actions.py`, `tests/test_mcp.py` (sanctioned edits 1, 2, 3);
  - `docs/superpowers/specs/2026-09-26-aicad-design.md` (§6: the command, the tool, the forms); the 1e spec (§6).

**Interfaces:**
- *Consumes:* `BuildResult.to_dict()` (`diagnostics`, `checks`, `skills`, `tree`, `ok`); `aicad.skills.skill(name)`, `Skill.checks`; `aicad.kernel.measure_expr.measure(result, expr)`; `aicad.diagnostics.ALLOWABLE`, `STOPPING`, `ADVISORY`; the CLI's `_build`/`_finish` and the MCP `_building`.
- *Produces:*
  - `aicad.skills.ReviewForm` (frozen dataclass: `item: str`, `absent: tuple[str, ...] = ()`, `checks: tuple[str, ...] = ()`, `clean: bool = False`, `measure: str | None = None`, `at_least: str | None = None`, `at_most: str | None = None`, `decides: bool = False`, `look: str | None = None`), `REVIEW_KEYS`, `Skill.review: tuple[ReviewForm, ...] = ()`;
  - `aicad.review.HOLDS = "holds"`, `FAILS = "fails"`, `JUDGE = "needs-judgement"`, `NO_FORM: str`, `ItemReview` (frozen dataclass: `id`, `skill`, `item`, `text`, `status`, `evidence: tuple[str, ...]`, `look: tuple[str, ...]`; `to_dict()`), `measure_requests(listed: list[Skill], tree: dict | None) -> list[str]`, `review(result: dict, listed: list[Skill], measured: dict[str, dict]) -> list[ItemReview]`, `counts(items) -> dict[str, int]`;
  - action `review` (params `BUILD_PARAMS`, `needs_build=True`): `{"items": [ItemReview.to_dict()], "counts": {"holds", "fails", "needs-judgement"}, "skipped": [skill names that did not load]}`;
  - `aicad.replies.review_text(out: dict) -> list[str]`;
  - CLI `aicad review TARGET [-o K=V] [--root R] [--debug] [--timeout S] [--json]`; MCP tool `review(file, overrides?, root?, debug?)`.

**Design:**
- **Machine forms** (`aicad.toml`, Decision 25): one optional table per Check item, `[review.<item id>]`:

  ```toml
  [review.reach]
  absent = ["opening-too-small"]   # diagnostic codes whose absence is evidence; present (unallowed): fails
  decides = true                   # the form is the whole item: all conditions hold -> holds

  [review.walls]
  absent = ["thin-wall"]
  checks = ["min_wall"]            # check-name prefixes: a matching check must exist and pass
  look = "min_wall's expected value is 2mm or more: aicad inspect FILE shows the check"
  ```

  Keys: `absent` (codes known to `aicad.diagnostics`), `checks` (a check matches when its name equals the prefix or starts with it followed by a space or `(`: `min_wall on lip`, `no_interference(lid, case)`), `clean` (the build is ok, every check passes and no warning is unallowed), `measure` (an expression in which `{root}` stands for the root part's path) with `at_least` and/or `at_most` (a number and a unit: `2mm`, `45deg`, `120g`), `decides`, `look` (what to look at when it needs judgement). An item without a table needs judgement. Readers ignore unknown keys and tables for ids the skill does not have, keeping them in `Skill.extra` (`"colour in [review.reach]"`, `"[review.nope]: not a Check item"`); the strict check refuses them, an unknown code, a malformed bound, a bound without `measure`, and a table with no condition (only `look`, with `decides = true`). A value of the wrong type is a fault (the skill does not load), as in `[match]`.
- **Parsing** (`src/aicad/skills/__init__.py`): `_match(folder, fault)` keeps its job but stops counting a `review` table as extra; a new `_review_forms(data, checks, fault) -> tuple[tuple[ReviewForm, ...], tuple[str, ...]]` parses `data.get("review", {})` after the Check items are known; `_parse` passes the TOML data to both (read once by a small `_toml(folder, fault)` that `_match` used to do itself); `Skill` gains `review: tuple[ReviewForm, ...] = ()` as its last field; `read_skill` refuses the review extras and calls `_check_review_values(folder, forms)` (codes known; bounds `^\d+(\.\d+)?(mm|deg|g)$`; `{root}` the only placeholder). `index_text`, matching and every existing reader are unchanged.
- **Judging an item** (`aicad.review`, pure):

  ```python
  def _judge(form: ReviewForm, result: dict, measured: dict[str, dict], root: str | None):
      """`(status, evidence, look)` of one item from its machine form."""
      unallowed = [d for d in result["diagnostics"] if d.get("suppressed_reason") is None]
      evidence, failed, missing = [], [], []
      for code in form.absent:
          hits = [d for d in unallowed if d["code"] == code]
          failed += [f"{d['code']} on {d['path']}: {d['message']}" for d in hits]
          if not hits:
              evidence.append(f"no {code}")
      for prefix in form.checks:
          found = [c for c in result["checks"] if _named(c["name"], prefix)]
          if not found:
              missing.append(f"no check named {prefix}: add one, or give other evidence")
          for c in found:
              if c["status"] == "pass":
                  evidence.append(f"check {c['name']} ({c['path']}) passes")
              else:
                  failed.append(f"check {c['name']} ({c['path']}) fails: {c['message']}")
      if form.clean:
          bad = [d for d in unallowed if d["level"] in ("error", "warning")]
          bad_checks = [c for c in result["checks"] if c["status"] != "pass"]
          failed += [f"{d['level']} {d['code']} on {d['path']}" for d in bad]
          failed += [f"check {c['name']} ({c['path']}) fails" for c in bad_checks]
          if not bad and not bad_checks:
              evidence.append(f"the build is ok; {len(result['checks'])} of {len(result['checks'])} checks pass; "
                              "no unallowed warning")
      if form.measure is not None:
          expr = form.measure.replace("{root}", root or "")
          value = measured.get(expr, {})
          verdict = _bounded(value, form.at_least, form.at_most)  # (ok: bool | None, text)
          (evidence if verdict[0] else missing if verdict[0] is None else failed).append(f"{expr} = {verdict[1]}")
      look = (form.look,) if form.look else ()
      if failed:
          return FAILS, tuple(failed), look
      if missing or not form.decides:
          return JUDGE, tuple(evidence + missing), look
      return HOLDS, tuple(evidence), ()
  ```

  Its two helpers: `_named(name, prefix)` is true when `name == prefix` or `name` starts with `prefix + " "` or `prefix + "("`; `_bounded(value, at_least, at_most)` returns `(None, <the error message>)` for a measure reply with an `error`, `(None, "unit differs from the bound's")` when the value's unit is not the bound's, else `(ok, "<value><unit> (at least <a>, at most <b>)")` with `ok` the comparison (a bound is parsed as its number and unit by `^(\d+(?:\.\d+)?)(mm|deg|g)$`). `review` walks the listed skills in the build's order and each skill's Check items in order; an item with no form is `JUDGE` with `look = (NO_FORM,)`, where `NO_FORM = "no machine form: answer it from the model: read the item, render the views it needs (aicad render FILE --views iso,front, and a --section through what it names), and measure the sizes it names (aicad measure)"`. A build with an unallowed error judges every item `JUDGE` ("the build has errors: review it once it builds"), except an `absent` code that is present, which still fails.
- **The action** (`src/aicad/actions.py`):

  ```python
  def _review(result, params) -> dict:
      """`aicad review` (1e Task 8): every Check item of every skill the build lists, judged from its
      machine form (`aicad.review`)."""
      from aicad import skills as _skills
      from aicad.review import counts, measure_requests, review

      data = result.to_dict()
      listed, skipped = [], []
      for entry in data["skills"]:
          try:
              listed.append(_skills.skill(entry["name"]))
          except _skills.SkillError:
              skipped.append(entry["name"])
      measured = {}
      if result.built is not None:
          from aicad.kernel.measure_expr import measure

          measured = {expr: measure(result, expr) for expr in measure_requests(listed, data["tree"])}
      items = review(data, listed, measured)
      return {"items": [i.to_dict() for i in items], "counts": counts(items), "skipped": skipped}
  ```

  registered as `"review": Action(_review, dict(BUILD_PARAMS), needs_build=True)`.
- **Output** (`review_text`):

  ```text
  review: 2 hold, 1 fails, 11 need judgement (14 items from 2 skills)
  designing-an-object:
    holds  checks-pass: the build is ok; 3 of 3 checks pass; no unallowed warning
    needs-judgement  intake: no machine form: answer it from the model: ...
  fitting-parts:
    fails  reach: opening-too-small on box.plug: box.plug (USB_C plug) cannot reach its seat: ...
    needs-judgement  sliding-fit: check gap(lid.lip, case.wall) passes
      look: no_interference between the two parts, and the clearance as a param
  ```

  `aicad review --json` prints the action's output with the `build` block (as every building command). Exit codes: 0 when the build is ok, whatever the items say; 1 when it is not, or the action errs (`_finish`; Decision 26). The MCP tool returns the same text and the output as structured content, read-only.
- **The CLI** (`cmd_review`, in `BUILDING`, registered after `export` with `[builds, limit]` and the help text "build, then judge every Check item of every listed skill: holds (with its evidence), fails (with the evidence against), or needs-judgement (with what to look at)"):

  ```python
  def cmd_review(args) -> int:
      built = _build(args, "review")
      if isinstance(built, int):
          return built
      result, out, root, _ = built
      lines = error_text(out["error"]) if "error" in out else review_text(out)
      return _finish(args, result, out, root, lines)
  ```

  The MCP tool: `async def review(self, file: File, overrides: Overrides = None, root: Root = None, debug: Debug = False) -> CallToolResult` returning `await self._building("review", file, root, self._params(file, overrides, root, debug), lambda out, project: review_text(out))`, with a docstring written for an AI (what it returns, when to use it); `TOOLS` gains `"review"` (not in `WRITING_TOOLS`). `trace.TRACED` and `trace.BUILDING` gain `"review"`.
- **The package's forms** (only these items get one; every other item needs judgement, so coverage grows item by item):

  | item | form |
  |---|---|
  | `designing-an-object/checks-pass` | `clean = true`, `decides = true` |
  | `designing-an-object/loads` | `absent = ["load-unsupported", "load-unstated"]`, `look` "inspect shows each port's load: every interface that carries or is carried states one" |
  | `fitting-parts/reach` | `absent = ["opening-too-small"]`, `decides = true` |
  | `fitting-parts/sliding-fit` | `checks = ["gap", "no_interference"]` |
  | `housing-electronics/connector-flush` | `absent = ["opening-too-small"]`, `checks = ["gap"]` |
  | `housing-electronics/board-clearance` | `checks = ["no_interference"]` |
  | `housing-electronics/walls` | `absent = ["thin-wall"]`, `checks = ["min_wall"]`, `look` "min_wall's expected value is 2mm or more" |
  | `making-joints/depth-limit` | `absent = ["bad-joinery"]`, `decides = true` |
  | `mounting-and-bracing/load-stated` | `absent = ["load-unsupported"]` |
  | `mounting-and-bracing/arm-under-shelf` | `absent = ["port-obstructed", "load-on-brace"]` |
  | `mounting-and-bracing/print-orientation` | `absent = ["load-across-layers"]` |
  | `designing-for-fdm/layers` | `absent = ["load-across-layers"]` |
  | `designing-for-fdm/overhangs` | `absent = ["potential-overhang"]` |
  | `designing-for-fdm/walls` | `absent = ["thin-wall"]`, `checks = ["min_wall"]` |
  | `machining-parts/walls` | `absent = ["thin-wall"]`, `checks = ["min_wall"]` |
  | `working-to-a-standard/thin-feature` | `absent = ["thin-wall"]` |

- **From the baseline** (Decision 35, 2026-10-04, after Task 7; the user asked for the fixes the baseline points to). The baseline's recurring misses (friction 146 to 157) were found by measuring, and the lints the forms above lean on miss them: `thin_walls` (`kernel/lint.py`) compares planar faces only and tests one point at the centre of their bounding boxes' overlap, so the wall round a hole, insert or boss and a web behind a holed face (a counterbore against an inside recess) are never seen. `aicad review` carries the fix, so only the review arm has it (the frozen window holds; `build`'s lints are unchanged):
  - **`webs`** (form key, a bound: `webs = "2mm"`): for every printed part's solid, the thinnest material between any two faces that share no edge, where the segment between their nearest points lies inside the solid (sampled at its midpoint and quarter points), each pair within the bound found through a bounding-box prefilter and `BRepExtrema_DistShapeShape`. Each web under the bound is one entry: `<thickness> between <face A's name> and <face B's name> at (x, y, z)`, the faces named as `aicad query` names them (their feature tags). Under the project's `min_wall`: fails. Under the bound but at least `min_wall`: needs-judgement, with the entries as evidence ("a screw, insert or clamp load through it needs the bound"). None: evidence `thinnest web <t> (<where>)`. It lives in a pure-ish kernel function `aicad.kernel.lint.webs(shape, limit) -> list[(thickness, face_a, face_b, point)]` beside `thin_walls`, not called by the build; the action computes it only when a listed skill's form asks. Faces sharing only a vertex are skipped, and a pair at distance 0 is skipped (a breakout is adjacent geometry: out of scope, recorded).
  - **`unloaded`** (form key, `unloaded = true`): every placed Part (kind `part`, not the root, not a `Tool`) none of whose ports states a `load=` is listed: `<path>: no port states a load (it carries or is carried?)`. Any listed: needs-judgement with the list. None: evidence "every placed part states a load on a port".
  - **Pointers written from the scorers' method** (the `look` of these items, replacing or adding to the table's): `walls` (all three skills): "measure each hole's, insert's and boss's wall: aicad measure FILE \"distance(<part>.<holes>.wall, <part>.<boss or wall>.side)\", and to the nearest other cut; a screw, insert or clamp load through it needs 2mm"; `designing-for-fdm/corners`: "the root of every standoff or boss that carries a board or a screw is an inside corner on the load path: Fillet(1*mm, edges_between=(floor, standoffs.side))"; `fitting-parts/from-mating-part` (a new form, `look` only): "every hole, opening, recess, notch, spigot and counterbore round a mating part is the part's size through clearance() or fit(), never the part's size plus a bare number"; `fitting-parts/sliding-fit`: "a board lowered into a case is a sliding fit: a gap() between a face port on its edge and the wall, not only a check() on params"; `designing-for-fdm/standard` (a new form, `look` only): "a fan's frame and hole square, pegboard's hole, pitch and board thickness, a connector's plug: published standards: each value a named constant with its source, as working-to-a-standard says"; `designing-an-object/loads`: "list every piece that carries or is carried (a ledger, a rail, a cleat, a slat's seat, a bore on a shaft): each needs a port with load= where it bears"; `designing-an-object/explained` (new, `look` only): "every screw: its length is at most what it clamps plus the blind hole's depth; every measured web under 2mm and every unfilleted root is a departure to name".
  - **Which forms get them:** `designing-for-fdm/walls` and `housing-electronics/walls`: `webs = "2mm"`; `machining-parts/walls`: `webs = "2mm"` (its `min_wall` is the process's); `designing-an-object/loads` and `mounting-and-bracing/load-stated`: `unloaded = true`. The strict check accepts the two keys (a bound as for `at_least`; a boolean), and a table with only `webs` or `unloaded` is a table with a condition.
  - **Tests** (in `tests/test_review_webs.py`, kernel shapes built in the test and the `review` fixture project grown by a case part): a 2.4mm-walled box with a 1.6mm counterbore from outside and a 0.8mm recess from inside, the recess narrower than the counterbore, gives a 0.8mm web (`thin_walls` finds none there: asserted, as the reason for `webs`); two 3mm holes 1.4mm apart give a 1.4mm web; a 7mm boss round a 3.5mm hole gives 1.75mm; a plain 2mm-walled box gives no web under 2mm; a hole with a chamfered mouth (adjacent faces) gives no zero web; the review of the fixture's case reports `walls` fails or needs-judgement with the web's faces named; an assembly with a placed part that has no loaded port lists it under `loads`.
- **The arm's brief** (`evals/briefs/arms/review.md`): "Before you finish, run `{{aicad}} review {{main}} --root {{project}}`. In your report's Check items, answer every item it reports as fails or needs-judgement: fix what fails, then run it again; for each needs-judgement item, look where it says and give the evidence or say what is missing."

**Tests:**
- `tests/test_review_forms.py` (fixture skills via `AICAD_SKILL_DIRS` and `_ONLY`, as `tests/test_skills_lib.py` does): the `reviewed` fixture's forms parse into `ReviewForm`s; readers ignore an unknown key and a table for an unknown id, and `check_skills()` refuses each, naming the file and the key; an unknown code, `at_least = "2"`, a bound without `measure`, a `look`-only table with `decides = true`, and `absent = "thin-wall"` (not a list) are refused; every package skill still passes `check_skills()` with its forms, and each form names one of its own Check ids.
- `tests/test_review.py` (pure, hand-made result dicts and `Skill`s built in the test): each condition kind holding, failing and missing; `decides` false turns a full pass into needs-judgement with the evidence; `clean` with a failed check and with an allowed warning (holds); a measure in and out of bounds and a measure error (needs-judgement); an item with no form; a build with an error; the order of items; `counts`.
- `tests/test_review_cli.py` (the `review` fixture project: a bracket with a port obstructed by its gusset and a passing `min_wall`; skills from `tests/fixtures/review_skills/` plus the package's, through `AICAD_SKILL_DIRS`):
  - `aicad review parts/bracket.py` prints the header with the counts worked out in the test, a `fails` line for the obstructed port naming `port-obstructed`, and exit 0;
  - `--json` has `items`, `counts`, `skipped` and the `build` block; `-o` overrides reach the build;
  - a part that does not build: exit 1, the build's text after the review lines;
  - the MCP `review` tool's text equals the CLI's, and its structured content equals `--json`'s output;
  - with `AICAD_TRACE` set, a review appends one record with `command` `review`.

**Steps:**
- [ ] Write the fixtures and the three test files; run `uv run pytest tests/test_review_forms.py tests/test_review.py tests/test_review_cli.py -q`; expect `ImportError: cannot import name 'ReviewForm'`.
- [ ] `ReviewForm` and the parsing in `aicad.skills`; then `aicad.review`; add it to `PURE` (sanctioned edit 1).
- [ ] The action, the CLI command, the MCP tool, `review_text`, the trace sets; sanctioned edits 2 and 3.
- [ ] The package skills' forms (the table); `README.md`'s CLI line (sanctioned edit 5).
- [ ] Task tests, then `uv run pytest -q` once.
- [ ] Record in the main spec §6 *(1e decision, 2026-10-03, Task 8)*: `aicad review`, the MCP tool, `[review.<id>]` forms.
- [ ] The product commit (fix rounds squashed into it before Task 9 starts): `git commit -m "1e Task 8: aicad review: every listed Check item judged holds, fails or needs-judgement from machine forms in aicad.toml"`.
- [ ] The harness commit: `evals/briefs/arms/review.md`; the 1e spec §6: Decisions 25 and 26. `git commit -m "1e Task 8 (harness): the review arm's brief; decisions recorded"`.

---

### Task 9: `aicad test --strict`

**Files:**
- Create: `src/aicad/strict.py`; `tests/test_strict.py`, `tests/test_strict_cli.py`; `evals/briefs/arms/strict.md`; `evals/tests/test_gates_strict.py`.
- Modify:
  - `src/aicad/diagnostics.py` (`check-never-fails` in `ADVISORY`);
  - `src/aicad/actions.py` (`test` params `strict`, `strict_rebuilds`; `run_tests(..., strict=False, strict_rebuilds=DEFAULT_REBUILDS)`);
  - `src/aicad/cli.py` (`aicad test --strict [--strict-rebuilds N]`), `src/aicad/mcp_server.py` (the `test` tool's `strict` and `strict_rebuilds`), `src/aicad/replies.py` (`test_text`'s strict lines);
  - `evals/gates.py` (`strict_measure(project, aicad) -> dict`; `gate_session` fills `strict` when the manifest has `strict_aicad`), `evals/__main__.py` (`gate --strict-aicad DIR`, which sets the manifest's `strict_aicad`, and `--strict-only`);
  - `README.md` (sanctioned edit 5); tests asserting `test`'s params exactly (sanctioned edit 3);
  - the main spec (§4.2 `check-never-fails`; §6 `--strict`); the 1e spec (§6).

**Interfaces:**
- *Consumes:* `aicad.project.build_file`; the tree's `params` (`{"value", "unit"}` for a quantity) and `path`; `aicad.actions.on_test_file` (restarts the CLI's clock per rebuild); `aicad.project._unindexed`'s rule (a pattern instance's params are the pattern's: `posts[2]` → `posts`).
- *Produces:*
  - `aicad.strict.CODE = "check-never-fails"`, `DEFAULT_REBUILDS = 24`, `STEP = 0.10`;
  - `aicad.strict.perturbations(tree: dict) -> list[tuple[str, str, str]]` (override key, value text, param key) in the order tried;
  - `aicad.strict.check_strict(target: str, *, root, result, cache=None, limit: int = DEFAULT_REBUILDS) -> dict`;
  - `run_tests`' part entry `"strict"`: `{"rebuilds", "limit", "perturbed": [label], "not_perturbed": [param key], "unbuilt": [label], "checks": [{"name", "path", "source", "status", "constant", "failed_under"}], "diagnostics": [Diagnostic.to_dict()]}`;
  - `evals.gates.strict_measure(project: Path, aicad: Aicad) -> dict` (`{"checks", "tested", "never_fail", "rebuilds"}`).

**Design** (Decision 27):
- **Which params.** Every Length and Angle param (a plain value `{"value": v, "unit": "mm" | "deg"}`) of every part in the build's tree, root first, then depth-first in tree order; a pattern's instances share one key (`bookshelf.posts.height`); each key once. Other params (catalog types, numbers, strings) are not perturbed.
- **The perturbations**, per param, in this order: `v·0.9`, `v·1.1`; for an Angle param also `-v`; a param at 0 gets `+1mm` and `-1mm` (or `+1deg` and `-1deg`). Each is one rebuild with that one override (`f"{x:.6g}mm"`); rebuilds stop at `limit` (default 24, `--strict-rebuilds N`, at least 1); params whose perturbations were not reached are listed as `not_perturbed`.

  ```python
  def perturbations(tree: dict) -> list[tuple[str, str, str]]:
      """`(override key, value text, param key)` for each perturbation, in the order tried."""
      out, seen = [], set()

      def walk(node: dict) -> None:
          for name, value in (node.get("params") or {}).items():
              if not (isinstance(value, dict) and value.get("unit") in ("mm", "deg")
                      and isinstance(value.get("value"), (int, float))):
                  continue
              key = re.sub(r"\[\d+\]", "", f"{node['path']}.{name}")
              if key in seen:
                  continue
              seen.add(key)
              v, unit = float(value["value"]), value["unit"]
              values = [v * (1 - STEP), v * (1 + STEP)] if v else [1.0, -1.0]
              if unit == "deg" and v:
                  values.append(-v)
              out += [(key, f"{x:.6g}{unit}", key) for x in values]
          for child in node.get("children") or ():
              walk(child)

      walk(tree)
      return out
  ```

- **The judgement.** Checks are matched across builds by `(path, name, source, occurrence)`. Only a check that passed in the build under test is judged:
  - `fails-sometimes`: it failed in at least one perturbed build that built (no unallowed error) — it can fail: no warning;
  - `never-fails`: it passed in every perturbed build that built and held it, at least one — a `check-never-fails` warning at the check's source; `constant` when its `measured` was equal in all of them and in the original (a check that reads no param);
  - `untested`: no perturbed build built and held it (no warning; listed).
  Messages:
  - constant: `<path>: check '<name>' passed under all <n> perturbations and its measured value never changed: it reads no param (does it compare a param with itself?); compare the model with a number the user gave, or with a measure`;
  - otherwise: `<path>: check '<name>' passed under all <n> perturbations (±10% of <keys>): it cannot fail as written; tighten it to the limit that matters, or say why it has that margin`.
- **In `run_tests`**: with `strict`, each part entry whose build has geometry and at least one check gets `entry["strict"] = check_strict(...)`; before each rebuild `on_test_file` is called with the target, so the CLI's `--timeout` bounds each rebuild. A `check-never-fails` warning never changes the entry's `ok` or the exit code.
- **Output** (`test_text`): after a file's line, `  strict: <k> of <n> checks never fail (<r> rebuilds; not perturbed: <keys>)` (the parenthesis's second part only when some were not), then each warning as `  <source>  <path>  warning  check-never-fails  <message>`; a file with no checks says `  strict: no checks`.
- **CLI and MCP**: `aicad test [DIR] [--determinism] [--strict] [--strict-rebuilds N]` (`--strict-rebuilds` without `--strict` is ignored); the MCP `test` tool gains `strict: bool = False` and `strict_rebuilds: int = 24` (at least 1), front-end parity.
- **Check quality in the harness** (spec §5; Decision 9): `strict_measure` runs `aicad test P --strict --json --timeout 600` with the manifest's `strict_aicad` and sums over part entries: `checks` (checks that passed in the original), `tested` (never-fails plus fails-sometimes), `never_fail`, `rebuilds`. `gate` stores it in `gates.json`'s `strict` when the manifest has `strict_aicad`; `gate --strict-aicad DIR` sets it (`["uv", "run", "--project", DIR, "aicad"]`) and `--strict-only` re-gates `strict` alone for sessions already gated (the baseline's, in Task 11).
- **The arm's brief** (`evals/briefs/arms/strict.md`): "Before you finish, run `{{aicad}} test {{project}} --strict`. It rebuilds your project with each length and angle param 10% larger and smaller and warns `check-never-fails` for a check that passed every time. Fix each warning (make the check compare the model with the number that matters), or say in your report why that check has its margin."

**Tests:**
- `tests/test_strict.py` (pure `perturbations` on hand-made trees): order root first then children; a pattern's instances give one key; ±10% values; an angle's sign flip; a zero param's ±1; a catalog-type param and an int param skipped.
- `tests/test_strict_cli.py` (a project written in the test):

  ```python
  PART = '''"""A plate with a good check, a constant one and one with margin."""
  from aicad import Box, Length, Part, check, mm


  class Plate(Part):
      width: Length = 40 * mm
      depth: Length = 30 * mm

      def build(self):
          self.base = Box(self.width, self.depth, 4 * mm)

      def checks(self):
          yield check("width is the user's 40mm", self.width == 40 * mm, measured=self.width, expected="40mm")
          yield check("width equals itself", self.width == self.width)
          yield check("depth under 100mm", self.depth < 100 * mm, measured=self.depth, expected="< 100mm")
  '''
  ```

  - `aicad test P --strict`: 4 rebuilds (width and depth, ±10%); the first check `fails-sometimes`; the second `never-fails`, `constant`; the third `never-fails`, not constant; exactly two `check-never-fails` warnings with the messages above; exit 0;
  - `--strict-rebuilds 2`: 2 rebuilds; `depth` in `not_perturbed`; the third check `untested`;
  - `--json`'s part entry has `strict` with every key; without `--strict` there is no `strict` key and the output equals today's;
  - a part with no checks: `strict: no checks`; a perturbation that breaks the build (a `depth` whose cut leaves nothing) is in `unbuilt` and judges nothing;
  - the MCP `test` tool with `strict=True` returns the same text;
  - `check-never-fails` is in `ADVISORY` and `allow("check-never-fails")` is refused (`cannot-allow`).
- `evals/tests/test_gates_strict.py` (in-process aicad command): `strict_measure` of the same project gives `{"checks": 3, "tested": 3, "never_fail": 2, "rebuilds": 4}`; `gate --strict-only` fills `strict` of an already gated canned session and leaves the rest of `gates.json` as it was.

**Steps:**
- [ ] Write the three test files; run `uv run pytest tests/test_strict.py tests/test_strict_cli.py evals/tests/test_gates_strict.py -q`; expect `ModuleNotFoundError: aicad.strict` (and the gate test failing on the missing option).
- [ ] `aicad.strict`; `check-never-fails` in `ADVISORY` and its spec §4.2 line (the meta-tests).
- [ ] `run_tests`, the action's params, the CLI flags, the MCP params, `test_text`; sanctioned edits 3 and 5.
- [ ] Task tests (`tests/test_strict.py`, `tests/test_strict_cli.py`), then `uv run pytest -q` once.
- [ ] Record in the main spec §4.2 and §6 *(1e decision, 2026-10-03, Task 9)*.
- [ ] The product commit (`src/`, `tests/`, `README.md`, the main spec; fix rounds squashed into it before Task 10 starts): `git commit -m "1e Task 9: aicad test --strict: perturbed rebuilds, capped; check-never-fails for a check that passes under every one"`.
- [ ] `evals/gates.py`'s strict measurement and the `gate` options; `evals/tests/test_gates_strict.py` passes; the arm's brief; the 1e spec §5 and §6: Decisions 9 (its strict part) and 27. The harness commit, never reverted, so check quality stays measurable with a strict-capable checkout whatever Task 11 decides: `git commit -m "1e Task 9 (harness): check quality measured with aicad test --strict; the strict arm's brief; decisions recorded"`.

---

### Task 10: The `reviewing-a-design` skill

**Files:**
- Create: `src/aicad/skills/reviewing-a-design/` (`SKILL.md`, `aicad.toml`, `resources/decisions.md`, `resources/numbers.md`, `resources/sounds-like.md`, `example/project.toml`, `example/parts/tray.py`); `tests/test_skill_match_review.py`; `evals/briefs/arms/reviewer.md`.
- Modify:
  - `src/aicad/skills/__init__.py` (`Match.assemblies`, `Match.checked`; `_BOOLS`; `_Facts`; `_facts(tree, codes, checked=())`; `_why`; `pointers(tree, codes, checked=())`, `matching(tree, codes, checked=())`; `matches_text`);
  - `src/aicad/_build.py` (`_with_guides` and `to_dict` pass `checked=[c.path for c in ...checks]`);
  - `tests/test_skills.py`, `tests/skill_blocks.py` and the tests of sanctioned edit 4; `README.md` (sanctioned edit 5);
  - `evals/tasks/held-out/LEAK-CHECK.md` (the new example checked);
  - the main spec (§6: the two `[match]` keys, the ninth skill); the 1e spec (§6).

**Interfaces:**
- *Consumes:* the skills format; `part_tree`'s `kind` (`"assembly"`); `BuildResult.checks` (`CheckResult.path`).
- *Produces:* `Match(assemblies: bool = False, checked: bool = False)` (added after `min_parts`); the skill and its binding Check ids.

**Design:**
- **Matching** (Decision 28): `assemblies` matches when the tree has a node of kind `"assembly"`; `checked` when the build declared at least one check (a `CheckResult` of any status, the `checks` failure of a raising `checks()` included). `why` gains one reason each, the first in tree order: `assembly <path>`, `checks() in <path>`. `matches_text` says `an assembly` and `a part with checks()`. A recorded-only tree (a failed build) has no check results, so `checked` cannot match there; `assemblies` can.

  ```python
      if match.assemblies and facts.assemblies:
          add(f"assembly {facts.assemblies[0]}")
      if match.checked and facts.checked:
          add(f"checks() in {facts.checked[0]}")
  ```

- **The skill** (Agent Skills format; at most 130 lines; `## Check` before `## Steps`):
  - `description`: `Use when a design is modelled and you are about to say it is done: review it as a stranger would, or hand this skill to a sub-agent to review it for you.`
  - `aicad.toml`: `[match]` with `assemblies = true` and `checked = true`.
  - `## Check` (the ids are binding):
    - `intake`: The intake (the docstring) was re-read against the user's words: every size, purpose and constraint they gave is in the model, or the departure is stated.
    - `views`: The views a stranger would need were rendered and looked at (iso, front, and a section through each joint or opening that matters), and each is named in the answer.
    - `sizes`: Each size the user gave is measured on the built model (aicad measure), with the command and its result in the answer.
    - `evidence`: For every Check item of every listed skill the evidence was found (a check() by name, a measure, a render, a line of code), or what is missing is said.
    - `break-checks`: Each check() was tried against a broken model: a param that should fail it was overridden (aicad build FILE -o key=value) and the check failed; a check that cannot fail is rewritten, or its margin justified.
    - `objections`: The objections a reviewer would raise are listed in the answer, and each is answered or fixed.
  - `## Steps`: the spec's six, each with how to do it in aicad: re-read the intake; render the views a stranger would need; measure each size the user gave; for each Check item, find the evidence or say what is missing; try to break each check (`-o` a param past the limit it guards, build, see it fail); list the objections, then answer or fix each one. A section "Handing it to a sub-agent": what to give (the project path, the user's words, this skill), what to ask back (the six items, each with evidence), and that the reviewer edits nothing. It names neither `aicad review` nor `--strict` (Global Constraints).
  - `resources/decisions.md` (what a stranger needs to see per kind of object: a joint's section, an opening's section, a fit's gap; when a margin in a check is right), `resources/numbers.md` (each line with a number cites a source or says typical: the views per joint, a check's tolerance against the user's size, the perturbation a check should fail at), `resources/sounds-like.md` (two columns: "check it over", "is this right?", "would a carpenter build it like that?" → this skill).
  - `example/`: a printed desk tray assembly with a removable divider (an object no task, example or skill example uses), whose docstring ends with a "Review" section showing the six items done (the commands and their results), and whose checks fail when the param they guard is overridden (its tests show it). It passes `aicad test` clean and lists `reviewing-a-design` among its skills.
- **From the baseline** (Decision 36, 2026-10-04, after Task 7). The baseline's misses were found by scorers who measured and walked the object, not by reading the model. The skill teaches those habits as generic lenses, inside its six Check items and Steps (the ids stay as above; no new id), with no object, size or task from the held-out or modification sets:
  - **Walk the object's life** (in `objections` and its step): how each part is made (each feature reached in a named setup, or printed the way the docstring says), how it goes together and is installed (each part reaches its place along a real path: lowered in, slid in, passed through a hole), how it is used, and how it comes apart. A reach or a removal is shown on the model (the thing modelled and its path measured), not argued.
  - **Follow every fastener end to end** (in `evidence` and `objections`): the seat of its head (whole and flat, not running out of a curved face), its clearance through each part, its thread or insert, its length against what it clamps plus the blind hole's depth, and its far end (nothing else in its path: two screws driven into one post from neighbouring faces at the same height meet).
  - **Measure, do not read** (in `evidence` and `sizes`): walls are measured between features (each hole's, insert's and boss's wall to the nearest outside face and the nearest other cut), not taken from `min_wall()`; each piece that carries or is carried has a port that states its load; a check that compares params with params is evidence of nothing about the model.
  - **The options' alternative** (in `intake`): the alternative compared must be one the user's words leave open.
  - **Facts about bought parts** (in `intake` and `evidence`): a size, a layout or a behaviour of a bought part (a board's connector positions, a socket's release, a screw's head height, a bolt's thread length) comes from its datasheet or the catalog, named, not from memory.
  - `resources/decisions.md` gains a short "Lenses" section with these five, each with one generic example; `resources/numbers.md` cites any number they use or marks it typical. The SKILL.md stays at most 130 lines.
- **The leak check** is re-run for the new example against the held-out tasks (the same reviewer question as Task 5); `LEAK-CHECK.md` gains its row.
- **The arm's brief** (`evals/briefs/arms/reviewer.md`): "Before you finish, read the `reviewing-a-design` skill (`{{aicad}} skill reviewing-a-design`) and apply it to your design, or hand it to a sub-agent with your project path and the user's words. Put its six items in your report's Check items, each with its evidence."

**Tests:**
- `tests/test_skill_match_review.py`: on hand-made trees, `assemblies` matches an assembly tree with its path, not a single part; `checked` matches when `checked` is given, with the first path, and not otherwise; both together give two reasons; `matches_text` of each; a CLI build of a single part with checks lists the skill with `checks() in plate`, and one without checks does not; an assembly with no checks lists it with `assembly <path>`.
- `tests/test_skills.py` (sanctioned edit 4): `NAMES` gains `reviewing-a-design`; `CHECK_IDS["reviewing-a-design"] == ["intake", "views", "sizes", "evidence", "break-checks", "objections"]`; `MATCHES["reviewing-a-design"] == skills.Match(assemblies=True, checked=True)`; the existing per-skill tests (short `SKILL.md`, resources, cited numbers, the sounds-like table, the example passes `aicad test` and lists its own skill) cover it.
- A test that the skill's files never mention `aicad review`, `review ` as a command, or `--strict`.

**Steps:**
- [ ] Write `tests/test_skill_match_review.py` and the `tests/test_skills.py` entries; run them; expect failures (`Match` has no `assemblies`; no such skill).
- [ ] The two `[match]` keys in `aicad.skills` and `_build.py`.
- [ ] The skill: the example first (`aicad test` green), then `SKILL.md`, then the resources.
- [ ] Sanctioned edits 4 and 5 (each listed in the task report).
- [ ] Task tests, then `uv run pytest -q` once.
- [ ] Record in the main spec §6 *(1e decision, 2026-10-03, Task 10)*.
- [ ] The product commit (fix rounds squashed into it before Task 11 starts): `git commit -m "1e Task 10: the reviewing-a-design skill, listed for an assembly and for any build with checks()"`.
- [ ] (Controller) The leak check for the new example; `LEAK-CHECK.md`'s row.
- [ ] The harness commit: the arm's brief, `LEAK-CHECK.md`, the 1e spec §6: Decisions 28 and 29. `git commit -m "1e Task 10 (harness): the reviewer arm's brief, the new example's leak check, decisions recorded"`.

---

### Task 11a: The fresh set (Decision 37, 2026-10-04)

**Why.** Parts of Tasks 8 and 10 were shaped by what the baseline's scorers found on the held-out and modification tasks (Decisions 35 and 36). The arms were to run on the baseline's six worst of those same tasks, so their gains would read optimistic. The user chose to write fresh tasks first. The arms and a fresh baseline run on them, and the adoption rule compares the two on the fresh tasks.

**Files:**
- Create: `evals/tasks/fresh/README.md` (the fence, as `held-out/README.md`, for this set); `evals/tasks/fresh/<id>/` (`task.toml`, `task.md`, `reference.md`, `conventions.md`) for the six tasks below; `evals/tasks/fresh/LEAK-CHECK.md`.
- Modify: `evals/tasks.py` (`SETS` gains `"fresh"`); `evals/report.py` (`HEADLINE_SETS` gains `"fresh"`, counted once like held-out; `headline()` reports it as its own count; `worst_tasks` unchanged); `evals/tests/test_task_suite.py` (the fresh set: 6 tasks, at least one each of `fdm`, `cnc` and `none`, at least two assemblies, each `conventions.md` with at least 8 cited sources and a checklist, the user's voice, the words below word for word, `LEAK-CHECK.md` lists each `passes`); `evals/tests/test_arms_record.py` (below); `evals/README.md` (the set); the 1e spec (§1, §7).

**The six** (none an M2, M2d or bed object, a held-out or modification object, an `examples/` project or a skill example). `task.md` is the bold title with process and material, the quoted words, then "Anything the user did not say, assume the conventional answer and mark it assumed in the docstring.":

| id | process, material | the user's words |
|---|---|---|
| `battery_box` | fdm, PETG (an assembly: box, lid, the cells) | "I need a box to hold four AA batteries for a little project, wired in series so it gives about 6 volts. The lid should snap on so I can change the batteries without tools, with a hole for the two wires to come out. It'll be tucked inside something else, so nothing should rattle." |
| `switch_plate` | fdm, PETG | "A cover plate for an ordinary single light switch in my house in the US, the standard toggle kind. Printed in white, screwed on with the two screws from the old plate. It should sit flat against the wall and not crack when I tighten it." |
| `arca_plate` | cnc, aluminium 6061 | "A quick-release plate for my camera so it clicks into my tripod head, which takes the usual Arca-Swiss plates. It screws into the camera's tripod socket and mustn't twist on the camera when I tilt the lens up or down. Machined aluminium, about 90mm long, the length of the camera's base." |
| `vesa_bracket` | cnc, aluminium 6061 (an assembly: the bracket and the monitor as context) | "I want to hang my 24-inch monitor under the shelf above my desk instead of using its stand. It has the usual VESA holes on the back, 100 by 100mm, and weighs about 4kg. The shelf is 18mm plywood. Machined aluminium is fine. It has to be safe hanging there every day." |
| `tool_tote` | woodwork (`none`), pine | "A wooden tool carrier in pine, the open-top kind with a handle along the middle, about 500mm long, for carrying hand tools around the house. It'll get knocked about and carry maybe 10kg. I've got basic tools: a saw, a drill and some clamps." |
| `sawhorse` | woodwork (`none`), pine | "A pair of sawhorses from ordinary 2x4 timber so I can cut sheets of plywood in the driveway. They need to be about 700mm high, take my weight leaning on a board across them, and not wobble or fold under me." |

**Conventions and references** exactly as Task 5's held-out set: `conventions.md` researched with web search, every number sourced or `typical`, at least 8 cited sources; `reference.md` with 6 to 12 must-haves, each with `- Source:` and `Signals:` where a lint or check names it, `## Also expected`, `## Key measures`, `## Scoring` (strict), `## Copy risk`. The authors are fresh agents who have not seen the baseline's sessions, its scoring, the friction log from 146 on, or Decisions 35 and 36; the references are written from research and the user's words, not from what the baseline's agents got wrong.

**The leak check** as Task 5's: a fresh reviewer compares each fresh task with `examples/` and every skill's example (the `reviewing-a-design` tray included) and the skills' text, at the combined arm's commit; `fresh/LEAK-CHECK.md` records it. A task that leaks is changed and re-checked.

**Task 11's changes** (Decision 37): the tasks are the fresh set's six (not `worst`); a **fresh baseline** run (`--arm baseline`, from `.worktrees/1e-baseline` at B, `plan --set fresh --attempts 2`: 12 sessions) is the comparison for every arm; each arm runs `plan --set fresh --attempts 2`; the four arms and the fresh baseline interleave (one session of each in turn, at most 3 at once): 60 sessions. The fresh baseline is scored with the same frozen brief and sample rate; its agreement is reported, and below 80% is reported, not re-scored. `test_arms_record.py` finds the fresh baseline as the baseline-arm run on the fresh set, checks each arm's 12 sessions are on the fresh set's six tasks (not `worst_tasks`), and recomputes each `adoption.json` against the fresh baseline. `m3a` stays the held-out baseline's bar.

---

### Task 11: The arms and the adoption decision (controller-run)

This task is run by the controller. An implementer writes `evals/tests/test_arms_record.py`; the controller makes the checkouts, runs the sessions and scorers, applies the rule and records it.

**Files:**
- Create: branches `1e-arm-review`, `1e-arm-strict`, `1e-arm-reviewer` (and worktrees under `.worktrees/` for them and for `1e-arm-combined`); `evals/runs/<date>-review/`, `-strict/`, `-reviewer/`, `-combined/` (each with `adoption.json`); `evals/ADOPTION.md` (the four decisions and the stacking, in one page); `evals/tests/test_arms_record.py`.
- Modify: the baseline's `gates.json` files (`strict` filled by `--strict-only`) and its `results.json`; on `1e-evals`, `git revert` of each feature that does not ship; the 1e spec (§7: the results); `docs/superpowers/friction-log.md`.

**Interfaces:**
- *Consumes:* B (Task 7); the commits of Tasks 8, 9 and 10; `worst_tasks`, `adopt`, `stack` (Task 4).
- *Produces:* the adoption record; `1e-evals` with only the shipping features.

**Design:**
- **Checkouts** (Decision 8): from B, `git branch 1e-arm-review B` then `git cherry-pick <Task 8's product commit>` on it; likewise `1e-arm-strict` (Task 9's) and `1e-arm-reviewer` (Task 10's); `1e-arm-combined` is a branch from B with all three product commits cherry-picked in order (its product equals `1e-evals` at the end of Task 10). Each gets a worktree and `uv sync`. In each single-feature checkout, run that feature's own tests plus `tests/test_meta.py` and `tests/test_skills.py`, one checkout at a time (not three full suites). A cherry-pick that does not apply cleanly is resolved in the arm branch only, by keeping B's text in the conflicting region plus the feature's own lines, and the resolution is described in `ADOPTION.md`.
- **Tasks.** `python -m evals worst --run <baseline> --n 6` gives the six (spec §7.2). Each arm: `plan --set held-out,modification --tasks <the six> --attempts 2 --arm <arm> --checkout .worktrees/1e-arm-<arm>`: 12 sessions. Four arms, 48 sessions, at most 3 at once, in an order that interleaves arms (one session of each in turn), so a drift in the agents' service over the days spreads evenly.
- **Check quality.** `gate --run <baseline> --strict-only --strict-aicad .worktrees/1e-arm-combined`, then `metrics` again for the baseline; every arm's `gate` uses the same `--strict-aicad`.
- **Scoring** as Task 7 (25% second scorers per arm run; rechecks; rulings). Agreement is reported per arm run; a run below 80% is reported, not re-scored (the brief was fixed before any arm ran).
- **The decisions**: `report --run <arm> --against <baseline>` for each of the four; `stack` over the three singles and the combined; `ADOPTION.md` gives each arm's numbers, its `why`, its noise statement and its decision, and the stacking.
- **After the decision**: on `1e-evals`, `git revert --no-edit <the product commit>` for each feature that does not ship (newest first), then the full suite once; its harness commit stays, and the arm branch keeps the feature ("recorded and left on its branch"). If `--strict` does not ship, `evals/README.md` says check quality is measured with `gate --strict-aicad` on a worktree of `1e-arm-strict`.

**Tests** (`evals/tests/test_arms_record.py`, failing until the record exists): four arm runs exist, each with 12 scored sessions on the same six tasks, which equal `worst_tasks` of the baseline; each has `adoption.json` whose decision recomputes from the two `results.json` files with `adopt`; `ADOPTION.md` names each arm and its decision; for each feature that does not ship, its module is gone from `1e-evals` (`src/aicad/review.py`, `src/aicad/strict.py`, `src/aicad/skills/reviewing-a-design/`), and for each that ships it is present.

**Steps:**
- [ ] (Implementer) Write `evals/tests/test_arms_record.py`; it fails. Commit: `git commit -m "1e Task 11: the arms' record test"`.
- [ ] (Controller) Check that each of Tasks 8 to 10 has exactly one product commit touching only its own files (`git show --stat`); make the arm branches and worktrees; run the per-checkout tests.
- [ ] (Controller) The baseline's strict re-gate; plan the four arms; run the 48 sessions in batches of at most 3; collect; gate.
- [ ] (Controller) Score the four runs; rechecks; rulings; `metrics`.
- [ ] (Controller) `report --against`; `stack`; `ADOPTION.md`; record in the 1e spec §7, marked *(1e decision, 2026-10-03, Task 11)*, each arm's numbers and decision, the stacking, and Decision 30. Commit: `1e Task 11: the arms: review <ships|not>, strict <ships|not>, reviewer <ships|not>, combined <stacks|not>`.
- [ ] (Controller) Revert what does not ship on `1e-evals`; `uv run pytest -q` once; friction entries. Commit: `1e Task 11: <features> not merged (recorded on their arm branches)`, or no commit when all three ship.

---

### Task 12: Close 1e — the specs, the roadmap, the friction log, the ledger

**Files:**
- Modify: `docs/superpowers/specs/2026-10-03-aicad-1e-evals-design.md` (status: done, with a pointer to the main spec's §10), `docs/superpowers/specs/2026-09-26-aicad-design.md` (§8.5, §10), `docs/superpowers/roadmap-backcast-cnc-router.md` (the agent surface and evals rows; "every milestone ships its eval task, in 1e's harness"), `docs/superpowers/friction-log.md`, `.superpowers/sdd/progress.md`, `evals/README.md` (adding a milestone's eval task), the skills and README only to cross-link adopted features (Global Constraints).

**Interfaces:**
- *Consumes:* every task's report; Task 7's and Task 11's records.
- *Produces:* the main spec's "Milestone 1e: done" paragraph and its carry-overs.

**Design:**
- **§10's 1e row** loses "Runs after milestone 2" and gains "done"; **"Milestone 1e: done"** (dated, branch `1e-evals`) maps each success criterion of the 1e spec §8 to its evidence (the table below), states the baseline's headline and agreement, and each improvement's decision with its numbers.
- **The 1d carry-overs** filed "into 1e" (spec "Out of scope") move, each with its reason: the cache (module globals, `vars(profile)`, `-0.0` keys, exact types) and cold-start cancellation to **Later** (none breaks a correct build; no session miss traced to them); `fits`' coplanar-contact rule, the determinism tolerance's face order, curved walls in `thin-wall` and `min_wall`, `Bound` and area products, `out` resolution, and override paths to **M3a** (each touches the public surface or a check, which M3a's breaking change revisits). The paragraph "Milestone 1d carry-overs into 1e" is renamed and its items point to their new homes.
- **§8.5** (main spec, testing strategy item 5): the evals run in `evals/` (the harness), by Claude Code sessions through the CLI, with the trace; the MCP path is traced and tested and waits for the Agent SDK adapter to be exercised by sessions; the metrics are §5 of the 1e spec.
- **The roadmap**: layer 3 (evals) done in 1e; "every milestone ships its eval task, in 1e's harness" with how (a task folder in `evals/tasks/held-out/` or `modification/`, its research, a leak check row) in `evals/README.md`; M3a's dependency names `evals/bars/m3a.json`.
- **Cross-links** between adopted features only (for example, if both ship, `reviewing-a-design`'s step 5 may mention `aicad test --strict`), each with its test updated; none if the experiment kept them apart.
- **Spec text**: every task's *(1e decision, 2026-10-03, Task N)* entries are checked present.
- **The ledger**: 1e done, the suite count, the baseline's headline and agreement, the decisions.

**Tests:** none new. `uv run pytest -q` passes; `grep -n "Milestone 1e: done" docs/superpowers/specs/2026-09-26-aicad-design.md` finds the paragraph; `grep -c "1e decision, 2026-10-03" docs/superpowers/specs/2026-10-03-aicad-1e-evals-design.md` counts at least one entry per task that records one.

**Steps:**
- [ ] Write the spec paragraphs, the carry-over moves, §8.5, the roadmap rows, the friction statuses, the README's milestone section and the ledger.
- [ ] `uv run pytest -q` once.
- [ ] Commit: `git commit -m "Spec §10: 1e done (baseline <headline>, agreement <rate>; review, strict, reviewer: <decisions>), the 1d carry-overs moved; roadmap evals"`.

---

## Success criteria → their tests or measures

| 1e spec §8 criterion | measured by |
|---|---|
| 1. The harness works end to end: plan to report, the record written, resumption from the manifest | Task 7: the pilot's and the baseline's run directories (`manifest.json`, sessions, `results.json`, `REPORT.md`); `evals/tests/test_runner.py::test_a_run_resumes_from_its_manifest` (Task 2) |
| 1. Every scorer verdict's evidence is re-run and recorded | Task 3: `evals/tests/test_verdicts.py` (`rerun`, `reproduces`), `test_scoring.py` (rechecks, rulings); Task 7: `evals/tests/test_baseline_record.py` (every evidence entry carries `reran`) |
| 1. The harness has its own tests, in the normal suite, with no agents | Tasks 2–4: `evals/tests/*` on canned sessions; `evals/tests/test_packaging.py` (collected by `testpaths`, never imports aicad, not shipped) |
| 2. About 7 held-out tasks with researched, sourced references; the leak check passed and recorded | Task 5: `evals/tests/test_task_suite.py` (7 tasks, sources, the spread, `LEAK-CHECK.md` all `passes`); Task 10 adds the new example's row |
| 2. About 5 modification tasks whose `start/` projects pass and meet their references | Task 6: `evals/tests/test_modification_tasks.py` (gates, keeps), `START-CHECK.md` |
| 2. The dev set is converted | Task 5: `evals/tests/test_task_suite.py` (the 18 dev ids, each with its origin) |
| 3. Every baseline session gated and scored, with every §5 metric | Task 7: `evals/tests/test_baseline_record.py`; check quality filled by Task 11's strict re-gate |
| 3. Scorer agreement ≥ 80% per item on the double-scored sample, else the brief fixed and re-scored | Task 7: `Agreement.passes` in the baseline's `results.json` (Decision 13), asserted by `test_baseline_record.py`; brief rounds as commits |
| 4. The arms run and compared; each improvement's adoption decided by §7's rule and recorded | Task 11: four `adoption.json`, `evals/ADOPTION.md`, `evals/tests/test_arms_record.py` (decisions recomputed with `adopt`; non-shipping features reverted) |
| 5. The trace changes nothing when unset; the full suite passes with it present | Task 1: `tests/test_trace.py` (unset writes nothing; output identical set and unset; failed writes silent), `tests/test_mcp_trace.py`; the full suite at the end of every task |

## Deferred (out of 1e), with reasons

- **The Agent SDK adapter**, headless and CI-able: spec "Out of scope"; the `Adapter` Protocol is its seam.
- **Scheduled or CI eval runs**: need that adapter.
- **Sessions through MCP**: the trace and its parity with the CLI are tested (Task 1), but Claude Code sessions use the CLI as the practice rounds did; MCP sessions come with the SDK adapter.
- **Smarter skill matching** (from the fit helpers used; dropping noise skills): spec "Out of scope"; the baseline's attribution (`skill_read`, `ignored`) is its evidence for later.
- **The flagship rubric** (M12c): spec "Out of scope".
- **Review forms that name project paths** (a measure of `pcb.usb` against `case.wall`): a skill cannot know a project's paths; `{root}` is the only placeholder until skills can name roles.
- **`--strict` for other params** (catalog types, whole numbers, strings) and for combinations of params: one param at a time is the spec's; combinations multiply the rebuilds.
- **Judging renders** (an image as evidence): the harness re-runs only text; a render is the scorer's own look, never its evidence.
- **The 1d carry-overs**: moved to M3a or Later in Task 12.

## Decisions this plan makes where the spec is silent

Each is recorded in the 1e spec by the task named, marked *(1e decision, 2026-10-03, Task N)*:

1. **The trace is written at the front ends, not in the worker** (Task 1): around each CLI handler, in the supervising parent for a build it stopped or saw crash, around each MCP worker call and skill read. Both surfaces hand it the same dict forms, so one call makes one record on either surface, a crash included; the worker never writes.
2. **The record's exact form** (Task 1): the keys of `trace.RECORD_KEYS`; diagnostics as `code`, `level` (the spec's severity), `path` and `allowed`; checks named `"<part path>: <check name>"`; skill reads traced as command `skill` (so attribution can tell a listed skill read from one ignored); usage errors (exit 2) not traced; an MCP record's `exit` is what the CLI exits with for that reply (`trace.exit_code`), 1 for a crash.
3. **The source hash** covers `project.toml` and `parts/*.py` (not nested folders), each as its path and bytes (Task 1).
4. **A failed trace write is silent**, with no stderr line (Task 1): a note would reach an agent as noise on every call.
5. **The harness never imports aicad** (Task 2); it drives a checkout's CLI, so one harness measures any commit, and its own calls are never traced.
6. **Task metadata lives in `task.toml`**, and `reference.md` has a parseable grammar (`### <id>: <title>`, `Source:`, `Signals:`, `## Must not change` with `Measure:`) (Task 2).
7. **Sessions call aicad through a per-session wrapper** that sets `AICAD_TRACE` (Task 2): Claude Code cannot set a subagent's environment.
8. **Arms run from separate checkouts** (Tasks 2, 7, 11): the baseline from B, each single arm from B plus its feature's commit, the combined from B plus all three, so no feature leaks into another arm (a listed skill, a `--help` line).
9. **Which aicad runs what** (Tasks 2, 3, 9): gates with the session's checkout (what the agent had); scorers and evidence re-runs with the repo's checkout at scoring time (blind: the arm's path never reaches a scorer); check quality with a strict-capable checkout, applied to every arm's projects, the baseline's included (re-gated in Task 11, since `--strict` is built after the baseline).
10. **The verdict schema and the evidence kinds** (Task 3): an aicad command (`build`, `measure`, `inspect`, `query`, `test`) with what it printed, or a quote from a project file (a docstring's intake cannot be shown by a command); reproduced when the same tokens appear in a row, numbers within 1e-6 relative.
11. **An item still unreproduced after its recheck needs the controller's ruling** (Task 3), recorded in `rulings.json`; metrics refuse a session with one unresolved.
12. **The second scorer's sample** is `ceil(25%)` of a run's sessions, seeded by the run's name; a recheck judges only the unreproduced items (Task 3).
13. **"At least 80% per item"** (Task 3): every item with at least 3 double-scored pairs, each kind pooled (must-haves and keeps; Check items) and the overall rate, each at least 80%. A task's must-have meets at most 2 pairs in a 6-session sample, so a literal per-item bar would be all-or-nothing on one or two pairs.
14. **Keeps are decided by the harness's measurement** when both measures work (within 0.01mm), the scorer only otherwise (Tasks 2, 3).
15. **Iterations count the first build; regressions are tracked per target** (Task 4).
16. **Attribution's table** is `evals/signals.toml` for Check items plus each reference's `Signals:` lines for must-haves; the outcomes are `none` (a feedback gap), `ignored` and `acted` (Task 4).
17. **The rule's reading** (Task 4): "the must-haves met up by at least 10%" is 10 percentage points of the must-haves met over the must-haves total, pooled over the arm's 12 sessions; the token cost is the mean tokens per session.
18. **"Did worst on"** is the lowest share of must-haves met (pooled over both attempts), not the lowest count, since tasks have different numbers of must-haves (Task 4).
19. **Noise**: Fisher's exact test (two-sided, p < 0.05) for successes; a 90% bootstrap interval for must-have share and tokens (Task 4).
20. **Stacking**: if the combined arm also passes the rule, every winner ships; if not, only the best single winner (Tasks 4, 11).
21. **The seven held-out objects**, their conventions in `evals/tasks/held-out/<id>/conventions.md` (fenced with the tasks, not in `docs/`), and the leak check's record (Task 5).
22. **The five modification tasks and their keeps** (Task 6).
23. **Models and the pilot** (Task 7): practice agents `sonnet` and scorers `opus`, as the practice rounds; one dev session first to prove the procedure.
24. **M3a's bar** is `evals/bars/m3a.json` (Task 7).
25. **Review's machine forms** (Task 8): `[review.<id>]` with `absent`, `checks`, `clean`, `measure` (`{root}` only), `at_least`, `at_most`, `decides`, `look`; a form that holds decides the item only with `decides = true`, since most items need more than a lint's absence.
26. **`aicad review` exits 0 when the build is ok**, whatever the items say (Task 8): it is a report, and a fails item is already a failed check or a warning where it matters.
27. **`--strict`'s perturbations** (Task 9): Length and Angle params of every part, root first; ±10%, an angle's sign flipped, ±1mm or ±1deg at 0; capped at 24 rebuilds by default; never-fails is passing in the original and every perturbed build that built; warnings never fail the run; `check-never-fails` is advisory.
28. **Two `[match]` keys** (Task 10), `assemblies` and `checked`, so the skill lists "for an Assembly, and for any part with `checks()`"; the build passes its check results' paths to matching.
29. **The features never name each other** (Tasks 8–10), so each can be cherry-picked and reverted alone; cross-links are the close-out's, between adopted features (Task 12).
30. **What does not ship is reverted on `1e-evals`** and kept on its arm branch (Task 11).
31. **Success includes the Check items** (Task 4): the gates, every must-have, and every applicable Check item, as the practice rounds' strict "yes" did; the spec's §5 omitted them by a drafting slip and was corrected (2026-10-03, controller). The Check-items-held fraction is still reported on its own.

## Self-review

| Requirement (1e spec) | Task |
|---|---|
| Principles: the harness is test tooling under `evals/`, not packaged, not a command; the trace the one hook | 1, 2 (`test_packaging.py`) |
| Principles: improvements built as features, shipped only by the experiment | 8, 9, 10, 11 |
| Principles: never trust a claim the harness can re-check (gates re-run, evidence re-run, self-scores compared) | 2, 3, 4 |
| Principles: the rule decided before results; honest about noise | 4 (coded before the baseline), 11 |
| §1 task folders: `task.md`, `reference.md`, `start/` | 2 (format), 5, 6 |
| §1 dev set converted; never the headline | 5; 4 (headline over held-out and modification only) |
| §1 held-out: about 7, spanning processes, researched; the leak check | 5 (and 10 for the new example) |
| §1 modification: about 5 of §8.5's kind, with "what must not change" measured before and after | 6; 2 (keeps) |
| §1 the headline, modification counted double | 4 |
| §2 the trace: every field; unset changes nothing; write failures not errors; `"trace": 1` | 1 |
| §3 `plan --set --arm --attempts`, the manifest, resumption | 2 |
| §3 the runner interface; the brief plus the arm's instruction; `start/`; `AICAD_TRACE` per session; collecting project, report, trace, usage | 2 (8, 9, 10 write the arm instructions) |
| §3 the Claude Code adapter (documented procedure); SDK adapter later | 2; Deferred |
| §3 isolation rules | 2 (the brief), Global Constraints |
| §4.1 gates re-run: build (no error, no deprecated), test, STEP export, determinism | 2 |
| §4.2 the evidence-bound scorer: blind, structured verdicts, classes, evidence; re-run; unreproduced → second scorer; partially is no | 3 |
| §4.3 agreement on a random 25% | 3, 7 |
| §5 success, must-haves fraction, Check items fraction, iterations, regression rate, cost, calibration, attribution, check quality | 4 (9 for check quality's source) |
| §5 per run: per arm and task, headline, agreement, noise; the record files | 4 |
| §6 `aicad review` (CLI and MCP; holds, fails, needs-judgement; machine forms; the arm's brief) | 8 |
| §6 `aicad test --strict` (perturb, rebuild, `check-never-fails`, opt-in, capped; the arm's brief) | 9 |
| §6 the `reviewing-a-design` skill (SKILL.md, Check items, resources, example; the six steps; lists for an Assembly and for parts with checks; the arm's brief) | 10 |
| §7.1 the baseline: held-out and modification, 2 attempts | 7 |
| §7.2 the arms on the worst six, 2 attempts, compared with the baseline's same tasks | 4 (`worst_tasks`), 11 |
| §7.3 the adoption rule; the combined arm decides stacking; failures recorded, not merged | 4, 11 |
| §7.4 the M3a bar; the modification set as a smoke subset | 7 (`freeze`); 2 (`plan --set modification`) |
| §8 criteria 1–5 | see "Success criteria" |
| Out of scope: the 1d carry-overs moved and recorded in the main spec's §10 | 12 |
