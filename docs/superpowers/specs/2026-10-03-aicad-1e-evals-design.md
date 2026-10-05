# 1e: evals, and the design-time loop — design

Status: done (2026-10-05, branch `1e-evals`; the main spec's §10, "Milestone 1e: done"). Proposed 2026-10-03: brainstormed with the user, each section approved in turn. The outcome is in "Outcome" at the end: the harness and the baseline are built and recorded, and none of the three improvements of §6 shipped. Milestone 1e of the main spec (`docs/superpowers/specs/2026-09-26-aicad-design.md`, §8.5 and §10's 1e row). It runs after milestone 2 (2a–2d, merged 2026-10-03).

## Why

Every quality signal aicad has had so far came from hand-run practice. Fresh agents model objects from the public surface, a strict scorer grades them against researched conventions, and the misses drive the next revision. That loop works:
- M2 scored 5, then 8, of 12;
- M2d's proof loop went 8, 7, 9 of 10;
- the M2d re-run scored 9 of 12.

The loop is also expensive, inconsistent and blind in places:
- **Expensive and unrepeatable.** Each round is orchestrated by hand, with briefs, scorer briefs and reports assembled per run. Nothing can be re-run as it was, so nothing tells whether a later change regressed earlier competence. The roadmap needs exactly that: "every milestone ships its eval task, in 1e's harness", and M3a's breaking change must not regress the baseline.
- **Scored on tuned tasks.** The practice sets were used to tune the skills, and two of the M2d re-run's passes were copied from `examples/`. A score on them flatters aicad.
- **Blind to the agent's own loop.**
  - Agents scored themselves optimistically: they marked "holds" where the scorer said no (the M2d re-run's flange edge and Gridfinity lip).
  - Their `checks()` sometimes compared a param with itself.
  - Several misses had a signal in the build the agent never acted on.
  - Others had no signal at all: the slat bed's scorer named five feedback gaps (`fitting-parts` never listed, no lint for a joint cut through a turned section, a "screwed" joint with no holes, no interference check against a context part, a noise skill listed).
  - Nothing measured which.

1e builds the measurement and uses it once. It runs a baseline, then tests three improvements to the agents' design-time loop against it, and keeps only what measurably helps.

## Principles

- **The harness is test tooling, not product.** It lives in the repo under `evals/`, like `tools/`. It is not part of the `aicad` package, not an `aicad` command, and not installed with aicad. The one hook inside aicad is the trace (§2). It does nothing unless set, and is documented for developers only.
- **Improvements are product features under test.** `aicad review`, `aicad test --strict` and the `reviewing-a-design` skill are built like any feature. They ship only if the experiment (§7) says they help. What doesn't help is recorded and left on its branch. *(Outcome, 2026-10-05: none helped; all three were reverted on `1e-evals` and are left on their arm branches. See "Outcome".)*
- **Never trust a claim the harness can re-check.** The gates re-run the build. The scorer's evidence is re-run. The agent's self-scores are compared against the scorer's verdicts.
- **Decide the adoption rule before the results.** The rule is in §7 and is not tuned after.
- **Honest about noise.** At about 12 sessions per arm, only big effects are visible. The report says what is inside the noise.

## 1. The task suite

Each task is a folder `evals/tasks/<set>/<id>/` holding:
- `task.md`: the user's words, in a non-maker's voice, as `docs/superpowers/practice/*/TASKS.md` are;
- `reference.md`: the hidden must-haves, each with its source (the form of `practice/bed/PARTS.md`). Never shown to a practice agent;
- for a modification task, `start/`: a project that builds, passes `aicad test` and meets its own reference, plus the change in `task.md`.

Three sets:
- **dev.** The existing practice tasks, with their references converted: the M2 twelve, the M2d five, and the slat bed. Used freely while tuning. Never the headline score.
- **held-out.** About 7 new objects, chosen to span the processes (fdm, cnc, woodwork, an assembly). Each has researched conventions, written the way `docs/superpowers/research/*-conventions.md` are. They are never shown while tuning skills, examples or briefs.
  - **The leak check:** a reviewer confirms that no `examples/` project and no skill example answers any held-out task, so a pass cannot come from copying.
  - **The seven** *(1e decision, 2026-10-03, Task 5)*: `pegboard_holder` (fdm), `pi_case` (fdm, an assembly), `shaft_collar` (cnc), `drawer_pull` (cnc), `step_stool` (woodwork), `planter_box` (woodwork), `spool_holder` (an assembly of printed brackets, a rod and two 608s). Their researched conventions live with them, in `evals/tasks/held-out/<id>/conventions.md`, inside the fence, not in `docs/`. The leak check's record is `evals/tasks/held-out/LEAK-CHECK.md`: a fresh reviewer found every task `passes` (2026-10-04, `examples/` and the skills at a11998a).
- **modification.** About 5 edits of passing projects, of the §8.5 kind:
  - switch every fastener from M3 to M4;
  - make the walls 2.4mm and keep the board fit;
  - add a 40mm fan mount without moving the mounting holes;
  - add a shelf;
  - raise a bed by 50mm.
  
  §8.5 weights these higher: they test parametric stability. Their references add "what must not change", for example the mounting holes' positions, measured before and after.
  - **The five** *(1e decision, 2026-10-03, Task 6)*: `fasteners_m4` (a PETG controller box: every M3 fastener to M4; keeps the board's hole centres and the footprint), `walls_2_4` (a PETG enclosure: 2.4mm walls; keeps the cavity and the board's position and clearance), `fan_mount` (a PETG case: a 40mm fan mount; keeps both hole patterns), `add_shelf` (a pine bookcase: a third housed shelf; keeps the outer size, the back's rebates and the housings), `bed_raise` (a pine single bed on bed bolts: 50mm higher; keeps the footprint, the mattress fit and the slats). Each `start/` is a fresh project written for its task; a fresh scorer checked that every start meets its reference's must-haves not marked `(the change)` (`evals/tasks/modification/START-CHECK.md`, 27 of 27, 2026-10-04).

**The headline** is the success rate on held-out plus modification sessions, with modification counted double. Fresh sessions (Decision 37) count once, as held-out ones do.

*(1e decision, 2026-10-03, Task 2)*
6. **Task metadata lives in `task.toml`** (`id`, `set`, `title`, `main`, `processes`, optional `origin`), beside `task.md` and `reference.md`; the folder's name is the `id` and its parent the `set`. `reference.md` has a parseable grammar, so a miss can be traced to an item: `### <kebab-id>: <title>` headings under `## Must-haves`, each with a `- Source:` bullet (required) and optional `- Signals: <kind> <value>; ...` (`code`, `check`, `skill`, for Task 4's attribution); under `## Must not change` (modification tasks), each with one `- Measure:` bullet (the expression in backticks). Any other section is free text for the scorer. A must-have `x` is scored as `must/x`, a keep `x` as `keep/x`. Only a modification task has a `start/`, and it needs a keep. The format is documented in `evals/README.md`.
14. **Keeps are decided by the harness's measurement** when both measures work: each keep's expression is measured with the task's `start/` (a scratch copy) and on the session's project, and `equal` is true when every number is within 0.01mm and the units match. When either measure fails `equal` is null and the scorer decides (Task 3).

*(1e decision, 2026-10-04, Task 11a)*
37\. **The fresh set.** Parts of Tasks 8 and 10 were shaped by what the baseline's scorers found on the held-out and modification tasks (Decisions 35 and 36), and the arms were to run on the baseline's six worst of those same tasks, so their gains would read optimistic. By the user's choice a fourth set, `fresh` (`evals/tasks/fresh/`), is written first, and the arms are judged on it (§7, Decision 37).
- **The six:** `battery_box` (fdm, PETG; an assembly: box, snap lid and four AA cells), `switch_plate` (fdm, PETG; a US single-toggle wall plate), `arca_plate` (cnc, 6061; an Arca-Swiss camera plate), `vesa_bracket` (cnc, 6061; an assembly: a 100x100 VESA bracket under an 18mm plywood shelf, with the monitor as context), `tool_tote` (woodwork, pine; an open tool carrier) and `sawhorse` (woodwork, pine; a pair from 2x4). None is an M2, M2d or bed object, a held-out or modification object, an `examples/` project or a skill example. Each is written as Task 5's held-out tasks are: the user's words in `task.md`, `conventions.md` researched with web search (every number sourced or `typical`, at least 8 cited sources, a checklist), `reference.md` with 6 to 12 sourced must-haves and the strict scoring. Their authors are fresh agents that have not seen the baseline's sessions or scoring, the friction log from 146 on, or Decisions 35 and 36: the references come from research and the user's words, not from what the baseline's agents got wrong.
- **The fence:** `evals/tasks/fresh/README.md`, the held-out fence drawn again for this set. The controller, the tasks' authors, the leak-check reviewer, the harness and its scorers may read it; the implementers of Tasks 8 to 10 and anyone tuning a skill, an example or a brief may not.
- **The leak check:** as Task 5's, by a fresh reviewer, against `examples/`, every skill's example (the `reviewing-a-design` tray included) and the skills' text, at the combined arm's commit; recorded in `evals/tasks/fresh/LEAK-CHECK.md`. A task that leaks is changed and checked again.
- **In the harness:** `SETS` gains `fresh`; a fresh task loads as a held-out one does (no `start/`, key `fresh/<id>`). The headline counts fresh sessions once, as held-out, and reports them as their own count (`fresh`, beside `held_out` and `modification`); the held-out baseline has none, so its numbers do not change.

## 2. The trace

`AICAD_TRACE=<path>` makes aicad append one JSON line per CLI or MCP call:
- the time;
- the surface (CLI or MCP);
- the command and target;
- the overrides;
- `ok` and the exit code;
- the diagnostics (code, severity, path);
- the checks passed and failed, by name;
- the skills listed;
- a hash of the project's part sources (`parts/*.py` and `project.toml`), so an edit between two calls is visible;
- the duration.

When the variable is unset, nothing is written and nothing changes. A trace write that fails is never an error of the command. The format is versioned (`"trace": 1`).

Every loop metric (§5) is computed from the trace and the scorer's verdicts.

*(1e decision, 2026-10-03, Task 1)*
1. **The trace is written at the front ends, not in the worker.** Around each CLI handler; in the supervising parent for a build it stopped or saw crash (a child it killed never wrote its own record, so a call has exactly one); around each MCP worker call and each skill read. Both surfaces hand the trace the same dict forms, so one call makes the same record on either surface, a crash included. The worker never writes.
2. **The record's form.** The keys of `aicad.trace.RECORD_KEYS`, in order. Diagnostics are `code`, `level` (this section's "severity"), `path` and `allowed` (an `allow()` covered it). Checks are named `"<part path>: <check name>"`. A skill read is traced as command `skill` on either surface (target `""`, `NAME`, `NAME/FILE` or `NAME/example`), so attribution can tell a listed skill that was read from one that was ignored. A usage error (exit 2: a request refused before it runs), `help`, `guide` and `mcp serve` are not traced. An MCP record's `exit` is what the CLI exits with for that reply (`trace.exit_code`), 1 for a crash.
3. **The source hash** covers `project.toml` and `parts/*.py` (not nested folders), each as its root-relative path and its bytes; null without a project root (a skill read, a catalog lookup).
4. **A failed trace write is silent**, with no line on stderr: a note would reach an agent as noise on every call.

