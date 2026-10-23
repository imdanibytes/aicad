# Fab pack probe: the brief

aicad at master `07c99c77`, 2026-10-23. The F1 baseline: a fresh run on master before F1, the same brief and starting project as F1's after-probe.

Your project is a desktop CNC router someone else designed in aicad: a moving table on Y under a fixed gantry, 300 x 300 x 80mm of travel, MGN12 rails, SFU1204 ball screws on BK10/BF10 supports, NEMA 23 motors, a 52mm DC spindle with an ER11 collet, 6061 plates machined by a send-out shop, cables in drag chains held by catalogue clips. It builds, and its motions, drives, stiffness, feet and cables check. Nobody has built one yet. Your job is the **fab pack**: everything a builder needs to order the parts, have the plates made, cut the extrusions and wires, and put the machine together.

The pack, saved under `project/fab/`:
- **A bill of materials:** every bought item, by designation or part number, with its quantity, and every made part, with its process, material and stock size. Screws, nuts, washers, T-nuts and inserts included, each with a stock length.
- **Files for the shop:** a STEP file for each machined plate and an STL for each printed part, named so a shop can match them to the BOM; and a STEP of the whole machine that opens in FreeCAD with its parts named.
- **Hole tables:** for each machined plate, each hole's position, size and kind (clearance, tapped with its thread and depth, counterbored), as a shop would read them off a drawing.
- **A cut list:** extrusion lengths with their end machining, and the cables with their cut lengths and terminals.
- **A build order:** numbered steps, each saying what goes on and which screws are driven, in an order where every screw is reachable at its step.

Check what you can with aicad, and say for each file whether aicad wrote it or you did.

Wherever aicad cannot produce or check something you need, record it as a stuck point.

## Off limits

Don't open, diff or copy `examples/router` or anything under it, nor `docs/superpowers/practice/fab-probe-*` other than your own folder: they answer part of this brief. Your project is a copy of the router; read any other example, guide or skill you like.

## How to work

- Work in `docs/superpowers/practice/fab-probe-baseline/project/`, an aicad project (the router's copy: `parts/router.py`, `lib/`). Run aicad as `uv run aicad ...` from the repository root, with `--root` pointing at the project, or from inside the project.
- **Experiments go in `scratch/`, not `parts/`.** `aicad test` builds every file in `parts/`, so a trial part there fails the test or adds noise to it. Keep trial parts and scripts in `project/scratch/` and build them by path.
- **Search before you grep.** `aicad help --find WORD [WORD ...]` searches every help page, guide, skill and example, best hits first. `aicad help NAME` prints a name's signature, docstring and fields. `aicad catalog` alone lists the hardware kinds, each with a query to try.
- **Run only the checks you are working on.** `aicad build FILE --only PREFIX,...` runs only the checks whose names start with one of the prefixes, and `--skip PREFIX,...` leaves some out. Such a build is partial and never a pass. `--brief` shortens a build's report.
- **Time limits.** A build stops after 600s unless you give `--timeout SECONDS`. `inspect`, `measure` and `render` run no checks, so they take seconds. The router's full build takes a few minutes on this machine; run it in the background and wait for it with Monitor rather than `sleep`.
- **The shell is bash on Linux** with GNU tools. Another long job (the test suite) is running on the machine, so builds are slower than usual: that is not your problem to fix.

## The report

When done, give your report as your final message, in four sections:
1. What I made: each file in `fab/`, whether aicad wrote it or you did (and how), and the numbers aicad checked.
2. Stuck points, each with what you wanted, what you had to do instead, and what would have helped.
3. Commands that failed.
4. Anything in the design you found that a builder would trip over.
