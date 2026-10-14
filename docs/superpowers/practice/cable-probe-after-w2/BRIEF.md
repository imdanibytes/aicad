# Cable probe (W2 after-probe): the brief

aicad at `6373754e` (branch w2), 2026-10-14. W2's after-probe: the same brief and starting project as the W2 baseline (`../cable-probe-baseline-w2/`), which it is compared with. The brief's task is probe b's (`../cable-probe-after/b/BRIEF.md`), word for word; "How to work" and "The shell" come from `PROBE-BRIEF-TEMPLATE.md`. `project/` starts as `examples/router` at `bc1ceddf^1` (master just before W1 merged: the router with no cables), as probe b's did. W2's after-probe gets this same brief and starting project.

---

`project/` holds a working desktop CNC router: a moving table with three ball-screw stages, NEMA 23 motors, a DC spindle, a drag chain on X, and feet. It has no cables.

Wire it for manufacture:
- each NEMA 23 motor to the controller board;
- the spindle to its speed controller, mounted next to the board;
- three limit switches (one per axis, at a stroke end you choose) to the board.

The motors and the spindle that move must run through drag chains: the X chain is there, and you may add or change chains.

For every cable, give:
- its type (conductors, cross-section, shielded or not, flex-rated or not, with a source);
- its route through the machine;
- its cut length for manufacture, at the worst position over the axes' strokes, with your allowances for terminations and slack;
- its connectors at each end.

Check, with aicad where it can:
- every moving cable's bend radius against its chain's radius;
- each chain's fill;
- that no cable is too short at any stroke end;
- that cables clear the moving parts.

Show the cables in a render if you can.

Wherever aicad cannot model or check something you need, record it as a stuck point.

## Off limits

Don't open, diff or copy `examples/router` or anything under `docs/superpowers/practice/` other than this folder: `examples/router` is this same machine already wired, and the earlier cable probes (`cable-probe*`, `router-probe*`) are other agents' answers to this brief. Read any other example, guide or skill you like.

## How to work

- Work in `docs/superpowers/practice/cable-probe-after-w2/project/`, an aicad project.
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
1. What I built: the cut list as a table, the parts you added (made and bought), and the numbers aicad checked.
2. Stuck points, each with what you wanted, what you had to do instead, and what would have helped.
3. Commands that failed.
4. Renders and exports, saved inside the project under `renders/` and `exports/`.