## 3. The runner

`evals/` holds a small Python package, run as `uv run python -m evals <command>`:

- **`plan --set <set> --arm <arm> --attempts <n>`** writes a run manifest, `evals/runs/<date>-<arm>/manifest.json`. Each session it lists has a task, an attempt, an arm, a brief and a session directory. The manifest is the record of what was meant to run. A run resumes from it and skips sessions that are already done.
- **The runner interface** prepares each session:
  - the session directory;
  - the brief: today's practice brief plus the arm's instruction (§6);
  - the task, and `start/` for a modification;
  - `AICAD_TRACE` set to the session's trace file.
  
  It hands the session to an adapter, then collects the project, the report, the trace and the usage (tokens, tool uses, wall time).
- **The first adapter is Claude Code.** The controller runs sessions as subagents, as the practice rounds did, on the user's subscription. The adapter is a documented procedure plus the files the harness writes and reads. An Agent SDK adapter, headless and CI-able on an API key, is a later second adapter behind the same interface. It is not built in 1e.
- **Isolation, as the practice rules:**
  - public sources only, never `reference.md`;
  - each session writes only its own directory;
  - the report is returned as text, and the harness saves it;
  - at most 3 sessions at once;
  - no pytest;
  - probes only through `tools/quiet.py`;
  - kill only one's own PIDs.

