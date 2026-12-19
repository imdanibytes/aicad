<h1 align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/logo/aicad-dark.svg">
    <img alt="aicad" src="docs/images/logo/aicad-light.svg" width="340">
  </picture>
</h1>

aicad is parametric CAD in Python, built on OpenCascade, for designs an AI agent writes and a person builds. A part is a Python class that says what it is made of and how it is made: 3D printed, machined, cut from sheet, moulded, wound, or joined from wood. aicad builds it, checks it against the rules of that process and against the part's own stated checks, and writes what a workshop needs: STEP and STL files, drawings, a bill of materials with every screw's length, hole tables, a cut list and a build order. A build never raises for a modelling mistake; it returns diagnostics that name the face, the rule and the fix, as text for a person and as JSON for an agent. The same tools are a command line and an MCP server, so Claude or another agent can design, check and revise a part in a loop.

## Install

aicad needs Python 3.13 or later, on macOS, Linux or Windows.

```sh
uv tool install "aicad[mcp]"   # the aicad command and its MCP server
pip install aicad              # or into an environment of your own, as a library
```

For Claude Code, the plugin brings the MCP server and aicad's design skills together. It runs the server with `uvx`, so it needs [uv](https://docs.astral.sh/uv/):

```sh
claude plugin marketplace add imdanibytes/aicad
claude plugin install aicad@aicad
```

To work on aicad itself, clone the repository and run `uv sync`; then `uv run aicad ...` and `uv run pytest` run from the checkout ([This repository](docs/guide/repository.md)).

## A first part

Save this as `bracket.py`. It is a printed L bracket with two M3 clearance holes, a fillet in its corner and two checks of its own.

```python
from aicad import M3, Bolt, Box, Fillet, Holes, Length, Part, build, check, clearance, min_wall, mm


class Bracket(Part):
    process = "fdm"  # 3D printed: the printing lints apply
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


if __name__ == "__main__":
    print(build(Bracket()))
    print(build(Bracket(wall=0.5 * mm)))
```

Run as a script (`python bracket.py`), the second build's 0.5mm wall fails the part's own check and the printing lints:

```
ok — 2 checks passed at fast
FAILED — 1 check passed at fast, 1 failed, 2 warnings
bracket.py:18  bracket  FAIL     min_wall   thinnest wall is 0.5mm (in bracket), expected >= 0.8mm
    at (0, -1.25, 0.25)mm
bracket.py:11  bracket  warning  thin-wall  wall between bracket.base.top and bracket.base.bottom is 0.5mm thick (min 0.8mm; heuristic: opposite flat faces)
bracket.py:12  bracket  warning  thin-wall  wall between bracket.upright.back (+1) and bracket.upright.front is 0.5mm thick (min 0.8mm; heuristic: opposite flat faces)
```

Run as a script (`python bracket.py`), the second build's 0.5mm wall fails the part's own check and the printing lints:

```
ok — 2 checks passed at fast
FAILED — 1 check passed at fast, 1 failed, 2 warnings
bracket.py:18  bracket  FAIL     min_wall   thinnest wall is 0.5mm (in bracket), expected >= 0.8mm
    at (0, -1.25, 0.25)mm
bracket.py:11  bracket  warning  thin-wall  wall between bracket.base.top and bracket.base.bottom is 0.5mm thick (min 0.8mm; heuristic: opposite flat faces)
bracket.py:12  bracket  warning  thin-wall  wall between bracket.upright.back (+1) and bracket.upright.front is 0.5mm thick (min 0.8mm; heuristic: opposite flat faces)
```

The command line does the same without editing the file, and goes on from there:

```sh
aicad build bracket.py -o wall=0.5mm          # the same diagnostics, then the skills that apply
aicad render bracket.py                       # out/bracket-iso.png, -front.png, -top.png
aicad measure bracket.py "mass(bracket)"      # 7.40258g at the default 1.24g/cm³
aicad export bracket.py --format stl          # out/bracket.stl, ready to slice
```

Every feature, face and port has a stable dotted path (`bracket.base.top`, `bracket.mount`), so an agent names what it means without inventing IDs. [Getting started](docs/guide/getting-started.md) carries this bracket on to an assembly and a fab pack, and [A part](docs/guide/parts.md) explains each line.

## An assembly

An assembly is a class too: its `build()` makes child parts and places them. Each part keeps its own process and material, so one assembly can mix printed, milled and wooden parts.

```toml project.toml
[project]
process = "none"
material = "oak"
```

```python
from aicad import Assembly, Box, Part, mm


class Panel(Part):  # no process or material: inherited, or the project's
    def build(self):
        self.sheet = Box(80 * mm, 60 * mm, 0.6 * mm)


class MilledPanel(Panel):
    process = "cnc"
    material = "aluminium_6061"


class PrintedPanel(Panel):
    process = "fdm"
    material = "petg"


class Kit(Assembly):  # three parts side by side
    def build(self):
        self.metal = MilledPanel().at(-90 * mm, 0 * mm)
        self.printed = PrintedPanel()
        self.veneer = Panel().at(90 * mm, 0 * mm)


__main_part__ = Kit
```

A milled, a printed and an oak panel side by side: each is linted for its own process, so the same 0.6mm sheet is too thin where it is printed and where it is milled, not as oak veneer ([Processes and materials](docs/guide/materials.md) has the build). [An assembly](docs/guide/assemblies.md) places children with ports, joints and `attach()`, checks the gaps between them, and builds machines of sub-assemblies.

