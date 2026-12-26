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

PrusaSlicer writes a file without a word when a wall is too thin to print, and some versions do for a part wider than the bed, so aicad takes none of this from it. A failure slices up to three other ways up and names a `print_direction` that is free of it, where one is. A part turned has its layers turned too, so check its strength again (`aicad help structure`).

`supports="tree"` asks for branches, which touch less. `supports="none"` prints without, and fails where the part needs them.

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
