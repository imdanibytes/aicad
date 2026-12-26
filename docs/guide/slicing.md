# Slicing printed parts

The `slicing` kit takes a printed part to the file its printer runs. [PrusaSlicer](https://www.prusa3d.com/prusaslicer), a separate program (Ubuntu: `apt install prusa-slicer`), cuts the part into layers and adds its supports. aicad then reads that file back and holds it against the part. It works for filament (`"fdm"`) and resin (`"sla"`).

```toml project.toml
[project]
process = "fdm"
material = "petg"

[slicing]
printer = "Original Prusa MK4 0.4 nozzle"
filament = "Prusament PETG @PG"
```

```python
from aicad import Box, Holes, Part, mm
from aicad.kits import slicing


class Hook(Part):
    """A wall hook, printed standing on the back of its plate."""

    print_direction = (0, 1, 0)

    def build(self):
        self.plate = Box(30 * mm, 6 * mm, 60 * mm)
        self.arm = Box(16 * mm, 40 * mm, 8 * mm).at(0 * mm, 22 * mm, 20 * mm)
        self.lip = Box(16 * mm, 6 * mm, 20 * mm).at(0 * mm, 39 * mm, 20 * mm)
        self.holes = Holes(5 * mm, at=[(0 * mm, 20 * mm), (0 * mm, -22 * mm)]).through(self.plate.front)

    def checks(self):
        yield slicing.prints_ok(self, clean=[self.arm.bottom])
```

It is a heavy check: `aicad build parts/hook.py --level heavy`. It passes with the time, the weight, how much of it is supports, and the faces they touch.

## What it fails on

| code | what is wrong |
|---|---|
| `print-misses` | some of the part is not in the file: it is thinner than the nozzle or the screen can lay |
| `print-in-air` | a layer starts on nothing, or runs too far out over nothing |
| `print-off-bed` | the print runs past what the printer reaches |
| `print-supports` | a support touches a face in `clean=`, or stands where no straight tool gets to take it off |
| `print-slow` | it takes longer than `within=` |

PrusaSlicer writes a file without a word when a wall is too thin to print, and some versions do for a part wider than the bed, so aicad takes none of this from it. A failure slices up to four other ways up and names a `print_direction` that is free of it, where one is. A part turned has its layers turned too, so check its strength again (`aicad help structure`).

A part too long for the bed as it stands is turned on it to fit, corner to corner if need be, and the file has it turned.

## Supports that come off by hand

What a support leaves behind is where it touched. `supports="least"` asks for what touches the part least and still leaves nothing in the air: thin trees with no flat table on top, so that only their tips touch, or the slicer's usual supports where those touch less. aicad slices the thinnest trees first and takes thicker ones only where the thin ones let a layer hang too far out. On the hook above, printed upright on a Prusa MK4 in PETG, the slicer's usual supports touch 226 mm² of it, and these 16 mm².

`slicing.least_touching_ok` looks for the way up as well:

```python
def checks(self):
    yield slicing.prints_ok(self, clean=[self.arm.top], supports="least")
    yield slicing.least_touching_ok(self, clean=[self.arm.top])
```

It slices up to four other ways up that fit the printer, those with the least hanging over first. Filament has to stand on a flat of the part; resin may lean at any angle. It fails with `print-way` where one of them touches clearly less, and names its `print_direction`. It takes a minute or two.

It weighs touching alone. Turning a part turns its layers, which changes its strength, and layers leave steps on a leaning face.

In resin, `"least"` changes how the pillars branch, never how many points hold the part: with too few, it is torn off in the vat, which no check here can see.

The others are `"auto"`, the slicer's usual, `"tree"`, its branches as it draws them, and `"none"`, which fails where the part needs supports. Thin trees have not been tried on a printer by aicad: watch the first one.

## Your printer

`printer` and `resin_printer` are names from PrusaSlicer's own profiles, which cover about thirty makers; a name it doesn't have is refused with the nearest ones. For any other, set the printer up in PrusaSlicer, export its configuration beside `project.toml`, and give the file: `printer = "my-printer.ini"`.

Layer height, walls, infill and skins are always `[fdm]`'s, over the profile's, because the strength checks count on them. A filament profile of another plastic than the part's is refused, and so is a resin profile for another layer height.

With no printer named, the part is sliced for a plain printer of `[fdm]`'s or `[sla]`'s size. The checks hold; the time is a guess, and no file is written.

## The files

`aicad export parts/hook.py --format sliced` writes the printer's file and `PRINTS.md`, only where the check passes. The [fab pack](fab.md) has them too. Look through the layers in PrusaSlicer before you print: these files are checked in simulation only.

A resin printer with a file form of its own (Anycubic's `.pwmx`) gets that form. The check reads the same slice in PrusaSlicer's own form.

## What it does not read

- Heat, sticking to the bed, warping, exposure, and how cleanly supports come off.
- Several parts on one bed.
- Sintered parts (`"sls"`): the loose powder holds them up, so they need no supports, and the shop that prints them slices them.
