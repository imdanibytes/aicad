# Evals

Test tooling for aicad's own development. Nothing here is part of the product or the installed package, and none of it is for users.

## The harness

The harness runs agent sessions on design tasks, re-checks what they made, scores it and measures how their design loop went (1e spec, `docs/superpowers/specs/2026-10-03-aicad-1e-evals-design.md`). It runs from the repository root:

```
uv run python -m evals plan|prepare|collect|retry|gate|status|score-prep|score-collect|rule|rescore|accept-agreement|metrics|report|worst|freeze ...
```

What it is: Python under `evals/`, tested by `evals/tests/` in the normal suite (`uv run pytest -q`), with canned sessions only; a test never starts an agent. What it is not: part of aicad. The wheel ships only `src/aicad`, the sdist excludes `/evals`, there is no `aicad` command for it, and **no module under `evals/` imports `aicad`** (`evals/tests/test_packaging.py` scans for it). It drives a checkout's CLI as a subprocess (`evals.aicad.Aicad`), so one harness can measure any commit, and its own calls are never traced: `Aicad` removes `AICAD_TRACE` from the child's environment.

### A task folder

`evals/tasks/<set>/<id>/`, with `<set>` one of `dev`, `held-out`, `modification`, `fresh`, `m2e`:

**The sets.** `dev` is open, the place to tune against. `held-out` and `modification` are fenced (`held-out/README.md`) and are what the baseline and M3a's bar measure. `fresh` (Decision 37) is six more fenced tasks (`fresh/README.md`, its own `LEAK-CHECK.md`), written after Tasks 8 to 10 were shaped by the baseline's findings, so their arms are judged on tasks nobody tuned against: Task 11 runs a fresh baseline at B and each arm with `plan --set fresh --attempts 2`, and the adoption rule compares each arm with that fresh baseline (`m3a` stays the held-out bar). A fresh task loads as a held-out one does: no `start/`, key `fresh/<id>`. `m2e` (M2e Task 11) is six more fenced tasks (`m2e/README.md`, its own `LEAK-CHECK.md`), written after the fresh set had shaped the findings that M2e's standards cards answer, so the cards are judged on tasks no card author has seen; an m2e task loads as a held-out one does (key `m2e/<id>`), and at least four of the six name the cards that apply in `task.toml`.

| File | What it is |
|---|---|
| `task.md` | The user's words, shown to the agent. |
| `reference.md` | The hidden must-haves (grammar below). Never shown to an agent. |
| `task.toml` | Metadata (below). |
| `start/` | A modification task only: the user's project (`project.toml`, the main part file, `.gitignore`). It builds, passes `aicad test` and meets its own reference. No other task has a `start/`. |

```toml
id = "plate_wider"            # [a-z0-9_]+(-[a-z0-9_]+)*, the folder's name
set = "modification"          # the folder's set
title = "Make the plate wider"
main = "parts/plate.py"       # the main part file, relative to the project: parts/*.py
processes = ["fdm"]           # for the spread of the set; any of fdm, sla, sls, cnc, none
origin = "evals/tests/fixtures"   # optional; dev tasks: the practice round they come from
cards = []                    # optional, default []; the standards cards that apply (M2e), each once, from
                              # vesa, nema_wd6, iso_1222, arca, cells, wood_screws, timber, nema_motor, gridfinity
```

`reference.md` is parsed (`evals.tasks.parse_reference`), so its form is fixed:

```markdown
# <Task title>: the conventional design (the scorer's reference)

## Must-haves

### four-holes: Four screw holes, one near each corner
- One clearance hole for an M3 screw at each corner, through the plate.
- Source: U "a screw hole near each corner"
- Signals: code thin-wall; check holes clear; skill designing-for-fdm/walls

## Must not change          <- modification tasks only

### holes-fixed: The first hole's position
- Measure: `plate.holes[0].center`
- Source: U "the holes must stay exactly where they are"

## Also expected, Key measures, Scoring   <- free sections: the scorer reads them, the parser ignores them
```

