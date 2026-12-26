# Kits, facets and cards

The three ways aicad's engineering knowledge is packaged, and how a project adds its own: a kit is a field of engineering, a facet is a value that analyses and checks share, and a card is a standard a part follows. The full references are `aicad help kits`, `aicad help analyses` and `aicad card`. [Back to the guide](README.md)

## Kits

The core knows geometry, units, assemblies, checks and diagnostics. Everything else is a kit: printing, machining, wood joints, gears, welding, heat, antennas. The core reads what kits declare from one registry and never names a kit, so one you write works as the built-in ones do.

A kit can add processes with their design rules, `project.toml` sections, materials, part traits, relations between parts, catalogue rows, analyses and fab-pack files, and it ships its own help pages. It is found in one of three places:

- **In your project:** `kits = ["clay_kit"]` under `[project]` in `project.toml`.
- **Installed:** a package with an `aicad.kits` entry point.
- **Built in:** the ones that come with aicad, listed by `aicad help`.

Each name has one owner. Two kits that declare the same process, material or code are refused, naming both. [Writing a kit](kits.md) works a fired-clay kit through from its declaration to its lints.

## Facets

A facet is a named engineering value with a unit, held per part, cable, port or assembly: `temperature[part]` in °C, `current[cable]` in A, `first_mode[structure]` in Hz. An analysis says which facets it reads and which it writes. aicad runs the analyses in dependency order, and solves together those that declare they depend on each other.

This is what lets kits work together without importing each other. Here a 5W LED board sits on an aluminium plate:

```toml project.toml
[project]
process = "none"
material = "aluminium_6061"
```

```python
from aicad import Assembly, Box, Part, W, attach, mm
from aicad.kits import thermal


class Led(Part):
    def build(self):
        self.board = Box(20 * mm, 20 * mm, 2 * mm)
        self.port("back", self.board.bottom)


class Plate(Part):
    def build(self):
        self.sheet = Box(80 * mm, 80 * mm, 4 * mm)
        self.port("seat", self.sheet.top)


class Lamp(Assembly):
    def build(self):
        self.plate = Plate()
        self.led = Led()
        attach(self.led.back, to=self.plate.seat)

    def checks(self):
        yield thermal.source(self.led, 5 * W)  # states heat[led]
        yield thermal.network(ambient=25)  # reads heat, writes temperature
        yield thermal.temps_ok(self.led, below=70)  # reads temperature


__main_part__ = Lamp
```

`aicad analyse parts/lamp.py --facet temperature` solves it and prints each part's value with its band:

```
temperature[part] °C: 2 known
  led       67.8 (56.8 to 88.2)  thermal.network
  plate     65.3 (55.4 to 82.6)  thermal.network
```

The band comes from the figures aicad had to assume (how closely still air's formulas hold, the bare metal's emissivity), and `--why lamp.led` lists them with their sources. It straddles the 70°C limit, so `temps_ok` warns `temperature-band` instead of passing quietly.

- **One writer.** Two analyses that write one facet in a run are refused (`facet-two-writers`), so a value has one origin.
- **A fallback.** Where no analysis writes a facet, some have a declared value to read: a part's temperature is its `service_temp`, 25°C unless it says otherwise. One with no fallback is a `missing-input`, never a guess.
- **Every reader gains.** Add `thermal.network` to a machine, and `holds_ok` rates its printed parts at the solved temperature, the cable checks derate their conductors by it, `electrics_ok` derates each supply at the air it finds round it, `mech.fits_ok` reads each fit warm as well as cold, and the `growth` kit moves each port by it.

An analysis that solves inside a part (its stress, the heat through it) reads the part's mesh from the core, so every such analysis is on the same points and one's result is another's load. Its check says how fine a mesh it needs in `meshes()`; the part gets one mesh, as fine as the finest any check of the design asks. The lines where other parts touch it are drawn on it first.

A kit declares its facets and their analyses in the same `Kit(...)` call as the rest. `aicad help analyses` lists every facet, what writes it and which checks read it.

**Outside programs.** A kit may have a separate program do the sums. `flow.past` runs OpenFOAM for the air round a part, `overload.carries_ok` runs CalculiX for a part that yields or bends far, `overload.push` for one pushed by a distance (a clip snapped home, a bracket crushed), `toolpath.gcode_ok` has FreeCAD write the G-code that mills a part, the `circuit` kit runs ngspice for [electronic circuits](electrics.md#8-electronic-circuits), and `slicing.prints_ok` runs PrusaSlicer for [printed parts](slicing.md):

```toml project.toml
[project]
process = "cnc"
material = "steel"
```

```python
from aicad import Assembly, Box, N, Part, Sim, given, mm
from aicad.kits import overload


class Bar(Part):
    def build(self):
        self.bar = Box(80 * mm, 10 * mm, 12 * mm)
        self.port("root", self.bar.left)
        self.port("tip", self.bar.right)


class Rig(Assembly):
    def build(self):
        self.bar = Bar()

    def sims(self):
        yield Sim("dropped", given(self.bar.tip, force=(0 * N, 0 * N, -1020 * N)))

    def checks(self):
        yield overload.carries_ok(self.bar, held=[self.bar.root], margin=1.1, strain=0.05)


__main_part__ = Rig
```

`aicad build --level heavy` runs it. Its record names the program and the version that ran. A program that is not installed, stops, or does not settle on an answer is a failed check, never a pass. `aicad help analyses` lists the programs and how to install each, and [Writing a kit](kits.md#an-outside-program) connects another.

## Cards

A card is a published standard as data: its values, each with the document it came from, its measurable rules, and the conventions a person or an agent must answer. `aicad card` lists them, and `aicad card vesa` prints one.

A part follows a card's spec by binding its roles to its own faces and holes, as [examples/monitor_stand.py](../../examples/monitor_stand.py) does:

```python fragment
self.follows(VESA, pad=self.pad.start, holes=self.holes, screw_seat=self.pad.end)
```

Every build then measures the part against the card's rules, and one that does not hold is a failed check that names the rule and its source. A part file that mentions a standard with a card and does not follow it gets the info `card-available`.

**A standard of your own.** A project writes its house rules in the same form, a `Spec` with its roles and rules. This is `house.py`, beside `project.toml`:

```python fragment
from dataclasses import dataclass
from typing import ClassVar

from aicad import mm
from aicad.cards import Role, Source, Sourced, Spec, at_least, rule, sourced

HOUSE = Source("our mounting standard", "sheet 2", "maker")


@rule("pad-size", "the pad is at least 50mm across", source=HOUSE, needs=("pad",))
def pad_size(m, spec):
    return at_least(m.extent("pad")[0], spec.pad)


@dataclass(frozen=True)
class Mount(Spec):
    card: ClassVar[str] = "house_mount"
    roles: ClassVar[tuple] = (Role("pad", "face", "the face that bears on the wall"),)
    rules: ClassVar[tuple] = (pad_size,)

    pad: Sourced = sourced(50 * mm, HOUSE)
```

A part imports it (`from house import Mount`) and says `self.follows(Mount("rev B"), pad=self.base.top)`. With a 40mm pad the build fails:

```
parts/p.py:7  p  FAIL  house_mount rev B: the pad is at least 50mm across  measured 40mm, expected >= 50mm (our mounting standard, sheet 2)
```

`aicad card` lists only the cards that come with aicad: a project's or a kit's spec is checked in full but is not in that list yet ([#276](https://github.com/imdanibytes/aicad/issues/276)).
