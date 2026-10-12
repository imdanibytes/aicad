# aicad

AI-native parametric CAD in Python, on OpenCascade. Each part says how it is made (3D printed, sintered, CNC machined, or nothing in particular) and what of, so one assembly can mix printed, milled and wooden parts.

A part is a Python class, much like a PyTorch `nn.Module`: typed, unit-aware params, and a `build()` that records features by assigning them to `self.<name>`. An assembly is a class too: its `build()` assigns child parts and places them. Every feature, face and port gets a stable dotted path (`bracket.base.top`), so an AI can name what it means without inventing IDs. A build never raises for a modelling mistake. It returns diagnostics (errors, and lints for each part's manufacturing process) and the results of the part's own `checks()`, as text and as JSON, and it ends with the skills that apply to the design, each with the Check items to answer. The CLI and an MCP server give an AI agent the same tools: build, inspect, measure, query, render, export, the hardware catalog and the skills.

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


if __name__ == "__main__":
    print(build(Bracket()))
    print(build(Bracket(wall=0.5 * mm)))
```

Lengths are `mm`, `cm` and `inch` (`from aicad import inch`; `1.5 * inch` is 38.1mm), angles are `deg`. In a string, as in `project.toml` and `-o`, the inch is written `in` (`"1.5in"`), since `in` is a Python keyword.

`clearance(M3)` comes from the hardware catalog: the ISO 273 hole plus the printer's clearance allowance. `process = "fdm"` makes the printing lints (`thin-wall`, `potential-overhang`, `exceeds-build-volume`) apply; without it, and with no project default, only the checks you ask for would catch the thin wall. Run as a script (`python bracket.py`), the second build is too thin:

```
ok — 2 checks passed
FAILED — 1 check passed, 1 failed, 2 warnings
bracket.py:18  bracket  FAIL     min_wall   thinnest wall is 0.5mm (in bracket), expected >= 0.8mm
    at (0, -1.25, 0.25)mm
bracket.py:11  bracket  warning  thin-wall  wall between bracket.base.top and bracket.base.bottom is 0.5mm thick (min 0.8mm; heuristic: opposite flat faces)
bracket.py:12  bracket  warning  thin-wall  wall between bracket.upright.back (+1) and bracket.upright.front is 0.5mm thick (min 0.8mm; heuristic: opposite flat faces)
```

Each build's first line counts; each failure is spelled out under it, then the warnings. `--checks` lists the passing checks too.

`aicad build bracket.py -o wall=0.5mm` gives the same diagnostics without editing the file, with the part tree's line first and, last, the skills that apply and their Check items (see [Skills](#skills)).

## An assembly

A part has a body; an `Assembly` has child parts and no body of its own. Each child is placed with `.at(x, y, z, turn=)`, `.on(ref)`, or `joint(anchor, moving)`, which brings a child's port onto a port or datum, facing it. The assembly's `checks()` hold the checks between its children: `gap(a, b, at_least=, at_most=)` between two faces, `no_interference(a, b)`, `fits(a, inside=b)`. `.at()` also takes one `Pose(u, v, n, turn)`, on a child, a sketch or a feature alike: `Peg().at(Pose(20*mm, 5*mm, turn=90*deg))`; `turn=` turns a child about +z (`.at(x, y, z, turn=)`), which is how a gear is phased.

```toml project.toml
[project]
process = "fdm"
material = "petg"
```

```python
"""A pen pot standing in a desk tray: two printed parts, the tray placed with
.at() and the pot jointed to the tray's floor, so it moves with the tray."""
from aicad import Assembly, Extrude, Length, Part, Sketch, deg, gap, joint, min_wall, mm, no_interference


class Tray(Part):
    width: Length = 120 * mm
    depth: Length = 80 * mm
    floor: Length = 3 * mm
    rim: Length = 6 * mm  # the walls' height above the floor
    wall: Length = 2 * mm

    def build(self):
        self.body = Extrude(Sketch.rect(self.width, self.depth), self.floor + self.rim)
        inside = Sketch.rect(self.width - 2 * self.wall, self.depth - 2 * self.wall)
        self.pocket = Extrude(inside.on(self.body.end), self.rim, cut=True)
        self.port("seat", self.pocket.end)  # the floor's top: n +z, u +x, v +y, at its centre
        self.port("end_wall", self.pocket.side["-u"])  # the inside of the -x wall

    def checks(self):
        yield min_wall()


class Pot(Part):
    radius: Length = 20 * mm
    height: Length = 90 * mm
    wall: Length = 2 * mm

    def build(self):
        self.body = Extrude(Sketch.circle(self.radius), self.height)
        inside = Sketch.circle(self.radius - self.wall)
        self.hollow = Extrude(inside.on(self.body.end), self.height - self.wall, cut=True)
        self.port("foot", self.body.start)
        self.port("side", self.body.side)


class DeskSet(Assembly):
    def build(self):
        self.tray = Tray().at(0 * mm, 0 * mm, turn=90 * deg)  # its long side runs front to back
        self.pot = Pot()
        joint(self.tray.seat, self.pot.foot, offset=(-30 * mm, 0 * mm, 0 * mm))  # along the tray's own u

    def checks(self):
        yield gap(self.pot.side, self.tray.end_wall, at_least=5 * mm, at_most=10 * mm)
        yield no_interference(self.pot, self.tray)


__main_part__ = DeskSet
```

The `toml project.toml` block is the project the file lives in (below). The joint's offset is in the tray's own frame, so turning the tray takes the pot with it. Ports are how an assembly names a child's faces: `self.tray.seat`, not `self.tray.pocket.end`. Ports and params share one namespace: `self.port("floor", ...)` in `Tray` is refused (`duplicate-name`), since `floor` is a param. So in the assembly `self.tray.floor` is always the param, 3mm, and `joint(self.tray.floor, ...)` or `.on(self.tray.floor)` says so: `tray.floor is a parameter of tray (3mm), not a face or port`. Several copies of a part are one pattern, `Pot().at_each([...])` (the bookshelf's posts).

**Sub-assemblies.** A machine is made of repeated sub-assemblies: two belt axes, four corner brackets. Build one as an `Assembly` in its own frame and place it twice, the second `.at(..., turn=90*deg)`. A parent's checks name only what a child exports: `self.port("carriage", self.carriage)` exports a part, `self.port("travel", self.slide)` a motion of the child's own parts (a `mech.Slide`, `Swing`, `Follower` or `Train`), and a level up `self.port("pen", self.head.pen)` re-exports a child's export, one level at a time (`self.gantry.head.pen` is refused). The machine names them through the child, `self.x.carriage` and `self.x.travel`, in any check: `no_interference`, `gap`, `screw_fits`, `reach(..., at=self.x.travel.to(40*mm))`, `belt_ok`, `drives`, `holds`, and `mech.turns(self, [self.x.travel, self.y.travel])`, each motion moved in its own sub-assembly's axes. A check that reaches a part the child does not export is refused, naming the port to add (`plotter.x.carriage is inside x, which does not export it: add self.port("carriage", self.carriage) in BeltAxis.build()`), and messages name parts by their path (`x.carriage at 40mm`). [examples/plotter/](examples/plotter/) is a whole machine built this way; `aicad help addressing` has the rules.

**Face frames.** `.on(face, offset=(u, v))`, `Holes(at=[(u, v)])` and a joint's offset measure from the face's centre along its frame. n is the outward normal; v is the part's +z projected onto the face (its +y when the face is horizontal), and u = v × n, to your right as you face the face. So on a box's `top`, u is +x and v is +y; on its `bottom`, u is −x; on its `front`, u is +x and v is +z. Role names follow the feature's placed orientation, not the world: a box placed `.on(x.bottom)` hangs down, so its `top` points down (−z). `aicad help frames` has the rules, and `aicad help features` the default-pose frames of the common roles. `aicad inspect` shows both: a face gives its frame (`frame  origin (0, 120, 18)mm  n +z  u +x  v +y`) and a feature lists which way each of its faces points (`face shelf.foot1.top  n -z`).

## The examples

Each is built clean in CI (`tests/test_m2c_examples.py`, `tests/test_m2d_examples.py`), and each follows the skills its build lists. The renders marked M2c show them before M2d brought them to the skills.

- [examples/wall_bracket.py](examples/wall_bracket.py): a single printed file, a shelf bracket for a 120mm shelf. One `Sketch.path` profile (a wall leg and an arm, each edge keyed) and a gusset web below the arm, modelled lying on its side as it prints, so the arm's bending runs along the layers. The shelf port is the arm's flat top, `load="-y"` (down in use); catalog screws into the wall, the top one just under the arm, and up through the arm into the shelf. Follows `mounting-and-bracing`. [profile](docs/images/m2d/examples/wall-bracket-bottom.png), [iso](docs/images/m2d/examples/wall-bracket-iso.png); M2c: [iso](docs/images/m2c/wall-bracket-iso.png), [front](docs/images/m2c/wall-bracket-front.png), [section](docs/images/m2c/wall-bracket-section-iso.png)
- [examples/enclosure/](examples/enclosure/): a project. A printed `Shell` case with standoffs and blind insert holes, a lid with a lip, screwed down with countersunk `M3_FLAT` screws (`hole.clearance(..., seat="countersink")`) into `hole.insert` bosses, `screw_fits` checking their length, a knob press-fitted on the board's D-shaft (`hole.bore(D_SHAFT_6, fit="press")`), print files from `export --each`, and the bought-in PCB jointed onto the standoffs by its hole pattern. The board declares its USB-C socket as a port with `USB_C`; a `Plug` jointed there cuts the opening (`Cut(self.case, by=self.plug)`), through a wall thinned to 1.2mm in front of the socket so a plug seats. PETG, the board FR4 (`process = "none"`); its heights one `Stack`. Follows `housing-electronics` and `fitting-parts`. [iso](docs/images/m2d/examples/enclosure-iso.png), [the opening](docs/images/m2d/examples/enclosure-left.png); M2c: [iso](docs/images/m2c/enclosure-iso.png), [section](docs/images/m2c/enclosure-section-right.png)
- [examples/bookshelf/](examples/bookshelf/): furniture, 1.6m tall, in the casework convention. Two pine sides floor to top; a raised bottom shelf, three shelves (a part pattern on `Datum.offsets` levels) and a top between them; a plywood back jointed to a datum. The wood kit cuts the joints: each shelf in a `wood.dado` in each side, the top and the back in `wood.rebate`s. `process = "none"`, so no printing lint runs. Follows `making-joints`. [iso](docs/images/m2d/examples/bookshelf-iso.png), [section](docs/images/m2d/examples/bookshelf-section-front.png); M2c (tapered posts): [iso](docs/images/m2c/bookshelf-iso.png)
- [examples/knob/](examples/knob/): the revolve idiom. A knob for a 6mm D-shaft: a `Revolve` of a `Sketch.path` half-section on `Datum.axial("+z")`, its top edge rounded with `arc_to(..., center=)`, 18 grip ribs as one `polar` pattern, and a D bore sized with `fit(self.shaft, "press")` from the project's `[fits]`; the bore's 6mm roof is a bridge, allowed on the bore alone. Follows `designing-for-fdm`. [iso](docs/images/m2c/knob-iso.png)
- [examples/gearbox/](examples/gearbox/): a planetary gearbox printed in PETG (G1). `mech.Planetary.options` picks the tooth counts; `mech.SpurGear`s and a `mech.RingGear` sit at the gearbox's poses for an `Angle` param, `crank`, so `-o crank=3deg` turns the whole train; the carrier is an ordinary part. `GB.checks()`, `mech.meshes` and `mech.turns` prove it meshes and turns (the Gears section below). Follows `building-mechanisms`, `designing-for-fdm` and `working-to-a-standard`. [iso](docs/images/g1/gearbox-iso.png), [top](docs/images/g1/gearbox-top.png)
- [examples/slide/](examples/slide/): a linear slide's drive, carriage and clamp printed in PETG (G2a). A 30:1 `mech.WormPair` (a worm on a stepper's D-shaft, a helical wheel), a 24-tooth pinion on the wheel's shaft and a `mech.Rack`, chained in a `mech.Train`, so one `travel` param (`-o travel=20mm`) places every member; a carriage jointed to the rack's back and carried with it past a fixed rail, locked by an M10 thumb screw (`Thread`) in its tapped hole (`hole.tapped`). `mech.meshes`, `mech.turns(self, train)` over a period and over the whole stroke, and `threads_mate` prove the drive turns, the carriage clears the rail end to end and the clamp's threads mate (the Gears and Threads sections below). Follows `building-mechanisms`, `designing-for-fdm` and `working-to-a-standard`.
- [examples/stage/](examples/stage/): a motorised focus stage for a USB microscope, printed in PETG (D1). Every bought-in part is an `aicad.parts` part: a NEMA 17 on a plate made to the `nema_motor` card, a helical coupler, a Tr8x2 lead screw fixed at the coupler only, its T8 nut's flange under the carriage, two 8mm rods (one pressed, one sliding) and four LM8UU pressed against lips (`hole.bore(LM8UU, fit="press", shoulder=True)`); the frame screws down to a base plate's nut traps (`hole.nut_trap(M3)`). `mech.turns(self, train)`, the screw driving a `mech.Slide`, proves the 70mm stroke, `screw_fits` every screw's length and `reach` the key of every screw driven in place (the frame's, the plate's, the coupler's set screws and the motor's, these with the carriage lowered, `at=slide.to(0*mm)`: raised, the carriage blocks them); the T8 nut's four M3 are driven at the bench, before the lead screw goes through it. Follows `building-mechanisms`, `designing-for-fdm`, `fitting-parts` and `working-to-a-standard`.
- [examples/plotter_axis/](examples/plotter_axis/): one X axis of a pen plotter, printed in PETG and ASA (G2b). A NEMA 17 under a bridge made to the `nema_motor` card drives an open GT2 belt (`mech.Belt`) over a 20T pulley and a 20T idler, its two ends pressed into printed tooth clamps (`hole.belt_clamp()`) on a carriage that runs on two 8mm rods and four LM8UU; the idler rides a slider locked by an M3 pull screw into a captive nut, the belt's tensioner. An SG90 on the carriage lifts the pen: a `mech.Swing` on its horn and a `mech.Follower` on the pen's sleeve, gravity lowering it. `mech.belt_ok` (its frame rule too), `mech.drives`, `mech.sag`, `mech.lifts` and `mech.turns` (the band re-solved at every step) pass, `holds` on its belt loop (the rods bearing on the motor's bridge and the idler's mount, both screwed down to the board, their screws rated as the board's support), and every screw's length and reach. `-o travel=60mm` moves the carriage (-60 to 60mm), `-o lift=30deg` lifts the pen. Follows `building-mechanisms`, `designing-for-fdm`, `fitting-parts` and `working-to-a-standard`.
- [examples/plotter/](examples/plotter/): an A6 pen plotter printed in PETG (A1), the first whole machine. One `BeltAxis` sub-assembly (a NEMA 17 driving a GT2 belt round an idler on a tensioner, a carriage on two rods and four LM8UU) placed twice, the bed's turned 90deg, each exporting its travel, belt, carriage and the parts the machine checks; an SG90 pen lift on X's carriage; a printed base split in four tiles (`fdm.split`) on rubber feet. `mech.turns` over both axes' rectangle and over the pen lift, `belt_ok` on both belts, `drives`, `holds` on both belt loops and on the bed's weight through its bearings (sliding joints), and every screw's `reach` on the desk pass. Follows `building-mechanisms`, `designing-for-fdm` and `fitting-parts`.
- [examples/router/](examples/router/): a desktop CNC router of 6061 plates, machined (R1): 300 x 300 x 80mm of travel, a moving table on Y under a fixed gantry. One ball-screw `Stage` (an SFU1204 on a BK10 and a BF10, MGN12H blocks, a NEMA 23 at 48V through a slit coupler) placed three times, Z on X's plate; a 52mm DC spindle with a 1/4in cutter in its ERM11 collet, an MDF spoilboard, a drag chain on X, and five rated feet under its 48.3kg. Its 156 checks pass, no warnings, in about 65s cold: `mech.turns` over the three axes with the cutter allowed 2mm into the spoilboard, `mech.covers` on the 300 x 300 working area, `mech.drives` on each axis against a stated 30N cut (Z held by a 35N counterbalance), every bought part's screws fitted and reached, and `feet_ok`. Follows `building-mechanisms` and `machining-parts`.

Each skill's example builds a piece of its own, none of them one of these (`aicad skill NAME --example`): a lead-screw stand (`building-mechanisms`), a printed wall hook (`designing-an-object`), a pine drawer (`making-joints`), a headphone hanger (`mounting-and-bracing`), a flange block for a 608 bearing (`fitting-parts`), a sensor box with a USB-C socket (`housing-electronics`), a phone stand printed on its side (`designing-for-fdm`), an aluminium adapter plate (`machining-parts`) and a plate for a NEMA 17 stepper (`working-to-a-standard`). [renders](docs/images/m2d/skills/)

## A project

```
my-enclosure/
  project.toml      # the default process and material, the printer ([fdm]), fits, materials
  parts/
    enclosure.py    # one top-level part or assembly per file; imports between them from the root: from parts.pcb import Pcb
    pcb.py
  out/              # renders and exports (gitignore it)
  .aicad/cache/     # the build cache (gitignore it)
```

A file that defines several parts names the one to build with `__main_part__ = Enclosure`, or the target picks one: `parts/enclosure.py:Lid`. A helper module of shared part classes under `parts/` sets `__main_part__ = None`: `aicad test` skips it, and its classes are still built by name (`parts/shared.py:Bracket`) or imported.

The project root is on Python's path, not `parts/`: one part file imports another by its path from the root, `from parts.pcb import Pcb` (`from pcb import Pcb` is an `import-error` that names this form).

**Process.** aicad does not assume 3D printing. `project.toml` sets the project's default process under `[project]`: `fdm` (printing), `sls` (powder sintering), `cnc` (machining) or `none`. Without one, a project with a `[printer]` (or `[fdm]`) section is `fdm`, and anything else, including no `project.toml`, is `none`. Only `fdm` has lints so far.

```toml
[project]
process = "fdm"
material = "petg"

[fdm]                  # the printer; [printer] is its old name
min_wall = "1.2mm"
build_volume = ["220mm", "220mm", "250mm"]

[fits]                 # allowances: hole to a printed hole spec; clearance() adds clearance; fit(d, "press") press
hole = "0.2mm"
clearance = "0.3mm"
press = "-0.1mm"

[materials.fr4]        # add to, or override, the built-in materials
density = "1.85g/cm3"
```

## Processes and materials

A part can set its own `process` and `material` as class attributes. A part that sets neither inherits its nearest ancestor's, and then the project's. Each part is linted for its own process, and `mass()` uses each part's own material:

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

With `[project] process = "none"` and `material = "oak"`, the same 0.6mm sheet is too thin only where it is printed, and the build's skills follow from what it uses: `designing-an-object` for every build, `designing-for-fdm` for the printed panel and `machining-parts` for the milled one; `making-joints` would follow from two oak parts with no process, but one oak veneer among a metal and a printed panel has nothing to join in wood:

```
$ aicad build parts/kit.py
kit  0 ports
  kit.metal  0 ports
  kit.printed  0 ports
  kit.veneer  0 ports
ok — 0 checks passed, 1 warning
parts/kit.py:6  kit.printed  warning  thin-wall  wall between kit.printed.sheet.top and kit.printed.sheet.bottom is 0.6mm thick (min 0.8mm; heuristic: opposite flat faces)
skills: designing-an-object, designing-for-fdm, machining-parts (aicad skill NAME, aicad://skills/NAME)
check designing-an-object (every build):
  [ ] intake: The part file's docstring records the purpose, what it holds or carries, how plain or fancy, and the known constraints (sizes, process, material, tools, fixings), each marked given or assumed.
  [ ] options: The docstring lists at least two options considered, the one chosen, and why; where two structures are both plausible (a finger joint or a rebate, a bracket or a cleat), both are modelled and the why cites aicad compare of them (its numbers and differences).
  [ ] pieces: One Part per physical piece, each with its process and material; an Assembly places them (one-piece objects are one Part).
  [ ] loads: Every port where the object carries something or is carried states load=, pointing into the face (the force the mating part puts on it), on a face that really bears there: no load-unsupported warning (inspect shows each port's load); a part carried on a hole-pattern port (which takes no load=) states it on a face port at the same interface; a lid resting on its box needs none.
  [ ] skills-answered: Every Check item of every skill the build lists is answered with evidence (a measure, a render, a check() or the line of code), or marked not applicable with the reason (a hook has no shelf to fix).
  [ ] checks-pass: The build is ok, every check passes, and every warning is fixed or allowed narrowly (allow(..., on=port)) with a reason.
  [ ] measured: Each size the user gave is measured on the built model (aicad measure) and matches.
  [ ] explained: The answer says where the design departs from a skill's convention, and why.
check designing-for-fdm (process fdm):
  [ ] orientation: The docstring says which face lies on the bed and why (the load along the layers, a flat face down, no support); the part is modelled that way up, or its class's print_direction (else the project's [fdm] print_direction) says how it prints.
  [ ] layers: A part that bends, hooks, clamps or flexes has the bend in the layers' plane (a hook, a clip or a bracket prints on its side), and the build has no load-across-layers warning; the lint reads a load's direction, not the bending it causes, so the docstring's orientation is the evidence for a bend; a tab or lug that bends across its layers is the classic printed failure: holds() checks it (about half the strength in them, aicad help structure).
  [ ] bed-face: The face on the bed is flat and large enough to hold the part down, and no other feature reaches below it (a render along the print direction shows it); a part larger than the bed is cut with fdm.split (half-lap seams, aicad help fdm), not shrunk.
  [ ] overhangs: No face faces down more than 45deg from vertical (no potential-overhang warning): a ledge gets a 45deg chamfer or cone under it, or the part is turned; no allow() for it.
  [ ] round-tops: A hole or round underside in a wall that stands upright in the print is round only up to [fdm] max_round_top (5mm, typical) across; a wider one has a teardrop or pointed top, 45deg sides pointing up the print direction (a connector's opening too).
  [ ] bridges: A flat roof (a bridge) spans about 10mm or less (typical) and is the only overhang allowed, by allow("potential-overhang", on=<its feature>) with its span in the reason, never a whole-part allow; a pointed top or a cone replaces it where the shape allows. Not applicable without a flat roof.
  [ ] walls: Every wall is at least the project's min_wall (1.2mm, three lines of 0.4mm, typical; 2mm where a screw, insert or clamp load goes through it) and about uniform: min_wall() passes and there is no thin-wall warning; a wall that must be stiffer gets ribs, not thickness.
  [ ] hollow: A hollow over a solid base (a bin, a holder, a pot, a block of pockets: a floor thicker than its walls, or a foot or step below it) is a pocket cut down from the top that stops above the bed, not a Shell. Not applicable without one, or to a case whose floor is a wall like the others (a Shell, housing-electronics).
  [ ] corners: Inside corners on the load path are filleted, 1mm or more (typical).
  [ ] flex: A flexing feature (a snap beam, a clip's jaws, a snap-in slot) flexes in the bed's plane, tapers from root to tip, has a root fillet half its thickness or more, and is PETG or nylon, not PLA. Not applicable without one.
  [ ] bed-chamfer: The bed face's edges have a 0.4 to 0.5mm chamfer against the first layer's flare (elephant's foot), or the docstring says why not (a face that mates flat).
  [ ] standard: A part made to a published standard (a Gridfinity bin, a D-shaft bore, a motor's face) takes every dimension from it, corner radii included, as working-to-a-standard says. Not applicable otherwise.
check machining-parts (process cnc):
  [ ] stock: The docstring names the stock the part is cut from (a plate's or a bar's thickness, a round bar's diameter), and a check() keeps the part's sizes within it.
  [ ] setups: Every feature is reached from as few sides as possible (one or two setups, named in the docstring, each with the faces it is clamped by and the datum face it is measured from); nothing needs a cutter under an overhang (an undercut) unless a special cutter is named.
  [ ] inside-corners: Every vertical inside corner of a pocket, slot or step is rounded, about 1.3 times the cutter's radius and at least a third of the cavity's depth (typical), in a check(); where a square part must seat, dog-bone reliefs instead, or the mating part's corners stated as at least as round. Not applicable to a turned part.
  [ ] pocket-depth: Each pocket's depth is at most 4 times its narrowest width, and each blind or drilled hole's depth at most 4 times its diameter (10 times only where it must be, and said so), typical, each in a check(). Not applicable to a turned part with no pocket or deep hole.
  [ ] walls: Walls are at least 0.8mm in metal and 1.5mm in plastic (typical): min_wall(t) in checks() (min_wall() alone reads [fdm]).
  [ ] holes: Holes are standard drill sizes (ISO 273 clearances from hole.clearance(), tap drills from hole.tapped(), as in resources/numbers.md, otherwise whole or half millimetres, typical); a tapped hole is its tap drill (the screw's diameter less its pitch, for ISO coarse threads) with about 1.5 to 2 times the diameter of thread in aluminium (more adds little), and the thread is named on the port's hardware= and in the docstring (hole.tapped keeps a machined thread cosmetic).
  [ ] heads: A screw head that must sit flush or below is hole.clearance(screw, seat="counterbore") (DIN 974-1: M3 6, M4 8, M5 10, M6 11mm, from the standard) or seat="countersink" with a flat head (ISO 10642, 90deg), with about 3mm or more of material left under it.
  [ ] tolerances: Only fits carry a tolerance tighter than the shop's default (about ±0.1mm, typical): a bearing bore (M7/N7 for a pressed outer ring, H7 only for a slide-in seat), a dowel hole (H7), a locating face; each is stated in a check() or the docstring with its fit, the project's [fits] press and close set to the machined fits, and nothing else is.
  [ ] edges: Outside edges are broken with a 0.2 to 0.5mm chamfer or round (typical), every one (a turned part's rim, its raised face's edge, its bore's mouths), and each tapped hole's entry is chamfered; a pocket floor's own corners may stay as the end mill leaves them.
  [ ] turned: A round part (a flange, a hub, a collar, a spacer) is turned: a Revolve of its half-section, chamfered on its edges, with holes off its axis (a bolt circle) drilled after, straddling the centre lines: Holes(at=polar(n, r, start=180deg/n)). Not applicable to a milled part.
  [ ] standard: A part made to a published standard (a pipe flange, a shaft, a motor's face) takes every dimension from it, as working-to-a-standard says. Not applicable otherwise.
$ aicad inspect parts/kit.py
part kit (Kit)  parts/kit.py:19
  kind assembly
  process none (project default)  material oak 0.75g/cm³ (project default)
  part kit.metal (MilledPanel)  parts/kit.py:9
    kind part  placed at (-90, 0, 0)mm turn 0deg
    process cnc (own)  material aluminium_6061 2.7g/cm³ (own)
    feature kit.metal.sheet (Box)  parts/kit.py:6
  part kit.printed (PrintedPanel)  parts/kit.py:14
    kind part  unplaced (on the owner's origin)
    process fdm (own)  material petg 1.27g/cm³ (own)
    feature kit.printed.sheet (Box)  parts/kit.py:6
  part kit.veneer (Panel)  parts/kit.py:4
    kind part  placed at (90, 0, 0)mm turn 0deg
    process none (project default)  material oak 0.75g/cm³ (project default)
    feature kit.veneer.sheet (Box)  parts/kit.py:6
$ aicad measure parts/kit.py "mass(kit)"
mass(kit) = 13.5936g  at (-37.1822, 0, 0.3)
```

The built-in materials are `pla`, `petg`, `abs`, `nylon` (SLS/MJF PA12, 1.01g/cm³; `pa12` is the same entry; FDM PA6 is about 1.14g/cm³, so define your own), `aluminium_6061`, `steel`, `stainless_316`, `brass` (8.5g/cm³) and `fr4` (1.85g/cm³) (both typical), `pine`, `oak` and `plywood`. A part with no material named anywhere is the project's anonymous material, shown as `default` (`[material] density`, PLA's 1.24g/cm³ unless set). An unknown process or material stops the build (`unknown-process`, `unknown-material`). Checks you ask for, such as `min_wall()`, run whatever the process.

## Modelling

A shape is a **sketch** placed on a face or a datum, then an operation on it:

- **Sketches**: `Sketch.rect`, `circle`, `slot`, `polygon`, `d_shape`, and `Sketch.path()` for any outline of lines and arcs (`.line_to`, `.arc_to(p, radius=)`, `.arc_to(p, through=)`, `.arc_to(p, center=)`, `.fillet`, `.close()`, `.mirror("v")`). A segment's `key=` names the face it becomes (`side["round"]`). `Sketch.rect` (and `Box`) has square corners: a rounded rectangle is a path with `.fillet(r)` at each corner and `.close(fillet=r)` at the start (`rounded()` below).
- **Operations**: `Extrude(sketch, depth)` (`cut=True` cuts, `taper=` tapers), `Revolve(sketch)` about the sketch's v, so a half-section drawn on `Datum.axial("+z")` turns about the z axis (the knob), `Loft` between sections, `Split` a body at a datum, `Draft` faces, `Shell` to hollow, `Holes(spec, depth=None, at=[(u, v)]).through(face)` (a hole spec, `hole.clearance(M3)` and the rest below; a bare diameter `Holes(3.4*mm)` cuts exactly that, nothing added), `Fillet` and `Chamfer` on `edges_of=face` or `edges_between=(a, b)`. `Box` and `Cylinder` are `Extrude` shorthands: a `Box` has the aliases `top`, `bottom`, `front`, `back`, `left`, `right`; a `Cylinder` has `top` and `bottom` (its round face is `side`).
- **Datums**: `Datum.offset`, `Datum.offsets` (named levels), `Datum.frame` (a plane anywhere, any way round) and `Datum.axial` (the plane through an axis).
- **Patterns**: `.at_each(poses)` on a sketch, a feature or a part, with `grid(nu, nv, pitch_u, pitch_v)` and `polar(n, radius)`; `pattern[i]` is one instance. A pose is `(u, v)`, `(u, v, n)` (n along the frame's normal), `Pose(u, v, n, turn)` or a point of the part, `xyz(x=, y=)` (after `.on(face)` with no offset), so a part can be placed in 3D: `Peg().at_each([(0*mm, 0*mm, 0*mm), (20*mm, 0*mm, 30*mm)])`.
- **Assemblies**: `.at()`, `.on()` and `joint(anchor, moving, offset=, turn=, flip=)` place children; `gap(a, b, at_least=, at_most=)`, `no_interference`, `fits` check them.
- **Sizes from the catalog and the project**: a hole spec names the hardware and what the hole is for, `hole.clearance(M3)`, `hole.clearance(M3_FLAT, seat="countersink")`, `hole.insert(M3_HEATSET)`, `hole.bore(D_SHAFT_6, fit="press")` (Holes, below, and `aicad help holes`); a printed bearing seat is `hole.bore(BEARING_608, fit="press")` (22.1mm, never under the ring), while `fit(BEARING_608, "press")` is the old helper for a machined seat or an explicit `[fits]` allowance, its modelled interference declared with `no_interference(allow=)`. The older `clearance(M3)`, `insert_hole(M3_HEATSET)` and `fit(24*mm, "press")` still work, as bare sizes. The catalog has M2.5 to M6 bolts and ISO 10642 flat heads (`M3_FLAT` to `M6_FLAT`), the #6-32 wall plate screw (`UNC6_32`, `aicad catalog 6-32`), the 1/4-20 and 3/8-16 camera screws (`UNC1_4_20`, `UNC3_8_16`), M2.5 to M4 inserts, shafts (`D_SHAFT_6`, `SHAFT_1_4`) and panel parts (`PANEL_M8`, `PANEL_M12`, `JACK_712A`), Keystone's battery contacts for AA, AAA, C and D cells (`KEYSTONE_209` and the rest, `aicad catalog contact`, which the `cells` card sizes a bay from), and #6 to #12 wood screws, countersunk and pan head (`WOOD_8`, `WOOD_8_PAN` and the rest, `aicad catalog wood screw`, whose pilots and countersinks the `wood_screws` card gives); `aicad catalog bolt` shows how to declare one it lacks (`Bolt(..., clearances={...})`, `Insert(...)`).
- **Joints between parts**: in an `Assembly`, `Cut(target, by=tool)` cuts one child by another (or by a `Tool`, a body that only cuts), and `meeting(a, b)` is where two children overlap. Cuts on one target apply in the order recorded, and a tool wholly inside its target (a screw modelled inside a solid part) leaves a closed void: `internal-void` warns. The wood kit names the joints a woodworker cuts, made of exactly these: `self.fl = wood.finger_joint(self.front, self.left, reason="...")`, `wood.rebate`, `wood.dado`, `wood.groove`, `wood.mitre`, `wood.butt`, and `wood.butt_hinge(self.back, self.lid)`, which places the hinges and cuts their mortises (`from aicad.kits import wood`). Size the boards to overlap by the joint's depth (`wood.dado_depth(18*mm)` is 6mm) and the kit cuts it; a joint a woodworker would not cut is `bad-joinery`, with the fix (the `making-joints` skill).
- **Loads and plugs**: `self.port("shelf", self.arm.top, load="down")` says which way the mating part pushes, in the part's own axes. The load lints read it: `port-obstructed` (material stands on the port's face), `load-on-brace` (the load bears on a slope, or pulls the part off the face: a bracket upside down), `load-across-layers` (a printed part loaded across its layers; `[fdm] print_direction` says how it prints) `load-unsupported` (a load on a face nothing bears on: state it where the parts touch) and `load-unstated` (a part jointed by a hardware hole pattern, a board on its standoffs, with no load where it touches its carrier: the pattern takes no `load=`, so state it on the face it rests on). A `Plug(connector=USB_C)` (`aicad.kits.electronics`) jointed to a board's socket port and cut from the case makes the opening the plug needs; `opening-too-small` warns if the plug cannot reach its seat. `aicad help lints` lists every lint (the `mounting-and-bracing` and `fitting-parts` skills).
- **Measuring**: `aicad measure` takes paths and functions: `knob.bore.side[arc].diameter` (a flat face whose outline is one circle has a `diameter` too), `distance(a, b)`, `mass(x)`, and `bbox(x)` of a part, or of a feature, an instance or a pattern for what it contributes (`bbox(knob.ribs[0])`); `.bbox_center` is the middle of a part's or a face set's box (`knob.bbox_center`).

A countersink or a counterbore is the hole spec's seat, cut at the head's own size and angle: `Holes(hole.clearance(M3_FLAT, seat="countersink"))`, never a chamfer guessed at the rim. A `Chamfer` on a hole's rim is a lead-in, `Chamfer(0.5 * mm, edges_between=(self.plate.top, self.holes.wall))`: `holes.wall` is the wall of every hole in that `Holes` feature, so this chamfers them all: use one `Holes` per group of holes to treat alike. A query's `tag=` glob matches paths, not op names: `faces(bracket, tag=*sink*)` finds the chamfer named `sink`, so give features meaningful names. The table below is `aicad help features`.

**A stepped, tapered profile with rounded corners** is a ruled `Loft` through sections on `Datum.offsets` levels, one section per level where the profile turns. Every section is the same kind of sketch (here each a `rounded()` path), so the loft's sides keep their keys. Assign the datums to `self` (an inline `Datum` is refused) and index them, `self.levels[i]`. The foot of a Gridfinity bin is one, a 45deg step, a vertical, a 45deg step, with its corners rounded; the numbers below are the standard's (a bin is 41.5mm square on a 42mm grid, 3.75mm corner radius), because a baseplate made to it must take the foot, and its corner radii matter as much as its widths:

```toml project.toml
[project]
process = "fdm"
material = "pla"

[fdm]
min_wall = "1.2mm"
```

```python
"""A Gridfinity-style foot: a ruled loft through four rounded rectangles on four
levels, bottom up, then a slab with the same rounded outline above it."""
from aicad import Datum, Extrude, Length, Loft, Part, Sketch, check, min_wall, mm


def rounded(width, depth, r):
    """A width x depth rectangle about the origin, its corners rounded to r."""
    u, v = width / 2, depth / 2
    return (Sketch.path(start=(-u, -v)).line_to((u, -v)).fillet(r).line_to((u, v)).fillet(r)
            .line_to((-u, v)).fillet(r).close(fillet=r))


# the profile, bottom up: each level's height and its inset from the outline (Gridfinity)
PROFILE = [(0 * mm, 2.95 * mm), (0.8 * mm, 2.15 * mm), (2.6 * mm, 2.15 * mm), (4.75 * mm, 0 * mm)]


class Foot(Part):
    size: Length = 41.5 * mm  # the 42mm grid less 0.5mm
    radius: Length = 3.75 * mm  # the outline's corner radius; each section's is this less its inset
    slab: Length = 2 * mm

    def build(self):
        self.levels = Datum.offsets(self.origin, [h for h, _ in PROFILE])
        self.foot = Loft([rounded(self.size - 2 * inset, self.size - 2 * inset, self.radius - inset)
                          .on(self.levels[i]) for i, (_, inset) in enumerate(PROFILE)], ruled=True)
        self.body = Extrude(rounded(self.size, self.size, self.radius).on(self.foot.end), self.slab)

    def checks(self):
        yield min_wall()
        yield check("the bottom section's corners stay round", self.radius - PROFILE[0][1] > 0 * mm)


__main_part__ = Foot
```

For a bin of several cells, build the body that joins the feet first (a loft that touches nothing yet is refused, `invalid-solid`), then one loft per cell, its sections `.on(self.levels[i], offset=(x, y))`, each assigned to `self` in a loop (`setattr(self, f"foot_{k}", Loft(...))`); a `Loft` takes no `.at_each()`, though a part holding one does. `aicad measure parts/foot.py "foot.foot.start"` gives the bottom's area, 1266.81mm², a 35.6mm square with 0.8mm corners. [iso](docs/images/m2c/foot-iso.png) The `gridfinity` spec card has these sections with their sources (`gridfinity.bin(2, 1, 3).foot_profile()`, and `lip_profile()` and a baseplate's `socket_profile()`), and a bin that follows it has its outline, feet and height checked (`aicad card gridfinity`).

## Gears

An agent never draws a tooth by hand. It starts at the top, `mech.Planetary.options(ratio=, planets=, fits_in=)` (`from aicad.kits import mech`), which picks tooth counts that mesh, fit and assemble, ranked and explained. The kit returns the gears' specs and their poses for any turn of the carrier (`crank`); the agent designs the carrier, the hubs and the bores itself, as ordinary parts. `mech.SpurGear` and `mech.RingGear` are ready-made gears, and `mech.gear_sketch` and `mech.ring_sketch` the outlines for a gear of your own. This is [examples/gearbox/](examples/gearbox/):

```toml project.toml
[project]
process = "fdm"
material = "petg"
```

```python
"""A planetary gearbox printed in PETG: the sun turns on a 5mm D-shaft, the ring is held, and the carrier turns
4.4 times slower. mech.Planetary.options picks the tooth counts (aicad help gears), and every gear sits at its pose
for the crank, so `aicad build parts/gearbox.py -o crank=3deg` turns the whole train.

Intake (all assumed: this is an example): about 4.5:1 from a 5mm D-shaft, inside 60mm across, light hand-turned
loads (no strength rating: torque is not modelled), PETG on a 0.4mm nozzle.
Options: Planetary.options ranks sun 15, planets 18, ring 51 (4.4:1) first; 14/16/46 (4.29:1) and 14/19/52 (4.71:1)
are further from 4.5. Module 1mm is the floor (designing-for-fdm): a 1.25mm set needs a rim over 60mm.
The standard: involute spur gears, 20deg pressure angle, module 1mm, KHK's dimensions, the ring's addendum cut to
0.91 against internal interference; every size comes from GB, none by hand. The D-shaft (bought in, modelled so the
sun's bore is checked against it): 5mm, 4.5mm across its flat (typical; check the motor's drawing).
Printing: each gear flat on its face (its axis along Z, the teeth along the layers); the carrier's plate on the bed,
its pins up. No bed chamfer on the gears: at module 1mm a 0.4mm chamfer would take most of a tooth's top land (0.48mm
at the smallest) at the first layer; tune the first layer, or raise [fits] gear_backlash if the bottom layer binds.
building-mechanisms: bought-in (the 5mm D-shaft, modelled here: aicad.parts has no D-shaft; its flat typical);
stroke (mech.turns over the carrier's turn, every gear at its pose); n/a: guide-rods, bearing-retention,
lead-screw, motor-mount, reach, nut-traps and load-path (no rods, linear bearings, lead screw, motor plate, screws,
nuts or hung load here)."""
from aicad import Angle, Assembly, Extrude, Part, Sketch, deg, fit, mm, no_interference
from aicad.kits import mech

GB = mech.Planetary.options(ratio=4.5, planets=3, fits_in=60 * mm)[0]  # sun 15, planets 18, ring 51, module 1mm
WIDTH = 6 * mm
PIN = 3 * mm
SHAFT_D, SHAFT_FLAT = 5 * mm, 4.5 * mm  # the D-shaft's diameter and the size across its flat


class Carrier(Part):
    """A plate under the gears, a pin up through each planet, and a hole for the sun's shaft."""

    def build(self):
        self.plate = Extrude(Sketch.circle(GB.centre_distance + 5 * mm), 3 * mm)
        self.shaft_hole = Extrude(Sketch.circle(4 * mm).on(self.plate.end), cut=True)
        pins = [(p.u, p.v) for p in GB.planet_poses(0 * deg)]
        self.pins = Extrude(Sketch.circle(PIN / 2).on(self.plate.end).at_each(pins), WIDTH + 0.5 * mm)


class Shaft(Part):
    """The 5mm D-shaft, bought in: not printed, modelled for the checks."""

    process = "none"

    def build(self):
        self.rod = Extrude(Sketch.d_shape(SHAFT_D, SHAFT_FLAT), 15 * mm)


class Gearbox(Assembly):
    crank: Angle = 0 * deg  # the carrier's turn: every pose follows it

    def build(self):
        bore_d = fit(SHAFT_D, "clearance")
        bore = Sketch.d_shape(bore_d, SHAFT_FLAT + (bore_d - SHAFT_D))  # across the flat grows by the clearance too
        self.sun = mech.SpurGear(GB.sun, WIDTH, bore=bore).at(GB.sun_pose(self.crank))
        self.planets = mech.SpurGear(GB.planet, WIDTH, bore=fit(PIN, "clearance")).at_each(GB.planet_poses(self.crank))
        self.ring = mech.RingGear(GB.ring, WIDTH, GB.rim_d).at(GB.ring_pose())
        self.carrier = Carrier().at(GB.carrier_pose(self.crank, n=-3.5 * mm))
        self.shaft = Shaft().at(GB.sun_pose(self.crank, n=-10 * mm))  # turned with the sun, its flat on the bore's

    def checks(self):
        yield from GB.checks()
        yield mech.meshes(self.sun, self.planets, GB.sun_planet)
        yield mech.meshes(self.planets, self.ring, GB.planet_ring)
        yield mech.turns(self, GB, sun=self.sun, planets=self.planets, ring=self.ring)
        yield no_interference(self.carrier, self.planets)
        yield no_interference(self.sun, self.shaft)
        yield no_interference(self.carrier, self.shaft)


__main_part__ = Gearbox
```

Three checks prove it works. `GB.checks()` is analytic and takes milliseconds: undercut, top land, contact ratio and the planetary conditions. `mech.meshes` measures each meshing pair's gap against the mesh's flank gap (`gear-mesh-gap`: a gear misplaced or misphased). `mech.turns` moves the built gears rigidly through one mesh period and fails where two touch (`gear-interference`, naming the crank and the pair). Backlash is one project setting, `[fits] gear_backlash` (0.1mm per gear by default, each tooth's thinning); raise it if printed gears bind. `aicad help gears` has the rest. [iso](docs/images/g1/gearbox-iso.png), [top](docs/images/g1/gearbox-top.png)

Helical gears, worms, racks and trains (G2a) follow the same layers. `mech.GearSpec(20, 1.5*mm, helix_angle=20*deg, hand="right")` is a helical gear: `module` is the normal module, a pair has opposite hands (`mech.Mesh` refuses one hand, naming the fix), and `mech.SpurGear` twists its teeth along a true helix (`Extrude(..., twist=)`; with `herringbone=True`, one Extrude whose two halves twist opposite ways). `mech.WormPair(module=, starts=, wheel_teeth=, worm_d=)` is a worm drive: the worm's axial module, its ratio, lead angle, centre distance and a `self_locking` band that is never a guarantee; `mech.Worm` is a ZI worm swept along a true helix, `mech.WormWheel` a plain helical wheel (point contact). `mech.Mesh(PINION, mech.RackSpec.of(PINION))` is a rack pair (`travel_per_turn` is π·m·z) and `mech.Rack` the rack, running its length along +x from its origin, in `segments=` when it is longer than the bed. A `mech.Train` chains pairs through shared shafts: one input turn places every member (`train.poses(train.input_at(member, position))`), and parts fixed to a member move with it (`carried=`: a carriage jointed to the rack's `back` port).

A slide is proved in two checks, each sweeping from where the members are built, every solid moved rigidly: `mech.turns(self, train)` turns it one period finely (the teeth mesh, at any position), and `mech.turns(self, train, over=train.input_for(self.rack, 80*mm), steps=16, also=[...])` runs the whole stroke coarsely from its start, sampling both ends, so a rack too short fails `gear-mesh-gap` where the pinion runs off it, and a carried carriage that hits the rail fails `gear-interference` (an `also=` pair with neither part moving is refused, naming `carried=`):

```python
"""A worm drive, a rack and the carriage on it: a 30:1 worm turns a wheel, a pinion on the wheel's shaft drives the
rack, built at the start of its 80mm stroke."""
from aicad import Assembly, Datum, Extrude, Length, Part, Sketch, deg, joint, mm
from aicad.kits import mech

DRIVE = mech.WormPair(module=1.5*mm, starts=1, wheel_teeth=30, worm_d=14*mm)  # 30:1, centre distance 29.5mm
PINION = mech.GearSpec(24, 1.5*mm)
RACK = mech.Mesh(PINION, mech.RackSpec.of(PINION))  # 113mm of rack per pinion turn


class Carriage(Part):
    """A block on the rack's back: 60mm along it, 12mm deep, its mount on its +y face."""

    def build(self):
        self.body = Extrude(Sketch.rect(60*mm, 12*mm).at(30*mm, -6*mm), 8*mm)
        self.top = Datum.frame(normal="+y")
        self.port("mount", self.top)


class Rail(Part):
    """A fixed guide beside the carriage's path."""

    def build(self):
        self.body = Extrude(Sketch.rect(200*mm, 12*mm), 8*mm)


class Drive(Assembly):
    x: Length = -100*mm  # the rack's origin at the stroke's start: the pinion 100mm along the 120mm rack

    def build(self):
        self.worm_axis = DRIVE.worm_frame()
        self.worm = mech.Worm(DRIVE, 30*mm)
        self.wheel = mech.WormWheel(DRIVE, 8*mm)
        self.pinion = mech.SpurGear(PINION, 8*mm)
        self.rack = mech.Rack(PINION, 120*mm, 10*mm)
        self.carriage = Carriage()
        joint(self.rack.back, self.carriage.mount, offset=(30*mm, 0*mm, 0*mm))
        train = self.train()
        poses = train.poses(train.input_at(self.rack, self.x))
        self.worm.on(self.worm_axis, turn=poses[self.worm].turn)
        self.wheel.at(poses[self.wheel])
        self.pinion.at(poses[self.pinion])
        self.rack.at(poses[self.rack])
        self.rail = Rail().at(0*mm, -32.5*mm, 15*mm)  # beside the carriage (z 6 to 14mm), 1mm clear of it
        self.allow("potential-overhang", on=self.worm, reason="the worm prints on its end: its flanks overhang")

    def train(self):
        return mech.Train([(DRIVE, self.worm, self.wheel), (RACK, self.pinion, self.rack, -90*deg)],
                          same_shaft=[(self.wheel, self.pinion, 6*mm)], carried=[(self.carriage, self.rack)])

    def checks(self):
        train = self.train()
        yield from DRIVE.checks()
        yield mech.meshes(self.worm, self.wheel, DRIVE)
        yield mech.meshes(self.pinion, self.rack, RACK)
        yield mech.turns(self, train)
        yield mech.turns(self, train, over=train.input_for(self.rack, 80*mm), steps=16,
                         also=[(self.carriage, self.rail)], name="stroke")


__main_part__ = Drive
```

[examples/slide/](examples/slide/) is this drive with D-bores, its carriage locked by an M10 thumb screw in a tapped hole, and its stroke from -40 to 40mm of `travel` proved; `aicad build parts/slide.py -o travel=20mm` moves every member.

## Threads

A screw thread is modelled, never drawn by hand (`aicad help threads`, `from aicad import thread, Thread, threads_mate`). `thread.metric("M10")` is the ISO 68-1 thread at ISO 262's coarse pitch (`thread.trapezoidal("Tr10x2")` a lead screw's), `Thread(M10, length).on(face)` a screw's thread on a face, `Holes(hole.tapped(thread.metric("M10")))` a nut's, and `threads_mate(screw.thread, nut.tapped)` proves they mate: coaxial, engaged at least 0.8·d, and clear over at least 20deg of a turn, the screw turned rigidly to 36 phases. On an FDM part each thread moves `[fits] thread` (0.2mm a side) away from its mate: M6 and up print reliably (M6 at its limit at 0.2mm: M8 and up have room to raise it), M5 warns and below M5 is refused (use `hole.insert` or a pilot). On a machined part `hole.tapped` stays cosmetic (the tap drill, the thread named) unless `modelled=True`.

```python
"""A thumb screw in a printed nut."""
from aicad import Assembly, Cylinder, Extrude, Holes, Part, Sketch, Thread, hole, mm, thread, threads_mate

M10 = thread.metric("M10")
NUT = thread.nut_hex(M10)  # ISO 4032: 16mm across flats, 8.4mm thick


class ThumbScrew(Part):
    def build(self):
        self.knob = Cylinder(15*mm, 8*mm)
        self.thread = Thread(M10, 15*mm).on(self.knob.top)
        self.allow("potential-overhang", on=self.thread, reason="a 60deg thread's flank, as on any printed screw")


class Nut(Part):
    def build(self):
        self.body = Extrude(Sketch.polygon(6, across_flats=NUT.across_flats), NUT.thickness)
        self.tapped = Holes(hole.tapped(thread.metric("M10"))).through(self.body.end)  # one thread: M10's
        self.allow("potential-overhang", on=self.tapped, reason="an internal thread's flank, as in any printed nut")


class Clamp(Assembly):
    def build(self):
        self.screw = ThumbScrew().at(0*mm, 0*mm, -2*mm)
        self.nut = Nut().at(0*mm, 0*mm, 8*mm)

    def checks(self):
        yield threads_mate(self.screw.thread, self.nut.tapped)


__main_part__ = Clamp
```

## Bought-in parts and mechanisms

A mechanism is mostly bought-in parts: a stepper, a coupler, a lead screw and its nut, rods, linear bearings. `aicad.parts` places each as a part (`from aicad.parts import Nema, LinearBearing, LM8UU`): `process = "none"` and a material, so its mass is real; a simple but dimensionally correct body, so `no_interference` and `reach` see it; ports for its mating faces and axes (`Nema(17).face`, `.shaft_tip`; `Coupler(5*mm, 8*mm).seat_a`, `.seat_b`; `FlangeNut("T8").flange`); and every dimension sourced (`aicad catalog lm8uu` prints an LM8UU's 8 x 15 x 24mm and its groove pitch, MYT's catalogue cited, and how to place it). The printed parts that hold them take their holes from them: `hole.bore(LM8UU, fit="press", shoulder=True)` presses a bearing against a retaining lip, `hole.nut_trap(M3)` holds a nut in a hex pocket (ISO 4032's 5.5mm + `[fits] nut`, slotted for a captive nut with `slot=`), and `screw_fits(..., into=<the trap>)` checks the screw reaches past the nut.

Motion is proved the way gears are: `mech.Slide(carriage, along="+z", range=(0*mm, 60*mm))` is a carriage on rods or a rail, and `mech.LeadScrewPair(screw, nut)` a link in a `mech.Train` (travel = lead x turns); `mech.turns(self, slide)` or `mech.turns(self, train, over=60*mm)` sweeps the carriage and what it carries continuously over the stroke and names the first contact. `reach(self.plate.motor_screws)` checks that a hand with the screw's hex key (DIN 911) gets to every screw once the parts are together, at a carriage position with `at=slide.to(0*mm)`; a blocked screw names the part in the way and the fix (the key's short arm, a ball-end key, an access hole). A machine on feet stands on a desk: a screw driven up from under its base is blocked by the plane under its feet, unless it is driven at the bench (`reach(..., desk=False)`). The `building-mechanisms` skill holds the recipes (`aicad skill building-mechanisms`).

```python fragment
from aicad import M3, Assembly, Holes, Part, hole, joint, mm, reach, screw_fits, xyz
from aicad.kits import mech
from aicad.parts import LM8UU, FlangeNut, LeadScrew, Nema


class Carriage(Part):
    def build(self):
        ...  # its block, then an LM8UU pressed down against a lip
        self.pockets = Holes(hole.bore(LM8UU, fit="press", shoulder=True), at=[xyz(x=-26*mm, y=0*mm)]).through(
            self.block.top)


class Stage(Assembly):
    def build(self):
        ...  # the frame, the motor plate, the rods, the carriage (printed parts of your own)
        self.motor = Nema(17, length=40*mm)  # bought-in parts, placed by their ports
        joint(self.plate.motor_seat, self.motor.face)
        self.screw = LeadScrew("Tr8x2", 175*mm)
        self.nut = FlangeNut("T8")
        joint(self.carriage.nut, self.nut.flange)  # the flange under the carriage: its weight bears on it

    def checks(self):  # the stroke, the screws' length and every screw's reach
        lead = mech.LeadScrewPair(self.screw, self.nut)
        train = mech.Train([(lead, self.screw, self.nut)], carried=[(self.carriage, self.nut)], rides=[self.rods])
        yield mech.turns(self, train, over=60*mm)
        yield screw_fits(M3, 8*mm, through=self.plate.motor_screws, into=self.motor.screw_holes)
        slide = mech.Slide(self.carriage, along="+z", range=(0*mm, 60*mm))
        yield reach(self.plate.motor_screws, at=slide.to(0*mm))
```

[examples/stage/](examples/stage/) is a whole focus stage: a NEMA 17 on a plate made to the `nema_motor` card, a helical coupler, a Tr8x2 screw, its T8 nut under a carriage on two rods and four LM8UU, the frame screwed down to a base plate's nut traps, its 70mm stroke and the reach of every screw driven in place proved.

## Belts and drives

A belt is declared, not drawn. `aicad catalog gt2` lists the GT2 pulleys, idlers and belts, each value sourced; `from aicad.parts import Pulley, Idler, Servo` places them as parts. `mech.Belt([(self.pulley, "ccw"), (self.idler, "ccw")], ends=(self.carriage.clamp_a, self.carriage.clamp_b))` names the wraps in order along the belt, each with its sense seen from the belt plane's side, and the two ends clamped in the carriage (`hole.belt_clamp()`, a printed tooth clamp; a port on it is an end). aicad solves the path at the pitch line, its length, wrap and teeth in mesh, and builds the band as a child part. `mech.belt_ok(belt, slide=...)` yields one check per rule, each citing its source (Gates' Light Power & Precision manual for the most): teeth in mesh, wrap, idler sizes, faces, clamps, the spans over the stroke, the length to cut and the tensioner's range (`tensioner=`, a `mech.Slide` on the idler's slider, locked by a screw).

A belt is a link in a `mech.Train`, `(belt, pulley, slide)`, as a lead screw is: `mech.turns(self, slide)` re-solves the band at every step of the stroke, and `mech.turns(self, [slide_x, slide_y])` sweeps two axes together. The motor is sized from the parts' own masses (`mass(part)` reads them in `checks()`): `mech.drives(motor, train, accel=, speed=)` sets the torque at speed against the motor's pull-out (MOONS' curve) and the inertia ratio against Oriental's 10:1; `mech.sag(rod, slide)` the rods' deflection; `mech.lifts(servo, follower)` a servo pen lift, a `mech.Swing` on the horn and a `mech.Follower` riding it. `.at(x, y, z, axis="+y")` lays a rod, a motor or a servo along an axis. `aicad help belts` has the rules and a worked axis.

```python fragment
from aicad import Assembly, Holes, Part, hole, joint, mm, s, xyz
from aicad.kits import mech
from aicad.parts import Idler, Nema, Pulley


class Carriage(Part):
    def build(self):
        ...  # its block, then a toothed clamp at each end, clamp_pitch_offset under the top run
        self.slot_a = Holes(hole.belt_clamp(), at=[xyz(x=-30*mm, y=6.05*mm)]).through(self.block.top)
        self.port("clamp_a", self.slot_a)


class Axis(Assembly):
    def build(self):
        self.motor = Nema(17, 40*mm).at(-150*mm, 0*mm, -2*mm)
        self.pulley = Pulley(20)
        joint(self.motor.shaft, self.pulley.bore)
        self.idler = Idler(20).at(150*mm, 0*mm, 5.75*mm)
        ...  # the carriage, the idler's slider and its tensioner slide
        self.belt = mech.Belt([(self.pulley, "ccw"), (self.idler, "ccw")],
                              ends=(self.carriage.clamp_a, self.carriage.clamp_b), tensioner=self.tension)

    def checks(self):
        x = mech.Slide(self.carriage, along="+x", range=(-90*mm, 90*mm), at=0*mm)
        yield from mech.belt_ok(self.belt, slide=x)
        yield mech.turns(self, x)  # the band re-solved at every step
        yield mech.drives(self.motor, mech.Train([(self.belt, self.pulley, x)]), accel=2000*mm/s**2, speed=200*mm/s)
```

[examples/plotter_axis/](examples/plotter_axis/) is one X axis of a pen plotter: this belt on a NEMA 17, the carriage on two rods and four LM8UU, an idler tensioner locked by a pull screw, and an SG90 pen lift on the carriage, with `belt_ok` (its frame rule too), `drives`, `sag`, `lifts` and `turns` passing, and `holds` on its belt loop.

## Ball screws and a router

A router's axes are ball screws, rails and a spindle, all bought: `aicad catalog sfu1204`, `aicad catalog bk10`, `aicad catalog spindle`, `aicad catalog extrusion`, each value with its source, the conservative one where makers disagree, and a parameter where none publishes one (a spindle's nose, `Spindle("DC52_500W", nose=45*mm)`: measure yours). Every bought part's holes name their screw (a NEMA 23's Ø5.0 takes an M4, a BK10's Ø6.6 under its Ø10.8 counterbore an M6), so `screw_fits` and `reach` read them. `mech.BallScrewPair(screw, nut, supports=(bk, bf), coupler=)` drives a slide as a lead screw does, and `drives` on it gives four results: the torque at the driver's supply (`supply=48`: NEMA 23 pull-out curves at 24, 45 and 75V, Novanta's for its two models and a twin's, typical, for the others) with the cut you state (`force=`), the screw's critical speed and DN limit, its buckling and the thrust a stalled motor pushes into the BK10 (a warning, `stall-thrust`), and whether an axis off level falls when unpowered (a brake, `counter=` or the guides' friction hold it; else a `backdrives` warning names the fix). aicad estimates the cut, `cutting_force(material, cutter, fz=, ap=, ae=)`, and prints its coefficient's source and spread; you state the force you design to, there is no default. `mech.turns(self, [x, y, z], allow=[(cutter, spoilboard, 2*mm)])` sweeps the three axes with the cutter allowed into the spoilboard, `mech.covers(cutter.tip, area, by=[x, y, z])` checks the working area (every slide that moves the tip, Z included), a `DragChain` on a slide rolls at half its travel, and `feet_ok(self)` puts the machine's weight on rated feet. `aicad help screws` and `aicad help cutting` have the rules.

```python fragment
from aicad import Assembly, N, deg, joint, mm, s
from aicad.kits import mech
from aicad.parts import BallNut, BallScrew, Coupler, EndSupport, Nema


class Axis(Assembly):
    def build(self):
        ...  # the bed, the rails (self.rails) and carriages, the table on them (6061 plates of your own)
        self.bk = EndSupport("BK10").at(200*mm, 0*mm, 0*mm, turn=-90*deg)  # the fixed end, at the motor
        self.screw = BallScrew("SFU1204", 450*mm)
        joint(self.bk.shoulder, self.screw.shoulder)  # the screw on the BK10's axis, 22mm up
        self.bf = EndSupport("BF10")
        joint(self.screw.float_shoulder, self.bf.shoulder)
        self.nut = BallNut("SFU1204").at(0*mm, 0*mm, 22*mm, axis="+x")  # on the screw, under the table
        self.coupler = Coupler(6.35*mm, 8*mm, kind="slit")
        joint(self.screw.motor_tip, self.coupler.seat_b)
        self.motor = Nema(23, model="23HS22-2804S")
        joint(self.coupler.seat_a, self.motor.shaft_tip)

    def checks(self):
        slide = mech.Slide(self.table, along="+x", range=(-100*mm, 100*mm), at=0*mm,
                           carried=[self.nut, self.carriages], rides=[self.rails, self.screw])
        pair = mech.BallScrewPair(self.screw, self.nut, supports=(self.bk, self.bf), coupler=self.coupler)
        yield mech.drives(self.motor, slide, via=pair, accel=1000*mm/s**2, speed=100*mm/s, supply=48, force=30*N)
```

`building-mechanisms`' recipe "A router's ball-screw axis" builds this axis whole. [examples/router/](examples/router/) is a desktop router built from one such axis placed three times: 300 x 300 x 80mm of travel, 48.3kg on five rated feet, its 156 checks passing in about 65s cold.

## Frame strength

A printed machine holds its loads or folds; `holds(*path, loads=..., supports=..., deflection=...)` checks which, as a frame of beams (not FEA). The path is the parts the load runs through (a motor's tower, the base, the idler's mount; a part pattern; an `fdm.split`); the loads come from the model (each `mech.Belt`'s tension, the parts' weight, each `mech.drives` check's peak) plus your own `Load(port, force, kind="short")`; the supports are the feet under the path (else the parts off it that hold it), or `Support(...)`. Each part is sliced into beams from its real solid (walls and infill counted), the joints found (screws through a contact patch, contacts, press fits), and each case solved twice, its joints rigid and pinned. Each member's stress is judged against its material's allowable along or across its print direction (`aicad help materials` has the printed strengths and their sources), each screw against its pull-out, bearing and slip, and each answer says where the beam model stops ("not a beam: needs FEA", "folds"). `screw_fits(..., load=)` rates a screw group the same way; `mech.belt_ok`'s frame rule says what tension a belt's tensioner can reach on its frame. `fdm.split(part, at=[xyz(x=0*mm)])` cuts a part larger than the bed into half-lapped pieces whose seams `holds` checks. A rod in a slide bore, or an LM8UU on its rod, is a sliding joint: it carries load across the rod and none along it, so a carriage's weight reaches its end blocks and its base (`holds(self.carriage, self.rods, self.left_end, self.right_end, self.base, loads="weight")`); along the rods the belt holds it (`loads=self.belt`). In a machine of sub-assemblies `holds` takes a child's exported parts (or the whole child) on its path and in `supports=`, and its exported belt in `loads=`. `aicad help structure` and `aicad help fdm` have the rules and a worked example.

```python fragment
def checks(self):  # examples/plotter_axis: PlotterAxis
    yield holds(self.bridge, self.rods, self.mount, loads=self.belt, supports=Support(self.base))
```

## Holes

Name the screw, the insert, the shaft or the panel part and what the hole is for; aicad resolves every number for the part's process, and the hole checks itself (`aicad help holes`). `from aicad import hole`: `hole.clearance(screw, fit=, seat=)` (a counterbore for a socket head, a countersink at a flat head's own angle), `hole.tapped`, `hole.pilot(screw, kind=)`, `hole.insert`, `hole.bore(shaft, fit=)` and `hole.panel`. On FDM each printed hole gains `[fits] hole` (0.2mm; a bore its fit's own allowance instead, a pilot nothing), and a plain round hole whose axis lies across the print becomes a teardrop (a D, `hole.panel(PANEL_M8)` in an upright wall, turns its flat up the print and rises in the teardrop's sides to it: no `allow()`); a drilled or machined part gets the standard's nominal size. A spec hole with no depth goes through the material it starts in and stops where it first comes out: a panel hole in a box's front wall leaves the back wall whole (`Holes(3.4*mm)` still goes through every wall). To go through several walls (a fork, a clevis, a housing's two bearing walls), give `depth=` the full span or drill each wall's face; a hole that stops short of more material on its axis says so (info `hole-stops-at-wall`, with the span). `spec.explain()` prints each number's derivation and its sources.

```toml project.toml
[project]
process = "fdm"
material = "petg"

[fdm]
min_wall = "1.2mm"  # what under seat and the walls are held to

[fits]
hole = "0.2mm"  # the printed-hole allowance (the default)
```

```python
"""A 3.2mm printed plate with two countersunk M3 screw holes and an M3 heat-set insert in a boss: every hole size
comes from the screw, the insert and the part's process (FDM: 3.6mm bores, 7.32mm countersink mouths, a
4.2 x 6.7mm insert hole), and each hole checks what is left round or under it."""
from aicad import M3_FLAT, M3_HEATSET, Box, Cylinder, Holes, Part, hole, mm


class Plate(Part):
    process = "fdm"

    def build(self):
        self.body = Box(40 * mm, 20 * mm, 3.2 * mm)  # 1.34mm under each 1.86mm-deep seat: min_wall and more
        self.screws = Holes(hole.clearance(M3_FLAT, seat="countersink"),
                            at=[(-12 * mm, 0 * mm), (12 * mm, 0 * mm)]).through(self.body.bottom)
        self.boss = Cylinder(4 * mm, 8 * mm).on(self.body.top)
        self.insert_hole = Holes(hole.insert(M3_HEATSET)).through(self.boss.top)


__main_part__ = Plate
```

`screw_fits(M3_FLAT, 8*mm, through=self.lid.screws, into=self.case.inserts)` checks a screw's length in an assembly, `no_interference(a, b, allow=8*mm3)` an intended overlap, and `aicad export FILE --format stl --each` writes each part in its print pose under `out/print/` (a bought-in part, `process = "none"`, beside parts that are made is skipped: `skipped: enclosure.pcb (process none: bought in)`). [examples/enclosure/](examples/enclosure/) checks its lid screws with `screw_fits` and writes its print files with `--each`.

## Layout

State a relation once and read it everywhere (`aicad help layout`). A `Stack` names the levels along an axis and sums them once: `LEVELS = Stack(floor=2 * mm, standoff=5 * mm, board=1.6 * mm, headroom=8 * mm)` gives `LEVELS.top("board")` (8.6mm), `LEVELS.height` (16.6mm) and `LEVELS.explain()`, and `yield LEVELS.check("board", self.board)` fails when the board leaves its level, naming both ends and the fix (`within=True` passes a part that lies inside its level, such as a button beside a taller OLED). `xyz(x=, y=, z=)` places a feature or a hole at a point of the part wherever a face offset is taken, each pose of `.at_each()` included. Measures and checks take what you name: a feature measures as its faces, a split face as its pieces, a D-bore's diameter as its arc; `gap()` takes a datum port as its plane; failures name where (an overlap's box, a gap's nearest faces, a chamfer's failing edges and the size that works). A part's class can set its own `print_direction`.

```python
"""A tray whose heights come from one Stack, its USB opening placed in its own axes."""
from aicad import USB_C, Box, Extrude, Part, Sketch, Stack, mm, xyz

LEVELS = Stack(floor=2 * mm, standoff=5 * mm, board=1.6 * mm, headroom=8 * mm)


class Tray(Part):
    def build(self):
        self.body = Box(50 * mm, 40 * mm, LEVELS.height)
        self.pocket = Extrude(Sketch.rect(46 * mm, 36 * mm).on(self.body.top),
                              LEVELS.height - LEVELS.thickness("floor"), cut=True)
        self.usb = Extrude(Sketch.circle(1.5 * mm).on(
            self.body.left, offset=xyz(y=0 * mm, z=LEVELS.top("board") + USB_C.socket_h / 2)), 3 * mm, cut=True)


__main_part__ = Tray
```

<!-- features:start -->
## Features

<!-- generated by aicad.reference.features_markdown(), the same as `aicad help features`; tests/test_reference.py checks it -->

| feature | roles | aliases |
|---|---|---|
| `Extrude(sketch, depth=None, taper=0*deg, cut=False, twist=0*deg, herringbone=False)` | `start`, `end`, `side[key]` |  |
| `Box(dx, dy, dz)` | `start`, `end`, `side[+u]`, `side[-u]`, `side[+v]`, `side[-v]` | `top` = `end`, `bottom` = `start`, `front` = `side[-v]`, `back` = `side[+v]`, `left` = `side[-u]`, `right` = `side[+u]` |
| `Cylinder(r, h)` | `start`, `end`, `side` | `top` = `end`, `bottom` = `start` |
| `Revolve(sketch, angle=360*deg, axis="v", offset=0*mm, cut=False)` | `start`, `end`, `side[key]` |  |
| `Loft(sections, ruled=False, cut=False)` | `start`, `end`, `side[key]` |  |
| `HelicalSweep(profile, pitch, length, hand="right", cut=False, starts=1)` | `flank`, `ends` |  |
| `Thread(spec, length, *, bevel=False)` | `side`, `flank`, `start`, `end`, `bevel` |  |
| `Holes(diameter, depth=None, at=None, *, teardrop=None)` | `wall`, `bottom`, `start`, `seat`, `pocket`, `slot`, `clamp`, `teeth` |  |
| `Fillet(r, edges_of=None, edges_between=None)` | `faces`; `face[<face>, <face>]` from `between(a, b)` |  |
| `Chamfer(d, edges_of=None, edges_between=None)` | `faces`; `face[<face>, <face>]` from `between(a, b)` |  |
| `Shell(openings, thickness)` | `rim`; `inner[<face>]` from `inner(ref)` |  |
| `Split(faces, at)` | `below`, `above`; `below[<face>]` from `below(ref)`; `above[<face>]` from `above(ref)` |  |
| `Draft(faces, angle, neutral)` | `faces` |  |

Every feature also has `.face(direction)`, its one role facing `+x` ... `-z` or `(x, y, z)` in the part's axes (within 45deg); a pattern's `[i]` is one instance, and a role on the pattern is every instance's.

Booleans between parts (in an Assembly's build(), between its direct children; the target's own build() and cache entry never see the cut):

| boolean | roles | notes |
|---|---|---|
| `Cut(target, *, by, clearance=0*mm)` | faces (every face the cut made), cut_by[key] (one tool's: its name, as in front or posts[2]) | by: a direct child part, a Tool, a part pattern (each instance), a meeting's region or a list of them, applied in order; the tools are unchanged; each tool is used after every cut applied to it; cuts on one target apply in the order recorded; a cycle is cut-cycle; a tool wholly inside its target warns internal-void; also a path on the target: box.side.cut_by[front]; .removed is the volume it removed |
| `Tool` (a part kind) | | a body that only cuts: no process, material or mass, no lints; export and render leave it out; fits and gap refuse it, no_interference checks its envelope; approach: the direction, in its own axes, it leaves its seat |
| `meeting(a, b, *, rule=None)` | | where two direct children meet, from their own placed bodies: their overlap, or the faces they share (a contact); no geometry of its own; measure .volume, .area, .center, bbox(); rule(info) returning a string is bad-joinery |
| `m (the meeting)` (a region) | | the whole overlap: Cut(a, by=self.m); faces cut_by[m] |
| `m.slabs(count=None, *, pitch=None, along=None, odd=False)[i | a:b:c]` (a region) | | slabs along the longest axis (or along; along="edge" is a corner's edge), pitch the smallest extent, count round(L/pitch) (odd: the nearer odd count, at least 3); faces cut_by[m.slabs] |
| `m.half(toward=part)` (a region) | | the half of a corner's overlap next to toward's rest, split on the diagonal (a mitre); faces cut_by[m.half] |
| `m.edge_frame(end=0, inset=0mm)` (a region) | | a frame to place a child .on(): where b rests on an edge of a, flush with one of a's faces: on the joint line at that face, at the edge's middle or inset from its -1 or 1 end; n out of the face, v toward b (wood.butt_hinge's hinges) |

Cut(..., clearance=c) grows a box-shaped region by c on every face; a contact cannot cut.

Kits (aicad.kits.wood; assign in an Assembly: self.fl = wood.finger_joint(self.front, self.left, reason=...) registers fl_meeting, fl_front, fl_left; refusals are bad-joinery with the fix; t, a board's thickness, is its smallest own extent, and a depth is read along it: a piece lower than it is thick (a 9mm rim of 12mm stock) can be refused as cut through: cut it with a Tool):

| kit call | notes |
|---|---|
| `wood.finger_joint(a, b, *, fingers=None, clearance=0mm, reason=None)` | a box corner: odd slabs about a board thick, up the corner's edge; needs a square corner overlap and at least 3 fingers; clearance is the gap per flank |
| `wood.rebate(a, b, *, reason=None)` | a step on one edge of a, as deep as b overlaps it (typical t/2, at most 2/3 of a's thickness) |
| `wood.dado(a, b, *, reason=None)` | a shelf housed across a side, not at its end (typical t/3, at most t/2) |
| `wood.groove(a, b, *, clearance=0mm, reason=None)` | a bottom or panel in a wall (typical t/3, at most t/2); clearance is the gap per face |
| `wood.mitre(a, b, *, reason=None)` | a corner split on its diagonal; members equal across the corner |
| `wood.butt(a, b, *, reason=None)` | boards that touch, the end over at least half its area; nothing is cut (the choice, named) |
| `wood.butt_hinge(back, lid, *, length=50mm, leaf=12mm, thickness=1.5mm, knuckle=4mm, count=2, inset=None, reason=None)` | butt hinges for a lid on the back's top edge, flush with its outside face: places count ButtHinge parts (h_hinge_0, ...) set in one length from each end, and cuts their mortises in the back's edge and the lid's underside (h_back, h_lid), open through the back's outside face; the knuckle its radius behind it; a leaf wider than the edge is refused; the knuckles stand behind the back, so bbox() of the box counts them (measure the boards for the box's own size); where a hinge sits: bbox(box.h_hinge_0), and inspect box.h shows the inset it used |
| `wood.rebate_depth(t), wood.dado_depth(t), wood.groove_depth(t)` | the typical depths: t/2, t/3, t/3 |

| datum (a frame, no faces) |
|---|
| `Datum.offset(plane, h)` |
| `Datum.offsets(plane, hs)` |
| `Datum.frame(ref=None, at=(0*mm, 0*mm, 0*mm), normal="+z", turn=0*deg)` |
| `Datum.axial(axis="+z", *, at=(0*mm, 0*mm, 0*mm), turn=0*deg)` |

| sketch | keys (`side[key]`) |
|---|---|
| `Sketch.rect(du, dv)` | +u, -u, +v, -v |
| `Sketch.circle(r)` | none (its one side is side); centred on the sketch origin: move it with .at(x, y) or .on(ref, offset=(u, v)), e.g. Sketch.circle(3*mm).at(10*mm, 5*mm) |
| `Sketch.slot(length, width, *, along="u")` | +u, -u, +v, -v (the round ends ±u, the flats ±v); length is end to end and runs along u; along="v" turns it, its ends then ±v: Sketch.slot(length=14*mm, width=5*mm, along="v") |
| `Sketch.polygon(n=None, *, across_flats=None, across_corners=None, points=None)` | 0 … n-1 (edge 0 faces +u, counterclockwise); with points=, 0 … k-1 (edge i from point i) |
| `Sketch.d_shape(d, across_flat)` | arc, flat |
| `Sketch.path(start=(0*mm, 0*mm))` | each segment's key=, else its index 0 … k-1 in the order drawn; fillet[i]; mirror[<key>] for a mirrored copy (an end square to the mirror line, or an arc centred on it, is merged with its image and keeps its key). Steps: .line_to(p), .arc_to(p, radius=r, ccw=True), .arc_to(p, through=q) or .arc_to(p, center=c) (turns counterclockwise by default, whatever the sweep, so it can be the long way round: pass ccw=False when the arc you want runs clockwise about c; radius= always takes the short arc, ccw= picks its side), .tangent_arc_to(p), .fillet(r), .spline_through(points, start_tangent=None, end_tangent=None, key=) (a smooth curve through at least 2 points; tangents are (u, v) plain numbers; a spline is one smooth face; no fillet next to it), then .close(fillet=None) or .mirror("v"); points relative to the sketch origin |

Placement of a sketch, a `Box` or `Cylinder`, or a child part: `.on(ref, offset=(0*mm, 0*mm), lift=0*mm, turn=0*deg)`, `.at(x, y=None, z=None, turn=None, *, axis=None)`, `.at_each(poses)`.

| idiom | how |
|---|---|
| datums in a loop (a datum is never made inline in .on()) | `self.levels = Datum.offsets(self.origin, [10*mm, 20*mm, 30*mm]); for i, h in enumerate(self.HEIGHTS): self.add(f"shelf_{i}", Box(w, d, t).on(self.levels[i]))` |
| features that differ in size, one per key | `for i, size in enumerate(self.SIZES): self.add(f"pocket_{i}", Extrude(Sketch.polygon(6, across_flats=size).at(i * pitch, 0*mm), depth, cut=True)); self.add(name, node) assigns and returns it` |
| one instance of a pattern differs | `a subclass for the odd one: class Divider(Rail): notch = True, placed on its own beside the pattern (self.rails = Rail().at_each(...); self.divider = Divider().at(...))` |
| a feature at a height on a side wall | `give the point in the part's own axes: a vent h above the part's base is .on(self.body.front, offset=xyz(x=0*mm, z=h)), on a shell's inner face too (.on(self.cavity.inner(self.body.front), offset=xyz(x=0*mm, z=h))); inspect shows the (u, v) it resolved to; or place it on a level: self.vent_level = Datum.offset(self.origin, h)` |
| a flat end of a full Revolve (360deg has no start or end) | `its faces are side[0..n], one per profile segment in drawing order (or the key= given): a bun foot whose profile starts with the flat bottom has it as self.foot.side[0]` |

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

## Skills

A skill says how a kind of object is conventionally made and how to model it that way in aicad: when to use it, its steps, and a short **Check** list to answer before calling the design done. Its resources hold the detail (decision tables, numbers with their sources or labelled typical, and what a request sounds like in a non-expert's words), and its example is an aicad project that CI builds. Skills use the Agent Skills format and live in the package, `src/aicad/skills/<name>/`.

```sh
uv run aicad skill                                     # the index: each skill, what it matches, when to use it
uv run aicad skill designing-an-object                 # one skill's SKILL.md
uv run aicad skill designing-an-object resources/FILE  # one of its resources
uv run aicad skill designing-an-object --example       # its example project
uv run aicad help frames                               # how u, v and n are chosen, for placing anything
```

A build lists the skills that apply to it (by process, material, kit, hardware, a tool, a loaded port or a lint it raised), and why, with each skill's Check items, after the counts line and the rows under it, and in its JSON `"skills"`:

```
skills: designing-an-object, designing-for-fdm, fitting-parts, mounting-and-bracing (aicad skill NAME, aicad://skills/NAME)
check designing-an-object (every build):
  [ ] intake: The part file's docstring records the purpose, ...
check designing-for-fdm (process fdm):
  [ ] orientation: The docstring says which face lies on the bed and why, ...
check fitting-parts (hardware bolt on wall_bracket.fixings):
  [ ] from-mating-part: Every hole and opening is sized from its mating part: a hole spec (hole.clearance, hole.insert, hole.pilot, hole.bore, hole.panel; aicad help holes), clearance(), fit() or a Plug, never a bare round number.
check mounting-and-bracing (load across wall_bracket.wall; load across wall_bracket.fixings):
  [ ] arm-under-shelf: A bracket's or hook's arm carries the shelf or the hung thing on its flat top face, ...
```

Once you have read them, `aicad build --no-skills` (MCP `skills=false`) leaves the block out of the text; the JSON keeps `"skills"`.

Over MCP the skills are resources: `aicad://skills` (the index), `aicad://skills/<name>` (its `SKILL.md`), `aicad://skills/<name>/resources/<file>` and `aicad://skills/<name>/example`. Two prompts start the work: `design` (an object, and optionally its process and material: read and follow `designing-an-object`) and `review-structure` (a part file: check it against the Check items of the skills its build lists, without editing). A package can ship more skills through an `aicad.skills` entry point, and `AICAD_SKILL_DIRS` adds directories.

The skills are `designing-an-object` (the workflow, every build), `building-mechanisms` (bought-in motion parts from `aicad.parts`, the stroke and every screw's reach), `making-joints` (wood joints with the kit; carcasses, frames and tables), `mounting-and-bracing` (loads, brackets, hooks, hanging), `fitting-parts` (holes from the mating part: screws, inserts, bearings, plugs), `housing-electronics` (a board in a printed case), `designing-for-fdm` (every printed part: orientation, overhangs, round and pointed tops, walls), `machining-parts` (every CNC part: stock, setups, corners, holes, fits) and `working-to-a-standard` (a part made to a published standard: listed when a part follows a spec card or names one, otherwise read it by name). The M2c design guides still work, unchanged, but are deprecated: their content has moved into these skills, and they are removed in M3. `aicad guide` lists them and `aicad guide woodwork-casework` prints one; over MCP they are `aicad://guides` and `aicad://guides/<name>`.

## The CLI

```sh
uv run aicad build   parts/enclosure.py                 # part tree, diagnostics, checks, skills
uv run aicad inspect parts/enclosure.py enclosure.lid   # params, ports, features with source lines
uv run aicad measure parts/enclosure.py "distance(enclosure.pcb.board.bottom, enclosure.case.standoffs[0].top)"
uv run aicad query   parts/enclosure.py "faces(enclosure.lid, normal=-z)" --render
uv run aicad render  parts/enclosure.py --views iso,top --section xz:0 --labels
uv run aicad export  parts/enclosure.py --format stl --part lid      # refused while errors remain
uv run aicad compare parts/enclosure.py --option "thick parts/enclosure.py -o enclosure.wall=3mm"
                                                        # options side by side: renders, numbers, differences
uv run aicad catalog nut                                # hardware dimensions and hole sizes
uv run aicad card                                       # the spec cards (VESA, NEMA, ...); aicad card NAME shows one
uv run aicad test    examples/enclosure                 # every parts/*.py; exits 1 on any failure
uv run aicad help                                       # the help topics, a line each
uv run aicad help    features                           # every feature and sketch: roles, aliases, frames
uv run aicad help    frames                             # how u, v and n are chosen
uv run aicad help    layout                             # Stack, xyz, what measures take, print direction
uv run aicad help    gears                              # the gear kit: spur, helical, worm, rack, trains
uv run aicad help    threads                            # modelled threads: thread.metric, Thread, threads_mate
uv run aicad help    project                            # every project.toml key: its default, what reads it
uv run aicad skill   designing-an-object                # a skill
```

The commands that build also take `-o KEY=VALUE` (a what-if override such as `-o enclosure.wall=3mm`, with no file edits; a length takes `mm`, `cm` or `in` as in `-o slat_t=1.5in`, an angle `deg`), `--root DIR`, `--debug`, `--timeout SECONDS` and `--json`. A build the kernel has not finished in 600s (`--timeout`, or `AICAD_TIMEOUT`; 0 for no limit; the MCP server builds under the same 600s) is stopped with a `kernel-timeout` error naming a longer `--timeout` to rerun with, so an OpenCascade hang never spins on. Images and exports go to `<root>/out/`, or to `--out DIR`. `inspect`, `measure`, `query` and `render` do not run the model's checks (the geometry and the lints still build): they answer about the tree and the geometry, a cold build of a large model is mostly checks, and the verdict is `build`'s. `--checks` runs them and prints the failures after the output (MCP `checks=true`); `render --highlight diagnostics` runs them to mark the failed ones. Their JSON's `build` block then says `"checked": false`.

A part made to a standard starts from its spec card when aicad has one. `aicad card` lists the cards with their keywords (`aicad catalog QUERY` names them too), and `aicad card NAME` shows one: each spec's helpers (the methods that make its holes and outlines, with their signatures), its values with their sources, the roles a part binds, the rules the build checks and the conventions to answer (`--json` for the data). Follow a spec in `build()`, `self.follows(spec, pad=self.web.front, holes=self.vesa_holes)`, and every build checks its rules (a failed rule is a failed check) and ends, after the skills, with a `cards:` block listing its conventions as Check items. A part file that names a card's standard in its docstring or comments without following it gets the info `card-available`, naming the card and the `follows()` line to add.

## Use with Claude Code

The repository is a Claude Code plugin and its own marketplace: installing it gives Claude the skills and the MCP server together.

```sh
claude plugin marketplace add /path/to/aicad     # or owner/repo on GitHub
claude plugin install aicad@aicad
```

The plugin runs the server with `uv run --project <the plugin's directory> --extra mcp aicad mcp serve --stdio`, from the directory Claude Code starts it in, your CAD project. The skills exist once, in the package (`.claude-plugin/plugin.json` points at `src/aicad/skills/`). To add only the server instead:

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

The server has one tool per CLI command (`build`, `inspect`, `measure`, `query`, `render`, `export`, `catalog`, `test`, `compare`). Each tool returns the CLI's text form and its JSON as structured content, and `render` also returns PNG images; `compare` builds two or more options of a design side by side (`aicad compare`). Its resources are `aicad://reference` (`aicad help`, the topics' index), `aicad://reference/features` (`aicad help features`), `aicad://reference/frames` (`aicad help frames`), `aicad://reference/lints` (`aicad help lints`), `aicad://reference/layout` (`aicad help layout`), `aicad://reference/gears` (`aicad help gears`), `aicad://reference/belts` (`aicad help belts`), `aicad://reference/screws` (`aicad help screws`), `aicad://reference/cutting` (`aicad help cutting`), `aicad://reference/holes` (`aicad help holes`), `aicad://reference/threads` (`aicad help threads`), `aicad://reference/fdm` (`aicad help fdm`), `aicad://reference/structure` (`aicad help structure`), `aicad://reference/addressing` (`aicad help addressing`), `aicad://reference/api` (`aicad help api`), `aicad://reference/materials` (`aicad help materials`), `aicad://reference/project` (`aicad help project`), `aicad://skills` (`aicad skill`), `aicad://skills/<name>` (`aicad skill NAME`), `aicad://skills/<name>/resources/<file>` (`aicad skill NAME FILE`), `aicad://skills/<name>/example` (`aicad skill NAME --example`), `aicad://cards` (`aicad card`) and `aicad://cards/<name>` (`aicad card NAME`), and the deprecated `aicad://guides` (`aicad guide`) and `aicad://guides/<name>` (`aicad guide NAME`); its prompts are `design` and `review-structure`.

## This repository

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
  profile.py     project.toml; process.py: the processes, their lints, the materials
  cache.py       the build cache
  worker.py      the build worker process; client.py talks to it
  actions.py     the actions the CLI and the worker serve
  reference.py   aicad help features and aicad help frames
  cli.py         the aicad command
  mcp_server.py  aicad mcp serve --stdio; prompts.py: its prompts (pure Python)
.claude-plugin/  the Claude Code plugin and marketplace
examples/        a wall bracket, an enclosure, a bookshelf, a knob, a gearbox, a slide, a stage, a plotter axis
tests/           uv run pytest -q
docs/            the design spec, the milestone plans, the renders
```

Run the tests with `uv run pytest -q`. The `crash` tests deliberately crash OpenCascade in a worker subprocess; the worker exits quietly on a fatal signal, so no macOS crash reporter opens. The long random fuzz run is `uv run pytest tests/kernel/test_fuzz_ops.py -k random --hypothesis-profile=fuzz`; a native crash there prints its stack and stops the run with the signal's number as exit code (11 for SIGSEGV), again without the crash reporter.

## License

Apache-2.0 (see `LICENSE`). Third-party engines under GPL (e.g. CalculiX, Gmsh), if used later, run only as separately installed programs, never imported or bundled.
