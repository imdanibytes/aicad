# A part

A `Part` class: typed, unit-aware params, `build()`, `checks()`, units, the hardware catalog, and what a build prints. [Back to the README](../../README.md#documentation)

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
ok — 2 checks passed at fast
FAILED — 1 check passed at fast, 1 failed, 2 warnings
bracket.py:18  bracket  FAIL     min_wall   thinnest wall is 0.5mm (in bracket), expected >= 0.8mm
    at (0, -1.25, 0.25)mm
bracket.py:11  bracket  warning  thin-wall  wall between bracket.base.top and bracket.base.bottom is 0.5mm thick (min 0.8mm; heuristic: opposite flat faces)
bracket.py:12  bracket  warning  thin-wall  wall between bracket.upright.back (+1) and bracket.upright.front is 0.5mm thick (min 0.8mm; heuristic: opposite flat faces)
```

Each build's first line counts; each failure is spelled out under it, then the warnings. `--checks` lists the passing checks too.

`aicad build bracket.py -o wall=0.5mm` gives the same diagnostics without editing the file, with the part tree's line first and, last, the skills that apply and their Check items (see [Skills](skills.md)).
