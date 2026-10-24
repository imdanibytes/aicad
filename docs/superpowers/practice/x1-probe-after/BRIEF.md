# Exploded-view probe: the brief

aicad at x1 8891ea9 (the X1 after-probe), 2026-10-24.

Your project is a desktop CNC router someone else designed in aicad: a moving table on Y under a fixed gantry, MGN12 rails, SFU1204 ball screws on BK10/BF10 supports, NEMA 23 motors, a DC spindle in a clamp, cables in drag chains. A friend is going to build it and asks: **"Show me how this thing goes together, the Z axis first and then the whole machine."** They want pictures they can follow at the bench: each part pulled away from where it sits, in the direction it goes on, with the order the parts go on.

Deliver, saved under `project/assembly/`:
- an exploded picture of the Z axis (`router.x.z`), with the order its parts go on readable from the picture or right beside it;
- an exploded picture of the whole machine;
- a short note per picture: what aicad drew or checked, and what you did by hand.

Use the router at the pose `-o x_pos=150mm -o y_pos=-150mm -o z_pos=-40mm`.

Wherever aicad cannot produce or check something you need, record it as a stuck point.

## Off limits

Don't open, diff or copy `examples/router` or anything under it, nor any other folder under `docs/superpowers/practice/` but your own. Your project is a copy of the router; read any other example, guide or skill you like. Don't read aicad's source under `src/`: learn from what a user sees.

## How to work

- Work in `docs/superpowers/practice/x1-probe/project/`, an aicad project (the router's copy: `parts/router.py`, `lib/`). Run aicad as `uv run aicad ...` from the repository root with `--root` pointing at the project, or from inside the project.
- **Experiments go in `scratch/`, not `parts/`.**
- **Search before you grep.** `aicad help --find WORD [WORD ...]` searches every help page, guide, skill and example, best hits first. `aicad help NAME` prints a name's signature and docstring.
- **Time limits.** A build stops after 600s unless you give `--timeout SECONDS`. `inspect`, `measure` and `render` run no checks, so they take seconds. Long commands: run them in the background and wait with Monitor, never `sleep`.
- **The shell is bash on Linux** with GNU tools. Another probe may be running on the machine, so builds can be slower than usual.

## The report

When done, give your report as your final message, in four sections:
1. What I made: each file in `assembly/`, whether aicad drew it or you did (and how).
2. Stuck points, each with what you wanted, what you had to do instead, and what would have helped.
3. Commands that failed.
4. Anything about the machine's assembly a builder would trip over.
