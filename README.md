<h1 align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/logo/aicad-dark.svg">
    <img alt="aicad" src="docs/images/logo/aicad-light.svg" width="340">
  </picture>
</h1>

aicad is engineering as code. A design is a Python project: its parts, the machine they make up, the loads and heat they see, the rules of how each is made and the checks it must pass are all source, kept in git and built by one command. The build gives geometry, a verdict on every check and the files a workshop makes it from.

It is built to be extended. The core knows geometry, units, checks and assemblies, and everything else is a **kit**: 3D printing, machining, gears, wood joints, welding, heat, antennas. A project or an installed package adds its own kit without touching aicad. Kits meet through **facets**, engineering values that one analysis writes and any check reads, and published standards are **cards**, rules with their sources that a part follows and the build checks.

It is AI native. An AI agent writes the source, reads the build's findings as data and revises, with the same tools a person has. aicad has no model inside it and calls none: it is the language, the checks and the reference an agent works with, not a prompt box that returns a shape.

<table>
<tr>
<td align="center"><a href="examples/engine/"><img src="docs/images/readme/engine-section.png" width="270" alt="a 1.6 litre four-cylinder engine cut through a cylinder"></a><br>a 1.6 litre engine, in section</td>
<td align="center"><a href="examples/router/"><img src="docs/images/readme/router.png" width="270" alt="a desktop CNC router with its cables and electrics"></a><br>a CNC router, with its wiring</td>
<td align="center"><a href="examples/chair/"><img src="docs/images/readme/chair.png" width="270" alt="a folding camp chair of welded steel tube"></a><br>a folding chair, welded</td>
</tr>
</table>

## Engineering as code

- **The design is the source.** Parts and assemblies are classes with typed, unit-carrying parameters (`wall: Length = 3 * mm`). A change is a diff, a variant is a subclass or an override (`-o wall=4mm`), and there is no binary model to keep in step.
- **Requirements are checks.** A part states what must hold: a wall's thickness, a clearance through a whole motion, a frame's strength under its load, a cable's current, a screw's reach. Every build runs the quick ones, as a unit test suite does, and `--level heavy` runs the exact sweeps and analyses. `aicad test` runs the project's, and [`[tasks]`](docs/guide/cli.md) in `project.toml` names the runs that matter, so CI can gate a design.
- **How a part is made is part of the design.** Each part names its process and material, and is checked against that process's rules: overhangs where it is printed, inside corners where it is milled, bends where it is folded.
- **Exceptions are written down.** A warning is fixed, or allowed in the source with a reason, and the reason is carried into the outputs.
- **The outputs are built, never edited.** `aicad export --format fab` writes the bill of materials, STEP, STL and DXF files, drawings, hole tables, cut lists and a checked build order from the same source, with the commit it came from and a `GAPS.md` of what it could not fill ([The fab pack](docs/guide/fab.md)).

## Kits, facets and cards

[Kits, facets and cards](docs/guide/extending.md) shows each at work, with code to copy.

| | what it is | how you add one |
|---|---|---|
| **Kit** | A field of engineering as a package: processes and their design rules, materials, parts, checks, analyses, `project.toml` settings and its own help pages. | A package in your project, or one installed with pip ([Writing a kit](docs/guide/kits.md)) |
| **Facet** | A named engineering value with a unit, held per part, cable, port or assembly: `temperature`, `heat`, `current`, `modulus`, `first_mode`. One analysis writes it, and any check reads it. | Declared by a kit |
| **Card** | A published standard as sourced values, rules and conventions: VESA mounts, NEMA motor faces, Gridfinity, ISO 1222 tripod screws. A part says `self.follows(...)`, and the build checks it. | A `Spec` class in your project, for your own standard |
| **Skill** | How a kind of object is conventionally made, as steps and a checklist an agent follows. A build lists the ones that apply. | A folder, or an installed package ([Skills](docs/guide/skills.md)) |
| **Catalog** | Bolts, bearings, motors and other parts, with your project's parts and versioned packages from an index beside them. | A part class, or `aicad catalog --publish` |

The kits that come with aicad cover:

- **Making:** FDM, SLS and resin printing, CNC machining, sheet metal, laser and plate cutting, casting, injection moulding, welding, wood, timber framing, sewn goods and filament winding.
- **Machines:** gears, belts, ball screws, bearings, cams and linkages, flexures, sealed fluid passages, machine tools, cabinets and electronics.
- **Analysis:** heat, thermal growth, vibration, antennas, drone propellers, rocket fins and the electrical circuits.