- A must-have is a `### <id>: <title>` heading with a kebab-case id, unique in the task, followed by bullets. A bullet is a `- ` line and its continuation lines. One bullet must be `- Source: ...` (where the requirement comes from: the user's words, or a research checklist line). The other bullets are the requirement.
- An optional `- Signals: <kind> <value>; ...` says which aicad outputs should have pointed at this requirement (Task 4's attribution). Kinds: `code` (a diagnostic code), `check` (a check name prefix), `skill` (`NAME` or `NAME/ITEM`).
- A keep (`## Must not change`) has exactly one `- Measure: ` bullet holding an aicad measure expression in backticks, valid on `start/`, and a `- Source:` bullet. The harness measures it on `start/` and on the session's project, and the two must agree within 0.01mm.
- A must-have `x` is scored as `must/x`; a keep `x` as `keep/x`.
- Errors name the file and the item (`TaskError`).

### A run

`evals/runs/<date>-<arm>/` (`date` as `YYYY-MM-DD`, given or today; the arm is one of `pilot`, `baseline`, `review`, `strict`, `reviewer`, `combined`, `web`, `cards`; the card measures need gates made at or after M2e Task 12, whose `gates.json` holds `build.follows` and `build.follows_checks`, so a session gated before it is gated again with `gate --force --session ID`, which puts a scored session back to `gated` and clears its scoring (verdicts, rulings, packets): it is scored again):

```
manifest.json                      what was meant to run, and each session's state
sessions/<task id>-<attempt>/
  brief.md  task.md  bin/aicad  project/      written by `prepare`
  report.md  usage.json                       `collect`
  trace.jsonl                                 written by the session's own aicad calls
  gates.json  gates/export/                   `gate` (the STEP file; gitignored)
  verdicts/<scorer>.json  rulings.json        scoring (below)
  scoring-rounds/<r>/                         verdicts and rulings set aside by `rescore`
results.json  REPORT.md  adoption.json      run level: `metrics`, `report`, `report --against`; the scorers' packets are not in a run (evals/blind/)
```

**The manifest** (`"manifest": 1`) holds the plan's arguments (sets, arm, attempts, tasks), the checkout and its commit (`git rev-parse HEAD`), `aicad` (the sessions' command: `uv run --project <checkout> aicad`), `scoring_aicad` (this repository's), `strict_aicad` (a strict-capable checkout's command, for check quality; null until `gate --strict-aicad DIR` sets it), the adapter, the models and the creation time, then the sessions: task key, attempt, state, `second`, `blind` ids; task by task in set order, then by id, then by attempt. `plan` on an existing run with the same arguments returns it unchanged; with others it is refused, naming the difference.

**States.** A session is `planned`, `prepared`, `ran`, `gated` or `scored`, or `failed` (terminal: `collect --failed`; no later step, whether gate, scoring or metrics, acts on it, and it counts as an unsuccessful session with its cause on record). Each command acts on the sessions in the state before its own and leaves the others alone; re-running one skips the sessions already past it, and saves the manifest after each session, so an interrupted run resumes where it stopped. Each save reloads the manifest under a lock and changes only that session's entry, so a `collect` run during a long `gate` is kept. `--session ID` limits a command to one session. `gate --force --session ID` redoes one session's gates and puts a scored session back to `gated`; its verdicts, rulings and packets are then cleared (they belonged to the old gating).

**The wrapper.** Claude Code cannot set a subagent's environment, so a session calls aicad through `bin/aicad`, which sets `AICAD_TRACE` to the session's `trace.jsonl` and runs the arm's checkout (`exec uv run --project <checkout> aicad "$@"`). The brief tells the agent to use it and never `uv run aicad`.

**Which aicad runs what.** The gates use the session's checkout (what the agent had). Scoring uses this repository's (`scoring_aicad`), so the arm's path never reaches a scorer. Check quality uses a strict-capable checkout, applied to every arm (Task 9).

**A strict-capable checkout.** `aicad test --strict` did not ship (`evals/ADOPTION.md`): its product commit, 5d29f89, is reverted on `1e-evals`, so this repository's own `aicad` refuses `--strict`. Check quality therefore runs from an arm's worktree that still has it: `.worktrees/1e-arm-strict` (branch `1e-arm-strict`: B plus Task 9's product commit) or `.worktrees/1e-arm-combined`. To make one afresh: `git worktree add .worktrees/1e-arm-strict 1e-arm-strict` (or `git worktree add --detach .worktrees/1e-arm-strict 5d29f89`), `uv sync` in it, then `gate --run RUN --strict-aicad .worktrees/1e-arm-strict`. `evals/tests/test_gates_strict.py` runs its real `--strict` tests against that worktree and skips them when it is missing. A gate run with a checkout that refuses the flag fills `strict` with zeros and a `note`; `metrics` reads that as a failed measurement (`check_quality.failed`), never as a project with no checks, and `REPORT.md` names it under Gates.

### The commands

| Command | What it does |
|---|---|
| `plan --set SET[,SET] --arm ARM --attempts N [--tasks ID[,ID]] [--checkout DIR] [--date YYYY-MM-DD] [--agent-model M] [--scorer-model M]` | Writes the manifest (the checkout defaults to this repository; the models to `sonnet` and `opus`). Same arguments again: resumes. |
| `prepare --run RUN [--session ID]` | For each `planned` session: makes its directory, copies `task.md`, makes `project/` (a copy of `start/` without `out/` and `.aicad/` for a modification task, else empty), writes `bin/aicad` and `brief.md`, and prints the prompt to dispatch under a `== <session>` line. An arm whose `evals/briefs/arms/<arm>.md` is missing is refused here. |
| `collect --run RUN --session ID --report FILE --tokens N --tool-uses N --wall-ms N [--failed CAUSE] [--force]` | Saves the agent's final message (the file) as `report.md`, writes `usage.json`, notes a missing `project.toml`, main file or `trace.jsonl` (noted, not refused: the session simply fails its gates), and advances the session to `ran`. A `planned` session is refused. `--failed CAUSE` records that the agent session itself crashed, timed out or returned nothing: no report or usage is needed, the cause goes into `usage.json` (`"failure"`) and the manifest, and the session goes to the terminal state `failed`. `--tokens`, `--tool-uses` and `--wall-ms` (also `--wall`) are optional for a failed session: one not given is recorded as null, the session's tokens are left out of the token means and the report flags it (a zero counts as unknown too). `--force` redoes one session's collection (a gated or scored session goes back to `ran`, or to `failed`; its gates and verdicts are then stale); the report and usage it replaces are kept under `attempts/<n>/`. |
| `retry --run RUN --session ID --cause api-error\|harness-error\|no-aicad-call --reason TEXT` | Runs a `failed` session again, for an infrastructure cause only (see "When a session crashes"). Moves its project, report, usage, trace, gates and verdicts to `sessions/<id>/attempts/<n>/`, records the cause in the manifest's history, and plans the session again (`prepare` makes it afresh). |
| `gate --run RUN [--session ID] [--force] [--strict-aicad DIR] [--strict-only]` | Re-runs the four gates on each `ran` session, writes `gates.json`, advances it to `gated`; with a strict-capable checkout in the manifest it measures check quality too (`strict`). `--strict-aicad DIR` stores that checkout (`uv run --project DIR aicad`) in the manifest first; `--strict-only` fills `strict` alone for every session already gated (or `--session ID`), leaving its other gates, state and verdicts as they are. It builds: run it between batches, not beside running sessions. |
| `score-prep --run RUN [--recheck]` | Makes the blind packets for the `gated` sessions and prints each packet's prompt under `== <blind id> (<scorer>)`. With `--recheck`: one packet per session with unreproduced items. See "Scoring". |
| `score-collect --run RUN --packet BLIND --file VERDICT.json` | Validates a scorer's verdict, re-runs all its evidence, saves it, and prints the items that did not reproduce. A refused verdict leaves nothing saved. |
| `rule --run RUN --session ID --item ITEM --verdict yes\|no [--class C] --reason TEXT` | The controller's ruling on an item still unreproduced after its recheck. |
| `accept-agreement --run RUN --reason TEXT` | Records the user's acceptance of a baseline's failed agreement as it stands (`agreement-accepted.json`: its failing items, figures and the reason). `worst` and `freeze` then go on, the report says ACCEPTED and the bar records it; a re-score that changes the failing items voids it. The user's decision, never the harness's. |
| `rescore --run RUN (--sample \| --all \| --session ID [--session ID ...]) --reason TEXT` | Sets scored sessions' verdicts aside for a new round of `evals/briefs/scorer.md` and returns them to `gated` (`--sample`: the sessions with `second: true`; every sampled session must be scored; `--all`: every `scored` one; a named session must be `scored`). See "Scoring". |
| `metrics --run RUN` | Measures every `scored` session (and records every `failed` one) and writes `results.json`. Refuses a scored session with an unresolved item. See "Metrics, reports and the adoption rule". |
| `report --run RUN [--against BASELINE_RUN]` | Writes `REPORT.md` (and refreshes `results.json`); with `--against`, the arm's comparison with the baseline, and `adoption.json`. Refuses an `--against` run that is not of the `baseline` arm. |
| `worst --run RUN [--n 6]` | Prints the baseline's worst tasks, one key a line, for the arms to run on (the matching `plan --tasks` list goes to stderr). Refuses a run that is not the baseline, and unless the scorer agreement passed and every session is scored or failed. |
| `freeze --run RUN --as NAME` | Writes the baseline's tasks and scores as the bar, `evals/bars/NAME.json`. Same refusals as `worst`; never overwrites. |
| `status --run RUN` | The count in each state, the sessions still to do, the failed ones, and any kept attempts. |

Every command exits 1 on a refusal, with the message on stderr.

### The brief

`evals/briefs/base.md` is the practice agents' brief: who they are (an outsider who knows aicad only from its public documentation), where their project and report go, the public sources they may use and the places they may not read (`src/`, `tests/`, `docs/`, `evals/`, `.superpowers/`, other sessions, the git history), the CLI table for the MCP resources, the project and how to run every command through their own `bin/aicad`, what "done" means, the process rules, the workflow, and the report format. It holds placeholders (`{{session}}`, `{{project}}`, `{{task}}`, `{{aicad}}`, `{{checkout}}`, `{{quiet}}`, `{{main}}`, `{{web}}`) filled by `prepare`; one left over is an error. An arm adds a `## Before you finish` section from `evals/briefs/arms/<arm>.md` (`combined` joins `review`, `strict`, `reviewer` in that order); the baseline and the pilot add nothing. The `web` arm is a condition, not a feature: it adds no `Before you finish` section but one more source, `evals/briefs/arms/web.md` (WebSearch and WebFetch for standards, datasheets and conventions, each value's page cited beside it), at `{{web}}`, the end of the list of sources; `{{web}}` is empty for every other arm, so their briefs are unchanged. Its runs are judged with `report --against` like an arm's, and nothing ships from them. The `cards` arm (M2e) changes no brief either: its brief is the baseline's, and its difference is the checkout, one with the spec cards (`aicad.cards`, `self.follows()`), planned with `--checkout` against M2e's worktree as any arm is; the baseline's checkout has no cards. It is judged on the `m2e` set with `report --against` that set's baseline.

### The gates

Each is re-run by the harness with the session's checkout, never taken from the agent's report (`evals.gates`, `gates.json` with `"gates": 1`):

| Gate | Command | Passes when |
|---|---|---|
| `build` | `aicad build <main> --root P --json --timeout 600` | no unsuppressed error and no `deprecated` diagnostic. Also records the check count and `skills` (each skill the build listed, with its Check items), for the scorer, and for the card measures (M2e) `follows` (each `{card, spec}` the reply's tree follows, once, in tree order; empty on a checkout with no cards) and `follows_checks` (`passed` and `failed`: the card rules' checks: code `follows-rule`, or a name starting `"<spec>: "` on a part whose tree node follows that spec, so a rule that raised is one too; named `"<part path>: <check name>"` as in the trace). Neither key goes into a scorer's packet. |
| `test` | `aicad test P --json --timeout 600` | `ok`. |
| `export` | `aicad export <main> --format step --root P --out <session>/gates/export --json --timeout 600` | no `error`, and every file it lists exists. |
| `determinism` | `aicad test P --determinism --json --timeout 600` | `ok` and no determinism finding. |

`passed` is all four. A gate whose call gave no reply (a timeout, a crash) fails with a `note` holding the exit code (124 is the harness's own timeout) and the tail of stderr. `Aicad.run` kills the whole process group it started on a timeout, which takes `uv`, aicad and the build worker the CLI starts (checked: a build killed mid-way leaves no process behind). `strict` is check quality: `aicad test P --strict --strict-rebuilds 24 --json --timeout 600` with the manifest's `strict_aicad` (its backstop scaled to the work, 25 × 600s × the part files, since the CLI's clock bounds each rebuild), summed over the parts as `checks` (those that passed in the build under test, the kit's guards left out), `tested` (never-fails or fails-sometimes), `never_fail` and `rebuilds` (a call with no test reply counts nothing, with a `note`); null when the manifest has no strict-capable checkout. For a modification task `keeps` holds, per keep, the measured `before` (on a scratch copy of `start/`, so the task folder never gets a cache) and `after` (on the session's project), and `equal`: true when every number is within 0.01mm and every unit equal, false when not, null when either measure failed (its `{"error": ...}` is kept as the value).

### The Claude Code procedure

The first adapter is Claude Code: the controller (a Claude Code session) runs the sessions as subagents, as the practice rounds did, on the user's subscription. `evals/adapters/claude_code.py` holds the prompts. For one run:

1. **Plan.** `uv run python -m evals plan --set held-out,modification --arm baseline --attempts 2 --checkout <worktree>`. A run for an arm that is not the repository's own commit is planned against that arm's worktree.
2. **The arm's worktree.** `git worktree add .worktrees/<arm> <commit-or-branch>`, then `uv sync` in it (the `.worktrees/` folder is gitignored). The sessions and the gates run that checkout's `aicad`.
3. **Prepare.** `uv run python -m evals prepare --run <run>` prints one prompt per session.
4. **Dispatch.** Give each prompt to a subagent with the Agent tool, model `sonnet`, **at most 3 sessions at once** (scorers count too).
5. **Collect.** Save each agent's final message to a file and `collect` it, with the usage line of the Agent result (tokens, tool uses, wall time in milliseconds).
6. **Gate** between batches (it builds), then score (below), then `metrics` and `report` (below).

### Scoring

A session is scored by an agent that is fresh, strict and blind, and nothing it says is taken on trust: the harness re-runs every piece of evidence. Scoring acts only on sessions whose **manifest state** is `gated` (it never goes by files on disk, which after a `collect --force` may be stale). A `failed` session is never scored: it counts as unsuccessful.

**The verdict** is JSON (`"verdict": 1`; `evals.verdicts`), the scorer's final message, saved by the controller to a file:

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
    "reason": "A bed has no lid.", "gap": null, "evidence": []}]}
