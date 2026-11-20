# This repository

The source tree's layout and how to run the tests. [Back to the README](../../README.md#documentation)

```
src/aicad/
  core/          Part, Assembly, params and units, sketches, features, datums, patterns (pure Python)
  refs/          face tags and face sets (pure Python)
  kernel/        the only code that imports OpenCascade: evaluation, lints, checks, card rules, measure, query, render,
                 export
  catalog/       bolts, heat-set inserts, bearings, shafts, panel parts, connectors, battery contacts, wood screws;
                 clearance(), insert_hole(), fit()
  hole/          the hole vocabulary: hole.clearance, tapped, pilot, insert, bore, panel; their checks (pure Python)
  cards/         the spec cards (VESA, NEMA WD 6, ISO 1222, Arca, cells, wood screws, timber, NEMA motors, Gridfinity):
                 sourced values, helpers, rules and conventions, and the machinery under them (pure Python)
  kits/          the wood kit and Plug: joints and openings recorded as cuts (pure Python)
  skills/        the skills (SKILL.md, aicad.toml, resources, an example each) and their loader (pure Python)
  guides/        the M2c design guides, deprecated (pure Python)
  _build.py      aicad.build(): record, evaluate, lint, check, run the card rules
  project.py     loading part files, overrides
  profile.py     project.toml's core sections; settings.py: the contract of a kit's section; process.py: the
                 processes, their hooks, the materials
  cache.py       the build cache
  worker.py      the build worker process; client.py talks to it
  actions.py     the actions the CLI and the worker serve
  reference.py   aicad help features and aicad help frames
  cli.py         the aicad command
  mcp_server.py  aicad mcp serve --stdio; prompts.py: its prompts (pure Python)
.claude-plugin/  the Claude Code plugin and marketplace
examples/        a wall bracket, an enclosure, a bookshelf, a knob, a gearbox, a slide, a stage, a plotter axis
tests/           uv run pytest -q
docs/            the guides (docs/guide/), the design spec, the milestone plans, the renders
```

Run the tests with `uv run pytest -q`. The `crash` tests deliberately crash OpenCascade in a worker subprocess; the worker exits quietly on a fatal signal, so no macOS crash reporter opens. The long random fuzz run is `uv run pytest tests/kernel/test_fuzz_ops.py -k random --hypothesis-profile=fuzz`; a native crash there prints its stack and stops the run with the signal's number as exit code (11 for SIGSEGV), again without the crash reporter.

The scale budgets (M6c, for developers) live in `tests/budgets/` with the `budget` marker (and `slow`): `uv run pytest tests/budgets -m budget -s` times `examples/machine_scale` (the median of 3 runs, each command a fresh `aicad` subprocess on a copy with empty caches: the cold build, the warm build after a one-leaf edit, the 3-view render, the root `inspect`'s and the build text's bytes, `export --format step`'s time and bytes). The fixture always meets the absolute budgets (a cold build in 90s or less, a warm one-leaf edit in 5s, the render in 10s, the root `inspect` in 9,000 bytes); every measurement fails at more than 2x this machine's baseline in `tests/budgets/baselines.json`, by hostname, and a machine without baselines skips that check with its numbers printed. The router's cold build and render take minutes and run only with `AICAD_BUDGETS=router`. `uv run python tools/budgets.py` prints this machine's numbers against its baselines (`--router` adds the router's); `--record` writes its entry, which the merge does on theaiserver, where the full suite runs.
