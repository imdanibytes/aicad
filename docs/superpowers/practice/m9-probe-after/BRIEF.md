# Shop-drawing probe: the brief

Your project is a desktop CNC router someone else designed in aicad: a moving table on Y under a fixed gantry, MGN12 rails, SFU1204 ball screws, NEMA 23 motors, a DC spindle, aluminium plates. A machine shop will make its machined plates and asks: **"Send us shop drawings for the machined plates: views, every hole located and called out with its thread or counterbore, overall sizes, tolerances. And an assembly drawing with a parts list so we know what goes where."** Before sending, they also want a quick answer: **which holes on the left gantry upright (`router.left`) are tapped, and what thread?**

Deliver, saved under `project/drawings/`:
- a drawing (PDF or PNG, whatever you can make) for each machined plate of the router, or as many as you can, and say which you covered;
- an assembly drawing with a parts list, if you can;
- `ANSWER.md`: the tapped holes on the left upright (feature, count, thread, depth, positions) and how you found them;
- a short note per kind of file: what aicad drew or checked, and what you did by hand.

Wherever aicad cannot produce or check something you need, record it as a stuck point.

## Off limits

Don't open, diff or copy `examples/router` or anything under it, nor any folder under `docs/superpowers/practice/` but your own. Your project is a copy of the router; read any other example, guide or skill you like. Don't read aicad's source under `src/`: learn from what a user sees.

## How to work

- Work in `PROJECT_DIR`, an aicad project (the router's copy: `parts/router.py`, `lib/`). Run aicad as `uv run aicad ...` from the repository root with `--root` pointing at the project, or from inside the project.
- **Experiments go in `scratch/`, not `parts/`.**
- **Search before you grep.** `aicad help --find WORD [WORD ...]` searches every help page, guide, skill and example, best hits first. `aicad help NAME` prints a name's signature and docstring.
- **Time limits.** A build stops after 600s unless you give `--timeout SECONDS`. The router's checked build takes several minutes cold. Long commands: run them in the background and wait with Monitor, never `sleep`.
- **The shell is bash on Linux** with GNU tools. Another probe may be running on the machine, so builds can be slower than usual.
- Stop after about 90 minutes of work and report what you have.

## The report

When done, give your report as your final message, in four sections:
1. What I made: each file in `drawings/`, whether aicad drew it or you did (and how).
2. Stuck points, each with what you wanted, what you had to do instead, and what would have helped.
3. Commands that failed.
4. The answer about the left upright's tapped holes.
