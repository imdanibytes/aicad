# Resin printing

A part cured from liquid resin, layer by layer against a film (SLA, MSLA, DLP), is `process = "sla"`: what aicad reads of it, how to give it your own printer and resins, and what to change when it warns. The full reference is `uv run aicad help resin`. [Back to the guide](README.md)

The part hangs from the build plate. Each layer cures against a film at the bottom of the tray, then peels off it. So a layer's area is the pull of its lift, a hollow open to the film with no vent is a suction cup, and a ceiling needs supports, which a slicer puts inside holes as readily as under the part.

## Your printer and your resins

Both go in `project.toml`. `[sla]` is the printer, and the limits for a resin that gives none of its own. Each resin is a `[materials.<name>]` with the limits it prints to. This is an Elegoo Saturn 2 with Siraya Tech Blu, and the figures under the resin are examples to replace with your own:

```toml project.toml
[project]
process = "sla"
material = "blu"

[sla]
build_volume = ["218.88mm", "123.12mm", "250mm"]
layer_height = "0.05mm"

[materials.blu]
extends = "resin_tough"      # its density: 1.15g/cm³
min_wall = "1.5mm"
bottom_layers = 5
first_layer_bevel = "0.4mm"
max_layer_area = "6000mm2"
```

A resin may give `min_wall`, `max_overhang`, `max_ledge`, `max_bridge`, `max_cup_area`, `max_layer_area`, `bottom_layers` and `first_layer_bevel`. A resin that `extends` another takes the limits it does not give. Each part is held to its own resin's, so one assembly may mix resins, and a finding names the line its limit came from: `[materials.blu] max_layer_area`, or `[sla] max_cup_area, aicad's provisional default`.

**Where the defaults come from.** `max_overhang` (71deg from vertical, 19deg from level), `max_ledge` (3mm) and `max_bridge` (21mm) are [Formlabs' figures for the Form 2](https://formlabs.com/global/support/Design-Specs/), printing Clear resin in 0.1mm layers. The 21mm span was a beam 5mm wide, so a wide ceiling may want less. `max_cup_area`, `max_layer_area`, `first_layer_bevel`, `max_stuck_area`, `pry_gap` and `tilt` are provisional: aicad's own choices, not yet held against test prints. Print a small part first, then set yours from what it shows. `uv run aicad help project` lists every key with its default.

## What it checks

| lint | what it finds | what to change |
|---|---|---|
| `sla-supports-inside` | a ceiling in a hole, slot or hollow that needs supports standing inside the part | a pointed or 45deg top, a slot no wider than `max_bridge`, or another way up |
| `sla-suction-cup` | a hollow sealed behind while its mouth is on the film, or closed for good | a slot or a 3.5mm drain hole where the hollow starts |
| `sla-large-layer` | one layer that cures more than `max_layer_area` | a tilt, slots that break the area up, or a slow lift and an `allow` |
| `sla-first-layers` | an edge on the build plate with no bevel, which the long first exposures swell | `Chamfer(0.5 * mm, edges_of=...)`, and a tapered lead on each hole there |
| `sla-way-under` | a part flat on the plate over more than `max_stuck_area`, with nowhere to get a scraper under it | `resin.PryNotch(...)`, or a bevel of 3mm or more |
| `sla-build-volume` | a part too large for the printer this way up | turn it or split it |
| `sla-orientation` | (info) a way up with fewer of these warnings | the `print_direction` it names |

`thin-wall`, `min_wall()` and `max_overhang()` read the same limits.

## Which way up

`print_direction` on a part's class is the way its layers stack, away from the build plate, in the part's own axes. `(0, 0, -1)` prints it top face down, and `(0, 0.5, 0.866)` leans it 30deg.

- **Flat on the plate**, a part needs no supports under it, but its layers are large and its first ones swell. A hole through it is sealed by the plate until something opens into it.
- **Tilted**, its layers are small, but it stands on supports, and every level ceiling, slot and pocket now slopes, so a slicer may fill it with them.

A small solid part usually goes tilted. A plate or a box full of holes often goes flat, shaped for it, as here: the edge on the plate is bevelled, a notch lets a scraper under it, and the screw holes have a lead.

```python
"""A 60 x 40mm cover plate, printed flat with no supports."""
from aicad import Box, Chamfer, Extrude, M3, Holes, Part, Sketch, deg, hole, mm
from aicad.kits import resin


class Cover(Part):
    print_direction = (0, 0, 1)

    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 4 * mm)
        self.notch = resin.PryNotch(self.plate.bottom, self.plate.front)
        self.edge = Chamfer(0.5 * mm, edges_of=self.plate.bottom)
        self.screws = Holes(hole.clearance(M3), at=[(x * mm, 0 * mm) for x in (-24, 24)]).through(self.plate.top)
        self.leads = Extrude(Sketch.circle(2.3 * mm).on(self.plate.bottom).at_each([(-24 * mm, 0 * mm), (24 * mm, 0 * mm)]),
                             0.5 * mm, taper=45 * deg, cut=True)
```

## Getting it off the plate

A large flat print holds hard to the build plate. `resin.PryNotch(face_on_the_plate, flat_side)` cuts a notch into the edge between the two: slide a scraper in, twist, and the print comes off. It sits at the side's middle, and `shift=` moves it along. Its size comes from `[sla] pry_gap`, 12mm wide, 2mm deep and 1mm high, which is what must be left after the first layers swell. So it is drawn 13.8mm wide and 2.9mm deep with the defaults.

`sla-way-under` warns where a part lies on the plate over more than `[sla] max_stuck_area` with no such place. It reads the shape alone. How hard a print holds depends on the resin, the plate and the exposure, and aicad does not work that out. No resin or printer maker was found to publish a notch's size, so these are aicad's own: change them once a print has shown what your scraper needs.

## Files

[Slicing](slicing.md) adds the supports and writes the printer's own file. `uv run aicad export <file> --each` writes each part under `print/`, already turned the way it prints. `--format fab` adds `resin.md`: each part's way up, what stands on supports, its layer count and its largest layer ([The fab pack](fab.md)).

aicad does not read the supports themselves, the exposure, the resin's temperature or its shrinkage, and it can miss a gap narrower than 1/320 of the part's longest side. Slice the file and look through its layers before printing.