```

- **The items** are exactly: every `must/<id>`, every `keep/<id>`, and `check/<skill>/<item>` for every Check item of every skill the final build listed (`gates.json`'s `build.skills`), each once.
- **Verdicts** are `yes`, `no` or `n/a`; `must/` and `keep/` items take only yes or no, and "partially" is no. A no has a `class` (`language`: aicad cannot express it; `guidance`: a skill, the README or an example was silent or misleading; `author`: expressible, and the guidance was clear) and a `gap` (what aicad could have said); anything else has a null class.
- **Evidence.** Every yes and no has at least one entry: `{"args": [...], "saw": ...}` with `args[0]` one of `build`, `measure`, `inspect`, `query`, `test`, or `{"file": <path relative to the project, no "..">, "saw": ...}`. Only exact flags from a per-command allowlist are accepted (`evals.verdicts.ALLOWED_FLAGS`: `--debug` and `--timeout SECONDS` for `build`, `measure`, `inspect` and `query`, plus `--determinism` for `test`): argparse accepts abbreviations, so `--overr width=120mm` would run as an override and measure a variant of the design, not the project. `--root`, `--json`, `--out`, `-o`/`--override`, `--render` and `--size` are left out on purpose (the harness supplies the root and reads the text form; the others change the design or write into the project). `args` never holds an absolute path or a `..`, a symlink that leaves the project is not followed (nothing is run), a `measure`'s `saw` must hold a number, and for `test` `args` is just `["test"]` (the harness adds the project directory).

- **Reproduction.** The harness runs each `args` entry as `[*args, "--root", P]` (for `test`, `[*args, P]`) with the manifest's `scoring_aicad` on the session's own project `P`, and reads each `file` from `P`. `saw` reproduces when it appears in the output (or the file) as the same tokens in a row: whitespace is ignored and numbers must be equal within 1e-6 relative (`evals.verdicts.reproduces`). A token is a number (with its sign: `-30mm` is not `30mm`), a word (a run of letters, so `mm` and `mm³`) or any other single character, so `60mm` is found in `size (60mm, 40mm, 4mm)`. A match counts only if it measures the project: a `measure`, `inspect` or `query` must exit 0, and the evidence of a yes must exit 0 (`build` and `test` may fail only as evidence of a no), and a `saw` that the scorer's own arguments explain (an error message echoing the expression) is not a match. Reproduction proves that the text was printed, not that it is relevant: the scorer must quote the line that answers the item. The processed verdict, saved as `sessions/<id>/verdicts/<scorer>.json`, gives each entry a `reran: {"exit", "matched"}` and each item `reproduced`.

**Blind packets** (`evals/blind/<blind id>/`, outside every run, gitignored). The blind id is `"b" + sha256("<run>:<session>:<scorer>[:<gating>][:r<round>]")[:8]`: the run's name makes it unique across runs, and the session's gating count (bumped each time its gates are run) makes a packet made for an earlier gating impossible to collect against the new one, and its scoring round (below) does the same for an earlier round. The manifest keeps the map. A packet holds `project/` (a copy without `out/` and `.aicad/`), `report.md`, `reference.md`, `task.md`, `gates.json`, `items.json` (the items to judge, with their texts), `bin/aicad` (the repository's aicad, untraced) and `prompt.md` (`evals/briefs/scorer.md`, filled). Nothing in it names the run, the arm or the session, and neither does its location: the report and the gates have their paths made relative and the run, session and checkout names replaced (`<run>`, `<session>`, `<checkout>`), the prompt refers to the packet as "the directory that holds this file", and the packet's absolute path (`.../evals/blind/<blind id>`) holds no run or arm name. The agent's report may still say which tools it ran, and the project is the artefact and is copied as it is; the run's `REPORT.md` says so (spec "Honest about noise").

**The procedure.**
1. `score-prep --run RUN` makes a primary packet for each `gated` session (and, for the sampled sessions, a second one), and prints each prompt. The second scorer's sample is `ceil(n / 4)` of the run's sessions that have not failed, `random.Random("second:<run>").sample(sorted(ids), k)`, drawn once at the first `score-prep` and stored in the manifest (`second: true`). It is drawn only when no session is before `gated` (every one is gated, scored or failed), so it is 25% of the whole run however the run was batched; `score-prep` refuses until then. A sampled session is scored by a fresh primary scorer and a different fresh second scorer, each blind to the other. Run `score-prep` again to see the prompts of packets not yet collected; a packet already made is never rebuilt, since its scorer may be working in it.
2. Dispatch each prompt to a fresh subagent (model `opus`, counted in the 3 at once). Save its final message to a file.
3. `score-collect --run RUN --packet BLIND --file VERDICT.json`. It prints the unreproduced items.
4. `score-prep --run RUN --recheck` makes one recheck packet for each session whose primary verdict has unreproduced items, listing only those (`evals/briefs/recheck.md` adds "your evidence will be re-run; quote exactly what the command prints"). A fresh third scorer judges them; `score-collect` it.
5. An item still unreproduced after its recheck needs the controller's ruling: `rule --run RUN --session ID --item ITEM --verdict yes|no [--class C] --reason TEXT` (appended to `sessions/<id>/rulings.json`). A keep the harness itself measured (below) needs no recheck or ruling.
6. A session moves to `scored` when its primary (and second, if sampled) verdict is in and no item is unresolved.

**Brief rounds.** When the baseline's scorer agreement does not pass, the controller fixes `evals/briefs/scorer.md` and scores again with fresh scorers, at most three rounds (spec §8.3). `rescore --run RUN (--sample | --all | --session ID ...) --reason TEXT` takes each chosen session (it must be `scored`; every one is checked before any is touched) and moves its `verdicts/` and `rulings.json` to `sessions/<id>/scoring-rounds/<r>/`, where `<r>` is the round being set aside (the first set-aside is `0`), with a `round.json` (`round`, `reason`, `set_aside`). It then raises the session's `scoring_round` by one, clears its blind ids and puts it back to `gated`. The blind id gains `:r<round>` once the round is above 0, so a round-0 packet has a different id from the new one and `score-collect` refuses it, naming the round; old packets may stay in `evals/blind/`. `second` is kept: the sample stays the same sessions. Then the procedure above runs again unchanged (`score-prep`, `score-collect`, `--recheck`, `rule`, `metrics`); agreement and metrics read only the current `verdicts/`, never `scoring-rounds/`.

**Final items** (`evals.scoring.final_items`): the primary verdict, each item replaced by its recheck's, then by a ruling; then each `keep/` item replaced by the harness's own measurement when `gates.json` has `equal` true or false (yes; or no, class `author`, the two values as evidence), the scorer's verdict standing only where the measurement is null. Each item says its `source`.

**Agreement** (`evals.scoring.agreement`): for each double-scored session the primary's and the second's raw verdicts are compared item by item (yes, no, n/a must be equal). An item's key is `<task>:<id>` for `must/` and `keep/` items and its id for `check/` items; `must` pools must and keep items, `check` the Check items. It passes when the overall rate, each kind's rate and the rate of each item with at least 3 pairs are all at least 80% (`MIN_RATE`, `MIN_PAIRS`; spec Decision 13); `failing()` names what fell short. Nothing compared does not pass.

### Metrics, reports and the adoption rule

`metrics` and `report` read a run by its manifest: only `scored` sessions are measured (`evals.metrics`), and a `failed` one is an unsuccessful session in every figure (it meets none of its task's must-haves and keeps, its cost is its `usage.json`) and is never read for verdicts, so the stale files `collect --force` can leave behind are never used. A session in any other state is listed as unscored and left out of every figure.

**Per session** (`results.json`, `"results": 1`, `sessions[]`):

| Key | What it is |
|---|---|
| `success` | The gates passed, every `must/` and `keep/` final item is yes, and every applicable (not n/a) `check/` item is yes, as in every practice round's strict yes. |
| `must_haves`, `check_items` | `met` over `total` of the `must/` and `keep/` items; `held` over `applicable` of the Check items. |
| `iterations` | The calls with a source hash that differs from the previous hashed call's; the first counts. |
| `regressions`, `edits`, `regression_rate` | Per target, the last call (its source hash, whether it was ok, the passing checks). A call on a target that has one, whose hash differs from that call's, is an edit observed on that target; it regressed when the target was ok and is not, or a check that passed now fails. So after one edit a `build` of a part and a `test .` are each an edit observation (the denominator counts observations per target), and a new target seen first after an edit does not use the edit up. The rate is null with no edit. |
| `cost` | `usage.json`: tokens, tool uses, wall time. |
| `calibration` | The report's `## Check items` lines: of the items the agent marked holds that the scorer judged yes or no, `claimed_holds`, `agreed` and `precision`; and `claimed_conventional` (`yes`, `partially`, `no`). |
| `attribution` | For each final item that is no: `class`, `gap`, and `signal`: `none` (nothing in the trace pointed at it: a feedback gap), `ignored` (something pointed at it and it was not fixed) or `acted` (an edit came after the first pointing call and no code, check or warning signal still points in the final stateful call), the `pointers` (calls), and `skill_read`. |
| `check_quality` | From `gates.json`'s `strict` (Task 9): `checks`, `tested`, `never_fail`, `share`; null until measured. A measurement that got no test reply also has `failed`, its note; a task's pooled figure leaves it out and counts it in `failed`. |
| `trace` | The calls read and the lines that were not records (`evals.trace.read_trace`). |
| `cards_applicable` | The task's `task.toml` `cards` (M2e): the cards that apply; `[]` for an uncarded task. |
| `cards_followed` | The cards the final gated build's tree follows (`gates.json`'s `build.follows`), sorted. |
| `follows_failed_last` | The card rules (as `build.follows_checks` names them: `follows-rule`, or a rule that raised) failing in the final gated build. |
| `follows_failed_seen` | The card rules seen failing in the trace, in every record that carries checks (each command that builds, and `test`), each once, in the order first seen. A failed check is a card rule's when its `checks.codes` entry is `follows-rule`, or, for a rule that raised (its error's code, `not-measurable` or `bad-card`, or none), when its name is one of the final build's card rules or starts with `"<spec>: "` for a spec the final build follows. |
| `follows_fixed` | Those seen failing that pass in the final gated build (not those whose rule is gone from it). A card rule is named by its check name alone, `"<spec>: <rule>"`, not its part path, so a rule that failed in a part built alone is the same rule in its assembly; the same rule on two parts, or the same spec followed twice on one part, merges into one, which can only undercount fixes. A baseline's checkout has no cards, so all but `cards_applicable` are empty; a failed session has them null (it followed and fixed nothing). |

