# aicad

AI-native parametric CAD for 3D printing, in Python on OpenCascade.

A part is a Python class, much like a PyTorch `nn.Module`: typed, unit-aware params, and a `build()` that records features by assigning them to `self.<name>`. Every feature, face and port gets a stable dotted path (`bracket.base.top`), so an AI can name what it means without inventing IDs. A build never raises for a modelling mistake. It returns diagnostics (errors, printability lints) and the results of the part's own `checks()`, as text and as JSON. The CLI and an MCP server give an AI agent the same tools: build, inspect, measure, query, render, export and the hardware catalog.

The design is in [docs/superpowers/specs/2026-09-26-aicad-design.md](docs/superpowers/specs/2026-09-26-aicad-design.md).

## Install

aicad needs Python 3.12 or later and [uv](https://docs.astral.sh/uv/).

```sh
uv sync               # the library and the aicad CLI
uv sync --extra mcp   # plus the MCP server (the official mcp SDK)
```

## A part

```python
from aicad import M3, Bolt, Box, Fillet, Holes, Length, Part, build, check, clearance, min_wall, mm


class Bracket(Part):
    width: Length = 40 * mm
    wall: Length = 3 * mm
    bolt: Bolt = M3

    def build(self):
        self.base = Box(self.width, 20 * mm, self.wall)
        self.upright = Box(self.width, self.wall, 30 * mm).on(self.base.top, offset=(0 * mm, 10 * mm - self.wall / 2))
        self.corner = Fillet(2 * mm, edges_between=(self.upright.front, self.base.top))
        self.mount = Holes(clearance(self.bolt), at=[(-12 * mm, -3 * mm), (12 * mm, -3 * mm)]).through(self.base.top)
        self.port("shelf", self.upright.front)

    def checks(self):
        yield min_wall()
        yield check("fits the printer bed", self.width < 200 * mm)


print(build(Bracket()))
print(build(Bracket(wall=0.5 * mm)))
```

`clearance(M3)` comes from the hardware catalog: the ISO 273 hole plus the printer's clearance allowance. The second build is too thin:

```
ok — 2 checks passed
bracket.py:17  bracket  FAIL     min_wall   thinnest wall is 0.5mm (in bracket), expected >= 0.8mm
bracket.py:10  bracket  warning  thin-wall  wall between bracket.base.top and bracket.base.bottom is 0.5mm thick (min 0.8mm; heuristic: opposite flat faces)
bracket.py:11  bracket  warning  thin-wall  wall between bracket.upright.back (+1) and bracket.upright.front is 0.5mm thick (min 0.8mm; heuristic: opposite flat faces)
FAILED — 1 failed check, 1 check passed, 2 warnings
```

The examples are fuller:

- [examples/wall_bracket.py](examples/wall_bracket.py) is a single file, with catalog screws and heat-set inserts.
- [examples/enclosure/](examples/enclosure/) is a project: a case with standoffs and blind insert holes, a lipped lid, and a PCB mated in. Its checks use `fits` and `no_interference`.

## A project

```
my-enclosure/
  project.toml      # the printer: nozzle, min wall, max overhang, build volume, fits, material
  parts/
    enclosure.py    # one top-level part per file; plain imports between files
    pcb.py
  out/              # renders and exports (gitignore it)
  .aicad/cache/     # the build cache (gitignore it)
```

A file that defines several parts names the one to build with `__main_part__ = Enclosure`, or the target picks one: `parts/enclosure.py:Lid`.

## The CLI

```sh
uv run aicad build   parts/enclosure.py                 # part tree, diagnostics, checks
uv run aicad inspect parts/enclosure.py enclosure.lid   # params, ports, features with source lines
uv run aicad measure parts/enclosure.py "distance(enclosure.pcb.board.bottom, enclosure.case.standoff1.top)"
uv run aicad query   parts/enclosure.py "faces(enclosure.lid, normal=-z)" --render
uv run aicad render  parts/enclosure.py --views iso,top --section xz:0 --labels
uv run aicad export  parts/enclosure.py --format stl --part lid      # refused while errors remain
uv run aicad catalog nut                                # hardware dimensions and hole sizes
uv run aicad test    examples/enclosure                 # every parts/*.py; exits 1 on any failure
```

The commands that build also take `-o KEY=VALUE` (a what-if override such as `-o enclosure.wall=3mm`, with no file edits), `--root DIR`, `--debug` and `--json`. Images and exports go to `<root>/out/`, or to `--out DIR`.

## Use with Claude Code

```sh
claude mcp add aicad -- uv run --project /path/to/aicad --extra mcp aicad mcp serve --stdio
```

Run this from your CAD project, or pass `root` to the tools. The server finds the project root from the `file` argument or from its own working directory, which `--project` leaves alone (`--directory` would change it to the aicad repo). The equivalent `.mcp.json`:

```json
{
  "mcpServers": {
    "aicad": {
      "command": "uv",
      "args": ["run", "--project", "/path/to/aicad", "--extra", "mcp", "aicad", "mcp", "serve", "--stdio"]
    }
  }
}
```

The server has one tool per CLI command (`build`, `inspect`, `measure`, `query`, `render`, `export`, `catalog`, `test`). Each tool returns the CLI's text form and its JSON as structured content, and `render` also returns PNG images.

## This repository

```
src/aicad/
  core/          Part, params and units, features, the feature graph (pure Python)
  refs/          face tags and face sets (pure Python)
  kernel/        the only code that imports OpenCascade: evaluation, lints, checks, measure, query, render, export
  catalog/       bolts, heat-set inserts, bearings; clearance(), insert_hole(), fit()
  _build.py      aicad.build(): record, evaluate, lint, check
  project.py     loading part files, overrides
  cache.py       the build cache
  worker.py      the build worker process; client.py talks to it
  actions.py     the actions the CLI and the worker serve
  cli.py         the aicad command
  mcp_server.py  aicad mcp serve --stdio
examples/        a wall bracket, an enclosure project
tests/           uv run pytest -q
docs/            the design spec and the milestone plans
```

Run the tests with `uv run pytest -q`. The opt-in `-m crash` tests deliberately crash OpenCascade in a subprocess, and on macOS that opens the crash reporter.
