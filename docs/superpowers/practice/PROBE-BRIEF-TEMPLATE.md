# Probe brief template

Start every probe brief from this file. Copy everything below the line to `docs/superpowers/practice/<name>-probe/BRIEF.md` and fill in the `<...>` parts. Keep "How to work" and "The shell" as they are: they fix the mistakes nine probe runs repeated (`probe-metrics/FINDINGS.md`: themes 3 and 11, and "Probe hygiene").

For the controller, not part of the brief:
- **Pin the commit.** Run the probe in a worktree at a fixed SHA, write the SHA into the brief, and merge nothing into its checkout mid-run.
- **Run at most two probes at a time,** with no other heavy aicad work. Record `uptime` at the start and the end beside the metrics.
- **Resume, don't restart.** Keep the agent's ID; after an app restart, continue it with SendMessage. If it must start fresh, hand it the last run's open failures and its last actions.
- **Name the off-limits examples,** above all any example that already solves the task. If copying is wanted, say so and label the run.
- **Measure it.** Run `evals/probe_runs.py` on the transcript and commit its output beside the report.

---

# <Name> probe: the brief

aicad at `<SHA>`, <date>.

<What to design, in a user's words: one paragraph.>

- **<A requirement>:** <...>
- **<Another>:** <...>

Check what you can with aicad:
- <...>;
- <...>.

Render it at <two poses>.

Wherever aicad cannot model or check something you need, record it as a stuck point.

## Off limits

Don't open, diff or copy <`examples/router`, ...>: <it already answers part of this brief>. Read any other example, guide or skill you like.

<Or, when copying is wanted: "You may start from `examples/<name>`." Then label the run as one that copied.>

## How to work

- Work in `docs/superpowers/practice/<name>-probe/project/`, an aicad project.
- **Experiments go in `scratch/`, not `parts/`.** `aicad test` builds every file in `parts/`, so a trial part there fails the test or adds noise to it. Keep trial parts, sweeps and scripts in `project/scratch/` and build them by path: `aicad build scratch/try.py`.
- **Search before you grep.** `aicad help --find WORD [WORD ...]` searches every help page, guide, skill and example, best hits first. `aicad help NAME` prints a name's signature, docstring and fields (`aicad help mech.Swing`, `aicad help BallBearingSpec`). `aicad catalog` alone lists the hardware kinds, each with a query to try.
- **Run only the checks you are working on.** `aicad build FILE --only PREFIX,...` runs only the checks whose names start with one of the prefixes, and `--skip PREFIX,...` leaves some out: `--only cables_ok`, `--skip reach,turns`. Such a build is partial and never a pass, so build the whole file once a batch of edits is done. `aicad test` takes them too.
- **Time limits.** A build stops after 600s unless you give `--timeout SECONDS` (`--timeout 1500` for a frame's `holds`). `inspect`, `measure` and `render` run no checks, so they take seconds: settle each edit with them, and build at checkpoints (`aicad skill designing-an-object when-to-build.md`).
- **Keep builds under 5 minutes where you can.** A longer wait lets the prompt cache expire, and the whole context is written again. Run a build that must take longer in the background.
- `--no-skills` leaves the skills block out of `aicad build` and `aicad test`; no other command takes it.

## The shell: zsh on macOS

Commands run in zsh, with BSD tools:
- **Quote globs:** `grep -rn Swing docs src --include='*.md'`. Unquoted, zsh aborts the whole command: "no matches found".
- **Edit files with the Edit tool, or with Python.** On macOS `sed -i` needs a suffix argument: `sed -i '' 's/old/new/' FILE`.
- **Separate outputs with `echo ----`, never `echo ====`** (zsh: "==== not found").
- **zsh doesn't split `$var` into words.** Give each `-o KEY=VALUE` separately, or use an array (`o=(-o a=1mm -o b=2mm)`, then `$o`) or `${=o}`.
- **No `sleep N; cmd`:** it is blocked. Run a long build in the background and wait for it with Monitor.
- **`aicad measure` takes several expressions, `aicad inspect` one path:** `aicad measure FILE "bbox(base)" "mass(base)"` answers both from one build.

## The report

When done, give your report as your final message, in four sections:
1. What I built: the parts (made and bought), how it works, and the numbers aicad checked.
2. Stuck points, each with what you wanted, what you had to do instead, and what would have helped.
3. Commands that failed.
4. Renders and exports, saved inside the project under `renders/` and `exports/`.