**What points at an item.** A Check item `check/S/I` is pointed at by its skill `S` being listed in a build, and by its entry `S/I` in `evals/signals.toml` (`codes`: an unallowed diagnostic with that code; `checks`: a failed check whose name starts with the prefix, `*` for any; `warnings`: any unallowed warning). A must-have is pointed at by its reference's `Signals:` line (`code X`, `check P`, `skill S` or `skill S/I`). A keep has none (the harness measures it).

**Per run.** The headline (spec §1) is `(S_h + S_f + S_e + 2 S_m) / (N_h + N_f + N_e + 2 N_m)` over held-out (h), fresh (f, Decision 37), m2e (e, M2e Task 11) and modification (m) sessions, fresh and m2e counted once, as held-out, and failed ones counted as failures; each set's count is also given on its own (`held_out`, `fresh`, `m2e`, `modification`). Per task: sessions, successes, must-haves met and total pooled, mean iterations, mean regression rate, mean tokens, pooled check quality. The agreement is Task 3's, over the double-scored sessions that are scored. `REPORT.md` has the identity, headline, agreement, a table per task, the gates' failures, the misses with their classes, the attribution counts and the gaps named, calibration, and the noise.

**Agreement before arms** (spec §8.3). `worst` and `freeze` refuse unless the baseline's scorer agreement passed (a run with nothing double-scored does not pass) and every baseline session is scored or failed; `report --against` puts a WARNING at the top of the arm's report, in `adoption.json` and on stderr when the baseline's agreement did not pass or the baseline has unscored sessions, and then the adoption is **provisional**: `adoption.json` has `"provisional": true` with its reason, `decision.ships` is false (`decision.computed_ships` keeps what the rule alone said), and the report says PROVISIONAL, so a reader of `ships` never sees a ship the baseline cannot back.

