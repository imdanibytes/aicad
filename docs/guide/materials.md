# Processes and materials

Each part's own process and material, inherited from its ancestors and the project, what a mixed build lints and lists, and the built-in materials; strengths: `uv run aicad help materials`. [Back to the guide](README.md)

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

With `[project] process = "none"` and `material = "oak"`, the same 0.6mm sheet is too thin where it is printed (`thin-wall`, FDM's 0.8mm) and where it is milled (`cnc-thin-wall`, Hubs' 0.8mm in metal), but not as oak veneer; the milled panel also gets its stock (`cnc-stock`, an info row); and the build's skills follow from what it uses: `designing-an-object` for every build, `designing-for-fdm` for the printed panel and `machining-parts` for the milled one; `making-joints` would follow from two oak parts with no process, but one oak veneer among a metal and a printed panel has nothing to join in wood:

```
$ aicad build parts/kit.py
kit  0 ports
  kit.metal  0 ports
  kit.printed  0 ports
  kit.veneer  0 ports
ok — 0 checks passed at edit, 2 warnings, 1 info
heavy: 1 never run (build_order):
  aicad run verify --async
parts/kit.py:6  kit.metal    warning  cnc-thin-wall  kit.metal.sheet.bottom and kit.metal.sheet.top: a 0.600mm wall, under Hubs (Protolabs Network), CNC machining design guide's 0.8mm recommended (0.5mm feasible) in metal; fix: move them apart, or thicken what is between; or allow('cnc-thin-wall', on=..., reason=...)
parts/kit.py:6  kit.printed  warning  thin-wall      wall between kit.printed.sheet.top and kit.printed.sheet.bottom is 0.6mm thick (min 0.8mm; heuristic: opposite flat faces)
parts/kit.py:9  kit.metal    info     cnc-stock      kit.metal: 0.6 x 60 x 80mm, faced from cast plate 5mm (Gleich G.AL C250 cast aluminium plate), a 5 x 63 x 83mm blank (3mm over the part, Hubs, reducing CNC machining costs: 13 design tips); the part 8g of its blank's 71g (11%)
skills: designing-an-object, designing-for-fdm, machining-parts (aicad skill NAME, aicad://skills/NAME)
check designing-an-object (every build):
  [ ] intake: The part file's docstring records the purpose, what it holds or carries, how plain or fancy, and the known constraints (sizes, process, material, tools, fixings), each marked given or assumed.
  [ ] options: The docstring lists at least two options considered, the one chosen, and why; where two structures are both plausible (a finger joint or a rebate, a bracket or a cleat), both are modelled and the why cites aicad compare of them (its numbers and differences).
  [ ] pieces: One Part per physical piece, each with its process and material; an Assembly places them (one-piece objects are one Part).
  [ ] loads: Every port where the object carries something or is carried states load=, pointing into the face (the force the mating part puts on it), on a face that really bears there: no load-unsupported warning (inspect shows each port's load); a part carried on a hole-pattern port (which takes no load=) states it on a face port at the same interface; a lid resting on its box needs none.
  [ ] skills-answered: Every Check item of every skill the build lists is answered with evidence (a measure, a render, a check() or the line of code), or marked not applicable with the reason (a hook has no shelf to fix).
  [ ] checks-pass: The build is ok at edit while working, and `aicad run verify` (the heavy build of the project's target: aicad help tasks) is ok before calling the design done (only a heavy pass is a pass of the design: aicad help levels): start it as a job, `aicad run verify --async`, when a design is ready, carry on, and read it with `aicad jobs wait` (aicad help jobs); every check passes, and every warning is fixed or allowed narrowly (allow(..., on=port)) with a reason.
  [ ] measured: Each size the user gave is measured on the built model (aicad measure) and matches.
  [ ] explained: The answer says where the design departs from a skill's convention, and why.
check designing-for-fdm (process fdm):
  [ ] orientation: The docstring says which face lies on the bed and why (the load along the layers, a flat face down, no support); the part is modelled that way up, or its class's print_direction (else the project's [fdm] print_direction) says how it prints.
  [ ] layers: A part that bends, hooks, clamps or flexes has the bend in the layers' plane (a hook, a clip or a bracket prints on its side), and the build has no load-across-layers warning; the lint reads a load's direction, not the bending it causes, so the docstring's orientation is the evidence for a bend; a tab or lug that bends across its layers is the classic printed failure: structure.holds_ok() (from aicad.kits import structure) checks it (about half the strength in them, aicad help structure).
  [ ] bed-face: The face on the bed is flat and large enough to hold the part down, and no other feature reaches below it (a render along the print direction shows it); a part larger than the bed is cut with fdm.split (half-lap seams, aicad help fdm), not shrunk.
  [ ] overhangs: No face faces down more than 45deg from vertical (no potential-overhang warning): a ledge gets a 45deg chamfer or cone under it, or the part is turned; no allow() for it.
  [ ] round-tops: A hole or round underside in a wall that stands upright in the print is round only up to [fdm] max_round_top (5mm, typical) across; a wider one has a teardrop or pointed top, 45deg sides pointing up the print direction (a connector's opening too).
  [ ] bridges: A flat roof (a bridge) spans about 10mm or less (typical) and is the only overhang allowed, by allow("potential-overhang", on=<its feature>) with its span in the reason, never a whole-part allow; a pointed top or a cone replaces it where the shape allows (a push-mount clip's back pocket in a host thicker than its panel, up to 18.5mm, roofs 10.3 to 12.5mm: use a fir tree in a wall over 18.5mm (it takes a blind hole) or a TIE_SLOT, aicad help clips). Not applicable without a flat roof.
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
  [ ] pocket-depth: Each pocket's depth is at most 4 times its narrowest width, and each blind or drilled hole's depth at most 4 times its diameter (10 times only where it must be, and said so), typical: the cnc-pocket-depth and cnc-hole-depth lints read them; any allowed says why. Not applicable to a turned part with no pocket or deep hole.
  [ ] walls: Walls are at least 0.8mm in metal and 1.5mm in plastic (typical): the cnc-thin-wall lint reads them; min_wall(t) in checks() for a stated minimum (min_wall() alone reads [fdm]).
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

The built-in materials are `pla`, `petg`, `abs`, `nylon` (SLS/MJF PA12, 1.01g/cm³; `pa12` is the same entry; FDM PA6 is about 1.14g/cm³, so define your own), `aluminium_6061`, `steel`, `stainless_316`, `brass` (8.5g/cm³) and `fr4` (1.85g/cm³) (both typical), `tpu` (95A, 1.22g/cm³), `pine`, `oak` and `plywood`. A part with no material named anywhere is the project's anonymous material, shown as `default` (`[material] density`, PLA's 1.24g/cm³ unless set). An unknown process or material stops the build (`unknown-process`, `unknown-material`). Checks you ask for, such as `min_wall()`, run whatever the process.

## A part of a given mass, and reference parts

A part whose mass you know but whose body is only its envelope (a camera, a motor, a battery) gives that mass instead of a density: `weighs = 900*g`, and `weighs_at = (10*mm, 0*mm, 40*mm)` for its centre of mass in its own axes (its body's centroid if left out). `mass()`, the centre of mass and the inertia read it whatever the part's material.

A part the design is built around but that is not made or bought for it (the camera a gimbal carries, a payload, the wall a bracket bolts to) sets `reference = True`. It is checked like any part (clearances, sweeps, fits and the build order see it), its process is `none`, and the fab pack lists it apart, as `R01` under "Reference parts (not supplied)" in `bom.md`, with no part file or drawing of its own:

```python fragment
class Camera(Part):
    """The payload's envelope."""

    reference = True
    weighs = 900 * g
    weighs_at = (10 * mm, 0 * mm, 40 * mm)

    def build(self):
        self.body = Box(130 * mm, 80 * mm, 100 * mm)
