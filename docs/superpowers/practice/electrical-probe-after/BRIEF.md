# Electrical probe: the brief

aicad at the W3 branch `db76df8`, 2026-10-24. The electrical-parts after-probe: the same brief and starting project as its baseline (the router as it was on master `2e53f0f`), run on the milestone's aicad.

Your project is a desktop CNC router someone else designed in aicad: a moving table on Y under a fixed gantry, 300 x 300 x 80mm of travel, MGN12 rails, SFU1204 ball screws on BK10/BF10 supports, three NEMA 23 steppers (StepperOnline 23HS22-2804S, 2.8A) on 48V drivers, a 52mm 500W 48V DC spindle with an ER11 collet, an MKS DLC32 controller board on a printed tray, cables in drag chains held by catalogue clips. It builds, and its motions, drives, stiffness, feet and cables check. Nobody has built one yet, and its electrical side is unfinished. Your job is to **finish its electrics** so that it could be wired and switched on:

- **Homing:** a limit switch on each axis (X, Y and Z), placed on the frame where the moving part trips it at one end of its travel and before anything hits a hard stop, and each wired back to the controller.
- **Power:** a power supply for the motors' drivers and the spindle, and the spindle's speed controller, each a part placed in the machine (on the base or the tray) and in its parts list.
- **Sizing:** show the supply is big enough for the loads it feeds, with the margin you chose and why.
- **Ratings:** show every cable carries its current through every terminal, connector and conductor it passes, end to end. Today the spindle's 10.4A runs through ferrules the build reports as "not checked".

Check what you can with aicad, and say for each claim whether aicad checked it or you worked it out yourself.

Render it at two poses (all axes at one end, then the other) with the switches visible.

Wherever aicad cannot model or check something you need, record it as a stuck point.

## Off limits

Don't open, diff or copy `examples/router` or anything under it, nor `docs/superpowers/practice/electrical-probe-*` other than your own folder. Your project is a copy of the router; read any other example, guide or skill you like.

## How to work

- Work in `docs/superpowers/practice/electrical-probe-after/project/`, an aicad project (the router's copy: `parts/router.py`, `lib/`). Run aicad as `uv run aicad ...` from the repository root (`/home/claude/probe-after`), with `--root` pointing at the project, or from inside the project.
- **Experiments go in `scratch/`, not `parts/`.** `aicad test` builds every file in `parts/`, so a trial part there fails the test or adds noise to it. Keep trial parts, sweeps and scripts in `project/scratch/` and build them by path: `aicad build scratch/try.py`.
- **Search before you grep.** `aicad help --find WORD [WORD ...]` searches every help page, guide, skill and example, best hits first. `aicad help NAME` prints a name's signature, docstring and fields (`aicad help mech.Swing`, `aicad help BallBearingSpec`). `aicad catalog` alone lists the hardware kinds, each with a query to try.
- **Run only the checks you are working on.** `aicad build FILE --only PREFIX,...` runs only the checks whose names start with one of the prefixes, and `--skip PREFIX,...` leaves some out: `--only cables_ok`, `--skip reach,turns`. Such a build is partial and never a pass, so build the whole file once a batch of edits is done. `aicad test` takes them too.
- **Time limits.** A build stops after 600s unless you give `--timeout SECONDS`. `inspect`, `measure` and `render` run no checks, so they take seconds: settle each edit with them, and build at checkpoints. The router's full build takes a few minutes on this machine; run it in the background and wait for it with Monitor rather than `sleep`.
- **Keep builds under 5 minutes where you can.** A longer wait lets the prompt cache expire, and the whole context is written again.
- `--no-skills` leaves the skills block out of `aicad build` and `aicad test`; no other command takes it.

## The shell: bash on Linux

Commands run in bash with GNU tools. `aicad measure` takes several expressions, `aicad inspect` one path: `aicad measure FILE "bbox(base)" "mass(base)"` answers both from one build. Don't touch anything outside `/home/claude/probe-after`.

## The report

When done, give your report as your final message, in four sections, and also save it as `project/REPORT.md`:
1. What I built: the parts (made and bought), how they are placed and wired, and the numbers aicad checked.
2. Stuck points, each with what you wanted, what you had to do instead, and what would have helped.
3. Commands that failed.
4. Renders, saved inside the project under `renders/`.
