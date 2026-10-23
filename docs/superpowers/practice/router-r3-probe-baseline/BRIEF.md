# Router stiffness R3 probe: the brief

aicad at `bca81a5`, 2026-10-23. R3's baseline: master before R3, run with the same brief and starting project as R3's after-probe (`../router-r3-probe-after/`), which it is compared with.

Your project is a desktop CNC router someone else designed in aicad: a moving table on Y under a fixed gantry, 300 x 300 x 80mm of travel, MGN12 rails, SFU1204 ball screws on BK10/BF10 supports, NEMA 23 motors, a 52mm DC spindle with an ER11 collet, 6061 plates machined by a send-out shop. It builds and its motions, drives, feet and cables check. You are getting it ready to cut with.

- **Accuracy:** it must cut hardwood and plywood to ±0.1mm, and take light finishing passes in 6061 aluminium to ±0.025mm. Choose the cutting forces you design to and say where they come from. Say, for each axis, whether the machine holds those tolerances at the tool tip under the cut, across its working area, and what decides it. Where it does not, change the design (or the cutter, or the tolerance you promise for that material) and say why.
- **A measured machine:** the first one was built as drawn (before your changes) and measured. With the table and the gantry's carriage at mid-travel and Z at mid-travel, a 30N push on the collet, read on a dial indicator with 0.01mm divisions, moved it 0.11mm along X, 0.06mm along Y and 0.05mm along Z. Say what those readings tell you about your model of the machine and about the machine itself, and use them in your accuracy answer.
- **Chatter:** say whether the machine's lowest resonance is clear of the cutter's tooth-passing frequency at the feeds and speeds you choose, and what you would change if it is not.

Check what you can with aicad:
- the tool tip's deflection under your cutting forces, along X, Y and Z, over the working area;
- what the dial readings change;
- the machine's lowest resonance.

Render it at one pose: the table at one end of Y with the gantry's carriage at the other end of X, and Z at its lowest.

Wherever aicad cannot model or check something you need, record it as a stuck point.

## Off limits

Don't open, diff or copy `examples/router`, `examples/htmcnc` or anything under them, nor `docs/superpowers/practice/router-*probe*` other than your own folder: they answer part of this brief. Your project is a copy of the router as it was before this work; read any other example, guide or skill you like.

## How to work

- Work in `docs/superpowers/practice/router-r3-probe-baseline/project/`, an aicad project (the router's copy: `parts/router.py`, `lib/`). Run aicad as `uv run aicad ...` from the repository root you are in, with `--root` pointing at the project, or from inside the project.
- **Experiments go in `scratch/`, not `parts/`.** `aicad test` builds every file in `parts/`, so a trial part there fails the test or adds noise to it. Keep trial parts, sweeps and scripts in `project/scratch/` and build them by path: `aicad build scratch/try.py`.
- **Search before you grep.** `aicad help --find WORD [WORD ...]` searches every help page, guide, skill and example, best hits first. `aicad help NAME` prints a name's signature, docstring and fields (`aicad help mech.Swing`, `aicad help BallBearingSpec`). `aicad catalog` alone lists the hardware kinds, each with a query to try.
- **Run only the checks you are working on.** `aicad build FILE --only PREFIX,...` runs only the checks whose names start with one of the prefixes, and `--skip PREFIX,...` leaves some out: `--only tip_ok`, `--skip reach,turns`. Such a build is partial and never a pass, so build the whole file once a batch of edits is done. `aicad test` takes them too.
- **Time limits.** A build stops after 600s unless you give `--timeout SECONDS`. `inspect`, `measure` and `render` run no checks, so they take seconds: settle each edit with them, and build at checkpoints (`aicad skill designing-an-object when-to-build.md`).
- **Keep builds under 5 minutes where you can.** A longer wait lets the prompt cache expire, and the whole context is written again. Run a build that must take longer in the background.
- `--no-skills` leaves the skills block out of `aicad build` and `aicad test`; no other command takes it.

## The shell: bash on Linux

Commands run in bash with GNU tools. Run a long build in the background and wait for it; don't loop on `sleep`. `aicad measure` takes several expressions, `aicad inspect` one path: `aicad measure FILE "bbox(base)" "mass(base)"` answers both from one build. Another job may be using the CPU, so builds can be slower than their stated times.

## The report

When done, give your report as your final message, in four sections:
1. What I built: what you changed and why, the forces and tolerances you chose and their sources, the tip's deflection along each axis as aicad gave it (or as you worked it out), what the dial readings told you, the lowest resonance against the tooth-passing frequency, and the numbers aicad checked.
2. Stuck points, each with what you wanted, what you had to do instead, and what would have helped.
3. Commands that failed.
4. Renders, saved inside the project under `renders/`.