*(1e decision, 2026-10-03, Task 2)*
5. **The harness never imports aicad.** It drives a checkout's CLI (`--json`) as a subprocess, so one harness measures any commit, and its own calls are never traced (`AICAD_TRACE` is removed from the child's environment). `evals/tests/test_packaging.py` scans every module under `evals/` for an `aicad` import; the sdist excludes `/evals` and the wheel still ships only `src/aicad`; the normal suite collects `evals/tests` (`testpaths`, `pythonpath = ["."]`).
7. **Sessions call aicad through a per-session wrapper**, `sessions/<id>/bin/aicad`, which sets `AICAD_TRACE` to the session's `trace.jsonl` and runs the arm's checkout. Claude Code cannot set a subagent's environment; the brief says to use the wrapper and never `uv run aicad`.
8. **Arms run from separate checkouts.** A run's manifest records its checkout and commit. The baseline runs from a worktree at commit B, each single-feature arm from B plus its feature's commit, the combined arm from B plus all three, so no feature leaks into another arm through a listed skill or a `--help` line (Tasks 7 and 11 make them).
9. **Which aicad runs what.** The gates run with the session's checkout (`manifest.aicad`: what the agent had). Scorers and evidence re-runs use this repository's (`scoring_aicad`), so an arm's path never reaches a scorer. Check quality (Task 9) uses a strict-capable checkout, applied to every arm's projects, the baseline's included.

**Run layout, states and resumption.** A run is `evals/runs/<date>-<arm>/`: `manifest.json`; per session `sessions/<task id>-<attempt>/` with `brief.md`, `task.md`, `bin/aicad`, `project/` and later `report.md`, `usage.json`, `trace.jsonl`, `gates.json`, `verdicts/`, `rulings.json`; at run level `blind/` (gitignored), `results.json`, `REPORT.md`. The manifest (`"manifest": 1`) holds the plan's arguments, the checkout and commit, the commands that run the sessions and the scoring, the adapter, the models, and each session's state. The states are `planned`, `prepared`, `ran`, `gated`, `scored`; each command acts on the sessions in the state before its own, skips those already past it, and saves the manifest after each session, so an interrupted run resumes from the file. `plan` for an existing run with the same arguments returns it; with others it is refused, since the manifest is the record of what was meant to run. A session whose agent itself failed is recorded, not dropped: `collect --failed CAUSE` puts it in the terminal state `failed` with its cause, and no later step acts on it. A save changes one session's entry under a lock after reloading the manifest, so commands run at the same time do not revert each other.

## 4. Grading

1. **Gates, re-run by the harness** on each finished project, never taken from the agent:
   - `aicad build`: no error, no `deprecated`;
   - `aicad test`: passes;
   - `aicad export`: STEP;
   - determinism: `aicad test --determinism`.
2. **The evidence-bound scorer.** A fresh scorer agent gets the reference, the project and the agent's report, blind to the arm. It returns a structured verdict (JSON) for every must-have and every applicable Check item of every listed skill. Each verdict is yes, no or not applicable, with:
   - its class: language, guidance or author;
   - its evidence, as `aicad measure` (or `inspect`/`build`) commands and the results the scorer saw.
   
   The harness re-runs every evidence command. A verdict whose result does not reproduce is marked unreproduced, and the item is rechecked by a second scorer. "Partially" is no, as in every practice round.
3. **Agreement.** A second, independent scorer grades a random 25% of sessions. Agreement is reported per item and overall.

