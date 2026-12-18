# Getting started

Install aicad, write a first part and a first assembly, build, render, measure and export them, and use aicad from Claude Code. [Back to the guide](README.md)

## Install

aicad needs Python 3.13 or later, on macOS, Linux or Windows. Install the `aicad` command with its MCP server as a uv tool, or install the library into an environment of your own with pip:

```sh
uv tool install "aicad[mcp]"
pip install aicad
```

`aicad --help` lists the commands, and `aicad help` the reference topics. To work on aicad itself, clone the repository and run `uv sync` in it; from then on, write `uv run aicad ...` for `aicad ...` ([This repository](repository.md)).

## A project

A project is a folder with a `project.toml` and a `parts/` folder of part files. Make one:

```sh
mkdir stand && cd stand && mkdir parts
```

and write its `project.toml`. Parts that do not say how they are made are printed in PETG, and `aicad run` builds `parts/stand.py` unless told otherwise:

```toml project.toml
[project]
process = "fdm"
material = "petg"

[tasks]
target = "parts/stand.py"
```

Every key is in `aicad help project`, and [A project](projects.md) explains the layout.

## A first part

Write `parts/bracket.py`, an L bracket with two M3 clearance holes in its base and a fillet in its inside corner:

```python
from aicad import M3, Bolt, Box, Fillet, Holes, Length, Part, check, clearance, min_wall, mm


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
        self.port("foot", self.base.bottom)

    def checks(self):
        yield min_wall()
        yield check("fits the printer bed", self.width < 200 * mm)
```

A part is a class. Its params (`width`, `wall`, `bolt`) are typed and carry units. `build()` records each feature by assigning it to `self.<name>`, and that name becomes a path: `bracket.base`, `bracket.base.top`, `bracket.mount`. `clearance(self.bolt)` sizes the holes from the catalogue's M3 for a printed part. The two ports name the faces other parts meet. `checks()` yields the part's own checks, which run on every build.

Build it:

```sh
aicad build parts/bracket.py
```

```
bracket  width=40mm wall=3mm bolt=M3  2 ports
ok — 2 checks passed at fast
```

The first line is the part tree, the second the verdict. After them the build lists the design skills that apply to a printed part, each with a short Check list to answer before the design is done ([Skills](skills.md)); `--no-skills` leaves them out. Override a param from the command line to see a failure:

```sh
aicad build parts/bracket.py -o wall=0.5mm --no-skills
```

```
bracket  width=40mm wall=0.5mm bolt=M3  2 ports
FAILED — 1 check passed at fast, 1 failed, 2 warnings
parts/bracket.py:19  bracket  FAIL     min_wall   thinnest wall is 0.5mm (in bracket), expected >= 0.8mm
    at (0, -1.25, 0.25)mm
parts/bracket.py:11  bracket  warning  thin-wall  wall between bracket.base.top and bracket.base.bottom is 0.5mm thick (min 0.8mm; heuristic: opposite flat faces)
parts/bracket.py:12  bracket  warning  thin-wall  wall between bracket.upright.back (+1) and bracket.upright.front is 0.5mm thick (min 0.8mm; heuristic: opposite flat faces)
```

Each line names the file and line that made the problem, the part, the rule and what it measured. A modelling mistake is reported the same way, never raised, so an agent can read the reply and fix the file. `--json` gives the same reply as JSON. [A part](parts.md) goes through params, units, the catalogue and the build's reply in full.

## Look at it and measure it

```sh
aicad render parts/bracket.py                                  # out/bracket-iso.png, -front.png and -top.png
aicad measure parts/bracket.py "mass(bracket)" "bbox(bracket)"
aicad inspect parts/bracket.py bracket.foot
```

```
mass(bracket) = 7.58168g  at (0, 5.19589, 11.4612)
bbox(bracket) = min (-20mm, -10mm, 0mm)  max (20mm, 10mm, 33mm)  size (40mm, 20mm, 33mm)  at (0, 0, 16.5)
port bracket.foot -> bracket.base.bottom  parts/bracket.py:16
```

`render` takes `--views` (iso, front, top, left, ...), `--size`, `--section` and `--highlight PATH`. `measure` reads any path's volume, area, centre, normal or bounding box, and the distance or angle between two. `inspect` prints the part tree, or one part, feature, port or face. Images and exports go to `out/` under the project.

