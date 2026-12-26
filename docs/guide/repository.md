# This repository

The source tree's layout and how to run the tests. [Back to the guide](README.md)

```
src/aicad/
  core/          Part, Assembly, params and units, sketches, features, datums, patterns (pure Python)
  refs/          face tags and face sets (pure Python)
  kernel/        evaluation, lints, checks, card rules, measure, query, render, export: the code that imports
                 OpenCascade (a package or kit keeps its own in a kernel/ folder of its own)
  kit/           the Kit contract and its registry; one *_section.py per section a kit declares (processes,
                 materials, settings, traits, relations, catalogue)
  kits/          the domain kits (mech, structure, grown, wiring, wood, sheet, cut, weld, formed, cast, forge, mould, composite, flow, overload, circuit, slicing, toolpath, aero, wing, propeller, cabinet, ...),
                 each registered through the one Kit contract, its help in help.toml beside its code; builtin_kits/ lists them
  analysis/      the analysis layer: analyses as plugins
  materials/     the materials registry; process.py: the processes and their hooks;
                 steps.py: the steps a part is made in, one process after another
  catalog/       bolts, heat-set inserts, bearings, shafts, panel parts, connectors; clearance(), insert_hole(), fit()
  library/       the parts catalog over every source of parts (aicad help catalog); catalogue_search.py: one search over
                 every catalogue
  fastener/      any standard screw, bolt, nut or washer, made from its standard's table
  parts/         bought-in parts: the joining hardware every process uses
  hole/          the hole vocabulary: hole.clearance, tapped, pilot, insert, bore, panel; their checks
  thread/        threads: metric, inch and pipe
  cards/         the spec cards (VESA, NEMA, ISO 1222, Gridfinity, ...): sourced values, rules and conventions
  strength/      the materials' strength, sections, the frame solver, screw joints and published loads (the checks on
                 them are the structure kit); mechanism/: the mechanism engine
  drawing/       shop drawings: views, dimensions, tolerances, the sheet writers
  fab/           the fab pack's records and rows; sim/: simulation mode
  skills/        the skills (SKILL.md, aicad.toml, resources, an example each) and their loader
  _build.py      aicad.build(): record, evaluate, lint, check, run the card rules
  project.py     loading part files, overrides
  profile.py     project.toml's core sections; settings.py: the contract of a kit's section
  cache.py       the build cache
  worker.py      the build worker process; client.py talks to it
  jobs.py        runs in the background (aicad run --async); whole.py: files several processes write, whole and in turn
  actions.py     the actions the CLI and the worker serve
  cli/           the aicad command; run_command.py, jobs_command.py, feedback_command.py: aicad run, jobs, feedback
  help/          aicad help: the topic pages, the name pages, the kits' help files, --find
  mcp_server.py  aicad mcp serve --stdio; prompts.py: its prompts
.claude-plugin/  the Claude Code plugin and marketplace
examples/        example projects, from a wall bracket and a knob to the router, the engine and the bridge (examples.md)
tests/           one folder per area (its pytest marker), tests/occt/ for the OpenCascade repro tests,
                 tests/examples/ for each example's end-to-end test and golden, and the tests that read a whole example
tools/           affected_tests.py, test_map.py, budgets.py and the other developer tools
docs/            the guides (docs/guide/), the OpenCascade issue catalog (occt-issues.md) and the sources the code
                 cites (sources/)
```

Run the tests your change can affect with `uv run python tools/affected_tests.py --run`, and the full suite with `uv run pytest -n auto --dist loadfile --record-deps` before a merge; [CONTRIBUTING.md](../../CONTRIBUTING.md#running-the-tests) covers the markers, the test map and the rules for tests. The `crash` tests deliberately crash OpenCascade in a worker subprocess; the worker exits quietly on a fatal signal, so no macOS crash reporter opens. The long random fuzz run is `uv run pytest tests/kernel/test_fuzz_ops.py -k random --hypothesis-profile=fuzz`; a native crash there prints its stack and stops the run with the signal's number as exit code (11 for SIGSEGV), again without the crash reporter.

The scale budgets (M6c, for developers) live in `tests/budgets/` with the `budget` marker (and `slow`): `uv run pytest tests/budgets -m budget -s` times `tests/fixtures/machine_scale` (the median of 3 runs, each command a fresh `aicad` subprocess on a copy with empty caches: the cold build, the warm build after a one-leaf edit, the 3-view render, the root `inspect`'s and the build text's bytes, `export --format step`'s time and bytes). The fixture always meets the absolute budgets (a cold build in 90s or less, a warm one-leaf edit in 5s, the render in 10s, the root `inspect` in 9,000 bytes); every measurement fails at more than 2x this machine's baseline in `tests/budgets/baselines.json`, by hostname, and a machine without baselines skips that check with its numbers printed. The router's cold build and render take minutes and run only with `AICAD_BUDGETS=router`. `uv run python tools/budgets.py` prints this machine's numbers against its baselines (`--router` adds the router's); `--record` writes its entry, which a maintainer does on the machine that runs the full suite before a merge, and only when the host or a deliberate cost change calls for it.