*(1e decision, 2026-10-03, Task 3)*
10. **The verdict schema and the evidence kinds.** A verdict is JSON (`"verdict": 1`) with an item for every `must/<id>`, every `keep/<id>` and every `check/<skill>/<item>` of the skills the final build listed. Every yes or no carries evidence of one of two kinds: an aicad command (`build`, `measure`, `inspect`, `query` or `test`, never `--root`, `--json` or `--out`) with what it printed, or a quote from a project file (a docstring's intake cannot be shown by a command). The harness re-runs each against the session's own project with the repository's aicad, and a piece reproduces when its text appears as the same tokens in a row (a token is a signed number, a word or one other character), whitespace ignored, numbers equal within 1e-6 relative, and only if it measures the project: only exact, allowlisted flags (`--debug`, `--timeout`, `--determinism` for `test`; abbreviations would let argparse run an override), no path or symlink outside it, a `measure`, `inspect` or `query` (and any evidence of a yes) that exits 0, a measure's `saw` that holds a number, and not merely the scorer's own arguments echoed back. Reproduction proves the text was printed, not that it is relevant: the scorer quotes the line that answers the item. An item reproduces when every entry does (an n/a has none). The scorer sees a blind packet (a copy of the project, the report and gates with paths and names made relative or replaced, the reference, the items), never the arm, the run or the session; packets live in `evals/blind/`, outside every run, so even their paths name neither, and a blind id is versioned by the session's gating count.
11. **An item still unreproduced after its recheck needs the controller's ruling.** `score-collect` reports the unreproduced items of the primary verdict; `score-prep --recheck` has a fresh third scorer judge only those; an item that still does not reproduce is ruled on by the controller (`rule`, recorded in `rulings.json`). A session is `scored` only when its primary (and second) verdicts are in and nothing is unresolved, so metrics (Task 4) refuse a session with one unresolved. A keep the harness measured itself (`equal` true or false) needs no recheck or ruling, since its measurement replaces the scorer's verdict.
12. **The second scorer's sample** is `ceil(n / 4)` of the run's sessions that have not failed (`random.Random("second:<run>").sample(sorted(ids), k)`), drawn once at the first `score-prep`, once no session is before `gated`, and stored in the manifest; a sampled session is also scored by a different fresh scorer, blind to the first. Agreement compares the two scorers' raw verdicts.
13. **"At least 80% per item"** means every item with at least 3 double-scored pairs, each kind pooled (must-haves and keeps; Check items), and the overall rate, each at least 80%. A task's must-have meets at most 2 pairs in a sample of about 6 sessions, so a literal per-item bar would be all-or-nothing on one or two pairs. An item's key is `<task>:<id>` for must-haves and keeps (task-specific) and its id for Check items (shared across tasks). A sample with nothing compared does not pass.

Scoring keys on the manifest's state, never on files on disk: only `gated` sessions are prepared or collected, a `failed` session is unsuccessful and never scored, and re-gating a session clears its verdicts, rulings and packets. `gate` also re-reads each session's state from the refreshed manifest before gating it, so a session collected again during a long gate is skipped rather than gated on its old project.

## 5. Metrics

Per session, from the trace, the verdicts and the usage:

- **Success:** the gates pass, every must-have is met, and every applicable Check item of every listed skill holds, as every practice round's strict "yes" required. Also reported: must-haves met (a fraction) and Check items held (a fraction).
- **Iterations:** edit→build cycles: the builds in the trace whose source hash differs from the previous call's.
- **Regression rate (§8.5):** the share of edits after which a check or gate that passed before now fails, across the session.
- **Cost:** tokens, tool uses and wall time.
- **Self-score calibration:** for each Check item the agent marked "holds", whether the scorer agreed. Reported as the agent's precision.
- **Signal attribution:** for each scorer miss:
  - whether any diagnostic, failed check or listed skill in the trace pointed at it;
  - if so, whether the agent saw it and acted;
  - if not, which feedback gap it reveals.
  
  This separates "aicad didn't say" from "aicad said and was ignored".
- **Check quality:** the harness runs `aicad test --strict` (§6) on every finished project, in every arm, and records the share of the agent's checks that never fail. So it is measured even where the agent never saw `--strict`.

Per run: these metrics, per arm and per task; the headline; agreement; and a plain statement of which differences are inside the noise.

Each run's record is in `evals/runs/<date>-<arm>/`:
- `manifest.json`;
- per session: the project, report, trace, verdicts and gate results;
- `results.json`;
- `REPORT.md`.

*(1e decision, 2026-10-03, Task 4)*
15. **Iterations count the first build; regressions are tracked per target.** An iteration is a call with a source hash that differs from the previous hashed call's, so the first write-to-build cycle counts and an edit back to an earlier source counts again. For regressions each target keeps its last call (source hash, ok, the set of passing checks); a call on a target that has one, whose hash differs from that call's, is an edit observed on that target, and it regressed when the target was ok and no longer is, or a check that passed now fails. So after one edit a `build` of a part and a `test .` each count (the denominator is edit observations per target), and a new target seen first after an edit does not use the edit up. The rate is regressions over edits, null with no edit. (First coded with one global previous hash, which counted only the first call after an edit and lost the later calls' regressions; corrected in fix round 1.)
16. **Attribution's table.** For each final item that is no: a Check item `check/S/I` is pointed at by its skill `S` being listed in a build and by its entry for `S/I` in `evals/signals.toml` (diagnostic codes, check-name prefixes, any unallowed warning); a must-have by its reference's `Signals:` line; a keep by nothing (the harness measures it). The outcome is `none` (nothing in the trace pointed at it: a feedback gap, with the scorer's `gap`), `acted` (an edit came after the first pointing call, and no code, check or warning signal still points in the final stateful call) or `ignored`. A skill signal alone never counts as still pointing: once the skill was listed, an edit afterwards is an act. `skill_read` says whether a `skill` call read the skill (or one of its resources or its example).
31. **Success includes the Check items:** the gates pass, every must-have and keep is met, and every applicable (not n/a) Check item holds, as every practice round's strict "yes" required; the first draft of this section left the Check items out by a slip, and it was corrected. The fraction of Check items held is still reported on its own. **Only the manifest's state decides what is read.** A `failed` session is an unsuccessful session in every figure and the headline, meeting none of its task's must-haves and keeps, with its cost from its `usage.json` (a session with no recorded usage, tokens null or zero, is left out of the token means, counted, and flagged, so a crash cannot make an arm look cheap), and no verdict, gate, trace or report of it is read (a `collect --force` can leave stale ones); a session not yet `scored` is listed and left out of every figure.

*(1e decision, 2026-10-04, Task 9)*
38\. **Check quality, measured (Decision 9's strict part).** *(Numbered 9 when written, a second Decision 9; renumbered 38 at the close-out.)* `evals.gates.strict_measure` runs `aicad test <project> --strict --strict-rebuilds 24 --json --timeout 600` with the manifest's `strict_aicad` (a strict-capable checkout, never the session's own, so the baseline's projects are measured too) and sums over the part entries: `checks` (the checks that passed in the build under test), `tested` (never-fails or fails-sometimes), `never_fail` and `rebuilds`; the share is `never_fail` over `tested` (`metrics`). A call with no test reply (a checkout without `--strict` refuses the flag) counts nothing and says why in `note`. The CLI's `--timeout` bounds each build and is restarted per rebuild, so the whole call's backstop is scaled to the work, (24 + 1) × 600s × the part files, instead of the harness's default 1800s, which a large project's rebuilds exceed (a killed run reported zeros) *(fix round 1)*. `gate` fills `gates.json`'s `strict` when the manifest has `strict_aicad`, null otherwise; `gate --strict-aicad DIR` stores `["uv", "run", "--project", DIR, "aicad"]` in the manifest, and `gate --strict-only` fills `strict` alone for sessions already gated (scored ones too), leaving every other gate, the state and the verdicts as they were, since check quality decides no gate and no verdict. *(Close-out, 2026-10-05: `--strict` is reverted on `1e-evals`, so the strict-capable checkout is an arm worktree that has it, `.worktrees/1e-arm-strict` or `.worktrees/1e-arm-combined`; a measurement with a `note` carries `failed` in `check_quality` and is pooled apart, never read as no checks; `gate --strict-aicad` saves the command by reloading the manifest under the lock.)*

## 6. Three improvements to the design-time loop

> **Not shipped** *(1e decision, 2026-10-05, Task 11)*. None of the three passed the adoption rule (§7.3), alone or combined (`evals/ADOPTION.md`). Their product commits, `aicad review` 0f10bc5 (Task 8), `aicad test --strict` 5d29f89 (Task 9) and the `reviewing-a-design` skill d2fe63f (Task 10), are reverted on `1e-evals` by a1ed462, 0be7b14 and 11bf963, and live on only in the arm branches `1e-arm-review`, `1e-arm-strict`, `1e-arm-reviewer` and `1e-arm-combined`. This section and Decisions 25 to 29, 35 and 36 describe what was built and measured, not the product.

Each is built, with its own tests, before its arm runs.

- **`aicad review <target>`**, a CLI command plus an MCP tool. It builds the target, then reports every Check item of every listed skill as one of:
  - **holds**, with the evidence: a passing `check()` by name, a lint that is absent, a measure result;
  - **fails**, with the evidence against;
  - **needs-judgement**, with what to look at: which render, which measure to run.
  
  An item may carry an optional machine form in the skill's `aicad.toml`, such as a lint whose absence is the evidence or a measure expression. An item without one is needs-judgement, so coverage grows item by item. The arm's brief tells the agent to run it before finishing and to answer every fails and needs-judgement item.
- **`aicad test --strict`.** For each `check()`, it perturbs the params the check reads (±10%, or a sign flip where that makes sense), rebuilds, and warns `check-never-fails` when a check passes under every perturbation. It is opt-in and capped (a maximum number of rebuilds), because it costs a rebuild per perturbation. The arm's brief tells the agent to run it and to fix or justify each warning.
- **The `reviewing-a-design` skill**, a competency like the others: SKILL.md, Check items, resources and an example. Its steps:
  1. re-read the intake;
  2. render the views a stranger would need;
  3. measure each size the user gave;
  4. for each Check item, find the evidence or say what is missing;
  5. try to break each check;
  6. list the objections, then answer or fix each one.
  
  An agent uses it to review its own work, or hands it to a sub-agent. It lists for an `Assembly`, and for any part with `checks()`. The arm's brief tells the agent to apply it before finishing.

*(1e decision, 2026-10-04, Task 8)*
25. **Review's machine forms.** *(Not shipped: reverted by a1ed462; `evals/ADOPTION.md`.)* A Check item's form is a `[review.<id>]` table in its skill's `aicad.toml`, with the keys `absent` (diagnostic codes whose absence is evidence), `checks` (check-name prefixes: the name, or the name followed by a space or `(`), `clean` (the build is ok, every check passes, no warning unallowed), `measure` (`{root}` its only placeholder) with `at_least` and `at_most` (a number and `mm`, `deg` or `g`), `decides` and `look`. A form that holds decides its item only with `decides = true`, since most items need more than a lint's absence; otherwise the item needs judgement, with the evidence found and the form's `look`. The readers ignore an unknown key or a table for an id the skill does not have, and the strict check refuses both, as for `[match]`. The package's first forms cover sixteen items (the plan's table); every other item needs judgement, so coverage grows item by item.
26. *(Not shipped: reverted by a1ed462; `evals/ADOPTION.md`.)* **`aicad review` exits 0 when the build is ok**, whatever the items say: it is a report, and a fails item is already a failed check or a warning where it matters. It exits 1 when the build is not ok or the action errs, as the other building commands do.

35\. **From the baseline: webs, unloaded parts and the scorers' pointers.** *(Not shipped: reverted by a1ed462 (with `aicad review`); `evals/ADOPTION.md`.)* The baseline's recurring misses (friction 146 to 157) were found by measuring, and the lints the forms lean on miss them: `thin_walls` compares flat faces only and tests one point at the centre of their overlap, so the wall round a hole, an insert or a boss, and a web behind a holed face, are never seen. `aicad review` carries the fix, so only the review arm has it; `build`'s lints are unchanged and the frozen window holds.
- **`webs`** (a bound, `webs = "2mm"`): the thinnest material between two faces of each made part (process not `none`, not a `Tool`) that share no edge or vertex, where the segment between their nearest points lies inside the solid at its quarter points and midpoint, found through a box prefilter and `BRepExtrema_DistShapeShape` (`aicad.kernel.lint.webs`, which the build never calls). Under the project's `min_wall` the item fails; under the bound it needs judgement, each web named by its faces' tags and its point, since a screw, insert or clamp load through it needs the bound; with none, the thinnest web is the evidence. Two choices made while building it: a segment must run within 10deg of one face's normal, so the two faces of a rounded edge (a corner seen across a fillet, both at 45deg) are no web; and when the nearest points lie on the faces' edges (parallel faces), the mean of the solutions is tried too, so the web between two parallel holes is seen; only when every solution is the same segment moved, since solutions spread round an axis (a blind hole's floor rim against a boss's root) have their mean on the axis, on no nearest segment (fix round 1). Each pair of faces is listed once, at its thinnest; a face whose name other faces share carries its `aicad query` number; the webs under `min_wall` come first, then those under the bound, at most 10 and a count of the rest (fix round 1). A pair that meets (a breakout) is adjacent geometry, out of scope. Webs are searched to twice the bound, so a web over it is still found as the thinnest. `designing-for-fdm/walls`, `housing-electronics/walls` and `machining-parts/walls` carry `webs = "2mm"`.
- **`unloaded`** (`unloaded = true`): every placed part (kind `part`, not the root, not a `Tool`) none of whose ports states a load is listed, and the item needs judgement. `designing-an-object/loads` and `mounting-and-bracing/load-stated` carry it.
- **Pointers from the scorers' method**: the `look` of `walls` (all three skills: measure each hole's, insert's and boss's wall), `designing-for-fdm/corners`, `fitting-parts/from-mating-part`, `fitting-parts/sliding-fit`, `designing-for-fdm/standard`, `designing-an-object/loads` and `designing-an-object/explained`, where a table's own pointer is kept after it.

*(1e decision, 2026-10-04, Task 9)*
27. **`--strict`'s perturbations and its judgement.** *(Not shipped: reverted by 0be7b14; `evals/ADOPTION.md`.)* Every Length and Angle param of every part in the build's tree, a pattern's instances sharing one key; each at `v·0.9` then `v·1.1`, an Angle also at `-v`, a param at 0 at `+1` and `-1` of its unit, each param's values together; one override per rebuild, at most 24 rebuilds per part file by default (`--strict-rebuilds N`). A rebuild with an unallowed error judges nothing, and a build under test with one (geometry or not) is not rebuilt. The choices, the judgement's as ruled after the first review (fix round 1):
- **The order spreads the cap across the parts.** The params are interleaved round-robin across the parts that have any, in tree order (root first, then depth-first): each part's first param, then each part's second, and so on. The plan's root-first order spent the cap on the root's params: on a real 50-param assembly at the default 24 it never reached the lid's `gap`, so the lid's `gap()` check was falsely warned "cannot fail as written".
- **The judgement is by coverage.** Only a check that passed in the build under test is judged. Its scope is the part at its `path` and every part under it. It is `fails-sometimes` when it failed in any rebuild that built, whatever the coverage. Otherwise it is `never-fails` (a `check-never-fails` warning: advisory, never a failed run, and `allow()` refuses it) only when every part in its scope that has a perturbable param had at least one of its params moved in a rebuild that built and held the check, at least one such rebuild; else `untested`, its entry's `uncovered` naming the parts in scope not covered and its `reason` saying why. A check whose scope has no perturbable param (a param-less part, whatever its parent's params do) is `untested` with the reason `no param in its scope`, never never-fails: it needs at least one param in scope moved *(ruling 7)*. This replaces the plan's rule (never-fails when it passed in every rebuild that held it, whichever params moved) and the first build's refinement (untested when the measured value never changed while some param was not rebuilt).
- **`constant` needs a measured value and every param in scope moved.** True only when every perturbable param in the check's scope (for a check that names params, every param it names: ruling 8) moved in a rebuild that built and held it, and the check has a `measured` value in the original build and in every such rebuild, and that value never changed *(ruling 6)*: under `--strict-rebuilds 2` the plate is covered by `width` alone, and `depth under 100mm`, whose value is the unmoved `depth`, is plain never-fails with the margin message, not "it reads no param". A check with no `measured` value is never constant: the plan's rule called the plate's `width equals itself` (no measured value, so "none" equal to "none") constant, and a never-fails check without one gets the margin message, never "it reads no param".
- **The kit's guards are not judged.** A check named `min_wall` or `no_interference` (equal, or followed by a space or a `(`, as `aicad review` matches names) is counted in `not_judged` and never warned: a 2mm wall over a 1.2mm floor at ±10%, or two parts well apart, is no defect. Hand-written `check()`s and `gap()`s are judged.
- **A part that built with no check gets a `strict` entry too** (no rebuilds, `checks` empty), so the text can say `strict: no checks`; a part whose build failed gets none. A part with checks of which none passed is not rebuilt (nothing would be judged), and says `strict: no passing checks`; one whose passing checks are all the kit's guards says `strict: no checks to judge (not judged: <n> kit guards)`.
- **A check is judged on the params its own call names** *(ruling 8, fix round 2)*. On a real 50-param assembly at the default cap of 24, "the board's drilled holes pass an M4 screw" was warned although `pcb.hole_d`, the param it reads, was never perturbed: part coverage was met through `pcb.width`. So each judged check's call is read with `ast` at its `source` line (the `check(...)`/`gap(...)` call, or the yielded call); every attribute chain rooted at `self` in its arguments is joined to the check's owner path (`controller_box.base` + `self.wall` → `controller_box.base.wall`; `controller_box` + `self.pcb.hole_d` → `controller_box.pcb.hole_d`), indices stripped, and kept when a perturbable param. A source that cannot be read or parsed, or no call found, names nothing; so does a line that more than one `check(...)`/`gap(...)` call spans, since one line holding two checks cannot say which names are whose, and taking the wrong one's could give a false never-fails *(fix round 3)*. **Order:** the named params go first, round-robin over the judged checks in check order, each check's in the order they appear, each param once; then the rest in the round-robin-over-parts order (`perturbations(tree, first=...)`). **Judgement:** `fails-sometimes` first, whatever the coverage; a check naming a perturbable param is `never-fails` only when every param it names moved in a rebuild that built and held it, else `untested`, its reason telling "never tried" from "tried, but no rebuild that built held it": `no rebuild that built held it: <keys>` for named params perturbed only in rebuilds that did not build or did not hold the check, `not perturbed: <keys>` for those the cap never reached, both in that order joined by `; ` *(fix round 3)*; a check naming none falls back to the scope rule (rulings 1 and 7); `constant` needs its measured value unchanged and every named param moved (naming none, every param in its scope).
- **The plan's `perturbations` sketch rebinds `out` in its nested function** (`out += ...`, an `UnboundLocalError`); the interleaved order replaced it.

*(1e decision, 2026-10-04, Task 10)*
28. *(Not shipped: reverted by 11bf963; `evals/ADOPTION.md`.)* **Two `[match]` keys, `assemblies` and `checked`**, so `reviewing-a-design` lists for an Assembly and for any build with `checks()`. `assemblies` matches a tree with a node of kind `"assembly"` (why: `assembly <path>`); `checked` a build that declared at least one check, a `CheckResult` of any status, the `checks` failure of a raising `checks()` included (why: `checks() in <path>`). Each gives one reason, the first in tree order. The build passes its check results' paths to matching (`matching(tree, codes, checked)`, `pointers(...)` likewise; `_with_guides` and `BuildResult.to_dict()` pass `[c.path for c in checks]`), so a result made by hand matches its own checks too. A failed build has no check results, so only `assemblies` can match its recorded tree. Two choices made while building it: the checked paths are put in tree order, and a path the tree lacks (a hand-made result's) comes after them; the index reads `an assembly` and `a part with checks()`.
29. **The features never name each other.** *(Not shipped: reverted by 11bf963, 0be7b14 and a1ed462; `evals/ADOPTION.md`.)* The skill, its resources, its example and its tests name neither `aicad review` nor `--strict`, and the skill has no `[review.<id>]` forms; a test reads every file of the skill for them. Step 5 breaks checks by hand: `aicad build FILE -o key=value`. Two files outside the skill: `.claude-plugin/plugin.json` changes with it (the plugin's test asks its description to name every skill folder: nine), and Task 8's `tests/test_review_cli.py` does not. That test (Task 8's own, fixed in Task 8's commit, fix round 1) reads the skills the bracket's build lists and their Check items, so its counts hold whether or not this skill lists; its holds and fails are the forms Task 8 defines. So Task 10's product commit, squashed with its fixups, cherry-picks onto B without a conflict (checked in a throwaway worktree), and Task 8 reverts on `1e-evals` without touching Task 10's files. *(fix round 1)*

36\. **From the baseline: the scorers' lenses in the skill.** *(Not shipped: reverted by 11bf963 (with the skill); `evals/ADOPTION.md`.)* The baseline's misses were found by scorers who measured and walked the object, not by reading the model, so the skill teaches five generic lenses inside its six Check items and Steps (the ids unchanged, no new item): walk the object's life (`objections`, step 6: made, put together and installed, used, taken apart; a reach or a removal shown on the model); follow every fastener end to end (`evidence`, steps 4 and 6: the head's seat, the clearance, the thread or insert, the length, the far end); measure, do not read (`sizes`, `evidence`: walls between features, not from `min_wall()`; a check comparing params with params is no evidence); the options' alternative one the user's words leave open (`intake`); and a bought part's facts from a named datasheet or catalog (`intake`, `evidence`). `resources/decisions.md` has a "Lenses" section, one generic example each; `resources/numbers.md` marks each number typical. No object, size or task of the held-out or modification sets is used. The example is a printed desk tray with a lift-out divider; its docstring ends with the six items done, with commands and results, and its tests override each check's param and see it fail. One of them shows why the skill pairs `gap()` with `no_interference`: with the divider 1mm too long, its end gaps read 0.2mm (a distance, blind to which side it is on) and pass, while `no_interference` fails.

## 7. The experiment and the adoption rule

1. **Baseline:** every held-out and modification task, 2 attempts each (about 24 sessions), with today's aicad and brief.
2. **Arms:** review, strict, the reviewer skill, and all three together. Each runs on the 6 tasks the baseline did worst on (fewest must-haves met across both attempts; ties go to modification tasks, then to the lower success count), 2 attempts each (about 12 sessions per arm). An arm's comparison is against the baseline's sessions on the same 6 tasks.
3. **The adoption rule**, fixed now. An improvement ships if both hold, on its tasks:
   - it raises successes by at least 2 of 12 sessions, or raises the must-haves met by at least 10% with no drop in successes; and
   - it raises the token cost by no more than 50%.
   
   The combined arm decides whether the winners stack. An improvement that fails the rule is recorded with its numbers and is not merged.
4. **The regression bar for M3a.** The baseline's tasks and scores are frozen as the bar that M3a's breaking change (removing the deprecated spellings) must not regress. The modification tasks are a cheaper smoke subset, runnable on their own.

*(1e decision, 2026-10-03, Task 4)*
17. **The rule's reading.** "The must-haves met up by at least 10%" is 10 percentage points of the must-haves met over the must-haves total (musts and keeps), pooled over the arm's sessions and compared with the baseline's pooled over its sessions on the same tasks; "the token cost" is the mean tokens per session. Both thresholds are compared exactly, in rational arithmetic and with a hair of tolerance on the token ratio, so that exactly 10 points and exactly x1.5 ship (floating point alone would call 70 of 100 against 60 of 100 a miss). The rule is `evals.report.adopt`, coded before any result.
18. **"Did worst on"** is the lowest share of must-haves met (pooled over both attempts; a failed session meets none), not the lowest count, since tasks have different numbers of must-haves; ties go to modification tasks, then to fewer successes, then to the key. Only held-out and modification tasks are candidates, and, once the fresh set exists (Decision 37), fresh ones too: `report.worst_tasks` takes the headline's sets (`HEADLINE_SETS`), never dev tasks *(corrected at the close-out to match the code; the arms ran on the fresh set, not on `worst`, so no decision used it)*.
19. **Noise.** Fisher's exact test (two-sided, inside the noise at p >= 0.05) for successes; a 90% bootstrap interval (2000 resamples of sessions, seeded `<arm run>:<baseline run>:<metric>`) for the difference in the per-session must-have share and in tokens, inside the noise when it holds 0. `REPORT.md` says for each difference which side it is on, and notes when the arm and the baseline have different session counts on the same tasks (successes compare as counts).
20. **Stacking, and agreement before arms.** The winners are the singles that ship; if the combined arm also ships against the baseline, all of them do; otherwise only the winner with the most successes, then the higher must-have share, then the lower token ratio. The others are recorded as not stacking. The agreement bar of §8.3 is enforced in code: `worst` and `freeze` refuse unless the baseline's agreement passed (a run with nothing double-scored does not) and every baseline session is scored or failed, and `report --against` flags a baseline whose agreement failed (or that is not fully scored) at the top of the report, in `adoption.json` and on stderr, and makes the adoption provisional: `ships` is false, with the rule's own result kept as `computed_ships`. `worst` also refuses a run that is not the baseline.

32. **When a failed session may be run again** (fixed before any arm, the same for every arm). Only for an infrastructure cause: an API or service error, a harness or dispatcher error, or a crash before the session's first aicad call (its trace is empty). A crash or hang that aicad caused (a native crash, a stuck build) stays a failure. A session is run again at most once. `retry` refuses any cause when its trace holds an aicad failure (`kernel-crash`, `kernel-timeout`, `worker-exit` as an `error` or a diagnostic code), and `no-aicad-call` needs an existing, empty `trace.jsonl` (`prepare` makes one); a hang in which aicad wrote no record is invisible to this, and must not be labelled an API error. A re-run (`retry --cause api-error|harness-error|no-aicad-call --reason TEXT`) keeps the first attempt: its files move to `sessions/<id>/attempts/<n>/` and the manifest's `history` records the kind, the cause, the reason and the aicad calls in the trace; `collect --force` likewise keeps the report and usage it replaces. Every kept attempt is listed in `REPORT.md`.

*(1e decision, 2026-10-04, Task 7)*
23. **The pilot.** One dev session (`m2-wall_hook`, arm `pilot`) ran the whole procedure before the baseline: wrapper, trace, collection, packets, evidence re-run, metrics, report. Agreement 37 of 38; its one miss (`wall-fixing`) was guidance, not harness.
24. **The baseline is at commit B, `d66acb3`.** Run `2026-10-04-baseline`, from the worktree `.worktrees/1e-baseline` at B: 24 sessions (held-out and modification, 2 attempts each), all gated and scored. Later commits of Task 7 change only records, the scorer brief and the harness, never the product.
33. **Brief rounds re-score every session.** A round's brief change is its own commit, and `rescore --all` sets every scored session's verdicts aside under `scoring-rounds/<r>/`, so the headline is scored under one brief, not only the sample. Round 1 (`6b1ea6e`): follow each fastener and hole end to end, follow the object through its life, judge applicability by an item's own words. Round 2 (`896e63f`): measure walls between features, an item applies to the kind it names, the reference governs where it speaks. Round 3 (`359060f`): n/a, not yes, where an item's subject is absent; "as working-to-a-standard says" brings sourced values in; a pocket round a mating part is an opening; `loads` lists every carried piece.
34. **The baseline's agreement is accepted as it stands, by the user's decision.** After the three rounds the plan allows, agreement is 240 of 248 (96.8%), must-haves 57 of 59, Check items 183 of 189, short of 80% only on `layers` (2 of 3), `standard` (2 of 3) and `from-mating-part` (2 of 4). Those splits are about how thoroughly a scorer looked, not wording the brief could fix. The goal of 1e is the improvement signal, the failures that recur across sessions, which the run gives. `accept-agreement` records the acceptance and the reason (`agreement-accepted.json`). `worst` and `freeze` then go on, the report says ACCEPTED, and the bar records it. A re-score that changes the failing items voids it. Headline 12.5% (modification counted twice, §1): held-out 0 of 14 sessions, modification 2 of 9. Single verdicts move between brief rounds (24% to 12.5%), so arms are scored under this frozen brief (round 3) and judged on recurring items, not on one verdict.

*(1e decision, 2026-10-04, Task 11a)*
37\. **The arms run on the fresh set, against a fresh baseline.** This replaces §7.2's six worst tasks for the arms (§1, Decision 37). A **fresh baseline** runs at B (`plan --set fresh --attempts 2 --arm baseline`, from `.worktrees/1e-baseline`: 12 sessions), and each arm runs `plan --set fresh --attempts 2` from its own worktree; the four arms and the fresh baseline interleave, one session of each in turn, at most 3 at once: 60 sessions. The fresh baseline is scored with the same frozen brief (round 3) and sample rate; its agreement is reported, and below 80% is reported, not re-scored. Every arm's `report --against` is against the fresh baseline, and the adoption rule (Decision 17) and stacking (Decision 20) compare each arm with it on the six fresh tasks. `m3a` stays M3a's bar: the held-out and modification baseline (Decision 24) and its scores, unchanged. `evals/tests/test_arms_record.py` finds the fresh baseline as the baseline-arm run on the fresh set, checks each arm's 12 sessions are on the fresh set's six tasks, and recomputes each `adoption.json` against it.

*(1e decision, 2026-10-05, after Task 11)*
39\. **The web arm: a condition, measured once, with a known limit on blindness.** After the five runs were scored, a sixth, `2026-10-05-web` (harness commit 9d3c1d4, arm `web`), ran the fresh set from the baseline's checkout at B with one more source in the brief: WebSearch and WebFetch for standards, datasheets and conventions, each value's page cited beside it (`evals/briefs/arms/web.md`, at the base brief's `{{web}}` placeholder, which is empty for every other arm, so their briefs are unchanged). It changes nothing in aicad, so it is a condition, not a feature: its `adoption.json` is computed by the same rule against the fresh baseline for the record (successes 0 to 0, must-haves 35 to 36 of 100, tokens x1.13, inside the noise), and nothing ships or reverts. **Known limitation:** the brief's citations put URLs in the project and report, so a scorer can tell a web-arm project from a no-web one; its scoring is blind to the run and the session but not to the condition. No code change: `evals/findings/2026-10-05/FINDINGS.md` carries the caveat, and a later web condition that needs blind scoring would have to keep the citations out of what the scorer sees.

## 8. Success criteria

1. **The harness works end to end.**
   - A run goes from plan through sessions, gates, scoring and metrics to its report, writes its record, and resumes from its manifest.
   - Every scorer verdict's evidence is re-run and recorded.
   - The harness has its own tests, which run in the normal suite with no agents: graders, metrics and trace parsing on canned sessions.
2. **The task sets exist.**
   - About 7 held-out tasks with researched, sourced references; the leak check is passed and recorded.
   - About 5 modification tasks whose `start/` projects pass and meet their references.
   - The dev set is converted.
3. **The baseline is recorded.**
   - Every baseline session is gated and scored, with every metric of §5.
   - Scorer agreement is at least 80% per item on the double-scored sample. If it is lower, the scorer brief is fixed and the sample re-scored before any arm runs.
4. **The arms are run and compared,** and each improvement's adoption is decided by §7's rule and recorded.
5. **The trace hook** changes nothing when unset. The full suite passes with it present.

The bar is on the harness and the experiment, not on today's agents' score. The baseline is a measurement.

## Out of scope

- The Agent SDK adapter: a second adapter later, behind the same interface.
- Scheduled or CI eval runs, which need that adapter.
- Smarter skill matching (listing skills from the fit helpers used; dropping noise skills). The bed run found it; friction 133 and 137 defer it. The baseline's signal attribution will show whether it matters.
- The flagship rubric (M12c).
- **The milestone 1d carry-overs filed "into 1e"** (cache globals, `-0.0` keys, the `fits` contact rule, determinism face order, curved walls, `Bound`, `out` resolution, override paths). They are not evals, and move to M3a or Later, recorded in the main spec's §10. *(Done at the close-out: §10's "Milestone 1d carry-overs, moved at the 1e close-out" gives each its home.)*

## Outcome (2026-10-05)

*(1e decision, 2026-10-05, Task 11 and the close-out)*

**The arms did not ship.** Each of `review`, `strict`, `reviewer` and `combined` ran 12 sessions on the fresh set and was judged against the fresh baseline `2026-10-05-baseline` by §7.3's rule (`evals/ADOPTION.md`): successes 0 to 0 for every arm; must-haves met 35% to 31% (review), 30% (strict), 31% (reviewer), 31% (combined); tokens x1.07, x1.10, x1.24, x1.32. None ships, so nothing stacks. The three product commits are reverted on `1e-evals`: 11bf963 reverts d2fe63f (the skill), 0be7b14 reverts 5d29f89 (`--strict`), a1ed462 reverts 0f10bc5 (`aicad review`). Their harness commits stay, since the record depends on them. `evals/arms-1e.json` pins the five runs, and `evals/tests/test_arms_record.py` reads only those and checks that no reverted feature is in the checkout.

**What the runs found** is in `evals/findings/2026-10-05/FINDINGS.md`: 30 opportunities, grouped as cross-task lints and tools, skill text and structure, and object knowledge. Its main finding: half the must-haves were met in no session, and the misses are missing knowledge about the object, not bad geometry, so reviewing harder did not help. The web arm (Decision 39) moved must-haves met from 35 to 36 of 100: search alone does not supply the conventions.

**Each success criterion of §8, and its evidence:**
1. *The harness works end to end*: met. The pilot `2026-10-04-pilot`, the baseline `2026-10-04-baseline` and the six `2026-10-05-*` runs each went from plan to report and resumed from their manifests. `evals/tests/` (canned sessions, no agents) runs in the normal suite; every verdict's evidence carries `reran`.
2. *The task sets exist*: met. 7 held-out tasks and 5 modification tasks, each with a passing leak check or start check, the dev set converted, and the 6 fresh tasks of Decision 37 with their own leak check (`evals/tests/test_task_suite.py`, `test_modification_tasks.py`).
3. *The baseline is recorded*: met, with agreement accepted by the user. `2026-10-04-baseline` is 24 sessions, all scored, with every §5 metric, frozen as M3a's bar `evals/bars/m3a.json`. Headline 12.5%. Agreement was 240 of 248 (96.8%) after three brief rounds, short of 80% on three items (`layers`, `standard`, `from-mating-part`), and accepted as it stands (Decision 34). The fresh baseline's agreement fell short on one item, `checks-pass` (2 of 3), and was likewise accepted (2026-10-05).
4. *The arms are run and compared*: met. Above, and `evals/ADOPTION.md`.
5. *The trace hook changes nothing when unset*: met (`tests/test_trace.py`, `tests/test_mcp_trace.py`).

**Next** (the user's plan, 2026-10-05; split on 2026-10-05 into M2e, spec cards, `docs/superpowers/specs/2026-10-05-aicad-m2e-spec-cards-design.md`, and M2f, the lints and skill changes): **the findings' next round.** First spec cards, with sourced values and measurable rules and a `follows()` declaration that the build checks. Then the cross-task lints and skill changes of FINDINGS' "Suggested next round", measured on a new fresh set against a fresh baseline in this harness. It needs a design pass first (brainstorm, then spec). The friction items 146 to 157 that 1e had deferred to its own decision now point there or to Later.