## A first assembly

An assembly is a class whose `build()` makes child parts and places them. Write `parts/stand.py`: the printed bracket standing on a milled aluminium plate, screwed down into tapped holes.

```python fragment
"""A printed bracket standing on a milled aluminium plate, screwed down into tapped holes."""
from aicad import M3, Assembly, Box, Part, attach, drill, gap, hole, mm, no_interference, xyz

from parts.bracket import Bracket


class Plate(Part):
    process, material = "cnc", "aluminium_6061"

    def build(self):
        self.slab = Box(120 * mm, 60 * mm, 6 * mm)
        self.port("top", self.slab.top)


class Stand(Assembly):
    def build(self):
        self.plate = Plate()
        self.bracket = Bracket()
        attach(self.bracket.foot, to=self.plate.top, at=xyz(x=-30 * mm, y=0 * mm))
        drill(self.plate, "taps", hole.tapped(M3), under=self.bracket.mount)

    def checks(self):
        yield no_interference(self.bracket, self.plate)
        yield gap(self.bracket.foot, self.plate.top, at_most=0 * mm)


__main_part__ = Stand
```

A part file in a project imports another by its path from the project root (`from parts.bracket import Bracket`). `attach()` puts the bracket's foot against the plate's top, face to face, at a point in the plate's own axes. `drill()` gives the plate tapped M3 holes on the bracket's hole axes, wherever the bracket stands. The plate sets its own process and material; the bracket keeps its own, so each part is linted for how it is made. `__main_part__` names the class `aicad build` builds.

```sh
aicad build parts/stand.py --no-skills
```

```
stand  0 ports
  stand.plate  1 port
  stand.bracket  width=40mm wall=3mm bolt=M3  2 ports
ok — 4 checks passed at fast, 3 info
heavy: 1 never run (build_order):
  aicad run verify --async
```

The info lines under it are the machining lints' notes on the plate: its M3 taps are small for a milled part, and the stock it is cut from. The `heavy:` line says what a heavier check level would still check, and the command that checks it. A build runs at `fast` by default; `aicad run verify` runs every check at its exact form, here the build order too, and is the pass that says a design is done (`--async` runs it as a background job, `aicad help jobs`):

```sh
aicad run verify --no-skills
```

[An assembly](assemblies.md) covers ports, joints, `attach()`, the checks between parts and sub-assemblies.

## Export it

```sh
aicad export parts/stand.py --format step     # out/stand.step, an assembly STEP
aicad export parts/bracket.py --format stl    # out/bracket.stl, to slice
aicad drawing parts/stand.py                  # out/drawings/: a shop drawing of each made part, SVG, PDF and PNG
aicad export parts/stand.py --format fab      # out/fab/: everything a builder needs
```

The fab pack holds a bill of materials, a STEP or STL file per made part in its shop frame, hole tables, a cut list, drawings, an exploded view and a verified build order, with a `README.md` index and a `GAPS.md` of anything the model could not fill ([The fab pack](fab.md)).

## Use it from Claude Code

The Claude Code plugin gives Claude the MCP server and aicad's design skills together. It needs [uv](https://docs.astral.sh/uv/), since it runs the server with `uvx --from "aicad[mcp]" aicad mcp serve --stdio`:

```sh
claude plugin marketplace add imdanibytes/aicad
claude plugin install aicad@aicad
```

Start Claude Code in your project folder and ask for an object: "design a wall hook for a 20mm towel rail, printed in PETG". Claude writes the part file, builds it, reads the diagnostics and the skills' Check items, and revises until the build is clean. It can render, measure and export the same way you can. The server has one tool per command (`build`, `inspect`, `measure`, `render`, `export`, ...), and the skills and reference pages are its resources.

To add only the server, without the skills:

```sh
claude mcp add aicad -- uvx --from "aicad[mcp]" aicad mcp serve --stdio
```

[Use with Claude Code](claude-code.md) lists the server's tools, resources and prompts.

## Where next

- [The examples](examples.md): whole projects, from a knob to a CNC router.
- [Modelling](modelling.md): sketches, operations, datums and patterns.
- [Holes](holes.md): holes named by what they are for and sized for the process.
- [The CLI](cli.md): every command and option.
