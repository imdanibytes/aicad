# aicad

AI-native parametric CAD in Python, on OpenCascade. Each part says how it is made (3D printed, sintered, CNC machined, or nothing in particular) and what of, so one assembly can mix printed, milled and wooden parts.

A part is a Python class, much like a PyTorch `nn.Module`: typed, unit-aware params, and a `build()` that records features by assigning them to `self.<name>`. Every feature, face and port gets a stable dotted path (`bracket.base.top`), so an AI can name what it means without inventing IDs. A build never raises for a modelling mistake. It returns diagnostics (errors, and lints for the part's manufacturing process) and the results of the part's own `checks()`, as text and as JSON. The CLI and an MCP server give an AI agent the same tools: build, inspect, measure, query, render, export and the hardware catalog.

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


print(build(Bracket()))
print(build(Bracket(wall=0.5 * mm)))
```

`clearance(M3)` comes from the hardware catalog: the ISO 273 hole plus the printer's clearance allowance. `process = "fdm"` makes the printing lints (`thin-wall`, `potential-overhang`, `exceeds-build-volume`) apply; without it, and with no project default, only the checks you ask for would catch the thin wall. The second build is too thin:

```
ok — 2 checks passed
bracket.py:18  bracket  FAIL     min_wall   thinnest wall is 0.5mm (in bracket), expected >= 0.8mm
bracket.py:11  bracket  warning  thin-wall  wall between bracket.base.top and bracket.base.bottom is 0.5mm thick (min 0.8mm; heuristic: opposite flat faces)
bracket.py:12  bracket  warning  thin-wall  wall between bracket.upright.back (+1) and bracket.upright.front is 0.5mm thick (min 0.8mm; heuristic: opposite flat faces)
FAILED — 1 failed check, 1 check passed, 2 warnings
```

**Features.** `Box` and `Cylinder` add material; `Holes(d, depth=None, at=[(u, v)]).through(face)` drills (through, or blind with a `depth`); `Fillet(r, ...)` rounds and `Chamfer(d, ...)` bevels edges, picked by `edges_of=face` or `edges_between=(a, b)`; `Shell(openings, thickness)` hollows. A countersink is a chamfer on a hole's rim: `Chamfer(1 * mm, edges_between=(self.plate.top, self.holes.wall))`. `holes.wall` is the wall of every hole in that `Holes` feature, so this countersinks them all: use one `Holes` per group of holes to treat alike. A fillet's or chamfer's faces are `self.round.faces`, or `self.round.between(a, b)` for the one that replaced the a|b edge. A query's `tag=` glob matches these paths, not op names: `faces(bracket, tag=*sink*)` finds the chamfer named `sink`, and `tag=*chamfer*` finds nothing unless a feature is named that way, so give features meaningful names.

**Face frames.** `.on(face, offset=(u, v))` and `Holes(at=[(u, v)])` measure from the face's centre along its frame. n is the outward normal; u is to your right as you face the face, and v is up (world +Z; world +Y for a horizontal face). So on a box's `top`, u is +x and v is +y; on its `bottom`, u is −x. Role names follow the feature's placed orientation, not the world: a box placed `.on(x.bottom)` hangs down, so its `top` points down (−z) and its `bottom` is fused into `x`. `aicad inspect` shows both: a face gives its frame (`frame  origin (0, 120, 18)mm  n +z  u +x  v +y`) and a feature lists which way each of its faces points (`face shelf.foot1.top  n -z`). The spec (§5.2) has the table for every role.

The examples are fuller:

- [examples/wall_bracket.py](examples/wall_bracket.py) is a single file, with catalog screws and heat-set inserts.
- [examples/enclosure/](examples/enclosure/) is a project: a case with standoffs and blind insert holes, a lipped lid, and a PCB mated in. Its checks use `fits` and `no_interference`. The case and lid are printed in PETG; the PCB is bought in (`process = "none"`, FR4).
- [examples/bookshelf/](examples/bookshelf/) is furniture: pine boards on four legs, 1.6m tall. Its project declares `process = "none"`, so the printing lints (a build volume, overhangs) stay quiet.

## A project

```
my-enclosure/
  project.toml      # the default process and material, the printer ([fdm]), fits, materials
  parts/
    enclosure.py    # one top-level part per file; plain imports between files
    pcb.py
  out/              # renders and exports (gitignore it)
  .aicad/cache/     # the build cache (gitignore it)
```

A file that defines several parts names the one to build with `__main_part__ = Enclosure`, or the target picks one: `parts/enclosure.py:Lid`.

**Process.** aicad does not assume 3D printing. `project.toml` sets the project's default process under `[project]`: `fdm` (printing), `sls` (powder sintering), `cnc` (machining) or `none`. Without one, a project with a `[printer]` (or `[fdm]`) section is `fdm`, and anything else, including no `project.toml`, is `none`. Only `fdm` has lints so far.

```toml
[project]
process = "fdm"
material = "petg"

[fdm]                  # the printer; [printer] is its old name
min_wall = "1.2mm"
build_volume = ["220mm", "220mm", "250mm"]

[materials.fr4]        # add to, or override, the built-in materials
density = "1.85g/cm3"
```

## Processes and materials

A part can set its own `process` and `material` as class attributes. A part that sets neither inherits its nearest ancestor's, and then the project's. Each part is linted for its own process, and `mass()` uses each part's own material:

```python
from aicad import Box, Part, mm


class Panel(Part):  # no process or material: inherited, or the project's
    def build(self):
        self.sheet = Box(80 * mm, 60 * mm, 0.6 * mm)


class MilledPanel(Panel):
    process = "cnc"
    material = "aluminium_6061"


class PrintedPanel(Panel):
    process = "fdm"
    material = "petg"


class Kit(Part):
    def build(self):
        self.metal = MilledPanel()
        self.printed = PrintedPanel()
        self.veneer = Panel()


__main_part__ = Kit
```

With `[project] process = "none"` and `material = "oak"`, the same 0.6mm sheet is too thin only where it is printed:

```
$ aicad build parts/kit.py
kit  0 ports
  kit.metal  0 ports
  kit.printed  0 ports
  kit.veneer  0 ports
parts/kit.py:6  kit.printed  warning  thin-wall  wall between kit.printed.sheet.top and kit.printed.sheet.bottom is 0.6mm thick (min 0.8mm; heuristic: opposite flat faces)
ok — 0 checks passed, 1 warning
$ aicad inspect parts/kit.py
part kit (Kit)  parts/kit.py:19
  process none (project default)  material oak 0.75g/cm³ (project default)
  part kit.metal (MilledPanel)  parts/kit.py:9
    process cnc (own)  material aluminium_6061 2.7g/cm³ (own)
    feature kit.metal.sheet (Box)  parts/kit.py:6
  part kit.printed (PrintedPanel)  parts/kit.py:14
    process fdm (own)  material petg 1.27g/cm³ (own)
    feature kit.printed.sheet (Box)  parts/kit.py:6
  part kit.veneer (Panel)  parts/kit.py:4
    process none (project default)  material oak 0.75g/cm³ (project default)
    feature kit.veneer.sheet (Box)  parts/kit.py:6
$ aicad measure parts/kit.py "mass(kit)"
mass(kit) = 13.5936g  at (0, 0, 0.3)
```

The built-in materials are `pla`, `petg`, `abs`, `nylon` (SLS/MJF PA12, 1.01g/cm³; `pa12` is the same entry; FDM PA6 is about 1.14g/cm³, so define your own), `aluminium_6061`, `steel`, `stainless_316`, `pine`, `oak` and `plywood`. A part with no material named anywhere is the project's anonymous material, shown as `default` (`[material] density`, PLA's 1.24g/cm³ unless set). An unknown process or material stops the build (`unknown-process`, `unknown-material`). Checks you ask for, such as `min_wall()`, run whatever the process.

<!-- features:start -->
## Features

<!-- generated by aicad.reference.features_markdown(), the same as `aicad help features`; tests/test_reference.py checks it -->

| feature | roles | aliases |
|---|---|---|
| `Extrude(sketch, depth=None, taper=0*deg, cut=False)` | `start`, `end`, `side[key]` |  |
| `Box(dx, dy, dz)` | `start`, `end`, `side[+u]`, `side[-u]`, `side[+v]`, `side[-v]` | `top` = `end`, `bottom` = `start`, `front` = `side[-v]`, `back` = `side[+v]`, `left` = `side[-u]`, `right` = `side[+u]` |
| `Cylinder(r, h)` | `start`, `end`, `side` | `top` = `end`, `bottom` = `start` |
| `Revolve(sketch, angle=360*deg, axis="v", offset=0*mm, cut=False)` | `start`, `end`, `side[key]` |  |
| `Loft(sections, ruled=False, cut=False)` | `start`, `end`, `side[key]` |  |
| `Holes(diameter, depth=None, at=None)` | `wall`, `bottom`, `start` |  |
| `Fillet(r, edges_of=None, edges_between=None)` | `faces`; `face[<face>, <face>]` from `between(a, b)` |  |
| `Chamfer(d, edges_of=None, edges_between=None)` | `faces`; `face[<face>, <face>]` from `between(a, b)` |  |
| `Shell(openings, thickness)` | `rim`; `inner[<face>]` from `inner(ref)` |  |
| `Split(faces, at)` | `below`, `above`; `below[<face>]` from `below(ref)`; `above[<face>]` from `above(ref)` |  |
| `Draft(faces, angle, neutral)` | `faces` |  |

Every feature also has `.face(direction)`, its one role facing `+x` ... `-z` or `(x, y, z)` in the part's axes (within 45deg); a pattern's `[i]` is one instance, and a role on the pattern is every instance's.

| datum (a frame, no faces) |
|---|
| `Datum.offset(plane, h)` |
| `Datum.offsets(plane, hs)` |
| `Datum.frame(ref=None, at=(0*mm, 0*mm, 0*mm), normal="+z", turn=0*deg)` |
| `Datum.axial(axis="+z", *, at=(0*mm, 0*mm, 0*mm), turn=0*deg)` |

| sketch | keys (`side[key]`) |
|---|---|
| `Sketch.rect(du, dv)` | +u, -u, +v, -v |
| `Sketch.circle(r)` | none (its one side is side) |
| `Sketch.slot(length, width)` | +u, -u, +v, -v |
| `Sketch.polygon(n=None, *, across_flats=None, across_corners=None, points=None)` | 0 … n-1 (edge 0 faces +u, counterclockwise); with points=, 0 … k-1 (edge i from point i) |
| `Sketch.d_shape(d, across_flat)` | arc, flat |
| `Sketch.path(start=(0*mm, 0*mm))` | each segment's key=, else its index 0 … k-1 in the order drawn; fillet[i]; mirror[<key>] for a mirrored copy (an end square to the mirror line, or an arc centred on it, is merged with its image and keeps its key). Steps: .line_to(p), .arc_to(p, radius=r, ccw=True), .arc_to(p, through=q) or .arc_to(p, center=c), .tangent_arc_to(p), .fillet(r), then .close(fillet=None) or .mirror("v"); points relative to the sketch origin |

Placement of a sketch, a `Box` or `Cylinder`, or a child part: `.on(ref, offset=(0*mm, 0*mm), lift=0*mm, turn=0*deg)`, `.at(x, y, z=0*mm, turn=0*deg)`, `.at_each(poses)`.

Default-pose frames (on the part's origin, no `.on()`):

| feature | role | n | u | v |
|---|---|---|---|---|
| `origin` | — | `+z` | `+x` | `+y` |
| `Datum.offset(origin, h)` | — | `+z` | `+x` | `+y` |
| `Datum.frame(normal="+y")` | — | `+y` | `-x` | `+z` |
| `Datum.axial("+z")` | — | `-y` | `+x` | `+z` |
| `Datum.axial("-z")` | — | `+y` | `+x` | `-z` |
| `Datum.axial("+x")` | — | `-z` | `+y` | `+x` |
| `Datum.axial("-x")` | — | `+z` | `+y` | `-x` |
| `Datum.axial("+y")` | — | `+z` | `+x` | `+y` |
| `Datum.axial("-y")` | — | `-z` | `+x` | `-y` |
| `Extrude(Sketch.rect)` | `start` | `-z` | `-x` | `+y` |
| `Extrude(Sketch.rect)` | `end` | `+z` | `+x` | `+y` |
| `Extrude(Sketch.rect)` | `side[+u]` | `+x` | `+y` | `+z` |
| `Extrude(Sketch.rect)` | `side[-u]` | `-x` | `-y` | `+z` |
| `Extrude(Sketch.rect)` | `side[+v]` | `+y` | `-x` | `+z` |
| `Extrude(Sketch.rect)` | `side[-v]` | `-y` | `+x` | `+z` |
| `Extrude(Sketch.circle)` | `start` | `-z` | `-x` | `+y` |
| `Extrude(Sketch.circle)` | `end` | `+z` | `+x` | `+y` |
| `Box` | `top` | `+z` | `+x` | `+y` |
| `Box` | `bottom` | `-z` | `-x` | `+y` |
| `Box` | `front` | `-y` | `+x` | `+z` |
| `Box` | `back` | `+y` | `-x` | `+z` |
| `Box` | `right` | `+x` | `+y` | `+z` |
| `Box` | `left` | `-x` | `-y` | `+z` |
| `Cylinder` | `top` | `+z` | `+x` | `+y` |
| `Cylinder` | `bottom` | `-z` | `-x` | `+y` |
| `Shell` | `inner(top)` | `-z` | `-x` | `+y` |
| `Shell` | `inner(bottom)` | `+z` | `+x` | `+y` |
| `Shell` | `inner(front)` | `+y` | `-x` | `+z` |
| `Shell` | `inner(back)` | `-y` | `+x` | `+z` |
| `Shell` | `inner(right)` | `-x` | `-y` | `+z` |
| `Shell` | `inner(left)` | `+x` | `+y` | `+z` |
| `Extrude(cut=True) on a Box's top` | `end` | `+z` | `+x` | `+y` |
| `Revolve(profile on +u, axis v, 90deg) on Datum.frame(normal="-y")` | `start` | `-y` | `+x` | `+z` |
| `Revolve(profile on +u, axis v, 90deg) on Datum.frame(normal="-y")` | `end` | `-x` | `-y` | `+z` |
| `Loft(rect, rect above)` | `start` | `-z` | `-x` | `+y` |
| `Loft(rect, rect above)` | `end` | `+z` | `+x` | `+y` |
<!-- features:end -->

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
uv run aicad help    features                           # every feature and sketch: roles, aliases, frames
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
  profile.py     project.toml; process.py: the processes, their lints, the materials
  cache.py       the build cache
  worker.py      the build worker process; client.py talks to it
  actions.py     the actions the CLI and the worker serve
  cli.py         the aicad command
  mcp_server.py  aicad mcp serve --stdio
examples/        a wall bracket, an enclosure project, a bookshelf
tests/           uv run pytest -q
docs/            the design spec and the milestone plans
```

Run the tests with `uv run pytest -q`. The `crash` tests deliberately crash OpenCascade in a worker subprocess; the worker exits quietly on a fatal signal, so no macOS crash reporter opens. The long random fuzz run is `uv run pytest tests/kernel/test_fuzz_ops.py -k random --hypothesis-profile=fuzz`; a native crash there prints its stack and stops the run with the signal's number as exit code (11 for SIGSEGV), again without the crash reporter.

## License

Apache-2.0 (see `LICENSE`). Third-party engines under GPL (e.g. CalculiX, Gmsh), if used later, run only as separately installed programs, never imported or bundled.