**The adoption rule** (spec §7.3, Decision 17; `evals.report.adopt`, coded before any result and not tuned after). On the arm's tasks, compared with the baseline's sessions on the same tasks, an improvement ships when both hold:
- successes up by at least 2, or the must-haves met (pooled over the arm's sessions, as a share of the must-haves total) up by at least 10 percentage points with no drop in successes; and
- the mean tokens per session up by no more than 50%.

Both thresholds are compared exactly (70 of 100 against 60 of 100 is 10 points; the shares may have different totals). A session with no recorded usage (a failed one with zero or unknown tokens) is left out of the token means and counted: an arm or baseline with none recorded cannot pass the cost test. `stack` (Decision 20): the winners are the singles that ship; if the combined arm also ships, all of them do; otherwise only the winner with the most successes, then the higher must-have share, then the lower token ratio.

**The worst tasks** (Decision 18): per task, the must-haves met over the total, pooled over its attempts, ascending (a failed session meets none); ties go to modification tasks, then to fewer successes, then to the key. Dev tasks are never candidates. Since Decision 37 the arms do not run on the worst tasks but on the fresh set, so on a fresh baseline the worst six are the fresh set's six.

**Noise** (Decision 19). Successes: Fisher's exact test, two-sided; inside the noise at p >= 0.05. Per-session must-have share and tokens: a 90% bootstrap interval of the difference (2000 resamples of sessions, seeded `"<arm run>:<baseline run>:<metric>"`); inside the noise when it holds 0. The report says for each difference which side it is on, and notes when the arm and baseline session counts differ or the arm's tasks are not the baseline's worst. A report with no baseline says how far the run alone could be off by chance, and compares nothing.

**The cards** (M2e spec §7.4; `evals.report.card_figures`). `report --against` adds a `### Cards` section, arm then baseline on the arm's tasks, computed from the per-session card measures over the scored and failed sessions: the must-haves met (pooled) on carded tasks (a non-empty `cards_applicable`) against uncarded ones; the follow rate, the sessions on a carded task whose final build follows at least one of its cards (a failed session follows none); and the fix rate, `follows_fixed` over `follows_failed_seen`, summed over the sessions. A rate with nothing under it reads n/a, so the baseline, whose checkout has no cards, reads 0 followed and n/a fixed rather than failing. `adoption.json` keeps the same figures under `cards`. The section is left out when neither side has a session on a carded task; the figures change nothing in the adoption rule.

**The bar** (`freeze`): `evals/bars/NAME.json`, `{"bar": 1, "name", "run", "commit", "tasks": {key: {sessions, successes, must_met, must_total}}, "headline"}`: the baseline's tasks and scores, which M3a's breaking change must not regress. The modification tasks are a cheaper smoke subset, runnable alone (`plan --set modification`).

### When a session crashes

A session whose agent crashed, timed out or returned nothing is collected with `collect --failed CAUSE` and counts as an unsuccessful session. The policy for running it again is fixed before any arm runs, and is the same for every arm (1e spec Decision 32):
- A failed session may be run again **only when the cause is infrastructure**: the agent service failed (`api-error`), the harness or the dispatcher failed (`harness-error`), or the session crashed **before its first aicad call** (`no-aicad-call`: its trace must be empty, and `retry` refuses it otherwise).
- A crash or hang that **aicad** caused (a native crash, a stuck build) stays a failure. It is a result, not noise, and is never retried. `retry` enforces what the trace can show: it refuses any cause when a record of the session's trace has `kernel-crash`, `kernel-timeout` or `worker-exit` as its `error` or as a diagnostic's code (names copied from `src/aicad/client.py`), and `no-aicad-call` needs `trace.jsonl` to exist (`prepare` makes it empty) and still be empty, since a missing trace could mean the agent bypassed `bin/aicad`. **What the guard cannot see:** a hang in which aicad never wrote a record (the process was killed before it could) leaves no trace of its cause, so the controller must not label it `api-error`; a stuck build is a failure.
- A session is run again **at most once**: a second failure stands, whatever its cause. `REPORT.md` shows the run's retry count and lists every kept attempt.
- `retry --run RUN --session ID --cause C --reason TEXT` does it: the first attempt's project, report, usage, trace, gates and verdicts are moved to `sessions/<id>/attempts/<n>/`, never overwritten, and the manifest's `history` for the session records each one (kind, previous state and failure, cause, reason, the aicad calls in its trace). `collect --force` likewise keeps the report and usage it replaces. The report lists every kept attempt with its cause.
- Metrics read only the session's current files; `attempts/` is evidence, never a figure.

### The process rules

For the sessions and for the controller:
- at most 3 sessions (practice agents and scorers together) at once;
- no pytest inside a session, ever;
- probes only through `uv run python tools/quiet.py`, never bare `python`;
- kill only your own PIDs, never `pkill -f` or `killall`;
- one full suite at a time, never while sessions run; `gate` builds, so it runs between batches, not beside three agents;
- a session uses public sources only (never `reference.md`), writes only its own directory, and returns its report as text, which the harness saves.

### The 1e record, and a later milestone's runs

`evals/runs/` is a committed record: each run's manifest, sessions, traces, verdicts, `results.json`, `REPORT.md` and `adoption.json` (the STEP exports and the scorers' packets are not committed). 1e left two records that tests in the normal suite read:
- **M3a's bar**, `evals/bars/m3a.json`: the held-out and modification baseline (`2026-10-04-baseline`, at B, d66acb3), read by `evals/tests/test_baseline_record.py`. A later milestone that must not regress the baseline (M3a's breaking change) runs the held-out and modification sets with `plan --set held-out,modification --attempts 2` from its own checkout and compares with `report --against 2026-10-04-baseline`.
- **The arms' record**, `evals/arms-1e.json`: the fresh baseline and the four arm runs of Task 11 (`2026-10-05-*`), read by `evals/tests/test_arms_record.py`, with the decisions in `evals/ADOPTION.md` and what the runs found in `evals/findings/2026-10-05/FINDINGS.md`.