## The examples

Each example is an aicad project that builds clean in CI. [The examples](docs/guide/examples.md) describes each in full, with the skills it follows.

<table>
<tr>
<td align="center"><a href="examples/wall_bracket.py"><img src="docs/images/m2d/examples/wall-bracket-iso.png" width="250" alt="a printed shelf bracket"></a><br>a printed shelf bracket</td>
<td align="center"><a href="examples/enclosure/"><img src="docs/images/m2d/examples/enclosure-iso.png" width="250" alt="a printed case for a PCB"></a><br>a printed case for a PCB</td>
<td align="center"><a href="examples/bookshelf/"><img src="docs/images/m2d/examples/bookshelf-iso.png" width="250" alt="a pine bookshelf"></a><br>a pine bookshelf</td>
</tr>
<tr>
<td align="center"><a href="examples/knob/"><img src="docs/images/m2c/knob-iso.png" width="250" alt="a knob on a D-shaft"></a><br>a knob on a D-shaft</td>
<td align="center"><a href="examples/gearbox/"><img src="docs/images/g1/gearbox-iso.png" width="250" alt="a planetary gearbox"></a><br>a planetary gearbox</td>
<td align="center"><a href="docs/images/m2d/examples/bookshelf-section-front.png"><img src="docs/images/m2d/examples/bookshelf-section-front.png" width="250" alt="the bookshelf in section"></a><br>the bookshelf's dados, in section</td>
</tr>
</table>

- [examples/wall_bracket.py](examples/wall_bracket.py): a printed shelf bracket, one profile modelled on its side as it prints.
- [examples/monitor_stand.py](examples/monitor_stand.py): a VESA 100 monitor stand written as the steps a person would say.
- [examples/enclosure/](examples/enclosure/): a printed case for a bought-in PCB, with heat-set inserts, countersunk lid screws and a USB-C opening.
- [examples/bookshelf/](examples/bookshelf/): a 1.6m pine bookshelf whose dados and rebates the wood kit cuts.
- [examples/knob/](examples/knob/): a revolved knob with grip ribs, pressed on a 6mm D-shaft.
- [examples/gearbox/](examples/gearbox/): a printed planetary gearbox, proved to mesh and turn.
- [examples/plotter/](examples/plotter/): an A6 pen plotter, one belt-driven axis sub-assembly placed twice.
- [examples/router/](examples/router/): a machined desktop CNC router with three ball-screw axes, its cables, its electrics checked by `electrics_ok` and `wiring_ok`, and its fab pack.
- [examples/table/](examples/table/): an oak dining table for six, mortise and tenon joints, its seasonal movement allowed for.
- [examples/chair/](examples/chair/): a folding camp chair of welded steel frames, a four-bar linkage swept through its fold.
- [examples/pc_case/](examples/pc_case/): a mini-ITX case in 1mm steel sheet, its flat patterns and bend order.
- [examples/engine/](examples/engine/): a 1.6 litre inline-4 engine, 464 parts, its crank, pistons and cams swept through a full cycle.

There are more under [examples/](examples/): a freeform mouse, a moulded junction box, a car tire, a garden hose regulator, a filament-wound pressure vessel, a truss footbridge and others.

## The guide

[The guide](docs/guide/README.md) lists every page in reading order. A few places to start:

- [Getting started](docs/guide/getting-started.md): install, a first part, a first assembly, and the commands you will use most.
- [A part](docs/guide/parts.md) and [An assembly](docs/guide/assemblies.md): the two classes everything is made of.
- [Modelling](docs/guide/modelling.md) and [The feature reference](docs/guide/features.md): sketches, operations, datums and patterns.
- [Ball screws and a router](docs/guide/router.md), [Cable runs](docs/guide/cables.md) and [Electrics](docs/guide/electrics.md): a whole machine, down to its wiring.
- [The fab pack](docs/guide/fab.md): what a builder gets from `aicad export --format fab`.
- [The CLI](docs/guide/cli.md) and [Use with Claude Code](docs/guide/claude-code.md): every command, and the MCP server's tools.
- [Writing a kit](docs/guide/kits.md): add a process, materials or checks of your own without editing aicad.

`aicad help` lists the reference topics, `aicad help --find WORD` searches them with the skills and examples, and `aicad skill` lists the design skills.

## How it's designed

The design and its history are in [docs/superpowers/](docs/superpowers/): the main spec is [2026-09-26-aicad-design.md](docs/superpowers/specs/2026-09-26-aicad-design.md), and each feature has its own spec and plan beside it. Changes by release are in [CHANGELOG.md](CHANGELOG.md).

## Contributing

Bugs, gaps and slow paths are issues in the format of [ISSUES.md](ISSUES.md); code and docs follow [CONTRIBUTING.md](CONTRIBUTING.md). From any project, `aicad feedback draft` writes one up with paths, names, emails and keys scrubbed out, so an agent can draft it for you, and `aicad feedback send ID` opens it on GitHub for you to read and submit (`AICAD_FEEDBACK=off` turns it off).

## License

Apache-2.0 (see [LICENSE](LICENSE)). Third-party engines under the GPL (CalculiX or Gmsh, for example), if aicad uses them later, will run only as separately installed programs, never imported or bundled.
