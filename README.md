<h1 align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/logo/aicad-dark.svg">
    <img alt="aicad" src="docs/images/logo/aicad-light.svg" width="340">
  </picture>
</h1>

AI-native parametric CAD in Python, on OpenCascade. Each part says how it is made (3D printed, sintered, CNC machined, or nothing in particular) and what of, so one assembly can mix printed, milled and wooden parts.

A part is a Python class, much like a PyTorch `nn.Module`: typed, unit-aware params, and a `build()` that records features by assigning them to `self.<name>`. An assembly is a class too: its `build()` assigns child parts and places them. Every feature, face and port gets a stable dotted path (`bracket.base.top`), so an AI can name what it means without inventing IDs.

A build never raises for a modelling mistake. It returns diagnostics (errors, and lints for each part's manufacturing process) and the results of the part's own `checks()`, as text and as JSON, and it ends with the skills that apply to the design, each with the Check items to answer. The CLI and an MCP server give an AI agent the same tools: build, inspect, measure, query, render, export, the hardware catalog and the skills.

The design is in [docs/superpowers/specs/2026-09-26-aicad-design.md](docs/superpowers/specs/2026-09-26-aicad-design.md).

## Install

aicad needs Python 3.13 or later and [uv](https://docs.astral.sh/uv/).

```sh
uv sync               # the library and the aicad CLI
uv sync --extra mcp   # plus the MCP server (the official mcp SDK)
```

## A part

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

[A part](docs/guide/parts.md) explains it: units, the catalog's `clearance(M3)`, the process lints and reading a build.

## An assembly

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

A milled, a printed and an oak panel, side by side: each part is linted for its own process, so the same 0.6mm sheet is too thin where it is printed and where it is milled, not as oak veneer ([Processes and materials](docs/guide/materials.md) has the build). [An assembly](docs/guide/assemblies.md) places children with joints and checks the gaps between them, and builds machines of sub-assemblies.

## Step by step

An assembly's `build()` reads as the steps a person would say: make a part, attach it to what holds it. "Make a base, attach a rail through its left holes, make a VESA 100 head with a boss extruded up to the pad's back face, attach it to the rail's front" is [examples/monitor_stand.py](examples/monitor_stand.py):

```python fragment
class Head(Part):
    def build(self):
        self.pad = Extrude(VESA.pad_outline(), VESA.plate)                       # VESA = vesa.MIS_D(100)
        self.holes = Holes(VESA.hole, at=VESA.pattern()).through(self.pad.start)
        self.behind = Datum.frame(at=(0 * mm, 0 * mm, VESA.plate + 30 * mm), normal="-z")
        self.boss = Extrude(Sketch.rect(40 * mm, 60 * mm).on(self.behind), until=self.pad.end)
        self.port("back", self.boss.start)


class MonitorStand(Assembly):
    def build(self):
        self.base = Base()
        self.rail = Rail()
        attach(self.rail.foot, to=self.base.left_holes, turn=0 * deg)   # hole patterns: the holes land on the holes
        self.head = Head()
        attach(self.head.back, to=self.rail.facing("-y"), at=xyz(x=0 * mm, z=self.rail.height - 60 * mm))
```

`attach(moving, to=..., at=xyz(...))` places a child against another by ports or by a child's outer face, `facing("-y")`, at a point in that child's own axes, so no step works out a coordinate in the assembly's. A list names its parts (`self.legs = [Leg() for ...]` is `legs[0]` ...) and its kit joints (`self.tenons = [wood.mortise_tenon(leg, apron) for ...]`). [The table](examples/table/parts/table.py) is written this way: the top, a leg under each corner, the aprons against its underside, the tenons, the breadboard ends against its shoulders, the pegs, the buttons.

`drill(self.base, "tray_taps", hole.tapped(M4), under=self.tray.screws)` is the step after placing a part: the base gets tapped holes on the tray's screw axes, wherever the tray stands, and the checks, drawings and hole tables read them as `base.tray_taps`. [The router](examples/router/parts/router.py) drills its base this way under every part on it.

## The examples

Each is an aicad project built clean in CI; [The examples](docs/guide/examples.md) describes each in full, with its renders.

- [examples/monitor_stand.py](examples/monitor_stand.py): a VESA 100 monitor stand written as steps, each part attached to what holds it.
- [examples/wall_bracket.py](examples/wall_bracket.py): a printed shelf bracket, one keyed `Sketch.path` profile modelled on its side as it prints. [iso](docs/images/m2d/examples/wall-bracket-iso.png)
- [examples/enclosure/](examples/enclosure/): a printed case for a bought-in PCB: inserts, countersunk lid screws and a USB-C opening cut by its plug. [iso](docs/images/m2d/examples/enclosure-iso.png)
- [examples/bookshelf/](examples/bookshelf/): a 1.6m pine bookshelf whose dados and rebates the wood kit cuts. [iso](docs/images/m2d/examples/bookshelf-iso.png)
- [examples/knob/](examples/knob/): a revolved knob with grip ribs, pressed on a 6mm D-shaft. [iso](docs/images/m2c/knob-iso.png)
- [examples/gearbox/](examples/gearbox/): a printed planetary gearbox, proved to mesh and turn. [iso](docs/images/g1/gearbox-iso.png)
- [examples/slide/](examples/slide/): a worm, a pinion and a rack driving a carriage, locked by a printed M10 thumb screw.
- [examples/stage/](examples/stage/): a motorised focus stage of the mech kit's bought parts: a NEMA 17, a lead screw, rods and LM8UU.
- [examples/plotter_axis/](examples/plotter_axis/): one belt-driven axis of a pen plotter, with a servo pen lift.
- [examples/plotter/](examples/plotter/): an A6 pen plotter, one belt-axis sub-assembly placed twice.
- [examples/router/](examples/router/): a machined desktop CNC router, 300 x 300 x 80mm of travel on three ball-screw axes.
- [examples/chair/](examples/chair/): a folding camp chair, four welded steel frames pinned into a four-bar: its fold swept, its open pose loaded.

## Documentation

- [The examples](docs/guide/examples.md): each example project in full, the skills it follows, its renders; each skill's own example.
- [A part](docs/guide/parts.md): params, `build()` and `checks()`, units, the hardware catalog, what a build prints.
- [An assembly](docs/guide/assemblies.md): placing children, the checks between them, ports, sub-assemblies, face frames.
- [A project](docs/guide/projects.md): the project's layout, `__main_part__`, imports between part files, `project.toml`.
- [Processes and materials](docs/guide/materials.md): each part's process and material, a mixed build, the built-in materials.
- [Modelling](docs/guide/modelling.md): sketches, operations, datums, patterns, joints, loads, measuring; a ruled-loft Gridfinity foot.
- [The feature reference](docs/guide/features.md): every feature, sketch and datum with its roles and keys, and the default-pose frames.
- [Holes](docs/guide/holes.md): `hole.clearance`, `tapped`, `pilot`, `insert`, `bore` and `panel`, sized for the process.
- [Layout](docs/guide/layout.md): `Stack` levels, `xyz()` points, what measures and checks take.
- [Threads](docs/guide/threads.md): modelled screw threads and `threads_mate`, and wrench flats (`WrenchFlats`).
- [Gears](docs/guide/gears.md): planetary, helical, worm and rack drives and trains, proved to mesh and turn.
- [Bought-in parts and mechanisms](docs/guide/bought-parts.md): the mech kit's motion parts and `aicad.parts`' hardware, a slide's stroke, every screw's reach.
- [Belts and drives](docs/guide/belts-and-drives.md): GT2 belts, sizing the motor, rod sag, a servo pen lift.
- [Frame strength](docs/guide/frame-strength.md): `holds_ok()`, a printed frame's loads as a frame of beams; `fdm.split`.
- [Ball screws and a router](docs/guide/router.md): ball-screw axes, spindles, the cut force, the working area, feet.
- [Cable runs](docs/guide/cables.md): a machine's cables through its drag chains and catalogue clips, checked, cut to length and drawn as a harness.
- [Electrics](docs/guide/electrics.md): power supplies, stepper drivers and spindle controllers, limit switches, `power=` on ports, the current through every cable link, `electrics_ok` and `mech.trips_ok`, and the wiring to the pin (`pins=`, `Cable(wiring=)`, `wiring_ok`, `wiring.md`, the wiring diagram).
- [The fab pack](docs/guide/fab.md): `aicad export --format fab`: the BOM with every screw's length, a file per made part, hole tables, the cut list and a verified build order.
- [Skills](docs/guide/skills.md): the skills, the Check items a build lists, and reading them from the CLI and over MCP.
- [The CLI](docs/guide/cli.md): every command and the options they share; the spec cards.
- [Use with Claude Code](docs/guide/claude-code.md): the plugin, the MCP server, its tools, resources and prompts.
- [Writing a kit](docs/guide/kits.md): a kit's `Kit(...)` declaration and each section, project kits, the lint signature and helpers, and a resin-printing kit worked through.
- [This repository](docs/guide/repository.md): the source tree and running the tests.

## The CLI and the MCP server

`uv run aicad build parts/kit.py` builds a part file; `uv run aicad help` lists the reference topics (`aicad help <topic>` prints one, `aicad help --find WORD` searches them all with the guides, skills and examples) and `uv run aicad skill` the skills. Every command is in [The CLI](docs/guide/cli.md). For Claude Code, the repository is a plugin that brings the skills and the MCP server together: `claude plugin marketplace add /path/to/aicad`, then `claude plugin install aicad@aicad` ([Use with Claude Code](docs/guide/claude-code.md)).

## License

Apache-2.0 (see `LICENSE`). Third-party engines under GPL (e.g. CalculiX, Gmsh), if used later, run only as separately installed programs, never imported or bundled.