Both tests read only the runs their record names, so a later run of any arm, a second fresh baseline, or a new milestone's runs never break them. The fresh set is no longer clean (FINDINGS' caveats): a change built from those findings is measured on a new held-out set, written and leak-checked the way 11a wrote `fresh/`, against its own fresh baseline. A milestone's eval task is a task folder in `evals/tasks/held-out/` or `modification/`, with its research and its row in `held-out/LEAK-CHECK.md` (a modification task: in `modification/START-CHECK.md`).

## The trace

For developers and the eval harness only. Users and agents designing parts never need it: it is not in the user `README.md`, its guides (`docs/guide/`) or any skill.

Set `AICAD_TRACE=<path>` in the environment of an `aicad` command or an `aicad mcp serve` process, and each traced call appends one line of JSON to that file as it completes. The file is created if it does not exist and is never truncated: it is append-only JSON Lines. Unset or empty, nothing is read, computed or written, and no output, exit code or reply changes.

```
AICAD_TRACE=/path/to/trace.jsonl uv run aicad build parts/plate.py
```

One record is one line, compact JSON, with exactly these keys in this order, and `"trace": 1`:

```json
{"trace": 1, "time": "2026-10-03T14:02:11.482Z", "surface": "cli", "command": "build",
 "target": "parts/plate.py", "root": "/abs/plate", "overrides": {"width": "35mm"},
 "ok": true, "exit": 0, "error": null, "partial": null,
 "diagnostics": [{"code": "thin-wall", "level": "warning", "path": "plate", "allowed": false}],
 "checks": {"passed": ["plate: width at least 30mm"], "failed": [], "codes": {}},
 "skills": ["designing-an-object", "designing-for-fdm"],
 "source_hash": "sha256:9f2c...", "duration_ms": 812}
```