A facet is what lets kits work together without knowing of each other. The electrics write each cable's `heat`, the thermal kit reads it and writes `temperature`, and the strength, cable and thermal growth checks then read that temperature in place of the one the part declared:

```python fragment
def checks(self):
    yield thermal.source(self.board, 1 * W)              # a heat the circuits do not give
    yield thermal.network(ambient=30)                    # reads every part's heat, writes its temperature
    yield thermal.temps_ok(self.board, below=60)         # reads it
    yield growth.free(anchor=self.frame)                 # reads it too, writes how far each port moves
```

A kit is declared in one call, and `kits = ["clay_kit"]` in `project.toml` turns it on:

```python fragment
KIT = register(Kit(
    name="clay", module=__name__, summary="fired clay: the fired process, its lints and a stoneware",
    processes=PROCESSES, settings=SETTINGS, materials=MATERIALS))
```

From then on `process = "fired"` is a process like any other: its lints run, its settings are read and validated, and `aicad help clay` prints its page.

## AI native

- **Findings an agent can act on.** A modelling mistake never raises. It comes back as a diagnostic with its code, source line, place, measured and expected values and, where one is known, the fix, as text or as JSON (`--json`).
- **Names, not coordinates.** Every feature, face and port has a stable dotted path (`bracket.base.top`), and parts are placed by what they attach to, so an agent says what it means.
- **Reference built in.** `aicad help --find` searches every topic, name, skill and example, and a kit's help comes with the kit. An agent looks things up instead of guessing.
- **Skills carry the craft.** They say which way up to print a bracket or how a drawer is joined, and each build ends with the checklist items that apply to it.
- **One set of tools.** The MCP server gives an agent the command line's build, inspect, measure, render, export and drawing tools, with the same replies, so Claude Code or any other MCP client can design, check, render and revise in a loop ([Use with Claude Code](docs/guide/claude-code.md)).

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

The command line does the same without editing the file, and goes on from there:

```sh
aicad build bracket.py -o wall=0.5mm          # the same diagnostics, then the skills that apply
aicad render bracket.py                       # out/bracket-iso.png, -front.png, -top.png
aicad measure bracket.py "mass(bracket)"      # 7.40258g at the default 1.24g/cm³
aicad export bracket.py --format stl          # out/bracket.stl, ready to slice
```

[Getting started](docs/guide/getting-started.md) carries this bracket on to an assembly and a fab pack, and [A part](docs/guide/parts.md) explains each line.

## An assembly

An assembly is a class too: its `build()` makes child parts and places them. (This one is a set of three panels called `Kit`, not a kit in the sense above.) Each part keeps its own process and material, so one assembly can mix printed, milled and wooden parts.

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

Each example is an aicad project that builds clean in CI. [The examples](docs/guide/examples.md) describes them in full, with the skills each follows.

Whole machines and products:

- [examples/engine/](examples/engine/): a 1.6 litre inline-4 engine, 464 parts, its crank, pistons and cams swept through a full cycle.
- [examples/router/](examples/router/): a machined desktop CNC router with three ball-screw axes, its cables, its electrics checked by `electrics_ok` and `wiring_ok`, and its fab pack.
- [examples/floor_fan/](examples/floor_fan/): a 16in oscillating floor fan in moulded plastic, cast iron, machined aluminium and steel tube.
- [examples/housing/](examples/housing/): a cast bearing housing, with the tools, clamps and setups that machine it proved.
- [examples/change_gear/](examples/change_gear/): a gear milled from plate, and the G-code for it, written by FreeCAD and checked by cutting it in simulation.
- [examples/plotter/](examples/plotter/): an A6 pen plotter, one belt-driven axis sub-assembly placed twice.
- [examples/pc_case/](examples/pc_case/): a mini-ITX case in 1mm steel sheet, its flat patterns and bend order.
- [examples/chair/](examples/chair/): a folding camp chair of welded steel frames, a four-bar linkage swept through its fold.
- [examples/table/](examples/table/): an oak dining table for six, mortise and tenon joints, its seasonal movement allowed for.

Smaller ones to start from:

