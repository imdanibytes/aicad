# When to build

`aicad build` answers one question: does the design pass? It runs every
check whose inputs changed, and on a machine the checks take most of its
time. A question about shape or placement has a faster answer, and so does
a question about one kind of check: `--only` and `--skip` run some checks,
a partial build that is never a pass. Build at checkpoints, not after every
edit.

## What each command costs

Wall time of `uv run aicad ...` in `examples/plotter` (56 parts, 145
checks) and `examples/router` (68 parts, 156 checks), on an Apple M4 Max
shared with other agents' builds (aicad at 4e9a5047, 2026-10-13; the
router's `build` rows again on 2026-10-14, after `reach` was made faster,
with W1's cables: 250 checks). Cold:
an empty `.aicad/cache`. Cached: the same command again, nothing changed.

| command | plotter: cold, cached | router: cold, cached |
|---|---|---|
| `inspect parts/X.py` | about 4s, 1s | about 6s, 1s |
| `measure parts/X.py "..."` | about 4s, 1s | about 6s, 1s |
| `render parts/X.py --no-checks` | about 5s, 2s | about 7s, 2s |
| `build` of one axis alone | about 2s, 1s | about 6s, 1s |
| `build parts/X.py`, the whole machine | about 47s, 1s | about 48s, 1s |
| `build` of the machine after a one-line edit | about 4s to 45s | about 2s to 30s |
| `build` of the axis alone after a one-line edit | about 3s | about 5s |