```

## The materials registry

Every material is the registry's (`aicad.materials`): its name, its family (`metal`, `plastic`, `wood`, ...), the material it `extends` (it takes any value it lacks from it) and its values, each in its property's unit with its source. A value may be given per process: a printed PLA's stiffness and strength are its coupons' under `fdm`, not a bulk figure. `uv run aicad help materials` lists every material, every property (the core's and each kit's) and the models the checks ask of a material (`elastic`, `strength`, `thermal`, `expansion`, the fdm kit's `printed`).

The core owns the properties every check shares (density, E, G, Poisson's ratio, yield and ultimate strength, elongation, expansion, conductivity, specific heat, resistivity, max service temperature) and the materials every process shares (the structural metals, the common plastics, FR-4, carbide, rubber). A kit owns the materials of its domain (the wood kit's species, the framing kit's timber and boards, the mould kit's elastomers, the composite kit's plies and fibres, the resin kit's resins) and any property only its checks read (the fdm kit's across-layer shares, the limits a [resin](resin.md) prints to, the wood kit's movement, the thermal kit's emissivity).

Your own materials, or your values of a built-in one, go in `project.toml`, and join the registry for the project's builds: `mass()`, `holds`, `mechanical_of` and the kits read them as they read a built-in's.

```toml
[materials.steel]          # your value of a built-in: the rest stays its own
modulus = 210000           # MPa, its unit

[materials.cf_petg]        # a material of your own
extends = "petg"           # PETG's printed coupons, and any value it lacks
density = "1.3g/cm3"

[materials.tool_steel]
extends = "steel"
yield_strength = "600 MPa" # or the number and its unit
```

A key that no kit or the core declares is refused, naming the declared ones; a check that needs a property your material lacks (its `model`) is refused naming the property and the line to add.