| Key | Meaning |
|---|---|
| `trace` | The format number, `1`. |
| `time` | When the call started, UTC, to the millisecond. |
| `surface` | `cli` or `mcp`. |
| `command` | The CLI command or MCP tool: `build`, `inspect`, `measure`, `query`, `render`, `export`, `compare`, `catalog` or `test`; `skill` for a skill read on either surface. |
| `target` | What the caller named: the part file as given; for `test` the resolved directory; for `catalog` the query; for `compare` the first option's file; for `skill` `""` (the index), `NAME`, `NAME/FILE` or `NAME/example`. |
| `root` | The absolute project root, or null when there is none (a skill read, a catalog lookup). |
| `overrides` | The `-o` overrides, every value as the string given. |
| `ok` | For a command that builds (`build`, `inspect`, `measure`, `query`, `render`, `export`): whether the build was ok. For the others: whether `exit` is 0. |
| `exit` | The CLI's exit code. An MCP record carries the code the CLI gives for that reply, so one call reads the same on both surfaces; a crash is 1 on MCP and the crash's status on the CLI. |
| `error` | The action's error code, or null. |
| `partial` | For a `build` or `test` run with `--only` or `--skip` (MCP `only`, `skip`), its `"partial"`: `{"only", "skip", "run", "of", "passed"}` (`passed`: what ran passed). Its `ok` is false and, when what ran passed, its `exit` 3; the regressions measure reads `passed` as what ran's verdict and keeps the target's earlier state for the checks it left out. Null otherwise, and absent from a record made before it. |
| `diagnostics` | Every diagnostic of the reply (for `test`, of every part file, plus the determinism findings): `code`, `level`, `path`, and `allowed` (an `allow()` covered it). |
| `checks` | `passed` and `failed`, each check named `"<part path>: <check name>"`, and `codes`: each check that carries a code (a card rule's `follows-rule`, M2e Task 12; the error's code for a check that failed on one) mapped to it, `{}` with none. A record from before it has no `codes`; a reader takes it as `{}`. |
| `skills` | The skills the build listed, in order, once each. |
| `source_hash` | `sha256:` over `project.toml` and `parts/*.py` under the project root (each file's root-relative path and bytes, in name order), so an edit between two calls shows. Null without a root. |
| `duration_ms` | How long the call took, in milliseconds. |

Not traced: a usage error (exit 2: a request refused before it runs, on either surface), `help`, `guide`, and `mcp serve` itself (the server traces its own calls).

A record that cannot be made or written (the path is a directory, its folder is missing, the disk is full) is dropped silently: the trace is never an error of the command and never a line on stderr.

The worker never writes the trace. The front ends do: the CLI around each command (the supervising parent for a build it stopped or saw crash, so a call always has exactly one record) and the MCP server around each worker call and skill read.

The format changes only with a new `"trace"` number; a reader should refuse a number it does not know. A key added inside an existing key (such as `checks.codes`) keeps the number, as the reply schema's rule for additive keys does; a reader takes it as absent in older records.

## Probe runs

A probe is a fresh Claude Code agent given a one-paragraph brief to build with aicad, learning only from what a user sees (`aicad help`, `aicad catalog`, `docs/guide/`, the skills, `examples/`); its run is a Claude Code transcript (JSON Lines). `evals/probe_runs.py` mines those transcripts for what the agents struggled to find and what each run cost. It reads the transcript alone, as data: nothing is re-run, and it never imports aicad.

```
uv run python -m evals.probe_runs <transcript.jsonl> [...] [--label NAME ...] [--json OUT] [--md OUT]
                                  [--price-input USD] [--price-output USD] [--price-cache-write USD] [--price-cache-read USD]
```

One `--label` per transcript, in order (default: the file's stem). Without `--json` or `--md` the report is printed. Per run:

| Measure | What it is |
|---|---|
| Calls by kind | One kind a tool call, with its count and time. A Bash call is its heaviest aicad command (`aicad build`, `test`, `export`, `render`, `measure`, `inspect`, `query`, `compare`, `catalog`, `help`, `skill`, `card`, `guide`), else `python+aicad` (Python importing aicad), an edit, `wait` (`sleep`), a read, `grep/glob` or `other`. A read is classed by its file: `guide`, `skill`, `example`, `project` (under a project root: an aicad call's `--root`, else the folder above its part file's `parts/`, else its working directory) or `other`; an edit is `project` or `other`. |
| Lookups | Each `aicad help [topic]` (and `--help`), `catalog`, `skill`, `card`, `guide`; each grep over the guides, skills, examples, `docs/` or a saved `help/` folder; each read of a guide, skill or example; each Python asking aicad for `help()`, `signature()`, `dir()` or a `__doc__`. With the words searched and whether it found anything: a miss is aicad saying so (`no catalog item matches`, an unknown topic, skill or card, a usage error), a grep (or a lookup piped into grep) printing nothing, a missing file, a Python error, or a shell error (zsh's unmatched glob). When the agent echoed separators between searches, each lookup is judged on its own part of the output. |
| Re-search chains | Calls that looked things up, at most two other calls apart, each after a call with a miss or sharing a word with the chain so far: an estimate of the calls it took to find something. One call's lookups (a loop) are one step. |
| Failures | Tool results that are errors; aicad diagnostic codes with their worst level and the calls that showed them (read from building commands' output; `(usage error)` from any aicad command's); building calls that said `FAILED`. |
| Time | Wall time from the first record to the last; each call's time from its `tool_use` to its `tool_result`; the time in `build`, `test`, `render` and `export`, in all aicad calls, and waiting (a call run in the background returns at once, so it is counted, not timed). |
| Tokens and cost | `message.usage` summed over the assistant messages, each message once with its largest figures; priced at $3/M input, $15/M output, $3.75/M cache writes and $0.30/M cache reads (Sonnet-class list prices, overridable): **API-equivalent**, not what a subscription paid. Also the cache writes of messages sent over five minutes after the one before: the prompt cache expired during a long call, so the whole context was written again. |

The markdown has the runs side by side, one table per run with its chains, then across the runs the missed lookups and the most-repeated search words (folded to a stem). The JSON keeps every figure, every lookup and a log of the calls. Its tests (`evals/tests/test_probe_runs.py`) read a hand-made transcript, `evals/tests/fixtures/probe-runs/probe.jsonl`. The shell is read only as far as these measures need: quotes, `&&`, `;`, pipes, redirections, here-documents, `cd`, variables set in the same call, `for` loops (expanded), and `time`, `timeout`, `( ... )` and `sh -c` seen through.
