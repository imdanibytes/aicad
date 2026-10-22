# Router stiffness probe: the brief

aicad at `e66229a4` (branch r2), 2026-10-15. R2's after-probe: the same brief and starting project as the R2 baseline (`../router-stiffness-probe-baseline/`), which it is compared with. Controller's note (not part of the task): on this commit the starting project's `aicad test` fails one new machining error, a 0.076mm wall between two tapped holes in the base. That is R2's CNC lints catching a real defect, which the brief's "machinable parts" item covers. The brief is otherwise word for word the baseline's.

Your project is a desktop CNC router someone else designed in aicad: a moving table on Y under a fixed gantry, 300 x 300 x 80mm of travel, MGN12 rails, SFU1204 ball screws on BK10/BF10 supports, NEMA 23 motors, a 52mm DC spindle with an ER11 collet, 6061 plates machined by a send-out shop. It builds and its motions, drives, feet and cables check. You are getting it ready to build and to cut with.

- **Accuracy:** it must cut hardwood and plywood to ±0.1mm, and take light finishing passes in 6061 aluminium to ±0.025mm. Choose the cutting forces you design to and say where they come from. Say, for each axis, whether the machine holds those tolerances at the tool tip under the cut, across its working area, and what decides it. Where it does not, change the design (or the cutter, or the tolerance you promise for that material) and say why.
- **Machinable parts:** every machined plate goes to a shop as drawn. Make each one machinable as a 3-axis mill would cut it, or say why a feature stays as it is.
- **A build order:** say in what order the machine goes together. Every screw must be reachable with a hex key or screwdriver at the step it is driven, including the screws under parts that go on later.

Check what you can with aicad:
- the tool tip's deflection under your cutting forces, along X, Y and Z, over the working area;
- the frame and the drives where they carry the cut;
- the machined parts as a shop would read them;
- every screw's reach in the state it is driven in.

Render it at two poses: the table at one end of Y with the gantry's carriage at the other end of X, and Z at its lowest.

Wherever aicad cannot model or check something you need, record it as a stuck point.

## Off limits

Don't open, diff or copy `examples/router` or anything under it, nor `docs/superpowers/practice/router-stiffness-probe-*` other than your own folder: they answer part of this brief. Your project is a copy of the router as it was before this work; read any other example, guide or skill you like.

## How to work

- Work in `docs/superpowers/practice/router-stiffness-probe-after/project/`, an aicad project (the router's copy: `parts/router.py`, `lib/`).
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
1. What I built: what you changed and why, the forces and tolerances you chose and their sources, the tip's deflection along each axis as aicad gave it (or as you worked it out), the build order, and the numbers aicad checked.
2. Stuck points, each with what you wanted, what you had to do instead, and what would have helped.
3. Commands that failed.
4. Renders and exports, saved inside the project under `renders/` and `exports/`, with a machining file for each machined plate.