Where the time goes: the plotter's cold build spends about 45s of its 49s
in the checks (the strokes' sweeps, `holds`, `belt_ok`) and about 2s
making the geometry; the router's spends about 40s of its 45s in the
checks (the slides' sweeps about 30s, `reach` about 8s) and about 4s on
the geometry.

The cache keeps each part's geometry and each check's result. A check
reads the whole tree of the part whose `checks()` declares it: it runs
again when anything in that tree changed (a shape, a place, a hole, a
slide's range) or its own declaration did, and is replayed otherwise. The
making rules (`thin-wall`, `cnc-*`, `turn-*`, ...) read one part each: a
build reads the parts that changed and keeps the findings of the rest. A
comment or a moved line changes nothing: no check or making rule runs
again, and each kept result says the line as it is now. So
an edit inside `checks()` runs only the checks it changed, and an edit to
one part runs the checks of the assemblies that hold it. Measured on the
same machine, busier, before `reach` was made faster (aicad at 559cce96,
2026-10-14: a cold build there took 77s for the plotter, 112s for the
router):

- changing one number in the plotter's own `checks()` (a `reach`'s pose)
  ran that one check and replayed 140: about 4s;
- changing a `screw_fits` length in the router's `checks()`: about 2s;
  changing its `turns`' allowance ran that sweep of all three axes alone:
  about 26s;
- widening the router's controller tray ran the router's own checks (they
  read the whole machine) and the tray's, 29, and replayed the three
  stages' 121: about 39s;
- raising the plotter's pen sleeve's collar 0.5mm in `lib/axis.py` ran the
  pen axis' checks and the plotter's own (its strokes, `holds` and
  `belt_ok` read every part), 79, and replayed the bed axis' and the
  base's 62: about 73s, nearly as long as cold.

A sub-assembly's own checks are replayed while you edit elsewhere; a
machine's own checks read every part, so an edit to any part runs them.

Bigger machines take minutes a build. Two rebuilds are free: one with
nothing changed (about 1s: the results are replayed, failures too), and
one after undoing an edit (about 1s: the old results are still cached).
The results are cached by source, not by the environment: a part file that
reads an environment variable is served stale results when only the
variable changes (a probe got "ok — 60 checks passed" in 1.1s for another
`ONLY=`). Vary a build with `-o` overrides, and choose its checks with
`--only` and `--skip`.

## Which command answers which question

| question | command |
|---|---|
| what parts, ports, loads and params it has | `aicad inspect FILE`, or `aicad inspect FILE PATH` for one part |
| how big, how far apart, where a face or hole is | `aicad measure FILE "distance(a, b)" "bbox(x.carriage)"` |
| which way up, how it looks, what is in the way | `aicad render FILE --no-checks` (`--views`, `--section xz:0`) |
| where it is at a pose (the carriage at the end of its travel) | `measure` or `render` with `-o x_travel=60mm` |
| do the checks of one kind pass (the cable rules, after editing the cables) | `aicad build FILE --only cables_ok` (partial) |
| does the part I changed pass, and its joints | `aicad build FILE` |
| does it all pass: strokes, holds, reach, wiring | `aicad build FILE --level fast` |

`inspect`, `measure` and `render` make the geometry and run the lints, but
not the checks: they answer in seconds, cold, cached or just after an
edit (a `measure` of the plotter took about 4s after moving the clip).
One `measure` takes several expressions from one build. A pose given by
`-o` fails the checks by design, so ask about it with `measure` or
`render`.

## Run some checks: --only and --skip

`aicad build FILE --only cables_ok,turns` runs only the checks (and spec
card rules) whose names start with one of the prefixes; `--skip reach` runs
all but those (MCP: `only="cables_ok,turns"`, `skip="reach"`). A check's
name is what the build's rows show: `reach(tray.screws)`,
`screw_fits(M5x12)`, `holes: under seat`, a `check("...")`'s own text;
`--checks` lists every one. A prefix that starts no name is refused
(`unknown-check`, no check run), and the message lists the prefixes the
names do start with, with counts. The geometry and the lints still build
whole: the time saved is the checks left out.

Wall time of `aicad build parts/router.py --no-skills` in `examples/router`
(68 parts, 156 checks), from an empty `.aicad/cache` and again with its
geometry cached, on the same shared Apple M4 Max (aicad at 502397ec,
2026-10-13):

| command | cold | geometry cached |
|---|---|---|
| every check | about 94s | about 75s |
| `--skip reach`: 116 of 156 checks | about 31s | about 24s |
| `--only turns`: 4 of 156 checks, the axes' sweeps | about 28s | about 24s |
| `--only` a prefix no check's name starts with | refused, about 6s | |

The 40 `reach` checks are about 57s of the full build's 86s of checks, and
the four `turns` sweeps about 22s: a build that runs them takes at least
that.

Such a build is partial, never a pass, whatever ran: its counts line says
`partial — 4 of 156 checks run (--only cables_ok), 4 checks passed`
(`FAILED — ...` when one fails), its JSON's `ok` is false, and it exits 3
when what ran passed. A partial build is not stored as the build's
results, so each runs its checks again. Use it between checkpoints, for
the checks an edit is about (the cable rules while wiring, `--skip reach`
while the reach checks are not in question), and build in full at each
checkpoint: the Check's `checks-pass` needs a full build. `aicad test`
takes them too and is then never ok. `--on PATH,...` (MCP `on=`) keeps
the checks declared on those parts and below, partial too.

## Check levels: edit while working, heavy at the end

Check a design as software is tested: what you just changed after each
edit, how the parts work together when a group of them is done, everything
exactly at the end.

| when | software's name | run |
|---|---|---|
| after each edit | unit tests | `aicad build FILE`: the checks about the part you changed and its joints |
| a sub-assembly is finished | integration tests | `aicad build FILE --on SUBASSEMBLY --level medium` |
| a group of changes to the machine is done | system tests, a quick look | `aicad run check` (`--level medium`) |
| before calling it done | system tests | `aicad run verify` (`--level heavy`) |
| it passes, and you want to trust that | mutation tests | `aicad mutate FILE`: small breaks in a copy; a silent one is a check that is missing |
| other sizes of it will be made | fuzzing | `aicad fuzz FILE`: other parameter values in a copy, and the smallest change that fails |
| the first one is made | canary tests | `aicad canary FILE --out SHEET.toml`: what to read on it and in what order, then what the readings say |

`aicad build` runs at `edit`: each check about one part (a wall, a hole) or
one joint (a fit, a screw, a clearance between two parts). A check about a
whole assembly (a motion, stiffness, a belt, the wiring) does not run. It
has not passed either: the line under the counts names each as out of date
or never run, under `fast`, with the command that runs it. `--level fast`
runs every check in its cheap, coarse form.

A failure at any level is real: fix it at once. A pass says only that
nothing was found at that level, and the counts line says which (`ok — 133
checks passed at edit`). Only a heavy pass, with the full sweeps,
`build_order` and the analyses, is a pass of the design (`aicad help
levels`). A heavy run on a large model takes minutes: run it in the
background and keep working at edit.

## Build a sub-assembly in its own file

Anything the machine places as one `Assembly` (an axis, a carriage and its
drive, a gearbox) goes in its own module, with its own checks (its drive,
its screws, its fits), and builds alone while you design it: `aicad build
lib/stage.py` (a module ending `__main_part__ = Stage`) or `aicad build
lib/axis.py:PenAxis` (one class of a module). The plotter's pen axis
builds in about 2s against about 47s for the plotter; the router's stage
in about 6s against about 48s. Keep it in `lib/`, as the examples do:
`aicad test` builds every file in `parts/`.

A sub-assembly alone checks only itself: the machine's checks (the strokes
of several axes, `holds` through the base, `reach` past the other axes)
run only in the machine's build. An edit to a class two sub-assemblies
share changes both: moving that belt clip in the `Carriage` class still
passed the pen axis alone, then failed an insert's wall in the bed axis'
carriage in the plotter's build. After such an edit, build each
sub-assembly that uses the class, or the machine.

## Full builds at checkpoints

Build the whole machine:

- when a sub-assembly is finished, passes alone, and is placed;
- when a batch of related edits is done (the clips, a joint's screws, a
  part's holes), not after each one;
- before `aicad export` or `aicad compare` (both build and check anyway);
- at the end, for the Check's `checks-pass`: `aicad run verify`, the
  project's target at `--level heavy` (never a partial build: no `--only`,
  `--skip` or `--on`; `aicad help tasks`). It is long, so start it as a
  job when the design is ready, `aicad run verify --async`, carry on at
  edit, and read it with `aicad jobs wait` (`aicad help jobs`).

Between checkpoints, settle each edit with `measure` or `render`: whether
a moved clip clears its neighbour is a `measure` (about 4s), not a build
(about 45s: the clip's axis and the machine's own checks run again).

## Read every failure, then fix them as a batch

One build reports every failure: each error, each failed check (what it
measured, what it needs), each warning. Read the whole reply before you
edit. Fix every failure you can, confirm each fix that is a size or a
position with `measure` or `render`, then build once. Fixing one failure
per build costs a full build each.

## Run a long build in the background

A machine's build takes a minute or more and prints nothing until it
ends (the plotter's output was still empty 12s in). Start it in the
background (your shell tool's background mode, or the shell's `&` with its
output sent to a file) and read its output once, when it has ended:
checking on it every few seconds costs a call each time and shows nothing
new. Meanwhile do the work that does not need its answer: the docstring,
the next sub-assembly's shape, a `measure` or a `render`.

Its answer is for the files as they were when it started. A clip moved
12s into a plotter build was not in its answer (it passed); the next
build failed on it. Build again after any edit made while one ran.

A build stops after 600s with `kernel-timeout`; `--timeout 0` lifts the
limit.