<table>
<tr>
<td align="center"><a href="examples/wall_bracket.py"><img src="docs/images/m2d/examples/wall-bracket-iso.png" width="200" alt="a printed shelf bracket"></a><br>a printed shelf bracket</td>
<td align="center"><a href="examples/enclosure/"><img src="docs/images/m2d/examples/enclosure-iso.png" width="200" alt="a printed case for a PCB"></a><br>a printed case for a PCB</td>
<td align="center"><a href="examples/bookshelf/"><img src="docs/images/m2d/examples/bookshelf-iso.png" width="200" alt="a pine bookshelf"></a><br>a pine bookshelf</td>
<td align="center"><a href="examples/gearbox/"><img src="docs/images/g1/gearbox-iso.png" width="200" alt="a planetary gearbox"></a><br>a planetary gearbox</td>
</tr>
</table>

- [examples/wall_bracket.py](examples/wall_bracket.py): a printed shelf bracket, one profile modelled on its side as it prints.
- [examples/monitor_stand.py](examples/monitor_stand.py): a VESA 100 monitor stand written as the steps a person would say, its head following the `vesa` card.
- [examples/enclosure/](examples/enclosure/): a printed case for a bought-in PCB, with heat-set inserts, countersunk lid screws and a USB-C opening.
- [examples/bookshelf/](examples/bookshelf/): a 1.6m pine bookshelf whose dados and rebates the wood kit cuts.
- [examples/snap_clip/](examples/snap_clip/): a printed snap fit, the force to push it home and pull it out, and how much of its strength it uses on the way.
- [examples/snap_box/](examples/snap_box/): a small box with a snap-on lid, printed in resin with no supports.
- [examples/key_rack/](examples/key_rack/): bins for loose Allen keys that hang on steel shelving, and a gauge that sizes a key, printed in resin with no supports.
- [examples/knob/](examples/knob/): a revolved knob with grip ribs, pressed on a 6mm D-shaft.
- [examples/gearbox/](examples/gearbox/): a printed planetary gearbox, proved to mesh and turn.

There are more under [examples/](examples/): a crew capsule, a freeform mouse, a car tire, a garden hose regulator, a filament-wound pressure vessel, a truss footbridge and others.

## What it does not do

aicad is alpha software, and before 1.0 a minor version may change the modelling language. Its strength, stiffness, heat and vibration checks are hand-calculation, beam-frame and lumped models with stated bounds, not finite element analysis or CFD. It works out no toolpaths itself: the fab pack holds the files a CAM program takes, and for simple milled parts FreeCAD writes the G-code, which aicad checks in simulation (`aicad help toolpath`); none of it has been cut on a real machine. A passing build means the stated checks hold, and a person still reviews a design before it is made or relied on.

## The guide

[The guide](docs/guide/README.md) lists every page in reading order. A few places to start:

- [Getting started](docs/guide/getting-started.md): install, a first part, a first assembly, and the commands you will use most.
- [A part](docs/guide/parts.md) and [An assembly](docs/guide/assemblies.md): the two classes everything is made of.
- [Modelling](docs/guide/modelling.md) and [The feature reference](docs/guide/features.md): sketches, operations, datums and patterns.
- [Ball screws and a router](docs/guide/router.md), [Cable runs](docs/guide/cables.md) and [Electrics](docs/guide/electrics.md): a whole machine, down to its wiring.
- [The fab pack](docs/guide/fab.md): what a builder gets from `aicad export --format fab`.
- [The CLI](docs/guide/cli.md) and [Use with Claude Code](docs/guide/claude-code.md): every command, and the MCP server's tools.
- [Kits, facets and cards](docs/guide/extending.md) and [Writing a kit](docs/guide/kits.md): add a process, materials, checks, an analysis or a standard of your own without editing aicad.

`aicad help` lists the reference topics, `aicad help --find WORD` searches them with the skills and examples, and `aicad skill` lists the design skills.

## Changes

Changes by release are in [CHANGELOG.md](CHANGELOG.md).

## Contributing

Bugs, gaps and slow paths are issues in the format of [ISSUES.md](ISSUES.md); code and docs follow [CONTRIBUTING.md](CONTRIBUTING.md). From any project, `aicad feedback draft` writes one up with paths, names, emails and keys scrubbed out, so an agent can draft it for you, and `aicad feedback send ID` opens it on GitHub for you to read and submit (`AICAD_FEEDBACK=off` turns it off).

## License

Apache-2.0 (see [LICENSE](LICENSE)). Third-party engines under the GPL (CalculiX or Gmsh, for example), if aicad uses them later, will run only as separately installed programs, never imported or bundled.
